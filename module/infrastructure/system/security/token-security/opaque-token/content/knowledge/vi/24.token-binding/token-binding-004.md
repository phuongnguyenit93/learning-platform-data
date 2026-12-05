# Thiết bị sở hữu khóa trong token binding và OAuth 2.0

**Chương:** Token binding  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, một **bearer access token** hoạt động theo nguyên tắc: ai có token thì có thể trình token để gọi API trong phạm vi token còn hiệu lực. Nếu chuỗi opaque token bị lấy từ log, bộ nhớ, proxy hoặc một Client bị xâm nhập, kẻ tấn công có thể thử phát lại. **Token binding / sender-constraining** giảm rủi ro đó bằng cách yêu cầu bên sử dụng token **chứng minh mình kiểm soát một private key** mà Authorization Server (AS) đã ràng buộc với token.

Với bài **“Thiết bị sở hữu khóa”**, ta tập trung vào câu hỏi: **thiết bị/ứng dụng nắm private key như thế nào, chứng minh sở hữu khóa khi xin và dùng token ra sao, và Resource Server (RS) kiểm được điều gì?** Hai cơ chế OAuth được sử dụng để minh họa là **mTLS certificate-bound access token (RFC 8705)** và **DPoP — Demonstrating Proof of Possession (RFC 9449)**.

**Điểm quan trọng:** một **opaque access token vẫn có thể được ràng buộc khóa**. Access token vẫn là chuỗi không có claims đọc được; AS lưu trạng thái và metadata ràng buộc, RS thường truy vấn qua **introspection (RFC 7662)**. Với DPoP, **JWT được ký là proof theo request**, không bắt buộc bản thân access token phải là JWT. Đồng thời, “có proof ký bằng khóa” **không tự chứng minh đây là một thiết bị vật lý đã được kiểm định hoặc người dùng chính chủ**; các kết luận mạnh hơn cần cơ chế enrollment/attestation và chính sách riêng.

## 1. “Thiết bị sở hữu khóa” nghĩa là gì?

Một Client trên điện thoại, máy tính, phần cứng chuyên dụng hoặc backend có thể có một **cặp khóa bất đối xứng**:

```text
private key  -> chỉ bên được ủy quyền được dùng để ký
public key   -> có thể chia sẻ để phía nhận xác minh chữ ký
key identity -> thông tin định danh khóa, ví dụ JWK thumbprint
```

Thiết bị/ứng dụng **chứng minh sở hữu private key** bằng cách thực hiện thao tác mật mã mà người chỉ có public key không tạo được, ví dụ **ký DPoP proof mới** hoặc **hoàn tất mTLS handshake** bằng private key tương ứng. Khóa riêng có thể nằm trong phần mềm hoặc trong hệ thống quản lý khóa của thiết bị; mức độ bảo vệ phụ thuộc platform và cấu hình thật.

| Khái niệm | Ý nghĩa chính xác |
|---|---|
| **Key possession** | Bên gửi có khả năng sử dụng private key phù hợp để tạo bằng chứng. |
| **Sender-constrained access token** | Access token chỉ có thể dùng tại RS khi bên gửi xuất trình **bằng chứng sở hữu khóa/chứng chỉ được ràng buộc**. |
| **Device-bound key** | Khóa được hệ thống quản lý theo một thiết bị/installation; có thể không xuất được hoặc bị hạn chế xuất, tùy platform. |
| **Hardware-backed key** | Thao tác khóa được phần cứng bảo vệ (ví dụ TPM/Secure Enclave/TEE) theo khả năng và cấu hình nền tảng. |
| **Device attestation** | Bằng chứng thêm về thuộc tính thiết bị/môi trường/khóa, do hạ tầng attestation có thẩm quyền xác nhận nếu được hỗ trợ. |
| **User authentication** | Xác định người dùng là ai, ví dụ qua phiên đăng nhập; **khác** chứng minh sở hữu khóa. |

**Một chữ ký hợp lệ không phải giấy chứng nhận “đúng thiết bị của người dùng”.** Một phần mềm trên server cũng có thể giữ private key và ký. Muốn áp đặt “chỉ một thiết bị đã đăng ký được dùng”, AS cần **quy trình gắn khóa với tài khoản/Client/thiết bị** và có thể cần attestation, kiểm tình trạng thiết bị, giới hạn quyền và thu hồi.

## 2. Vì sao chỉ dùng opaque bearer token chưa đủ?

Giả sử `orders-mobile` xin opaque token `A` có audience `api://orders` và scope `orders:read`:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opa_EXAMPLE_ACCESS_TOKEN
```

RS introspect token và AS trả:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-mobile",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

Đây là token **đang active**, không có bằng chứng sender binding trong ví dụ. Nếu kẻ tấn công có bản sao `opa_EXAMPLE_ACCESS_TOKEN`, họ có thể gửi lại vào RS. Introspection không phân biệt người đang cầm token với Client đã được cấp token.

### Mô hình tấn công

```mermaid
sequenceDiagram
    autonumber
    participant D as Thiết bị Client hợp lệ
    participant L as Proxy/log bị lộ
    participant A as Attacker
    participant RS as Resource Server
    participant AS as Authorization Server
    D->>L: Authorization Bearer token A
    L-->>A: Rò raw token A
    A->>RS: Phát lại token A
    RS->>AS: Introspection A
    AS-->>RS: active=true, aud/scope đúng
    Note over RS,AS: Bearer không chứng minh private-key possession
    RS-->>A: Có thể chấp nhận nếu chỉ kiểm bearer
```

**Scope, audience và thời hạn vẫn quan trọng**, nhưng chúng chủ yếu giới hạn **API, thao tác và thời gian tấn công**. Chúng không thay bằng chứng mật mã rằng bên gửi đang sở hữu private key mà AS ràng buộc cho token.

### So sánh trước và sau khi ràng buộc khóa

| Điều kiện | Bearer access token thuần | Token ràng buộc khóa |
|---|---|---|
| Attacker chỉ lấy được chuỗi token. | Có thể phát lại khi token còn hiệu lực và đủ quyền. | Không đủ nếu RS yêu cầu proof/chứng chỉ đúng khóa. |
| Attacker lấy được token **và** private key. | Token có thể bị lạm dụng. | Cũng có thể bị lạm dụng; cần bảo vệ/thu hồi khóa. |
| Thiết bị bị chiếm quyền, malware gọi API ký hợp lệ. | Có thể lạm dụng token. | Có thể lạm dụng khả năng **dùng** private key dù không xuất được khóa. |
| RS chỉ kiểm `active: true`. | Chưa đủ audience/scope/authorization. | Còn thiếu cả **sender binding**. |
| Token hết hạn/đã thu hồi. | Phải từ chối. | Vẫn phải từ chối dù proof ký hợp lệ. |

**Key possession bổ sung một lớp xác minh, không thay thế token validation hoặc authorization.**

## 3. Luồng tổng quát: từ khóa trên thiết bị tới token gắn khóa

Một luồng điển hình có các bước sau:

1. **Thiết bị/Client tạo hoặc được cấp cặp khóa** theo policy. Private key được bảo vệ; public key hoặc thumbprint có thể được công bố.
2. **Client thực hiện grant OAuth hợp lệ** với AS, đồng thời xuất trình bằng chứng phù hợp với cơ chế ràng buộc (DPoP proof hoặc mTLS).
3. **AS kiểm grant và binding**, quyết định Client/subject, scope, audience, hạn; phát access token và **gắn metadata ràng buộc với đúng khóa/chứng chỉ**.
4. **Client gọi RS**, trình access token và bằng chứng khóa dành cho request/kết nối hiện tại.
5. **RS xác minh token** qua introspection (nếu opaque), kiểm `active`, audience, scope, hạn và metadata binding.
6. **RS xác minh possession**: proof DPoP ký bằng đúng khóa hoặc chứng chỉ mTLS khớp token.
7. **RS kiểm quyền nghiệp vụ** của chủ thể trên dữ liệu; chỉ sau đó mới thực hiện thao tác.

```mermaid
flowchart LR
    K["Thiết bị: private key"] -->|"Ký proof / mTLS"| AS["Authorization Server"]
    AS -->|"Opaque token A + binding metadata"| D["Thiết bị Client"]
    D -->|"Token A + proof hiện tại"| RS["Resource Server"]
    RS <-->|"Introspection token A"| AS
    RS -->|"Kiểm token, key binding, quyền"| API["API resource"]
```

**Ràng buộc cần được thực thi ở cả hai đầu:** AS phải **phát token gắn khóa**, còn RS phải **kiểm bằng chứng khóa khi token được sử dụng**. Nếu AS gắn khóa nhưng RS bỏ kiểm, token có thể bị **downgrade** thành bearer token.

## 4. Private key nằm ở đâu trên thiết bị?

Có nhiều mức độ bảo vệ khóa; không nên gọi chung tất cả là “hardware-backed”.

| Nơi giữ khóa | Lợi ích | Hạn chế cần hiểu |
|---|---|---|
| **Khóa phần mềm xuất được** | Tương thích nhiều nền tảng, dễ triển khai. | Malware, backup sai cách, log/debug hoặc sao chép file có thể làm lộ private key. |
| **OS keystore/keychain** | Hệ điều hành quản lý ACL và thao tác với khóa, có thể hạn chế xuất. | Không phải mọi khóa trong keystore đều bảo đảm nằm trong phần cứng; tùy API/device. |
| **Secure Enclave / TPM / TEE / StrongBox** | Có thể bảo vệ việc dùng private key và hạn chế xuất khỏi phần cứng. | Thuộc tính, thuật toán, chứng nhận và khả năng chống tấn công khác nhau giữa thiết bị. |
| **KMS/HSM từ xa** | Phù hợp confidential Client backend; quyền ký và audit tập trung. | Khóa nằm ở dịch vụ từ xa, **không đồng nghĩa thuộc về thiết bị cầm tay**. |
| **WebCrypto non-extractable key** | Giảm khả năng JavaScript lấy byte private key qua API thông thường. | Không chứng minh khóa hardware-backed; script bị XSS vẫn có thể gọi API ký nếu có quyền. |

**Non-exportable ≠ non-usable by an attacker.** Khóa không xuất được vẫn có thể bị **lợi dụng để ký** nếu attacker đã chiếm tiến trình, trình duyệt, hệ điều hành hoặc quyền gọi keystore. Vì vậy cần phân tích threat model ở cả hai mức: **trộm byte private key** và **lạm dụng khả năng ký trên thiết bị**.

### Đánh giá mức bảo vệ khóa

Các câu hỏi triển khai nên trả lời:

- Khóa sinh **trên thiết bị** hay được nhập/cấp từ hệ thống khác?
- Private key có thể **export/backup/sync** sang thiết bị mới không?
- API ký có bắt buộc **user presence/biometric/PIN** hay chỉ kiểm quyền của ứng dụng?
- Khóa có bị ảnh hưởng khi app được cài lại, đổi thiết bị, restore backup, reset hệ điều hành?
- Có **attestation** đáng tin chứng minh thuộc tính phần cứng/khóa không, và AS có thực sự kiểm nó không?
- Khi khóa không sử dụng được, app sẽ **đăng ký lại và xin token mới** thế nào?

Không giả định mọi thiết bị đều có phần cứng bảo mật hoặc mọi thuật toán DPoP/mTLS đều được hardware keystore hỗ trợ. Kiến trúc cần chọn **chính sách hỗ trợ và fallback** rõ ràng, không âm thầm bỏ sender binding khi API bảo mật không đáp ứng.

## 5. Sinh và đăng ký khóa theo vòng đời thiết bị

Một Client có thể tạo khóa riêng khi cài đặt hoặc lần đầu đăng nhập. Ví dụ:

```text
Installation I1:
  keypair K1 = generate_asymmetric_keypair()
  private K1 -> protected keystore / signing service
  public K1  -> dùng trong DPoP proof hoặc đăng ký theo policy

Installation I2 (thiết bị khác):
  keypair K2 mới, không tự chia sẻ private K1
```

Không nên dùng **một private key cố định cho mọi bản cài đặt ứng dụng**, bởi nếu một thiết bị bị xâm nhập có thể ảnh hưởng toàn bộ Client. Khóa **per-installation/per-device** giúp tách phạm vi ứng cứu, nhưng phải xác định giới hạn đăng ký và thu hồi theo từng tài khoản/tenant.

### Phân biệt hai kiểu sử dụng public key

- **DPoP:** public JWK thường được đặt trong **protected header của proof**; AS/RS tính **JWK thumbprint** và đối chiếu với binding lưu trong access token. Một AS có thể có quy trình đăng ký device key bổ sung, nhưng RFC 9449 không mặc định đòi thiết bị phải đăng ký một định danh phần cứng trước.
- **mTLS certificate-bound token:** AS/RS dùng **chứng chỉ Client đã được xác thực trên kết nối TLS** và thông tin thumbprint ràng buộc token. Quy trình cấp/chấp nhận chứng chỉ phụ thuộc PKI và chính sách mTLS.

**Biết public key không đủ để cấp token**. AS vẫn phải xác minh grant, Client, consent/subject (nếu có), audience, scope và mọi yêu cầu attestation/enrollment riêng. Không cho phép “tự khai khóa mới” để chiếm phiên/token của một người dùng khác.

### Đăng ký key theo tài khoản: khi nào cần?

Nếu ứng dụng cần tính năng **quản lý thiết bị đã đăng nhập**, có thể có bản ghi nội bộ:

```json
{
  "user_id": "user-demo-123",
  "client_id": "orders-mobile",
  "installation_id": "installation-demo-456",
  "key_thumbprint": "JWK_THUMBPRINT_DEMO",
  "status": "active",
  "created_at": "2030-01-01T00:00:00Z"
}
```

Đây là **schema ứng dụng minh họa**, không phải trường bắt buộc của OAuth hoặc chứng minh thiết bị thực. `installation_id` do Client tự khai **không phải danh tính thiết bị đáng tin**; AS cần ràng buộc với phiên đăng nhập/Client và chính sách enrollment trước khi coi bản ghi là được chấp thuận.

## 6. DPoP: thiết bị chứng minh sở hữu khóa khi xin token

Theo **RFC 9449**, Client tạo một **JWT DPoP proof**, được ký bằng private key mà Client kiểm soát. Khi gọi AS token endpoint, Client gửi proof qua header `DPoP`. AS xác minh proof rồi ràng buộc token được cấp với **JWK thumbprint** của public key.

### DPoP proof tại token endpoint

Protected header minh họa:

```json
{
  "typ": "dpop+jwt",
  "alg": "ES256",
  "jwk": {
    "kty": "EC",
    "crv": "P-256",
    "x": "PUBLIC_X_BASE64URL_DEMO",
    "y": "PUBLIC_Y_BASE64URL_DEMO"
  }
}
```

Payload proof minh họa:

```json
{
  "jti": "proof-token-req-unique-001",
  "htm": "POST",
  "htu": "https://auth.example.test/oauth2/token",
  "iat": 2000000000
}
```

Các tọa độ public key/ID/thời gian trên là **placeholder**, không phải khóa hay JWT có chữ ký thật. Proof tại token endpoint **không có `ath`** vì chưa có access token đang được trình để truy cập tài nguyên.

Request rút gọn:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: BASE64URL_HEADER.BASE64URL_PAYLOAD.BASE64URL_SIGNATURE

grant_type=authorization_code&code=CODE_DEMO&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=orders-mobile&code_verifier=VERIFIER_DEMO
```

**Đây là minh họa Client là public Client sử dụng PKCE.** AS còn phải kiểm authorization code chưa dùng, đúng Client/redirect URI và `code_verifier`. DPoP **không thay thế PKCE** hoặc xác thực người dùng.

Nếu AS chấp thuận grant và proof, nó có thể trả một **opaque access token đã ràng buộc DPoP**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opa_DEMO_DPOP_BOUND_TOKEN",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**`token_type: DPoP` là quan trọng.** Client và RS không được tùy tiện đổi thành Bearer scheme và bỏ qua proof chỉ vì access token nhìn giống một chuỗi opaque bình thường.

## 7. DPoP: chứng minh lại khi gọi Resource Server

Khi gọi API với DPoP-bound access token, thiết bị **tạo proof mới theo request** với private key tương ứng, rồi gửi **cả token và proof**.

Ví dụ proof dùng cho API đơn hàng:

```json
{
  "jti": "proof-resource-req-unique-002",
  "htm": "GET",
  "htu": "https://orders.example.test/orders/42",
  "iat": 2000000010,
  "ath": "BASE64URL_SHA256_ACCESS_TOKEN_DEMO"
}
```

`ath` gắn proof với **access token được trình trong request**. Nó là hash SHA-256 của chuỗi access token theo quy định DPoP, mã hóa Base64URL; **không phải hash của private key**, không phải JWT ID của token.

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opa_DEMO_DPOP_BOUND_TOKEN
DPoP: NEW_HEADER.NEW_PAYLOAD.NEW_SIGNATURE
```

### Resource Server phải kiểm gì?

1. **Xác minh token:** introspect opaque token qua AS đáng tin; `active` phải là Boolean `true`.
2. **Kiểm audience và scope:** ví dụ `aud` chứa `api://orders`, `scope` có `orders:read`; kiểm hạn và chính sách token.
3. **Kiểm metadata sender binding:** token được AS ràng buộc với đúng DPoP public key, không được silently downgrade.
4. **Xác minh chữ ký JWS của proof:** dùng public `jwk` trong protected header và thuật toán bất đối xứng được phép.
5. **Đối chiếu JWK thumbprint:** proof key phải khớp `cnf.jkt` đáng tin từ AS/token metadata.
6. **Kiểm request binding:** `htm` đúng method, `htu` đúng URI theo RFC 9449, `ath` khớp access token đang trình.
7. **Kiểm tính mới và chống replay:** `iat` trong cửa sổ cho phép, `jti` chưa được dùng trong thời gian này; kiểm nonce nếu RS yêu cầu.
8. **Phân quyền nghiệp vụ:** xác minh user/tenant/ownership, không chỉ token và chữ ký.

### Introspection metadata cho opaque token DPoP-bound

AS có thể cung cấp:

```json
{
  "active": true,
  "token_type": "DPoP",
  "client_id": "orders-mobile",
  "sub": "user-demo-123",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600,
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT_DEMO"
  }
}
```

Các trường metadata như `cnf.jkt` phụ thuộc profile và hợp đồng AS–RS; RFC 7662 yêu cầu `active`, nhưng **không tự bảo đảm mọi AS đều trả `cnf`**. Nếu API bắt buộc DPoP-bound token mà thiếu binding đáng tin, RS **không được coi đó là bearer token không ràng buộc rồi cho phép**.

### Điều không được nhầm

- **JWK thumbprint** xác định **khóa công khai** theo quy tắc chuẩn hóa JWK (RFC 7638), không chứng minh private key được lưu trong phần cứng.
- **Chữ ký proof** chứng minh có quyền sử dụng private key tại thời điểm ký; nếu malware điều khiển app và gọi API ký, proof vẫn có thể hợp lệ.
- **`active: true`** chỉ nói AS công nhận token; phải kiểm **binding với proof của request hiện tại**.

## 8. mTLS: thiết bị chứng minh sở hữu khóa chứng chỉ

**RFC 8705** mô tả **certificate-bound access tokens**. Với cơ chế này, access token được ràng buộc với chứng chỉ Client thông qua **thumbprint của chứng chỉ**, còn RS xác minh người trình token đang kết nối bằng **mTLS với chứng chỉ phù hợp**.

### Luồng mTLS khái niệm

```text
Thiết bị/Client:
  - có private key chứng chỉ X
  - trình chứng chỉ X qua mTLS với AS khi xin token

Authorization Server:
  - kiểm grant và các ràng buộc cần thiết
  - phát token A ràng buộc SHA-256 thumbprint của X

Khi Client gọi Resource Server:
  - thiết lập mTLS với chứng chỉ X
  - trình access token A
  - RS xác minh token active/scope/aud/exp
  - RS so thumbprint chứng chỉ TLS đã xác thực với binding của A
```

Ví dụ introspection (schema minh họa theo profile):

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "cnf": {
    "x5t#S256": "BASE64URL_CERT_SHA256_THUMBPRINT_DEMO"
  }
}
```

`x5t#S256` ở đây là **thumbprint của chứng chỉ**, khác `jkt` là **thumbprint public JWK** dùng trong DPoP.

### Điểm dễ nhầm: mTLS xác thực Client ở AS và sender binding ở RS

Một Client có thể dùng mTLS để **xác thực với token endpoint** mà AS vẫn cấp bearer token thông thường. Để có **mTLS-bound access token**, AS phải **ràng buộc token với chứng chỉ** và **RS phải kiểm lại sự khớp chứng chỉ khi token được trình**. Chỉ thấy kết nối mTLS trong log token endpoint không chứng minh mọi token sau đó đã certificate-bound.

### Hạn chế triển khai trên thiết bị

mTLS có thể khó vận hành ở môi trường browser/mobile và khi có TLS termination, certificate selection, certificate rotation hoặc mạng trung gian. Không nên mặc định **mọi reverse proxy đều chuyển tiếp bằng chứng chứng chỉ đáng tin cậy**. Nếu mTLS kết thúc ở gateway, backend không tự nhìn thấy chứng chỉ Client; kiến trúc phải đặt điểm kiểm sender binding đúng hoặc truyền ngữ cảnh đã được bảo vệ.

## 9. DPoP, mTLS và private_key_jwt khác nhau thế nào?

| Cơ chế | Bằng chứng private key | Token được ràng buộc bằng gì? | Bên bắt buộc xác minh |
|---|---|---|---|
| **DPoP (RFC 9449)** | JWT proof ký mỗi request, có `htm`/`htu`/`iat`/`jti` và `ath` khi gọi RS. | JWK thumbprint, thường `cnf.jkt`. | AS khi phát token, **RS khi sử dụng token**. |
| **mTLS-bound token (RFC 8705)** | Sở hữu private key chứng chỉ trong TLS handshake. | Thumbprint chứng chỉ, thường `cnf["x5t#S256"]`. | AS khi ràng buộc, **RS khi sử dụng token**. |
| **`private_key_jwt`** | JWT client assertion ký để xác thực OAuth Client tại AS. | **Không tự động** ràng buộc access token. | **AS/token endpoint**; RS chỉ kiểm sender binding nếu được triển khai riêng. |
| **PKCE (RFC 7636)** | `code_verifier` chứng minh Client nắm verifier của một authorization request. | Bảo vệ **authorization code exchange**, không phải mỗi lần dùng access token. | AS/token endpoint khi đổi code. |

**Không đánh đồng key ownership với xác thực user, chứng thực phần cứng hoặc Client authentication.** Các cơ chế có thể bổ sung cho nhau, nhưng mỗi cơ chế có mục đích và nơi kiểm riêng.

## 10. DPoP replay: khóa trên thiết bị không đủ nếu proof bị phát lại

Giả sử thiết bị có private key an toàn và đã tạo proof `P1` cho `GET /orders/42`. Nếu attacker sao chép **toàn bộ request gồm token + proof**, chữ ký, `ath`, `htm` và `htu` vẫn đúng khi request bị gửi lại nguyên gói.

Vì vậy, **DPoP còn yêu cầu kiểm tính mới và chống dùng lại proof**:

```text
T0: Client gửi access token A + DPoP proof P1 (jti=J1)
T1: RS kiểm đúng và ghi nhận J1 đã được sử dụng
T2: Attacker replay cùng A + P1
T3: RS kiểm replay store, phát hiện J1 đã dùng -> từ chối
```

### Replay store cần nguyên tử

Một khóa nội bộ của replay store có thể dựa trên:

```text
replay_id = HMAC(server_secret,
    encode_unambiguously(trusted_RS_namespace, jkt, jti))
```

Ghi `replay_id` bằng **insert-if-absent nguyên tử**, có TTL **bao phủ toàn bộ cửa sổ proof có thể được chấp nhận** kể cả chính sách clock skew. Nếu dùng Redis, có thể minh họa `SET replay_id used NX PX ttl_ms`. Hai node RS không được dùng hai bộ nhớ cục bộ độc lập khiến cùng `jti` qua hai cửa.

**Không dùng “đọc trước rồi ghi” với hai thao tác tách biệt**; một race condition có thể cho phép hai request cùng `jti` vượt kiểm. Khi replay store không khả dụng, RS phải **fail closed** đối với endpoint yêu cầu chống replay, không giả định chưa có `jti` trùng.

### Server nonce

Khi yêu cầu DPoP nonce, server gửi challenge để Client tạo proof mới chứa nonce. Ví dụ dạng response từ RS:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: SERVER_NONCE_DEMO
```

Nonce giúp kiểm soát freshness theo chính sách AS/RS, nhưng **không thay chữ ký, `jti`, `ath` hoặc key binding**. Với AS token endpoint, quy tắc phản hồi lỗi nonce khác RS protected resource; Client phải theo profile của endpoint đang gọi.

### Giới hạn: attacker chạy đua gửi proof chưa dùng

Nếu attacker lấy được **cả token và một proof mới trước khi RS dùng**, họ có thể cố gửi request **trước** Client hợp lệ. Replay store sẽ chặn bản sao thứ hai, nhưng không tự biết ai là bên chính chủ ở lần sử dụng đầu. DPoP cũng không trực tiếp ký toàn bộ request body. **TLS, bảo vệ Client, validation nghiệp vụ và idempotency** vẫn cần thiết.

## 11. Thiết bị có khóa nhưng bị chiếm quyền: những gì sender binding không giải quyết

Một token gắn khóa giải quyết mạnh nhất tình huống **kẻ tấn công chỉ có chuỗi token**, chứ không triệt tiêu mọi khả năng lạm dụng ở endpoint.

### Những tình huống cần đánh giá riêng

| Tình huống | Có thể xảy ra gì? | Cách giảm rủi ro |
|---|---|---|
| Raw access token bị lộ trong log, private key không lộ. | Attacker không tự tạo proof/chứng chỉ phù hợp. | Enforce sender binding ở RS, revoke token lộ, ngừng ghi credential. |
| Private key có thể export và bị sao chép. | Attacker có thể tạo proof mới từ nơi khác. | Ưu tiên non-exportable/hardware-backed nếu phù hợp, thu hồi/rotate khóa và token. |
| Malware điều khiển ứng dụng đang có quyền ký. | Có thể yêu cầu keystore tạo chữ ký hợp lệ dù khóa không xuất. | Bảo vệ thiết bị/app, phân quyền ký, xác nhận người dùng cho thao tác nhạy cảm khi khả thi. |
| Thiết bị bị mất nhưng còn mở khóa. | Kẻ giữ thiết bị có thể dùng phiên và khóa đã cấp. | Remote revoke phiên/token/đăng ký thiết bị, local lock và cơ chế phục hồi. |
| Public key bị thay trong enrollment. | Token có thể bị ràng buộc với khóa attacker. | Xác thực enrollment, ràng buộc user/Client/tenant và phát hiện thay khóa. |
| Attacker sao chép token cùng proof đã ký. | Có thể chạy đua lần dùng đầu hoặc replay nếu RS không lưu `jti`. | Freshness, replay store nguyên tử, nonce, TLS. |
| App XSS gọi được WebCrypto signing API. | Dù private key không extract được, script vẫn có thể ký/gọi API. | Ngăn XSS, CSP/isolated execution phù hợp, dùng BFF khi thích hợp. |

### Attestation là một lớp kiểm riêng

**Device attestation** có thể giúp AS đánh giá rằng khóa được sinh bởi một nền tảng/phần cứng nhất định, trạng thái phần mềm hoặc ứng dụng phù hợp, tùy hạ tầng được hỗ trợ. Nhưng attestation:

- **Không tự động có** trong DPoP hay mTLS OAuth;
- Có chuỗi tin cậy, hạn, freshness và rủi ro riêng cần kiểm;
- Không bảo đảm thiết bị vĩnh viễn sạch malware sau thời điểm attestation;
- Có thể ảnh hưởng quyền riêng tư vì định danh/thuộc tính thiết bị.

Vì vậy, **proof of possession** trả lời *“bên gửi có dùng được private key này?”*, còn **attestation** có thể giúp trả lời *“khóa/môi trường thuộc loại nào, dưới ràng buộc nào?”*. Cả hai **không trực tiếp chứng minh người đang cầm thiết bị là chủ tài khoản**.

## 12. Quản lý key rotation, mất thiết bị và khôi phục

Một cặp khóa trên thiết bị không nên được dùng mãi mà không có kế hoạch thay thế. Các trường hợp cần xử lý: đổi máy, gỡ cài đặt app, khóa bị hỏng, keystore reset, đổi chứng chỉ, nghi lộ khóa, tài khoản bị xâm nhập và khóa hết thời hạn sử dụng.

### Với DPoP-bound access token

Một token `A` gắn với thumbprint `jkt(K1)` **không thể chuyển thành token gắn `K2` chỉ bằng cách Client đổi header proof**:

```text
Token A:   bound_key = K1
Proof P2:  signed_with = K2
Result:    key thumbprint mismatch -> deny
```

Để thay thiết bị/khóa:

1. **Xác thực lại hoặc thực hiện luồng phục hồi/enrollment** mà AS cho phép.
2. Đăng ký/đánh giá public key mới theo chính sách và chứng minh quyền sở hữu khóa mới.
3. **Xin access token mới** được ràng buộc với `K2`, không “chỉnh sửa” token cũ ở Client.
4. Thu hồi/giảm hiệu lực token cũ gắn `K1` nếu có rủi ro mất khóa/thiết bị.
5. Điều chỉnh refresh token/session/registration của thiết bị cũ theo hợp đồng AS.
6. Kiểm các RS/gateway đã nhận trạng thái mới trong cửa sổ TTL/invalidation đã cam kết.

### Với mTLS-bound access token

Đổi chứng chỉ từ `X1` sang `X2` cũng làm thay thumbprint. RS phải từ chối token cũ gắn `X1` nếu Client chỉ còn chứng chỉ `X2`, trừ khi AS phát token mới đúng binding hoặc có cơ chế migration được thiết kế rõ ràng.

### Mất private key không đồng nghĩa quên mật khẩu

Nếu private key được tạo **non-exportable** và mất cùng thiết bị, AS không thể “lấy lại private key” từ public key, và Client không nên cố xuất nó qua một đường không an toàn. **Khôi phục truy cập** phải đi qua **xác thực/recovery flow** mới, sinh khóa mới và cấp lại token, với chính sách phòng chiếm tài khoản.

**Không fallback sang bearer token không ràng buộc** khi khóa bị mất chỉ để ứng dụng chạy tiếp, nếu API có yêu cầu bắt buộc sender-constrained token.

## 13. Quan hệ giữa device key và refresh token

Access token sống ngắn; refresh token có thể tồn tại lâu hơn. Nếu một thiết bị có token-bound access token nhưng refresh token bị lộ, attacker có thể thử xin token mới trừ khi AS có chính sách bảo vệ refresh token tương ứng.

### Những câu hỏi phải trả lời

- Refresh token có được **sender-constrained** với khóa của thiết bị không, hay chỉ áp dụng cho access token?
- AS có dùng **refresh token rotation** và **reuse detection** theo RFC 9700 không?
- Refresh token có gắn với **Client, session, grant và installation** cụ thể không?
- Khi thiết bị bị mất, thao tác thu hồi token của thiết bị có bao gồm **refresh token/family** liên quan không?
- Khi key K1 bị thay bằng K2, AS có yêu cầu **grant mới/consent/recovery** hay cho phép migration có xác thực?

### Một tình huống cần test

```text
Device I1 owns K1:
  access token A1 -> DPoP bound to K1
  refresh token R1 -> policy của AS

Attacker lấy R1 nhưng không có K1:
  nếu R1 cũng sender-constrained -> không vượt proof với key khác
  nếu R1 là bearer -> có thể thử refresh; cần rotation/reuse detection,
                       Client binding và chính sách bảo vệ khác
```

Không giả định **mọi refresh token tự động được ràng buộc khóa** chỉ vì access token trả về có `token_type=DPoP`; phải kiểm chính xác profile và chính sách AS. Nếu AS phát **DPoP-bound refresh tokens** theo RFC 9449, việc dùng refresh token cần proof phù hợp.

## 14. RS introspection, token storage và cache cần kết hợp thế nào?

Với opaque token, AS có thể lưu bản ghi nội bộ:

```json
{
  "token_lookup_tag": "HMAC_TOKEN_INDEX_DEMO",
  "client_id": "orders-mobile",
  "subject_id": "user-demo-123",
  "audiences": ["api://orders"],
  "scopes": ["orders:read"],
  "expires_at": "2030-01-01T00:10:00Z",
  "revoked": false,
  "binding_type": "DPoP",
  "jwk_thumbprint": "BASE64URL_JKT_DEMO"
}
```

Đây là **schema minh họa của Token Store**, không phải schema bắt buộc RFC 7662. Raw opaque access token không cần được lưu ở cột tra cứu; AS có thể dùng HMAC/hash index tùy threat model. Key thumbprint không phải raw private key.

### Đường kiểm chứng ở RS

```mermaid
sequenceDiagram
    autonumber
    participant D as Thiết bị sở hữu K1
    participant RS as Resource Server
    participant AS as Authorization Server
    participant Store as Token Store
    D->>D: Ký DPoP proof bằng K1
    D->>RS: Access token A + DPoP proof mới
    RS->>AS: Introspection A
    AS->>Store: Lookup, kiểm hạn, revoked, binding
    AS-->>RS: active=true, aud, scope, cnf.jkt
    RS->>RS: Verify proof chữ ký và cnf.jkt
    RS->>RS: Kiểm htm/htu/ath/iat/jti/nonce
    RS->>RS: Kiểm tenant và quyền trên tài nguyên
    RS-->>D: Kết quả được phép
```

**Introspection `active:true` không thay thế proof validation.** Ngược lại, một proof có chữ ký hợp lệ cũng **không thay** việc kiểm token còn active và được cấp cho RS đích.

### Cache introspection khác replay cache

| Loại cache | Lưu gì? | Giới hạn bảo mật |
|---|---|---|
| **Positive introspection cache** | Metadata token `active`, scope, aud, exp, `cnf`. | Tôn trọng AS, `Cache-Control: no-store`, TTL không vượt hạn token và ngân sách thu hồi. |
| **DPoP proof replay store** | Dấu định danh `jti`/key/RS đã được dùng. | Giữ đủ lâu đến hết cửa sổ proof hợp lệ; ghi nguyên tử, chia sẻ phù hợp giữa node. |
| **API response cache** | Dữ liệu nghiệp vụ trả cho user/tenant. | Không phát tán dữ liệu giữa các chủ thể; tuân thủ HTTP caching và quyền. |

**Không cache “proof đã được xác minh” để cho phép tái sử dụng cùng proof ở request sau.** Mỗi request DPoP phải chứng minh key possession với một proof mới. Không dùng một kết quả introspection active còn hạn như giấy phép bỏ sender-binding check.

### Khi AS không sẵn sàng

RS không được suy ra token active từ việc proof ký đúng. Nếu introspection timeout và không có cache hợp lệ được phép sử dụng, **fail closed**; có thể trả 503 theo hợp đồng API. Nếu replay store không thể xác minh tính duy nhất của `jti`, RS cũng không được âm thầm tắt chống replay để cho phép request.

## 15. Proxy, gateway và ranh giới “thiết bị sở hữu khóa”

Trong thực tế, RS có thể nằm sau CDN, reverse proxy, API Gateway hoặc service mesh. Điều này ảnh hưởng **điểm xác minh khóa**, không chỉ hướng đi của bearer token.

### DPoP qua gateway có đổi URL

Ví dụ Client ký proof:

```text
htm = GET
htu = https://api.example.test/orders/42
```

Gateway chuyển request vào backend:

```text
GET http://orders.internal.example.test/v1/orders/42
```

`htu` của DPoP proof phải được kiểm theo **URI public phù hợp quy tắc RFC 9449**, không đơn giản so với URL nội bộ sau rewrite. Nếu gateway kiểm DPoP, backend chỉ được tin kết quả qua **kết nối/ngữ cảnh nội bộ được chứng thực**. Nếu backend tự kiểm, nó phải có cách xác định public URI đáng tin; không lấy `X-Forwarded-Host` do Client tự khai làm nguồn quyết định.

### mTLS kết thúc tại gateway

Khi gateway kết thúc mTLS, backend không thấy trực tiếp chứng chỉ Client của kết nối bên ngoài. **`X-Client-Cert` hay `X-Client-Thumbprint` do Client gửi là dữ liệu giả mạo được.** Gateway phải strip header bên ngoài, xác thực cert thật và truyền kết quả qua trust boundary đã bảo vệ (ví dụ mTLS nội bộ, context có chữ ký/ràng buộc route).

### Audience của gateway khác audience RS đích

Token dành cho `api://orders` không được chấp nhận ở `api://payments` chỉ vì cùng hostname gateway. Cả **audience** và **sender binding** phải phù hợp với **tài nguyên/route thực tế**, theo mô hình gateway là RS hay xác minh thay backend.

## 16. Mã giả kiểm token-bound request tại Resource Server

Mục đích đoạn mã giả là thể hiện **thứ tự và điều kiện**, không phải thay thư viện JOSE, TLS hay OAuth middleware production.

```text
function authorize_device_bound_request(http_request):
    route = match_trusted_route(http_request)
    if route missing_or_unprotected_by_policy:
        return deny_by_default

    token, scheme = parse_exactly_one_authorization_header(http_request)
    if token missing_or_invalid:
        return 401

    result = introspect_from_trusted_AS_or_permitted_valid_cache(token)
    if result.unavailable_or_malformed:
        return 503   # Không thể xác minh, không được fail open
    if result.active is not boolean_true:
        return 401

    if result.issuer_or_tenant_not_accepted_by(route):
        return 401
    if not audience_contains_exact(result.aud, route.expected_audience):
        return 401
    if time_claims_invalid(result):
        return 401
    if not has_all_exact_scopes(result.scope, route.required_scopes):
        return 403

    if result.token_type == DPoP:
        if scheme != DPoP or result.cnf.jkt missing:
            return 401
        proof = parse_and_verify_JWS_proof(http_request.DPoP_header)
        if proof invalid_signature_or_invalid_claims:
            return 401
        if thumbprint(proof.public_jwk) != result.cnf.jkt:
            return 401
        if not proof_matches_request_method_URI_and_token_hash(proof):
            return 401
        if proof_too_old_or_nonce_invalid:
            return appropriate_DPoP_challenge_or_deny
        if not atomically_mark_new_proof_jti(proof):
            return 401

    else if result.binding_type == MTLS_CERT:
        if authenticated_client_cert_missing:
            return 401
        if sha256_thumbprint(authenticated_client_cert) !=
           result.cnf["x5t#S256"]:
            return 401

    else:
        if route.requires_sender_constrained_token:
            return 401
        if scheme != Bearer:
            return 401
        # Token bearer thuần chỉ được chấp nhận ở route policy cho phép.

    if not business_permission_allows(result.subject, route.resource):
        return 403
    return forward_or_execute_resource_request()
```

Trong một hệ thống production, **không dựa vào giá trị `token_type` tự khai bởi Client** để chọn nhánh. Nguồn AS/issuer đáng tin phải cung cấp **token type và binding metadata** theo hợp đồng. Nếu RS không được phép chấp nhận bearer token ở route nhạy cảm, một kết quả introspection thiếu `cnf` không tạo lý do “cho qua theo nhánh Bearer”.

### Kiểu lỗi cần phân biệt

| Lỗi | Phản hồi thường phù hợp | Ghi chú |
|---|---|---|
| Token không có/expired/revoked, sai audience. | 401 Unauthorized. | Không tiết lộ chi tiết người dùng hoặc private key. |
| Token hợp lệ nhưng không đủ scope/permission. | 403 Forbidden. | Không tự phát token quyền cao hơn. |
| DPoP proof không đúng khóa hoặc thiếu proof. | 401 với DPoP challenge phù hợp. | Không fallback Bearer. |
| Proof thiếu nonce bắt buộc. | Challenge `use_dpop_nonce` theo RFC 9449. | Client phải tạo proof mới chứa nonce. |
| Introspection AS timeout/5xx và không có cache hợp lệ. | Có thể 503 Service Unavailable. | Lỗi phụ thuộc, không kết luận token inactive. |
| Replay store của DPoP không ghi được. | Không cấp quyền, báo lỗi dịch vụ phù hợp. | Fail closed, không giả định jti chưa dùng. |

## 17. Bộ kiểm thử cho “thiết bị sở hữu khóa”

Giả sử Client cài đặt `I1` có key `K1` và token opaque `A1` được AS ràng buộc `jkt(K1)`; RS yêu cầu `orders:read` ở audience `api://orders`.

### A. Bảo vệ khóa và cấp token

| Trường hợp | Kết quả mong đợi |
|---|---|
| I1 tạo cặp khóa và bảo vệ private key bằng keystore theo policy. | Public key có thể dùng xác minh; private key không vô tình xuất vào log/backup. |
| Client yêu cầu token bằng DPoP proof hợp lệ, grant hợp lệ. | AS có thể cấp opaque token `token_type=DPoP` ràng buộc với `jkt(K1)`. |
| Client xin token bằng proof ký với `K2` nhưng yêu cầu tái sử dụng binding `K1` trái policy. | Không được AS tự gắn/chiếm khóa khác; kiểm grant/enrollment phù hợp. |
| AS tạo token nhưng không lưu binding metadata. | Không xem đó là DPoP-bound token hợp lệ trong API yêu cầu binding. |
| Một installation khác `I2` tạo `K2` độc lập. | Key/device registration và token của I2 phân tách với I1. |
| Attestation không có hoặc không tin cậy. | Không tự kết luận thiết bị hardware-backed; policy quyết định có cấp quyền không. |

### B. DPoP proof tại RS

| Trường hợp | Kết quả mong đợi |
|---|---|
| A1 active, đúng aud/scope, proof mới ký bằng K1, đúng `htm`/`htu`/`ath`. | Vượt kiểm token/binding, tiếp tục kiểm quyền đối tượng. |
| Attacker chỉ sao chép A1, tạo proof bằng K2. | **Từ chối** do `cnf.jkt` không khớp. |
| Attacker gửi A1 như `Authorization: Bearer`. | **Từ chối**, không downgrade sender binding. |
| Proof ký bằng K1 nhưng `ath` trỏ token B. | Từ chối vì proof không gắn với token đang trình. |
| Proof cho GET dùng lại với POST. | Từ chối `htm` sai. |
| Proof cho `/orders` dùng ở `/payments`. | Từ chối `htu`/audience sai. |
| Proof đã dùng lại với cùng `jti`. | Từ chối khi replay store xác nhận trùng. |
| Cùng proof gửi đồng thời tới hai node RS. | Chỉ một lần được reserve `jti` theo policy nguyên tử. |
| Proof bị thu thập **trước** lần dùng đầu. | Test mô phỏng first-use race; không tuyên bố DPoP loại bỏ hoàn toàn nguy cơ đó. |
| Proof hết cửa sổ thời gian, nonce sai. | Từ chối/challenge đúng profile, không bỏ check khi lỗi đồng hồ. |

### C. mTLS, vòng đời khóa và khả năng chịu lỗi

| Trường hợp | Kết quả mong đợi |
|---|---|
| mTLS-bound A1 trình bằng đúng certificate X1. | Có thể được chấp nhận nếu token và quyền khác hợp lệ. |
| A1 bị sao chép rồi trình bằng certificate X2. | Từ chối do thumbprint không khớp. |
| Gateway kết thúc mTLS, Client gửi `X-Client-Cert` giả. | Header không được tin; gateway/RS chỉ dùng chứng chỉ đã xác thực. |
| Thiết bị đổi key K1 → K2 nhưng vẫn gửi token A1. | Từ chối mismatch; cần token mới gắn K2. |
| Mất thiết bị/khóa, token cũ còn hạn. | Có recovery/enrollment và quy trình thu hồi token/refresh/grant theo policy. |
| Token hết hạn/đã thu hồi nhưng DPoP proof ký đúng. | Từ chối token, proof không phục hồi trạng thái active. |
| Introspection timeout, cache quá hạn. | Fail closed, không dùng chữ ký DPoP làm thay bằng chứng active. |
| Replay store unavailable. | Không cấp quyền ở route yêu cầu chống replay. |
| Gateway rewrite URL public, backend kiểm `htu`. | Xác minh theo trusted URI contract, không dựa header giả hoặc bỏ kiểm URI. |
| Attacker điều khiển app và gọi API ký bằng K1 không xuất được. | Threat model nhận diện rủi ro sử dụng khóa tại chỗ; cần bảo vệ endpoint và thiết bị. |

### Các câu hỏi tự kiểm tra

**1. Thiết bị có private key non-exportable có nghĩa attacker không bao giờ dùng được khóa không?**  
Không. Non-exportable có thể ngăn xuất byte khóa, nhưng mã độc có quyền thích hợp vẫn có thể **yêu cầu thao tác ký**; mức bảo vệ phụ thuộc platform và khả năng cô lập.

**2. Vì sao DPoP access token vẫn có thể là opaque?**  
Vì JWT được ký là **proof**, còn access token là credential AS phát, có thể là chuỗi ngẫu nhiên; AS lưu binding `cnf.jkt` và RS nhận metadata qua introspection.

**3. DPoP key thumbprint có xác minh thiết bị vật lý thật không?**  
Không. Nó xác định public key; một lớp enrollment/attestation riêng mới có thể hỗ trợ khẳng định về thiết bị nếu được triển khai đúng.

**4. AS cấp DPoP-bound token nhưng RS không kiểm DPoP proof thì sao?**  
Binding không được thực thi, access token có nguy cơ bị dùng như bearer token. Đây là lỗi thiết kế nghiêm trọng.

**5. Đổi private key có làm token cũ dùng được với proof mới không?**  
Không. Token gắn K1 phải đi kèm bằng chứng K1; với K2 cần token mới được AS cấp theo chính sách.

**6. Chữ ký DPoP có thay introspection cho opaque token không?**  
Không. DPoP chứng minh khóa và request binding; introspection xác minh trạng thái token, audience, scope, hạn và revocation.

## 18. Anti-pattern và cách tránh

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Gọi một key trong WebCrypto là “hardware-backed” không có chứng cứ. | Đánh giá sai mức bảo vệ. | Phân biệt non-extractable với hardware backing/attestation. |
| Dùng chung private key cho mọi thiết bị. | Một điểm lộ khóa ảnh hưởng nhiều installation. | Khóa riêng theo installation hoặc domain quyền phù hợp. |
| Cho Client tự báo “device_id hợp lệ” để cấp token. | Có thể giả thiết bị/chiếm phiên. | Enrollment có xác thực và ràng buộc với user/Client. |
| Chỉ kiểm `active: true` khi token có `cnf`. | Token bị lộ có thể được trình lại mà không có bằng chứng khóa. | Enforce DPoP/mTLS tại RS. |
| Tự downgrade DPoP token thành Bearer khi proof thiếu. | Bỏ sender binding. | Từ chối và trả challenge phù hợp. |
| Chỉ kiểm chữ ký proof, bỏ `jkt` hoặc `ath`. | Proof không chứng minh quyền dùng **token đang trình**. | So binding key và access token hash. |
| Tin `X-Client-Cert`, `X-DPoP-Verified` từ Internet. | Spoofing ranh giới tin cậy. | Strip header, mTLS nội bộ/ngữ cảnh có xác thực. |
| Replay store mỗi node một RAM riêng, không chống đua. | Proof có thể phát lại qua node khác. | Reserve `jti` nguyên tử trên store/chế độ nhất quán phù hợp. |
| Replay cache TTL ngắn hơn proof freshness window. | Proof cũ có thể được chấp nhận lại. | TTL bao phủ cửa sổ proof có thể dùng. |
| DPoP trên mobile rồi bỏ khóa trong backup/telemetry. | Private key có thể bị sao chép. | Keystore, quyền tối thiểu, không log/backup khóa nhạy cảm. |
| Mất khóa thì tắt binding để “cứu phiên”. | Token còn hạn trở thành bearer credential dễ bị lạm dụng. | Recovery, đăng ký key mới, phát token mới, thu hồi token cũ. |
| Cho rằng proof ký hợp lệ là user đã được xác thực. | Nhầm possession với identity/consent. | Đánh giá grant, user/tenant và quyền độc lập. |
| Dùng sender binding thay idempotency cho POST nhạy cảm. | Client hợp lệ có thể thực hiện nghiệp vụ trùng với proof mới. | Idempotency key, transaction và business constraint. |
| Dùng positive introspection cache quá `exp`/`no-store`. | Token hết hạn/thu hồi được chấp nhận sai. | TTL hữu hạn và chính sách độ trễ thu hồi. |

## 19. Checklist triển khai và ghi nhớ

Trước khi triển khai **thiết bị sở hữu khóa** trong hệ thống OAuth opaque token:

1. **Xác định đúng mục tiêu:** cần chống token bị sao chép, chứng minh máy cụ thể, bảo đảm phần cứng hay xác thực user? Đó là các yêu cầu khác nhau.
2. **Tạo khóa bằng phương tiện tin cậy**, bảo vệ private key, hiểu rõ khả năng export/backup/attestation thực tế của nền tảng.
3. **Không dùng định danh thiết bị tự khai** làm bằng chứng sở hữu khóa; enrollment gắn user/Client/tenant phải được xác thực.
4. **AS phát sender-constrained token có metadata binding đáng tin**; opaque token có thể lưu `cnf.jkt` hoặc `cnf["x5t#S256"]` theo profile.
5. **RS kiểm token độc lập:** `active`, issuer/tenant, scope, audience, expiration, revocation và quyền dữ liệu.
6. **RS kiểm bằng chứng possession** cho request/kết nối hiện tại; không chỉ bật DPoP/mTLS ở token endpoint.
7. **DPoP phải kiểm đầy đủ** chữ ký, `typ`/`jwk`, `htm`/`htu`, `ath` tại RS, `iat`/`jti`/nonce, `cnf.jkt` và replay store nguyên tử.
8. **mTLS-bound token kiểm certificate thumbprint**, không tin header chứng chỉ tự khai khi qua proxy.
9. **Thiết kế vòng đời key:** rotation, thiết bị bị mất, khóa hỏng/compromised, grant/recovery và thu hồi token/refresh liên quan.
10. **Kiểm giới hạn bảo vệ:** XSS/malware vẫn có thể dùng khả năng ký tại chỗ, first-use proof race và side effect nghiệp vụ cần lớp phòng vệ riêng.
11. **Xây dựng trust boundary gateway/backend**, đồng nhất URI public cho DPoP, tránh token dùng sai audience/API.
12. **Cache và lỗi phải fail closed**, bảo vệ raw token và private key khỏi log, debug, APM/telemetry; đo độ trễ thu hồi.

**Ghi nhớ cốt lõi:** **Thiết bị sở hữu khóa** trong token binding nghĩa là bên trình access token cần **chứng minh khả năng sử dụng private key/chứng chỉ tương ứng với binding do AS cấp**, chứ không chỉ có chuỗi token. **DPoP và mTLS** cung cấp hai cách sender-constraining khác nhau; cả hai đều có thể dùng với **opaque access token**. Nhưng khóa nằm trên thiết bị không tự chứng minh thiết bị đáng tin hoặc người dùng chính chủ, cũng không thay **introspection, scope, audience, hạn, thu hồi, chống replay và phân quyền nghiệp vụ**.

### Tài liệu tiêu chuẩn

- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
