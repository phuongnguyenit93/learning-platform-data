# Ngăn replay bằng binding: ràng buộc opaque access token với bên sở hữu khóa

**Replay attack** là hành vi lấy lại một credential hoặc thông điệp đã sử dụng hợp lệ rồi **gửi lại** để giả mạo bên được cấp quyền. Trong OAuth 2.0, bearer access token có đặc tính **“ai cầm token thì có thể trình token”**: nếu bị đánh cắp, token còn hiệu lực có thể bị sử dụng lại cho tới khi hết hạn, bị thu hồi hoặc bị chặn bởi kiểm soát khác.

**Ngăn replay bằng binding** là ràng buộc access token với **một khóa mật mã hoặc chứng chỉ** của bên nhận token; mỗi lần gọi API, bên gửi phải **chứng minh đang sở hữu vật liệu khóa tương ứng**. Chỉ có chuỗi access token bị lộ sẽ **không đủ** để truy cập Resource Server (RS). Các cơ chế quan trọng là **DPoP — Demonstrating Proof of Possession (RFC 9449)** và **mutual TLS certificate-bound access tokens (RFC 8705)**.

Đối với **opaque access token** trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, Authorization Server (AS) phát hành token không tự mô tả và lưu metadata về **scope, audience, thời hạn, trạng thái và thông tin binding**. RS xác minh token qua **OAuth 2.0 Token Introspection (RFC 7662)** hoặc nguồn tin cậy tương đương, sau đó đối chiếu **binding metadata do AS xác nhận** với **bằng chứng sở hữu khóa ở request hiện tại**.

> **Nguyên tắc:** `active: true`, đúng audience và đủ scope **chưa đủ** để chấp nhận một **sender-constrained token**. RS còn phải kiểm tra bằng chứng sở hữu khóa/chứng chỉ **trên chính request đang xử lý**. Nếu thiếu bằng chứng hoặc không so khớp, phải **từ chối**; không tự hạ cấp thành Bearer.

## 1. Mô hình đe dọa: replay bearer access token

Giả sử AS cấp opaque token **T1** cho ứng dụng `sales-portal`:

```text
Authorization Server:
  token = T1
  audience = orders-api
  scope = orders.read
  expires_at = 10:15
  status = active

Client:
  Authorization: Bearer T1

Attacker:
  có bản sao T1 do log/URL/client storage bị lộ
```

Nếu T1 là **Bearer token thuần**, attacker có thể thử:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
```

RS introspect token, thấy `active: true`, `aud=orders-api`, `scope=orders.read`. Nếu attacker gọi đúng đối tượng mà policy cho phép theo danh tính token, RS có nguy cơ trả dữ liệu vì **không có cách mặc định để phân biệt người giữ T1 hợp pháp và kẻ đã sao chép T1**.

Binding giúp giảm **rủi ro đánh cắp token riêng lẻ**, nhưng cần xác định giới hạn:

| Attacker nắm được gì? | Bearer token thường | Token ràng buộc DPoP/mTLS được kiểm tra đúng |
| --- | --- | --- |
| Chỉ chuỗi access token | Có thể replay nếu chưa hết hạn/thu hồi | **Chưa đủ**, thiếu khóa riêng/chứng chỉ |
| Token + toàn bộ khóa riêng hoặc client certificate private key tương ứng | Có thể replay | **Có thể replay**, vì đã có đủ vật liệu chứng minh |
| Token + một DPoP proof cũ đã dùng | Token có thể replay | Proof cũ phải bị từ chối bởi `jti` replay cache/freshness/nonce |
| Khả năng chạy mã độc trong chính client | Có thể lấy token | Có thể yêu cầu client **ký proof mới**, dù private key không xuất được |
| Chỉ có quyền gửi request nhưng không có token/binding key | Không đủ | Không đủ |

Binding **không thay thế** bảo vệ thiết bị, chống XSS/malware, TLS, phân quyền tài nguyên, giới hạn scope/audience, TTL và thu hồi.

## 2. Binding khác audience, scope, session và địa chỉ IP

Nhiều hệ thống gọi mọi “ràng buộc” là token binding, nhưng chúng có mục đích khác nhau:

| Kiểm soát | Trả lời câu hỏi | Chặn token bị sao chép như thế nào? |
| --- | --- | --- |
| **Audience (`aud`)** | Token dành cho RS nào? | Chặn dùng token **ở API sai đích**, không chứng minh ai đang gửi |
| **Scope (`scope`)** | Token được phép làm loại hành động nào? | Giảm quyền bị lạm dụng, không chứng minh người giữ token |
| **Expiration/TTL (`exp`)** | Token còn thời gian sử dụng không? | Giới hạn thời gian replay, không ngăn replay trong TTL |
| **Revocation** | AS có ngừng công nhận token không? | Chặn sau khi trạng thái thu hồi được RS biết |
| **Session/tenant binding trong policy** | Grant còn thuộc phiên/tenant hợp lệ không? | Có ích nếu xác minh động; vẫn có thể bị replay trong ngữ cảnh đó |
| **IP/User-Agent binding** | Request đến từ môi trường mạng có vẻ quen thuộc không? | Yếu: IP thay đổi, NAT/proxy chia sẻ, User-Agent giả được; không phải proof-of-possession |
| **DPoP key binding** | Bên gửi có thể ký bằng **private key** khớp token không? | Ngăn dùng **token riêng lẻ** nếu thiếu khóa |
| **mTLS certificate binding** | Kênh TLS hiện tại có chứng chỉ/private key khớp token không? | Ngăn dùng token riêng lẻ ngoài kết nối chứng minh được khóa |

**Dấu vân tay thiết bị**, cookie ngẫu nhiên hoặc header `X-Device-ID` có thể là tín hiệu phát hiện rủi ro, nhưng **không tương đương bằng chứng mật mã** nếu client tự khai. `client_id` của OAuth client cũng không phải bằng chứng sở hữu private key của request.

## 3. Kiến trúc tổng quát của sender-constrained opaque token

AS quyết định token được ràng buộc với **một khóa công khai hoặc chứng chỉ** tại thời điểm cấp. Nó lưu metadata binding cùng thông tin token:

```json
{
  "token_ref": "hmac_lookup_example",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": ["orders-api"],
  "scope": ["orders.read"],
  "expires_at": "2026-12-05T10:15:00Z",
  "revoked_at": null,
  "binding_method": "dpop",
  "confirmation": {
    "jkt": "base64url_jwk_thumbprint_example"
  }
}
```

Đây là **bản ghi AS minh họa**; `token_ref` không phải raw bearer token và `confirmation` là cấu trúc nội bộ của ví dụ. Trong **introspection response**, thông tin khóa xác nhận có thể được trình bày theo cấu trúc chuẩn **`cnf`** (confirmation) phù hợp với profile áp dụng.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client sở hữu private key
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Xin token + bằng chứng khóa theo cơ chế binding
    AS->>AS: Xác minh grant/client và bằng chứng sở hữu khóa
    AS->>AS: Sinh opaque T1, lưu aud/scope/exp/cnf
    AS-->>C: T1 (ràng buộc với khóa), token_type phù hợp
    C->>RS: T1 + bằng chứng sở hữu khóa mới cho request
    RS->>AS: Introspect T1 qua kênh được xác thực
    AS-->>RS: active=true, aud, scope, exp, cnf
    RS->>RS: Kiểm trạng thái + audience + scope + binding proof
    RS->>RS: Kiểm quyền người dùng/client trên tài nguyên
    RS-->>C: Kết quả hoặc lỗi
```

**RS phải biết policy token type**. Nếu AS yêu cầu sender-constrained token cho một client hoặc API, RS không được coi request thiếu proof là một Bearer token thông thường rồi chấp nhận nhờ `active: true`.

## 4. Hai cơ chế binding thường dùng: DPoP và mTLS

| Đặc tính | **DPoP (RFC 9449)** | **mTLS certificate-bound token (RFC 8705)** |
| --- | --- | --- |
| Bằng chứng bên gửi | **JWT proof ký bằng private key** cho mỗi HTTP request | **TLS client certificate** và private key ở kết nối hiện tại |
| AS gắn token với | JWK thumbprint, thông thường `cnf.jkt` | SHA-256 thumbprint chứng chỉ, `cnf["x5t#S256"]` |
| RS xác minh bằng | Chữ ký proof + `htm`/`htu`/`iat`/`jti`/`ath`/nonce khi yêu cầu, đối chiếu `jkt` | Kết nối mTLS đã xác thực + digest cert hiện tại khớp metadata |
| Nơi phù hợp thường gặp | OAuth client có khả năng ký proof; web/mobile/backend tùy threat model | Backend/service-to-service, hệ thống quản lý chứng chỉ tốt |
| Phụ thuộc kết thúc TLS | Cần HTTPS; xác minh proof độc lập tương đối với TLS termination, nhưng URL chuẩn hóa phải đúng | **Rất quan trọng**: RS/gateway phải có bằng chứng client cert từ TLS đã xác thực |
| Có cần giữ private key bí mật? | **Có** | **Có** |
| Nếu chỉ lộ token | Thường không đủ để replay | Thường không đủ để replay |
| Nếu private key bị lộ hoặc client bị điều khiển | Mất hiệu quả binding trong phạm vi khóa | Mất hiệu quả binding trong phạm vi chứng chỉ |

**mTLS client authentication** và **mTLS sender-constrained access token** là hai khái niệm có thể phối hợp nhưng **không đồng nghĩa**. Một hệ thống có thể xác thực client tại token endpoint bằng mTLS, nhưng muốn access token được ràng buộc certificate thì **AS phải phát hành metadata binding** và RS phải kiểm tra chứng chỉ khi dùng token.

## 5. DPoP hoạt động ở token endpoint như thế nào?

**DPoP** dùng một cặp khóa bất đối xứng. Client giữ private key; public JWK có thể xuất hiện trong header của DPoP proof. AS xác minh proof và gắn access token được cấp với **JWK thumbprint (`jkt`)**, tính theo **RFC 7638**.

Quy trình:

1. Client tạo/đọc cặp khóa được quản lý an toàn, có thuật toán chữ ký được AS hỗ trợ; không dùng shared secret `alg=HS256` hoặc `alg=none` như proof-of-possession DPoP.
2. Tạo **DPoP proof JWT mới** cho **HTTP method và URL của token endpoint**, với `jti` duy nhất, `iat` phù hợp và `nonce` nếu AS yêu cầu.
3. Gửi proof trong header `DPoP` khi xin access token; các yêu cầu xác thực OAuth client và grant **vẫn áp dụng**.
4. AS xác minh proof và binding policy, kiểm tra reuse/freshness, cấp opaque T1 và lưu `cnf.jkt` cùng metadata.
5. Token response cho token ràng buộc DPoP sử dụng **`token_type: "DPoP"`**, không âm thầm đổi thành Bearer.

HTTP request ví dụ (proof là placeholder, không phải JWT hợp lệ):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <jwt-proof-da-ky-cho-POST-https-auth-example-test-oauth2-token>

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

Trong trường hợp confidential client, request còn cần **client authentication theo phương thức đã đăng ký**; DPoP không tự thay thế xác thực client hoặc PKCE. Nếu dùng Client Credentials, grant và quy tắc client authentication sẽ khác; nguyên tắc binding vẫn là AS kiểm proof và quyền cấp token.

Một token response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_demo_DPoP_T1",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders.read"
}
```

Opaque access token không cần chứa khóa công khai có thể đọc bằng client; **binding nằm trong metadata tin cậy của AS**. Client **không được sửa chuỗi opaque token** để đổi thumbprint hay đổi public key.

## 6. DPoP proof JWT: những trường RS phải hiểu

DPoP proof là **JWT có chữ ký**, khác với access token. Header JWT thường có:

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

JWK trong header phải chứa **khóa công khai**, không chứa `d` hoặc thành phần private key. `alg` phải là thuật toán chữ ký bất đối xứng đã được policy chấp nhận, khớp với public key và kết quả xác minh. Không tin bất kỳ `alg` tùy ý mà proof tự chọn.

Payload proof khi dùng token tại RS:

```json
{
  "jti": "8c2c1ad5-f9aa-4697-9720-demo-nonsecret",
  "htm": "GET",
  "htu": "https://orders.example.test/v1/orders/42",
  "iat": 1796460000,
  "ath": "BASE64URL_SHA256_OF_ASCII_ACCESS_TOKEN",
  "nonce": "NONCE_IF_REQUIRED_BY_SERVER"
}
```

Các giá trị là giả; `iat` chỉ là ví dụ kiểu số thời gian Unix, không phải thời điểm bắt buộc cho mọi request. **`nonce` chỉ xuất hiện khi server áp dụng cơ chế nonce**; các trường còn lại phải được kiểm tra theo ngữ cảnh của RFC 9449.

| Claim | Ý nghĩa | Kiểm tra đúng |
| --- | --- | --- |
| **`jti`** | Định danh duy nhất của proof | Phát hiện proof bị gửi lại trong cửa sổ chấp nhận |
| **`htm`** | HTTP method | Phải khớp method thực nhận, ví dụ `GET` không dùng được cho `POST` |
| **`htu`** | URI HTTP đích | Khớp URI thực nhận theo quy tắc chuẩn hóa DPoP; **bỏ query và fragment** |
| **`iat`** | Thời điểm proof được phát hành | Chỉ chấp nhận trong freshness window/clock skew đã quy định |
| **`ath`** | Hash của **access token raw** | Khớp token được trình tại RS, ngăn ghép proof của token khác |
| **`nonce`** | Nonce do AS/RS yêu cầu khi áp dụng | Khớp nonce được server phát và còn được chấp nhận |

**DPoP proof cho token endpoint và RS khác nhau.** Tại **token endpoint**, proof chưa gắn một access token để gọi RS nên thông thường **không có `ath`**; tại **RS**, proof dùng với access token **phải có `ath`**. Không áp dụng mù quáng một schema duy nhất cho hai ngữ cảnh.

## 7. DPoP access token được trình tại Resource Server

Client gửi opaque token ràng buộc DPoP bằng scheme **`Authorization: DPoP`** và proof riêng trong header **`DPoP`**:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opq_demo_DPoP_T1
DPoP: <jwt-proof-da-ky-cho-GET-https-orders-example-test-v1-orders-42>
Accept: application/json
```

Hai header có hai vai trò:

- `Authorization: DPoP ...` mang **access token raw**, không phải JWT proof.
- `DPoP: ...` mang **JWT proof mới** để chứng minh private key và ràng buộc request.

RS kiểm token qua introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-introspection-cua-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_DPoP_T1&token_type_hint=access_token
```

Nếu hợp đồng introspection hỗ trợ thông tin confirmation key cho DPoP, AS có thể trả:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "jkt": "BASE64URL_RFC7638_THUMBPRINT_OF_DPOP_PUBLIC_JWK"
  }
}
```

**RS phải đối chiếu `cnf.jkt` do AS xác nhận với thumbprint của khóa công khai đã xác minh chữ ký DPoP proof**. Không được tin thumbprint do client tự gửi trong request body, query hoặc header bổ sung.

Nếu introspection không cung cấp binding metadata theo hợp đồng cần thiết, RS không có đủ căn cứ để chấp nhận token sender-constrained; phải **từ chối hoặc sử dụng cơ chế xác minh binding tin cậy khác**, không mặc định coi `cnf` bị thiếu là “đã chứng minh”.

## 8. Quy trình kiểm DPoP ở RS, theo đúng thứ tự tin cậy

```mermaid
flowchart TD
    A["Nhận HTTPS request"] --> B{"Authorization dùng DPoP và có proof?"}
    B -- "Không" --> Z["Từ chối, không downgrade sang Bearer"]
    B -- "Có" --> C["Xác minh chữ ký JWT proof và public JWK/alg/typ"]
    C --> D{"Chữ ký + cấu trúc hợp lệ?"}
    D -- "Không" --> Z
    D -- "Có" --> E["So htm, htu, iat, nonce và ath"]
    E --> F{"Ràng buộc request hợp lệ?"}
    F -- "Không" --> Z
    F -- "Có" --> G["Đánh dấu jti atomically trong replay store"]
    G --> H{"jti mới và replay store tin cậy?"}
    H -- "Không" --> Z
    H -- "Có" --> I["Introspect opaque token / cache còn hiệu lực"]
    I --> J{"active=true và cnf.jkt khớp khóa proof?"}
    J -- "Không/AS unavailable" --> Z
    J -- "Có" --> K{"audience + scope + quyền tài nguyên hợp lệ?"}
    K -- "Không" --> Z
    K -- "Có" --> L["Cho phép request"]
```

Sơ đồ có ý nghĩa **các điều kiện phải được kiểm**, không bắt buộc mọi hệ thống gọi introspection sau replay cache đúng thứ tự này. Có thể introspect sớm hơn để giảm cache replay không cần thiết, miễn **không cấp quyền trước khi toàn bộ điều kiện hoàn tất** và tránh DoS.

Checklist kiểm tra proof:

1. **HTTPS** và policy endpoint tin cậy; không chấp nhận nhiều Authorization/proof header mơ hồ.
2. **JWT signature** bằng public JWK trong proof; kiểm `typ=dpop+jwt`, `alg` được hỗ trợ, loại key, public-only JWK.
3. **`htm` chính xác** với method HTTP request; ngăn proof GET bị dùng cho POST.
4. **`htu` chính xác** với URI đích theo quy tắc RFC 9449, không lấy nguyên URL gồm query hoặc fragment để so tùy tiện.
5. **`iat` đủ mới**, đồng hồ/clock skew trong giới hạn; **`nonce` hợp lệ** nếu server yêu cầu.
6. **`jti` chưa dùng**, ghi nhận atomically vào replay cache với TTL phù hợp freshness window; tránh race đa node.
7. **`ath` khớp token đang được trình**; không lấy hash của `Authorization` header hay JWT proof.
8. **Token active, đúng issuer/AS và có metadata binding (`cnf.jkt`)** từ nguồn đáng tin; thumbprint khóa proof **khớp**.
9. **Audience, scope, hạn, trạng thái grant/client/subject và quyền trên tài nguyên** vẫn được kiểm tra.

**Không phải DPoP proof JWT nào có chữ ký hợp lệ cũng là access token JWT hợp lệ.** DPoP proof là chứng minh sở hữu khóa cho một request, không được dùng thay thế OAuth access token.

## 9. Tính `ath` và `jkt`: hai phép hash khác nhau

`ath` = **base64url(SHA-256(ASCII bytes của raw access token))**, bỏ padding `=`. Nó gắn proof với **token đang được trình**.

`jkt` = **JWK SHA-256 thumbprint (RFC 7638)** của **public key** đã xác minh, dùng để đối chiếu với binding được AS cấp. Không được dùng `ath` thay `jkt`; hai giá trị không liên quan về input.

Ví dụ Python **chỉ tính `ath`**, không xác minh JWT:

```python
import base64
import hashlib


def access_token_hash_for_dpop(raw_access_token: str) -> str:
    # Token trong OAuth HTTP Authorization là chuỗi ASCII hợp lệ.
    # Nếu adapter nhận token sai cú pháp, phải từ chối trước khi gọi hàm này.
    raw_bytes = raw_access_token.encode("ascii")
    digest = hashlib.sha256(raw_bytes).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


token = "opq_demo_DPoP_T1"  # Ví dụ giả, không phải credential thật.
ath = access_token_hash_for_dpop(token)
assert isinstance(ath, str)
assert "=" not in ath
```

**Không tự xây bộ xác minh DPoP từ vài hàm hash.** Trong production cần thư viện JOSE/JWK đã được kiểm thử, xác minh chữ ký, kiểm claim theo RFC 9449, chống alg confusion, policy clock/nonce và replay store. Không ghi `ath` cùng raw token vào log nhạy cảm; fingerprint tuy không là bearer credential nhưng vẫn có thể liên kết request.

### Sai lầm thường thấy

| Sai | Đúng |
| --- | --- |
| Hash body JSON hoặc URL thay cho token để tạo `ath` | Hash **raw access token** |
| Lấy `jkt` từ một trường JSON do client tự khai | Tính từ **public JWK đã xác minh chữ ký proof**, đối chiếu metadata AS |
| Dùng `jti` như token ID | `jti` là ID của **proof**, mỗi proof cần giá trị mới |
| Cho `alg=none` hoặc thuật toán HMAC tùy ý | Chỉ thuật toán chữ ký bất đối xứng đã được policy chấp thuận |
| Dùng `client_id` làm bằng chứng proof | Bắt buộc kiểm private-key possession bằng chữ ký |

## 10. Chống replay DPoP proof bằng `jti`, thời gian và nonce

DPoP proof mới chỉ có ý nghĩa nếu RS không chấp nhận **một proof đã dùng** nhiều lần trong cửa sổ được phép. Nếu không có cơ chế chống replay, attacker giữ được **token + một proof đã được ký** có thể phát lại request trước khi `iat` hết freshness window.

Một replay store phân tán có thể dùng **atomic insert-if-absent**:

```text
replay_key = HMAC(server_replay_cache_key,
                  issuer_id || separator || public_jwk_thumbprint
                  || separator || proof_jti)

try_mark_once(replay_key, ttl=proof_acceptance_window + clock_skew)

  nếu tạo mới thành công -> proof chưa từng thấy, tiếp tục
  nếu key đã tồn tại     -> replay/duplicate, từ chối
  nếu replay store lỗi   -> không thể bảo đảm chống replay, không fail-open
```

Đây là **một mẫu thiết kế cache**, không phải định dạng bắt buộc của RFC. Nếu sử dụng Redis hoặc cơ sở dữ liệu, thao tác “đánh dấu nếu chưa có” phải **nguyên tử**, ví dụ `SET key value NX PX ttl_ms` trên một replay-store triển khai có tính nhất quán đúng với threat model. Một cặp thao tác `GET` rồi `SET` riêng biệt dễ bị **race** khi hai RS xử lý đồng thời.

Chính sách key ở ví dụ gắn **issuer và public key thumbprint** với `jti`. Không tin `jti` là giá trị tự tạo có entropy đủ cao nếu client có bug; RS cần giới hạn kích thước và kiểm định dạng phù hợp. Hạn cache nên tương thích với giới hạn `iat`, skew và nonce; không chọn TTL ngắn hơn khoảng thời gian proof còn được chấp nhận.

### Mã giả chống race hai request

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/attacker
    participant R1 as RS node 1
    participant R2 as RS node 2
    participant Store as Replay store chia sẻ
    C->>R1: Proof jti=J1 + token T1
    C->>R2: Replay cùng proof J1 + T1
    R1->>Store: Atomic SET-if-absent(key(J1), TTL)
    R2->>Store: Atomic SET-if-absent(key(J1), TTL)
    Store-->>R1: Một request có thể thắng
    Store-->>R2: Request còn lại nhận already-exists
    R1->>R1: Tiếp tục các kiểm tra bắt buộc
    R2-->>C: Từ chối duplicate proof
```

Nếu các node RS chỉ giữ **local in-memory cache riêng** mà không đồng bộ, cùng proof có thể bị dùng một lần tại **mỗi node**, làm suy yếu chống replay. Với triển khai đa vùng, cần mô tả rõ phạm vi đồng bộ, tính nhất quán và SLO chống replay. Một cache eventual-consistency không tự bảo đảm chống duplicate đồng thời trên hai region.

### Server nonce có vai trò gì?

**Server-provided nonce** có thể giúp AS/RS yêu cầu proof chứa một giá trị do server phát, hữu ích khi kiểm soát độ tươi và giảm phụ thuộc vào đồng hồ của client. Khi server yêu cầu nonce, client phải tạo **proof mới** chứa nonce đó và server phải xác minh. Nonce **không thay thế** `jti` replay defense, chữ ký hay `ath`.

Nếu server yêu cầu proof mới do thiếu nonce, nó có thể gửi header `DPoP-Nonce` và thông báo lỗi/khả năng retry theo **RFC 9449**. Client phải tránh retry vô hạn; không tái gửi nguyên proof cũ rồi mong được chấp nhận.

## 11. DPoP bind method và URI nhưng không ký toàn bộ request

`htm` và `htu` giúp giới hạn proof cho **method + URI**:

| Proof được tạo cho | Request đang tới | Kỳ vọng |
| --- | --- | --- |
| `GET https://orders.example.test/v1/orders/42` | Chính GET tại path đó | Có thể qua bước method/URI |
| GET /orders/42 | POST /orders/42 | Từ chối `htm` |
| GET /orders/42 | GET /orders/43 | Từ chối `htu` |
| GET ở `orders.example.test` | GET ở `billing.example.test` | Từ chối `htu`/audience không phù hợp |
| GET /orders/42?page=1 | GET /orders/42?page=2 | `htu` **không bao gồm query**; cần kiểm soát khác cho semantics query |

Theo RFC 9449, DPoP proof không tự ký toàn bộ **query string, request body hoặc các header tùy ý**. Điều đó có nghĩa **bảo vệ replay DPoP không tương đương đảm bảo tính toàn vẹn toàn bộ nội dung giao dịch**.

Ví dụ với `POST /transfers`, kể cả khi DPoP proof mới và hợp lệ:

- RS vẫn phải kiểm **scope/role/tenant/quyền** đối với chuyển tiền.
- Cần cơ chế **business idempotency** hoặc transaction constraint để tránh tạo hai giao dịch khi client gửi hai request hợp lệ với **hai proof khác nhau**.
- Cần TLS và các kiểm tra input, CSRF khi dùng cookie, chống XSS và kiểm soát anti-fraud thích hợp.
- Nếu cần ký payload hoặc ràng buộc số tiền/người nhận, phải có cơ chế **message integrity riêng**, không suy ra DPoP đã ký nội dung đó.

**Hai request hợp lệ có proof khác nhau nhưng cùng nghiệp vụ** không phải “DPoP proof replay” theo `jti`. Đây là bài toán **idempotency ở lớp ứng dụng**.

## 12. mTLS binding: ràng buộc token với chứng chỉ TLS của client

**RFC 8705** định nghĩa OAuth 2.0 mutual TLS client authentication và certificate-bound access tokens. Khi phát hành token ràng buộc chứng chỉ, AS có thể lưu **SHA-256 thumbprint của chứng chỉ client** mà bên xin token đã dùng để chứng minh sở hữu private key.

Một introspection response của token certificate-bound có thể chứa:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_OF_DER_CLIENT_CERT"
  }
}
```

RS chỉ chấp nhận request nếu:

1. Kết nối **mTLS của client tới RS (hoặc trusted TLS termination)** đã xác thực và đúng security policy.
2. RS có **đúng chứng chỉ client thực sự được trình tại TLS handshake**, không phải một giá trị do HTTP client tự ghi.
3. Tính SHA-256 trên **DER bytes của chứng chỉ** được xác nhận, biểu diễn base64url không padding.
4. Digest khớp **`cnf["x5t#S256"]` từ AS**; token còn active, đúng audience, scope và quyền tài nguyên.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client có private key và cert
    participant G as Trusted mTLS gateway
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>G: TLS handshake: client cert + proof sở hữu private key
    G->>G: Xác minh cert theo trust policy
    C->>G: Authorization: Bearer opaque T1
    G->>RS: Request qua kênh bảo vệ + cert identity đã xác minh
    RS->>AS: Introspect opaque T1
    AS-->>RS: active=true, cnf.x5t#S256, aud, scope
    RS->>RS: Hash chứng chỉ TLS đã xác minh, so với cnf
    RS->>RS: Kiểm quyền API/tài nguyên
    RS-->>C: Kết quả được phép
```

**Ví dụ thuật toán tính certificate thumbprint** (chứng chỉ đã được TLS stack kiểm tra trước đó):

```python
import base64
import hashlib


def certificate_sha256_thumbprint(cert_der_bytes: bytes) -> str:
    digest = hashlib.sha256(cert_der_bytes).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


# cert_der_bytes phải đến từ TLS stack/gateway được tin cậy;
# tuyệt đối không lấy từ header HTTP do client tự gửi.
```

**Giới hạn mã:** chỉ tính hash; **không tự xác minh certificate chain, hostname, expiry, revocation hoặc private-key possession**. Những công việc này thuộc TLS layer và chính sách xác thực mTLS đã triển khai. RS phải biết chắc chứng chỉ được dùng **ở kết nối của request hiện tại**.

## 13. mTLS phía proxy: ranh giới tin cậy dễ bị phá

Khi TLS kết thúc ở ingress hoặc API gateway, backend RS có thể **không trực tiếp nhìn thấy client certificate**. Một số hệ thống truyền metadata certificate qua header nội bộ, nhưng chỉ an toàn khi:

- Gateway **thực sự yêu cầu và xác minh mTLS** với client.
- Gateway **xóa/ghi đè** mọi header như `X-Client-Cert`, `X-Forwarded-Client-Cert` do client bên ngoài tự gửi.
- Gateway và RS kết nối qua **kênh xác thực, chống sửa đổi**, với network ACL/identity rõ ràng.
- RS chỉ tin header certificate metadata từ **gateway được đăng ký**, không từ mọi service hoặc đường vào trực tiếp.
- Header được định dạng/escape/size-limit an toàn; RS không diễn giải một chuỗi certificate do caller gửi là chứng chỉ đã xác thực.

**Lỗi nguy hiểm:** backend nhận `X-Client-Cert: <cert-A>` từ Internet rồi băm và thấy khớp `cnf`, dù client không chứng minh sở hữu private key của cert-A. Khi đó binding trở thành **một header có thể giả mạo**.

Nếu không thiết lập được ranh giới giữa mTLS ingress và backend, RS **không có bằng chứng sender constraint** và phải từ chối request ràng buộc mTLS.

## 14. DPoP và mTLS không phải hai cách đánh vần của “Bearer”

| Sai lầm | Lỗ hổng tạo ra | Cách xử lý |
| --- | --- | --- |
| Chấp nhận `Authorization: Bearer T1` khi T1 được cấp DPoP | Token bị lộ dùng lại mà không cần proof | Tuân thủ `token_type=DPoP` và kiểm DPoP proof bắt buộc |
| Có DPoP proof nhưng không so `cnf.jkt` | Attacker có thể ký proof bằng **khóa của chính mình** | Đối chiếu thumbprint do AS xác nhận |
| Chỉ kiểm chữ ký DPoP, bỏ `ath` | Proof bị ghép với token khác | Kiểm hash access token |
| Bỏ `jti`/freshness | Proof đã dùng được phát lại | Replay cache, time window, nonce khi cần |
| mTLS đã thành công tại token endpoint nhưng RS không kiểm certificate | Access token trở thành Bearer ở RS | So `cnf.x5t#S256` với TLS cert của request |
| Dùng certificate HTTP header tự khai | Spoof private key possession | Trusted TLS termination và bảo vệ header nội bộ |
| Lấy IP/UA thay `cnf` | Dễ bị giả/mạng đổi | Sender constraint dựa trên khóa mật mã |
| Cho qua nếu introspection timeout | Fail-open khi không chứng minh binding/token | Không cấp quyền nếu thiếu kết quả hợp lệ |
| Cho DPoP proof trong query URL | Credential/proof lộ qua log, referer | Sử dụng HTTP header đúng, bảo vệ log |

Một Resource Server có thể hỗ trợ cả **Bearer, DPoP và mTLS-bound access token**, nhưng phải có **policy loại token được chấp nhận cho từng endpoint/client** và **không hạ cấp bảo mật khi cơ chế binding lỗi**. Không tự chuyển DPoP token sang Bearer chỉ vì client không biết ký.

## 15. Binding, refresh-token rotation và thu hồi

Access token và refresh token có vòng đời khác nhau:

- **Access token** dùng tại RS; binding hạn chế việc replay access token riêng lẻ.
- **Refresh token** dùng tại token endpoint; nếu lộ, attacker có thể thử xin access token mới, nên refresh token cũng cần chống replay theo chính sách OAuth.
- **RFC 9700** yêu cầu public client refresh token có **sender-constraining hoặc refresh-token rotation** để phát hiện/phòng chống replay khi dùng refresh token; lựa chọn cụ thể tùy AS và loại client.
- Nếu AS hỗ trợ ràng buộc refresh token với khóa DPoP, token endpoint phải kiểm proof tương ứng khi refresh, không chỉ kiểm chuỗi R1. **Ràng buộc access token không tự ràng buộc refresh token**.
- Rotation R1 → R2 và phát access token T2 phải được thực hiện an toàn, chống race, kiểm grant/client/consent/scope/audience và ngăn cấp token từ family đã revoked.

### Ví dụ refresh dùng DPoP

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <jwt-proof-moi-da-ky-cho-token-endpoint>

grant_type=refresh_token&refresh_token=<refresh-token-gia>
```

Đây là request khái niệm; còn có **client authentication** theo đăng ký khi cần. DPoP proof cho **token endpoint** không có `ath` vì không phải proof để dùng access token tại RS; AS kiểm nonce/jti/freshness và binding của refresh token khi chính sách áp dụng.

### Key rotation khi token đã được ràng buộc

Nếu client đổi cặp khóa DPoP **K1 → K2**, một access token T1 đã gắn `cnf.jkt(K1)` **không tự trở thành token gắn K2**. Muốn dùng K2, client cần **token mới được AS phát hành với binding mới** qua grant/token exchange/refresh flow được phép. Không sửa `cnf` trong database tùy tiện để “chuyển chủ” T1, đặc biệt nếu K1 nghi bị lộ.

Với mTLS, thay client certificate cũng thay `x5t#S256`; token cũ có thể không dùng được với certificate mới. Hệ thống cần **giai đoạn cấp token mới phù hợp** thay vì vô hiệu hóa kiểm tra certificate để giữ uptime.

## 16. Introspection cache và khả năng chịu lỗi với binding

RS có thể cache metadata introspection để giảm latency:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "jkt": "BASE64URL_RFC7638_THUMBPRINT_OF_DPOP_PUBLIC_JWK"
  }
}
```

**Chỉ cache kết quả token state/metadata, không cache quyết định “đã kiểm DPoP proof cho mọi request sau”.** Mỗi request cần proof mới và validation, hoặc bằng chứng mTLS trên kênh của request đó. Một introspection `active: true` còn trong TTL không chứng minh `jti` mới, `htm` đúng hoặc client cert đúng.

| Thành phần | Có thể cache gì? | Không được bỏ qua |
| --- | --- | --- |
| RS introspection cache | `active`, `aud`, `scope`, `exp`, `cnf` theo hợp đồng | TTL, revocation, đúng issuer/RS, permission hiện tại |
| DPoP replay store | Dấu đã thấy `jti` theo khóa/thời gian | Atomicity, freshness, nonce, key consistency |
| TLS session cache | Cơ chế session TLS theo TLS stack | Xác minh client certificate và channel identity theo policy |
| AS grant/binding store | Metadata token và khóa binding | Thu hồi, user/client/grant state và key rotation |

### AS hoặc replay store không sẵn sàng

| Tình huống | Kết luận | Hành vi bảo vệ |
| --- | --- | --- |
| AS introspection trả `active: false` | Token không được công nhận | Từ chối, thường `401 invalid_token` |
| AS introspection timeout, không có cache xác minh còn hạn | Chưa biết token có hiệu lực không | **Không cấp quyền**, có thể `503` |
| DPoP replay store unavailable | Không thể bảo đảm `jti` chưa dùng trong policy đã chọn | **Không cấp quyền** hoặc chuyển sang cơ chế bảo đảm tương đương, không bỏ replay check |
| RS chỉ có cache `active: true` nhưng client không gửi proof | Token có state cũ nhưng thiếu sender proof | Từ chối |
| mTLS gateway không cung cấp cert đã xác minh | Thiếu bằng chứng chứng chỉ hiện tại | Từ chối, không tin header tự khai |
| Token bị revoke trong lúc RS cache active | Cache có thể chậm phản ánh thu hồi | TTL/invalidation và SLO revoke phải được đánh giá |

Cache introspection key phải ràng buộc **issuer/AS, token fingerprint và ngữ cảnh RS/caller** nếu AS lọc metadata theo caller. Không lưu raw access token, private key, client cert private key hoặc DPoP proof chứa thông tin nhạy cảm trong log/metric. `jti` cũng không nên được dùng như metric label giá trị riêng lẻ.

## 17. Mã giả xác minh DPoP end-to-end

Đây là **pseudocode Python** dành cho việc thiết kế adapter, không phải middleware bảo mật hoàn chỉnh. Các hàm `verify_dpop_jwt`, `get_introspection_metadata` và `atomic_claim_jti` là **hàm trừu tượng**, phải được hiện thực bằng thư viện JOSE và hạ tầng tin cậy đã kiểm thử:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    allow: bool
    reason: str


def verify_dpop_bound_request(request, *, expected_aud, now_utc):
    # 1) Header token phải mang scheme DPoP, proof phải tồn tại.
    token = extract_single_authorization_token(request, scheme="DPoP")
    proof_jwt = extract_single_header(request, name="DPoP")
    if not token or not proof_jwt:
        return Decision(False, "missing_dpop_token_or_proof")

    # 2) JOSE layer: alg/typ/public JWK và signature được xác minh.
    proof = verify_dpop_jwt(proof_jwt)
    if not proof.valid:
        return Decision(False, "invalid_dpop_proof")

    # 3) Kiểm ràng buộc HTTP request và freshness/nonce.
    if proof.htm != request.method:
        return Decision(False, "method_mismatch")
    if proof.htu != externally_visible_uri_without_query(request):
        return Decision(False, "uri_mismatch")
    if not acceptable_iat_and_nonce(proof, now_utc):
        return Decision(False, "stale_or_missing_nonce")
    if not constant_time_equal(
        proof.ath, access_token_hash_for_dpop(token)
    ):
        return Decision(False, "access_token_hash_mismatch")

    # 4) Introspection được xác thực hoặc cache metadata còn TTL.
    metadata = get_introspection_metadata(token)
    if not isinstance(metadata, dict):
        return Decision(False, "token_verification_unavailable")
    if metadata.get("active") is not True:
        return Decision(False, "invalid_token")
    cnf = metadata.get("cnf")
    if not isinstance(cnf, dict) or cnf.get("jkt") != proof.verified_jkt:
        return Decision(False, "confirmation_key_mismatch")

    # 5) Chống proof replay; thao tác atomically trên replay store đáng tin.
    if not atomic_claim_jti(proof.verified_jkt, proof.jti):
        return Decision(False, "duplicate_or_unverifiable_proof")

    # 6) Policy OAuth + authorization nghiệp vụ trên tài nguyên.
    if not audience_matches(metadata, expected_aud):
        return Decision(False, "wrong_audience")
    if not required_scopes_and_resource_policy_allow(request, metadata):
        return Decision(False, "insufficient_permission")
    return Decision(True, "allowed")
```

**Không copy chạy nguyên văn:** các hàm phụ trợ chưa được định nghĩa có chủ đích. Cần kiểm tra type/schema chặt chẽ cho toàn bộ proof, `cnf` và response của AS, chữ ký/algorithm confusion, URL canonicalization đúng RFC, atomic replay cache và timeout. Nếu phân loại chính xác lỗi `duplicate` và `unavailable` quan trọng cho vận hành, `atomic_claim_jti` nên trả kết quả đa trạng thái thay vì Boolean, nhưng **cả hai trường hợp đều không được cấp quyền**.

## 18. Phân biệt HTTP lỗi ở AS/RS khi proof không hợp lệ

| Ngữ cảnh | Lỗi | Hành vi |
| --- | --- | --- |
| Token endpoint nhận DPoP proof sai | Proof sai chữ ký/claims hoặc binding không hợp lệ | Trả lỗi OAuth/DPoP thích hợp, không cấp access token |
| AS/RS yêu cầu DPoP nonce mới | Proof thiếu/không hợp lệ nonce theo policy | Phát challenge/`DPoP-Nonce` theo RFC 9449 và giới hạn retry |
| RS nhận DPoP token không có proof | Thiếu bằng chứng sở hữu khóa | **Từ chối** request |
| RS nhận proof có `ath` không khớp token | Proof không gắn token đang dùng | **Từ chối** request |
| RS phát hiện `jti` đã dùng | Proof bị replay/duplicate | **Từ chối**, ghi metric/audit không lộ credential |
| RS token `active: false` | Token hết hạn/revoked/unknown hoặc không được công nhận | Thường `401 invalid_token` |
| RS token active, proof đúng nhưng `aud` sai | Token sai RS | Thường `401 invalid_token` |
| RS token active, proof đúng nhưng thiếu scope | Thiếu quyền thao tác | `403 insufficient_scope` |
| AS/replay store unavailable, không có bằng chứng tin cậy | Không thể xác minh | Không cấp quyền, có thể `503` |

Một Bearer challenge điển hình cho token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Đối với endpoint hỗ trợ **DPoP**, scheme và các mã lỗi trong `WWW-Authenticate` phải **theo RFC 9449 và hợp đồng tích hợp**, không giả định mọi lỗi DPoP đều được biểu diễn như lỗi Bearer trên. Ví dụ, RS có thể yêu cầu DPoP nonce bằng header:

```http
HTTP/1.1 401 Unauthorized
DPoP-Nonce: <server-issued-nonce>
WWW-Authenticate: DPoP error="use_dpop_nonce"
Cache-Control: no-store
```

Các placeholder không phải nonce/credential thật. Client tạo proof mới theo challenge; không gửi lại proof cũ như một replay. Không trả chi tiết private key, thumbprint nhạy cảm, raw token hoặc `jti` trong body lỗi công khai.

## 19. Tình huống thực tế: token bị lộ nhưng khóa vẫn an toàn

Giả sử AS cấp **opaque DPoP access token T1** cho `sales-portal`, audience `orders-api`, scope `orders.read`, hạn 10 phút. Private key K1 nằm trong bộ lưu khóa của ứng dụng; AS lưu `cnf.jkt(K1)`.

| Mốc | Sự kiện | Điều xảy ra khi binding được kiểm đúng |
| --- | --- | --- |
| **10:00** | Client dùng proof P1 với K1 để xin T1 | AS cấp T1 ràng buộc với thumbprint K1 |
| **10:01** | Client gửi T1 + proof P2 cho GET /orders/42 | RS xác minh signature, `ath`, `jti`, `htu/htm` và `cnf.jkt` |
| **10:02** | Log vô tình lộ **chỉ T1** | Attacker có chuỗi token nhưng không có K1 |
| **10:02:05** | Attacker gửi `Authorization: DPoP T1` và proof ký bằng K-A | `cnf.jkt(K-A) != cnf.jkt(K1)` nên bị từ chối |
| **10:02:10** | Attacker gửi lại proof P2 đã quan sát | Replay `jti`/freshness/nonce phải bị từ chối |
| **10:03** | Đội bảo mật phát hiện lộ T1 | Thu hồi T1, điều tra log và đánh giá nguy cơ K1 |
| **Sau khi AS revoke/cache invalidate** | T1 được introspect lại | `active: false`, RS từ chối bất kể proof |
| **10:04** | Client xin token mới T2 theo grant hợp lệ | AS kiểm policy và binding mới/hiện tại trước khi cấp |

**Giới hạn quan trọng:** nếu attacker **cũng đánh cắp private key K1**, hoặc có thể điều khiển client ký proof mới, binding không thể phân biệt kẻ tấn công với bên hợp lệ chỉ dựa trên khóa. Lúc đó phải **revoke token/family/grant, rotate key và khôi phục thiết bị/ứng dụng** theo quy trình ứng phó sự cố.

## 20. Ma trận kiểm thử chống replay bằng binding

| Test | Kỳ vọng |
| --- | --- |
| Opaque Bearer access token bị lộ nhưng không binding | Thấy nguy cơ replay nếu các điều kiện khác vẫn hợp lệ |
| T1 DPoP gửi thiếu header `DPoP` | Từ chối |
| T1 DPoP gửi với `Authorization: Bearer` | Không downgrade token sender-constrained thành Bearer |
| Proof JWT `alg=none` hoặc alg đối xứng không được phép | Từ chối |
| Proof JWT chứa private JWK fields hoặc typ sai | Từ chối |
| Proof ký bằng K-A nhưng AS lưu `cnf.jkt(K1)` | Từ chối vì mismatch |
| Proof đúng key nhưng `ath` của T2 trong khi dùng T1 | Từ chối |
| Proof GET /orders/42 dùng cho POST /orders/42 | Từ chối `htm` |
| Proof /orders/42 dùng cho /orders/43 | Từ chối `htu` |
| Proof `iat` quá cũ hoặc tương lai ngoài skew policy | Từ chối |
| Server yêu cầu nonce nhưng proof thiếu/nonce không đúng | Challenge/từ chối theo policy |
| Hai node RS nhận cùng `jti` đồng thời | Tối đa một atomic claim thành công trong replay domain |
| Replay store unavailable | Không cho qua bằng cách bỏ `jti` check |
| RS dùng per-node replay cache không đồng bộ | Test phát hiện khả năng replay qua node khác |
| Introspection trả `active: true` nhưng thiếu `cnf` bắt buộc | Từ chối hoặc cơ chế binding trusted tương đương |
| Introspection trả `active: false` dù proof hợp lệ | Từ chối token |
| Token active, proof hợp lệ nhưng audience sai | Từ chối |
| Token active, proof hợp lệ nhưng thiếu scope | `403 insufficient_scope` |
| Token đủ audience/scope nhưng khác tenant | Từ chối theo authorization nghiệp vụ |
| mTLS-bound token gửi mà không có TLS client cert | Từ chối |
| Client giả header `X-Forwarded-Client-Cert` ngoài Internet | Gateway xóa/ghi đè, không coi là TLS proof |
| Chứng chỉ hợp lệ nhưng thumbprint khác `cnf.x5t#S256` | Từ chối |
| TLS termination không truyền thông tin cert đáng tin | RS từ chối, không suy diễn |
| Đổi DPoP key K1 → K2 nhưng dùng T1 binding K1 | Không tự rebinding; cần token mới |
| Refresh token rotation/reuse | Replay refresh bị chặn theo chính sách AS |
| Cùng hai request POST nghiệp vụ nhưng proof khác nhau | DPoP có thể chấp nhận cả hai; cần business idempotency riêng |
| Access token revoked nhưng RS còn cache `active: true` | Độ trễ bị giới hạn theo TTL/invalidation SLO |
| AS introspection timeout, không cache tin cậy | Không cấp quyền |
| Log/tracing/metric chứa raw token, private key hoặc certificate key | Test redaction phát hiện và loại bỏ |

## 21. Checklist thiết kế và câu hỏi tự kiểm tra

**Checklist triển khai:**

- Phân biệt **Bearer replay**, **DPoP proof replay**, **refresh-token reuse** và **duplicate business operation**; chúng cần biện pháp khác nhau.
- AS cấp token ràng buộc với **khóa/chứng chỉ đã được xác minh**, lưu confirmation metadata (`cnf.jkt` hoặc `cnf.x5t#S256`) cùng scope/audience/expiry.
- RS dùng introspection được xác thực hoặc nguồn xác minh tin cậy; **không chấp nhận token chỉ vì `active: true`** nếu chính sách yêu cầu binding.
- Với DPoP: xác minh signature/alg/typ/public JWK, `htm`, `htu`, `iat`, `jti`, `ath` và `nonce` khi server yêu cầu.
- `jti` phải được chống reuse trong **cửa sổ hợp lệ**, với replay store **atomic và nhất quán** giữa các node trong replay domain; không fail-open khi store lỗi.
- So `cnf.jkt` do AS xác nhận với thumbprint public key đã xác minh, không lấy từ header/query do client tự khai.
- Với mTLS: xác minh TLS client certificate và private-key possession ở trusted TLS layer; so `cnf.x5t#S256`; không tin certificate header từ Internet.
- Không hạ cấp token **DPoP/mTLS-bound** thành **Bearer** khi thiếu proof/cert hoặc khi backend không hiểu metadata.
- RS tiếp tục kiểm tra **audience, scope theo operation, thời hạn, revoke/grant state và quyền trên tài nguyên/tenant**.
- Phân biệt **introspection `active:false`** với **AS/replay store unavailable**; không cấp quyền khi không thể xác minh.
- Thiết kế **token/key rotation và incident response**: token cũ không tự đổi binding khi private key/chứng chỉ thay; revoke/reissue đúng policy.
- Không log raw token, refresh token, DPoP proof, private key, client secret hoặc dữ liệu chứng chỉ nhạy cảm; dùng audit/correlation ID có kiểm soát.
- Đo replay rejection, freshness failures, key mismatch, replica/cache lag và SLO thu hồi; test xuyên gateway/AS/RS với nhiều node.
- Đối với thao tác tài chính/ghi dữ liệu, thêm **business idempotency**, không dựa hoàn toàn vào DPoP proof `jti`.

**Câu hỏi tự kiểm tra:**

1. Tại sao opaque token có `active: true` và scope đúng vẫn có thể bị replay nếu là Bearer thuần?
2. Binding bằng DPoP/mTLS khác audience, scope và IP binding thế nào?
3. Trong DPoP, `jkt` và `ath` được tính từ hai đối tượng nào? Vì sao không được dùng thay thế nhau?
4. Vì sao `jti` replay store phải nguyên tử và chia sẻ giữa các RS node xử lý cùng replay domain?
5. Claim `htm` và `htu` bảo vệ điều gì? Vì sao DPoP không tự bảo vệ toàn bộ query/body?
6. Với DPoP token gửi tới RS, `Authorization` và `DPoP` headers chứa thông tin khác nhau ra sao?
7. Vì sao HTTP header `X-Client-Cert` do client gửi không chứng minh được mTLS private-key possession?
8. Nếu client đổi private key DPoP, một opaque token đã bind khóa cũ có dùng ngay bằng khóa mới được không?
9. Token DPoP bị lộ cùng private key có còn được binding bảo vệ không? Cần biện pháp gì?
10. Khi AS introspection hoặc replay store timeout, vì sao không thể tự bỏ qua proof verification?
11. Hai lệnh chuyển khoản có proof JWT mới và khác `jti` có nhất thiết là một nghiệp vụ duy nhất không?

**Ghi nhớ:** **ngăn replay bằng binding** biến access token từ credential “chỉ cần cầm chuỗi” thành credential **phải đi kèm bằng chứng sở hữu private key/chứng chỉ của bên được cấp**. Với opaque token, AS lưu và công bố binding metadata đáng tin qua introspection; RS đối chiếu **DPoP `cnf.jkt` + JWT proof** hoặc **mTLS `cnf.x5t#S256` + chứng chỉ TLS đã xác minh** cho **mỗi request**. Không bỏ qua `jti` chống replay, không hạ cấp thành Bearer khi lỗi, và luôn bổ sung scope, audience, TTL, thu hồi, cache/fail-closed và quyền tài nguyên.

**Tài liệu chuẩn tham khảo:**

- **RFC 6749** — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- **RFC 6750** — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7638** — *JSON Web Key (JWK) Thumbprint*: https://www.rfc-editor.org/rfc/rfc7638.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
