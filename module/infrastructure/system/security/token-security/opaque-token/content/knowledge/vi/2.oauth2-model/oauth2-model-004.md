# Authorization server

## 1. Authorization Server nằm ở đâu trong OAuth 2.0?

**Authorization Server (AS)** là thành phần trong OAuth 2.0 **phát hành access token cho client sau khi xử lý việc ủy quyền phù hợp**. Khi một API dùng **opaque access token**, AS còn thường giữ trạng thái token và cung cấp cơ chế để **Resource Server (RS)** kiểm tra hiệu lực thông qua **token introspection**.

Ví dụ: ứng dụng quản lý đơn hàng cần gọi `GET /orders/123` thay cho người dùng. Authorization Server xác định ứng dụng, người dùng và quyền đã được cấp; phát hành token có scope `orders.read` và audience hướng tới Orders API. Orders API nhận token, kiểm tra nó với AS rồi tự quyết định người dùng có được xem đơn hàng 123 hay không.

OAuth 2.0 có bốn vai trò cơ bản:

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Resource Owner** | Chủ thể có quyền cấp quyền truy cập tài nguyên, thường là người dùng | Người sở hữu dữ liệu đơn hàng |
| **Client** | Ứng dụng yêu cầu quyền truy cập và sử dụng token | Ứng dụng web bán hàng |
| **Authorization Server** | Xử lý việc ủy quyền, xác thực các bên khi cần, phát hành và quản lý token | `auth.example.com` |
| **Resource Server** | API chứa tài nguyên được bảo vệ và thực thi kiểm tra truy cập | `orders-api.example.com` |

AS và RS có thể do cùng một tổ chức vận hành nhưng có **trách nhiệm và ranh giới tin cậy khác nhau**. Resource Server không được xem một chuỗi opaque là hợp lệ chỉ vì nó có hình dạng quen thuộc; AS không nhất thiết biết các quy tắc nghiệp vụ chi tiết như "người dùng có sở hữu đơn hàng này không?".

**Authorization Server không đồng nghĩa với Identity Provider (IdP).** Một AS có thể dựa vào IdP để xác thực người dùng. OAuth 2.0 quy định cơ chế cấp quyền truy cập; nếu client cần biết danh tính đã đăng nhập, OpenID Connect (OIDC) bổ sung ID token và các quy tắc xác thực người dùng. **Access token dành để gọi Resource Server, không phải bằng chứng đăng nhập cho client.**

## 2. AS chịu trách nhiệm những việc gì?

Trong một hệ thống cấp **opaque access token**, AS thường thực hiện các nhóm chức năng:

| Chức năng | AS cần làm gì? | Điều RS vẫn phải làm |
| --- | --- | --- |
| **Đăng ký và nhận diện client** | Quản lý `client_id`, redirect URI, grant được phép, phương thức client authentication | Không suy ra token hợp lệ chỉ từ tên client |
| **Xác thực và đồng ý cấp quyền** | Xác thực người dùng khi grant yêu cầu; lấy consent hoặc áp dụng chính sách ủy quyền tổ chức | Kiểm tra quyền trên tài nguyên thực tế |
| **Cấp token** | Xác định chủ thể, client, scope, audience, thời hạn; sinh và lưu token | Tiếp nhận token theo chuẩn Bearer hoặc cơ chế phù hợp |
| **Theo dõi hiệu lực** | Kiểm tra token có tồn tại, hết hạn, bị thu hồi hay bị chặn không | Xác minh kết quả introspection hoặc cơ chế tin cậy khác |
| **Introspection** | Cung cấp trạng thái và metadata đã được phép tiết lộ cho RS | Kiểm tra `active`, audience, scope và các điều kiện liên quan |
| **Thu hồi** | Cho phép vô hiệu hóa token theo chính sách; xử lý refresh token/phiên liên quan | Không tiếp tục dùng kết quả cache quá giới hạn cho phép |
| **Vận hành, kiểm toán** | Bảo vệ bí mật, log sự kiện, áp dụng rate limit và phát hiện bất thường | Bảo vệ token, client/API log và quyết định từ chối an toàn |

Không phải AS nào cũng bắt buộc triển khai **introspection** hay **revocation**: các endpoint này được quy định trong các chuẩn mở rộng và phải được hỗ trợ/cấu hình trong sản phẩm cụ thể. Cũng không có yêu cầu OAuth 2.0 rằng mọi AS phải phát hành token có định dạng giống nhau.

## 3. Kiến trúc nội bộ của Authorization Server

Một thiết kế thường có các thành phần logic sau:

~~~mermaid
flowchart TD
    C[Client] --> A[Authorization Endpoint]
    C --> T[Token Endpoint]
    A --> L[Đăng nhập / Consent / Policy]
    T --> P[Kiểm tra grant và client]
    L --> G[Token Service]
    P --> G
    G --> S[(Token Store)]
    R[Resource Server] --> I[Introspection Endpoint]
    I --> P
    I --> S
    C --> V[Revocation Endpoint]
    V --> P
    V --> S
~~~

Các thành phần là **vai trò logic**, có thể nằm trong một ứng dụng, nhiều dịch vụ hoặc sản phẩm IAM chuyên dụng:

- **Authorization endpoint** xử lý yêu cầu ủy quyền qua trình duyệt khi phù hợp, ví dụ `/oauth2/authorize`; kiểm tra client, redirect URI, xác thực người dùng, consent và tạo authorization code.
- **Token endpoint** (ví dụ `/oauth2/token`) nhận code, refresh token hoặc grant khác, xác minh bằng chứng và cấp token.
- **Client registry** lưu metadata đã đăng ký: loại client, redirect URI chính xác, grant/response type cho phép, phương thức client authentication, hạn mức scope và resource.
- **Policy/consent engine** quyết định phạm vi quyền nào được phép cấp cho từng client, người dùng và API.
- **Token service + token store** tạo token khó đoán, lưu metadata về grant và trạng thái, cung cấp tra cứu an toàn.
- **Introspection endpoint** (RFC 7662) trả trạng thái và metadata phù hợp cho Resource Server đã được ủy quyền truy vấn.
- **Revocation endpoint** (RFC 7009) xử lý yêu cầu thu hồi token nếu được triển khai.
- **Audit/monitoring** ghi lại sự kiện phát hành, thu hồi và lỗi kiểm tra theo cách không tiết lộ token/bí mật.

Về triển khai, AS cần cơ chế sao lưu, phục hồi, mã hóa bí mật và đồng bộ trạng thái. Với opaque reference token, **Token Store là một phụ thuộc trực tiếp của đường kiểm tra hiệu lực**.

## 4. Luồng Authorization Code + PKCE: AS phát hành token cho ứng dụng người dùng

Với ứng dụng đăng nhập người dùng, **Authorization Code grant kết hợp PKCE (Proof Key for Code Exchange)** là luồng phổ biến và được khuyến nghị theo các hướng dẫn bảo mật OAuth hiện đại.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Yêu cầu xem đơn hàng
    C->>C: Tạo state, code_verifier và code_challenge
    C->>AS: /authorize: client_id, redirect_uri, scope, state, PKCE
    AS->>U: Xác thực, hiển thị consent khi cần
    U-->>AS: Hoàn tất xác thực và ủy quyền
    AS-->>C: Redirect với authorization code và state
    C->>AS: /token: code, redirect_uri, code_verifier (+ client auth khi cần)
    AS->>AS: Kiểm tra code dùng một lần, PKCE, client, grant
    AS-->>C: Opaque access token (+ refresh token nếu cấp)
    C->>RS: Authorization: Bearer token
    RS->>AS: Token introspection
    AS-->>RS: active + scope + audience + metadata
    RS-->>C: Kết quả sau kiểm tra quyền API và dữ liệu
~~~

### Bước 1: Client tạo yêu cầu ủy quyền

Client sinh `code_verifier` có entropy đủ lớn và tính:

~~~text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
code_challenge_method = S256
~~~

Client phải giữ `code_verifier` để dùng lúc đổi code; AS chỉ thấy `code_challenge` trong yêu cầu ban đầu. `state` là giá trị chống giả mạo yêu cầu chuyển hướng/CSRF mà client sinh ra và đối chiếu khi nhận callback. Không nhầm `state` với `code_verifier`: chúng phục vụ mục đích khác nhau.

Yêu cầu minh họa (rút gọn):

~~~http
GET /oauth2/authorize?response_type=code
  &client_id=shop-web
  &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
  &scope=orders.read
  &state=<random-state>
  &code_challenge=<base64url-sha256-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

Trong HTTP thực tế, toàn bộ query string nằm trên **một dòng URL**; ngắt dòng trên chỉ để dễ đọc. Authorization Server phải kiểm tra `client_id`, `redirect_uri` đã đăng ký, loại grant, scope được yêu cầu và các điều kiện chính sách khác. Nếu cho phép **resource indicators** (RFC 8707), request cũng có thể nêu tài nguyên đích bằng tham số `resource`.

### Bước 2: AS xử lý đăng nhập và ủy quyền

AS có thể xác thực người dùng trực tiếp hoặc liên kết với IdP bên ngoài, rồi xác định quyền được phép cấp. Consent có thể xuất hiện hoặc được thay thế bởi chính sách tổ chức trong các trường hợp phù hợp.

AS **không tự động cấp mọi scope client yêu cầu**. Quyền được cấp phải nằm trong giới hạn của client, người dùng và chính sách của tài nguyên. Authorization code cần ngắn hạn, **chỉ dùng một lần**, gắn với client, redirect URI và PKCE của yêu cầu ban đầu.

### Bước 3: Client đổi code lấy token

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<single-use-code>&
redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
client_id=shop-web&
code_verifier=<original-random-verifier>
~~~

Ví dụ là **public client** với PKCE; trong trường hợp client là **confidential client**, AS còn yêu cầu client authentication theo phương thức đã đăng ký (ví dụ private_key_jwt hoặc client secret trong môi trường giữ được bí mật). PKCE **không thay thế client authentication** cho confidential client.

AS kiểm tra code hợp lệ/chưa dùng/chưa hết hạn, ràng buộc đúng client và redirect URI, và đối chiếu challenge với verifier. Nếu thành công, AS đánh dấu code đã sử dụng và phát hành token:

~~~json
{
  "access_token": "vAq3Rq...opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

Đây là phản hồi minh họa: `expires_in: 900` là 900 giây và không có nghĩa tất cả token đều sống 15 phút. AS **có thể** cấp thêm `refresh_token` nếu loại client, grant và chính sách cho phép. Giá trị token ở ví dụ không dùng được thực tế.

**Client không được dùng access token để tự suy ra thông tin đăng nhập**. Client sử dụng token để gọi RS; RS kiểm tra token qua cơ chế đã thống nhất với AS.

## 5. Các grant khác AS phải xử lý khác nhau

OAuth 2.0 không đồng nghĩa mọi token đều đại diện một người dùng.

| Grant hoặc tình huống | Ai được ủy quyền? | AS cần kiểm tra gì? | Điểm lưu ý |
| --- | --- | --- | --- |
| **Authorization Code + PKCE** | Người dùng cấp quyền cho client | Code, PKCE, client, redirect URI, scope, consent/chính sách | Phù hợp ứng dụng tương tác người dùng |
| **Client Credentials** | Client truy cập dưới danh nghĩa chính nó | Client authentication, grant được cấp, scope/resource cho phép | Không giả định token có người dùng cuối |
| **Refresh Token** | Gia hạn quyền đã cấp trước đó | Refresh token hợp lệ, ràng buộc client, trạng thái phiên/grant, chính sách xoay vòng | Access token mới có thể được cấp với quyền hoặc thời hạn được kiểm soát |

Ví dụ cho dịch vụ nội bộ dùng client credentials:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

AS xác thực dịch vụ và phát hành token cho Inventory API theo audience phù hợp. Với grant này, `sub` có thể đại diện client/dịch vụ tùy hợp đồng; RS **không được mặc định luôn có user_id**.

Các luồng implicit và Resource Owner Password Credentials có rủi ro đáng kể và không được khuyến nghị cho thiết kế OAuth 2.0 mới theo OAuth 2.0 Security BCP (RFC 9700). Thiết kế mới nên lựa chọn grant được hỗ trợ theo tình huống và tuân thủ hướng dẫn bảo mật tương ứng.

## 6. AS phát hành opaque access token như thế nào?

Opaque token là chuỗi mà Resource Server **không thể tự diễn giải đáng tin cậy** thành các claim quyền truy cập. Mô hình thường gặp là **reference token**: chuỗi ngẫu nhiên đóng vai trò khóa tra cứu trạng thái tại AS.

Quy trình có thể gồm:

1. Xác định grant đã được phê duyệt, client, chủ thể (nếu có), scope và audience thực sự được cấp.
2. Xác định thời hạn và các ràng buộc token như loại token, khả năng thu hồi, sender-constraining nếu sử dụng.
3. Sinh token từ **CSPRNG**, ví dụ 32 byte ngẫu nhiên (khoảng 256 bit entropy), sau đó Base64url để truyền tải an toàn.
4. Ghi bản ghi vào Token Store bằng chỉ mục an toàn; có thể lưu **HMAC của token** thay cho token gốc để hạn chế thiệt hại nếu dữ liệu bị lộ.
5. Trả token trong response thành công qua HTTPS; không đưa token vào URL hoặc log.

Mã giả:

~~~text
handle = BASE64URL(CSPRNG(32 bytes))
lookup_key = HMAC_SHA256(as_lookup_secret, handle)

store[lookup_key] = {
  client_id: "shop-web",
  subject_id: "user-42",
  grant_id: "grant-7",
  scope: ["orders.read"],
  audience: ["https://api.example.com/orders"],
  issued_at: now,
  expires_at: now + 900 seconds,
  revoked_at: null,
  token_type: "Bearer"
}

return { access_token: handle, token_type: "Bearer", expires_in: 900 }
~~~

Đây là **thiết kế minh họa**, không phải cấu trúc bắt buộc của OAuth 2.0. Các thành phần như thời hạn, cách lưu token, khả năng thu hồi, định dạng token và endpoint là lựa chọn triển khai phải được thống nhất với các RS.

Lưu ý: một token "opaque" **không nhất thiết đã được mã hóa**. Ý nghĩa bảo mật chủ yếu nằm ở tính khó đoán, cách bảo vệ token khi truyền/lưu trữ, cơ chế xác minh và chính sách quyền đi kèm. Khi là **Bearer token**, ai có chuỗi token có thể trình nó để truy cập nếu token còn được chấp nhận; có thể giảm rủi ro bằng token ngắn hạn hoặc **sender-constrained token** như mTLS/DPoP khi toàn hệ thống hỗ trợ.

### AS chọn opaque hay JWT access token?

AS có thể phát hành **opaque reference token** hoặc **JWT access token có chữ ký**. Sự lựa chọn làm thay đổi cách RS kiểm tra và cách AS vận hành, dù trách nhiệm cấp quyền của AS vẫn như nhau:

| Quyết định của AS | Opaque reference token | JWT access token tự chứa claim |
| --- | --- | --- |
| Định dạng phát hành | Sinh chuỗi khó đoán và lưu trạng thái để tra cứu | Tạo claims, ký bằng khóa của AS; quản lý khóa và công bố khóa xác minh phù hợp |
| Cách RS thường xác minh | Introspection hoặc cơ chế tra cứu trạng thái tin cậy | Xác minh chữ ký, issuer, audience, thời hạn và các claim cần thiết |
| Thu hồi trước hạn | AS đổi trạng thái; RS thấy khi tra cứu/cache được làm mới | Nếu RS chỉ kiểm tra offline, việc thu hồi sớm cần cơ chế bổ sung |
| Tải lên AS | Tăng theo các yêu cầu introspection nếu không cache | Ít yêu cầu tra cứu trực tuyến hơn khi RS có khóa xác minh |
| Metadata trong chuỗi token | Thường không có dữ liệu để RS đọc | Claim có thể đọc được; chữ ký **không mã hóa** payload |

JWT cũng có thể được AS hỗ trợ introspection; không có quy tắc bắt buộc mọi JWT phải xác minh offline. AS cần công bố **hợp đồng token** rõ ràng cho từng Resource Server để tránh một RS tự giải mã hoặc tin vào các trường của opaque token mà nó không có quyền diễn giải.

### Vì sao AS nên quản lý token theo grant?

Một grant có thể phát sinh nhiều access token qua lần cấp mới hoặc refresh. Nếu chỉ lưu `token -> active`, việc thu hồi toàn bộ phiên hoặc xử lý refresh token bị sử dụng lại sẽ khó kiểm soát. Liên kết token với `grant_id` hoặc "token family" giúp AS áp dụng chính sách:

- Thu hồi riêng một access token.
- Thu hồi toàn bộ token liên quan đến một grant/phiên.
- Thu hồi hoặc xoay refresh token, phát hiện replay và hạn chế phát hành tiếp.
- Theo dõi nguyên nhân từ chối hoặc hoạt động bất thường trong audit.

Phạm vi thu hồi là **quy tắc chính sách cụ thể**, không được suy ra rằng thu hồi một access token luôn tự động chặn mọi refresh token.

## 7. AS trả lời introspection cho Resource Server

Khi RS nhận opaque access token, nó thường gửi yêu cầu **token introspection** tới AS theo **RFC 7662**. Đây là giao tiếp **server-to-server**; AS phải bảo vệ endpoint bằng xác thực/ủy quyền phù hợp và TLS.

Ví dụ request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` là tham số gợi ý tùy chọn; không làm cho token hợp lệ. AS xác thực danh tính client thực hiện introspection và kiểm tra nó **có quyền biết trạng thái token này** hay không. Một RS không được truy vấn tùy ý metadata nhạy cảm của token cấp cho API khác nếu chính sách không cho phép.

### AS xác định `active` ra sao?

Với mô hình reference token, AS thường thực hiện logic tương đương:

~~~text
function introspect(token, caller):
    require authenticated_and_authorized(caller)
    record = tokenStore.find(HMAC_SHA256(as_lookup_secret, token))

    if record missing:
        return { active: false }
    if record.revoked_at != null:
        return { active: false }
    if now >= record.expires_at:
        return { active: false }
    if grant_or_client_has_been_disabled(record):
        return { active: false }
    if not caller_may_introspect_this_token(caller, record):
        return { active: false }

    return allowed_metadata_for_caller(record)
~~~

Từng hệ thống có thể có điều kiện bổ sung như `not_before`, token chưa kích hoạt hoặc ràng buộc khách hàng. Mã giả chỉ mô tả cách một AS **có thể** triển khai; RFC 7662 không bắt buộc mọi tiêu chí nội bộ có tên như trên.

Ví dụ phản hồi:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1893456000,
  "iat": 1893455100
}
~~~

- `active` là trường Boolean bắt buộc của phản hồi theo RFC 7662.
- `scope` là một chuỗi các scope cách nhau bằng dấu cách, ví dụ `orders.read orders.write`.
- `aud` có thể là chuỗi hoặc mảng; `exp`/`iat` là thời điểm Unix (giây) khi được trả.
- Ngoại trừ `active`, các trường metadata là **tùy chọn** theo RFC. AS phải thống nhất với RS cách biểu diễn và những trường bắt buộc theo chính sách nội bộ, đặc biệt là audience và issuer.

Token không hợp lệ, đã hết hạn, đã thu hồi hoặc không nên tiết lộ trạng thái có thể trả:

~~~json
{"active": false}
~~~

**HTTP 200 từ introspection endpoint không có nghĩa token còn hiệu lực:** ngay cả `{"active":false}` cũng có thể là phản hồi HTTP 200. Ngược lại, timeout, 5xx, lỗi xác thực RS hoặc TLS là **lỗi gọi endpoint**, không nên biến tự động thành `active: true` hay nhầm thành quyết định đã kiểm tra.

AS chỉ xác nhận **token được cấp và đang có hiệu lực theo chính sách AS**; kết luận có thể truy cập đối tượng đơn hàng cụ thể vẫn nằm ở Orders API. Với `active: true`, RS tiếp tục kiểm tra audience, scope, thời hạn (nếu có), điều kiện sender-constraining và quyền nghiệp vụ.

## 8. AS cấp scope và audience theo nguyên tắc tối thiểu

Hai trường thường bị hiểu lầm:

| Khái niệm | AS quyết định điều gì? | RS phải kiểm tra gì? |
| --- | --- | --- |
| **Scope** | Client được cấp nhóm thao tác nào, theo grant và chính sách? | Endpoint yêu cầu scope nào; token có đủ scope không? |
| **Audience / resource** | Token được phát hành hướng tới Resource Server nào? | Token có được cấp cho chính API này không? |
| **Subject / client** | Quyền truy cập được cấp cho chủ thể và client nào? | Đúng mô hình caller và quyền đối với bản ghi cụ thể hay chưa? |

Ví dụ:

~~~text
Client muốn: scope = "orders.read orders.write"
Người dùng đồng ý: scope = "orders.read"
Chính sách AS giới hạn: scope = "orders.read"

Token được cấp:
  scope = "orders.read"
  aud   = "https://api.example.com/orders"
~~~

Orders API có thể chấp nhận token để xem đơn hàng (nếu người dùng có quyền) nhưng phải từ chối thao tác tạo/sửa cần `orders.write`. Payments API không được chấp nhận token đó chỉ vì nó được **cùng AS** phát hành.

Theo RFC 8707, client có thể khai báo **resource indicator** bằng tham số `resource` để giúp AS phát hành token đúng tài nguyên đích. Trường `aud` là một cách biểu diễn audience trong metadata/introspection; cơ chế gắn audience thực tế phụ thuộc AS và hợp đồng RS. **Không phải mọi opaque token đều chứa `aud` có thể đọc trực tiếp.**

Với multi-tenant hoặc nhiều AS, RS cần kiểm tra đúng **issuer** đã cấu hình. Không dùng endpoint introspection động lấy từ tham số bên ngoài hoặc một giá trị token chưa được tin cậy.

## 9. Thời hạn, refresh token và thu hồi ở phía AS

Token thường có các trạng thái logic:

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS phát hành
    Active --> Expired: Đến thời điểm hết hạn
    Active --> Revoked: Thu hồi theo chính sách
    Active --> Disabled: Grant / client không còn hiệu lực
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

**Hết hạn tự nhiên:** Token Store có thể lưu `expires_at`. Khi token hết hạn, AS trả `active: false` trong introspection, dù bản ghi vật lý có thể chỉ được dọn sau đó.

**Refresh token:** Khi grant cho phép, client có thể sử dụng refresh token để lấy access token mới mà không lặp lại toàn bộ luồng tương tác người dùng. AS xác minh refresh token, trạng thái grant, client binding và chính sách. Với public client, các hướng dẫn bảo mật hiện đại yêu cầu biện pháp như **refresh token rotation** hoặc **sender-constraining** để phát hiện/giảm rủi ro replay. Rotation cần xử lý an toàn khi token cũ bị dùng lại; phản ứng có thể là thu hồi cả token family tùy chính sách.

**Thu hồi theo RFC 7009:** Nếu triển khai revocation endpoint, AS cho phép client gửi token cần thu hồi qua kết nối bảo vệ sau khi thỏa điều kiện xác thực/ủy quyền. Ví dụ:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=refresh_token
~~~

Request trên minh họa **confidential client**; public client có cơ chế nhận diện/ràng buộc khác tùy AS. Theo RFC 7009, phản hồi thành công có thể giống nhau khi token đã bị thu hồi hoặc token không tồn tại, để tránh tiết lộ trạng thái. Revocation endpoint không thay thế xác minh quyền trên RS.

Một điểm vận hành quan trọng: **AS đánh dấu token bị thu hồi không có nghĩa mọi RS dừng chấp nhận ngay lập tức**. Một RS đã cache kết quả `active: true` có thể còn chấp nhận token đến khi cache hết TTL. AS và RS phải thống nhất mục tiêu "độ trễ thu hồi tối đa", chính sách cache và cơ chế xóa cache sớm nếu cần.

## 10. AS và RS phối hợp để vừa an toàn vừa sẵn sàng

Introspection tạo phụ thuộc mạng: nếu RS phải hỏi AS trên mọi request, hiệu năng và tính sẵn sàng của RS chịu ảnh hưởng từ AS, Token Store và mạng giữa hai hệ thống.

| Vấn đề vận hành | Cách xử lý tại AS | Cách phối hợp với RS |
| --- | --- | --- |
| **Tải cao tại introspection** | Scale endpoint, tối ưu tra cứu token, connection pooling, rate limit phù hợp | Cache kết quả hợp lệ TTL ngắn, coalesce nhiều request cùng token |
| **AS bị lỗi hoặc mất kết nối** | Triển khai HA, health checks, timeout, giám sát và dự phòng | Nếu không có kết quả cache còn hiệu lực, **không cấp quyền dựa trên suy đoán** |
| **Thu hồi chưa lan truyền** | Cập nhật trạng thái nhất quán; cân nhắc invalidation/event | TTL cache được giới hạn bởi `exp` và mục tiêu thu hồi |
| **Token Store chậm hoặc lỗi** | Chỉ mục tra cứu hiệu quả, vận hành DB/replica nhất quán, cảnh báo latency | Thiết lập timeout/retry có giới hạn, không retry vô hạn |
| **Nhiều vùng mạng/tenant** | Quy định issuer, audience, tuyến kiểm tra và phạm vi dữ liệu | Không chấp nhận kết quả introspection từ AS của tenant không tin cậy |
| **Sự cố lộ token** | Hỗ trợ thu hồi và theo dõi hành vi bất thường | Không log Bearer token, yêu cầu HTTPS, cân nhắc sender-constrained token |

### Ví dụ giới hạn cache

Một RS có thể đặt cache tích cực `active: true` tối đa 30 giây (chỉ là **giả định minh họa**), và không cache vượt thời điểm hết hạn:

~~~text
ttl = max(0, min(
    max_introspection_cache_ttl,
    token_expiry - now - clock_safety_margin
))
~~~

Nếu AS trả kết quả khác nhau tùy RS gọi introspection, cache key cần phân biệt token **và ngữ cảnh Resource Server**. Không chia sẻ kết quả đủ điều kiện cho Orders API sang Payments API. Lỗi timeout/5xx không phải `active:false` và không nên cache như một token đã bị kết luận vô hiệu.

Chiến lược **fail closed** tại RS nghĩa là khi không xác minh được và không còn cache hợp lệ, RS không cấp quyền. API có thể trả lỗi hạ tầng phù hợp (ví dụ HTTP 503) để phân biệt với token không hợp lệ (thường 401) hoặc thiếu scope (thường 403).

### Chỉ số cần theo dõi

- Độ trễ và tỷ lệ lỗi của `/token`, `/introspect`, `/revoke`; lưu ý phân biệt request không hợp lệ với lỗi máy chủ.
- Số token được cấp, thời hạn trung bình, tỷ lệ sử dụng refresh token, refresh token reuse/replay.
- Tỷ lệ introspection `active: false`, từ chối do client/issuer/audience không khớp.
- Mức tải Token Store, độ trễ đồng bộ vùng, backlog sự kiện thu hồi.
- Độ trễ từ lúc AS thu hồi đến lúc các RS ngừng chấp nhận token, đo qua thử nghiệm có kiểm soát.

Chỉ ghi **mã định danh phục vụ kiểm toán** hoặc token fingerprint đã xử lý phù hợp; không xuất bearer token gốc, client secret, authorization code hoặc refresh token vào log.

## 11. Những sai lầm phổ biến khi thiết kế Authorization Server

| Sai lầm | Rủi ro | Cách thiết kế đúng |
| --- | --- | --- |
| Tạo token từ timestamp, email hoặc ID tăng dần | Token có thể đoán được | Dùng CSPRNG và entropy đủ mạnh |
| Cấp toàn bộ scope được yêu cầu | Client có quyền vượt mức cần thiết | Giới hạn theo đăng ký client, grant, người dùng, resource và chính sách |
| Không gắn token với audience | Token của API A bị sử dụng tại API B | Gắn resource/audience rõ ràng và yêu cầu RS kiểm tra |
| Cho nhiều client sử dụng chung secret cố định | Khó phân biệt, thu hồi, kiểm toán | Đăng ký client và quản lý thông tin xác thực độc lập |
| Cho phép redirect URI không kiểm tra chặt | Rò rỉ authorization code | Đăng ký/đối chiếu redirect URI chính xác theo chính sách chuẩn |
| Không dùng PKCE cho authorization code của public client | Dễ bị khai thác khi code bị chặn | Sử dụng PKCE S256 và code một lần, ngắn hạn |
| Introspection công khai không xác thực/ủy quyền | Lộ trạng thái, metadata token | Xác thực RS và giới hạn dữ liệu trả về theo caller |
| Tự động trả `active:true` khi DB/introspection lỗi | Cấp quyền trái phép | Fail closed và vận hành HA |
| Cache token hợp lệ quá lâu, bỏ qua thu hồi | Token bị lộ tiếp tục dùng được | TTL hữu hạn, giới hạn bởi `exp`, cơ chế invalidation khi cần |
| Dùng access token như ID token hoặc lưu vào URL/log | Nhầm mục đích và có thể lộ token | Tách rõ OAuth/OIDC, dùng HTTPS và bảo vệ token |

AS phải ngăn **token substitution** và sử dụng nhầm ngữ cảnh thông qua ràng buộc client, grant, resource/audience và xác minh ở endpoint thích hợp. Việc RS kiểm tra scope không thể thay cho kiểm tra quyền chi tiết trên dữ liệu.

## 12. Tình huống thiết kế hoàn chỉnh: Orders API và Payments API

Giả sử hệ thống gồm một AS `https://auth.example.com`, một ứng dụng web `shop-web`, Orders API và Payments API:

1. AS đăng ký `shop-web` cùng redirect URI đã được phép và Authorization Code + PKCE; giới hạn quyền có thể xin.
2. Client yêu cầu `orders.read`, hướng đến `https://api.example.com/orders`. Người dùng hoàn tất ủy quyền.
3. AS cấp opaque token `A`, lưu `scope=orders.read`, `aud=Orders API`, thời hạn 15 phút và trạng thái active.
4. Client gửi `A` đến Orders API. API introspect với AS, nhận `active:true` và metadata, rồi kiểm tra quyền truy cập đơn hàng cụ thể trước khi trả dữ liệu.
5. Nếu client cố gọi Payments API bằng `A`, Payments API phải từ chối vì audience không phù hợp, **dù AS phát hành token và nó chưa hết hạn**.
6. Khi người dùng thu hồi quyền, AS đánh dấu token/ủy quyền liên quan không còn hiệu lực. Introspection mới trả `active:false`; RS cache trước đó chỉ còn được dùng trong giới hạn đã thống nhất.

Một bộ kiểm thử tích hợp cần xác nhận ít nhất các trường hợp sau:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Token ngẫu nhiên không tồn tại | Introspection trả `active:false` |
| Token hết hạn hoặc đã thu hồi | Introspection trả `active:false` |
| RS chưa xác thực hoặc không được quyền tra cứu | AS từ chối introspection hoặc không tiết lộ dữ liệu theo chính sách |
| Token có scope đọc nhưng API yêu cầu scope ghi | RS từ chối (thường 403) |
| Token của Orders API dùng tại Payments API | RS từ chối do audience sai |
| Token đúng scope/audience nhưng người gọi không sở hữu đơn | RS từ chối theo quyền nghiệp vụ |
| AS tạm ngừng hoạt động, RS không có cache hợp lệ | RS không cấp quyền; phản hồi lỗi hạ tầng phù hợp |
| Token vừa bị thu hồi, RS còn cache tích cực | Chỉ có thể tiếp tục được chấp nhận trong giới hạn TTL và chính sách đã định |

Đây là ranh giới trách nhiệm cần nhớ khi thiết kế **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: **Authorization Server quyết định việc phát hành token, trạng thái và quyền đã cấp; Resource Server quyết định có chấp nhận token cho chính API và thao tác dữ liệu hiện tại hay không.** Với opaque token, introspection là một cách tiêu chuẩn hóa để RS truy vấn trạng thái đó, kèm đánh đổi về độ trễ, caching và khả năng chịu lỗi.

## Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò, authorization endpoint, token endpoint và các grant.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): truyền Bearer token và quy tắc xử lý lỗi Resource Server.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): cách RS hỏi AS về trạng thái token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): giao thức thu hồi token.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): công bố metadata endpoint và khả năng của AS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): chỉ định Resource Server đích.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): hướng dẫn bảo mật OAuth hiện đại.
