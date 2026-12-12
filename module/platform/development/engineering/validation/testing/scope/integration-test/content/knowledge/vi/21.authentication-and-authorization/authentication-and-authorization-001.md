# Xác định ranh giới kiểm tra giữa ứng dụng và nhà cung cấp danh tính

Một API có thể trả đúng kết quả khi test sử dụng `@WithMockUser` nhưng lại từ chối toàn bộ request trong môi trường tích hợp do sai issuer, thiếu audience, không truy cập được JWKS hoặc ánh xạ sai scope thành quyền. Ngược lại, ứng dụng có thể xác minh chữ ký JWT hợp lệ mà vẫn để user của tenant A đọc order thuộc tenant B. Hai kiểu lỗi này nằm ở **hai ranh giới khác nhau**: sự tin cậy vào nhà cung cấp danh tính và việc ứng dụng thực thi chính sách bảo vệ tài nguyên.

**Xác định ranh giới kiểm tra giữa ứng dụng và nhà cung cấp danh tính** là quyết định rõ những trách nhiệm nào cần được kiểm ngay trong ứng dụng, những hành vi nào phải được kiểm qua giao thức OAuth 2.0/OpenID Connect (OIDC) của Identity Provider (IdP), và những điều gì chỉ có thể xác nhận với IdP/sandbox/triển khai thật. Mục tiêu không phải khởi động một IdP đầy đủ cho mọi test, mà là thu thập **bằng chứng đúng tầng** để tránh test xanh giả và vẫn chạy ổn định trong CI.

Bài thuộc chương **Xác thực và phân quyền** trong học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Học phần tập trung xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu. Ví dụ dùng Java, Spring Boot 3.x, Spring Security 6.x, PostgreSQL và một số thành phần kiểm thử IdP; cần đối chiếu API/dependencies theo phiên bản cụ thể của dự án.

**Sau bài này, người học có thể:**

- Vẽ được đường tin cậy browser/client → IdP → access token → resource server → database.
- Phân biệt authentication, authorization, token validation, login flow và user provisioning.
- Chọn `@WithMockUser`/`jwt()`, stub HTTP/JWKS, IdP container hoặc IdP sandbox theo rủi ro cần kiểm.
- Viết contract tests cho issuer, signature, algorithm, expiration, audience, scopes, tenant, lỗi 401/403 và JWKS rotation.
- Kiểm luồng OIDC discovery/code exchange khi ứng dụng **thật sự là OAuth2 client**, không nhầm với resource server chỉ xác minh access token.
- Kết hợp Spring Security với PostgreSQL Testcontainers để kiểm quyền truy cập đối tượng và side effect đã commit.
- Thiết kế fixture/token/IdP isolation để CI song song không lộ secret và không phụ thuộc hạ tầng không kiểm soát.

## 1. Bắt đầu bằng việc phân vai: ứng dụng và IdP làm gì?

Một kiến trúc điển hình:

```mermaid
flowchart LR
    USER["Người dùng / Browser"] --> CLIENT["Web/Mobile Client"]
    CLIENT -->|Login / OIDC| IDP["Identity Provider"]
    IDP -->|Token response| CLIENT
    CLIENT -->|Authorization: Bearer access token| API["API / Resource Server"]
    API -->|JWKS / introspection khi cần| IDP
    API --> AUTHZ["Application authorization"]
    AUTHZ --> SVC["OrderService"]
    SVC --> DB[("PostgreSQL")]
    SVC --> OUT["Outbox / Broker"]
```

**Identity Provider / Authorization Server** thường có trách nhiệm quản lý identity, authentication, token issuance, keys và các endpoint trong giao thức tương ứng. **Resource Server** chịu trách nhiệm nhận và xác thực access token nó chấp nhận, sau đó thi hành authorization đối với API và tài nguyên của chính nó.

Để kiểm đúng, cần phân biệt trách nhiệm:

| Nhiệm vụ | Thường thuộc | Điều integration test cần chứng minh |
|---|---|---|
| Người dùng nhập credentials, MFA, session login | IdP | Real login/OIDC flow test với IdP hoặc sandbox phù hợp |
| Token được ký bằng private key đúng | IdP | Token issuer contract, valid key, signing algorithm |
| Công bố JWKS public keys | IdP | HTTP JWKS endpoint, key IDs, rotation/cache |
| Access token có issuer/audience/scope phù hợp | IdP phát; resource server kiểm | Token validation đúng policy của API |
| Parse `Authorization: Bearer ...` | Resource server/security filter | Thiếu/sai token trả 401 đúng |
| Chữ ký, `exp`, `nbf`, issuer, audience | Resource server/decoder | Không chấp nhận token không hợp lệ |
| Mapping scope/role/claims → authorities | Resource server/app | Authorities đúng semantics |
| Tenant/row ownership | Ứng dụng | Tenant A không đọc/ghi tài nguyên tenant B |
| Chính sách chuyển trạng thái order | Domain service | Chỉ người có quyền và điều kiện business mới thành công |
| Ghi audit/outbox sau thao tác | Ứng dụng và hạ tầng | Transaction/commit/event đúng |
| Token revoke/logout thực tế | IdP; resource server tùy token model | Revocation/introspection/cache semantics được xác định |
| Gateway xác thực token | Gateway nếu cấu hình | App còn xác minh identity đến từ nguồn tin cậy hay không |

**Không được chuyển trách nhiệm phân quyền nghiệp vụ sang IdP chỉ vì token có claim `tenant_id` hoặc `roles`.** Token cung cấp thông tin danh tính/ủy quyền; ứng dụng phải quyết định liệu identity đó có được truy cập **resource cụ thể** tại thời điểm request hay không.

## 2. Chốt rõ loại ứng dụng đang kiểm thử

Một ứng dụng có thể đóng nhiều vai khác nhau:

1. **OAuth2/OIDC client (Relying Party)**: redirect người dùng đến IdP, nhận authorization code, đổi code lấy token, xác minh ID token, tạo session hoặc OAuth2AuthorizedClient.
2. **Resource Server**: nhận access token của caller và bảo vệ API bằng JWT validation hoặc opaque-token introspection.
3. **Machine-to-machine client**: lấy access token bằng client credentials, rồi gọi API khác.
4. **Gateway/BFF**: xác minh hoặc chuyển tiếp identity context, cookie/session và token.
5. **Một service vừa client vừa resource server**: nhận token từ caller và gọi downstream, có thể cần token exchange/propagation theo policy.

### 2.1. Cần test chức năng nào cho từng vai?

| Vai trò | Luồng cần kiểm | Không nên tự giả định |
|---|---|---|
| OIDC login client | Discovery, redirect/state/nonce, code exchange, callback, session | Test `jwt()` đơn giản đã kiểm login |
| JWT resource server | Bearer parsing, JWT verification, iss/aud/exp/nbf, authorities, 401/403 | IdP login UI cần cho mọi API test |
| Opaque token resource server | HTTPS introspection, active token, client auth, cache, outage | Có JWKS signature validation trên opaque token |
| Client credentials consumer | Token request, client auth, scopes, cache/expiry, retry | Token endpoint luôn sẵn và trả đúng format |
| Token forwarding service | Outbound propagation, audience, least privilege | Có thể gửi access token upstream tới mọi downstream |
| Gateway | Auth chain, mTLS/headers, principal propagation | App có thể tin `X-User-ID` của client bất kỳ |

Nếu đề bài đang kiểm **REST controller dùng Spring Security Resource Server**, tạo fake JWT trong Spring Security Test có ích cho quy tắc authorization. Nhưng để xác minh **IdP OAuth2 authorization code login**, phải có test của `oauth2Login()` hoặc đường redirect/token exchange/gateway thật theo mục tiêu.

## 3. Phân biệt Authentication và Authorization

**Authentication (AuthN)**: caller là ai và bằng chứng danh tính/token có đáng tin không? Ví dụ token có chữ ký đúng, issuer hợp lệ, chưa hết hạn.

**Authorization (AuthZ)**: caller đó được làm gì với tài nguyên cụ thể? Ví dụ user có scope `orders.read` nhưng chỉ được đọc order của tenant mình.

**Identity context**: dữ liệu về caller như `sub`, `iss`, `aud`, `scope`, `roles`, `tenant_id`. Chúng phải được xử lý theo hợp đồng claim đã xác định, không xem mọi string từ client là đúng.

```mermaid
flowchart TD
    R["GET /api/orders/{id}"] --> B{"Có Bearer token?"}
    B -- "Không" --> U401["401 UNAUTHORIZED"]
    B -- "Có" --> V{"Token hợp lệ?"}
    V -- "Không" --> U401
    V -- "Có" --> S{"Có scope orders.read?"}
    S -- "Không" --> U403["403 FORBIDDEN"]
    S -- "Có" --> O{"Order thuộc tenant/principal?"}
    O -- "Không" --> DENY["403 hoặc 404 theo privacy contract"]
    O -- "Có" --> OK["200 OK + response"]
```

Một token `orders.read` hợp lệ **không mặc định cho quyền đọc mọi order**. Object-level authorization cần kiểm từ dữ liệu thực hoặc một domain authorization adapter đủ đáng tin.

### 3.1. 401 khác 403

- **401 Unauthorized** thường dùng khi request không có credentials hợp lệ để được xác thực. Response có thể đi kèm `WWW-Authenticate: Bearer ...` theo RFC/implementation.
- **403 Forbidden** thường dùng khi caller đã được xác thực nhưng thiếu quyền cho operation/resource.

Một số API chủ động trả `404` khi resource của tenant khác không nên bị tiết lộ có tồn tại; đây là quyết định **privacy contract** cần được áp dụng nhất quán, không phải “luôn phải dùng 403”.

| Input | Tầng phát hiện | Status kỳ vọng phổ biến |
|---|---|---|
| Không có bearer token | Security entry point | 401 |
| Bearer token bị hỏng/chữ ký sai | Decoder/security filter | 401 |
| Token hết hạn | Token validator | 401 |
| Token issuer/audience không được chấp nhận | Token validator | 401 |
| Token hợp lệ nhưng thiếu scope | Access decision | 403 |
| User hợp lệ khác tenant | Application authorization | 403 hoặc 404 theo policy |
| Request authenticated nhưng JSON lỗi | Request binding | 400 nếu security đã qua |
| Token hợp lệ và đủ quyền | Controller/domain | 2xx hoặc business status phù hợp |

Không assert `is4xxClientError()` cho toàn bộ. Test phải quan sát **đúng điểm từ chối** và kiểm service/database không bị gọi/ghi sai.

## 4. OAuth 2.0, OIDC và các loại token không được trộn lẫn

OAuth 2.0 là khuôn khổ ủy quyền. OIDC bổ sung lớp authentication để client có thể xác minh danh tính người dùng theo quy trình phù hợp. Các token liên quan có mục đích khác nhau:

| Token | Mục đích | Có nên gửi đến Resource Server API? |
|---|---|---|
| **Access token** | Client gọi protected resource theo scope/audience | Có, nếu resource server chấp nhận nó |
| **ID token (OIDC)** | Relying Party xác minh authentication event/user identity | **Không** dùng làm API bearer token thay access token |
| **Refresh token** | Client lấy access token mới khi được phép | Không gửi trực tiếp đến API resource |
| **Session cookie** | Lưu phiên ở client/web app | Phụ thuộc loại ứng dụng, không phải OAuth bearer token |
| **Opaque access token** | Token không có JWT structure công khai | API thường introspect hoặc dùng cơ chế riêng |
| **JWT access token** | Token có các claims, được ký/kiểm theo profile | API xác minh đúng claim và signature |

JWT **không phải bắt buộc** của OAuth2. Access token có thể là opaque. ID token thường là JWT trong OIDC nhưng không có nghĩa mọi JWT nhận được đều là access token dành cho API.

### 4.1. Vì sao bài test cần chặn ID token dùng sai chỗ?

Một hệ thống có thể vô tình chỉ kiểm chữ ký và issuer, cho phép bất kỳ JWT do IdP ký đi vào API, kể cả ID token vốn có `aud` trỏ tới OIDC client thay vì resource server. Vì vậy kiểm **audience và token purpose/type/profile** theo contract là quan trọng. Một access token hợp lệ về chữ ký nhưng `aud` không chứa API này phải bị từ chối.

Đừng diễn giải claim `aud` theo một string cố định nếu IdP phát nhiều audiences trong array; chọn validation logic theo chuẩn/library và chính sách đã công bố.

## 5. JWT và JWKS: “ký đúng” là điều cần nhưng chưa đủ

JWT thường có dạng:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Ví dụ **minh họa cấu trúc JSON sau khi decode**, không phải bearer token sử dụng thật:

```json
{
  "header": {
    "alg": "RS256",
    "kid": "key-2026-12"
  },
  "payload": {
    "iss": "https://identity.example.test/realms/checkout",
    "sub": "user-123",
    "aud": ["checkout-api"],
    "exp": 1797200000,
    "nbf": 1797190000,
    "scope": "orders.read orders.write",
    "tenant_id": "tenant-A"
  }
}
```

Một resource server cần kiểm những thuộc tính nào?

- **Signature**: chữ ký hợp lệ với key đáng tin và thuật toán được phép.
- **Issuer (`iss`)**: chính xác IdP/realm/tenant được ứng dụng chấp nhận; tránh chỉ kiểm tên host gần giống.
- **Audience (`aud`)**: token được phát cho API/đối tượng chấp nhận cụ thể.
- **Expiration (`exp`)**: token còn hạn trong giới hạn clock skew cho phép.
- **Not before (`nbf`)**: token không được sử dụng trước thời điểm hợp lệ.
- **Token type/purpose**: đúng loại access token theo identity contract.
- **Subject (`sub`)** và các claims bắt buộc: định dạng, không rỗng, mối liên hệ tới principal nội bộ.
- **Scope/roles**: đúng mapping và không nâng quyền từ claim không tin cậy.
- **Key rotation**: có thể lấy key mới từ JWKS và không chấp nhận key không còn tin cậy ngoài policy.

Không chỉ assert rằng chuỗi có dấu chấm hoặc payload JSON parse được. Base64url decode **không xác minh chữ ký**. Không để code tự chọn `alg` tùy ý dựa vào header token mà không có allowlist; đặc biệt không chấp nhận `alg=none` trong một hệ thống yêu cầu signed JWT.

### 5.1. Các lỗi JWT phải có negative tests

| Lỗi | Kỳ vọng tại resource server |
|---|---|
| Signature giả/đổi một byte payload | 401, không vào business layer |
| Header `alg=none` | 401 khi policy yêu cầu signed token |
| Token ký bằng key của issuer khác | 401 |
| `iss` là môi trường/realm khác | 401 |
| `aud` trỏ tới service khác | 401 |
| `exp` ở quá khứ | 401 |
| `nbf` trong tương lai | 401 khi ngoài allowed skew |
| Token có scope đọc nhưng gọi endpoint ghi | 403 |
| Token được ký đúng nhưng thuộc tenant khác | 403/404 theo resource policy |
| JWKS URL không truy cập được ở thời điểm cần fetch | Hành vi theo client cache/error policy, không chấp nhận token chưa xác minh |
| Token hợp lệ nhưng thiếu claim bắt buộc của app | 401/403 hoặc contract khác được định nghĩa rõ |

**Lưu ý Spring Security:** tùy cấu hình, decoder mặc định có thể validate signature, timestamps và issuer nhưng **audience không phải lúc nào cũng được validate tự động chỉ vì JWT có claim `aud`**. Cần cấu hình audience validator phù hợp phiên bản Spring Security/Boot và viết test xác minh; đừng mặc định mọi property của framework đã bảo vệ toàn bộ contract.

## 6. JWKS: ranh giới tin cậy ở endpoint public keys

JSON Web Key Set (JWKS) công bố public keys để resource server kiểm JWT đã ký. Key set có thể có nhiều `kid` cho key rotation. Resource server thường cache JWKS và refresh theo behavior của decoder/library.

```mermaid
sequenceDiagram
    participant C as API Client
    participant A as Resource Server
    participant D as JWT Decoder / JWKS Cache
    participant I as Identity Provider
    C->>A: Authorization: Bearer JWT (kid=k2)
    A->>D: Validate signature, iss, aud, time
    D->>I: GET JWKS khi cần / cache miss
    I-->>D: Public keys k1, k2
    D-->>A: Token trusted hoặc rejected
    A-->>C: 2xx hoặc 401/403
```

### 6.1. Kiểm gì ở boundary ứng dụng ↔ JWKS?

1. Ứng dụng gọi đúng JWKS endpoint **đã được cấu hình tin cậy**, không lấy URL từ token tùy tiện.
2. Token có `kid` hợp lệ tương ứng với public key và thuật toán được phép.
3. Khi rotation thêm key mới, resource server cập nhật key set theo cache refresh policy.
4. Khi JWKS tạm unavailable, ứng dụng không chấp nhận chữ ký **chưa hề được kiểm**.
5. Khi key cũ được loại, token được xử lý theo rotation overlap và cache policy.
6. Không log private keys, access tokens hoặc `Authorization` header.
7. Không dùng `kid` làm chỉ đường file hay truy vấn SQL tùy ý; nó là dữ liệu không tin cậy từ token header.

### 6.2. Cách chia test JWKS

- **Unit authorization test**: bypass signature bằng test security context, không cần JWKS.
- **JWT decoder test**: ký token bằng private key test, cung cấp JWKS public key qua HTTP stub, kiểm signature/issuer/audience/timestamps.
- **IdP compatibility test**: lấy token thật từ IdP container/sandbox, gọi API và kiểm JWT decoder.
- **Deployment smoke**: kiểm TLS/DNS/proxy/network/cache trong môi trường chạy thật.

Một test dùng `jwt()` request post-processor **không chứng minh JWKS endpoint đã được gọi** hoặc signature được verify; đây là điều phải nêu rõ khi báo cáo kết quả.

## 7. Opaque token và token introspection là đường tích hợp khác

Nếu IdP phát opaque access token, Resource Server có thể gọi introspection endpoint theo RFC 7662 (hoặc cơ chế tương thích) để biết token còn active hay không. Trong mô hình này, IdP có thể trở thành **dependency ở runtime** cho một số request/token cache miss.

```mermaid
flowchart LR
    C["Bearer opaque-token"] --> A["API Resource Server"]
    A --> INT["OpaqueTokenIntrospector"]
    INT --> IDP["IdP introspection endpoint"]
    IDP -->|active/scopes/sub| INT
    INT --> A
    A --> AUTHZ["Policy + tenant access"]
```

Ma trận test khác JWT:

| Trường hợp | JWT với JWKS | Opaque token introspection |
|---|---|---|
| Token hợp lệ | Verify chữ ký local bằng key cache | IdP trả `active=true` và thông tin phù hợp |
| Token revoked | JWT thường khó thu hồi tức thời nếu không có cơ chế bổ sung | Introspection có thể phản ánh `active=false` theo cache policy |
| IdP offline | Token với key cached có thể còn verify được | Introspection call có thể thất bại nếu không có cache |
| Key rotation | JWKS rotation | Không nhất thiết liên quan token dạng opaque |
| Client authentication đến IdP | Thường JWKS là endpoint public | Introspection thường yêu cầu client credentials hợp lệ |

Không dùng `JWTDecoder` giả để kiểm opaque token mà sau đó tuyên bố đã kiểm revocation/introspection. Trong test thật, stub `active=true`, `active=false`, endpoint timeout, 5xx, sai client credentials, invalid response và caching behavior.

## 8. Ranh giới xác thực khác ranh giới cấp quyền trong service

Ví dụ API:

```http
GET /api/v1/orders/920b005d-1d22-43c7-b457-ea4983bb5610
Authorization: Bearer <access-token>
Accept: application/json
```

Token mang:

```json
{
  "sub": "user-A",
  "tenant_id": "tenant-A",
  "scope": "orders.read"
}
```

Database row có `tenant_id = tenant-B`. JWT có thể hoàn toàn hợp lệ về chữ ký và quyền đọc cơ bản. Nhưng quyết định cuối phải là:

- Principal thuộc tenant nào?
- Người đó có quyền đọc đơn hàng cụ thể không?
- Order có bị ẩn theo chính sách bảo mật không?
- Có object-level permission hoặc relationship-based rule nào khác không?

**Object-level authorization phải được kiểm trên dữ liệu thực hoặc authorization service adapter đủ trung thực**. Không thể suy ra nó từ một IdP login test thành công.

### 8.1. Tenant ID lấy từ đâu?

Các nguồn có thể là:

- Claim sau khi JWT **đã được validate**.
- Membership/permission trong PostgreSQL.
- Service IAM/policy engine được gọi qua adapter tin cậy.
- Route tenant ID dùng làm **đầu vào kiểm tra**, không tự nó cấp quyền.

Không tin `X-Tenant-ID` do client tùy ý gửi chỉ vì tên header có chữ “tenant”. Một test phải chủ động gửi token tenant A, path/query/header cố ý yêu cầu tenant B và assert từ chối ở authorization boundary.

## 9. Ma trận chọn tầng test để tránh khởi tạo IdP cho mọi case

| Mục tiêu | Mock principal / `jwt()` | Stub JWKS/IdP HTTP | IdP container thật | IdP sandbox/deployment |
|---|---|---|---|---|
| Controller validation sau AuthN | Phù hợp | Không bắt buộc | Không cần mỗi case | Không cần |
| `@PreAuthorize` và scope mapping | Phù hợp nếu setup đúng converter | Có thể | Có thể | Chỉ smoke |
| JWT signature, issuer, audience | **Không** | Phù hợp với token test ký thật | Phù hợp | Cần khi cấu hình production-like |
| JWKS HTTP error/rotation | Không | **Phù hợp nhất để fault injection** | Có thể | Không nên phá sandbox chung |
| OIDC discovery/code exchange | Không | Stub HTTP phù hợp cho client contract | Phù hợp cho happy path | Smoke end-to-end |
| IdP login UI/MFA/consent | Không | Không mô phỏng UI/security semantics đầy đủ | Phù hợp trong giới hạn local IdP | Phù hợp sandbox |
| Opaque token introspection | Không | Stub introspection HTTP | Phù hợp | Smoke service integration |
| Tenant/order authorization | Phù hợp cho policy unit | Không thay thế DB | IdP không thay thế DB | Không cần mỗi row test |
| DB commit/audit/outbox | Không | Không | Kết hợp PostgreSQL Testcontainers | Chỉ deploy smoke |
| TLS/mTLS/proxy/redirect URIs | Không | Chỉ test configuration mức HTTP stub | Một phần | Quan trọng cho deployment smoke |
| Claim formats/role mappers đặc thù IdP | Claim fixtures được thiết kế rõ | Một phần | **Phù hợp** | Smoke trước phát hành |

**Bài học:** mỗi lớp test có một tuyên bố kết quả giới hạn. `@WithMockUser` có thể chứng minh authorization method nhưng không chứng minh bearer token được xác minh. IdP container có thể chứng minh phát hành token đúng cho realm thử nghiệm nhưng không tự chứng minh tenant isolation của các orders trong database.

## 10. Một chiến lược contract theo lớp

```mermaid
flowchart TD
    A["Unit: business/authorization policy"] --> B["Spring Security slice: filter, method rules"]
    B --> C["JWT/JWKS or introspection contract tests"]
    C --> D["IdP container: real token issuance + API"]
    D --> E["API + PostgreSQL: tenant/resource side effects"]
    E --> F["Deployment smoke: TLS/gateway/real IdP config"]
```

Đây **không** phải yêu cầu mọi feature chạy đủ 6 tầng. Một số tầng kiểm nhiều loại rủi ro khác nhau:

- **Nhanh và nhiều ca:** test policy, permission matrix, controller validation.
- **Vừa phải:** kiểm HTTP bearer authentication với Spring Security filter chain thật.
- **Hợp đồng bên ngoài:** JWKS/introspection/IdP HTTP contract, token formats, errors.
- **Độ trung thực hệ thống:** JWT thật → API → service → DB, side effects.
- **Triển khai:** DNS/TLS, IdP hostname, callback URI, proxy headers, clock skew và secrets provisioning.

Mỗi bug đã gặp nên được đưa vào **tầng hẹp nhất có khả năng bắt lại lỗi đó**, không nhất thiết dựng cả Keycloak cho một field validation.

## 11. Spring Security Resource Server và phạm vi xác thực của ứng dụng

Ví dụ ứng dụng Spring Boot 3.x/Spring Security 6.x nhận JWT access token:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.test/realms/checkout
          jwk-set-uri: https://identity.example.test/realms/checkout/protocol/openid-connect/certs
```

Đây là URL minh họa. Trong các phiên bản hỗ trợ, cấu hình đồng thời `issuer-uri` và `jwk-set-uri` có thể tránh phụ thuộc discovery trong giai đoạn khởi tạo và vẫn kiểm issuer, nhưng phải xác nhận behavior thực tế theo version. Không trỏ test negative tới production IdP.

```java
@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
            .sessionManagement(session -> session
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

Mẫu trên dành cho API bearer stateless. Không tự động tắt CSRF nếu ứng dụng có browser cookies/session hoặc thêm routes xác thực theo cookie. `@EnableMethodSecurity` giúp `@PreAuthorize` hoạt động trong proxy tương ứng.

### 11.1. Audience validator không phải mặc nhiên đã có

Spring Security có thể tự kiểm signature, timestamps và issuer theo cấu hình; nhưng **audience theo tên API cụ thể cần xác minh bằng cấu hình/test**, không giả định mọi major version kiểm sẵn.

Ví dụ dùng NimbusJwtDecoder:

```java
@Bean
JwtDecoder jwtDecoder(
        String jwksUri,
        String expectedIssuer) {

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withJwkSetUri(jwksUri)
            .jwsAlgorithm(SignatureAlgorithm.RS256)
            .build();

    OAuth2TokenValidator<Jwt> standard =
        JwtValidators.createDefaultWithIssuer(
            expectedIssuer
        );

    OAuth2TokenValidator<Jwt> audience = token -> {
        if (token.getAudience().contains("checkout-api")) {
            return OAuth2TokenValidatorResult.success();
        }

        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error(
                "invalid_token",
                "Audience not accepted",
                null
            )
        );
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            standard, audience
        )
    );
    return decoder;
}
```

`jwksUri` và `expectedIssuer` ở đây là các tham số được application configuration cấp, **không tự nhiên có Bean String** trong một dự án thực. Có thể dùng một configuration-properties bean với validation; trước khi dùng snippet cần bổ sung wiring/constructor và imports tương ứng. Khi IdP cho phép nhiều issuer/audiences hoặc thuật toán khác, phải xây policy allowlist đúng hợp đồng.

### 11.2. Scope/role claim phải được map đúng

Spring Security thường chuyển `scope` hoặc `scp` thành authorities tiền tố `SCOPE_` theo converter mặc định tương ứng. Nhưng claim `roles`, `realm_access.roles` hoặc group claims là IdP-specific, không mặc định trở thành mọi `ROLE_*` mà code mong đợi. Nếu app cần map realm/client roles, hãy có `JwtAuthenticationConverter` riêng và test chính converter đó.

## 12. Khi nào dùng `@WithMockUser` và `jwt()` trong MockMvc?

`@WithMockUser` giúp tạo principal giả cho những ca đang kiểm **authorization** chứ không kiểm token:

```java
@Test
@WithMockUser(
    username = "user-A",
    authorities = { "SCOPE_orders.read" }
)
void userWithReadScopeCanReachEndpoint() {
    // Assert qua MockMvc ở controller có method security thật.
}
```

Nhưng `@WithMockUser` không tạo access token, không kiểm signature/issuer/audience/JWKS và thường cung cấp `UsernamePasswordAuthenticationToken` thay vì `JwtAuthenticationToken`. Controller cần `@AuthenticationPrincipal Jwt` nên dùng `jwt()` sẽ sát principal type hơn.

```java
mvc.perform(get("/api/v1/orders/{id}", orderId)
        .with(jwt()
            .jwt(token -> token
                .subject("user-A")
                .claim("tenant_id", "tenant-A")
                .claim("scope", "orders.read")
            )
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_orders.read"
                )
            )
        )
    )
    .andExpect(status().isOk());
```

**Ranh giới kết luận:** `jwt()` tạo authentication test context. Nó không gửi một signed Bearer JWT qua decoder/JWKS; khi tự cấp authorities như trên, nó cũng không kiểm production claim-to-authority converter. Muốn kiểm converter, test converter tường minh hoặc gửi signed JWT thật qua HTTP Authorization header.

| Mục tiêu | `@WithMockUser`/`jwt()` đủ? | Test cần thêm |
|---|---|---|
| Controller authorization sau AuthN | Có, nếu filters/method security bật | Không bắt buộc IdP |
| JWT signature sai | Không | Signed JWT + decoder thật |
| Issuer/audience/expiry sai | Không | JWT validators + negative cases |
| JWKS cache/rotation | Không | JWKS HTTP stub |
| IdP role mapper | Chỉ nếu cung cấp claims thật và test converter | IdP container cho production mapper |
| Tenant/order row access | Có thể dùng `jwt()` | Database thật khi kiểm row-level |
| OIDC login redirect + code exchange | Không | OAuth2 client + IdP endpoints |

## 13. Coarse permission khác object-level authorization

Một controller có thể dùng scope để bảo vệ endpoint:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrderController {

    private final OrderQueryService service;

    OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    OrderResponse getOrder(
            @PathVariable UUID id,
            @AuthenticationPrincipal Jwt jwt) {

        return service.findVisibleOrder(
            id,
            jwt.getSubject(),
            jwt.getClaimAsString("tenant_id")
        );
    }
}
```

Nhưng `orders.read` chỉ là quyền coarse-grained. Service phải kiểm user có quyền đối với **order cụ thể**:

```java
@Service
class OrderQueryService {

    private final OrderRepository orders;
    private final TenantMembershipService membership;

    OrderQueryService(
            OrderRepository orders,
            TenantMembershipService membership) {
        this.orders = orders;
        this.membership = membership;
    }

    @Transactional(readOnly = true)
    OrderResponse findVisibleOrder(
            UUID id, String subject, String tenantId) {

        if (tenantId == null
                || !membership.isActiveMember(
                    subject, tenantId
                )) {
            throw new AccessDeniedException(
                "Tenant access denied"
            );
        }

        OrderEntity entity =
            orders.findByIdAndTenantId(id, tenantId)
                .orElseThrow(() ->
                    new OrderNotFoundException(id)
                );

        return OrderResponse.from(entity);
    }
}
```

Các types/methods `OrderRepository.findByIdAndTenantId`, `TenantMembershipService` và `OrderResponse.from` là giả định của domain. Query theo tenant hạn chế rủi ro IDOR/BOLA; kiểm current membership giúp không chỉ tin vào claim stale nếu business contract cần phản ánh việc revoke quyền. Nếu service còn được gọi qua queue/gRPC, cũng cần một identity/authorization boundary phù hợp, tránh bypass policy qua entry point khác.

Một số API trả `404` thay vì `403` cho order của tenant khác để tránh xác nhận resource có tồn tại; đó là privacy contract phải thống nhất. Test không tự mặc định một status duy nhất cho tất cả hệ thống.

## 14. `@WebMvcTest` cho 401 và 403 nhưng không tuyên bố đã kiểm JWT signature

Ví dụ test slice với controller thật, method security và service mock:

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet
    .request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet
    .request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet
    .result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = OrderController.class)
@Import({
    OrderControllerSecurityTest.MockDependencies.class,
    ApiSecurityConfiguration.class
})
class OrderControllerSecurityTest {

    @Autowired MockMvc mvc;
    @Autowired OrderQueryService service;

    @BeforeEach
    void resetService() {
        Mockito.reset(service);
    }

    @Test
    void noCredentialsReturns401() throws Exception {
        mvc.perform(get("/api/v1/orders/{id}",
                UUID.randomUUID()))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(service);
    }

    @Test
    void noReadScopeReturns403() throws Exception {
        mvc.perform(get("/api/v1/orders/{id}",
                    UUID.randomUUID())
                .with(jwt()
                    .jwt(token -> token
                        .subject("user-A")
                        .claim("tenant_id", "tenant-A")
                    )
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_orders.write"
                        )
                    )
                )
            )
            .andExpect(status().isForbidden());

        verifyNoInteractions(service);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class MockDependencies {
        @Bean
        OrderQueryService orderQueryService() {
            return Mockito.mock(OrderQueryService.class);
        }
    }
}
```

Đoạn minh họa cần tách files, thêm imports/dependencies và security configuration thực. `@EnableMethodSecurity` phải hoạt động, filter chain phải được nạp. Một vài setup cần mock `JwtDecoder` bean để Spring Security context khởi tạo, nhưng test này **không sử dụng decoder để xác minh chữ ký**. Không suy từ HTTP status rằng mọi JWT rules đã được kiểm.

## 15. Kiểm JWT signature/issuer/audience bằng JWKS HTTP stub

Dùng test-only RSA key để ký access token, HTTP stub trả public key trong JWKS, và gửi `Authorization: Bearer ...` thật tới Spring Security filter chain:

```mermaid
sequenceDiagram
    participant T as JUnit
    participant W as JWKS Stub
    participant F as Bearer Filter
    participant D as JwtDecoder
    participant C as Controller
    T->>T: Generate RSA key and sign JWT
    T->>W: Expose public JWKS
    T->>F: Bearer signed JWT
    F->>D: Validate signature/iss/aud/exp
    D->>W: Fetch JWKS nếu cache miss
    W-->>D: Trusted public keys
    D-->>F: Authentication hoặc lỗi
    F->>C: Authorized request
    C-->>T: Response
```

### 15.1. Sinh key và ký token với Nimbus

```java
RSAKey testKey = new RSAKeyGenerator(2048)
    .keyID("it-key-1")
    .generate();

String jwksJson =
    new JWKSet(testKey.toPublicJWK()).toString();

String issuer = idp.baseUrl() + "/issuer";

SignedJWT signed = new SignedJWT(
    new JWSHeader.Builder(JWSAlgorithm.RS256)
        .keyID(testKey.getKeyID())
        .type(JOSEObjectType.JWT)
        .build(),
    new JWTClaimsSet.Builder()
        .issuer(issuer)
        .subject("user-A")
        .audience("checkout-api")
        .issueTime(new Date())
        .notBeforeTime(
            Date.from(Instant.now().minusSeconds(5))
        )
        .expirationTime(
            Date.from(Instant.now().plusSeconds(300))
        )
        .claim("scope", "orders.read")
        .claim("tenant_id", "tenant-A")
        .build()
);

signed.sign(
    new RSASSASigner(testKey.toPrivateKey())
);

String token = signed.serialize();
```

`idp` giả định là WireMock/MockWebServer đã chạy trên **dynamic port** và trả `jwksJson` qua endpoint `/jwks`; issuer token phải trùng validator. Không dùng private key production trong test. Các imports/packages của Nimbus/JWT trong project cần tương thích với version.

### 15.2. Cấp endpoint bằng Spring TestContext

```java
@DynamicPropertySource
static void idpProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.security.oauth2.resourceserver.jwt.issuer-uri",
        () -> idp.baseUrl() + "/issuer"
    );
    registry.add(
        "spring.security.oauth2.resourceserver.jwt.jwk-set-uri",
        () -> idp.baseUrl() + "/jwks"
    );
}
```

Với `@SpringBootTest(webEnvironment=MOCK)`, `@AutoConfigureMockMvc` và cấu hình decoder thật:

```java
mvc.perform(get("/api/v1/orders/{id}", orderId)
        .header("Authorization", "Bearer " + token)
        .accept(MediaType.APPLICATION_JSON)
    )
    .andExpect(status().isOk());
```

Kết quả `200` chỉ khi token hợp lệ, scope/tenant phù hợp và fixture order tồn tại. **Khác với `jwt()`**: request này đi qua BearerTokenAuthenticationFilter/decoder và có thể kiểm chữ ký, issuer/audience nếu validator thực sự bật.

### 15.3. Ma trận negative test JWKS

| Biến thể token/IdP | Expected |
|---|---|
| RSA signature đúng, issuer/audience/time đúng | Qua authentication |
| Chữ ký được tạo bằng private key khác | 401 |
| Token payload đổi sau khi ký | 401 |
| `kid` không khớp public keys | 401 sau policy refresh/reject |
| `iss` của realm khác | 401 |
| `aud` không chứa API này | 401 nếu audience validator đã cấu hình |
| `exp` trong quá khứ | 401 |
| `nbf` quá xa trong tương lai | 401 |
| Không được phép dùng thuật toán trong JWT header | 401 |
| Scope không đủ nhưng token hợp lệ | 403 |
| JWKS không sẵn tại cache miss | Fail closed, không cấp quyền khi chưa verify |
| JWKS có key cũ và key mới | Xử lý theo rotation overlap policy |

Decoder thường **cache JWKS**; test không được đòi HTTP GET trên mỗi request. Khi muốn kiểm rotation, tạo điều kiện refresh/decoder lifecycle được kiểm soát thay vì ngủ cố định. Nếu dùng một stub static trong test class và đóng nó trước khi cached Spring context hết vòng đời, test class sau có thể lỗi; cần đồng bộ lifecycle.

## 16. Kiểm IdP container/sandbox để xác nhận provider contract

JWKS stub kiểm cryptographic/HTTP validation rules hiệu quả, nhưng không chứng minh một IdP cụ thể đã **phát token đúng claim mapper, scopes và audience**. Với hệ thống dùng Keycloak hay một hosted IdP, test provider thật hoặc test container có thể bổ sung:

- OIDC discovery endpoints và issuer string đúng.
- Client registration, client credentials grant khi app dùng M2M.
- Role/scope/audience mapper phát claims đúng schema.
- Key ID/JWKS và token ký hợp lệ.
- Refresh/revocation/introspection semantics theo IdP cụ thể.
- Authorization code + PKCE nếu ứng dụng thực sự có login browser client.

IdP container có thể import realm/users/clients test và cấp access token thực qua endpoint đã sẵn. Cần pin image/version và cấp ports động; test đợi readiness trước khi lấy token. **Đừng đưa admin credentials, production secret, signing key production hoặc người dùng thật vào fixture.**

### 16.1. Giới hạn IdP container

Container riêng vẫn không mô phỏng đầy đủ federation, MFA, conditional access, tenant policies, certificates hoặc redirect security của hosted IdP production. Nếu điều đó quan trọng, bổ sung sandbox/deployment smoke phù hợp. IdP sandbox bên ngoài CI có thể có quota/bảo trì/thay đổi cấu hình; không kéo tất cả unit tests phụ thuộc service external này.

## 17. Khi ứng dụng là OIDC Login Client: kiểm một luồng khác

`jwt()`/resource-server decoder không kiểm được OIDC authorization code flow. Một web app dùng `oauth2Login()` có thể làm:

```mermaid
sequenceDiagram
    participant B as Browser
    participant APP as OAuth2 Client
    participant IDP as OIDC Provider
    B->>APP: GET /protected
    APP-->>B: Redirect authorize + state/PKCE/nonce
    B->>IDP: User login
    IDP-->>B: Redirect callback with code/state
    B->>APP: Callback
    APP->>IDP: Exchange code + verifier/client auth
    IDP-->>APP: Tokens
    APP->>APP: Verify ID token + build session
    APP-->>B: Session cookie + redirect
```

Các test quan trọng:

- `state` được dùng đúng để ngăn authorization response CSRF.
- `nonce` được kiểm theo OIDC flow phù hợp để chống ID token replay.
- PKCE verifier/challenge theo client policy, không chỉ tồn tại một string.
- Redirect URI không bị open redirect và trùng registration.
- Code được exchange đúng, lỗi callback được xử lý an toàn.
- ID token issuer/audience/exp/signature/nonce hợp lệ.
- Session cookie và logout behavior phù hợp.
- Hosted IdP/gateway ảnh hưởng TLS, proxy headers, callback URL theo deployment config.

Spring Security Test có `oauth2Login()` để giả authenticated OAuth2/OIDC principal tại tầng controller; nó **không thực hiện trình duyệt redirect, PKCE, code exchange hoặc IdP MFA**. Muốn kiểm các bước đó cần HTTP stub/provider container và một số deployment tests.

**Phân biệt bắt buộc:** ID token dùng cho OIDC Relying Party; API resource server thường yêu cầu **access token** có đúng audience. Không lấy ID token thành Bearer token gửi API chỉ vì cả hai là JWT.

## 18. Opaque token introspection: kiểm dependency lúc runtime

Nếu IdP phát opaque token, resource server có thể dùng introspection endpoint để biết token active, scope và identity context:

```json
{
  "active": true,
  "sub": "user-A",
  "client_id": "checkout-web",
  "scope": "orders.read orders.write",
  "aud": "checkout-api",
  "iss": "https://identity.example.test/realms/checkout",
  "exp": 1797200000
}
```

Đây là phản hồi minh họa; mỗi IdP có thể phát các claims khác nhau hoặc thiếu một số trường tùy contract.

| Tình huống | Introspection response/stub | Kỳ vọng resource server |
|---|---|---|
| Token active | `active=true`, scopes hợp lệ | Authenticated; tiếp tục policy |
| Token revoked/invalid | `active=false` | 401 |
| Token không có scope đọc | `active=true`, thiếu `orders.read` | 403 với endpoint đọc |
| Token active nhưng audience khác | `aud` không phù hợp | Từ chối nếu policy kiểm aud |
| Endpoint timeout | Không có phản hồi đúng deadline | Không cấp quyền cho token chưa xác minh |
| Sai client credentials | IdP từ chối introspection | Không bypass authentication |
| IdP HTTP 5xx | Dependency thất bại | Fail closed/error policy rõ; không giả active |
| Response JSON sai schema | Không parse được contract | Từ chối an toàn, log diagnostic |
| Revoke trong lúc cache còn active | Cached introspection | Revocation latency đúng policy |

### 18.1. Introspection client credentials là bí mật

Introspection thường yêu cầu resource server tự xác thực với IdP. Test nên dùng client ID/secret **riêng cho môi trường kiểm thử**, không ghi chúng vào test report hoặc xuất qua logs. Khi HTTP stub, xác minh request đúng method, endpoint, authentication và body encoding theo contract; nếu dùng IdP container/sandbox, kiểm quyền của client introspection được cấp chính xác.

### 18.2. Token cache và revoke

Không được khẳng định revocation hiệu lực tức thời nếu resource server cache `active=true` một thời gian. Cần xác định TTL cache, yêu cầu an toàn và outage policy. Với nghiệp vụ nhạy cảm, có thể cần cơ chế token revocation nhanh hơn hoặc kiểm quyền từ nguồn hiện hành. Test phải bao gồm trường hợp cache hit trước revoke và sau thời điểm policy bắt buộc refresh, không chỉ một request vào stub trả `active=false`.

## 19. Test object-level authorization trên PostgreSQL thật

JWT có scope hợp lệ vẫn có thể lộ dữ liệu nếu code tìm order chỉ theo ID:

```java
// Sai nếu không có authorization ở nơi khác:
return orderRepository.findById(orderId).orElseThrow();
```

Một integration test đa tenant nên có:

- User A thuộc tenant A.
- User B thuộc tenant B.
- Order A gắn tenant A, order B gắn tenant B.
- User A có `orders.read` nhưng không được đọc order B.
- User A không có `orders.write` thì không thể sửa order A.
- Gọi order không tồn tại dùng 404; order thuộc tenant khác dùng 403/404 theo privacy contract.
- Khi request bị từ chối, database không có side effect thay đổi.

### 19.1. Kết hợp Spring TestContext, MockMvc và Testcontainers

Ví dụ khung:

```java
@Testcontainers
@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
class TenantAuthorizationPostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("authz_it");

    @DynamicPropertySource
    static void databaseProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url", db::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", db::getUsername
        );
        registry.add(
            "spring.datasource.password", db::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    // Fixture: tạo tenants/users/membership/orders đã commit,
    // mỗi test có UUID riêng để không va chạm trong CI.
}
```

Cần application root, Flyway/Liquibase migration, JDBC driver, Spring Security và domain schema phù hợp. `@Container static` có lifecycle theo JUnit class trong khi Spring TestContext cache có thể sống lâu hơn; tránh reuse cached datasource trỏ tới container đã dừng.

### 19.2. Test user A đọc order B

```java
UUID orderB = seedCommittedOrder("tenant-B");

mvc.perform(get("/api/v1/orders/{id}", orderB)
        .with(jwt()
            .jwt(token -> token
                .subject("user-A")
                .claim("tenant_id", "tenant-A")
            )
            .authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_orders.read"
                )
            )
        )
    )
    .andExpect(status().isNotFound());
```

Kỳ vọng `404` chỉ đúng nếu ứng dụng chủ động ẩn resource khác tenant; nơi khác có thể chọn 403. `seedCommittedOrder` là fixture helper giả định phải ghi/commit PostgreSQL thật, không phải Mockito stub.

Test này **cố ý dùng `jwt()`** để tập trung quyền trên row + SQL; nó không chứng minh chữ ký. Một test JWT/JWKS khác xác minh authentication; một smoke test kết hợp signed bearer với DB cũng nên tồn tại để bảo vệ wiring giữa hai lớp.

### 19.3. Test chống BOLA/IDOR cần kiểm cả đường ghi

Đọc sai dữ liệu là lộ thông tin; ghi sai tài nguyên còn làm hỏng state:

```text
PATCH /api/v1/orders/<order-B-id>/cancel
Bearer JWT subject=user-A, tenant=tenant-A,
scope=orders.write
```

Cần assert status từ chối, **row order B vẫn giữ state cũ** khi query committed DB và không có outbox/event unauthorized. Nếu service ghi audit cho attempt bị từ chối, phải phân biệt audit security event hợp lệ với business mutation trái phép; test theo contract đã xác định.

## 20. 401/403 không đủ nếu đã có side effect ngoài DB

Một API có thể xác thực sai thứ tự: gọi payment provider hoặc ghi outbox trước khi kiểm tenant permission. Khi request trả 403 nhưng đã phát event thì đó vẫn là lỗi bảo mật.

```mermaid
sequenceDiagram
    participant C as Unauthorized Client
    participant API as API / Security
    participant S as OrderService
    participant DB as PostgreSQL
    participant MQ as Broker
    C->>API: POST /orders/{id}/pay
    API->>S: Kiểm quyền trước side effect
    S->>DB: Đọc order/membership
    DB-->>S: Tenant mismatch
    S-->>API: Access denied
    API-->>C: 403/404
    Note over MQ: Không phát payment event trái quyền
```

Một bài integration test nên chứng minh:

1. Filter/authorization không cho code nghiệp vụ chạy khi thiếu credentials/scope.
2. Object-level authorization được kiểm trước nghiệp vụ có side effect.
3. Không có committed order/payment mutation khi user sai tenant.
4. Không có outbox row/event liên quan tới hành động bị từ chối, trừ những audit events hợp lệ theo contract.
5. Nếu database transaction rollback, không kết luận các HTTP/broker side effects đã tự rollback; phải kiểm riêng.

`@Transactional` đặt trên JUnit test method thường rollback test-managed transaction, có thể che việc production service thực sự commit. Khi mục tiêu là **committed-state assertion**, không dùng cách đó để suy luận commit; gọi public Spring service, đợi transaction hoàn tất rồi đọc từ transaction/connection phù hợp.

## 21. Token lifecycle: refresh, logout, revoke và key rotation

Nhiều regression xuất hiện không phải ở request đầu tiên mà ở **thay đổi trạng thái sau đó**:

- Access token hết hạn trong khi client vẫn cố gọi API.
- Refresh token bị revoke nhưng client tiếp tục dùng.
- User bị loại khỏi tenant; JWT cũ vẫn có `tenant_id` trong thời gian còn hiệu lực.
- IdP rotate signing key; resource server cache JWKS cũ.
- Logout xóa app session nhưng access token JWT vẫn còn hiệu lực cho đến khi hết hạn nếu không có revocation bổ sung.
- Client credentials bị rotate; M2M token request cần key/secret mới.
- Clock skew làm `nbf`/`exp` khác giữa IdP và API.

### 21.1. Những mốc mà test nên phân biệt

| Mốc | Cần kiểm gì? |
|---|---|
| Token issuance | Issuer/audience/scope/claim mapper đúng |
| Token validation | Signature, time, purpose và policy đúng |
| Near expiration | Allowed clock skew theo cấu hình |
| Token expiry | API từ chối 401 |
| Refresh | Client dùng đúng grant, secret/session policy |
| Revocation | Latency/caching theo token model |
| JWKS rotation | Key mới được nhận đúng, key cũ hết tin theo policy |
| Membership revoked | Quyền object-level phản ánh theo chính sách nhất quán |
| Logout | App session, IdP session, access token không bị đánh đồng |
| Key/secret rotation | Các phiên bản app đồng thời hoạt động trong overlap |

Không mặc định `JWT` có revocation tức thời chỉ vì IdP cho phép logout. Tương tự, một test ký JWT mới bằng private key thử nghiệm không kiểm được user federation/MFA của provider thật.

### 21.2. Test time không chỉ là `Thread.sleep`

Khi test JWT expiration, tạo token có `exp` tương đối với clock có kiểm soát hoặc đã ở quá khứ; với key rotation/JWKS cache, dùng decoder/cache lifecycle test được cấu hình rõ thay vì ngủ vài giây. Khi kiểm browser session, có thể cần fake clock ở logic ứng dụng nhưng IdP thật và Redis expiry vẫn chạy theo thời gian hệ thống của chúng.

## 22. Security test fixtures và CI song song

Test authentication/authorization có nhiều loại tài nguyên phải cô lập:

| Resource | Fixture phù hợp | Rủi ro nếu dùng chung |
|---|---|---|
| JWT signing key test | Key mới theo class/run khi cần | Cache JWKS/key overlap giữa tests |
| JWT `sub` | Test user ID không có PII | Principal collision |
| Tenant/membership | Tenant ID riêng theo invocation | Sai authorization do row dùng chung |
| Order/external reference | UUID hoặc key unique | IDOR test đọc nhầm row |
| OIDC client/redirect URI | Client test riêng theo suite | Config/secret đổi làm test khác fail |
| IdP realm/users | Realm/import/container riêng theo risk | Global role/scope changes |
| JWKS HTTP stub port | Dynamic port | Worker khác bind cùng port |
| Access/refresh token | Không log; scope cho scenario | Leakage hoặc reuse ngoài test |
| Redis introspection cache | Namespace/container test | Revocation test đọc cache cũ |
| Outbox/event ID | UUID mới per logical event | Consumer nhận event khác |
| Database cleanup | Xóa theo owner | Xóa nhầm tenant/order worker khác |

### 22.1. Key và token rác phải được thu hồi

- Với mock/signed JWT test, token có TTL ngắn và không dùng production secrets.
- Với IdP container, hủy container/test realm theo lifecycle.
- Với IdP sandbox, dùng test accounts/clients có owner, retention và cleanup policy được cho phép; không xóa global realm của người khác.
- Với database, dùng transaction rollback khi test chỉ kiểm query/SQL boundary, nhưng với committed-state test cần cleanup theo ID đã sở hữu.
- Với Redis token cache hoặc revoke state, dọn namespace riêng, không `FLUSHDB` ở Redis shared.
- Không log raw Bearer token, OIDC authorization code, refresh token, client secret hoặc key riêng.
- Khi fail, log status/issuer hash/correlation ID và non-sensitive claim names thay vì dump credentials.

### 22.2. Tránh sửa cấu hình global IdP trong từng test method

Nếu nhiều CI workers cùng sử dụng một IdP sandbox và mỗi test sửa client scopes/audience mappers, các bài test có thể ảnh hưởng lẫn nhau. Với các kịch bản destructive/rotation, dùng IdP container/realm riêng hoặc serialize có kiểm soát; các smoke tests trên IdP sandbox phải ưu tiên read-only hoặc test-owned clients.

## 23. Khi nào kiểm JWT thông qua gateway thay vì trực tiếp API?

Trong thực tế có thể có API gateway kiểm token rồi gửi identity headers tới backend. Câu hỏi security boundary:

- Gateway có loại bỏ những headers do caller tùy ý gửi trùng với identity headers không?
- Backend có xác minh nguồn kết nối (mTLS/network trust) trước khi tin forwarded identity?
- Backend còn cần kiểm audience/permission không, và ở tầng nào?
- Gateway có làm mất `Authorization`, cookie, token exchange context hoặc correlation ID không?
- Một đường nội bộ gọi backend trực tiếp có thể bypass gateway không?
- Token claims được normalize/truncate đúng; không lộ thông tin nhạy cảm qua logs?

```mermaid
flowchart LR
    C["Untrusted Client"] --> GW["API Gateway"]
    GW -->|Verified principal / trusted channel| APP["Backend Service"]
    C -. "Forged X-User-ID" .-> BLOCK["Must be blocked"]
    APP --> POLICY["Object-level authorization"]
    POLICY --> DB[("PostgreSQL")]
```

Đừng dùng một header `X-User-ID` trong integration test rồi cho rằng đã kiểm authentication. Nếu kiến trúc ủy quyền xác thực cho gateway, phải kiểm gateway không cho spoofing và backend chỉ tin headers qua kênh được bảo vệ. Test direct-backend không qua gateway phải bị từ chối hoặc có trust policy riêng.

### 23.1. Đúng ranh giới từng test

- Unit/application tests: inject verified principal context giả, kiểm authorization.
- Gateway integration: gửi unsigned/malformed/wrong-audience token, forged headers, kiểm gateway từ chối.
- Backend integration: bảo đảm direct bypass không truy cập được dữ liệu nếu trust boundary bị phá.
- Deployment smoke: TLS/mTLS, forwarded headers, DNS/proxy, audience và issuer thật theo environment.

Một API test trên localhost có `Authorization` header đúng không tự chứng minh gateway sản xuất đang forward hay strip headers đúng.

## 24. Ma trận kiểm thử tổng hợp theo ranh giới

Một ma trận giúp biết bài test nào **thật sự** kiểm hợp đồng với IdP, bài nào chỉ kiểm chính sách bên trong ứng dụng.

| ID | Scenario | Tầng cần chạy | Kỳ vọng / bằng chứng |
|---|---|---|---|
| A01 | Controller yêu cầu authenticated principal | `@WebMvcTest`/Security | Thiếu identity → 401 |
| A02 | Principal thiếu `orders.read` | `jwt()` + method security | 403, service không được gọi |
| A03 | JWT signature bị sửa | Signed JWT + JWKS stub | 401, decoder từ chối |
| A04 | Token ký bằng unknown key | JWKS stub | 401 |
| A05 | Token `iss` khác realm | JWT validator | 401 |
| A06 | Token `aud` cho service khác | JWT validator | 401 |
| A07 | Token `exp` quá khứ | JWT validator | 401 |
| A08 | Token `nbf` quá xa tương lai | JWT validator | 401 |
| A09 | `alg` không được phép | JWT decoder | Từ chối token |
| A10 | Token hợp lệ, thiếu scope | Resource server + method rules | 403 |
| A11 | Custom roles claim | IdP claim fixture + converter | Authorities đúng |
| A12 | JWT có `tenant_id` A, order thuộc B | App + PostgreSQL | 403/404, không lộ record |
| A13 | User bị revoke membership | App authorization + DB | Quyền thay đổi theo policy |
| A14 | Token signed JWT đúng, app không có DB access | API integration | Lỗi hạ tầng theo contract, không leak |
| A15 | Opaque token `active=true` | Introspection HTTP stub | Authenticated |
| A16 | Opaque token `active=false` | Introspection stub | 401 |
| A17 | Introspection timeout/5xx | Stub/fault injection | Fail closed theo policy |
| A18 | JWKS unavailable khi cache miss | HTTP stub | Không trust token chưa verify |
| A19 | JWKS rotate key | Decoder + stub/IdP | Rotation overlap đúng |
| A20 | IdP cấp token với real mapper | IdP container | Claims/scope/aud đúng |
| A21 | OIDC login callback `state` sai | OAuth2 client/IdP stub | Reject callback |
| A22 | OIDC auth code exchange/PKCE | OAuth2 client + IdP | Token/session đúng |
| A23 | Client credentials M2M | Token endpoint contract | Client auth/scopes đúng |
| A24 | User A cố cập nhật order B | API + PostgreSQL | Không mutate committed row |
| A25 | Unauthorized action gây event | DB + outbox/broker | Không phát event trái quyền |
| A26 | Retry request sau expired token | Client token lifecycle | Lấy token mới đúng flow |
| A27 | Revocation với introspection cache | App + introspection | Staleness trong policy |
| A28 | Gateway forwarded identity spoof | Gateway/backend deployment test | Không bypass auth |
| A29 | Hai workers dùng chung IdP sandbox | Fixture/realm ownership | Không sửa/xóa state nhau |
| A30 | Deployment smoke | TLS/gateway/IdP thật | DNS/issuer/cert/redirect đồng bộ |

**Không cần triển khai tất cả vào một test class.** Nhóm A01–A02 nhanh, nhóm A03–A09 kiểm JWT decoder, A12–A13 bảo vệ BOLA, A20–A23 kiểm provider contract và A28–A30 kiểm deployment. Mỗi nhóm có dependency, thời gian và mức độ flaky khác nhau.

## 25. Những anti-pattern thường tạo false positive

| Anti-pattern | Vì sao nguy hiểm | Thay bằng |
|---|---|---|
| Tất cả API tests dùng `@WithMockUser` rồi tuyên bố JWT an toàn | Không kiểm token parsing/signature/iss/aud | Bổ sung signed JWT/JWKS tests |
| Tất cả API tests chạy với IdP production | Chậm, không cô lập, không được phép fault injection | Mock cho app policy, container/stub cho contract |
| Chỉ verify JWT signature | Wrong issuer/audience/token type vẫn có thể pass | Validate đầy đủ token policy |
| Chấp nhận ID token ở API | Sai purpose/audience | Chỉ access token theo contract |
| Trust `X-Tenant-ID` header do caller gửi | Caller tự nâng tenant | Principal đã xác thực + membership |
| Check scope nhưng query `findById` | Lộ row khác tenant | Object-level authorization + tenant query |
| Chỉ assert 401/403, không kiểm DB | Business code có thể đã ghi trước khi reject | Assert committed state và outbox |
| `jwt().authorities(...)` rồi nói scope mapper đã test | Test tự cấp authorities | Test converter hoặc JWT thật |
| Mock introspection success cho mọi token | Bỏ qua revoke/timeout/client auth | HTTP contract tests negative |
| JWT decode bằng Base64URL rồi tin claims | Decode không verify chữ ký | Dùng trusted JwtDecoder |
| Cho mọi algorithm trong token header | Có thể dẫn đến algorithm confusion | Allowlist thuật toán theo key/issuer |
| Dùng một signing key test chung nhiều năm | Giảm phạm vi rotation/expiry coverage | Rotate/keys riêng trong test |
| Dump token/secret vào logs khi test fail | Lộ credential | Redact và log correlation only |
| `Thread.sleep` để chờ JWKS refresh | CI scheduling và cache không xác định | Test cache/refresh lifecycle rõ |
| Dùng user/tenant fixed trong CI song song | Va chạm data/roles/cleanup | UUID namespace theo invocation |
| Tạo realm rồi xóa toàn IdP sau test | Phá sandbox của worker khác | Test-owned realm/client, cleanup có giới hạn |
| Dùng cùng context sau container đã dừng | Decoder trỏ JWKS URL cũ | Đồng bộ lifecycle Spring/IdP container |
| Bỏ CSRF cho mọi endpoint không phân tích | Session/cookie requests có thể thiếu bảo vệ | Security policy theo credential transport |
| Chỉ test happy path OIDC login bằng `oauth2Login()` | Bypass state/nonce/PKCE/callback | IdP/client-flow tests |
| Gọi internal service không có principal | Bypass rules đặt ở controller | Authorization boundary thống nhất |
| Coi logout tương đương JWT revoke | JWT có thể còn hiệu lực | Test token lifecycle/revocation model |
| Resource server trust mọi custom gateway header | Bypass khi backend reachable trực tiếp | Gateway+backend trust tests |

## 26. Quan sát lỗi ở đúng tầng trước khi sửa test

| Triệu chứng | Nguyên nhân có thể | Bước kiểm chứng |
|---|---|---|
| Mọi request 401 chỉ trên CI | Sai issuer/JWKS URL, clock hoặc bearer parsing | JWT validator errors, config/profile |
| 401 khi IdP rotated key | Cached JWKS không refresh, wrong `kid` | Keyset/issuer cache policy |
| 401 khi token mới có role đúng | Scope/role mapping không phù hợp | Decode verified claims và converter |
| 403 dù token có claim `roles` | Claim chưa map thành authority | `JwtAuthenticationConverter` |
| 200 cho user sai tenant | Chỉ check scope, thiếu object authorization | Repository query tenant + membership |
| 403 trước controller với POST | Có thể CSRF filter, không phải AuthZ dự kiến | Security filter chain/entry point |
| In-process token test xanh, deployed 401 | Proxy/TLS/issuer redirect/secret mismatch | Deployment smoke + URL/cert config |
| Unit jwt test xanh, signed JWT test 401 | Decoder signature/audience/issuer thực khác mock | Test key/claims/validators |
| Token hết hạn nhưng vẫn accepted | Clock skew/validator config | Boundary timestamps |
| Revoke không có hiệu lực ngay | JWT/opaque cache hoặc staleness policy | Token model + TTL |
| JWKS HTTP call timeout | IdP unavailable/network/DNS | Mock server logs, startup readiness |
| Login callback fail `state` | Session/cookie/redirect/PKCE issue | OAuth2 client flow/gateway |
| M2M client credentials fail | Client secret/scope/audience config | Token endpoint request/response |
| Authenticated mà missing principal | Filter chain/context propagation sai | SecurityContext/test setup |
| API 403 nhưng outbox vẫn có record | Authorization chạy sau side effect | Service transaction/order |
| CI suite race khi IdP fixture cleanup | Shared realm/user/client mutated | Per-worker fixture ownership |
| Token logs lộ secret | Debug middleware dump headers | Redaction and structured logs |

### 26.1. Quy trình chẩn đoán có thứ tự

1. Xác định **đường request**: browser OIDC client, bearer resource server, opaque introspection, M2M hay gateway forwarded identity.
2. Ghi request method/path, status, correlation ID và environment **không có raw token**.
3. Kiểm nơi nào chặn: gateway, security filter, decoder, method authorization, domain authorization hay database.
4. Đối chiếu issuer/audience/scopes/role claims **sau verify** với expectation.
5. Nếu là JWT/JWKS lỗi, kiểm key ID/algorithm/JWKS URL/HTTP cache/timestamp.
6. Nếu 403, kiểm authorities và ownership/tenant ở DB, không chỉ JWT claims.
7. Nếu có side effect, query committed DB/outbox và broker consumer theo correlation ID.
8. Nếu chỉ fail CI, kiểm context cache, IdP/container lifecycle, port, fixture IDs, secrets provisioning, clock/skew và CI capacity.

Không chữa lỗi `401 invalid audience` bằng cách thêm `@WithMockUser` vào integration test; làm vậy chỉ bỏ qua ranh giới đang lỗi.

## 27. Bài thực hành: thiết kế boundary tests cho Checkout

**Bối cảnh:** Checkout API dùng Spring Security JWT resource server. Identity Provider phát token chứa `sub`, `aud=checkout-api`, `scope` và `tenant_id`; app lưu order/membership bằng PostgreSQL và phát OrderCreated vào outbox. Một web app cũng sử dụng OIDC authorization-code login. CI chạy bốn workers.

### 27.1. Thiết kế tập test A: authorization nhanh

- Dùng `@WebMvcTest` cho controller, `jwt()` cho authenticated principal.
- Kiểm không có token → 401, thiếu `orders.read` → 403.
- Kiểm claim mapping và `@PreAuthorize` thật sự được bật.
- Mock domain service ở ranh giới đúng, kiểm service không được gọi khi thiếu quyền.
- Không tuyên bố nhóm A đã kiểm ký JWT hoặc database.

### 27.2. Tập test B: signed JWT/JWKS contract

- Dùng HTTP JWKS stub với key public test.
- Generate JWT có `iss`/`aud`/`exp` và signature thật.
- Gửi Bearer token qua `MockMvc`, không dùng `jwt()`.
- Kiểm chữ ký sai, wrong issuer, wrong audience, expired, future nbf, missing scope.
- Kiểm JWKS outage/rotation trong context/decoder cache có vòng đời kiểm soát.
- Chỉ kết luận đã kiểm resource-server token validation, chưa kiểm IdP user login.

### 27.3. Tập test C: IdP contract

- Dùng IdP container đúng phiên bản/config test hoặc sandbox được cấp phép.
- Tạo test clients/users/roles trong realm riêng.
- Nhận access token bằng flow hệ thống thật dùng (ví dụ client credentials).
- Kiểm claim mapper, issuer, audience, scope, JWKS và token format.
- Nếu có OIDC browser client, thêm code flow/PKCE/state/nonce tests.
- Không dùng credentials/secret thật của production.

### 27.4. Tập test D: resource authorization + PostgreSQL

- Seed user A/tenant A, user B/tenant B, order A/B, membership riêng theo invocation.
- Gọi API với authenticated principal tenant A và request order B.
- Assert 403 hoặc 404 theo policy, không trả dữ liệu tenant B.
- Dùng PostgreSQL Testcontainers/migration thật, query row đã commit.
- Với request bị từ chối, kiểm không có side effect order/outbox.
- Với request hợp lệ, kiểm committed order và event outbox phù hợp.
- Nếu cần bảo vệ full wiring, có ít nhất một happy-path signed JWT thật đi qua API + PostgreSQL.

### 27.5. Tập test E: CI + deployment smoke

- Test IdP/JWKS servers và PostgreSQL containers dùng dynamic ports.
- Mỗi invocation có tenant/ref/user/event IDs riêng, cleanup theo ownership.
- Chờ readiness, có timeout và shutdown hooks phù hợp.
- Không thay đổi global IdP sandbox settings khi nhiều workers chạy song song.
- Deployment smoke kiểm TLS/gateway/certificate/redirect URI mà in-process test không thể khẳng định.

### 27.6. Given–When–Then

```text
Given:
  PostgreSQL Testcontainers đã chạy migration.
  Order B thuộc tenant-B, user-A thuộc tenant-A.
  JWKS stub có public test key tin cậy.
  JWT signed đúng với sub=user-A, aud=checkout-api,
  tenant_id=tenant-A, scope=orders.read.

When:
  Caller GET /api/v1/orders/<order-B-id>
  với Authorization: Bearer <signed-jwt>.

Then:
  Resource server xác minh signature/issuer/audience/expiry.
  Caller vượt AuthN và coarse scope check.
  Domain authorization xác định order không thuộc tenant-A.
  API trả 403 hoặc 404 theo privacy contract.
  Không lộ thông tin order-B.
  Không có committed mutation/outbox event trái quyền.
  Test chỉ cleanup dữ liệu do invocation sở hữu.
```

## 28. Câu hỏi tự đánh giá

1. Vì sao `@WithMockUser` xanh không chứng minh IdP/JWKS hoạt động?
2. Khi nào nên dùng `jwt()` và khi nào phải ký JWT thật?
3. `iss`, `aud`, `exp` và `nbf` bảo vệ những rủi ro khác nhau như thế nào?
4. Vì sao phải tách ID token và access token?
5. Tại sao chữ ký đúng vẫn chưa đủ cấp quyền cho resource?
6. Nếu token có `orders.read`, user A có được đọc mọi order không?
7. Quyền tenant có thể thay đổi trước khi JWT hết hạn; ứng dụng nên xử lý theo policy nào?
8. Vì sao 401 khác 403, và khi nào 404 được dùng cho resource khác tenant?
9. Test `jwt().authorities(...)` có xác minh `JwtAuthenticationConverter` không?
10. JWKS cache có cho phép test đòi GET trên từng request không?
11. Vì sao IdP container vẫn chưa thay thế deployment smoke trên hosted IdP?
12. Resource server opaque token khác JWT ở chỗ IdP runtime dependency nào?
13. Introspection cache ảnh hưởng revocation latency ra sao?
14. OIDC `state`, `nonce` và PKCE kiểm những rủi ro nào?
15. Vì sao một test `oauth2Login()` với principal giả không kiểm code exchange?
16. Tại sao gateway phải loại custom identity headers do client tự gửi?
17. Nếu API trả 403 nhưng outbox vẫn chứa OrderCreated trái quyền, test đã fail ranh giới gì?
18. Vì sao `@Transactional` trên JUnit test có thể che committed side effects?
19. Làm sao cô lập realm/client/user fixtures khi bốn CI workers dùng cùng IdP?
20. Nếu issuer production thay đổi hostname, những test nào phát hiện điều đó?

## 29. Checklist trước khi đưa security integration tests vào CI

- [ ] Đã ghi rõ ứng dụng là OIDC client, resource server JWT, opaque-token introspection hay M2M client.
- [ ] Đã phân biệt AuthN, scope-based AuthZ và resource/tenant-level AuthZ.
- [ ] Không dùng `@WithMockUser`/`jwt()` để tuyên bố đã kiểm JWT signature/JWKS.
- [ ] JWT validation có negative tests cho signature, algorithm, issuer, audience, expiration và not-before.
- [ ] Kiểm policy token purpose để không nhận ID token thay access token.
- [ ] Đã kiểm role/scope/claim mapping theo IdP contract thực.
- [ ] Endpoint không có Bearer token trả 401 theo security configuration thực.
- [ ] Caller authenticated thiếu quyền trả 403 theo API contract.
- [ ] Cross-tenant request không lộ dữ liệu hoặc sửa resource trái quyền.
- [ ] Object-level authorization được kiểm với PostgreSQL thật cho các đường quan trọng.
- [ ] Không coi một HTTP header tenant/user chưa xác thực là identity đáng tin.
- [ ] JWKS stub phát public key thôi; không lộ private key hoặc raw tokens qua logs.
- [ ] JWT/JWKS cache, key rotation và IdP outage behavior được kiểm theo policy.
- [ ] Opaque introspection có tests active/inactive/timeout/5xx/revocation cache.
- [ ] OIDC client có tests state, nonce, PKCE, redirect URI, code exchange khi nằm trong phạm vi.
- [ ] IdP container/sandbox cấp token với đúng claim mapper, scope/audience/issuer.
- [ ] Gateway/backend trust boundary được test khi application phụ thuộc xác thực tại gateway.
- [ ] Request unauthorized không gây committed DB mutation hoặc business event trái quyền.
- [ ] Test cần committed-state không chỉ assert trên transaction chưa commit.
- [ ] Fixture user/tenant/order/idempotency/event keys độc lập giữa CI workers.
- [ ] Container/IdP/JWKS stub lifecycle tương thích với Spring TestContext cache.
- [ ] Tests dùng dynamic ports, readiness và timeout, không ngủ cố định chờ dịch vụ.
- [ ] Không có credentials, signing private keys hay user data production trong fixtures.
- [ ] Cleanup chỉ thao tác trên test-owned resources, không xóa shared realm/DB/Redis tùy ý.
- [ ] Fast policy tests và full IdP/database/deployment tests được chia theo rủi ro.
- [ ] Báo cáo nêu chính xác loại bằng chứng: mock identity, signed JWT, IdP real token, committed DB hay gateway.

## Kết luận

**Ranh giới giữa ứng dụng và nhà cung cấp danh tính phải được đặt theo trách nhiệm, không theo tên framework hoặc annotation.** IdP xác thực người dùng và phát token theo giao thức; resource server xác minh credentials/token được chấp nhận; ứng dụng thực thi authorization đối với hành động và tài nguyên cụ thể. Một JWT được ký đúng không tự chứng minh user được xem mọi order, và một test `@WithMockUser` xanh không tự chứng minh issuer, audience, JWKS hay OIDC login flow hoạt động.

Bộ integration test đáng tin kết hợp **Spring Security Test cho authorization logic nhanh**, **JWT/JWKS hoặc introspection HTTP contract tests** cho ranh giới xác thực, **IdP container/sandbox** cho provider behavior, cùng **JUnit, Spring TestContext và PostgreSQL Testcontainers** để kiểm quyền theo tenant và committed side effects. Khi mỗi tầng đưa ra tuyên bố vừa đủ, fixture độc lập và CI có timeout/cleanup đúng, nhóm phát hiện được lỗi bảo mật thật mà không biến mọi ca test thành phụ thuộc vào một IdP bên ngoài.


