# mTLS-bound token: ràng buộc opaque access token với chứng chỉ TLS của client

**mTLS-bound token** hay **certificate-bound access token** là access token được **ràng buộc với chứng chỉ TLS phía client**. Người chỉ sao chép chuỗi token **không đủ** để sử dụng token tại Resource Server (RS): họ còn phải chứng minh quyền sở hữu private key ứng với chứng chỉ mà Authorization Server (AS) đã liên kết với token khi phát hành. Cơ chế này giảm rủi ro **phát lại access token bị đánh cắp** (*bearer token replay*), nhưng không loại bỏ nhu cầu kiểm tra token, scope, audience, thời hạn, thu hồi hoặc quyền nghiệp vụ.

Trong OAuth 2.0, **RFC 8705** mô tả **mutual-TLS (mTLS) client authentication** và **certificate-bound access tokens**. Hai tính năng có liên hệ nhưng không phải một:

- **mTLS client authentication:** AS xác thực một confidential client nhờ chứng chỉ/khóa ở kết nối TLS tới AS.
- **Certificate-bound access token:** AS gắn một **fingerprint chứng chỉ** vào token; RS phải yêu cầu **chứng chỉ tương ứng và bằng chứng sở hữu khóa** ở kết nối TLS dùng token.

Bài này thuộc chương **Token binding** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là **opaque access token** được AS cấp và RS xác minh qua **introspection RFC 7662**, cùng cấu trúc `cnf.x5t#S256`, cơ chế mTLS trên đường truyền, xử lý TLS termination, ràng buộc scope/audience, expiration, revocation, caching và khả năng chịu lỗi.

> **Nguyên tắc:** **`active:true` không đủ để chấp nhận mTLS-bound token.** RS còn phải nhận **chứng chỉ client đã được TLS xác minh quyền sở hữu khóa**, tính fingerprint của **chính chứng chỉ đó** và so khớp với `cnf.x5t#S256` do AS cung cấp một cách tin cậy. Không được bỏ qua bước này khi token vẫn còn hạn hoặc khi AS/mTLS gặp sự cố.

## 1. Vì sao cần bind access token với bên gửi?

**Bearer token thuần túy** hoạt động theo ý nghĩa: một request gửi giá trị `Authorization: Bearer ...` hợp lệ có thể được RS chấp nhận nếu các điều kiện còn lại đạt. Nếu token bị sao chép từ log, process memory, proxy hoặc một client bị chiếm, attacker có thể thử dùng lại nó.

```text
Client hợp lệ                   Attacker
  |                              |
  |-- Bearer T --> Orders API    |
  |                              |-- Bearer T --> Orders API
  |                                  (nếu T còn hợp lệ và đúng audience,
  |                                   RS có thể chấp nhận token thuần Bearer)
```

**Sender-constrained token** thêm yêu cầu người sử dụng token phải có một **khóa bí mật** tương ứng với thông tin ràng buộc. Với mTLS, bằng chứng sở hữu khóa nằm trong **TLS client authentication handshake**, không phải trong một header tự khai.

```text
AS:
  Khi cấp T, gắn T với chứng chỉ M:
  thumbprint = BASE64URL(SHA256(DER(M)))

RS:
  Nhận T qua kết nối TLS có chứng chỉ client M_actual
  So thumbprint(DER(M_actual)) với thumbprint đã bind trong T
  Chỉ khi khớp + token active + quyền phù hợp mới có thể cho phép
```

**Điều cơ chế này bảo vệ:** attacker có token T nhưng **không có private key** của chứng chỉ M thường không thể hoàn thành bước TLS client authentication tương ứng khi gọi RS.

**Điều cơ chế này không tự bảo vệ:** nếu attacker có cả token và private key, chiếm được workload đang giữ khóa, lợi dụng ứng dụng hợp lệ để gửi request, hoặc có một TLS proxy đáng tin cậy bị chiếm, rủi ro vẫn tồn tại. mTLS binding là một lớp giảm phát lại, không phải phương án thay thế runtime security hay authorization.

## 2. Bốn đối tượng không được đánh đồng

| Đối tượng | Nhiệm vụ | Ví dụ |
|---|---|---|
| **Client identity** | Bản đăng ký OAuth của ứng dụng | `client_id=orders-bff` |
| **Chứng chỉ TLS client** | Công khai khóa/nhận dạng, dùng trong TLS handshake | Chứng chỉ X.509 M do client giữ private key |
| **Opaque access token** | Credential được AS phát cho client dùng tại RS | `opq_k8Z4...` |
| **Token binding metadata** | Dấu vân tay chứng chỉ mà token phải đi cùng | `cnf: {"x5t#S256":"..."}` |

**`client_id` không phải chứng chỉ.** Một client có thể có nhiều chứng chỉ theo chiến lược rotation và nhiều token được bind với các chứng chỉ khác nhau.

**Chứng chỉ không phải token.** mTLS handshake xác minh quyền sở hữu khóa, nhưng không tự cấp scope `orders:read` hay quyền xem đơn hàng.

**Opaque token không tự mang metadata đọc được tại RS.** RS phải truy vấn AS qua introspection hoặc một cơ chế xác minh đã được thiết lập. `cnf` từ response introspection là metadata đã được AS xác nhận, khác hẳn `cnf` do caller tự gửi.

## 3. Phân biệt mTLS client authentication và mTLS-bound access token

Một sai lầm phổ biến là nghĩ “client đã gọi token endpoint qua mTLS nên **mọi** access token được cấp chắc chắn đều bị bind với chứng chỉ”.

**Không chính xác.** Cần xác định **cả cấu hình client authentication** và **chính sách phát hành certificate-bound token**.

| Chiều | mTLS client authentication | Certificate-bound access token |
|---|---|---|
| Câu hỏi | Ai đang gọi **AS token endpoint**? | Ai có thể **dùng access token tại RS**? |
| Nơi kiểm tra | AS | RS |
| Bằng chứng | Client cert + TLS proof tại AS | Client cert + TLS proof tại RS, so với binding trong token |
| Đối tượng được bảo vệ | Xác thực OAuth client ở AS | Tránh replay access token ngoài holder của cert |
| Metadata/bản đăng ký | `tls_client_auth` hoặc `self_signed_tls_client_auth` khi hỗ trợ | Chính sách phát hành certificate-bound tokens; `cnf` trong token/introspection |
| Nếu triển khai riêng lẻ | AS có thể xác thực client mTLS nhưng cấp token không bind | Client có thể dùng phương thức xác thực khác tại AS nhưng trình chứng chỉ để bind token, theo hợp đồng hỗ trợ |
| Nếu chứng chỉ được xoay | Client auth cần nhận cert mới tại AS | Token cũ vẫn gắn fingerprint cert cũ; RS không tự chấp nhận cert mới |

### Hai phương thức mTLS client authentication trong RFC 8705

1. **`tls_client_auth`:** Xác thực client bằng chứng chỉ theo mô hình PKI, với quy tắc nhận dạng chứng chỉ đã đăng ký.
2. **`self_signed_tls_client_auth`:** Xác thực bằng chứng chỉ tự ký/public key đã đăng ký theo chính sách.

**Certificate-bound access token không chỉ giới hạn cho phương thức `tls_client_auth`.** Một triển khai AS/RS có thể hỗ trợ certificate-bound tokens khi client xác thực ở AS bằng cách khác, miễn là AS nhận được chứng chỉ client cần thiết để tạo ràng buộc và hai bên thực thi đúng profile.

**mTLS authentication tại AS và sender constraint tại RS phải được kiểm thử độc lập.** Một kết nối mTLS giữa RS và introspection endpoint không phải bằng chứng chứng chỉ của client đang gọi RS.

## 4. Luồng end-to-end: AS cấp opaque mTLS-bound token

Giả sử hệ thống:

- Confidential client/BFF: `orders-bff`.
- Authorization Server: `https://auth.example.com`.
- Resource Server: `https://api.example.com/orders`.
- Chứng chỉ client dùng để bind: `M1`, private key chỉ client sở hữu.
- AS phát **opaque access token** `T1`, scope `orders:read` và audience Orders API.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF (cert M1)
    participant A as Authorization Server
    participant D as AS Token Store
    participant R as Orders API (Resource Server)
    C->>A: TLS handshake, client certificate M1 + proof of private key
    C->>A: POST /token (grant + client authentication theo cấu hình)
    A->>A: Kiểm tra grant, scopes, audience và certificate
    A->>A: fingerprint(M1) = base64url(SHA-256(DER(M1)))
    A->>D: Lưu T1/fingerprint + cnf.x5t#S256 + exp + status
    A-->>C: Opaque access token T1 (token_type Bearer)
    C->>R: TLS handshake, client certificate M1 + proof of private key
    C->>R: Authorization: Bearer T1
    R->>A: POST /introspect token=T1 bằng credential riêng của RS
    A-->>R: active:true, aud, scope, exp, cnf.x5t#S256
    R->>R: So hash cert M1 thực tế với cnf; kiểm tra aud/scope/ACL
    R-->>C: Trả dữ liệu hoặc từ chối
```

**Ba chặng kết nối khác nhau:**

1. **Client → AS:** TLS với client cert để AS nhận fingerprint khi phát token; có thể đồng thời là phương thức client authentication.
2. **Client → RS:** TLS với **cùng chứng chỉ đã bind** (hoặc đúng chứng chỉ tương đương theo fingerprint); RS xác minh private-key possession trong TLS và so khớp `cnf`.
3. **RS → AS/introspection:** RS xác thực bằng credential/quyền **của chính RS**. Chứng chỉ RS dùng ở chặng này, nếu có, **không** phải chứng chỉ cần so với `cnf` của token T1.

Tách các quan hệ tin cậy này tránh lỗi nghiêm trọng: RS so certificate của **kênh introspection** thay vì certificate của **kênh API request**.

## 5. Ràng buộc chứng chỉ được biểu diễn bằng `cnf.x5t#S256`

RFC 8705 dùng một confirmation structure `cnf` chứa trường **`x5t#S256`** để biểu diễn **SHA-256 certificate thumbprint**.

Ví dụ phản hồi introspection dành cho RS:

```json
{
  "active": true,
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000,
  "cnf": {
    "x5t#S256": "<base64url-sha256-der-client-certificate>"
  }
}
```

Chuỗi trong dấu `<...>` ở ví dụ là **placeholder**, không phải thumbprint có thể dùng thật. Trong dữ liệu thật, `x5t#S256` là chuỗi Base64url của **32 byte SHA-256 digest**, **không có dấu `=` đệm**.

### Công thức

```text
certificate_der = DER_encode(X509_certificate)
digest          = SHA256(certificate_der)
thumbprint      = BASE64URL_NO_PADDING(digest)
```

**Không dùng:**

- SHA-256 của chuỗi **PEM text** gồm `-----BEGIN CERTIFICATE-----` và xuống dòng.
- SHA-256 chỉ của **public key** nếu hợp đồng yêu cầu full-certificate hash.
- `Subject DN`, `CN`, serial number hoặc tên file làm phép so khớp certificate-bound token.
- `x5t` SHA-1 thay cho `x5t#S256`.
- Giá trị fingerprint do client tự cung cấp trong JSON/header mà RS chưa chứng minh nguồn và quyền sở hữu khóa.

### Vì sao hash của **toàn bộ chứng chỉ** quan trọng?

Hai chứng chỉ có **cùng public key** nhưng khác serial, validity hoặc extension tạo **DER certificate khác nhau**, nên `x5t#S256` khác nhau. Xoay sang chứng chỉ được gia hạn với cùng private key vẫn có thể **làm token bound với cert cũ không dùng được bằng cert mới**.

Điều này ảnh hưởng trực tiếp chiến lược certificate rotation và test cutover.

## 6. Ràng buộc tại Authorization Server khi phát token

Một request cấp token bằng client credentials có thể đi qua mTLS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials-if-method-basic>

grant_type=client_credentials&scope=orders%3Aread
```

**Điều không xuất hiện trong HTTP snippet:** chứng chỉ `M1` là một phần của **TLS handshake**, **không** nằm trong header HTTP có tên `X-Client-Certificate` do caller tự đặt. `Authorization: Basic` trong ví dụ chỉ dành cho client authentication khi phương thức đã đăng ký là Basic; nếu AS dùng `tls_client_auth`, request sẽ theo hợp đồng mTLS client authentication và không dùng song song một phương thức client auth khác.

AS phải:

1. Biết **token endpoint/mTLS endpoint** đã được cấu hình và kết nối TLS đúng.
2. Nhận **chứng chỉ thực tế được TLS stack xác minh việc sở hữu private key**, hoặc ngữ cảnh đã được giao lại an toàn bởi mTLS gateway được tin cậy.
3. Xác thực OAuth client **đúng phương thức đã đăng ký**.
4. Kiểm tra grant, scope, resource/audience, tenant, thời hạn và chính sách phát hành **certificate-bound token**.
5. Tính `x5t#S256` từ **DER của chính client cert**, không dùng thumbprint tự khai.
6. Gắn fingerprint với token được phát hành dưới dạng metadata tin cậy; nếu là opaque reference token thì thường nằm ở token store.
7. Trả access token và lifecycle metadata; không leak cert private key hoặc raw token qua logs.

Token response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_y7N4xQ...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**`token_type: "Bearer"` và `Authorization: Bearer` có thể vẫn được dùng** cho certificate-bound access token. Ràng buộc được thực thi ở RS bằng `cnf` và TLS client proof; **không suy token không bị ràng buộc chỉ từ chuỗi “Bearer” trong response**.

## 7. Cấu hình đăng ký và mTLS endpoint aliases

Không phải mọi AS dùng một hostname/port cho cả authorization endpoint và token endpoint có mTLS. **RFC 8705** hỗ trợ cơ chế **mTLS endpoint aliases** để client tìm endpoint phù hợp khi AS công bố metadata (ví dụ qua OAuth Authorization Server Metadata theo RFC 8414).

Một metadata minh họa:

```json
{
  "issuer": "https://auth.example.com",
  "token_endpoint": "https://auth.example.com/oauth2/token",
  "mtls_endpoint_aliases": {
    "token_endpoint": "https://mtls.auth.example.com/oauth2/token",
    "introspection_endpoint": "https://mtls.auth.example.com/oauth2/introspect",
    "revocation_endpoint": "https://mtls.auth.example.com/oauth2/revoke"
  }
}
```

Đây là **ví dụ cấu hình**, không phải toàn bộ response discovery. Các aliases thực tế tùy AS và endpoint mà nó hỗ trợ. Client dùng alias phù hợp **từ metadata AS đã được xác minh**, không nhận URL mTLS tùy ý từ access token hoặc một request người dùng.

### Điểm kiểm tra cấu hình

- `issuer` đúng miền tin cậy và profile.
- Host token endpoint có TLS client-certificate negotiation.
- Server certificate AS được client xác minh, tránh gửi client credential/refresh token tới server giả.
- Policy phát certificate-bound token được bật cho client/grant được phép.
- Certificate mà AS bind là certificate ở **đúng kết nối phát token**.
- Cấu hình load balancer và TLS termination không làm AS hiểu nhầm chứng chỉ của **proxy** thành chứng chỉ client.
- Nếu một AS hỗ trợ cả endpoint thường và mTLS alias, client không được vô tình fallback sang endpoint không bind khi policy yêu cầu sender-constrained token.
- Khi dùng introspection/revocation aliases từ RS, **xác thực RS với AS** vẫn là một quan hệ riêng.

**Không hardcode một flag như `mTLS=true` ở UI rồi giả định AS đã bind token.** Test phải đọc metadata tin cậy của token hoặc introspection ở nơi có quyền để xác nhận `cnf.x5t#S256` thực sự tồn tại.

## 8. Resource Server phải làm gì khi nhận mTLS-bound token?

RS là nơi **thực thi** sender constraint. Nếu RS chỉ kiểm tra `active:true`, mTLS-bound token có thể bị hạ cấp thành bearer thuần.

Luồng kiểm tra cho request:

1. Parse một Bearer credential hợp lệ.
2. Lấy **client certificate thực tế từ TLS peer** hoặc ngữ cảnh từ trusted ingress đã xác minh TLS/PoP.
3. Kiểm tra điều kiện TLS client authentication của đường gọi theo policy. Không dựa vào certificate/header tự khai.
4. Introspect opaque token qua AS được cấu hình tin cậy, hoặc dùng kết quả cache **còn hạn** theo policy.
5. Yêu cầu `active` là boolean `true`.
6. Với endpoint/token yêu cầu binding, phải có `cnf.x5t#S256` đúng schema/encoding.
7. Tính hash SHA-256 của chứng chỉ DER đã xác minh từ TLS peer, so sánh với giá trị `cnf`.
8. Chỉ khi binding hợp lệ mới kiểm tra các điều kiện còn lại: issuer, audience, scope, `exp`/`nbf` nếu có, sender policy, tenant và ACL.
9. Nếu bất kỳ điều kiện bắt buộc nào thiếu/sai, **không cấp quyền** và không thực hiện side effect.

### Flowchart

```mermaid
flowchart TD
    A["Client kết nối API qua TLS"] --> B{"Client certificate/proof có đáng tin?"}
    B -- "Không" --> X["Từ chối, không xử lý nghiệp vụ"]
    B -- "Có" --> C["Lấy DER peer certificate thực tế"]
    C --> D["Đọc Bearer access token"]
    D --> E{"Introspection/cache còn bằng chứng?"}
    E -- "Không/AS lỗi" --> Y["Fail closed; lỗi phụ thuộc phù hợp"]
    E -- "Có" --> F{"active là boolean true?"}
    F -- "Không" --> Z["401 invalid_token"]
    F -- "Có" --> G{"cnf.x5t#S256 tồn tại và hợp lệ?"}
    G -- "Không" --> Z
    G -- "Có" --> H["SHA256(DER(cert)) và so với cnf"]
    H --> I{"Thumbprint khớp?"}
    I -- "Không" --> Z
    I -- "Có" --> J{"Issuer/audience/scope/expiry/ACL?"}
    J -- "Không" --> K["Từ chối theo lý do"]
    J -- "Có" --> L["Cho phép tài nguyên"]
```

**Thứ tự là để diễn giải**, không phải bắt buộc mọi framework phải gọi introspection trước hay sau parse certificate. Quan trọng là không có nhánh nào **ALLOW** khi thiếu bằng chứng binding, token state hoặc quyền tài nguyên.

## 9. Tính thumbprint đúng từ chứng chỉ DER

Một cách tính tham khảo bằng Node.js khi **đã có chứng chỉ X.509 từ kênh TLS được xác minh**:

```typescript
import { createHash, timingSafeEqual, X509Certificate } from "node:crypto";

function certThumbprintS256(certPem: string): string {
  // X509Certificate.raw là DER của toàn bộ chứng chỉ X.509.
  const cert = new X509Certificate(certPem);
  return createHash("sha256")
    .update(cert.raw)
    .digest("base64url"); // Node.js trả Base64url không padding.
}

function matchesBoundCertificate(
  certPemFromTrustedTlsContext: string,
  expectedThumbprint: unknown
): boolean {
  if (typeof expectedThumbprint !== "string") return false;

  // SHA-256 -> 32 byte; Base64url unpadded có đúng 43 ký tự.
  if (!/^[A-Za-z0-9_-]{43}$/.test(expectedThumbprint)) return false;

  const actual = Buffer.from(certThumbprintS256(certPemFromTrustedTlsContext), "base64url");
  const expected = Buffer.from(expectedThumbprint, "base64url");
  if (actual.length !== 32 || expected.length !== 32) return false;

  return timingSafeEqual(actual, expected);
}
```

**Quan trọng:** Hàm trên **chỉ tính/so thumbprint**, **không xác minh TLS handshake hoặc chứng minh caller sở hữu private key**. Tham số `certPemFromTrustedTlsContext` chỉ được lấy từ **mTLS endpoint đã thực sự chứng minh private-key possession**, hoặc một ingress truyền ngữ cảnh đã được xác thực qua kênh riêng tin cậy. **Không gọi hàm với PEM do HTTP client upload hoặc khai trong header**.

### Vì sao kiểm tra canonical encoding?

Trường `x5t#S256` là Base64url của 32 byte digest. Parser phải loại giá trị bất thường (sai độ dài, không hợp lệ) thay vì sửa/đoán rồi chấp nhận. Nếu cần kiểm tra canonical string tuyệt đối, có thể **decode rồi encode lại** và yêu cầu chuỗi khớp. Dùng phép so sánh hằng thời gian với **byte digest** để giảm sự phụ thuộc vào thời gian so sánh, nhưng đây không thay thế việc bảo vệ secret/TLS.

### Tránh nhầm digest

```text
ĐÚNG:
  SHA-256( DER của X.509 certificate hoàn chỉnh )

SAI:
  SHA-256( PEM text của certificate )
  SHA-256( raw access token )
  SHA-256( Subject Public Key Info )   # khác x5t#S256
  SHA-256( client_id )
  SHA-1( DER của X.509 certificate )
```

## 10. Hai dạng introspection và quyết định chấp nhận

Với opaque token, RS gọi endpoint đã tin cậy:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_y7N4xQ...&token_type_hint=access_token
```

### Case A — Token active và có chứng chỉ ràng buộc

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-bff",
  "exp": 1924992000,
  "cnf": {
    "x5t#S256": "<digest-M1>"
  }
}
```

RS **chỉ cho phép nếu** TLS peer chứng minh dùng chứng chỉ M1, fingerprint khớp, và mọi yêu cầu issuer/scope/audience/expiry/ACL đạt.

### Case B — Token inactive

```json
{"active": false}
```

RS **từ chối**, kể cả TLS peer có đúng chứng chỉ M1. **Có chứng chỉ đúng không hồi sinh token đã hết hạn hoặc bị thu hồi.**

### Case C — Active nhưng thiếu `cnf`

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders"
}
```

Với endpoint yêu cầu **mTLS-bound token**, RS **không cấp quyền**. Token có thể là bearer thuần, hoặc AS đã không công bố metadata cần thiết. Không được đoán binding dựa trên `client_id` hay chứng chỉ của kết nối hiện tại.

### Case D — AS timeout, RS không có cache hợp lệ

RS **chưa có kết luận** về `active` và `cnf`. Phải fail closed, có thể trả lỗi phụ thuộc HTTP 503. Không biến sự cố mạng thành `active:true` hoặc “bỏ qua binding” để giữ availability.

### Case E — `active:true` nhưng thumbprint khác

RS từ chối theo sender-binding policy, thường dùng phản hồi bearer `invalid_token` phù hợp, **không tiết lộ fingerprint mong đợi**. Đây có thể là replay, sai certificate rollout hoặc TLS proxy mapping lỗi.

## 11. “Bearer” trên wire nhưng không còn là bearer thuần ở tầng bảo mật

Một request sử dụng mTLS-bound access token vẫn có thể có header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_y7N4xQ...
Accept: application/json
```

**Không có header `X-Proof-Of-Possession` tiêu chuẩn bắt buộc để hoàn tất mTLS binding.** Bằng chứng nằm trong TLS handshake của request đến RS.

Cần phân biệt:

| Khía cạnh | Bearer thuần | mTLS-bound access token |
|---|---|---|
| Header HTTP thông thường | `Authorization: Bearer T` | `Authorization: Bearer T` |
| Cần token active? | Có | Có |
| Cần scope/audience/ACL? | Có | Có |
| Cần chứng minh giữ private key? | Không có yêu cầu chung | **Có, qua mTLS của API request** |
| Có metadata `cnf`? | Không bắt buộc | **Có binding đáng tin cậy theo profile** |
| Token bị sao chép không có private key | Có thể bị replay | Thường không dùng được tại RS thực thi binding |
| Client/cert bị chiếm quyền cùng token | Vẫn nguy hiểm | **Vẫn nguy hiểm** |
| Cookie/JavaScript có tự tạo proof không? | Không cần proof | Browser/BFF phải có đường mTLS hợp lệ; chỉ cookie không đủ |

Khi frontend gọi BFF bằng cookie và BFF gọi RS bằng mTLS, **BFF** là bên sở hữu chứng chỉ/khóa của kênh tới RS. Đừng bắt JavaScript trong browser gửi private key hoặc tự chèn một header PEM để “tạo mTLS”.

## 12. Kiến trúc Browser → BFF → Resource Server

Với web app, thường nên để **BFF/server-side confidential client** giữ access token và private key, còn browser chỉ giữ session cookie:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF (cert M1 + key)
    participant A as AS
    participant R as Orders API
    B->>F: HTTPS + __Host-session cookie
    F->>F: Xác minh session và CSRF nếu thao tác ghi
    F->>A: mTLS /token, nhận opaque token bound với M1
    A-->>F: T1
    F->>R: mTLS client cert M1; Authorization: Bearer T1
    R->>A: Authenticated introspection T1
    A-->>R: active + cnf.x5t#S256 + aud/scope/exp
    R->>R: Kiểm chứng M1 binding + quyền tài nguyên
    R-->>F: Dữ liệu
    F-->>B: Response ứng dụng
```

### Những ranh giới phải bảo vệ

- **Browser → BFF:** Session cookie có `Secure`, `HttpOnly`, `SameSite` phù hợp; chống CSRF/XSS.
- **BFF → AS:** BFF xác minh TLS server, dùng client authentication theo đăng ký và trình **cert M1** để AS bind token.
- **BFF → RS:** BFF thực hiện **TLS client authentication** với chứng chỉ M1 và gửi Bearer token T1.
- **RS → AS:** RS introspect bằng credential của RS, không dùng secret/private key của BFF.
- **Quyền nghiệp vụ:** RS kiểm tra principal/tenant/ownership/ACL, không mặc định vì BFF đáng tin mà bỏ qua.

**Không gửi private key đến RS/AS.** TLS cho phép chứng minh quyền sở hữu khóa qua handshake; server chỉ nhận chứng chỉ công khai và bằng chứng mật mã do TLS xử lý.

### Khi browser trực tiếp gọi API?

Browser có thể hỗ trợ client certificates trong một số môi trường doanh nghiệp, nhưng việc chọn certificate, UX, cross-origin và khả năng tự động hóa khác nhau. **Đừng mặc định một SPA có thể quản lý mTLS client key an toàn như BFF**. Cần đánh giá browser/thiết bị/profile TLS; với nhiều web app, BFF giảm độ phức tạp và giảm raw token ở browser.

## 13. TLS termination: lỗi kiến trúc dễ làm hỏng token binding

Nhiều RS không trực tiếp xử lý TLS; một **load balancer/API gateway/ingress** chấm dứt TLS rồi chuyển HTTP hoặc một kết nối TLS khác đến app.

```text
Client --mTLS(cert M1)--> Gateway --TLS/service mesh--> RS application
                                   |
                                   +-- forwarded authenticated client-cert context?
```

Nếu app chỉ thấy kết nối đến gateway, nó có thể thấy chứng chỉ của **gateway**, không phải M1 của caller. So `cnf` với gateway cert sẽ sai. Tệ hơn, nếu app tin header do Internet client tự gửi, attacker có thể spoof fingerprint mong đợi.

### Mẫu không an toàn

```http
GET /orders/42 HTTP/1.1
Authorization: Bearer opq_y7N4xQ...
X-Client-Cert: <PEM-of-the-expected-certificate>
```

**Header này không chứng minh attacker sở hữu private key.** Nếu gateway/app nhận header mà không xóa giá trị từ caller và không xác minh ngữ cảnh TLS, token binding đã bị bypass.

### Mẫu triển khai an toàn theo nguyên tắc

1. Gateway bắt buộc **client certificate** cho route cần token binding.
2. TLS stack kiểm tra **chứng minh sở hữu private key**; certificate chain/registration trust theo policy.
3. Gateway lấy **cert bytes từ TLS context** đã xác minh, không lấy từ HTTP headers do client gửi.
4. Gateway **xóa mọi header identity do client gửi trước đó**.
5. Gateway có thể **thực thi binding trực tiếp** sau khi introspect, hoặc truyền ngữ cảnh cert đã xác thực đến RS qua **kênh nội bộ bảo mật và có kiểm soát**.
6. RS chỉ tin certificate context nếu request đến từ đúng gateway/workload đã xác thực; có thể dùng signed context, mTLS internal service identity hoặc interface tin cậy.
7. Không có đường bypass trực tiếp đến RS hoặc route HTTP không kiểm tra binding.
8. Test cấu hình failover/gateway replacement để không mất dữ liệu chứng chỉ.

### Phân biệt hai vai trò gateway

**Gateway là điểm thực thi bảo mật:** Nó introspect token, kiểm tra `cnf` và đặt một security principal tin cậy cho downstream. App phải biết ranh giới đã được gateway xác minh, chống request bypass.

**Gateway chỉ chuyển tiếp ngữ cảnh cert:** App RS sẽ tự introspect và so binding. Khi đó tính xác thực/toàn vẹn của **forwarded peer cert context** rất quan trọng; không bao giờ chấp nhận raw `X-Forwarded-Client-Cert` từ public Internet mà không có cơ chế xác minh nguồn và sanitization.

**Không coi “TLS between gateway và RS” là đủ**: kết nối đó chỉ chứng minh gateway, không tự chứng minh client gốc sở hữu private key M1.

## 14. TLS trust: PKI validation khác kiểm tra binding

Có hai câu hỏi tách biệt:

1. **Client có thực sự chứng minh sở hữu private key** tương ứng với X.509 certificate M1 trong TLS handshake hay không?
2. **Chứng chỉ M1 có được chấp nhận theo trust policy của endpoint hay không?** Ví dụ: PKI CA trust, certificate registration, pinning hoặc chính sách self-signed.

**Certificate-bound token** dùng phép so fingerprint M1 và `cnf` đã được AS xác nhận, nên chứng chỉ có thể dùng một phương thức xác thực tin cậy phù hợp **không nhất thiết giống PKI client identity validation**. Một hệ thống hỗ trợ self-signed cert phải có policy đăng ký/đối chiếu thích hợp; nếu chỉ dùng CA trust toàn cục, có thể vô tình chặn self-signed hoặc chấp nhận quá rộng.

**Không đặt `rejectUnauthorized=false` rồi mặc định certificate nào cũng được sử dụng**. Nếu kiến trúc cho phép cert self-signed, phải bảo đảm TLS proof-of-possession được xác minh và RS/AS có cơ chế tin tưởng/đối chiếu certificate binding có thẩm quyền.

### Những yếu tố TLS cần kiểm thử

- Certificate request được bật tại đúng TLS endpoint.
- TLS handshake thật sự thực hiện xác thực client/key possession.
- Không chấp nhận anonymous/no-client-certificate khi endpoint yêu cầu token binding.
- Certificate chain, identity và EKU được kiểm tra theo policy của môi trường, khi áp dụng.
- Cipher suites/protocol version phù hợp chính sách bảo mật.
- Certificate hết hạn/bị thu hồi được xử lý theo PKI và quy tắc sender constraint.
- TLS resumption/session tickets không làm mất hoặc tráo nhầm client identity đã xác thực.
- TLS termination và header forwarding không cho attacker giả mạo mTLS context.

## 15. mTLS-bound token không thay thế scope, audience hoặc ACL

Một chứng chỉ M1 có thể được dùng cho **nhiều token**, và các token có phạm vi quyền khác nhau.

Ví dụ:

| Access token | Binding | Scope | Audience | Kết quả với Orders API |
|---|---|---|---|---|
| T1 | M1 | `orders:read` | Orders API | Có thể đọc nếu ACL đạt |
| T2 | M1 | `orders:write` | Orders API | Có thể ghi nếu ACL đạt |
| T3 | M1 | `billing:read` | Billing API | **Từ chối** vì audience sai |
| T4 | M2 | `orders:read` | Orders API | **Từ chối** nếu kết nối trình M1 |
| T5 | M1 | `orders:read` | Orders API, đã hết hạn | **Từ chối** vì expired |
| T6 | M1 | `orders:read` | Orders API, bị revoke | **Từ chối** vì inactive |

**Binding khớp không cấp thêm scope.** Khi kiểm tra thành công `cnf`, RS chỉ mới xác minh **bên gửi có private key của chứng chỉ mà token đã bind**, chưa xác minh **token có quyền làm thao tác**.

### Mối quan hệ với `client_id` và `sub`

- `client_id` trong introspection xác định client được cấp token theo AS.
- `sub` có thể biểu diễn người dùng hoặc service principal tùy grant/profile.
- `cnf` gắn token với chứng chỉ người dùng token.
- `aud` xác định RS có thể chấp nhận token.
- `scope` mô tả phạm vi quyền được cấp.

**Không suy `sub=CN của chứng chỉ`** nếu không có policy định danh riêng. Chứng chỉ có thể chỉ dùng để chứng minh sender possession, không phải định danh business principal.

## 16. Expiration và clock skew: chứng chỉ đúng không gia hạn token

Một opaque access token có thể có:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000,
  "cnf": {"x5t#S256": "<digest-M1>"}
}
```

Nếu `now >= exp` theo hợp đồng thời gian đáng tin cậy, RS **không được cấp quyền**, kể cả chứng chỉ và thumbprint khớp.

Cần phân biệt:

| Deadline | Áp dụng cho | Hệ quả |
|---|---|---|
| **Access-token `exp`** | Token T | Token hết hiệu lực |
| **Certificate NotAfter** | Chứng chỉ M1 | TLS trust policy có thể từ chối cert khi hết hạn |
| **Refresh-token expiry** | Credential dùng xin AT mới | AS từ chối refresh nếu hết hạn |
| **Client credential validity** | Secret/cert/khóa dùng xác thực tại AS | Token endpoint có thể không xác thực client |
| **Introspection cache TTL** | Metadata token tại RS | Kết quả cũ cần xác minh lại |
| **BFF session expiry** | Session browser–BFF | BFF từ chối session dù AT có thể còn hạn |

**Không dùng Certificate NotAfter như `exp` của access token.** Token có lifetime riêng do AS cấp. Xoay/đổi certificate không làm `exp` của token gốc tăng.

### Leeway

Nếu RS dùng `exp` từ introspection, nó cần đồng bộ clock với AS. Leeway cho clock skew, nếu có, phải **nhỏ, hữu hạn, có hợp đồng** và không ghi đè kết luận `active:false` của AS. Nếu mTLS-bound token active nhưng exp đã qua, **không bypass expiration bằng cách cho phép vì chứng chỉ còn hạn**.

## 17. Revocation và propagation: token đã bị thu hồi vẫn có thể nằm trong cache

AS có thể revoke opaque T1 trước `exp`, nhưng RS đang giữ response `active:true` trong cache. Ví dụ:

```text
10:00:00  RS introspect T1 -> active:true, cnf=M1, cache 30 giây
10:00:07  AS revoke T1
10:00:14  Client dùng T1 cùng cert M1, RS còn cache dương
10:00:30  Cache hết TTL
10:00:31  RS introspect T1 -> active:false
```

**mTLS binding không tự thông báo revocation** cho RS. Khi token bị thu hồi nhưng bên giữ token và private key vẫn có khả năng gọi API, cache RS có thể tạo **độ trễ phát hiện**.

### Điều cần kiểm soát

- Positive cache TTL nhỏ theo threat model và không vượt `exp` đáng tin cậy.
- Cache phải chứa `cnf` cần thiết, không chỉ `active` và scope.
- Cache entry của một token không được dùng chéo issuer/tenant/RS identity và response introspection được cá nhân hóa theo caller.
- Mỗi request mới **phải so chứng chỉ hiện tại với `cnf`**, kể cả khi introspection result đến từ cache.
- Khi AS thu hồi token, có thể dùng invalidation event đáng tin cậy để giảm độ trễ.
- Không dùng cache stale quá TTL chỉ vì AS không truy cập được.
- Không lưu raw bearer token trong cache key/log nếu có thể dùng fingerprint có khóa.

### Chứng chỉ bị thu hồi có tác động gì?

Nếu chỉ revoke chứng chỉ trong PKI, thời gian RS ngừng chấp nhận TLS client connection phụ thuộc **TLS validation, revocation checking, connection pooling/resumption** và vận hành. Nếu mục tiêu bảo mật là chặn token bị lộ/compromise, cần xem xét **revoke access token tại AS** và invalidation RS, không chỉ trông vào CRL/OCSP.

**Certificate revocation** và **OAuth access token revocation** là hai cơ chế khác nhau; một sự kiện có thể cần cả hai.

## 18. Cache introspection: metadata binding phải cùng vòng đời với token state

Một cache entry có thể lưu:

```json
{
  "token_fingerprint": "<rs-cache-key>",
  "issuer": "https://auth.example.com",
  "rs_identity": "orders-rs",
  "active": true,
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "exp": 1924992000,
  "cnf": {
    "x5t#S256": "<digest-M1>"
  },
  "cached_at": 1924988400,
  "valid_until": 1924988430
}
```

Schema minh họa. Khi client gọi qua cert M2, **không được dùng cache metadata đã bind M1 rồi bỏ qua certificate comparison**.

### Công thức TTL

```text
effective_positive_ttl = max(
  0,
  min(policy_max_ttl, trusted_exp - trusted_now - safety_margin)
)
```

Nếu AS không cung cấp `exp`, RS phải dùng hợp đồng `active` và TTL bảo thủ; không tự suy lifetime dài. Nếu AS gửi `Cache-Control: no-store`, cần tuân thủ chỉ dẫn cache và chính sách bảo mật liên quan.

### Key cache theo ngữ cảnh

```text
key = HMAC(
  rs_cache_secret,
  canonical_encode(
    opaque_access_token,
    trusted_issuer,
    rs_identity,
    tenant,
    audience,
    introspection_policy_version
  )
)
```

**Không đưa client certificate được gửi tới RS vào cache key như một cách thay verification**. Có thể cache metadata token độc lập với từng chứng chỉ, nhưng **mỗi request phải chứng minh chứng chỉ hiện tại khớp binding**. Nếu tối ưu cache quyết định truy cập đã bao gồm chứng chỉ, phải bảo đảm key/TTL/policy không gây cross-certificate authorization.

### Các trạng thái cần phân biệt

| AS/cache outcome | Nghĩa | RS xử lý |
|---|---|---|
| `active:true` + `cnf` đúng | Token active theo AS ở thời điểm xác minh | Tiếp tục so TLS cert và scope/aud/ACL |
| `active:false` | AS không xác nhận token active | 401 `invalid_token` |
| Timeout AS + cache miss | Chưa có kết luận | Fail closed; có thể 503 |
| Timeout AS + cache hợp lệ | Bằng chứng đã xác minh trước còn trong TTL | Dùng đúng policy, vẫn kiểm tra cert binding |
| Cache hết TTL | Không có bằng chứng còn hạn | Không tự dùng stale |
| `cnf` bị thiếu/sai schema | Không xác minh được sender constraint | Không cấp quyền cho route yêu cầu mTLS-bound token |

## 19. Certificate rotation: vì sao token cũ có thể không dùng được?

Đến lúc certificate M1 sắp hết hạn, client cần chuyển sang M2. **Ngay cả khi M2 dùng lại cùng private key**, DER certificate thường thay đổi nên `x5t#S256` thay đổi.

```text
T1 được cấp dưới chứng chỉ M1:
  cnf(T1) = SHA256(DER(M1))

Client đổi sang M2:
  SHA256(DER(M2)) != SHA256(DER(M1))

Client dùng T1 qua mTLS M2:
  binding mismatch -> RS phải từ chối
```

### Một quy trình rotation an toàn

1. Đăng ký hoặc cấu hình chứng chỉ M2 với AS/PKI trước khi chuyển traffic.
2. Kiểm tra mTLS handshake và quyền client authentication bằng M2 theo cấu hình.
3. **Xin access token mới T2 khi client đang trình M2** để AS bind T2 với M2.
4. Kiểm tra introspection T2 trả `cnf.x5t#S256=hash(DER(M2))`.
5. Kiểm tra RS chấp nhận **T2 + M2**, từ chối **T2 + M1**.
6. Nếu cần chuyển tiếp, dùng **T1 + M1** trong khoảng được phép, nhưng không cho **T1 + M2** tự thành hợp lệ.
7. Thu hồi/loại T1 và M1 theo kế hoạch và yêu cầu incident response.
8. Theo dõi 401 do binding mismatch, certificate expiry, handshake failure và tỷ lệ rollout.

### Cửa sổ song song có phải luôn an toàn?

**Không** nếu M1 đã bị compromise. Khi xảy ra sự cố, có thể cần vô hiệu M1 và revoke T1 ngay thay vì giữ overlap để “zero downtime”.

Khi rotation bình thường, overlap có thể hỗ trợ availability nếu cho phép hai cặp **(T1,M1)** và **(T2,M2)** độc lập; **không bao giờ biến overlap thành “token bất kỳ + chứng chỉ bất kỳ”**.

### Token refresh và binding

Nếu client có refresh token, việc xin T2 từ refresh token phải tuân thủ **chính sách grant, client authentication, certificate binding và refresh-token rotation** của AS. Không mặc định một refresh token cũ có thể đổi certificate binding tùy ý; AS có thể yêu cầu proof/authorization mới hoặc từ chối khi sender binding của refresh token không phù hợp.

## 20. Private key compromise: mTLS-bound token không miễn xử lý sự cố

Giả sử attacker lấy được **T1 và private key của M1**. Khi đó người này có thể tạo kết nối mTLS chứng minh quyền sở hữu M1 trong những điều kiện mà TLS/RS vẫn chấp nhận cert, nên binding **không còn ngăn replay**.

Một playbook thích hợp:

- Cô lập workload hoặc thiết bị bị nghi xâm nhập.
- Vô hiệu certificate/credential M1 theo PKI/AS policy.
- Thu hồi T1 và các token/grant có thể bị ảnh hưởng tại AS.
- Vô hiệu refresh token family nếu có dấu hiệu bị lộ theo chính sách.
- Cập nhật RS cache/invalidation, kiểm tra độ trễ thu hồi.
- Đăng ký M2 với **private key mới**, không chỉ reissue certificate với key cũ.
- Xin token mới qua grant hợp lệ, kiểm tra scope/audience/tenant.
- Điều tra những request đã dùng T1, không log raw token hoặc private key.
- Chỉ phục hồi client sau khi xử lý nguyên nhân leak.

**Token binding giảm rủi ro chỉ lộ token.** Nếu lộ cả private key, cần xử lý toàn diện.

## 21. Ràng buộc với JWT access token khác opaque token thế nào?

**RFC 8705** áp dụng cho certificate-bound access tokens không phụ thuộc việc RS thấy token tự mô tả hay không. Sự khác biệt nằm ở cách RS nhận binding metadata.

| Khía cạnh | Opaque access token | JWT access token |
|---|---|---|
| Nơi RS lấy `cnf.x5t#S256` | Thường từ **introspection** tin cậy | Từ `cnf` claim trong JWT **đã xác minh chữ ký/profile** |
| `active` online | AS đánh giá qua introspection | JWT offline thường không có check trạng thái nếu không bổ sung |
| Thu hồi sớm | Introspection có thể thấy `active:false` sau propagation | Cần deny/state check/invalidation nếu muốn revoke trước `exp` |
| Kiểm tra issuer/audience/scope | Bắt buộc theo policy | Bắt buộc theo policy |
| So TLS peer certificate với `cnf` | **Bắt buộc** cho bound-token route | **Bắt buộc** cho bound-token route |
| Sai/thiếu `cnf` | Không cấp quyền | Không cấp quyền |
| Chữ ký JWT không hợp lệ | Không phải phép xác minh token opaque | Từ chối trước khi tin `cnf` |

Một JWT payload minh họa:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000,
  "scope": "orders:read",
  "cnf": {
    "x5t#S256": "<digest-M1>"
  }
}
```

**Chỉ tin payload sau khi xác minh chữ ký và các claim bắt buộc.** Chữ ký JWT đúng **không thay so chứng chỉ mTLS**, và chứng chỉ đúng **không thay `exp`/`aud`**.

## 22. So sánh mTLS-bound token với DPoP

**DPoP (RFC 9449)** là một cơ chế sender constraint khác, sử dụng bằng chứng chữ ký ở lớp ứng dụng HTTP để chứng minh sở hữu khóa.

| Tiêu chí | mTLS-bound access token | DPoP-bound access token |
|---|---|---|
| Nơi proof xuất hiện | **TLS handshake/client certificate** | **DPoP proof JWT** trong HTTP request theo profile |
| Thông tin binding | `cnf.x5t#S256` | `cnf.jkt` (JWK thumbprint) trong profile DPoP |
| Client cần giữ | X.509 certificate + private key | Private key ký DPoP proof |
| RS cần xác minh | TLS client cert proof + hash match | DPoP proof signature, method/URI/time/nonce/jti/binding |
| Ảnh hưởng TLS termination | Rất quan trọng: phải có peer cert từ TLS context tin cậy | Proof nằm ở lớp HTTP; vẫn cần xác minh nguồn, proxy và URL canonicalization |
| Phù hợp thường gặp | Confidential service, service mesh/API gateway có quản trị PKI | Web/native/mobile và môi trường khó triển khai client TLS certificate |
| Replay khi chỉ lộ token | Bị giảm nếu attacker không có cert private key | Bị giảm nếu attacker không có private key proof |
| Có thay authorization? | Không | Không |

**Không dùng `cnf.jkt` để kiểm tra một mTLS certificate-bound token** nếu token profile yêu cầu `x5t#S256`. Hai cơ chế không phải một thuật toán fingerprint đổi tên.

Không tự coi DPoP proof là client authentication `private_key_jwt` tại AS. Tùy grant, client còn phải xác thực bằng phương thức đã đăng ký.

## 23. HTTP errors: phân biệt token không hợp lệ, thiếu quyền và lỗi phụ thuộc

Lỗi API cần được phân loại chính xác để tránh client retry/làm mới token sai cách.

| Trường hợp | Vị trí | Cách xử lý thường phù hợp |
|---|---|---|
| Token bị revoke/expired | RS | **401 `invalid_token`** |
| Không có client cert trên endpoint yêu cầu mTLS | TLS ingress/RS | Có thể **chặn TLS handshake** trước khi có HTTP response |
| Token `cnf=M1` nhưng request trình M2 | RS | **401 `invalid_token`** hoặc lỗi token-binding theo profile, không cho phép |
| TLS peer proof chưa được xác minh | Ingress/RS | Từ chối, có thể dừng tại TLS layer |
| Introspection trả `active:true` nhưng thiếu `cnf` bắt buộc | RS | Không cấp quyền; phân loại contract error/invalid token theo chính sách |
| Token đúng cert nhưng thiếu `orders:write` | RS | **403 `insufficient_scope`** khi phù hợp |
| Token đúng cert/scope nhưng không sở hữu order | RS | 403 hoặc 404 theo policy |
| Introspection timeout/5xx và cache miss | RS | Fail closed; có thể **503** |
| RS introspection credential sai, AS trả 401 | RS–AS | Lỗi kết nối/authorization nội bộ, không kết luận token client expired |
| Client cert hết hạn hoặc không được trust | TLS ingress | Từ chối theo TLS/certificate policy |
| Client dùng cert mới để gọi AS nhưng AS chưa đăng ký | AS | `invalid_client` hoặc lỗi phù hợp với phương thức xác thực |

Một response khi token đã được xác minh không được chấp nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_token"}
```

**Không đưa `cnf.x5t#S256` mong đợi, raw token, cert/subject nhạy cảm hoặc chi tiết PKI nội bộ vào response lỗi.** Có thể dùng correlation ID trong logs an toàn để phân biệt binding mismatch với token expired.

## 24. Xử lý các lỗi khó: AS, TLS gateway, cache và đa vùng

### AS introspection bị lỗi

```text
RS có positive cache còn hạn chứa cnf M1:
    Có thể dùng theo policy; mỗi request vẫn kiểm tra TLS peer cert.

RS không có cache còn hạn và AS timeout:
    Không cấp quyền.
    Trả lỗi phụ thuộc phù hợp (ví dụ HTTP 503).

AS trả active:false:
    Từ chối, dù cert khớp.

AS trả active:true nhưng thiếu cnf theo hợp đồng:
    Không cấp quyền; không fallback thành bearer thuần.
```

### TLS gateway bị lỗi hoặc không chuyển được client cert context

**Không tự thay `peer_certificate=null` bằng “khớp chứng chỉ”**. Đây là mất bằng chứng sender constraint. RS phải chặn request hoặc để gateway chặn.

### Nhiều vùng

Nếu AS region A cấp token bound với M1 nhưng region B introspection metadata không có `cnf` do replication lỗi, RS không được cho phép với lý do “token vẫn active”. Cần xác minh sự nhất quán của **token state và binding metadata** trong toàn AS.

### Nhiều API

Orders API và Billing API có thể cùng chấp nhận client cert M1 nhưng **khác audience**. Không dùng result introspection của Orders API để cấp quyền Billing API khi AS phân quyền metadata theo caller.

### TLS session resumption

TLS session resumption có thể làm thay đổi hình thức handshake. Hệ thống phải bảo đảm **authenticated peer identity được liên kết an toàn với session được nối lại** theo TLS stack/ingress, không lấy certificate rỗng rồi bỏ so binding. Test session tickets, reconnect, HTTP/2 multiplexing và load balancer failover theo môi trường.

## 25. Kiến trúc gateway: kiểm tra ranh giới tin cậy bằng ví dụ

Giả sử:

```text
Internet
   |
   v
API Gateway G1 (terminates client mTLS)
   |
   | internal mTLS: G1 <-> Orders API
   v
Orders API backend
   |
   v
Authorization Server introspection
```

**Mẫu an toàn A — gateway tự enforce:**

- G1 yêu cầu TLS client cert, xác minh proof, introspect token, kiểm tra `cnf` và authorization cấp API.
- G1 chuyển xuống Orders API một **security context có nguồn gốc được xác thực** qua kết nối chỉ G1 được phép tạo.
- Backend không có đường công khai bypass qua cổng khác.
- Khi G1 AS timeout hoặc thiếu binding, request bị chặn.

**Mẫu an toàn B — backend enforce:**

- G1 chứng minh mTLS và chuyển **DER peer cert đã xác minh** qua cơ chế nội bộ tin cậy.
- Backend Orders API xác minh nguồn G1 và kiểm tra `cnf` bằng certificate context đó.
- Nếu một request đi thẳng vào backend hoặc mang header fake, backend phải từ chối.

**Mẫu không an toàn:**

```text
Backend:
    thumbprint = request.header["X-Client-Cert-SHA256"]
    if thumbprint == introspection.cnf["x5t#S256"]:
        allow()
```

Nếu header do browser/attacker điều khiển, việc biết **fingerprint công khai** là đủ để mạo danh người giữ private key. Đây là **bypass proof-of-possession**.

## 26. Các sai lầm thường gặp với mTLS-bound token

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| “AS dùng mTLS nên token tự bound.” | Client authentication không tự bật certificate binding | Xác minh chính sách phát token và `cnf` |
| “`Authorization: Bearer` nghĩa token không bind.” | Header vẫn dùng Bearer; binding ở TLS và `cnf` | RS kiểm tra sender proof |
| “Có `active:true` là xong.” | Chưa so thumbprint và chưa xét quyền | Check cert, aud/scope/exp/ACL |
| “Bên gọi gửi PEM trong header là đủ.” | Header không chứng minh sở hữu private key | Lấy cert từ TLS context tin cậy |
| “So Subject DN là tương đương fingerprint.” | Nhiều cert có thể chia sẻ subject | So SHA-256 **full DER cert** |
| “Hash PEM text là `x5t#S256`.” | PEM text khác DER bytes | Decode X.509, hash DER |
| “Có thể thay cert M1 bằng M2 mà dùng T1 như cũ.” | Fingerprint toàn cert đã thay | Xin token bound với M2 |
| “Nếu cert cùng public key thì binding giống nhau.” | Hash trên full certificate | Kiểm tra hash đúng certificate |
| “TLS giữa gateway và RS là proof client M1.” | Đó có thể chỉ là proof gateway | Preserve/verify client identity securely |
| “AS lỗi thì bỏ qua `cnf` để giữ uptime.” | Biến sender-constrained thành bearer thuần | Fail closed |
| “Cert đúng nghĩa access token không hết hạn.” | Token `exp` độc lập cert expiry | RS kiểm tra deadline |
| “Cert đúng nghĩa có mọi scope.” | Possession không phải authorization | RS kiểm tra scope, aud và ACL |
| “Revoke cert thì mọi token tự mất hiệu lực.” | AS token state/cache độc lập | Revoke AT/grant và invalidate cache |
| “mTLS chứng minh người dùng cuối đã đăng nhập.” | Cert có thể đại diện BFF/service | Kiểm tra `sub`/session và quyền người dùng |
| “`cnf` lấy từ request JSON của client là tin cậy.” | Caller có thể tự khai | Chỉ dùng metadata từ AS/JWT đã xác minh |
| “Chứng chỉ ở kết nối introspection là chứng chỉ client đã bind.” | Đó thường là credential của RS | Lấy cert trên client→RS |
| “Một cache `active:true` dùng được cho mọi cert.” | Binding phải kiểm tra ở từng request | So peer cert với `cnf` mỗi request |
| “mTLS-bound token chống được attacker đã đánh cắp private key.” | Attacker có thể chứng minh possession | Incident response và revoke token/credential |

## 27. Thiết kế kiểm thử end-to-end

Một bộ kiểm thử phải chứng minh **hai thứ cùng lúc**:

1. **AS phát token có binding chính xác** với chứng chỉ đã trình khi phát hành.
2. **RS không chấp nhận token bị sao chép** khi request dùng chứng chỉ khác/không có chứng chỉ, kể cả token `active:true`.

### Fixture kiểm thử

```yaml
fixture:
  authorization_server: "https://auth.test.example"
  resource_server: "https://api.test.example/orders"
  oauth_client:
    client_id: "orders-bff-test"
    grant_types: ["client_credentials"]
    token_endpoint_auth_method: "tls_client_auth"
  certificates:
    M1: "test-client-cert-1"
    M2: "test-client-cert-2"
  expected_scope: "orders:read"
  expected_audience: "https://api.test.example/orders"
  token_policy:
    certificate_bound_access_tokens: true
    access_token_ttl_seconds: 600
  introspection:
    rs_caller: "orders-rs-test"
    max_cache_ttl_seconds: 30
```

**Chỉ là fixture mô tả**, không phải syntax chuẩn của AS. Test cần certificate/private key thử nghiệm riêng, có quyền phù hợp; không dùng production secrets.

### Phân tầng test

- **Unit:** Hash DER, Base64url, so thumbprint, validate schema `cnf`, audience/scope/expiry.
- **Integration AS:** Client trình M1 → AS cấp token T1 có `cnf=M1`.
- **Integration RS:** T1+M1 được chấp nhận khi đủ quyền; T1+M2 và T1+no cert bị từ chối.
- **Gateway:** TLS termination, trusted context, header spoofing, direct-backend bypass.
- **Resilience:** AS outage, cache TTL, revocation, failover, cert rotation.
- **Security:** Token replay không có private key, stolen key incident, cross-client/tenant/issuer.
- **Performance:** Chi phí TLS handshake, introspection và certificate parsing, không cache authorization sai.

## 28. Ma trận 60 ca kiểm thử

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | AS cấp opaque token qua mTLS với M1, policy binding bật | Introspection T1 chứa `cnf.x5t#S256=hash(DER(M1))` |
| 2 | Client dùng T1 + kết nối mTLS M1 | RS tiếp tục xét active/aud/scope/ACL |
| 3 | Client dùng T1 + kết nối mTLS M2 | RS từ chối binding mismatch |
| 4 | Client dùng T1 nhưng không trình client cert | Từ chối tại TLS/RS |
| 5 | Caller chỉ gửi header `X-Client-Cert=M1` | Không được coi là PoP |
| 6 | Caller gửi PEM M1 công khai nhưng không có private key | Không vượt mTLS handshake |
| 7 | AS nhận certificate M2 nhưng client tự khai fingerprint M1 | AS bind theo cert TLS thực tế, không tin khai báo |
| 8 | Client dùng valid cert M1 nhưng OAuth credential sai | AS không cấp token |
| 9 | `tls_client_auth` đăng ký cert identity M1, client dùng cert không khớp | AS từ chối xác thực client |
| 10 | `self_signed_tls_client_auth` với cert đã đăng ký | AS xác minh theo policy riêng |
| 11 | TLS proof hợp lệ nhưng certificate chưa được phép | Từ chối theo trust policy |
| 12 | Token active nhưng thiếu `cnf` tại bound-only route | RS không cấp quyền |
| 13 | Token active có `cnf.x5t#S256` sai kiểu | RS từ chối schema |
| 14 | `cnf.x5t#S256` không phải Base64url chuẩn | RS từ chối |
| 15 | `cnf.x5t#S256` decode không đủ 32 byte | RS từ chối |
| 16 | Giá trị hash tính từ PEM text thay vì DER | Test phát hiện sai cách tính |
| 17 | Giá trị hash tính chỉ trên public key | Không khớp `x5t#S256` |
| 18 | Hai chứng chỉ cùng key nhưng khác DER | Thumbprint khác, không hoán đổi được |
| 19 | Token `active:false` dù cert M1 khớp | RS từ chối |
| 20 | Token đã hết `exp` dù cert M1 khớp | RS từ chối |
| 21 | Token chưa đến `nbf` khi profile yêu cầu | RS từ chối |
| 22 | Token active/bound M1 nhưng sai audience | RS từ chối |
| 23 | Token active/bound M1 nhưng thiếu scope | RS từ chối `insufficient_scope` |
| 24 | Token active/bound M1 nhưng sai tenant/ACL | RS từ chối |
| 25 | Token từ issuer B có cùng client_id với issuer A | RS không dùng metadata sai issuer |
| 26 | Response introspection trả `active:"true"` | RS từ chối |
| 27 | AS timeout, RS cache miss | Fail closed, có thể 503 |
| 28 | AS timeout, cache hợp lệ chứa `cnf=M1` | RS vẫn so cert ở từng request |
| 29 | AS timeout, cache đã quá TTL | Không dùng stale để cho phép |
| 30 | Cache dương còn hạn nhưng token bị revoke tại AS | Đo độ trễ, xác minh SLO/invalidation |
| 31 | Cache entry không có `cnf` do phiên bản cũ | Không fallback sang bearer thuần |
| 32 | Cache metadata từ RS-A dùng tại RS-B | Không tái dùng nếu không có quyền/contract phù hợp |
| 33 | Cache TTL vượt `exp` | Test fail, RS không cho phép sau hạn |
| 34 | RS nhận M1 qua TLS gateway, protected context | Binding được xác minh đúng |
| 35 | Client tự chèn `X-Forwarded-Client-Cert` | Gateway xóa/ghi đè từ TLS context tin cậy |
| 36 | Backend có route trực tiếp bypass gateway | Route bị chặn hoặc backend tự enforce |
| 37 | Gateway restart và mất verified cert context | Không cho phép request |
| 38 | Gateway chuyển certificate của chính gateway thay client M1 | Không nhầm peer identity |
| 39 | TLS resumption và client identity không được bảo toàn an toàn | Từ chối hoặc khôi phục context đúng |
| 40 | HTTP/2 multiplexing với identity được xác minh | Không dùng nhầm certificate giữa kết nối |
| 41 | Client renew cert M1→M2 nhưng giữ same key | T1 không tự bind sang M2 |
| 42 | Client xin T2 qua cert M2 | Introspection T2 có `cnf=M2` |
| 43 | T2 dùng với M1 | RS từ chối |
| 44 | T1 dùng với M1 còn trong overlap hợp lệ | Xử lý theo token state/cert policy |
| 45 | Cert M1 bị compromise, AS thu hồi T1 | RS từ chối sau khi nhận trạng thái mới |
| 46 | Client certificate hết hạn | TLS/RS xử lý theo certificate validation policy |
| 47 | Private key M1 bị lộ, attacker có T1 | Đánh giá incident response; binding không tự chặn attacker sở hữu key |
| 48 | mTLS cert mới chưa được đăng ký ở AS | Xác thực/issuance bị từ chối theo policy |
| 49 | mTLS token binding bật nhưng token endpoint thường không yêu cầu client cert | AS không phát token bound giả |
| 50 | Token certificate-bound nhưng RS chỉ đọc `active:true` | Test security phát hiện bypass |
| 51 | Introspection endpoint credential RS sai | Không đánh đồng lỗi AS-RS với token expired |
| 52 | `cnf` có thumbprint đúng nhưng principal không được xem order | RS từ chối ACL |
| 53 | RFC 7009 revoke T1, RS chưa hết cache | Theo dõi độ trễ và invalidation |
| 54 | Refresh token xin AT mới bằng cert M2 khi policy không cho đổi binding | AS không đổi binding trái chính sách |
| 55 | BFF logout session nhưng AT còn trong AS | BFF chặn phiên; token lifecycle riêng |
| 56 | Browser gửi cookie phiên tới BFF không có private key | Browser không tự được phép gọi RS bằng token bound |
| 57 | RS dùng chứng chỉ của kết nối introspection để so `cnf` | Test phát hiện nhầm vai trò |
| 58 | AS region B chưa có `cnf` vì replication lag | RS không mặc định cho phép |
| 59 | Kết quả `active:true` nhưng `cnf` chứa SHA-1 legacy `x5t` | Không thay `x5t#S256` bằng SHA-1 |
| 60 | Log/tracing có raw access token, certificate private key hay secret | Kiểm thử redaction thất bại, sửa trước release |

**Test phải xác minh không có side effect:** khi token không active, thiếu chứng chỉ, binding mismatch, scope/audience/ACL sai hoặc AS không xác minh được, Orders API **không đọc/trả dữ liệu bí mật hoặc commit thao tác**.

### Test mẫu Given–When–Then

```text
Given:
  AS has issued opaque token T1 bound to certificate M1
  Introspection(T1) returns active:true and cnf.x5t#S256 = hash(DER(M1))
  T1 has scope orders:read and audience Orders API
  Test caller owns certificate M2 but not private key M1

When:
  Caller establishes mTLS to Orders API using M2
  Caller sends Authorization: Bearer T1

Then:
  RS computes thumbprint of actual TLS peer certificate M2
  RS observes thumbprint(M2) != cnf.x5t#S256
  RS rejects request before business handler
  No protected order data is returned
  No raw token or key material is logged
```

## 29. Pseudocode tham khảo cho middleware RS

Hàm sau thể hiện **hợp đồng bảo mật**, không phải mã gắn trực tiếp vào framework:

```text
authorize_mtls_bound_request(request, required_scope, resource):
    bearer = parse_single_bearer_token(request)

    if bearer missing_or_malformed:
        return HTTP_401_OR_INVALID_REQUEST

    tls_context = trusted_ingress.get_verified_client_tls_context(request)

    if tls_context missing or private_key_possession_not_verified:
        return DENY_CERTIFICATE_REQUIRED

    peer_cert_der = tls_context.actual_peer_certificate_der
    if peer_cert_der missing:
        return DENY_CERTIFICATE_REQUIRED

    trusted_as = configured_issuer_for_this_resource()
    info = introspection_cache_get_if_valid(bearer, trusted_as, resource)

    if info missing:
        info = authenticated_introspection(trusted_as, bearer)
        if info unavailable or invalid_schema:
            return SERVICE_UNAVAILABLE_OR_DENY_FAIL_CLOSED

    if info.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    bound_thumbprint = parse_base64url_sha256_digest(info.cnf["x5t#S256"])
    if bound_thumbprint invalid:
        return HTTP_401_INVALID_TOKEN

    actual_thumbprint = SHA256(peer_cert_der)
    if not constant_time_equal(actual_thumbprint, bound_thumbprint):
        return HTTP_401_INVALID_TOKEN

    if trusted_exp_exists_and_now_at_or_after_exp(info):
        return HTTP_401_INVALID_TOKEN

    require_expected_issuer_and_tenant(info, trusted_as)
    require_expected_audience(info, resource)
    require_required_scope(info, required_scope)
    require_business_acl(info.principal, request.resource)

    return ALLOW
```

**Giải thích:** Nếu một API cho phép cả bearer thuần và mTLS-bound token, cần có **policy theo route/resource** xác định chính xác khi nào được phép từng loại. Không dùng `if cnf exists then check, else allow` trên route bắt buộc mTLS-bound: đó là một **downgrade vulnerability**.

## 30. Monitoring và vận hành

Một số chỉ số quan trọng:

| Metric | Ý nghĩa |
|---|---|
| `mtls_peer_certificate_missing_total` | Request không có client cert theo route |
| `mtls_handshake_failure_total` | Lỗi TLS/cert trên ingress |
| `mtls_token_binding_mismatch_total` | Token active nhưng fingerprint chứng chỉ không khớp |
| `mtls_bound_token_missing_cnf_total` | Metadata binding thiếu hoặc sai |
| `mtls_bound_token_success_total` | Request đã qua binding check, trước/sau authorization theo định nghĩa |
| `mtls_certificate_expiring_soon` | Cảnh báo cert sắp hết hạn |
| `mtls_certificate_rotation_fail_total` | Lỗi cutover M1→M2 |
| `oauth_introspection_unknown_total` | Lỗi timeout/5xx/protocol AS |
| `oauth_introspection_cache_hit_ratio` | Mức cache RS |
| `oauth_revocation_detection_delay` | Độ trễ phát hiện thu hồi |
| `oauth_invalid_token_total` | Token bị từ chối |
| `oauth_insufficient_scope_total` | Token còn hoạt động nhưng thiếu scope |
| `oauth_cross_tenant_denial_total` | API chặn vượt quyền tenant |

### Ghi log an toàn

```json
{
  "event": "mtls_bound_access_rejected",
  "reason": "certificate_binding_mismatch",
  "issuer": "https://auth.example.com",
  "rs": "orders-api",
  "client_id": "orders-bff",
  "request_id": "req-4b8f",
  "timestamp": "2026-12-05T03:00:00Z"
}
```

**Không ghi nguyên raw access token, header Authorization, private key, client secret, toàn bộ certificate nếu không có nhu cầu đặc biệt.** SHA-256 certificate fingerprint có thể được ghi có chọn lọc theo quyền/retention, nhưng nó vẫn có thể dùng để liên kết sự kiện và không nên làm metric label có cardinality cao.

### SLO thu hồi và chứng chỉ

- **AS revocation SLO:** AS ngừng trả `active:true` cho token đã thu hồi.
- **RS enforcement SLO:** RS thực tế ngừng cấp quyền khi token bị thu hồi; chịu ảnh hưởng cache/replication.
- **Certificate cutover SLO:** Các instance BFF/AS/RS nhận đúng M2 và không chấp nhận M1 sau thời hạn được phê duyệt.
- **Binding enforcement invariant:** Không request nào thiếu proof hoặc sai fingerprint được **ALLOW** trên route yêu cầu mTLS-bound token.

## 31. Checklist triển khai mTLS-bound opaque access token

- [ ] Đã phân biệt **mTLS client authentication** với **certificate-bound access token**.
- [ ] AS và client hỗ trợ RFC 8705/profile tương ứng; client registration được cấu hình đúng.
- [ ] Token endpoint/mTLS alias đáng tin cậy, TLS server certificate được xác minh.
- [ ] AS lấy client cert từ TLS handshake/ngữ cảnh ingress được chứng thực, không tin header tự khai.
- [ ] AS gắn thumbprint **SHA-256 của full DER certificate** vào metadata token.
- [ ] Opaque token có binding metadata `cnf.x5t#S256` mà RS truy cập tin cậy qua introspection.
- [ ] RS gọi đúng AS/introspection endpoint và dùng credential/quyền riêng của RS.
- [ ] RS yêu cầu TLS client certificate proof trên mọi route cần sender constraint.
- [ ] RS lấy certificate từ **client→RS** hoặc trusted gateway context, không từ RS→AS.
- [ ] Gateway chặn header spoofing và direct-backend bypass.
- [ ] RS validate schema/encoding/độ dài `cnf.x5t#S256`, tính hash cert DER và so an toàn.
- [ ] Route bắt buộc mTLS-bound không fallback sang bearer thuần khi thiếu `cnf`.
- [ ] `active:false` luôn bị từ chối dù certificate đúng.
- [ ] RS kiểm tra issuer, tenant, audience, scope, expiry, nbf nếu có và ACL.
- [ ] Token `exp`/cert NotAfter/session/refresh token lifetime được quản lý riêng.
- [ ] Positive cache introspection giữ `cnf`, TTL giới hạn, không vượt `exp`.
- [ ] RS kiểm tra certificate hiện tại **ở mọi request**, không chỉ khi cache miss.
- [ ] Không dùng stale cache hoặc bypass binding khi AS/gateway lỗi.
- [ ] Certificate M1→M2 được test với cặp token tương ứng, kể cả same-key reissue.
- [ ] Private key compromise có playbook thu hồi token/grant và thay **private key**.
- [ ] Khi dùng JWT access token, xác minh chữ ký/claims trước khi tin `cnf`.
- [ ] Khi dùng DPoP, phân biệt `cnf.jkt` với mTLS `cnf.x5t#S256`.
- [ ] Có test TLS resumption, proxy failover, multi-region metadata và route bypass.
- [ ] Token binding mismatch, missing cert, invalid_token, insufficient_scope, AS outage được phân loại đúng.
- [ ] Không lộ raw token, client secret, private key, certificate context không cần thiết trong log/telemetry.
- [ ] Có kiểm thử end-to-end chứng minh token bị copy **không dùng được nếu thiếu private key**.

## 32. Câu hỏi tự kiểm tra

**1. AS xác thực client bằng mTLS. Có chắc access token cấp ra bị bind với chứng chỉ đó không?**

Không. mTLS client authentication và certificate-bound access token là hai khả năng khác nhau. Cần bật/chứng minh chính sách phát token bound và kiểm tra binding metadata `cnf.x5t#S256`.

**2. Một opaque access token có `active:true`, scope và audience đúng. RS được cho phép ngay không?**

Không nếu endpoint yêu cầu mTLS-bound token. RS còn phải xác minh chứng chỉ thực tế từ TLS request và so với `cnf.x5t#S256`, sau đó xét quyền dữ liệu/tenant.

**3. `x5t#S256` là SHA-256 của cái gì?**

Là **DER encoding của toàn bộ X.509 client certificate**, được Base64url không padding. Không phải SHA-256 của PEM text, `client_id` hay chỉ public key.

**4. T1 được bind với M1. Client renew certificate M2 nhưng giữ cùng public key. Có thể dùng T1 với M2 không?**

Không mặc định. DER chứng chỉ M2 khác M1 nên fingerprint khác. Client cần token mới bind với M2 hoặc một cơ chế chuyển đổi được AS/RS thiết kế rõ, không bypass so fingerprint.

**5. Một attacker có bản sao token T1 và file PEM công khai của M1 nhưng không có private key. Có đủ để gọi API không?**

Không nếu RS thực thi mTLS binding đúng. PEM công khai không chứng minh quyền sở hữu private key. HTTP header chứa PEM do attacker tự gửi không phải TLS client authentication.

**6. Gateway kết thúc TLS và backend chỉ nhìn thấy cert gateway. Backend có nên so cert gateway với `cnf` không?**

Không. Backend cần verified peer cert của **client kết nối gateway** qua kênh nội bộ tin cậy, hoặc gateway phải tự enforce binding. Cert của đường gateway→backend là danh tính khác.

**7. RFC 7662 trả `active:false` nhưng cert khớp. Có dùng token tiếp được không?**

Không. Binding khớp không hồi sinh token đã bị AS kết luận inactive.

**8. RS đang cache `active:true` chứa `cnf=M1`. Request mới dùng M2. Cache có thể cho phép vì token vẫn active không?**

Không. Mọi request phải so chứng chỉ đang trình với binding metadata, kể cả cache hit.

**9. AS timeout và RS không có introspection cache hợp lệ. Có nên chấp nhận token vì client đã qua mTLS không?**

Không. mTLS chỉ chứng minh possession của certificate, không chứng minh token active, đúng scope/audience. RS fail closed.

**10. Nếu attacker lấy được cả token T1 và private key M1, mTLS-bound token còn chống replay không?**

Không đủ. Attacker có thể tạo proof hợp lệ; cần cô lập workload, revoke token/credential/grant, thay private key và xử lý sự cố.

**11. mTLS-bound token và DPoP token dùng cùng trường `cnf` nào?**

Không. mTLS certificate binding thường dùng `cnf.x5t#S256`. DPoP dùng `cnf.jkt` theo profile DPoP. Các proof và cách kiểm tra khác nhau.

**12. mTLS certificate đúng có cho phép dùng token của Billing API ở Orders API không?**

Không. Token vẫn phải có audience Orders API, scope phù hợp và quyền trên tài nguyên. Binding không làm quyền mở rộng.

## Ghi nhớ

**mTLS-bound access token** giảm nguy cơ phát lại khi attacker **chỉ lấy được chuỗi access token**, bằng cách ràng buộc token với **X.509 client certificate** và yêu cầu người dùng token chứng minh quyền sở hữu private key qua TLS. Theo **RFC 8705**, binding được biểu diễn bằng `cnf.x5t#S256 = BASE64URL(SHA256(DER(certificate)))`. Với **opaque token**, Resource Server thường nhận metadata này qua **introspection RFC 7662** và phải so với **client certificate của kết nối API thực tế**, không phải chứng chỉ gateway/introspection hoặc header tự khai.

**mTLS client authentication tại AS không tự thay thế token binding ở RS.** Với mọi request, RS cần kết hợp **mTLS proof, binding match, token active, issuer, audience, scope, thời hạn và quyền nghiệp vụ**. Chứng chỉ đúng không kéo dài access token hay làm mất hiệu lực revocation; cache, certificate rotation, gateway TLS termination và sự cố AS đều cần thiết kế **fail closed**. Khi private key bị lộ, binding không đủ chống attacker; cần phối hợp thu hồi token/credential và thay khóa.

**Tài liệu tham khảo:** [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414); [RFC 7800 — Proof-of-Possession Key Semantics for JWTs](https://www.rfc-editor.org/rfc/rfc7800); [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
