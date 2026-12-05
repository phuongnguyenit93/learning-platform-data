# DPoP-bound token: ràng buộc opaque access token với khóa người gửi

> **Chương:** Token binding  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu cơ chế **Demonstrating Proof of Possession (DPoP)** theo RFC 9449 để tạo **sender-constrained OAuth access token**; phân biệt với **Bearer token**, **Client authentication**, **PKCE** và **mTLS**. Nắm được cách Authorization Server (AS) ràng buộc **opaque access token** với public key, cách Resource Server (RS) xác minh DPoP proof, chữ ký, **cnf.jkt, htm, htu, iat, jti, ath, nonce**, cách chống replay, giới hạn scope/audience/expiration, xử lý introspection, caching, khóa bị lộ, retry, API Gateway và vận hành an toàn.

## 1. DPoP-bound token là gì?

**DPoP-bound access token** là OAuth access token được **ràng buộc với một khóa mật mã của Client**. Muốn sử dụng token, bên gọi không chỉ trình giá trị access token mà còn phải gửi **DPoP proof**: một JWT ngắn hạn được **ký bằng private key tương ứng với public key đã được Authorization Server dùng để ràng buộc token**.

DPoP được định nghĩa trong [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449).

Hãy so sánh:

~~~text
Bearer token:
  Ai lấy được chuỗi token còn hiệu lực
  -> có thể thử trình nó tới đúng API, trong giới hạn quyền.

DPoP-bound token:
  Có chuỗi token + không có private key tương ứng
  -> không thể tự tạo DPoP proof hợp lệ cho request mới.

  Có chuỗi token + private key tương ứng
  -> có thể tạo proof và thử gọi API theo quyền được cấp.
~~~

Cơ chế này thường được gọi là **sender constraining** hoặc **proof-of-possession (PoP)**. Mục tiêu chính là **giảm giá trị của access token bị đánh cắp độc lập với khóa riêng**.

### 1.1. DPoP-bound token có phải JWT không?

**Không nhất thiết.** Hai đối tượng khác nhau:

- **Access token:** có thể là **opaque reference token** hoặc có cấu trúc khác theo profile AS.
- **DPoP proof:** là **JWT có chữ ký bất đối xứng**, mang metadata về HTTP request và khóa của Client.

Ví dụ:

~~~text
Access token:
  "dG9rZW4tcmFuZG9tLXN0cmluZw..."
  -> opaque, RS không đọc được claims từ chuỗi.

DPoP proof:
  <JWT_HEADER>.<JWT_PAYLOAD>.<JWT_SIGNATURE>
  -> JWT được Client ký bằng private key.

Authorization request tại RS:
  Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
  DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

Dù access token là opaque, AS có thể lưu thông tin ràng buộc **cnf.jkt** trong kho trạng thái và trả metadata tương ứng cho RS qua introspection.

### 1.2. DPoP giải quyết vấn đề gì?

DPoP làm giảm rủi ro khi:

- Access token lộ qua access log, tracing, debug dump hoặc một nơi chỉ giữ token.
- Token bị sao chép từ một service và được thử sử dụng ở thiết bị khác.
- Token bị chuyển tới một endpoint không đáng tin rồi attacker muốn trình lại vào API thật.
- Một proof cũ bị phát lại trong thời gian còn được chấp nhận, nếu RS có **jti replay detection** hiệu quả.

DPoP **không tự khắc phục**:

- Private key của Client bị đánh cắp cùng access token.
- Mã độc đang chạy trong Client và có thể yêu cầu ký request.
- API cho phép scope/audience sai hoặc lỗi kiểm tra quyền trên từng tài nguyên.
- OAuth Client bị cấp quyền quá rộng.
- Request nghiệp vụ bị thực thi nhiều lần dù mỗi lần có DPoP proof khác nhau.

**Kết luận:** DPoP bổ sung điều kiện sở hữu khóa, **không thay thế toàn bộ bảo mật OAuth 2.0**.

## 2. Vì sao Bearer token cần được ràng buộc?

Một Bearer access token có tính chất: **quyền sử dụng gắn với việc sở hữu chuỗi token**.

Ví dụ:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Dù hệ thống dùng TLS, nếu token đã bị lộ tại endpoint hoặc log, attacker có thể thiết lập một kết nối HTTPS mới và thử gửi token trên. AS có thể phát hiện thu hồi khi RS introspect, nhưng token vẫn có cửa sổ hiệu lực trước khi bị revoke/expire.

Với token DPoP-bound, request cần thêm proof:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: DPoP <OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_DPOP_PROOF_JWT>
~~~

RS không chỉ hỏi **“token này active không?”**, mà còn hỏi **“proof này được ký bởi khóa nào, khóa đó có đúng khóa đã ràng buộc token không, và proof có đúng request hiện tại không?”**

### 2.1. Bốn lớp bảo vệ độc lập

| Lớp | Điều kiểm soát | Ví dụ |
|---|---|---|
| **Token entropy** | Chống đoán token chưa biết | Chuỗi opaque sinh từ CSPRNG |
| **TLS** | Bảo vệ dữ liệu trên kết nối | HTTPS Client–AS, Client–RS, RS–AS |
| **DPoP** | Chứng minh sở hữu private key và gắn proof với request/token | Chữ ký proof + cnf.jkt |
| **OAuth authorization** | Xác định token có quyền làm gì và ở đâu | active, exp, scope, aud, subject/tenant |

Không được dùng **DPoP đúng** làm bằng chứng token có scope hợp lệ. Ngược lại, một token đúng scope vẫn phải bị từ chối khi DPoP proof bắt buộc nhưng thiếu hoặc sai.

### 2.2. DPoP khác “mã hóa access token”

DPoP **không mã hóa** chuỗi access token để RS đọc. Nó ràng buộc token với một public key và yêu cầu proof ký.

Một hệ thống có thể lưu:

~~~yaml
opaque_token_record:
  lookup_digest: "<PROTECTED_TOKEN_DIGEST>"
  token_class: "access_token"
  client_id: "order-mobile"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  status: "active"
  expires_at: "2030-01-01T09:15:00Z"
  confirmation:
    jkt: "<PUBLIC_JWK_THUMBPRINT>"
~~~

Đây là **schema nội bộ minh họa**, không phải schema RFC bắt buộc. Token vẫn là opaque; metadata được kiểm tra tại AS/RS.

## 3. Các thành phần và ranh giới tin cậy

~~~mermaid
flowchart LR
    C["OAuth Client\nPrivate key + access token"] -->|"HTTPS POST + DPoP proof"| A["Authorization Server"]
    A -->|"Opaque token gắn jkt"| S[("Token state store")]
    A -->|"token_type=DPoP\nopaque access_token"| C
    C -->|"HTTPS Authorization: DPoP + proof"| R["Resource Server"]
    R -->|"HTTPS introspection + xác thực RS"| A
    A -->|"active / cnf.jkt / aud / scope / exp"| R
    R -->|"Kiểm tra signature, key, htm, htu, iat, jti, ath"| P[("Replay state")]
~~~

**OAuth Client:**

- Sinh và lưu **private key** an toàn.
- Đưa **public key** vào DPoP proof tại AS.
- Tạo proof riêng cho request đến RS, có ràng buộc token.
- Quản lý token, hạn dùng, nonce, retry và khóa theo policy.

**Authorization Server:**

- Xác minh proof khi Client xin token.
- Thực hiện OAuth grant/Client authentication theo yêu cầu độc lập.
- Gắn **thumbprint public key** vào access token state.
- Công bố **token_type: DPoP** khi phát hành DPoP-bound token.
- Bảo vệ quyền truy vấn introspection và cung cấp metadata ràng buộc theo hợp đồng.

**Resource Server:**

- Xác minh access token qua AS/nguồn tin cậy.
- Xác minh proof JWT và ràng buộc khóa.
- Kiểm tra method, target URI, độ mới, jti, ath, nonce khi áp dụng.
- Kiểm tra scope, audience, expiration, tenant và phân quyền thao tác.
- Không tự hạ cấp sender-constrained token thành Bearer.

**Replay state:**

- Theo dõi proof jti đã được chấp nhận.
- Cần atomic write và mức nhất quán phù hợp nhiều RS instances.
- Có thời hạn lưu riêng theo proof acceptance window.

### 3.1. Ba loại credential cần tách

| Giá trị | Nơi sử dụng | Chứng minh điều gì? |
|---|---|---|
| **Client secret/private_key_jwt/mTLS Client auth** | AS token endpoint | Danh tính OAuth Client, nếu Client cần authentication |
| **Access token** | RS | Quyền truy cập được AS cấp |
| **DPoP proof** | AS và/hoặc RS | Bên gọi có private key tương ứng public key của proof và request context |

**DPoP không thay thế Client authentication** cho confidential Client khi AS yêu cầu. Một DPoP public key do bất kỳ Client nào tự tạo ra không mặc nhiên là danh tính Client đã đăng ký.

## 4. Luồng cấp DPoP-bound opaque access token

Giả sử Client cần access token cho **orders-api**, scope **orders:read**.

### 4.1. Tạo key pair

Client tạo cặp khóa ký bất đối xứng, ví dụ **EC P-256** tương ứng thuật toán **ES256**, theo thuật toán được AS hỗ trợ.

~~~text
Private key:
  Giữ kín ở Client, không gửi tới AS/RS.

Public JWK:
  Kích thước/thuộc tính khóa công khai cho phép AS/RS xác minh chữ ký.

Public JWK thumbprint:
  jkt = BASE64URL(SHA256(CANONICAL_PUBLIC_JWK_MEMBERS))
~~~

Việc tính **JWK thumbprint** tuân theo [RFC 7638](https://www.rfc-editor.org/rfc/rfc7638), không đơn giản hash toàn bộ JSON string với thứ tự thuộc tính tùy ý.

### 4.2. Gửi proof tại token endpoint

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Accept: application/json
DPoP: <SIGNED_PROOF_FOR_TOKEN_ENDPOINT>

grant_type=authorization_code&code=AUTH_CODE_PLACEHOLDER&redirect_uri=https%3A%2F%2Fapp.example.vn%2Fcallback&code_verifier=PKCE_VERIFIER
~~~

Đây là ví dụ public Client với Authorization Code + PKCE. Nếu Client là confidential Client, **Client authentication** theo phương thức được đăng ký vẫn phải được thực hiện.

DPoP proof tại token endpoint phải được ký bởi private key của Client và mô tả **POST** tới đúng **token endpoint URI**, cùng các trường thời gian/chống replay và nonce nếu AS yêu cầu.

### 4.3. AS xác minh và phát hành

AS thực hiện các nhóm kiểm tra:

1. HTTPS và token endpoint đáng tin cậy.
2. OAuth grant, PKCE và Client authentication khi cần.
3. DPoP proof header/payload/chữ ký/khóa công khai.
4. **htm**, **htu**, **iat**, **jti**, nonce khi áp dụng.
5. Replay detection đối với proof đã dùng.
6. Phân quyền scope, audience/resource, TTL, policy.
7. Gắn **jkt** tính từ public key của proof vào trạng thái access token.
8. Lưu opaque token state đủ nhất quán trước khi trả thành công.

Phản hồi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "OPAQUE_DPOP_ACCESS_TOKEN_EXAMPLE",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**token_type: DPoP** thể hiện access token phải được sử dụng theo cơ chế DPoP, không phải Bearer thông thường.

### 4.4. Sơ đồ trình tự

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token state
    participant R as Resource Server
    C->>C: Sinh key pair và proof ký cho POST /token
    C->>A: HTTPS POST /token + DPoP proof + grant
    A->>A: Kiểm tra grant, Client auth, proof, jti
    A->>A: Tính public JWK thumbprint jkt
    A->>S: Lưu opaque AT, exp, scope, aud, cnf.jkt
    S-->>A: Commit
    A-->>C: access_token, token_type=DPoP, expires_in
    C->>C: Tạo proof mới cho GET /orders, có ath
    C->>R: Authorization DPoP + DPoP proof
    R->>A: Introspection opaque AT
    A-->>R: active, exp, scope, aud, cnf.jkt
    R->>R: Verify proof signature, jkt, htm, htu, ath, iat, jti
    R-->>C: API response nếu quyền hợp lệ
~~~

**Cơ chế ràng buộc nằm ở AS khi cấp token và được kiểm chứng ở RS lúc sử dụng**. Chỉ tạo proof ở Client mà AS không ghi binding sẽ không tự làm access token thành DPoP-bound.

## 5. Cấu trúc DPoP proof JWT

DPoP proof là **JWT có chữ ký JWS** theo profile RFC 9449. Cấu trúc ba phần:

~~~text
BASE64URL(protected_header)
.
BASE64URL(payload)
.
BASE64URL(signature)
~~~

### 5.1. Header

Ví dụ protected header:

~~~json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "<PUBLIC_X_BASE64URL>",
    "y": "<PUBLIC_Y_BASE64URL>"
  }
}
~~~

**Các điều kiện cần:**

- **typ** chỉ định proof theo profile DPoP.
- **alg** là thuật toán ký bất đối xứng được phép, không dùng **none** hoặc thuật toán đối xứng để giả proof.
- **jwk** chứa **public key**, không chứa private key hoặc trường bí mật.
- Server xác minh chữ ký bằng public key trong header.
- Server kiểm tra thuật toán, kích thước khóa, kiểu khóa và policy trước khi tin proof.

Không chỉ Base64url-decode JWT rồi coi là hợp lệ. **Chữ ký và profile phải được xác minh bằng thư viện tin cậy**.

### 5.2. Payload tại Resource Server

~~~json
{
  "jti": "8fe65013-e806-4e24-a35f-a0800c91dd9b",
  "htm": "GET",
  "htu": "https://api.example.vn/orders/123",
  "iat": 1893488460,
  "ath": "<BASE64URL_SHA256_ACCESS_TOKEN>"
}
~~~

Các trường chính:

| Claim | Chức năng | Kiểm tra điển hình |
|---|---|---|
| **jti** | ID duy nhất của proof | Chưa từng được chấp nhận trong cửa sổ chống replay |
| **htm** | HTTP method | Khớp phương thức request đang xử lý |
| **htu** | HTTP target URI, không gồm query/fragment | Khớp đích request được xác định tin cậy |
| **iat** | Thời điểm proof được phát hành | Nằm trong cửa sổ chấp nhận độ mới |
| **ath** | Hash của access token | Khớp đúng chuỗi token đang trình |
| **nonce** | Nonce AS/RS yêu cầu | Hợp lệ theo chính sách server cấp nonce |

Tại **token endpoint**, proof cho request **xin access token** thường không có **ath** vì lúc ấy Client chưa trình access token tại RS. Tại **Resource Server**, khi dùng DPoP-bound access token, **ath là ràng buộc quan trọng/bắt buộc theo profile**.

### 5.3. Proof khác access token

~~~text
DPoP-bound access token:
  Credential có audience, scope, expiration, status được AS cấp.

DPoP proof:
  Chữ ký cho một HTTP request cụ thể, khóa Client, thời điểm, jti.

Một proof mới:
  KHÔNG cấp token mới,
  KHÔNG làm token hết hạn sống lại,
  KHÔNG bổ sung scope hoặc audience cho token.
~~~

## 6. cnf.jkt: cách AS và RS thống nhất khóa ràng buộc

**cnf** là cấu trúc confirmation được dùng để mô tả thông tin ràng buộc khóa. Với DPoP, giá trị quan trọng là **jkt — JWK SHA-256 thumbprint** của public key.

Ví dụ nội bộ:

~~~json
{
  "token_digest": "<PROTECTED_OPAQUE_TOKEN_DIGEST>",
  "status": "active",
  "token_class": "access_token",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300,
  "cnf": {
    "jkt": "<PUBLIC_JWK_SHA256_THUMBPRINT>"
  }
}
~~~

Luồng:

~~~text
AS khi cấp token:
  public JWK từ proof đã xác minh
    -> tính thumbprint jkt
    -> lưu cnf.jkt cùng opaque token state.

RS khi nhận token:
  introspection -> cnf.jkt tin cậy từ AS.
  public JWK từ DPoP proof -> tính jkt.
  so sánh hai giá trị -> phải khớp.
~~~

### 6.1. Vì sao không tin public key do Client tự khai?

Attacker có thể tự tạo key pair và ký DPoP proof hợp lệ cho key của họ. Nếu RS chỉ kiểm tra chữ ký mà **không so thumbprint với cnf.jkt của access token**, attacker có thể:

~~~text
Đánh cắp AT của Client thật.
Tạo key pair của chính attacker.
Ký proof bằng key attacker.
RS chỉ xác minh signature -> proof hợp lệ cho attacker key.
RS bỏ qua token binding -> attacker dùng được AT bị lấy cắp.
~~~

**Đây là lỗi bảo mật nghiêm trọng.** DPoP proof ký đúng chỉ chứng minh người gửi sở hữu **một** private key, chưa chứng minh **đúng private key đã gắn với access token**.

### 6.2. Cách tính thumbprint cần nhất quán

Với một public EC JWK, [RFC 7638](https://www.rfc-editor.org/rfc/rfc7638) quy định canonical representation dựa trên các thành phần khóa công khai cần thiết và cách hash. Không tính thumbprint bằng:

~~~text
SHA256(JSON.stringify(jwk))
~~~

nếu JSON serialization không thực thi đúng canonicalization, vì thứ tự thuộc tính hoặc trường phụ có thể làm giá trị khác.

Dùng thư viện JOSE/JWK có hỗ trợ **JWK thumbprint theo RFC 7638**. Không gửi hoặc lưu private key vào metadata **cnf.jkt**.

### 6.3. thumbprint không phải Client ID

Một Client có thể thay khóa theo thời gian; cùng một Client ID có thể có nhiều key dưới các grant/token khác nhau nếu policy cho phép. Ngược lại, AS phải tránh dùng duy nhất jkt như bằng chứng Client được đăng ký/phân quyền.

**OAuth Client identity** và **DPoP key identity** là hai khái niệm khác nhau.

## 7. Opaque access token và introspection khi dùng DPoP

Vì token là opaque, RS thường không tự biết **cnf.jkt, audience, scope, expiration**. RS hỏi AS qua introspection.

### 7.1. Introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

**Authorization: Basic** trong ví dụ là một cách RS xác thực tại introspection endpoint, độc lập với DPoP proof mà OAuth Client trình tại Resource API. AS có thể hỗ trợ phương thức RS authentication khác theo đăng ký.

### 7.2. Introspection response

~~~json
{
  "active": true,
  "token_type": "DPoP",
  "client_id": "order-mobile",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300,
  "cnf": {
    "jkt": "<PUBLIC_JWK_SHA256_THUMBPRINT>"
  }
}
~~~

Đây là **ví dụ về hợp đồng AS–RS**. RFC 7662 yêu cầu **active**; các trường khác có thể tùy chọn, và hỗ trợ metadata **cnf** theo profile ràng buộc token.

**Muốn RS thực thi DPoP-bound token, AS phải cung cấp bằng chứng ràng buộc tin cậy**, chẳng hạn cnf.jkt trong introspection hoặc cơ chế xác minh tương đương. Không được coi việc response thiếu **cnf** là “token không cần proof” khi token đã được phát hành dưới dạng DPoP-bound.

### 7.3. RS phải xác minh nhiều điều kiện

~~~mermaid
flowchart TD
    A["Request: Authorization DPoP + DPoP proof"] --> B{"Token và proof có mặt?"}
    B -->|"Không"| X["Từ chối"]
    B -->|"Có"| C["Introspection hoặc cache tin cậy"]
    C --> D{"active, token class, exp đúng?"}
    D -->|"Không"| X
    D -->|"Có"| E{"audience và scope phù hợp?"}
    E -->|"Không"| X
    E -->|"Có"| F{"DPoP signature/header hợp lệ?"}
    F -->|"Không"| X
    F -->|"Có"| G{"Proof jkt == cnf.jkt?"}
    G -->|"Không"| X
    G -->|"Có"| H{"htm, htu, ath, iat/nonce hợp lệ?"}
    H -->|"Không"| X
    H -->|"Có"| I{"jti chưa được dùng, ghi atomic?"}
    I -->|"Không"| X
    I -->|"Có"| J{"Quyền trên tài nguyên/tenant?"}
    J -->|"Không"| X
    J -->|"Có"| K["Cho phép theo policy"]
~~~

Một **HTTP 200 với active=true** từ AS **không tự động cho phép API operation**. Nó chỉ cung cấp metadata để RS thực hiện các bước còn lại.

### 7.4. Khi introspection không có exp

Theo RFC 7662, **exp** là trường tùy chọn. Một RS có thể quy định **AS phải trả exp** để thực hiện cache và expiration chặt.

Nếu thiếu exp nhưng hợp đồng cho phép, RS phải dựa vào chính sách khác có bảo đảm tương đương: introspection mới ở mỗi request hoặc TTL cache rất ngắn, không tự tạo thời hạn vô hạn cho token.

## 8. htm và htu: proof bị ràng buộc với HTTP request

### 8.1. HTTP method

~~~text
Proof:
  htm = "GET"

Request hợp lệ về method:
  GET /orders/123

Request không khớp:
  POST /orders/123/cancel
~~~

RS phải kiểm tra htm với **HTTP method thực** của request đang được xử lý, theo profile. Không lấy method từ một header do Client có thể tự tạo để thay thế method đã được Gateway xác nhận.

### 8.2. HTTP target URI

Ví dụ:

~~~text
Proof htu:
  https://api.example.vn/orders/123

Request đích:
  https://api.example.vn/orders/123
~~~

Theo RFC 9449, **htu không chứa phần query và fragment**. Điều này có nghĩa proof không ký toàn bộ query string hoặc request body.

Ví dụ:

~~~text
GET https://api.example.vn/orders/123?view=summary
GET https://api.example.vn/orders/123?view=private
~~~

Hai request có thể cùng phần htu theo định nghĩa của DPoP. Vì vậy, hệ thống vẫn phải thực hiện **authorization trên query/body, chống replay jti và kiểm soát thao tác nghiệp vụ**.

### 8.3. Gateway làm thay đổi URI nhìn thấy

~~~text
External:
  https://api.example.vn/orders/123

Backend:
  http://orders-service:8080/orders/123
~~~

Nếu DPoP proof được tạo theo **external URI** nhưng backend so với **internal URI**, có thể phát sinh từ chối sai.

Một thiết kế đúng phải xác định ranh giới:

- Gateway xác minh DPoP và truyền **kết quả đã xác thực** qua kênh bảo vệ; hoặc
- Backend lấy **external request URI đáng tin** từ Gateway được xác thực, không tin X-Forwarded-Host/Proto do Client tự khai.

**Không dùng raw Host, X-Forwarded-* hoặc thông số URI không đáng tin để quyết định htu của proof.**

### 8.4. DPoP không ký request body

DPoP không phải cơ chế chữ ký toàn bộ HTTP request body. Nếu API xử lý thao tác như chuyển tiền, ngoài DPoP còn cần:

- TLS.
- OAuth authorization.
- Chống replay của proof.
- Kiểm tra dữ liệu nghiệp vụ và tenant/ownership.
- Idempotency hoặc transaction authorization theo rủi ro.
- Nếu yêu cầu body integrity ở tầng ứng dụng ngoài TLS, cần cơ chế ký payload riêng được thiết kế phù hợp.

## 9. ath: liên kết proof với access token đang được trình

Tại Resource Server, **ath** là hash của access token dùng trong request:

~~~text
ath = BASE64URL(SHA256(ASCII(access_token)))
~~~

Ví dụ:

~~~text
Authorization: DPoP <AT-1>
Proof.ath:             SHA256(AT-1)

Attacker thay token trong header:
Authorization: DPoP <AT-2>
Proof.ath vẫn SHA256(AT-1)
  -> Không khớp, RS phải từ chối.
~~~

Mục đích là không cho cùng proof được dùng như bằng chứng sở hữu khóa cho **một access token khác**.

### 9.1. ath không chứa access token nguyên văn

ath chứa giá trị hash được chuẩn hóa theo profile, không phải raw token. Nó không giúp RS giải mã opaque token hay thay thế introspection.

### 9.2. Kiểm tra chính xác

RS cần tính ath từ **chính access token string nhận trong Authorization header**, dùng thuật toán và mã hóa chuẩn, rồi so với claim đã ký.

Không lấy ath từ trường dữ liệu do Client tự đưa ngoài proof; không coi ath chính xác nếu proof chưa được xác minh chữ ký.

### 9.3. Token endpoint và Resource Server khác nhau

| Đích request | DPoP proof làm gì? | ath |
|---|---|---|
| **AS token endpoint để xin access token** | Chứng minh key sẽ được gắn với token được cấp | Không dùng ath như proof tại RS |
| **RS Resource API** | Chứng minh key sở hữu ràng buộc với token đang trình | **Bắt buộc theo profile DPoP access token** |
| **AS token endpoint refresh** | Chứng minh key phù hợp refresh token binding khi được áp dụng | Theo quy tắc DPoP cho token request, không nhầm với RS ath |

Không copy một proof đã tạo cho AS token endpoint rồi gửi nguyên vào RS: **htm/htu và mục đích khác nhau**, và proof có thể thiếu ath.

## 10. iat, jti và chống replay DPoP proof

**DPoP proof thường là bằng chứng có cửa sổ hiệu lực ngắn**, không được tái sử dụng tùy ý. Hai trường quan trọng:

- **iat:** proof được phát hành lúc nào.
- **jti:** ID duy nhất giúp phát hiện proof đã được dùng.

### 10.1. Kiểm tra thời gian iat

Ví dụ policy nội bộ:

~~~text
server_now = 09:03:00

Max proof age:           90 giây
Allowed future skew:      5 giây

proof iat = 09:02:30 -> có thể qua kiểm tra thời gian
proof iat = 09:00:00 -> quá cũ
proof iat = 09:04:00 -> quá xa tương lai
~~~

**90 giây và 5 giây là giá trị minh họa**, không phải hằng số RFC bắt buộc. Chọn cửa sổ theo clock skew, network latency, threat model và cơ chế server nonce.

### 10.2. Tại sao chỉ kiểm tra iat chưa đủ?

Cùng proof có thể được gửi nhiều lần trong 90 giây:

~~~text
09:03:01  Proof P(jti=J1, iat=09:03:00) -> hợp lệ theo tuổi.
09:03:02  Proof P(jti=J1, iat=09:03:00) -> vẫn hợp lệ theo tuổi!
~~~

Nếu RS không lưu **jti đã chấp nhận**, cả hai request có thể qua kiểm tra freshness. Do đó, một hệ thống cần **replay detection theo RFC 9449** trong phạm vi bảo vệ.

### 10.3. Replay marker atomic

Một cách mô hình hóa:

~~~text
replay_key = HMAC(replay_cache_key,
  public_key_thumbprint || trust_domain || jti)

mark_if_absent(replay_key, expires_at=proof_acceptance_end)
~~~

Cần ghép dữ liệu **không nhập nhằng**, dùng ngữ cảnh phù hợp và TTL bao phủ thời gian proof có thể được chấp nhận.

Sai:

~~~python
if not cache.exists(key):
    cache.set(key, True)
    allow_request()
~~~

Hai request song song có thể cùng thấy miss.

Đúng về nguyên tắc:

~~~python
inserted = replay_store.atomic_put_if_absent(
    key, expires_at=proof_acceptance_end
)
if not inserted:
    reject("replayed_dpop_proof")
~~~

**Một jti có thể được phép dùng một lần cho một key trong phạm vi bảo vệ**, nhưng replay state phải có mức nhất quán đúng giữa các RS instances. Không chỉ dùng mutex trong một process khi triển khai nhiều node.

### 10.4. TTL replay marker

Nếu proof được chấp nhận tới **09:04:30**, marker được tạo lúc **09:03:10** không được xóa lúc **09:03:15** khi server vẫn chấp nhận proof cũ tới 09:04:30.

~~~text
Proof acceptance window:
  09:03:00 ............. 09:04:30

First accepted:
  09:03:10

Replay marker:
  Phải tồn tại đủ cho tới khi proof không còn được chấp nhận,
  có safety margin phù hợp.
~~~

Đừng dùng **TTL của opaque access token** làm TTL marker mặc định, và đừng dùng TTL quá ngắn khiến cùng proof có thể qua lần hai.

## 11. Nonce của AS và RS trong DPoP

[RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) hỗ trợ **server-provided nonce** để tăng khả năng kiểm soát độ mới của proof.

### 11.1. Ngữ cảnh AS token endpoint

AS có thể yêu cầu Client dùng nonce:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
DPoP-Nonce: NONCE_FROM_AS
Cache-Control: no-store

{"error":"use_dpop_nonce"}
~~~

Client lấy **DPoP-Nonce** từ response, tạo **proof mới** cho đúng token endpoint với nonce đó và gửi lại request hợp lệ theo chính sách. Ví dụ mang tính minh họa; không tái sử dụng một proof cũ hoặc gọi endpoint khác tùy ý.

### 11.2. Ngữ cảnh Resource Server

RS có thể phát challenge yêu cầu nonce mới cho proof của Resource API:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: NONCE_FROM_RESOURCE_SERVER
Cache-Control: no-store
~~~

Client tạo proof mới chứa nonce tương ứng và **jti mới** rồi gửi lại theo quy tắc RFC/profile.

### 11.3. Nonce không nhất thiết chỉ dùng một lần

Một server có thể cho nonce hợp lệ trong một cửa sổ, và Client tạo **nhiều proof với jti khác nhau** dưới cùng nonce nếu policy cho phép.

**Không coi “nonce có mặt” là đủ chống replay.** RS vẫn phải kiểm tra proof, jti, thời gian và binding.

### 11.4. Nonce của AS không tự hợp lệ tại RS

Một nonce được cấp cho token endpoint có thể khác với nonce được cấp ở orders-api. Client cần lưu/chọn nonce theo **server/trust context**, không thay thế tùy ý.

### 11.5. Browser cần đọc được DPoP-Nonce

Nếu Client là browser app gọi cross-origin AS/RS, cấu hình **CORS** phải cho phép các headers cần thiết, có thể bao gồm:

~~~http
Access-Control-Allow-Headers: Authorization, DPoP, Content-Type
Access-Control-Expose-Headers: DPoP-Nonce, WWW-Authenticate
~~~

Đây là **ví dụ chính sách CORS**, cần áp đúng origin/credentials và framework thực tế. Không mở wildcard CORS bừa bãi; CORS chỉ quy định tương tác browser, không thay OAuth authorization hoặc chống XSS.

## 12. DPoP là Client authentication hay token binding?

**DPoP chủ yếu là chứng minh sở hữu khóa và ràng buộc sender với token**, không phải một phương thức thay thế tùy ý cho mọi **OAuth Client authentication**.

### 12.1. Confidential Client

Một confidential Client có thể đăng ký **private_key_jwt**, **client_secret_basic** hoặc phương thức khác để xác thực tại token endpoint. Nó đồng thời gửi DPoP proof để **ràng buộc token được phát hành**.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>
DPoP: <SIGNED_DPOP_PROOF_FOR_TOKEN_ENDPOINT>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
~~~

Trong request:

- **Authorization: Basic** chứng minh Client theo Client Password registration.
- **DPoP** chứng minh Client sở hữu key được đề nghị ràng buộc token.
- **grant_type, scope** mô tả yêu cầu cấp quyền.

AS phải kiểm tra **cả Client authentication và DPoP proof** nếu profile/policy yêu cầu.

### 12.2. Public Client

Browser/mobile app không thể giữ một shared client_secret một cách tin cậy như server-side confidential Client. Public Client có thể tạo DPoP key pair và sử dụng **Authorization Code + PKCE**.

Nhưng:

- DPoP key **không tự chứng minh đây là ứng dụng đã đăng ký đáng tin**.
- PKCE bảo vệ authorization code flow; DPoP bảo vệ sender binding của token.
- AS vẫn cần xác minh **redirect URI, code, PKCE, user authorization, scopes/audiences**.
- Nếu private key có thể bị Client-side malware sử dụng, token vẫn có nguy cơ lạm dụng.

**Không thay PKCE bằng DPoP** trong flow yêu cầu PKCE.

### 12.3. Sender-constrained token không đồng nghĩa user authentication

Một DPoP key có thể thuộc ứng dụng nhưng không chứng minh người dùng cuối vừa đăng nhập. AS phải giải quyết user identity, consent/authorization và grant theo OAuth/OIDC profile.

## 13. DPoP-bound refresh token và token rotation

DPoP không chỉ liên quan access token. Theo profile RFC 9449, **refresh token được cấp cho public Client khi sử dụng DPoP cần được ràng buộc với DPoP key** để ngăn bên chỉ đánh cắp refresh token sử dụng nó không có khóa.

### 13.1. Refresh flow

~~~text
Client:
  Có refresh token RT-1 đã gắn với public key K1.
  Giữ private key K1.

POST /token grant_type=refresh_token:
  Mang RT-1.
  DPoP proof ký bằng private key K1, cho đúng token endpoint.

AS:
  Kiểm tra Client/grant, RT-1 active, thời hạn và key binding K1.
  Kiểm tra DPoP proof.
  Cấp access token mới (DPoP-bound).
  Có thể cấp refresh token mới nếu dùng refresh token rotation.
~~~

Nếu attacker chỉ lấy RT-1 nhưng **không có K1**, attacker không thể tự tạo proof đúng ràng buộc.

### 13.2. DPoP và rotation khác nhau

| Cơ chế | Ngăn/chống gì? | Điều kiện |
|---|---|---|
| **Refresh token rotation** | Token cũ không thể dùng lại sau khi đã rotate, phát hiện reuse | Family state, transaction atomic, tombstone |
| **DPoP-bound refresh token** | Bên không có private key không thể dùng RT bị lấy cắp | AS xác minh proof và binding |
| **Refresh token expiration** | Ngừng cấp token mới sau hạn | Exp/idle/absolute lifetime |
| **Grant revocation** | Chặn vòng đời refresh theo policy | AS state và propagation |
| **Client authentication** | Xác thực Client confidential khi được yêu cầu | Credential đã đăng ký |

Các cơ chế bổ sung cho nhau. **DPoP không tự biến refresh token thành single-use**, và rotation không tự chứng minh holder sở hữu private key.

### 13.3. Không cho Client tự đổi key khi refresh

Nếu RT-1 bị ràng buộc với **K1**, Client không được mặc nhiên dùng **K2** rồi yêu cầu AS cấp token mới chỉ vì có RT-1.

Việc đổi khóa cần một **quy trình re-binding/re-authorization an toàn** theo chính sách AS, không để attacker có RT-1 và khóa của chính họ chuyển quyền sang K2.

### 13.4. Cả token và khóa cùng lộ

Nếu attacker lấy được **RT-1 và private key K1**, DPoP không ngăn họ chứng minh key. Hệ thống vẫn cần bảo vệ khóa, giới hạn thời hạn, revoke, phát hiện bất thường và có thể refresh rotation/reuse detection.

## 14. Chọn và lưu trữ private key

### 14.1. Khóa phải được sinh an toàn

Dùng CSPRNG và thư viện crypto đáng tin cậy để tạo key pair tương ứng thuật toán AS/RS hỗ trợ, ví dụ EC P-256/ES256.

Không:

- Tạo key từ timestamp, Client ID hoặc mật khẩu ngắn.
- Dùng cùng private key cho mọi tenant/device không có lý do.
- Xuất private key vào URL, log, telemetry hoặc DPoP header JWK.
- Dùng thuật toán chữ ký yếu/không phù hợp profile.
- Tự hiện thực ECDSA từ đầu để dùng production.

### 14.2. Khóa lưu ở đâu?

| Môi trường | Hướng bảo vệ | Giới hạn |
|---|---|---|
| **Backend** | Secret manager, HSM/KMS hoặc keystore theo quyền tối thiểu | Process bị chiếm có thể yêu cầu ký |
| **Native mobile** | Keystore/Keychain/Secure Enclave khả dụng | Thiết bị bị compromise vẫn có thể bị điều khiển |
| **Browser** | WebCrypto non-extractable key khi khả thi, security architecture phù hợp | XSS có thể dùng key để ký khi chạy cùng origin |
| **Service worker/BFF** | Ranh giới lưu khóa rõ, giảm token exposure | Cần kiểm soát session, CSRF, origin và trust |
| **Multiple instances** | Khóa/identity phù hợp từng Client boundary, lifecycle rõ | Chia sẻ khóa làm tăng blast radius |

**Non-extractable key không đồng nghĩa mã độc không thể sử dụng key**; một script độc hại trong cùng môi trường có thể gọi API ký dù không đọc được raw private key.

### 14.3. Key lifecycle

Một chính sách quản lý key gồm:

1. Sinh key pair an toàn.
2. Ràng buộc token với jkt tương ứng.
3. Giới hạn nơi private key có thể được sử dụng.
4. Luân chuyển key khi hết vòng đời hoặc nghi compromise.
5. Có quy trình xin lại token sau khi key thay đổi.
6. Thu hồi token/refresh grant bị ảnh hưởng khi khóa lộ.
7. Xóa key cũ khi không còn credential hợp lệ phụ thuộc nó.

**Rotation khóa không tự cập nhật cnf.jkt của token đã cấp.** Token cũ vẫn bị ràng buộc với key cũ cho đến khi hết hạn hoặc bị thu hồi theo policy.

## 15. Opaque token expiration, revocation và introspection cache

DPoP-bound token vẫn có thời hạn và có thể bị revoke như access token khác.

### 15.1. Token hết hạn không được cứu bằng proof mới

~~~text
Access token exp = 09:15:00

09:15:01:
  Client ký proof mới (iat=09:15:01).
  Chữ ký đúng, htm/htu đúng, jti mới, ath đúng.

RS:
  Token đã hết hạn -> từ chối.
~~~

**Proof đúng không gia hạn access token**. AS phải cấp token mới theo grant hợp lệ.

### 15.2. Token revoked trước hạn

AS có thể đánh dấu token inactive khi phát hiện rủi ro. RS hỏi introspection và nhận:

~~~json
{"active": false}
~~~

RS phải từ chối ngay cả khi proof mới có chữ ký hợp lệ và key binding đúng.

### 15.3. Introspection cache tích cực

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_cache_ttl_for_resource,
        remaining - clock_safety_margin
    )
)
~~~

TTL cache không được vượt expiration nếu AS công bố exp. **Mỗi request vẫn cần proof riêng** và replay protection, dù introspection metadata được lấy từ cache.

### 15.4. Không dùng chung introspection cache và replay cache

~~~text
Introspection cache:
  AT digest -> active, exp, aud, scope, cnf.jkt.

Replay cache:
  DPoP key context + jti -> already seen.

Business idempotency store:
  Client/tenant + operation key -> status/result.
~~~

Nếu RS cache active=true trong 20 giây, điều đó **không cho phép dùng lại cùng proof jti trong 20 giây**. Hai cache có chức năng và TTL riêng.

## 16. mTLS-bound và DPoP-bound access token

Cả hai là các cơ chế **sender-constrained access token**, nhưng cách Client chứng minh khóa và nơi binding xảy ra khác nhau.

| Tiêu chí | DPoP-bound | mTLS certificate-bound |
|---|---|---|
| Proof sở hữu khóa | JWT ký trong **DPoP** header | TLS Client certificate + private key |
| Ràng buộc token | **cnf.jkt** | Thường **cnf.x5t#S256** |
| Đòi mutual TLS cho toàn luồng API? | Không | Có chứng thư Client ở kết nối xác minh tương ứng |
| Hỗ trợ Client không kiểm soát TLS stack? | Có thể phù hợp browser/mobile hơn | Phụ thuộc nền tảng và hạ tầng TLS |
| Định hướng method/URI | **htm/htu** trong proof | Không theo cùng cơ chế JWT DPoP |
| Chống replay proof | **iat/jti/nonce** theo policy | Sở hữu chứng thư ở TLS layer, không phải jti proof |
| Vẫn cần TLS server authentication? | **Có** | **Có** |
| Tự bảo đảm scope/audience đúng? | Không | Không |
| Khi private key bị lộ | Binding có thể bị vượt | Binding có thể bị vượt |

### 16.1. mTLS Client authentication khác mTLS token binding

- **Client authentication:** AS xác thực OAuth Client bằng TLS certificate.
- **Token binding:** AS cấp token liên kết với certificate, RS kiểm tra certificate khi token được sử dụng.

Tương tự, DPoP proof tại token endpoint là **bằng chứng cho key binding**, không tự loại bỏ OAuth Client authentication khi AS yêu cầu.

### 16.2. Chọn giải pháp theo hạ tầng

DPoP có thể phù hợp môi trường không dễ dùng mTLS end-to-end hoặc muốn proof ở tầng HTTP. mTLS có thể thuận tiện với các service-to-service workloads đã có PKI/workload identity.

Cần đánh giá **khả năng bảo vệ private key, cách xử lý Gateway, TLS termination, mức ổn định Client và đặc tính RFC profile**. Không tự cho một cơ chế luôn an toàn hơn trong mọi hệ thống.

## 17. Pseudocode tạo DPoP proof tại Client

Dưới đây là **pseudocode** làm rõ dữ liệu cần ký; không phải mã hoàn chỉnh chạy production. Hãy dùng JOSE/OAuth library hỗ trợ RFC 9449.

~~~python
def make_dpop_proof(
    private_key,
    public_jwk,
    method,
    trusted_target_uri,
    now_epoch_seconds,
    access_token=None,
    nonce=None,
):
    # Tạo ID duy nhất với RNG phù hợp.
    proof_id = secure_random_uuid_or_identifier()

    payload = {
        "jti": proof_id,
        "htm": method.upper(),
        "htu": uri_without_query_or_fragment(trusted_target_uri),
        "iat": now_epoch_seconds,
    }

    if access_token is not None:
        # Dùng tại Resource Server, liên kết proof với access token.
        payload["ath"] = base64url(
            sha256(ascii_encode(access_token))
        )

    if nonce is not None:
        payload["nonce"] = nonce

    header = {
        "typ": "dpop+jwt",
        "alg": "ES256",
        "jwk": public_only_jwk(public_jwk),
    }

    # Hàm ký JWS thực sự, không chỉ encode JSON.
    return trusted_jose_sign_jwt(
        protected_header=header,
        payload=payload,
        signing_key=private_key,
    )
~~~

### 17.1. Client gửi request tới RS

~~~python
def fetch_order(dpop_token, signing_key, public_jwk, nonce=None):
    url = "https://api.example.vn/orders/123"

    proof = make_dpop_proof(
        private_key=signing_key,
        public_jwk=public_jwk,
        method="GET",
        trusted_target_uri=url,
        now_epoch_seconds=trusted_current_epoch_seconds(),
        access_token=dpop_token,
        nonce=nonce,
    )

    return http_client.get(
        url,
        headers={
            "Authorization": "DPoP " + dpop_token,
            "DPoP": proof,
        },
        tls_verification=True,
        follow_redirects=False,
        timeout_seconds=5,
    )
~~~

Trong ứng dụng thực tế:

- Không tạo proof từ URL do attacker điều khiển mà không xác minh trusted API endpoint.
- Không tự chuyển DPoP Authorization header qua cross-host redirect.
- Không log proof/token/private key.
- Mỗi request mới có **jti mới**; khi server challenge nonce, tạo proof mới theo ngữ cảnh mới.
- Xử lý clock skew và retry có giới hạn.
- Không bảo vệ raw private key bằng cách ghi nó vào cùng log với token.

## 18. Pseudocode AS ràng buộc opaque token với DPoP key

~~~python
def issue_dpop_bound_access_token(request, now_epoch_seconds):
    # HTTPS và Client/grant validation được thực hiện theo profile.
    client, grant = validate_oauth_client_and_grant(request)

    proof = verify_dpop_proof_signature_and_profile(
        request.headers["DPoP"]
    )
    if proof is None:
        return oauth_error("invalid_dpop_proof")

    if proof["htm"] != "POST":
        return oauth_error("invalid_dpop_proof")

    if proof["htu"] != trusted_token_endpoint_uri():
        return oauth_error("invalid_dpop_proof")

    if not proof_fresh_and_nonce_valid_if_required(proof, now_epoch_seconds):
        return oauth_error("invalid_dpop_proof")

    jkt = rfc7638_public_jwk_thumbprint(proof.public_jwk)

    if not token_endpoint_replay_cache.atomic_mark_if_absent(
        key=make_proof_replay_key(jkt, proof["jti"]),
        expires_at=proof_acceptance_end(proof, now_epoch_seconds),
    ):
        return oauth_error("invalid_dpop_proof")

    scopes, audience = authorize_scopes_and_resources(
        client, grant, request
    )

    lifetime = choose_access_token_ttl(client, grant, scopes, audience)
    if lifetime <= 0:
        return oauth_error("invalid_request")

    raw_token = csprng_reference_token(entropy_bits=256)
    digest = protected_lookup_digest(raw_token)

    state = {
        "token_class": "access_token",
        "token_digest": digest,
        "issuer": trusted_issuer_id(),
        "client_id": client.id,
        "scope": scopes,
        "aud": audience,
        "expires_at": now_epoch_seconds + lifetime,
        "status": "active",
        "cnf": {"jkt": jkt},
    }
    token_store.insert_atomically(state)

    return oauth_token_success(
        access_token=raw_token,
        token_type="DPoP",
        expires_in=lifetime,
        cache_control="no-store",
    )
~~~

**Giới hạn pseudocode:**

- Chưa đầy đủ xử lý Authorization Code + PKCE, Client assertions, refresh grants, quyền consent, rate limits, lỗi chuẩn AS và transaction giữa các bước.
- **verify_dpop_proof_signature_and_profile** phải thực thi JWT header validation, asymmetric algorithm policy, kích thước, nonce và claim checks theo RFC 9449.
- Replay key phải ràng buộc đúng proof public key và trust domain; thời gian marker phải đủ.
- Nếu dùng refresh token gắn key, AS phải xác minh **key binding của refresh token hiện hành**, không cho người có RT đổi tùy ý sang key mới.
- Kết quả token issuance phải được ghi đủ nhất quán trước khi trả access token.
- Các error names trong pseudocode là khái niệm; HTTP status/challenge cụ thể cần áp đúng RFC/profile ở endpoint tương ứng.

## 19. Pseudocode Resource Server xác minh DPoP opaque access token

~~~python
def authorize_dpop_order_request(request, now_epoch_seconds):
    if not trusted_tls_and_external_uri_context(request):
        return reject(400, "secure_transport_required")

    raw_token = parse_one_authorization_header(
        request, required_scheme="DPoP"
    )
    proof_jwt = parse_one_dpop_header(request)

    if raw_token is None or proof_jwt is None:
        return reject(401, "invalid_token")

    try:
        info = introspection_or_verified_cache(
            raw_token,
            issuer="https://auth.example.vn",
            resource_audience="orders-api",
        )
    except IntrospectionUnavailable:
        return reject(503, "token_validation_unavailable")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    if info.get("token_type") != "DPoP":
        return reject(401, "invalid_token")

    if not verified_access_token_class(info):
        return reject(401, "invalid_token")

    exp = info.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    # Việc xác minh JWT gồm header, thuật toán, chữ ký và schema.
    proof, public_jwk = verify_dpop_jwt(proof_jwt)
    if proof is None:
        return reject(401, "invalid_dpop_proof")

    bound_jkt = verified_cnf_jkt_from_as(info)
    proof_jkt = rfc7638_public_jwk_thumbprint(public_jwk)

    if bound_jkt is None or proof_jkt != bound_jkt:
        return reject(401, "invalid_dpop_proof")

    if proof.get("htm") != trusted_http_method(request):
        return reject(401, "invalid_dpop_proof")

    if proof.get("htu") != trusted_external_uri_without_query(request):
        return reject(401, "invalid_dpop_proof")

    if not valid_ath_binding(proof.get("ath"), raw_token):
        return reject(401, "invalid_dpop_proof")

    if not proof_iat_within_policy(proof.get("iat"), now_epoch_seconds):
        return reject(401, "invalid_dpop_proof")

    if not server_nonce_valid_if_required(proof, request):
        return challenge_with_new_nonce()

    if not valid_bounded_jti(proof.get("jti")):
        return reject(401, "invalid_dpop_proof")

    replay_key = secure_replay_key(
        proof_jkt, proof["jti"], trusted_rs_context(request)
    )

    try:
        first_use = replay_store.atomic_mark_if_absent(
            replay_key,
            expires_at=proof_acceptance_end(proof, request),
        )
    except ReplayStoreUnavailable:
        return reject(503, "dpop_replay_check_unavailable")

    if not first_use:
        return reject(401, "invalid_dpop_proof")

    if "orders:read" not in set(info.get("scope", "").split()):
        return reject(403, "insufficient_scope")

    return authorize_order_resource(
        principal=verified_subject(info),
        tenant=trusted_tenant_context(request),
        order_id=trusted_route_params(request)["order_id"],
    )
~~~

### 19.1. Những kiểm tra không được tách rời

RS phải xác minh **proof signature + cnf.jkt** và **đồng thời** xác minh token active, exp, audience, scope, subject/tenant.

Nếu chỉ có proof hợp lệ mà token inactive, từ chối. Nếu token active nhưng proof ký bằng khóa khác, từ chối. Nếu cả hai đúng nhưng Client không sở hữu order, cũng từ chối.

### 19.2. Không tự coi introspection error là token invalid

Nếu AS timeout hoặc RS credential introspection không hợp lệ, đó có thể là **sự cố khả năng xác minh**, không phải bằng chứng token của người dùng expired.

Phản hồi **503** cho lỗi hạ tầng là ví dụ; mọi trường hợp thiếu bằng chứng cần **fail closed**, không bỏ qua DPoP proof hoặc cho phép token chỉ vì chuỗi có format hợp lệ.

### 19.3. Giá trị policy trong pseudocode

Ví dụ yêu cầu **exp, aud, token_type, cnf.jkt** luôn có trong introspection dù các metadata không phải đều bắt buộc theo RFC 7662. Đó là một **hợp đồng triển khai AS–RS chặt chẽ**; nếu AS không cung cấp, RS phải có xác minh tương đương đáng tin hoặc từ chối theo policy.

## 20. Chống replay trong hệ thống nhiều node và nhiều vùng

Một DPoP proof có thể được gửi đồng thời tới hai RS instances:

~~~mermaid
sequenceDiagram
    participant C as Client hoặc attacker
    participant A as RS node A
    participant B as RS node B
    participant S as Shared atomic replay store
    C->>A: Request, proof jti=J1
    C->>B: Request, proof jti=J1
    A->>S: mark_if_absent(key(K1,J1))
    B->>S: mark_if_absent(key(K1,J1))
    S-->>A: Inserted
    S-->>B: Already exists
    A-->>C: Tiếp tục xét quyền
    B-->>C: Reject replay
~~~

Nếu A và B chỉ có in-memory maps riêng, cả hai có thể chấp nhận cùng proof. Điều đó phá yêu cầu **jti không được sử dụng lại** trong phạm vi bảo vệ.

### 20.1. Shared cache và consistency

Có thể dùng:

- Redis với thao tác atomic set-if-not-exists và TTL phù hợp.
- Database unique constraint/conditional write.
- Một replay validation service có consistency đủ mạnh.
- Kiến trúc partitioning/routing theo public key/jti, có failover bảo đảm.

**Eventual consistency** trong nhiều region không tự bảo đảm chỉ một proof được chấp nhận trên toàn hệ thống. Nếu phạm vi chống replay là toàn bộ Resource Server, phải có ranh giới authority và consistency đáp ứng mục tiêu.

### 20.2. Replay-store eviction

**Expiration** sau hết cửa sổ khác **eviction** do thiếu bộ nhớ. Nếu store evict marker trước khi proof hết cửa sổ, same jti có thể được chấp nhận lại.

Cần đo bộ nhớ, áp admission controls, tránh policy eviction phá replay state, và xác định hành vi an toàn khi store không thể ghi marker.

### 20.3. Proof mới không giải quyết business replay

Kẻ có private key hợp lệ hoặc một Client lỗi có thể ký **hai proof khác jti** cho cùng thao tác thanh toán. Replay cache không phát hiện vì cả hai proof riêng đều hợp lệ.

Cần **business idempotency**, unique transaction ID, concurrency control hoặc transaction authorization riêng theo nghiệp vụ.

### 20.4. DDoS qua proof giả

Attacker có thể tạo rất nhiều JWT hoặc jti khác nhau để tiêu CPU/memory. Hệ thống nên:

- Giới hạn header/JWT/jti kích thước.
- Rate limit theo Client, key, tenant và nguồn thích hợp.
- Kiểm tra cú pháp và thuật toán trước khi xử lý nặng.
- Không ghi replay marker cho proof giả không được xác minh.
- Giám sát lỗi chữ ký, nonce, jti và replay store capacity.
- Không bỏ kiểm tra chống replay chỉ vì tải cao.

## 21. Xử lý các lỗi OAuth/DPoP và retry

### 21.1. Proof thiếu hoặc không hợp lệ tại RS

Một ví dụ challenge:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="invalid_dpop_proof"
Cache-Control: no-store
~~~

**Error, status và challenge cụ thể** cần được triển khai theo RFC 9449 và ngữ cảnh endpoint. Không dùng toàn bộ response Bearer cho token_type DPoP.

### 21.2. Server yêu cầu nonce

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: NONCE_FROM_RS
~~~

Client phải:

1. Xác minh response thực sự đến từ RS đáng tin.
2. Lưu nonce gắn đúng server/trust context.
3. Tạo **proof mới** (iat/jti mới) cho chính method/URI/token.
4. Thực hiện retry **có giới hạn**.
5. Đảm bảo yêu cầu nghiệp vụ nhạy cảm có idempotency.

Không retry vô hạn khi nonce sai hoặc đồng hồ lệch.

### 21.3. DPoP proof bị replay

Nếu RS thấy cùng jti/key trong replay cache, request phải bị từ chối theo profile. Client không nên cứ gửi lại **nguyên proof cũ** khi gặp timeout.

Tạo proof mới có thể giải quyết **proof replay**, nhưng không giải quyết việc nghiệp vụ đã được xử lý lần đầu. Nếu thao tác có side effect, cần idempotency.

### 21.4. AS timeout và uncertainty

Tại token endpoint, nếu Client không nhận response, nó không biết chắc AS đã cấp DPoP-bound token hoặc đã rotate refresh token hay chưa.

Cần tách:

- **DPoP proof retry:** tạo proof phù hợp mới nếu được policy cho phép.
- **OAuth grant retry:** authorization code/refresh token có thể đã single-use/rotated; không retry mù quáng.
- **Client state recovery:** dùng hợp đồng AS–Client, không mở replay window nguy hiểm.

### 21.5. Không tự nâng quyền bằng fallback

Nếu không tạo được DPoP proof, Client không được tự thay:

~~~text
Authorization: DPoP <TOKEN>
~~~

bằng:

~~~text
Authorization: Bearer <SAME_TOKEN>
~~~

và yêu cầu RS bỏ ràng buộc. RS cũng phải từ chối cố gắng đó.

## 22. API Gateway, TLS termination và trusted external URI

Hệ thống thực tế có thể có:

~~~text
Client
  -- HTTPS --> API Gateway
  -- TLS/mTLS --> Resource Server
  -- HTTPS --> Authorization Server introspection
~~~

Gateway có thể:

1. Chỉ chuyển tiếp DPoP header để backend xác minh.
2. Tự xác minh DPoP tại edge, truyền authenticated context qua kênh tin cậy.
3. Phối hợp xác minh token và proof theo một kiến trúc tập trung.

Mỗi phương án phải quy định rõ **ai có thẩm quyền xác nhận proof**, ai quản lý replay state và nơi kiểm tra audience/scope.

### 22.1. Không tin header tự khai

Một header:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.vn
~~~

không tự đáng tin nếu Client có thể tự gửi. Gateway cần xóa/ghi đè forwarded headers không tin cậy và bảo vệ kết nối tới backend.

### 22.2. Khi Gateway xác minh proof

Backend chỉ được tin kết quả xác minh từ Gateway nếu:

- Gateway thực sự xác minh chữ ký và binding, không chỉ decode JWT.
- Kênh Gateway–backend được xác thực và bảo vệ.
- Client không thể gọi backend trực tiếp để bypass.
- Kết quả chứa danh tính/ngữ cảnh có integrity và phân quyền rõ.
- Replay state đủ phạm vi cho mọi route/instance liên quan.

### 22.3. CORS và nonce

Browser Client cần gửi cả **Authorization** và **DPoP** headers. Nếu cross-origin, CORS phải cho phép headers và expose nonce response khi cần; đồng thời bảo đảm không mở CORS quá rộng hoặc làm lộ token.

**CORS không thay TLS, Client authorization hoặc DPoP signature validation.**

## 23. Những lỗ hổng DPoP thường gặp

| Sai lầm | Hậu quả | Cách phòng vệ |
|---|---|---|
| **Chỉ verify chữ ký, bỏ cnf.jkt** | Attacker tự ký bằng khóa của họ để dùng token bị đánh cắp | So public JWK thumbprint với binding AS |
| **Không lưu binding tại AS** | RS không biết key đúng | Lưu cnf.jkt khi cấp token |
| **Introspection thiếu binding rồi fallback Bearer** | DPoP thành Bearer ngoài ý định | Hợp đồng AS–RS chặt, từ chối thiếu proof |
| **Chấp nhận alg=none/HS256 sai profile** | Proof giả mạo hoặc algorithm confusion | Allowlist asymmetric algorithms |
| **Đưa private key vào JWK header** | Lộ khóa riêng | Chỉ public JWK |
| **Chỉ decode JWT, không xác minh signature** | Chấp nhận payload do attacker tạo | Dùng JOSE validator chuẩn |
| **Không kiểm tra htm** | Dùng proof GET cho POST | So method thực |
| **Không kiểm tra htu** | Proof dùng sai API | So target URI đáng tin |
| **Không kiểm tra ath** | Proof có thể bị gắn với token khác | Verify ath từ raw access token |
| **Không kiểm tra iat** | Proof cũ tồn tại lâu | Freshness window và nonce |
| **Không kiểm tra jti replay** | Proof bị phát lại trong cửa sổ | Atomic replay cache |
| **jti cache local từng RS node** | Replay qua các node | Shared authority hoặc phân vùng đúng |
| **Replay marker bị xóa quá sớm** | Proof cũ hợp lệ lại | TTL phủ proof acceptance |
| **Nonce hiện diện là đủ** | Vẫn phát lại proof với jti cũ | Nonce policy + jti check |
| **Dùng nonce AS ở RS tùy ý** | Sai trust context | Namespace nonce theo server |
| **Coi DPoP là Client authentication** | Bỏ qua đăng ký/grant | Client authentication riêng |
| **Coi DPoP thay PKCE** | Authorization code flow yếu | PKCE khi profile yêu cầu |
| **Coi key nonextractable là chống XSS hoàn toàn** | Malware dùng API ký | Phòng XSS, hạn chế script |
| **Coi token DPoP là JWT** | RS cố parse opaque reference | Introspection metadata từ AS |
| **Không xác minh active/aud/scope** | Proof đúng nhưng vượt quyền | OAuth authorization đầy đủ |
| **Dùng token expired với proof mới** | Token quá hạn vẫn được dùng | now < exp |
| **Gateway so htu bằng URL nội bộ** | False reject hoặc bypass | Trusted external URI |
| **DPoP không ký body nhưng coi là đã ký** | Thao tác có side effect bị lạm dụng | TLS, idempotency, authorization |
| **Public key rotation ngầm cho token cũ** | Bỏ token binding | Re-authorization/re-binding an toàn |
| **Key compromise không revoke tokens** | Attacker ký proof hợp lệ | Incident response và revocation |
| **Replay store lỗi thì cho qua** | Replay vô hạn khi outage | Fail closed |
| **Log Authorization và DPoP header** | Lộ token và proof | Redaction, least privilege |
| **Follow redirect mang credential sang host khác** | Rò token và proof | Không forward credential cross-host |

## 24. Tình huống thực tế: opaque token cho orders-api

### 24.1. Bối cảnh

~~~text
AS:            https://auth.example.vn
RS:            https://api.example.vn/orders
Client:        order-mobile
Grant:         Authorization Code + PKCE
Access token:  Opaque reference, token_type DPoP
Scope:         orders:read
Audience:      orders-api
TTL:           15 phút (chỉ là ví dụ)
DPoP key:      EC P-256 trong keystore Client
~~~

### 24.2. Cấp token

Client tạo **K1**, proof ký cho **POST /oauth2/token**. AS kiểm tra OAuth grant, PKCE, DPoP proof, sau đó lưu:

~~~yaml
token_state:
  digest: "<OPAQUE_TOKEN_DIGEST>"
  active: true
  token_type: "DPoP"
  aud: ["orders-api"]
  scope: ["orders:read"]
  expires_at: "2030-01-01T09:15:00Z"
  cnf:
    jkt: "<THUMBPRINT_OF_K1_PUBLIC_JWK>"
~~~

Client nhận opaque access token AT-1.

### 24.3. Gọi API hợp lệ

Client tạo proof mới:

~~~text
jti: J1
htm: GET
htu: https://api.example.vn/orders/123
iat: 09:03:00
ath: SHA256(AT-1)
key: K1
~~~

RS introspect AT-1 rồi xác minh:

- active=true, now < exp.
- audience=orders-api.
- scope đủ orders:read.
- jkt(proof public key)=cnf.jkt.
- signature, htm, htu, ath, iat, nonce nếu yêu cầu.
- jti chưa xuất hiện; ghi marker atomic.
- user/tenant có quyền đọc đơn hàng 123.

Request có thể được chấp nhận.

### 24.4. Attacker chỉ đánh cắp AT-1

Attacker tạo K2 và ký proof mới:

~~~text
Token: AT-1 (đánh cắp được)
Proof key: K2 (attacker tự sinh)
jkt(K2) != cnf.jkt(K1)
~~~

**RS từ chối** dù token vẫn active và proof chữ ký hợp lệ với K2.

### 24.5. Attacker lấy cả token và proof J1

Nếu proof J1 đã được RS chấp nhận và marker vẫn còn, attacker phát lại J1 sẽ bị **replay cache từ chối**.

Nếu attacker lấy proof **trước khi** Client gửi request và dùng nó trước, cơ chế jti có thể chỉ cho phép một bản được chấp nhận; không nhất thiết biết ai là bên hợp pháp. Giảm nguy cơ cần TLS, bảo vệ Client/keys, hạn proof và phát hiện bất thường.

### 24.6. Attacker chiếm private key K1

Nếu attacker lấy cả AT-1 và K1, attacker có thể tạo proof hợp lệ mới. DPoP không đủ; cần phát hiện sự cố, revoke AT/grant, xử lý khóa compromise và đánh giá dữ liệu bị truy cập.

### 24.7. Token hết hạn

Tới **09:15:00**, AT-1 hết hạn. Client tạo proof J2 mới cũng không giúp AT-1 sống lại; cần token mới theo grant hợp lệ.

## 25. Ma trận kiểm thử DPoP-bound opaque access token

| Tình huống | Kết quả mong đợi |
|---|---|
| AS nhận proof đúng, grant hợp lệ | Phát opaque access token gắn cnf.jkt |
| AS nhận proof sai chữ ký | Từ chối |
| AS nhận proof với alg none | Từ chối |
| Header JWK chứa private key | Từ chối theo profile bảo mật |
| Header thiếu typ dpop+jwt | Từ chối |
| AS token endpoint proof htm không phải POST | Từ chối |
| AS token endpoint htu khác endpoint thực | Từ chối |
| Proof jti đã dùng tại AS | Từ chối replay |
| Proof iat quá cũ/xa tương lai | Từ chối theo policy |
| AS yêu cầu nonce, proof thiếu | Challenge phù hợp |
| Client gửi nonce AS đúng và proof mới | Có thể tiếp tục kiểm tra |
| DPoP proof có mặt nhưng Client auth confidential sai | Không cấp token |
| Public Client thiếu PKCE khi policy yêu cầu | Không cấp token |
| Client xin audience ngoài quyền | Không cấp token |
| AS trả token_type DPoP | Client dùng Authorization: DPoP tại RS |
| AS lưu opaque token nhưng thiếu cnf.jkt | Kiểm thử phát hiện hợp đồng ràng buộc thiếu |
| RS nhận token DPoP nhưng Authorization: Bearer | Không fallback |
| RS nhận Authorization DPoP nhưng không có DPoP header | Từ chối |
| RS nhận token đúng và proof K1 đúng jkt | Qua bước key-binding |
| RS nhận AT-1 nhưng proof được ký bằng K2 | Từ chối |
| Signature đúng nhưng jkt sai | Từ chối |
| jkt đúng nhưng signature sai | Từ chối |
| Proof htm GET, request POST | Từ chối |
| Proof htu orders/123, request orders/456 | Từ chối |
| External URI bị Gateway rewrite | Đối chiếu trusted external URI đúng |
| Client tự khai X-Forwarded-Host | Không được làm giả trusted htu |
| Proof ath không khớp token trong header | Từ chối |
| Proof thiếu ath tại RS | Từ chối |
| Proof iat quá cũ | Từ chối |
| Proof jti chưa thấy, marker ghi atomic | Có thể tiếp tục xét quyền |
| Cùng jti được gửi lần hai | Từ chối |
| Hai requests jti trùng qua hai RS nodes | Tối đa một accepted |
| Replay marker bị eviction trước hạn | Test/cảnh báo phát hiện |
| Replay store không thể ghi | Không bỏ kiểm tra replay |
| RS yêu cầu nonce, Client dùng nonce cũ | Challenge/từ chối theo policy |
| Nonce hợp lệ nhưng jti đã dùng | Từ chối |
| Nonce từ AS đem dùng tại RS không hợp lệ | Từ chối nếu khác context |
| AT active nhưng đã hết exp | Từ chối |
| AT bị revoked trước exp | Từ chối khi trạng thái được xác minh |
| AS introspection trả active=false | Từ chối |
| AS introspection timeout, cache không còn hạn | Fail closed |
| Cache active=true nhưng RS proof sai | Từ chối |
| RS cache active=true quá exp | Từ chối |
| Token audience payments-api dùng ở orders-api | Từ chối |
| Token scope orders:read dùng cho orders:write | Từ chối |
| Token đúng scope nhưng không sở hữu order | Từ chối |
| Client ký proof bằng khóa mới sau khi AT gắn K1 | Từ chối cho AT cũ |
| Refresh token DPoP-bound bị dùng với key khác | AS từ chối |
| Refresh token rotated đã USED | Không refresh lại |
| Client retry POST với DPoP proof mới | Không bypass business idempotency |
| Token/proof bị log | Redaction test phải phát hiện |
| Key leak cần thu hồi | Tokens/grants liên quan được xử lý theo incident policy |
| AS/RS TLS certificate verification bị tắt | Cấu hình bị chặn theo security baseline |
| DPoP proof cho URI có query string | htu theo RFC không gồm query; quyền query vẫn được kiểm tra |
| Payload thanh toán đổi nhưng cùng method/htu | DPoP không tự ký body; business validation/idempotency cần chặn |

### 25.1. Test mốc thời gian bằng fake clock

~~~text
Access token exp = 1893489300
Proof iat         = 1893488460

Token:
  now = 1893489299 -> chưa hết hạn
  now = 1893489300 -> đã hết hạn

Proof policy ví dụ max age 90 giây:
  now = iat + 89 -> có thể hợp lệ về thời gian
  now = iat + 90 -> phụ thuộc quy tắc biên đã định nghĩa
  now = iat + 91 -> quá cũ
~~~

Không dùng các số ví dụ này như giới hạn RFC mặc định. Dùng fake clock để test không bị flakiness.

### 25.2. Test concurrency replay

~~~text
Given:
  Một DPoP proof P hợp lệ cho K1, jti=J1, ath đúng.
  RS có nhiều node, cùng trusted issuer và audience.

When:
  Gửi P đồng thời vào 100 request được load balance.

Then:
  Trong phạm vi replay protection, tối đa một proof được
  chấp nhận là chưa từng dùng.
  Các bản sao bị từ chối.
  Không có side effect trái phép hay double charge.
~~~

Khi test nghiệp vụ, còn phải kiểm tra idempotency với **proof mới, jti mới** nhưng cùng thao tác được retry.

## 26. Checklist triển khai DPoP-bound token

- [ ] Phân biệt **opaque access token** và **DPoP proof JWT**.
- [ ] Hiểu mục tiêu sender-constraining: token lộ riêng không đủ để dùng nếu không có khóa.
- [ ] Dùng TLS, xác minh endpoint AS/RS và không log token/proof.
- [ ] Client sinh asymmetric key pair bằng thư viện crypto đáng tin.
- [ ] Private key được bảo vệ theo môi trường Client và threat model.
- [ ] Protected header typ, alg, public JWK đáp ứng RFC 9449.
- [ ] Không chấp nhận alg none/symmetric hoặc JWK chứa private key.
- [ ] AS xác minh proof tại token endpoint trước khi cấp DPoP-bound token.
- [ ] AS thực hiện Client authentication và OAuth grant/PKCE độc lập khi cần.
- [ ] AS tính cnf.jkt theo RFC 7638, lưu vào token state.
- [ ] AS trả token_type DPoP cho access token DPoP-bound.
- [ ] Opaque token sinh bằng CSPRNG, có status, exp, audience và scope đúng.
- [ ] RS lấy binding metadata từ AS/nguồn tin cậy, không từ Client tự khai.
- [ ] RS yêu cầu Authorization: DPoP và header DPoP proof.
- [ ] RS verify signature và so proof public-key thumbprint với cnf.jkt.
- [ ] RS kiểm tra htm/htu theo method/target URI đáng tin.
- [ ] RS kiểm tra ath từ chính access token đang trình.
- [ ] RS kiểm tra iat theo cửa sổ đã đánh giá, có chính sách clock skew.
- [ ] RS/AS kiểm tra jti chống replay bằng atomic state.
- [ ] Replay marker sống đủ proof acceptance window; không eviction sớm.
- [ ] Khi có server nonce, Client/AS/RS dùng đúng trust context và challenge flow.
- [ ] Không hạ cấp token DPoP thành Bearer khi proof không hợp lệ.
- [ ] RS luôn kiểm tra active, token class, exp, audience, scope, tenant/ownership.
- [ ] Positive introspection cache TTL không vượt token expiration.
- [ ] Introspection cache khác replay cache và idempotency store.
- [ ] Gateway xác định external URI đáng tin và không cho bypass DPoP validation.
- [ ] Multi-node/region có replay state consistency đủ mạnh.
- [ ] Refresh token DPoP-bound được kiểm tra đúng key khi refresh.
- [ ] Refresh token rotation và reuse detection nếu policy yêu cầu.
- [ ] Key rotation/re-binding không để attacker thay cnf.jkt tùy ý.
- [ ] Khi key bị lộ, có quy trình revoke token/grant và cấp lại key.
- [ ] Request nghiệp vụ nhạy cảm có idempotency và kiểm tra payload riêng.
- [ ] Xử lý timeout/nonce retry có giới hạn, không dùng proof cũ bừa bãi.
- [ ] Replay store/introspection lỗi không khiến hệ thống fail open.
- [ ] Có test signature, jkt, ath, htm/htu, iat, jti, nonce, exp, audience, scope, race và gateway.

## 27. Câu hỏi ôn tập

1. **DPoP-bound access token** là gì, khác Bearer token ở điểm nào?
2. Tại sao opaque access token vẫn có thể được gắn DPoP key?
3. DPoP proof là loại token gì, có phải chính access token không?
4. Tại sao public key trong proof header chưa đủ chứng minh token thuộc khóa ấy?
5. **cnf.jkt** là gì và nó được AS sinh từ dữ liệu nào?
6. Vì sao không nên tính JWK thumbprint bằng cách hash một chuỗi JSON tùy ý?
7. Client authentication và DPoP proof tại token endpoint khác nhau thế nào?
8. Public Client dùng DPoP có còn cần PKCE khi authorization code flow yêu cầu không?
9. Vì sao AS cần trả **token_type: DPoP**?
10. Khi gọi Resource API, Client gửi những HTTP headers nào?
11. **htm** ràng buộc proof với thành phần nào của request?
12. **htu** có bao gồm query string không? Điều đó dẫn đến giới hạn gì?
13. **ath** được tính từ giá trị nào và ngăn sai ngữ cảnh gì?
14. **iat** là thời hạn access token hay thời điểm phát hành proof?
15. Vì sao iat nằm trong cửa sổ không ngăn một proof bị gửi lại hai lần?
16. **jti** và atomic replay cache giúp chống tình huống nào?
17. Tại sao replay cache nhiều node cần tính nhất quán, không chỉ memory map từng process?
18. Vì sao nonce do server cấp không nhất thiết là one-time?
19. Nonce AS có tự hợp lệ khi gọi Resource Server không?
20. Nếu access token bị đánh cắp nhưng private key vẫn an toàn, DPoP giúp gì?
21. Nếu attacker chiếm cả private key và token thì còn nguy cơ gì?
22. DPoP-bound token có thể được RS tự hạ xuống Bearer khi proof sai không?
23. Vì sao RS vẫn phải kiểm tra scope, audience, expiration và quyền tài nguyên?
24. Introspection response của opaque DPoP token nên cung cấp metadata nào?
25. Nếu introspection active=true nhưng không có cnf.jkt thì RS nên xử lý thế nào theo hợp đồng DPoP?
26. Vì sao DPoP không ký toàn bộ body và không thay business idempotency?
27. API Gateway rewrite URI ảnh hưởng htu như thế nào?
28. mTLS-bound và DPoP-bound token khác nhau ở nơi chứng minh khóa ra sao?
29. Vì sao Client quay vòng private key không tự đổi cnf.jkt trong token cũ?
30. Refresh token được ràng buộc DPoP có cần kiểm tra cùng key khi refresh không?
31. Nếu RS mất replay store, có được bỏ qua kiểm tra jti để duy trì uptime không?
32. Một DPoP proof vừa ký có thể làm access token đã revoke active lại không?
33. Token DPoP-bound và DPoP proof có cần TLS nữa không?
34. Những test nào quan trọng nhất để phát hiện lỗi ràng buộc khóa?
35. Vì sao không thể coi DPoP là biện pháp bảo mật OAuth duy nhất?

**Ghi nhớ:** **DPoP-bound token** gắn access token với **một public JWK thumbprint** do AS xác minh và lưu như **cnf.jkt**. Client phải trình **DPoP proof JWT được ký bằng private key tương ứng**; RS phải xác minh **chữ ký, key binding, htm, htu, ath, iat, jti và nonce khi cần**, đồng thời kiểm tra **active, expiration, scope, audience và quyền tài nguyên** qua metadata tin cậy. **Opaque access token vẫn opaque**; JWT ở đây là **proof**, không phải access token. DPoP giảm khả năng dùng access token bị đánh cắp một mình, nhưng **không thay TLS, PKCE, Client authentication, chống replay phân tán, idempotency, revocation hoặc bảo vệ private key**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, sender-constrained token, ath, cnf.jkt, nonce, replay và token endpoint.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): thuật toán canonical thumbprint của public JWK.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS kiểm tra opaque token và metadata active, scope, aud, exp.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client/grant authentication, token issuance và refresh token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): sender-constraining, bảo vệ refresh token và thực hành bảo mật OAuth.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): cơ chế sender-constraining bằng chứng thư.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): mô tả JWK.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): cơ chế JWT signature.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): cấu trúc JWT và các time claims.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước expiration.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn resource/audience.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE trong Authorization Code Flow.
