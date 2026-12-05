# Xác thực client

## 1. Xác thực client trong OAuth 2.0 là gì?

Trong OAuth 2.0, **client** là ứng dụng xin quyền truy cập tài nguyên và sử dụng access token để gọi **Resource Server (RS)**. **Authorization Server (AS)** là hệ thống xử lý các grant, thực thi chính sách và phát hành token. **Xác thực client (client authentication)** là quá trình AS kiểm tra một client đang gọi endpoint có thực sự chứng minh được danh tính client đã đăng ký hay không, bằng phương thức xác thực được phép cho client đó.

Ví dụ: dịch vụ `billing-worker` cần lấy opaque access token để đọc hóa đơn từ Billing API. Nó gửi yêu cầu `client_credentials` tới token endpoint. AS phải xác thực chính dịch vụ `billing-worker` trước khi cấp token mang phạm vi `billing.read` và audience dành cho Billing API. Nếu chỉ dựa vào chuỗi `client_id=billing-worker` do người gọi tự khai báo, bất kỳ ai cũng có thể mạo danh dịch vụ.

Điểm cần nhớ:

- `client_id` là **định danh để tra cứu đăng ký**, không phải bí mật và không đủ làm bằng chứng xác thực.
- **Confidential client** có khả năng giữ thông tin xác thực hoặc sử dụng phương thức xác thực đáng tin cậy; AS có thể yêu cầu nó chứng minh danh tính.
- **Public client** (ứng dụng chạy trong trình duyệt, ứng dụng cài trên thiết bị người dùng, v.v.) nhìn chung **không thể giữ bí mật dùng chung** một cách tin cậy. Nó thường được AS nhận diện bằng `client_id` và ràng buộc grant bằng cơ chế thích hợp, nhưng không được xem là đã chứng minh danh tính chỉ bằng `client_id`.
- Xác thực client **khác** xác thực người dùng (*resource owner authentication*) và **khác** kiểm tra access token tại RS.
- **PKCE** bảo vệ việc đổi authorization code khỏi bị sử dụng bởi bên không có `code_verifier`; PKCE **không tự biến public client thành confidential client**.

Bài học thuộc chương **Authorization Server** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là cách AS xác thực client khi phát hành, làm mới, introspect hoặc thu hồi **opaque access token**, cùng các yêu cầu về scope, audience, thời hạn, caching và khả năng chịu lỗi.

## 2. Ba câu hỏi bảo mật khác nhau

Trước khi thiết kế endpoint, cần phân biệt những câu hỏi sau:

| Câu hỏi | Ai kiểm tra? | Bằng chứng/điều kiện thường dùng | Nếu nhầm lẫn sẽ xảy ra gì? |
| --- | --- | --- | --- |
| **Client nào đang gọi token endpoint?** | Authorization Server | Client secret, private key JWT, chứng chỉ mTLS hoặc cơ chế được AS chấp nhận | Bên ngoài mạo danh confidential client để xin token |
| **Người dùng nào đã xác thực và cho phép quyền gì?** | AS, có thể phối hợp Identity Provider | Phiên đăng nhập, yêu cầu ủy quyền, consent/chính sách, authorization code | Cấp token vượt quyền người dùng hoặc grant |
| **Access token này có được dùng tại API này không?** | Resource Server, thường hỏi AS qua introspection | `active`, issuer, audience, scope, thời hạn, quyền nghiệp vụ | API chấp nhận token sai đối tượng, hết hạn hoặc không đủ quyền |

Ví dụ: AS đã xác thực backend `billing-worker` thành công **không có nghĩa** backend đó được cấp mọi scope. Client authentication chứng minh caller là ai theo cấu hình AS; **authorization policy** mới quyết định grant nào, audience nào và scope nào được cấp. Tương tự, RS nhận `active: true` vẫn phải kiểm tra đúng audience và quyền đối với tài nguyên.

Trong OAuth 2.0, một AS có thể cấp token cho **client credentials grant** mà không có người dùng cuối. Vì vậy không được mặc định mọi token hoặc mọi lần xác thực client đều gắn với `sub` là mã người dùng.

## 3. Public client và confidential client

Phân loại client dựa vào **khả năng giữ an toàn phương thức xác thực trong môi trường thực tế**, không dựa đơn thuần vào tên ứng dụng.

| Loại client | Môi trường điển hình | Có thể giữ bí mật dùng chung? | Lựa chọn thường gặp |
| --- | --- | --- | --- |
| **Confidential client** | Backend server, daemon nội bộ có kiểm soát, dịch vụ server-to-server | Có, khi secret/khóa/chứng chỉ được quản lý an toàn | `client_secret_basic`, `private_key_jwt`, mTLS tùy AS |
| **Public client** | SPA chạy hoàn toàn trong browser, native/mobile app phát hành cho thiết bị người dùng | Không thể bảo đảm bí mật nhúng trong mã ứng dụng | Authorization Code + PKCE; không dựa vào secret nhúng |
| **Ứng dụng lai/BFF** | Browser tương tác với backend-for-frontend do nhà vận hành kiểm soát | Backend có thể là confidential client; browser vẫn là môi trường public | Backend lưu credential/token server-side, phân tách rõ trách nhiệm |

**Không nhúng client secret của confidential client vào JavaScript công khai, APK/IPA hoặc ứng dụng desktop**: người dùng hoặc kẻ tấn công có thể trích xuất. Việc obfuscate hay lưu secret trong mã nguồn biên dịch không tạo ra bảo đảm bí mật lâu dài.

Đối với public client:

1. AS biết `client_id` để tra cứu cấu hình, redirect URI và grant được phép.
2. Client dùng **Authorization Code + PKCE S256** khi thích hợp; AS kiểm tra authorization code, redirect URI và `code_verifier`.
3. AS không coi `client_id` hoặc một `client_secret` nằm trong ứng dụng cài đặt công khai là bằng chứng xác thực đáng tin.
4. AS giới hạn grant, scope, audience và chính sách refresh token phù hợp với mức tin cậy của client.

Đối với confidential client:

1. AS đăng ký ít nhất một phương thức xác thực phù hợp.
2. Client sử dụng credential tại endpoint được bảo vệ bằng TLS.
3. AS xác thực caller, sau đó **vẫn kiểm tra grant, scope, audience và quyền của client**.
4. Thông tin xác thực phải có vòng đời: cấp, phân quyền, lưu giữ, luân chuyển, thu hồi và kiểm toán.

## 4. Client Registry: AS cần biết điều gì trước khi xác thực?

AS phải có cấu hình đáng tin cậy cho từng client. Một bản ghi minh họa:

~~~yaml
client_id: billing-worker
client_type: confidential
token_endpoint_auth_method: private_key_jwt
grant_types:
  - client_credentials
allowed_scopes:
  - billing.read
allowed_audiences:
  - https://api.example.com/billing
access_token_format: opaque
access_token_ttl_seconds: 600
jwks_uri: https://billing.example.com/oauth-jwks.json
status: active
~~~

Đây là **mô hình dữ liệu ví dụ**, không phải định dạng Client Registry bắt buộc của RFC 6749. AS thực tế có thể dùng database, metadata do quy trình đăng ký client tạo ra hoặc một hệ thống IAM. URL `jwks_uri` trong ví dụ là metadata đã đăng ký và phải được kiểm soát chặt; không tải khóa từ một URL tùy ý do request gửi đến.

Các thuộc tính quan trọng:

- `client_id`, trạng thái hoạt động và loại client.
- Những grant/response type được phép, redirect URI và chính sách PKCE.
- `token_endpoint_auth_method` và thông tin xác minh tương ứng (hash của secret, public key/JWKS đáng tin cậy, chứng chỉ hoặc trust anchor).
- Scope, resource/audience, tenant và hạn mức token được phép cấp.
- Chính sách TTL, refresh token, revocation, rate limit và các điều kiện bảo mật khác.

**Khóa/chứng chỉ trong đăng ký không tự đồng nghĩa được phép cấp mọi token.** Một client có thể xác thực đúng nhưng vẫn bị chặn vì xin scope vượt mức, audience không hợp lệ hoặc grant không được phép.

RFC 7591 và RFC 7592 mô tả các khả năng đăng ký và quản lý đăng ký client động nếu AS hỗ trợ; nhiều tổ chức vẫn đăng ký thủ công để kiểm soát. Dù bằng cách nào, AS phải **ràng buộc cấu hình xác thực với một client cụ thể**, tránh nhầm client hoặc nhầm tenant.

## 5. Luồng client authentication tại token endpoint

Với confidential client, AS cần xác thực caller **trước khi cấp access token** theo grant. Sơ đồ minh họa cho dịch vụ dùng `client_credentials`:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Billing Worker (confidential client)
    participant AS as Authorization Server
    participant CR as Client Registry
    participant TS as Token Store
    C->>AS: POST /token: client_credentials + client auth
    AS->>CR: Tải phương thức, khóa/secret, grant, scope, audience
    CR-->>AS: Cấu hình đã đăng ký
    AS->>AS: Xác thực caller và kiểm tra client active
    AS->>AS: Xác thực grant, scope và resource được yêu cầu
    AS->>TS: Lưu opaque token, client_id, scope, audience, exp
    AS-->>C: access_token, token_type, expires_in
    C->>C: Lưu token an toàn trong thời hạn được phép
~~~

Một ví dụ phản hồi thành công:

~~~json
{
  "access_token": "opaque_R4...random-handle",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "billing.read"
}
~~~

Đây là chuỗi minh họa, **không phải credential có thể sử dụng**. `expires_in` chỉ thời gian còn hiệu lực tính bằng giây; giá trị 600 là chính sách ví dụ.

Thứ tự triển khai hợp lý là:

1. Bảo vệ TLS và giới hạn phương thức HTTP, kích thước request, tốc độ gửi.
2. Xác định cấu hình client bằng `client_id` hoặc danh tính được suy ra từ cơ chế xác thực; không tin các thuộc tính người gọi tự khai báo.
3. Kiểm tra client đang active và **phương thức xác thực đã đăng ký**; từ chối yêu cầu chứa nhiều phương thức xác thực mâu thuẫn.
4. Xác minh bằng chứng đúng phương thức (secret, chữ ký assertion hoặc chứng chỉ).
5. Kiểm tra grant được phép, chính sách scope, audience/resource và các ràng buộc theo grant.
6. Phát hành opaque token khó đoán, lưu trạng thái/ràng buộc rồi trả về qua kênh bảo vệ.

AS cần hạn chế **thông tin lỗi** đủ để client xử lý đúng mà không để bên ngoài liệt kê client, dò thông tin xác thực hoặc đoán trạng thái của token.

## 6. Các phương thức xác thực confidential client

OAuth và các đặc tả liên quan cho phép nhiều cơ chế. Việc AS hỗ trợ phương thức nào cần thể hiện rõ trong metadata/cấu hình và ràng buộc với Client Registry.

| Phương thức | Client chứng minh danh tính bằng gì? | Ưu điểm | Điều cần bảo vệ |
| --- | --- | --- | --- |
| **`client_secret_basic`** | `client_id` và secret qua HTTP Basic tại token endpoint | Dễ tích hợp, phổ biến | Secret là bí mật dùng chung; TLS, lưu an toàn, luân chuyển |
| **`client_secret_post`** | `client_id` và `client_secret` trong form body | Tương thích một số hệ thống cũ | Body có thể bị log; tránh dùng khi Basic hoặc cơ chế mạnh hơn khả dụng |
| **`client_secret_jwt`** | Assertion JWT ký bằng secret dùng chung | Không truyền secret thô trong mỗi request | Secret đủ mạnh, kiểm tra chữ ký/audience/time/jti, chống replay |
| **`private_key_jwt`** | Assertion JWT ký bằng khóa riêng của client | AS chỉ cần khóa công khai để xác minh | Bảo vệ private key, JWKS, thuật toán, xoay khóa và replay |
| **mTLS client authentication** | Chứng chỉ client xác thực ở lớp TLS | Có thể dùng hạ tầng chứng chỉ/HSM, không dùng shared secret | CA/trust anchor, ràng buộc chứng chỉ với client, vòng đời và proxy TLS |

Không phải mọi AS đều triển khai mọi phương thức. Client và AS cần thống nhất **đúng phương thức và endpoint**; không có cách suy từ `client_id` rằng secret hay khóa nào sẽ hợp lệ.

### 6.1. `client_secret_basic`

Theo RFC 6749, confidential client có password có thể dùng HTTP Basic tại token endpoint. Ví dụ:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64-of-encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=billing.read
~~~

Phần Basic là Base64 của cặp thông tin xác thực đã được mã hóa theo quy tắc HTTP Basic/OAuth; **Base64 không phải mã hóa giữ bí mật**. HTTPS là yêu cầu thiết yếu để bảo vệ credential khi truyền. Trong triển khai, các giá trị client ID và secret còn có quy tắc form-encoding trước khi kết hợp theo HTTP Basic được RFC 6749 §2.3.1 quy định; nên dùng thư viện OAuth chuẩn thay vì tự ghép chuỗi.

AS phải kiểm tra bí mật đúng với client đã đăng ký, trạng thái của client và phương thức `client_secret_basic`. Ghi log sự kiện xác thực mà **không lưu nguyên header `Authorization`**.

### 6.2. `client_secret_post`

Một số AS cho phép gửi secret trong form body:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=billing-worker&
client_secret=<secret-placeholder>
~~~

RFC 6749 cho phép cách đưa credential vào body trong các trường hợp được hỗ trợ nhưng **không khuyến nghị lựa chọn này nếu có HTTP Basic**. Các công cụ logging/monitoring thường thu thập body nên phải loại bỏ trường `client_secret`. Không đặt secret trong query string hoặc URL.

### 6.3. `private_key_jwt`

Client tạo một **client assertion JWT có chữ ký**, AS xác minh nó bằng public key đã đăng ký. Thay vì trình một shared secret, client chứng minh có quyền sử dụng private key.

Payload minh họa:

~~~json
{
  "iss": "billing-worker",
  "sub": "billing-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "iat": 1893455100,
  "exp": 1893455160,
  "jti": "unique-assertion-id-874"
}
~~~

Trong OAuth JWT client authentication (RFC 7523):

- `iss` và `sub` xác định client; với client authentication, thường **đều bằng `client_id`**.
- `aud` phải phù hợp với Authorization Server/token endpoint theo cấu hình được chấp nhận; không tin audience tùy ý do client tự đặt.
- `exp` giới hạn thời gian chấp nhận assertion. `iat` là thông tin hỗ trợ và có thể áp dụng thêm theo chính sách; tránh assertion sống dài.
- `jti` hỗ trợ chống replay; AS nên lưu dấu các assertion đã được dùng trong cửa sổ hợp lệ hoặc áp dụng cơ chế replay protection tương đương.
- AS chỉ chấp nhận **thuật toán ký được cấu hình**, chọn khóa từ đăng ký đáng tin cậy; không nhận thuật toán `none` hay tự tin một `jku`/`jwk` URL do request không tin cậy chỉ định.

Token request gửi assertion:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
client_id=billing-worker&
client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer&
client_assertion=<signed-client-assertion-jwt>
~~~

Không nhầm **client assertion JWT** với **JWT access token**. Client assertion chỉ dùng để chứng minh client ở token endpoint; AS **vẫn có thể phát hành opaque access token** cho RS. Hai token có mục đích, audience và thời hạn riêng.

### 6.4. mTLS client authentication

**Mutual TLS (mTLS)** yêu cầu client xuất trình chứng chỉ và chứng minh sở hữu khóa riêng trong bắt tay TLS. AS kiểm tra chuỗi chứng chỉ và cách chứng chỉ ánh xạ đến client đã đăng ký. RFC 8705 mô tả các phương thức như `tls_client_auth` và `self_signed_tls_client_auth`.

~~~mermaid
sequenceDiagram
    participant C as Confidential Client
    participant TLS as AS / TLS Gateway
    participant APP as OAuth Token Endpoint
    C->>TLS: TLS handshake + client certificate
    TLS->>TLS: Xác minh chứng chỉ và chứng minh sở hữu khóa
    TLS->>APP: Kênh bảo vệ + danh tính chứng chỉ đã xác thực
    APP->>APP: Ánh xạ chứng chỉ với client_id đăng ký
    APP-->>C: Token response sau khi kiểm tra grant/scope/audience
~~~

Nếu TLS được kết thúc tại proxy, **danh tính chứng chỉ chuyển đến AS phải đi qua ranh giới đáng tin cậy**; AS không được tin header `X-Client-Cert` do người dùng Internet tự gửi. Cần bảo vệ chứng chỉ, quy trình xoay chứng chỉ, kiểm soát CA và cấu hình trust store.

RFC 8705 còn hỗ trợ **certificate-bound access token** để ràng buộc việc sử dụng token với chứng chỉ của caller. Tuy nhiên, việc xác thực client bằng mTLS và việc phát hành **sender-constrained access token** là **hai quyết định cấu hình khác nhau**: có thể dùng mTLS để xác thực client mà token được cấp vẫn là Bearer nếu AS/RS không bật ràng buộc token.

### 6.5. DPoP không phải client authentication

**DPoP (RFC 9449)** là cơ chế proof-of-possession ở lớp ứng dụng giúp ràng buộc việc dùng token với một khóa của bên gửi. DPoP proof thường chứa chữ ký, thời điểm, định danh lần gửi và thông tin request; RS kiểm tra mối ràng buộc theo chuẩn và chính sách.

DPoP **không tự xác thực danh tính một confidential OAuth client tại token endpoint**. Một client có thể dùng DPoP để ràng buộc token, đồng thời vẫn phải thực hiện `private_key_jwt`, mTLS hoặc phương thức client authentication khác khi AS yêu cầu.

## 7. Xác thực client trong Authorization Code + PKCE

Client có người dùng đăng nhập đi qua hai nhóm bước: **ủy quyền người dùng** và **đổi authorization code lấy token**. Đừng dùng tên client làm bằng chứng rằng người dùng đã đồng ý hoặc code hợp lệ.

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Browser / người dùng
    participant C as Client
    participant AS as Authorization Server
    C->>C: Tạo state, code_verifier và code_challenge
    C->>AS: GET /authorize + client_id + redirect_uri + scope + PKCE
    AS->>B: Xác thực và consent nếu cần
    B-->>AS: Hoàn tất cấp quyền
    AS-->>C: Redirect với authorization code và state
    C->>AS: POST /token + code + code_verifier (+ client auth nếu confidential)
    AS->>AS: Kiểm tra client, code một lần, redirect URI, PKCE
    AS-->>C: Opaque access token theo scope/audience được cấp
~~~

Đối với **public client**, AS không thể coi embedded secret là bảo đảm danh tính. Dùng `client_id` để liên kết grant với đăng ký và **bắt buộc kiểm tra PKCE** theo chính sách; đồng thời kiểm tra `redirect_uri` đúng đăng ký và code chỉ dùng một lần.

Đối với **confidential client**, AS vừa xác thực client bằng phương thức đăng ký **vừa** xác minh authorization code, redirect URI và PKCE. **PKCE không thay thế yêu cầu client authentication của confidential client**.

Nếu một kẻ tấn công có authorization code của client khác, mã đó không được đổi sang token khi thiếu đúng ràng buộc client/redirect URI/verifier. Những cơ chế này bổ sung cho việc kiểm tra `state` và bảo vệ callback; không đơn giản hóa thành “có PKCE thì không cần kiểm tra gì thêm”.

## 8. Xác thực client khi refresh token, introspection và revocation

Xác thực client không chỉ xuất hiện lúc cấp token đầu tiên. AS còn cần xác định caller trong các hoạt động quản lý vòng đời token.

| Endpoint / thao tác | Caller | Kiểm tra phù hợp | Vì sao quan trọng với opaque token? |
| --- | --- | --- | --- |
| **`/token` — `client_credentials`** | Confidential client | Client auth, grant, scope, resource/audience | Cấp token cho danh tính dịch vụ đã xác thực |
| **`/token` — `authorization_code`** | Public hoặc confidential client | Client auth nếu confidential; code, redirect URI và PKCE theo chính sách | Chặn đổi code không đúng client |
| **`/token` — `refresh_token`** | Client có refresh token | Client auth nếu cần; ràng buộc refresh token với client, trạng thái grant, replay/rotation | Chặn client khác dùng refresh token bị đánh cắp |
| **`/introspect`** | RS/caller được AS cho phép | Xác thực và **phân quyền** caller truy vấn token/metadata | Ngăn lộ scope, subject và trạng thái token cho bên ngoài |
| **`/revoke`** | Client được phép | Xác định client theo quy tắc endpoint; quyền thu hồi token/grant | Không cho client bất kỳ thu hồi hoặc dò token khác |

### 8.1. Refresh token: ràng buộc với client

Giả sử confidential client `billing-dashboard` từng được cấp refresh token. Khi nó gửi request làm mới, AS kiểm tra **cả** refresh token **và** client authentication theo phương thức đã đăng ký.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=<refresh-token-placeholder>
~~~

AS phải từ chối refresh token đã thu hồi, hết hạn, bị replay hoặc **không thuộc client đang gọi**. Với public client không thể chứng minh một shared secret đáng tin cậy, thiết kế cần cơ chế như **refresh token rotation** hoặc sender-constrained refresh token theo RFC 9700 và chính sách của AS. Access token mới được cấp không mặc nhiên có scope rộng hơn grant ban đầu.

### 8.2. Introspection: Resource Server cũng phải được xác định

Khi RS nhận opaque token và gọi **RFC 7662 token introspection**, AS cần xác thực và phân quyền bên introspect:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Thông tin xác thực của RS tại introspection **không nhất thiết là cùng bộ credential dùng để một client xin token**. Nên cấp danh tính/quyền phù hợp cho từng RS, xác định token nào RS được phép tra cứu và những metadata nào được trả.

Ví dụ kết quả:

~~~json
{
  "active": true,
  "client_id": "billing-worker",
  "scope": "billing.read",
  "aud": ["https://api.example.com/billing"],
  "exp": 1893456000
}
~~~

Trong RFC 7662, `active` là trường Boolean cốt lõi; các metadata khác được trả nếu có và được phép tiết lộ. `client_id` giúp xác định client được cấp token nhưng **không thay thế kiểm tra audience/scope**. Nếu token không hoạt động hoặc AS không được phép tiết lộ trạng thái, có thể trả `{"active": false}`.

**Phân biệt ba trạng thái**:

- HTTP 200 với `active: true`: token đang hoạt động **theo AS**, RS vẫn kiểm tra audience/scope/quyền nghiệp vụ.
- HTTP 200 với `active: false`: token không được chấp nhận từ kết quả introspection.
- HTTP 401/403 hoặc lỗi xác thực RS, timeout, 5xx: **lỗi caller hoặc hạ tầng introspection**, không tự hiểu token có `active: true`.

### 8.3. Revocation: không công khai quyền thu hồi

RFC 7009 mô tả cách client gửi token đến revocation endpoint khi AS hỗ trợ:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=access_token
~~~

AS xác định caller và áp dụng ràng buộc client/grant trước khi thực thi chính sách thu hồi. Theo RFC 7009, phản hồi thành công thường không phân biệt token đã bị thu hồi với token không tồn tại để hạn chế lộ thông tin. Thu hồi access token không tự động có nghĩa thu hồi mọi refresh token hoặc phiên: phạm vi thu hồi phải có chính sách rõ.

## 9. Mô hình kiểm tra tại AS: trước khi cấp opaque token

Mã giả dưới đây cho thấy **client authentication là một bước đầu vào**, không phải toàn bộ quyết định cấp token:

~~~text
function handle_token_request(request):
    require_https_and_valid_http_request(request)

    registered_client = lookup_registered_client(request)
    if registered_client is missing or disabled:
        return oauth_error("invalid_client")

    if registered_client.is_confidential:
        if not authenticate_by_registered_method(request, registered_client):
            return oauth_error("invalid_client")
    else:
        if request.provides_unexpected_client_secret:
            return oauth_error("invalid_request")
        # client_id không được coi là bằng chứng xác thực public client

    if not grant_allowed_for_client(request.grant_type, registered_client):
        return oauth_error("unauthorized_client")

    if request.grant_type == "authorization_code":
        require_one_time_code_bound_to_client_redirect_and_pkce(request)
    if request.grant_type == "refresh_token":
        require_valid_refresh_bound_to_client_and_grant(request)

    granted_scopes = resolve_allowed_scopes(request, registered_client)
    granted_audience = resolve_allowed_resource(request, registered_client)
    if scopes_or_audience_not_allowed:
        return oauth_error("invalid_scope_or_other_policy_error")

    opaque_token = CSPRNG_generate_unpredictable_handle()
    persist_secure_token_record(
        digest_or_hmac(opaque_token),
        client_id=registered_client.client_id,
        scopes=granted_scopes,
        audience=granted_audience,
        expires_at=short_lived_deadline,
        grant_binding=current_grant
    )
    return token_response(opaque_token)
~~~

Mã giả minh họa luồng quyết định, **không phải bản triển khai theo RFC có thể chạy trực tiếp**. Đặc biệt, các mã lỗi thực tế phải tuân hợp đồng OAuth endpoint, không trả nguyên chuỗi `invalid_scope_or_other_policy_error` như một mã chuẩn.

Nên có ranh giới rõ giữa **xác thực** (caller có đúng danh tính không), **ủy quyền cấp token** (client được phép xin gì) và **trạng thái token** (được cấp, hết hạn, thu hồi). Khi phát hành opaque token, AS lưu đủ dữ liệu để RS xác minh về sau mà không cần tiết lộ quá nhiều metadata.

## 10. Lỗi xác thực và xử lý HTTP

OAuth token endpoint có bộ mã lỗi riêng. Một số lỗi cần phân biệt khi xây API và monitor:

| Tình huống | OAuth error thường phù hợp | Hành vi |
| --- | --- | --- |
| Client authentication không thành công hoặc không được cung cấp khi bắt buộc | `invalid_client` | AS từ chối; nếu dùng HTTP `Authorization` header, RFC 6749 yêu cầu HTTP 401 và `WWW-Authenticate` phù hợp |
| Client đã xác thực nhưng không được phép dùng grant này | `unauthorized_client` | Từ chối grant; không phát token |
| Code không hợp lệ, hết hạn, đã sử dụng hoặc không khớp client/redirect URI | `invalid_grant` | Từ chối đổi code |
| Scope yêu cầu không hợp lệ hoặc vượt chính sách | `invalid_scope` | Từ chối hoặc xử lý theo hợp đồng grant/chính sách |
| Request thiếu tham số, dùng nhiều credential mâu thuẫn hoặc sai định dạng | `invalid_request` | Từ chối và log lý do đã lược bỏ bí mật |
| AS quá tải hoặc Token Store lỗi | Lỗi HTTP hạ tầng phù hợp, ví dụ 503 | Không cấp token khi không thể xác thực/ghi trạng thái an toàn |

Ví dụ phản hồi lỗi:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth2-token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_client"}
~~~

Đây là ví dụ cho authentication bằng Basic; mã HTTP và header cụ thể phụ thuộc phương thức xác thực và quy tắc chuẩn áp dụng. Tránh trả thông tin như "client X có tồn tại nhưng secret sai" ra bên ngoài nếu nó tạo điều kiện cho enumeration.

Mã HTTP của **token endpoint** không giống mã HTTP của **Resource Server**: RS thường dùng 401 khi bearer token thiếu/không hợp lệ, 403 khi token hợp lệ nhưng thiếu quyền. Đừng xem lỗi RS thiếu scope là bằng chứng AS đã xác thực client thất bại.

## 11. An toàn thông tin xác thực client

### 11.1. Lưu và vận hành credential

- Sinh client secret bằng **CSPRNG**, có độ dài/entropy đủ mạnh; không dùng password dễ đoán.
- Chỉ phân phối secret hoặc private key cho đúng môi trường backend có quyền truy cập; ưu tiên secret manager, KMS hoặc HSM tùy kiến trúc.
- Nếu có thể, AS lưu **hash/HMAC phù hợp của client secret** thay vì lưu nguyên secret; khi cần dùng shared secret để xác minh HMAC/JWT, việc thiết kế lưu trữ phải bảo đảm AS có phương tiện xác minh thích hợp.
- Giới hạn quyền đọc secret và quyền gọi token endpoint; tách credential theo client, môi trường và phạm vi sử dụng.
- Không in secret vào log, URL, tracing, metrics label, alert, ticket hoặc thông báo lỗi.
- Có quy trình rotation: hỗ trợ giai đoạn chuyển tiếp được kiểm soát, xác minh phiên bản credential, thu hồi bản cũ và giám sát lỗi sau thay đổi.

**Client secret là credential của client**, không phải access token cho RS. Thu hồi hoặc đổi secret có thể ngăn client xin token mới, nhưng **không mặc nhiên làm mọi access token đã cấp trở thành vô hiệu**. Muốn chặn các token cũ, AS cần chính sách thu hồi/đóng grant và cập nhật trạng thái token.

### 11.2. Quản lý public key và chứng chỉ

Với `private_key_jwt`, AS chỉ chấp nhận khóa thuộc đăng ký client đã được kiểm soát; đặt chính sách thuật toán, kiểm tra `kid` đúng khóa được phép, xử lý việc xoay khóa và chống replay assertion. Không cho client tùy ý dẫn AS đến URL khóa chưa được tin cậy.

Với mTLS, cần trust anchor rõ ràng, xác minh chứng chỉ và khóa tương ứng, quản lý expiry/rotation, bảo vệ đường chuyển tiếp khi TLS kết thúc tại reverse proxy. Việc mTLS kết thúc thành công **không** chứng minh rằng mọi grant và scope đều hợp lệ.

### 11.3. Giới hạn lạm dụng endpoint

Token endpoint là mục tiêu của brute force và credential stuffing. AS nên có rate limit theo client và tín hiệu rủi ro, giới hạn request kích thước lớn, timeout, giám sát thất bại và quy trình xử lý credential bị lộ. Rate limit phải tính đến việc không để một kẻ tấn công làm khóa toàn bộ client hợp lệ bằng cách gửi liên tục request giả.

Đối với JWT assertion, AS cần kiểm tra thời gian hợp lệ, thuật toán và replay; đối với secret-based authentication, dùng phép so sánh an toàn khi xử lý secret để giảm rò rỉ qua timing ở nơi phù hợp.

## 12. Xác thực client và khả năng chịu lỗi của opaque token

Opaque token tạo thêm mối liên hệ giữa **thông tin xác thực client lúc phát hành** và **trạng thái được tra cứu về sau**. Khi thiết kế cần quản lý cả đường cấp phát và đường kiểm tra.

| Sự cố | Hệ quả | Hành vi an toàn |
| --- | --- | --- |
| Client secret bị lộ | Kẻ khác có thể mạo danh confidential client để xin token | Thu hồi/rotation credential, kiểm tra token mới phát hành và grant liên quan |
| AS không xác thực được client do database cấu hình lỗi | Không chắc caller hợp lệ | Không phát hành token theo suy đoán; phản hồi lỗi hạ tầng phù hợp |
| Token Store không ghi được token | Không thể duy trì trạng thái tham chiếu đáng tin cậy | Không trả opaque token mà hệ thống không thể introspect |
| RS introspection lỗi, không có cache còn hiệu lực | Không xác minh được trạng thái access token | RS **fail closed**, không tự chấp nhận token |
| Client đổi secret nhưng còn access token cũ | Token có thể vẫn `active: true` theo trạng thái AS | Thu hồi/đóng grant riêng nếu cần; phân biệt rotation và revocation |
| Access token vừa bị thu hồi nhưng RS cache `active: true` | RS có thể tạm chấp nhận token | TTL cache hữu hạn, không vượt `exp` và mục tiêu độ trễ thu hồi |

Introspection có thể được cache để giảm tải AS. Giả sử RS dùng cache tích cực tối đa **30 giây**, nhưng token chỉ còn **12 giây** đến hạn với biên an toàn **2 giây**, TTL thực tế không được quá **10 giây**. Đây là thông số minh họa, không phải giá trị OAuth bắt buộc.

AS và RS nên thống nhất issuer, audience, các scope hợp lệ, metadata introspection, cơ chế xác thực RS, TTL cache, chính sách revocation và hành vi khi timeout. Phía AS giám sát tỷ lệ `invalid_client`, lỗi signature/mTLS, các grant bị từ chối, số lần phát hành token, tốc độ introspection, latency và sự cố đồng bộ Token Store.

Một request token không được cấp do client authentication thất bại **không nên** làm RS tự chuyển sang chấp nhận token không kiểm tra. Fail closed cần áp dụng cho cả đường phát hành và đường sử dụng.

## 13. Case study: Billing Worker và Orders Web

Hệ thống gồm:

- `billing-worker`: confidential client chạy backend, dùng `private_key_jwt` và `client_credentials` để gọi Billing API.
- `orders-web`: public SPA dùng Authorization Code + PKCE để gọi Orders API.
- AS `https://auth.example.com`: phát hành **opaque access token**, lưu trạng thái, cung cấp introspection và revocation theo chính sách.
- Billing API/Orders API: các Resource Server dùng audience, scope và quyền nghiệp vụ riêng.

### Tình huống 1: Billing Worker xác thực đúng

1. `billing-worker` ký assertion với private key đã đăng ký, gửi đến AS cùng `grant_type=client_credentials` và scope `billing.read`.
2. AS xác minh assertion (chữ ký, client, audience, thời gian, replay), kiểm tra grant/scope và phát opaque access token sống 10 phút.
3. Billing API introspect token bằng credential RS riêng, nhận `active: true`, `client_id=billing-worker`, `aud=Billing API` và `scope=billing.read`.
4. Billing API cho phép truy cập endpoint đọc hóa đơn được cấp quyền. Không suy ra token đại diện cho một người dùng cuối nếu grant không có người dùng.

### Tình huống 2: Một public SPA giả làm Billing Worker

Client gửi `client_id=billing-worker` nhưng không có client assertion hợp lệ. AS phát hiện phương thức đăng ký là `private_key_jwt` và **từ chối `invalid_client`**. Ngay cả nếu client ghi đúng `client_id` và xin đúng scope, AS vẫn không được phát token.

### Tình huống 3: Orders Web dùng PKCE

`orders-web` sử dụng authorization code với `code_verifier` và redirect URI đã đăng ký. AS xác minh code/PKCE và grant, cấp token hướng tới Orders API. Client này **không được phép dùng `client_credentials`** của Billing Worker, cũng không thể sử dụng token có audience Orders để gọi Billing API.

### Tình huống 4: Xoay khóa của Billing Worker

Đội vận hành đăng ký public key mới theo quy trình an toàn, triển khai private key mới cho Billing Worker, cho phép giai đoạn chuyển tiếp ngắn nếu phù hợp, xác minh assertion mới và thu hồi khóa cũ. Những opaque token đã phát hành phải tuân thủ chính sách về TTL/thu hồi riêng; không suy ra chỉ vì khóa `private_key_jwt` đã đổi thì token cũ tự biến mất.

### Bộ kiểm thử tích hợp tối thiểu

| Input / điều kiện | Kết quả kỳ vọng |
| --- | --- |
| `billing-worker` có assertion ký đúng bằng khóa đăng ký, grant và scope hợp lệ | AS phát token có client_id/audience/scope đúng chính sách |
| Assertion sai chữ ký, sai audience, hết hạn hoặc bị replay | AS từ chối client authentication |
| `billing-worker` xin `orders.write` ngoài chính sách | AS từ chối hoặc giới hạn phạm vi theo hợp đồng phù hợp |
| Public client tự nhận `client_id=billing-worker` mà không chứng minh private key | AS từ chối `invalid_client` |
| Public client đổi code với `code_verifier` sai | AS từ chối `invalid_grant` |
| Confidential client dùng grant không được đăng ký | AS từ chối `unauthorized_client` |
| Token cấp cho Billing API gửi đến Orders API | Orders API từ chối do audience không khớp |
| RS không được phép introspect token | AS không tiết lộ metadata và thực thi chính sách bảo vệ endpoint |
| Token hợp lệ nhưng thiếu scope cần thiết | RS từ chối (thường HTTP 403) |
| AS hoặc Token Store lỗi khi xác thực/phát hành | Không phát token mới; phản hồi lỗi hạ tầng phù hợp |
| Secret/khóa client vừa bị rotation | Credential cũ bị từ chối sau thời gian chuyển tiếp; chính sách token cũ được xử lý riêng |

## 14. Checklist thiết kế

Trước khi đưa Authorization Server vào production, hãy xác nhận:

1. **Loại client:** Có phân loại public/confidential theo môi trường chạy và khả năng giữ credential không?
2. **Phương thức đăng ký:** Có yêu cầu `token_endpoint_auth_method` chính xác theo từng client, tránh chấp nhận nhiều cách xác thực mâu thuẫn?
3. **Bảo vệ grant:** Có kiểm tra authorization code, PKCE, redirect URI, refresh-token binding và grant được phép?
4. **Giới hạn cấp token:** Có giới hạn scope, resource/audience, thời hạn và quyền theo client/chính sách?
5. **Credential:** Có secret manager/HSM/KMS phù hợp, quy trình rotation và không ghi credential vào log?
6. **Chống replay:** Với JWT assertion có kiểm tra chữ ký, audience, thời gian và `jti` hoặc cơ chế replay protection?
7. **mTLS/DPoP:** Có phân biệt xác thực danh tính client với ràng buộc access token với sender?
8. **Introspection/revocation:** AS có xác thực/ủy quyền caller và chỉ tiết lộ metadata cần thiết?
9. **Độ sẵn sàng:** Khi AS hoặc Token Store lỗi có fail closed, timeout, HA và tín hiệu giám sát đủ?
10. **Tích hợp RS:** RS có tự kiểm tra audience, scope, hạn dùng, quyền nghiệp vụ và cache trong giới hạn thu hồi?

**Nguyên tắc kết nối:** *Client authentication* trả lời “ai đang yêu cầu cấp token?”, chính sách ủy quyền trả lời “caller được cấp quyền nào?”, còn *token introspection* giúp RS biết opaque token đã cấp có còn hiệu lực hay không. Ba lớp này cần phối hợp nhưng không thể thay thế nhau.

## Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): loại client, client authentication, token endpoint và grant.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code grant.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): xác thực client bằng JWT assertion.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS và ràng buộc token với chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token ở lớp ứng dụng.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh trạng thái opaque token và bảo vệ endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591): đăng ký metadata client.
- [RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol](https://www.rfc-editor.org/rfc/rfc7592): quản lý đăng ký client.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth 2.0 hiện đại.
