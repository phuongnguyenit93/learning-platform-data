# mTLS client authentication trong OAuth 2.0 và opaque access token

Trong chương **Client authentication** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này trình bày **mutual TLS (mTLS) client authentication**: cách một OAuth client chứng minh danh tính bằng **chứng chỉ X.509 và khóa riêng** khi giao tiếp với **Authorization Server (AS)**. Bài học dựa trên **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens**, đồng thời liên hệ tới **opaque access token**, introspection, scope, audience, thời hạn, thu hồi, caching và thiết kế Resource Server (RS) chịu lỗi.

Chủ đề này dễ nhầm ở ba tầng khác nhau:

1. **Xác thực OAuth client bằng mTLS:** AS xác minh client nào đang gọi token endpoint hoặc endpoint cần xác thực.
2. **Bảo vệ kết nối bằng TLS hai chiều:** hai phía xác thực và thiết lập kênh an toàn dựa trên chứng chỉ, trong đó TLS client có thể xuất trình chứng chỉ.
3. **Certificate-bound access token:** token được ràng buộc với chứng chỉ của bên được phép sử dụng; RS kiểm tra chứng chỉ ở lúc dùng token để chống việc sao chép token sang một client khác.

Ba tầng có thể phối hợp, nhưng **mTLS client authentication không tự động đồng nghĩa access token đã được ràng buộc chứng chỉ**. Đó là điểm cốt lõi khi thiết kế hệ thống an toàn.

Sau bài này, bạn có thể:

- Giải thích TLS client certificate authentication và hai phương thức của RFC 8705: `tls_client_auth`, `self_signed_tls_client_auth`.
- Thiết lập hợp đồng đăng ký client, xác minh chứng chỉ và kiểm soát khóa riêng.
- Mô tả luồng Client Credentials và Authorization Code sử dụng mTLS tại token endpoint.
- Phân biệt mTLS khi **RS gọi introspection** với mTLS khi **OAuth client xin token**.
- Hiểu `cnf` và `x5t#S256` để kiểm tra **opaque certificate-bound access token**.
- Thiết kế gateway/service mesh, luân chuyển chứng chỉ, revocation, cache và xử lý lỗi theo nguyên tắc fail closed.

## 1. Vì sao cần xác thực client?

OAuth 2.0 gồm các vai trò **Resource Owner**, **OAuth Client**, **Authorization Server** và **Resource Server**. Một số grant, tiêu biểu là **Client Credentials Grant**, đòi hỏi AS xác minh danh tính client trước khi cấp access token.

Ví dụ, dịch vụ **Inventory Worker** cần gọi **Reports API** để tổng hợp tồn kho:

- Client ID: `inventory-worker-prod`.
- Authorization Server: `https://auth.example.test`.
- Audience: `reports-api`.
- Scope được xin: `reports:read`.

AS cần chắc chắn request xin token thật sự đến từ workload được đăng ký là `inventory-worker-prod`, chứ không phải bên khác chỉ tự điền `client_id` trong HTTP body.

Một phương án phổ biến là client secret. Nhưng ở hệ thống backend có nhiều service và yêu cầu bảo vệ credential cao, **mTLS** có thể dùng khóa riêng/chứng chỉ để xác thực client thay cho việc gửi secret dùng chung qua giao thức OAuth.

### Client authentication khác các quyết định sau

| Câu hỏi | Thành phần quyết định | mTLS client authentication giải quyết trực tiếp? |
| --- | --- | --- |
| Request gọi token endpoint có thuộc client đã đăng ký? | AS | **Có**, khi cấu hình và xác minh đúng |
| Client có được dùng grant/scope/resource này? | AS policy | **Không tự động** |
| Người dùng đã consent khi cần chưa? | AS và Resource Owner | **Không** |
| Access token đã cấp có còn active không? | AS/token state | **Không** |
| Token có dành cho Reports API không? | AS cấp audience, RS kiểm tra | **Không** |
| RS có chấp nhận token nếu kẻ khác sao chép chuỗi? | RS và chính sách token binding | **Không tự động** |
| Worker có quyền đọc dữ liệu tenant cụ thể? | RS/resource policy | **Không** |

**Một chứng chỉ hợp lệ chứng minh mối quan hệ khóa–chứng chỉ trong một ngữ cảnh tin cậy; nó không tự cấp mọi quyền OAuth.**

## 2. mTLS hoạt động thế nào ở tầng kết nối?

TLS thông thường xác thực **máy chủ** để client biết mình đang kết nối đúng `auth.example.test` và mã hóa dữ liệu trên đường truyền. Với **mutual TLS**, máy chủ còn yêu cầu phía client trình bày chứng chỉ, rồi phía client phải chứng minh quyền kiểm soát **khóa riêng tương ứng** trong TLS handshake.

```mermaid
sequenceDiagram
    autonumber
    participant C as Inventory Worker
    participant AS as Authorization Server
    C->>AS: Khởi tạo TLS connection
    AS-->>C: Server certificate và yêu cầu client certificate
    C->>C: Kiểm tra chứng chỉ server theo trust store
    C-->>AS: Client certificate và bằng chứng khóa riêng trong handshake
    AS->>AS: Kiểm tra handshake, certificate và chính sách tin cậy
    alt TLS client authentication đủ điều kiện
        C->>AS: POST /oauth2/token qua kênh TLS đã xác lập
        AS->>AS: Ánh xạ certificate + client_id tới OAuth client
        AS-->>C: Kết quả token endpoint theo OAuth policy
    else TLS/certificate verification thất bại
        AS--xC: Từ chối kết nối hoặc không chấp nhận client authentication
    end
```

Sơ đồ mô tả ý tưởng, không biểu diễn toàn bộ TLS 1.2/1.3 handshake. TLS có thể kết thúc ở load balancer hoặc reverse proxy, khi đó AS ứng dụng cần được cung cấp **danh tính chứng chỉ đã được xác minh qua một ranh giới tin cậy**.

### Điều TLS xác nhận và điều OAuth cần xác nhận thêm

- TLS xác lập kênh và xác minh chứng chỉ/khả năng sử dụng khóa riêng theo trust policy đã thiết lập.
- OAuth client authentication ràng buộc **chứng chỉ đó với `client_id` được đăng ký** theo phương thức RFC 8705.
- OAuth authorization quyết định **client có được cấp token với grant, scope và audience được xin hay không**.

Chỉ thấy một certificate trong request **không đủ** để coi đó là OAuth client đã được xác thực.

## 3. Hai phương thức mTLS client authentication của RFC 8705

RFC 8705 quy định hai phương thức OAuth client authentication bằng mutual TLS:

| Phương thức | Tên đăng ký | Cách AS nhận diện client |
| --- | --- | --- |
| **PKI Mutual-TLS** | `tls_client_auth` | Chứng chỉ có chuỗi tin cậy theo PKI của AS và danh tính trong chứng chỉ phù hợp client metadata đã đăng ký |
| **Self-Signed Certificate Mutual-TLS** | `self_signed_tls_client_auth` | Chứng chỉ/public key được đối chiếu với certificate đã đăng ký trong JWK Set của client; không bắt buộc tin chuỗi PKI công cộng cho chứng chỉ client đó |

Hai phương thức có cùng nền tảng: **client chứng minh sở hữu khóa riêng trong TLS handshake**. Khác biệt là **AS xác định chứng chỉ nào thuộc client nào**.

### 3.1. PKI Mutual-TLS — `tls_client_auth`

Ở phương thức này:

1. AS cấu hình các **trust anchor/CA** được phép cấp chứng chỉ client.
2. TLS client cung cấp certificate chain và chứng minh sở hữu khóa riêng.
3. AS hoặc TLS termination đáng tin kiểm tra chain, tính hợp lệ và các điều kiện certificate policy.
4. AS đối chiếu **danh tính trong certificate** với client đã đăng ký.
5. Chỉ sau đó AS xác nhận danh tính OAuth client để tiếp tục grant validation.

Ví dụ tổ chức cấp chứng chỉ cho workload `inventory-worker-prod` với một SAN URI hoặc tên DNS đã đăng ký. Một chứng chỉ của workload khác tuy được cùng CA ký **không được tự động nhận là Inventory Worker**.

**“Certificate được CA tin cậy ký” không tương đương “certificate thuộc đúng client_id”.** Cần cả xác minh PKI lẫn xác minh ràng buộc danh tính client.

### 3.2. Self-Signed Certificate Mutual-TLS — `self_signed_tls_client_auth`

Ở phương thức này:

1. Client đăng ký certificate/public key mà AS có thể tra cứu qua `jwks` hoặc `jwks_uri` theo hồ sơ đăng ký.
2. Client sử dụng certificate và khóa riêng tương ứng trong TLS handshake.
3. AS đối chiếu chứng chỉ TLS client đang trình bày với certificate đã đăng ký cho **đúng `client_id`**.
4. AS chỉ chấp nhận khi có bằng chứng sở hữu khóa riêng và việc khớp certificate hợp lệ.

**“Self-signed” không có nghĩa là tin mọi chứng chỉ tự ký được gửi tới AS.** Cơ chế an toàn dựa vào sự **đăng ký/cho phép trước**, xác thực sở hữu khóa qua TLS và đối chiếu chính xác certificate đã đăng ký.

TLS stack có thể cần cấu hình để chuyển thông tin certificate không có CA chain tin cậy đến logic xác thực ứng dụng. Dù vậy, **client vẫn phải xác minh chứng chỉ máy chủ AS**, và AS **không được bỏ qua** kiểm tra certificate–client registration.

### 3.3. Chọn phương thức nào?

| Tiêu chí | `tls_client_auth` | `self_signed_tls_client_auth` |
| --- | --- | --- |
| Hạ tầng CA nội bộ | Hữu ích khi tổ chức đã quản lý chứng chỉ workload qua PKI | Không bắt buộc |
| Đăng ký client | Danh tính chứng chỉ như DN/SAN phù hợp | Certificate/public key trong JWK Set của client |
| Rotation | Chứng chỉ mới có thể giữ định danh đăng ký nếu vẫn theo PKI và chính sách | Thường cần cập nhật JWK Set để chứa chứng chỉ mới |
| Rủi ro sai cấu hình | Tin CA quá rộng mà không kiểm tra đúng danh tính client | Cho phép certificate không đăng ký hoặc cấu hình TLS bỏ qua xác thực |
| Vận hành | Quản trị CA, chain, thời hạn, thu hồi cert | Quản lý certificate/JWK Set và quá trình thay đổi khóa |

Chọn một phương thức dựa vào khả năng quản trị PKI, cơ chế đăng ký client và nhu cầu vận hành, **không phải vì token sau đó là opaque hay JWT**.

## 4. Đăng ký client cho mTLS

AS cần biết một OAuth client dùng phương thức xác thực nào và nhận diện chứng chỉ ra sao. RFC 8705 mở rộng metadata đăng ký và metadata AS.

### 4.1. Phương thức client authentication

Một client có thể được đăng ký:

```json
{
  "client_id": "inventory-worker-prod",
  "token_endpoint_auth_method": "tls_client_auth",
  "tls_client_auth_san_uri": "spiffe://corp.example.test/workload/inventory-worker-prod"
}
```

Đây là **ví dụ metadata đăng ký** cho PKI mTLS. Cấu trúc thực tế tùy Authorization Server và cơ chế đăng ký client; ví dụ dùng một SAN URI để nhận diện workload.

RFC 8705 quy định các trường client metadata nhận diện certificate, trong đó có:

- `tls_client_auth_subject_dn`: subject distinguished name.
- `tls_client_auth_san_dns`: giá trị DNS trong Subject Alternative Name.
- `tls_client_auth_san_uri`: URI trong Subject Alternative Name.
- `tls_client_auth_san_ip`: địa chỉ IP trong Subject Alternative Name.
- `tls_client_auth_san_email`: địa chỉ email trong Subject Alternative Name.

**Cách so khớp cần tuân theo phương thức và hợp đồng AS**, không dùng các phép so sánh chuỗi tùy tiện như `contains("inventory")` hoặc chỉ kiểm tra tên tổ chức phát hành chứng chỉ.

### 4.2. Self-signed registration

Một ví dụ đăng ký phù hợp mô hình certificate qua JWK Set:

```json
{
  "client_id": "inventory-worker-prod",
  "token_endpoint_auth_method": "self_signed_tls_client_auth",
  "jwks_uri": "https://client-registry.example.test/inventory-worker/jwks.json"
}
```

Trong mô hình này, certificate được biểu diễn trong JWK Set theo tiêu chuẩn đăng ký AS sử dụng (ví dụ tham số `x5c` ở JWK phù hợp). AS phải kiểm tra **đúng certificate đã đăng ký và thuộc client đó**; không suy rằng một khóa lạ là hợp lệ chỉ vì được đưa trong body của token request.

**Không tải `jwks_uri` do caller tự khai tại mỗi request** để xác minh certificate tùy ý. Nguồn JWK Set phải là metadata của client đã đăng ký, được bảo vệ và quản lý theo chính sách chống SSRF, thay đổi khóa và stale cache.

### 4.3. Không nhầm certificate identity với `client_id`

`client_id` là định danh OAuth được AS cấp/đăng ký. Certificate có thể mang SAN URI hoặc DN. AS cần có **mapping được cấu hình** giữa hai danh tính.

Ví dụ:

```text
Registered client:
    client_id = inventory-worker-prod
    auth_method = tls_client_auth
    expected_san_uri = spiffe://corp.example.test/workload/inventory-worker-prod

Presented TLS certificate:
    validated_san_uri = spiffe://corp.example.test/workload/billing-worker

Result:
    REJECT — certificate không được phép đại diện client_id đã khai
```

Một certificate thuộc Billing Worker không trở thành certificate của Inventory Worker chỉ vì request body có `client_id=inventory-worker-prod`.

## 5. mTLS tại OAuth token endpoint

### 5.1. Client Credentials Grant

Giả sử Inventory Worker có chứng chỉ và khóa riêng được đăng ký với AS. Client tạo **mTLS connection** tới token endpoint, sau đó gửi request:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&client_id=inventory-worker-prod&scope=reports%3Aread&resource=https%3A%2F%2Freports.example.test%2F
```

**Chứng chỉ client không được đặt vào HTTP body này.** Nó được trình bày trong **TLS handshake** của kết nối. Với phương thức mTLS được đăng ký, `client_id` giúp AS xác định bản ghi client cần đối chiếu certificate; chỉ nhập client ID không đủ để xác thực.

AS tiếp tục:

1. Xác minh certificate/khóa riêng trong TLS và ràng buộc với `client_id`.
2. Kiểm tra client đang được phép dùng `client_credentials`.
3. Kiểm tra `scope=reports:read` và resource/audience đích, khi AS hỗ trợ RFC 8707.
4. Quyết định token có cần **certificate binding** hay không theo profile và chính sách.
5. Sinh opaque token bằng CSPRNG và lưu trạng thái/metadata tin cậy.
6. Trả token response qua kết nối bảo mật.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-access-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

**`token_type="Bearer"` trong ví dụ không chứng minh token chắc chắn không ràng buộc chứng chỉ.** Theo RFC 8705, certificate-bound access token vẫn có thể được trình bày qua cơ chế HTTP Bearer, nhưng RS cần **kiểm tra certificate binding** ngoài việc kiểm tra token.

### 5.2. Authorization Code Flow

Một confidential client có thể dùng Authorization Code với PKCE khi có người dùng tương tác. Luồng khái quát:

- Người dùng xác thực/đồng ý tại AS khi chính sách yêu cầu.
- Client nhận authorization code và `state` qua redirect an toàn.
- Client dùng **mTLS client authentication tại token endpoint** để đổi code, cùng `code_verifier` nếu flow dùng PKCE.
- AS xác minh client, code, redirect URI, PKCE, scope/resource và chính sách.
- AS phát hành access token sau khi mọi điều kiện đạt.

**mTLS tại token endpoint không thay thế PKCE**, cũng không thay thế xác thực người dùng/consent. Chúng bảo vệ những phần khác nhau của Authorization Code Flow.

### 5.3. Ví dụ cấu hình HTTP client

Pseudocode TypeScript minh họa mTLS với `https.Agent` của Node.js:

```typescript
import https from "node:https";
import fs from "node:fs";

// Ví dụ dành cho workload server-side. Key/cert thực tế nên do
// secret manager/HSM hoặc cơ chế quản lý chứng chỉ cung cấp.
const agent = new https.Agent({
  cert: fs.readFileSync("/secure/client-cert.pem"),
  key: fs.readFileSync("/secure/client-key.pem"),
  ca: fs.readFileSync("/secure/trusted-as-ca.pem"),
  rejectUnauthorized: true,
});

const form = new URLSearchParams({
  grant_type: "client_credentials",
  client_id: "inventory-worker-prod",
  scope: "reports:read",
  resource: "https://reports.example.test/",
});

// Gửi POST tới token endpoint đã cấu hình bằng HTTP client có
// hỗ trợ HTTPS Agent mTLS. Không tự xây URL từ input bên ngoài.
// form.toString() dùng với application/x-www-form-urlencoded.
// Ví dụ không triển khai toàn bộ HTTP request/response.
```

**Không bao giờ dùng `rejectUnauthorized: false` để “sửa” lỗi TLS.** Nó bỏ kiểm tra chứng chỉ máy chủ và có thể làm lộ credential/token cho máy chủ giả mạo. Các đường dẫn certificate chỉ là ví dụ, không phải nơi hệ thống bắt buộc phải lưu private key.

## 6. Ranh giới tin cậy: kiểm tra certificate ở đâu?

Trong production, request có thể đi qua:

```mermaid
flowchart LR
    C["OAuth Client"] -->|"mTLS"| LB["Load Balancer / Gateway"]
    LB -->|"Kênh nội bộ bảo vệ"| AS["Authorization Server ứng dụng"]
    AS --> REG[("Client registry")]
    AS --> TS[("Token / Grant Store")]
```

**Vấn đề:** TLS có thể kết thúc tại gateway thay vì tiến thẳng vào AS ứng dụng. Khi đó AS không trực tiếp nhận certificate qua socket TLS của mình.

Có hai kiến trúc phổ biến:

1. **End-to-end mTLS tới AS:** AS tự đọc certificate và trạng thái xác minh từ TLS stack đáng tin cậy.
2. **mTLS termination tại gateway tin cậy:** gateway xác thực client certificate và chuyển thông tin certificate đã xác minh cho AS qua kênh được bảo vệ, theo hợp đồng nội bộ được quản trị.

Ở phương án 2:

- Gateway phải **loại bỏ hoặc ghi đè** header định danh/chứng chỉ do Internet client tự gửi trước khi thêm metadata đã xác minh.
- Chỉ các gateway được phép mới có thể gọi AS backend.
- Kết nối gateway–AS phải được bảo vệ bằng mTLS nội bộ hoặc phương thức xác thực/ủy quyền phù hợp.
- AS phải biết **certificate đã thực sự được xác minh**, chứ không chỉ có một chuỗi PEM do caller tự khai.
- Logging và tracing không đưa private key hoặc toàn bộ credential nhạy cảm vào hệ thống quan sát.

**Không bao giờ tin `X-Client-Cert` hay `X-Verified-Client` từ request public** nếu hạ tầng chưa bảo đảm chúng chỉ có thể được đặt bởi thành phần proxy tin cậy.

### Lỗi phổ biến: “có header certificate là đã mTLS”

Một attacker gọi trực tiếp AS backend:

```http
POST /oauth2/token HTTP/1.1
Host: auth-internal.example.test
X-Client-Cert: <fake-client-certificate>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=inventory-worker-prod
```

Nếu AS tin header mà không xác thực nguồn gateway và trạng thái TLS, attacker có thể giả mạo danh tính client. Đây là **lỗi trust boundary**, không phải lỗi mật mã của X.509.

## 7. mTLS client authentication tại introspection endpoint

Một opaque access token thường được RS xác minh bằng **Token Introspection** theo **RFC 7662**. Khi gọi introspection, RS là caller của một endpoint AS có thể yêu cầu **client authentication**.

Ví dụ Reports API (RS) được đăng ký thành OAuth client nội bộ `reports-api-introspector` và dùng mTLS để xác thực với AS.

```mermaid
sequenceDiagram
    autonumber
    participant C as Inventory Worker
    participant RS as Reports API / Resource Server
    participant AS as Authorization Server
    participant Store as Token State

    C->>RS: GET /v1/reports + opaque access token
    RS->>AS: TLS handshake + client certificate của RS
    AS->>AS: Xác minh certificate và client introspector
    RS->>AS: POST /oauth2/introspect + token trong form body
    AS->>Store: Tra trạng thái token, grant, scope, audience, cnf
    Store-->>AS: Metadata và trạng thái
    AS-->>RS: active + metadata được phép
    RS->>RS: Kiểm tra token, audience, scope, binding và policy
    RS-->>C: Kết quả truy cập theo chính sách
```

**Có hai credential độc lập trong ví dụ:**

- **Chứng chỉ mTLS của Reports API**: chứng minh **RS/introspection caller** khi RS hỏi AS.
- **Opaque access token từ Inventory Worker**: credential cần được AS xác minh, được truyền trong tham số form `token`.

Không được nhầm chứng chỉ của RS gọi introspection với chứng chỉ **ràng buộc vào access token của Inventory Worker**. Hai chứng chỉ có thể hoàn toàn khác nhau và mang mục đích khác nhau.

### Request introspection minh họa

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-access-token-value&token_type_hint=access_token&client_id=reports-api-introspector
```

Ở ví dụ này, RS thiết lập mTLS với AS, và `client_id` minh họa cách AS có thể nhận diện caller mTLS khi áp dụng cơ chế đăng ký phù hợp. Cú pháp/điều kiện chính xác của endpoint cần tuân theo hợp đồng triển khai và RFC 8705. `token_type_hint` chỉ là gợi ý, không phải chứng cứ token hợp lệ.

AS nên chỉ cho RS introspect những token mà caller được phép xác minh; việc có certificate client hợp lệ **không đồng nghĩa được biết metadata của mọi token trong hệ thống**.

### Phân biệt hai lớp kiểm tra

| Kiểm tra | Credential đang được xem xét | Kết quả |
| --- | --- | --- |
| AS xác thực RS khi introspect | Certificate/khóa của RS | RS có được gọi introspection và xem metadata không |
| AS đánh giá opaque access token | Token mà client đã trình bày cho RS | Token `active` hay `inactive` |
| RS đánh giá quyền truy cập API | Introspection metadata + request + tài nguyên | Có được đọc/sửa dữ liệu không |

Nếu RS bị AS từ chối vì certificate sai, đó là lỗi **authentication của introspection caller**. Không được diễn giải như `active:true` hoặc tự cấp quyền API.

## 8. Certificate-bound access token: tính năng liên quan nhưng độc lập

Đây là phần quan trọng nhất để tránh hiểu sai mTLS.

**mTLS client authentication** bảo vệ *lúc client xin token hoặc gọi endpoint yêu cầu xác thực*. **Certificate-bound access token** bảo vệ *lúc token được sử dụng*, bằng cách yêu cầu bên gọi RS chứng minh sở hữu certificate/key gắn với token.

Một AS có thể:

- Dùng mTLS để xác thực client nhưng phát hành **Bearer token không có sender binding**.
- Dùng mTLS để xác thực client **và** phát hành **certificate-bound access token**.
- Hỗ trợ certificate-bound token trong những profile phù hợp mà không buộc mọi client dùng cùng một phương thức mTLS client authentication tại token endpoint.

Việc có certificate binding hay không phải được mô tả trong **hợp đồng AS–RS**, chứ không tự suy ra từ phương thức client authentication.

### 8.1. Vì sao cần certificate-bound token?

Giả sử Inventory Worker nhận opaque token `T`. Token chỉ là chuỗi, có thể bị sao chép nếu lộ qua log, file cấu hình hoặc hệ thống quan sát.

Nếu token là **Bearer thuần túy**, kẻ cắp có thể thử gửi `T` đến Reports API, trong giới hạn TTL, scope, audience và các chính sách khác.

Nếu `T` được **ràng buộc với chứng chỉ C**, Reports API phải từ chối request chỉ có token `T` nhưng **không có bằng chứng mTLS sở hữu private key của C**. Sao chép chuỗi token đơn lẻ không đủ để sử dụng.

### 8.2. Metadata `cnf` và `x5t#S256`

RFC 8705 dùng phần tử confirmation `cnf`, với `x5t#S256` là **SHA-256 thumbprint của DER encoding của X.509 certificate**, được biểu diễn bằng Base64url.

Ví dụ **introspection response** cho opaque certificate-bound token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_CERTIFICATE_SHA256_THUMBPRINT"
  }
}
```

Chuỗi thumbprint trên là **placeholder giải thích**, không phải fingerprint của certificate thật. `cnf` chứa thông tin để RS biết token được phép sử dụng cùng certificate nào. Trường `cnf` phải đến từ **AS đáng tin cậy**, không phải JSON do client tự gửi.

### 8.3. RS xác minh certificate binding

Trong luồng token certificate-bound:

1. RS nhận `Authorization: Bearer <opaque-token>` **trên một kết nối có client certificate phù hợp**, hoặc qua gateway cung cấp ngữ cảnh certificate đã xác minh an toàn.
2. RS introspect token với AS đáng tin cậy.
3. AS trả `active:true` và metadata `cnf.x5t#S256`.
4. RS lấy certificate **đã được xác minh ở kết nối TLS thực tế từ client tới RS**.
5. RS tính SHA-256 trên DER certificate đang trình bày, mã hóa Base64url không padding.
6. RS so sánh thumbprint với giá trị AS trả. Không khớp thì **từ chối**.
7. RS tiếp tục kiểm tra issuer, audience, scope, expiry và quyền trên tài nguyên.

```mermaid
sequenceDiagram
    autonumber
    participant C as Inventory Worker
    participant RS as Reports API
    participant AS as Authorization Server
    C->>RS: mTLS handshake + certificate C
    RS->>RS: TLS xác minh client C / proof của private key
    C->>RS: Authorization: Bearer token T
    RS->>AS: Introspection T qua kênh riêng, RS tự xác thực
    AS-->>RS: active=true, cnf.x5t#S256=hash(C), aud, scope...
    RS->>RS: Hash cert C từ TLS, so khớp cnf
    RS->>RS: Kiểm tra audience, scope, principal và resource policy
    RS-->>C: Cho phép hoặc từ chối
```

**Mỗi request được bảo vệ phải có ngữ cảnh sử dụng token và certificate phù hợp.** Việc cache introspection không cho phép bỏ qua bước so khớp certificate binding đối với request mới.

### 8.4. Công thức fingerprint

```text
certificate_der = DER_encoding_of_X509_certificate
thumbprint_bytes = SHA256(certificate_der)
x5t#S256 = BASE64URL_NO_PADDING(thumbprint_bytes)
```

Ví dụ Node.js minh họa cách tính fingerprint từ certificate PEM:

```typescript
import { createHash, X509Certificate } from "node:crypto";

function certificateThumbprintS256(pem: string): string {
  const cert = new X509Certificate(pem);

  // cert.raw chứa certificate ở dạng DER bytes.
  return createHash("sha256")
    .update(cert.raw)
    .digest("base64url");
}
```

**Hàm này chỉ tính fingerprint**, không xác thực certificate chain, hostname, client identity, proof-of-possession hay quyền truy cập. Những bằng chứng phải đến từ TLS stack và hợp đồng tin cậy. Dùng certificate **đang thực sự được client trình bày ở TLS session đã xác minh**, không phải một chuỗi PEM tùy ý gửi trong body/header.

### 8.5. Token type có thể vẫn là Bearer

Một điểm tinh tế: `token_type: "Bearer"` trong response không tự chứng minh token là **Bearer không ràng buộc**. RFC 8705 certificate-bound token vẫn được sử dụng thông qua cơ chế trình bày bearer, nhưng có **sender constraint bổ sung**.

| Token | Client gửi gì tới RS? | RS phải kiểm tra |
| --- | --- | --- |
| Opaque Bearer **không bind** | `Authorization: Bearer T` | Token active, audience, scope, quyền |
| Opaque Bearer **bind với mTLS cert** | `Authorization: Bearer T` + TLS client certificate phù hợp | Những kiểm tra trên **và** `cnf.x5t#S256` với TLS certificate |
| DPoP-bound access token | `Authorization: DPoP T` + DPoP proof theo RFC 9449 | Token và proof, khóa ràng buộc, audience/scope/quyền |

Đừng suy chỉ từ `token_type` rằng có thể bỏ qua `cnf` hoặc proof.

## 9. mTLS và introspection caching: không làm mất sender binding

Resource Server thường cache kết quả introspection để tránh hỏi AS ở mọi request. Với certificate-bound access token, kết quả cache có thể chứa:

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_CERTIFICATE_SHA256_THUMBPRINT"
  }
}
```

**Không được cache đơn giản một quyết định “token T cho phép mọi request”**. Mỗi request phải kiểm tra:

- Token có `active=true` theo metadata còn hạn?
- Audience và scope có phù hợp endpoint?
- Certificate được xác minh ở **request/kết nối hiện tại** có khớp `cnf` trong cache?
- Chủ thể/client có quyền trên bản ghi/tenant?
- Metadata chưa bị vô hiệu bởi thay đổi policy mà RS biết?

### Cache key minh họa

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  certificate_binding_policy_version + ":" +
  hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Không đặt raw token vào key vì có thể lộ qua công cụ kiểm tra Redis và log. HMAC chỉ là ví dụ thiết kế, không phải yêu cầu của RFC 8705. **Không dùng certificate thumbprint do client tự khai như nguồn xác minh**.

### TTL và thu hồi

Nếu introspection trả `exp`:

```text
remaining = exp - trusted_now - clock_safety_margin
effective_ttl = max(0, min(configured_cache_ttl, remaining))
```

Khi token bị thu hồi tại AS, RS có thể vẫn giữ kết quả `active:true` đến khi TTL hết hoặc có invalidation. Certificate binding làm việc **sao chép token đơn lẻ** khó khai thác hơn, nhưng **không làm thu hồi token tức thời**.

Nếu AS timeout và RS không có cache còn hạn, RS phải **fail closed**, không coi certificate hợp lệ là bằng chứng token active. **mTLS authentication và token validation là hai điều kiện độc lập**.

## 10. Certificate renewal và key rotation

Chứng chỉ có thời hạn và khóa riêng có thể cần luân chuyển do quy trình vận hành hoặc sự cố. Việc đổi certificate phải xét riêng hai cơ chế:

**A. Client authentication tại AS**

- Với `tls_client_auth`, certificate mới có thể vẫn ánh xạ vào cùng client nếu chain và định danh DN/SAN đáp ứng policy đăng ký.
- Với `self_signed_tls_client_auth`, AS thường cần thấy certificate mới trong JWK Set đã đăng ký trước khi client đổi.
- Client credential/certificate không hợp lệ phải bị từ chối dù `client_id` không đổi.

**B. Certificate-bound access token tại RS**

- Thumbprint `x5t#S256` gắn với **certificate cụ thể**, không chỉ tên client hoặc khóa có thể được cấp lại.
- Khi thay certificate, thumbprint thường thay đổi; token cũ bound với certificate cũ **không tự trở thành token bound với certificate mới**.
- Client thường phải xin **access token mới** được bound với certificate mới.
- Giai đoạn rotation có thể cần cho phép hai certificate ở bước đăng ký client, nhưng RS vẫn phải so khớp đúng certificate của **từng token**.
- Sau sự cố lộ private key, cần quản lý thu hồi certificate, thu hồi token liên quan và xóa các cache liên quan theo chính sách.

### Timeline minh họa

| Thời điểm | Diễn biến | Kết quả an toàn |
| --- | --- | --- |
| 09:00 | Client C1 xin token T1 bound với cert C1 | RS nhận T1 chỉ với C1 |
| 09:30 | Client đăng ký cert C2 trước rotation | AS có thể xác thực C1/C2 theo policy |
| 09:35 | Client xin token T2 bound với cert C2 | RS nhận T2 với C2 |
| 09:40 | Client gửi T1 qua kết nối dùng C2 | RS **từ chối** do fingerprint mismatch |
| 09:45 | AS/registry ngừng cho phép C1 | Các token bound C1 phải được xử lý theo chính sách thu hồi và trạng thái |
| 09:50 | Cache RS còn metadata T1 | Không được bypass certificate binding; cần giới hạn revoke lag |

**Certificate rotation không đồng nghĩa client secret rotation.** Hãy diễn tập trường hợp bản cũ/bản mới cùng tồn tại, certificate hết hạn và token còn TTL.

## 11. Chứng chỉ hết hạn, bị thu hồi hoặc được CA không mong muốn cấp

mTLS certificate là một credential riêng có vòng đời:

- **Not Before / Not After:** certificate chưa hiệu lực/hết hạn.
- **Chain trust:** AS hoặc RS chấp nhận certificate theo trust anchor và certificate path policy.
- **Certificate identity:** DN/SAN phải tương ứng đúng OAuth client hoặc ngữ cảnh sender constraint.
- **Proof of possession:** phía client phải chứng minh quyền sử dụng private key trong TLS handshake.
- **Key Usage / Extended Key Usage:** kiểm tra theo yêu cầu TLS stack và policy.
- **Certificate revocation:** kiểm tra CRL/OCSP hoặc cơ chế thu hồi/chặn chứng chỉ theo hạ tầng và mức rủi ro.

**Không có nghĩa mọi certificate đều được AS tự động kiểm tra OCSP online trong mọi cấu hình.** Cần tài liệu hóa quy tắc thu hồi chứng chỉ, độ trễ, cơ chế khi OCSP/CRL không khả dụng và cách vô hiệu client/cert trong registry.

### Các ví dụ lỗi

| Tình huống | Rủi ro nếu cho qua | Xử lý |
| --- | --- | --- |
| Cert hết hạn | Tiếp tục tin credential cũ | Từ chối theo certificate policy |
| Cert do CA lạ cấp | Client không thuộc trust domain | Từ chối `tls_client_auth` |
| Cert CA hợp lệ nhưng SAN của client khác | Giả mạo client OAuth | Từ chối mapping certificate–`client_id` |
| Self-signed cert chưa đăng ký | Người lạ tự tạo chứng chỉ và gọi token endpoint | Từ chối |
| TLS proxy chuyển cert bằng header chưa kiểm soát | Header spoofing | Bảo vệ trust boundary và chỉ nhận verified assertion |
| Chứng chỉ đúng nhưng client không được scope | Vượt quyền OAuth | AS từ chối scope/target |
| Private key lộ | Attacker có thể tạo TLS proof | Thu hồi cert/token, rotate key, điều tra và giới hạn tác động |

Private key phải được lưu trong **secret manager, HSM, TPM hoặc kho bí mật được bảo vệ** khi phù hợp. Không commit private key vào repository, container image hoặc log.

## 12. AS metadata và mTLS endpoint aliases

Một hệ thống AS có thể công bố metadata theo **RFC 8414**, và RFC 8705 bổ sung các thông tin liên quan tới mTLS.

Đặc biệt, metadata có thể công bố **`mtls_endpoint_aliases`**: các endpoint alias dành cho client sử dụng mTLS, khác với URL endpoint bình thường.

Ví dụ minh họa:

```json
{
  "issuer": "https://auth.example.test",
  "token_endpoint": "https://auth.example.test/oauth2/token",
  "introspection_endpoint": "https://auth.example.test/oauth2/introspect",
  "token_endpoint_auth_methods_supported": [
    "client_secret_basic",
    "tls_client_auth",
    "self_signed_tls_client_auth"
  ],
  "mtls_endpoint_aliases": {
    "token_endpoint": "https://mtls.auth.example.test/oauth2/token",
    "introspection_endpoint": "https://mtls.auth.example.test/oauth2/introspect"
  }
}
```

Ví dụ này **không phải metadata bắt buộc của mọi AS**. Client/RS phải theo hướng dẫn discovery và hợp đồng đã xác thực; không tự thay hostname bằng `mtls.` hoặc thử URL chưa được phép.

### Vì sao có endpoint alias?

Một số hạ tầng cần cấu hình TLS client certificate authentication khác với các endpoint public bình thường, hoặc muốn tách listener/gateway dành cho mTLS.

Nếu token endpoint alias được công bố đúng cách, client có thể cần dùng alias đó theo RFC 8705 và cấu hình hệ thống. **TLS server certificate của alias phải được xác thực**; việc alias có chữ `mtls` trong tên không tự chứng minh nó tin cậy.

### AS có hỗ trợ certificate-bound access token không?

Các metadata/hợp đồng có thể biểu thị khả năng phát hành access token bound với TLS certificate, bao gồm thuộc tính `tls_client_certificate_bound_access_tokens` theo RFC 8705 khi AS/client sử dụng profile đó.

Đừng suy rằng AS hỗ trợ `tls_client_auth` thì mọi token do AS phát hành đều certificate-bound. **Hai khả năng phải được cấu hình và kiểm chứng độc lập.**

## 13. So sánh mTLS client authentication với các phương thức khác

| Phương thức | Client chứng minh điều gì? | Đặc điểm vận hành |
| --- | --- | --- |
| `client_secret_basic` | Biết client secret | Secret dùng chung, phải bảo vệ/rotate |
| `client_secret_post` | Biết secret trong body | Dễ lộ nếu log body; thường nên tránh khi có lựa chọn phù hợp |
| `private_key_jwt` | Sở hữu private key ký client assertion | Không yêu cầu mTLS client certificate trong cùng cách thức |
| `tls_client_auth` | TLS certificate hợp lệ theo PKI và danh tính client đăng ký | Cần CA, certificate lifecycle, TLS termination phù hợp |
| `self_signed_tls_client_auth` | TLS certificate khớp cert đã đăng ký cho client | Cần JWK Set/certificate registration và rotation |

**Không có phương thức nào tự cấp quyền scope/audience hoặc thay thế Resource Server authorization.** Sự phù hợp phụ thuộc loại client, mức độ quản trị credential, hạ tầng mạng, khả năng bảo vệ khóa riêng và chính sách tổ chức.

### Public client và confidential client

Ứng dụng chạy trực tiếp trên trình duyệt hoặc thiết bị không do tổ chức kiểm soát thường khó bảo đảm một private key/certificate được bảo vệ theo mô hình confidential client. mTLS client authentication phù hợp hơn với các **backend/service workloads** có thể quản lý khóa riêng và định danh workload.

Đừng gắn một certificate/private key dùng chung vào ứng dụng mobile/public rồi coi đó là bí mật không thể bị trích xuất. OAuth client type và threat model cần được đánh giá riêng.

## 14. Liên hệ opaque token, JWT, mTLS và DPoP

Token format và cơ chế client authentication là các trục khác nhau.

| Đặc điểm | Opaque access token | JWT access token |
| --- | --- | --- |
| RS đọc metadata thế nào? | Thường qua AS introspection theo RFC 7662 | Qua claims sau khi xác minh chữ ký/profile |
| Dùng mTLS để client xác thực với AS? | Có thể | Có thể |
| Có thể certificate-bound? | Có, `cnf` qua introspection | Có, `cnf` trong token theo profile |
| Thu hồi trước hạn | AS có thể đánh dấu inactive; RS chịu độ trễ cache/replica | JWT đã ký không đổi; có thể cần denylist/TTL ngắn |
| Kiểm tra scope/audience/object policy | Luôn cần | Luôn cần |

So sánh hai kiểu sender constraint:

- **mTLS certificate-bound:** proof dựa trên TLS client certificate/private key, thường yêu cầu hạ tầng có TLS client authentication tới RS hoặc trust boundary gateway đủ mạnh.
- **DPoP (RFC 9449):** proof là JWT được ký bởi client tại tầng HTTP, được ràng buộc method/URI/access token và chống replay theo profile. DPoP cũng cần proof/metadata đúng để RS xác minh.

**mTLS client authentication không đồng nghĩa DPoP**, nhưng cả hai có thể được dùng để làm token khó bị sử dụng khi chỉ lộ chuỗi token.

## 15. Resource Server xác minh opaque certificate-bound token

Một middleware kiểm tra request có thể thực hiện:

```text
function authorizeReportRequest(request, expectedAudience, routeScope):
    token = extractExactlyOneBearerToken(request)
    if token malformed_or_missing:
        return 401

    evidence = introspectOrFreshCache(token, trustedAs)
    if evidence == UNAVAILABLE_OR_MALFORMED:
        return 503   # Không tự cho phép khi AS timeout

    if evidence.active is not true:
        return 401

    if not trustedIssuerMatches(evidence, trustedAs):
        return 401

    if not audienceContains(evidence.aud, expectedAudience):
        return 401

    if not scopeSet(evidence.scope).contains(routeScope):
        return 403

    if tokenProfileRequiresCertificateBinding(evidence, policy):
        tlsCert = trustedVerifiedPeerCertificate(request)
        if tlsCert is missing_or_untrusted:
            return 401

        expected = evidence.cnf["x5t#S256"]
        actual = base64url(SHA256(DER(tlsCert)))
        if expected invalid_or_not_equal(actual):
            return 401

    principal = buildTrustedPrincipal(evidence)
    if not allowedToReadRequestedReport(principal, request.reportId):
        return 403

    return handleBusinessRequest()
```

**Đây chỉ là pseudocode**, không phải một middleware triển khai đủ TLS, OAuth, JSON schema, constant-time comparison hoặc bảo vệ cache. Mức độ bắt buộc `cnf` phải được xác định **trước** theo profile token/AS–RS contract; RS không được mặc định “nếu có `cnf` mới kiểm, nếu không có thì cho qua” khi endpoint yêu cầu certificate-bound tokens.

### Thứ tự kiểm tra quan trọng

- Không thực hiện side effect nghiệp vụ trước khi token và quyền được xác minh.
- Nếu mTLS kết thúc tại gateway, backend phải có cơ chế bảo đảm thông tin certificate được **xác thực và không thể bị caller giả mạo**.
- Nếu có `cnf` nhưng sai fingerprint, từ chối dù `active=true` và scope đúng.
- Nếu AS trả `active:false`, từ chối ngay cả khi TLS client certificate còn hợp lệ.
- Khi cache introspection, thực thi kiểm tra certificate binding **trên từng request** dựa vào certificate của kết nối/request đang dùng.
- Không dùng `client_id` thay cho kiểm tra certificate binding.

## 16. HTTP error và hành vi fail closed

Cần phân biệt lỗi ở **lớp TLS**, **client authentication tại AS**, **introspection** và **authorization tại RS**.

| Sự cố | Nơi phát hiện | Hành vi thường thấy |
| --- | --- | --- |
| Client không trình bày cert khi TLS listener bắt buộc | TLS proxy/server | Handshake bị từ chối; có thể không có HTTP response |
| Certificate chain sai hoặc hết hạn | TLS/AS policy | Từ chối xác thực client, có thể trước HTTP |
| Cert hợp lệ nhưng không khớp `client_id` | AS | Token endpoint trả `invalid_client` hoặc từ chối theo hợp đồng |
| mTLS client được xác thực nhưng scope không được phép | AS | Từ chối OAuth grant/scope theo policy; không cấp quyền vượt |
| RS dùng mTLS cert sai để gọi introspection | AS | Không xác thực RS; lỗi có thể là HTTP 401 hoặc TLS failure |
| Introspection HTTP 200 + `active:false` | AS | Token không active; RS từ chối API, thường 401 |
| Introspection timeout/HTTP 5xx | RS | Không có bằng chứng mới; cache còn hạn hoặc lỗi tạm thời |
| Certificate RS thấy không khớp `cnf` của token | RS | Từ chối token cho request đó |
| Token active và cert đúng nhưng thiếu scope | RS | 403 `insufficient_scope` theo RFC 6750 |
| Token active và cert đúng nhưng sai tenant/object | RS | 403 hoặc 404 theo chính sách tài nguyên |

Ví dụ lỗi token endpoint khi client authentication thất bại ở tầng HTTP:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_client"
}
```

Tuy nhiên, nếu TLS handshake đã bị từ chối, **client có thể không nhận JSON OAuth error**. Không diễn giải lỗi TCP/TLS như token `active:false`.

### Khi Authorization Server bị lỗi

Khi AS hoặc token store không sẵn sàng, RS có thể sử dụng introspection cache còn hạn theo chính sách. Nếu cache hết hạn, **không tự cho phép** request chỉ vì mTLS certificate hợp lệ. Bằng chứng **client sở hữu private key** khác với bằng chứng **token do AS cấp còn active**.

Sử dụng timeout, bounded retry/backoff, circuit breaker và high availability cho AS phải song hành với nguyên tắc không hạ thấp bảo mật trong outage.

## 17. Quan sát, audit và bảo vệ credential

Các chỉ số hữu ích:

- Tỷ lệ TLS handshake thành công/thất bại tại token và introspection endpoint.
- Lỗi certificate trust chain, identity mismatch, expiry và client registration.
- Lỗi `invalid_client`, `invalid_scope`, `invalid_target` ở AS theo loại client authentication.
- Tỷ lệ introspection `active:true`, `active:false`, timeout, HTTP 5xx.
- Số lần RS từ chối vì **certificate binding mismatch**.
- Độ trễ token issuance, introspection và certificate-bound token validation.
- Cache hit/miss, TTL thực tế, độ trễ token revocation và certificate rotation.
- Các sự kiện thay đổi cert/JWK Set/trust anchor và lượt triển khai bị lỗi.

### Không ghi những gì?

- Private key, client secret, raw access token, refresh token.
- Toàn bộ TLS session secrets hoặc HTTP Authorization header.
- Chứng chỉ và thông tin cá nhân không cần thiết vào log, kể cả full Subject DN/SAN nếu chính sách dữ liệu không cho phép.
- Introspection response nguyên vẹn nếu chứa `sub`, `username` hoặc dữ liệu nhạy cảm.

Khi cần correlation, dùng request ID, client ID đã kiểm soát, certificate fingerprint đã được đánh giá mức nhạy cảm và fingerprint/HMAC của token thay vì token gốc.

### Audit hữu ích

Một sự kiện ví dụ:

```json
{
  "event": "oauth.client_authentication.rejected",
  "request_id": "req-771",
  "client_id": "inventory-worker-prod",
  "auth_method": "tls_client_auth",
  "reason": "certificate_identity_mismatch"
}
```

Đừng để audit trở thành nơi lưu private key/token hoặc đường dẫn bí mật. Việc cấp quyền truy cập log, thời gian lưu và ẩn danh hóa phải theo chính sách vận hành.

## 18. Tình huống thực hành: Inventory Worker dùng mTLS và opaque token

**Bối cảnh:**

- AS: `https://auth.example.test`, hỗ trợ `tls_client_auth`.
- Client: `inventory-worker-prod`, được đăng ký bằng SAN URI.
- Resource Server: Reports API, audience `reports-api`.
- Scope: `reports:read`.
- Access token: opaque, TTL 15 phút.
- Chính sách: AS cấp **certificate-bound access token** cho workload này.

### Giai đoạn 1 — Đăng ký

Quản trị viên đăng ký client với auth method `tls_client_auth` và SAN URI mong đợi; cấu hình CA tin cậy, service identity và scope/resource được phép. Worker nhận private key từ kho an toàn và certificate hợp lệ.

### Giai đoạn 2 — Xin token

Worker mở mTLS tới AS token endpoint. AS xác minh certificate và `client_id`, kiểm tra `client_credentials`, scope và audience. AS lưu opaque token với metadata liên kết tới **fingerprint của certificate** và trả token response.

```text
grant_type   = client_credentials
client_id    = inventory-worker-prod
scope        = reports:read
resource     = https://reports.example.test/
token_type   = Bearer
cnf          = SHA-256 thumbprint của client certificate (lưu ở AS)
```

Token response không bắt buộc phải trả `cnf` như trường top-level; ràng buộc phải được RS xác minh từ metadata AS tin cậy theo hợp đồng.

### Giai đoạn 3 — Gọi API

Worker mở mTLS tới Reports API (hoặc gateway tin cậy được cấu hình đúng), gửi:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer opaque-access-token-value
```

RS introspect token, kiểm tra `active:true`, audience, scope, thời hạn, rồi đối chiếu `cnf.x5t#S256` với certificate được xác minh của worker trên kênh TLS.

### Giai đoạn 4 — Attacker sao chép token

Attacker có chuỗi token nhưng không có private key/chứng chỉ hợp lệ của worker. Attacker gửi token qua kết nối TLS không có certificate phù hợp: **Reports API từ chối** ngay cả khi introspection `active:true`.

### Giai đoạn 5 — Certificate rotation

Worker thay cert C1 bằng C2. AS có thể chấp nhận C2 theo phương thức client registration, nhưng token cũ bound với C1 **không dùng được cùng C2**. Worker xin token mới bound với C2 và thực hiện chuyển đổi có kiểm soát.

### Giai đoạn 6 — Thu hồi token

Khi token bị thu hồi, AS đánh dấu inactive. RS cần tôn trọng `active:false` và độ trễ cache/revocation. **mTLS đúng không cho phép token đã inactive tiếp tục được dùng**.

**Bài học rút ra:** mTLS xác thực client và certificate-bound token bảo vệ việc sử dụng credential; **cả hai vẫn phải phối hợp với OAuth grant policy, introspection và Resource Server authorization**.

## 19. Ma trận kiểm thử bảo mật

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Client có certificate hợp lệ theo CA và DN/SAN đúng đăng ký | AS có thể xác thực client |
| Client có certificate từ CA tin cậy nhưng DN/SAN của workload khác | AS từ chối |
| Client khai `client_id` khác certificate identity | AS từ chối |
| Certificate hết hạn/chưa hiệu lực | Không xác thực thành công theo policy |
| Client chứng chỉ tự ký chưa đăng ký trong JWK Set | `self_signed_tls_client_auth` từ chối |
| Client certificate đúng trong JWK Set, sở hữu khóa riêng | Có thể xác thực theo self-signed method |
| Client chỉ gửi certificate dưới dạng HTTP header từ Internet | Không được coi là mTLS verified |
| Gateway cho phép bypass tới AS backend | Kiểm thử phát hiện đường giả mạo hoặc chặn bypass |
| TLS server certificate của AS không đáng tin | Client từ chối kết nối |
| Client dùng `rejectUnauthorized:false` | Cấu hình không được chấp nhận |
| Client certificate hợp lệ nhưng grant hoặc scope bị cấm | AS không cấp quyền vượt |
| Client Credentials Grant không có user consent tương tác | Áp dụng chính sách workload thay vì giả lập user |
| RS dùng certificate sai để gọi introspection | AS không trả metadata tin cậy cho RS |
| RS introspection caller certificate đúng, token client `active:false` | RS vẫn từ chối token |
| Opaque token active, audience sai Reports API | RS từ chối |
| Opaque token active, scope không đủ | RS từ chối, thường 403 |
| Token bound với C1 nhưng API request dùng C2 | RS từ chối fingerprint mismatch |
| Token bound với C1 nhưng không có mTLS client certificate ở RS | RS từ chối |
| Introspection response thiếu `cnf` trong profile yêu cầu binding | RS từ chối, không hạ cấp thành bearer thuần túy |
| Introspection có `cnf` nhưng client tự gửi header certificate giả | RS không dùng header chưa xác thực |
| RS cache `active:true` nhưng request hiện tại không có cert phù hợp | RS từ chối |
| Cert C1 bị rotate, token bound C1 còn hạn | Không tự bind token cũ sang cert C2 |
| Certificate bị thu hồi hoặc client bị khóa | AS/RS áp dụng đúng policy, xem xét token đã cấp |
| Token hết hạn/đã revoke nhưng cert còn hợp lệ | RS từ chối |
| AS timeout và không có cache hợp lệ | RS fail closed |
| Token active, cert đúng, scope đúng nhưng sai tenant | RS từ chối theo resource policy |

### Kịch bản Given–When–Then

```gherkin
Feature: OAuth mTLS client authentication và certificate-bound token

  Scenario: Workload dùng đúng chứng chỉ đã đăng ký
    Given client inventory-worker-prod dùng tls_client_auth
    And TLS client certificate được xác minh và có SAN URI đúng
    When client xin token qua client_credentials
    Then AS có thể xác thực client
    And AS chỉ cấp scope/audience đã được chính sách cho phép

  Scenario: Sao chép token nhưng không có certificate đã bind
    Given opaque token T có active=true
    And introspection trả cnf.x5t#S256 của cert C1
    When API request trình bày T với cert C2
    Then Resource Server từ chối token
    And Resource Server không bỏ qua certificate binding

  Scenario: AS mất kết nối sau khi client trình bày mTLS
    Given token introspection cache không còn hiệu lực
    And Authorization Server bị timeout
    When Resource Server nhận Bearer token qua mTLS
    Then Resource Server không cấp quyền dựa trên certificate đơn lẻ
    And Resource Server trả lỗi tạm thời theo API contract
```

`gherkin` chỉ minh họa test scenario; cách triển khai thực tế phụ thuộc TLS termination, HTTP framework, AS và storage.

## 20. Checklist triển khai mTLS client authentication

### Tại Authorization Server

- [ ] Chỉ hỗ trợ những OAuth client authentication method được đăng ký.
- [ ] Xác minh đầy đủ certificate chain/identity cho `tls_client_auth`.
- [ ] Đối chiếu certificate đăng ký trong JWK Set cho `self_signed_tls_client_auth`.
- [ ] Không coi `client_id` hoặc một header certificate do caller tự khai là bằng chứng.
- [ ] TLS listener/AS backend có trust boundary rõ khi terminate mTLS qua gateway.
- [ ] Kiểm tra client được phép dùng grant, scope và resource/audience yêu cầu.
- [ ] Bảo vệ private key/secret, hỗ trợ certificate rotation và thu hồi.
- [ ] Phân biệt client mTLS authentication với chính sách phát hành certificate-bound tokens.
- [ ] Introspection có authentication/authorization cho caller RS.
- [ ] Nếu cấp bound token, AS cung cấp `cnf.x5t#S256` đúng cho RS theo profile.

### Tại OAuth Client

- [ ] Xác minh chứng chỉ TLS của AS, không tắt server verification.
- [ ] Dùng certificate/private key của đúng client đã đăng ký.
- [ ] Không log, commit hoặc sao chép private key/access token.
- [ ] Dùng token đúng scope, audience và thời hạn.
- [ ] Đổi certificate theo kế hoạch; xin token mới khi thumbprint binding thay đổi.
- [ ] Không mặc định mTLS client authentication tự có consent hoặc quyền rộng.

### Tại Resource Server

- [ ] Dùng introspection với AS tin cậy và caller authentication riêng.
- [ ] Kiểm tra `active`, issuer, audience, scope, expiry và object/tenant policy.
- [ ] Nếu token yêu cầu mTLS binding, xác minh certificate của request và `cnf.x5t#S256`.
- [ ] Không chấp nhận metadata certificate từ header không được bảo vệ.
- [ ] Cache introspection có TTL và lưu binding metadata đầy đủ để kiểm tra mỗi request.
- [ ] Lỗi certificate mismatch, revoke hoặc AS timeout không trở thành `allow`.
- [ ] Thực hiện kiểm thử bypass gateway, rotation và token bị sao chép.
- [ ] Quan sát thời gian revoke enforcement và certificate lifecycle mà không làm lộ credential.

## 21. Câu hỏi tự kiểm tra

1. Vì sao mTLS client authentication không tự động bảo đảm access token đã certificate-bound?
2. `tls_client_auth` khác `self_signed_tls_client_auth` ở cách AS tin tưởng certificate như thế nào?
3. Vì sao certificate do CA đáng tin ký vẫn có thể không thuộc đúng OAuth client?
4. `client_id` trong form token request có đủ để xác thực client không?
5. Khi mTLS được terminate tại gateway, AS cần những bảo đảm nào trước khi tin certificate identity?
6. Certificate của RS gọi introspection có phải certificate bound với access token của OAuth client không?
7. `cnf.x5t#S256` biểu diễn giá trị gì và RS phải so sánh với certificate nào?
8. Tại sao token có `token_type=Bearer` vẫn có thể cần mTLS certificate binding?
9. Khi thay certificate C1 bằng C2, token cũ bound với C1 có dùng được qua C2 không?
10. Khi introspection timeout nhưng mTLS handshake thành công, RS có được cho phép request không?
11. Có thể dùng chung private key/cert công khai trong ứng dụng mobile để thay thế quản lý confidential client không?
12. Vì sao đúng certificate, scope và audience vẫn chưa đủ để một worker đọc mọi tenant?

## 22. Ghi nhớ

**mTLS client authentication** cho phép Authorization Server xác thực OAuth client bằng **X.509 client certificate và proof-of-possession của private key trong TLS handshake**. RFC 8705 định nghĩa **`tls_client_auth`** dựa trên PKI và danh tính certificate đã đăng ký, cùng **`self_signed_tls_client_auth`** dựa trên certificate đăng ký trong JWK Set.

**Certificate-bound access token là một khả năng riêng**: AS ràng buộc token với fingerprint của client certificate; Resource Server phải kiểm tra **`cnf.x5t#S256`** và certificate được xác minh ở request thực tế. Nó bảo vệ tốt hơn trước việc kẻ khác chỉ sao chép chuỗi token, nhưng không thay thế **expiry, revocation, audience, scope hoặc quyền trên tài nguyên**.

Trong kiến trúc **opaque access token**, RS dùng **introspection** từ AS tin cậy để kiểm tra token còn hoạt động và lấy metadata, bao gồm certificate binding khi áp dụng. Mọi cache và cấu hình gateway phải giữ nguyên ranh giới tin cậy; khi không thể xác minh token hoặc proof, **không tự mở quyền truy cập**.

### Tài liệu chuẩn tham khảo

- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): hai phương thức mTLS client authentication, client metadata, mTLS endpoint aliases, certificate-bound tokens và `cnf.x5t#S256`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth client authentication, token endpoint, grants và scopes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh opaque access token, `active` và metadata.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): trình bày bearer token và mã lỗi ở Resource Server.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery metadata AS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token với HTTP proof.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị hiện đại về token, client và luồng OAuth.
