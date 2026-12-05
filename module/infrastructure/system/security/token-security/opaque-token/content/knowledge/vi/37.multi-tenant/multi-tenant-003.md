# Client theo tenant trong hệ thống OAuth 2.0 dùng opaque access token

> **Chương:** Multi-tenant  
> **Bài học:** Client theo tenant  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Phân biệt **OAuth Client**, **tenant**, **người dùng**, **Authorization Server** và **Resource Server**; hiểu khi nào đăng ký **một Client cho mỗi tenant** hoặc **Client dùng chung nhiều tenant**. Thiết kế cách AS phát opaque access token có phạm vi tenant/audience/scope đúng, RS xác minh bằng **introspection**, chống confused deputy và truy cập xuyên tenant, quản lý client credentials/rotation, tách cache/quotas/observability theo ngữ cảnh tin cậy. Thực hành Spring Security với **OpaqueTokenIntrospector decorator** và kiểm tra tenant ở domain layer, kiểm thử các đường Client Credentials, Authorization Code + PKCE, token bị thu hồi và AS không khả dụng.

## 1. Vấn đề “Client theo tenant” trong OAuth 2.0

Một nền tảng SaaS có thể phục vụ nhiều tổ chức cùng chia sẻ phần mềm:

~~~text
Tenant A: Công ty Alpha
Tenant B: Công ty Beta
Tenant C: Công ty Gamma

Shared SaaS:
  Authorization Server (AS)
  Resource Server orders-api
  Resource Server reports-api
~~~

Mỗi tenant sở hữu dữ liệu, người dùng, quyền và cấu hình riêng. OAuth 2.0 lại có khái niệm **Client**: ứng dụng hoặc workload xin access token để gọi protected resources.

Câu hỏi thiết kế là:

> Mỗi tenant nên có **OAuth Client registration riêng**, hay nhiều tenant dùng chung một Client? Và Resource Server kiểm thế nào để token của Client/tenant A không được sử dụng truy cập dữ liệu tenant B?

Ví dụ nguy hiểm:

~~~text
Token T:
  active = true
  client_id = partner-sync
  scope = orders:read

Request:
  GET /tenants/beta/orders/987

Sai:
  active=true AND scope=orders:read -> cho phép

Đúng:
  AS trusted + token hợp lệ + audience đúng
  AND verified tenant context cho phép beta
  AND scope phù hợp
  AND order 987 thật sự thuộc beta
  AND caller có quyền đối với order đó
~~~

**Trọng tâm của bài:** “Client theo tenant” là mô hình **đăng ký ứng dụng và áp policy theo ngữ cảnh tenant**; nó không có nghĩa OAuth 2.0 tự coi client_id là tenant_id.

### 1.1. Vì sao opaque access token làm bài toán thú vị hơn?

Opaque token có thể chỉ là chuỗi khó đoán:

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Resource Server (RS) thường không tự giải mã thành claims như cách xử lý một JWT tự xác minh; RS gọi AS **Token Introspection Endpoint** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) để nhận trạng thái và metadata. AS có thể trả **client_id**, **sub**, **scope**, **aud**, **exp**, **iss** hoặc **tenant_id custom** theo hợp đồng AS–RS.

Nhưng **active=true chưa đủ** để chấp nhận token đối với mọi tenant. RS vẫn phải xác định: token được cấp cho **resource nào**, **Client nào**, **tenant nào**, **quyền thao tác nào** và **đối tượng dữ liệu nào**.

### 1.2. Bốn mục tiêu thiết kế

1. **Isolation:** Tenant A không đọc/sửa dữ liệu tenant B nếu không được ủy quyền rõ.
2. **Least privilege:** Client/Access token chỉ có scope, audience và tenant grants cần thiết.
3. **Operability:** Onboarding, credential rotation, revocation, AS outage và tenant offboarding có quy trình.
4. **Scalability:** Hàng nghìn tenants/clients không làm introspection, cache, secrets hoặc metrics mất kiểm soát.

## 2. Tách năm danh tính dễ bị nhầm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Tenant** | Dữ liệu/quyền thuộc tổ chức hoặc không gian nào? | alpha, beta |
| **OAuth Client** | Ứng dụng/workload nào được đăng ký với AS? | alpha-sync-app |
| **End user / Subject** | Người dùng hoặc principal được đại diện? | user-42 |
| **Authorization Server** | Ai cấp và xác minh token/grant? | auth.example.vn |
| **Resource Server** | API nào nhận và enforce token? | orders-api |

Không đồng nhất:

~~~text
tenant_id != client_id
client_id != sub
sub != tenant_id
issuer != tenant_id
scope != tenant authorization
~~~

### 2.1. Một tenant có thể có nhiều Clients

~~~text
Tenant Alpha
  alpha-web-client
  alpha-mobile-client
  alpha-batch-sync
  alpha-reporting-worker
~~~

Tất cả cùng liên quan Alpha nhưng có grant types, credentials, audiences và scopes khác nhau.

### 2.2. Một Client có thể phục vụ nhiều tenants

Một ứng dụng web SaaS có thể được đăng ký một lần:

~~~text
client_id = common-saas-web
authorized users from:
  Alpha
  Beta
  Gamma
~~~

Client ID nói **đây là ứng dụng common-saas-web**, không nói session/request đang thuộc Alpha hay Beta. Cần thêm tenant context từ nguồn được AS/RS tin cậy và domain authorization.

### 2.3. User có thể thuộc nhiều tenants

~~~text
sub=user-42
membership:
  Alpha: ORDER_EDITOR
  Beta:  REPORT_VIEWER
~~~

Chỉ nhìn sub không quyết định tenant đang được phép thao tác. User-42 không có quyền EDIT của Alpha trên Beta.

### 2.4. Issuer có thể là shared hoặc tách riêng

Hai AS có thể phát token cùng sub/client_id string. Cần identity và namespace theo **trusted issuer + subject/client ID**, không gộp các định danh khác nguồn.

### 2.5. Scope chỉ cho biết loại quyền trong token

**orders:read** là scope OAuth, không tự quyết được đọc tất cả orders của mọi tenant. Cần kiểm token tenant grant và quyền trên từng order.

## 3. Mô hình A — đăng ký OAuth Client riêng cho từng tenant

AS có client registration cụ thể cho mỗi tenant:

~~~text
AS auth.example.vn
  client_id = alpha-sync
    owner_tenant = alpha
    allowed_grants = client_credentials
    allowed_audiences = orders-api
    allowed_scopes = orders:read

  client_id = beta-sync
    owner_tenant = beta
    allowed_grants = client_credentials
    allowed_audiences = orders-api
    allowed_scopes = orders:read orders:write
~~~

Một access token phát hành cho **alpha-sync** cần bị giới hạn theo Alpha ngay ở AS và được RS enforce.

### 3.1. Lợi ích

- Tách Client credentials và cấp quyền theo tenant.
- Rotate/revoke Client Alpha mà không buộc Beta đổi credential.
- Rate limiting, quotas, audit, consent và incident response rõ owner.
- AS có thể gắn tenant_id từ **trusted client registration** vào token metadata.
- Có thể yêu cầu mTLS hoặc private-key authentication riêng cho mỗi tenant.

### 3.2. Chi phí

- Số registrations và secrets/certificates tăng theo tenant.
- Onboarding và key rotation phải tự động hóa.
- Registry/AS policy cần chống client sprawl/đăng ký trùng.
- Cần quản lý lifecycle khi tenant bị suspend, chuyển tổ chức hoặc offboard.
- Nếu thiết kế sai, mỗi tenant có thể gây tốn connection pools/cache entries và metrics cardinality.

### 3.3. Bất biến quan trọng

**owner_tenant của Client phải do AS/management system có thẩm quyền xác định**, không lấy từ HTTP header do Client tự khai khi phát token.

Ví dụ: alpha-sync không được tự gửi tham số **tenant_id=beta** rồi nhận access token cho Beta.

### 3.4. Những hệ thống phù hợp

Thường hợp lý với **partner integrations, service-to-service, dữ liệu nhạy cảm, tenant-specific secret/certificate**, hoặc khi mỗi tenant muốn có cấu hình truy cập độc lập.

### 3.5. Client per tenant không thay object authorization

Ngay cả token alpha-sync đúng audience và scope, endpoint **GET /tenants/alpha/orders/123** còn cần kiểm order 123 thật thuộc Alpha, và Client có quyền truy cập loại order đó theo business policy.

## 4. Mô hình B — OAuth Client dùng chung nhiều tenants

Một Client đăng ký ở AS cho ứng dụng chung:

~~~text
client_id = saas-web
allowed_grants = authorization_code
PKCE = required for public/browser profile
redirect_uris = allowlisted

Users:
  user-42 has Alpha and Beta memberships
  user-99 has Gamma membership
~~~

Khi user đăng nhập và chọn tenant, Client có thể xin access token cho **ngữ cảnh tenant cụ thể** theo policy AS.

### 4.1. Lợi ích

- Ít Client registrations/credentials hơn.
- Đơn giản cho một ứng dụng web chung nhiều tenants.
- Tenant selection có thể diễn ra sau đăng nhập mà không tạo Client mới.
- Dễ quản lý redirect URI, consent UI và ứng dụng chung.

### 4.2. Rủi ro

- client_id không phân biệt tenant.
- Một lỗi callback/session/membership có thể gây cross-tenant token use.
- Không thể revoke riêng một tenant chỉ bằng revoke shared Client registration.
- Tenant switching và token caching phải tránh dùng credential/authority của tenant cũ.
- Scope giống nhau có thể có quyền nghiệp vụ khác giữa tenants.

### 4.3. Điều kiện cho phép tenant switching

Nếu user có quyền ở Alpha/Beta, việc chuyển tenant phải đi qua một **trusted policy**:

~~~text
User selects tenant Beta
  -> Verify current identity/memberOf(Beta)
  -> AS issues or exchanges token scoped to Beta
  -> RS receives verified tenant context = Beta
  -> Domain service checks Beta resources
~~~

Không coi URL **/tenants/beta** hoặc header **X-Tenant-ID: beta** là bằng chứng user có membership Beta.

### 4.4. Client credentials không tự hỗ trợ tenant switch

Với client_credentials, Client thường là principal máy/workload. Nếu muốn một Client có quyền trên nhiều tenants, AS cần chính sách rõ về Client được phép hành động cho tập tenants nào và token nào đang nhắm tenant nào.

Không mặc định bất kỳ Client có quyền **orders:read** đều được tự chọn tenant_id trong request.

## 5. Mô hình C — AS hoặc realm riêng theo tenant

Một lựa chọn khác: mỗi tenant có AS/realm hoặc issuer riêng, ví dụ:

~~~text
Alpha issuer: https://auth.alpha.example.vn
Beta issuer:  https://auth.beta.example.vn

Client IDs:
  alpha service client in Alpha issuer
  beta service client in Beta issuer
~~~

### 5.1. Lợi ích

Tách nguồn identity/grants/cấu hình và đôi khi hỗ trợ compliance, federation hoặc yêu cầu tổ chức quản lý riêng.

### 5.2. Giá vận hành

- Discovery/metadata và trust anchors theo issuer.
- Nhiều introspection endpoints, client credentials/certificates.
- Multi-AS routing an toàn cho opaque tokens.
- Quản lý outages và per-AS quotas.
- Nhiều key/cache namespaces và sự kiện rotation.

### 5.3. Không chọn introspection URI bằng token chưa xác minh

Opaque token có thể không có issuer tự đọc được. Đặc biệt không dùng:

~~~http
X-Issuer: https://attacker.example
X-Introspection-URI: https://attacker.example/introspect
~~~

để chọn AS rồi tin response. Đây là nguy cơ **SSRF**, token leakage và chấp nhận metadata từ AS giả.

### 5.4. Issuer ID đi cùng client_id

**client_id=sync** ở issuer Alpha không nhất thiết cùng Client với **client_id=sync** ở issuer Beta. Registry key thường cần dạng:

~~~text
(trusted_issuer_id, client_id) -> tenant ownership/policy
~~~

Không dùng client_id string đơn lẻ làm khóa identity toàn hệ thống nhiều AS.

### 5.5. Multi-AS không đồng nghĩa multi-tenant mặc định

Một AS có thể phục vụ nhiều tenants và một tenant có thể liên kết nhiều identity providers. Cần hợp đồng rõ giữa **issuer**, **identity provider**, **tenant membership**, **Client registration** và **token issuer**.

## 6. So sánh ba mô hình để ra quyết định

| Tiêu chí | Client riêng / tenant | Shared Client | AS/realm riêng / tenant |
|---|---|---|---|
| Client credential isolation | Tốt nếu cấp riêng | Shared hoặc dựa app profile | Có thể tốt, theo issuer |
| Tenant switch trong web app | Có thể cần Client/session routing | Thuận tiện hơn | Có thể phức tạp |
| Onboarding nhiều tenants | Tạo nhiều Clients | Ít registration | AS/realm provisioning nặng |
| Revoke một tenant integration | Tương đối trực tiếp | Cần tenant grant revocation | Có thể tách theo issuer |
| Chính sách per-tenant Client | Rõ | Cần policy ngoài client_id | Theo AS/realm |
| Hỗ trợ cùng user nhiều tenants | Có nhưng cần thêm mapping | Thường phù hợp | Cần federation/mapping |
| Blast radius của Client secret leak | Theo client/tenant được cấp | Có thể rộng hơn | Tùy AS separation |
| Registry/cache partitioning | Per client+tenant | Per token+verified tenant | Thêm issuer |
| Phù hợp | B2B partners, batch sync | SaaS UI chung | Tenant control/compliance cao |

**Không có mô hình chuẩn duy nhất.** Chọn theo threat model, ownership, loại OAuth Client, UX, compliance, số tenants và năng lực vận hành AS/RS.

## 7. Luồng Client Credentials cho Client riêng từng tenant

Ví dụ **alpha-sync** đăng ký tại AS và chỉ được cấp quyền Alpha.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Alpha sync workload
    participant A as Authorization Server
    participant R as orders-api
    participant D as Orders Database

    W->>A: OAuth token endpoint: client_credentials
    A->>A: Authenticate alpha-sync
    A->>A: Client registry owner=alpha; scope/aud limits
    A-->>W: Opaque access token
    W->>R: GET /tenants/alpha/orders/123 + Bearer
    R->>A: HTTPS introspection + RS caller auth
    A-->>R: active, client_id, tenant_id, aud, exp, scope
    R->>R: Verify verified tenant/client mapping, aud/exp/scope
    R->>D: Lookup order by id AND tenant=alpha
    D-->>R: Only Alpha order if exists
    R-->>W: Authorized response / deny
~~~

### 7.1. Token request minh họa

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <ALPHA_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
~~~

Trong production dùng Client authentication được AS hỗ trợ và bảo vệ qua TLS; confidential workloads có thể dùng private_key_jwt hoặc mTLS thay shared secret.

### 7.2. AS phải kiểm registration

AS xác minh alpha-sync thực sự là Client đã đăng ký, được cấp grant client_credentials, có quyền orders:read, có target resource orders-api theo hợp đồng và **tenant ownership alpha**.

### 7.3. Introspection response giả định

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300,
  "tenant_id": "alpha"
}
~~~

**tenant_id là custom introspection metadata**, không phải trường bắt buộc của RFC 7662. **client_id, aud, exp** cũng không được mặc định luôn hiện diện trong mọi response; RS cần thỏa thuận profile/contract và reject khi missing nếu policy của mình yêu cầu.

### 7.4. Client-only không bắt buộc có user sub

Token theo client_credentials đại diện workload; **sub** có thể absent hoặc là workload subject theo AS profile. Không tự tạo end-user từ client_id và không dùng user-ownership policy nếu API được thiết kế cho machine actor.

### 7.5. Request sai tenant

~~~http
GET /tenants/beta/orders/123 HTTP/1.1
Authorization: Bearer <ALPHA_OPAQUE_TOKEN>
~~~

RS cần từ chối vì token tenant alpha không được dùng để thao tác beta, ngay cả khi AS trả active=true và scope=orders:read.

### 7.6. Token endpoint không cho Client override tenant

Nếu Client gửi tenant_id=beta trong form mà AS không có quyền chuyển tenant, AS phải từ chối hoặc không phát token Beta. Không vì tham số request có giá trị beta mà tự gắn tenant_id=beta vào verified token.

## 8. Luồng Authorization Code + PKCE với Shared Client

Với ứng dụng có người dùng, Client có thể phục vụ nhiều tenant nhưng token cần gắn với **tenant đã được xác minh**.

### 8.1. Đường đi khái niệm

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant C as Shared SaaS Client
    participant A as Authorization Server
    participant R as Resource Server

    U->>C: Chọn tenant Beta
    C->>A: Authorization request + PKCE/state
    A->>A: Authenticate user and verify Beta membership
    A-->>C: Authorization code
    C->>A: Token request + code verifier
    A-->>C: Opaque access token scoped to Beta
    C->>R: Bearer token for Beta resource
    R->>A: Introspect token
    A-->>R: active, sub, client_id, aud, scope, tenant_id=beta
    R->>R: Verify token and Beta resource authorization
~~~

### 8.2. PKCE giải quyết vấn đề gì?

PKCE (RFC 7636) giúp ràng buộc authorization code với Client đã khởi tạo flow, giảm code interception; **không tự chứng minh user có quyền trên Beta**. Tenant membership/consent/authorization là chính sách bổ sung do AS và Resource API xử lý.

### 8.3. State và session tenant

Client cần ràng buộc state, redirect/session và tenant selection với auth flow tương ứng; không để callback của user/tenant A áp vào phiên B. Với OIDC, cần kiểm thêm các điều kiện OIDC như nonce tùy flow; ID token **không thay access token** tại Resource API.

### 8.4. Tenant switch trong browser

Khi user đổi Alpha → Beta, ứng dụng phải cập nhật **tenant-bound credential/context** phù hợp. Không giữ access token Alpha rồi chỉ thay đường dẫn thành /tenants/beta.

### 8.5. Tenant claim do ai định nghĩa?

tenant_id không phải claim OAuth phổ quát. Có thể dùng custom claim từ AS hoặc RS thực hiện lookup membership bằng trusted identity + tenant target và policy version. Dù chọn cách nào, không tin tenant selection trong frontend là authorization bằng chứng.

### 8.6. Scope không đủ để gán mọi tenant

Một user có orders:write tại Alpha nhưng chỉ orders:read tại Beta cần token grants/policy phản ánh đúng khác biệt. Không dùng chung một PERM_ORDER_WRITE từ cache subject khi user đổi tenant.

## 9. Authorization Server giữ vai trò gì với Client tenant?

AS phải là nguồn tin đáng tin cho việc **cấp token/grant** và trả status/metadata theo phạm vi caller.

### 9.1. Client registration policy

Một bản registration do AS quản lý có thể gồm:

~~~yaml
# Schema minh họa, không phải metadata chuẩn của RFC 7591.
clients:
  - client_id: alpha-sync
    tenant_id: alpha
    allowed_grants: [client_credentials]
    allowed_audiences: [orders-api]
    allowed_scopes: [orders:read]
    token_ttl_seconds: 600
    credential_ref: secret-manager://alpha-sync
~~~

Đây là **policy-as-code nội bộ**, không phải cấu hình built-in Spring Security hoặc claim OAuth bắt buộc.

### 9.2. Phát token theo policy, không theo lời Client khai

AS phải xác minh Client được phép yêu cầu audience/scopes/tenant tương ứng. Nếu Client alpha-sync xin **orders:delete-all** hoặc tenant beta, request không được mặc định thành công.

### 9.3. Token introspection theo caller

RS orders-api dùng credential của mình để hỏi AS. AS có thể giới hạn metadata/trạng thái hiển thị theo caller authorization; một introspection response active=true của caller này không mặc nhiên được chia sẻ cho caller/resource khác.

### 9.4. Tenant suspension/revocation

Khi tenant bị suspend, có thể cần revoke hoặc làm inactive **tokens/grants của tenant** và chặn Client credentials tại token endpoint. Chỉ xóa Client metadata ở một service chưa bảo đảm tất cả existing access tokens lập tức inactive; cần AS propagation/invalidation và cache budget.

### 9.5. Issuer và signing keys không quyết định tenant

Với opaque tokens, RS thường không có JWT signature cần kiểm cục bộ, nhưng issuer/trust boundary vẫn quan trọng: RS không được coi response của AS giả là authoritative; metadata có tenant_id cũng chỉ tin khi đến từ AS/nguồn xác minh được.

## 10. Resource Server kiểm những gì trước khi truy cập tenant?

Một policy ở orders-api có thể là:

~~~text
1. Extract exact opaque access token
2. Call trusted introspector / use verified cache within hard TTL
3. Require active access token under AS–RS contract
4. Require correct resource audience (orders-api)
5. Require exp valid and token profile valid
6. Derive trusted tenant context from verified registration/claim
7. Require scope/permission for API operation
8. Compare requested resource tenant with trusted tenant
9. Verify database object belongs to expected tenant
10. Verify per-object ownership/role/data classification
11. Enforce sender proof if token is sender-constrained
12. Audit safe decision, without raw credentials
~~~

### 10.1. active=true không đồng nghĩa cross-tenant access

AS có thể trả active=true cho token của Alpha. Đó không phải bằng chứng token được dùng với /tenants/beta.

### 10.2. Tenant của URL chỉ là mục tiêu

Giá trị **/tenants/beta** nói caller đang yêu cầu tài nguyên Beta, không chứng minh caller có quyền Beta. Luôn đối chiếu với trusted tenant grant/membership.

### 10.3. Tenant của database là thuộc tính nguồn

Nếu URL nói alpha nhưng row order 987 thật thuộc beta, hệ thống phải từ chối/không trả row beta. Query nên ràng buộc **tenant_id** ngay ở data access boundary, không load row rồi hy vọng controller tự so sánh mọi trường hợp.

### 10.4. Role khác tenant

**ROLE_TENANT_ADMIN** là quyền trong một tenant cụ thể, không tự áp vào mọi tenant. Principal có role này vẫn cần xác minh tenant scope của role.

### 10.5. Đúng tenant vẫn chưa đủ

Một nhân viên của Alpha có thể chỉ được xem orders mình quản lý. Domain policy (ownership/delegation/data classification) vẫn phải kiểm, dù token đúng scope/audience/tenant.

## 11. Hợp đồng introspection cho Client theo tenant

RFC 7662 định nghĩa endpoint để AS cung cấp trạng thái token. Một profile multi-tenant cần chốt rõ **claim nào được trả, nghĩa gì và ai cấp**.

### 11.1. Response minh họa từ trusted AS

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "service-alpha-sync",
  "iss": "https://auth.example.vn",
  "exp": 1893489300,
  "tenant_id": "alpha",
  "token_use": "access_token"
}
~~~

Trong đó:

| Trường | Vai trò đối với policy | Lưu ý |
|---|---|---|
| active | Token đang active theo AS/caller | Trường cốt lõi RFC 7662 |
| client_id | OAuth Client mà token gắn với | Có thể optional; require theo RS contract |
| scope | Phạm vi thao tác OAuth đã cấp | Không tự là quyền trên mọi object |
| aud | Resource API nhận token | Không bắt buộc mọi response có aud |
| sub | Subject theo AS profile | Có thể là workload hoặc end user |
| iss | Issuer metadata | Chỉ tin sau trusted introspection |
| exp | Expiration epoch seconds | Có thể được Spring convert thành Instant |
| tenant_id | **Custom tenant context** | Không phải chuẩn bắt buộc RFC 7662 |
| token_use | **Custom token class marker** | Chỉ dùng nếu AS có hợp đồng rõ |

### 11.2. Tenant ID phải là giá trị canonical

Hợp đồng cần định nghĩa:

- Case sensitivity: **Alpha** khác **alpha** hay không?
- Tenant ID là immutable ID hay slug có thể đổi?
- Nếu tenant rename, token cũ còn hiệu lực không?
- Có external/internal tenant ID mapping hay không?
- Ai là nguồn tạo/khóa canonical tenant ID?
- Tenant merge/split và soft-delete xử lý ra sao?

Nên dùng **immutable internal tenant ID** trong security metadata, thay vì display name hoặc domain có thể thay đổi mà không có mapping.

### 11.3. Không sửa custom claim bằng Client

Nếu AS nhận tenant_id trong token request, nó chỉ được dùng như **yêu cầu**; AS phải xác minh Client có grant trên tenant đó. Không đưa thẳng giá trị Client tự gửi vào introspection metadata chưa qua authorization.

### 11.4. Missing metadata phải có policy

Nếu RS yêu cầu **client_id, tenant_id, aud, exp**, thiếu bất kỳ field nào phải được xử lý theo hợp đồng fail-closed. Không suy rằng thiếu tenant_id có nghĩa "default tenant" hoặc "all tenants".

### 11.5. Không giả định role claims luôn chuẩn

Trường custom như **tenant_roles** có thể do AS/canonical permission service cấp; RS cần kiểm exact schema, tenant binding và role freshness. OAuth không có quy tắc mặc định "ROLE_ADMIN" trong mọi tenant.

## 12. Ánh xạ client_id → tenant: chọn nguồn thẩm quyền

Với **Client riêng từng tenant**, có thể có trusted registry:

~~~yaml
# Registry nội bộ, do AS/tenant administration bảo đảm.
clients:
  alpha-sync:
    tenant_id: alpha
    allowed_resource: orders-api
    allowed_scopes: [orders:read]
  beta-sync:
    tenant_id: beta
    allowed_resource: orders-api
    allowed_scopes: [orders:read, orders:write]
~~~

Tại RS, registry có thể được đọc từ một configuration service hoặc snapshot đáng tin. **Không dùng registry do Client gửi trong request**.

### 12.1. Nguyên tắc kiểm hai phía

Một policy mạnh cho mô hình **per-tenant Client**:

~~~text
verified_client_id = "alpha-sync"
registry[verified_client_id].tenant = "alpha"
verified_token_tenant_id = "alpha"
expected_resource_audience = "orders-api"

Require:
  AS token valid
  AND registry client registration trusted
  AND token tenant matches registry owner
  AND audience matches
  AND expiration valid
~~~

Không chỉ tin client_id rồi tự cấp quyền toàn bộ Alpha nếu token metadata/AS grant không ràng buộc tenant.

### 12.2. Registry theo issuer trong multi-AS

~~~text
(trusted_issuer_id, verified_client_id) -> client registration
~~~

Chỉ dùng client_id làm map key nếu **một trusted issuer** duy nhất được sử dụng và namespace client_id bảo đảm unique trong issuer đó.

### 12.3. Registry stale

Khi Client bị chuyển owner, offboard hoặc suspend, cache registry cũ có thể vẫn cho phép token cũ. Cần **registry version**, invalidation, token revocation và bounded TTL phù hợp risk.

### 12.4. Không suy tenant từ client_id prefix

Sai:

~~~java
String tenant = clientId.split("-")[0];
~~~

Từ "alpha-sync" tách ra alpha chỉ là đặt tên, không có ý nghĩa bảo mật. Nếu Client có tên "beta-evil" hoặc thay đổi naming convention, suy tenant bằng prefix có thể cấp sai quyền. Dùng trusted explicit registry.

### 12.5. Trường hợp shared Client

Nếu **saas-web** phục vụ Alpha và Beta, mapping:

~~~text
saas-web -> alpha
~~~

là sai tổng quát. Phải dùng verified tenant grant trong token hoặc trusted user membership/context check. **Decorator per-tenant Client** ở phần code chỉ dành cho profile có **mỗi Client thuộc đúng một tenant**.

## 13. Tenant-aware authorization không được phụ thuộc header tin cậy giả

Một request có:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <OPAQUE_TOKEN>
X-Tenant-ID: beta
X-Client-ID: beta-sync
X-User-Role: ROLE_ADMIN
~~~

Các giá trị từ path, header và query là **requested context**, không phải chứng cứ AS đã cấp quyền.

### 13.1. Định danh tenant mục tiêu

RS có thể dùng:

- Path: **/tenants/{tenantId}/orders/{orderId}**.
- Hostname: **beta.api.example.vn**.
- Route sau reverse proxy đã được tin cậy.
- Một header nội bộ **được Gateway ký/xác thực** (nếu có kiến trúc ủy quyền cụ thể).

Nhưng mọi trường hợp đều chỉ chọn **đối tượng hoặc tenant cần truy cập**. Sau đó phải so với **verified actor tenant permissions**.

### 13.2. Header spoofing

Không coi **X-Tenant-ID** do Internet Client gửi là verified claim. Nếu Gateway cung cấp trusted identity header cho backend, cần:

- Strip/overwrite mọi header trùng do external Client gửi.
- Backend chỉ nhận traffic qua trusted authenticated channel.
- Định nghĩa signature/mTLS hoặc transport integrity.
- Chặn direct backend access.
- Chuyển đúng issuer, audience, tenant, scopes và proof context.

### 13.3. Tenant host routing cũng chưa đủ

Khi HTTP Host là **beta.api.example.vn**, user vẫn có thể dùng token Alpha gọi Beta. Host cho biết target, không chứng minh caller membership Beta.

### 13.4. Cross-tenant resource ID

Không để một order có ID toàn cục, ví dụ /orders/987, được đọc chỉ vì user có scope orders:read. Nên truy vấn theo **trusted tenant and object ID**, sau đó kiểm chính sách đối tượng.

### 13.5. Không dùng global ROLE_TENANT_ADMIN

Một user có vai trò tenant-admin của Alpha không tự là admin của Beta. Nếu dùng role names global trong Spring Security, policy cần kèm verified tenant context trong mọi quyết định.

## 14. Cơ chế phòng confused deputy và token confusion

Một **confused deputy** xảy ra khi một service có quyền rộng bị dẫn dắt dùng quyền của chính nó thay vì quyền phù hợp với caller/tenant.

### 14.1. Ví dụ

~~~text
Alpha Client -> orders-api with valid Alpha token.
orders-api has database access to both Alpha and Beta.
Request path points to Beta order.
orders-api uses its broad DB credentials without tenant filter.
Result: returns Beta order to Alpha.
~~~

Lỗi nằm ở **Resource Server/domain authorization**, dù AS introspection hoàn toàn đúng.

### 14.2. Điều kiện chặn

~~~text
Verified token audience includes orders-api
AND verified tenant grant permits Alpha
AND target order.tenant_id = Alpha
AND operation within token scope
AND actor authorized for order
~~~

### 14.3. Audience confusion

Một token với **aud=payments-api** không hợp lệ cho orders-api chỉ vì same AS và active=true. Audience phải được enforce theo hợp đồng, hoặc AS phải bảo đảm introspection caller-only active semantics một cách đáng tin và được test.

### 14.4. Token class confusion

Không chấp nhận **refresh token** hoặc **ID token** ở Resource API thay access token. **token_type_hint=access_token** trong introspection request chỉ là gợi ý, không là proof token class. AS/RS token profile phải bảo đảm đúng credential type.

### 14.5. Client identity confusion

User-42 được ủy quyền dùng **saas-web** không có nghĩa partner Client **alpha-sync** có quyền như user-42. Dựa vào **grant/actor type** và verified attributes, không trộn user và machine identities.

### 14.6. Tenant ID confusion khi cross-region

Nếu tenant ID chỉ unique trong region hoặc issuer, cần namespaced canonical key:

~~~text
(trusted_tenant_namespace, tenant_id)
~~~

Không suy tenant_id "123" ở AS-A chính là "123" ở AS-B.

## 15. Spring Security: wrapper kiểm Client–tenant binding

Ví dụ này dành riêng cho **mô hình một OAuth Client thuộc đúng một tenant** được AS cấp token và introspection metadata. Wrapper **chỉ kiểm verified claims**, không lấy tenant từ HTTP header/URL và **không tự cấp ROLE_ mới**.

### 15.1. Lớp Java

~~~java
package example.orders.security;

import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.Collection;
import java.util.Map;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantClientOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final Map<String, String> trustedTenantByClientId;
    private final String requiredAudience;
    private final Clock clock;

    public TenantClientOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            Map<String, String> trustedTenantByClientId,
            String requiredAudience,
            Clock clock) {

        this.delegate = Objects.requireNonNull(delegate);
        this.trustedTenantByClientId = Map.copyOf(
                Objects.requireNonNull(trustedTenantByClientId));
        this.requiredAudience = Objects.requireNonNull(requiredAudience);
        this.clock = Objects.requireNonNull(clock);

        if (requiredAudience.isBlank()
                || this.trustedTenantByClientId.isEmpty()) {
            throw new IllegalArgumentException(
                "Invalid trusted client-to-tenant configuration");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Must be a trusted AS/introspection implementation.
        OAuth2AuthenticatedPrincipal verified =
                delegate.introspect(rawToken);

        // RFC 7662 client_id is optional generally;
        // required here by the AS-RS application contract.
        Object rawClientId = verified.getAttribute("client_id");
        if (!(rawClientId instanceof String clientId)
                || clientId.isBlank()) {
            throw new BadOpaqueTokenException(
                "Required verified client_id missing");
        }

        String registeredTenant = trustedTenantByClientId.get(clientId);
        if (registeredTenant == null) {
            throw new BadOpaqueTokenException(
                "Client not registered for this resource");
        }

        // tenant_id is a custom AS-issued claim in this profile.
        Object rawTenantId = verified.getAttribute("tenant_id");
        if (!(rawTenantId instanceof String tenantId)
                || !registeredTenant.equals(tenantId)) {
            throw new BadOpaqueTokenException(
                "Client-to-tenant binding mismatch");
        }

        if (!hasAudience(verified.getAttribute("aud"),
                requiredAudience)) {
            throw new BadOpaqueTokenException(
                "Token issued for another resource");
        }

        Instant exp = readExpiration(verified.getAttribute("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw new BadOpaqueTokenException(
                "Missing or expired access token");
        }

        // Keep the delegate principal and original scope authorities.
        return verified;
    }

    private static boolean hasAudience(Object raw, String expected) {
        if (raw instanceof String value) {
            return expected.equals(value);
        }
        if (raw instanceof Collection<?> values) {
            return values.stream().anyMatch(expected::equals);
        }
        return false;
    }

    private static Instant readExpiration(Object raw) {
        if (raw instanceof Instant instant) {
            return instant;
        }
        try {
            if (raw instanceof Long seconds) {
                return Instant.ofEpochSecond(seconds);
            }
            if (raw instanceof Integer seconds) {
                return Instant.ofEpochSecond(seconds.longValue());
            }
        } catch (DateTimeException invalid) {
            return null;
        }
        return null;
    }
}
~~~

### 15.2. Trình tự rất quan trọng

1. **delegate.introspect(rawToken)** xác minh token qua AS hoặc verified cache trong freshness budget.
2. Chỉ đọc claims từ **verified.getAttributes()**.
3. Kiểm client_id tồn tại trong trusted registry.
4. Kiểm token tenant_id khớp tenant owner của Client.
5. Kiểm audience và expiration.
6. Return nguyên principal tin cậy; không tự gán admin role.
7. Endpoint/domain service vẫn phải kiểm token tenant với **tenant mục tiêu và database row tenant**.

### 15.3. Đây là policy chặt cho một profile, không phải OAuth mặc định

RFC 7662 **không bắt buộc tenant_id**. Code còn yêu cầu client_id, aud, exp theo AS–RS contract riêng. Với shared Client phục vụ nhiều tenants hoặc AS chỉ trả active không metadata, không dùng class này nguyên vẹn; phải thiết kế policy/contract khác.

### 15.4. Claim conversion và version

Trong Spring, **exp** có thể đã được đổi thành **Instant**; AS JSON theo RFC dùng Unix epoch seconds. Mẫu hỗ trợ Instant/Long/Integer; không đoán String epoch, floating point hoặc milliseconds. Production phải chuẩn hóa schema theo AS/mapper thực và test negative types.

### 15.5. Không kiểm requested tenant ở introspector mẫu

Interface **OpaqueTokenIntrospector.introspect(String)** không nhận HTTP path. Dùng RequestContext/ThreadLocal để truyền tenant từ header vào introspector có thể gây race, rò cross-request hoặc bypass. **Policy kiểm tenant mục tiêu thuộc Resource Server authorization/domain layer** là ranh giới rõ hơn.

### 15.6. Issuer trust trong ví dụ

Map clientId → tenant áp dụng khi **delegate được cấu hình tới đúng một trusted AS** có namespace client ID unique. Với nhiều AS, cần registry theo **(issuerId, clientId)**, chọn delegate an toàn và cache context theo issuer. Không dùng một map string để vô tình trộn hai AS.

### 15.7. Không thay scope authority

Wrapper không thêm roles; authorities từ delegate giữ nguyên. Spring Resource Server thường ánh xạ scopes sang **SCOPE_** authorities. Những quyền PERM_/ROLE_ chỉ thêm nếu có trusted policy được review, không suy từ client_id/tenant string.

## 16. Cấu hình Spring Boot và đăng ký wrapper

Một ví dụ dùng Spring Security hiện đại; đối chiếu version/BOM thực tế trước khi copy.

### 16.1. Bean construction

~~~java
package example.orders.security;

import java.time.Clock;
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class TenantClientSecurityConfig {

    @Bean
    Clock authorizationClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector tenantAwareIntrospector(
            IntrospectionSettings settings,
            Clock authorizationClock) {

        OpaqueTokenIntrospector standard =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(settings.uri())
                .clientId(settings.rsCallerId())
                .clientSecret(settings.rsCallerSecret())
                .build();

        Map<String, String> registry = Map.of(
            "alpha-sync", "alpha",
            "beta-sync", "beta"
        );

        return new TenantClientOpaqueTokenIntrospector(
            standard,
            registry,
            "orders-api",
            authorizationClock
        );
    }
}
~~~

**IntrospectionSettings** là record/config bean do dự án định nghĩa (URI, RS caller id và secret); không phải Spring built-in class. Hardcode registry chỉ để minh họa; production load từ trusted AS/tenant admin registry có version và invalidation.

### 16.2. SpringOpaqueTokenIntrospector builder

Builder **withIntrospectionUri(...).clientId(...).clientSecret(...).build()** có ở một số dòng Spring Security mới. Version cũ có constructor/HTTP client config khác. Không coi đây là signature universal cho mọi Spring 5/6/7; kiểm Javadoc và dependency BOM.

### 16.3. SecurityFilterChain

~~~java
@Bean
SecurityFilterChain ordersChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/tenants/*/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
~~~

Imports của đoạn cấu hình thuộc Spring Security, Spring Web và Spring Context phù hợp. **Path matcher example** cần test các nested segments, other methods và URL normalization theo matcher thực tế; không mặc định rule này phủ mọi routes/verbs.

### 16.4. Một bean final là tốt nhất khi có thể

Nếu tạo nhiều **OpaqueTokenIntrospector beans** cùng kiểu mà Spring không biết chọn bean nào, policy có thể không được dùng. Nên export một bean cuối cùng hoặc chọn explicit bằng qualifier/DSL, có integration test xác nhận wrong-tenant token bị từ chối.

### 16.5. Không cấp quyền từ bean config suy tên

Registry chỉ xác định client owner. Việc thêm permissions có thể cần trusted AS scopes/role contract và tenant RBAC policy riêng. Đừng thêm ROLE_TENANT_ADMIN vì registry nói tenant alpha.

### 16.6. Không ghi client secrets trong cấu hình học

Trong production, RS introspection caller secret nạp từ secret manager, bảo vệ TLS, rotate theo policy và không log. Secret của **tenant's OAuth Client** không nên nằm trong RS registry kiểm owner — AS quản lý credential Client, RS chỉ nhận metadata đã xác minh.

## 17. Kiểm tenant ở tầng dữ liệu: tránh BOLA/IDOR

**Broken Object Level Authorization (BOLA)** là một nguy cơ chính của multi-tenant APIs. Sau khi token đã qua AS introspection, một API vẫn có thể trả nhầm object vì truy vấn không gắn tenant.

### 17.1. Sai: query chỉ theo order ID

~~~java
Order order = orderRepository.findById(orderId)
    .orElseThrow(NotFoundException::new);
return order;
~~~

Nếu orderId toàn cục và caller Alpha biết ID của Beta, code có thể trả Beta row.

### 17.2. Đúng hơn: query theo verified tenant và ID

~~~java
// Pseudocode trong domain service đã có authenticated principal.
String verifiedTenantId =
    (String) principal.getAttribute("tenant_id");

if (!verifiedTenantId.equals(requestedTenantId)) {
    throw new AccessDeniedException("Wrong tenant");
}

Order order = orderRepository
    .findByIdAndTenantId(orderId, verifiedTenantId)
    .orElseThrow(NotFoundException::new);

// Với user delegation, kiểm tiếp per-order ownership/permissions.
authorizationPolicy.requireCanRead(actor, order);

return order;
~~~

Các kiểu **OrderRepository, NotFoundException, authorizationPolicy, actor** là app-defined; snippet là **mẫu domain policy**, chưa phải một Spring Boot application chạy độc lập.

### 17.3. Defense in depth tại database

Có thể dùng tenant_id trong mọi unique/business key, row-level security theo DB session trusted tenant hoặc query filters bắt buộc. Tuy nhiên, session/context pooling phải reset đúng; một ThreadLocal tenant context bị rò sang request khác có thể tạo cross-tenant access.

### 17.4. Không coi "đúng tenant" là đủ

Cùng tenant Alpha có thể có người chỉ xem order được giao. Policy phải kiểm user/customer relationship, role trong tenant, record ownership, classification và action type.

### 17.5. Che giấu sự tồn tại object

API có thể trả 404 thay vì 403 cho object thuộc tenant khác để tránh enumeration, tùy policy. Dù response là gì, không được trả record hoặc thông tin nhạy cảm của tenant khác.

## 18. Phân biệt Client-only authorization và delegated user authorization

Hai access tokens có thể cùng audience và scope nhưng khác actor semantics.

### 18.1. Client Credentials

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Workload alpha-sync có quyền đọc theo **client policy**. Không có end-user sub cũng không có nghĩa token invalid nếu profile cho machine actors.

### 18.2. Delegated user token

~~~json
{
  "active": true,
  "client_id": "saas-web",
  "sub": "user-42",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

Ở đây Client là saas-web, subject là user-42, tenant là alpha. RS cần kiểm **user membership / per-user permissions** ngoài Client eligibility.

### 18.3. Cùng client_id không đồng nghĩa same authority

Hai tokens phát cho saas-web thuộc Alpha/Beta có thể có:

~~~text
Token A:
  tenant=alpha, scope=orders:write
Token B:
  tenant=beta, scope=orders:read
~~~

Không cache permissions theo **client_id** đơn thuần rồi tái dùng cho mọi token của saas-web.

### 18.4. Actor và authorized party

Một Client-only token đại diện workload; delegated token đại diện user qua Client; token exchange có thể có actor/subject delegation metadata. Phải xác định AS token profile, không suy user từ tên Client.

### 18.5. Role gắn với tenant cụ thể

**user-42** có ROLE_ORDER_EDITOR của Alpha không thể sửa orders Beta nếu role Beta chỉ là REPORT_VIEWER. Cần policy theo **actor + tenant + resource + action**, không chỉ global hasRole.

## 19. Scope, audience và tenant: ba chiều độc lập

Ba chiều cần được kết hợp:

| Chiều | Ví dụ | Quyết định |
|---|---|---|
| Scope | orders:read | Được yêu cầu thao tác đọc? |
| Audience | orders-api | Token có dành cho API này? |
| Tenant | alpha | Có được thao tác trong tổ chức Alpha? |

Một token:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "tenant_id": "alpha"
}
~~~

**không** cho phép tự động:

~~~http
GET /tenants/beta/orders/987
~~~

### 19.1. Requested resource theo RFC 8707

RFC 8707 cho phép Client chỉ rõ target resource khi xin token (nếu AS hỗ trợ) để giảm bề mặt token dùng sai audience. **resource indicator không tự quyết tenant**; AS cần policy tenant riêng.

### 19.2. Scope names có thể chỉ là strings

**orders:write** không mặc định bao gồm **orders:cancel**, **orders:delete-all** hoặc mọi quyền của tenant. Giải nghĩa do hợp đồng API/AS và domain policy.

### 19.3. Tenant trong scope name?

Một AS có thể chọn scope kiểu **tenant:alpha:orders:read**, nhưng đây là **custom scheme**, không bắt buộc OAuth. Cần chuẩn hóa namespace, tránh wildcard/prefix mapping, và vẫn check object tenant.

### 19.4. Không suy quyền bằng String.startsWith

Sai:

~~~java
if (scope.startsWith("tenant:")) {
    // allow any tenant request
}
~~~

Từng quyền phải được match chính xác với tenant/resource/action được AS/RS phê duyệt.

### 19.5. Authorization nhất quán ở mọi endpoints

Một GET endpoint có thể được bảo vệ bằng SCOPE_orders:read nhưng một export endpoint lại dùng **ROLE_ADMIN** chung. Review mọi method/HTTP rules để đảm bảo không có bypass cross-tenant qua các route ít dùng.

## 20. Onboarding Client theo tenant: một quy trình có kiểm soát

Với mô hình **mỗi tenant có OAuth Client riêng**, tạo Client là một thao tác cấp khả năng truy cập hệ thống. Không nên coi đây là form tự phục vụ nhận mọi quyền.

### 20.1. Các bước điển hình

~~~mermaid
flowchart TD
    A["Tenant admin yêu cầu tích hợp"] --> B["Xác minh tenant ownership và yêu cầu kinh doanh"]
    B --> C["Duyệt grant type, scopes, resource audience"]
    C --> D["Provision Client registration trong AS"]
    D --> E["Tạo secret/certificate hoặc public key registration"]
    E --> F["Gắn Client với canonical tenant ID"]
    F --> G["Smoke test token issuance + introspection"]
    G --> H["RS verify tenant/resource/scope"]
    H --> I["Bật tích hợp và audit provisioning"]
~~~

### 20.2. Ai được phép tạo Client?

- Tenant admin có quyền tạo integration theo policy.
- Control plane phải xác minh người tạo thực sự thuộc tenant tương ứng.
- Những scopes nhạy cảm cần approval riêng.
- Không chấp nhận yêu cầu tạo Client cho tenant khác chỉ từ một đường dẫn/request body.

### 20.3. Giới hạn cấp quyền khi đăng ký

~~~yaml
# Internal policy illustration, not a standard OAuth registration schema.
tenant_id: alpha
client_profile: confidential_machine
allowed_grant_types:
  - client_credentials
allowed_resources:
  - orders-api
allowed_scopes:
  - orders:read
max_token_ttl_seconds: 600
credential_kind: private_key_jwt
status: active
~~~

Nếu tenant Alpha yêu cầu orders:delete-all, control plane không mặc định chấp nhận chỉ vì owner tenant là Alpha. Cần security review theo mức ảnh hưởng.

### 20.4. Registry idempotency

Onboarding retry hoặc webhook gọi lại không nên tạo vô hạn Client registrations. Dùng request ID/idempotency key và immutable mapping giữa integration instance, tenant và registration.

### 20.5. Không trả lại secret vô hạn

Với Client secret, quy trình thường hiển thị/cấp secret ban đầu qua kênh bảo mật và quản lý rotation. Không để UI/API đọc lại plaintext secret sau này; lưu trong secret manager hoặc credential store an toàn.

### 20.6. Active chưa có nghĩa có quyền mọi route

Client được tạo thành công chỉ đủ điều kiện **xin token theo grants được duyệt**; Client vẫn phải lấy token và RS vẫn phải kiểm verified metadata/authorization.

## 21. Quản lý credentials riêng theo tenant

Một lợi ích chính của Client-per-tenant là tránh nhiều tenants dùng chung một credential có blast radius lớn.

### 21.1. Các phương thức Client authentication

| Phương thức | Mô hình | Lưu ý |
|---|---|---|
| Client secret (Basic/post) | Confidential Client | Secret phải lưu an toàn, rotate và không log |
| private_key_jwt (RFC 7523/JWT client assertion profile) | Confidential Client | Bảo vệ private key; kiểm audience/assertion replay/exp ở AS |
| mTLS Client Authentication (RFC 8705) | Confidential Client | Cert lifecycle, mutual TLS, SAN/identity và rotation |
| Public Client + PKCE | Browser/native app | Không giả định giữ được long-term secret; không dùng client_credentials tùy tiện |

**Không** tuyên bố một phương thức là phù hợp tuyệt đối cho mọi Client. Loại Client, môi trường triển khai, AS hỗ trợ và threat model quyết định.

### 21.2. Secret per tenant, scope per Client

Nếu Alpha và Beta có Clients riêng, Alpha secret bị lộ không nên cho phép attacker lấy Beta tokens. Điều này chỉ đúng khi AS không cấu hình shared global admin Client/credentials hoặc policy cho phép Alpha request cross-tenant grants.

### 21.3. Rotation không làm token cũ tự hết hạn

Thay Client secret có thể chặn lấy token mới bằng secret cũ. Nhưng **access tokens đã phát hành** có thể còn active tới exp hoặc khi AS revoke. Incident response phải cân nhắc revoke tokens/grants, invalidation và cache TTL.

### 21.4. Hai credential lifecycles khác nhau

~~~text
Tenant OAuth Client credential:
  alpha-sync -> AS token endpoint.

Resource Server introspection caller credential:
  orders-api -> AS introspection endpoint.
~~~

Không nhầm hai bí mật. RS không cần biết alpha-sync secret; RS chỉ cần AS trả verified client_id/tenant metadata theo contract.

### 21.5. Logging và secret hygiene

Không log:

- Authorization: Bearer raw token.
- Client secret, certificate private key, private_key_jwt assertion.
- RS introspection Basic auth.
- AS token endpoint request body có secrets.
- Full introspection attributes nếu chứa dữ liệu cá nhân hoặc quyền nhạy cảm.

### 21.6. Offboarding cùng secret rotation

Đừng chỉ xóa secret rồi để positive cache access token tiếp tục được chấp nhận vô hạn. Có cơ chế tenant/client revocation và freshness budget rõ.

## 22. Tenant lifecycle: suspend, delete, merge, migrate

Client tenant có thể thay đổi trạng thái sau khi đã cấp tokens và grants.

### 22.1. Các trạng thái minh họa

~~~text
Tenant:
  pending -> active -> suspended -> decommissioned

Client:
  pending_review -> active -> disabled/revoked -> deleted
~~~

Không nhất thiết hai state machines giống nhau; policy cần nêu rõ **Client có còn được lấy access token mới không** và **existing token có còn active không** tại từng trạng thái tenant.

### 22.2. Suspend tenant ngay lập tức

Một yêu cầu suspend Alpha có thể đòi:

1. AS ngừng phát access token mới cho Alpha clients.
2. AS revoke/mark inactive relevant access tokens và refresh token grants theo profile.
3. RS clear/invalidate cached positive introspection entries hoặc giảm revoke lag.
4. Domain authorization deny mọi data access của suspended tenant.
5. Background jobs/retries ngừng chạy.
6. Audit tất cả các hành động.

**Chỉ đánh dấu tenant.status=suspended ở UI** không bảo đảm tất cả tokens đã mất hiệu lực.

### 22.3. Migrate tenant giữa issuers

Nếu Alpha chuyển từ AS-A sang AS-B, cần quyết định:

- Old tokens còn hợp lệ trong thời gian chuyển đổi không?
- RS có tin cả hai issuers cho Alpha tạm thời không?
- Client IDs tại hai issuers có trùng không?
- Cache namespace/credential routing thế nào?
- Làm sao tránh song song cấp hai quyền trái ngược nhau?
- Khi nào revoke old issuer grants?

Không dùng cùng client_id để ngầm gộp identities hai issuers.

### 22.4. Tenant merge và split

Nếu Alpha/Beta gộp thành AB, tokens cũ của Alpha **không tự thành token AB**. Với tenant split cũng vậy. Cần migration policy, token issuance mới hoặc những grants tường minh được AS xác minh.

### 22.5. Tenant ID tái sử dụng

Không nên tái dùng một tenant ID đã xóa cho tổ chức khác: stale tokens, cache, audit events hoặc foreign keys có thể trỏ nhầm owner. Dùng immutable IDs và tombstone/retention phù hợp.

### 22.6. Bounded cache và revocation propagation

Khi tenant bị suspend, cached positive principals có thể còn hợp lệ trong TTL đã chọn. Với các hành động rủi ro cao, kết hợp event invalidation, tenant-status check hoặc rất ngắn TTL thay vì chấp nhận stale theo mặc định.

## 23. Introspection caching trong hệ thống Client theo tenant

Caching verified introspection giúp giảm AS latency nhưng có nguy cơ **dùng metadata sai tenant** nếu key/TTL không đúng.

### 23.1. Đừng cache theo client_id

Sai:

~~~text
cache_key = "client:" + client_id
~~~

Một Client chung saas-web có thể được cấp:

~~~text
Token T1: client_id=saas-web, tenant=alpha, scope=orders:write
Token T2: client_id=saas-web, tenant=beta, scope=orders:read
~~~

Nếu cache theo client_id, T2 có thể mượn quyền write ở Alpha của T1, một **cross-tenant privilege escalation**.

### 23.2. Cache key bằng HMAC fingerprint và context

Một cấu trúc khuyến nghị theo khái niệm:

~~~text
fingerprint = HMAC-SHA256(cache_secret, raw_access_token)

key = encode_unambiguously(
    trusted_as_id,
    introspection_caller_id,
    expected_resource_audience,
    token_policy_version,
    tenant_binding_policy_version,
    fingerprint
)
~~~

HMAC secret riêng được quản lý an toàn. Không đưa raw token hoặc HMAC secret vào Redis keys, logs hay metrics. **encode_unambiguously** là hàm mô tả cách serialization, không phải Java API cụ thể.

### 23.3. Tenant trong cache key có cần không?

Nếu **verified token state chỉ phụ thuộc token + trusted AS/caller/audience/policy**, tenant có thể nằm trong cached attributes đã được AS xác minh. Nếu introspection result hoặc policy thực sự phụ thuộc tenant requested context, key phải phân vùng theo **trusted normalized tenant context** hoặc không cache giữa contexts.

Không lấy **X-Tenant-ID** chưa xác minh làm cache key namespace vô hạn; attacker có thể gây memory DoS và phá cache hit ratio.

### 23.4. TTL theo expiration và revocation

~~~text
positive_cache_ttl = max(0, min(
    max_policy_ttl,
    exp - now - safety_margin,
    revocation_lag_budget
))
~~~

Cache không được sống lâu hơn token. Nếu AS không trả exp và RS yêu cầu exp thì phải reject; nếu contract khác, thiết kế TTL riêng với security review, không tự +24 giờ.

### 23.5. Hot token stampede và multi-tenant

Một batch Client Alpha có thể dùng một token T trên hàng trăm requests. Khi cache entry hết TTL, các requests đồng thời có thể tạo **cache stampede**. Dùng per-key single-flight (Caffeine atomic get) và Bulkhead cho AS calls; không chia sẻ principal từ Token Alpha cho Token Beta.

### 23.6. Cache policy version

Khi Client đổi tenant owner hoặc permissions, cached principal có thể vẫn mang thông tin cũ. Cần version/invalidation hoặc recheck policy nguồn đáng tin. Không để deploy policy v2 tiếp tục dùng cache mapped theo v1 vô hạn.

### 23.7. DPoP/mTLS cache hit

Nếu token sender-bound, cache introspection metadata không làm miễn kiểm certificate hoặc DPoP proof của **request mới**. Proof chống replay cần state riêng và kiểm từng request.

## 24. Remote call resilience và tenant noisy-neighbor

Mỗi opaque access token cache miss có thể dẫn tới AS introspection network call. Một tenant gửi quá nhiều unique tokens có thể chiếm connection pool/threads, ảnh hưởng tenants khác.

### 24.1. Tình huống

~~~text
Tenant Alpha traffic:
  50,000 random tokens / minute -> cache misses

Tenant Beta traffic:
  normal customers with valid tokens

Shared orders-api:
  AS connection pool saturated by Alpha-associated requests
  Beta authentication latency increases
~~~

Trước khi token được xác minh, **request có thể giả tenant**, vì vậy per-tenant limits từ arbitrary headers không đủ để chống tấn công.

### 24.2. Những lớp bảo vệ

| Cơ chế | Vai trò |
|---|---|
| Global Bulkhead | Giới hạn tổng concurrent introspection calls |
| Per-trusted-AS Bulkhead | Cô lập sự cố mỗi AS |
| Trusted-client/tenant quota | Hạn chế noisy neighbor khi identity đã được bảo đảm |
| Ingress IP/source rate limiter | Hạn chế random token flood trước introspection |
| HTTP timeout | Không giữ permits/threads vô hạn |
| Circuit Breaker | Cô lập AS unavailable, phân biệt inactive token |
| Verified positive cache | Giảm calls trùng/hot tokens |
| Per-key single-flight | Tránh cache stampede cùng token |
| AS-side rate/concurrency limit | Bảo vệ hệ thống cấp token |

### 24.3. Local bulkhead không là global quota

Nếu mỗi RS instance cho 20 calls đồng thời nhưng có 30 replicas, AS có thể nhận tới 600 concurrent calls. Phải tính cluster capacity/AS caller quotas và autoscaling.

### 24.4. Lỗi không được biến thành authenticated principal

Nếu AS timeout hoặc Bulkhead full:

~~~text
No fresh verification
AND no valid cached state
=> validation unavailable
=> do not create authenticated principal
~~~

Không coi timeout là token inactive chắc chắn, nhưng cũng không coi token valid vì cần tăng availability.

### 24.5. Tránh fallback sai tenant

Anti-pattern:

~~~java
catch (Exception asUnavailable) {
    return lastPrincipalCachedForTenant("alpha");
}
~~~

Nó có thể trả **principal của token/actor khác** cho request hiện tại. Đây là authentication bypass nghiêm trọng.

### 24.6. Fairness có giới hạn

Per-tenant admission queues chỉ an toàn nếu tenant identity đủ tin và registry bị giới hạn cardinality. Một attacker không được tạo vô hạn semaphores theo X-Tenant-ID giả.

## 25. DPoP và mTLS trong mô hình Client-per-tenant

Một Client-per-tenant có credential riêng nhưng **Bearer access token bị đánh cắp vẫn có thể bị replay** cho tới exp/revocation, nếu không có sender binding.

### 25.1. Client authentication khác access-token sender binding

- Client mTLS/private_key_jwt chứng minh Client lúc gọi **token endpoint**.
- **mTLS-bound access token** hoặc **DPoP-bound access token** ràng buộc token với key/certificate dùng lúc gọi Resource API.

Có Client authentication mạnh **không mặc nhiên** khiến access token là sender-constrained.

### 25.2. DPoP-bound token

Một introspection response có thể trả:

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "tenant_id": "alpha",
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

RS phải xác minh DPoP proof theo RFC 9449: chữ ký, key thumbprint, htm, htu, ath, iat, jti/nonce, replay và method/resource context.

### 25.3. mTLS-bound token

Nếu metadata có **cnf.x5t#S256**, RS cần đối chiếu certificate thực trình trong TLS connection được xác thực. Chỉ đọc metadata cnf từ cached principal **không chứng minh** caller mới có private key.

### 25.4. Không downgrade scheme

Nếu token đòi DPoP/mTLS proof mà request chỉ có Bearer header hoặc thiếu proof, không được bỏ binding để tiếp tục authorization. Cấu hình opaque Bearer resource server mặc định không tự chứng minh tuân thủ đầy đủ DPoP profile.

### 25.5. Tenant-specific keys

Một Client Alpha có key/certificate riêng giúp giới hạn blast radius credential; nhưng phải có rotation, key loss handling, AS registration controls và revocation of compromised tokens.

### 25.6. Dùng một key cho nhiều tenants?

Nếu cùng Client/key phục vụ nhiều tenants, một sự cố lộ key có thể ảnh hưởng mọi tenants được Client đó cấp quyền. Hãy đánh giá blast radius so với chi phí credential per-tenant.

## 26. Delegation và downstream services: tránh truyền token sai audience/tenant

Một SaaS có thể có nhiều microservices:

~~~text
orders-api -> inventory-api -> billing-api
~~~

Client Alpha có token cho **orders-api**; token đó không mặc định hợp lệ cho inventory-api hoặc billing-api.

### 26.1. Token audience boundaries

~~~text
AT-1: aud=orders-api, tenant=alpha, scope=orders:read
AT-2: aud=inventory-api, tenant=alpha, scope=inventory:read
~~~

Không tự dùng AT-1 ở inventory-api khi audience khác. Hãy xin token cho target resource đúng hoặc dùng token exchange nếu AS hỗ trợ.

### 26.2. Token exchange (RFC 8693)

Một AS có thể hỗ trợ đổi token để cấp downstream access token có audience/scope/tenant giới hạn, không tăng quyền so với actor/grant được phép.

~~~text
orders-api receives user/Client token for Alpha
  -> AS token exchange with policy
  -> inventory access token for Alpha, least privileges
  -> inventory-api introspects and checks Alpha
~~~

### 26.3. Không tự copy X-Tenant-ID thành quyền downstream

Nếu orders-api gửi **X-Tenant-ID: alpha** tới inventory-api, giá trị đó chỉ an toàn nếu là trusted propagated context qua authenticated channel và gắn với authorization token/actor hợp lệ. Dùng riêng header do Client có thể spoof không đủ.

### 26.4. Cross-tenant admin operations

Một internal support tool có thể có nhiệm vụ đặc biệt trên nhiều tenants. Cần explicit high-risk role, step-up, approval/audit hoặc delegated impersonation policy rõ ràng; **không dùng shared Client ROLE_SUPERADMIN không giới hạn** như đường đi tắt.

### 26.5. Sub và actor preservation

Nếu token exchange thay actor semantics, downstream policy phải phân biệt end-user sub, calling service và authorized actor. Không mất audit trail “ai làm gì cho tenant nào”.

## 27. Rate limiting và quotas theo tenant và Client

Client-per-tenant cho phép tách quota theo registration, nhưng một API vẫn cần bảo vệ trước request chưa xác minh.

### 27.1. Hai lớp quota

1. **Pre-auth quota:** theo trusted ingress identity/network/IP/connection và bounded token parsing; chặn random-token flooding.
2. **Post-auth quota:** theo verified issuer+Client+tenant, token scopes và business plan; công bằng giữa tenants.

Không coi untrusted X-Client-ID hoặc X-Tenant-ID là post-auth identity.

### 27.2. Ví dụ policy

~~~yaml
# Example local business policy, not OAuth standard config.
quotas:
  alpha-sync:
    trusted_tenant: alpha
    api_requests_per_minute: 1200
    max_concurrent_exports: 2
  beta-sync:
    trusted_tenant: beta
    api_requests_per_minute: 600
    max_concurrent_exports: 1
global:
  introspection_concurrent_limit_per_rs: 24
~~~

Các số chỉ minh họa. Một token invalid không trở thành Alpha Client chỉ vì HTTP request tự khai alpha-sync.

### 27.3. Quota không đồng nghĩa scope

Client có quota đủ lớn không thể truy cập endpoint cần scope ngoài token. **Throttling** quyết định capacity, **authorization** quyết định được phép thao tác.

### 27.4. Fairness theo AS

Nếu Alpha thuộc AS-A và Beta thuộc AS-B, một AS-A outage không nên chiếm mọi connection threads của AS-B. Cân nhắc per-AS Bulkhead với global cap.

### 27.5. Metrics labels không chứa arbitrary tenant

Số tenants có thể rất lớn. Đừng tạo labels theo raw tenant_id cho mọi time series; dùng aggregate, top-N with controls hoặc logs/audit có retention/RBAC thích hợp.

## 28. Observability: audit Client theo tenant mà không rò bí mật

Các sự kiện security/audit cần trả lời:

- Client nào được đăng ký cho tenant nào?
- Ai duyệt grants/scopes/audiences?
- Token được dùng cho tenant nào và resource nào?
- Những request nào bị chặn vì client–tenant mismatch?
- Có credential leak, unusual token issuance hoặc revocation event không?
- AS introspection có đang timeout hoặc cache stale không?

### 28.1. Event schema minh họa

~~~json
{
  "event": "tenant_resource_authorization",
  "request_id": "req-725e",
  "service": "orders-api",
  "trusted_as_id": "primary-as",
  "verified_client_id": "alpha-sync",
  "verified_tenant_id": "alpha",
  "requested_tenant_id": "beta",
  "required_scope": "orders:read",
  "result": "denied_cross_tenant",
  "policy_version": "orders-v4"
}
~~~

Đây là **audit event minh họa**. Tenant/client IDs và user references cũng là metadata nhạy cảm theo chính sách công ty; chỉ ghi trường cần thiết và bảo vệ quyền đọc/retention. Không log raw token, client secrets, full AS response hoặc DPoP proof.

### 28.2. Metrics có cardinality thấp

| Metric | Gợi ý |
|---|---|
| tenant_authz_denied_total | Group by enum reason/route, không raw token |
| client_tenant_mismatch_total | Theo trusted AS/service |
| introspection_latency_ms | Per trusted AS |
| introspection_unavailable_total | Timeout/5xx/caller-auth error |
| token_wrong_audience_total | Wrong resource |
| client_registration_status_total | Active/suspended/revoked counts |
| credential_rotation_age_days | Theo group, không leak secret |
| token_cache_hit_ratio | Per service/AS aggregate |
| stale_policy_version_rejection_total | Policy drift |
| cross_tenant_access_attempt_total | Chỉ đếm, audit details có RBAC |

### 28.3. Log cả allow và deny một cách chọn lọc

Với exports, admin changes, client registration, grant updates, revoke và tenant deletion, audit nên có actor/action/target/outcome/timestamp. Đừng log toàn bộ request body chứa dữ liệu riêng tư chỉ để điều tra.

### 28.4. Phân biệt invalid token với AS unavailable

AS active=false là tín hiệu credential invalid; AS timeout không chứng minh token chắc chắn inactive. Hai loại lỗi phải có counters/runbooks khác, nhưng đều **không tạo principal** nếu thiếu verified cache còn hạn.

### 28.5. Điều tra cross-tenant incident

Audit trail nên có immutable actor/tenant references và policy decision ID. Nếu phát hiện access nhầm tenant, cần revoke tokens/grants có liên quan, invalidate caches, điều tra resource queries và cập nhật coverage tests.

## 29. Unit tests: kiểm client–tenant binding chính xác

Custom **TenantClientOpaqueTokenIntrospector** ở mục 15 có một hợp đồng đơn giản: chỉ trả principal sau khi delegate xác minh và metadata Client–tenant/audience/exp đúng.

### 29.1. Fixed Clock và helper principal

~~~java
package example.orders.security;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class TenantClientOpaqueTokenIntrospectorTest {

    private static final Clock CLOCK = Clock.fixed(
        Instant.parse("2030-01-01T00:00:00Z"),
        ZoneOffset.UTC
    );

    private static OAuth2AuthenticatedPrincipal principal(
            Object clientId, Object tenantId, Object audience,
            Object expiration) {

        Map<String, Object> metadata = new HashMap<>();

        if (clientId != null) {
            metadata.put("client_id", clientId);
        }
        if (tenantId != null) {
            metadata.put("tenant_id", tenantId);
        }
        if (audience != null) {
            metadata.put("aud", audience);
        }
        if (expiration != null) {
            metadata.put("exp", expiration);
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            "service-alpha-sync",
            metadata,
            List.of(
                new SimpleGrantedAuthority("SCOPE_orders:read")
            )
        );
    }

    private static TenantClientOpaqueTokenIntrospector wrap(
            OpaqueTokenIntrospector delegate) {

        return new TenantClientOpaqueTokenIntrospector(
            delegate,
            Map.of(
                "alpha-sync", "alpha",
                "beta-sync", "beta"
            ),
            "orders-api",
            CLOCK
        );
    }

    @Test
    void acceptsTrustedAlphaClientWithAlphaToken() {
        OAuth2AuthenticatedPrincipal verified = principal(
            "alpha-sync",
            "alpha",
            List.of("orders-api"),
            Instant.parse("2030-01-01T00:05:00Z")
        );

        OpaqueTokenIntrospector delegate = token -> verified;

        OAuth2AuthenticatedPrincipal actual =
            wrap(delegate).introspect("TEST_ALPHA_TOKEN");

        assertSame(verified, actual);
        assertEquals("alpha", actual.getAttribute("tenant_id"));
    }

    @Test
    void rejectsAlphaClientClaimingBetaTenant() {
        OpaqueTokenIntrospector delegate = token -> principal(
            "alpha-sync",
            "beta",
            List.of("orders-api"),
            Instant.parse("2030-01-01T00:05:00Z")
        );

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_WRONG_TENANT"));
    }

    @Test
    void rejectsUnknownClient() {
        OpaqueTokenIntrospector delegate = token -> principal(
            "unknown-client",
            "alpha",
            "orders-api",
            Instant.parse("2030-01-01T00:05:00Z")
        );

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_UNKNOWN"));
    }

    @Test
    void rejectsWrongAudience() {
        OpaqueTokenIntrospector delegate = token -> principal(
            "alpha-sync",
            "alpha",
            List.of("payments-api"),
            Instant.parse("2030-01-01T00:05:00Z")
        );

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_OTHER_API"));
    }

    @Test
    void rejectsAtExpirationBoundary() {
        OpaqueTokenIntrospector delegate = token -> principal(
            "alpha-sync",
            "alpha",
            "orders-api",
            Instant.parse("2030-01-01T00:00:00Z")
        );

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_EXPIRED"));
    }

    @Test
    void propagatesDelegateInactiveTokenFailure() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("inactive");
        };

        assertThrows(BadOpaqueTokenException.class,
            () -> wrap(delegate).introspect("TEST_INACTIVE"));
    }
}
~~~

### 29.2. Phạm vi unit tests

Đây là **fake OpaqueTokenIntrospector trong test** để cô lập logic mapping; nó không gọi AS, không xác minh TLS, không chứng minh rằng Spring FilterChain dùng đúng bean.

### 29.3. Các test còn thiếu nên bổ sung

- client_id missing, empty hoặc kiểu Number.
- tenant_id missing, wrong case, wrong type.
- aud missing, String đúng, Collection chứa đúng, malformed type.
- exp missing, Instant, Long/Integer epoch seconds, String sai kiểu, now=exp.
- Delegate trả principal có SCOPE_orders:read nhưng app không được tự thêm write/admin.
- Client registration thay tenant theo policy version mới.
- Nhiều AS có cùng client_id nhưng khác owner.
- Token từ shared Client bị reject theo **per-tenant Client policy** thay vì cưỡng ép mapping sai.
- Không có raw token trong exception/log.

### 29.4. Test không thể suy Client được AS cấp quyền từ tên

Unit test có thể tạo principal client_id=alpha-sync dễ dàng; chỉ AS integration mới chứng minh Client credentials thực đã được xác thực và token issuer thực sự cấp metadata đó.

## 30. MockMvc và Spring integration: đừng chỉ mock principal

Spring Security Test có thể chèn principal vào SecurityContext:

~~~java
mvc.perform(
    get("/tenants/alpha/orders/123")
      .with(opaqueToken().authorities(
          new SimpleGrantedAuthority("SCOPE_orders:read")
      ))
).andExpect(status().isOk());
~~~

Ví dụ giả định controller/service và fixtures có quyền đọc order. **opaqueToken() helper không mặc định gọi AS hoặc custom TenantClientOpaqueTokenIntrospector**.

### 30.1. Test raw Authorization header

~~~java
mvc.perform(
    get("/tenants/alpha/orders/123")
      .header(
          HttpHeaders.AUTHORIZATION,
          "Bearer TEST_ONLY_ALPHA_TOKEN"
      )
);
~~~

Với **SecurityFilterChain thật**, test bean wrapper/delegate hoặc AS stub, có thể xác minh:

1. Bearer token được trích đúng.
2. Spring sử dụng **TenantClientOpaqueTokenIntrospector**.
3. Delegate được gọi đúng token.
4. Client/tenant/audience/exp policy được áp.
5. Spring principal vẫn có SCOPE_orders:read.
6. Domain query chỉ lấy order thuộc Alpha.
7. Token Alpha gọi tenant Beta bị từ chối.

### 30.2. Test route khác nhau

- GET /tenants/alpha/orders/123 với Alpha token → chỉ pass nếu object authorization đúng.
- GET /tenants/beta/orders/123 với Alpha token → deny, dù cùng scope.
- POST /tenants/alpha/orders với token chỉ orders:read → 403.
- GET endpoint bằng token có aud=payments-api → reject.
- GET endpoint bằng token client_id không nằm registry → reject.
- Endpoint khác chưa match route → vẫn phải có explicit authz policy.
- Request không có Authorization → không được dùng principal từ request trước.

### 30.3. Không coi @ControllerAdvice là đường xử lý mọi lỗi

Lỗi từ BearerTokenAuthenticationFilter có thể bị Spring AuthenticationEntryPoint xử lý trước khi vào controller. Nếu muốn HTTP 503 cho AS unavailable, kiểm **exact SecurityFilterChain + exception mapping** trên version thực.

### 30.4. Method security

Nếu dùng:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
~~~

cần bật **@EnableMethodSecurity** ở nơi phù hợp. Nhưng biểu thức scope chỉ bảo vệ thao tác đọc; **tenant/object ownership** vẫn cần query/domain policy.

### 30.5. Database integration

Dùng fixtures với cùng order ID pattern ở hai tenants (hoặc ID toàn cục khác nhau) và assert queries chỉ trả rows thuộc authenticated tenant. Không chỉ test controller status, mà kiểm dữ liệu trả và side effects.

### 30.6. Không đưa test security bean vào production

Một fake introspector luôn trả ROLE_ADMIN hoặc tenant alpha là **authentication bypass** nếu accidental deploy. Cần profile separation, build/runtime validation và security tests chống cấu hình test-only.

## 31. AS integration, revocation và chaos tests

Unit tests trong JVM không chứng minh AS thực sự bảo đảm Client registration và metadata.

### 31.1. Test token issuance theo grant

Với AS staging:

- alpha-sync có credential đúng → lấy token theo scopes được duyệt.
- alpha-sync credential sai → AS từ chối.
- alpha-sync xin scope vượt registration → từ chối/giới hạn theo AS contract.
- alpha-sync yêu cầu tenant beta → không nhận beta-bound token nếu không có grant.
- beta-sync có owner beta và scope tương ứng.
- shared saas-web dùng Authorization Code + PKCE, user Alpha không được lấy token Beta nếu chưa có membership.
- Redirect URI và PKCE policy được enforce.

### 31.2. Introspection HTTP fixtures

| Kết quả AS | RS cần làm |
|---|---|
| active=true, alpha-sync, tenant alpha, aud orders-api, exp hợp lệ | Có thể tạo principal sau policy |
| active=false | Không tạo authenticated principal |
| active=true nhưng client_id lạ | Reject theo profile per-tenant Client |
| active=true, alpha-sync nhưng tenant beta | Reject |
| active=true, aud payments-api | Reject |
| active=true, exp expired | Reject |
| active=true nhưng thiếu tenant_id required | Reject |
| malformed JSON/type | Không tin metadata |
| AS 401/403 với RS introspection caller | Integration identity/credential error |
| AS 429/500 | Infrastructure failure, fail closed |
| HTTP timeout/TLS cert sai | Không tạo principal |
| Token bị revoke giữa TTL cache | Quan sát lag/invalidation budget |

### 31.3. Test suspended tenant

1. AS phát Alpha token T trong staging.
2. RS đã cache verified T với TTL ngắn.
3. Suspend Alpha và revoke T theo control plane.
4. Verify AS trả inactive hoặc tenant-status policy deny.
5. Kiểm RS không vượt freshness/invalidation budget.
6. Sau reinstatement, token đã revoke không tự active lại nếu AS policy không cho phép.

### 31.4. Rotation incident

Giả lập leak alpha-sync secret. Rotate credential, disable old secret, revoke relevant grants và kiểm alpha-sync không còn lấy token mới bằng secret cũ. Beta-sync vẫn hoạt động.

### 31.5. Multi-AS issuer collision

AS-A và AS-B cùng có client_id=sync. Verify registry/cache/authorization dùng **trusted issuer namespace**, không gán cả hai về cùng tenant.

### 31.6. AS outage và random-token flood

Giả lập AS timeout kết hợp traffic token giả. Expect bounded AS calls, no fallback principal, metrics phân biệt invalid/unavailable, public health routes vẫn chạy theo policy và protected routes không bypass.

## 32. Case study 1: Alpha token truy cập Beta order

### 32.1. Tình huống

Client alpha-sync có access token:

~~~json
{
  "active": true,
  "client_id": "alpha-sync",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Kẻ tấn công biết order ID của Beta và gọi:

~~~http
GET /tenants/beta/orders/987 HTTP/1.1
Authorization: Bearer <ALPHA_ACCESS_TOKEN>
~~~

### 32.2. AS không nhất thiết từ chối introspection

AS có thể trả active=true vì token Alpha hợp lệ, kể cả khi **request của RS** đang nhắm Beta. RFC 7662 response không tự chứa URL/resource row mà caller đang muốn đọc; RS phải làm tenant/object authorization.

### 32.3. Điểm chặn thứ nhất

Decorator kiểm alpha-sync registry owner là alpha, token tenant_id alpha, audience orders-api, exp valid. Nó xác minh token theo profile nhưng **chưa cho truy cập Beta**.

### 32.4. Điểm chặn thứ hai

Domain layer so **verifiedTenantId=alpha** với **requestedTenantId=beta**, deny. Nếu endpoint không có tenant path, repository vẫn query theo tenant Alpha.

### 32.5. Điểm chặn thứ ba

Ngay cả request /tenants/alpha/orders/987 cũng phải kiểm order 987 thật thuộc Alpha và actor được đọc object đó.

### 32.6. Kết luận

**Token hợp lệ là điều kiện xác thực, không phải giấy phép đọc mọi object.** Sai lầm là đặt mọi trách nhiệm phân quyền vào introspection active=true.

## 33. Case study 2: Shared Client và user đổi tenant

### 33.1. Bối cảnh

User-42 dùng saas-web, là:

~~~text
Alpha: ORDER_EDITOR
Beta:  REPORT_VIEWER
~~~

User đang ở Alpha, ứng dụng cache Token A với orders:write. Sau đó user chuyển UI sang Beta.

### 33.2. Lỗi

Frontend chỉ thay tenant selection thành Beta nhưng vẫn gửi Token A của Alpha, hoặc API dùng cache authorization theo **sub=user-42** và giữ orders:write cho Beta.

### 33.3. Ranh giới đúng

- Client kiểm user membership và thực hiện tenant switching flow đã được AS phê duyệt.
- AS cấp/exchange Token B đúng Beta với scope hạn chế.
- RS introspect Token B, kiểm tenant_id Beta và scope tương ứng.
- Database queries/role checks trong Beta không dùng cached roles của Alpha.
- Token A vẫn không có quyền ở Beta chỉ vì saas-web là shared Client.

### 33.4. Tests bắt buộc

- Token A Alpha dùng với Beta path bị deny.
- Token B Beta đọc report được phép nếu role/ownership đúng.
- Token B Beta không có orders:write.
- Quay lại Alpha không dùng Token B làm credential cho Alpha.
- Cache key theo token fingerprint+context, không sub/client_id.

### 33.5. Kết luận

**Shared Client không có một quyền chung cho mọi tenant**. User/session/tenant/grant và token credentials phải được ràng buộc đúng khi chuyển ngữ cảnh.

## 34. Case study 3: leak Client secret và tenant offboarding

### 34.1. Bối cảnh

Một integration alpha-sync bị rò Client secret. Attacker có thể thử lấy tokens mới cho Alpha với scopes Client được cấp.

### 34.2. Rủi ro

- Token mới có thể được phát cho đến khi secret bị disable.
- Tokens đã phát trước đó có thể còn active sau rotation.
- RS positive introspection cache có revocation lag.
- Một shared secret cho nhiều tenants có blast radius lớn hơn.

### 34.3. Phản ứng phù hợp

1. Detect và xác nhận affected client_id, trusted issuer và tenant.
2. Disable/revoke compromised Client credential.
3. Provision credential/certificate mới theo secure channel.
4. Revoke relevant tokens/grants nếu AS hỗ trợ.
5. Invalidate RS positive cache hoặc đảm bảo TTL/budget chặt.
6. Review issued scopes/audiences trong incident window.
7. Audit access và cross-tenant attempts; không log raw tokens.
8. Test Beta Client không bị ảnh hưởng.
9. Cập nhật policy/rate limits và hậu kiểm.

### 34.4. Lưu ý khi offboard tenant

Nếu Alpha bị xóa, không tái sử dụng tenant ID và không để existing Client registration/refresh grants sống mãi. Cần retention/audit chính sách phù hợp cùng data deletion process.

### 34.5. Kết luận

**Credential rotation, token revocation và RS cache invalidation là ba hành động khác nhau**; phải phối hợp cả ba khi cần chặn quyền ngay.

## 35. Những anti-pattern khi quản lý OAuth Client theo tenant

| Anti-pattern | Hậu quả | Phương án kiểm soát |
|---|---|---|
| Coi client_id chính là tenant_id | Shared Client truy cập sai tenant | Explicit tenant binding từ AS/policy |
| Suy tenant từ prefix client_id | Naming collision, spoofing | Trusted registration registry |
| Cho Client tự khai tenant_id khi xin token | Cross-tenant issuance | AS kiểm tenant grant |
| Tin X-Tenant-ID là identity | Header spoofing | Verified token context + compare target |
| Tin HTTP Host là quyền tenant | Cross-tenant host routing | Host là target, không là authorization |
| Chỉ kiểm active=true | Dùng token sai aud/scope/tenant | Kiểm đầy đủ token + domain |
| Bỏ audience | Cross-resource token reuse | Enforce aud/resource |
| Dùng refresh token làm access token | Token-type confusion | AS–RS access-token profile |
| Dùng ID token tại Resource API | Nhầm authentication với authorization | OAuth access token |
| Client Credentials token tự coi là user | Ownership/role sai | Actor profile theo grant |
| Shared Client có global ROLE_ADMIN | Blast radius lớn | Tenant-scoped policy/role |
| Dùng ROLE_TENANT_ADMIN mà bỏ tenant | Admin Alpha thành admin Beta | Role và tenant context |
| Scope orders:read tự cho đọc mọi order | BOLA/IDOR | Tenant-filtered queries + object authz |
| Query order chỉ theo ID | Trả nhầm tenant row | Query by id AND verified tenant |
| Token Alpha gọi /tenants/beta và được xử lý | Cross-tenant access | Compare verified vs requested tenant |
| Client A/B cùng tên ở hai AS bị gộp | Wrong identity/registration | Issuer+client compound key |
| Chọn introspection URI từ Client header | SSRF, token leakage | Trusted AS routing |
| Trust metadata từ AS HTTP không TLS | Forged claims | HTTPS/TLS + caller authentication |
| Cache principal theo sub | Scope/tenant của token khác bị mượn | Per-token HMAC key + context |
| Cache theo shared client_id | Tenant Alpha/Beta trộn | Per-token/tenant policy |
| Cache key raw Bearer token | Lộ credential | HMAC-SHA256 fingerprint |
| Cache indefinite positive result | Revoke/exp không có tác dụng | Bounded TTL+invalidation |
| Cache không gắn policy version | Quyền cũ tồn tại sau thay đổi | Version/evict/recheck |
| AS timeout → return fallback principal | Authentication bypass | Fail closed |
| Dùng stale cache vô hạn khi AS outage | Revoked tokens còn được chấp nhận | Hard TTL và freshness budget |
| Rotate Client secret nhưng không revoke tokens | Leaked tokens vẫn active | Credential+token lifecycle |
| Offboard tenant nhưng giữ Client grants | Tích hợp cũ vẫn truy cập | AS revoke + RS policy |
| Tenant ID cũ được tái sử dụng | Stale token/cache gắn owner khác | Immutable IDs/tombstones |
| DPoP cache hit bỏ kiểm proof | Key binding bypass | Per-request sender proof |
| Client mTLS auth bị coi là AT binding | Token theft vẫn replay | Certificate-bound AT nếu cần |
| Multi-AS dùng cùng credential/connection pool | Noisy neighbor/identity confusion | Per-AS isolation và trust |
| Rate limit theo untrusted tenant header | Dễ bypass/doS registry | Pre-auth quotas + post-auth identity |
| Mọi request lỗi đều trả 401 invalid_token | Che AS outage, gây refresh storm | Error taxonomy/HTTP mapping |
| Chỉ test MockMvc opaqueToken() | Bỏ qua introspector filter | Raw-header/integration tests |
| Không bật method security dù dùng @PreAuthorize | Route thiếu check | @EnableMethodSecurity/test |
| Dùng ThreadLocal tenant mà không cleanup | Cross-request tenant bleed | Context lifecycle/explicit parameters |
| Ghi raw token/Client secret vào log | Credential leak | Structured safe audit |
| Chỉ test happy path Alpha | Beta/unknown/multi-AS bugs lọt | Negative multi-tenant test matrix |

### 35.1. Bốn câu hỏi review bảo mật

Trước khi đưa một Client-per-tenant integration vào production, hãy trả lời:

1. **Client identity:** Ai xác minh Client thuộc tenant nào?
2. **Token validity:** AS nào xác minh token, audience/scope/expiration ra sao?
3. **Resource authorization:** Tài nguyên thực sự thuộc tenant nào và actor có quyền trên record không?
4. **Lifecycle:** Khi tenant/Client bị revoke, cache và downstream services ngừng chấp nhận quyền sau bao lâu?

### 35.2. Mối nguy lớn nhất không chỉ là token giả

Nhiều vụ cross-tenant access xảy ra với **token hoàn toàn hợp lệ**, nhưng service áp scope trên tài nguyên của tenant sai. Do vậy phải kiểm data-level authorization riêng, không hy vọng introspection là giải pháp duy nhất.

## 36. Ma trận kiểm thử toàn diện: Client theo tenant

| Tình huống | Kết quả cần có |
|---|---|
| Alpha Client đúng credential, đúng allowed grant | AS có thể phát token Alpha theo policy |
| Alpha Client sai secret/certificate | Token endpoint từ chối |
| Alpha Client xin tenant Beta không có grant | AS không cấp Beta-bound token |
| Alpha Client xin scope vượt allowlist | AS từ chối/hạn scope theo contract |
| Alpha Client xin resource không được phép | AS từ chối/hạn audience |
| Beta Client xin token Beta đúng scope | Có thể thành công |
| Suspended Client xin token | Reject |
| Revoked Client credential dùng lại | Reject |
| Credential rotated, old token còn hạn | Theo revocation policy; không tự hết hạn |
| Client-only token không có user sub | Không tự coi invalid khi machine profile cho phép |
| User-only endpoint nhận machine token | Reject theo actor profile |
| Shared saas-web user Alpha vào Alpha | Chỉ pass khi AS grant và domain đúng |
| Shared saas-web user Alpha vào Beta không có membership | Reject |
| User thuộc Alpha/Beta nhưng roles khác | Không mượn role/scope cross-tenant |
| Tenant switching vẫn dùng token tenant cũ | Deny |
| Same client_id nhiều tokens khác scope | Cache/authorization độc lập |
| Same sub nhiều tokens khác tenants | Không gộp principal/permissions |
| Multi-AS cùng client_id khác tenant | Tách namespace issuer+client |
| AS URI do Client gửi | Không được sử dụng |
| AS introspection active=false | Không authenticated principal |
| AS active=true nhưng client_id lạ | Reject theo per-tenant registry policy |
| AS active=true, Alpha Client + tenant Beta | Reject |
| AS active=true, đúng Client/tenant nhưng aud=payments-api | Reject |
| AS active=true, exp=now | Reject |
| AS response missing tenant_id khi required | Reject |
| AS response missing client_id khi required | Reject |
| AS response aud/exp sai kiểu | Reject |
| Token class là refresh/ID token | Không dùng thay access token |
| Alpha token gọi /tenants/beta | Domain deny |
| Alpha token gọi /tenants/alpha nhưng row thuộc Beta | Query/filter deny |
| Alpha token đúng tenant/scope nhưng không được xem order | Object-level deny |
| Alpha token chỉ orders:read dùng POST write | 403/deny |
| Alpha admin role gọi Beta | Không áp quyền Alpha tại Beta |
| Domain query thiếu tenant filter | Security test phát hiện |
| Row-level security context bị rò request sau | Test fail |
| AS timeout | Fail closed nếu không có verified cache còn hạn |
| AS 401 cho RS introspection caller | Integration error; không cấp principal |
| AS HTTP 500/429 | Validation unavailable, bounded retry |
| AS TLS certificate sai | Không tin response |
| Cache key theo sub/client_id | Test phát hiện scope/tenant confusion |
| Cache key theo HMAC token+context | Không lộ raw token |
| Cache entry qua exp | Reject |
| Cache entry sau revocation | Lag trong budget hoặc invalidated |
| Cache entry sau tenant suspend | Deny theo policy thời hạn |
| Cache policy version đổi | Invalidate/revalidate |
| DPoP proof sai/hết hạn/jti replay | Reject |
| mTLS cert không match binding | Reject |
| Same token khác audience resource | Không cache reuse sai |
| Client Alpha làm random-token flood | Global/AS rate/bulkhead control |
| Beta traffic trong AS-A outage | Không bị AS-B ảnh hưởng vượt budget |
| Scale replicas | Aggregate AS quota được kiểm |
| MockMvc opaqueToken() | Chỉ test principal/authz giả lập |
| MockMvc raw Authorization header | Filter dùng custom introspector |
| Production bean nhầm standard introspector | Integration test phát hiện |
| Log error có raw token hoặc secret | Security test fail |
| Offboarding Client Alpha | Grants/revocation/audit đồng bộ |
| Tenant Alpha merge/split/migrate | Old token không tự có quyền tenant mới |

### 36.1. Ba tầng kiểm thử

~~~text
UNIT:
  Client-to-tenant registry validation
  Audience/exp/schema checks
  Wrong tenant/client/profile negative cases
  Domain tenant compare and object-level policy

SPRING INTEGRATION:
  Real SecurityFilterChain + raw Authorization header
  Custom introspector bean really invoked
  Scope/method rules + tenant-filtered repositories
  HTTP failure handling and no cross-request context bleed

AS + INFRA + CHAOS:
  Real or staging token endpoint/introspection
  Client registration and credential rotation
  Issuer namespace, revocation/cache propagation
  TLS/AS outage, token flood, multi-replica quotas
~~~

### 36.2. Không dùng production credentials trong test

Dùng synthetic tokens hoặc staging AS có quyền thấp. Không copy production Client secret, raw access token, refresh token hoặc private key vào test fixtures/CI logs.

## 37. Checklist đưa Client-per-tenant vào production

### 37.1. Mô hình tenant và OAuth Client

- [ ] Đã chọn rõ per-tenant Client, shared Client hay multi-AS/realm.
- [ ] Tenant ID canonical, immutable và có namespace khi cần.
- [ ] Client ID không được coi là tenant ID mặc định.
- [ ] Một tenant có thể có nhiều Clients với scopes khác nhau.
- [ ] Shared Client có chính sách tenant switching rõ.
- [ ] User có nhiều tenants không làm lẫn roles/grants.
- [ ] Client Credentials và delegated user token profiles tách biệt.
- [ ] Mapping Client owner có trusted registry/source-of-truth.
- [ ] Multi-AS registry key gồm issuer và client ID.
- [ ] AS URI/tenant routing không dựa vào untrusted request URL.

### 37.2. Token issuance và validation

- [ ] AS xác thực Client/token grant trước khi phát opaque token.
- [ ] AS chỉ cấp tenant grants đúng registration/membership.
- [ ] Scopes và audience bị giới hạn theo policy.
- [ ] RS delegate introspection với AS đáng tin, qua TLS.
- [ ] RS introspection caller credentials được bảo vệ và rotate.
- [ ] active, client_id, tenant_id, aud, exp/token class có hợp đồng rõ.
- [ ] Missing required metadata fail closed.
- [ ] Không tin claim tenant/role tự khai từ HTTP header/query/path.
- [ ] Token của resource khác không được dùng tại orders-api.
- [ ] Access token không bị nhầm với ID/refresh token.
- [ ] Authenticated principal không được tạo khi AS unavailable mà thiếu verified state.

### 37.3. Authorization tại Resource Server

- [ ] HTTP/method rules kiểm đúng SCOPE_ authorities.
- [ ] Tenant target so với verified tenant grant.
- [ ] Database query ràng buộc tenant_id với object key.
- [ ] Domain ownership/relationship được kiểm riêng.
- [ ] Role admin không tự áp cross-tenant.
- [ ] Các endpoints export/batch/admin có policy nhạy cảm.
- [ ] API Gateway headers không bị external Client giả mạo.
- [ ] Không có direct backend bypass đường trusted boundary.
- [ ] Tenant context không rò qua ThreadLocal/session/cache.
- [ ] Sender-constrained token cần per-request proof validation.

### 37.4. Lifecycle, caching và resilience

- [ ] Onboarding/grants có approval và audit.
- [ ] Credentials per tenant được bảo vệ, có lịch rotation.
- [ ] Old tokens/grants được xử lý rõ khi secret bị rotate.
- [ ] Tenant/client suspend/revoke propagation có SLO.
- [ ] Offboarding không để registrations/grants active vô hạn.
- [ ] Tenant IDs không được tái dùng làm owner mới.
- [ ] Positive introspection cache theo token fingerprint + trust context.
- [ ] Cache TTL không vượt exp và revocation budget.
- [ ] Tenant/policy changes có invalidation/versioning.
- [ ] Không cache principal theo sub hoặc shared client_id.
- [ ] No stale cache beyond hard security TTL khi AS outage.
- [ ] Bulkhead/rate limiter bảo vệ AS khỏi noisy neighbors.
- [ ] AS cluster quotas tính đủ tất cả RS replicas.
- [ ] DPoP/mTLS proof không bị bypass trên cache hits.

### 37.5. Tests, monitoring và incident response

- [ ] Unit test client Alpha + tenant Beta mismatch.
- [ ] Test shared Client đổi tenant và role giới hạn.
- [ ] Test multi-AS client_id collisions.
- [ ] Test missing/expired/wrong audience/token class.
- [ ] Test real SecurityFilterChain và domain query.
- [ ] Test revoke/suspend/rotation và cache propagation.
- [ ] Test AS timeout, TLS errors và inactive tokens.
- [ ] Test unique-token floods và per-AS isolation.
- [ ] Monitoring tenant mismatches/denied outcomes.
- [ ] Logging/audit không chứa raw credentials.
- [ ] Có runbook credential compromise và tenant offboarding.
- [ ] Javadoc/Spring Security BOM được đối chiếu theo version triển khai.

## 38. Câu hỏi tự kiểm tra và bài tập

### 38.1. Câu hỏi khái niệm

1. Tenant khác OAuth Client như thế nào?
2. Có thể có nhiều Clients trong một tenant không?
3. Một Client có thể phục vụ nhiều tenants không?
4. Vì sao client_id không mặc định là tenant_id?
5. Khi nào per-tenant Client có lợi hơn shared Client?
6. Khi nào nên cân nhắc per-tenant AS/realm?
7. Multi-AS cần namespace client_id và sub theo issuer vì sao?
8. Opaque token cần RS xác minh thế nào theo RFC 7662?
9. active=true có bảo đảm token dùng được ở mọi tenant không?
10. client_id, scope, aud, exp, iss và tenant_id có cùng mức chuẩn hóa không?
11. tenant_id trong introspection có bắt buộc theo RFC 7662 không?
12. Registry client_id→tenant lấy từ nguồn nào mới đáng tin?
13. Vì sao không được tự suy tenant từ prefix client_id?
14. Header X-Tenant-ID có vai trò gì và không chứng minh gì?
15. Tenant trong URL khác verified tenant grant như thế nào?
16. Vì sao domain query chỉ theo orderId có nguy cơ BOLA?
17. Cách query theo orderId và tenantId giúp ích gì?
18. ROLE_TENANT_ADMIN của Alpha có áp trên Beta không?
19. Client Credentials token có nhất thiết đại diện end-user không?
20. Shared Client dùng Authorization Code+PKCE cần kiểm membership ở đâu?
21. Vì sao PKCE không thay tenant authorization?
22. Khi user chuyển Alpha→Beta, có thể giữ token Alpha không?
23. Token audience và tenant grant có thay thế nhau không?
24. Vì sao Client secret rotation không revoke existing access tokens?
25. Tenant suspend cần cập nhật những lớp nào?
26. Cache theo sub/client_id có thể dẫn tới lỗi nào?
27. Cache TTL theo exp khác revocation lag như thế nào?
28. AS timeout có làm token inactive không? Có được cấp principal không?
29. Per-tenant quotas từ header chưa xác minh có vấn đề gì?
30. DPoP/mTLS sender binding khác Client authentication thế nào?
31. Token exchange hỗ trợ downstream audience restriction thế nào?
32. Cần test nào để chứng minh custom introspector thực sự được Spring gọi?
33. Vì sao MockMvc opaqueToken() không test introspection HTTP thật?
34. Incident cross-tenant token misuse cần audit những trường gì?
35. Tenant merge/split có khiến tokens cũ tự áp cho tenant mới không?
36. Cần biện pháp nào để tránh issuer/client namespace collision?

### 38.2. Bài tập: chọn mô hình Client

Một SaaS có:

- 2.000 tổ chức khách hàng.
- Mỗi tổ chức có 1–5 batch integration workloads.
- Một ứng dụng web chung cho người dùng thuộc nhiều tổ chức.
- Orders và Reports APIs có audiences riêng.
- Doanh nghiệp yêu cầu suspend từng tenant độc lập.

Hãy đề xuất mô hình Client cho **batch workloads** và **web app**. Phân tích credential isolation, onboarding cost, tenant switching, OAuth grant, AS issuance policy, aud/scope, revocation và RS cache.

**Gợi ý:** Có thể dùng per-tenant confidential Clients cho batch integrations và shared Client cho web user flow; phải chứng minh trusted tenant grants ở cả hai đường, không coi đây là lựa chọn duy nhất.

### 38.3. Bài tập: tìm lỗ hổng cross-tenant

~~~java
@GetMapping("/tenants/{tenant}/orders/{orderId}")
Order read(@PathVariable String tenant,
           @PathVariable long orderId,
           Authentication auth) {

    if (auth.getAuthorities().stream().anyMatch(
            a -> a.getAuthority().equals("SCOPE_orders:read"))) {
        return repository.findById(orderId).orElseThrow();
    }
    throw new AccessDeniedException("No scope");
}
~~~

Hãy xác định:

- Không so trusted token tenant với requested tenant.
- Không kiểm row tenant.
- Không kiểm actor ownership.
- Không áp Client/tenant binding policy tại domain.
- Chỉ dựa scope để truy cập mọi order.

Viết lại query theo **verified tenant context + order ID** và thêm authorization policy theo actor.

### 38.4. Bài tập: Client compromise

alpha-sync secret bị lộ lúc 10:00; token TTL 15 phút; RS cache introspection 30 giây. Thực hiện timeline:

1. Lúc nào chặn secret cũ lấy token mới?
2. Những existing tokens nào cần revoke?
3. Cache có thể còn cho revoked token qua trong bao lâu theo điều kiện nào?
4. Có cần kiểm tenant-status riêng cho exports/admin không?
5. Beta integration có cần bị ảnh hưởng không?

Không trả lời bằng “rotate secret là đủ”; phân biệt ba lifecycle: **Client credential, access token, verified cache**.

### 38.5. Bài tập: thiết kế test matrix

Tạo fixtures Alpha/Beta/Unknown, gồm:

~~~text
client alpha-sync:
  tenant alpha, scope orders:read

client beta-sync:
  tenant beta, scope orders:read orders:write

shared saas-web user-42:
  token A tenant alpha, scope orders:write
  token B tenant beta, scope reports:read
~~~

Chạy tests token Client/tenant mismatch, wrong audience, inactive, exp, missing metadata, wrong row tenant, missing role, AS outage và cache isolation.

**Ghi nhớ:** **OAuth Client không phải tenant**, và **opaque access token active=true không tự cấp quyền trên mọi tenant**. Trong mô hình Client-per-tenant, AS nên cấp grants và token theo trusted Client registration/tenant owner; RS dùng introspection kiểm verified client_id, tenant_id custom, audience, expiration và scope, sau đó kiểm **requested tenant và database object tenant** ở domain layer. Với shared Client, Client ID không giúp phân biệt tenants; phải có verified user membership/token tenant grant. Tenant switching, secret rotation, revocation, caching và multi-AS phải có policies riêng. **Không tin tenant từ header/URL như bằng chứng quyền, không cache principal theo client_id/sub, và không tạo principal fallback khi AS không khả dụng.**

## Tài liệu chính thức và tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth Clients, authorization grants, access tokens và Client Credentials.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, client_id, scope, aud, exp, iss, sub và caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential và protected resource errors.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke tokens/grants.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): ràng buộc code với Client khởi tạo flow.
- [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591): registration metadata/protocol; per-tenant policy là thiết kế riêng.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT Client assertion profile.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target audience/resource restrictions.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegated/act-as downstream tokens.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS authentication và access-token binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof validation và replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth security best practices.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): Spring introspection and authorities.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): custom introspector contract.
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): standard HTTP introspection.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @EnableMethodSecurity và @PreAuthorize.
- [Spring Security — MockMvc OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken() test helper.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization (BOLA) và access control.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege, object-level checks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): bảo vệ secrets và metadata trong logs.

**Lưu ý phiên bản và phạm vi:** Ví dụ Java/Spring Security mô tả một hệ dùng introspection với **AS đáng tin**, trong đó **client_id, tenant_id, aud và exp** là required theo **hợp đồng riêng của RS**; đây không phải tuyên bố RFC 7662 bắt buộc mọi field như vậy. Spring Security builders, claim conversion, error handling và bean auto-configuration khác nhau theo version/BOM; phải kiểm Javadoc, chạy unit/integration/AS tests và review multi-tenant data authorization trước production. Đây là bài knowledge viết ở **STEP 4**; Content QA chuyên môn và đồng bộ các bài học khác thuộc STEP 6, không thực hiện trong phạm vi này.
