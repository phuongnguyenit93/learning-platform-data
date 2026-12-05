# Token bị dùng lại

## 1. Token bị dùng lại có nhất thiết là replay attack?

Trong OAuth 2.0, **replay** là việc một credential hoặc bằng chứng xác thực đã xuất hiện trước đó bị trình lại trong bối cảnh mà người nắm giữ không được phép, nhằm tạo request mới hoặc thực hiện lại hành động. Nhưng **không phải mọi lần access token được dùng lại đều là tấn công**.

Với **Bearer access token**, chính mô hình xác thực là: bên nắm được chuỗi token có thể trình nó cho Resource Server (RS) để truy cập tài nguyên. Một OAuth client hợp lệ thường dùng **cùng access token trong hàng chục hoặc hàng trăm request** cho đến khi token hết hạn, bị thu hồi hoặc có quyết định cấp token mới.

Ví dụ hoạt động bình thường:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_c7A...opaque-example
~~~

Vài giây sau, client vẫn dùng token đó:

~~~http
GET /api/orders/124 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_c7A...opaque-example
~~~

**Đây không phải replay attack chỉ vì giá trị access token trùng nhau.** OAuth 2.0 và RFC 6750 không mặc định yêu cầu một Bearer access token chỉ được sử dụng một lần.

Trái lại, nếu kẻ tấn công lấy được chuỗi `ot_c7A...opaque-example` từ log và gửi request bằng token đó, hành động này là **tái sử dụng credential trái phép**. Với Bearer thuần túy, RS không thể phân biệt một request hợp pháp với request của kẻ đánh cắp token **chỉ bằng cách so sánh chuỗi token**.

| Tình huống | Có nên chặn vì “token dùng lại”? | Lý do |
| --- | --- | --- |
| Browser hợp pháp gửi nhiều GET cùng Bearer token | **Không** | Đây là cách dùng access token bình thường |
| Client retry GET do kết nối chập chờn | **Không mặc định** | Retry có thể hợp lệ, vẫn phải kiểm tra token và policy |
| Kẻ khác sao chép Bearer token rồi gọi API | **Có rủi ro replay/credential theft** | Cần chống đánh cắp, ràng buộc bên gửi, giám sát và thu hồi |
| Client gửi lại đúng một DPoP proof đã sử dụng | **Phải được phát hiện/từ chối theo chính sách DPoP** | Proof có `jti` và giới hạn freshness, không phải credential có thể phát lại vô hạn |
| Refresh token cũ bị dùng lại sau rotation | **Dấu hiệu replay/compromise** | AS cần phát hiện và áp dụng chính sách token family |
| HTTP POST “tạo đơn” bị retry giống hệt | **Cần kiểm soát side effect** | Đây còn là vấn đề idempotency nghiệp vụ, không chỉ OAuth |

**Thông điệp cốt lõi:** cần phân biệt **token reuse hợp lệ**, **token theft/replay**, **proof replay**, **refresh-token replay** và **request replay gây lặp thao tác nghiệp vụ**. Mỗi loại có cơ chế chống riêng.

Bài thuộc chương **Replay protection** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, gắn với cơ chế opaque access token, introspection theo RFC 7662, scope, audience, thời hạn, thu hồi, caching, bảo vệ Bearer token và khả năng chịu lỗi. Mục tiêu là thiết kế hệ thống không nhầm việc tái sử dụng hợp pháp thành tấn công, nhưng cũng không mặc định token đang hoạt động là an toàn khi bị sao chép.

## 2. Các khái niệm cần tách rõ

| Khái niệm | Bằng chứng RS/AS nhìn thấy | Phòng vệ chính |
| --- | --- | --- |
| **Bearer token reuse** | Cùng token trong nhiều request | Cho phép trong lifetime, luôn xác minh policy |
| **Stolen-token replay** | Token hợp lệ được trình từ bên không được ủy quyền | Bảo vệ credential, sender-constraining, detection/revocation |
| **DPoP proof replay** | Cùng `jti`/proof hoặc proof không hợp lệ theo `htm`/`htu`/`ath` | Xác minh chữ ký, ràng buộc request/token và replay store |
| **Refresh token replay** | Refresh token đã quay vòng hoặc bị thu hồi xuất hiện lại | Refresh-token rotation và reuse detection, sender-constraining khi hỗ trợ |
| **Authorization code replay** | Mã ủy quyền đã đổi bị đổi thêm lần nữa | Authorization code một lần, ràng buộc client/redirect URI và PKCE |
| **Business operation replay** | Cùng POST/PATCH hoặc message tạo tác động trùng | Idempotency key, transaction, uniqueness, concurrency policy |
| **Captured HTTP request replay** | Sao chép nhiều header/body của một request cũ | Nếu chỉ có Bearer: khó phân biệt; dùng proof theo request hoặc nonce, kiểm soát side effect |

**OAuth scope** giới hạn **những loại thao tác** được thực hiện. **Audience** giới hạn **RS mà token được cấp cho**. **Expiration** và **revocation** giới hạn **thời gian có thể chấp nhận token**. Những lớp bảo vệ này làm giảm tác hại của replay nhưng **không tự chứng minh request do đúng người giữ token ban đầu gửi**.

### 2.1. Hai loại credential thường bị nhầm

- **Access token:** Client dùng với RS để gọi API. Một Bearer access token thường được dùng lại hợp pháp nhiều lần.
- **Refresh token:** Client dùng tại AS token endpoint để xin access token mới. Khi AS dùng rotation, refresh token cũ có thể trở thành vô hiệu ngay sau một lần đổi thành công.

Không áp dụng chính sách “access token một lần” cho mọi API chỉ vì refresh token đang sử dụng rotation. Làm vậy có thể phá vỡ client bình thường, tăng tải token endpoint và không giải quyết căn nguyên token theft.

## 3. Mô hình tấn công: kẻ khác có được token bằng cách nào?

Giả sử:

- AS: `https://auth.example.com`.
- Orders RS: `https://api.example.com/orders`.
- Opaque access token `T1` có `scope=orders.read orders.write`, `aud=Orders` và chưa hết hạn.
- Client hợp pháp giữ token để gửi `Authorization: Bearer T1`.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp pháp
    participant Leak as Log / Browser / Proxy
    participant A as Kẻ tấn công
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    C->>RS: Bearer T1, GET /orders/123
    C-->>Leak: T1 bị lộ do lỗi lưu/log/redirect
    A->>Leak: Lấy được T1
    A->>RS: Bearer T1, PATCH /orders/123
    RS->>AS: Introspect T1
    AS-->>RS: active=true, aud=Orders, scope=orders.read orders.write
    Note over RS: Bearer thuần túy không chứng minh ai đang giữ T1
    RS->>RS: Kiểm tra scope, ACL, policy và anomaly controls
    RS-->>A: Từ chối hoặc có nguy cơ chấp nhận theo quyền token
~~~

**Bảo mật opaque token không ngăn tự động việc sao chép:** nội dung chuỗi không đọc được nhưng kẻ tấn công không cần đọc để trình lại.

Các bề mặt rò rỉ thường gặp:

1. **HTTP plaintext hoặc TLS cấu hình sai:** token bị nghe lén hoặc gửi tới máy chủ giả.
2. **Reverse proxy, APM, tracing, debug log:** header `Authorization` được ghi nguyên.
3. **URL query `access_token=...`:** credential đi vào history, referrer, analytics hoặc access logs.
4. **XSS hoặc thư viện JavaScript bị xâm nhập:** mã độc đọc token mà ứng dụng browser có thể đọc hoặc gửi request dưới phiên hiện tại.
5. **Thiết bị/host bị xâm nhập:** token trong file cấu hình, crash dump, bộ nhớ, shell history.
6. **HTTP redirect hoặc global HTTP headers:** client tự gửi credential đến origin ngoài danh sách tin cậy.
7. **Queue, event hoặc support ticket:** ứng dụng copy raw Bearer token vào hệ thống khác.

Nếu kẻ tấn công chỉ có một token đủ quyền, **client authentication ở token endpoint không ngăn attacker trình token tới RS**. Client secret bảo vệ việc lấy token trong một số grant, nhưng không biến Bearer access token thành proof-of-possession.

### 3.1. Replay tại đúng audience khác với dùng sai audience

Token Orders bị gửi đến Payments API phải bị từ chối vì **wrong audience**, dù còn `active:true`. Đây là ràng buộc tốt giúp giảm phạm vi khai thác.

Nhưng nếu token bị đánh cắp được gửi đến **chính Orders API**, kiểm tra audience vẫn có thể đạt. Cần có biện pháp khác để giảm khả năng attacker thành công hoặc rút ngắn cửa sổ lạm dụng.

### 3.2. Quyền trên bản ghi không giải quyết hoàn toàn replay

Nếu `T1` đại diện `user-42`, RS vẫn phải kiểm tra người này có thể sửa đơn 123 hay không. Kiểm tra ACL/BOLA/tenant giúp ngăn truy cập đơn không thuộc quyền, nhưng **attacker sử dụng token đánh cắp cũng có thể được RS nhìn như user-42** khi Bearer không ràng buộc bên gửi.

Vì vậy ACL là bắt buộc, nhưng **không thay thế ràng buộc credential hoặc bảo vệ token khỏi bị lộ**.

## 4. Opaque access token và introspection có chống replay tự động không?

**Không.** RFC 7662 Token Introspection cho RS biết token có đang hoạt động hay không và có thể cung cấp metadata như scope, audience, issuer, client, expiration. Nó không tự nói token đang được trình bởi chủ thể đã giữ token ở lần đầu.

Request:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-orders-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

Response minh họa:

~~~json
{
  "active": true,
  "client_id": "shop-web",
  "sub": "user-42",
  "scope": "orders.read orders.write",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1893456000
}
~~~

Trong RFC 7662, `active` là trường Boolean bắt buộc trong response introspection thành công; các trường còn lại **tùy chọn theo chuẩn** dù có thể bắt buộc trong hợp đồng AS–RS.

Nếu hai request sử dụng cùng `T1` khi token còn hạn, AS thường trả `active:true` cho cả hai. Điều đó **đúng về mặt introspection**, không có nghĩa AS phát hiện được ai là người gửi request.

### 4.1. Không dùng số lần introspection làm bộ đếm replay

Một token có thể được introspect nhiều lần bởi nhiều RS instances vì cache miss, autoscaling, retry hoặc network recovery. Cấm token sau lần introspection đầu sẽ phá các request hợp lệ.

Không triển khai:

~~~text
if introspection_count(token) > 1:
    revoke(token)                 # SAI cho Bearer access token thông thường
~~~

Tương tự, **cùng IP** hoặc **IP thay đổi** không đủ khẳng định caller là hợp pháp hay attacker. NAT, mạng di động, proxy và failover có thể làm IP thay đổi; nhiều người dùng có thể dùng chung IP.

### 4.2. Các lớp mà introspection vẫn giúp chống tác hại replay

RS phải xác minh:

- `active` **đúng Boolean `true`**; revoked/expired/disabled không được cấp quyền.
- **Trusted issuer** và **expected audience** theo hợp đồng đã cấu hình, không tự đoán từ token text.
- **Granted scope** và quyền nghiệp vụ trên bản ghi.
- `exp`/`nbf` khi policy cần và metadata được cung cấp; không cache kết quả quá thời hạn.
- **Sender constraints** như DPoP hoặc mTLS khi token được phát hành có ràng buộc này.

Một introspection response `active:true` nhưng thiếu một trường bắt buộc theo hợp đồng **không được dùng để suy ra quyền còn thiếu**. Nếu AS có audience-aware introspection theo RS caller, phải kiểm thử bảo đảm đó; RFC 7662 không mặc định triển khai cơ chế này ở mọi AS.

## 5. Vì sao không thể phân biệt kẻ đánh cắp bằng Bearer thuần túy?

Giả sử hai request giống hệt:

~~~http
POST /api/orders/123/confirm HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_c7A...opaque-example
Content-Type: application/json

{"confirm":true}
~~~

Nếu cả client hợp pháp và attacker đều có chuỗi Bearer token, RS **không có thêm bằng chứng mật mã** để biết request nào do đúng thiết bị gửi. User-Agent/IP/địa lý, thời gian hoặc mẫu request có thể giúp phát hiện bất thường, nhưng không tương đương một proof ràng buộc token với một private key mà chỉ client hợp pháp nắm giữ.

Từ đó có ba hướng:

1. **Giảm khả năng token bị lộ:** TLS, không log, bảo vệ browser/BFF, kiểm soát secrets và redirects.
2. **Giảm giá trị token bị lộ:** scope/audience tối thiểu, lifetime ngắn, revoke và introspection TTL phù hợp.
3. **Ràng buộc bên gửi hoặc request:** DPoP, mTLS-bound access token, và các chứng cứ có nonce/`jti` khi giao thức hỗ trợ.

Một token dạng opaque có thể vẫn được **sender-constrained**. Opaque và Bearer là **hai trục khác nhau**: opaque nói về định dạng/khả năng đọc của chuỗi; Bearer nói về cách trình token. Khi dùng DPoP hoặc mTLS, quy tắc sử dụng token có thể thay đổi theo ràng buộc, mặc dù giá trị token vẫn opaque.

## 6. DPoP: bằng chứng theo request để hạn chế token replay

**RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)** mô tả cách client dùng một cặp khóa bất đối xứng để tạo **DPoP proof JWT**, chứng minh bên gửi có private key liên quan tới access token đã được phát hành.

Đường đi minh họa:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client có private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Tạo key pair và DPoP proof cho token request
    C->>AS: Token request + DPoP proof
    AS->>AS: Validate DPoP, ràng buộc public key
    AS-->>C: Access token type DPoP (có binding)
    C->>C: Tạo DPoP proof mới cho GET Orders
    C->>RS: Authorization: DPoP token + DPoP: signed proof
    RS->>RS: Verify token, public-key binding, htm/htu/iat/jti/ath
    RS-->>C: Đáp ứng nếu token và request policy đều hợp lệ
~~~

Với DPoP-bound access token, Resource Server thường nhận:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP ot_k92...dpop-bound-token
DPoP: eyJ...signed-proof-jwt
~~~

**Không** thay `Authorization: DPoP` bằng `Authorization: Bearer` rồi bỏ `DPoP` proof nếu AS phát hành token để dùng dưới kiểu DPoP. RS phải xác minh token type/binding đúng giao thức; chỉ có chuỗi access token là không đủ.

### 6.1. DPoP proof JWT mang những gì?

Ví dụ payload **minh họa** của DPoP proof cho một request:

~~~json
{
  "jti": "8c6b2b9a-2a74-40e0-9f98-f6a0a02d8b22",
  "htm": "GET",
  "htu": "https://api.example.com/api/orders/123",
  "iat": 1893455200,
  "ath": "example-base64url-hash-of-access-token"
}
~~~

Header JWT được ký có `typ: "dpop+jwt"`, thuật toán ký phù hợp và public JWK được dùng để kiểm tra chữ ký. Các claim quan trọng:

| Claim | Ý nghĩa | Nguy cơ khi không kiểm tra |
| --- | --- | --- |
| `jti` | Định danh duy nhất của proof | Một proof đã dùng có thể bị chấp nhận lặp |
| `htm` | HTTP method thực tế | Proof cho GET bị chuyển sang POST |
| `htu` | URI resource đích theo quy tắc DPoP | Proof cho API A dùng ở API B |
| `iat` | Thời điểm tạo proof | Proof cũ có thể phát lại quá lâu |
| `ath` | Hash của access token, dùng với protected resource request | Proof cho token khác bị tái sử dụng |
| `nonce` | Nonce do server cung cấp khi áp dụng | Không đáp ứng freshness policy của server |

**Chú ý:** `ath` áp dụng cho DPoP proof được gửi đến **Resource Server với access token**, không phải mọi DPoP proof ở mọi endpoint đều có `ath`. Các yêu cầu khác nhau theo luồng token request, protected resource request và refresh; RS phải theo đúng RFC 9449.

`htu` phải được so theo **quy tắc URI của DPoP**, không so tùy tiện bằng URL thô do header `X-Forwarded-*` chưa tin cậy dựng ra. Phần query và fragment được xử lý theo quy tắc chuẩn, và RS phải dùng địa chỉ/method thực tế được xác định qua proxy trust configuration.

### 6.2. DPoP binding không phải lấy từ token text

Với opaque DPoP-bound access token, AS có thể lưu public-key thumbprint trong Token Store và cung cấp binding cho RS qua introspection theo hợp đồng (ví dụ metadata `cnf.jkt` khi profile hỗ trợ).

RS phải kiểm tra **public key của DPoP proof khớp key đã được AS gắn với access token**, ngoài việc xác minh proof signature. Nếu chỉ kiểm tra proof tự ký mà không ràng buộc với token, attacker có access token đánh cắp có thể tự tạo cặp khóa mới và ký proof.

~~~text
Token Store:
  token_id: tok-901
  token_type: DPoP
  binding: public_jwk_thumbprint_A
  audience: Orders API
  scopes: [orders.read]

Attacker có opaque access token nhưng chỉ có private_key_B:
  proof ký bởi key_B có chữ ký hợp lệ
  nhưng thumbprint_B != thumbprint_A
  => REJECT
~~~

### 6.3. DPoP không chặn mọi replay của thao tác nghiệp vụ

DPoP chống việc kẻ **chỉ có chuỗi access token** dùng credential bằng proof của khóa khác. Nhưng:

- Kẻ đánh cắp **cả private key và access token** vẫn có thể tạo proof mới.
- XSS chạy trong browser có thể dùng chức năng ký hoặc khiến ứng dụng thực hiện request, ngay cả khi không trích xuất được khóa.
- Một request hợp lệ có proof hợp lệ vẫn có thể bị **gửi lại dưới proof mới** nếu attacker điều khiển client; DPoP không thay idempotency nghiệp vụ.
- Replay một proof cũ phải bị chặn bằng `jti`/freshness; chỉ xác minh chữ ký không đủ.

Do đó DPoP là **một lớp bảo vệ bổ sung**, không thay scope, audience, expiry, revocation, rate limit, ACL hoặc quy tắc chống tạo trùng.

## 7. Kiểm tra DPoP proof trên Resource Server

Khi dùng DPoP, RS cần xác minh **cả access token lẫn proof của request hiện tại**. Một pipeline khái niệm:

~~~mermaid
flowchart TD
    R[Request mang DPoP access token và proof] --> P{Token đã được xác minh?}
    P -->|Không| E401[401 / từ chối token]
    P -->|Có| B{Token có key binding?}
    B -->|Không đạt contract| E401
    B -->|Có| SIG{Proof signature, typ, alg, JWK hợp lệ?}
    SIG -->|Không| EPROOF[Reject invalid DPoP proof]
    SIG -->|Có| CONTEXT{htm, htu, ath, iat, nonce đúng request?}
    CONTEXT -->|Không| EPROOF
    CONTEXT -->|Có| K{Proof key khớp token binding?}
    K -->|Không| EPROOF
    K -->|Có| JTI{jti đã được sử dụng trong cửa sổ?}
    JTI -->|Có| EPROOF
    JTI -->|Chưa: ghi atomic| POL{Audience, scope, ACL hợp lệ?}
    POL -->|Không| E403[403 hoặc 401 theo lỗi cụ thể]
    POL -->|Có| OK[Xử lý request]
~~~

Thứ tự chi tiết và cách phân loại lỗi có thể thay đổi theo framework, nhưng **không được cấp Authentication thành công khi thiếu một kiểm tra bắt buộc**.

### 7.1. Checklist validator DPoP

Một RS có DPoP support phải kiểm tra:

1. **Access token:** Token được phát hành với binding đã được AS phê duyệt, đang active, issuer/audience đúng, chưa hết hạn/chưa revoke.
2. **Proof JWT:** Header `typ` đúng DPoP; thuật toán chữ ký cho phép; chữ ký hợp lệ; không chấp nhận `alg=none` hoặc khóa/thuật toán không phù hợp.
3. **Public key:** Public JWK trong proof hợp lệ và thumbprint của nó **khớp binding access token**.
4. **HTTP method:** `htm` đúng method của request tại RS theo quy tắc chuẩn.
5. **HTTP target URI:** `htu` đúng target URI theo DPoP, không tin header `Forwarded`/`X-Forwarded-Host` chưa được gateway xác thực.
6. **Token hash:** Với protected resource request, `ath` khớp hash của **chính access token được trình**, không phải giá trị từ request body.
7. **Freshness:** `iat` trong cửa sổ thời gian được phép; dùng server time tin cậy.
8. **Nonce nếu áp dụng:** `nonce` hợp lệ theo chính sách do AS/RS đưa ra.
9. **Replay uniqueness:** `jti` chưa được chấp nhận trước đó trong cửa sổ freshness **ở đúng phạm vi kiểm tra**, thực hiện ghi chống lặp an toàn.
10. **Quyền nghiệp vụ:** Scope/audience chưa đủ; kiểm tra ownership, tenant, trạng thái đối tượng, idempotency của side effect.

**Một DPoP proof có chữ ký đúng nhưng bị dùng lại với cùng `jti` vẫn không được coi là mới.** Nếu chỉ parse JWT và kiểm tra `exp` của access token, hệ thống chưa thực hiện chống replay proof.

### 7.2. Pseudocode minh họa

~~~text
function verify_dpop_resource_request(request):
    token = extract_one_access_token_from_dpop_authorization(request)
    proof = extract_one_dpop_proof(request)

    token_info = validate_opaque_token_via_trusted_introspection(token)
    require token_info.active is Boolean true
    require token_info belongs_to_this_issuer_and_audience
    require token_info has_dpop_key_binding

    jwt = parse_dpop_proof_without_trusting_claims(proof)
    require allowed_algorithm_and_typ(jwt)
    require valid_signature_with_embedded_public_jwk(jwt)
    require thumbprint(jwt.public_jwk) == token_info.bound_jwk_thumbprint
    require jwt.htm == request_effective_method
    require matches_dpop_htu_rules(jwt.htu, effective_resource_uri)
    require jwt.ath == base64url(sha256(ascii_bytes(token)))
    require jwt.iat within_server_time_freshness_window
    require nonce_policy_satisfied_if_required(jwt)

    replay_key = binding_scoped_replay_key(
        verified_key_thumbprint, jwt.jti, replay_domain
    )
    require replay_store.atomic_insert_if_absent(
        replay_key, ttl=freshness_retention_window
    )

    require token_info has_required_scope_for_endpoint
    require caller_authorized_for_requested_resource(token_info, request)
    return authenticated_caller(token_info)
~~~

Đây là **mã giả**, không phải toàn bộ thuật toán RFC 9449 hoặc implementation chạy trực tiếp. Cần đọc profile/interop requirements khi tích hợp, nhất là cách xử lý nonce, effective URI, clock skew, DPoP at AS token endpoint và cách xác định `jti` replay domain.

Khi dùng opaque access token, không tự decode token để lấy `cnf`. RS phải nhận key binding từ **nguồn đáng tin cậy**, chẳng hạn introspection metadata theo hợp đồng AS–RS.

## 8. Replay store: vì sao check-then-set không an toàn?

Nếu cùng một proof đến hai RS instances gần như đồng thời, một cache per-process đơn giản có thể không phát hiện được:

~~~text
Request proof P, jti=J đến RS-A và RS-B đồng thời.

RS-A: get(J) -> chưa có.
RS-B: get(J) -> chưa có.
RS-A: set(J), cho qua.
RS-B: set(J), cho qua.
~~~

Tương tự, một instance có hai threads kiểm tra độc lập có thể gặp race. **Cần thao tác test-and-insert nguyên tử**, không phải lần lượt `GET` rồi `SET`.

### 8.1. Dùng unique key + atomic operation

Ví dụ ý tưởng với một shared store có thao tác tương đương Redis `SET NX EX`:

~~~text
key = "dpop:jti:" + encode(
    HMAC_SHA256(replay_store_key, issuer_id + key_thumbprint + jti)
)

inserted = shared_store.SET(
    key, "seen", only_if_absent=true, expire_seconds=policy_window
)

if not inserted:
    reject_replayed_proof()
~~~

Đây là **pseudocode tương đương lệnh atomic cache**, không phải API Redis chính xác. Phải giới hạn kích thước dữ liệu đầu vào, xác thực proof trước khi tạo key/tốn bộ nhớ và bảo vệ key khỏi attacker điều khiển cardinality vô hạn.

**Điểm then chốt:** phạm vi khóa chống replay phải khớp ranh giới bảo vệ. Nếu yêu cầu proof chỉ dùng một lần trên toàn bộ một resource server group, **mọi instance có thể nhận cùng proof** phải truy vấn cùng một trạng thái uniqueness hoặc cơ chế nhất quán tương đương. Cache cục bộ từng pod không cung cấp uniqueness liên pod.

### 8.2. Cửa sổ lưu `jti` phải phù hợp freshness

RS chỉ nhận proof có `iat` còn trong một **cửa sổ thời gian ngắn có giới hạn**. Replay store giữ `jti` ít nhất đủ để một proof đã chấp nhận **không thể được chấp nhận lại khi nó vẫn thỏa freshness/nonce policy**.

Ví dụ thiết kế:

~~~text
accepted_past_window = 120 seconds
allowed_future_skew  = 5 seconds
retention_margin     = 10 seconds

replay_jti_retention >= total_time_the_proof_can_still_be_accepted
~~~

Không áp một TTL ví dụ như 120 giây cho mọi hệ thống. **Độ dài chính xác phụ thuộc chính sách RFC 9449, nonce, clock skew và cách validator xác định cửa sổ chấp nhận**. Nếu replay entry hết hạn trước khi proof cũ hết cửa sổ freshness, proof có thể lọt qua lần nữa.

Lưu `jti` vĩnh viễn lại tạo nguy cơ **đầy bộ nhớ và DoS**, nên phải chọn một cửa sổ bounded, giới hạn độ dài `jti`, quota và chiến lược capacity.

### 8.3. Nếu replay store hỏng thì sao?

Nếu RS **không thể bảo đảm tính duy nhất của proof** vì replay store timeout/partition, có hai lựa chọn policy rõ ràng:

- **Fail closed** cho endpoint yêu cầu bảo vệ replay mạnh, ví dụ thao tác thanh toán hoặc quản trị.
- Dùng một **cơ chế thay thế được thiết kế và kiểm chứng** có cùng bảo đảm, không đơn giản bỏ kiểm tra `jti`.

Không viết:

~~~text
try:
    assert_not_seen(jti)
catch CacheTimeout:
    continue_as_if_new()         # SAI nếu chống replay là yêu cầu bắt buộc
~~~

Sự cố replay store là lỗi **hạ tầng xác minh**, không phải bằng chứng proof mới. Có thể trả 503 để client retry theo backoff thay vì giả mã lỗi token.

### 8.4. Nếu proof đến lần hai do retry hợp lệ?

Một client bị timeout có thể retry request. Nếu nó gửi **nguyên proof cũ**, replay store có thể từ chối, dù client không phải attacker. Cách đúng là client **tạo DPoP proof mới cho mỗi request được thử**, với `jti` mới và `iat`/nonce hợp lệ, trong khi vẫn dùng cùng DPoP-bound access token khi token còn hoạt động.

Với POST/PATCH tạo side effect, proof mới **không tự đảm bảo thao tác chỉ xảy ra một lần**. Cần idempotency hoặc trạng thái nghiệp vụ để kiểm soát retry.

## 9. DPoP nonce: tăng freshness nhưng không thay replay store

RFC 9449 cho phép Authorization Server hoặc Resource Server yêu cầu **nonce** bằng một challenge riêng để ràng buộc proof với một giá trị do server cung cấp.

Một luồng minh họa:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    C->>RS: DPoP-bound access token + proof chưa đạt nonce policy
    RS-->>C: DPoP nonce challenge (theo RFC 9449)
    C->>C: Tạo proof MỚI có nonce server, iat/jti mới
    C->>RS: DPoP-bound token + proof mới + nonce
    RS->>RS: Verify nonce, signature, binding, ath, htm/htu, jti
    RS-->>C: Trả kết quả nếu authorization hợp lệ
~~~

**Không coi nonce là mật khẩu bí mật:** nonce dùng để hỗ trợ freshness/challenge, và giá trị của nó có thể được client biết. Hệ thống phải xác minh nonce theo thiết kế, không chấp nhận bất kỳ chuỗi nào client tự tạo.

Nonce có thể được ràng buộc theo một session/caller/AS hoặc RS context, có thời hạn và chính sách thay đổi riêng. **Một server nonce không mặc nhiên là một-use** nếu giao thức/chính sách cho phép dùng trong nhiều proof mới; `jti` vẫn đóng vai trò phân biệt proof riêng lẻ.

Nếu client nhận nonce mới do server yêu cầu, nó phải **tạo proof mới có chữ ký hợp lệ**, không thể sửa claim `nonce` trong JWT đã ký mà giữ nguyên signature.

### 9.1. Sai lầm phổ biến với nonce

| Sai lầm | Hệ quả |
| --- | --- |
| Dùng một giá trị nonce cố định cho mọi client và vô thời hạn | Không mang lại freshness đủ tốt |
| Cho client tự chọn nonce và RS chấp nhận bất kỳ | Challenge không có giá trị kiểm chứng |
| Chỉ kiểm tra nonce, không kiểm tra `jti` | Một proof hợp lệ có thể phát lại |
| Chấp nhận proof `iat` quá cũ chỉ vì nonce đang đúng | Có thể mở rộng replay window |
| Trả nonce/log proof mà không cân nhắc privacy | Lộ metadata/chi phí logging |
| Mỗi pod có nonce policy không nhất quán | Client gặp vòng lặp challenge khi load-balanced |

## 10. mTLS certificate-bound access token và replay

**RFC 8705** mô tả **mutual-TLS client authentication** và **certificate-bound access tokens**. Trong mô hình sender-constrained, AS gắn access token với **client certificate**, và RS phải kiểm tra chứng chỉ của caller khi token được sử dụng.

### 10.1. Opaque token vẫn có thể được gửi qua Bearer header

Ví dụ một token mTLS-bound có thể được truyền:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_mTLS...opaque-reference
~~~

Điểm quyết định **không chỉ là header Bearer**: RS còn phải thấy **TLS client certificate hợp lệ** và xác minh binding giữa certificate hiện tại với token theo hợp đồng.

Trong introspection metadata, khi hệ thống dùng profile hỗ trợ, AS có thể đưa thumbprint chứng chỉ trong đối tượng `cnf`, chẳng hạn:

~~~json
{
  "active": true,
  "client_id": "warehouse-sync",
  "scope": "orders.write",
  "aud": ["https://api.example.com/orders"],
  "cnf": {
    "x5t#S256": "example-certificate-thumbprint"
  },
  "exp": 1893456000
}
~~~

RS cần xác minh thumbprint gắn token khớp **certificate của chính TLS connection được xác thực**, không phải một header tùy tiện như `X-Client-Cert` mà Internet client có thể giả mạo.

### 10.2. TLS termination ở gateway

Nếu gateway chấm dứt mTLS:

~~~text
Client --mTLS--> Gateway --protected internal hop--> Resource Server
~~~

RS chỉ được tin kết quả xác minh certificate do gateway truyền khi:

- Gateway **được xác thực** với RS qua kênh tin cậy.
- Gateway **loại bỏ header certificate giả** do client cung cấp và phát lại assertion được bảo vệ.
- Token binding và audience được thực thi đúng nơi, không bỏ qua do proxy.
- Đường truy cập trực tiếp tới RS bị chặn hoặc phải tự xác minh binding.

**Không** coi một chuỗi PEM trong header do người dùng gửi là chứng minh đã thực hiện TLS client authentication.

### 10.3. mTLS ngăn được gì, không ngăn được gì?

Nếu attacker chỉ lấy được token text mà **không có private key của client certificate**, nó khó trình token mTLS-bound thành công tại RS tuân RFC 8705.

Nhưng:

- Nếu private key/certificate cũng bị xâm nhập, cần revoke và rotation.
- Certificate binding không ngăn client hợp lệ **cố ý** lặp lại một thao tác nghiệp vụ.
- mTLS không mặc định tạo `jti` proof duy nhất cho từng HTTP request như DPoP.
- Nó không thay scope, audience, token lifetime, ACL, revocation hoặc transaction idempotency.

**Phân biệt:** *mTLS client authentication tại token endpoint* và *RS xác minh certificate-bound access token khi sử dụng* là hai bước. Chỉ bật mTLS ở AS không bảo đảm RS đã thực thi token binding.

## 11. Refresh token rotation: nơi “token bị dùng lại” thực sự là dấu hiệu quan trọng

Một **refresh token** khác Bearer access token. Khi hệ thống dùng **refresh token rotation**, AS cấp refresh token mới sau mỗi lần refresh thành công và **vô hiệu refresh token cũ**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    C->>AS: Refresh bằng R1 (hợp lệ)
    AS->>AS: Validate R1, client binding, grant
    AS->>AS: Đánh dấu R1 đã sử dụng; tạo R2
    AS-->>C: Access token A2 + refresh token R2
    C->>AS: Refresh bằng R2
    AS->>AS: Đánh dấu R2 đã sử dụng; tạo R3
    AS-->>C: Access token A3 + refresh token R3
    Note over AS: R1 và R2 không còn là refresh token hiện hành
    C->>AS: Một bên khác trình lại R1
    AS->>AS: Phát hiện reuse token đã rotated
    AS-->>C: Từ chối; xử lý token family theo policy
~~~

RFC 9700 (OAuth 2.0 Security Best Current Practice) mô tả rotation như một biện pháp **phát hiện replay refresh token** cho public clients trong các điều kiện áp dụng; sender-constrained refresh tokens là hướng khác. Cần tuân yêu cầu/threat model thực tế, không tự áp một hành vi rotation chung cho mọi AS và mọi loại client.

### 11.1. Token family và state machine

Mô hình:

~~~text
refresh token family F-42:
    R1 --refresh--> R2 --refresh--> R3

state:
    R1 = ROTATED / CONSUMED
    R2 = ROTATED / CONSUMED
    R3 = ACTIVE

request với R1 hoặc R2 sau rotation:
    => không cấp access token
    => có thể đánh dấu family COMPROMISED theo chính sách
    => thu hồi các refresh/access tokens liên quan theo contract
~~~

**AS có thể không biết bên nào là attacker**, nếu cả kẻ đánh cắp và client hợp pháp đều có cùng refresh token. Vì thế phản ứng an toàn thường là thu hồi token family/grant bị nghi compromise và yêu cầu authorization lại.

### 11.2. Tránh race hai request refresh hợp pháp

Một client có thể vô tình gửi **hai refresh requests đồng thời** từ hai tab hoặc hai workers:

~~~text
Tab A có R1 -> gọi /token (refresh).
Tab B cũng có R1 -> gọi /token (refresh).

Tab A thành công: R1 -> R2.
Tab B đến sau: R1 đã consumed -> bị phát hiện reuse.
~~~

Không nên kết luận ngay “kẻ tấn công” nếu quan sát có reuse; nhưng **không được trả lại access token mới cho request dùng R1 đã mất hiệu lực** chỉ để tránh làm khó client.

Biện pháp:

1. Client dùng **single-flight/mutex** khi refresh cùng một session, cập nhật refresh token mới cho các yêu cầu chờ.
2. AS thực hiện state transition **nguyên tử**, không để hai request cùng dùng R1 đều nhận hai refresh token hợp lệ mà không có policy.
3. Phản ứng khi reuse phải theo **threat model/contract**, có logging không lộ credential và xử lý UX đăng nhập lại.
4. Nếu AS có grace/concurrency policy được thiết kế, phải giới hạn và đánh giá rủi ro rõ, không mở một cửa sổ vô hạn cho refresh token cũ.

### 11.3. Pseudocode AS chống refresh replay

~~~text
function rotate_refresh_token(raw_refresh, authenticated_client):
    row = lookup_refresh_token_securely(raw_refresh)
    require row.belongs_to(authenticated_client)
    require grant_and_client_are_eligible(row)

    transaction_with_atomic_state_transition:
        if row.status == CONSUMED:
            mark_family_suspected_compromise(row.family_id)
            deny_refresh_and_apply_family_policy()
        if row.status != ACTIVE or now >= row.expires_at:
            deny_refresh()

        mark row as CONSUMED
        issue new refresh token linked_to_same_family
        issue access token with no broader_scope_or_audience
        persist_all_changes_consistently
    commit
~~~

Đây là pseudocode. Trong sản phẩm thực, nhánh phát hiện reuse, revoke family và tạo token phải có **transaction/race handling** để không vô tình trả token trong một transaction đã bị rollback. Không log raw refresh token hoặc đưa nó vào outbox events.

### 11.4. Replay của authorization code

**Authorization code** cũng nên được dùng **một lần**. AS phải từ chối đổi cùng một code lần thứ hai; theo RFC 6749, nếu code bị dùng lại, AS cần xem xét vô hiệu những token đã phát hành từ code đó theo quy định tương ứng.

**PKCE (RFC 7636)** bổ sung `code_verifier`/`code_challenge` để kẻ lấy được authorization code không dễ đổi code sang token nếu không có verifier hợp lệ. PKCE bảo vệ **code exchange**, không tự sender-constrain access token Bearer sau khi phát hành.

## 12. Replay của request ghi dữ liệu: idempotency khác token replay

Một request `POST /orders` có thể được client gửi hai lần do timeout hoặc retry, **cả hai lần đều kèm token hoàn toàn hợp lệ**. Hệ thống có thể tạo **hai đơn hàng**, dù không có ai đánh cắp token.

~~~text
Client -> RS: POST /orders {item:p1, quantity:1}
RS ghi đơn hàng 101, nhưng response mất do mạng.

Client retry cùng POST.
RS ghi tiếp đơn hàng 102.

=> Duplicate side effect dù OAuth authentication đều đúng.
~~~

**Idempotency** xử lý vấn đề nghiệp vụ này; DPoP hoặc mTLS **không thay thế idempotency**.

### 12.1. Ví dụ idempotency key cho API tạo đơn

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer ot_...opaque-access-token
Content-Type: application/json
Idempotency-Key: req-8d7a2

{"product_id":"p-1","quantity":1}
~~~

`Idempotency-Key` là **một hợp đồng ứng dụng** (không phải claim OAuth chuẩn). RS có thể lưu **kết quả của lần đầu** theo khóa, caller, endpoint và hash nội dung để trả kết quả nhất quán cho những retry hợp lệ.

### 12.2. Thiết kế idempotency đúng

| Yêu cầu | Mục tiêu |
| --- | --- |
| Key ràng buộc với **caller/tenant** và action | Không cho client A đọc/reuse kết quả của client B |
| Hash hoặc fingerprint **request parameters** | Không dùng cùng key để thực hiện hai nội dung khác nhau |
| Atomic claim unique key | Chỉ một request thực thi side effect ở cùng thời điểm |
| Kết quả lưu nhất quán với transaction | Không có trạng thái “đã ghi đơn nhưng chưa lưu idempotency” tạo duplicate |
| TTL/retention theo nghiệp vụ | Chặn retry trong cửa sổ cần thiết, không lưu vĩnh viễn mọi key |
| Authorization vẫn chạy trên mỗi lần gọi | Một key có trước không được vượt qua token/ACL khi gọi lại |
| Khóa chống retry không mang secret | Không dùng raw access token làm idempotency key |

Ví dụ pseudocode:

~~~text
function create_order(verified_caller, idempotency_key, request):
    require authenticated_caller_has_scope("orders.write")
    require caller_can_create_order(verified_caller, request)
    request_fingerprint = hash_canonical_business_payload(request)

    transaction:
        record = claim_unique_key(
            tenant_id, verified_caller.id, "create_order", idempotency_key
        )
        if record completed:
            require record.fingerprint == request_fingerprint
            return stored_safe_response(record)
        if record in_progress_by_other_request:
            return retry_after_or_conflict()

        order = create_one_order(request)
        store_result_and_mark_key_completed(record, request_fingerprint, order)
    commit
    return order
~~~

Đây là mô hình khái niệm. Đối với **giao dịch tài chính**, cần tham chiếu hợp đồng nghiệp vụ và bảo đảm database/transaction; không chỉ dùng một cache key dễ hết hạn trước khi side effect hoàn tất.

### 12.3. DPoP proof mới khi retry vẫn phải đi cùng idempotency key cũ

Giả sử client dùng DPoP cho POST tạo đơn:

~~~text
Attempt 1:
  DPoP proof: jti = P1
  Idempotency-Key: K1
  POST /orders {same payload}

Timeout, client retry:
  DPoP proof: jti = P2   # MỚI, không bị từ chối là proof replay
  Idempotency-Key: K1    # GIỮ NGUYÊN, tránh tạo hai đơn
  POST /orders {same payload}
~~~

**Cùng token**, **DPoP proof mới**, **idempotency key cũ** là tổ hợp có ý nghĩa cho một retry hợp lệ. Đây là ba khái niệm khác nhau: credential được phép dùng lại, proof không được phát lại, còn side effect cần được deduplicate.

## 13. Phát hiện nghi vấn token theft và reuse trong vận hành

Không phải mọi hệ thống đều có thể sử dụng DPoP/mTLS cho mọi client. Khi còn dùng Bearer token, các **tín hiệu bất thường** giúp phát hiện và giảm tác hại dù chúng không chứng minh được cryptographic possession.

| Tín hiệu | Cách diễn giải có thể | Điều cần tránh |
| --- | --- | --- |
| Một token được trình từ nhiều mạng xa nhau trong thời gian ngắn | Token có thể bị lộ | IP thay đổi không chứng minh theft do NAT, VPN, roaming |
| Cùng token xuất hiện với user-agent khác thường | Ứng dụng bị giả hoặc token lộ | Header User-Agent có thể bị giả |
| Scope write được dùng trên endpoint mới hoặc tần suất tăng | Tăng rủi ro lạm dụng | Client có thể đang thực hiện chiến dịch hợp lệ |
| Có nhiều 401 `invalid_token` sau revoke | Attacker đang retry credential cũ | Client lỗi cache cũng tạo 401 |
| Refresh token consumed bị trình lại | Replay hoặc race giữa các request refresh | Phải xử lý an toàn, không chỉ dựa vào heuristic |
| DPoP `jti` trùng trong freshness window | Proof reuse/replay | Cũng có thể là client retry sai hoặc hệ thống proxy retransmit |
| Bearer token xuất hiện trong URL, logs hoặc support ticket | Rò rỉ credential có khả năng sử dụng lại | Không sao chép token để điều tra ở nơi mới |

**Heuristics là tín hiệu**, không thay cho policy token acceptance. Hệ thống có thể kết hợp rate limiting, anomaly detection và step-up authentication cho giao dịch nhạy cảm, nhưng cần giới hạn false positives và không dùng hành vi mạng đơn giản để định danh người dùng chính xác.

### 13.1. Ghi audit mà không lộ token

Một sự kiện:

~~~json
{
  "event": "dpop.proof.rejected",
  "reason": "REPLAYED_JTI",
  "issuer_id": "commerce-as",
  "resource_server": "orders-api",
  "request_id": "req-7349",
  "timestamp": "2026-12-05T03:12:00Z"
}
~~~

**Không ghi nguyên access token, refresh token, DPoP proof, client secret hoặc private key** vào audit logs. Có thể dùng token ID nội bộ hoặc HMAC fingerprint có khóa/retention phù hợp nếu thực sự cần đối chiếu sự kiện theo credential.

Khi debug:

- Redact `Authorization`, `DPoP`, form field `token`/`refresh_token` và query `access_token`.
- Không dùng raw token làm label Prometheus (vừa rò rỉ vừa tăng cardinality).
- Phân quyền và giới hạn thời gian lưu logs chứa subject/client/tenant metadata.
- Phân biệt **proof replay confirmed** với **suspected bearer theft** trong incident record.

### 13.2. Khi nào nên tự động revoke?

Nếu AS có bằng chứng chắc chắn refresh token cũ bị dùng lại sau rotation, chính sách có thể yêu cầu **thu hồi token family/grant**. Với cùng Bearer access token được gọi từ hai IP, tự động revoke mọi trường hợp có thể gây gián đoạn cho người dùng hợp pháp.

Nên định nghĩa **ngưỡng, confidence, tác động và cơ chế recovery**, đặc biệt khi hệ thống có người dùng di động, ứng dụng nhiều instance hoặc môi trường doanh nghiệp qua proxy.

## 14. Expiration, thu hồi và caching tác động đến replay thế nào?

Một attacker có token Bearer bị lộ sẽ chỉ sử dụng được khi RS còn chấp nhận token. **Thời hạn ngắn và revocation** giảm cửa sổ lạm dụng; **positive introspection cache** có thể làm thu hồi được nhìn thấy trễ.

### 14.1. Ví dụ revocation propagation

~~~text
10:00:00  Orders RS introspect T1 -> active=true.
          Cache kết quả tối đa 20 giây.

10:00:05  AS thu hồi T1 do phát hiện token lộ.
10:00:06  AS introspection mới đã trả active=false.

10:00:10  Attacker gửi Bearer T1 tới Orders RS.
          Nếu RS dùng cache active=true vẫn còn TTL:
          có thể tạm chấp nhận theo chính sách cache.

10:00:20  Cache hết TTL, RS introspect lại -> active=false.
          Token bị từ chối.
~~~

Vì vậy, **revoke tại AS không đồng nghĩa mọi RS dừng chấp nhận tức thì**. Nếu yêu cầu phản ứng dưới 5 giây, positive cache TTL 20 giây có thể không đạt nếu thiếu push invalidation hoặc kiểm tra state mới.

### 14.2. Bảo đảm TTL không vượt token lifetime

Ví dụ:

~~~text
max_positive_cache_ttl = 15 seconds
clock_safety_margin = 2 seconds

ttl = max(0, min(
    max_positive_cache_ttl,
    token_exp - trusted_now_utc_seconds - clock_safety_margin
))
~~~

Nếu token chỉ còn 7 giây trước `exp`, TTL ví dụ tối đa **5 giây**, không phải 15. Những giá trị này do hệ thống thiết kế; RFC 7662 không áp một TTL cố định.

Với opaque token, `exp` là metadata **tùy chọn trong RFC 7662**. Nếu AS không trả `exp`, RS phải có TTL tối đa được quy định theo hợp đồng AS–RS hoặc không cache; không coi token active là vô thời hạn.

### 14.3. Cache keys và ranh giới tin cậy

~~~text
cache_key = (
    trusted_issuer,
    authenticated_introspection_caller,
    expected_resource_audience,
    HMAC_SHA256(local_cache_key, raw_access_token)
)
~~~

Không chia sẻ kết quả Orders với Payments, hoặc issuer tenant A với tenant B. Token text giống nhau cũng không bảo đảm giống ngữ cảnh, nhất là nếu AS thực hiện audience-aware introspection theo caller.

**Cache introspection và cache DPoP `jti` có mục đích khác nhau:**

- Introspection positive cache: giảm round-trip xác minh **access token**, có TTL không vượt `exp`.
- DPoP replay store: nhớ **proof `jti` đã dùng** trong cửa sổ proof còn được chấp nhận.
- Idempotency store: nhớ **kết quả thao tác nghiệp vụ** cho cùng request key trong retention riêng.

Không dùng chung một TTL cho cả ba chỉ vì cùng sử dụng Redis.

### 14.4. Push invalidation và race với response cũ

Ngay cả khi AS phát sự kiện `TOKEN_REVOKED` tới RS, phải chú ý race:

~~~text
t0  RS gửi introspection T1.
t1  AS đọc active=true, response bị chậm.
t2  AS revoke T1, gửi event.
t3  RS nhận event và xóa cache.
t4  Introspection response từ t1 tới RS, active=true.
t5  Nếu RS cache lại => T1 có thể bị hồi sinh tạm thời.
~~~

Một **revocation generation/version hoặc tombstone** và thao tác atomic compare-before-cache có thể ngăn cache ghi lại kết quả cũ. Hard TTL ngắn vẫn là cơ chế fallback khi event bị mất hoặc consumer không cập nhật kịp.

### 14.5. Khi AS hoặc replay store không sẵn sàng

| Sự cố | Kết luận an toàn |
| --- | --- |
| Introspection timeout, không cache token còn hợp lệ | **Fail closed**, không xác thực từ chuỗi token |
| Introspection trả `active:false` | Từ chối, không bị local cache/clock đảo thành true |
| Positive cache hết TTL khi AS outage | Không tự kéo dài cache |
| DPoP replay store timeout nhưng proof cần uniqueness | Không bỏ qua kiểm tra; xử lý như verification unavailable |
| AS báo 401 do RS introspection credential sai | Lỗi cấu hình RS–AS, không chứng minh token client invalid |
| Redis mất dữ liệu `jti` hoặc cache failover | Không coi mọi proof từng dùng là mới nếu replay window vẫn mở |

**Fail closed** nghĩa là không cho truy cập khi thiếu bằng chứng cần thiết; vẫn nên phân biệt lỗi **hạ tầng xác minh** (có thể 503) với token không hợp lệ (401) hoặc thiếu quyền (403), để bảo vệ hệ thống khỏi retry/refresh vô ích.

## 15. Gateway, browser, BFF và service-to-service

### 15.1. Browser token và XSS

Nếu JavaScript trong một origin có thể đọc Bearer access token, XSS có thể đánh cắp token hoặc gửi request dưới quyền ứng dụng. **DPoP không triệt tiêu XSS**: mã độc chạy cùng origin có thể kích hoạt lệnh ký nếu ứng dụng cho phép, dù private key không xuất ra ngoài.

Biện pháp vẫn gồm:

- Chống XSS bằng escaping theo ngữ cảnh, CSP, kiểm soát thư viện bên thứ ba.
- Hạn chế quyền access token, tuổi thọ token và lưu trữ phù hợp threat model.
- Không đưa token vào URL, logs hoặc local storage theo kiểu mặc định thiếu đánh giá.
- Cân nhắc **Backend For Frontend (BFF)** giữ token trong backend thay vì trình duyệt.

### 15.2. BFF không loại bỏ mọi replay

BFF có thể gửi Bearer token tới RS còn browser chỉ giữ session cookie:

~~~text
Browser --session cookie--> BFF --Bearer access token--> Orders RS
~~~

Điều này làm giảm khả năng JavaScript đọc access token, nhưng session cookie cần **Secure, HttpOnly, SameSite và CSRF protection** theo mô hình. Nếu attacker đánh cắp session cookie hoặc thực hiện CSRF, có rủi ro request trái phép ở BFF dù Bearer token chưa lộ.

**CSRF và Bearer replay không phải cùng một vấn đề**, nhưng đều có thể gây side effect nếu kiến trúc phân quyền lỏng lẻo.

### 15.3. Không forward token qua API khác audience

~~~text
Shop Web -> Orders API (aud=Orders)
Orders API -> Payments API
~~~

Orders không được tự gửi nguyên `T-orders` sang Payments chỉ vì hai service cùng issuer. Cần token đúng **audience Payments** qua client credentials hoặc delegation/token exchange đã được AS cho phép. Với DPoP/mTLS, downstream cũng phải thực thi ràng buộc sender theo token mới.

### 15.4. Service mesh và mTLS binding

Mesh mTLS giữa các service **không tự chứng minh** access token đã được ràng buộc với client certificate theo RFC 8705. RS phải kiểm tra binding từ AS và identity của kết nối nơi token được dùng.

Tương tự, gateway nhận DPoP proof nhưng chỉ forward `X-Proof-Verified: true` chưa được bảo vệ thì RS có thể bị giả mạo. Nếu offload validation tại gateway, cần **kênh mTLS/trust assertion** đã xác minh, loại bỏ spoofed headers và ràng buộc route/audience.

### 15.5. Retry qua proxy

Reverse proxy có thể retry request mạng sau timeout. Nếu proxy gửi lại **cùng DPoP proof**, RS có thể từ chối vì `jti` đã được ghi nhận. Nếu proxy tự tạo proof mới mà không giữ private key hợp pháp, nó cũng không được làm vậy.

Thiết kế cần rõ **bên nào chịu trách nhiệm ký proof** và **tầng nào được retry**. Với POST/PATCH, hạn chế retry tự động ở proxy và áp dụng idempotency/transaction policy để tránh hai lần side effect.

## 16. HTTP errors và phản ứng của client khi replay bị nghi ngờ

**RFC 6750** định nghĩa Bearer errors như `invalid_token` và `insufficient_scope`. **RFC 9449** có các lỗi/challenge đặc thù của DPoP, ví dụ invalid DPoP proof hoặc server yêu cầu nonce.

| Tình huống | Hành vi điển hình |
| --- | --- |
| Bearer access token không hợp lệ, expired, revoked | HTTP 401 với Bearer `invalid_token` khi phù hợp |
| Token hợp lệ nhưng thiếu `orders.write` | HTTP 403 `insufficient_scope` |
| DPoP-bound token thiếu/sai proof | Không chấp nhận; challenge/lỗi DPoP phù hợp |
| DPoP proof có `jti` bị replay | Từ chối proof; không xử lý nghiệp vụ |
| RS yêu cầu DPoP nonce mới | Trả DPoP challenge/nonce theo chuẩn; client tạo proof mới |
| Replay store không khả dụng | Fail closed; có thể HTTP 503 |
| Refresh token đã consumed xuất hiện lại | AS từ chối refresh và áp dụng token-family policy |
| Hai POST cùng idempotency key nhưng payload khác | Từ chối như conflict/validation error theo hợp đồng |
| Request bị từ chối do ACL dù token hợp lệ | 403 hoặc 404 theo chính sách bảo vệ thông tin |

Ví dụ Bearer token revoked:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
~~~

**Không giả lập một `invalid_token` khi thực tế replay store đang outage**, vì điều đó có thể khiến client refresh vô hạn và che giấu vấn đề HA. Không tiết lộ token, private key, DPoP proof hoặc raw `jti` trong lỗi công khai khi không cần thiết.

### 16.1. Client retry đúng cách sau nonce challenge

Một client DPoP hiểu giao thức sẽ:

1. Đọc challenge/nonce từ đúng RS/AS đã tin cậy.
2. Giới hạn số lần retry và kiểm tra origin/resource.
3. Sinh **proof mới** theo method/target hiện tại, `jti` mới, `iat`/`nonce` mới và `ath` đúng token khi gọi RS.
4. Gửi lại request nếu operation cho phép; nếu có side effect phải áp dụng idempotency.
5. Nếu proof vẫn bị từ chối, không lặp mãi; ghi lỗi an toàn và yêu cầu xử lý phù hợp.

**Không dùng nonce nhận từ một RS không đáng tin để điều khiển request gửi sang RS khác**, tránh confused deputy và credential forwarding.

## 17. Spring Security: xác minh opaque token và tích hợp replay protection

Một ứng dụng Spring Boot/Spring Security Resource Server có thể nhận opaque Bearer token và gọi RFC 7662 introspection:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_CLIENT_SECRET}
~~~

Credential introspection thuộc **backend Resource Server**; lấy từ secret manager/runtime configuration, không hardcode vào source và không cho browser biết. Ví dụ giả định AS hỗ trợ RS client authentication bằng Basic; nếu AS yêu cầu mTLS hoặc phương thức khác, cần cấu hình HTTP client/introspector theo hợp đồng.

### 17.1. Cấu hình Bearer scope thông thường

~~~java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));

    return http.build();
}
~~~

Ví dụ trên cần import/dependency và cấu hình theo phiên bản Spring Security thực tế. Nó chỉ minh họa kiểm tra scope với opaque Bearer token; **không tuyên bố đã có DPoP hoặc replay-proof `jti` validation mặc định**.

Những việc còn phải làm:

- Kiểm tra issuer/audience/expiry và caller-bound introspection contract trước khi tạo Authentication thành công.
- Với **Bearer thuần túy**, cho phép reuse hợp pháp cho nhiều request; không tự dùng một lần rồi revoke.
- Nếu AS phát hành **DPoP-bound opaque token**, thêm support DPoP scheme + proof validator, token key binding và shared replay store; **không dùng pipeline Bearer mặc định thay thế validation đó**.
- Nếu token **mTLS-bound**, kiểm tra certificate binding thực tế từ kết nối TLS/proxy trust policy.
- Bảo vệ mọi endpoint và data-level ACL; cấu hình thiếu path không được tự biến thành `permitAll`.

### 17.2. Logic custom introspector

Pseudocode:

~~~text
function trusted_introspector(raw_token):
    result = AS.introspect(raw_token, authenticated_RS_credentials)
    require result.active is Boolean true
    require correct_trusted_issuer_or_equivalent_endpoint_binding(result)
    require expected_audience_or_verified_caller_binding(result)
    require time_and_sender_binding_metadata_valid(result)

    return principal_and_granted_scopes(result)
~~~

Khi token có `cnf` hoặc token type đòi DPoP/mTLS, introspector cần bảo tồn metadata binding cho lớp xác minh request. **Đừng chỉ map `scope` thành authorities rồi bỏ `cnf`**: làm vậy có thể vô tình biến sender-constrained token thành Bearer thông thường.

### 17.3. Ví dụ Java cấp `Clock` cho freshness policy

Một component có thể nhận `Clock`:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ProofFreshnessPolicy {
    private final Clock clock;
    private final Duration maxPast;
    private final Duration maxFuture;

    public ProofFreshnessPolicy(
            Clock clock, Duration maxPast, Duration maxFuture) {
        this.clock = clock;
        this.maxPast = maxPast;
        this.maxFuture = maxFuture;
    }

    public boolean isWithinWindow(long iatEpochSeconds) {
        Instant iat = Instant.ofEpochSecond(iatEpochSeconds);
        Instant now = clock.instant();
        return !iat.isBefore(now.minus(maxPast))
            && !iat.isAfter(now.plus(maxFuture));
    }
}
~~~

Đây là **một thành phần kiểm tra thời gian độc lập**, không phải toàn bộ DPoP validator. Nó chưa xác minh proof signature, token binding, `ath`, `htm`, `htu`, nonce hoặc `jti` replay. Phải validate miền giá trị `iat` và chống overflow trong code production.

### 17.4. Unit test tại ranh giới thời gian

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

long nowSec = 1893456000L;
Clock fixed = Clock.fixed(
    Instant.ofEpochSecond(nowSec),
    ZoneOffset.UTC
);

ProofFreshnessPolicy policy = new ProofFreshnessPolicy(
    fixed, Duration.ofSeconds(120), Duration.ofSeconds(5)
);

assert policy.isWithinWindow(nowSec - 119);
assert policy.isWithinWindow(nowSec + 5);
assert !policy.isWithinWindow(nowSec - 121);
assert !policy.isWithinWindow(nowSec + 6);
~~~

Đoạn code dùng Java assertions để minh họa; khi viết test thực tế nên dùng JUnit assertions để không phụ thuộc JVM assertion flag. Những mốc `120` và `5` giây chỉ là **chính sách giả định**, không phải default cố định của RFC 9449.

### 17.5. Không tự coi Redis `SETNX` là DPoP implementation hoàn chỉnh

Nếu dùng Redis/DB để lưu `jti`, vẫn cần:

- Atomic uniqueness chung cho mọi instance trong replay domain.
- Cửa sổ retention và clock skew phù hợp.
- Failover policy, no-loss guarantee theo mức rủi ro.
- Chống cache-key collisions và bộ nhớ bị attacker lấp đầy.
- DPoP cryptographic proof validation đúng RFC 9449.
- Audit/idempotency khi request có side effect.

Một demo Redis set-if-absent không có các yếu tố này **chưa đủ để gọi là replay protection an toàn cho production**.

## 18. Case study: Orders, Payments và token bị dùng lại

### 18.1. Bối cảnh

- AS: `https://auth.example.com` cấp opaque access token và quản lý refresh token.
- Orders API: audience `https://api.example.com/orders`, scope `orders.read`/`orders.write`.
- Payments API: audience `https://api.example.com/payments`, scope `payments.charge`.
- `shop-web`: public client dùng Authorization Code + PKCE cho user-42.
- `warehouse-sync`: confidential service client dùng Client Credentials.
- Đối với Payments rủi ro cao, hệ thống cân nhắc DPoP hoặc mTLS-bound tokens cùng idempotency.

### A. Một access token được dùng cho hai request GET

AS cấp opaque Bearer `T1` cho `shop-web`, `scope=orders.read`, `aud=Orders`, TTL 10 phút.

Client dùng `T1` gọi `GET /orders/123` rồi `GET /orders/124`. RS introspect/cached validation theo chính sách và kiểm tra user-42 có quyền xem từng đơn.

**Kết quả:** hai request đều có thể thành công. **Không tự coi request thứ hai là replay attack.**

### B. Kẻ lấy được Bearer token từ log

Một proxy vô tình ghi `Authorization: Bearer T1` vào access log. Kẻ tấn công lấy token và gửi request đến Orders.

AS introspection thấy `T1` vẫn `active:true`. RS không thể phân biệt mật mã caller chỉ từ token text. Scope/audience/ACL vẫn được áp dụng nhưng attacker có thể khai thác phạm vi token đại diện user-42.

**Xử lý:** sửa rò rỉ log, revoke token hoặc grant thích hợp, giảm TTL/kiểm soát cache, điều tra side effects và đánh giá sender-constrained tokens cho bề mặt rủi ro.

### C. Token Orders bị dùng ở Payments

Attacker gửi `T1` tới Payments. Dù `active:true` ở AS, token có `aud=Orders`, nên Payments **phải từ chối**. Audience giúp giới hạn thiệt hại nhưng không bảo vệ khi `T1` được gửi đến chính Orders.

### D. DPoP-bound token chỉ bị lộ chuỗi

AS cấp token opaque `T2` bound tới public key `K1` của shop-web. Attacker lấy `T2` nhưng không có private key `K1`.

Attacker tự sinh `K2` và tạo proof được ký hợp lệ bởi K2. RS kiểm tra thumbprint `K2` **không khớp binding K1** từ AS, nên từ chối dù token còn active.

### E. Cùng một DPoP proof đến hai pods

Kẻ tấn công phát lại nguyên proof `P1` (`jti=J1`) qua hai connections song song đến RS-A/RS-B. Nếu cache `jti` riêng từng JVM, cả hai có thể nghĩ chưa thấy J1.

**Giải pháp:** replay store chia sẻ với atomic check-and-insert trong đúng replay domain; mọi instance phải thực thi cùng uniqueness policy hoặc tuyến request theo mô hình có bảo đảm tương đương.

### F. Client refresh token cùng lúc trong hai tab

Client giữ refresh token `R1`. Tab A và Tab B đồng thời gọi AS. Tab A thành công, nhận `R2`; Tab B trình `R1` đã consumed.

AS từ chối request thứ hai và áp dụng chính sách reuse/family. Client cần single-flight refresh để giảm false positives, nhưng không được cho phép R1 cũ cấp token mãi.

### G. Tạo đơn bị retry sau timeout

Client dùng DPoP-bound token `T2`, gửi POST tạo đơn với proof P1 và idempotency key K1. API đã ghi đơn 101 nhưng response bị mất.

Client retry với **proof P2 mới** nhưng **giữ K1 và payload cũ**. RS không nhầm P2 là proof replay; idempotency layer trả kết quả đơn 101 theo hợp đồng, không tạo đơn mới.

### H. DPoP replay store ngừng hoạt động

RS nhận proof có chữ ký và token hợp lệ nhưng Redis chống `jti` replay timeout. Với endpoint yêu cầu strict uniqueness, RS **fail closed** (có thể trả 503), không bỏ qua `jti` chỉ để giữ tỷ lệ HTTP 200.

### I. Token bị revoke, RS còn cache dương

AS ghi `T1` bị revoke, nhưng RS vừa cache `active:true`. Cho đến khi TTL hết hoặc invalidation event đến, RS có thể vẫn chấp nhận token theo chính sách thiết kế. Cần đo **revocation propagation SLO** và không mô tả việc revoke là tức thì nếu không có bảo đảm.

## 19. Ma trận kiểm thử bảo vệ token bị dùng lại

| Test | Đầu vào/điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| Reuse access token hợp pháp | Hai GET cùng Bearer token, token còn active | Cả hai được đánh giá độc lập; không tự revoke |
| Bearer token bị đánh cắp | Cùng chuỗi token từ caller khác | Scope/audience/ACL vẫn áp dụng; detection/revocation policy hoạt động |
| Opaque text có prefix hợp lệ | `ot_` giả | Introspection không active, từ chối |
| Introspection `active:false` | HTTP 200 + false | Không tạo Authentication |
| Introspection `active` string | `"active":"true"` | Không ép thành Boolean true |
| Token sai audience | Orders token tại Payments | Từ chối dù còn active |
| Token sai issuer | Token của AS/tenant khác | Từ chối |
| Token thiếu scope write | POST yêu cầu `orders.write` | HTTP 403/insufficient_scope |
| Token đúng scope nhưng sai owner | Sửa đơn của user khác | Từ chối ACL/BOLA |
| Token đã hết hạn | `now >= exp` | Từ chối, không gia hạn cache |
| Token đã revoke | AS introspection mới `active:false` | Từ chối |
| DPoP scheme thiếu proof | Token bound DPoP chỉ có Authorization | Từ chối |
| DPoP header `typ` sai | JWT không phải dpop+jwt | Từ chối proof |
| DPoP chữ ký sai | Proof bị chỉnh payload | Từ chối |
| DPoP alg không cho phép | `alg=none` hoặc alg khác allowlist | Từ chối |
| DPoP proof public key không khớp `cnf.jkt` | Token bound K1, proof K2 | Từ chối |
| DPoP `ath` sai | Proof cho T1 gửi cùng T2 | Từ chối |
| DPoP `htm` sai | Proof GET dùng cho POST | Từ chối |
| DPoP `htu` sai | Proof Orders dùng cho Payments URI | Từ chối |
| DPoP `iat` quá cũ | Ngoài freshness window | Từ chối |
| DPoP `iat` quá xa tương lai | Vượt allowed clock skew | Từ chối |
| DPoP nonce không phù hợp | Thiếu/sai nonce theo challenge | Từ chối/challenge theo RFC |
| Cùng DPoP `jti` dùng hai lần | Proof giống hệt trong window | Lần sau bị từ chối |
| Hai pods nhận cùng `jti` đồng thời | Race test | Atomic replay store chỉ cho một insertion |
| `jti` cache entry bị xóa trước freshness end | Replay proof cũ | Không được chấp nhận lại |
| DPoP retry với proof mới | jti mới, token bound còn hạn | Không bị gắn nhãn proof replay |
| Replay store timeout | Không chắc uniqueness | Fail closed, có thể 503 |
| mTLS-bound token bị dùng với cert khác | Thumbprint `cnf.x5t#S256` không khớp | Từ chối |
| mTLS certificate header bị giả | Client tự gửi `X-Client-Cert` | Không tin header chưa xác thực |
| Refresh token R1 đã consumed | R1 bị trình lại | AS từ chối, xử lý token family theo policy |
| Hai refresh requests đồng thời | Cùng R1 trên hai tabs | Chỉ một state transition hợp lệ |
| Authorization code bị dùng hai lần | Cùng code đổi lần hai | AS từ chối và thực thi policy code reuse |
| PKCE verifier sai | Code bị chặn nhưng thiếu verifier | Không cấp token |
| POST retry cùng idempotency key | Payload/caller không đổi | Không tạo side effect trùng |
| POST cùng key nhưng payload khác | Fingerprint khác | Conflict/từ chối theo hợp đồng |
| Idempotency key của tenant khác | Cùng chuỗi key, caller khác | Không rò dữ liệu/cross-tenant collision |
| AS outage không cache | Introspection timeout | Fail closed |
| Positive cache quá TTL | AS chưa phục hồi | Không cho truy cập |
| Revocation event chậm | RS vẫn cache active | Không vượt revocation SLO đã cam kết |
| Stale response đến sau revoke event | Race | Không ghi lại active cũ vào cache |
| Logging thử nghiệm | Header/proof/token thật | Token và proof không xuất hiện trong logs |
| Gateway gửi token sai audience downstream | Orders → Payments | Payments từ chối |
| In-flight write sau revoke | Đã auth trước revoke | Hành vi theo chính sách revalidation/transaction đã định nghĩa |

**Ưu tiên kiểm thử:** same Bearer token dùng hợp lệ nhiều lần; `jti` race đa instance; proof key binding, `ath`/`htm`/`htu`; rotation reuse; POST idempotency; cache stale và AS/replay-store outage. Những trường hợp này phân biệt một hệ thống “có token” với một hệ thống có bảo vệ replay đúng nghĩa.

## 20. Checklist production: token bị dùng lại

### 20.1. Phân loại và cấp token

1. **Định nghĩa chính xác:** Có phân biệt access-token reuse hợp lệ, Bearer theft, DPoP-proof replay, refresh replay, code replay và duplicate operation?
2. **Bearer semantics:** Không tự vô hiệu một Bearer access token vì lần dùng thứ hai nếu hợp đồng không yêu cầu token một lần?
3. **Client/grant policy:** AS có xác thực grant, client, scope, audience và thời hạn trước khi cấp token?
4. **Least privilege:** Token có audience hẹp, scope tối thiểu và TTL phù hợp mức rủi ro?
5. **Opaque token:** RS chỉ tin metadata từ AS/introspection tin cậy, không suy quyền/expiry/binding từ token text?
6. **Refresh token:** Có rotation hoặc sender-constraining theo yêu cầu, reuse detection và token-family policy?
7. **Authorization code:** Có kiểm soát code một lần, client/redirect URI binding và PKCE đúng luồng?

### 20.2. Bảo vệ sender và proof replay

8. **Threat model:** Có quyết định API nào cần Bearer thông thường, API nào cần DPoP/mTLS sender-constrained access token?
9. **DPoP scheme:** Client và RS có thực thi `Authorization: DPoP` cùng proof theo RFC, không lẫn với Bearer thuần?
10. **Key binding:** RS có xác minh public key của proof khớp binding từ AS/`cnf.jkt` hoặc phương thức đáng tin tương đương?
11. **DPoP checks:** Có kiểm tra signature, `typ`, allowlisted algorithm, `htm`, `htu`, `ath` và freshness `iat`?
12. **Nonce:** Nếu yêu cầu, nonce được server kiểm chứng và client sinh proof mới đúng challenge?
13. **`jti`:** Có replay store atomic check-and-insert; retention đủ bao phủ freshness window?
14. **Shared state:** Mọi RS instance cùng replay domain có cùng uniqueness bảo đảm, không chỉ per-pod local cache?
15. **Replay store outage:** Không bỏ qua kiểm tra uniqueness khi Redis/DB unavailable?
16. **mTLS-bound:** RS có kiểm tra certificate-bound token bằng chứng chỉ đã xác thực, không tin header do client giả?
17. **Gateway/offload:** Có xác thực gateway identity, chống header spoofing và bảo toàn binding qua các hop?

### 20.3. HTTP, nghiệp vụ và vận hành

18. **Bearer transport:** API có dùng `Authorization` qua HTTPS, không chuyển token vào URL/log/redirect không tin cậy?
19. **RS authorization:** Có xác minh `active`, issuer, audience, scope, exp và quyền bản ghi trên mọi protected endpoint?
20. **Idempotency:** POST/PATCH rủi ro có bảo vệ duplicate side effect bằng key, transaction/uniqueness và caller binding?
21. **Retries:** DPoP retry tạo proof/`jti` mới; retry nghiệp vụ vẫn giữ idempotency key theo hợp đồng?
22. **Concurrency:** Refresh rotation, jti replay store và idempotency layer có atomic operations trước race đa node?
23. **Introspection cache:** Positive cache có hard TTL, không vượt `exp`, đúng issuer/audience/RS context?
24. **Revocation:** Có endpoint/cơ chế revoke và đo propagation delay tới từng gateway/RS/cache?
25. **Fail closed:** AS/replay store/certificate binding không khả dụng thì không tạo Authentication thành công?
26. **HTTP errors:** Có phân biệt 401 invalid_token, 403 insufficient_scope, DPoP nonce/proof error và 503 lỗi hạ tầng?
27. **Observability:** Có rate/metrics cho proof replay, refresh reuse, cache stale và revocation nhưng không log token/proof/private key?
28. **Clock:** Có đồng bộ UTC, kiểm tra `iat`/`exp` đúng đơn vị và margin được quản lý?
29. **Security tests:** Có thử token theft, wrong audience, `jti` replay đồng thời, refresh race, idempotent retry, network partition?
30. **Incident plan:** Khi token hoặc private key bị lộ, có runbook thu hồi token/grant/family, rotate key, xóa nguồn rò và kiểm tra side effects?

## 21. Tóm tắt theo từng loại reuse

| Khi nhìn thấy “token bị dùng lại” | Cần hỏi trước tiên | Cách xử lý đúng hướng |
| --- | --- | --- |
| **Bearer access token** xuất hiện lần hai | Đây có phải request hợp lệ tiếp theo của client? | Cho phép reuse trong thời hạn; xác minh scope/audience/ACL và giảm rủi ro theft |
| **Bearer token** xuất hiện trên client khác | Có bằng chứng bị lộ hay chỉ là mạng/proxy thay đổi? | Điều tra, risk signals, revoke khi có căn cứ; ưu tiên sender-constraining khi cần |
| **DPoP proof** có `jti` trùng | Proof đã được chấp nhận trong freshness window chưa? | Atomic replay check, từ chối proof lặp, buộc proof mới cho request mới |
| **Refresh token** đã rotated được gửi lại | Race hợp lệ hay token family compromise? | Từ chối token cũ; áp dụng reuse/family policy và sửa client refresh concurrency |
| **Authorization code** được đổi lần hai | Code đã consumed chưa? | Từ chối lần đổi lặp, áp dụng bảo vệ code reuse theo RFC |
| **HTTP POST** được gửi lại | Side effect lần đầu đã commit chưa? | Idempotency/transaction/unique constraints; không nhầm với token authentication |

**Kết luận:** Opaque access token giúp Resource Server xác minh hiệu lực qua **introspection**, nhưng **không tự ngăn kẻ lấy được Bearer token trình lại credential**. Một Bearer access token được dùng nhiều lần là hành vi bình thường; cần tránh thiết kế “chỉ chấp nhận lần đầu” gây phá vỡ OAuth client. Khi yêu cầu chống replay thực chất, hãy ràng buộc sender bằng **DPoP hoặc mTLS**, kiểm tra **proof `jti`/freshness/nonce** theo RFC, dùng **refresh-token rotation/reuse detection** ở Authorization Server và **idempotency** cho thao tác ghi. Tất cả vẫn phải kết hợp scope, audience, expiration, revocation, cache TTL, quyền nghiệp vụ và **fail closed** khi không thể xác minh.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh token, authorization code, grant, client binding và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): tính chất Bearer, cách trình token, HTTP errors và nguy cơ token theft.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`/metadata, xác thực RS caller và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token và trạng thái liên quan.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): chống đánh cắp authorization code trong luồng PKCE.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): access token ràng buộc chứng chỉ, `cnf.x5t#S256` và mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof, `jti`/`htu`/`htm`/`ath`, key binding và nonce.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh-token rotation, replay detection, sender-constrained tokens và bảo vệ OAuth hiện đại.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource binding, giảm dùng token sai RS.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): đổi/delegation token cho downstream RS đúng audience.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): các claim JWT và cơ chế JWT được dùng làm proof.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): xử lý opaque Bearer access token bằng introspection và authorities.
