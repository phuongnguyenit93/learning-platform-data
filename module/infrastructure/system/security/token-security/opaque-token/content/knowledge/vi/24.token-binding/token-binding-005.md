# Proof of possession trong OAuth 2.0: chứng minh sở hữu khóa khi dùng opaque token

**Proof of possession (PoP)** là nguyên tắc xác thực theo đó bên trình một credential không chỉ **biết hoặc nắm giữ chuỗi token** mà còn phải **chứng minh đang sở hữu một khóa mật mã** đã được gắn với credential đó. Trong hệ thống OAuth 2.0, cơ chế này thường được gọi là **sender-constrained access token**: token chỉ được sử dụng khi request đi kèm bằng chứng từ **đúng bên sở hữu khóa hoặc chứng chỉ đã được Authorization Server (AS) ràng buộc**.

Đây là khác biệt cơ bản với **bearer token**: một bearer token bị sao chép có thể được trình lại bởi bên khác nếu token còn hoạt động và có quyền phù hợp. Với PoP được thiết kế đúng, **chỉ lộ chuỗi access token không đủ**; attacker còn cần private key tương ứng hoặc khả năng sử dụng khóa đó.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, ta học cách xây dựng hệ thống xác minh **opaque access token** qua **introspection**, đồng thời quản lý scope, audience, expiry, revocation, caching và khả năng chịu lỗi. PoP thêm một điều kiện độc lập: **Resource Server (RS) phải xác minh token và bằng chứng sở hữu khóa trên request hiện tại**. Bài này thuộc chương **Token binding**, đi sâu vào khái niệm, giao thức và trust boundary của PoP, thay vì chỉ xem nó như một kỹ thuật chống replay.

> **Nguyên tắc chính:** **Token hợp lệ không tự chứng minh bên đang gửi là chủ sở hữu khóa.** Khi AS đã cấp một access token ràng buộc PoP, RS không được bỏ qua kiểm tra PoP hoặc hạ cấp thành Bearer chỉ vì token introspection trả `active: true`.

## 1. PoP giải quyết vấn đề nào mà bearer token không giải quyết?

Giả sử AS phát hành một opaque access token **T-orders** cho `inventory-worker`, có:

```json
{
  "client_id": "inventory-worker",
  "aud": "orders-api",
  "scope": "orders.read",
  "expires_at": "2026-12-05T10:15:00Z",
  "state": "active"
}
```

Đây là **metadata nội bộ minh họa**, không phải payload có thể decode từ opaque token.

Nếu T-orders là **Bearer access token thuần**, một bên thu thập được token từ log, client storage hoặc một cấu hình sai có thể thử:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_TOrders
```

Khi RS xác minh token, nó có thể biết token còn hoạt động, đúng audience và đủ scope. Nhưng **bản thân bearer token không có bằng chứng mật mã rằng request này xuất phát từ client được cấp token**. Nếu chính sách dữ liệu cho phép chủ thể của token đọc đơn hàng, attacker có thể lợi dụng các quyền đó.

PoP giảm rủi ro này bằng cách **ràng buộc token T-orders với public key K-public hoặc certificate C**. Bên gửi phải chứng minh khả năng dùng private key K-private tương ứng:

| Bên gửi nắm được | Bearer thuần | Access token ràng buộc PoP |
| --- | --- | --- |
| Chỉ **chuỗi T-orders** | Có thể thử truy cập khi token còn hợp lệ | **Không đủ** nếu RS kiểm binding đúng |
| T-orders + **khóa riêng tương ứng** | Có thể truy cập | Có thể tạo proof hợp lệ; PoP không ngăn được |
| T-orders + một **proof cũ** | Có thể truy cập bằng token | Proof cũ phải bị ngăn replay theo cơ chế và freshness policy |
| Chỉ public key của client | Không liên quan | Không thể tự tạo chữ ký mới đúng private key |
| Khả năng điều khiển code trong client hợp lệ | Có thể dùng token | Có thể lợi dụng client để ký proof dù khóa không xuất được |

**PoP không phải phương pháp xác minh danh tính con người**, cũng không thay thế việc user đăng nhập/đồng ý quyền. Nó chứng minh **khả năng sử dụng một private key**, còn AS phải quyết định **khóa đó thuộc ngữ cảnh ủy quyền nào**.

## 2. Bốn thành phần tạo nên một mô hình PoP đúng

Một thiết kế PoP hiệu quả cần đủ bốn yếu tố:

1. **Khóa/chứng chỉ của bên gửi:** client giữ private key; public key hoặc certificate có thể được bên xác minh biết.
2. **Quyết định binding của AS:** AS phát hành token và gắn token với public key/certificate đã được xác minh, không chỉ nhận thông tin khóa do client tự khai rồi mặc nhiên tin.
3. **Bằng chứng sử dụng khóa khi gọi API:** proof JWT có chữ ký hoặc TLS handshake mTLS được xác thực, gắn với **request hiện tại**.
4. **Quyết định của RS:** RS đối chiếu bằng chứng request với **binding metadata từ AS**, rồi kiểm audience, scope, hạn, revoke và quyền bản ghi.

```mermaid
flowchart LR
    K["Private key ở client"] --> P["Proof trên request hiện tại"]
    A["Authorization Server"] --> T["Opaque access token T1"]
    A --> C["Binding metadata: cnf"]
    T --> RS["Resource Server"]
    P --> RS
    C --> RS
    RS --> D{"Token active + proof hợp lệ + binding khớp?"}
    D -- "Không" --> X["Từ chối"]
    D -- "Có" --> Z["Kiểm audience, scope, object authorization"]
```

**Điểm thiết kế quan trọng:** public key trong **proof** chưa chắc là khóa mà AS đã chấp thuận cho token. Nếu RS chỉ thấy “proof ký hợp lệ bằng một khóa bất kỳ” thì attacker có thể **tạo khóa của chính mình** rồi ký proof cho một token bị đánh cắp. Phải có **bước đối chiếu khóa trong proof với khóa mà AS đã ràng buộc vào token**.

## 3. PoP khác gì với audience, scope, expiration và session?

| Kiểm soát | Câu hỏi nó trả lời | PoP có thay thế được không? |
| --- | --- | --- |
| **Issuer/AS tin cậy** | Ai đã phát hành token? | **Không** |
| **`active`/expiry/revocation** | Token còn hiệu lực không? | **Không** |
| **Audience (`aud`)** | Token được dùng tại API nào? | **Không** |
| **Scope (`scope`)** | Được phép thực hiện loại hành động gì? | **Không** |
| **Quyền đối tượng/tenant** | Chủ thể có quyền với bản ghi cụ thể không? | **Không** |
| **PoP/key binding** | Request có bằng chứng dùng private key gắn với token không? | **Không bị thay bởi các lớp trên** |
| **Idempotency nghiệp vụ** | Hai yêu cầu hợp lệ có gây hai tác động ngoài ý muốn không? | **Không** |

Ví dụ, client có private key hợp lệ, token `aud=orders-api`, `scope=orders.read` vẫn **không được sửa đơn hàng** chỉ vì proof đúng. Mặt khác, một request `GET /orders/42` có scope phù hợp nhưng không có proof vẫn phải bị từ chối nếu token là sender-constrained.

**Không coi IP, User-Agent, hostname do request khai hoặc cookie tự đặt là PoP mật mã.** Những tín hiệu này có thể thay đổi, bị giả mạo hoặc được chia sẻ qua NAT, proxy; chúng không chứng minh private-key possession.

## 4. Hai cơ chế PoP phổ biến trong OAuth 2.0

Hai chuẩn liên quan trực tiếp:

- **DPoP — RFC 9449:** client ký **DPoP proof JWT** cho request; AS liên kết access token với **JWK thumbprint (`jkt`)** của public key.
- **OAuth mTLS — RFC 8705:** client chứng minh sở hữu private key qua **mutual TLS**; AS ràng buộc access token với **SHA-256 thumbprint của chứng chỉ client**.

| Tiêu chí | DPoP | mTLS certificate-bound |
| --- | --- | --- |
| Bằng chứng chính | Chữ ký **JWT proof** cho HTTP request | **TLS client certificate** và bắt tay TLS đã xác thực |
| Binding trong token/metadata | `cnf.jkt` | `cnf["x5t#S256"]` |
| Header HTTP mang token | `Authorization: DPoP <token>` | Thường `Authorization: Bearer <token>`, nhưng token vẫn bị ràng buộc certificate |
| Proof đi kèm | Header `DPoP: <proof-jwt>` | Bằng chứng TLS handshake; không cần DPoP JWT |
| Thách thức vận hành | JOSE/JWK, `iat`, `jti`, `ath`, nonce, URL chuẩn hóa, replay store | PKI/chứng chỉ, TLS termination, truyền identity từ gateway tới RS |
| Khi chỉ access token bị lộ | Không đủ nếu thiếu private key và proof hợp lệ | Không đủ nếu không có private key/chứng chỉ |
| Nếu private key bị lộ | Binding không ngăn sử dụng trái phép | Binding không ngăn sử dụng trái phép |

**Lưu ý:** mTLS **client authentication tại token endpoint** không tự chứng minh mọi access token AS cấp đều **certificate-bound**. AS phải **cấp token với binding metadata**, và RS phải **xác minh cert khi token được sử dụng**. Tương tự, client gửi DPoP proof khi xin token không đủ nếu RS bỏ qua `cnf.jkt`.

## 5. PoP tại Authorization Server: binding được thiết lập lúc cấp token

Khi client xin access token:

1. AS xác thực client nếu grant/client type yêu cầu, kiểm authorization code/PKCE, refresh token hoặc grant tương ứng.
2. AS xác minh **bằng chứng sở hữu khóa** theo phương thức đã đăng ký: DPoP proof cho token endpoint hoặc client certificate qua TLS.
3. AS kiểm các điều kiện **grant, scope, audience/resource, subject, consent, policy, TTL**.
4. AS sinh opaque access token ngẫu nhiên bằng CSPRNG.
5. AS lưu binding như `cnf.jkt` hoặc `cnf.x5t#S256` cùng metadata **đáng tin cậy** của token; việc ghi phải thành công trước khi trả raw token.
6. AS trả token response với **`token_type` phù hợp phương thức** và không làm lộ private key.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client giữ private key K1
    participant AS as Authorization Server
    participant DB as Opaque token store
    participant RS as Resource Server
    C->>AS: OAuth grant + DPoP proof / mTLS certificate
    AS->>AS: Kiểm client/grant, proof sở hữu khóa, scope/audience
    AS->>DB: Ghi fingerprint token, cnf của K1, exp, revoke state
    DB-->>AS: Commit thành công
    AS-->>C: Opaque token T1 ràng buộc K1
    C->>RS: T1 + PoP proof trên request mới
    RS->>AS: Introspect T1 (RS được xác thực)
    AS-->>RS: active, aud, scope, exp, cnf
    RS->>RS: Proof key khớp cnf? Request/TTL/scope/quyền đúng?
    RS-->>C: Cho phép hoặc từ chối
```

**Không bao giờ để client quyết định binding cuối bằng `X-Token-Cnf` hoặc một tham số `jkt` tự khai mà AS chưa xác minh**. Khi RS cần metadata PoP, AS và RS phải có **hợp đồng công bố `cnf`** qua introspection hoặc kênh xác minh khác được bảo vệ.

## 6. PoP với opaque token: nơi lưu binding và nguồn tin của RS

Ví dụ record trong token store phía AS:

```json
{
  "lookup_key": "hmac_sha256_fingerprint_example",
  "grant_id": "grant-demo-52",
  "client_id": "inventory-worker",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "expires_at": "2026-12-05T10:15:00Z",
  "revoked_at": null,
  "binding_method": "dpop",
  "confirmation": {
    "jkt": "BASE64URL_PUBLIC_JWK_THUMBPRINT"
  }
}
```

Đây là **schema nội bộ ví dụ**, không phải nội dung mã hóa trong raw opaque token. `lookup_key` có thể là HMAC fingerprint dùng để tra token mà không lưu nguyên bearer secret. Opaque token không cần mang JWK, scope hoặc audience ở dạng client decode được.

Một introspection response dành cho RS được phép truy cập metadata binding có thể là:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "jkt": "BASE64URL_PUBLIC_JWK_THUMBPRINT"
  }
}
```

**RFC 7662 chỉ bắt buộc `active`** trong response introspection hợp lệ; `aud`, `scope`, `exp` và binding metadata là **thông tin theo đặc tả mở rộng/hợp đồng**. Nếu RS bảo vệ endpoint bằng PoP mà AS không cung cấp `cnf` hoặc bằng chứng ràng buộc tin cậy tương đương, RS **không được** mặc định token đó là bearer thuần hoặc tự tin public key do client khai.

**Điều kiện cần từ RS** là so sánh *hai nguồn độc lập*:

- **Nguồn 1:** binding metadata của token do **AS xác nhận** qua introspection hoặc nguồn được bảo vệ.
- **Nguồn 2:** khóa/chứng chỉ mà bên gửi đã **chứng minh đang sở hữu trên request hiện tại**.

Chỉ khi hai nguồn **khớp nhau**, PoP mới thực sự được thực thi.

## 7. DPoP: một proof JWT khác với access token

Đối với DPoP, client tạo cặp khóa **bất đối xứng**. Public key có thể nằm trong JOSE header của proof; private key dùng ký proof **không được gửi**.

Header của một DPoP proof JWT (mẫu không có khóa thật):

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

Payload proof khi dùng access token tại RS:

```json
{
  "jti": "proof-id-7f2a-example",
  "htm": "GET",
  "htu": "https://orders.example.test/v1/orders/42",
  "iat": 1796460000,
  "ath": "BASE64URL_SHA256_OF_RAW_ACCESS_TOKEN"
}
```

Các giá trị trên chỉ minh họa cấu trúc, không tạo thành JWT hợp lệ. Khi server yêu cầu **nonce**, proof còn cần claim `nonce` hợp lệ.

| Trường DPoP | Ý nghĩa trong PoP | Bước kiểm tra tại RS |
| --- | --- | --- |
| **Chữ ký** | Bên gửi sử dụng private key tương ứng public JWK | Xác minh chữ ký/thuật toán được phép, không chấp nhận `alg=none` |
| **`typ`** | Phân biệt proof với JWT thông thường | Yêu cầu kiểu proof `dpop+jwt` |
| **`jti`** | ID duy nhất của proof | Phát hiện proof bị replay trong cửa sổ chấp nhận |
| **`htm`** | HTTP method mà proof dành cho | So khớp method request, không cho proof GET dùng cho POST |
| **`htu`** | Địa chỉ HTTP đích mà proof dành cho | So URI chuẩn theo RFC 9449, không bao gồm query/fragment |
| **`iat`** | Thời điểm tạo proof | Kiểm độ tươi, giới hạn đồng hồ lệch |
| **`ath`** | Hash của access token được trình | Ngăn ghép một proof hợp lệ với token khác |
| **`nonce`** | Giá trị server yêu cầu khi bật nonce | Ngăn proof không đáp ứng freshness challenge |

**DPoP proof là JWT có chữ ký, nhưng access token đi kèm vẫn có thể là opaque.** Không decode DPoP proof rồi coi nó là access token; cũng không suy rằng vì hệ thống phát opaque token thì không thể dùng DPoP.

## 8. DPoP tại token endpoint và tại API: hai ngữ cảnh khác nhau

### 8.1. Xin token bằng DPoP

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-proof-for-post-token-endpoint>

grant_type=client_credentials&scope=orders.read
```

Mẫu này chưa đưa credential xác thực confidential client; triển khai thật **phải thêm client authentication** theo phương thức AS đã đăng ký, ví dụ mTLS hoặc client assertion. DPoP proof **không tự thay thế** client authentication, cũng không thay thế PKCE khi flow yêu cầu PKCE.

Khi AS cấp access token ràng buộc DPoP:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_demo_T1",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "orders.read"
}
```

**Điểm dễ nhầm:** tại **token endpoint** khi xin token mới, proof thông thường **chưa có `ath`** vì chưa có access token đang trình tới RS để hash. AS vẫn kiểm `htm`, `htu`, `jti`, `iat`, chữ ký và nonce nếu dùng.

### 8.2. Sử dụng token tại Resource Server

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: DPoP opq_demo_T1
DPoP: <new-signed-proof-for-get-orders-42>
```

Ở đây **Authorization header chứa access token**, còn header **DPoP chứa proof JWT**. RS phải kiểm **`ath`** của proof khớp T1, **`htm`/`htu`** khớp request và **khóa của proof** khớp `cnf.jkt` mà AS đã ràng buộc.

**Không gửi DPoP-bound token như `Authorization: Bearer ...` rồi bỏ proof.** Nếu RS cho phép như vậy, tính chất sender-constrained bị vô hiệu và token bị lộ có thể được trình lại như bearer thuần.

## 9. Vì sao `jkt` và `ath` không thay thế nhau?

Hai hash thường bị nhầm lẫn:

| Giá trị | Đầu vào | Vai trò |
| --- | --- | --- |
| **`cnf.jkt`** | **Public JWK** của bên gửi, chuẩn hóa theo RFC 7638 | AS xác nhận **token gắn với khóa nào** |
| **`ath`** | **Raw access token** dạng bytes ASCII, SHA-256 và base64url không padding | Proof xác nhận **request đang trình đúng token nào** |

`jkt` chỉ được tin khi RS **tính từ public JWK đã xác minh chữ ký proof** rồi so với metadata AS. Nếu attacker dùng token T1 bị lộ và ký proof bằng khóa K-attacker, chữ ký có thể hợp lệ, `ath` cũng có thể đúng cho T1, nhưng **`jkt(K-attacker) != cnf.jkt(K-client)`**. RS phải từ chối.

### Mã Python minh họa `ath` và RFC 7638 JWK thumbprint

```python
import base64
import hashlib
import json


def b64url_sha256(data: bytes) -> str:
    return base64.urlsafe_b64encode(
        hashlib.sha256(data).digest()
    ).rstrip(b"=").decode("ascii")


def dpop_access_token_hash(raw_access_token: str) -> str:
    # Access token hợp lệ trong OAuth header là giá trị ASCII.
    return b64url_sha256(raw_access_token.encode("ascii"))


def ec_public_jwk_thumbprint(jwk: dict[str, str]) -> str:
    # Ví dụ cho khóa EC theo RFC 7638; yêu cầu đủ 4 required members.
    if jwk.get("kty") != "EC":
        raise ValueError("Only EC JWK is supported by this example")

    required = ("crv", "kty", "x", "y")
    if any(not isinstance(jwk.get(k), str) or not jwk[k] for k in required):
        raise ValueError("Invalid EC public JWK")
    canonical = {k: jwk[k] for k in required}
    data = json.dumps(
        canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return b64url_sha256(data)


assert dpop_access_token_hash("opq_demo_T1") != dpop_access_token_hash(
    "opq_demo_T2"
)
```

Đây là **ví dụ phép hash/canonical JWK JSON**, không phải bộ xác minh PoP. Hàm này **không kiểm** JWK thực sự là điểm EC hợp lệ, chữ ký proof, `alg`, freshness, token type, introspection hoặc replay `jti`. Trong production cần thư viện JOSE/JWK bảo mật được kiểm thử và cấu hình thuật toán/kiểu khóa rõ ràng. Không log raw token, private key, access-token hash hoặc public-key thumbprint tùy tiện vì có thể liên kết request.

## 10. Quy trình RS xác minh PoP trên mỗi request

Một request DPoP an toàn thường qua những điều kiện sau (thứ tự thực thi có thể tối ưu để tránh DoS, nhưng **không được bỏ bước**):

```mermaid
flowchart TD
    A["HTTPS request tới protected API"] --> B{"Token type/scheme đúng chính sách?"}
    B -- "Không" --> DENY["Từ chối"]
    B -- "Có" --> C["Xác minh chữ ký DPoP proof / mTLS client cert"]
    C --> D{"Bằng chứng mật mã hợp lệ?"}
    D -- "Không" --> DENY
    D -- "Có" --> E["Với DPoP: htm, htu, iat, ath, jti, nonce"]
    E --> F{"Request binding/freshness/replay đạt?"}
    F -- "Không" --> DENY
    F -- "Có" --> G["Introspection opaque token hoặc cache tin cậy còn TTL"]
    G --> H{"active=true, exp hợp lệ, cnf tồn tại?"}
    H -- "Không" --> DENY
    H -- "Có" --> I{"Proof key / client cert khớp cnf từ AS?"}
    I -- "Không" --> DENY
    I -- "Có" --> J{"Audience, scope, tenant và object policy đạt?"}
    J -- "Không" --> DENY
    J -- "Có" --> ALLOW["Xử lý request"]
```

Đối với mTLS, bước `htm/htu/iat/ath/jti/nonce` của **DPoP** không áp dụng; thay bằng **xác minh certificate của TLS handshake** trên đường request thực. Ngược lại, với DPoP, **một client cert không cần thiết** trừ khi hệ thống yêu cầu thêm mTLS riêng.

**RS phải thực thi binding cho mỗi request**, chứ không chỉ lúc client lấy token. Có thể cache **metadata introspection** còn TTL, nhưng không thể dùng “PoP của request trước đã đúng” làm bằng chứng cho một request mới.

## 11. Chống replay DPoP proof: `jti`, freshness và nonce

Nếu RS chấp nhận vô hạn một proof JWT đã ký, attacker có thể phát lại **chính proof** kèm token trong thời gian token còn hoạt động. DPoP yêu cầu **cơ chế freshness và replay control** phù hợp:

1. Kiểm thời điểm `iat` trong một cửa sổ chấp nhận ngắn, có chính sách clock skew rõ.
2. Kiểm `jti` chưa từng được sử dụng **với public key đó** trong phạm vi replay cache và thời gian hợp lệ.
3. Dùng **atomic insert-if-absent** tại replay store; `GET` rồi `SET` riêng có thể bị race.
4. Khi server yêu cầu **nonce**, kiểm nonce do server cung cấp và còn hợp lệ, tạo proof mới cho retry.
5. Nếu replay store không sẵn sàng và hệ thống dựa vào nó để bảo đảm không phát lại, **không fail-open**.

Ví dụ minh họa Redis (cú pháp ý tưởng, không có credential thật):

```text
key = HMAC(server_cache_secret, issuer_id || public_jwk_thumbprint || proof_jti)
SET key "seen" NX PX <ttl_milliseconds>

Kết quả SET thành công -> proof chưa được đánh dấu
Kết quả key đã tồn tại -> proof bị lặp/replay, từ chối
Redis lỗi/timeout -> trạng thái không chắc, không mặc định cho phép
```

TTL của replay cache cần bao trùm **toàn bộ thời gian proof có thể được RS chấp nhận**, kể cả clock-skew/future allowance. Chỉ lưu `jti` trên từng node **mà không đồng bộ** có thể cho cùng proof chạy thành công tại nhiều node. Với nhiều region, cần đánh giá độ nhất quán/khả năng chống duplicate xuyên region.

**Một proof mới có `jti` mới không phải giấy phép thực hiện cùng nghiệp vụ hai lần.** DPoP giúp chứng minh khóa/request và ngăn replay proof, nhưng **không ký toàn bộ request body hoặc query string**. Nếu `POST /payments` tạo hai payment với hai proof khác nhau, cần thêm **business idempotency key**, ràng buộc payload, transaction constraint và fraud controls riêng.

## 12. mTLS proof of possession: chứng minh khóa qua TLS handshake

Với **RFC 8705**, AS có thể phát hành access token ràng buộc với certificate mà client dùng trong kết nối mutual TLS. Metadata confirmation của token thể hiện **SHA-256 thumbprint của certificate**:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERTIFICATE"
  }
}
```

Client gọi API bằng opaque token được cấp, thông thường:

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_mTLS_T1
```

**Bằng chứng PoP không phải một HTTP header bổ sung do client tự khai**, mà là việc TLS handshake đã xác thực client certificate/private-key possession. RS (hoặc trusted gateway) phải:

1. Xác minh client certificate theo trust policy của hệ thống trong **kết nối hiện tại**.
2. Lấy **certificate thực sự đã được xác minh** từ TLS stack.
3. Tính SHA-256 của **DER-encoded certificate**, biểu diễn base64url không padding.
4. So với `cnf["x5t#S256"]` do AS công bố cho opaque token.
5. Kiểm `active`, audience, scope, hạn, revoke và quyền trên dữ liệu như mọi access token khác.

Lưu ý certificate fingerprint **khác public-key thumbprint**. Khi client renew certificate mới dù **reuse cùng public key**, certificate bytes có thể đổi nên `x5t#S256` cũng đổi. Token ràng buộc chứng chỉ cũ **không tự dùng được với chứng chỉ mới**.

### Mã Python tính certificate thumbprint — chỉ là phép hash

```python
import base64
import hashlib


def certificate_thumbprint_sha256(cert_der: bytes) -> str:
    if not cert_der:
        raise ValueError("Missing certificate bytes")
    digest = hashlib.sha256(cert_der).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


# cert_der phải được lấy từ TLS stack/gateway đã XÁC MINH client certificate.
# Không lấy DER certificate từ body hoặc header do caller tự cung cấp.
```

Hàm không xác minh CA chain, certificate validity hoặc private-key possession; đó là trách nhiệm của TLS stack/trust policy. **Không lấy một chuỗi certificate do HTTP caller gửi rồi tính hash để coi là mTLS proof.**

## 13. Gateway, reverse proxy và trust boundary

Trong microservice, TLS có thể dừng tại gateway:

```text
Client --[mTLS đã xác minh]--> Trusted gateway
       --[kênh nội bộ đã xác thực, bảo vệ]--> Resource Server
```

Backend RS có thể nhận được metadata certificate đã xác minh từ gateway. Điều này chỉ an toàn khi:

- Gateway thực sự **yêu cầu và xác minh mTLS client certificate** trên ingress.
- Gateway **xóa/ghi đè** mọi header client tự gửi như `X-Client-Cert` hay `X-Forwarded-Client-Cert` trước khi gắn thông tin đã xác minh.
- Kênh gateway → RS được **xác thực, bảo vệ toàn vẹn**, cùng ACL/identity policy rõ ràng.
- Backend chỉ tin thông tin từ **trusted ingress**, không cho route trực tiếp bypass gateway.
- RS vẫn kiểm **certificate thumbprint khớp binding trong token**, không chỉ tin “mTLS succeeded”.

**Sai lầm nghiêm trọng:** attacker gửi `X-Client-Cert` chứa certificate public của client hợp lệ, trong khi **không nắm private key**. Nếu backend tin header này như bằng chứng TLS, attacker có thể vượt qua PoP. Một certificate public **không phải bằng chứng sở hữu private key**.

DPoP thường không cần gateway chuyển client certificate, nhưng có rủi ro khác: `htu` cần khớp **URI công khai** mà client gọi. Nếu proxy rewrite host/path/scheme, RS phải có một **cấu hình trusted external URI**, không tin `X-Forwarded-Host` do Internet tùy ý điều khiển. Cấu hình sai có thể gây false reject hoặc tạo khoảng trống canonicalization.

## 14. PoP thất bại trong trường hợp nào?

| Trường hợp | PoP có bảo vệ không? | Giải thích |
| --- | --- | --- |
| **Chỉ access token lộ qua log** | **Thường có** nếu private key an toàn | Attacker thiếu proof/certificate đúng |
| Token và **private key cùng lộ** | **Không đủ** | Attacker có thể tạo proof mới |
| XSS kiểm soát ứng dụng và gọi API ký bằng khóa có sẵn | **Không đủ** | Khóa không xuất được vẫn có thể bị mã độc sử dụng |
| Client bị đánh cắp toàn bộ thiết bị và phiên | **Không đủ** | Chủ thể xấu có thể hoạt động trong ngữ cảnh client hợp lệ |
| Proof DPoP bị sao chép và gửi lại | **Có nếu anti-replay/freshness đúng** | `jti`, `iat`, nonce và replay store ngăn lặp |
| Token PoP dùng sai audience | **PoP không thay audience check** | Khóa đúng không cho truy cập API sai |
| Token PoP có scope read nhưng gọi write | **PoP không thay scope check** | Chỉ có quyền read |
| Hai request nghiệp vụ hợp lệ với hai proof mới | **Không tự ngăn** | Cần idempotency nghiệp vụ |
| Introspection trả `active: false` | **PoP không làm token active lại** | RS phải từ chối |
| AS/replay store không sẵn sàng | **Không có cơ sở cấp quyền** | Không bỏ qua một điều kiện an ninh bắt buộc |

**PoP chứng minh khả năng sử dụng khóa, không bảo đảm request được gửi vì ý chí của người dùng.** Cần bảo vệ môi trường client, giảm thiểu XSS/malware, dùng hardware-backed key nếu threat model phù hợp, áp dụng OAuth grant/consent và kiểm soát nghiệp vụ.

## 15. Client type và quyết định chọn DPoP hay mTLS

Không có cơ chế duy nhất tối ưu cho mọi ứng dụng:

| Kiểu client/môi trường | Cân nhắc PoP | Điểm cần đánh giá |
| --- | --- | --- |
| **Backend service-to-service** | mTLS hoặc DPoP | Hạ tầng PKI/service mesh, certificate lifecycle, khả năng xác minh tại RS |
| **Mobile app** | DPoP có thể thích hợp | Khóa lưu trong keystore/hardware, app compromise, clock skew |
| **SPA/browser** | DPoP có thể dùng khi AS/RS hỗ trợ | Khả năng giữ/không xuất private key, XSS, origin isolation, nonce/replay |
| **BFF (Backend for Frontend)** | Có thể dùng mTLS/DPoP giữa BFF và RS | Browser không tự nắm token backend; session cookie/CSRF vẫn cần xử lý |
| **IoT/device hạn chế tài nguyên** | Cần đánh giá case-by-case | Khả năng bảo vệ key, thuật toán ký, nonce và đồng hồ |

**Đừng chọn PoP vì nghĩ nó tự giải quyết vấn đề giữ khóa bí mật.** PoP làm giảm khả năng replay **token đơn lẻ**, nhưng thiết bị/ứng dụng yếu có thể khiến **private key bị trích xuất hoặc bị sử dụng sai**. Với browser, API chính sách vẫn cần phòng vệ XSS, CSRF nếu dựa vào cookie, origin trust và bảo vệ request/body.

Khi sản phẩm hỗ trợ cả Bearer và PoP, **token policy phải nêu rõ endpoint/client nào yêu cầu loại nào**, không để client tự đổi scheme để được xử lý dễ hơn.

## 16. Key lifecycle: tạo, lưu, xoay và thu hồi khóa binding

Một hệ thống PoP cần quản lý **private key** như credential dài hạn có thể được nhiều access token liên kết.

1. **Tạo khóa**: dùng CSPRNG và thư viện crypto đáng tin cậy, thuật toán/key size theo chính sách AS/RS.
2. **Bảo vệ private key**: secret manager, HSM/TPM/keystore/hardware-backed storage khi phù hợp; không log, không đẩy vào analytics.
3. **Đăng ký/ràng buộc**: AS chỉ gắn token với public key/certificate khi đủ bằng chứng key possession.
4. **Cấp token**: mỗi access token có binding xác định tại thời điểm phát hành.
5. **Đổi khóa**: khi K1 → K2, cần **AS phát hành token mới ràng buộc K2**. Không sửa binding record của token cũ tùy tiện.
6. **Thu hồi token**: khi có nguy cơ compromise, AS vô hiệu access token bị ảnh hưởng, xem xét refresh family/grant và những token cùng khóa.
7. **Ngừng khóa cũ**: chỉ sau khi giải quyết token còn hạn, cache, phiên và chính sách rollback; **không re-enable khóa bị compromise**.

Một private key bị mất mà **không bị lộ** cũng gây vấn đề vận hành: token ràng buộc khóa đó có thể không dùng được nữa. **Không “sửa” bằng cách bỏ kiểm PoP hoặc chuyển token về Bearer**. Client phải xin token mới theo grant/flow hợp lệ.

### Rotation và refresh token

**Access-token binding** không tự động chứng minh **refresh token** cũng sender-constrained. RFC 9700 đặt yêu cầu cho refresh token của **public client**: AS phải có **sender-constraining hoặc refresh-token rotation** để phát hiện/phòng chống replay phù hợp.

Nếu AS ràng buộc refresh token với DPoP key, mỗi refresh request phải có proof tại **token endpoint** tương ứng; refresh token rotation R1 → R2 vẫn cần kiểm reuse/race/grant. Nếu user thu hồi grant, cả access token và khả năng refresh trong phạm vi đó phải bị xử lý theo chính sách.

## 17. Introspection và caching: metadata PoP không phải proof của request

Một RS có thể cache introspection:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999,
  "cnf": {
    "jkt": "PUBLIC_KEY_THUMBPRINT"
  }
}
```

Cache giúp giảm tải AS nhưng chỉ giữ **trạng thái token và binding metadata tại một thời điểm**. Từ cache đó **không thể suy ra** request mới có `jti` mới, `ath` đúng, `htm/htu` khớp hoặc client certificate hợp lệ.

| Dữ liệu | Có thể cache? | Điều vẫn phải kiểm trên request |
| --- | --- | --- |
| `active`, `aud`, `scope`, `exp`, `cnf` từ AS | Có, với TTL và caller/issuer context được bảo vệ | Token còn hiệu lực theo cache policy; route/policy vẫn đúng |
| DPoP public JWK của proof | Có thể giúp tối ưu xử lý với policy an toàn | **Chữ ký mới và binding với token** vẫn phải kiểm |
| `jti` đã dùng | Ghi vào replay cache với TTL và atomicity | Không cho cùng proof dùng lại |
| Kết quả “request trước có PoP hợp lệ” | **Không được dùng làm giấy phép request mới** | Proof/certificate của request hiện tại |
| Client certificate identity ở gateway | Theo TLS session/transport policy | Bằng chứng TLS đáng tin, không tin header từ caller |

Cache key introspection cần ràng buộc **issuer/AS, token fingerprint và ngữ cảnh RS/caller** khi AS hạn chế metadata theo requester. TTL không vượt thời hạn token còn lại nếu có `exp`, và phải tuân thủ độ trễ revocation được chấp nhận. Khi AS timeout và cache hết hạn, RS không cấp quyền.

**Không lấy lý do “đã có cache token active” để bỏ kiểm PoP mỗi request**; như vậy sender-constrained token lại trở thành Bearer token trong khoảng TTL.

## 18. Mã giả xác minh kết hợp PoP, token state và authorization

Mã sau là **pseudocode dạng Python**, các hàm cryptographic/introspection là **phụ trợ trừu tượng**, không thể copy chạy trực tiếp:

```python
def authorize_dpop_request(request, *, expected_audience: str):
    token = extract_single_token(request, scheme="DPoP")
    proof_jwt = extract_single_header(request, "DPoP")
    if not token or not proof_jwt:
        return deny("missing_token_or_proof")

    proof = verify_signature_and_parse_dpop(proof_jwt)
    if not proof.valid:
        return deny("bad_signature_or_header")

    if proof.htm != request.method:
        return deny("method_mismatch")
    if proof.htu != trusted_public_uri_without_query(request):
        return deny("uri_mismatch")
    if not proof_iat_and_server_nonce_valid(proof):
        return deny("stale_or_invalid_nonce")
    if not constant_time_equal(
        proof.ath, dpop_access_token_hash(token)
    ):
        return deny("wrong_access_token_hash")

    # Adapter dùng AS introspection có xác thực hoặc cache còn TTL.
    metadata = trusted_introspection(token)
    if not isinstance(metadata, dict):
        return deny("verification_unavailable")
    if metadata.get("active") is not True:
        return deny("invalid_token")

    cnf = metadata.get("cnf")
    if not isinstance(cnf, dict) or cnf.get("jkt") != proof.verified_jkt:
        return deny("binding_mismatch")

    # Phải là claim nguyên tử trên replay store có consistency phù hợp.
    if not atomic_claim_unused_jti(
        proof.verified_jkt, proof.jti, proof.iat
    ):
        return deny("replayed_or_unverifiable_proof")

    if not audience_exactly_matches(metadata, expected_audience):
        return deny("wrong_audience")
    if not scopes_and_resource_policy_allow(request, metadata):
        return deny("forbidden")

    return allow()
```

**Không sử dụng nguyên văn trong production.** Bộ xác minh thực cần kiểm type/schema đầy đủ của proof, `typ`/`alg`, public JWK, chữ ký, giới hạn kích thước, clock skew, `jti` TTL, server nonce, `ath`, token type, network/TLS, error propagation, issuer, cache key, audience/scope, binding và quyền đối tượng. **Cả trạng thái duplicate proof và replay store unavailable đều không được dẫn tới allow**.

## 19. HTTP errors và khả năng chịu lỗi

| Tình huống | Kết luận | Cách phản hồi thường gặp |
| --- | --- | --- |
| Không gửi access token | Thiếu credential | `401` với challenge phù hợp |
| Token DPoP thiếu proof hoặc proof sai chữ ký/`ath` | Không chứng minh PoP | Từ chối theo RFC 9449 và API policy |
| DPoP proof thiếu nonce mà RS yêu cầu | Cần proof mới với nonce | Challenge `use_dpop_nonce` và `DPoP-Nonce` theo RFC 9449 |
| `jti` của proof đã được dùng | Replay/duplicate proof | Từ chối, log không lộ credential |
| Token active nhưng `cnf` không khớp | Request không chứng minh khóa đã ràng buộc | Từ chối |
| mTLS-bound token không có client cert đã xác minh | Thiếu PoP certificate | Từ chối |
| Introspection trả `active: false` | Token không hợp lệ | Thường `401 invalid_token` |
| Token active/PoP đúng nhưng audience sai | Không dành cho RS | Thường `401 invalid_token` |
| Token active/PoP đúng nhưng thiếu scope | Không đủ quyền thao tác | `403 insufficient_scope` |
| AS timeout, không có cache token hợp lệ | Chưa xác minh được token | Không cấp quyền; có thể `503` |
| Replay cache unavailable, policy bắt buộc chống replay | Chưa xác minh freshness đầy đủ | Không cấp quyền; báo lỗi phụ thuộc phù hợp |

Ví dụ DPoP nonce challenge (minh họa):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: DPoP error="use_dpop_nonce"
DPoP-Nonce: <server-generated-nonce>
Cache-Control: no-store
```

Khi nhận challenge, client cần **tạo proof mới** chứa nonce, không gửi lại JWT proof cũ. Đối với endpoint không dùng DPoP, Bearer error theo RFC 6750 có thể khác:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Không coi mọi proof failure là token revoked**, cũng không coi AS `5xx` là `active: false`. Hệ thống cần phân loại lỗi xác minh khóa, lỗi authorization, token không hoạt động và lỗi hạ tầng. Giới hạn retry để tránh quá tải AS/replay store; không tiết lộ token/khóa qua response, URL hoặc log.

## 20. Tình huống tổng hợp: cùng một token, ba bên gửi khác nhau

AS phát hành opaque DPoP token T1 cho `inventory-worker` với `aud=orders-api`, `scope=orders.read`, `cnf.jkt=JKT(K1)`, TTL 10 phút.

| Thời điểm | Bên gửi | Dữ liệu trình tới RS | Quyết định |
| --- | --- | --- | --- |
| **10:00** | Client hợp lệ | T1 + proof P1 ký bằng K1, `ath(T1)`, `htu/htm` đúng, `jti` mới | RS introspect, binding khớp; tiếp tục kiểm quyền dữ liệu |
| **10:01** | Attacker chỉ có T1 | `Authorization: DPoP T1` nhưng không có proof | **Từ chối**, thiếu PoP |
| **10:02** | Attacker có T1 và khóa riêng K-A của mình | Proof hợp lệ bằng K-A, `ath(T1)` đúng | **Từ chối**, JKT(K-A) khác JKT(K1) |
| **10:03** | Attacker có bản sao P1 | Replay P1 và T1 | **Từ chối** do `jti` đã thấy, hoặc proof hết freshness window |
| **10:04** | Client có K1 | P2 mới, đủ PoP nhưng gọi `POST /orders` | Có thể **403 insufficient_scope**, T1 chỉ có `orders.read` |
| **10:05** | Client có K1 | P3 hợp lệ nhưng gọi `billing-api` | **Từ chối audience** |
| **10:06** | AS thu hồi T1 | P4 của K1 hợp lệ, token bị revoke | **Từ chối** khi RS nhận trạng thái `active: false` theo SLO |
| **10:07** | Client đổi khóa sang K2 | Dùng T1 với proof K2 | **Không tự đổi binding**, phải xin token mới qua AS |

**Nếu K1 cũng bị đánh cắp hoặc client bị malware điều khiển để ký P5**, attacker có thể vượt lớp PoP. Khi đó cần **revoke T1 và những token liên quan, rotate key, đánh giá refresh token/grant và khắc phục client compromise**. PoP giúp giảm rủi ro *token theft alone* chứ không chứng minh thiết bị luôn an toàn.

## 21. Ma trận kiểm thử bảo mật proof of possession

| Test | Kết quả mong đợi |
| --- | --- |
| T1 là sender-constrained nhưng client dùng scheme Bearer không có proof | Từ chối, không downgrade |
| DPoP proof JWT có `alg=none` hoặc key/alg không được phép | Từ chối |
| Proof header chứa private JWK member hoặc malformed JWK | Từ chối |
| Chữ ký proof sai | Từ chối |
| Proof ký bằng khóa K2, token gắn `cnf.jkt(K1)` | Từ chối, dù `ath` đúng |
| Proof có `ath` của T2 nhưng Authorization chứa T1 | Từ chối |
| Proof dành cho GET nhưng request POST | Từ chối `htm` |
| Proof dành cho `/orders/42` nhưng request `/orders/43` | Từ chối `htu` |
| Query thay đổi với cùng method/URI | Không tự giả định DPoP đã ký query; business policy vẫn phải kiểm |
| Proof `iat` ngoài freshness/skew window | Từ chối |
| Server yêu cầu nonce nhưng proof không có | Challenge/từ chối theo policy |
| Dùng lại proof `jti` tại cùng RS | Từ chối |
| Dùng lại proof đồng thời qua hai RS node | Atomic replay store không cho cả hai thành công |
| Replay store unavailable | Không fail-open |
| Introspection trả `active: true` nhưng thiếu binding metadata bắt buộc | Từ chối |
| Introspection trả `active: false` dù proof đúng | Từ chối |
| Token/proof đúng nhưng sai audience | Từ chối |
| Token/proof đúng nhưng thiếu scope | `403 insufficient_scope` |
| Token/proof đúng nhưng khác tenant/bản ghi | Từ chối object-level authorization |
| mTLS-bound token được gửi không qua client cert | Từ chối |
| HTTP client giả `X-Client-Cert` | Backend không tin header chưa xác minh |
| TLS cert C2 không khớp `cnf.x5t#S256(C1)` | Từ chối |
| Gateway TLS termination mất thông tin cert đã xác minh | Không coi request là mTLS-bound hợp lệ |
| Certificate được renew dù giữ cùng public key | Kiểm thumbprint cert mới; token cũ có thể không còn dùng được |
| DPoP key K1 mất/đổi K2 | Phải xin token mới, không rebind T1 tùy tiện |
| Token còn trong cache `active: true` sau revoke | Thực thi giới hạn TTL/invalidation và SLO |
| AS introspection timeout không cache còn hạn | Không cấp quyền |
| Attacker có cả token và private key | Threat model ghi nhận PoP không còn bảo vệ đủ |
| Hai POST nghiệp vụ với hai proof hợp lệ khác nhau | Idempotency nghiệp vụ phải ngăn tác động trùng khi yêu cầu |
| Trace/log/metric chứa access token, proof JWT, private key | Redaction kiểm thử phát hiện và loại bỏ |

Các kiểm thử cần thực hiện trên môi trường có **AS, RS, gateway, token store và replay cache thật**, với credential test giả. Không biến thử nghiệm replay thành lưu credential production trong test snapshot hay telemetry.

## 22. Checklist triển khai và câu hỏi tự kiểm tra

**Checklist kiến trúc:**

- AS phân biệt **Bearer** và **sender-constrained token**; token được ràng buộc với khóa/cert đã xác minh trước khi cấp.
- Opaque token store lưu **confirmation binding metadata** cùng scope/audience/expiry/revoke, không cần nhúng payload có thể đọc vào token raw.
- RS chỉ tin `cnf` từ AS qua **introspection được xác thực** hoặc cơ chế tin cậy tương đương; không tin key/cert do request tự khai.
- DPoP yêu cầu chữ ký JWT proof với `typ/alg/public JWK` được kiểm, `htm/htu/iat/jti/ath` hợp lệ và `nonce` khi cần.
- DPoP-bound access token được trình bằng **`Authorization: DPoP`** cùng header **`DPoP`**; không downgrade thành Bearer.
- Replay store ngăn dùng lại `jti` với tính nguyên tử/độ nhất quán phù hợp giữa các node, có TTL khớp freshness window.
- mTLS-bound token được so với **TLS client certificate đã xác minh** của request hiện tại, không từ header caller tự tạo.
- Gateway và RS có trust boundary rõ: HTTPS/mTLS, header sanitization, trusted public URI, không bypass ingress.
- RS vẫn kiểm **issuer/AS, `active`, audience, scope, expiration, revoke/grant state và object-level authorization** trước khi cho phép.
- Introspection cache có TTL và context; không cache quyết định PoP của request trước làm giấy phép cho request mới.
- AS/replay store lỗi không dẫn đến cấp quyền mặc định; có timeout, retry/backoff và chỉ số availability riêng.
- Key lifecycle đầy đủ: CSPRNG, bảo vệ private key, cấp token mới sau key/cert rotation, thu hồi khi compromise, không “hồi sinh” token đã revoked.
- Phân biệt chống proof replay với **business idempotency**, không coi chữ ký DPoP là chữ ký toàn bộ body/query.
- Audit/trace/log không chứa bearer token, refresh token, private key, client secret hoặc DPoP proof; đo mismatch, replay, revocation/cache delay có kiểm soát.

**Câu hỏi tự kiểm tra:**

1. Vì sao `active: true` của một opaque token chưa chứng minh người gọi đang giữ private key đã được AS ràng buộc?
2. Khác biệt cốt lõi giữa **bearer token** và **proof-of-possession token** là gì?
3. Trong DPoP, vì sao RS phải kiểm cả **chữ ký proof** lẫn **`cnf.jkt` từ AS**?
4. `ath` được tính từ dữ liệu nào, còn `jkt` được tính từ dữ liệu nào?
5. Vì sao DPoP proof tại token endpoint thường không có `ath`, còn proof khi gọi RS lại có?
6. Vì sao replay `jti` phải được kiểm nguyên tử nếu có nhiều RS node?
7. Trong mTLS, tại sao một HTTP header chứa public certificate không đủ chứng minh private-key possession?
8. Khi client đổi chứng chỉ nhưng giữ nguyên public key, token gắn `x5t#S256` cũ có tự dùng được với chứng chỉ mới không?
9. PoP có thay thế audience/scope/authorization trên bản ghi không? Vì sao?
10. Nếu attacker kiểm soát JavaScript trong client và ký proof bằng khóa không xuất được, PoP còn giới hạn ở đâu?
11. Khi introspection timeout hoặc replay store unavailable, tại sao không được bỏ qua PoP để giảm lỗi 5xx?
12. Hai request POST hợp lệ với hai `jti` mới có tự bảo đảm chỉ thực hiện một nghiệp vụ không?

**Ghi nhớ:** **Proof of possession là bằng chứng mật mã của bên sở hữu khóa đang sử dụng access token**, không phải chỉ là token còn hạn hoặc tên client đúng. Với **opaque token**, AS giữ binding trong metadata, thường qua **`cnf.jkt` cho DPoP** hoặc **`cnf.x5t#S256` cho mTLS**; RS phải xác minh proof/chứng chỉ **trên mỗi request**, đối chiếu với binding từ AS, rồi tiếp tục kiểm **audience, scope, hạn/thu hồi, cache và quyền tài nguyên**. Binding làm khó replay khi **chỉ token bị lộ**, nhưng không thay thế bảo vệ private key, chống malware/XSS, idempotency nghiệp vụ hoặc quy trình thu hồi.

**Tài liệu chuẩn tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7638 — *JSON Web Key (JWK) Thumbprint*: https://www.rfc-editor.org/rfc/rfc7638.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
