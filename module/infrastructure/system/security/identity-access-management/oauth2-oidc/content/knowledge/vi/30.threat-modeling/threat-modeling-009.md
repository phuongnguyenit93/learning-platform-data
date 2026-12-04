# Replay token và client assertion

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Mô hình đe dọa**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Replay attack xảy ra khi kẻ tấn công lấy được một thông điệp hoặc bằng chứng xác thực hợp lệ rồi gửi lại để tái sử dụng quyền đã được cấp. Trong OAuth/OIDC, replay có thể nhắm vào bearer access token, JWT client assertion, DPoP proof, authorization response hoặc một request nghiệp vụ có tác động như thanh toán và tạo đơn hàng.

Không phải mọi lần sử dụng lại một access token đều là replay attack. Bearer token vốn được thiết kế để client gửi trong nhiều request đến resource server trong thời gian hiệu lực. Vấn đề xuất hiện khi một bên không được phép lấy cắp và sử dụng token, proof hoặc assertion; hoặc khi một thao tác có tác động bị thực hiện lặp lại ngoài ý muốn.

Sau bài học, người học có thể:

- Phân biệt replay bearer token, replay HTTP operation và replay JWT client assertion.
- Xác định tài sản, trust boundary, attacker capability và tác động của từng kiểu replay.
- Giải thích giới hạn của access token dạng bearer và cách giảm thời gian khai thác.
- Mô tả sender-constrained token bằng DPoP hoặc mTLS.
- Xác minh JWT client assertion và chống sử dụng lại bằng `jti`, `exp`, `aud` cùng replay cache.
- Thiết kế chống xử lý lặp cho thao tác nghiệp vụ bằng idempotency key và transaction deduplication.
- Xây dựng kiểm thử và quy trình ứng phó khi phát hiện replay.

## Replay attack là gì?

Một thông điệp hợp lệ có thể bị phát lại nếu hệ thống không ràng buộc nó với một lần sử dụng, một client, một thiết bị/khóa, một thời điểm hoặc một transaction cụ thể. Attacker không nhất thiết phải giải mã hay sửa nội dung; chỉ cần sao chép và gửi lại thông điệp còn được chấp nhận.

Ví dụ khái quát:

```mermaid
sequenceDiagram
    participant C as Client hợp lệ
    participant S as Server
    participant A as Attacker
    C->>S: Gửi credential/token hợp lệ
    S-->>C: Chấp nhận request
    Note over A,C: Attacker lấy được bản sao token/proof/request
    A->>S: Phát lại thông điệp đã sao chép
    S-->>A: Có thể chấp nhận nếu không có ràng buộc chống replay
```

Replay khác với sửa token. Attacker có thể phát lại nguyên văn một JWT đã ký hợp lệ, một assertion chưa hết hạn hoặc một request đã được gửi trước đó. Chữ ký vẫn hợp lệ vì nội dung không thay đổi; hệ thống cần kiểm tra thêm tính mới, trạng thái sử dụng, sender binding hoặc tính idempotent của thao tác.

## Phân biệt ba loại replay thường gặp

| Loại | Đối tượng bị phát lại | Tác động chính | Kiểm soát trọng tâm |
|---|---|---|---|
| Bearer access-token replay | Access token bị đánh cắp | Attacker dùng quyền của token gọi API cho đến khi token hết hạn/bị chặn | TLS, bảo vệ token, lifetime ngắn, revocation, DPoP hoặc mTLS sender constraint |
| JWT client assertion replay | Assertion JWT dùng để xác thực client tại Token Endpoint | Attacker gửi lại assertion đã bị lộ để giả mạo client hoặc xin token | `jti` duy nhất, `exp` ngắn, `aud` đúng, replay cache và xác minh chữ ký |
| API operation/request replay | Request nghiệp vụ đã gửi trước đó | Thực hiện lặp thanh toán, tạo đơn, chuyển trạng thái hoặc thao tác không idempotent | Idempotency key, transaction ID, nonce, deduplication và kiểm soát trạng thái |

Các biện pháp không thay thế nhau. PKCE bảo vệ authorization code; nó không tự ngăn bearer access token bị phát lại sau khi cấp. Idempotency key ngăn thao tác lặp; nó không chứng minh caller có quyền. `jti` trong client assertion không tự ngăn API request lặp.

## Threat model: tài sản, actor và trust boundary

### Tài sản cần bảo vệ

- Access token, refresh token và quyền truy cập API.
- Client assertion và private key/secret dùng để xác thực client.
- DPoP private key hoặc chứng thư mTLS gắn với sender-constrained token.
- Authorization grant, session, consent và danh tính subject/actor.
- Giao dịch nghiệp vụ: thanh toán, đặt hàng, phê duyệt, thay đổi thông tin tài khoản.
- Audit log và replay cache dùng để phát hiện/loại bỏ thông điệp trùng.

### Actor và năng lực attacker

| Actor | Năng lực có thể có | Mục tiêu |
|---|---|---|
| Kẻ đánh cắp token | Lấy bearer token từ log, browser storage, memory, proxy hoặc thiết bị | Dùng token trước khi hết hạn/thu hồi. |
| Kẻ nghe lén hoặc chiếm kênh | Thu thập thông điệp khi TLS bị cấu hình sai hoặc endpoint bị xâm nhập | Phát lại token/assertion/request. |
| Malware trên thiết bị | Đọc token hoặc thao tác với ứng dụng/khóa theo quyền đã chiếm | Giả mạo client hợp lệ hoặc tạo request mới. |
| Insider hoặc service bị xâm nhập | Đọc log/secret hoặc gọi API từ một trust boundary được cấp quyền | Lạm dụng quyền và che giấu nguồn request. |
| Attacker chiếm client credential | Dùng private key/secret hoặc assertion đã lộ | Xác thực client và xin token mới. |

Threat model phải ghi rõ attacker đã lấy được gì. Nếu attacker chỉ có bearer token, sender constraint có thể chặn token bị dùng từ thiết bị khác. Nếu attacker kiểm soát cả thiết bị và private key tương ứng, DPoP/mTLS không còn bảo đảm như khi khóa vẫn an toàn.

### Trust boundary

```mermaid
flowchart LR
    subgraph Device[Thiết bị / Browser / Workload]
      C[OAuth Client]
      K[Token và private key]
    end
    subgraph ASZone[Authorization Server]
      T[Token Endpoint]
      R[Replay cache / Grant state]
    end
    subgraph APIZone[Resource Server]
      V[Token + sender proof validation]
      I[Idempotency store]
      B[Business operation]
    end
    C -->|TLS: assertion hoặc token request| T
    T <--> R
    T -->|Access token| C
    C -->|HTTPS: access token + proof nếu có| V
    V <--> R
    V --> I
    I --> B
```

Các boundary quan trọng gồm thiết bị/client với Authorization Server, client với resource server, TLS termination proxy với backend, và service với hệ thống log/cache. Token có thể bị lộ tại bất kỳ điểm nào trong chuỗi; mã hóa đường truyền không bảo vệ token sau khi endpoint đã nhận nó.

## Bearer access token và nguy cơ bị phát lại

Với bearer token, bên nắm token có thể sử dụng token mà không cần chứng minh đang giữ một khóa riêng tương ứng. Đây là đặc tính tiện lợi của bearer credential nhưng cũng khiến việc đánh cắp token trở nên nguy hiểm.

Ví dụ request:

```http
GET /api/invoices/INV-2048 HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
```

Nếu attacker lấy được giá trị token, họ có thể gửi một request tương tự từ một máy khác. Resource server có thể chấp nhận nếu token còn hiệu lực, đúng issuer/audience, có scope và chưa bị thu hồi.

### Giảm nguy cơ bearer-token replay

- Bắt buộc TLS trên toàn bộ đường truyền; không cho phép token đi qua HTTP không mã hóa.
- Không đặt access token trong URL/query string vì URL thường xuất hiện trong history, proxy log và `Referer`.
- Redact `Authorization` header trong application log, tracing, APM và error report.
- Lưu token trong vùng bảo vệ phù hợp; tránh lưu credential dài hạn ở nơi JavaScript không đáng tin cậy có thể đọc.
- Dùng access token lifetime ngắn theo mức rủi ro và quyền được cấp.
- Thu hồi grant/token khi phát hiện lộ lọt; resource server cần introspection, denylist hoặc cơ chế trạng thái nếu phải chặn trước `exp`.
- Giới hạn audience, scope và quyền theo resource; token bị lộ không nên có quyền toàn hệ thống.
- Cân nhắc DPoP hoặc mTLS sender-constrained access token cho môi trường có yêu cầu bảo vệ cao.

Không nên coi việc phát hiện cùng một bearer token xuất hiện nhiều lần là bằng chứng chắc chắn của replay: client hợp lệ có thể dùng cùng access token cho nhiều request bình thường. Cần thêm ngữ cảnh như sender binding, bất thường địa lý/thiết bị, tốc độ, resource và dấu hiệu credential bị lộ.

## Sender-constrained access token

Sender-constrained token ràng buộc quyền sử dụng token với một bằng chứng mà client phải sở hữu, thường là khóa riêng hoặc chứng thư. Kẻ đánh cắp riêng token sẽ khó sử dụng nó từ một client khác nếu không có khóa/chứng thư tương ứng.

Hai cơ chế OAuth phổ biến là:

| Cơ chế | Ràng buộc token với | Bằng chứng ở request |
|---|---|---|
| DPoP (RFC 9449) | Khóa công khai được đại diện bởi thumbprint trong token | DPoP proof JWT riêng cho HTTP request, ký bằng private key tương ứng |
| mTLS certificate-bound access token (RFC 8705) | Chứng thư client dùng trong TLS | Client chứng minh sở hữu private key của chứng thư trong TLS handshake |

Sender constraint không làm token vô hại nếu attacker chiếm cả token và khóa/chứng thư. Nó giảm khả năng phát lại token bị sao chép đơn lẻ, đồng thời cần bảo vệ khóa và kiểm tra binding tại resource server.

## DPoP: proof gắn với từng HTTP request

Demonstrating Proof of Possession (DPoP) bổ sung một JWT proof cho request OAuth. Client tạo proof bằng private key; proof mô tả HTTP method, URI đích và thời điểm tạo. Khi gọi resource server, client gửi cả access token và DPoP proof.

DPoP proof JWT thường có:

- Header `typ: dpop+jwt`.
- Header `alg` là thuật toán chữ ký bất đối xứng được cho phép; không dùng `none`.
- Header `jwk` chứa public key tương ứng, không chứa private key.
- Claim `jti`: định danh duy nhất cho proof.
- Claim `htm`: HTTP method.
- Claim `htu`: HTTP target URI theo quy tắc DPoP.
- Claim `iat`: thời điểm tạo proof.
- Claim `ath`: hash của access token khi proof được gửi cùng access token đến resource server.
- Claim `nonce`: khi server yêu cầu nonce để ràng buộc proof với challenge gần đây.

Ví dụ khái niệm header/payload:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "...",
    "y": "..."
  }
}
```

```json
{
  "jti": "proof-91b7",
  "htm": "GET",
  "htu": "https://api.example/api/invoices/INV-2048",
  "iat": 1893452700,
  "ath": "base64url-sha256-of-access-token"
}
```

Ví dụ chỉ minh họa các trường; token thực tế phải tuân thủ cấu trúc, thuật toán và quy tắc canonicalization URI trong RFC 9449.

### DPoP request đến resource server

```http
GET /api/invoices/INV-2048 HTTP/1.1
Host: api.example
Authorization: DPoP <access-token>
DPoP: <signed-dpop-proof-jwt>
```

Khi cấp DPoP-bound access token, Authorization Server gắn token với public key, thường thông qua claim `cnf.jkt`. Resource server kiểm tra thumbprint của khóa trong proof có khớp với binding của token hay không.

### Resource server kiểm tra DPoP proof

1. Xác minh access token theo profile: chữ ký/introspection, issuer, audience, thời hạn và trạng thái.
2. Xác minh DPoP proof là JWT có chữ ký hợp lệ; thuật toán nằm trong allowlist.
3. Kiểm tra `typ`, public JWK và thumbprint khớp `cnf.jkt` trong access token.
4. So sánh `htm` với HTTP method thực tế.
5. So sánh `htu` với URI đích theo quy tắc RFC 9449; xử lý proxy/reverse proxy nhất quán để tránh so sánh sai URI.
6. Kiểm tra `iat` nằm trong cửa sổ thời gian chấp nhận được.
7. Kiểm tra `jti` chưa từng được chấp nhận trong cửa sổ replay detection.
8. Kiểm tra `ath` gắn proof với access token đang được gửi.
9. Nếu server yêu cầu nonce, kiểm tra nonce hợp lệ và chưa bị dùng sai ngữ cảnh.
10. Chỉ sau khi các kiểm tra đạt mới tiếp tục authorization policy của API.

### Chống replay DPoP proof

`jti` giúp nhận diện proof. Resource server có thể lưu cặp khóa gồm thumbprint và `jti` trong replay cache trong khoảng thời gian proof còn có thể được chấp nhận. Nếu cùng proof được gửi lại, server từ chối.

Nonce do server cấp có thể buộc client tạo proof mới gắn với challenge gần đây. Nonce không thay thế kiểm tra chữ ký, `htm`, `htu`, `iat`, `jti` hoặc `ath`.

DPoP proof được thiết kế cho từng request. Client không nên tạo một proof rồi tái sử dụng cho nhiều request hoặc nhiều method. Nếu proxy thay đổi URI/method trước khi đến RS, các thành phần cần thống nhất cách xác định external URI; không tắt kiểm tra `htu` chỉ để xử lý lỗi proxy.

### Giới hạn của DPoP

- Nếu attacker lấy được cả access token và private key, họ có thể tạo proof mới.
- Nếu private key được lưu trong vùng có thể bị malware sử dụng, sender constraint có thể không ngăn attacker thao tác trên thiết bị bị chiếm.
- Replay cache phải chia sẻ/đồng bộ đủ tốt giữa các replica; nếu mỗi node có cache riêng không đồng bộ, cùng proof có thể được chấp nhận ở node khác.
- DPoP không tự chống request nghiệp vụ lặp nếu client tạo hai proof hợp lệ cho cùng thao tác. Cần idempotency/transaction control ở tầng API.

## mTLS và certificate-bound access token

Mutual TLS (mTLS) xác thực cả server lẫn client trong TLS handshake. OAuth mTLS theo RFC 8705 có thể ràng buộc access token với chứng thư client. Authorization Server phát hành token có confirmation claim, thường là `cnf` chứa thumbprint chứng thư, ví dụ `x5t#S256`.

Resource server kiểm tra:

1. TLS client certificate được xác minh theo trust store/policy.
2. Chứng thư trong kết nối khớp thumbprint được ràng buộc trong access token.
3. Token hợp lệ về issuer, audience, thời hạn và trạng thái.
4. Scope/permission cho phép hành động trên resource.

Nếu attacker chỉ sao chép access token mà không có private key của chứng thư, họ không thể hoàn tất kết nối mTLS hợp lệ. Tuy nhiên, nếu private key bị lộ hoặc TLS termination proxy không chuyển tiếp danh tính chứng thư một cách an toàn, binding có thể bị phá vỡ.

### TLS termination và proxy

Trong kiến trúc có load balancer/API gateway kết thúc TLS, RS phía sau không trực tiếp thấy client certificate ban đầu. Cần một cơ chế tin cậy để chuyển certificate identity từ proxy đến backend:

- Chỉ tin header nội bộ do proxy đã xác thực ghi đè; xóa header cùng tên do client gửi.
- Bảo vệ kết nối proxy-backend bằng mTLS hoặc mạng nội bộ có kiểm soát.
- Không cho caller truy cập trực tiếp backend để giả mạo certificate header.
- Kiểm tra thumbprint theo token binding, không chỉ kiểm tra có header chứng thư.

Nếu không bảo đảm được chuỗi TLS termination, không nên tuyên bố token đã được sender-constrain bằng mTLS ở tầng backend.

## Replay JWT client assertion

Client assertion là JWT mà confidential client dùng để xác thực với Authorization Server, ví dụ `private_key_jwt` tại Token Endpoint. Assertion không phải access token hoặc ID Token. Nó là bằng chứng client tạo ra một request xác thực trong một khoảng thời gian ngắn.

Một JWT client assertion thường có các claim:

| Claim | Ý nghĩa | Kiểm tra tại Authorization Server |
|---|---|---|
| `iss` | Issuer của assertion; trong client authentication thường là `client_id` | Phải xác định đúng client đã đăng ký. |
| `sub` | Subject của assertion; trong client authentication thường là `client_id` | Phải khớp client đang xác thực theo profile. |
| `aud` | Authorization Server/issuer đích nhận assertion | Phải khớp audience được server công bố/cấu hình theo profile; không chấp nhận audience tùy tiện. |
| `exp` | Thời điểm assertion hết hạn | Phải còn hiệu lực và thời hạn không vượt policy. |
| `iat` | Thời điểm tạo assertion | Dùng để giới hạn tuổi assertion và kiểm tra clock skew. |
| `jti` | ID duy nhất của assertion | Dùng để phát hiện assertion đã được sử dụng. |

Ví dụ payload minh họa:

```json
{
  "iss": "orders-service-client",
  "sub": "orders-service-client",
  "aud": "https://identity.example",
  "iat": 1893452700,
  "exp": 1893452760,
  "jti": "assertion-3f9d8c"
}
```

Client ký assertion bằng private key tương ứng với public key đã đăng ký. Authorization Server xác minh chữ ký bằng khóa tin cậy, kiểm tra client, audience, thời hạn và trạng thái replay. `aud` phải theo đúng profile và metadata của Authorization Server; không dùng một audience rộng hoặc một endpoint khác chỉ vì cùng domain.

### Vì sao chữ ký assertion không chống replay?

Chữ ký chứng minh assertion được ký bởi khóa tương ứng và nội dung không bị sửa. Nó không chứng minh assertion chưa từng được sử dụng. Nếu attacker lấy được một assertion đã ký nhưng còn hạn, họ có thể gửi lại assertion đó.

Do đó, Authorization Server cần:

- Giới hạn `exp` ngắn, chỉ đủ cho một lần xác thực client.
- Kiểm tra `iat` và giới hạn clock skew.
- Yêu cầu `jti` duy nhất theo client/issuer trong cửa sổ hiệu lực.
- Lưu `jti` đã chấp nhận vào replay cache một cách atomic.
- Từ chối assertion có `jti` đã được sử dụng.
- Ràng buộc assertion với đúng client, audience và endpoint.
- Bảo vệ private key và quy trình rotation/revocation.

### Replay cache cho client assertion

Một khóa cache có thể được hình thành từ client ID và `jti`:

```text
replay_key = issuer_or_client_id + ":" + jti
```

Khi nhận assertion:

1. Xác minh chữ ký và các claim cơ bản.
2. Kiểm tra client/issuer/audience/`exp`/`iat`.
3. Thực hiện thao tác insert-if-absent cho replay key với TTL đến sau `exp` cộng clock skew được chấp nhận.
4. Nếu key đã tồn tại, từ chối assertion vì replay.
5. Nếu insert thành công, tiếp tục xử lý xác thực client.

Việc ghi cache phải atomic. Nếu hai request đến đồng thời và cả hai đều kiểm tra “chưa tồn tại” trước khi ghi, cả hai có thể được chấp nhận. Cần primitive insert-if-absent/unique constraint hoặc cơ chế tương đương.

Replay cache phân tán phải được chia sẻ giữa các instance xử lý Token Endpoint. Nếu mỗi instance có cache riêng, attacker có thể phát lại cùng assertion sang instance khác. Khi cache/backend lỗi, Authorization Server phải áp dụng fail-closed cho xác thực assertion nếu không thể đảm bảo chống replay.

## Replay HTTP request và giao dịch nghiệp vụ

Ngay cả khi token và assertion đều chống replay tốt, API vẫn có thể nhận hai request hợp lệ cho cùng một thao tác. Ví dụ client gửi lệnh tạo thanh toán, timeout trước khi nhận response rồi gửi lại.

Đây không nhất thiết là tấn công: có thể là retry hợp lệ do mất response. Tuy nhiên, nếu API thực hiện lại thao tác, người dùng có thể bị tính tiền hai lần hoặc tạo hai giao dịch.

### Idempotency key

Client tạo một idempotency key duy nhất cho một thao tác logic và gửi lại cùng key khi retry. Server lưu key cùng principal, endpoint/operation, hash payload và kết quả. Request lặp cùng key và cùng nội dung trả lại kết quả đã lưu thay vì thực thi lần nữa.

Ví dụ:

```http
POST /payments HTTP/1.1
Host: api.example
Authorization: Bearer <access-token>
Idempotency-Key: pay-2026-000184
Content-Type: application/json

{
  "account": "acct-72",
  "amount": 125000,
  "currency": "VND"
}
```

Server nên ràng buộc idempotency key với principal/client, operation và payload hash. Nếu cùng key được dùng với payload khác, trả lỗi thay vì coi đó là cùng giao dịch. Ghi key và thực hiện nghiệp vụ cần có transaction/locking phù hợp để hai request đồng thời không cùng tạo side effect.

Idempotency key không phải credential và không thay thế access token. Attacker có token hợp lệ vẫn có thể tạo key mới để thực hiện một giao dịch khác nếu authorization policy cho phép. API vẫn cần xác thực, phân quyền, giới hạn tốc độ và kiểm tra trạng thái nghiệp vụ.

### Nonce, timestamp và sequence number

Tùy giao thức nghiệp vụ, có thể dùng:

- Nonce do server cấp và chỉ chấp nhận một lần.
- Timestamp có cửa sổ thời gian hẹp để loại request quá cũ.
- Sequence number tăng đơn điệu theo thiết bị/session.
- Transaction ID duy nhất và trạng thái chuyển tiếp hợp lệ.

Timestamp đơn lẻ không chống replay trong cửa sổ cho phép; attacker có thể gửi lại request trong khoảng đó. Nonce/sequence cần lưu trạng thái đã sử dụng và cập nhật atomic. Clock skew, retry và nhiều node phải được tính đến.

## Kết hợp kiểm soát theo từng loại thông điệp

| Thành phần | Biện pháp | Điều cần xác minh |
|---|---|---|
| Authorization code | Thời hạn ngắn, dùng một lần, PKCE, redirect URI binding | Code chưa đổi, client/redirect/verifier khớp transaction. |
| Access token bearer | TLS, storage protection, short lifetime, revocation | Token hợp lệ, audience/scope đúng; token không bị thu hồi. |
| DPoP proof | Chữ ký, `htm`, `htu`, `iat`, `jti`, `ath`, nonce | Proof gắn đúng request/token/khóa và chưa bị replay. |
| mTLS-bound token | TLS client certificate và `cnf` binding | Chứng thư hiện tại khớp thumbprint trong token. |
| JWT client assertion | `iss`, `sub`, `aud`, `exp`, `iat`, `jti`, replay cache | Assertion đúng client/AS, còn hạn và chưa từng được dùng. |
| API operation | Idempotency key, transaction ID, nonce, state machine | Thao tác logic chưa hoàn tất trước đó hoặc trả lại kết quả đã lưu. |

Không dùng một `jti` duy nhất cho mọi loại đối tượng mà không namespace theo issuer, client, key hoặc proof type. Replay store cần phân biệt token, assertion và proof để tránh va chạm và tránh giữ dữ liệu quá lâu.

## Quy trình xác minh request tại Resource Server

Với bearer token:

1. Lấy access token từ `Authorization` header qua TLS.
2. Xác minh token theo profile: chữ ký/introspection, issuer, audience, thời hạn và loại token.
3. Kiểm tra trạng thái thu hồi nếu kiến trúc yêu cầu chặn trước `exp`.
4. Đánh giá scope/role và quyền trên resource cụ thể.
5. Thực thi operation; với thao tác có side effect, áp dụng idempotency/deduplication.
6. Audit principal, action, resource và decision; không ghi raw token.

Với DPoP-bound token, thêm kiểm tra proof và token binding trước authorization. Với mTLS-bound token, xác minh chứng thư ở TLS boundary và binding trong token. Không chấp nhận header DPoP hoặc certificate identity do caller tự khai mà chưa xác minh mật mã.

## Ứng phó khi phát hiện replay

Khi có bằng chứng token/assertion/proof bị phát lại:

1. Xác định loại credential bị ảnh hưởng, issuer, client, subject/actor và resource server liên quan.
2. Thu hồi token/grant hoặc vô hiệu hóa client credential/private key/chứng thư theo phạm vi ảnh hưởng.
3. Nếu private key bị lộ, rotate/revoke key tại Authorization Server và cập nhật JWKS/trust store; không chỉ xóa một access token.
4. Chặn `jti`/fingerprint hoặc grant bị ảnh hưởng trong replay/revocation store.
5. Kiểm tra audit, token issuance, introspection, DPoP proof, mTLS certificate và request trace để xác định thời điểm/đích sử dụng.
6. Kiểm tra side effect nghiệp vụ: thanh toán, thay đổi dữ liệu, tạo đơn hoặc cấp quyền trùng.
7. Hoàn tác hoặc xử lý giao dịch trùng theo quy trình nghiệp vụ; không tự xóa log bằng chứng.
8. Xác định nguồn rò rỉ: browser storage, log, proxy, device, secret manager, CI/CD hoặc nhân sự vận hành.
9. Khôi phục theo credential mới, kiểm thử replay và theo dõi sau sự cố.

Không chỉ dựa vào số lần token xuất hiện để kết luận. Cần đối chiếu sender proof, IP/device signal, request fingerprint, thời gian, resource và kết quả nghiệp vụ.

## Ví dụ tổng hợp

Một service thanh toán dùng `private_key_jwt` để xác thực với Authorization Server và nhận DPoP-bound access token. Service gửi lệnh tạo payment đến Payment API.

1. Client tạo JWT assertion với `iss`/`sub` là client ID, `aud` đúng Authorization Server, `exp` ngắn và `jti` duy nhất.
2. Authorization Server xác minh chữ ký, client, audience, thời hạn và dùng replay cache atomic để từ chối assertion đã dùng.
3. Client nhận DPoP-bound access token. Token được ràng buộc với public-key thumbprint của client.
4. Khi gọi Payment API, client tạo DPoP proof mới cho method/URI hiện tại, có `jti`, `iat` và `ath`, rồi gửi token cùng proof.
5. Payment API xác minh token, `cnf.jkt`, chữ ký proof, `htm`, `htu`, `iat`, `jti`, `ath` và nonce nếu có.
6. API kiểm tra quyền thanh toán, tài khoản và hạn mức. Request mang idempotency key để retry do timeout không tạo payment thứ hai.
7. Nếu attacker chỉ sao chép access token nhưng không có private key, DPoP validation từ chối request. Nếu attacker sao chép assertion đã dùng, replay cache từ chối `jti` trùng.
8. Nếu attacker kiểm soát cả workload và private key, hệ thống phải coi khóa bị xâm phạm, revoke/rotate key, thu hồi grant và điều tra giao dịch.

Ví dụ cho thấy mỗi lớp xử lý một loại replay khác nhau: assertion replay tại Token Endpoint, token/proof replay tại Resource Server và operation replay tại tầng nghiệp vụ.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Nghĩ chữ ký JWT hợp lệ đồng nghĩa không thể replay | Assertion/token đã ký vẫn có thể bị gửi lại khi còn hạn | Dùng `jti`, thời hạn ngắn, sender constraint và trạng thái đã sử dụng. |
| Dùng bearer token ở nhiều API mà không kiểm tra audience | Token bị lấy cắp có thể dùng tại nhiều resource server | Audience/resource riêng, scope tối thiểu và exchange khi cần. |
| Chỉ kiểm tra `exp` của client assertion | Assertion còn hạn có thể bị phát lại nhiều lần | Replay cache atomic theo client và `jti`; giới hạn tuổi assertion. |
| Replay cache chỉ nằm trong memory của một node | Attacker gửi lại sang node khác | Dùng store chia sẻ/consistent hoặc định tuyến có bảo đảm; kiểm thử multi-instance. |
| Dùng `jti` nhưng không lưu trạng thái | Không phát hiện được assertion/proof đã dùng | Insert-if-absent atomic và TTL phù hợp. |
| Tái sử dụng DPoP proof cho nhiều request | Proof có thể bị replay hoặc sai method/URI | Tạo proof riêng từng request; kiểm tra `htm`, `htu`, `iat`, `jti`, `ath`. |
| Nghĩ DPoP bảo vệ khi private key bị chiếm | Attacker có thể tạo proof mới | Bảo vệ khóa, hardware-backed storage khi phù hợp, phát hiện thiết bị bị chiếm và revoke binding. |
| Tin certificate header từ client qua proxy | Attacker có thể giả mạo identity nếu backend truy cập trực tiếp | Proxy ghi đè header, bảo vệ proxy-backend và xác minh thumbprint. |
| Dùng nonce/timestamp mà không lưu trạng thái | Request vẫn có thể bị gửi lại trong cửa sổ chấp nhận | Replay cache/sequence và kiểm tra atomic. |
| Dựa vào idempotency key như cơ chế xác thực | Caller không có quyền vẫn có thể gửi request mới | Xác thực và authorization độc lập; key chỉ chống side effect lặp. |
| Chặn mọi request có token lặp lại | Client hợp lệ bị lỗi vì token được dùng cho nhiều API request | Phân biệt token reuse hợp lệ với proof/assertion/request replay; dùng tín hiệu bổ sung. |

## Kiểm thử chống replay

Một kế hoạch kiểm thử nên bao gồm:

- Gửi lại cùng JWT client assertion với cùng `jti`; request thứ hai phải bị từ chối.
- Gửi hai assertion cùng lúc đến hai instance Token Endpoint; chỉ một request được chấp nhận.
- Gửi assertion hết hạn, `iat` quá cũ hoặc `aud` sai; server từ chối.
- Gửi cùng DPoP proof hai lần đến cùng RS và hai replica khác nhau; lần replay bị từ chối.
- Thay đổi HTTP method hoặc URI nhưng giữ nguyên DPoP proof; RS từ chối do `htm`/`htu` mismatch.
- Thay access token nhưng giữ proof cũ; RS từ chối do `ath` mismatch.
- Gửi bearer token bị đánh cắp không có DPoP key hoặc mTLS certificate tương ứng; RS từ chối nếu token sender-constrained.
- Gửi lại payment request cùng idempotency key; server chỉ tạo một giao dịch và trả kết quả nhất quán.
- Gửi cùng idempotency key với payload khác; server từ chối xung đột.
- Mô phỏng replay store unavailable; hệ thống áp dụng fail-closed theo policy.
- Kiểm tra log/trace không chứa raw token, assertion, proof hoặc private credential.

Đo false positive và false negative. Replay cache TTL quá ngắn có thể cho phép phát lại sau khi mục cache hết hạn; TTL quá dài tăng bộ nhớ và nguy cơ chặn nhầm khi ID bị tái sử dụng. Chọn TTL theo thời hạn thông điệp, clock skew và yêu cầu vận hành.

## Nguyên tắc ghi nhớ

- Replay là sử dụng lại một thông điệp hợp lệ ngoài ngữ cảnh/lần sử dụng dự kiến; chữ ký hợp lệ không tự chống replay.
- Bearer access token có thể được dùng nhiều lần hợp lệ; chỉ riêng việc token xuất hiện lặp không chứng minh có tấn công.
- DPoP ràng buộc token với khóa và proof theo từng request; kiểm tra `cnf.jkt`, `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi được yêu cầu.
- mTLS-bound token ràng buộc với chứng thư client; phải giữ binding xuyên TLS termination/proxy.
- JWT client assertion cần `iss`, `sub`, `aud`, `exp`, `iat` và `jti` đúng profile; Authorization Server dùng replay cache atomic để phát hiện `jti` đã dùng.
- Replay cache phải chia sẻ hoặc nhất quán giữa các instance xử lý cùng loại thông điệp; khi không xác định được trạng thái, áp dụng fail-closed theo policy.
- Idempotency key và transaction deduplication ngăn side effect lặp; chúng không thay thế authentication/authorization.
- Chống replay cần bảo vệ token, khóa, kênh truyền, trạng thái đã sử dụng và tầng nghiệp vụ; ứng phó phải bao gồm revoke/rotate và điều tra side effect.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523.html)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
