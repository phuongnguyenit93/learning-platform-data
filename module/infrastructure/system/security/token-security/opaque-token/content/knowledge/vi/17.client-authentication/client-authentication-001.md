# Xác thực confidential client trong OAuth 2.0 và hệ thống opaque token

**Confidential client** là một OAuth 2.0 client có khả năng **giữ bí mật thông tin xác thực của chính client** hoặc sử dụng phương thức xác thực phù hợp một cách an toàn. Ví dụ thường gặp là ứng dụng web có backend, dịch vụ máy–máy chạy trong môi trường được kiểm soát, hoặc Backend for Frontend (BFF) giữ token và credential phía server.

Khi confidential client gọi **token endpoint** của Authorization Server (AS), AS có thể yêu cầu client **chứng minh danh tính** bằng `client_secret_basic`, `private_key_jwt`, xác thực **mTLS**, hoặc một cơ chế đã đăng ký khác. Việc xác thực thành công cho AS biết **client nào đang gọi**, nhưng **không mặc nhiên cấp mọi scope, mọi audience hoặc chứng minh quyền của người dùng cuối**.

Bài thuộc chương **Client authentication** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung liên kết xác thực confidential client với quy trình phát hành **opaque access token**, việc Resource Server (RS) xác minh qua **introspection**, kiểm soát scope/audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

> **Nguyên tắc:** *Client authentication* chứng minh **danh tính client đối với Authorization Server**. *Access-token validation* chứng minh **một token có thể được chấp nhận tại Resource Server hay không**. *Authorization* kiểm tra **token và principal có được thực hiện thao tác cụ thể hay không**. Ba bước không thay thế cho nhau.

## 1. Confidential client nghĩa là gì?

OAuth 2.0 phân loại client dựa trên **khả năng bảo vệ credential**, không chỉ dựa trên việc ứng dụng có “backend” trên sơ đồ kiến trúc hay không.

| Loại client | Đặc điểm | Ví dụ | Ý nghĩa đối với xác thực client |
|---|---|---|---|
| **Confidential client** | Có thể bảo vệ credential, thường ở một môi trường server được kiểm soát | Web backend, BFF, batch service, API worker | Có thể được AS yêu cầu xác thực bằng một phương thức đã đăng ký |
| **Public client** | Không thể giữ một bí mật phân phối cùng ứng dụng một cách đáng tin cậy | SPA thuần chạy trong browser, ứng dụng mobile/desktop phát hành cho người dùng | Không được xem một `client_secret` nhúng vào mã ứng dụng là bằng chứng bảo mật; thường dùng PKCE cho authorization code flow |
| **Client hỗn hợp nhiều thành phần** | Có frontend public và backend giữ bí mật | SPA + BFF | Phải xác định **thành phần thực sự giao tiếp với AS** và nơi credential được giữ |

Theo RFC 6749, đặc tính confidential/public phải được xác định theo **triển khai thực tế**. Một ứng dụng web có JavaScript chạy trên browser không trở thành confidential chỉ vì có `client_id` hay một chuỗi được đặt tên `CLIENT_SECRET`.

### Ba phép xác minh độc lập

Ví dụ ứng dụng Orders Web:

1. **AS xác thực client:** `orders-web-backend` đưa bằng chứng hợp lệ tới token endpoint.
2. **AS quyết định phạm vi được cấp:** client và người dùng (khi có) có quyền nhận `orders:read` dành cho Orders API hay không?
3. **RS xác minh access token và quyền truy cập:** Orders API kiểm tra token còn hoạt động, đúng audience/scope, và principal được phép xem `order-42`.

Một client được xác thực hoàn hảo vẫn có thể bị AS từ chối `scope=payments:admin`, và một access token có `orders:read` vẫn có thể bị RS từ chối khi cố đọc đơn hàng của tenant khác.

## 2. Vị trí của client authentication trong OAuth 2.0

Xem xét một luồng authorization code với web backend:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Browser
    participant C as Confidential Web Client
    participant A as Authorization Server
    participant R as Orders API (Resource Server)
    U->>B: Chọn xem đơn hàng
    B->>C: Yêu cầu bắt đầu đăng nhập/cấp quyền
    C->>C: Tạo state và PKCE verifier/challenge
    C-->>B: Redirect đến AS /authorize
    B->>A: response_type=code + PKCE challenge
    A->>U: Xác thực và xin quyền nếu cần
    A-->>B: Redirect về client với code, state
    B->>C: Callback code, state
    C->>C: Kiểm tra state, issuer, ngữ cảnh và PKCE verifier
    C->>A: POST /token + code + code_verifier + client authentication
    A->>A: Xác thực client + kiểm tra code/PKCE/quyền
    A-->>C: Opaque access token
    C->>R: Authorization: Bearer <access token>
    R->>A: Introspection bằng credential/quyền của RS khi cần
    A-->>R: active, scope, aud, sub... theo hợp đồng
    R->>R: Kiểm tra audience, scope, thời hạn, ACL
    R-->>C: Dữ liệu hoặc lỗi truy cập
```

Sơ đồ cho thấy có **hai quan hệ xác thực khác nhau**:

- **Confidential client → AS/token endpoint:** AS xác thực client đang xin hoặc đổi token.
- **Resource Server → AS/introspection endpoint:** AS xác thực và **ủy quyền cho RS** đang yêu cầu biết trạng thái token. Credential của RS có thể được quản lý như OAuth client credential riêng, nhưng không được tự coi là credential của ứng dụng người dùng.

**Bearer access token** mà client gửi đến RS là một loại thông tin xác thực khác với `client_secret`/JWT assertion/certificate dùng để xác thực client tại AS. RS không nên yêu cầu gửi `client_secret` của client cùng mỗi request API, trừ khi có một giao thức riêng được thiết kế rõ và bảo vệ phù hợp.

## 3. Client identity, client authentication và user authentication khác gì?

| Khái niệm | Câu hỏi | Bằng chứng tiêu biểu | Nơi xử lý |
|---|---|---|---|
| **Client identification** | Ứng dụng tự xưng là client nào? | `client_id` | AS dùng để tra cấu hình; **chưa phải xác thực** |
| **Client authentication** | Bên gọi có chứng minh mình là client đã đăng ký không? | Secret, chữ ký private key, mTLS cert | AS/token endpoint hoặc endpoint yêu cầu xác thực client |
| **Resource owner authentication** | Người dùng nào đã đăng nhập? | Phiên xác thực, MFA, yếu tố đăng nhập | AS/Identity Provider theo luồng tương ứng |
| **Token validation** | Access token hiện tại có đủ điều kiện sử dụng? | Introspection hoặc kiểm tra JWT cục bộ | RS phối hợp với AS nếu cần |
| **Authorization** | Principal có quyền thực hiện hành động trên tài nguyên? | Scope, audience, tenant, ownership, ACL | AS khi cấp quyền và RS khi xử lý tài nguyên |

**`client_id` không phải bí mật.** Ai cũng có thể biết và gửi một client ID đã đăng ký; AS phải kiểm tra **bằng chứng xác thực** cho confidential client, không dùng điều kiện “client ID tồn tại trong database” để coi đã xác thực.

### Authorization code grant và client credentials grant

Trong **authorization code grant**, một confidential client có thể đổi code lấy token sau khi chứng minh danh tính với AS, trong khi client cũng phải gửi `code_verifier` đúng để đáp ứng PKCE. Client authentication **không thay PKCE**, và PKCE **không chứng minh một public client sở hữu client secret**.

Trong **client credentials grant**, chính client/service là bên yêu cầu quyền và **xác thực client là điều kiện của luồng**. Access token có thể đại diện cho service principal chứ không có người dùng tương tác. AS vẫn phải kiểm tra scope, audience và các chính sách của client.

## 4. Chuẩn bị trước khi xác thực confidential client

Một confidential client cần được **đăng ký với AS** cùng thông tin phù hợp. Cấu hình khái niệm:

```yaml
oauth_client:
  client_id: "orders-web-backend"
  client_type: "confidential"
  token_endpoint_auth_method: "client_secret_basic"
  redirect_uris:
    - "https://app.example.com/oauth/callback"
  grant_types:
    - "authorization_code"
    - "refresh_token"
  allowed_scopes:
    - "orders:read"
    - "orders:write"
  allowed_resources:
    - "https://api.example.com/orders"
  client_secret_ref: "secret-manager://oauth/orders-web-backend"
```

Đây là **mô hình minh họa**, không phải định dạng cấu hình chuẩn của mọi AS. Cần phân biệt:

- `client_id` xác định đối tượng đã đăng ký.
- `token_endpoint_auth_method` chỉ rõ **phương thức xác thực mà AS sẽ chấp nhận**.
- `client_secret_ref` chỉ là tham chiếu tới secret store; **không đưa giá trị secret thật vào source code**.
- `allowed_scopes` và `allowed_resources` ràng buộc quyền **được phép xin**, không đồng nghĩa các quyền **luôn được cấp**.
- `grant_types` giới hạn luồng mà client được dùng; không phải cứ chứng minh được danh tính thì được dùng mọi grant.

Trong môi trường production, còn cần quy định issuer/AS tin cậy, kết nối TLS, quản trị credential, thời hạn sử dụng, quy trình rotate và quyền gọi các endpoint như token, introspection, revocation.

## 5. Các phương thức xác thực confidential client phổ biến

| Phương thức | Bằng chứng | Ưu điểm | Điểm cần kiểm soát |
|---|---|---|---|
| **`client_secret_basic`** | Client ID/secret qua HTTP Basic ở token endpoint | Phổ biến, đơn giản, tương thích rộng | Secret chia sẻ, TLS, bảo vệ log và xoay vòng |
| **`client_secret_post`** | Client ID/secret trong form body POST | Có ở một số AS/client | Tránh nếu có phương thức tốt hơn; body dễ bị log khi cấu hình sai |
| **`client_secret_jwt`** | JWT assertion được ký bằng secret chung | Không gửi secret nguyên văn như Basic/Post trong từng request | Chất lượng secret, ký và kiểm tra claim, replay, quản lý khóa |
| **`private_key_jwt`** | JWT assertion do client ký bằng private key | Không cần AS lưu shared client secret; phù hợp quản lý khóa | KMS/HSM, public key/JWKS, thuật toán, `aud`, `exp`, `jti` và rotation |
| **mTLS client authentication** | Client chứng minh sở hữu private key của chứng chỉ TLS | Dựa trên xác thực ở kết nối TLS; có thể dùng với token ràng buộc chứng chỉ | PKI/certificate pinning theo policy, proxy TLS, renewal, availability |
| **Phương thức extension khác** | Theo hợp đồng AS | Hỗ trợ môi trường chuyên biệt | Chỉ dùng nếu cả client và AS hỗ trợ và kiểm thử bảo mật |

**Không có một phương thức phù hợp mọi nền tảng.** Quan trọng nhất là client dùng **chính phương thức AS đã đăng ký**, bằng chứng được xác minh đúng cách, không bị rò và không được “fallback” sang phương thức yếu hơn khi xác thực thất bại.

### `client_secret_basic` so với `client_secret_post`

Theo RFC 6749, client được cấp password/secret có thể dùng HTTP Basic; AS phải hỗ trợ cách này đối với client được cấp client password theo quy tắc của tiêu chuẩn. Cách đưa secret vào **request body** được hỗ trợ nhưng **không được khuyến nghị**, cần giới hạn cho tình huống client không thể sử dụng Basic hoặc chính sách AS đòi hỏi.

Không để secret trong **query string**, vì URL dễ đi vào history, proxy logs, analytics và referrer.

## 6. Xác thực bằng client_secret_basic

Một request token endpoint từ confidential client có thể dùng:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-cua-client-id-va-client-secret-duoc-encode-dung-chuan>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

Trong ví dụ, `Authorization` là **HTTP Basic để xác thực OAuth client tại AS**, không phải Bearer access token dùng với RS.

### Cách tạo Basic credentials đúng chuẩn

Theo **RFC 6749 mục 2.3.1**, client ID và client password cần được xử lý theo **`application/x-www-form-urlencoded`** trước khi đưa vào cấu trúc HTTP Basic. Sau đó AS giải mã và so khớp với thông tin client đăng ký.

Cách mô tả khái niệm:

```text
encoded_id     = form_url_encode(client_id)
encoded_secret = form_url_encode(client_secret)

basic_material = encoded_id + ":" + encoded_secret
basic_header   = "Basic " + BASE64(UTF8(basic_material))
```

Không phải cứ ghép chuỗi raw `client_id + ":" + secret` rồi Base64 là an toàn với mọi credential có ký tự đặc biệt. Hãy dùng thư viện OAuth đáng tin cậy và kiểm tra tương thích với AS.

### Dấu hiệu xác thực thành công

AS xác định client identity từ HTTP Basic và kiểm tra secret **trước khi** quyết định có cấp token hay không. Khi request `client_credentials` còn đáp ứng grant/scope/resource policy, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_N7r4mP2wL...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "inventory:read"
}
```

Token `opq_N7r4mP2wL...` ở đây là **opaque access token** minh họa. Nó **không chứng minh secret của client được nhúng trong token**. AS có thể lưu metadata liên kết token với `client_id`, scope, audience, hạn dùng và trạng thái thu hồi.

### Những lỗi dễ gặp

- Quên gửi Basic header vì interceptor HTTP xóa `Authorization`.
- Nhầm `Authorization: Bearer` với `Authorization: Basic` khi gọi token endpoint.
- Secret có dấu `:`, `+` hoặc ký tự Unicode và thư viện mã hóa sai.
- Client ID đúng nhưng secret đã rotate, bị thu hồi hoặc gửi nhầm môi trường.
- Secret bị log trong request debugging, reverse proxy hoặc lỗi exception.
- Dùng một secret chung cho hàng trăm ứng dụng, khiến khó khoanh vùng sự cố.

**Không dùng xác thực HTTP Basic cho API nghiệp vụ chỉ vì confidential client đã dùng Basic ở token endpoint.** Khi gọi RS, ứng dụng thông thường gửi **Bearer access token** đã được AS cấp.

## 7. Xác thực bằng client_secret_post và giới hạn của nó

Một số AS cho phép form body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-worker&client_secret=<secret>&scope=inventory%3Aread
```

Điểm khác biệt: credential nằm trong **body của request**, không nằm trong HTTP Basic header. Điều này có thể phù hợp một số hệ thống legacy nhưng cần kiểm soát log, API gateway, APM và tracing vì body dễ bị thu thập nếu bật ghi nội dung request.

**Không dùng đồng thời hai phương thức client authentication trong một request.** RFC 6749 yêu cầu client **không dùng nhiều hơn một phương thức xác thực trong cùng request**. Ví dụ gửi cả Basic header và `client_secret` trong body có thể bị AS từ chối vì mơ hồ hoặc sai chính sách.

### Khi nào không nên dùng client_secret_post?

- Khi đã có một thư viện hỗ trợ `client_secret_basic`, `private_key_jwt` hoặc mTLS đúng hợp đồng.
- Khi hệ thống ghi lại toàn bộ form body ở proxy/monitoring mà không đảm bảo secret redaction.
- Khi nhóm vận hành không thể quản lý vòng đời secret hoặc kiểm soát quyền đọc request logs.

Ngay cả khi credential đã được form-encode, **form encoding không phải mã hóa bảo mật**. Kết nối TLS và bảo vệ nơi lưu vẫn bắt buộc.

## 8. Xác thực bằng private_key_jwt

Phương thức **`private_key_jwt`** dùng một JWT assertion mà **confidential client ký bằng private key**. AS đã đăng ký hoặc tin cậy public key của client sẽ kiểm tra chữ ký và claim, qua đó xác thực client mà không cần một secret chia sẻ được gửi trực tiếp ở mỗi request.

Một token request minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread&client_id=inventory-worker&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<jwt-assertion-duoc-ky-boi-client>
```

**Đây không phải bearer access token**: `client_assertion` là bằng chứng xác thực tại token endpoint. Phần body ví dụ dùng form URL encoding của tham số assertion type; việc mã hóa chi tiết phải tuân thủ client library và endpoint.

### Các claim cần hiểu

Payload JWT assertion minh họa:

```json
{
  "iss": "inventory-worker",
  "sub": "inventory-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "iat": 1924988400,
  "exp": 1924988460,
  "jti": "unique-client-assertion-id-8f42"
}
```

| Claim | Vai trò | Điểm kiểm tra |
|---|---|---|
| `iss` | Bên tạo assertion | Phải nhận diện client theo quy tắc `private_key_jwt`/hợp đồng |
| `sub` | Chủ thể của assertion | Với JWT client authentication thường là client ID |
| `aud` | AS/token endpoint nhận assertion | Phải khớp audience mà AS yêu cầu; không ký cho endpoint tùy ý |
| `exp` | Thời điểm assertion hết hạn | AS từ chối assertion quá hạn |
| `iat` | Thời điểm tạo (khi có) | Kiểm soát clock skew và lifetime theo policy |
| `jti` | ID assertion (khi có) | Dùng cơ chế phát hiện replay theo chính sách |

Với phương thức này, AS phải kiểm tra **chữ ký và thuật toán được phép**, đối chiếu public key/JWKS **đã đăng ký của chính client**, xác minh các claim thời gian/audience và các ràng buộc khác. Không tin một URL khóa tùy ý nằm trong token để chọn khóa xác minh. Cần chính sách chống phát lại dựa trên `jti` hoặc cơ chế tương đương nếu AS yêu cầu.

**JWT assertion dùng để xác thực client khác JWT access token.** Trong module này, AS có thể xác thực client bằng JWT assertion nhưng vẫn **phát hành opaque access token** cho RS. Không có mâu thuẫn nào.

### Quản lý private key

- Tạo khóa trong môi trường được kiểm soát, ưu tiên **KMS/HSM** khi phù hợp.
- Giữ private key ở server; không đưa vào client public hoặc CI logs.
- Đăng ký public key/JWKS với AS theo một quy trình có thẩm quyền.
- Giới hạn thuật toán ký được phép và kiểm tra `kid` đúng khóa của client.
- Hỗ trợ key rotation với thời gian chuyển tiếp được kiểm soát.
- Giám sát lỗi chữ ký, sai `aud` và assertion hết hạn.

`private_key_jwt` giảm sự phụ thuộc vào shared secret, nhưng **không có nghĩa private key có thể được quản lý cẩu thả**. Nếu khóa bị đánh cắp, attacker có thể tạo assertion hợp lệ cho tới khi khóa bị vô hiệu và chính sách liên quan có hiệu lực.

## 9. Xác thực confidential client bằng mutual TLS (mTLS)

**Mutual TLS** cho phép cả hai phía kết nối xác thực bằng chứng thư và chứng minh sở hữu private key ở TLS handshake. Trong OAuth 2.0, **RFC 8705** mô tả mTLS client authentication và certificate-bound access tokens.

```mermaid
sequenceDiagram
    participant C as Confidential Client
    participant T as TLS/AS Gateway
    participant A as Authorization Server
    C->>T: Thiết lập TLS + client certificate
    T->>T: Kiểm tra chứng chỉ và bằng chứng private key
    T->>A: Ngữ cảnh mTLS đã xác minh qua kênh tin cậy
    C->>A: POST /token, grant_type=client_credentials
    A->>A: Ánh xạ certificate với client đã đăng ký
    A-->>C: Opaque access token nếu grant/policy hợp lệ
```

Sơ đồ minh họa cổng TLS có thể được triển khai cùng AS hoặc tách riêng; trong thực tế phải bảo đảm AS nhận **ngữ cảnh TLS đã xác minh** từ cổng qua một cơ chế bảo mật, không tin header chứng thư do Internet client tự tạo.

### Hai biến thể client authentication được tiêu chuẩn hỗ trợ

RFC 8705 mô tả:

1. **PKI mutual-TLS client authentication:** AS dựa trên quy tắc chứng thư theo cấu hình đã đăng ký, chain/các thuộc tính định danh được phép.
2. **Self-signed certificate mutual-TLS client authentication:** AS xác thực chứng chỉ self-signed đã đăng ký bằng khóa/certificate tương ứng, thay vì chỉ dựa trên một PKI CA chung.

Tùy phương thức, client còn phải gửi `client_id` trong request để AS biết bản đăng ký nào dùng để đối chiếu chứng chỉ. Các triển khai cần bám đúng profile, endpoint alias và hướng dẫn của AS.

### mTLS client authentication khác certificate-bound access token

Đây là điểm quan trọng:

- **mTLS client authentication** chứng minh client sở hữu khóa chứng chỉ **khi nói chuyện với AS**.
- **Certificate-bound access token** ràng buộc quyền dùng access token với một chứng chỉ phía client để **RS kiểm tra thêm bằng chứng khi sử dụng token**.

Hai tính năng có liên hệ nhưng **không tự động là cùng một việc**. Hệ thống có thể dùng mTLS để xác thực client tại token endpoint mà **không** phát hành certificate-bound access token; ngược lại, khi phát hành token ràng buộc chứng chỉ, AS và RS cần hợp đồng xác minh binding rõ ràng.

Với opaque access token, AS có thể cung cấp thông tin ràng buộc qua introspection, ví dụ metadata `cnf` theo profile/hợp đồng được hỗ trợ. RS phải kiểm tra **chứng chỉ TLS thực tế của request** có khớp bằng chứng ràng buộc không. Chỉ kiểm tra `active:true` là chưa đủ với token đã được phát hành dưới dạng sender-constrained.

### Cần kiểm tra gì khi vận hành mTLS?

| Rủi ro | Điều cần kiểm soát |
|---|---|
| Chứng chỉ hết hạn | Quản lý gia hạn trước hạn, cảnh báo và rollout có giai đoạn |
| Chain hoặc danh tính chứng thư không đúng | Kiểm tra theo policy đã đăng ký, không tin mọi chứng chỉ do CA bất kỳ cấp |
| TLS termination ở gateway | Ngữ cảnh xác thực phải được chuyển an toàn, ngăn header spoofing |
| Nhiều instance client | Cấp phát, giới hạn và xoay chứng chỉ/khóa phù hợp |
| Lộ private key | Thu hồi/đổi khóa, chặn client bị mạo danh, điều tra token đã cấp |
| Xoay chứng chỉ khi token bound vẫn sống | Đánh giá ảnh hưởng tới token còn hạn và RS verification |
| AS/RS đa vùng | Kiểm tra consistency của cấu hình certificate và revocation |

## 10. Confidential client vẫn nên sử dụng PKCE

Một nhầm lẫn phổ biến là **“client đã có secret thì authorization code không thể bị đánh cắp hoặc đổi trái phép”**. Client authentication làm attacker khó giả mạo client ở token endpoint, nhưng **PKCE** tạo thêm ràng buộc giữa authorization request và token exchange.

Trong authorization code grant:

1. Client tạo `code_verifier` ngẫu nhiên có entropy cao.
2. Client gửi `code_challenge`, thường theo `S256`, trong authorization request.
3. AS gắn challenge với authorization code.
4. Client gửi `code_verifier` khi đổi code.
5. AS kiểm tra verifier tạo đúng challenge **và** xác thực confidential client theo phương thức đăng ký.

```text
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
```

Ví dụ request đổi code với cả PKCE và Basic:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=cd_8Hk1p2...&redirect_uri=https%3A%2F%2Fapp.example.com%2Foauth%2Fcallback&code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

**Cùng một request có client authentication và PKCE không vi phạm quy tắc “một phương thức xác thực client”**: PKCE là **ràng buộc authorization code**, không phải phương thức thay thế secret/mTLS/private-key JWT trong phân loại client authentication.

Ngoài PKCE, client vẫn phải kiểm tra `state` hoặc biện pháp liên kết giao dịch thích hợp, issuer trong môi trường nhiều AS, `redirect_uri` và thời hạn/một lần dùng của code.

## 11. Client credentials grant: xác thực client nhưng không tự cấp mọi quyền

**Client credentials grant** là luồng thường gặp cho confidential client trong giao tiếp service-to-service. Ví dụ worker đồng bộ kho gọi AS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <inventory-worker-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

Sau khi client được xác thực, AS còn phải kiểm tra:

- `inventory-worker` có được đăng ký dùng `client_credentials` không?
- Scope `inventory:read` có được phép trong chính sách của client không?
- Token sẽ dùng cho resource/audience nào?
- Tenant/service principal của client có được truy cập môi trường dữ liệu yêu cầu không?
- Token có lifetime, binding và quy tắc thu hồi nào?

AS có thể từ chối scope hoặc audience dù credential hợp lệ. Một response được phép:

```json
{
  "access_token": "opq_s8L4wN6q...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

**Không giả lập một người dùng cuối bằng `sub=user-admin` chỉ vì client đã được xác thực.** Trong M2M, principal phù hợp thường là client/service. RS phải có chính sách rõ để xử lý token không liên quan đến người dùng tương tác.

### Scope và audience có quan hệ thế nào?

| Điều kiện | Câu hỏi RS/AS cần trả lời |
|---|---|
| **Client authentication** | Đây có đúng `inventory-worker` đã đăng ký không? |
| **Grant policy** | Client có được xin token bằng client credentials không? |
| **Scope** | Token được cấp `inventory:read` hay `inventory:write`? |
| **Audience** | Token này chỉ dành cho Inventory API hay có thể dùng ở API khác? |
| **Token state** | Token còn hoạt động, chưa hết hạn hoặc bị thu hồi? |
| **Business authorization** | Service này có được đọc dữ liệu kho thuộc tenant cụ thể không? |

**Client authentication là điều kiện ở giai đoạn phát hành, không tự thay thế các điều kiện còn lại ở Resource Server.**

## 12. Xác thực client khi sử dụng refresh token và revocation

Một confidential client có thể nhận **refresh token** khi chính sách AS và grant phù hợp. Refresh token được gửi về **token endpoint** để xin access token mới. Confidential client vẫn phải xác thực theo phương thức đã đăng ký, trừ khi có một hợp đồng/protocol khác được xác định hợp lệ.

Request minh họa:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_Q7p9J4...
```

AS cần:

1. Xác thực client theo credential đã đăng ký.
2. Kiểm tra refresh token có hợp lệ, còn hạn, không bị thu hồi và thuộc đúng client/grant.
3. Giới hạn scope/resource của access token mới theo grant và chính sách.
4. Xử lý rotation/replay detection nếu thiết kế áp dụng; không trả token cho client mạo danh.
5. Bảo vệ response và tránh log raw refresh/access token.

**Client authentication thành công không cho phép dùng refresh token của client khác.** Refresh token phải ràng buộc với client/grant được cấp.

### Revocation endpoint

Theo **RFC 7009**, một client có thể gửi yêu cầu thu hồi token tới AS. AS có thể yêu cầu xác thực client khi thích hợp và phải bảo vệ việc thu hồi đúng miền token/client. Ví dụ:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_s8L4wN6q...&token_type_hint=access_token
```

**Thu hồi client secret** và **thu hồi access token đã phát hành** là hai hoạt động có thể liên quan nhưng **không mặc nhiên là một**. Nếu secret bị lộ, đội vận hành cần xác định có phải thu hồi các access/refresh token hiện có, phiên/grant liên quan và credential khác hay không. Quyết định phụ thuộc chính sách AS, threat model và yêu cầu chấm dứt phiên.

## 13. Resource Server introspect token bằng danh tính nào?

Với opaque access token, RS thường phải xác minh token thông qua **RFC 7662 Token Introspection**. Đó là một quan hệ khác với confidential client đang xin token.

Ví dụ Orders API:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-orders-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_N7r4mP2wL...&token_type_hint=access_token
```

AS xác thực **Orders RS** và quyết định RS có quyền introspect token trong ngữ cảnh ấy không. Response minh họa:

```json
{
  "active": true,
  "client_id": "orders-web-backend",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

**`client_id` trong response** có thể xác định **client được cấp token**, không nhất thiết là `client_id` của RS đang gọi introspection. Đây là hai danh tính khác nhau.

| Danh tính | Vai trò | Ví dụ |
|---|---|---|
| OAuth client được cấp access token | Bên nhận token và gọi API | `orders-web-backend` |
| Resource Server caller của introspection | Bên hỏi trạng thái token ở AS | `orders-rs` |
| Subject/principal | Người dùng hoặc ứng dụng mà quyền liên quan đến | `user-123` |
| Issuer/Authorization Server | Bên xác nhận trạng thái và metadata | `https://auth.example.com` |

### Introspection không thay kiểm tra audience và scope

RS không được chỉ thấy `active:true` rồi trả dữ liệu. Nó cần kiểm tra:

- Response đến từ AS được tin cậy.
- `active` có giá trị boolean `true`.
- Audience dành cho Orders API; token cấp cho Billing API không được dùng thay.
- Scope `orders:read` phù hợp endpoint đang gọi.
- Time constraints và lifetime theo hợp đồng.
- Principal được phép xem đơn hàng cụ thể, đúng tenant/ownership/ACL.

Theo RFC 7662, `active` là trường bắt buộc, còn `scope`, `aud`, `sub`, `iss`, `exp` là metadata tùy chọn. Nếu RS cần những thông tin này nhưng AS không cung cấp bằng chứng đáng tin cậy tương đương, **không tự cấp quyền**.

## 14. Quản trị secret, private key và certificate trong production

Một confidential client chỉ thực sự confidential nếu **thông tin xác thực được bảo vệ trong suốt vòng đời**.

### Lưu credential ở đâu?

| Loại credential | Nơi lưu ưu tiên theo môi trường | Điều không nên làm |
|---|---|---|
| Shared client secret | Secret manager/vault hoặc cơ chế bảo vệ runtime phù hợp | Hardcode trong source/repo, frontend, Docker image public |
| Private key cho `private_key_jwt` | KMS/HSM hoặc file khóa được mã hóa và hạn chế quyền, theo risk model | Ghi khóa vào logs, CI artifact hoặc mã mobile |
| mTLS private key/cert | Kho khóa được bảo vệ, certificate manager và cấu hình TLS server-side | Sao chép khóa riêng vào image/tệp chung không được kiểm soát |
| Credential introspection của RS | Kho secret riêng của RS, tách scope quyền | Dùng chung secret của application client với mọi RS |
| Refresh token | Token store ở backend với quyền truy cập tối thiểu | Đưa refresh token vào URL, log, telemetry |

Giá trị secret nằm trong **environment variable** có thể thuận tiện, nhưng cũng có thể lộ qua process dump, debug, cấu hình deployment hoặc quyền đọc môi trường. Đây là một lựa chọn cần quản lý threat model, không tự động an toàn chỉ vì biến có tên `CLIENT_SECRET`.

### Nguyên tắc quản trị credential

1. **Một danh tính/credential theo ứng dụng và môi trường:** dev/staging/prod không chia sẻ cùng secret.
2. **Least privilege:** client được đăng ký đúng grant types, scopes, audiences và endpoint permissions.
3. **Quyền đọc secret tối thiểu:** chỉ workload cần xác thực mới được giải mã/sử dụng.
4. **Luân chuyển khóa/secret:** lên lịch rotation và hỗ trợ chuyển tiếp an toàn nếu AS cho phép.
5. **Xử lý credential bị lộ:** vô hiệu hóa, rà soát token/grant, audit, kiểm tra truy cập bất thường.
6. **Tách log và telemetry:** không ghi header `Authorization`, client assertion, private key hay raw bearer token.
7. **Bảo vệ bản sao:** backup, crash dump, snapshot, hệ thống support/debug không được làm lộ credential.
8. **Kiểm thử khôi phục:** AS failover hoặc certificate rotation không tự tạo trạng thái mở quyền.

### Xoay vòng secret không gián đoạn

Ví dụ kế hoạch rotation `client_secret_basic` khi AS hỗ trợ **hai secret đồng thời**:

```text
T0: AS đang chấp nhận secret-A
T1: Đăng ký secret-B nhưng giữ secret-A có giới hạn
T2: Cập nhật client instances dùng secret-B
T3: Xác nhận mọi instance gọi token endpoint thành công với secret-B
T4: Vô hiệu hóa secret-A
T5: Theo dõi invalid_client và các instance cũ
```

Không phải AS nào cũng hỗ trợ **song song hai secret**; phải tuân thủ khả năng thực tế của AS. Với `private_key_jwt`, rotation thường liên quan việc công bố/đăng ký public key mới và rút key cũ. Với mTLS, rotation cần xét các **certificate-bound access token còn sống**, nếu có.

**Không kéo dài vô hạn thời gian chấp nhận secret/key cũ** chỉ để tránh lỗi triển khai. Cửa sổ chuyển tiếp cần được quản trị và đo lường.

## 15. Lỗi xác thực client và mã lỗi OAuth

Ở **token endpoint**, mã lỗi có ý nghĩa khác với lỗi access token ở **Resource Server**. Đọc đúng ranh giới giúp không chẩn đoán sai.

| Tình huống | Endpoint | Lỗi thường gặp | Nguyên nhân chính |
|---|---|---|---|
| Client ID đúng nhưng secret/private-key JWT/cert sai | AS token endpoint | `invalid_client` | Client authentication thất bại |
| Thiếu client authentication khi bắt buộc | AS token endpoint | `invalid_client` | Không chứng minh được client |
| Code hết hạn/đã dùng lại hoặc PKCE verifier sai | AS token endpoint | `invalid_grant` | Grant/code không hợp lệ; không phải mặc nhiên sai client secret |
| Scope client yêu cầu không được phép | AS | `invalid_scope` | Quyền yêu cầu không hợp lệ |
| Grant type không được hỗ trợ | AS token endpoint | `unsupported_grant_type` | AS không hỗ trợ luồng đó |
| Client được xác thực nhưng không được phép dùng grant type | AS token endpoint | `unauthorized_client` | Chính sách client/grant |
| RS nhận opaque access token đã bị thu hồi hoặc AS trả `active:false` | RS | `401`, `invalid_token` khi phù hợp | Token không hoạt động |
| RS thấy token active nhưng thiếu scope | RS | `403`, `insufficient_scope` khi phù hợp | Quyền API không đủ |
| RS không introspect được vì AS timeout | RS | `503` hoặc lỗi phụ thuộc phù hợp | Không có kết luận token mới |

Theo **RFC 6749 mục 5.2**, khi client thử xác thực bằng **`Authorization` HTTP header** nhưng thất bại, AS phải trả **HTTP 401** cùng **`WWW-Authenticate`** phù hợp. Một số trường hợp `invalid_client` khác có thể có status khác theo quy tắc tiêu chuẩn và triển khai.

Ví dụ response minh họa:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth-token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_client"}
```

Không trả thông báo “secret đúng nhưng hết hạn 4 ngày” hay chi tiết đủ giúp attacker dò tài khoản/credential. AS nên log an toàn loại lỗi nội bộ, correlation ID và client ID đã được xác định trong phạm vi quyền cho phép, không log raw secret.

### Không biến lỗi AS thành token không hợp lệ

Giả sử RS gọi introspection và AS trả HTTP 401 vì **credential của RS sai**. Điều đó **không chứng minh access token của người dùng invalid**. RS phải từ chối vì không thể xác minh, nhưng nên phân loại **lỗi xác thực RS–AS** thay vì yêu cầu người dùng đăng nhập lại vô hạn.

Tương tự, nếu confidential client không xin được access token do `invalid_client`, xử lý đúng là sửa credential hoặc cấu hình client, **không sửa scope ở Resource Server** để bỏ qua xác thực.

## 16. Phân biệt client authentication với sender-constrained access token

Một confidential client được AS xác thực không có nghĩa access token mang đi gọi API **chỉ có thể được client đó sử dụng**.

Với bearer token:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_N7r4mP2wL...
```

Nếu token bị lấy cắp và còn hiệu lực, bên giữ token có thể thử phát lại tại RS. Việc AS biết `orders-web-backend` đã xác thực bằng secret lúc phát token **không giúp RS tự chứng minh người đang cầm bearer token là backend đó**.

Có thể dùng **sender-constrained access token** khi yêu cầu giảm replay:

- **mTLS certificate-bound access token** theo RFC 8705: RS kiểm tra binding với chứng chỉ TLS ở API request.
- **DPoP** theo RFC 9449: RS kiểm tra proof of possession và binding khóa theo profile, gồm chữ ký và các trường/chống replay cần thiết.

**DPoP không mặc nhiên là phương thức xác thực confidential client tại token endpoint.** Nó là cơ chế bằng chứng bên gửi cho token theo giao thức; một client còn có thể phải xác thực bằng secret/private-key JWT/mTLS đúng phương thức được đăng ký.

Trong introspection, nếu token được ràng buộc sender, AS có thể công bố metadata binding theo hợp đồng; RS không thể chỉ đọc `active:true` rồi bỏ kiểm tra chứng minh sở hữu khóa.

## 17. Khi client authentication hoạt động nhưng opaque token vẫn cần xác minh

Giả sử `orders-web-backend` dùng `private_key_jwt` thành công và nhận opaque access token:

```json
{
  "access_token": "opq_R4q7tF9...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Khi client gửi token tới Orders API, AS không chuyển toàn bộ quá trình xác thực client thành một bằng chứng vĩnh viễn. RS phải xác minh **access token cụ thể**, bởi:

- Token có thể **hết hạn** sau `expires_in`/`exp`.
- AS có thể **thu hồi** token trước hạn, ngay cả khi client credential vẫn còn hợp lệ.
- Client được xác thực có thể đã nhận token cho một **audience khác**.
- Token có thể chỉ có `orders:read` trong khi API yêu cầu `orders:write`.
- Principal có thể mất quyền trên một đơn hàng trong khi token còn active.
- Cache introspection có thể giữ trạng thái cũ trước khi AS thu hồi.

### Dòng thời gian thu hồi minh họa

```text
10:00:00  Confidential client xác thực thành công; AS phát token T
10:00:05  RS introspect T -> active: true, cache 30 giây
10:00:12  AS thu hồi T
10:00:20  RS có thể dùng cache còn hạn theo chính sách
10:00:35  Cache hết TTL
10:00:36  RS introspect lại -> active: false -> từ chối T
```

Trong ví dụ, việc RS thấy thu hồi trễ khoảng **24 giây** so với thao tác tại AS. Đó là tradeoff của cache, không phải bằng chứng rằng xác thực client khi phát hành thất bại.

### Quy tắc caching không được quên

| Quy tắc | Lý do |
|---|---|
| Cache introspection theo issuer/AS, RS caller, audience, tenant và ngữ cảnh ảnh hưởng kết quả | Tránh dùng metadata sai miền tin cậy |
| Không cache `active:true` vượt `exp` đáng tin cậy | Tránh chấp nhận token đã hết hạn |
| TTL dương có giới hạn rõ theo yêu cầu thu hồi | Giới hạn cửa sổ chấp nhận token bị thu hồi |
| Không cache timeout/HTTP 5xx/HTTP 401 của AS thành `active:false` | Lỗi phụ thuộc khác kết quả token không hoạt động |
| Không tự dùng stale quá TTL khi AS mất kết nối | Thiếu bằng chứng không đồng nghĩa token active |
| Tách cache token và cache quyền nghiệp vụ | Scope/token state có thể không phản ánh ACL hiện hành |

Lưu ý tuân thủ các HTTP cache directive như `Cache-Control` và hợp đồng AS–RS. Nếu AS yêu cầu `no-store`, không tự bỏ qua chỉ dẫn để tăng cache hit mà không có thiết kế được thẩm định.

## 18. Kiến trúc bảo mật: đừng để một client bị lộ kéo sập ranh giới tin cậy

Một confidential client bị chiếm quyền hoặc lộ credential có thể dẫn tới attacker xin token trong **phạm vi mà client được cấp**. Vì vậy, thiết kế cần giới hạn **mức ảnh hưởng** của mỗi danh tính client.

```mermaid
flowchart TD
    A["Workload/service instance"] --> B["Secret manager hoặc khóa HSM/KMS"]
    A --> C["AS token endpoint"]
    B --> A
    C --> D{"Client authentication hợp lệ?"}
    D -- "Không" --> E["invalid_client; không cấp token"]
    D -- "Có" --> F{"Grant, scope, audience, tenant được phép?"}
    F -- "Không" --> G["Từ chối cấp quyền"]
    F -- "Có" --> H["Phát opaque access token với lifetime giới hạn"]
    H --> I["Resource Server nhận Bearer"]
    I --> J["Introspection/cache còn hạn"]
    J --> K{"Token active + đúng aud/scope + ACL?"}
    K -- "Không" --> L["Từ chối truy cập"]
    K -- "Có" --> M["Xử lý tài nguyên được phép"]
```

Các lớp phòng vệ quan trọng:

1. **Mỗi workload có client identity riêng** thay vì chia sẻ một secret dùng cho cả nền tảng.
2. **Allowed scopes và audiences tối thiểu**, tránh dùng `*` hoặc quyền admin cho worker thông thường.
3. **Grant types giới hạn**, ví dụ batch service không cần authorization code grant nếu chỉ dùng client credentials.
4. **Endpoint permissions rõ ràng**, một client xác thực được không mặc định có quyền introspect mọi token.
5. **Credential rotation và emergency revocation** với quy trình vận hành, không để secret tồn tại vô thời hạn.
6. **Giám sát thay đổi IP/workload/độ lệch tải cấp token**, phát hiện credential bị lạm dụng.
7. **Token lifetime và thu hồi** phù hợp rủi ro; AS có thể thu hồi token/grant khi phát hiện xâm nhập theo chính sách.
8. **Kiểm tra tại RS** vẫn đầy đủ, kể cả token từ client nội bộ.

**Không nên gửi client secret cùng opaque token đến RS** rồi mong RS xác thực lại client bằng secret đó. Đó là tăng bề mặt lộ credential. RS xác minh token bằng đúng giao thức, còn các yêu cầu proof-of-possession phải thiết kế riêng.

## 19. Xử lý sự cố client authentication và khả năng chịu lỗi

### Tình huống AS/token endpoint bị lỗi

Nếu confidential client đang xin access token và AS timeout, không có bằng chứng AS đã cấp token mới. Client không được tự chế một access token bằng `client_id` hoặc tạo bearer token rỗng để gọi API.

Một quy trình phù hợp:

- Áp dụng **timeout** và **retry có giới hạn** cho lỗi tạm thời.
- Chỉ retry các request theo ngữ nghĩa an toàn; với thao tác tạo token, cân nhắc request ID, idempotency/hợp đồng AS khi cần để không gây cấp token ngoài dự kiến.
- **Không retry** liên tục với `invalid_client` hoặc secret sai; cần sửa credential hoặc cấu hình.
- Có metrics để phân biệt lỗi 401 do client authentication với 5xx/timeout.
- Duy trì token **còn hiệu lực được phép sử dụng** theo chính sách; không sử dụng token hết hạn hoặc đã biết bị thu hồi.
- Dùng circuit breaker/backoff để tránh gây bão request khi AS suy giảm.

### Tình huống RS/introspection bị lỗi

Nếu client đã có opaque access token nhưng RS không liên hệ được AS để introspect:

```text
RS has valid positive introspection cache:
    use within permitted TTL and recheck audience/scope/ACL

RS has no valid cache and AS is unavailable:
    do not grant access
    return appropriate dependency error (for example HTTP 503)

RS receives active:false from trusted AS:
    reject access token

RS receives active:true with insufficient metadata:
    do not infer missing scope/audience; reject or handle contract error
```

**Không gộp “client authentication failed at token endpoint” với “token introspection unavailable at RS”**. Hai lỗi cần owner khắc phục khác nhau và mã lỗi khác nhau.

### Tình huống secret đã rotate nhưng một instance vẫn dùng secret cũ

Những instance còn secret cũ có thể nhận `invalid_client`. Không nên tự bật `client_secret_post` hoặc bỏ xác thực để “cứu” lưu lượng. Cần rolling deployment, kiểm tra trạng thái secret trên từng workload, làm sạch cache cấu hình và hoàn tất rotation đúng quy trình.

### Bảng sự cố và hướng chẩn đoán

| Triệu chứng | Nguồn có thể | Điều cần kiểm tra đầu tiên |
|---|---|---|
| Toàn bộ request token trả `invalid_client` | Secret/key/cert sai hoặc cấu hình AS đổi | Credential ref, phương thức đã đăng ký, thời gian hết hạn |
| Chỉ một instance lỗi `invalid_client` | Rotation chưa đồng bộ, workload cũ | Bản triển khai, secret version, cert version |
| `private_key_jwt` sai `aud` hoặc `exp` | Client assertion tạo sai | Audience AS yêu cầu, đồng hồ, lifetime và key |
| mTLS handshake fail | Certificate/CA/transport | Cert chain, expiry, TLS termination và routing |
| Token endpoint trả `invalid_grant` | Code/redeem/PKCE/refresh token | Không mặc định đổ lỗi client secret |
| Client lấy được token nhưng RS trả 403 | Scope/ACL không đủ | Granted scope thực tế và quyền nghiệp vụ |
| Client lấy được token nhưng RS trả 401 | Token invalid/expired/revoked/sai audience tùy policy | Introspection/response RS, không lộ raw token |
| RS trả 503 do AS introspection lỗi | Dependency xác minh | RS credential, AS health, cache TTL, network |
| Sau khi thu hồi client secret token cũ vẫn active | Chính sách AS không tự thu hồi access tokens | Revocation theo client/grant và TTL RS |

## 20. Ví dụ end-to-end: Inventory Worker và Orders Web

Hệ thống có hai confidential clients:

| Client | Phương thức xác thực | Grant | Scope được phép | Audience |
|---|---|---|---|---|
| **Inventory Worker** | `private_key_jwt` | `client_credentials` | `inventory:read` | Inventory API |
| **Orders Web Backend** | `client_secret_basic` hoặc mTLS tùy đăng ký | `authorization_code`, `refresh_token` | `orders:read`, `orders:write` | Orders API |

### Kịch bản A — Inventory Worker được cấp token

1. Worker tạo signed client assertion bằng private key an toàn.
2. Worker gọi token endpoint với `grant_type=client_credentials` và `scope=inventory:read`.
3. AS xác minh assertion/claim/audience, client registration và chính sách scope/resource.
4. AS phát opaque access token 5 phút, liên kết client, scope và audience Inventory API.
5. Worker gửi Bearer token đến Inventory API.
6. Inventory API introspect và chỉ cho phép đọc trong tenant/dataset được cấp.

Nếu worker gửi token này đến Orders API, **audience không phù hợp**, dù worker đã xác thực thành công với AS.

### Kịch bản B — Orders Web Backend đổi authorization code

1. Backend khởi tạo authorization request với PKCE S256 và `state`.
2. Người dùng hoàn tất đăng nhập/consent theo chính sách AS.
3. Backend nhận authorization code tại redirect URI đã đăng ký, kiểm tra `state`.
4. Backend đổi code qua token endpoint, gửi `code_verifier` và **xác thực confidential client** bằng phương thức đã đăng ký.
5. AS kiểm tra code một lần, PKCE, client, redirect URI, grant và quyền; sau đó cấp opaque access token cho Orders API.
6. Orders API introspect token và kiểm tra `orders:read` cùng quyền trên đơn hàng cụ thể.

Nếu client secret bị lộ sau khi cấp token, không được suy luận token hiện tại **tự thu hồi ngay**. Cần xem lại chính sách AS và thực hiện incident response theo mức độ rủi ro.

### Kịch bản C — RS introspect bằng credential độc lập

Orders API có credential introspection riêng, không dùng client secret của Orders Web Backend. AS chỉ công bố metadata mà Orders API được phép xem. Khi nhận token do Inventory Worker tạo, AS có thể trả `active:false` trong ngữ cảnh Orders API nếu đó là chính sách, hoặc trả metadata để RS từ chối do audience không đúng. **Không dùng kết quả từ một RS để mặc định cấp quyền ở RS khác**.

## 21. Bộ kiểm thử xác thực confidential client

Kiểm thử nên có cả **hành vi AS** và **hành vi RS** sau khi AS cấp opaque token. Các trường hợp quan trọng:

| # | Trường hợp | Kết quả mong đợi |
|---:|---|---|
| 1 | `client_secret_basic` đúng, grant/scope hợp lệ | AS xác thực client và có thể cấp token |
| 2 | Client ID đúng, secret sai | `invalid_client`, không cấp token |
| 3 | Thiếu Basic/credential khi confidential client phải xác thực | `invalid_client`, không cấp token |
| 4 | Secret trống hoặc bị cắt | Không xác thực thành công |
| 5 | Client secret chứa ký tự `:`/`+`, thư viện Basic encode đúng | AS nhận đúng credential |
| 6 | Cùng lúc Basic header và `client_secret` trong body | Từ chối nhiều phương thức xác thực |
| 7 | Client đăng ký Basic nhưng gửi `client_secret_post` | Không âm thầm chấp nhận sai phương thức |
| 8 | Public SPA có secret hardcoded | Không được coi là confidential client thực sự |
| 9 | `private_key_jwt` chữ ký đúng/khóa đã đăng ký | AS tiếp tục kiểm tra claim/grant |
| 10 | JWT client assertion ký bằng khóa ngoài client registration | Từ chối |
| 11 | JWT client assertion `aud` sai | Từ chối |
| 12 | JWT client assertion `exp` hết hạn | Từ chối |
| 13 | JWT client assertion bị replay theo policy | Từ chối/chặn theo cơ chế replay |
| 14 | JWT client assertion dùng thuật toán không được phép | Từ chối |
| 15 | mTLS không có client certificate khi bắt buộc | Không xác thực thành công |
| 16 | mTLS cert hợp lệ TLS nhưng không khớp client registration | Từ chối client |
| 17 | mTLS TLS termination nhận header cert do client tự gắn | Không tin header giả mạo |
| 18 | Client credentials grant với đúng auth nhưng scope không được phép | Không cấp scope trái chính sách |
| 19 | Client credentials grant không được đăng ký cho client | `unauthorized_client` hoặc lỗi phù hợp |
| 20 | Authorization code đổi token với secret đúng nhưng PKCE sai | `invalid_grant`, không phát token |
| 21 | Authorization code đã dùng lần thứ hai | Từ chối token exchange |
| 22 | Confidential client đúng nhưng callback `state` không khớp | Client chặn trước token exchange |
| 23 | Refresh token thuộc client khác | Không cấp access token mới |
| 24 | Refresh token xin mở rộng scope ngoài grant cũ | Không cấp quyền mới |
| 25 | Client secret rotate, instance mới dùng secret mới | Token request thành công theo rollout |
| 26 | Instance cũ tiếp tục dùng secret đã bị vô hiệu | `invalid_client`, cảnh báo |
| 27 | Token phát hành active, sai audience tại RS | RS từ chối |
| 28 | Token active, đúng audience, thiếu scope | RS từ chối `insufficient_scope` |
| 29 | Token active và đúng scope, khác tenant/ACL | RS từ chối |
| 30 | Token bị thu hồi tại AS, cache RS hết hạn | RS introspect lại và từ chối |
| 31 | AS timeout khi RS cache miss | RS fail closed, không cấp quyền |
| 32 | AS introspection trả 401 vì credential RS sai | Không nhầm với `invalid_client` của application client |
| 33 | Bearer token bị đánh cắp, không có sender constraint | Xác nhận rủi ro replay và chính sách giảm thiểu |
| 34 | Certificate-bound opaque token thiếu đúng client cert tại RS | RS từ chối theo sender-constraining policy |
| 35 | Credential client bị lộ/thu hồi | Quy trình incident response xử lý token/grant theo chính sách, đo khả năng thu hồi |

**Assert cả side effect:** Khi xác thực client, xác minh token hoặc phân quyền thất bại, không có token trái phép được phát hành và không có dữ liệu nghiệp vụ nhạy cảm bị trả hoặc thay đổi.

### Ví dụ Given–When–Then

```text
Given:
  client_id = "inventory-worker"
  token_endpoint_auth_method = "private_key_jwt"
  AS registered public key K1
  allowed_scope = "inventory:read"

When:
  a request sends a JWT client assertion signed by unregistered key K2
  with grant_type=client_credentials

Then:
  AS rejects client authentication
  AS does not issue an access token
  no raw assertion/private key is logged
  metrics classify the event as client authentication failure
```

## 22. Checklist triển khai và vận hành

- [ ] Đã xác định chính xác **confidential hay public** theo nơi giữ credential thực tế.
- [ ] Confidential client được đăng ký đúng `client_id`, grant types, scopes, audiences và phương thức client authentication.
- [ ] Client ID không bị coi là bằng chứng xác thực.
- [ ] Token endpoint xác thực client bằng **đúng phương thức đã đăng ký** trước khi phát token.
- [ ] Không dùng đồng thời nhiều phương thức xác thực trong một request.
- [ ] `client_secret_basic` được encode đúng, truyền qua TLS; không đưa secret vào URL/log.
- [ ] `client_secret_post` chỉ dùng khi thật sự cần và AS hỗ trợ; kiểm soát log body.
- [ ] `private_key_jwt` được ký bằng khóa đăng ký, kiểm tra `iss`/`sub`/`aud`/`exp`, thuật toán và replay policy.
- [ ] mTLS kiểm tra cert/client registration; proxy không thể bị giả mạo header identity.
- [ ] Sender-constrained access token, nếu dùng, được RS kiểm tra binding/proof độc lập với client auth tại AS.
- [ ] Authorization code grant có PKCE S256, `state`/issuer/redirect URI và code một lần dùng.
- [ ] Client credentials chỉ cấp quyền trong scope/audience/client policy được đăng ký.
- [ ] Refresh token ràng buộc đúng client/grant; không tự thêm scope ngoài quyền ban đầu.
- [ ] Client secret/private key/certificate được giữ ở kho bảo mật, có least privilege, rotation, audit và incident response.
- [ ] Khi secret/key bị lộ, có quy trình quyết định thu hồi access/refresh token đã phát hành, không giả định tự động.
- [ ] RS introspection dùng credential và quyền **riêng**; không gửi credential của application client tới RS.
- [ ] Opaque access token được RS xác minh qua AS/cơ chế tin cậy, kiểm tra `active`, issuer, audience, scope, thời hạn và ACL/tenant.
- [ ] Cache introspection có TTL giới hạn và key đúng ngữ cảnh, không tự dùng stale sau `exp` hoặc cache lỗi AS như token inactive.
- [ ] AS lỗi và không có cache còn hạn dẫn tới fail closed, không cấp quyền ngầm.
- [ ] Có metrics phân biệt `invalid_client`, `invalid_grant`, `invalid_scope`, `invalid_token`, `insufficient_scope` và lỗi hạ tầng.
- [ ] Bộ kiểm thử phủ cả client auth failure, credential rotation, scope/audience mismatch, revocation, replay và failure-mode.

## 23. Câu hỏi tự kiểm tra

**1. Một SPA chứa `client_secret` trong JavaScript đã được minify. Nó có phải confidential client không?**

Không. Người dùng hoặc attacker có thể trích xuất secret từ mã phân phối và runtime. Minify không làm một secret trở thành bí mật; client là public nếu không giữ credential được bảo vệ đáng tin cậy.

**2. AS nhận `client_id=orders-web-backend` hợp lệ nhưng không có bằng chứng xác thực. Có nên cấp token cho confidential client không?**

Không. `client_id` chỉ định danh; AS phải yêu cầu và xác minh phương thức client authentication đã đăng ký.

**3. Confidential client dùng `client_secret_basic` thành công khi đổi authorization code. Có thể bỏ kiểm tra PKCE không?**

Không nên. Client authentication và PKCE bảo vệ các khía cạnh khác nhau. PKCE ràng buộc authorization code với giao dịch; AS phải thực thi PKCE khi nó được yêu cầu/đã đăng ký trong request.

**4. `private_key_jwt` dùng JWT. AS có bắt buộc phát JWT access token không?**

Không. JWT client assertion chỉ là **cách xác thực client**. AS có thể phát opaque access token; RS vẫn dùng introspection theo hợp đồng.

**5. Inventory Worker được xác thực bằng mTLS và nhận token có `inventory:read`. Có thể gửi token tới Billing API không?**

Không tự động. Billing API phải kiểm tra audience, scope và quyền nghiệp vụ; xác thực client tại AS không biến token thành token dùng cho mọi RS.

**6. Một attacker đánh cắp opaque bearer token của confidential client, trong khi client secret vẫn an toàn. RS có thể bị phát lại token không?**

Có thể, nếu bearer token còn hợp lệ và không có sender constraint hoặc kiểm soát khác chặn. Client authentication tại token endpoint không tự ràng buộc người cầm access token tại RS.

**7. AS từ chối client ở token endpoint bằng `invalid_client`. Điều đó có nghĩa mọi access token cũ của client đã bị thu hồi không?**

Không. Trạng thái access token cũ và phản hồi client authentication hiện tại là hai việc khác nhau. AS cần chính sách thu hồi phù hợp khi credential bị lộ/bị vô hiệu.

**8. RS gửi introspection và AS trả HTTP 401 do secret của RS sai. Có thể trả cho người dùng “access token hết hạn” không?**

Không nên. RS chưa có kết luận về token. Phải fail closed và phân loại lỗi credential/introspection của RS, không nhầm với token đã hết hạn.

**9. `client_secret_post` và `client_secret_basic` có thể dùng cùng lúc để “tăng an toàn” không?**

Không. OAuth 2.0 yêu cầu client không dùng nhiều phương thức client authentication trong cùng request. Chọn một phương thức phù hợp đã đăng ký và triển khai đúng.

**10. Token có `active:true`, scope đúng và issuer đúng, nhưng user không sở hữu order. Resource Server được cho phép không?**

Không. RS còn phải kiểm tra quyền trên dữ liệu cụ thể, tenant, ownership và các chính sách nghiệp vụ.

## Ghi nhớ

**Xác thực confidential client là cơ chế để Authorization Server biết chính xác ứng dụng hoặc dịch vụ nào đang yêu cầu token**, bằng secret, private-key JWT, mTLS hoặc phương thức đã đăng ký. Điều này chỉ an toàn khi credential được bảo vệ, xoay vòng và giới hạn quyền phù hợp; **client ID đơn lẻ không đủ**. Với authorization code grant, **PKCE và client authentication bổ sung nhau**. Với client credentials grant, client authentication không thay đánh giá grant, scope, audience và policy.

Khi AS phát hành **opaque access token**, Resource Server vẫn phải xác minh trạng thái qua introspection đáng tin cậy, kiểm tra audience, scope, thời hạn và quyền nghiệp vụ. **Thu hồi token, caching và sự cố AS** vẫn là vấn đề độc lập với việc client đã xác thực thành công. Để hệ thống an toàn, cần bảo vệ cả **client credential**, **access token**, **đường xác minh RS–AS** và **quyết định phân quyền cuối cùng tại RS**.

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636); [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
