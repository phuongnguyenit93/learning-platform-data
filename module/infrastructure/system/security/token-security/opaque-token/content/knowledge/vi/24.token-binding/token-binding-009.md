# Đánh đổi triển khai

## 1. Bài toán kiến trúc: bảo vệ token bị đánh cắp đến mức nào?

Trong OAuth 2.0, **Bearer access token** là credential mà bên nắm được token có thể trình cho **Resource Server (RS)** để yêu cầu truy cập. Với **opaque access token**, chuỗi token không chứa thông tin mà RS được phép tự giải mã; RS thường xác minh token qua **introspection** tại **Authorization Server (AS)** theo RFC 7662. Nhưng token khó đoán **không đồng nghĩa khó bị sử dụng lại sau khi bị lộ**: nếu attacker có được token và token vẫn active, họ có thể gửi token đến API đúng audience.

**Token binding** theo nghĩa thực hành trong bài này là **ràng buộc việc sử dụng access token với một bằng chứng về bên gửi**, chẳng hạn khóa mật mã hoặc chứng chỉ client, thay vì chỉ yêu cầu giữ chuỗi token. Trong OAuth hiện đại, hai cơ chế tiêu biểu là:

- **DPoP — Demonstrating Proof of Possession (RFC 9449):** client ký một proof JWT cho request bằng private key; AS ràng buộc token với public key tương ứng; RS xác minh proof, token binding và freshness.
- **mTLS certificate-bound access token (RFC 8705):** AS gắn token với chứng chỉ client; RS xác minh chứng chỉ client đã dùng khi thiết lập kết nối TLS khớp binding của token.

**Điểm cần phân biệt:** “Token Binding” cũng là tên một cơ chế/protocol lịch sử riêng trong HTTP/TLS; bài này dùng *token binding* theo nghĩa rộng là **sender-constrained OAuth access tokens**, không ngầm cho rằng trình duyệt đang hỗ trợ giao thức HTTP Token Binding lịch sử.

Ví dụ attacker lấy được một opaque token `T1` từ log:

~~~text
Không sender-constraining:
  attacker có T1 -> Authorization: Bearer T1
  RS kiểm tra active/aud/scope, có nguy cơ coi là caller hợp lệ.

DPoP-bound token:
  attacker có T1 nhưng không có private key K1.
  Attacker ký proof bằng K2 -> public key không khớp binding K1.
  RS từ chối.

mTLS-bound token:
  attacker có T1 nhưng không có private key của certificate C1.
  RS không nhận được certificate C1 đã xác thực.
  RS từ chối.
~~~

Token binding **làm giảm giá trị của việc đánh cắp riêng chuỗi token**, nhưng tăng chi phí phát triển, quản lý khóa/chứng chỉ, hỗ trợ client, proxy, cache, xác minh và xử lý lỗi. Đây chính là **đánh đổi triển khai** cần được quyết định theo threat model.

Bài thuộc chương **Token binding** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Nội dung kết nối opaque access token, JWT, introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi để giúp lựa chọn cơ chế token binding có lợi ích thực chất.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **Bearer**, **DPoP** và **mTLS-bound** về bằng chứng cần trình khi gọi RS.
2. Nêu được **điều kiện AS–RS** để ràng buộc một **opaque token** với khóa/chứng chỉ.
3. Đánh giá **độ phức tạp của proof verification, key rotation, replay store, gateway và multi-region**.
4. Ước lượng tác động đến **latency, availability, chi phí và rủi ro vận hành**.
5. Xây dựng lộ trình migration từ Bearer sang sender-constrained token có kiểm thử và rollback an toàn.

## 2. “Binding” có thể có nhiều nghĩa, không được đánh đồng

Trong kiến trúc OAuth thường có nhiều quan hệ ràng buộc:

| Loại ràng buộc | Ví dụ | Nó giải quyết gì? | Có đủ chống stolen-token replay không? |
| --- | --- | --- | --- |
| **Issuer binding** | Chỉ tin `iss=https://auth.example.com` | Không nhận token từ AS lạ | **Không** |
| **Audience/resource binding** | Token `aud=Orders API` | Không dùng token Orders ở Payments | **Không** khi attacker gọi đúng Orders |
| **Scope/grant binding** | Chỉ `orders.read` | Giới hạn hành động được ủy quyền | **Không**, attacker vẫn có quyền đó |
| **Client/grant metadata binding** | AS ghi `client_id`/`sub` | Biết token được cấp cho client/chủ thể nào | **Không**, nếu RS chỉ thấy token |
| **Sender-constraining** | `cnf.jkt` DPoP hoặc `cnf.x5t#S256` mTLS | Cần chứng minh possession của khóa/chứng chỉ | **Có thể giảm đáng kể** nguy cơ chỉ lộ token |
| **Business object binding** | Chỉ cho sửa đơn của đúng tenant | Ngăn BOLA/IDOR | **Không** nếu attacker có cùng quyền chủ thể |
| **Operation binding** | Idempotency key cho POST | Ngăn side effect trùng khi retry | Không phải xác thực sender |

Trong một thiết kế tốt, các lớp **bổ sung cho nhau**, không thay nhau.

Ví dụ token được AS cấp cho `orders.read`, audience Orders, có DPoP binding:

- RS kiểm tra DPoP key binding → caller có khóa phù hợp.
- RS kiểm tra audience → token dành cho Orders.
- RS kiểm tra scope → chỉ được đọc.
- RS kiểm tra `exp`/revocation → token còn hiệu lực.
- RS kiểm tra ACL/tenant → người dùng được đọc chính đơn hàng đó.

**DPoP không thể thay quyền nghiệp vụ**: một client hợp pháp vẫn có thể cố đọc đơn của người khác, và có key cũng không làm hành động đó hợp lệ.

## 3. Bảng quyết định nhanh: Bearer, DPoP hay mTLS?

| Tiêu chí | Opaque Bearer không sender constraint | Opaque DPoP-bound | Opaque mTLS certificate-bound |
| --- | --- | --- | --- |
| Credential tại RS | Chuỗi `Authorization: Bearer` | `Authorization: DPoP` + proof ký | Có thể dùng `Authorization: Bearer` + TLS client certificate đã xác thực |
| Bảo vệ khi **chỉ token text** bị lộ | Yếu | Tốt hơn: thiếu private key thì không tạo được proof khớp binding | Tốt hơn: thiếu private key của cert thì không xác thực mTLS đúng binding |
| Thay đổi OAuth client | Nhẹ | Cần sinh/giữ khóa, ký proof theo request, xử lý nonce | Cần chứng chỉ/private key, TLS client-auth và lifecycle |
| Thay đổi AS | Cấp token bình thường | Xác minh proof khi phát hành, lưu binding `jkt`, token type | Xác minh cert và lưu binding `x5t#S256` |
| Thay đổi RS | Introspection + authorization | Thêm proof JWT validation, thumbprint binding, replay check | Thêm mTLS client cert validation và đối chiếu binding |
| Multi-instance replay state | Không có proof `jti` | **Cần giải pháp chống dùng lại proof** trong freshness window | TLS handshake cung cấp possession; không có DPoP `jti` mặc định |
| API gateway/proxy | Dễ triển khai hơn | Phải giữ được effective method/URI, proof và trust boundary | TLS termination làm việc xác thực cert phức tạp |
| Browser/public client | Đơn giản về truyền token, rủi ro JS/XSS | Có thể phù hợp nếu có WebCrypto và thư viện/AS/RS hỗ trợ | Thường khó tích hợp UX và certificate deployment |
| Backend/service-to-service | Dễ nhưng bearer theft rủi ro | Tốt nếu service quản lý khóa và proof | Thường phù hợp nơi đã có PKI/service mesh đúng thiết kế |
| Độ phức tạp vận hành | Thấp hơn | Trung bình–cao (proof/nonce/replay/clock/key) | Trung bình–cao (PKI, cert rotation, TLS topology) |
| Failure modes đặc thù | AS/cache outage, token leakage | Clock skew, nonce loop, replay-store outage, bad URI mapping | Expired cert, CA/truststore, TLS termination, rollover |
| Khả năng chặn client hợp pháp bị xâm nhập | Hạn chế | Hạn chế nếu attacker dùng được ký proof hoặc trộm cả private key | Hạn chế nếu attacker điều khiển service hoặc lấy được private key |

**Không có “thắng tuyệt đối”.** Nếu client chạy trong backend có hạ tầng PKI tốt, mTLS có thể ít phức tạp hơn việc tự triển khai DPoP proof store. Với native/mobile hoặc browser public client, DPoP có thể khả thi hơn mTLS, nhưng chi phí bảo vệ khóa và xử lý XSS vẫn cần đánh giá.

### 3.1. Điểm cân bằng tổng quát

~~~text
Lợi ích = giảm nguy cơ sử dụng token bị lộ
Chi phí = thay đổi client/AS/RS + PKI hoặc proof verification
        + trạng thái replay + vận hành + hỗ trợ lỗi

Chọn sender-constraining khi lợi ích bảo mật theo threat model
vượt rõ chi phí và rủi ro triển khai mới.
~~~

Đây là **khung ra quyết định**, không phải công thức số định lượng chuẩn hóa.

## 4. Cơ chế kỹ thuật mTLS-bound token

**RFC 8705** mô tả mTLS client authentication và certificate-bound access token. Với certificate-bound access token, AS cấp token kèm binding đến **chứng chỉ client**, thường bằng SHA-256 thumbprint của certificate. Khi gọi RS, client phải trình chứng chỉ tương ứng qua **TLS mutual authentication**.

### 4.1. Luồng cấp và sử dụng

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client có cert C1/private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: mTLS tới token endpoint theo AS policy
    AS->>AS: Xác thực/kiểm tra cert, quyết định grant
    AS->>AS: Gắn thumbprint C1 vào access token metadata
    AS-->>C: Opaque access token T1 (certificate-bound)
    C->>RS: mTLS + Authorization: Bearer T1
    RS->>AS: Introspection T1 qua kênh tin cậy
    AS-->>RS: active=true, aud, scope, cnf.x5t#S256
    RS->>RS: So certificate từ TLS với thumbprint đã xác minh
    RS->>RS: Kiểm tra aud, scope, exp, ACL
    RS-->>C: Trả API response nếu đạt policy
~~~

Mô hình response introspection **có binding**:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "client_id": "warehouse-worker",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "thumbprint-base64url-example"
  }
}
~~~

**Lưu ý chuẩn:** `active` là trường Boolean bắt buộc trong phản hồi RFC 7662 thành công, còn `cnf` là metadata binding theo profile/extension như RFC 8705, **không phải field tự xuất hiện ở mọi introspection response**. AS và RS phải có hợp đồng xác định token type/binding/metadata; RS không tự tin một `cnf` do HTTP client gửi.

### 4.2. Đánh đổi của mTLS

**Lợi ích:**

- Chỉ lộ chuỗi token không đủ để trình token nếu RS thực thi certificate binding.
- Có thể tận dụng **PKI, cert issuance, renewal, service identity** sẵn có.
- Không cần lưu `jti` cho từng HTTP request như DPoP; private key được chứng minh ở tầng TLS.
- Phù hợp các dịch vụ quản lý hạ tầng tập trung, nơi cert rollout và TLS termination được kiểm soát.

**Chi phí:**

- Provisioning chứng chỉ, private key, CA/trust chain và rotation cho nhiều client.
- TLS handshake/configuration, ingress/gateway và nơi chấm dứt TLS cần đồng nhất.
- Client public/browser có thể không hỗ trợ UX cert hoặc ràng buộc key thuận tiện.
- Gateway offload phải chuyển **bằng chứng certificate đã xác thực** đến RS mà không cho client giả mạo.
- Rotation cert có thể làm token cũ bound vào cert cũ **không còn dùng được**, dù `exp` chưa tới.

### 4.3. Phân biệt mTLS token binding với mTLS client authentication

AS có thể xác thực client bằng mTLS khi client xin token. Điều này **không tự bảo đảm** access token đã được certificate-bound hoặc RS đang kiểm tra cert.

Hai hợp đồng khác nhau:

1. **Client authentication tại AS:** ai được phép lấy token?
2. **Certificate-bound access token tại RS:** ai có chứng chỉ tương ứng được phép dùng token đã cấp?

Nếu RS chỉ introspect `active:true` rồi cho truy cập mà **không so cert**, cơ chế sender-constraining đã bị bỏ qua.

## 5. Cơ chế kỹ thuật DPoP-bound token

**RFC 9449** dùng cặp khóa bất đối xứng và một **DPoP proof JWT** được ký theo request. AS ràng buộc access token với public-key thumbprint; RS xác minh proof mới, token binding và chính sách request.

### 5.1. Luồng cấp và gọi API

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Public hoặc Confidential Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>C: Sinh/lấy key pair K1
    C->>AS: Token request + signed DPoP proof
    AS->>AS: Validate proof, client/grant; bind key K1
    AS-->>C: access_token T1, token_type=DPoP
    C->>C: Tạo proof mới cho GET Orders
    C->>RS: Authorization: DPoP T1 + DPoP: signed proof
    RS->>AS: Introspect opaque token T1
    AS-->>RS: active, scope, aud, cnf.jkt
    RS->>RS: Validate proof + thumbprint + jti/iat/htm/htu/ath
    RS-->>C: API response sau authorization
~~~

Token response ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ot_dpop...illustrative-reference",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders.read"
}
~~~

Protected resource request:

~~~http
GET /api/orders/123 HTTP/1.1
Host: api.example.com
Authorization: DPoP ot_dpop...illustrative-reference
DPoP: <signed-dpop-proof-jwt>
~~~

Payload DPoP proof minh họa:

~~~json
{
  "jti": "b741d0f6-7f13-4c95-896d-3bd03b42b93e",
  "htm": "GET",
  "htu": "https://api.example.com/api/orders/123",
  "iat": 1893455200,
  "ath": "base64url-sha256-of-access-token"
}
~~~

Các điểm phải kiểm tra:

- JWT proof được ký bằng khóa phù hợp, `typ=dpop+jwt` và thuật toán được cho phép.
- `htm` đúng HTTP method; `htu` đúng target URI theo quy tắc RFC 9449 (không tùy tiện so full URL gồm query/fragment).
- `ath` là hash của **access token được trình ở RS**.
- `iat` trong freshness window; `nonce` hợp lệ **nếu server yêu cầu**.
- `jti` chưa từng được chấp nhận trong replay window; cần atomic uniqueness.
- Public-key thumbprint proof khớp binding đáng tin từ AS cho access token.
- Token vẫn active, issuer/audience/scope/expiry/ACL hợp lệ.

**Quan trọng:** DPoP proof tự ký **không** đủ chứng minh sở hữu token. Nếu RS quên đối chiếu public-key thumbprint trong proof với binding được AS gắn vào token, attacker có thể dùng token bị lộ và tự tạo key khác để ký proof.

### 5.2. Đánh đổi của DPoP

**Lợi ích:**

- Không yêu cầu TLS client certificate hoặc PKI riêng cho từng browser/mobile client.
- Proof gắn với method, resource URI và access token; giúp giảm nguy cơ replay riêng chuỗi token hoặc proof sang request khác.
- Có thể triển khai với các client có thư viện JWT signing/WebCrypto/native keystore phù hợp.

**Chi phí:**

- Client phải giữ private key an toàn và ký proof cho mỗi request.
- RS phải kiểm tra JWT proof ngoài introspection và duy trì freshness/replay state.
- Proxy/URL rewrite cần xác định effective URI chính xác; sai sẽ gây `htu` mismatch.
- Đồng hồ lệch, nonce challenge, mạng chậm và retry cần xử lý có hợp đồng.
- Multi-instance/multi-region replay uniqueness làm tăng chi phí trạng thái tập trung.
- Không ngăn hoàn toàn XSS tại client có thể sử dụng API ký, hoặc attacker chiếm được cả token và private key.

### 5.3. Đánh đổi khi dùng opaque DPoP token

Với JWT access token, key binding có thể được đưa vào claims đã được ký, theo profile áp dụng. Với **opaque access token**, RS phải nhận binding từ một nguồn đáng tin cậy, thường qua **introspection**:

~~~json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/orders"],
  "scope": "orders.read",
  "exp": 1893456000,
  "cnf": {
    "jkt": "public-jwk-thumbprint-example"
  }
}
~~~

`cnf.jkt` minh họa metadata theo profile/extension sender-constrained token, **không phải mặc định của mọi AS hỗ trợ RFC 7662**. AS cần phát hành đúng binding và RS phải biết đọc/kiểm tra đúng. Nếu response chỉ có `active:true` và scope nhưng thiếu key binding **trong một token được yêu cầu DPoP**, RS phải từ chối hoặc xử lý theo hợp đồng đặc biệt được chứng minh an toàn; không biến nó thành Bearer.

## 6. Đánh đổi về mức độ bảo mật: chống cái gì, không chống cái gì?

### 6.1. Ma trận kẻ tấn công

| Kẻ tấn công đạt được | Bearer | DPoP-bound | mTLS-bound |
| --- | --- | --- | --- |
| Chỉ lấy được access token text | Có cơ hội sử dụng token trong thời hạn | Không tạo được proof từ khóa bound | Không chứng minh được cert bound |
| Lấy được token và public key/cert public | Có cơ hội | Public key **không đủ** để ký | Cert public **không đủ** cho mTLS possession |
| Lấy được token và private key tương ứng | Có cơ hội | Có thể tạo proof mới | Có thể xác thực TLS đúng binding |
| XSS chiếm origin có quyền ký proof | Có thể đánh cắp hoặc sử dụng token | Có thể kích hoạt ký request dù khóa non-extractable | Tùy mô hình client/chứng chỉ |
| Backend bị điều khiển hoàn toàn | Có thể lạm dụng credential | Khó ngăn nếu attacker dùng được key/service | Khó ngăn nếu attacker dùng được cert/service |
| Token sai audience hoặc đã revoked | RS phải từ chối | RS phải từ chối | RS phải từ chối |
| Client được xác thực nhưng cố sửa dữ liệu không thuộc quyền | Cần ACL/BOLA | Vẫn cần ACL/BOLA | Vẫn cần ACL/BOLA |

**Sender-constraining không phải user authentication mới** và không thay thế bước đánh giá grant. Nó giúp chứng minh **request đang đến từ bên nắm được khóa/chứng chỉ bound với token**, không chứng minh người dùng thực tế đang chủ động bấm nút và không bị malware.

### 6.2. Các lớp bảo vệ luôn cần

1. **TLS:** ngay cả DPoP/mTLS-bound token vẫn phải được truyền trên kênh bảo mật, tránh lộ request metadata.
2. **Issuer/audience:** một token Payments không được dùng tại Orders và ngược lại.
3. **Scope:** token chỉ cho phép những thao tác đã được cấp.
4. **Thời hạn:** không chấp nhận token sau `exp`; với opaque token, AS/RS có hợp đồng hạn dùng rõ.
5. **Thu hồi:** khi token hoặc khóa/chứng chỉ bị lộ, có cơ chế invalidate trước hạn.
6. **ACL/tenant:** mỗi request và đối tượng được phân quyền riêng.
7. **Logging/privacy:** không để raw token, DPoP proof, private key hay certificate private material vào log.
8. **Idempotency:** DPoP proof mới không ngăn POST được cố ý gửi lại và gây side effect trùng.

## 7. Đánh đổi giữa bảo mật và độ phức tạp client

### 7.1. Browser SPA

DPoP có thể dùng trong browser hỗ trợ WebCrypto và các thư viện/giao thức liên quan. Tuy nhiên:

- Key phải được tạo/lưu theo chính sách của origin; cần xét page reload, tab sync và logout.
- `non-extractable CryptoKey` giúp giảm khả năng **xuất** private key qua JS API, **không** ngăn XSS sử dụng chính khóa đó để ký request trong origin bị chiếm.
- Browser có thể sleep hoặc thay đổi thời gian local; cần xử lý nonce/freshness/clock skew.
- Một key gắn với session có thể mất khi browser xóa storage; cần quy tắc xin token mới.
- Cross-origin API phải có CORS phù hợp cho `Authorization`/`DPoP` headers, nhưng CORS **không** thay RS authentication.

Nếu threat model ưu tiên tránh đưa access token vào JavaScript, **Backend For Frontend (BFF)** giữ token ở backend và browser dùng session cookie có thể đáng cân nhắc hơn việc bắt SPA tự quản lý DPoP keys.

### 7.2. Mobile/native app

DPoP có thể tận dụng OS keystore/Secure Enclave/Android Keystore để giữ private key không xuất được; mức bảo vệ thực tế phụ thuộc thiết bị, API/attestation và threat model.

Các câu hỏi vận hành:

- Khóa có bị mất khi uninstall, đổi máy hoặc backup/restore không?
- Người dùng chuyển thiết bị có cần xin token mới không?
- Thư viện HTTP có tự ký proof cho redirect/retry đúng request không?
- Có loại client cũ nào không hỗ trợ DPoP nonce hoặc ký proof tương thích không?
- Khi token còn `exp` nhưng key đã mất, client có luồng authorization/grant recovery an toàn không?

**Không dùng device ID, IMEI hoặc IP address làm bằng chứng mật mã thay private key.** Những định danh có thể bị giả hoặc thay đổi và mang rủi ro riêng tư.

### 7.3. Confidential backend/service-to-service

Với backend do tổ chức vận hành, mTLS có thể hợp lý nếu đã có PKI/service mesh:

- Cert issuance/renewal được tự động hóa.
- Service identity gắn với workload, không phụ thuộc browser UX.
- HSM/KMS hoặc volume secret được kiểm soát theo môi trường.
- Chính sách mTLS giữa client–gateway–RS đã rõ.

DPoP cũng có thể dùng cho service nếu hạ tầng ký JWT tốt, nhưng cần vận hành `jti` replay store và proof signing per request. **Không nên thêm DPoP chỉ vì muốn có nhiều lớp hơn nếu rủi ro đã được giải quyết bằng certificate-bound tokens và PKI đáng tin.**

### 7.4. Tổ chức có nhiều SDK và đối tác

Nếu có các client của đối tác:

- Một số SDK chỉ hỗ trợ Bearer; bắt buộc chuyển ngay có thể làm gián đoạn tích hợp.
- mTLS cần quy trình cấp/đổi chứng chỉ ngoài tổ chức.
- DPoP cần tài liệu về proof format, URI canonicalization, nonce/retry, key rotation và test vectors.
- Cần chính sách deprecation/versioning và khả năng phát hiện client **đang thực sự dùng binding**, không chỉ đã đăng ký.

Nên cân nhắc phân khúc client theo rủi ro, cấp năng lực và lộ trình nâng cấp, thay vì bật sender-constraining toàn bộ API trong một lần phát hành.

## 8. Quản lý khóa, chứng chỉ và vòng đời token: chi phí ẩn lớn nhất

Sender-constraining chỉ có ý nghĩa khi **private key hoặc certificate private key** thật sự được bảo vệ trong vòng đời client. Nếu key luôn được xuất ra cùng access token vào một file plaintext, attacker đánh cắp file đó có thể có **cả token và khả năng tạo proof**, làm giảm phần lớn lợi ích của binding.

### 8.1. Sinh và lưu khóa DPoP

Mô hình:

~~~text
key_pair = generate_asymmetric_key_pair(approved_algorithm)
private_key = store_with_client_appropriate_protection()
public_jwk = export_public_key_only(key_pair)

as_token_request = create_signed_dpop_proof(private_key, token_endpoint)
response = AS.issue_bound_token(as_token_request)

persist_access_token_and_key_reference_under_same_security_context()
~~~

**Không** gửi private key vào DPoP proof. Proof JWT mang public JWK theo RFC 9449 và chữ ký của private key. Public JWK có thể đọc được; đó không phải bí mật.

Các lựa chọn lưu key:

| Môi trường | Lựa chọn phù hợp để đánh giá | Đánh đổi |
| --- | --- | --- |
| Browser | WebCrypto non-extractable CryptoKey, session strategy | Không chống JS độc hại dùng khóa khi origin bị chiếm; lifecycle qua tab/reload |
| Android/iOS | Hệ điều hành keystore, hardware-backed key nếu có | Device fragmentation, backup/restore, reset key |
| Backend | KMS/HSM hoặc secret storage có RBAC | Latency ký, chi phí, availability của signer |
| Container/microservice | Workload identity + managed key store | Khóa xoay vòng cùng pods, quyền gọi signer và triển khai đa vùng |
| Third-party SDK | Thư viện signing và secure storage có tài liệu | Khó kiểm soát môi trường đối tác, nhiều phiên bản client |

Key rotation phải thống nhất với token binding. **Không thể cứ thay private key rồi tiếp tục sử dụng DPoP-bound token cũ** nếu token vẫn bound vào public key trước đó.

### 8.2. Chiến lược đổi khóa DPoP

Giả sử access token `T1` bound với `K1`.

~~~text
T1 -> cnf.jkt = thumbprint(K1)

Client đổi sang key pair K2.

Proof ký bằng K2 + T1:
    thumbprint(K2) != cnf.jkt(T1)
    => RS phải từ chối
~~~

Cách chuyển thường là **xin token mới bound với K2** thông qua một grant/refresh/authorization flow mà AS cho phép. Không tự thay metadata binding trên RS hay tin proof K2 chỉ vì client khai "khóa mới".

Khi refresh token cũng sender-constrained, phải tuân chính sách binding của refresh token và token endpoint. Không giả định refresh token bound với K1 sẽ luôn được dùng để phát token bound với K2 chỉ vì client muốn rotate.

Một kế hoạch rotation nên trả lời:

1. Khi nào client tạo key mới (logout, định kỳ, phát hiện rò rỉ, thiết bị thay đổi)?
2. Token đang sống bound với key cũ có được tiếp tục dùng trong overlap window hay phải revoke?
3. Ai được phép thay binding và bằng chứng cần cung cấp là gì?
4. Nếu token mới đã cấp nhưng client mất kết nối trước khi lưu key/token, recovery thế nào?
5. Nếu key bị compromise, phải revoke những access/refresh tokens nào và cache RS mất bao lâu để biết?

### 8.3. Vòng đời certificate của mTLS

Với certificate-bound token, rotation thường phức tạp hơn vì còn PKI:

- Certificate được cấp và xác thực theo CA/trust policy.
- Có thời điểm `notBefore`/`notAfter`, chain và revocation policy của PKI.
- RS/gateway phải có truststore hiện hành và xác minh client-auth.
- Token bound với thumbprint cert C1 **không tự khớp** cert C2 khi rotate.
- Một workload có thể triển khai cuốn chiếu nhiều pods đang dùng C1 và C2.

~~~text
Certificate C1, private key K1
Access token T1 bound tới thumbprint(C1)

Cert rotate sang C2, K2
Access token T2 bound tới thumbprint(C2)

RS thấy:
  request T1 + cert C1 -> có thể hợp lệ trước khi C1/token hết hạn
  request T1 + cert C2 -> binding mismatch, từ chối
  request T2 + cert C2 -> có thể hợp lệ nếu policy khác đạt
~~~

Nếu tổ chức muốn không có downtime, cần phối hợp **cert rollout, truststore, token issuance và cache**. Có thể tồn tại một overlap period có kiểm soát nhưng **không cho phép mọi cert** vì sợ gián đoạn: các cặp token–cert vẫn phải được kiểm tra chính xác.

### 8.4. Chứng chỉ hết hạn và token hết hạn là hai thời hạn độc lập

Một access token có thể chưa `exp` nhưng client certificate đã hết hạn hoặc bị thu hồi theo chính sách PKI. RS vẫn phải từ chối nếu mTLS client authentication không còn hợp lệ.

Ngược lại, cert còn hợp lệ không làm access token đã revoked trở lại active. Hệ thống phải kiểm tra **cả hai** vòng đời.

## 9. DPoP replay protection và đánh đổi về trạng thái tập trung

Một DPoP proof có `jti` định danh proof và `iat` xác định thời điểm phát hành. RS phải kiểm tra **freshness và việc proof không bị replay** trong cửa sổ được chấp nhận. Một token DPoP-bound thường có thể được dùng cho nhiều request, nhưng **mỗi request thử gửi cần proof phù hợp, với `jti` mới**.

### 9.1. Vì sao mỗi pod tự lưu `jti` không đủ?

~~~text
Request có proof P (jti=J1) đến RS-A.
RS-A cache-local: chưa thấy J1 -> chấp nhận.

Attacker phát lại proof P đến RS-B.
RS-B cache-local: chưa thấy J1 -> có thể chấp nhận lại.
~~~

Nếu cùng một replay domain có nhiều instances, cần một cơ chế uniqueness nhất quán cho các instances có thể nhận cùng proof, chẳng hạn **shared replay store** với atomic insert, hoặc một thiết kế sharding/routing có bảo đảm tương đương.

### 9.2. Atomic check-and-insert

Một mẫu logic:

~~~text
validated_proof = verify_signature_binding_method_uri_ath_freshness_nonce()

replay_key = scoped_hash(
    issuer, verification_domain, bound_key_thumbprint, validated_proof.jti
)

accepted_first_time = replay_store.insert_if_absent_atomically(
    replay_key,
    expires_after = valid_replay_window
)

if not accepted_first_time:
    reject_proof_as_replay()
~~~

**Đây là pseudocode.** Không được làm `GET jti` rồi `SET jti` trong hai thao tác tách biệt vì có race condition. Cũng không đưa raw token, private key hoặc DPoP proof vào cache key/metric dễ lộ.

### 9.3. Cửa sổ lưu `jti`

Replay store phải giữ `jti` **đủ lâu để một proof đã được chấp nhận không thể được phát lại khi nó vẫn thỏa policy freshness/nonce**. Nếu retention ngắn hơn thời gian proof còn có thể được chấp nhận, attacker có thể đợi entry hết hạn rồi replay.

Nhưng lưu `jti` vĩnh viễn lại gây:

- Tăng chi phí RAM/storage theo request rate.
- Rủi ro denial-of-service nếu attacker gửi nhiều proof hợp lệ hoặc `jti` cực lớn.
- Khó giảm retention/quyền truy cập dữ liệu.

Vì vậy, TTL replay store phải được tính từ **freshness window, clock skew, nonce semantics và khả năng kiểm soát thời gian**, với quota/rate limit phù hợp. Không lấy một giá trị TTL cố định từ ví dụ rồi áp vào mọi API.

### 9.4. Multi-region và tính nhất quán

Nếu Requests A/B được route đến hai region:

~~~text
Region A replay store -> key J1 mới, accept.
Region B replay store -> chưa đồng bộ J1, cũng accept.
~~~

Các lựa chọn:

- Shared strongly-consistent store, đổi lại latency và phụ thuộc liên vùng.
- Sticky routing theo một proof verification domain, cần bảo đảm khi failover.
- Regional anti-replay bằng nonce và chính sách riêng, nhưng không mặc định chống toàn bộ replay chéo region.
- Giới hạn endpoint nhạy cảm tới vùng có consistency đảm bảo hoặc sử dụng kiểm tra đồng bộ bổ sung.

Không thể khẳng định “DPoP chống mọi replay” nếu thực tế **hai region kiểm tra `jti` độc lập không có đồng bộ hoặc điều kiện ràng buộc ngăn cross-region reuse**.

### 9.5. Nếu replay store hỏng?

Với endpoint bắt buộc anti-replay, **không bỏ qua kiểm tra `jti` khi Redis/DB timeout**. Có thể trả lỗi xác minh không khả dụng (ví dụ HTTP 503) hoặc dùng fallback **có bảo đảm tương đương**.

~~~text
try:
    require replay_store.atomic_insert_if_absent(jti)
catch StoreTimeout:
    accept_request_anyway()          # SAI nếu anti-replay là yêu cầu bảo mật
~~~

Nên giám sát replay-store latency, unavailable rate, memory/cardinality, collision/false-positive safeguards, failover correctness và khả năng phục hồi sau restart. Một hệ thống DPoP không chỉ cần thư viện ký JWT mà còn cần **hạ tầng an toàn cho freshness/replay**.

## 10. Đánh đổi về HTTP proxy, gateway, service mesh

### 10.1. DPoP và effective request URI

DPoP proof gắn vào HTTP method và target URI qua `htm`/`htu`. Khi hệ thống chạy sau reverse proxy:

~~~text
Client gọi: https://api.example.com/orders/123
Gateway route: http://orders-service.internal/v2/orders/123
~~~

Nếu RS tự dựng `htu` từ internal URL, nó có thể nghĩ proof sai. Nhưng **không được tin mọi `X-Forwarded-Host` hoặc `X-Forwarded-Proto` từ Internet client** để sửa.

Thiết kế:

1. Xác định **external effective URI** theo route đáng tin; cấu hình canonicalization phù hợp RFC 9449.
2. Gateway loại bỏ/ghi lại các forwarded headers từ client và tạo metadata qua kênh tin cậy.
3. RS kiểm tra `htu` theo URI của request mà proof phải ràng buộc; không bỏ kiểm tra khi mismatch.
4. Có test cho reverse proxy rewrite path, port, scheme, encoding và query semantics.
5. Không chuyển DPoP proof sang một API khác; proof gắn request đích.

**Lưu ý RFC:** DPoP `htu` không dùng query và fragment như một phép so nguyên URL có query; validator phải tuân ngữ nghĩa RFC 9449. Một gateway có thể cần đưa external URI theo contract an toàn để RS kiểm tra đúng.

### 10.2. mTLS và TLS termination

Nếu TLS client cert được xác minh tại edge gateway:

~~~text
Client --mTLS + bound token--> Gateway
Gateway --trusted internal hop--> RS
~~~

RS không còn trực tiếp nhìn thấy TLS certificate của client ở kết nối gốc. Khi đó phải chọn:

- Gateway thực hiện **cả token binding validation**, sau đó truyền một assertion nội bộ được bảo vệ và RS tin gateway theo hợp đồng.
- Gateway truyền **chứng cứ certificate identity đã xác thực** tới RS qua kênh được xác thực, RS xác minh binding theo contract.
- End-to-end mTLS tới RS nếu topology cho phép.

**Sai:** RS tin header `X-Client-Cert` mà mọi Internet client có thể tự đặt. Gateway phải xóa header giả, xác thực upstream và giới hạn downstream chỉ nhận kết quả xác minh từ nguồn tin cậy.

### 10.3. Service mesh không tự thay certificate-bound token

Một service mesh có thể áp dụng mTLS **giữa các pods** để xác thực workloads. Điều đó **khác** việc access token bound vào certificate nào và được AS phát hành cho client nào.

Nếu client bên ngoài dùng cert C-user, nhưng mesh sidecar gọi RS với cert C-proxy, RS cần kiến trúc rõ ràng để xác minh binding tới C-user đã được gateway/sidecar kiểm tra. Không tự so thumbprint token với cert C-proxy rồi kết luận quyền của C-user; cũng không bỏ binding khi mismatch.

### 10.4. Đánh đổi về sở hữu trách nhiệm xác minh

| Phương án | Lợi thế | Rủi ro cần khóa chặt |
| --- | --- | --- |
| Mỗi RS tự xác minh token + binding | Ranh giới rõ, defense in depth | Duplicated library/config, overhead |
| Gateway xác minh đầy đủ | Tập trung policy, giảm duplicate work | RS phải chống bypass gateway, header spoofing, route confusion |
| Sidecar/token validation service | Có thể dùng chung implementation | Service identity, HA, latency, trust assertion |
| Hybrid gateway + RS kiểm tra quan trọng | Linh hoạt theo rủi ro endpoint | Policy drift giữa hai tầng, khó debug |

**Không được có một khoảng trống** nơi gateway cho rằng RS sẽ kiểm tra binding còn RS cho rằng gateway đã làm. Hãy viết rõ **bên chịu trách nhiệm cuối cùng** cho mỗi điều kiện: `active`, `aud`, `scope`, `cnf`, proof/mTLS và ACL.

## 11. Đánh đổi về hiệu năng và tải hệ thống

Chuyển từ opaque Bearer sang DPoP hoặc mTLS không chỉ thay đổi HTTP header.

### 11.1. Những chi phí trên đường request

**Bearer + opaque introspection:**

~~~text
RS parse Authorization
  -> cache hit hoặc introspect AS
  -> kiểm tra iss/aud/scope/exp
  -> ACL
~~~

**DPoP + opaque introspection:**

~~~text
RS parse token và DPoP proof
  -> cache hit hoặc introspect AS lấy token state + key binding
  -> verify JWT proof signature, htm/htu/iat/ath/nonce
  -> atomic jti replay check
  -> iss/aud/scope/exp/ACL
~~~

**mTLS-bound + opaque introspection:**

~~~text
TLS client cert authentication (ở đúng trust boundary)
  -> nhận Bearer token
  -> cache hit hoặc introspect AS lấy cert binding
  -> đối chiếu cert thumbprint của kết nối đã xác thực
  -> iss/aud/scope/exp/ACL
~~~

**DPoP** thêm CPU ký proof ở client và verify signature tại RS, memory/storage/IO cho `jti`; **mTLS** thêm chi phí TLS client auth và PKI, nhất là khi connections ngắn hoặc handshake nhiều, nhưng có thể tận dụng connection reuse. Cả hai vẫn có thể chịu latency introspection nếu access token là opaque.

### 11.2. Ví dụ ngân sách latency minh họa

Giả sử đo được trên môi trường thử nghiệm:

| Thành phần | Bearer | DPoP | mTLS-bound |
| --- | ---: | ---: | ---: |
| Introspection cache hit + policy | 2 ms | 2 ms | 2 ms |
| Proof JWT verify + `jti` lookup | 0 ms | 4 ms | 0 ms |
| Xác minh binding theo request | 0 ms | 1 ms | 1 ms |
| Chi phí TLS handshake trung bình quy đổi trên request | 1 ms | 1 ms | 2 ms |
| **Tổng phần auth ước lượng** | **3 ms** | **8 ms** | **5 ms** |

**Các số hoàn toàn giả định**, chỉ minh họa phép cộng các thành phần; không phải benchmark của Spring Security, DPoP, mTLS hoặc Redis. Thực tế thay đổi mạnh theo thuật toán ký, HSM/KMS, connection pooling, topology, cache hit ratio và vùng mạng.

Điểm cần đo:

- p50/p95/p99 **authentication latency** tách khỏi business logic.
- Rate và latency **introspection**; tỷ lệ cache hit/miss.
- Thời gian **DPoP signature verification**, `jti` store lookup/insert, nonce challenge rate.
- **TLS handshake failure**, client-cert issuance/rotation và connection reuse.
- CPU, memory/cardinality, broker/Redis/PKI/service costs.
- Số request bị từ chối do **đồng hồ lệch, URI mismatch hoặc certificate rollover**.

### 11.3. QPS cao có thể làm replay store thành bottleneck

Một API nhận 20.000 DPoP-protected requests/giây có thể tạo **20.000 replay insert operations/giây** nếu mỗi request có proof mới. Con số là ví dụ tính toán, không phải giới hạn công nghệ.

Nếu proof replay window là 120 giây và mọi entry còn đó toàn bộ cửa sổ, hệ thống có thể cần giữ khoảng:

\[
20{,}000\ \text{proof/s}\times120\ \text{s}=2{,}400{,}000\ \text{proof entries}
\]

Chưa tính key overhead, metadata, replication, hash, rate burst và multi-region. Cần capacity test thay vì chọn Redis nhỏ theo số lượng users.

### 11.4. Chi phí introspection chưa biến mất

Token binding không làm opaque token tự xác minh được trạng thái. RS vẫn cần cách kiểm tra token `active`, scope, audience, thời hạn và revocation. Nếu dùng RFC 7662 introspection trên mỗi request, chi phí AS có thể lớn hơn replay store. Nếu cache tích cực, phải bảo đảm **cache key bao gồm issuer/RS/audience context và metadata binding**, TTL không vượt `exp` và cửa sổ revocation.

**Cache token state không được thay replay store của proof:** cached `active:true` không nói `jti` đã dùng chưa.

## 12. Đánh đổi về độ sẵn sàng: thêm lớp bảo vệ cũng thêm failure mode

| Thành phần gặp lỗi | Bearer | DPoP-bound | mTLS-bound |
| --- | --- | --- | --- |
| AS introspection timeout, không có cache hợp lệ | Fail closed | Fail closed | Fail closed |
| AS trả `active:false` | Từ chối | Từ chối | Từ chối |
| RS cache metadata thiếu `cnf` bắt buộc | Không áp dụng với Bearer thường | **Không** được coi như Bearer | **Không** được bỏ cert binding |
| Replay store `jti` mất kết nối | Không có tầng `jti` | Fail closed khi uniqueness bắt buộc | Không có `jti` mặc định |
| Client mất private key | Bearer vẫn có thể dùng token | Không dùng được DPoP-bound token cũ; cần recovery | Không dùng được token bound cert/key cũ |
| Certificate hết hạn/CA sai | Không liên quan | Không liên quan đến DPoP key theo nghĩa PKI mTLS | TLS client auth thất bại; phải khắc phục PKI |
| RS không biết external URI sau proxy rewrite | Không ảnh hưởng DPoP | Có thể `htu` mismatch | Không áp `htu` |
| Clock skew client/RS | Ảnh hưởng exp/nbf/token refresh | Thêm ảnh hưởng `iat` proof và nonce | Ảnh hưởng validity cert và token time |
| User thay thiết bị/reinstall | Token storage recovery | Key binding yêu cầu key/token mới | Cert provisioning có thể phải làm lại |

**Fail closed** nghĩa là nếu thiếu bằng chứng bắt buộc, hệ thống **không cấp quyền**. Tuy nhiên cần phân biệt lỗi:

- **401** khi credential/token hoặc DPoP proof không đáp ứng điều kiện xác thực.
- **403** khi token/chủ thể đã xác thực nhưng không đủ scope/quyền endpoint.
- **503 hoặc lỗi dịch vụ thích hợp** khi hệ thống xác minh không sẵn sàng (AS, replay store, backend PKI hoặc service xác minh), tránh biến outage thành `invalid_token` giả.

Trong mọi trường hợp, không viết logic “nếu DPoP/replay store hỏng thì tạm nhận Bearer” khi endpoint được cấu hình bắt buộc sender constraint.

### 12.1. Circuit breaker phải bảo vệ hệ thống, không tắt authentication

Một RS có thể dùng timeout/circuit breaker:

~~~text
introspection_deadline = monotonic_now() + bounded_timeout

if active_cache_entry_valid_for_this_context:
    trusted_token_metadata = cache_entry
else:
    trusted_token_metadata = introspect_or_fail_closed()

require sender_constraint_validation_with_required_dependencies()
require scope_audience_and_acl()
~~~

Khi introspection/cache đã hợp lệ nhưng **replay store** lỗi, RS DPoP vẫn thiếu bằng chứng proof chưa bị dùng lại, do đó phải theo **fail-closed policy** cho replay. Không trộn hai cache hoặc “lấy kết quả `active:true` để thay `jti`”.

### 12.2. Fallback và degrade mode phải được thiết kế từ trước

Một sản phẩm có thể phân tách:

- **Public read endpoint ít nhạy cảm:** chấp nhận Bearer theo policy riêng và TTL phù hợp.
- **Giao dịch tài chính hoặc thay đổi quyền:** bắt buộc sender constraint và idempotency/revalidation nghiêm ngặt.
- **Tính năng quản trị:** cần proof, recent authentication hoặc step-up tùy threat model.

Nhưng không được downgrade **cùng endpoint** từ DPoP/mTLS xuống Bearer chỉ vì hạ tầng proof tạm hỏng. Nếu cho phép một endpoint vừa Bearer vừa DPoP trong migration, quyết định phải dựa trên **client policy/registration được bảo vệ**, không dựa vào request do attacker tự chọn scheme để tránh proof.

## 13. Revocation và cache: binding không thay state

Ngay cả khi token bound với khóa/chứng chỉ, khi phát hiện khóa bị lộ, AS phải có khả năng **thu hồi token/grant** và RS phải thấy trạng thái đó theo SLO.

### 13.1. Vòng đời độc lập

~~~text
Access token:        issued -> active -> expired/revoked
DPoP key:            generated -> used -> rotated/compromised/destroyed
mTLS certificate:    issued -> valid -> expired/revoked/replaced
AS client/grant:     authorized -> disabled/revoked
RS positive cache:   filled -> expired/invalidated
Replay jti entry:    inserted -> expires after freshness window
~~~

Một cert còn hạn không khiến token revoked trở lại active. Một token còn hạn nhưng private key đã mất cũng không cho phép client hợp lệ sử dụng lại theo binding.

### 13.2. Positive introspection cache có cửa sổ chậm thu hồi

Giả sử:

~~~text
10:00:00  RS cache token T1 là active=true, TTL 20 giây.
10:00:05  AS revoke T1.
10:00:06  AS introspection mới trả active=false.
10:00:20  RS cache hết TTL, introspect lại -> active=false.
~~~

**Token có thể còn được chấp nhận trong cửa sổ cache tối đa khoảng 15 giây sau revoke**, dù binding proof/cert đều đúng. Sender-constraining giảm nguy cơ attacker chỉ có token sử dụng lại, **không thay khả năng thu hồi nếu chính khóa/cert bị compromise**.

### 13.3. TTL cache đúng thời hạn

~~~text
max_positive_ttl = 15 seconds
clock_safety_margin = 2 seconds

ttl = max(0, min(
    max_positive_ttl,
    exp - synchronized_now_utc_seconds - clock_safety_margin
))
~~~

Nếu `exp` không được trả qua introspection, RS cần hợp đồng AS–RS về TTL tối đa hoặc không cache. **Không tự ấn định thời hạn vô hạn** và không cache sau `exp` để cứu outage.

Cache key nên có issuer, resource audience, caller identity và fingerprint token an toàn; **binding metadata** phải gắn đúng cache entry, không được reuse `cnf` của token khác. Tránh raw access token trong logs/cache telemetry.

### 13.4. Khi key bị lộ

Nếu private key DPoP hoặc mTLS bị lộ, chỉ rotate key **chưa đủ** nếu token cũ bound với key bị lộ vẫn active. Phản ứng nên gồm:

1. Khoanh vùng các access/refresh tokens bound với key/cert.
2. Thu hồi token/grant theo chính sách AS và xử lý token family khi cần.
3. Vô hiệu certificate/private key bị compromise ở PKI nếu phù hợp.
4. Cấp key/cert mới rồi cấp token mới với binding tương ứng qua flow đã xác thực.
5. Đo propagation lag tới mọi RS/cache, kiểm tra request đã xảy ra trong cửa sổ rủi ro.

**Không hứa “rotation xong là token cũ không dùng được”** nếu AS còn coi token active và RS chưa kiểm tra/revocation cache chưa hết hạn.

## 14. Bảo mật khóa, privacy và khả năng phục hồi client

### 14.1. Key isolation và least privilege

Mục tiêu không chỉ là sinh khóa bất đối xứng, mà còn giới hạn **ai được phép dùng khóa**:

- DPoP private key không được gửi đến AS/RS; client ký proof tại bên nắm private key.
- Tránh tái sử dụng cùng khóa signing cho các mục đích không liên quan.
- Backend signer nên giới hạn permission: client nào, endpoint nào, workload identity nào có thể yêu cầu ký.
- Hardware-backed key có thể giảm key export nhưng không ngăn attacker điều khiển ứng dụng gọi signing API.
- Không đưa private key, token, proof JWT thô vào APM/traces/debug logs.

### 14.2. Ràng buộc key và định danh người dùng

Một key có thể đại diện một app instance hoặc một thiết bị, **không mặc định là bằng chứng định danh người dùng**. AS vẫn phải kiểm tra grant/user authentication/client eligibility. Không tạo cơ chế theo dõi thiết bị vượt mức cần thiết chỉ vì có JWK thumbprint.

Nếu lưu public-key thumbprint, certificate identity và device IDs, hãy xác định:

- Mục đích xử lý dữ liệu và retention.
- Ai có quyền xem fingerprint/cert metadata.
- Có cần thu hồi theo **key family** khi key bị compromise không?
- Cách xóa dữ liệu sau khi hết vòng đời token mà vẫn bảo toàn audit cần thiết.

### 14.3. Recovery khi token/khóa mất đồng bộ

Một số tình huống:

| Tình huống | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Client có token T1 nhưng mất private key K1 | Không thể tạo proof đúng | Xin token mới theo flow được phép với key mới |
| Client có key K1 nhưng đã mất access token | Không có credential để gọi RS | Xin token theo grant/refresh hợp lệ, không tự dựng token |
| AS có refresh token bound với K1 nhưng client rotate K2 | Refresh binding mismatch | Recovery/reauthorization theo contract, không bỏ binding |
| Cert C1 được thay bằng C2 nhưng token cũ bound C1 | Request bị từ chối dù token chưa exp | Cấp token mới bound C2 hoặc giữ overlap có giới hạn và cert C1 hợp lệ |
| Mobile restore từ backup không có hardware key | Token còn trong backup không dùng được | Xóa token cũ, thực hiện authorization/recovery |
| Gateway đổi TLS topology | RS thấy identity khác | Kiểm thử trust assertion/mTLS binding end-to-end trước rollout |

Recovery tốt cần **dễ vận hành cho client hợp pháp** nhưng **không tạo lối tắt cho attacker** bằng cách cho phép “rebind token cũ” theo một header không xác thực.

## 15. Đưa token binding vào Resource Server với Spring Security

Trong Spring Security, một RS nhận **opaque Bearer token** thường có thể dùng `OpaqueTokenIntrospector` để xác minh token qua AS:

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

Credential này thuộc **backend RS khi gọi AS**, không phải access token của client. Phải bảo vệ bằng secret manager, không ghi trong repository hoặc browser. Ví dụ giả định AS hỗ trợ client authentication bằng Basic; nếu AS yêu cầu mTLS/private-key JWT, cấu hình introspection client phải phù hợp.

### 15.1. Cấu hình scope cơ bản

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

Đoạn mã minh họa pipeline **Bearer opaque token** và kiểm tra scope. Cần imports/dependencies đúng phiên bản Spring Security.

**Quan trọng:** chỉ gọi `opaqueToken(Customizer.withDefaults())` **không tự triển khai DPoP proof validation, DPoP token type, `jti` replay storage hoặc mTLS certificate binding**. Chỉ có scope không đủ; hãy kiểm tra `iss`/`aud`, `exp`, `cnf`, method/URI, client cert và ACL theo hợp đồng.

### 15.2. Đường kiểm tra với opaque DPoP token

Pseudocode thiết kế:

~~~text
function authenticate_dpop_request(request):
    access_token = extract_single_dpop_authorization_credential(request)
    proof = extract_single_dpop_proof(request)

    token_info = trusted_as_introspect(access_token)
    require token_info.active is Boolean true
    require expected_issuer_and_audience_policy(token_info)
    require token_info.expiry_and_scope_metadata_valid()
    require token_info.has_dpop_public_key_binding()

    proof_info = parse_dpop_proof_without_trusting_claims(proof)
    require allowed_alg_typ_and_valid_signature(proof_info)
    require public_key_thumbprint(proof_info) == token_info.cnf_jkt
    require correct_htm_and_htu_for_effective_request(proof_info, request)
    require correct_access_token_hash_ath(proof_info, access_token)
    require proof_iat_and_nonce_policy_pass(proof_info)
    require shared_replay_store.atomic_insert_if_absent(
        issuer, token_info.cnf_jkt, proof_info.jti, ttl=valid_replay_window
    )

    require token_info.granted_scopes_satisfy_route_policy()
    require caller_has_business_acl_for_requested_resource()
    return verified_principal(token_info)
~~~

Đây là **mã giả**, không phải API Spring Security hay RFC 9449 đầy đủ. **Proof không được chấp nhận bằng chữ ký tự thân**: public key ký proof phải khớp binding từ AS. `ath` phải được tính theo định nghĩa của RFC 9449 từ access token đúng, không hash raw HTTP header có tiền tố `DPoP`.

Thư viện/framework có hỗ trợ DPoP ở mức độ nào phải được kiểm chứng theo phiên bản đang dùng. Nếu chưa có DPoP module đáng tin cậy, cần một thành phần xác minh chuyên dụng được kiểm thử đầy đủ; không tự thêm một filter chỉ đọc `DPoP` header rồi coi token đã sender-constrained.

### 15.3. Đường kiểm tra với opaque mTLS-bound token

Pseudocode:

~~~text
function authenticate_mtls_bound_request(request):
    peer_certificate = trusted_tls_layer.authenticated_client_certificate()
    require peer_certificate exists and passes client_cert_policy

    token = extract_bearer_token(request)
    token_info = trusted_as_introspect(token)
    require token_info.active is Boolean true
    require expected_issuer_audience_scope_and_time(token_info)
    require token_info.has_certificate_thumbprint_binding()
    require sha256_thumbprint(peer_certificate) == token_info.cnf_x5t_s256

    require business_acl_for_resource()
    return verified_principal(token_info)
~~~

RS phải biết chứng chỉ **được TLS layer xác thực** là chứng chỉ nào. Nếu kết nối đi qua gateway, cần một **assertion nội bộ có integrity và authenticated source**, không tin `X-Client-Cert` do Internet caller tự đặt.

### 15.4. Không hạ cấp do thiếu metadata

Đây là lỗi nguy hiểm:

~~~text
if token_info.cnf missing:
    fallback_to_plain_bearer(token)   # SAI với endpoint bắt buộc binding
~~~

Nếu endpoint/client policy yêu cầu sender-constrained token mà AS không trả metadata phù hợp, phải **từ chối hoặc báo lỗi cấu hình/integration**. Không chấp nhận token chỉ vì `active:true` hoặc do framework mặc định tạo authentication từ scope.

### 15.5. Unit test và integration test cho validator

Có thể inject `Clock` để kiểm tra `iat` của DPoP:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public final class ProofTimePolicy {
    private final Clock clock;
    private final Duration maxPast;
    private final Duration maxFuture;

    public ProofTimePolicy(
            Clock clock, Duration maxPast, Duration maxFuture) {
        this.clock = clock;
        this.maxPast = maxPast;
        this.maxFuture = maxFuture;
    }

    public boolean permits(long iatEpochSeconds) {
        Instant now = clock.instant();
        Instant iat = Instant.ofEpochSecond(iatEpochSeconds);
        return !iat.isBefore(now.minus(maxPast))
            && !iat.isAfter(now.plus(maxFuture));
    }
}
~~~

Đây **chỉ** là phần thời gian của DPoP validator; nó không kiểm tra proof JWT signature, key binding, `ath`, `htm`, `htu`, nonce hoặc `jti`. Giá trị `maxPast/maxFuture` do chính sách hệ thống quy định, không phải default buộc mọi sản phẩm sử dụng.

## 16. Khung đánh giá kiến trúc theo rủi ro và chi phí

Một đội kỹ thuật nên đánh giá trên **đường sử dụng token cụ thể**, không chỉ tên công nghệ.

### 16.1. Những câu hỏi quyết định

1. **Attacker có thể lấy token ở đâu?** Browser JS, mobile app, logs, internal service, CI secrets, proxy hay network?
2. **Nếu token bị lộ, thiệt hại tối đa là gì?** Chỉ đọc dữ liệu công khai, đọc PII, chuyển tiền, thay đổi quyền, xóa dữ liệu?
3. **Client có quản lý private key/cert đáng tin không?** Có HSM/KMS/PKI, hardware keystore, browser crypto?
4. **Đường network có bao nhiêu gateway/regions?** Ai biết effective URI? Ai thấy mTLS peer certificate?
5. **AS và RS có cùng hỗ trợ binding metadata không?** `cnf.jkt`, `cnf.x5t#S256`, token type, nonce?
6. **QPS và SLA là bao nhiêu?** Latency cho signing/proof verification, replay store, TLS handshake, introspection?
7. **Có thể triển khai và đo revocation trong bao lâu?** Bound token vẫn cần revoke khi key bị compromise.
8. **Migration có bao nhiêu client cũ?** Có thể enforce theo registration/client policy mà không bị downgrade?
9. **Có ai chịu trách nhiệm library updates, certificate/key rotation, incident response?**

### 16.2. Ma trận lựa chọn minh họa

| Ngữ cảnh | Lựa chọn đáng xem xét | Vì sao | Điều kiện |
| --- | --- | --- | --- |
| Internal read-only API, dữ liệu ít nhạy cảm | Opaque Bearer + TTL ngắn | Chi phí thấp, dễ tương thích | AS–RS kiểm tra scope/audience, không log token, ACL đầy đủ |
| Payments API từ browser SPA | BFF giữ token hoặc DPoP nếu mô hình yêu cầu | Giảm token theft exposure/giới hạn replay | BFF chống CSRF hoặc DPoP key/proof/replay đầy đủ |
| Native mobile app truy cập dữ liệu nhạy cảm | DPoP với OS key protection | Không cần phân phối client certificates kiểu mTLS | Secure key lifecycle, nonce/clock/recovery |
| Service-to-service có PKI sẵn | mTLS certificate-bound token | Tận dụng service identity/CA | RS kiểm tra cert binding, TLS topology, cert rotation |
| Third-party integrations nhiều SDK cũ | Chuyển đổi theo client risk tier | Tránh phá tích hợp đồng loạt | Client registration policy, rollout/deprecation, không downgrade |
| API admin thay đổi quyền | Sender-constrained + step-up/ACL nếu cần | Thiệt hại cao nếu token bị lộ | Kiểm soát outage/strict validation |
| Dữ liệu public, không cần caller identity | Không dùng OAuth nếu không có lý do | Tránh phức tạp hóa vô ích | Bảo vệ rate/abuse theo requirement khác |

**Đây là ví dụ phân tích, không phải “best choice” cho mọi tổ chức.** Nếu attacker kiểm soát hoàn toàn browser origin hoặc backend signer, sender-constraining có thể không mang lại lợi ích như khi attacker chỉ đánh cắp token text.

### 16.3. Mô hình chấm điểm thảo luận

Một đội có thể cho điểm 1–5 theo từng tiêu chí:

| Tiêu chí | Trọng số ví dụ | Hướng ưu tiên |
| --- | ---: | --- |
| Giảm khả năng lạm dụng token-only theft | 35% | Điểm cao càng tốt |
| Độ phù hợp client/SDK/hạ tầng | 20% | Điểm cao càng dễ rollout |
| Availability và thao tác khôi phục | 15% | Ít điểm lỗi đơn mới hơn |
| Latency/QPS/cost | 15% | Tỷ lệ chi phí trên giá trị bảo vệ |
| Key/cert/replay operational burden | 15% | Dễ theo dõi, rotate, debug hơn |

Trọng số trên **chỉ là ví dụ cho workshop kiến trúc**. Không có số liệu benchmark/threat model thực tế thì bảng điểm không chứng minh giải pháp nào an toàn hơn.

## 17. Lộ trình migration từ Bearer đến sender-constrained

Một migration đáng tin cần **không làm sống lại credential không có proof** khi endpoint đã được bảo vệ.

### Giai đoạn 1 — Inventory và xác định phạm vi

- Liệt kê AS, RS, gateway, SDK, browser/mobile/backend clients, grants và audiences **trong phạm vi được phép quản lý**.
- Xác định token type đang được AS cấp và quy tắc `Authorization` đang dùng.
- Đo baseline: số token leak incidents, expiry/revocation lag, AS introspection latency, client mix, QPS.
- Lập threat model endpoint; nhóm API theo rủi ro thay vì migration cùng lúc.

### Giai đoạn 2 — Thêm năng lực tại AS/RS nhưng chưa enforce rộng

- AS hỗ trợ phát hành token **có binding** và introspection metadata đúng contract.
- RS có DPoP verifier hoặc certificate-binding validator đã test.
- Lập replay store HA nếu DPoP yêu cầu, thống nhất `jti` verification domain.
- Chuẩn bị key/cert rotation và recovery.
- Ghi telemetry **không lộ token/proof** để so sánh lỗi.

Khi triển khai thử, nếu một request mang DPoP-bound token nhưng thiếu proof, **phải từ chối token đó ngay**; không “tạm nhận token bound như Bearer” chỉ vì giai đoạn rollout.

### Giai đoạn 3 — Canary với client/endpoint đã xác định

Chọn một nhóm client hỗ trợ đầy đủ, cấp token bound và enforce tại RS:

~~~text
Client registration:
  client-A: requires_dpop=true
  client-B: requires_mtls_bound_token=true
  legacy-C: allowed_bearer=true  # chỉ ở endpoint/risk tier được phê duyệt

Resource Server:
  require token type/binding consistent with trusted client policy
  verify sender proof for all bound tokens
  deny downgrade based on caller-controlled headers
~~~

Đây là schema minh họa, **không phải OAuth metadata name chuẩn**. Các cờ policy phải được lưu trong **cấu hình đáng tin** và kiểm tra với token metadata đã xác minh, không tin JSON do client gửi trong từng request.

### Giai đoạn 4 — Enforce theo chính sách rủi ro

- Bật bắt buộc DPoP/mTLS ở endpoint cần bảo vệ hoặc theo client registration đáng tin.
- Có thời hạn deprecation cho client cũ; không mở policy fallback vô hạn.
- Dùng token cấp **đúng audience**; downstream có thể cần token exchange/client credential token mới.
- Test trường hợp attacker gửi `Authorization: Bearer` thay vì DPoP để né proof.
- Giữ phân loại lỗi rõ để không gây client refresh storm.

### Giai đoạn 5 — Vận hành và loại bỏ nhánh legacy

- Kiểm tra key/cert rotation, multi-region replay uniqueness và backup restore.
- Đo crash/timeout, nonce challenges, `htu` mismatches, cert renewal failures.
- Thu hẹp/remove Bearer path khi client đã migrate và được xác nhận.
- Tạo runbook khi key bị compromise hoặc binding metadata bị sai.

### 17.1. Quy tắc rollback an toàn

Nếu một bản phát hành verifier DPoP có lỗi, rollback code phải **không mặc nhiên làm endpoint trở lại nhận Bearer token không binding**. Có thể:

1. Chuyển route cần binding sang deny/retry sau.
2. Rollback đến verifier đã kiểm thử trước đó.
3. Tạm thời giới hạn tính năng nhạy cảm; không bỏ sender verification.
4. Sửa issue ở key/nonce/URI mapping và triển khai lại với canary.

Rollback là rollback **tính năng hoạt động**, không phải rollback **mức bảo mật đã được cam kết**.

## 18. Threat model cho hệ thống hai API và một gateway

Giả sử tổ chức có:

- **Authorization Server:** `https://auth.example.com`, phát opaque access token.
- **Orders API:** audience `https://api.example.com/orders`, scope `orders.read`/`orders.write`.
- **Payments API:** audience `https://api.example.com/payments`, scope `payments.charge`.
- **shop-web:** browser client dùng Authorization Code + PKCE.
- **billing-worker:** backend confidential client có CA và tự động cấp chứng chỉ.
- **Gateway:** TLS termination ở edge, route đến các RS nội bộ.

### 18.1. Trường hợp A — Orders chỉ đọc bằng Bearer

Browser client được AS cấp opaque Bearer token cho `orders.read`. Orders RS introspect, kiểm tra audience/scope/expiry/ACL, giới hạn token lifetime và không log `Authorization`.

**Đánh đổi:** đơn giản và tương thích browser, nhưng nếu token bị XSS/lộ log, attacker có thể thử dùng trong thời hạn. Cân nhắc BFF hoặc DPoP khi dữ liệu Orders nhạy cảm hơn hoặc threat model cho thấy token theft khả thi.

### 18.2. Trường hợp B — Payments cần DPoP cho public client

AS cấp opaque DPoP token `T-pay` bound với key `K-shop`; browser gửi proof mới cho từng request tới Payments. RS kiểm tra `cnf.jkt` từ introspection, proof key, `ath`, `htm`, `htu`, `iat`, `jti` và nonce nếu yêu cầu.

**Lợi ích:** attacker chỉ lấy token từ log không thể ký proof bằng K-shop.

**Đánh đổi:** browser phải có key lifecycle, Payments phải có shared replay store, gateway phải cung cấp external URI đúng, latency và failure modes tăng. **Idempotency cho giao dịch vẫn bắt buộc.**

### 18.3. Trường hợp C — billing-worker dùng mTLS-bound token

Billing worker chạy ở backend có PKI/secret management, được AS cấp opaque token cho Payments, bound với cert C-billing. Worker mở mTLS khi gọi gateway; gateway xác minh cert và đảm bảo RS có thông tin đáng tin để đối chiếu binding.

**Lợi ích:** tận dụng PKI và tránh DPoP proof store nếu mTLS là cơ chế phù hợp.

**Đánh đổi:** cert rotation, CA truststore, TLS termination và token issuance phải đồng bộ; token bound với cert cũ có thể ngừng hoạt động khi service rotate cert.

### 18.4. Trường hợp D — Gateway vô tình làm mất binding

Một phiên bản gateway forward Bearer access token nhưng bỏ DPoP header và không cung cấp kết quả xác minh. RS vẫn kiểm tra `active:true` và `orders.write` nhưng **không kiểm tra `cnf.jkt`**.

Đây là **downgrade lỗ hổng**: hệ thống có token bound trên giấy tờ, nhưng runtime không enforce proof. Cần integration test qua **đúng đường production**, không chỉ unit test DPoP validator riêng lẻ.

### 18.5. Trường hợp E — API chéo audience

Orders API cần gọi Payments. Nó không được chuyển nguyên token Orders xuống Payments chỉ vì token có DPoP/cert binding hợp lệ. Payments phải kiểm tra token **dành cho Payments**; Orders có thể dùng client credentials hoặc token exchange theo chính sách AS (RFC 8693).

**Token binding không thay audience restriction.** Một proof hợp lệ đi kèm token sai audience vẫn bị từ chối.

### 18.6. Trường hợp F — Replay store mất kết nối

Payments RS nhận token DPoP active, proof có chữ ký đúng nhưng không thể ghi `jti` vào replay store. Vì endpoint được cấu hình yêu cầu anti-replay, RS **fail closed**, ví dụ HTTP 503; không chấp nhận proof chỉ vì signature đúng.

Đội vận hành xem xét HA của replay store, timeout có giới hạn, alert và giao dịch retry/idempotency. Không tự thay request bằng Bearer để xử lý outage.

### 18.7. Trường hợp G — Chứng chỉ rotate khi token còn hạn

Billing worker đổi từ C1 sang C2. Token cũ T1 bound với C1, request T1+C2 bị từ chối. Worker cần lấy token T2 bound với C2 theo flow hợp lệ. Nếu hệ thống có rolling deployment, cần quản lý overlap C1/C2, token issuance và revoke sau khi cert cũ bị decommission.

### 18.8. Trường hợp H — Khóa DPoP bị compromise

Attacker lấy được cả `T-pay` và private key `K-shop`. DPoP không còn chống được attacker tạo proof mới bằng key đó. AS cần revoke token/grant tương ứng, client tạo key mới và xin token bound mới; RS đo thời gian thấy `active:false` theo revocation SLO.

**Kết luận của case study:** cơ chế binding phù hợp được chọn theo **khả năng attacker lấy key**, **mô hình client** và **hạ tầng xác minh thực tế**, không theo khẩu hiệu rằng DPoP hoặc mTLS luôn tốt hơn.

## 19. Ma trận kiểm thử đánh đổi triển khai token binding

Một bộ kiểm thử tốt phải đi qua **client → gateway/proxy → RS → AS** như luồng production. Unit test chỉ kiểm tra JWT signature hay thumbprint là chưa đủ.

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Bearer hợp lệ ở endpoint cho phép Bearer | Token active, scope/audience đúng | RS chấp nhận và kiểm tra ACL |
| Bearer ở endpoint bắt buộc DPoP | Chỉ có `Authorization: Bearer` | Từ chối, không downgrade |
| Bearer ở endpoint bắt buộc mTLS-bound | Không có cert đã xác thực | Từ chối |
| Opaque token không có metadata binding | Endpoint yêu cầu DPoP/mTLS | Từ chối hoặc báo lỗi tích hợp theo policy |
| DPoP token type sai scheme | Token DPoP được gửi như Bearer | Từ chối |
| DPoP proof không tồn tại | Có `Authorization: DPoP` nhưng thiếu proof | Từ chối |
| DPoP JWT signature sai | Proof payload bị sửa | Từ chối |
| DPoP `typ`/`alg` không cho phép | Proof không theo RFC 9449 | Từ chối |
| DPoP proof key sai binding | Token bound K1, proof ký K2 | Từ chối |
| DPoP `ath` không đúng | Proof cho token A trình cùng token B | Từ chối |
| DPoP `htm` không đúng | Proof GET dùng POST | Từ chối |
| DPoP `htu` không đúng | Proof cho API khác | Từ chối |
| DPoP proof `iat` quá cũ | Ngoài freshness window | Từ chối |
| DPoP proof `iat` xa tương lai | Đồng hồ/thời gian bất thường | Từ chối theo policy |
| DPoP `nonce` thiếu khi yêu cầu | AS/RS đã challenge nonce | Từ chối/challenge phù hợp RFC |
| DPoP proof cùng `jti` dùng hai lần | Replay trong freshness window | Lần sau bị từ chối |
| DPoP `jti` đồng thời hai pods | Race đa instance | Atomic uniqueness không cho hai chấp nhận |
| DPoP `jti` lặp qua hai region | Cross-region replay | Đáp ứng replay-domain policy đã công bố |
| DPoP replay store timeout | Không bảo đảm uniqueness | Fail closed khi proof replay check là bắt buộc |
| DPoP proof mới khi retry | Same token, `jti` mới | Có thể qua auth; idempotency xử lý duplicate business |
| mTLS token + đúng cert | `x5t#S256` khớp cert TLS đã verify | Tiếp tục kiểm tra scope/ACL |
| mTLS token + cert khác | Thumbprint mismatch | Từ chối |
| Cert hết hạn | Token còn hạn nhưng cert không valid | Từ chối |
| Cert được rotate nhưng token cũ bound cert cũ | T1+C2 | Từ chối; cần token mới hoặc overlap đúng contract |
| Header certificate giả | Client gửi `X-Client-Cert` | RS không tin header chưa xác thực |
| Mesh cert khác external client cert | Gateway mTLS terminate | Binding được kiểm tra ở ranh giới được thiết kế |
| Opaque token `active:false` | Introspection HTTP 200 + false | Từ chối |
| Introspection `active` sai kiểu | `"active":"true"` | Không ép thành Boolean |
| Token đúng binding nhưng sai audience | Orders token gọi Payments | Từ chối |
| Token đúng binding nhưng thiếu scope | GET/POST yêu cầu scope khác | HTTP 403 |
| Token đúng binding, ACL sai | Caller không có quyền trên đơn | Từ chối quyền nghiệp vụ |
| Token đã hết hạn | `now>=exp` | Từ chối bất kể proof/cert |
| Token đã thu hồi | AS trả inactive | Từ chối |
| Positive cache hết TTL | AS outage | Không gia hạn cache |
| Cache của issuer khác | Tenant/AS khác | Không reuse kết quả |
| Cache token khác binding | Cached `cnf` của T1 được áp cho T2 | Không reuse hoặc chấp nhận |
| Header DPoP bị gateway bỏ | RS không có proof | Từ chối, không cấp quyền |
| External URI qua proxy rewrite | Proof `htu` đúng public URI | Validator không nhầm thành internal URI |
| Forwarded header do client giả | `X-Forwarded-Host` tùy ý | Không dùng dữ liệu chưa tin làm URI được xác minh |
| Client đổi DPoP key giữa session | T1 bound K1, proof K2 | Từ chối; có recovery flow |
| Client bị mất key | Token vẫn lưu nhưng không ký được | Không tự rebind token bằng input không tin cậy |
| Browser XSS gọi signing API | Non-extractable key | Test xác nhận key không xuất được nhưng threat vẫn còn |
| AS timeout không có cache | Opaque token chưa xác minh | Fail closed, có thể 503 |
| Revocation event đến chậm | Cache còn active | Không vượt SLO đã cam kết |
| Request POST retry cùng idempotency key | DPoP proof mới, payload cũ | Không tạo side effect trùng |
| Cấu hình canary migration | Client bắt buộc DPoP dùng Bearer | Không downgrade theo header do caller tự chọn |
| Rollback verifier | Build cũ hoặc cắt tính năng | Không mở lại đường Bearer cho API bắt buộc binding |
| Hệ thống ghi log proof/token | HTTP, APM, gateway | Credential và private key không xuất hiện |

### 19.1. Ba negative test dễ bị bỏ quên

**Test 1 — Token và proof đều “đúng” nhưng không gắn nhau:**

~~~text
AS introspection T1: active=true, cnf.jkt=K1
DPoP proof P1: ký hợp lệ bằng K2, jti duy nhất, htu/htm đúng

K2 != K1 -> REJECT
~~~

**Test 2 — Token mTLS-bound nhưng proxy tin header không xác thực:**

~~~text
Internet client gửi X-Client-Cert: <cert C1>
Gateway không hề thực hiện mTLS client authentication
RS nhìn header C1 và token bound C1

=> PHẢI REJECT, vì header không chứng minh TLS possession.
~~~

**Test 3 — Migration cho phép scheme tự chọn:**

~~~text
Endpoint Payments yêu cầu DPoP.
Attacker có token bị lộ, gửi Authorization: Bearer T1 thay vì DPoP.
Gateway thấy scheme Bearer và gọi pipeline Bearer cũ.

=> PHẢI REJECT: policy bắt buộc sender-constraining không đổi theo scheme.
~~~

## 20. Observability, SLO và tổng chi phí sở hữu

Một thiết kế token binding có thể đúng về mật mã nhưng **khó vận hành**. Vì vậy cần theo dõi cả rủi ro bảo mật lẫn tỷ lệ lỗi với client hợp pháp.

### 20.1. Những chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| `bound_token_issuance_rate` | Tỷ lệ access tokens được AS phát hành với binding thực |
| `sender_constraint_validation_failures` | Số lỗi key/cert/proof binding tại RS, theo lý do |
| `dpop_proof_replay_detected` | Số proof có `jti` trùng trong replay window |
| `dpop_nonce_challenge_rate` | Phản ánh hỗ trợ nonce/clock/migration của client |
| `dpop_signature_verify_latency_ms` | CPU/latency cho cryptographic verification |
| `replay_store_error_rate` | Tỷ lệ không thể bảo đảm `jti` uniqueness |
| `mtls_client_cert_failure_rate` | Lỗi PKI/CA/cert expiry/binding mismatch |
| `token_introspection_p95_ms` | Chi phí AS trên đường xác minh opaque token |
| `token_positive_cache_hit_ratio` | Hiệu quả cache và trade-off revocation |
| `revocation_state_visibility_lag_ms` | Thời gian RS nhận biết token revoked |
| `auth_availability_slo` | Mức khả dụng auth path, bao gồm AS/replay store/PKI |
| `client_migration_coverage` | Tỷ lệ client/traffic đã enforce token binding |

Đây là **tên metrics gợi ý**, không phải chuẩn RFC. Không dùng raw access token, proof, `jti`, email hoặc private key làm nhãn metrics. Cardinality cao và credential leakage đều gây rủi ro.

### 20.2. SLO minh họa

Một API thanh toán có thể đặt các mục tiêu kỹ thuật nội bộ:

~~~text
P99 token-and-proof authentication latency: < 30 ms
Revocation visible to all RS for new requests: < 10 seconds
DPoP replay-store availability: 99.99% monthly
Client certificate rotation-related outage: zero planned downtime
Binding enforcement: 100% protected payment requests
~~~

**Đây là SLO ví dụ để thảo luận**, không phải cam kết thực tế, benchmark hay yêu cầu của tiêu chuẩn. Đo bằng instrumentation và canary test; tính khả thi phụ thuộc region topology, AS/PKI, QPS và mức investment.

### 20.3. Tổng chi phí sở hữu (TCO)

Các nhóm chi phí:

1. **Development:** SDK signing, AS integration, RS validator, gateway configs, migration.
2. **Infrastructure:** shared replay store, KMS/HSM, certificate management, AS introspection capacity, metrics.
3. **Operations:** alerting, key/cert rotation, failed nonce/replay incident diagnosis, multi-region DR.
4. **Client support:** troubleshooting mobile keystore, browser clock, partner SDK và cert deployment.
5. **Security assurance:** cryptographic review, pen test, negative integration/chaos tests, audit.
6. **Availability loss:** false rejection hoặc outage mới do dependency replay store/PKI.

Một phương án **mạnh về lý thuyết nhưng không có đội vận hành khóa/cert/replay store** có thể tạo rủi ro lớn hơn phương án Bearer đơn giản, được quản lý chặt và giới hạn quyền. Cần đầu tư tương xứng khi chọn cơ chế mạnh hơn.

## 21. Checklist trước khi đưa token binding lên production

### 21.1. Chính sách và hợp đồng AS–RS

1. **Threat model:** Có xác định rõ token theft theo client type, API sensitivity và attacker capabilities?
2. **Token type:** Có biết token nào dùng Bearer, DPoP, hoặc certificate-bound policy thay vì suy từ chuỗi opaque?
3. **AS issuance:** AS có gắn binding chính xác với client key/certificate khi phát hành token?
4. **RFC 7662:** AS trả `cnf.jkt` hoặc `cnf.x5t#S256` khi hợp đồng yêu cầu, và RS không giả định các field tùy chọn luôn có?
5. **Introspection security:** RS xác thực với AS qua TLS, AS phân quyền caller và giới hạn metadata?
6. **No downgrade:** Khi yêu cầu binding, token thiếu proof/`cnf` không được chấp nhận như Bearer thường?
7. **Issuer/audience:** RS còn kiểm tra issuer, audience, expiry, scope và ACL độc lập với binding?

### 21.2. Client keys, certificates và API gateway

8. **Private key:** Key có được sinh/lưu phù hợp môi trường, không xuất vào logs/backups không bảo vệ?
9. **DPoP proof:** RS kiểm tra `typ`/signature/alg/`htm`/`htu`/`ath`/`iat`/nonce/`jti`?
10. **DPoP key binding:** Thumbprint proof khớp binding đáng tin từ AS?
11. **Replay uniqueness:** Shared replay store atomic cho mọi instance/region theo replay domain?
12. **Replay store failure:** Có fail-closed khi proof uniqueness là điều kiện bắt buộc?
13. **mTLS binding:** RS kiểm tra thumbprint từ **authenticated TLS peer certificate**, không từ header giả?
14. **Gateway:** Có chống bypass, spoofed forwarded headers và route/URI confusion?
15. **Service mesh:** Có phân biệt mesh workload cert và cert gắn access token với client gốc?
16. **Key/cert rotation:** Có runbook/overlap có kiểm soát và cách cấp token mới tương thích binding?
17. **Recovery:** Khi mất key/đổi thiết bị hoặc partner rotate cert, không tạo đường rebind token không xác thực?

### 21.3. Availability, rollout và vận hành

18. **Latency:** Đã benchmark proof verify, replay store, mTLS handshake, introspection và p95/p99 thực tế?
19. **Capacity:** Replay `jti` storage, cache, AS và PKI có chịu tải dự kiến cùng burst/failover?
20. **Clock:** Đồng hồ AS/RS/client/PKI được quản lý; freshness window/nonce policy có giới hạn?
21. **Revocation:** Khi token/key compromise, có revoke token/grant và đo propagation lag tới mọi RS/cache?
22. **Cache:** Positive introspection cache hard TTL không vượt `exp`, có partition issuer/audience/RS?
23. **Fail closed:** Khi AS/replay store/binding metadata hỏng, không hạ cấp xác thực?
24. **Business authorization:** Có ACL/tenant kiểm tra ở service layer và idempotency cho side effects?
25. **Migration:** Có canary, SDK guidance, client eligibility policy và deadline cho legacy Bearer?
26. **Rollback:** Có đường rollback không mở lại API nhạy cảm cho credential không binding?
27. **Observability:** Metrics/logs không chứa raw token/proof/key; có lý do lỗi để chẩn đoán?
28. **Tests:** Có negative test qua gateway thật cho proof mismatch, cert spoofing, cross-audience và race đa region?
29. **DR:** Có kiểm thử replay state restore, AS failover, PKI rollover và revocation consistency?
30. **Ownership:** Có người chịu trách nhiệm cập nhật chuẩn/thư viện, certificates, key incidents và SOP vận hành?

## 22. Kết luận: chọn cơ chế ràng buộc theo điểm nghẽn thực tế

**Đánh đổi triển khai token binding** là sự cân bằng giữa **giảm nguy cơ sử dụng lại token bị lộ** và **chi phí phải trả để chứng minh bên gửi thực sự nắm khóa/chứng chỉ bound với token**.

- **Bearer opaque token** dễ tương thích, nhưng bên giữ chuỗi token có thể thử trình token. TTL ngắn, scope/audience tối thiểu, HTTPS, introspection và revocation làm giảm rủi ro chứ không tạo proof-of-possession.
- **DPoP-bound opaque token** giúp chống kẻ chỉ có token text bằng proof JWT gắn request, nhưng cần quản lý private key, `cnf.jkt`, `ath`, `htm`/`htu`, `iat`/nonce/`jti`, replay store và vận hành multi-instance.
- **mTLS certificate-bound opaque token** tận dụng PKI/service identity và có thể phù hợp backend, nhưng cần cert lifecycle, TLS topology, gateway trust boundary và kiểm tra `cnf.x5t#S256` đúng chứng chỉ đã xác thực.

**Không có binding nào giải quyết mọi vấn đề OAuth**. RS vẫn phải xác minh token active qua introspection đáng tin, issuer/audience/scope/expiry, kiểm soát thu hồi và cache, ACL/tenant, cùng chính sách fail closed. Client hợp pháp vẫn có thể cố ý lặp lại thao tác ghi; **idempotency nghiệp vụ** là lớp bảo vệ riêng. Nếu attacker có thể điều khiển client và private key thì lợi ích của sender-constraining giảm đáng kể.

Quyết định triển khai tốt nhất là quyết định **được chứng minh bằng threat model, khả năng thực thi trên đúng đường production, kiểm thử negative cases và SLO vận hành đo được** — không chỉ bởi tên giao thức.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grants, access/refresh token, client và token type.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): tính chất Bearer, Authorization header và rủi ro token theft.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata và hợp đồng RS–AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước `exp` và token-related grants.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS, certificate-bound token, `cnf.x5t#S256`.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, key binding, `jti`, `htm`, `htu`, `iat`, `ath`, nonce và token type.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các biện pháp sender-constraining, replay/refresh protection và quản lý rủi ro OAuth.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn audience theo Resource Server.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation/token exchange cho downstream services.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims, chữ ký và khái niệm NumericDate.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code + PKCE, không tự biến token Bearer thành sender-constrained.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): tích hợp introspection và ánh xạ authorities cho opaque access token.
