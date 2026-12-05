# Kiểm tra binding: xác minh token gắn với khóa hoặc chứng chỉ trong OAuth 2.0

Một **opaque access token** được cấp cho client để truy cập API. Token còn hạn, introspection trả `active: true`, đúng `audience` và đủ `scope`. Nếu một kẻ tấn công **sao chép được chuỗi token**, họ có thể trình nó tới Resource Server (RS) như người dùng hợp lệ hay không?

Với **Bearer token thuần túy**, việc sở hữu chuỗi token thường đủ để bên nhận thử sử dụng nó trong phạm vi quyền còn hiệu lực. **Token binding** theo nghĩa bảo mật hiện đại của OAuth — thường được gọi là **sender-constraining** — bổ sung một yêu cầu: **bên trình access token còn phải chứng minh đang sở hữu khóa/chứng chỉ được token ràng buộc**. Nhờ đó, một bản sao chuỗi token đứng riêng có thể không dùng được.

Bài **“Kiểm tra binding”** thuộc chương **Token binding** giải thích cách RS kiểm tra sự ràng buộc này trong hệ thống OAuth 2.0 sử dụng **opaque access token**, với hai cơ chế tiêu biểu:

- **mTLS certificate-bound access token (RFC 8705)**: token được gắn với dấu vân tay chứng chỉ X.509 của client.
- **DPoP — Demonstrating Proof of Possession (RFC 9449)**: token được gắn với khóa công khai và mỗi request có một JWT proof do khóa riêng tương ứng ký.

Cả hai cơ chế đều phải kết hợp với **Token Introspection (RFC 7662)**, kiểm tra `active`, `aud`, `scope`, thời hạn, thu hồi, phân quyền tài nguyên và các biện pháp chống replay. **Binding không thay thế authorization**.

> **Nguyên tắc:** Một token được đánh dấu active chỉ cho biết AS đang công nhận hiệu lực token theo ngữ cảnh. Nếu token là sender-constrained, Resource Server phải **kiểm tra bằng chứng sở hữu khóa/chứng chỉ trên chính request đang xử lý**. Thiếu hoặc sai bằng chứng thì **từ chối**, dù mọi thuộc tính khác của token đều đúng.

## 1. Ba khái niệm phải tách biệt

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Token validity** | Token có được AS công nhận, còn hạn và chưa bị thu hồi không? | Introspection `active: true` |
| **Token binding / sender constraint** | Request có đến từ bên đang sở hữu khóa/chứng chỉ mà token đã được gắn vào không? | `cnf.jkt` hoặc `cnf["x5t#S256"]` |
| **Resource authorization** | Bên đó có được thực hiện hành động trên tài nguyên cụ thể không? | `orders.read` và quyền đọc `ord-123` đúng tenant |

Ba điều kiện này cùng cần được thỏa mãn.

```text
ALLOW protected request
  = trusted token validity
  AND expected audience
  AND required scope
  AND valid sender binding proof (nếu token yêu cầu)
  AND subject/client/resource-level permission
```

**Lưu ý về thuật ngữ:** “Token binding” đôi khi còn chỉ cơ chế **Token Binding Protocol** lịch sử ở lớp TLS/HTTP. Trong bài này, “kiểm tra binding” được dùng theo nghĩa **sender-constrained OAuth access token qua DPoP hoặc mTLS**. Không đồng nhất các giao thức hoặc giả định trình duyệt hiện đại mặc nhiên hỗ trợ một extension TLS Token Binding cũ.

### 1.1. Bearer token và sender-constrained token

| Tiêu chí | Bearer access token | Sender-constrained access token |
| --- | --- | --- |
| Điều kiện trình token | Có chuỗi token hợp lệ theo chính sách | Có token **và** chứng minh sở hữu khóa/chứng chỉ đã bind |
| Nếu chỉ lộ chuỗi token | Có thể bị replay | Thường không đủ để trình hợp lệ |
| Nếu kẻ tấn công kiểm soát khóa hoặc runtime | Vẫn rủi ro | **Vẫn rủi ro** |
| RS cần metadata binding | Không bắt buộc theo mô hình Bearer | Có, hoặc một ràng buộc tin cậy tương đương |
| Phòng replay từng proof | Không có proof riêng | DPoP cần chống replay proof; mTLS dựa trên TLS proof-of-possession |
| Phụ thuộc hạ tầng | Token validation, AS/RS policy | Thêm TLS/client cert hoặc DPoP cryptographic verifier |

**Sender constraint không mã hóa nội dung token** và không tự giới hạn scope. Nó giúp ngăn **người chỉ có bản sao chuỗi token** sử dụng credential ngoài nơi giữ khóa hợp lệ.

### 1.2. Vì sao opaque token vẫn cần binding?

Opaque chỉ nói rằng RS **không tự đọc claims từ chuỗi token**. Nếu đó là Bearer access token, bản thân token vẫn là một bí mật cần bảo vệ.

```text
Token T = opq_8k1... (opaque)

Attacker sao chép T
    |
    +-- T là Bearer:
    |     Có thể thử T tại RS trong thời hạn/quyền T còn hợp lệ
    |
    +-- T bind DPoP key K:
    |     Phải có proof mới do private key K ký đúng request
    |
    +-- T bind mTLS certificate C:
          Phải chứng minh nắm private key của C qua TLS hợp lệ
```

Với token bị ràng buộc, **AS và RS phải thống nhất binding ở thời điểm cấp và thời điểm sử dụng**. Chỉ đặt một nhãn “DPoP enabled” ở client mà AS không bind token, hoặc RS không verify proof, **không tạo sender constraint thực sự**.

## 2. Kiến trúc end-to-end

Một luồng tổng quát:

```mermaid
flowchart LR
    C["Client<br/>giữ private key K"] -->|"Xin token + chứng minh khóa"| AS["Authorization Server"]
    AS -->|"Opaque token T<br/>metadata bind K"| C
    C -->|"T + proof / TLS cert"| RS["Resource Server"]
    RS -->|"Introspect T"| AS
    AS -->|"active, aud, scope, cnf..."| RS
    RS --> V{"Token hợp lệ<br/>AND binding đúng<br/>AND quyền đủ?"}
    V -->|Có| A["Cho phép request"]
    V -->|Không| D["Từ chối"]
```

Trách nhiệm chia ra:

1. **AS** xác thực hoặc xác minh bằng chứng khóa của client khi phát hành token, rồi ghi metadata binding vào trạng thái token.
2. **Client** giữ private key phù hợp và tạo proof (DPoP) hoặc tham gia handshake mTLS.
3. **RS** nhận access token, lấy metadata có thẩm quyền, kiểm tra binding trên **request hiện tại** và phân quyền API.
4. **Gateway/reverse proxy** phải bảo vệ thông tin kết nối TLS hoặc external request URI nếu RS đứng sau proxy.
5. **Token cache** phải giữ đủ metadata binding nhưng không được làm mất yêu cầu kiểm tra proof mỗi request.

### 2.1. Binding metadata đến từ đâu?

Với opaque token, RS không nên cố parse:

```text
opq_9Q2m... -> tự suy ra private key, thumbprint, scope?  // SAI
```

Một ví dụ metadata đáng tin qua introspection:

```json
{
  "active": true,
  "client_id": "reporting-service",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "jkt": "THUMBPRINT_OF_CLIENT_PUBLIC_JWK"
  }
}
```

Trường **`cnf` (confirmation)** chứa thông tin giúp RS xác định khóa/chứng chỉ mà token được gắn vào theo profile AS–RS. Ví dụ `jkt` của DPoP và `x5t#S256` của mTLS được giải thích ở các phần sau.

**Quan trọng:** RFC 7662 không bắt buộc mọi introspection response phải có `cnf`. Nếu API **yêu cầu sender constraint** nhưng metadata không cung cấp binding đáng tin tương ứng, RS phải **không cấp quyền**, thay vì tự suy đoán token là Bearer hợp lệ.

## 3. Kiểm tra binding bằng DPoP (RFC 9449)

**DPoP** sử dụng một cặp khóa bất đối xứng do client kiểm soát:

- **Private key**: client giữ; dùng ký DPoP proof JWT.
- **Public key**: xuất hiện trong protected header của proof ở dạng JWK công khai.
- **JWK thumbprint**: định danh khóa được AS gắn vào access token, thường được biểu diễn bằng `cnf.jkt`.

Khi client gọi RS, nó gửi **access token** cùng **DPoP proof** được tạo cho request đó.

### 3.1. Sơ đồ DPoP

```mermaid
sequenceDiagram
    autonumber
    participant C as Client giữ key K
    participant AS as Authorization Server
    participant RS as Orders API
    C->>AS: Token request + DPoP proof được ký bằng K
    AS->>AS: Verify proof, gắn thumbprint của K vào token
    AS-->>C: Opaque access token T, token_type=DPoP
    C->>C: Tạo proof mới cho GET /orders/123
    C->>RS: Authorization: DPoP T + DPoP: proof
    RS->>AS: Introspect T qua kênh tin cậy
    AS-->>RS: active=true, aud/scope/exp, cnf.jkt
    RS->>RS: Verify proof chữ ký, jkt, htm/htu/iat/jti/ath
    RS->>RS: Kiểm tra audience, scope và quyền order
    RS-->>C: 200 hoặc lỗi
```

DPoP token được trình tới RS bằng **authentication scheme `DPoP`** theo RFC 9449. Đừng tự đổi token sender-constrained thành header Bearer chỉ vì backend cũ chỉ hiểu Bearer.

### 3.2. Ví dụ request DPoP tới Resource Server

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: DPoP opq_H7m3...opaque-access-token...
DPoP: eyJ0eXAiOiJkcG9wK2p3dCIsImFsZyI6...EXAMPLE_PROOF...
```

Header `DPoP` chứa **JWT proof**; đây là ví dụ rút gọn, không phải JWT hợp lệ để đưa vào production.

Một **DPoP proof JWT** có header minh họa:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_X_BASE64URL",
    "y": "PUBLIC_Y_BASE64URL"
  }
}
```

Các giá trị `x`/`y` là placeholder; không phải điểm elliptic curve hợp lệ. **Header chỉ mang public JWK**, tuyệt đối không chứa private key. Thuật toán phải là thuật toán ký bất đối xứng được profile cho phép; verifier không tin `alg` tự khai nếu không nằm trong allowlist.

Payload proof:

```json
{
  "jti": "unique-random-proof-id",
  "htm": "GET",
  "htu": "https://api.orders.example/v1/orders/ord-123",
  "iat": 1893455700,
  "ath": "BASE64URL_SHA256_ACCESS_TOKEN"
}
```

Các claims quan trọng:

| Claim | Vai trò | Bên nhận phải kiểm tra |
| --- | --- | --- |
| **`jti`** | Định danh duy nhất của proof | Chống dùng lại proof trong cửa sổ chấp nhận |
| **`htm`** | HTTP method | Phải khớp method request thực, ví dụ `GET` |
| **`htu`** | URI đích | Phải khớp URI HTTP request theo quy tắc RFC 9449, bỏ query và fragment |
| **`iat`** | Thời điểm tạo proof | Phải thuộc khoảng thời gian cho phép và không quá xa tương lai/quá cũ |
| **`ath`** | Hash của access token đang trình | Phải khớp token request hiện tại, bắt buộc với RS request sử dụng access token theo RFC 9449 |
| **`nonce`** | Giá trị challenge của AS/RS khi yêu cầu | Phải hợp lệ và đến từ đúng server/context |
| **Protected header `jwk`** | Public key của proof | Chữ ký phải verify, JWK phải hợp lệ và match binding |

`htm`/`htu` bảo vệ request đích; `ath` buộc proof với access token cụ thể; `jti`/`iat` và nonce hỗ trợ chống replay. **Không một trường riêng lẻ nào đủ để xác minh DPoP**.

## 4. Kiểm tra thumbprint DPoP: `cnf.jkt`

Một response introspection cho token DPoP-bound có thể có:

```json
{
  "active": true,
  "token_type": "DPoP",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "jkt": "B64URL_SHA256_CANONICAL_PUBLIC_JWK"
  }
}
```

Ý nghĩa:

1. AS đã gắn access token vào **một khóa công khai**.
2. RS lấy public JWK từ **DPoP proof đã verify**.
3. RS tính **JWK thumbprint** theo **RFC 7638** — không phải hash tùy ý của chuỗi JSON bất kỳ.
4. RS so sánh thumbprint vừa tính với `cnf.jkt` đến từ introspection đáng tin.
5. Nếu khác, **từ chối** dù chữ ký proof tự nó hợp lệ.

### 4.1. Một proof ký đúng vẫn có thể sai binding

Giả sử token T được AS cấp gắn với khóa A:

```text
T.cnf.jkt = thumbprint(publicKeyA)
```

Attacker đánh cắp T và tạo proof bằng khóa B do attacker sở hữu:

```text
proof.signatureValidWith(publicKeyB) = true
thumbprint(publicKeyB) != T.cnf.jkt
```

**Kết luận: DENY.** Chữ ký đúng bằng một khóa bất kỳ **không chứng minh đó là khóa được gắn vào token**.

### 4.2. `jkt` không phải bí mật

JWK thumbprint là **giá trị so khớp** được dẫn xuất từ public key. Nó không thay thế private key và không thể tự dùng làm proof. Một request gửi:

```http
X-Key-Thumbprint: B64URL_SHA256_CANONICAL_PUBLIC_JWK
```

không đủ chứng minh sở hữu key. Chỉ được chấp nhận khi có proof thực sự được ký hợp lệ và các checks khác.

### 4.3. `cnf` thiếu hoặc sai kiểu

Khi API yêu cầu DPoP-bound token:

| Metadata introspection | Hành vi phù hợp |
| --- | --- |
| `cnf.jkt` là thumbprint hợp lệ, proof tương ứng | Tiếp tục các điều kiện khác |
| Không có `cnf` | Không cấp quyền nếu không có binding tin cậy tương đương |
| `cnf.jkt` là `null` hoặc object | Không cấp quyền; schema lỗi |
| `cnf.jkt` là string nhưng khác proof key | Từ chối |
| Chỉ có `cnf["x5t#S256"]` nhưng route đòi DPoP | Không tự thay mTLS binding cho DPoP |
| `active: false` dù `cnf` đúng | Từ chối |
| `active: true` nhưng audience sai | Từ chối |

Một token Bearer hợp lệ theo profile khác **không được nâng cấp thành DPoP-bound token** chỉ bằng cách client tự gửi DPoP proof không có binding phía AS.

## 5. Các bước kiểm tra DPoP tại Resource Server

Một trình kiểm tra nghiêm ngặt nên chia việc thành các bước rõ:

1. **Trích xuất đúng một access token** từ header Authorization theo scheme mà endpoint hỗ trợ.
2. **Lấy DPoP proof** và parse JWT có giới hạn kích thước/độ sâu/kiểu JSON.
3. **Kiểm tra header proof**: `typ=dpop+jwt` theo profile, public `jwk` hợp lệ và thuật toán bất đối xứng được allowlist.
4. **Verify chữ ký** bằng public JWK trong proof, **không** tải key từ URI do proof tùy ý trỏ tới.
5. **Kiểm tra `htm`** khớp method request thực.
6. **Kiểm tra `htu`** khớp effective target URI theo RFC 9449, bỏ query/fragment và dùng đúng external URI sau proxy.
7. **Kiểm tra `iat`**, nonce khi áp dụng, và replay `jti` trong khoảng thời gian cho phép.
8. **Tính `ath`** từ access token đúng request, rồi so khớp giá trị hash trong proof.
9. **Introspect opaque token** với AS tin cậy, xác thực caller và kiểm tra `active` cùng metadata bắt buộc.
10. **Đối chiếu `cnf.jkt`** với thumbprint của public JWK đã verify.
11. **Kiểm tra audience, scope, hạn dùng, trạng thái thu hồi và object/tenant authorization**.
12. **Chỉ ALLOW** khi tất cả điều kiện đều thỏa.

Thứ tự triển khai có thể tối ưu để tránh làm RS gọi AS tốn kém cho proof rõ ràng sai, nhưng **không được bỏ bất kỳ kiểm tra bắt buộc nào**. Khi proof chưa verify, không sử dụng claim `jti`, `htu` hay khóa công khai làm nguồn dữ liệu tin cậy để cấp quyền.

### 5.1. `ath` được tính như thế nào?

Ý tưởng:

```text
ath = BASE64URL_NO_PADDING(
          SHA256(ASCII(access_token_string))
      )
```

Đó là **hash của chính chuỗi access token**, không phải hash của `Authorization` header toàn bộ, không phải hash của JWT proof và không phải hash của claims sau introspection.

Ví dụ:

```text
Authorization token = opq_H7m3...
DPoP proof ath        = hash(opq_H7m3...)

Nếu attacker đổi token sang opq_Z9...
nhưng giữ nguyên DPoP proof:
    computed ath != proof.ath
    => DENY
```

`ath` ngăn một proof được tạo cho token A bị tái sử dụng với token B, nhưng **không thay thế** `jti` replay detection và token-key binding.

### 5.2. Kiểm tra `htu`: reverse proxy là điểm dễ sai

Request ngoài Internet:

```http
GET https://api.orders.example/v1/orders/ord-123?view=compact
```

Sau gateway, backend có thể thấy:

```http
GET http://orders-service.internal:8080/v1/orders/ord-123?view=compact
```

Nếu backend dùng **URI nội bộ** để so `htu` trong khi proof được ký cho **URI bên ngoài**, nó có thể từ chối nhầm. Nguy hiểm hơn, nếu backend tin `X-Forwarded-Host` hoặc `X-Forwarded-Proto` do client tự cung cấp, attacker có thể khiến RS kiểm tra nhầm URI.

Cách làm đúng:

- Xác định **external effective URI** từ route/trust configuration và thông tin gateway **đã được xác thực**.
- Gateway xóa/ghi đè forwarded headers do client không tin cậy gửi.
- Theo quy tắc RFC 9449, `htu` không gồm query và fragment; vẫn phải so chính xác method, scheme, host, port/path theo chuẩn/profile.
- Không dùng so khớp `startsWith` hoặc bỏ qua path tùy tiện.
- Nếu API rewrite path, phải thống nhất **đường chuẩn mà proof được tạo và kiểm tra**.

**Sai**:

```javascript
const allowed = proof.htu.startsWith("https://api.orders.example");
```

`https://api.orders.example.attacker.test` không phải cùng host. Dùng thư viện/validator DPoP phù hợp RFC thay vì tự nối chuỗi URI.

### 5.3. Kiểm tra thời gian

Proof có `iat` quá cũ hoặc quá xa tương lai phải bị từ chối theo cửa sổ thời gian được RS quy định và được giới hạn hợp lý.

```text
now = trustedUnixSeconds()
proofIat = verifiedProof.iat

if proofIat outside configuredProofAcceptanceWindow:
    DENY
```

**Không nhầm `iat` của DPoP proof với `exp` của access token**. Proof có thể chỉ hợp lệ trong vài giây/phút theo policy trong khi token sống lâu hơn. Đồng hồ RS cần đồng bộ và chỉ có clock skew allowance hữu hạn.

### 5.4. `jti` và replay cache

DPoP proof có thể bị sao chép **nguyên văn** rồi phát lại. Chữ ký vẫn hợp lệ, `ath` vẫn khớp, `htm` và `htu` vẫn đúng nếu request lặp ở cùng endpoint. Vì vậy cần cơ chế phát hiện proof đã được sử dụng.

Một cache key tham khảo:

```text
replayKey = trustedIssuerOrResourceContext
          + verifiedProofKeyThumbprint
          + verifiedProofJti
```

Chi tiết khóa/cache do RS thiết kế để bảo đảm đúng ngữ cảnh RFC; nó không được dựa vào `jti` **chưa xác minh** hay để các issuer/client khác nhau gây collision.

Cần:

- Ghi nhận proof đã dùng **một cách nguyên tử**.
- Đặt TTL đủ che phủ **cửa sổ chấp nhận proof**, không cache vô hạn.
- Phối hợp các replica/region nếu muốn ngăn replay chéo node.
- Áp giới hạn kích thước và rate limit để attacker không làm đầy cache bằng proof ngẫu nhiên.
- Không cho kết quả cache miss ở replica khác trở thành cách bypass.
- Phân biệt retry client vô tình gửi lại proof với kẻ cố replay; dù lý do nào, proof lặp ngoài chính sách phải bị từ chối.

Một access token DPoP có thể được dùng qua nhiều request, **nhưng mỗi request cần một proof hợp lệ riêng**; token không phải single-use.

## 6. DPoP nonce: thêm freshness khi server yêu cầu

AS hoặc RS có thể yêu cầu client gửi một **nonce** do server cấp trong proof để ràng buộc proof với challenge mới và hỗ trợ các tình huống chống replay/clock skew.

Sơ đồ minh họa:

```mermaid
sequenceDiagram
    autonumber
    participant C as DPoP Client
    participant RS as Resource Server
    C->>RS: Request với token + proof chưa có nonce phù hợp
    RS-->>C: Challenge yêu cầu nonce + DPoP-Nonce header
    C->>C: Tạo proof MỚI có nonce được cấp
    C->>RS: Gửi lại request theo retry policy an toàn
    RS->>RS: Verify nonce + chữ ký + jti + htm/htu/ath
    RS-->>C: Đáp ứng nếu đủ token validity và authorization
```

RS phải:

- Xác minh nonce được phát bởi **đúng server/ngữ cảnh** và còn trong hạn.
- Không chấp nhận nonce tự chế từ client.
- Tiếp tục kiểm tra `jti`/`iat` và binding, không dùng nonce thay các bước đó.
- Phân biệt nonce từ **AS** với nonce của **RS**; không mặc định hai bên chia sẻ ngữ cảnh.
- Không buộc client retry vô hạn hoặc tự phát lại thao tác nghiệp vụ có side effect.

**Nonce không biến request đã có tác động nghiệp vụ thành idempotent.** Khi retry POST thanh toán hoặc ghi dữ liệu, cần quy định an toàn riêng, ví dụ idempotency key.

## 7. Kiểm tra binding bằng mTLS (RFC 8705)

**Mutual TLS (mTLS)** cho phép client và server xác thực nhau tại lớp TLS. **Certificate-bound access token** theo RFC 8705 gắn access token vào **chứng chỉ client**. RS cần kiểm tra rằng client đang trình token cũng chứng minh được quyền sở hữu **private key của chứng chỉ đã gắn**.

### 7.1. Luồng tổng quát

```mermaid
sequenceDiagram
    autonumber
    participant C as Client với cert C1 + private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Token request qua mTLS với cert C1
    AS->>AS: Xác thực/nhận cert C1 và bind token với thumbprint
    AS-->>C: Opaque access token T
    C->>RS: Bearer token T qua TLS với cert C1
    RS->>AS: Introspect token T
    AS-->>RS: active=true + cnf.x5t#S256
    RS->>RS: Verify TLS client cert + thumbprint binding
    RS->>RS: Kiểm tra audience, scope và quyền tài nguyên
    RS-->>C: 200 hoặc lỗi
```

Trong mô hình này, HTTP header có thể vẫn dùng:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_M9q2...opaque-access-token...
```

**Điều kiện bổ sung nằm ở mTLS channel và token confirmation**, không phải vì scheme Bearer tự có tính proof-of-possession. Khác với DPoP, mTLS không yêu cầu client gửi DPoP proof JWT riêng cho mỗi HTTP request.

### 7.2. Metadata `cnf["x5t#S256"]`

Introspection response có thể trả:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "reporting-service",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "B64URL_SHA256_DER_LEAF_CERTIFICATE"
  }
}
```

`x5t#S256` là **SHA-256 thumbprint của DER-encoded X.509 certificate**, mã hóa Base64URL theo định dạng của profile, không kèm padding.

Khái niệm:

```text
certificateThumbprint =
    BASE64URL_NO_PADDING(
        SHA256(DER_ENCODING(peerLeafCertificate))
    )

if constantTimeCompare(
    certificateThumbprint,
    introspection.cnf["x5t#S256"]
):
    continue validation
else:
    DENY
```

So khớp thumbprint **khác** với so sánh tên tổ chức, Subject DN, CN hoặc SAN. Hai certificate có thể cùng Subject nhưng có thumbprint khác.

### 7.3. Những điều RS cần kiểm tra đồng thời

1. Kết nối TLS phù hợp chính sách; **client certificate thực sự được handshake xác thực**, không phải chuỗi PEM do caller gửi trong một header tùy ý.
2. Chứng chỉ được phép theo trust policy của kênh TLS; chain, thời hạn, key usage và những ràng buộc phù hợp.
3. **Thumbprint leaf certificate đang được sử dụng** khớp `cnf["x5t#S256"]` từ metadata token đáng tin.
4. Token `active: true`, đúng audience, scope, hạn và các giới hạn khác.
5. Request được phép đọc/ghi tài nguyên cụ thể theo principal/tenant policy.

**Chỉ xác thực được một chứng chỉ client hợp lệ chưa đủ.** Token có thể được cấp cho certificate A nhưng request dùng certificate B; cả hai đều do một CA tin cậy cấp, song binding **vẫn sai**.

### 7.4. Phân biệt mTLS client authentication với token binding

Hai khái niệm gần nhau nhưng không giống nhau:

- **mTLS client authentication tới AS**: chứng minh danh tính OAuth client khi gọi token/introspection endpoint.
- **Certificate-bound access token tại RS**: token phải được trình qua một kênh mà client chứng minh giữ private key của **đúng chứng chỉ token được bind**.

Một client có thể dùng mTLS để xác thực với AS mà **không mặc định** mọi access token nó nhận đều certificate-bound trong mọi profile. Ngược lại, một token bị certificate-bound đòi RS kiểm tra binding ngay cả khi AS đã xác thực client lúc phát hành.

**“AS đã xác thực bằng mTLS” không thay thế “RS phải kiểm tra cert binding lúc dùng token”.**

## 8. mTLS khi Resource Server đứng sau reverse proxy

Một kiến trúc phổ biến:

```text
Client --mTLS--> Gateway / TLS Terminator
                        |
                        +--HTTPS/mTLS nội bộ--> Orders Service
```

Backend Orders có thể **không trực tiếp nhìn thấy** client certificate trong handshake bên ngoài, vì TLS đã được terminate tại gateway.

Có hai cách kiến trúc hợp lệ, tùy mức tin cậy:

### 8.1. Gateway thực thi binding và RS tin kết quả đã xác thực

Gateway:

1. Xác minh mTLS handshake và client certificate.
2. Introspect token, kiểm tra `cnf["x5t#S256"]`.
3. Kiểm tra audience/scope theo route hoặc truyền token/context đến RS đúng policy.
4. Gửi **identity/authorization context được bảo vệ** xuống backend qua đường đã xác thực.
5. Chặn đường bypass trực tiếp tới backend.

Backend chỉ được tin quyết định từ gateway khi **kênh và danh tính gateway được xác thực**, policy rõ và header giả từ Internet đã bị loại bỏ.

### 8.2. Backend kiểm tra binding dựa vào thông tin certificate đã được gateway xác minh

Nếu backend cần tự kiểm tra thumbprint, gateway có thể cung cấp **thông tin chứng chỉ client đã được xác minh** qua một cơ chế nội bộ tin cậy.

**Sai**:

```http
X-Client-Cert-Thumbprint: attacker-chosen-value
X-mTLS-Verified: true
```

Một client bất kỳ có thể tự điền header như vậy nếu gateway không chặn. Backend **không được tin** các header chỉ vì tên có chữ “Verified”.

Yêu cầu:

- Gateway **xóa/ghi đè** header certificate/identity từ phía client.
- Bảo vệ gateway→backend bằng **mTLS/service identity**, signed context hoặc cơ chế tương đương đã được kiểm soát.
- Backend không thể được gọi trực tiếp bằng request né gateway.
- Chuyển tiếp đúng **client leaf certificate fingerprint**, không nhầm với certificate của gateway dùng để gọi backend.
- Có cơ chế cập nhật chính sách và audit khi gateway thay cấu hình trust.

### 8.3. Đừng nhầm hai kết nối TLS

```text
Connection A: Client -> Gateway
  peer certificate = Client C1

Connection B: Gateway -> Backend
  peer certificate = Gateway G1
```

Nếu backend lấy peer certificate của **Connection B** rồi so `cnf["x5t#S256"]` của token bind với **C1**, kết quả sẽ sai. Cần rõ RS nào kiểm tra binding và nguồn chứng chỉ được tin cậy.

## 9. DPoP và mTLS không được thay thế tùy tiện

| Thuộc tính | DPoP | mTLS certificate-bound token |
| --- | --- | --- |
| Bằng chứng người trình | JWT proof ký cho HTTP request | TLS proof-of-possession của certificate private key |
| Binding metadata điển hình | `cnf.jkt` | `cnf["x5t#S256"]` |
| Token trình tới RS | `Authorization: DPoP ...` | Thường là `Authorization: Bearer ...` qua mTLS |
| Bảo vệ replay | `jti`, `iat`, `htm`/`htu`/`ath`, nonce khi áp dụng | TLS channel/certificate binding; token có thể dùng lại trên nhiều request hợp lệ |
| Khóa/chứng chỉ | JWK public/private key do client giữ | X.509 certificate và private key |
| Tác động proxy | Phải xác định external URI đúng | Phải bảo toàn verified client-certificate context |
| Browser SPA | Có thể triển khai với Web Crypto nhưng vẫn chịu rủi ro XSS | Thường khó triển khai trực tiếp ở JavaScript SPA |
| Khi client đổi khóa | Có thể cần cấp token mới bind key mới | Có thể cần cấp token mới bind certificate mới |
| Nếu attacker có private key | Vẫn có rủi ro | Vẫn có rủi ro |

Một hệ thống có thể hỗ trợ cả hai loại token, nhưng **RS phải xác định loại binding mà AS thực sự cấp** và tuân theo profile tương ứng. Không chấp nhận DPoP proof như bằng chứng thay cho cert mTLS hoặc ngược lại, trừ khi AS và RS triển khai rõ một profile mới được bảo mật tương đương và kiểm thử đầy đủ.

### 9.1. Khi introspection trả nhiều confirmation methods

Nếu AS trả metadata có nhiều field hoặc một extension riêng, RS không được đoán “chỉ cần một trong hai đúng”. Cần **hợp đồng chính xác** giữa AS–RS:

- Token bắt buộc dùng **DPoP**, **mTLS**, hay cả hai?
- Nếu cả hai, policy là **AND** hay một phép chuyển đổi được AS cho phép?
- Trường `cnf` nào là nguồn thẩm quyền?
- Metadata thiếu/sai kiểu được xử lý thế nào?
- Có rủi ro downgrade về Bearer không?

Mặc định an toàn cho API yêu cầu sender constraint là **không chấp nhận token khi không chứng minh được binding đã cấp**.

## 10. Không để binding bị downgrade thành Bearer

Một lỗi nguy hiểm:

```text
1. AS phát hành token DPoP-bound T.
2. Client gọi RS nhưng thiếu DPoP proof.
3. RS thấy thiếu proof -> "fallback" kiểm tra active/scope.
4. RS cho phép như Bearer token bình thường.
```

Bước 3–4 làm mất toàn bộ lợi ích sender constraint.

**Đúng**:

```text
Token T được AS đánh dấu DPoP-bound
AND request không có DPoP proof hợp lệ
    => DENY
```

Điều tương tự với mTLS:

```text
T.cnf["x5t#S256"] = fingerprint(C1)
Request không có verified client certificate
    => DENY
```

Không thêm cấu hình kiểu `skipProofOnError=true` trong production để “tăng availability”. Việc bypass binding khi verifier lỗi là **fail open**, có thể cho attacker chỉ giữ chuỗi token truy cập.

### 10.1. Phải phân biệt API công khai và API bắt buộc binding

Một route public không yêu cầu token có thể được truy cập theo policy công khai; không nên bắt mọi request đến mọi endpoint đều có DPoP/mTLS. Nhưng nếu route bảo vệ yêu cầu token sender-constrained, **không được chuyển sang một đường public do lỗi parsing/proof**.

Định nghĩa policy theo route/resource, không theo ý muốn của client:

```yaml
routes:
  /orders:
    required_audience: https://api.orders.example
    required_scope: orders.read
    token_profile: dpop-bound
    require_binding: true
  /health:
    public: true
```

Đây là **cấu hình ví dụ**, không phải chuẩn OAuth hay schema của gateway cụ thể.

## 11. Kiểm tra binding trong mô hình opaque introspection

Một Resource Server có thể cần thực hiện:

```mermaid
flowchart TD
    A["Protected request"] --> B{"Có token đúng profile?"}
    B -->|Không| X["DENY"]
    B -->|Có| C["Lấy introspection metadata đáng tin"]
    C --> D{"active === true?"}
    D -->|Không| X
    D -->|Có| E{"Có binding metadata đúng policy?"}
    E -->|Không| X
    E -->|Có| F{"Proof/certificate đúng khóa đã bind?"}
    F -->|Không| X
    F -->|Có| G{"Freshness + replay checks PASS?"}
    G -->|Không| X
    G -->|Có| H{"aud + scope + exp hợp lệ?"}
    H -->|Không| X
    H -->|Có| I{"Được phép thao tác trên object/tenant?"}
    I -->|Không| X
    I -->|Có| J["ALLOW"]
```

**Không nhầm** introspection caller authentication với token holder proof:

- RS tự xác thực **với AS** để được gọi introspection.
- Client trình token phải xác minh **với RS** bằng DPoP hoặc mTLS theo binding.
- AS trả metadata `cnf`; RS phải kiểm tra nó với **bằng chứng request**, không phải với chứng chỉ của chính RS khi gọi AS.

### 11.1. Ví dụ DPoP introspection

```json
{
  "active": true,
  "token_type": "DPoP",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "aud": ["https://api.orders.example"],
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "jkt": "B64URL_JWK_THUMBPRINT_A"
  }
}
```

Orders API vẫn phải kiểm tra:

- Token `active: true` và đúng loại theo hợp đồng.
- Audience chứa **exact ID** `https://api.orders.example`.
- Scope có **phần tử nguyên vẹn** `orders.read`.
- `cnf.jkt` khớp public JWK của DPoP proof được verify.
- Proof đúng method, target URI, token hash, thời gian, nonce và `jti`.
- User được đọc đơn hàng cụ thể, không chỉ có `orders.read`.

### 11.2. Ví dụ mTLS introspection

```json
{
  "active": true,
  "client_id": "reporting-service",
  "aud": "https://api.reports.example",
  "scope": "reports.read",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "B64URL_CERT_THUMBPRINT_C1"
  }
}
```

Reports API phải có **verified client certificate C1** (trực tiếp hoặc qua kênh proxy tin cậy). So khớp thumbprint mới là kiểm tra binding; chỉ kiểm tra certificate “do CA công ty cấp” là chưa đủ.

### 11.3. Metadata thiếu không được suy đoán

Theo RFC 7662, `active` bắt buộc nhưng `cnf` không bắt buộc với mọi token. Vì thế, nếu profile đường API đòi binding mà introspection thiếu `cnf`:

```text
active = true
cnf    = missing
route  = requires_sender_bound_token

=> DENY, contract violation or insufficient evidence
```

Không tự dùng `client_id`, `sub` hoặc `iss` làm vật thay thế `cnf`. Các trường đó mô tả danh tính/ngữ cảnh, không chứng minh khóa request hiện tại.

## 12. Token đã bind có thể được chuyển tiếp giữa service không?

Giả sử:

```text
Browser/Client -> Orders API -> Inventory API
```

Client gửi một access token DPoP-bound tới Orders. Orders muốn gọi Inventory bằng **chính token đó**.

Vấn đề:

- Token gắn với **private key của client**.
- Orders có thể **không giữ private key** để tạo DPoP proof mới cho URI Inventory.
- Một proof đã ký cho Orders `htu=https://api.orders.example/...` **không hợp lệ** với URI Inventory.
- Nếu backend tự copy proof/token, Inventory phải từ chối khi `htu`/`ath`/`jti`/binding không phù hợp.
- Với mTLS token, Inventory cần thấy chứng chỉ holder mà token bind, không phải cert ngẫu nhiên của Orders.

**Không chuyển tiếp private key của người dùng hoặc tắt proof validation** để làm cho service-to-service call hoạt động.

Một hướng thiết kế:

1. Orders xác thực request nguồn và quyền gọi nghiệp vụ.
2. Nếu cần ủy nhiệm sang Inventory, dùng **OAuth 2.0 Token Exchange (RFC 8693)** khi AS hỗ trợ, hoặc service-to-service grant riêng đã được cấp quyền.
3. AS đánh giá actor/subject, audience Inventory, scope và sender constraint của token mới.
4. Orders nhận token mới **phù hợp audience/holder** cho đường gọi Inventory.
5. Inventory xác minh access token, binding và quyền dữ liệu theo request của nó.

**Token exchange là hành động cấp quyền mới có kiểm soát**, không phải sửa `cnf` hoặc audience của opaque token đã phát hành tại gateway.

### 12.1. Gateway cần biết binding thuộc client hay backend

Nếu TLS được terminate tại gateway hoặc DPoP proof được kiểm tra ở gateway, backend cần một **ngữ cảnh đã xác minh**, không phải bằng chứng tự khai từ browser.

Ranh giới tin cậy phải trả lời:

- Ai là **token holder** được AS cấp?
- Ai thật sự kiểm tra sender proof?
- Backend có thể bị truy cập bỏ qua gateway không?
- Nếu gateway chỉ chuyển token, backend có cách verify binding còn lại không?
- Nếu gateway đã verify, backend xác thực bằng cách nào rằng quyết định đến từ gateway đúng?
- Audit giữ được actor/user/client chain hay không?

## 13. Binding với browser: DPoP có giải quyết XSS không?

DPoP có thể được SPA triển khai với **Web Crypto API**, một private key được tạo và có thể đánh dấu **non-extractable**. Điều đó giúp giảm một số kịch bản trích xuất key ra khỏi browser.

Nhưng:

- Script XSS chạy trong cùng origin **có thể dùng key thông qua API mà ứng dụng có quyền truy cập**, nếu attacker kiểm soát runtime.
- Script độc hại có thể gọi API ngay trong phiên dù không lấy được private key thô.
- Browser extension có quyền rộng hoặc dependency bị xâm nhập vẫn là rủi ro.
- Token/cookie/session state vẫn cần được bảo vệ.
- **PKCE** bảo vệ authorization code flow, không thay thế proof validation của DPoP access token.
- DPoP không thay thế chống XSS, CSP, object authorization hoặc token revocation.

**BFF** giữ OAuth token ở server có thể giảm nguy cơ access-token exfiltration. Nếu BFF là holder của token DPoP, **BFF phải giữ private key và ký proof cho request BFF→RS**, không để browser tự tạo một proof tùy ý thay thế.

## 14. Key rotation, certificate rotation và binding cũ

Sender-constrained token liên kết với **khóa/chứng chỉ cụ thể**. Nếu client đổi khóa khi token chưa hết hạn, token cũ không tự động chuyển sang khóa mới.

### 14.1. DPoP key rotation

```text
Token T1:
    cnf.jkt = thumbprint(key A)

Client chuyển sang key B:
    DPoP proof ký bằng B
    thumbprint(key B) != thumbprint(key A)

=> T1 + proof(B) bị từ chối
```

Để tiếp tục truy cập, thường cần **AS cấp access token mới** bind key B theo luồng được phép. Không sửa `cnf.jkt` trong cache hoặc client-side token metadata để “khớp” B.

### 14.2. mTLS certificate rotation

```text
Token T1:
    cnf["x5t#S256"] = thumbprint(certificate C1)

Client renew cert C2:
    thumbprint(C2) != thumbprint(C1)

=> T1 dùng qua cert C2 bị từ chối
```

Ngay cả khi C1/C2 có cùng Subject DN hoặc public key theo một quy trình renew, **thumbprint certificate có thể khác**. Với certificate-bound token, nên lập kế hoạch **phát hành token mới gắn C2**, chuyển lưu lượng và thu hồi token/cert cũ theo policy.

### 14.3. Khi khóa/chứng chỉ cũ bị lộ

Nếu **private key A bị compromise**, attacker có thể tạo proof hợp lệ cho token bind với A. Lúc này chỉ giữ token cũ tới `exp` không phải phương án bảo mật đầy đủ nếu nguy cơ cao. Cần:

1. Revoke token/grant gắn key A theo khả năng AS.
2. Vô hiệu hóa/key-block certificate A tại trust layer nếu là mTLS.
3. Cấp key/cert B bằng môi trường tin cậy.
4. Cấp token mới gắn B, scope/audience tối thiểu.
5. Invalidate cache introspection hoặc dùng deny policy có thẩm quyền.
6. Xác minh RS không còn tiếp nhận token/key A theo mục tiêu thời gian.

**Rotation khóa không đồng nghĩa revoke token**. Hai vòng đời phải được điều phối riêng.

## 15. Caching introspection không được cache kết luận “proof hợp lệ mãi”

Caching giúp giảm số lần RS hỏi AS. Nhưng có hai lớp thông tin khác nhau:

| Lớp | Có thể cache gì? | Điều phải kiểm tra cho request mới |
| --- | --- | --- |
| **Token metadata** | `active`, `aud`, `scope`, `exp`, `cnf` trong TTL hữu hạn | Token còn hợp lệ, quyền tài nguyên và policy |
| **DPoP proof replay state** | `jti` đã sử dụng, nonce/replay context | Chữ ký/proof mới, freshness, no duplicate |
| **mTLS session/connection state** | TLS session được xác thực theo cơ chế stack | Đúng client cert binding cho request/token hiện tại |
| **Local deny/revocation state** | Token/key bị chặn do AS hoặc policy | Deny phải ưu tiên cached allow |
| **Object authorization** | Quan hệ user/tenant/resource theo policy | Kiểm tra quyền tại tài nguyên theo yêu cầu |

Một token DPoP có thể được dùng nhiều lần, nên **cache token metadata** có thể hữu ích. Nhưng **không được cache “token A đã có một DPoP proof hợp lệ” rồi bỏ kiểm tra proof trên các request sau**.

### 15.1. TTL metadata không vượt expiration

Nếu có `exp` từ introspection:

```text
timeRemaining = max(0, exp - now - smallClockSkewMargin)
metadataPositiveTtl = min(configuredMaxTtl, timeRemaining)
```

Nếu AS không trả `exp`, dùng TTL hữu hạn theo hợp đồng hoặc không cache kết quả ở endpoint nhạy cảm. **Không kéo dài cache để giữ token sender-constrained đã expired thành active**.

### 15.2. Cache key và context

Một ví dụ:

```text
introspectionCacheKey =
    HMAC(cacheSecret, opaqueAccessToken)
    + trustedIssuerNamespace
    + introspectionCallerOrResourceContext
```

Nếu AS trả metadata khác theo introspection caller/audience, cache phải tách đúng context. Không log raw Bearer/DPoP token hoặc full proof ở monitoring.

Đối với DPoP proof replay cache, không nên đặt toàn bộ proof JWT làm metric label. Dùng thumbprint, `jti` và context được bảo vệ với TTL phù hợp.

### 15.3. Revocation phải ưu tiên cache active

Nếu AS revoke token T nhưng RS còn cache `active: true`, token có thể tiếp tục được chấp nhận cho tới TTL khi không có invalidation. Với token bound, kẻ đang **sở hữu cả khóa** vẫn có thể lợi dụng cửa sổ đó.

Nếu có authoritative deny overlay hoặc revocation events, RS phải ưu tiên **deny mới** trước cached allow. Không để response introspection active cũ đến trễ làm token bị revoke “sống lại”.

## 16. Fail closed khi thiếu binding hoặc AS không khả dụng

Các trường hợp thất bại phải được phân biệt:

| Tình huống | Diễn giải | Hành vi bảo mật |
| --- | --- | --- |
| Introspection `active: false` | Token không hoạt động | Từ chối |
| Introspection `active: true`, thiếu `cnf` nhưng route bắt buộc binding | Thiếu bằng chứng binding | Từ chối |
| DPoP proof thiếu hoặc sai chữ ký | Không chứng minh quyền sở hữu khóa | Từ chối |
| DPoP `ath` không khớp token | Proof không bind với token đang gửi | Từ chối |
| DPoP `htu`/`htm` không khớp | Proof không được tạo cho request | Từ chối |
| DPoP proof `jti` đã dùng | Replay proof | Từ chối theo policy |
| DPoP proof quá cũ hoặc nonce sai | Freshness không đạt | Từ chối/challenge theo protocol |
| mTLS cert không được xác thực | Không chứng minh certificate holder | Từ chối |
| mTLS cert hợp lệ nhưng thumbprint khác `cnf` | Token bind với cert khác | Từ chối |
| AS introspection timeout và không có cache hợp lệ | Không có token metadata đáng tin | Không cấp quyền, lỗi dependency |
| AS trả HTTP 401 cho caller introspection | Lỗi xác thực RS→AS, không phải bằng chứng token inactive | Không cấp quyền, xử lý tích hợp |
| Đúng binding nhưng sai audience/scope | Token không phù hợp route/quyền | Từ chối |
| Đúng binding, token active, nhưng sai tenant | Không có quyền trên tài nguyên | Từ chối |

**Fail closed** nghĩa là không cấp quyền khi không có đầy đủ bằng chứng. Nó không bắt buộc trả **401 cho mọi lỗi**: với sự cố dependency không thể introspect, **503 Service Unavailable** có thể phù hợp; với token không hợp lệ, thường dùng **401**; thiếu scope thường dùng **403** theo RFC 6750.

### 16.1. Mã lỗi và challenge

Ví dụ token bị RS từ chối:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Với profile DPoP, **authentication scheme và challenge** phải theo RFC 9449/hợp đồng ứng dụng, không giả định trả Bearer challenge là đủ cho client DPoP.

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
```

Dòng trên minh họa Bearer error chung. Một RS dùng DPoP cần trả challenge phù hợp **DPoP scheme** khi yêu cầu profile DPoP. Không trộn các challenge/hệ thống validation theo cách khiến client tự downgrade.

### 16.2. Không “retry bằng Bearer” khi DPoP thất bại

Khi client nhận lỗi do thiếu nonce hoặc proof không hợp lệ:

- Nếu server yêu cầu nonce, có thể tạo proof mới đúng nonce rồi retry **theo policy**.
- Không tự gửi cùng token với `Authorization: Bearer` để bỏ qua DPoP.
- Không retry thao tác có side effect khi chưa xác định request trước đã được xử lý hay chưa.
- Nếu khóa bị mất hoặc token binding không khớp, client cần xin **token mới theo khóa hiện tại**, không sửa `cnf`.

## 17. Pseudocode kiểm tra DPoP-bound opaque token

Ví dụ logic Resource Server, không phụ thuộc một thư viện cụ thể:

```text
function authorizeDpopOpaqueRequest(request, routePolicy):
    token = parseSingleAuthorizationToken(request, scheme="DPoP")
    if token missing or malformed:
        return DENY_INVALID_TOKEN

    proofRaw = request.header("DPoP")
    if proofRaw missing or oversized:
        return DENY_INVALID_PROOF

    proof = parseSignedJwtWithSizeAndTypeLimits(proofRaw)
    if proof.typ != "dpop+jwt":
        return DENY_INVALID_PROOF
    if proof.algorithm not in approvedAsymmetricAlgorithms:
        return DENY_INVALID_PROOF
    if proof.publicJwk is not valid public signing key:
        return DENY_INVALID_PROOF

    if !verifyProofSignature(proof, proof.publicJwk):
        return DENY_INVALID_PROOF

    if proof.htm != request.effectiveMethod:
        return DENY_INVALID_PROOF
    if !rfc9449HtuMatches(proof.htu, trustedExternalUri(request)):
        return DENY_INVALID_PROOF
    if !iatWithinAllowedWindow(proof.iat):
        return DENY_INVALID_PROOF
    if routePolicy.nonceRequired && !validServerNonce(proof.nonce):
        return DENY_OR_NONCE_CHALLENGE

    expectedAth = base64urlSha256OfAsciiToken(token)
    if !constantTimeEquals(expectedAth, proof.ath):
        return DENY_INVALID_PROOF

    thumbprint = rfc7638JwkThumbprint(proof.publicJwk)

    tokenInfo = trustedIntrospectionOrUnexpiredCache(
        token,
        configuredAsIssuerAndCallerContext
    )
    if tokenInfo unavailable:
        return DENY_DEPENDENCY_ERROR

    if tokenInfo.active is not exactly boolean true:
        return DENY_INVALID_TOKEN
    if tokenInfo.cnf.jkt missing or malformed:
        return DENY_INVALID_TOKEN
    if !constantTimeEquals(thumbprint, tokenInfo.cnf.jkt):
        return DENY_BINDING_MISMATCH

    if !audienceContainsExact(tokenInfo.aud, routePolicy.audience):
        return DENY_INVALID_TOKEN
    if !scopeContainsExact(tokenInfo.scope, routePolicy.requiredScope):
        return DENY_INSUFFICIENT_SCOPE
    if !tokenTimeAndRevocationStateValid(tokenInfo):
        return DENY_INVALID_TOKEN

    if !distributedProofReplayStore.atomicCheckAndRecord(
        thumbprint,
        proof.jti,
        configuredProofAcceptanceTtl
    ):
        return DENY_REPLAY

    principal = buildVerifiedPrincipal(tokenInfo)
    if !objectPolicyAllows(principal, request.resource):
        return DENY_RESOURCE

    return ALLOW
```

**Đây là pseudocode khái niệm**, không phải một implementation production sẵn chạy. Cần lưu ý:

- Thứ tự việc **record `jti`** và làm các kiểm tra/ủy quyền liên quan là quyết định chính sách. Một proof đã được nhận xử lý không nên tự do reuse vì downstream trả lỗi.
- Ở production, nên dùng thư viện DPoP có hỗ trợ chuẩn, chống parser ambiguity, giới hạn kích thước và canonicalization.
- `cnf.jkt` có thể là optional trong một introspection response bình thường; ví dụ này **yêu cầu** vì route DPoP-bound.
- `jti` phải kiểm tra kiểu dữ liệu và kích thước trước khi sử dụng làm cache key.
- Nếu replay store mất kết nối, không mặc định coi proof chưa từng dùng; xử lý **fail closed** hoặc policy bảo mật tương đương.
- Cần bảo vệ route khỏi BOLA và các HTTP method có side effect.
- Sender proof không phải cách để quyết định user có quyền đối với `ord-123`.

## 18. Pseudocode kiểm tra mTLS-bound opaque token

```text
function authorizeMtlsBoundOpaqueRequest(request, routePolicy):
    token = parseSingleBearerToken(request)
    if token missing:
        return DENY_INVALID_TOKEN

    tlsIdentity = trustedTlsTerminationContext(request)
    if tlsIdentity missing:
        return DENY_MISSING_CLIENT_CERT

    if tlsIdentity.clientCertWasNotVerified:
        return DENY_INVALID_CLIENT_CERT

    leafCert = tlsIdentity.verifiedClientLeafCertificate
    actualThumbprint = base64urlSha256(derEncode(leafCert))

    tokenInfo = trustedIntrospectionOrUnexpiredCache(
        token,
        configuredAsIssuerAndCallerContext
    )

    if tokenInfo unavailable:
        return DENY_DEPENDENCY_ERROR
    if tokenInfo.active is not exactly boolean true:
        return DENY_INVALID_TOKEN

    expectedThumbprint = tokenInfo.cnf["x5t#S256"]
    if expectedThumbprint missing or malformed:
        return DENY_MISSING_BINDING
    if !constantTimeEquals(actualThumbprint, expectedThumbprint):
        return DENY_BINDING_MISMATCH

    if !audienceContainsExact(tokenInfo.aud, routePolicy.audience):
        return DENY_INVALID_TOKEN
    if !scopeContainsExact(tokenInfo.scope, routePolicy.requiredScope):
        return DENY_INSUFFICIENT_SCOPE
    if !tokenTimeAndRevocationStateValid(tokenInfo):
        return DENY_INVALID_TOKEN

    principal = buildVerifiedPrincipal(tokenInfo)
    if !objectPolicyAllows(principal, request.resource):
        return DENY_RESOURCE

    return ALLOW
```

Điều kiện `trustedTlsTerminationContext` phải bảo đảm backend nhận được certificate **thật đã xác minh ở đúng kết nối client→gateway**. Nếu backend chỉ nhận `X-Client-Cert` không có trust boundary, toàn bộ logic phía sau có thể bị bypass.

## 19. Lỗi triển khai thường gặp khi kiểm tra binding

**Lỗi 1 — Chỉ kiểm tra `active: true`.** Với sender-constrained token, active mới là điều kiện trạng thái. RS còn phải xác minh proof/chứng chỉ và so đúng `cnf`.

**Lỗi 2 — Tự đọc `cnf` từ chuỗi opaque.** Opaque token không phải JWT có claims mà RS tự parse. Lấy metadata qua introspection/nguồn có thẩm quyền.

**Lỗi 3 — Chấp nhận DPoP proof ký bởi bất kỳ key nào.** Chữ ký đúng bằng key B không chứng minh token bind với B. Phải so thumbprint proof key với `cnf.jkt`.

**Lỗi 4 — Không kiểm tra `ath`.** Attacker có thể ghép một proof với token khác. `ath` phải hash **token đang được trình**.

**Lỗi 5 — Không kiểm tra `htm` và `htu`.** Một proof cho GET Orders không được dùng cho POST Billing hoặc URI khác.

**Lỗi 6 — Chỉ xem `jti` mà không có replay store.** Việc `jti` tồn tại trong JWT không tự chống replay. Cần atomic check-and-record trong thời gian phù hợp.

**Lỗi 7 — Mỗi replica dùng cache replay riêng mà hứa chống replay toàn vùng.** Attacker có thể phát cùng proof tới replica khác. Đảm bảo phân tán theo threat model.

**Lỗi 8 — Tin `jku`/`x5u` từ JWT proof.** Không tải khóa từ địa chỉ do attacker chỉ định, tránh key substitution/SSRF.

**Lỗi 9 — Lấy `htu` từ header forwarded chưa xác thực.** Kẻ tấn công có thể thao túng target URI mà verifier tin.

**Lỗi 10 — Chỉ kiểm tra mTLS CA trust.** Certificate A và B cùng được CA cấp nhưng token bind với A không được dùng bằng B.

**Lỗi 11 — Dùng cert của proxy thay cert client.** TLS termination làm thay đổi peer certificate backend nhìn thấy. Cần verified client cert context đúng.

**Lỗi 12 — Cho phép Bearer fallback khi thiếu DPoP/mTLS.** Đây là downgrade trực tiếp loại bỏ sender constraint.

**Lỗi 13 — Cache proof result cho token.** Proof phải được xác minh cho request mới; cache token metadata không làm proof của request trước có giá trị cho request sau.

**Lỗi 14 — Token bind key A nhưng client đã rotate sang B.** Cần token mới bind B; không sửa `cnf` ở client/RS.

**Lỗi 15 — Sender proof đúng nên cho phép đọc mọi tài nguyên.** Token vẫn phải đúng audience/scope và principal có quyền trên object/tenant.

**Lỗi 16 — AS mất kết nối thì cho qua binding.** Thiếu metadata `cnf` tin cậy phải fail closed; không coi outage là Bearer mode.

**Lỗi 17 — Dùng HTTP status của introspection làm `active`.** HTTP 200 có thể chứa `active: false`; parse boolean đúng kiểu.

**Lỗi 18 — Revoke token nhưng RS vẫn cache active quá hạn.** Binding không thay thế revocation; cần TTL/invalidation và đo revoke-to-deny.

**Lỗi 19 — Bảo vệ khỏi replay token nhưng quên request replay nghiệp vụ.** Proof hợp lệ không tự ngăn client cố tình gửi hai giao dịch khác nhau; API cần idempotency/transaction safeguards.

**Lỗi 20 — Dùng một token multi-audience rồi bỏ audience check.** Key proof đúng không cấp quyền ở mọi RS; mỗi RS so exact audience của mình.

## 20. Test matrix: binding đúng, sai và bị replay

| Test case | Kết quả mong đợi |
| --- | --- |
| Opaque token `active: true` nhưng không có binding, route yêu cầu DPoP | Từ chối |
| DPoP-bound token, proof dùng đúng private key A | Tiếp tục checks khác |
| DPoP-bound token A, proof ký key B | Từ chối binding mismatch |
| DPoP proof signature bị sửa | Từ chối |
| DPoP proof thiếu `jwk` hợp lệ | Từ chối |
| DPoP header `alg=none` hoặc symmetric trái profile | Từ chối |
| DPoP proof `typ` sai | Từ chối theo profile |
| DPoP proof `htm=POST` nhưng request GET | Từ chối |
| DPoP proof `htu` dành cho Orders, request Billing | Từ chối |
| DPoP proof `htu` khác host bằng prefix giả | Từ chối |
| DPoP proof `htu` có path khác API thật | Từ chối |
| DPoP proof được tạo cho external URL nhưng backend so internal URL | Test phát hiện sai cấu hình proxy |
| Attacker gửi `X-Forwarded-Host` giả | Header không thay đổi URI trusted verifier dùng |
| DPoP `ath` hash token A, request mang token B | Từ chối |
| DPoP `ath` bị tính từ Authorization header thay vì token | Test phát hiện mismatch |
| DPoP proof `iat` quá cũ/quá xa tương lai | Từ chối theo window |
| DPoP nonce do client tự tạo | Từ chối |
| DPoP client nhận nonce challenge và tạo proof mới | Có thể chấp nhận khi đủ điều kiện |
| DPoP client retry cùng proof `jti` | Từ chối proof lặp |
| Một access token dùng với nhiều proof `jti` riêng hợp lệ | Không tự coi reuse access token là replay |
| DPoP proof trùng qua hai replicas | Shared replay state chặn theo threat model |
| Replay store outage trên route bắt buộc anti-replay | Không fail open |
| DPoP token bị gửi bằng Bearer scheme | Không downgrade, từ chối |
| RS nhận DPoP proof cho token không bind DPoP | Không tự biến token thành sender-bound hợp lệ |
| mTLS token bind cert C1, request trình C1 đúng | Tiếp tục các checks khác |
| mTLS token bind cert C1, request trình cert C2 | Từ chối |
| Cert C2 có cùng Subject với C1 nhưng thumbprint khác | Từ chối |
| mTLS cert không verify được chain/trust | Từ chối |
| mTLS token được gửi không có client certificate | Từ chối |
| Backend nhận `X-Client-Cert` giả từ browser | Không tin header chưa xác thực |
| Gateway chuyển cert fingerprint đúng qua authenticated context | RS kiểm tra thumbprint theo trust policy |
| Backend lấy cert gateway G1 thay vì client C1 | Test phát hiện và chặn |
| Client rotate DPoP key A→B nhưng dùng token bind A | Từ chối, yêu cầu token mới bind B |
| Client rotate mTLS cert C1→C2 nhưng token còn bind C1 | Từ chối, cấp token mới theo policy |
| Token DPoP/mTLS active nhưng audience Billing gửi Orders | Từ chối |
| Token DPoP/mTLS active đúng aud nhưng thiếu scope | Từ chối thao tác |
| Token bind đúng, aud/scope đúng nhưng tenant sai | Từ chối object access |
| AS introspection trả `active: false` | Từ chối dù proof đúng |
| AS introspection HTTP 200, thiếu `active` | Từ chối |
| AS introspection timeout, cache metadata hết hạn | Không cấp quyền |
| AS introspection timeout, cache còn hạn đúng context | Chỉ xử lý theo policy, vẫn verify proof/cert |
| Introspection trả `cnf.jkt` kiểu number/null | Không cấp quyền khi yêu cầu DPoP |
| Introspection trả `cnf["x5t#S256"]` sai kiểu | Không cấp quyền khi yêu cầu mTLS |
| Introspection metadata bị revoke nhưng cache active cũ | Deny overlay/invalidation được ưu tiên |
| Token còn 5 giây, cache TTL config 60 giây | TTL không vượt `exp` |
| DPoP-bound token bị lộ chuỗi nhưng attacker không có private key | RS từ chối proof không hợp lệ |
| DPoP private key cũng bị lộ | Incident policy revoke token/key, không dựa vào binding cũ |
| mTLS private key bị lộ | Incident policy revoke token/cert, cấp lại |
| Token đa audience Orders+Inventory, proof đúng | Mỗi RS vẫn check aud/scope |
| BFF forward DPoP proof Orders tới Inventory | Từ chối `htu`/binding không phù hợp |
| Token exchange phát hành token mới cho Inventory | Inventory verify binding/token mới theo policy |
| Replay một POST thanh toán đã thành công | Business idempotency ngăn thực hiện giao dịch trùng |
| Log/tracing chứa raw DPoP/Bearer token hoặc private key | Kiểm tra bảo mật phát hiện và loại bỏ |

Nên chạy các test qua **API thực**, có gateway, nhiều replica, AS timeout, giả lập đồng hồ, DPoP nonce và key rotation. Kiểm tra đơn lẻ `cnf.jkt` trong một JSON object chưa chứng minh được hệ thống thực thi binding đúng.

### 20.1. Một số test boundary quan trọng

**Test A — Ghép proof hợp lệ của token khác**

```text
AS cấp token T_A bind key A.
Client tạo proof P_A với ath(T_A).
Attacker dùng T_B cùng P_A.

Expected: ath mismatch hoặc cnf mismatch => DENY.
```

**Test B — DPoP proof dùng lại qua hai instance**

```text
Replica 1 nhận proof P (jti=J), ghi replay record.
Replica 2 nhận lại P (cùng key, J, URI, thời gian).

Expected: DENY trên replica 2 nếu threat model yêu cầu anti-replay phân tán.
```

**Test C — mTLS cert khác thumbprint**

```text
AS cấp T bound to thumbprint(C1).
RS nhận T với cert C2 hợp lệ do cùng CA cấp.

Expected: DENY vì thumbprint(C2) != thumbprint(C1).
```

**Test D — Introspection outage**

```text
RS nhận T + proof P hợp lệ.
AS timeout, RS không có metadata cnf/active còn hạn.

Expected: không cho phép request.
```

**Test E — Token đã revoke trong khi cache active**

```text
RS cache active=true và cnf.jkt=A.
AS revoke T; deny event tới RS.
Client trình T với proof(A) mới.

Expected: DENY dù proof binding đúng, vì token đã revoke.
```

## 21. Mô hình observability cho token binding

Các tín hiệu hữu ích:

- **Binding mismatch count** theo issuer, client, audience và route.
- **DPoP invalid signature, invalid `ath`, wrong `htm`/`htu`**.
- **DPoP replay cache hit/miss**, số duplicate `jti` và lỗi distributed state.
- **DPoP nonce challenge/retry success** theo RS.
- **mTLS certificate thumbprint mismatch** và TLS handshake failure theo route.
- **Metadata `cnf` missing/invalid type** từ introspection.
- **Sender constraint downgrade attempts**: token DPoP được trình như Bearer, thiếu proof.
- **Introspection cache TTL, stale response, revoke-to-deny latency**.
- **Token binding failures sau key/cert rotation**, giúp phát hiện rollout không đồng bộ.
- **Audience/scope/object authorization failures** sau khi proof hợp lệ.
- **Số request qua đường bypass gateway** hoặc untrusted identity headers.

Audit nên ghi **token fingerprint HMAC an toàn**, issuer, client ID, code lỗi, key/thumbprint ID ở mức cần thiết, timestamp và operation ID. **Không log raw access token, refresh token, private key, full DPoP proof JWT hoặc certificate private key**. Thu thập IP và dữ liệu thiết bị theo mục đích, thời hạn và quyền riêng tư phù hợp.

### 21.1. Phân biệt cảnh báo replay với lỗi cấu hình

- DPoP `htu` mismatch hàng loạt sau thay reverse proxy có thể là **cấu hình external URL sai**, không phải tấn công.
- mTLS thumbprint mismatch sau certificate renewal có thể do client **đổi cert nhưng chưa cấp token mới**.
- `cnf` thiếu sau upgrade AS có thể là **lỗi hợp đồng introspection/profile**.
- `jti` duplicate sau client retry có thể là **lỗi retry** hoặc attacker replay.

Dù có khả năng là cấu hình sai, **đường API vẫn phải từ chối bằng chứng không hợp lệ** và vận hành xử lý root cause; không tự bypass binding để giảm alert.

## 22. Checklist thiết kế kiểm tra binding an toàn

1. **Xác định token profile**: Bearer thuần, DPoP-bound hay mTLS certificate-bound; không “đoán” theo header client tự gửi.
2. **AS bind token khi cấp**: tạo/ghi metadata confirmation đáng tin; chỉ trả kết quả mà RS có thể xác minh.
3. **Opaque RS phải introspect** hoặc dùng nguồn trạng thái có thẩm quyền; không parse token để lấy `cnf`.
4. **Kiểm tra `active` là boolean true**, đúng audience, scope, hạn và trạng thái thu hồi.
5. **DPoP:** verify protected header `typ`, `alg`, public JWK, chữ ký và thumbprint theo RFC 7638.
6. **DPoP:** đối chiếu `cnf.jkt` với khóa proof; thiếu binding là deny trên route yêu cầu.
7. **DPoP:** kiểm tra `ath` của access token, `htm`, `htu`, `iat`, nonce theo yêu cầu.
8. **DPoP:** có replay detection `jti` với TTL, atomicity và phân tán theo threat model.
9. **mTLS:** verify đúng client certificate trong handshake, tính `x5t#S256` từ DER leaf cert và đối chiếu `cnf`.
10. **Proxy:** bảo toàn trusted external URI/verified client cert context; chặn header spoof và backend bypass.
11. **Không downgrade:** token sender-constrained thiếu proof/cert không được chuyển sang Bearer.
12. **Sender constraint khác authorization:** phải tiếp tục kiểm tra tenant/owner/ACL/BOLA.
13. **Cache metadata không cache proof thành công vĩnh viễn:** kiểm tra proof/cert ở mỗi request theo profile.
14. **Cache TTL hữu hạn:** không vượt `exp`, đáp ứng mục tiêu revocation; deny mới ưu tiên active cũ.
15. **AS outage phải fail closed:** không dùng kết quả introspection thiếu `cnf` hoặc đã quá hạn.
16. **Key/cert rotation phải đi kèm token reissuance** nếu binding đổi.
17. **Service-to-service delegation:** không forward proof/key sai đích; dùng token exchange/credential riêng theo policy.
18. **Browser threat model:** DPoP non-extractable key không xóa XSS; cân nhắc BFF khi thích hợp.
19. **Giới hạn quyền và dữ liệu log:** không xuất token/key, ghi fingerprint và mã lỗi có phân quyền.
20. **Kiểm thử phủ định:** mTLS cert khác, DPoP proof khác khóa, wrong URI/method/ath, replay đa replica, AS lỗi và token revoked.

**Kết luận:** **Kiểm tra binding** là bước xác minh **bên trình token thực sự chứng minh được quyền sở hữu khóa/chứng chỉ mà access token được gắn vào**. Với **opaque access token**, RS phải lấy binding metadata từ **introspection/nguồn tin cậy**, rồi đối chiếu với **DPoP proof** (`cnf.jkt`, chữ ký, `ath`, `htm`/`htu`, `iat`, `jti` và nonce) hoặc **mTLS client certificate** (`cnf["x5t#S256"]`). Một proof hợp lệ **không tự làm token active**, và token active **không tự làm proof hợp lệ**. Phải kiểm tra đồng thời audience, scope, thời hạn, thu hồi và quyền tài nguyên, đồng thời chống downgrade, replay và lỗi proxy/caching bằng cơ chế **fail closed**.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client, Authorization Server, Resource Server và access token.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** cách trình Bearer token và lỗi Resource Server.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` và metadata của opaque access token.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication và `cnf["x5t#S256"]`.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** DPoP proof, `cnf.jkt`, `htm`, `htu`, `ath`, nonce và kiểm tra replay.
- **RFC 7638 — JSON Web Key (JWK) Thumbprint:** cách tính thumbprint chuẩn của public JWK.
- **RFC 7515 — JSON Web Signature (JWS):** chữ ký và protected header của JWT proof.
- **RFC 7517 — JSON Web Key (JWK):** định dạng khóa công khai JWK/JWKS.
- **RFC 7519 — JSON Web Token (JWT):** các claims và thời gian trong JWT proof.
- **RFC 7800 — Proof-of-Possession Key Semantics for JSON Web Tokens (JWTs):** confirmation claim `cnf`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi access/refresh token trước hạn.
- **RFC 8693 — OAuth 2.0 Token Exchange:** cấp token phù hợp với đường ủy nhiệm mới.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** giới hạn access token theo audience/resource đích.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các khuyến nghị bảo mật OAuth 2.0, sender-constraining và quản lý token.
- **OWASP API Security Top 10 — Broken Object Level Authorization:** phân quyền trên từng đối tượng API.
