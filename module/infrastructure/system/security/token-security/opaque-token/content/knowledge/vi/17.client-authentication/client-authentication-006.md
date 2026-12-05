# Post authentication: xác thực OAuth Client bằng client_secret_post

> **Chương:** Client authentication  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu **Post authentication** trong ngữ cảnh OAuth 2.0 là cách **Client xác thực tại endpoint bằng cách gửi client_id và client_secret trong HTTP POST request body**, thường được gọi là **client_secret_post**. Biết khi nào cách này được phép, khác gì với client_secret_basic, vì sao không nên chọn làm mặc định, và cách kết hợp xác thực Client với chính sách phát hành **opaque access token**, scope, audience, thời hạn, introspection, thu hồi và khả năng chịu lỗi.

## 1. Post authentication là gì?

Trong chủ đề **Client authentication**, thuật ngữ **Post authentication** được hiểu là cơ chế **client_secret_post**: một **confidential OAuth Client** gửi thông tin xác thực **client_id** và **client_secret** trong body của một **HTTP POST** tới endpoint của Authorization Server (AS) có hỗ trợ phương thức này.

Một request minh họa:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=reporting-service&client_secret=REDACTED_EXAMPLE&scope=orders%3Aread
~~~

Trong ví dụ, hai trường:

~~~text
client_id=reporting-service
client_secret=REDACTED_EXAMPLE
~~~

là **bằng chứng Client đang đưa ra để AS xác thực danh tính**. Các trường còn lại như **grant_type** và **scope** nói về **yêu cầu cấp token**.

**Phải phân biệt ba điều:**

1. **HTTP POST** chỉ là phương thức truyền request; bản thân POST **không chứng minh** Client được xác thực.
2. **client_secret_post** là **cách mang thông tin xác thực Client** trong form body của POST.
3. **Authorization grant** là căn cứ xin access token, khác với việc chứng minh danh tính của một confidential Client.

Không được hiểu Post authentication là “đăng nhập sau khi cấp token”, “xác thực người dùng sau khi thực hiện API” hay bất kỳ request POST nào cũng là client_secret_post.

### 1.1. Vai trò của Post authentication với opaque token

Opaque access token thường là reference token khó đoán do AS phát hành; Resource Server (RS) không tự giải mã token để biết quyền. Khi một confidential Client gọi token endpoint bằng client_secret_post:

- AS phải **xác thực Client** trước khi thực hiện các quyền mà chỉ Client đó được phép.
- AS phải **xác minh grant và chính sách cấp token** độc lập với mật khẩu Client.
- Nếu mọi điều kiện thỏa mãn, AS sinh opaque access token, lưu trạng thái **issuer, client, subject nếu có, scope, audience, expiration, status**.
- Client nhận access token và trình nó tại RS.
- RS xác minh access token qua **introspection** hoặc nguồn AS tin cậy trước khi quyết định quyền truy cập.

**Client authentication đúng không đồng nghĩa yêu cầu cấp token đúng.** Client secret hợp lệ không biến Client thành chủ sở hữu mọi scope hoặc mọi API.

## 2. Client authentication khác user authentication và token validation

Để tránh nhầm lẫn, xét hệ thống:

~~~text
OAuth Client:          reporting-service
Authorization Server:  https://auth.example.vn
Resource Server:       orders-api
Grant:                 client_credentials
Access token:          opaque reference token
~~~

| Cơ chế | Ai chứng minh điều gì? | Thời điểm | Không được nhầm với |
|---|---|---|---|
| **Client authentication** | reporting-service chứng minh danh tính ứng dụng với AS | Token request hoặc endpoint được bảo vệ khác | Người dùng cuối đăng nhập |
| **User authentication** | Người dùng chứng minh danh tính với AS/Identity Provider | Thường ở authorization flow có tương tác | Client secret |
| **Grant validation** | AS xác nhận căn cứ xin token còn hợp lệ | Trước khi cấp token | Chỉ kiểm tra client_id |
| **Access token validation** | RS kiểm tra access token còn hiệu lực và đúng chính sách | Khi gọi Resource API | Xác thực Client với token endpoint |
| **Introspection caller authentication** | RS chứng minh có quyền gọi introspection endpoint | Khi RS hỏi AS về token | Credential của OAuth Client ban đầu |
| **Resource authorization** | RS quyết định chủ thể có quyền với đối tượng/operation | Sau xác minh access token | Chỉ có scope là đủ |

Ví dụ: **reporting-service** xác thực thành công bằng client_secret_post. AS vẫn có thể từ chối khi service xin scope **payments:execute** nhưng chỉ được phép **orders:read**.

Một client_secret của reporting-service **không phải** Bearer access token để gọi orders-api. **Refresh token cũng không phải** credential dùng tại Resource API dù Client còn giữ nó.

### 2.1. Client ID có phải bí mật không?

**client_id** là định danh đăng ký, thông thường không được coi là secret. Một attacker có thể biết client_id nhưng không vì thế có quyền xác thực thay cho confidential Client.

Với client_secret_post:

~~~text
client_id     -> xác định Client được đăng ký
client_secret -> bằng chứng bí mật mà Client phải bảo vệ
~~~

Gửi riêng client_id mà không có cơ chế xác thực thích hợp **không đủ để chứng minh Client confidential**.

### 2.2. Confidential và public Client

- **Confidential Client:** có khả năng giữ credential bí mật an toàn trong môi trường server-to-server hoặc môi trường bảo vệ tương đương; có thể được AS yêu cầu Client authentication.
- **Public Client:** ứng dụng browser hoặc mobile không thể duy trì một client_secret bí mật được tin cậy trước người sử dụng thiết bị hay mã chạy phía Client. Không nên coi secret nhúng trong ứng dụng là bằng chứng Client authentication đáng tin cậy.

**client_secret_post không biến public Client thành confidential Client** chỉ vì một chuỗi secret đã được thêm vào form body. Với authorization code flow cho public Client, cần **PKCE** và các kiểm soát tương ứng, không nhúng Client secret dùng chung vào bundle ứng dụng.

## 3. Vị trí của Post authentication trong luồng OAuth 2.0

Một sơ đồ cấp opaque token bằng client_credentials:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client
    participant A as Authorization Server
    participant S as Token State Store
    participant R as Resource Server
    C->>A: HTTPS POST /token với client_id + client_secret trong form body
    A->>A: Xác minh Client theo client_secret_post đã đăng ký
    A->>A: Kiểm tra grant, scope, resource/audience, TTL
    alt Client hoặc policy không hợp lệ
        A-->>C: OAuth error, không phát hành token
    else Được phép phát hành
        A->>S: Lưu opaque token reference và metadata
        S-->>A: Ghi trạng thái thành công
        A-->>C: access_token, token_type, expires_in
        C->>R: GET /orders + Authorization Bearer access_token
        R->>A: Introspection bằng credential của RS
        A-->>R: active, scope, aud, exp...
        R->>R: Kiểm tra audience, scope, expiry, quyền
        R-->>C: Kết quả API
    end
~~~

**Post authentication nằm ở đoạn Client → AS**, không phải đoạn Client → RS. Khi gọi orders-api, Client trình **access token** theo cơ chế được AS cấp, ví dụ Bearer; không gửi client_secret_post tới Resource API.

### 3.1. Tên endpoint và phạm vi hỗ trợ

Cùng một AS có thể có:

- **Token endpoint:** xử lý grant để cấp access token.
- **Introspection endpoint:** cho RS hoặc bên có quyền hỏi trạng thái token.
- **Revocation endpoint:** cho bên có quyền yêu cầu thu hồi token.
- **Authorization endpoint:** khởi tạo luồng xác thực/ủy quyền, không được đồng nhất với nơi gửi Client secret trong form.

**client_secret_post chỉ sử dụng tại endpoint nào AS thực sự hỗ trợ và cho phép**. Việc token endpoint hỗ trợ không tự động có nghĩa introspection hoặc revocation endpoint chấp nhận cùng thông tin đăng ký/cùng quyền.

## 4. Yêu cầu chuẩn của client_secret_post

[RFC 6749, mục 2.3.1](https://www.rfc-editor.org/rfc/rfc6749#section-2.3.1) mô tả xác thực Client bằng **Client Password**. OAuth 2.0 hỗ trợ **HTTP Basic authentication** và cũng cho phép AS hỗ trợ việc gửi **client_id, client_secret** trong request body.

Điểm quan trọng: **đặt Client credentials trong request body là cách không được khuyến nghị (NOT RECOMMENDED)** trong RFC 6749, và **nên giới hạn** cho những Client không thể sử dụng trực tiếp HTTP Basic hoặc một phương thức HTTP authentication dựa trên mật khẩu tương đương.

Điều đó không có nghĩa mọi request client_secret_post đều vi phạm chuẩn. Nó có nghĩa **không nên lựa chọn theo thói quen** khi phương thức bảo vệ phù hợp hơn đã sẵn có.

Các yêu cầu/giới hạn thực tế:

1. Request chứa credential phải dùng **TLS** và xác minh đúng endpoint AS.
2. Client credentials trong body phải nằm ở **HTTP request-body**, không đưa chúng vào **request URI/query string**.
3. Với grant tiêu chuẩn, request body của token endpoint dùng **application/x-www-form-urlencoded**.
4. Client không được sử dụng **hơn một phương thức Client authentication trong cùng request**.
5. AS phải xác thực Client và kiểm tra quyền dùng grant trước khi cấp token.
6. Cần giới hạn brute-force trên endpoint dùng mật khẩu Client.
7. Không log Client secret, authorization code, refresh token hoặc access token được cấp.

### 4.1. POST body không giống URL query

Đúng theo hình thức client_secret_post:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reporting-service&client_secret=REDACTED_EXAMPLE
~~~

Không an toàn và không đúng phương thức:

~~~http
POST /oauth2/token?client_id=reporting-service&client_secret=REDACTED_EXAMPLE HTTP/1.1
Host: auth.example.vn
~~~

Query string có thể đi vào log của proxy, API gateway, monitoring, lịch sử trình duyệt hoặc công cụ truy vết. **HTTPS không tự xóa thông tin nhạy cảm khỏi các log nội bộ**.

### 4.2. Body phải được form-encode đúng

Với form body, ký tự đặc biệt trong client_id, client_secret, scope hoặc resource phải được mã hóa đúng **application/x-www-form-urlencoded**. Không được tự nối chuỗi kiểu:

~~~python
# SAI: Không mã hóa dữ liệu; secret có '&' hoặc '=' có thể làm vỡ form.
body = "client_id=" + client_id + "&client_secret=" + client_secret
~~~

Nếu secret chứa dấu **&** và không được encode, parser có thể hiểu nhầm thành một tham số mới. Nên dùng OAuth client library hoặc form encoder chuẩn thay vì tự xây HTTP body.

### 4.3. Chỉ một phương thức xác thực trong một request

Không nên gửi đồng thời:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reporting-service&client_secret=REDACTED_EXAMPLE
~~~

Request này pha trộn **client_secret_basic** và **client_secret_post**. OAuth Client không được dùng hơn một phương thức Client authentication trong một request. AS cần có chính sách phát hiện/từ chối tình huống xác thực trùng hoặc mâu thuẫn thay vì chọn tùy tiện một credential.

## 5. So sánh client_secret_post với client_secret_basic

Cả hai đều có thể dùng **Client ID + Client secret**, nhưng vị trí truyền và điểm rủi ro khác nhau.

### 5.1. client_secret_post

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reporting-service&client_secret=REDACTED_EXAMPLE&scope=orders%3Aread
~~~

- Secret đi trong **body**.
- AS cần được cấu hình cho phép phương thức này với Client/endpoint.
- Middleware, tracing, APM hoặc error logging có thể ghi request body nếu cấu hình sai.
- Dễ bị nhầm với các tham số nghiệp vụ nếu framework không tách lớp xác thực.

### 5.2. client_secret_basic

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <BASE64_OF_FORM_ENCODED_CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
~~~

- Secret nằm trong **Authorization header**, theo HTTP Basic.
- **Base64 không phải mã hóa bảo mật**; TLS vẫn bắt buộc.
- Hệ thống logging/gateway nên tự động redaction Authorization header.
- RFC 6749 nêu Basic là cơ chế chuẩn cho Client Password; request body credentials không được khuyến nghị làm mặc định.

Khi sử dụng Basic theo RFC 6749, Client ID và Client secret được **form-encode theo quy tắc của OAuth trước khi tạo giá trị HTTP Basic**, nên dùng thư viện đúng chuẩn, nhất là với ký tự đặc biệt.

### 5.3. Bảng đối chiếu

| Tiêu chí | client_secret_post | client_secret_basic |
|---|---|---|
| Credential nằm ở đâu? | Form body | HTTP Authorization header |
| Cơ chế bí mật | Shared secret | Shared secret |
| Dùng TLS? | **Bắt buộc** | **Bắt buộc** |
| RFC 6749 khuyến nghị thế nào? | **NOT RECOMMENDED** so với cơ chế HTTP password authentication khi dùng được | Phương thức Client Password chuẩn được hỗ trợ |
| Rủi ro log chính | Body/form fields bị thu thập | Header Authorization bị thu thập |
| Phụ thuộc parser form? | Có, cho cả credential và grant | Chủ yếu form cho grant; HTTP auth cho credential |
| Hỗ trợ bởi AS? | Chỉ khi AS bật | Phụ thuộc AS và đăng ký Client |
| Tự giải quyết secret rotation? | Không | Không |
| Phù hợp public Client không có khả năng giữ secret? | **Không** | **Không** |
| Tự cho phép Client xin mọi scope? | Không | Không |

**Cả hai phương thức dùng shared secret**, nên đều có rủi ro khi secret bị sao chép hoặc lộ. Đổi từ body sang header không tự loại bỏ nhu cầu bảo vệ secret storage, xoay vòng credential và phân quyền Client.

## 6. So sánh với private_key_jwt và mTLS

Trong những hệ thống yêu cầu xác thực Client mạnh hoặc giảm phụ thuộc secret chia sẻ, có thể cân nhắc phương thức khác nếu AS hỗ trợ.

| Phương thức | Bằng chứng Client | Cơ chế nổi bật | Điểm vận hành |
|---|---|---|---|
| **client_secret_post** | Shared secret trong POST body | Tích hợp tương thích một số Client/AS | Secret manager, redaction body, hạn chế sử dụng |
| **client_secret_basic** | Shared secret trong HTTP Basic | Cách truyền dựa trên HTTP Authorization | Secret manager, redaction header, rotation |
| **private_key_jwt** | JWT Client assertion ký bằng private key | AS xác minh bằng public key đã đăng ký | Quản lý khóa, aud, exp, jti, replay protection |
| **mTLS Client authentication** | Chứng thư Client + private key tại TLS | Chứng minh sở hữu khóa ở kết nối TLS | Trust chain, Gateway termination, certificate rotation |
| **Một profile xác thực khác** | Phụ thuộc đăng ký và AS | Phải được chuẩn hóa trong hệ thống | Đánh giá threat model và khả năng tương thích |

### 6.1. private_key_jwt không phải client_secret_post

Request dùng signed client assertion có thể vẫn là **HTTP POST form-urlencoded**, nhưng phương thức xác thực là **private_key_jwt**, không phải client_secret_post:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=reporting-service&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<SIGNED_JWT>
~~~

Do đó, **“gửi POST”** không xác định **“dùng Post authentication”**. Phải xác định chính xác thông tin xác thực nằm ở đâu và AS đang dùng phương thức nào.

AS cần kiểm tra assertion theo profile, ví dụ chữ ký, thuật toán, issuer/subject, audience, thời gian, khóa đã đăng ký và chống replay. Không tin dữ liệu JWT chỉ vì đã Base64url-decode.

### 6.2. mTLS cũng có thể đi cùng HTTP POST

Với mTLS, Client trình chứng thư ở tầng TLS rồi gửi request POST xin token. **Client authentication nằm ở bằng chứng TLS**, không phải sự hiện diện của client_secret trong body.

Nếu TLS kết thúc tại API Gateway, AS phải chỉ tin identity context từ Gateway đã xác thực; không nhận header chứng thư do bên ngoài tự tạo.

### 6.3. mTLS để Client xác thực và mTLS-bound access token

Hai mục đích riêng:

- **mTLS Client authentication tại token endpoint:** xác minh ứng dụng đang xin token.
- **mTLS certificate-bound access token:** ràng buộc token được cấp với chứng thư mà Client phải trình tại Resource Server.

Dùng mTLS xác thực Client **không tự động** chứng minh RS đã kiểm tra sender constraint cho access token. Nếu token được ràng buộc, RS phải kiểm tra proof/chứng thư phù hợp.

## 7. Cấu hình phương thức xác thực Client tại AS

Một AS có thể công bố metadata về token endpoint, ví dụ theo [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414):

~~~json
{
  "issuer": "https://auth.example.vn",
  "token_endpoint": "https://auth.example.vn/oauth2/token",
  "introspection_endpoint": "https://auth.example.vn/oauth2/introspect",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "client_secret_post",
    "private_key_jwt"
  ]
}
~~~

Đây là **ví dụ minh họa**. Việc endpoint công bố hỗ trợ **client_secret_post** **không có nghĩa mọi Client đăng ký đều được phép** dùng phương thức đó.

Một chính sách đăng ký Client có thể yêu cầu:

~~~yaml
oauth_clients:
  legacy-reporting:
    client_auth_method: "client_secret_post"
    allowed_grants: ["client_credentials"]
    allowed_resources: ["orders-api"]
    allowed_scopes: ["orders:read:aggregate"]
    status: "active"

  payment-worker:
    client_auth_method: "private_key_jwt"
    allowed_grants: ["client_credentials"]
    allowed_resources: ["payments-api"]
    allowed_scopes: ["payments:execute"]
    status: "active"
~~~

**Cấu hình không thuộc schema chuẩn của một AS cụ thể**. Mục tiêu là thể hiện một Client được đăng ký với **phương thức authentication riêng** và **giới hạn grant/resource/scope riêng**.

### 7.1. Không chấp nhận fallback im lặng

Nếu Client đã đăng ký **private_key_jwt** nhưng gửi client_secret trong body, AS không nên tự chuyển sang client_secret_post chỉ vì biết Client ID. **Hạ cấp phương thức xác thực** có thể làm mất kiểm soát bảo mật theo chính sách.

Tương tự, nếu client_secret_post không còn được phép, Client phải cập nhật cấu hình đúng thay vì tự thử mọi phương thức cho tới khi có một cách thành công.

### 7.2. Secret là giá trị xác thực, không phải authorization scope

Đăng ký Client thường chứa **client_id, auth method, credential state, allowed grants, scopes, audiences và chính sách**. Secret đúng chỉ chứng minh Client trong phạm vi của phương thức đó. Nó không tự cấp scope **admin** hoặc token dành cho **mọi API**.

Nếu Client xin **payments:execute** nhưng chỉ được đăng ký **orders:read**, AS phải từ chối hoặc áp policy cấp tập quyền phù hợp **không vượt quyền**.

## 8. Kiểm tra đầy đủ tại token endpoint

Một pipeline nên tách **request parsing**, **Client authentication**, **grant validation**, **issuance policy** và **token persistence**.

~~~mermaid
flowchart TD
    A["HTTPS POST /oauth2/token"] --> B{"Body form-urlencoded hợp lệ?"}
    B -->|"Không"| X["OAuth error"]
    B -->|"Có"| C{"Client auth method được phép?"}
    C -->|"Không"| X
    C -->|"Có"| D["Xác thực client_id/client_secret từ body"]
    D --> E{"Credential đúng và Client active?"}
    E -->|"Không"| I["invalid_client"]
    E -->|"Có"| F{"Grant được phép, chứng cứ grant hợp lệ?"}
    F -->|"Không"| G["unauthorized_client/invalid_grant/..."]
    F -->|"Có"| H["Kiểm tra scope, audience/resource, TTL, policy"]
    H --> J{"Đủ quyền phát hành?"}
    J -->|"Không"| X
    J -->|"Có"| K["Sinh opaque token bằng CSPRNG"]
    K --> L["Lưu token state nhất quán"]
    L --> M{"Lưu thành công?"}
    M -->|"Không"| N["Không phát hành thành công"]
    M -->|"Có"| O["200 + access_token, token_type, expires_in"]
~~~

### 8.1. Kiểm tra cấu trúc request

- Chỉ chấp nhận HTTP method và Content-Type phù hợp.
- Giới hạn body, số tham số và thời gian xử lý.
- Chặn các trường trùng/nhập nhằng, đặc biệt **client_id, client_secret và grant_type**.
- Không tự nhận credential từ query string.
- Không tiếp nhận đồng thời nhiều Client authentication methods cho một request.
- Dùng parser có chuẩn form encoding, tránh lỗi decoding, double-encoding và Unicode/normalization không nhất quán.

### 8.2. Xác thực Client

AS phải:

1. Xác định Client từ **client_id**.
2. Xác minh Client còn **active**, không bị khóa hoặc thu hồi credential.
3. Kiểm tra **client_secret_post được đăng ký và được phép** tại endpoint.
4. So sánh secret theo cơ chế lưu/verifier an toàn; bảo vệ khỏi timing leak khi phù hợp.
5. Áp quota, rate limit và phát hiện tấn công credential stuffing/brute-force.
6. Không rò thông tin “Client ID tồn tại nhưng secret sai” cho bên không có quyền.

### 8.3. Kiểm tra grant

**client_credentials:** Client phải được phép dùng grant; Client được xác thực; cấp token cho quyền ứng dụng, không tự tạo user subject.

**authorization_code:** kiểm tra authorization code, Client binding, redirect URI ràng buộc, PKCE và single-use. **Client secret không thay PKCE** khi PKCE bắt buộc.

**refresh_token:** kiểm tra refresh token còn hiệu lực và ràng buộc đúng Client, scope không mở rộng, rotation/reuse detection theo policy. **Secret đúng không hồi sinh refresh token bị thu hồi**.

### 8.4. Kiểm tra chính sách opaque access token

Trước khi cấp token, AS phải xác định:

- **Scope** thực tế được cấp không vượt quyền Client/grant.
- **Audience** đúng Resource Server hoặc resource indicator đã được kiểm tra.
- **TTL / expiration** phù hợp rủi ro và chính sách.
- **Token class** thực sự là OAuth access token.
- **Sender constraint** nếu profile được bật, ví dụ DPoP/mTLS.
- **Token state** được lưu để Resource Server có thể introspect, thu hồi và đánh giá expiry.

Không trả 200 với token chưa được lưu tin cậy, vì RS có thể kiểm tra và thấy **inactive** ngay sau khi Client nhận token.

## 9. Ví dụ client_credentials qua client_secret_post

Giả sử:

~~~text
Client ID:            legacy-reporting
Authentication:       client_secret_post
Grant allowed:        client_credentials
Allowed audience:     orders-api
Allowed scope:        orders:read:aggregate
Token format:         opaque reference
TTL:                  5 phút (theo policy ví dụ)
~~~

### 9.1. Request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=legacy-reporting&client_secret=REDACTED_EXAMPLE&scope=orders%3Aread%3Aaggregate&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

**Đây là placeholder**, không phải secret để dùng thực tế. Trong môi trường production, dùng secret manager/OAuth library và gửi qua TLS; không dán secret vào file cấu hình công khai hoặc tập lệnh commit lên repository.

### 9.2. AS quyết định

AS xác minh:

- Client tồn tại, còn active và được phép dùng client_secret_post.
- Secret khớp credential hợp lệ đã đăng ký.
- Grant client_credentials được phép.
- Resource được ánh xạ thành audience **orders-api** theo registry.
- Scope **orders:read:aggregate** thuộc quyền Client tại orders-api.
- TTL 300 giây không vượt giới hạn policy.
- Opaque reference token có entropy mạnh; trạng thái đã được lưu thành công.

### 9.3. Response thành công

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "q8M2cL5pR7vX4sN9tK1y",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read:aggregate"
}
~~~

Các trường **access_token** và **token_type** thuộc phản hồi cấp token thành công theo OAuth 2.0; **expires_in** được khuyến nghị. AS trả **scope** theo quy tắc chuẩn khi scope cấp khác scope yêu cầu, và có thể công bố scope trong các trường hợp khác.

### 9.4. Client gọi Resource API

~~~http
GET /reports/orders/summary HTTP/1.1
Host: api.example.vn
Authorization: Bearer q8M2cL5pR7vX4sN9tK1y
~~~

Client **không** gửi **client_secret** tới Resource API. Resource Server xác minh opaque access token qua introspection và kiểm tra:

~~~json
{
  "active": true,
  "client_id": "legacy-reporting",
  "aud": ["orders-api"],
  "scope": "orders:read:aggregate",
  "exp": 1893489300
}
~~~

Lưu ý timestamp chỉ là ví dụ, không ràng buộc với “thời điểm hiện tại” của hệ thống thực tế. Resource Server còn phải kiểm tra trạng thái, audience, scope, thời hạn, token class và quyền dữ liệu; **Client authentication ở token endpoint không thay thế validation tại API**.

## 10. Authorization Code + PKCE với client_secret_post

Một **confidential Client** có người dùng tương tác có thể dùng authorization_code grant. Nếu đăng ký client_secret_post, request đổi code có thể là:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTH_CODE_SINGLE_USE&redirect_uri=https%3A%2F%2Fapp.example.vn%2Fcallback&code_verifier=PKCE_VERIFIER_PLACEHOLDER&client_id=confidential-web&client_secret=REDACTED_EXAMPLE
~~~

AS phải tách hai kiểm tra:

1. **Client authentication:** client_id + client_secret xác thực Client confidential.
2. **Authorization code grant:** code chưa hết hạn, chưa sử dụng, gắn đúng Client/redirect, code_verifier khớp PKCE challenge ban đầu và scope/audience không vượt ủy quyền.

### 10.1. Vì sao cả secret và PKCE cùng xuất hiện?

**Client secret** là bí mật đã đăng ký cho ứng dụng. **PKCE verifier** là giá trị do Client tạo riêng cho từng authorization request, dùng để ràng buộc **authorization code** với quá trình bắt đầu luồng.

Không coi:

~~~text
secret đúng -> code nào cũng đổi được
PKCE đúng   -> confidential Client không cần client authentication
~~~

Cả hai kết luận đều sai khi chính sách yêu cầu từng cơ chế tương ứng.

### 10.2. Public Client không nên sao chép mẫu này

Ứng dụng single-page app hoặc native app không nên nhúng một client_secret vào frontend/mobile rồi gửi bằng client_secret_post và tin rằng AS đã xác thực được ứng dụng. Secret nhúng có thể bị trích xuất.

Public Client dùng phương pháp đăng ký và yêu cầu bảo mật phù hợp, đặc biệt **PKCE** cho authorization_code flow. Chỉ dùng một cơ chế Client authentication chứng minh được bằng mật mã/bí mật được giữ an toàn khi AS và loại Client thực sự hỗ trợ.

## 11. Refresh token request với client_secret_post

Confidential Client có thể sử dụng refresh_token grant bằng phương thức đã đăng ký:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_PLACEHOLDER&client_id=confidential-web&client_secret=REDACTED_EXAMPLE
~~~

AS cần kiểm tra:

- Client authentication hợp lệ và đúng phương thức.
- Refresh token được phát hành cho **đúng Client**.
- Token chưa hết hạn, chưa bị revoke, không vi phạm rotation/replay rules.
- Grant và subject/client còn quyền theo policy.
- Access token mới không có scope/audience vượt quyền được ủy quyền.
- Refresh token rotation, nếu có, được thực hiện nhất quán.
- Sender constraint của token hoặc refresh token, nếu áp dụng, được kiểm tra theo profile.

### 11.1. Secret đúng không thay thế refresh token hợp lệ

Một Client bí mật đúng vẫn có thể gửi refresh token sai/hết hạn. AS phải từ chối bằng lỗi grant phù hợp. **Không cấp access token mới dựa riêng trên client_id + client_secret** nếu grant được yêu cầu là refresh_token nhưng refresh token không hợp lệ.

### 11.2. Secret có thể bị lộ độc lập với refresh token

Một kẻ tấn công có client_secret nhưng không có refresh token có thể dùng những grant mà Client được phép, ví dụ **client_credentials**, nếu chính sách cho phép. Bởi vậy credential của Client cần được bảo vệ và thu hồi nhanh khi lộ.

Nếu cả refresh token lẫn client_secret bị lộ, attacker có thể thử xin access token mới trong phạm vi của Client, tùy các ràng buộc bổ sung. Rotation, sender-constraint, grant binding và monitoring giúp giảm rủi ro nhưng không thay thế việc bảo vệ credential.

## 12. Vì sao client_secret_post có rủi ro vận hành?

### 12.1. Request body thường bị xử lý bởi nhiều lớp

~~~mermaid
flowchart LR
    C["Confidential Client"] -->|"HTTPS POST body chứa secret"| W["WAF / Reverse proxy"]
    W --> G["API Gateway"]
    G --> T["Token Endpoint"]
    T --> S["Client credential store"]
    T --> D["Opaque token store"]
    W -.-> L["HTTP access logs / traces"]
    G -.-> L
    T -.-> L
~~~

Các tầng có thể đọc request body cho mục đích phân tích/giám sát. Nếu log toàn bộ form để debug, **client_secret** có nguy cơ đi vào:

- Access log ở proxy/gateway.
- Tracing/observability/analytics.
- Error reporting và crash dump.
- Bộ lưu payload để replay/debug.
- Hệ thống support ticket hoặc snapshot.
- Hàng đợi nhận bản sao request do cấu hình sai.

**TLS bảo vệ dữ liệu trên đường truyền, không ngăn một endpoint hoặc proxy đã giải mã TLS ghi lại request body.**

### 12.2. Credential có thể bị chuyển nhầm tới endpoint khác

Nếu Client xây token endpoint URL từ dữ liệu không tin cậy, có thể gửi secret đến attacker:

~~~text
Cấu hình tin cậy:
https://auth.example.vn/oauth2/token

URL bị thay thế:
https://attacker.example/collect
~~~

Cần kiểm tra issuer/AS metadata từ nguồn tin cậy, xác minh TLS server identity, giới hạn redirect và SSRF phù hợp; không nhận endpoint URL từ API response/header của nguồn chưa được tin cậy.

### 12.3. Không lưu secret trong source code

Các cách chứa secret nguy hiểm:

~~~text
client_secret=MY_REAL_SECRET   # Không lưu trong repository.
{"client_secret":"MY_REAL_SECRET"}  # Không đưa vào tài liệu vận hành công khai.
docker build --build-arg CLIENT_SECRET=...  # Tránh đóng gói secret vào image/layer.
~~~

Nên dùng **secret manager** hoặc cơ chế phát hành runtime credential với quyền tối thiểu, mã hóa khi lưu, kiểm soát truy cập, audit và rotation. Không viết secret thật vào unit test fixture hoặc artifact CI.

### 12.4. Rate limiting và brute-force

client_secret_post dùng shared secret, nên AS cần:

- Chặn đoán credential theo **Client ID, IP/nguồn, tenant và phân tích rủi ro**.
- Cảnh báo tỷ lệ **invalid_client** tăng cao.
- Giới hạn body/request rate và số lần thử.
- Không trả lỗi quá chi tiết cho attacker, ví dụ “Client ID tồn tại, secret sai”.
- Không làm một Client bị khóa hàng loạt chỉ vì attacker biết client_id mà không có chính sách chống DoS hợp lý.

Việc sinh opaque access token đủ 256-bit entropy **không ngăn tấn công đoán Client secret**. Hai tài sản bảo mật khác nhau, cần kiểm soát riêng.

## 13. Phân biệt lỗi Client authentication và lỗi cấp token

Theo [RFC 6749, mục 5.2](https://www.rfc-editor.org/rfc/rfc6749#section-5.2), token endpoint có những OAuth error codes với ngữ nghĩa khác nhau.

| Error | Nguyên nhân phổ biến | Hướng xử lý |
|---|---|---|
| **invalid_client** | Client authentication thất bại, Client không nhận diện được hoặc phương thức auth không hợp lệ | Kiểm tra credential/registration/rotation, không vô hạn retry |
| **unauthorized_client** | Client xác thực được nhưng **không được dùng grant** | Sửa Client registration/policy |
| **invalid_grant** | Authorization code/refresh token không hợp lệ, hết hạn hoặc sai binding | Không dùng lại grant; xử lý luồng cấp mới hợp lệ |
| **invalid_request** | Request thiếu trường, trùng trường hoặc sai form | Sửa cấu trúc request |
| **unsupported_grant_type** | AS không hỗ trợ grant_type | Chọn grant được hỗ trợ |
| **invalid_scope** | Scope không hợp lệ hoặc vượt quyền | Xin đúng scope/đăng ký quyền |
| **invalid_target** | Resource/audience được đề nghị không hợp lệ theo extension liên quan | Chọn resource được phép, xử lý RFC 8707 |

**invalid_target** là lỗi liên quan phần mở rộng, chẳng hạn RFC 8707, không phải error mặc định của mọi token endpoint RFC 6749.

### 13.1. Lỗi invalid_client

Ví dụ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_client"}
~~~

RFC 6749 cho phép dùng **401 Unauthorized** trong trường hợp phù hợp; nếu Client đã thử xác thực qua **HTTP Authorization header**, AS phải dùng 401 với **WWW-Authenticate** tương ứng theo yêu cầu chuẩn. Đối với credential trong **POST body**, không nên tự giả định rằng mọi lỗi invalid_client bắt buộc phải là 401.

### 13.2. Client đúng nhưng grant không hợp lệ

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
~~~

Ví dụ Client secret hợp lệ nhưng authorization code đã dùng hoặc refresh token đã revoke. Không trả access token thành công chỉ vì đã qua Client authentication.

### 13.3. Phân biệt với Resource API trả 401

Một Resource API có thể trả:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
~~~

Đây thường là lỗi **access token** khi Client gọi Resource API, không nhất thiết lỗi Client secret tại token endpoint.

Ngược lại, RS khi gọi **introspection** có thể nhận 401 vì credential **của RS** bị sai; việc đó **không chứng minh access token của người dùng hết hạn**. Cần phân biệt rõ các nguồn lỗi để tránh vòng lặp refresh bất tận và áp fail closed.

## 14. Xác thực Client dùng Post ở introspection endpoint

Introspection endpoint theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) phải được bảo vệ để ngăn truy vấn trạng thái token trái phép. Một số AS có thể hỗ trợ credential trong **POST body** cho bên gọi introspection.

Ví dụ minh họa **nếu** AS hỗ trợ và đăng ký client_secret_post cho RS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

token=OPAQUE_ACCESS_TOKEN_TO_CHECK&token_type_hint=access_token&client_id=orders-api-introspection-client&client_secret=REDACTED_EXAMPLE
~~~

**Hai loại credential phải tách riêng:**

| Giá trị | Chủ thể sở hữu | Mục đích |
|---|---|---|
| **client_secret trong request introspection** | Resource Server hoặc thành phần được AS đăng ký | Xác thực **bên đang hỏi** |
| **token trong request introspection** | Giá trị access token do OAuth Client trình tới API | Kiểm tra **token đang được hỏi** |

Một Client secret dùng ở token endpoint để xin token **không mặc nhiên có quyền** gọi introspection. AS nên cấp danh tính/quyền introspection riêng theo RS/tenant/audience.

### 14.1. Tại sao một RS không nên introspect mọi token?

Nếu orders-api có credential hợp lệ, AS vẫn có thể chỉ cho phép orders-api xem token dành cho **orders-api**. Một token dành cho payments-api không nên lộ subject, scopes hoặc metadata thanh toán cho orders-api.

Bảo vệ introspection cần **cả authentication và authorization**: phương thức client_secret_post mới giải quyết phần nhận diện bên gọi, chưa thay policy giới hạn truy cập metadata.

### 14.2. Introspection có thể trả active=false

~~~json
{"active": false}
~~~

Kết quả này khác lỗi xác thực **client_secret_post** của RS. Đừng nhầm **401 của caller** với **200 + active=false** khi token được hỏi không hoạt động.

Nếu AS chưa xác minh được caller, không nên trả metadata để bên chưa có quyền dò trạng thái token.

## 15. Lưu trữ và xoay vòng Client secret

### 15.1. Nguyên tắc quản lý

- Cấp secret riêng theo **Client identity / security boundary**, không chia sẻ secret toàn hệ thống.
- Dùng secret đủ khó đoán, lấy từ CSPRNG và quản lý trong secret manager.
- Giới hạn thành phần/máy chủ được đọc secret.
- Không log secret, kể cả khi debug request body.
- Quản lý expiration, rotation và revocation của Client credential theo policy.
- Phân quyền để Client chỉ được dùng grant, scope, audience đã đăng ký.
- Có giám sát invalid_client, thay đổi credential và lượng token được cấp bất thường.

### 15.2. Luân chuyển không gián đoạn

Một quy trình rotation minh họa:

1. Tạo secret mới, lưu trong secret manager.
2. Nếu AS hỗ trợ, cho phép một giai đoạn chuyển tiếp giới hạn với hai phiên bản secret.
3. Cập nhật Client deployment và xác nhận mọi instance đã sử dụng secret mới.
4. Kiểm tra token request bằng phương thức đã đăng ký.
5. Thu hồi secret cũ, rà soát access log và metric.
6. Khi nghi lộ secret, ưu tiên vô hiệu hóa kịp thời và ứng cứu theo risk policy, kể cả khi có gián đoạn tạm thời.

Không nên hardcode secret vào image rồi cần build lại toàn hệ thống mới có thể rotate. Cũng không xoay secret mới ở AS nhưng để nhiều node Client vẫn dùng secret cũ mãi.

### 15.3. Secret của Client và access token có vòng đời khác nhau

**Client secret** là credential dùng **để xác thực ứng dụng tại AS**; **opaque access token** là credential do AS cấp **để truy cập RS**.

Thu hồi Client secret có thể ngăn Client xin token mới theo phương thức dùng secret ấy. Nhưng **các access token đã cấp trước đó không nhất thiết bị thu hồi ngay** trừ khi AS/chính sách thực hiện thêm hành động cần thiết. Nếu secret bị lộ, phải đánh giá và có thể revoke token/grant liên quan, không mặc định mọi token cũ đã tự mất hiệu lực.

## 16. Mã giả phía Client dùng form body an toàn

Đoạn mã minh họa cú pháp tạo request POST bằng thư viện HTTP Python. **Không chạy mã này với secret thật trong repository**; các lớp bảo vệ TLS, HTTP client, proxy và secret manager cần được cấu hình đúng.

~~~python
import requests

def request_client_credentials_token(secret_store):
    client_id = "legacy-reporting"
    client_secret = secret_store.read("oauth/legacy-reporting/client-secret")

    # Luôn sử dụng endpoint AS đã được cấu hình tin cậy.
    token_url = "https://auth.example.vn/oauth2/token"

    response = requests.post(
        token_url,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "orders:read:aggregate",
            "resource": "https://api.example.vn/orders",
        },
        headers={"Accept": "application/json"},
        timeout=5,
        allow_redirects=False,
    )

    # Thư viện form-encode data, không tự nối client_secret vào URL.
    # TLS verification mặc định bật trong requests nếu không bị tắt.
    if response.status_code != 200:
        # Ghi mã lỗi an toàn; không log body/request chứa secret.
        raise RuntimeError("token request failed")

    payload = response.json()
    access_token = payload.get("access_token")
    token_type = payload.get("token_type")

    if not access_token or not isinstance(access_token, str):
        raise RuntimeError("invalid token response")
    if not isinstance(token_type, str) or token_type.lower() != "bearer":
        raise RuntimeError("unsupported token type")

    return access_token, payload.get("expires_in")
~~~

**Giới hạn của ví dụ:**

- Đây là mã minh họa API HTTP; chưa có refresh retry policy, chống log ở HTTP hooks và xử lý toàn diện JSON schema.
- Không dùng **verify=False**, không tự theo redirect sang endpoint do attacker kiểm soát.
- Secret trong biến runtime vẫn là tài sản nhạy cảm; bảo vệ memory dump/trace khi có thể.
- Không đưa client_secret vào query hoặc thông báo lỗi gửi tới Client không đáng tin.
- Nếu có OAuth library hỗ trợ Client authentication được đăng ký, nên ưu tiên thư viện đó thay vì tự hiện thực từng chi tiết giao thức.

### 16.1. Những điều cần kiểm tra ở Client

~~~text
[ ] URL token endpoint lấy từ issuer/metadata tin cậy
[ ] TLS và server certificate được xác minh
[ ] client_secret lấy từ secret manager
[ ] Chỉ dùng client_secret_post nếu được AS đăng ký/cho phép
[ ] Form encoding đúng cho mọi giá trị
[ ] Không có Authorization Basic đồng thời
[ ] Không log secret, code, refresh/access token
[ ] Timeout và retry có giới hạn
[ ] Xử lý invalid_client khác invalid_grant
[ ] Token_type được hiểu đúng trước khi gọi RS
~~~

## 17. Mã giả Authorization Server xác thực client_secret_post

Đoạn pseudocode chỉ làm rõ thứ tự kiểm tra, **không thay thế thư viện OAuth production**.

~~~python
def handle_token_request(request, now):
    if request.method != "POST":
        return http_error(405)

    if not request_is_https_on_trusted_entrypoint(request):
        return oauth_error("invalid_request")

    form = parse_form_with_size_and_duplicate_limits(request)
    if not form.valid or not form.has("grant_type"):
        return oauth_error("invalid_request")

    # Một request không được pha hai phương thức Client authentication.
    if form.has("client_secret") and has_http_basic_client_auth(request):
        return oauth_error("invalid_request")

    # Client ID đơn độc không phải bằng chứng xác thực.
    if not form.has("client_id") or not form.has("client_secret"):
        return oauth_error("invalid_client")

    client_id = form.get("client_id")
    candidate_secret = form.get("client_secret")

    registered = client_registry.find(client_id)
    if registered is None or not registered.active:
        return oauth_error("invalid_client")

    if registered.auth_method != "client_secret_post":
        return oauth_error("invalid_client")

    # Sử dụng verifier an toàn và chống timing leakage khi phù hợp.
    if not verify_registered_secret(registered, candidate_secret):
        return oauth_error("invalid_client")

    if form.get("grant_type") not in registered.allowed_grants:
        return oauth_error("unauthorized_client")

    grant = validate_oauth_grant(form, registered, now)
    if grant is None:
        return oauth_error("invalid_grant")

    scopes, audience = authorize_requested_permissions(
        client=registered, grant=grant,
        requested_scope=form.get("scope"),
        requested_resource=form.get("resource"),
    )
    if not scopes or not audience:
        return oauth_error("invalid_scope")

    ttl = choose_ttl(registered, grant, scopes, audience)
    opaque_token = secure_random_reference_token(entropy_bits=256)
    token_record = build_token_state(
        token=opaque_token,
        client=registered,
        grant=grant,
        scopes=scopes,
        audience=audience,
        expires_at=now + ttl,
    )

    persist_atomically(token_record, grant)
    return oauth_success(
        access_token=opaque_token,
        token_type="Bearer",
        expires_in=ttl,
        scope=scopes,
        no_store=True,
    )
~~~

**Lưu ý quan trọng:**

- Xác thực và grant validation còn nhiều trường hợp: public Clients, authorization_code/PKCE, refresh rotation, token exchange, sender binding; ví dụ chỉ minh họa **một confidential Client đã đăng ký client_secret_post**.
- **form.has("client_secret")** chưa đủ xác định mọi kiểu Client authentication; AS phải phân loại phương thức đã đăng ký và chặn nhiều phương thức tương ứng.
- **verify_registered_secret** phải bảo vệ credential storage; không làm phép so sánh chuỗi thường không phù hợp với yêu cầu bảo mật.
- Lỗi **invalid_scope** trong ví dụ là đơn giản hóa; nếu resource không hợp lệ theo RFC 8707 có thể cần lỗi **invalid_target** phù hợp.
- Grant không hợp lệ không luôn trả cùng một error code; validator thực tế cần phân biệt lỗi theo chuẩn.
- **persist_atomically** phải bảo vệ code single-use, rotation và uniqueness khi grant liên quan; không trả thành công nếu lưu trạng thái token thất bại.
- Opaque token không cần chứa client_secret, scope, aud trong chuỗi; metadata được lưu và RS kiểm tra qua introspection.

## 18. Khi sử dụng opaque token tại Resource Server

Một Client đã nhận access token sẽ gọi API:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Không cần và không nên mang Client secret đến API. RS có thể gọi:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <ORDERS_API_INTROSPECTION_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

AS xác thực **bên gọi introspection** độc lập. Một phản hồi:

~~~json
{
  "active": true,
  "client_id": "legacy-reporting",
  "aud": ["orders-api"],
  "scope": "orders:read:aggregate",
  "exp": 1893489300
}
~~~

RS cần kiểm tra:

1. Phản hồi đến từ AS tin cậy và đúng ngữ cảnh.
2. **active=true**.
3. Đúng loại **access token** theo hợp đồng.
4. **audience** khớp API hiện tại.
5. **scope** đủ cho operation.
6. **exp** chưa tới hạn theo policy.
7. Sender constraint nếu token có ràng buộc.
8. Quyền ở mức tài nguyên/bản ghi.

**Một Client secret đúng ở token endpoint không thể thay thế bất kỳ bước nào trong các kiểm tra này.**

### 18.1. Cache introspection không làm token sống lâu hơn

Nếu RS cache metadata:

~~~text
positive_cache_ttl <= min(
    resource_server_cache_policy,
    exp - now - safety_margin
)
~~~

Lúc cache hit vẫn phải kiểm tra hạn và quyền. Nếu token bị revoke trước exp, cache active=true có thể còn cũ cho đến khi hết TTL hoặc có invalidation. Client authentication ở token endpoint **không giải quyết độ trễ revocation**; cần thiết kế giới hạn TTL riêng.

### 18.2. AS introspection không sẵn sàng

Nếu RS không có cache hợp lệ và introspection timeout/5xx, RS phải **fail closed**, không cho phép token chỉ vì Client từng dùng client_secret_post thành công khi xin token.

Lỗi hạ tầng introspection có thể được trả bằng **503** phù hợp, không mặc định chuyển thành 401 invalid_token khiến Client refresh liên tục.

## 19. Những lỗi triển khai Post authentication phổ biến

| Lỗi | Hậu quả | Phòng vệ |
|---|---|---|
| **Coi HTTP POST là authentication** | Client chưa chứng minh danh tính nhưng được cấp token | Kiểm tra auth method và credential |
| **Chỉ có client_id** | Giả danh confidential Client | Yêu cầu phương thức xác thực đã đăng ký |
| **Nhúng secret vào SPA/mobile** | Secret dễ bị trích xuất | Dùng public Client + PKCE hoặc mô hình backend phù hợp |
| **Gửi secret trong query** | Credential bị log/rò rỉ | Chỉ truyền body/header theo phương thức cho phép, TLS |
| **Log nguyên request body** | Secret rơi vào APM/log | Redact và không thu thập credential |
| **Dùng secret trong file source** | Lộ qua Git, build artifact | Secret manager, rotation |
| **Gửi đồng thời Basic và POST secret** | Auth method ambiguity | Chỉ một phương thức, từ chối request mâu thuẫn |
| **Tự động fallback từ private_key_jwt** | Hạ cấp mức xác thực | Khóa chặt phương thức đăng ký |
| **Bỏ kiểm tra grant/scope/audience sau auth** | Client được cấp token quá quyền | Policy độc lập sau authentication |
| **Coi PKCE là secret hoặc ngược lại** | Bảo vệ authorization code sai | Kiểm tra cả hai theo flow |
| **Dùng Client secret để gọi Resource API** | Rò credential, sai mô hình | Chỉ gửi access token đúng type |
| **Dùng credential token endpoint cho introspection tùy ý** | Rò metadata và vượt quyền | Phân quyền introspection caller riêng |
| **AS trả token trước khi lưu trạng thái** | RS không introspect được token mới | Commit state trước response |
| **Secret rotation không đồng bộ** | invalid_client hàng loạt | Giai đoạn chuyển tiếp, rollout và giám sát |
| **Coi timeout AS là invalid_grant** | Retry sai, mất ổn định | Phân biệt hạ tầng với từ chối cấp quyền |
| **Bỏ TLS verification** | Gửi secret đến endpoint giả | Xác minh issuer, TLS và endpoint |
| **Cache scope/audience sai ngữ cảnh** | Token dùng sai API | Cache key đúng token, issuer, RS, policy |
| **Coi secret bị revoke thì token cũ tự revoke** | Access token có thể còn dùng được | Kiểm tra token state và thực hiện revocation nếu cần |

## 20. Bộ kiểm thử client_secret_post

| Tình huống | Kết quả mong đợi |
|---|---|
| Client đăng ký client_secret_post, secret đúng, grant được phép | Qua authentication; xét grant/policy tiếp |
| Secret sai | **invalid_client**, không cấp token |
| Client ID không tồn tại | Không tiết lộ thông tin Client, không cấp token |
| Client bị khóa | Từ chối |
| Client đăng ký client_secret_basic nhưng gửi body secret | Không hạ cấp, từ chối theo policy |
| Client dùng private_key_jwt nhưng tự fallback POST secret | Từ chối |
| Request có Basic và POST secret | Từ chối vì pha nhiều auth methods |
| Thiếu client_secret cho confidential Client phải auth | Từ chối |
| Chỉ truyền client_id | Không được coi đã xác thực |
| Secret chứa dấu & hoặc = | Form encoding đúng; xác thực theo giá trị gốc |
| Duplicate client_secret hoặc client_id | Từ chối input nhập nhằng |
| Đưa secret vào query string | Không chấp nhận phương thức không phù hợp |
| HTTP không TLS | Chặn request có credential |
| TLS certificate của AS sai | Client không gửi credential |
| Redirect sang host lạ | Không gửi secret sang đích |
| Body vượt giới hạn | Từ chối an toàn, không tạo tải quá mức |
| Rate brute-force secret cao | Quota, audit, alert |
| Valid Client nhưng grant bị cấm | **unauthorized_client** |
| Authorization code đã dùng | **invalid_grant** |
| PKCE verifier sai | Không đổi code |
| Refresh token thuộc Client khác | Từ chối |
| Refresh token bị revoke/reuse | Từ chối theo grant/rotation policy |
| Client xin scope ngoài quyền | Không cấp scope vượt quyền |
| Client xin audience/resource ngoài quyền | Không cấp token trái policy |
| Client Credentials không có user | Không tự gán subject giả |
| Token store không ghi được | Không trả 200 với opaque token chưa lưu |
| Access token cấp xong RS introspect ngay | AS trả trạng thái tin cậy phù hợp |
| Access token bị revoke trước exp | Introspection mới trả inactive |
| Resource API nhận Client secret thay access token | Từ chối |
| RS nhận token sai audience | Từ chối |
| RS nhận token thiếu scope | Từ chối thao tác |
| RS introspection caller auth sai | Không đánh đồng với access token hết hạn |
| RS introspection timeout, không có cache hợp lệ | Fail closed |
| Secret rotation triển khai nhiều node | Không gián đoạn ngoài policy, secret cũ được thu hồi đúng lúc |
| APM/gateway request logging | Không xuất hiện raw client_secret/access token |
| Token mới sau refresh | Có metadata, scope, audience, exp riêng và đúng |

### 20.1. Kiểm thử integration cần đi qua những bước nào?

~~~text
Client đăng ký auth method
    -> lưu Client secret an toàn
    -> POST token endpoint với form body
    -> AS kiểm tra credential + grant
    -> AS lưu opaque token state
    -> Client dùng access token gọi Resource API
    -> RS introspection
    -> AS xác nhận active/exp/scope/audience
    -> RS cấp hoặc từ chối quyền theo tài nguyên
~~~

Nếu chỉ kiểm thử một hàm so sánh secret, rất dễ bỏ sót lỗi **Client được phép xin token sai audience**, credential bị ghi log hoặc RS cho phép token không đúng scope.

## 21. Checklist triển khai Post authentication

- [ ] Xác định rõ **Post authentication = client_secret_post** trong ngữ cảnh Client authentication.
- [ ] Không coi HTTP POST là bằng chứng xác thực Client.
- [ ] Chỉ bật client_secret_post khi AS/Client đăng ký cho phép và đã đánh giá rủi ro.
- [ ] Biết RFC 6749 **không khuyến nghị** request-body credentials khi có cách HTTP auth phù hợp.
- [ ] Client là confidential Client có khả năng giữ secret thật sự; không nhúng vào browser/mobile.
- [ ] Luôn dùng TLS và xác minh đúng issuer/token endpoint.
- [ ] Gửi client_id/client_secret trong **form body**, không query string.
- [ ] Mã hóa form-urlencoded chuẩn, không tự nối chuỗi chứa secret.
- [ ] Chỉ một Client authentication method trong mỗi request.
- [ ] AS kiểm tra phương thức đăng ký; không fallback/hạ cấp im lặng.
- [ ] AS xác minh credential, trạng thái Client, quota và chống đoán secret.
- [ ] AS kiểm tra grant, authorization code/PKCE hoặc refresh token độc lập.
- [ ] AS cấp scope và audience không vượt quyền, chọn TTL phù hợp rủi ro.
- [ ] AS sinh opaque token bằng CSPRNG và lưu trạng thái trước response thành công.
- [ ] Client secret nằm trong secret manager, có rotation, revocation và quyền truy cập tối thiểu.
- [ ] Proxy/WAF/APM/trace/log không ghi client_secret, code, access/refresh token.
- [ ] Phân biệt **invalid_client**, **unauthorized_client**, **invalid_grant**, **invalid_scope** và lỗi hạ tầng.
- [ ] RS không nhận Client secret thay access token; vẫn introspect và kiểm tra token.
- [ ] Nếu dùng client_secret_post cho introspection, credential/quyền của RS phải tách khỏi Client xin token.
- [ ] Cache introspection giới hạn bởi exp và ngân sách thu hồi, có khóa ngữ cảnh phù hợp.
- [ ] AS outage không làm RS tự chấp nhận token chưa được xác minh.
- [ ] Có test secret chứa ký tự đặc biệt, duplicate form fields, downgrade, rotation và token state consistency.

## 22. Câu hỏi ôn tập

1. Trong OAuth 2.0, **Post authentication** đang nói về phương thức nào?
2. Vì sao một request POST đến token endpoint chưa chứng minh Client được xác thực?
3. Những tham số nào làm nên cơ chế client_secret_post và chúng nằm ở đâu?
4. RFC 6749 đánh giá như thế nào về việc gửi Client credentials trong request body?
5. client_secret_post khác client_secret_basic ở vị trí truyền credential và rủi ro log như thế nào?
6. Base64 của Basic có thay thế TLS không? Vì sao?
7. Vì sao Client không nên dùng đồng thời Basic và body secret?
8. Tại sao public Client có client_id/secret nhúng trong SPA vẫn không trở thành confidential?
9. PKCE bảo vệ điều gì mà Client secret không thay thế được trong Authorization Code flow?
10. Client authentication thành công có đồng nghĩa được cấp scope **payments:execute** không?
11. Vì sao AS phải kiểm tra audience và lưu metadata opaque token trước khi trả thành công?
12. Khi Client đổi refresh token, secret đúng có khiến refresh token đã revoke hợp lệ lại không?
13. Tại sao mTLS/private_key_jwt vẫn có thể đi qua HTTP POST nhưng không phải client_secret_post?
14. Những tầng nào có nguy cơ ghi lại Client secret trong request body?
15. Nếu secret bị thu hồi, các access token đã cấp trước đó có nhất thiết lập tức inactive không?
16. Khi RS gọi introspection, vì sao credential của RS khác với credential của OAuth Client?
17. 401 từ introspection có chứng minh access token Client hết hạn không?
18. Khi token store lỗi mà Client authentication đúng, AS có nên trả token thành công không?
19. Vì sao TTL cache introspection không được vượt quá thời gian còn lại của opaque token?
20. Những test nào giúp phát hiện một AS đang chấp nhận client_secret_post trái phương thức đã đăng ký?

**Ghi nhớ:** **client_secret_post** là một phương thức **Client authentication** dùng **client_id và client_secret trong HTTP POST form body**. Theo RFC 6749, cách gửi credential này **không được khuyến nghị làm mặc định** khi Client có thể dùng HTTP Basic hoặc phương thức phù hợp khác. Nó chỉ chứng minh danh tính Client trong phạm vi đăng ký; AS vẫn phải xác minh **grant, scope, audience, TTL** và lưu trạng thái opaque token. Khi Client dùng access token tại Resource API, RS **không tin Client secret** mà xác minh qua introspection và kiểm tra **active, audience, scope, expiration, thu hồi và quyền tài nguyên**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — OAuth 2.0 Authorization Framework, mục 2.3.1](https://www.rfc-editor.org/rfc/rfc6749#section-2.3.1): HTTP Basic và Client Password trong request body.
- [RFC 6749 — OAuth 2.0, mục 3.2.1](https://www.rfc-editor.org/rfc/rfc6749#section-3.2.1): Client authentication tại token endpoint.
- [RFC 6749 — OAuth 2.0, mục 5.2](https://www.rfc-editor.org/rfc/rfc6749#section-5.2): OAuth token endpoint error responses.
- [RFC 8414 — Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): token_endpoint_auth_methods_supported và khám phá AS.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE và bảo vệ authorization code.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác thực caller và metadata access token opaque.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc resource/audience.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication](https://www.rfc-editor.org/rfc/rfc7523): JWT client assertion.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS Client authentication.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): access token ràng buộc khóa người gửi.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các thực hành bảo mật OAuth hiện đại.
