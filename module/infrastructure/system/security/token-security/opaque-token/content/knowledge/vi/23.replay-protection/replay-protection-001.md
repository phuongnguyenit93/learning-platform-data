# Replay attack với opaque access token trong OAuth 2.0

**Chương:** Replay protection  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

**Replay attack (tấn công phát lại)** xảy ra khi một bên lấy được thông điệp hoặc bằng chứng xác thực **đã được sử dụng hợp lệ**, rồi gửi lại để được hệ thống chấp nhận như một giao dịch mới. Trong OAuth 2.0, trường hợp đặc biệt nguy hiểm là kẻ tấn công lấy được **bearer access token đang còn hiệu lực**, sau đó gửi lại token để truy cập API. Nếu **Resource Server (RS)** chỉ yêu cầu một bearer token hợp lệ, việc kẻ tấn công sao chép token có thể đủ để vượt qua bước xác thực token.

Một **opaque access token** thường là chuỗi bí mật có entropy cao, không tự chứa claims có thể đọc được. Định dạng opaque **không tự làm token chống replay**: AS vẫn có thể xác định token đang `active: true` khi RS gọi **OAuth 2.0 Token Introspection (RFC 7662)**, cho dù HTTP request đang đến từ Client ban đầu hay từ người đã đánh cắp token. Việc kiểm `scope`, `aud`, `exp` và thu hồi giúp **giới hạn phạm vi/tác hại** nhưng không tự chứng minh bên gửi request là bên được cấp token.

Bài này giải thích **replay attack là gì**, những nơi token/proof bị đánh cắp, sự khác nhau giữa **bearer token** và **sender-constrained token**, cách **mTLS-bound access token** và **DPoP** giảm nguy cơ, vai trò của `jti`/`nonce`/cache chống replay, các luồng Authorization Code, Refresh Token, introspection và những tình huống kiểm thử/ứng cứu thực tế.

## 1. Replay attack là gì?

Hình dung một Client hợp lệ đang gọi API đơn hàng:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_SECRET_A
```

AS đã phát hành `opa_DEMO_SECRET_A` cho Client, có audience `api://orders`, scope `orders:read` và chưa hết hạn. Nếu kẻ tấn công lấy được **nguyên chuỗi** qua log hoặc một thành phần bị xâm nhập, họ có thể gửi request:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_DEMO_SECRET_A
```

Hai request có thể giống nhau từ góc nhìn RS về **credential**. Với **bearer token thuần**, việc sở hữu token đủ để *trình* nó; hệ thống không có bằng chứng mật mã riêng gắn request với khóa của Client ban đầu. AS có thể trả `active: true` trong cả hai lần introspection nếu token chưa hết hạn/thu hồi.

**Replay không đòi kẻ tấn công phải biết mật khẩu của người dùng, client secret hoặc cấu trúc metadata của opaque token.** Chỉ cần có bản sao credential còn được chấp nhận. Đó là lý do việc bảo vệ đường đi và nơi lưu Bearer token quan trọng không kém việc sinh token khó đoán.

### Khác với các sự cố liên quan

| Hiện tượng | Bản chất | Điểm cần phân biệt |
|---|---|---|
| **Replay attack** | Gửi lại credential/thông điệp hợp lệ đã thu được. | Credential có thể vẫn đúng chữ ký/trạng thái; vấn đề là **tái sử dụng không được phép**. |
| **Token guessing** | Đoán chuỗi token chưa biết. | Chống bằng CSPRNG/entropy; không giải quyết token đã bị lộ. |
| **Token theft/exfiltration** | Lấy cắp token từ log, XSS, proxy, storage hoặc malware. | Là **nguồn đầu vào** phổ biến cho replay; có thể xảy ra trước khi token bị phát lại. |
| **CSRF** | Dụ trình duyệt gửi request dùng credential tự động đi kèm. | Có thể gây hành động trái ý nhưng không nhất thiết có bản sao Bearer token. |
| **Duplicate request hợp lệ** | Client retry một giao dịch do timeout hoặc người dùng nhấn hai lần. | Không mặc định là tấn công; vẫn phải ngăn side effect lặp ở tầng nghiệp vụ. |
| **Credential stuffing** | Thử nhiều mật khẩu/credential đăng nhập lấy từ nguồn khác. | Khác với phát lại access token của một phiên OAuth đã được cấp. |

Đặc biệt, **hai lần dùng cùng access token không mặc nhiên là replay attack**. Bearer access token thường được **thiết kế để dùng cho nhiều request** trong thời hạn của nó. Vấn đề là *ai* sử dụng, *request nào* và bên đó có bằng chứng sở hữu khóa phù hợp hay không.

## 2. Mô hình đe dọa và những nơi token dễ bị lộ

Một cuộc tấn công thường có ba bước:

1. **Thu thập credential:** kẻ tấn công nhìn thấy token/proof qua một điểm rò rỉ.
2. **Phát lại:** gửi credential đến một RS hoặc endpoint khác mà attacker có thể tiếp cận.
3. **Khai thác cửa sổ hiệu lực:** token còn active, audience/scope phù hợp, RS chưa phát hiện hoặc chưa nhận trạng thái thu hồi.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant P as Proxy / thành phần bị lộ
    participant A as Kẻ tấn công
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>P: Request với Bearer opaque token
    P->>RS: Forward request hợp lệ
    P-->>A: Rò bearer token qua log/debug
    A->>RS: Phát lại Authorization: Bearer cùng token
    RS->>AS: Introspection token
    AS-->>RS: active=true (token chưa hết hạn/thu hồi)
    Note over RS,AS: active không chứng minh người đang trình token
    RS-->>A: Có thể trả tài nguyên nếu thiếu lớp chống replay
```

### Những điểm rò rỉ thường gặp

| Điểm | Ví dụ | Phòng ngừa |
|---|---|---|
| **HTTP/TLS** | Token đi qua HTTP plaintext hoặc TLS chỉ được bảo vệ ở một chặng. | HTTPS, TLS/mTLS đúng ranh giới, kiểm chứng chỉ và service identity. |
| **Reverse proxy/API Gateway** | Ghi `Authorization` vào access log; forward token tới upstream không được phép. | Redact header, allowlist upstream, strip token ở chặng không cần. |
| **Browser/SPA** | XSS đọc token trong JavaScript/storage rồi gửi đi. | Giảm XSS, CSP phù hợp, cân nhắc BFF, token sống ngắn, kiểm soát storage. |
| **Mobile/desktop app** | Credential bị trích xuất trên thiết bị đã bị chiếm quyền. | Kho credential của hệ điều hành, hạn chế quyền, ràng buộc người gửi nếu hỗ trợ. |
| **Observability** | APM/tracing/crash report capture toàn bộ request headers hoặc query. | Redaction, sampling an toàn, giới hạn quyền xem log và thời gian lưu. |
| **URL/query string** | `access_token` trong URL bị lưu ở history, referrer, analytics. | Dùng `Authorization` theo RFC 6750, không truyền token qua URL. |
| **Cache/bản sao lưu** | Raw bearer token bị lưu vào hệ thống phụ ít bảo vệ hơn AS. | Không log token; trong AS ưu tiên lookup digest/HMAC thay raw token khi phù hợp. |

**Kẻ tấn công không nhất thiết kiểm soát mạng giữa Client và RS.** Nếu token đã bị ghi vào log tập trung, một tài khoản đọc log bị lộ có thể đủ để tạo replay. TLS là cần thiết nhưng **không sửa được mọi rủi ro ở endpoint và nơi lưu token**.

## 3. Vì sao opaque token và introspection chưa chặn replay?

Giả sử RS nhận token `A` và hỏi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-minh-hoa>
Content-Type: application/x-www-form-urlencoded

token=opa_DEMO_SECRET_A&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-web",
  "sub": "employee-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

Phản hồi trên cho biết **AS công nhận token đang hoạt động tại thời điểm kiểm tra**, và cung cấp metadata nếu được phép. **Nó không chứng minh HTTP request tới RS thực sự đến từ `orders-web` hoặc `employee-123`.** Một người nắm token bị đánh cắp có thể nhận cùng kết quả introspection.

| Cơ chế | Bảo vệ được điều gì? | Điều chưa giải quyết |
|---|---|---|
| **Opaque token có entropy cao** | Giảm khả năng đoán token chưa biết. | Không ngăn dùng lại token đã lộ. |
| **Introspection `active`** | Kiểm trạng thái token, có thể phản ánh thu hồi trước hạn. | Không tự xác thực bên đang trình bearer token. |
| **`scope`** | Giới hạn thao tác được cấp. | Người giữ token đánh cắp vẫn có thể thử các thao tác trong scope. |
| **`aud`** | Giới hạn API/tài nguyên được chấp nhận. | Không chặn replay ngay tại API đích hợp lệ. |
| **`exp` / TTL ngắn** | Giảm thời gian credential có ích cho kẻ tấn công. | Không chặn replay trong cửa sổ còn hiệu lực. |
| **Revocation (RFC 7009)** | Vô hiệu hóa token sau khi AS nhận biết và áp dụng thu hồi. | Có độ trễ do cache/replica; cần phát hiện sự cố trước hoặc thu hồi theo chính sách. |
| **Sender-constrained token** | Buộc người trình token chứng minh đang nắm khóa/chứng chỉ được ràng buộc. | Không bảo vệ nếu cả token và khóa tương ứng đều bị chiếm quyền; còn phụ thuộc triển khai RS. |

**Không triển khai quy tắc “mỗi opaque access token chỉ được gọi API một lần”** nếu token được thiết kế làm access token dùng nhiều lần. Cách đó có thể phá vỡ các request hợp lệ. Chống replay ở đây chủ yếu là **ràng buộc người gửi** hoặc **đưa bằng chứng theo từng request**, không phải chỉ đếm số lần token xuất hiện.

### So với JWT access token

JWT access token có thể chứa `jti`, `exp`, `aud` và chữ ký hợp lệ. Tuy nhiên, **cùng một JWT còn hiệu lực vẫn có thể được gửi lại nguyên văn**. `jti` trong access token JWT chủ yếu định danh token; **không phải bằng chứng dùng một lần cho từng request**. Đừng lấy `jti` của access token rồi từ chối request thứ hai nếu API dự kiến token được tái sử dụng.

## 4. Các lớp phòng vệ theo thứ tự

Phòng chống replay hiệu quả thường cần **nhiều lớp bảo vệ**:

1. **Ngăn bị lộ token:** TLS cho mọi chặng cần bảo vệ, không ghi credential vào log/URL, lưu token an toàn, giới hạn truy cập.
2. **Giảm blast radius:** scope tối thiểu, audience cụ thể, TTL vừa đủ, quản lý phiên và thu hồi theo tín hiệu rủi ro.
3. **Ràng buộc người gửi:** mTLS-bound access token hoặc DPoP khi hệ thống yêu cầu và hỗ trợ.
4. **Chống replay cho proof/credential một lần:** xác minh `jti`/nonce, expiration và lưu dấu đã dùng **nguyên tử** khi thích hợp.
5. **Phân quyền nghiệp vụ:** RS vẫn kiểm user/tenant/object; proof hợp lệ không tự biến request thành có quyền.
6. **Phát hiện và ứng cứu:** giám sát bất thường, invalidation, thu hồi token/grant, đo độ trễ truyền trạng thái.

**Không có một toggle “enable introspection” đủ để chặn mọi replay.** Cần xác định trước attacker có thể lấy **chỉ token**, lấy **token cùng proof**, hay chiếm được **khóa riêng/thiết bị Client**. Những mô hình đe dọa đó có biện pháp và giới hạn khác nhau.

## 5. mTLS-bound access token: chứng minh sở hữu chứng chỉ

**RFC 8705** mô tả cơ chế xác thực OAuth Client bằng mutual TLS và **certificate-bound access tokens**. Với token được ràng buộc chứng chỉ, AS ghi nhận thông tin ràng buộc của token với một **chứng chỉ Client**; khi trình token, RS cần xác minh Client thực sự sử dụng **chứng chỉ tương ứng** trên kết nối được bảo vệ.

### Luồng khái niệm

```text
1. Client có private key và chứng chỉ X.
2. AS phát hành access token A ràng buộc với chứng chỉ X.
3. Client gọi RS qua mTLS và trình A.
4. RS kiểm token còn active, đúng aud/scope/exp.
5. RS kiểm certificate thumbprint ràng buộc trong metadata A
   khớp với chứng chỉ Client đã xác thực ở TLS.
6. Chỉ khi mọi điều kiện đạt mới xét quyền nghiệp vụ.
```

Nếu attacker **chỉ lấy được token A** từ log nhưng không có private key của chứng chỉ X, họ không thể hoàn tất bước chứng minh sở hữu chứng chỉ tương ứng tại RS đã triển khai đúng.

### Introspection metadata cho token ràng buộc chứng chỉ

Phản hồi introspection có thể chứa thông tin xác nhận ràng buộc dưới `cnf` khi AS/RS theo profile hỗ trợ:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_THUMBPRINT_DEMO"
  }
}
```

Chuỗi thumbprint là **placeholder**, không phải chứng chỉ thật. RS phải kiểm thumbprint thuộc đúng chứng chỉ mà TLS stack **đã xác thực**, không tin `X-Client-Cert` do người gọi tự ghi vào header.

### Khi có reverse proxy hoặc API Gateway

Nếu TLS/mTLS kết thúc ở gateway, backend không trực tiếp thấy chứng chỉ Client. Kiến trúc phải **đặt việc kiểm sender binding ở gateway đáng tin** hoặc chuyển ngữ cảnh chứng chỉ đã được xác minh qua kênh nội bộ được bảo vệ. Không chấp nhận header certificate thumbprint do Client bên ngoài điều khiển.

**Khác với `private_key_jwt`:** JWT client assertion có chữ ký xác thực Client tại **token endpoint**, nhưng không tự ràng buộc bearer access token được phát sau đó với private key. Muốn access token mTLS-bound, AS và RS phải triển khai **token binding** tương ứng.

### Giới hạn của mTLS-bound token

- Nếu cả **access token và private key/chứng chỉ** bị chiếm quyền, sender binding có thể bị vượt qua.
- Phải xử lý certificate rotation, quyền của proxy, trust chain, certificate selection và cấu hình TLS.
- Chỉ xác thực chứng chỉ tại **token endpoint** không đủ; bên **nhận access token** còn phải kiểm ràng buộc khi token được sử dụng.

## 6. DPoP: proof riêng gắn với mỗi HTTP request

**Demonstrating Proof of Possession (DPoP, RFC 9449)** là một cơ chế sender-constraining ở tầng ứng dụng. Client tạo một **JWT proof được ký bằng private key** và gửi kèm request; AS phát access token được **ràng buộc với public key** của Client. RS kiểm **token + proof + tính mới + điểm đích** trước khi chấp nhận.

Khác với một bearer token thuần, **sao chép riêng access token DPoP-bound không đủ** để gọi API nếu RS bắt buộc xác minh proof.

### Luồng end-to-end rút gọn

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Tạo cặp khóa DPoP
    C->>AS: Token request + DPoP proof cho token endpoint
    AS->>AS: Kiểm proof và ràng buộc public key
    AS-->>C: Access token DPoP-bound, token_type=DPoP
    C->>C: Ký proof mới cho GET /orders
    C->>RS: Authorization: DPoP token + DPoP: proof
    RS->>AS: Introspection opaque access token nếu dùng
    AS-->>RS: active=true, aud, scope, cnf.jkt...
    RS->>RS: Kiểm key binding, htm, htu, ath, iat, jti/nonce
    RS-->>C: Tài nguyên nếu đủ quyền
```

Trong OAuth, **DPoP proof cũng là JWT**, nhưng nó **khác access token**. Token được AS phát hành vẫn có thể là **opaque**.

### Header và claims quan trọng trong DPoP proof

Protected header minh họa:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "BASE64URL_PUBLIC_X_DEMO",
    "y": "BASE64URL_PUBLIC_Y_DEMO"
  }
}
```

Payload minh họa cho một request đọc đơn hàng:

```json
{
  "jti": "proof-unique-8b7a0bc1",
  "htm": "GET",
  "htu": "https://orders.example.test/orders/42",
  "iat": 2000000010,
  "ath": "BASE64URL_SHA256_OF_ACCESS_TOKEN_DEMO"
}
```

| Thành phần | Ý nghĩa | Tại sao quan trọng |
|---|---|---|
| **`jti`** | Định danh **DPoP proof riêng**, cần duy nhất theo chính sách RFC 9449. | Giúp phát hiện **proof đã dùng lại** trong cửa sổ hợp lệ. |
| **`htm`** | HTTP method được proof ký, ví dụ `GET`. | Proof cho GET không thể dùng để gọi POST nếu RS kiểm đúng. |
| **`htu`** | URI đích được proof ký, không gồm query/fragment theo quy tắc DPoP. | Giới hạn nơi proof có thể được dùng lại. |
| **`iat`** | Thời điểm phát hành proof. | Giúp RS áp dụng cửa sổ tính mới (freshness). |
| **`ath`** | Hash của access token được trình trong protected resource request. | Ngăn dùng proof này với một access token khác. |
| **`nonce`** | Giá trị từ AS/RS khi có yêu cầu DPoP nonce. | Bổ sung khả năng ràng buộc proof với challenge và hạn chế replay. |
| **`jwk` ở header** | Public key để xác minh chữ ký proof. | RS so ràng buộc của public key với `cnf.jkt` của access token; không tin mọi khóa bất kỳ. |

**`ath`** được tính từ **giá trị access token thực tế** theo quy định DPoP, không phải từ `jti` hay payload của token. Giá trị JWT/JWK minh họa trong bảng không phải vật liệu mật mã hợp lệ.

### Một request bảo vệ tài nguyên bằng DPoP

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DEMO_DPOP_BOUND_ACCESS_TOKEN
DPoP: HEADER.PAYLOAD.SIGNATURE
```

Đây là cách trình **DPoP-bound access token** trong ví dụ; không tráo thành `Authorization: Bearer` và bỏ qua proof. `HEADER.PAYLOAD.SIGNATURE` chỉ là placeholder.

### Kiểm gì tại Resource Server?

1. Xác định request đang sử dụng loại token DPoP-bound theo hợp đồng/metadata đáng tin.
2. Xác minh chữ ký JWS của proof bằng public JWK trong header, với **thuật toán bất đối xứng được phép**; từ chối `alg=none`/thuật toán không phù hợp.
3. Kiểm `typ=dpop+jwt` và các claims bắt buộc có đúng kiểu.
4. Kiểm `htm` khớp HTTP method, `htu` khớp URI đích theo quy tắc DPoP.
5. Kiểm `iat` trong cửa sổ thời gian được phép; nếu dùng nonce, kiểm nonce đúng nguồn/chính sách.
6. Kiểm `jti` chưa bị dùng trong phạm vi/cửa sổ chống replay; ghi nhận **nguyên tử** khi chấp nhận proof.
7. Kiểm `ath` khớp **access token đang được trình**.
8. Xác minh opaque access token qua introspection: `active`, audience, scope, hạn, issuer/tenant.
9. Kiểm **JWK thumbprint** của proof khớp khóa mà access token được AS ràng buộc (thường metadata `cnf.jkt` theo profile).
10. Kiểm phân quyền nghiệp vụ trước khi trả dữ liệu hoặc thực hiện thay đổi.

**Chữ ký proof hợp lệ chưa đủ**. Kẻ tấn công có thể tự tạo một cặp khóa khác và ký proof, nhưng nếu access token được ràng buộc với khóa của Client ban đầu thì thumbprint **không khớp** và RS phải từ chối.

## 7. DPoP: chống replay bằng `jti`, freshness và nonce

Trong DPoP, proof **không được tái sử dụng như credential nhiều lần**. Mỗi lần gọi request nên có proof mới với `jti` độc nhất. RS phải ngăn việc chấp nhận lại cùng proof trong thời gian nó còn hiệu lực.

### Ví dụ kẻ tấn công sao chép cả request

```text
T0: Client gửi GET /orders/42 + token A + proof P(jti=J1)
T1: RS xác minh đúng, ghi nhận J1 đã dùng, cho phép
T2: Attacker phát lại nguyên token A + proof P
T3: RS thấy J1 đã dùng trong cửa sổ hợp lệ -> từ chối
```

Việc **`ath`, `htu` và `htm`** khớp vẫn **không đủ để chặn replay nguyên gói**, vì attacker sao chép cả các trường đó. Phải kiểm **tính mới của `jti`/nonce và thời gian** theo RFC 9449.

**Giới hạn cần nhớ:** nếu attacker lấy được **cả token và proof chưa được RS nhìn thấy**, họ có thể cố **chạy đua gửi proof trước Client hợp lệ**. Replay store chỉ bảo đảm proof không được chấp nhận **thêm lần nữa** sau khi đã đánh dấu dùng; nó không tự biết bên gửi đầu tiên có phải Client chính chủ. DPoP cũng không ký trực tiếp toàn bộ request body hoặc query string (quy tắc `htu` bỏ query/fragment); vì vậy vẫn cần bảo vệ kênh truyền, endpoint/thiết bị Client và idempotency hay ràng buộc dữ liệu nghiệp vụ khi cần.

### Nonce do server cung cấp

Khi AS hoặc RS áp dụng cơ chế **DPoP nonce**, server có thể yêu cầu Client tạo proof mới chứa nonce cụ thể. Request thiếu nonce hoặc nonce không phù hợp có thể bị challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: SERVER_NONCE_DEMO
```

Đây là **ví dụ dạng challenge** cho một protected resource; giao thức và mã lỗi tại token endpoint có quy tắc riêng. Nonce giúp server kiểm soát tính mới nhưng **không được xem là một bí mật tuyệt đối chống replay**; cần bảo vệ tính hợp lệ, thời hạn và kiểm proof theo yêu cầu. Nonce không thay thế chữ ký/JWK binding.

### Vì sao cần cửa sổ thời gian có giới hạn?

Nếu server giữ mã `jti` mãi mãi, bộ nhớ sẽ tăng không giới hạn. Nếu server xóa ngay sau khi nhận, proof cũ có thể được phát lại trong lúc `iat` vẫn còn hợp lệ. Vì vậy phải xác định:

- Cửa sổ `iat`/nonce mà server chấp nhận.
- Thời lượng lưu trạng thái `jti` **bao phủ toàn bộ khoảng proof có thể được chấp nhận**, có xét sai lệch đồng hồ.
- Ranh giới issuer/RS và khóa DPoP để tránh đánh đồng proof của các Client khác nhau.
- Chính sách khi store chống replay unavailable: **fail closed** cho endpoint đòi chống replay, không bỏ kiểm `jti`.

**Không chọn TTL replay store ngắn hơn cửa sổ proof còn có thể hợp lệ.** Đây là lỗi tạo ra khoảng “proof được chấp nhận lại” dù phía Client không thay đổi gì.

## 8. Thiết kế replay store an toàn và nguyên tử

Nếu dùng DPoP, các RS/gateway có thể cần **replay cache** hoặc cơ chế tương đương để đánh dấu `jti` đã sử dụng.

Một replay key khái niệm:

```text
proof_key = HMAC_SHA256(
    server_internal_key,
    encode_length_prefixed(
        trusted_issuer_or_RS_namespace,
        DPoP_public_key_thumbprint,
        jti
    )
)

ttl = entire_remaining_proof_acceptance_window
```

Giá trị HMAC ở đây là **định danh nội bộ để giảm lộ metadata**, không phải thứ Client tự mang đến để được công nhận. RS cần kiểm proof đã ký, ràng buộc với token và request trước/đồng thời với thao tác ghi nhận replay theo thiết kế.

### Thao tác atomic insert-if-absent

Ví dụ dùng Redis như một phần của phương án triển khai:

```text
SET <proof_key> "seen" NX PX <ttl_milliseconds>

Result:
  OK   -> chưa thấy key, đánh dấu đã dùng thành công
  nil  -> key tồn tại; từ chối proof trùng
```

Đây là **ví dụ lệnh logic**, không phải cấu hình Redis production. Việc tạo key, TTL, xác thực kết nối, failover và nhất quán dữ liệu phải được thiết kế. Với cơ sở dữ liệu quan hệ có thể dùng **unique constraint + insert** trong transaction. **Không dùng “GET xem có chưa; nếu chưa thì SET”** như hai thao tác không nguyên tử vì hai request song song có thể cùng được chấp nhận.

### Mã giả xác minh proof, minh họa

```text
function verify_dpop_for_access_token(request, token_metadata):
    proof = parse_strict_JWS_from_DPoP_header(request)
    if proof malformed or algorithm_not_allowed:
        deny()
    if not verify_JWS_signature_with_header_JWK(proof):
        deny()
    if proof.typ != "dpop+jwt":
        deny()
    if proof.htm != request.method:
        deny()
    if not matches_DPoP_target_URI(proof.htu, trusted_public_URI(request)):
        deny()
    if proof.iat outside configured_freshness_window:
        deny()
    if nonce_required and not valid_nonce(proof.nonce):
        challenge_with_nonce()
    if not valid_jti(proof.jti):
        deny()
    if proof.ath != hash_presented_access_token_as_DPoP_spec(request.token):
        deny()

    proof_thumbprint = RFC7638_thumbprint(proof.public_JWK)
    if proof_thumbprint != token_metadata.cnf.jkt:
        deny()

    if not atomic_reserve_unused_jti(
        trusted_namespace, proof_thumbprint, proof.jti, sufficient_TTL
    ):
        deny()

    return PROOF_VERIFIED
```

Đây là **mã giả**, không thay thế thư viện JOSE/DPoP được kiểm định. Production còn phải xử lý thuật toán, input types, `ath`, chuẩn hóa URI theo RFC 9449, sai lệch đồng hồ, nonce policy, issuer/tenant và nơi nhận token một cách chính xác.

### Hệ thống nhiều node có rủi ro gì?

Nếu gateway A chỉ nhớ `jti` trong RAM của mình còn gateway B không biết, attacker có thể gửi cùng proof sang hai node và được chấp nhận hai lần. Cần **trạng thái chống replay được chia sẻ với tính nhất quán phù hợp**, hoặc cơ chế nonce/partition được thiết kế để ngăn dùng proof ở node khác.

Khi Redis/store không thể ghi vì lỗi mạng, một hệ thống yêu cầu single-use proof **không được trả kết quả “proof chưa từng dùng” theo phỏng đoán**. Phải báo lỗi phụ thuộc hoặc từ chối theo policy.

## 9. DPoP qua proxy, gateway và định tuyến

Trong hệ thống có reverse proxy, URL public mà Client ký có thể khác URL nội bộ sau rewrite. Ví dụ:

```text
Client ký:
  htm = GET
  htu = https://api.example.test/orders/42

Gateway forward:
  GET http://orders-service.internal/v1/orders/42
```

Nếu backend đem proof `htu` so trực tiếp với URL nội bộ, request hợp lệ có thể bị từ chối. Nếu backend **tin `X-Forwarded-Host` do Client tự khai**, attacker có thể can thiệp phép kiểm `htu`.

**Thiết kế đúng** cần:

1. Chọn rõ **điểm xác minh DPoP**: gateway hay RS đích.
2. Xác định **public request URI** được tin cậy theo route/cấu hình của hệ thống và quy tắc RFC 9449.
3. Xử lý đúng biến thể scheme/host/path, loại trừ query/fragment trong `htu` như profile yêu cầu.
4. Không tin các header `Forwarded`/`X-Forwarded-*` từ nguồn chưa xác thực; proxy đầu tiên phải làm sạch và đặt lại chúng theo trust boundary.
5. Nếu gateway đã xác minh, backend chỉ tin ngữ cảnh nội bộ **qua kênh đã xác thực** hoặc tự xác minh với đủ dữ liệu cần thiết.

**Không đơn giản sửa `htu` trong JWT proof** sau khi ký: làm vậy khiến chữ ký sai. Cũng không tắt kiểm URI hoặc method để tránh lỗi khi proxy. Hãy thống nhất kiến trúc URL canonical và thực hiện kiểm thử.

### Token type và HTTP authentication scheme

Với DPoP-bound access token, Client thường dùng `Authorization: DPoP <access_token>` và gửi thêm `DPoP: <proof>` theo RFC 9449. Trong khi đó bearer token thuần dùng `Authorization: Bearer <access_token>` theo RFC 6750.

RS **không được cho phép một DPoP-bound token được dùng như Bearer** chỉ vì đã introspect thấy `active: true`. Hợp đồng AS/RS phải phân biệt token type, sender binding và cơ chế chứng minh.

## 10. Những luồng OAuth khác cũng cần chống replay

Replay protection không chỉ liên quan đến **resource request**. OAuth có nhiều loại credential với quy tắc sử dụng lại khác nhau:

| Đối tượng | Quy tắc sử dụng dự kiến | Cách hạn chế replay |
|---|---|---|
| **Bearer access token** | Có thể sử dụng cho nhiều API request khi còn hiệu lực. | Bảo vệ bí mật, scope/audience/exp/revoke; ràng buộc người gửi nếu cần. |
| **DPoP proof** | Tạo **mới theo request**; không chấp nhận lại proof đã dùng. | `jti`, `iat`/nonce, `htu`/`htm`, `ath` và JWK binding. |
| **Authorization code** | **Một lần sử dụng** tại token endpoint, thời hạn rất ngắn. | Ràng buộc Client/redirect, PKCE và tiêu thụ code nguyên tử. |
| **Refresh token** | Dùng để cấp access token mới; có chính sách rotation/reuse detection. | Sender-constraining hoặc refresh token rotation theo loại Client/chính sách; thu hồi family khi phát hiện reuse. |
| **JWT client assertion (`private_key_jwt`)** | Dùng để chứng minh Client tại AS, sống ngắn; không được dùng thay access token. | Chữ ký, `iss`/`sub`/`aud`/`exp`, kiểm `jti` chống replay theo policy. |
| **Request nghiệp vụ ghi dữ liệu** | Có thể bị retry do mạng dù Client hợp lệ. | Idempotency key, unique business constraint và transaction; khác cơ chế OAuth. |

### Authorization Code và PKCE

Với Authorization Code + PKCE, AS phải ràng buộc code với Client, redirect URI và `code_verifier` theo grant; một authorization code phải được **tiêu thụ một lần**. Nếu code bị gửi lại sau khi đã đổi token, AS không cấp token mới từ cùng code. PKCE bảo vệ việc code bị chặn và đem đổi ở token endpoint, nhưng **không ngăn replay của access token đã cấp**.

```text
Client nhận code C, có verifier V đúng
  -> POST /token(code=C, verifier=V)       -> thành công một lần
  -> POST /token(code=C, verifier=V) lại   -> invalid_grant / không cấp token
```

Không dùng code đã bị tiêu thụ làm nguyên nhân để cấp lại token khi Client timeout mà không có cơ chế phục hồi/idempotency riêng được AS thiết kế.

### Refresh token rotation và phát hiện reuse

Với một số Client, đặc biệt public Client, AS có thể cấp **refresh token rotating**:

```text
T0: Client giữ refresh token R1
T1: Client dùng R1 -> AS cấp access token A2 và refresh token R2
T2: R1 không còn là refresh token được phép sử dụng
T3: Attacker phát lại R1 -> AS phát hiện reuse
T4: AS thực thi chính sách ứng cứu (ví dụ revoke token family)
```

**Rotation không phải lúc nào cũng cho phép AS xác định ai là attacker.** Client hợp lệ cũng có thể retry nhầm R1 sau khi response ở T1 bị mất, hoặc nhiều tab đồng thời refresh. AS cần chính sách family/reuse detection; Client cần **single-flight refresh** và cách xử lý kết quả không chắc chắn, không retry mù quáng.

Thu hồi refresh token có thể ảnh hưởng access token theo chính sách AS, nhưng **không mặc định mọi access token đã cấp bị thu hồi tức thì tại mọi RS**: còn cache, replication và hợp đồng cascade.

### JWT client assertion

Trong `private_key_jwt`, Client ký assertion dành cho **AS/token endpoint**. Assertion có `exp` ngắn, `aud` đúng AS; khi policy yêu cầu, `jti` phải duy nhất và AS dùng replay store trong cửa sổ chấp nhận. **Chữ ký hợp lệ nhưng assertion đã từng dùng** vẫn không nên được chấp nhận lại theo chính sách single-use.

## 11. Chống replay token không đồng nghĩa chống thực hiện nghiệp vụ trùng

Một request **được xác thực hợp lệ** vẫn có thể bị gửi hai lần:

```http
POST /payments HTTP/1.1
Host: payments.example.test
Authorization: Bearer opa_DEMO_VALID_ACCESS_TOKEN
Idempotency-Key: pay-req-unique-4a29
Content-Type: application/json

{
  "order_id": "order-42",
  "amount": 10000
}
```

Ví dụ một Client đã gửi yêu cầu thanh toán, API thực hiện giao dịch nhưng response bị mất. Client retry. Dù token là DPoP-bound và Client tạo **proof mới hợp lệ** cho lần retry, RS vẫn có thể thực hiện **hai khoản thanh toán** nếu API không chống lặp ở tầng nghiệp vụ.

**Phân biệt hai lớp:**

- **OAuth replay protection:** chống người không được phép sử dụng lại token/proof/code/refresh credential.
- **Business idempotency:** chống tác vụ nghiệp vụ bị thực hiện nhiều lần ngoài dự kiến, kể cả bởi Client hợp lệ.

### Kiểu thiết kế idempotency an toàn

Một endpoint thực hiện thay đổi tài chính có thể:

1. Nhận một **`Idempotency-Key`** duy nhất cho thao tác logic do Client tạo.
2. Gắn key với **chủ thể/tenant, endpoint, nội dung request** bằng fingerprint theo chính sách, không cho người khác dùng key để đọc kết quả ngoài quyền.
3. Ghi trạng thái xử lý và kết quả **nguyên tử** cùng transaction/unique constraint khi khả thi.
4. Nếu cùng key và cùng request được retry, trả kết quả đã được ghi hoặc trạng thái xử lý đúng hợp đồng.
5. Nếu key trùng nhưng payload/ngữ cảnh khác, từ chối conflict thay vì thực hiện một giao dịch khác.
6. Đặt retention theo nghiệp vụ, giám sát duplicate và không dùng `jti` DPoP làm idempotency key nghiệp vụ.

**Một DPoP proof mới không có nghĩa một nghiệp vụ mới phải được thực hiện.** Và ngược lại, từ chối DPoP proof bị replay không thay thế idempotency khi request hợp lệ có proof mới.

## 12. Revocation, thời hạn và cache ảnh hưởng cửa sổ tấn công

Giả sử bearer token `A` bị lộ nhưng chưa hết hạn:

```text
T0: AS phát A, exp=T0+600
T1: Kẻ tấn công lấy A
T2: Attacker bắt đầu replay tại RS
T3: AS phát hiện và revoke A
T4: RS hết positive introspection cache hoặc nhận invalidation
T5: RS từ chối mọi lần dùng A mới theo chính sách
```

**Từ T1 đến khi trạng thái thu hồi có hiệu lực tại RS** là khoảng rủi ro. Với bearer token, scope/audience/TTL ngắn làm giảm phạm vi thiệt hại, còn sender-constrained token làm **token riêng lẻ** khó sử dụng từ bên khác ngay cả khi vẫn `active: true`.

### Cache introspection

RS/gateway có thể cache kết quả `active: true` nếu AS cho phép. Khi đó:

- **Không cache quá `exp`** của token khi metadata có trường này.
- **Không bỏ qua `Cache-Control: no-store`** hoặc giới hạn của AS.
- **TTL phải đáp ứng ngân sách độ trễ thu hồi**; cache active 60 giây không phù hợp nếu SLA thu hồi 5 giây mà không có invalidation đáng tin.
- **Không dùng lỗi introspection làm bằng chứng token active**; với cache quá hạn phải fail closed.
- **Cache key phải ràng buộc issuer/tenant/token kind** và tránh lộ raw token trong log/metrics.
- Ngay cả khi cache `active` hợp lệ, RS vẫn phải kiểm **DPoP proof mới của request hiện tại** hoặc mTLS binding; không cache kết luận `proof P đã hợp lệ` như giấy phép dùng lại `P`.

### Thử lỗi khi AS không sẵn sàng

Một RS nhận opaque access token và DPoP proof nhưng AS introspection timeout. RS không được tự kết luận “proof ký đúng nên token chắc active”. DPoP proof là **bằng chứng người gửi**, không thay trạng thái token của AS. Nếu không có cache còn hạn và được phép, **không cấp quyền**, thường trả lỗi phụ thuộc như HTTP 503.

### Thu hồi token sau khi phát hiện replay

Khi có dấu hiệu replay thực sự, AS có thể revoke token, grant hoặc nhóm refresh token theo chính sách. DPoP proof `jti` trùng cũng có thể phát sinh do Client retry sai cách hoặc proxy duplicate; **không nên tự động kết luận tài khoản bị xâm nhập chỉ từ một lần trùng** mà thiếu ngữ cảnh và đánh giá rủi ro.

## 13. Xác minh qua Gateway và nhiều Resource Server

Replay protection có thể hỏng nếu chỉ một RS kiểm đúng còn một route/backend khác cho qua token.

| Kiến trúc | Điểm phải bảo vệ |
|---|---|
| **Gateway chỉ forward** | Backend RS phải xác minh token, audience, scope và sender binding khi áp dụng. |
| **Gateway là điểm xác minh chung** | Gateway kiểm đầy đủ, ngữ cảnh nội bộ được bảo vệ; backend không thể bị gọi tắt hoặc nhận header giả. |
| **Gateway và backend cùng kiểm** | Hai nơi phải có hợp đồng rõ về proof, key binding, URI và chống replay; tránh một nơi chấp nhận lại proof mà nơi khác không thấy. |
| **Nhiều region/node** | Replay store/nonce policy có tính nhất quán phù hợp; không dùng local RAM riêng rồi cho phép cross-node replay. |
| **Token exchange giữa các API** | Không chuyển token `aud=A` sang API B; phải có token đúng audience qua AS/chính sách phù hợp. |

### Những header không đáng tin

Kẻ tấn công có thể gửi `X-User-Id`, `X-Client-Cert`, `X-DPoP-Verified` hoặc `X-Scopes` tự khai. Không có header nào tự trở thành bằng chứng đã xác thực vì tên có chữ “Verified”. Gateway phải **xóa header từ nguồn bên ngoài**, đặt lại ngữ cảnh đã chứng minh trên kết nối nội bộ có phân quyền hoặc dùng thông điệp có chữ ký/hợp đồng tin cậy.

Nếu DPoP được xác minh ở gateway, backend có thể không cần parse proof gốc **chỉ khi** đã được bảo vệ khỏi direct request và ngữ cảnh xác minh được truyền đúng. Nếu backend là RS độc lập, nó có thể cần token/proof và URL public để tự kiểm, phải thiết kế tương ứng.

## 14. Test matrix để phát hiện replay

Một hệ thống mẫu có AS `https://auth.example.test`, Resource Server `orders-api`, audience `api://orders`, scope `orders:read`.

### A. Bearer token và introspection

| Test case | Kỳ vọng |
|---|---|
| Client dùng bearer token hợp lệ nhiều lần trong TTL. | Có thể được chấp nhận nhiều lần; **đây là hành vi dự kiến** với bearer token. |
| Attacker sao chép đúng bearer token còn hạn, gọi đúng audience/scope. | Nếu **chỉ có bearer protection**, token có thể được chấp nhận: chứng minh cần thêm lớp phòng vệ. |
| Token ngẫu nhiên không tồn tại hoặc bị sửa một ký tự. | Introspection inactive, RS từ chối. |
| Token đã expired hoặc revoked. | RS từ chối sau khi trạng thái mới có hiệu lực theo policy/cache. |
| Token active nhưng audience sai. | RS từ chối token không dành cho API đích. |
| Token active nhưng thiếu scope. | RS từ chối thao tác thiếu quyền, thường 403. |
| Introspection timeout và không có cache hợp lệ. | Fail closed, thường 503; không dùng proof/Client ID thay trạng thái AS. |
| Token đã revoked nhưng RS còn positive cache trong TTL được phép. | Đo cửa sổ nhận biết và so với SLA; không cam kết tức thì nếu thiết kế không bảo đảm. |

### B. DPoP token và proof

| Test case | Kỳ vọng |
|---|---|
| Access token DPoP-bound + proof mới ký bằng đúng key, đúng method/URI/ath, nonce hợp lệ nếu yêu cầu. | Vượt kiểm DPoP, tiếp tục kiểm token và quyền. |
| Chỉ token DPoP-bound bị lộ, attacker tự ký proof bằng khóa khác. | Từ chối do JWK thumbprint không khớp token binding. |
| Attacker gửi lại nguyên token + proof `jti=J1` đã dùng. | Từ chối proof trùng trong cửa sổ hiệu lực. |
| Proof cho `GET` được dùng tại `POST`. | Từ chối `htm` sai. |
| Proof cho `/orders` được dùng ở `/payments`. | Từ chối `htu` sai; audience token cũng phải được kiểm. |
| Proof có `ath` của token B nhưng request trình token A. | Từ chối mismatch `ath`. |
| Proof đã hết cửa sổ `iat` cho phép. | Từ chối, không lấy chữ ký hợp lệ để bỏ qua thời gian. |
| Server yêu cầu nonce nhưng proof không có/nonce sai. | Challenge/từ chối theo DPoP nonce policy. |
| Proof có chữ ký sai, `alg=none`, claims sai kiểu. | Từ chối, không fallback sang bearer mode. |
| Hai request cùng `jti` đến hai RS node đồng thời. | Replay store/cơ chế tương đương chỉ cho **một lần sử dụng** theo policy. |
| Replay store lỗi mạng hoặc mất tính nhất quán. | Không cho phép proof khi không thể bảo đảm chống replay. |
| DPoP-bound token gửi dưới `Authorization: Bearer` không có proof. | Từ chối; không downgrade cơ chế sender binding. |

### C. mTLS, code, refresh và nghiệp vụ

| Test case | Kỳ vọng |
|---|---|
| mTLS-bound token được gửi với chứng chỉ đúng và mọi ràng buộc khác đạt. | Có thể cho phép. |
| mTLS-bound token bị lộ, attacker dùng chứng chỉ khác. | Từ chối sender binding. |
| Gateway nhận `X-Client-Cert` giả nhưng không có mTLS thật. | Không tin header, không vượt kiểm chứng chỉ. |
| Authorization code đã dùng thành công bị gửi đổi lần hai. | Không cấp token lần hai; thường lỗi `invalid_grant`. |
| Refresh token R1 đã rotation thành R2, R1 bị gửi lại. | Reuse được phát hiện, xử lý family/thu hồi theo policy. |
| JWT client assertion `jti` đã sử dụng được replay. | AS từ chối theo chính sách chống replay assertion. |
| Client hợp lệ retry POST thanh toán với proof DPoP **mới**. | Idempotency nghiệp vụ ngăn tạo giao dịch trùng ngoài ý muốn. |
| Token của tenant A được dùng tại tenant B. | Từ chối theo issuer/tenant/audience, kể cả proof ký đúng. |

### Test thời gian và đồng thời

Đặt đồng hồ giả theo epoch giây và đồng hồ monotonic riêng cho TTL:

```text
T0       : RS chấp nhận proof J1 và reserve replay key
T0 + 1s  : Proof J1 được gửi lại, phải từ chối
T0 + 2s  : Client tạo proof J2 mới, đúng binding, có thể được chấp nhận
T0 + W   : Proof J1 đã quá freshness window, vẫn không được chấp nhận
T0 + W+1 : Replay entry J1 có thể được dọn sau khi proof chắc chắn hết hạn
```

Kiểm **đúng ranh giới** thời gian, không chỉ `sleep`. Nếu replay key hết TTL trước khi proof hết hạn chấp nhận được, test phải phát hiện khả năng phát lại proof cũ. Nếu nhiều node xử lý, dùng barrier để phát hai request cùng lúc và kiểm tính nguyên tử.

## 15. Phân biệt lỗi và phản hồi HTTP

Một RS phải phân loại lỗi theo **ranh giới bảo mật**, thay vì biến mọi vấn đề thành lỗi Bearer token:

| Trường hợp | Phản hồi thường phù hợp | Lưu ý |
|---|---|---|
| Không có/không hợp lệ access token; token expired/revoked. | **401 Unauthorized**, `WWW-Authenticate` theo scheme thích hợp. | Không tiết lộ token thô, subject hoặc chi tiết thu hồi. |
| Token active nhưng thiếu scope/permission. | **403 Forbidden**, có thể `insufficient_scope`. | Refresh token không tự giải quyết thiếu quyền. |
| DPoP proof sai chữ ký, sai binding hoặc bị replay. | **401** / DPoP challenge phù hợp RFC 9449. | Không tự chuyển sang Bearer hoặc bỏ kiểm proof. |
| Thiếu nonce bắt buộc khi dùng DPoP nonce. | Challenge có `use_dpop_nonce` và nonce theo profile. | Phải dùng proof mới; không phát lại proof cũ nguyên văn. |
| Introspection AS timeout/HTTP 5xx, cache không hợp lệ. | **503 Service Unavailable** hoặc lỗi phụ thuộc theo hợp đồng. | Không kết luận token active/inactive từ lỗi mạng. |
| Replay store/KMS không sẵn sàng. | Không cấp quyền; lỗi phụ thuộc có giám sát. | Không cho phép do không ghi được dấu `jti`. |
| Idempotency key trùng nhưng payload khác. | **409 Conflict** hoặc mã theo API contract. | Đây là lỗi/tình huống nghiệp vụ, không phải kết luận token bị replay. |

**HTTP 200 từ introspection endpoint không nói token hợp lệ** nếu body là `{"active":false}`. Và ngay cả `{"active":true}` cũng **không chứng minh bằng chứng người gửi** với token sender-constrained; RS phải kiểm proof/certificate riêng.

## 16. Phát hiện, audit và ứng cứu replay

Không phải mọi request bị từ chối đều là một cuộc tấn công. Cần quan sát những tín hiệu có thể phân biệt lỗi mạng/Client với tình huống đáng ngờ.

### Telemetry nên ghi

| Metric/sự kiện | Ý nghĩa |
|---|---|
| Tỷ lệ `invalid_token` và kết quả introspection `active:false`. | Theo dõi token không hợp lệ, hết hạn hoặc đã thu hồi. |
| `DPoP jti duplicate` theo issuer/RS và key thumbprint đã bảo vệ. | Dấu hiệu proof bị dùng lại hoặc Client retry sai cách. |
| Proof `htm`/`htu`/`ath` mismatch. | Phát hiện sai cấu hình proxy, token substitution hoặc cố phát lại sai đích. |
| mTLS certificate binding mismatch. | Token không khớp bằng chứng chứng chỉ người gửi. |
| Thời hạn proof/nonce bị từ chối. | Clock skew, replay proof cũ hoặc cấu hình Client sai. |
| Một token được dùng bất thường ở nhiều nguồn/region trong thời gian ngắn. | Gợi ý token bị chia sẻ/lộ; **không phải bằng chứng chắc chắn** do NAT/proxy/mobile. |
| Độ trễ revoke → RS từ chối, positive cache age. | Đánh giá khả năng ứng cứu và SLA thu hồi. |
| Store replay key lỗi, rate limit và số request đồng thời. | Phát hiện cửa sổ fail-open hoặc quá tải. |

**Không log** raw bearer token, refresh token, `Authorization`, nguyên DPoP proof hoặc private key. Có thể dùng mã correlation và dấu định danh nội bộ/HMAC có phân quyền để liên kết sự kiện, nhưng tránh tạo bản sao credential trong hệ thống quan sát.

### Quy trình ứng cứu khi nghi replay

1. **Khoanh vùng** token/Client/issuer/tenant, loại credential bị ảnh hưởng và nơi phát hiện.
2. **Thu hồi** token/grant/family khi chính sách và mức rủi ro cho phép; nếu nghi lộ private key DPoP/mTLS, xử lý cả **vòng đời khóa/chứng chỉ**.
3. **Vô hiệu hóa cache** qua cơ chế đáng tin hoặc đợi TTL có giới hạn; đo độ trễ chặn ở từng RS.
4. **Điều tra nguồn lộ**: proxy log, APM, frontend XSS, thiết bị Client, secret store, backend forwarding.
5. **Kiểm side effects đã xảy ra**; revocation không hoàn tác các thay đổi đã được API thực hiện.
6. **Điều chỉnh chính sách** TTL/audience/scope, endpoint validation, replay store và giám sát dựa trên kết quả.

Một kẻ tấn công đã có token và khóa tương ứng có thể tạo **proof mới hợp lệ**; chống replay `jti` không giải quyết được tình huống **thiết bị hoặc khóa ký bị chiếm quyền**. Cần bảo vệ/khôi phục khóa và thu hồi quyền tương ứng.

## 17. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng opaque token không có payload nên không replay được. | Token bị lộ vẫn là bearer credential hợp lệ. | Bảo vệ token và dùng sender-constraining khi cần. |
| Chỉ introspect `active:true` rồi cho qua mọi request. | Không kiểm người gửi, audience/scope và trạng thái binding. | Kiểm toàn bộ điều kiện và proof/certificate. |
| Dùng `jti` của access token như mã dùng một lần cho mỗi API request. | Chặn các request hợp lệ sử dụng cùng access token. | Phân biệt access token ID với **DPoP proof jti**. |
| Chỉ kiểm chữ ký DPoP, bỏ `cnf.jkt` hoặc `ath`. | Proof của attacker có thể không được ràng với token trình. | Kiểm key thumbprint và access token hash đúng chuẩn. |
| Dùng `jti` DPoP ở local RAM mỗi gateway node. | Proof có thể replay qua node khác. | Atomic shared state/cơ chế tương đương, TTL đúng. |
| TTL replay cache ngắn hơn cửa sổ freshness proof. | Proof cũ có thể được chấp nhận lại khi key bị dọn. | Đảm bảo retention bao phủ cửa sổ chấp nhận. |
| Dùng check-then-set thay cho atomic reserve. | Hai request đồng thời đều thấy `jti` chưa tồn tại. | Insert-if-absent/unique constraint nguyên tử. |
| Bỏ `htm`/`htu` khi có proxy rewrite URL. | Proof dùng lại sai method/path hoặc RS bị spoof URL. | Trusted public URI canonical và test ở gateway. |
| Nhận DPoP-bound token như Bearer khi proof thiếu. | **Downgrade** bỏ sender binding. | Enforce token type và scheme, fail closed. |
| Cho rằng `private_key_jwt` tự làm access token DPoP/mTLS-bound. | AS xác thực Client lúc cấp nhưng bearer token vẫn có thể bị dùng lại. | Triển khai token binding riêng tại AS/RS. |
| Chỉ giới hạn `exp` dài mà không có revocation/caching policy. | Cửa sổ replay quá lớn nếu token lộ. | TTL thích hợp, thu hồi và giám sát. |
| Cho phép khi replay store/AS lỗi. | Fail open dưới sự cố hạ tầng, tăng rủi ro replay. | Không cấp quyền nếu thiếu bằng chứng cần thiết. |
| Cho rằng DPoP tự ngăn thanh toán trùng. | Request hợp lệ với proof mới vẫn tạo side effect lặp. | Idempotency ở tầng nghiệp vụ. |
| Log toàn bộ token/proof để điều tra. | Chính telemetry tạo nguồn replay mới. | Redact và dùng audit reference an toàn. |

## 18. Checklist thiết kế và câu hỏi tự kiểm tra

Trước khi đưa bảo vệ replay lên production, cần rà soát:

1. **Có threat model rõ:** attacker chỉ lấy token, lấy cả proof hay có khả năng dùng private key/Client?
2. **Bearer token được bảo vệ trên toàn đường đi:** HTTPS/mTLS ở chặng cần thiết, không rò qua log, URL, proxy và cache.
3. **AS cấp token đúng phạm vi:** scope tối thiểu, audience hẹp, TTL và revocation policy phù hợp.
4. **RS xác minh trạng thái đáng tin:** opaque token qua introspection hoặc nguồn có thẩm quyền tương đương; kiểm `active`, audience, scope, hạn và quyền đối tượng.
5. **Sender binding được thực thi tại điểm nhận token** nếu dùng mTLS-bound access token hoặc DPoP; không chỉ bật ở token endpoint.
6. **DPoP proof được kiểm đầy đủ:** thuật toán/chữ ký, `typ`, `jwk`, `jti`, `htm`, `htu`, `iat`, `ath`, nonce nếu được yêu cầu và `cnf.jkt`.
7. **Replay store đúng tính nhất quán:** reserve nguyên tử, TTL phủ cửa sổ proof hợp lệ, ràng buộc key/issuer/RS, xử lý multi-node và outage theo fail-closed.
8. **Gateway và backend có trust boundary:** không tin header chứng chỉ/danh tính do Client gửi, không bỏ kiểm vì rewrite URL.
9. **Refresh/code/Client assertion có cơ chế chống dùng lại riêng:** PKCE + code single-use, refresh rotation/sender-constraining, assertion `jti` theo policy.
10. **Nghiệp vụ có idempotency riêng** cho các thao tác ghi quan trọng; không lấy DPoP proof làm idempotency key.
11. **Kiểm thử full-path và fault injection**: token bị lộ, proof trùng, key mismatch, URI/method mismatch, cache, revocation, concurrency và mất store.
12. **Có ứng cứu và observability an toàn**: correlation, metric replay, thu hồi token/grant/khóa khi cần, không lộ credential vào log.

### Câu hỏi tự kiểm tra

**1. Opaque token còn `active: true` có chứng minh request hiện tại do Client được cấp token gửi không?**  
Không. Introspection xác nhận trạng thái token, không tự xác minh bên nắm bearer credential. Người có token bị đánh cắp có thể nhận cùng kết quả.

**2. Vì sao JWT access token có `jti` chưa đủ chống replay?**  
Vì cùng JWT vẫn có thể được dùng nhiều lần trong thời hạn. `jti` trong access token thường là ID của token, **khác `jti` của proof DPoP riêng từng request**.

**3. Khi dùng DPoP, attacker có access token nhưng không có private key tương ứng có thể tự tạo proof mới hợp lệ không?**  
Không, nếu RS kiểm đúng ràng buộc `cnf.jkt`. Proof ký bằng khóa khác sẽ không khớp access token được AS ràng buộc.

**4. Tại sao cần chống dùng lại `jti` trong DPoP?**  
Vì attacker có thể sao chép **nguyên proof** cùng token/HTTP method/URI. Chữ ký và `ath` vẫn đúng khi phát lại nguyên gói; replay store/nonce/freshness bảo vệ tình huống đó.

**5. DPoP có thể thay hoàn toàn introspection đối với opaque token không?**  
Không. DPoP chứng minh sở hữu khóa và ràng buộc request; introspection/nguồn AS đáng tin xác định token có active, đúng audience/scope/hạn hay không.

**6. Nếu một request thanh toán hợp lệ được retry với proof DPoP mới, hệ thống có tự chống thanh toán hai lần không?**  
Không. Cần idempotency và transaction/unique business constraint ở API.

## 19. Ghi nhớ

- **Replay attack** là việc sử dụng lại credential/thông điệp đã lấy được; **opaque token không tự chống replay** dù khó đoán và không đọc được claims.
- **Bearer token có thể dùng nhiều lần hợp lệ**, nên không xử lý replay bằng cách coi mọi lần xuất hiện thứ hai của access token là tấn công.
- **Introspection RFC 7662** kiểm trạng thái token nhưng **không chứng minh danh tính người đang trình bearer token**. Scope, audience, TTL và revocation giúp giới hạn rủi ro, không thay sender binding.
- **mTLS-bound access token (RFC 8705)** yêu cầu bên nhận kiểm chứng chỉ Client khớp ràng buộc của token.
- **DPoP (RFC 9449)** dùng proof JWT theo từng request, ràng buộc `htm`, `htu`, `ath`, `iat`, `jti`, nonce khi áp dụng và public key thumbprint của token; phải chống replay proof **nguyên tử** trên các node.
- **Authorization code, refresh token, client assertion** có quy tắc dùng một lần/rotation/replay riêng, không đồng nhất với bearer access token.
- **Chống replay OAuth khác idempotency nghiệp vụ**; cần cả hai khi thao tác API có thể gây side effect.
- **Mọi điểm xác minh phải fail closed**, bảo vệ cache và đường gateway/backend, giám sát/thu hồi theo cửa sổ rủi ro thực tế.

### Tài liệu tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
