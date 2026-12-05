# Issuer theo tenant trong hệ thống OAuth 2.0 opaque access token

**Chương:** Multi-tenant  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong một hệ thống **multi-tenant**, nhiều tổ chức/khách hàng có thể cùng sử dụng Orders API, Payments API hoặc một nền tảng SaaS. Mỗi tenant có thể có **Authorization Server (AS)** riêng, một **issuer** riêng trong cùng AS, hoặc cùng chia sẻ issuer nhưng được phân vùng bằng metadata bổ sung. Với **opaque access token**, Resource Server (RS) thường **không thể đọc token để biết issuer**. RS cần xác định **trust domain phù hợp trước khi introspect**, gọi đúng endpoint bằng **credential của RS được phép**, rồi kiểm tính hợp lệ và ngữ cảnh issuer/tenant/audience của metadata nhận về.

**“Issuer theo tenant”** không chỉ là lấy một `tenantId` từ HTTP request để ghép thành URL `/introspect`. Đó là vấn đề **định tuyến xác thực và cô lập quyền**: ai được chỉ định issuer, token được phép đến AS nào, kết quả `active:true` có tương ứng với tenant của tài nguyên hay không, và cache/thu hồi/quyền dữ liệu được ngăn trộn xuyên tenant như thế nào?

Bài học kết nối chủ đề với **OAuth 2.0 Token Introspection (RFC 7662)**, **Spring Security `OpaqueTokenIntrospector`**, nhiều `SecurityFilterChain`/`AuthenticationManagerResolver`, issuer metadata, `sub`/`aud`/`scope`/`tenant_id`, expiration/revocation, caching, resilience, mTLS/DPoP, bảo mật API Gateway và kiểm thử bảo vệ dữ liệu xuyên tenant. Ví dụ lấy một nền tảng SaaS Orders API có hai tenant **Acme** và **Globex**; tất cả URI, keys và credentials chỉ là dữ liệu học tập.

> **Phạm vi kỹ thuật:** Spring Security **Servlet Resource Server** các nhánh 6.5+/7.x; Java 17+. Các API và builder có thể thay đổi theo BOM. Bài mô tả hai cơ chế triển khai: **một số tenant cố định với filter chains riêng**, và **nhiều tenant động với resolver dựa trên allowlist**. Với WebFlux, dùng các API reactive riêng; không sao chép `HttpServletRequest` hay `SecurityFilterChain` của Servlet.

## 1. Issuer là gì trong OAuth 2.0 multi-tenant?

**Issuer** là danh tính logic của Authorization Server hoặc miền phát hành token theo hợp đồng triển khai. Một tenant có thể có issuer độc lập:

```text
Tenant Acme:
    issuer = https://login.example.test/realms/acme

Tenant Globex:
    issuer = https://login.example.test/realms/globex
```

Hoặc nhiều tenants cùng dùng **một issuer**:

```text
Shared issuer:
    https://auth.example.test

Tokens:
    tenant_id = "acme"
    tenant_id = "globex"
```

**Tenant và issuer không phải hai tên gọi khác nhau cho cùng một khái niệm.** Tenant đại diện cho ranh giới dữ liệu/khách hàng. Issuer xác định authority phát hành; quan hệ có thể một–một, nhiều–một hoặc thay đổi theo migration. Cần thiết kế **tenant registry** mô tả quan hệ này, không tự suy từ chuỗi hostname.

### Các định danh liên quan

| Giá trị | Mô tả | Điều nó **không** chứng minh |
|---|---|---|
| **Issuer `iss`** | Identifier của AS/miền phát hành khi có metadata theo hợp đồng. | Không tự xác định tenant nếu nhiều tenant cùng issuer. |
| **`tenant_id`** | Extension tùy AS/RS xác định tenant dữ liệu. | Không có nghĩa caller sở hữu mọi object thuộc tenant đó. |
| **`sub`** | Subject của access token. | Không phải username/email và không mặc định unique toàn SaaS. |
| **`client_id`** | OAuth Client được cấp token. | Không phải issuer, RS identity hoặc user ID. |
| **`aud`** | Audience/API được cấp token. | Không tự chứng minh đúng tenant. |
| **`scope`** | Các quyền thao tác được cấp. | Không tự chứng minh quyền đối với đơn hàng cụ thể. |
| **RS introspection credential** | Credential RS→AS để gọi `/introspect`. | Không phải credential của người dùng/Client ban đầu. |

### Phân biệt issuer metadata với `iss` của JWT

Với JWT, `iss` nằm trong payload có thể đọc được, nhưng **phải được xác minh chữ ký, thuật toán, key, issuer, audience và thời gian** trước khi coi claims đáng tin. Với opaque token, RS thường **không có payload claims để đọc**; `iss`, nếu AS cung cấp, xuất hiện **sau introspection**.

**Không áp dụng mẫu “decode token → lấy `iss` → chọn AS” của JWT một cách máy móc cho opaque token**. Cũng không coi bất kỳ chuỗi giống JWT nào là JWT đã xác thực.

## 2. Hai mô hình chính: issuer riêng và issuer chung

| Mô hình | Acme | Globex | Điều kiện authorization |
|---|---|---|---|
| **Issuer per tenant** | `https://login.example.test/realms/acme` | `https://login.example.test/realms/globex` | Chọn AS tương ứng; đối chiếu `iss` nếu hợp đồng cung cấp; kiểm `aud`, subject và quyền tenant. |
| **Shared issuer, tenant extension** | `iss=https://auth.example.test`; `tenant_id=acme` | `iss=https://auth.example.test`; `tenant_id=globex` | Kiểm cùng issuer nhưng **bắt buộc thêm `tenant_id` đã xác minh**. |
| **Hybrid migration** | Acme sang issuer mới | Globex ở issuer cũ | Registry có version, token issuance/migration contract, không tự fallback sang AS khác. |

**Không có mô hình nào tự động tốt nhất.** Issuer per tenant giúp phân tách cấu hình và cấp quyền introspection rõ hơn nhưng làm tăng AS configuration/operational overhead. Shared issuer đơn giản hơn nhưng yêu cầu tenant binding mạnh ở mọi RS và policy tránh nhầm namespace.

### Ví dụ token của Acme

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "tenant_id": "acme",
  "exp": 2000000600
}
```

### Ví dụ token của Globex

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/globex",
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "tenant_id": "globex",
  "exp": 2000000600
}
```

Hai token có cùng `sub=usr_17` nhưng **không được hiểu là cùng một người** nếu issuer/tenant khác. Định danh ổn định cho authorization cần có **namespace** theo hợp đồng, ví dụ `(issuer, tenant_id, sub)` hoặc một internal actor mapping đã được xác minh.

## 3. Bài toán cốt lõi: phải chọn AS trước khi biết token active

Một opaque token có thể trông như:

```text
opa_0o8q1Y-example-opaque-random-credential
```

Không có quy tắc OAuth nào bảo đảm token chứa `iss`, `tenant`, `kid` hoặc JSON. RS cần **một cách đáng tin để biết endpoint nào được phép nhận bearer credential đó**.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant G as API Gateway
    participant R as Orders RS
    participant T as Trusted Tenant Registry
    participant A as Acme Authorization Server
    C->>G: GET /t/acme/orders/42 + Bearer A
    G->>R: Route đã xác định /t/acme/orders/42
    R->>T: Lookup fixed route tenant=acme
    T-->>R: Acme AS endpoint, RS credential, issuer, audience
    R->>A: POST /introspect token=A; Acme RS credential
    A-->>R: active=true, iss=Acme, tenant_id=acme, aud=orders
    R->>R: Validate issuer, tenant, audience, scope, owner
    R-->>C: Data only if all checks pass
```

### Hai giai đoạn kiểm tin cậy

1. **Pre-introspection routing:** quyết định **AS nào được phép nhận raw token**, dựa trên một allowlisted resource route và trust configuration. Đây **chưa phải xác thực bearer token**.
2. **Post-introspection validation:** xác minh token **đang active và thuộc issuer/tenant/audience tương ứng**, sau đó mới quyết định scope và quyền object.

**Một path tenant do Client có thể gõ được không tự chứng minh caller thuộc tenant đó.** Path chỉ **chọn một resource/trust boundary đã cấu hình**; nếu Client gửi token Globex vào path Acme, phải bị từ chối. Với môi trường có yêu cầu token không được gửi sang trust domain khác, còn cần **trusted tenant routing** hoặc cơ chế discovery/token envelope được thiết kế riêng để chống token egress sai AS.

## 4. Vì sao không được cho Client chỉ định introspection URI?

Một anti-pattern:

```http
GET /orders/42 HTTP/1.1
Authorization: Bearer opa_SECRET_TOKEN
X-Issuer: https://evil.example.test/introspect
```

```text
BAD:
    introspection_uri = request.getHeader("X-Issuer")
    HTTP POST introspection_uri with raw access token
```

Hậu quả:

- **SSRF:** caller buộc RS gửi HTTP request đến địa chỉ nội bộ hoặc domain do attacker kiểm soát.
- **Token exfiltration:** raw bearer token có thể bị gửi sang endpoint của attacker.
- **RS credential leak:** nếu code dùng cùng HTTP Basic/client assertion với URL tùy ý, credential introspection cũng bị lộ.
- **Issuer mix-up:** token được AS không đáng tin đánh dấu active và sinh principal giả.
- **Cross-tenant disclosure:** token tenant A bị chuyển sang AS tenant B.

**Định tuyến chỉ được tra từ registry/allowlist có owner đáng tin**. Nếu request mang `tenantSlug`, coi đó là một **route selector chưa được xác thực**, không phải toàn bộ sự thật về token. Không bao giờ ghép hostname do Client đưa thành introspection URL một cách tự do.

### Ví dụ cấu hình allowlist

```yaml
app:
  oauth:
    tenants:
      acme:
        expected-issuer: https://login.example.test/realms/acme
        introspection-uri: ${ACME_INTROSPECTION_URI}
        client-id: ${ACME_RS_CLIENT_ID}
        client-secret: ${ACME_RS_CLIENT_SECRET}
        expected-audience: api://orders
      globex:
        expected-issuer: https://login.example.test/realms/globex
        introspection-uri: ${GLOBEX_INTROSPECTION_URI}
        client-id: ${GLOBEX_RS_CLIENT_ID}
        client-secret: ${GLOBEX_RS_CLIENT_SECRET}
        expected-audience: api://orders
```

`app.oauth.tenants.*` là **properties do ứng dụng tự định nghĩa**, không phải Spring Boot built-in multi-tenant introspection configuration. Mỗi entry phải được bind/validate và dùng để tạo HTTP client/introspector đúng quyền. Secrets lấy từ Secret Manager/đường cấu hình bảo mật; **không commit mật khẩu thật**.

## 5. `iss` trong introspection response không phải field bắt buộc

Theo **RFC 7662**, response introspection hợp lệ phải chứa **Boolean `active`**. Nhiều field khác, bao gồm `iss`, `aud`, `scope`, `sub`, `client_id` và `exp`, là optional theo tiêu chuẩn, dù một ứng dụng có thể **bắt buộc** một tập metadata theo hợp đồng AS–RS.

### Response có issuer

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

### Response thiếu issuer

```json
{
  "active": true,
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

Nếu RS đã định nghĩa policy **bắt buộc `iss` và `tenant_id`**, response thứ hai phải bị từ chối (hoặc được xử lý lỗi hợp đồng) chứ không “tự điền issuer từ request” để cho qua.

### Khi AS không trả `iss` thì có cách nào hợp lệ?

Có thể có **hợp đồng riêng** rằng:

1. Introspection URL cố định thuộc một AS/issuer đã xác thực bằng HTTPS;
2. RS credential chỉ được AS cho phép nhìn token thuộc issuer/tenant phù hợp;
3. AS bảo đảm response `active:true` từ endpoint đó tương đương token phát bởi issuer đó;
4. Audience và tenant data vẫn được enforce ở RS hoặc bằng một bằng chứng có thẩm quyền khác.

Nếu tất cả điều kiện đã được **kiểm chứng**, ứng dụng có thể xác định provenance từ **kênh AS đã xác thực**, thay vì bắt field `iss`. **Không giả định hợp đồng này tồn tại** chỉ vì một URI có tên realm. Khi yêu cầu issuer proof ở level claims, hãy yêu cầu AS trả `iss` và **fail closed** nếu vắng.

### Sai lầm nghiêm trọng

```text
if response.active == true:
    response.iss = requestedTenant.issuer  // tự gắn issuer do request chọn
    authenticate()
```

Điều này **không chứng minh issuer**; nó chỉ sao chép kỳ vọng của caller và có thể che một AS misconfiguration hoặc token mix-up.

## 6. Trạng thái `active:false` và quyền introspection theo tenant

Ví dụ AS Acme nhận token Globex:

```json
{"active":false}
```

`active:false` **không nhất thiết nghĩa token không tồn tại hoặc đã revoke**. AS có thể trả inactive khi RS không được phép biết thông tin token. RFC 7662 cho phép AS giới hạn metadata dựa trên quyền bên introspect.

Vì thế:

- **Không thử thêm Globex AS sau khi Acme trả false** chỉ vì token có thể thuộc tenant khác.
- **Không cache marker inactive toàn cluster** theo raw token rồi từ chối token tương tự ở các issuer/RS trust domains khác.
- **Không suy “Globex token revoked” từ phản hồi của Acme**.
- Không yêu cầu user/client gửi token tới nhiều AS cho tới khi một nơi nói `active:true`.
- Không biến AS HTTP 401/403/429/5xx/timeout thành `active:false`.

### Bảng xử lý kết quả

| Kết quả | Ý nghĩa đáng tin | Xử lý |
|---|---|---|
| HTTP 200 + `active:true`, issuer/aud/tenant khớp | AS công nhận token đúng scope của tenant đang xử lý. | Tiếp tục kiểm scope/quyền đối tượng. |
| HTTP 200 + `active:true` nhưng `iss` sai | Sai ranh giới issuer hoặc misconfiguration. | **Từ chối**, không tìm endpoint khác. |
| HTTP 200 + `active:true` nhưng `tenant_id` sai | Token/identity không thuộc tenant tài nguyên. | **Từ chối**. |
| HTTP 200 + `active:false` | Không active/không tiết lộ tại AS đó. | **Từ chối**, không tự fallback. |
| AS HTTP 401 do RS credential lỗi | RS→AS authentication/config sai. | Fail closed, cảnh báo vận hành. |
| Timeout/AS 503 | Không có quyết định token đáng tin. | Fail closed, có thể cache còn hợp lệ theo policy. |
| JSON thiếu `active` hoặc string `"true"` | Sai schema RFC 7662. | Không tạo principal. |

**Phân biệt authentication với authorization**: sau `active:true` vẫn cần aud/scope/subject/tenant/ownership. Một token hợp lệ không tự là giấy phép đọc mọi bản ghi.

## 7. Issuer và tenant trong định danh principal

Một hệ thống multi-tenant cần **khóa định danh** không nhầm người dùng giữa tenants:

```text
Tenant Acme:
    iss = https://login.example.test/realms/acme
    sub = "17"

Tenant Globex:
    iss = https://login.example.test/realms/globex
    sub = "17"
```

**Đây không phải cùng một subject**. Nếu database chỉ có `owner_sub="17"`, người dùng ở Globex có thể vô tình hoặc cố ý truy cập bản ghi Acme khi code không check tenant.

### Identity key theo namespace

```text
ActorKey = (trusted_issuer_id, verified_tenant_id, subject_id)
```

Nếu AS bảo đảm `sub` đã globally unique trong issuer và mỗi issuer chỉ có một tenant, có thể dùng `(iss, sub)` theo hợp đồng. Nếu nhiều tenant cùng issuer, phải thêm `tenant_id` hoặc internal namespace khác.

### Subject không phải username/email

`sub` có thể là pseudonymous identifier, còn `username`/email có thể đổi hoặc tái cấp. Tránh dùng tên đăng nhập làm primary key của ownership. Với **Client Credentials Grant**, token có thể đại diện cho service/Client, **không có end-user `sub`**; cần policy riêng theo service principal và `client_id`.

### Không ghi identity key nhạy cảm vào log bừa bãi

Issuer + tenant + subject có thể là dữ liệu định danh và cho phép liên kết hoạt động người dùng. Nếu cần audit, dùng internal reference với quyền truy cập, retention và redaction; không đưa `sub`/email vào metric label.

## 8. Audience, scope và quyền dữ liệu theo tenant

Giả sử cả Acme và Globex cùng gọi `api://orders`. Audience đúng **chưa đủ** xác thực tenant:

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "sub": "usr_17",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

Nếu Client gửi token trên vào `GET /t/globex/orders/99`, cần **từ chối** dù `aud=api://orders` và có `orders:read`.

```text
Request may access order X only if:
    token verified at trusted AS for selected resource
    AND token issuer fits selected trust configuration
    AND token tenant_id == resource tenant
    AND aud contains api://orders
    AND authorities include SCOPE_orders:read
    AND owner/role policy authorizes operation on order X
```

### Tại sao không cho kiểm tenant chỉ ở Controller?

Một service có thể được gọi qua nhiều entry points: HTTP controller, internal API, scheduled job, message consumer. Object/tenant authorization nên nằm ở **service/domain/repository policy** và được kiểm tại điểm truy cập dữ liệu, không dựa vào một Controller đã lọc tenant rồi tin mọi downstream code.

### Ví dụ truy vấn có tenant predicate

```sql
SELECT order_id, amount, status
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_subject = :verified_sub;
```

`verified_tenant_id` và `verified_sub` phải xuất phát từ principal đã xác minh và đúng AS/issuer contract, **không phải** query parameter hoặc JSON body do Client tự khai.

## 9. Mô hình triển khai A: một AS cung cấp issuer riêng từng tenant

Ví dụ:

```text
Same deployment cluster:
    login.example.test

Tenant Acme issuer:
    https://login.example.test/realms/acme
Tenant Globex issuer:
    https://login.example.test/realms/globex

Introspection endpoints:
    https://login.example.test/realms/acme/protocol/oauth2/introspect
    https://login.example.test/realms/globex/protocol/oauth2/introspect
```

**Các đường dẫn chỉ minh họa**, không suy URL của bất kỳ sản phẩm Identity Provider cụ thể nào. Real endpoint phải lấy từ **AS/tenant registry đã được xác thực/cấu hình**.

Mỗi RS có thể có client identity riêng theo tenant:

```text
orders-rs-acme:
    client credential -> Acme AS
    expected issuer -> .../realms/acme
    expected tenant -> acme
    expected audience -> api://orders

orders-rs-globex:
    client credential -> Globex AS
    expected issuer -> .../realms/globex
    expected tenant -> globex
    expected audience -> api://orders
```

**Tách issuer thường kéo theo tách signing keys cho JWT**, nhưng với opaque token RS **không tự giải chữ ký token**; RS phải tin kết luận AS introspection qua kênh đã xác thực và kiểm các ràng buộc dữ liệu.

## 10. Mô hình triển khai B: issuer chung nhưng tenant khác nhau

Ví dụ:

```text
Issuer:
    https://auth.example.test

Introspection:
    https://auth.example.test/oauth2/introspect

Tenant identification:
    response.tenant_id == "acme" or "globex"
```

Trong mô hình này, **chỉ so `iss` sẽ không ngăn truy cập xuyên tenant**. RS cần nhận `tenant_id` hoặc một bằng chứng mapping khác từ AS/identity service được ủy quyền.

### Khi shared issuer không trả `tenant_id`

Không nên “nhặt” tenant từ `X-Tenant-Id` do Client gửi rồi ghi vào principal như một claim xác minh. Thay thế:

1. Thỏa thuận AS trả tenant claim/metadata có phân quyền trong introspection.
2. Hoặc tra identity mapping từ một **dịch vụ đáng tin** bằng `(issuer, sub, client_id)` theo hợp đồng.
3. Ràng buộc account membership, tenant access và permissions tại domain layer.
4. Nếu không thể xác lập tenant đáng tin cho một API tenant-isolated: **fail closed**.

### Token có thể cho phép nhiều tenants?

Một user có thể là thành viên Acme và Globex. **Token có membership** không mặc định có quyền truy cập cả hai tenant trong mọi request:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "usr_17",
  "tenants": ["acme", "globex"],
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

`tenants` ở đây là **extension phi chuẩn**. RS cần hợp đồng AS cho biết **active tenant**, membership, role theo tenant và resource association; không chỉ lấy `tenants[0]` hoặc tin mọi membership là quyền đọc tất cả orders.

## 11. Issuer discovery và metadata endpoint

Một hệ thống có thể sử dụng **OAuth 2.0 Authorization Server Metadata (RFC 8414)** hoặc **OpenID Connect Discovery** (nếu là OIDC AS) để biết issuer, introspection endpoint và các thuộc tính hỗ trợ. Nhưng discovery phải dựa trên **issuer đã được tin cậy**, không nhận arbitrary URL từ Client để fetch metadata.

### Quy trình an toàn

```text
Tenant registry entry:
    tenant=acme
    expected_issuer=https://login.example.test/realms/acme

If discovery is used:
    fetch metadata from approved issuer discovery location
    verify metadata.issuer == configured expected_issuer
    accept introspection_endpoint only under egress/TLS policy
    validate protocol and client authentication expectations
    cache metadata with approved lifecycle
```

### Không suy OAuth issuer từ DNS một cách máy móc

Issuer identifier có thể bao gồm path, dấu slash cuối và chuẩn canonicalization riêng. **Không dùng substring/`startsWith`** để so:

```text
EXPECTED: https://login.example.test/realms/acme
ATTACKER: https://login.example.test/realms/acme-other

BAD:
    actualIssuer.startsWith(expectedIssuer)

GOOD:
    exact comparison after contract-defined canonical representation
```

Khi so issuer, dùng **giá trị chuẩn theo hợp đồng**, không tự bỏ path, fragment hoặc đổi hostname động bằng các quy tắc có thể làm mất ranh giới trust. **RFC 8414 metadata verification** giúp chọn AS đúng, nhưng không thay token introspection.

## 12. Registry tenant nên lưu những gì?

Tenant registry là **nguồn cấu hình tin cậy**, có thể được quản lý bằng deployment configuration hoặc hệ thống quản trị có phê duyệt:

| Field | Ví dụ | Chính sách |
|---|---|---|
| `tenant_id` | `acme` | Định danh tenant **có kiểm soát**, không do raw HTTP header xác lập quyền. |
| `expected_issuer` | `https://login.example.test/realms/acme` | Exact issuer theo hợp đồng. |
| `introspection_uri` | `https://login.example.test/.../introspect` | **HTTPS allowlist**; kiểm SSRF/egress. |
| `introspection_client_id` | `orders-rs-acme` | Credential principal riêng của RS tại AS tenant. |
| `credential_secret_ref` | `vault://.../orders-rs-acme` | Tham chiếu secret, **không lưu plain-text trong registry log**. |
| `expected_audience` | `api://orders` | Không nhận từ caller. |
| `required_subject_profile` | `user-bound` hoặc `service-bound` | Tránh ép Client Credentials thành user token. |
| `required_tenant_claim` | `tenant_id` | Schema/typing và fail-closed semantics. |
| `allowed_scopes` | `orders:read`, `orders:write` | Theo từng API/tenant. |
| `http_timeout_budget` | `600ms` | Theo SLO vùng mạng. |
| `cache_policy` | `ttl=5s` (ví dụ) | Tuân thủ `exp`/revocation SLA/no-store. |
| `policy_version` | `v3` | Rollout/invalidate cache sau thay đổi quyền. |
| `status` | `enabled`/`suspended` | Không phát sinh đường allow-all khi suspend. |

**Các con số và URI trong bảng là fixture**, không phải cấu hình mặc định hay khuyến nghị chung. Nếu registry bị sửa không được phép, attacker có thể chuyển token về AS giả; bảo vệ registry như **security control plane** với RBAC, audit, change review và giới hạn egress.

## 13. Cấu hình Spring Boot: hai tenants cố định

Khi chỉ có một số tenants cố định, một phương án dễ kiểm soát là **mỗi tenant có một introspector và một SecurityFilterChain riêng**.

```yaml
app:
  oauth:
    tenants:
      acme:
        introspection-uri: ${ACME_INTROSPECTION_URI}
        client-id: ${ACME_RS_CLIENT_ID}
        client-secret: ${ACME_RS_CLIENT_SECRET}
        expected-issuer: https://login.example.test/realms/acme
        expected-audience: api://orders
        expected-tenant-id: acme
      globex:
        introspection-uri: ${GLOBEX_INTROSPECTION_URI}
        client-id: ${GLOBEX_RS_CLIENT_ID}
        client-secret: ${GLOBEX_RS_CLIENT_SECRET}
        expected-issuer: https://login.example.test/realms/globex
        expected-audience: api://orders
        expected-tenant-id: globex
```

Đây là **schema tự định nghĩa** của ứng dụng. Spring Boot **không tự sinh hai `OpaqueTokenIntrospector` từ `app.oauth.tenants.*`**. Cần code bind properties, validation và tạo beans; ví dụ dưới dùng `@Value` để minh họa.

### Dependency

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Tùy Spring Security/Spring Boot BOM, class/builder cụ thể có thể khác nhau. **Không cần JWT decoder để introspect opaque token**; JWT và opaque token có validation pipeline khác.

### Hai bean introspector

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class PerTenantIntrospectionConfig {

    @Bean("acmeIntrospector")
    OpaqueTokenIntrospector acmeIntrospector(
            @Value("${app.oauth.tenants.acme.introspection-uri}") String uri,
            @Value("${app.oauth.tenants.acme.client-id}") String clientId,
            @Value("${app.oauth.tenants.acme.client-secret}") String secret,
            @Value("${app.oauth.tenants.acme.expected-issuer}") String issuer,
            @Value("${app.oauth.tenants.acme.expected-tenant-id}") String tenant,
            @Value("${app.oauth.tenants.acme.expected-audience}") String aud) {

        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                        .clientId(clientId)
                        .clientSecret(secret)
                        .build();

        return new TenantBindingIntrospector(remote, issuer, tenant, aud);
    }

    @Bean("globexIntrospector")
    OpaqueTokenIntrospector globexIntrospector(
            @Value("${app.oauth.tenants.globex.introspection-uri}") String uri,
            @Value("${app.oauth.tenants.globex.client-id}") String clientId,
            @Value("${app.oauth.tenants.globex.client-secret}") String secret,
            @Value("${app.oauth.tenants.globex.expected-issuer}") String issuer,
            @Value("${app.oauth.tenants.globex.expected-tenant-id}") String tenant,
            @Value("${app.oauth.tenants.globex.expected-audience}") String aud) {

        OpaqueTokenIntrospector remote =
                SpringOpaqueTokenIntrospector.withIntrospectionUri(uri)
                        .clientId(clientId)
                        .clientSecret(secret)
                        .build();

        return new TenantBindingIntrospector(remote, issuer, tenant, aud);
    }
}
```

**`SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` thuộc API phiên bản hỗ trợ builder này**, không tự giả định mọi 6.x/7.x đều giống nhau. Đây là ví dụ về cách tách beans; production cần thêm **HTTP client timeout, pooling, TLS và telemetry** cho từng tenant.

**Không tạo một `@Primary` introspector mặc định** rồi để mọi tenant dùng nó khi `@Qualifier` bị thiếu. Một lỗi autowiring có thể gửi raw token Globex kèm credential Acme tới AS sai.

## 14. Decorator xác minh issuer, tenant và audience

Một introspector trả về `OAuth2AuthenticatedPrincipal` đã được AS kiểm token; decorator có nhiệm vụ **ràng buộc kết quả với tenant resource đã chọn**.

### Mã Java: strict tenant binding

```java
import java.net.URI;
import java.net.URL;
import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantBindingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedIssuer;
    private final String expectedTenant;
    private final String expectedAudience;

    public TenantBindingIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedIssuer,
            String expectedTenant,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedIssuer = required(expectedIssuer, "issuer");
        this.expectedTenant = required(expectedTenant, "tenant");
        this.expectedAudience = required(expectedAudience, "audience");
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        // Delegate kiểm active và provenance AS trước.
        OAuth2AuthenticatedPrincipal p = delegate.introspect(rawToken);

        String actualIssuer = issuerString(p.getAttribute("iss"));
        Object actualTenant = p.getAttribute("tenant_id");
        Object actualAudience = p.getAttribute("aud");

        boolean issuerMatches = expectedIssuer.equals(actualIssuer);
        boolean tenantMatches = expectedTenant.equals(actualTenant);
        boolean audienceMatches =
                expectedAudience.equals(actualAudience)
                || (actualAudience instanceof Collection<?> auds
                    && auds.contains(expectedAudience));

        if (!issuerMatches || !tenantMatches || !audienceMatches) {
            throw new BadOpaqueTokenException(
                    "Token issuer, tenant or audience mismatch");
        }

        return p;
    }

    private static String issuerString(Object raw) {
        if (raw instanceof String s) {
            return s;
        }
        if (raw instanceof URI uri) {
            return uri.toString();
        }
        if (raw instanceof URL url) {
            return url.toExternalForm();
        }
        return null;
    }

    private static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value;
    }
}
```

**Đây là profile “issuer/tenant/aud bắt buộc”.** Bất kỳ attribute nào thiếu/sai kiểu sẽ không khớp và bị từ chối. `iss` có thể được adapter chuẩn hóa thành `URI`/`URL` hoặc giữ `String` tùy version; code nhận ba kiểu này, nhưng không nới chuẩn đối sánh issuer thành substring. Các giá trị expected là **cấu hình deployment đáng tin**, không nhận từ request parameters.

### Khi shared issuer?

Với issuer chung `https://auth.example.test`, dùng **cùng expected issuer** cho Acme và Globex nhưng **khác expected tenant**. Nếu AS không trả `tenant_id`, cần adapter/hợp đồng identity mapping khác, **không dùng `tenantId` tự khai để tạo metadata xác thực**.

### Vì sao không ép `sub` phải luôn tồn tại trong decorator?

Decorator trên bảo vệ provenance/context, áp dụng cho **token user-bound hoặc service-bound**. Nhu cầu `sub` của endpoint phải được phân loại tiếp tại business authorization. Với Client Credentials Grant có thể **không có user subject** và cần policy theo `client_id`/service identity.

### Lỗi ở decorator có được cache thành AS inactive không?

**Không.** Một token có thể `active:true` nhưng bị từ chối vì issuer/tenant/audience sai. Nếu cache wrapper bắt mọi `BadOpaqueTokenException` và tạo negative marker dùng chung, có thể làm token hợp lệ bị chặn sai ở tenant/RS khác. Chỉ cache **AS strict `active:false`** khi có chính sách cho phép, không cache các policy failures như inactive.

## 15. `SecurityFilterChain` riêng cho hai tenant cố định

Trong một Spring Boot Servlet application phục vụ cả hai route families:

```text
/t/acme/orders/**
/t/globex/orders/**
```

Ví dụ cấu hình:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class TenantChainsSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain acmeChain(
            HttpSecurity http,
            @Qualifier("acmeIntrospector")
            OpaqueTokenIntrospector introspector) throws Exception {
        http.securityMatcher("/t/acme/orders/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/t/acme/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(introspector)));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain globexChain(
            HttpSecurity http,
            @Qualifier("globexIntrospector")
            OpaqueTokenIntrospector introspector) throws Exception {
        http.securityMatcher("/t/globex/orders/**")
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/t/globex/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(introspector)));
        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain denyEverythingElse(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll());
        return http.build();
    }
}
```

**Ranh giới của ví dụ:** mỗi chain chỉ cho phép `GET` sau khi scope và token validation đạt; route POST/PUT/DELETE sẽ bị `denyAll` cho tới khi có policy tường minh. Nếu có health endpoint public, tạo route/chain riêng được review; **không nới catch-all thành `permitAll`**.

### `securityMatcher` và `@Order` quyết định chain

Spring Security thường chọn **filter chain đầu tiên match request**. Nếu chain Acme thiếu `securityMatcher`, nó có thể bắt mọi request và khiến Globex route dùng sai introspector. Chỉ viết `requestMatchers` bên trong authorize block **không tự bảo đảm** filter chain đã chọn đúng.

### Vì sao path vẫn chưa xác thực tenant?

Client có thể chọn `/t/acme/...`; path chỉ quyết định **AS được định tuyến**, không tự là quyền vào dữ liệu Acme. `TenantBindingIntrospector` còn đòi **metadata tenant_id=acme, iss=Acme và đúng aud**. Domain layer vẫn phải kiểm ownership/roles.

### CSRF

Ví dụ dành cho stateless Bearer-token API; không tự sao chép `csrf.disable()` vào ứng dụng còn dùng cookie/session browser. **CSRF threat model phụ thuộc cơ chế gửi credential tự động của browser**, không phụ thuộc đơn thuần vào tên “opaque token”.

## 16. Tenant động: dùng `AuthenticationManagerResolver`

Nếu có hàng trăm tenants, tạo một `SecurityFilterChain` cho mỗi tenant có thể khó bảo trì. Một hướng phù hợp hơn là **routing một AuthenticationManager** theo **trusted tenant registry**.

Spring Security Resource Server hỗ trợ resolver để chọn `AuthenticationManager` theo request trong cấu hình phù hợp. Mỗi manager có thể dùng `OpaqueTokenAuthenticationProvider` với introspector của tenant tương ứng.

```mermaid
flowchart TD
    R["HTTP request /t/{tenant}/orders/**"] --> P["Fixed, allowlisted route-to-tenant resolution"]
    P --> T{"Tenant registered and enabled?"}
    T -->|"No"| D["Deny; no arbitrary AS request"]
    T -->|"Yes"| M["Select AuthenticationManager for tenant"]
    M --> O["OpaqueTokenAuthenticationProvider"]
    O --> I["Tenant-specific OpaqueTokenIntrospector"]
    I --> AS["Trusted AS endpoint + tenant RS credential"]
    AS --> V{"active + expected iss/tenant/aud?"}
    V -->|"Yes"| A["Principal and authorities"]
    V -->|"No"| D
    A --> AUTH["HTTP + object-level authorization"]
```

### Mẫu Java resolver với hai entries cố định

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;

import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class TenantAuthenticationManagerResolver
        implements AuthenticationManagerResolver<HttpServletRequest> {

    private final Map<String, AuthenticationManager> managers;

    public TenantAuthenticationManagerResolver(
            OpaqueTokenIntrospector acme,
            OpaqueTokenIntrospector globex) {
        this.managers = Map.of(
            "acme", new ProviderManager(new OpaqueTokenAuthenticationProvider(acme)),
            "globex", new ProviderManager(new OpaqueTokenAuthenticationProvider(globex))
        );
    }

    @Override
    public AuthenticationManager resolve(HttpServletRequest request) {
        // Only an exact allowlisted route segment selects a tenant.
        String path = request.getServletPath();

        if (path.startsWith("/t/acme/orders/")) {
            return managers.get("acme");
        }
        if (path.startsWith("/t/globex/orders/")) {
            return managers.get("globex");
        }

        // Do not fall back to an arbitrary/default trusted issuer.
        return authentication -> {
            throw new BadCredentialsException("Unknown tenant route");
        };
    }
}
```

**Chú ý namespace import:** `AuthenticationManagerResolver` là Spring Security authentication API, không phải javax servlet API. Ở phiên bản Servlet/Spring tương ứng, `jakarta.servlet.http.HttpServletRequest` được sử dụng (Spring Boot 3+).

### Wiring vào một HTTP chain

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManagerResolver;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain multiTenantSecurity(
        HttpSecurity http,
        AuthenticationManagerResolver<HttpServletRequest> resolver)
        throws Exception {

    http.securityMatcher("/t/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/t/*/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .authenticationManagerResolver(resolver));
    return http.build();
}
```

**Đây là fragment minh họa**, yêu cầu đăng ký resolver thành bean và có một **catch-all deny chain** riêng cho các routes khác. Cấu hình chỉ cho `GET` với scope `orders:read`; các phương thức ghi bị `denyAll` cho tới khi có rule/policy hẹp hơn (ví dụ `orders:write` cùng kiểm tenant/ownership). Mẫu resolver chọn manager theo path nhưng **việc xác thực token luôn đi qua tenant-specific introspector**.

### Trong production với tenants động

Không cần tạo một manager mới trên **mỗi request**. Registry nên dùng cache/manager pool **bounded, thread-safe**, có lifecycle và invalidation khi registry/secret/policy thay đổi:

```text
tenant id (trusted route selector)
  -> validated registry entry with version
  -> cached AuthenticationManager keyed by tenant + version
  -> OpaqueTokenAuthenticationProvider
  -> tenant introspector, TLS/secret/timeout/audience policy
```

Một tenant **disabled/suspended** phải bị từ chối theo registry, kể cả khi manager cache cũ còn tồn tại; cập nhật registry cần **cache invalidation**. Không để tenant số lượng vô hạn làm cạn RAM/HTTP pools.

## 17. Route allowlist: hostname, path và reverse proxy

Tenant có thể đến từ path `/t/acme` hoặc host `acme.api.example.test`. Cả hai đều là **đầu vào request**, cần chuẩn hóa và ràng buộc với cấu hình proxy:

| Nguồn | Có thể dùng để chọn tenant? | Lưu ý |
|---|---|---|
| **Path đã match allowlisted route** | Có, như selector được cấu hình. | Caller có thể chọn path; token vẫn phải được xác minh đúng tenant. |
| **Host/SNI từ Edge đã xác thực chính sách routing** | Có thể, với hợp đồng Gateway↔RS rõ. | Không tin raw `Host` khi proxy cho phép spoof/mismatch. |
| **`X-Forwarded-Host`/`X-Forwarded-Prefix`** | Chỉ khi từ **proxy đáng tin** và ingress strip/overwrite. | Caller có thể tự gửi forwarded headers nếu không sanitize. |
| **`X-Tenant-Id` trực tiếp từ Internet** | **Không** như bằng chứng tenant đã xác minh. | Nếu dùng làm hint, phải allowlist và kiểm token/tenant sau đó. |
| **JWT `iss` đọc trước verify** | Không áp dụng chung cho opaque token. | Với JWT vẫn cần issuer whitelist + cryptographic validation. |
| **Prefix opaque token do AS quy định** | Chỉ khi contract đã được đánh giá rủi ro. | Prefix là routing hint, không phải authenticated claim. |

### Path canonicalization và route confusion

```text
/t/acme/orders/42
/t/acme//orders/42
/t/acme/%2e%2e/globex/orders/42
/T/Acme/orders/42
```

Đường dẫn được Gateway, Servlet container và router chuẩn hóa có thể khác nhau. Cần bảo đảm **tenant resolver và authorization matcher nhìn cùng canonical path**. Nếu không, request có thể được kiểm AS Acme nhưng xử lý dữ liệu Globex sau rewrite.

### Bảo vệ Gateway→backend

Nếu Gateway gửi trusted tenant assertion, nó phải:

- Strip mọi inbound `X-Verified-Tenant`/`X-Verified-Subject` do Client tự đặt;
- Xác thực token ở Edge hoặc chuyển raw token tới đúng backend theo policy;
- Gửi assertion qua **authenticated internal channel** (mTLS/service identity hoặc ký assertion);
- Backend kiểm issuer/tenant/audience/permission đúng endpoint;
- Không cho caller bypass Gateway vào backend bằng đường public khác.

**Nội bộ/VPC không tự đồng nghĩa các headers đã được xác thực.**

## 18. Bảo vệ dữ liệu bằng method security và row-level predicate

Ngay cả khi `TenantBindingIntrospector` nhận token Acme hợp lệ, Orders API cần kiểm **order thuộc đúng tenant và chủ thể**.

### Service policy

```java
import java.util.Objects;
import java.util.UUID;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("ordersTenantPolicy")
public final class OrdersTenantPolicy {
    private final OrdersRepository repo;

    public OrdersTenantPolicy(OrdersRepository repo) {
        this.repo = repo;
    }

    public boolean canRead(Authentication auth, UUID orderId) {
        if (auth == null || !auth.isAuthenticated() || orderId == null) {
            return false;
        }
        if (!(auth.getPrincipal() instanceof OAuth2AuthenticatedPrincipal p)) {
            return false;
        }

        Object rawTenant = p.getAttribute("tenant_id");
        Object rawSub = p.getAttribute("sub");
        if (!(rawTenant instanceof String tenant) || tenant.isBlank()) {
            return false;
        }
        if (!(rawSub instanceof String subject) || subject.isBlank()) {
            return false;
        }

        // Repository guarantees tenant + owner checked in same query.
        return repo.existsByIdAndTenantIdAndOwnerSubject(
                orderId, tenant, subject);
    }
}
```

`OrdersRepository` là **interface domain mẫu** có method `existsByIdAndTenantIdAndOwnerSubject(UUID, String, String)`. Chính sách này chưa kiểm issuer/audience trực tiếp; nó **phụ thuộc** vào tenant introspector/chain đã kiểm ở tầng trước và vào scope rule của method.

### `@PreAuthorize`

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public final class OrderQueryService {

    private final OrdersRepository repo;

    public OrderQueryService(OrdersRepository repo) {
        this.repo = repo;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@ordersTenantPolicy.canRead(authentication, #orderId)")
    public OrderDto readOrder(@P("orderId") UUID orderId) {
        return repo.getOrderDto(orderId);
    }
}
```

Cần bật `@EnableMethodSecurity`, dùng Spring-managed bean/proxy và test self-invocation. `OrderDto`/`OrdersRepository#getOrderDto` là domain code của dự án. Với multi-tenant, **scope `orders:read` chỉ cho thao tác đọc**, còn **tenant và ownership phải kiểm trên bản ghi**.

### Phòng TOCTOU với thao tác ghi

```sql
UPDATE orders
SET status = :new_status
WHERE id = :order_id
  AND tenant_id = :verified_tenant
  AND owner_subject = :verified_subject
  AND status = 'PENDING';
```

Atomic predicate giúp tránh tình huống pre-check thành công nhưng ownership/tenant thay đổi trước khi UPDATE. Kiểm **affected row count** và transaction policy phù hợp; không dùng `tenant_id` từ body làm `verified_tenant`.

## 19. Cache introspection theo issuer và tenant

Cache introspection giúp giảm remote calls, nhưng một cache dùng chung không phân vùng có thể làm:

- Chấp nhận metadata từ **issuer Acme** khi đang xác thực request Globex;
- Reuse kết quả `active:true` của RS/credential không có quyền giống nhau;
- Áp negative marker `active:false` của Acme vào token hợp lệ ở Globex;
- Dùng TTL của API đọc để kéo dài quyền với API nhạy cảm;
- Rò claims/PII của tenant này sang operator/RS tenant khác.

### Cache key không chỉ gồm raw token

```text
cache_key = HMAC-SHA256(
    internal_cache_secret,
    framed_encode(
        trusted_AS_id,
        expected_issuer_id,
        verified_route_tenant_id,
        introspection_RS_client_id,
        resource_audience,
        validation_policy_version,
        raw_opaque_access_token
    )
)
```

**`framed_encode`** là encoding có length prefix hoặc format không nhập nhằng; nối chuỗi bằng `"|"` đơn giản có thể gây collision nếu field chứa ký tự phân cách. Dùng HMAC key từ Secret Manager/KMS; không log raw token, cache keys hoặc HMAC secret.

### Vì sao cần issuer?

Với một opaque token ngẫu nhiên, nguy cơ chuỗi trùng issuer có thể rất thấp khi entropy đủ cao; nhưng **không dựa vào xác suất trùng để xóa trust boundary**. Cùng raw token string có thể bị AS khác hiểu khác, và metadata/rights theo introspection caller không giống nhau.

### Positive cache TTL

```text
remaining_token_lifetime = max(0, exp - now - safety_margin)

positive_ttl = min(
    local_tenant_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    tenant_revocation_freshness_budget
)

if HTTP_response_has_Cache_Control_no_store:
    do_not_cache()
```

`AS_permitted_ttl` và `tenant_revocation_freshness_budget` là **giới hạn chính sách**, không phải JSON fields bắt buộc trong RFC 7662. Nếu AS không cung cấp `exp` nhưng policy không có quy định thời hạn tin cậy thay thế, nên **không cache** hoặc yêu cầu contract rõ.

### Negative cache `active:false`

Chỉ cache khi AS đáng tin trả **strict Boolean `active:false`**, caching được phép, TTL cực ngắn/zero và key đủ namespace. **Không cache HTTP 401/429/5xx, timeout hoặc lỗi audience/tenant decorator như negative response của AS**.

### Một cache chung Redis có an toàn không?

Có thể, **chỉ khi** Redis có TLS/ACL, tenant-specific namespace/permission, TTL, retention, quota và không cho RS thiếu quyền đọc metadata từ tenant khác. Nếu không bảo đảm, **local per-tenant cache hoặc tắt cache** là lựa chọn dễ bảo vệ hơn.

### Cache hit vẫn phải xác minh policy

```text
cache HIT: metadata previously verified from AS
    -> check cache freshness and exp
    -> check current tenant enabled/config version
    -> check exact expected issuer / tenant / audience
    -> check scope / object ownership
    -> check per-request DPoP or mTLS proof if required
```

Không được xem cache hit là introspection mới tại AS; nếu cần đo thời gian thu hồi token, giữ `lastVerifiedAt` riêng với `cacheValidUntil`.

## 20. Token revocation và consistency giữa các tenant

Một số tổ chức chọn Token Store/AS tách hoàn toàn theo tenant; số khác dùng chung database có partition/tenant key. Cả hai đều cần kiểm **revocation hiệu lực ở đúng tenant**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders RS
    participant AC as Acme AS
    participant AG as Globex AS
    C->>R: Acme access token A /t/acme/orders
    R->>AC: introspect(A)
    AC-->>R: active=true, iss=Acme, tenant_id=acme
    AC->>AC: Revoke A
    C->>R: Repeat A after cache expiry
    R->>AC: introspect(A)
    AC-->>R: active=false
    R-->>C: Denied
    Note over AG: Globex AS was never asked about A
```

### Revocation SLA theo tenant

Ví dụ:

```text
Acme:
    revocation freshness budget = 5s
Globex:
    revocation freshness budget = 1s
```

**Số liệu chỉ là fixture.** Nếu tenant yêu cầu revoke có hiệu lực trong 1 giây, không cấu hình positive cache 30 giây mà không có **push invalidation/revalidation** đáp ứng SLA. Tất cả RS instances phải hiểu consistency của AS replicas và cache distribution.

### Replication lag và issuer failover

- Một AS replica có thể trả `active:true` ngắn sau khi primary đã revoke token.
- Một token mới phát có thể tạm `active:false` khi replica chưa thấy record; **negative cache lâu** sẽ tăng false denial.
- AS failover sang replica phải giữ **issuer identity và trust policy tương đương**; không gửi token sang issuer tenant khác.
- Cache invalidation từ tenant A không được xóa nhầm hoặc cập nhật entries tenant B.
- Logout tenant A không mặc định logout tenant B nếu identity sessions/grants độc lập; phải tài liệu hóa global logout semantics.

**Token state có thể đổi sau lần kiểm**, nên cache policy là quyết định bảo mật có thời hạn, không phải nguồn thẩm quyền mới.

## 21. Timeout, circuit breaker và bulkhead phải cô lập tenant

Nếu AS Acme quá tải, có hai mục tiêu:

1. **Không làm Globex cũng cạn threads/connections** do một tenant noisy-neighbor.
2. **Không cấp quyền cho request Acme không xác minh được** chỉ để giữ uptime.

```text
Acme requests
   -> Acme concurrency cap / circuit breaker
   -> Acme introspection client -> Acme AS

Globex requests
   -> Globex concurrency cap / circuit breaker
   -> Globex introspection client -> Globex AS
```

### Các timeout cần giới hạn

| Giai đoạn | Điều cần xem xét |
|---|---|
| DNS resolution | Không treo vô hạn vì DNS; xem semantics HTTP client cụ thể. |
| Connection pool acquire | Queue wait bounded theo tenant/AS. |
| TCP connect/TLS | TLS certificate validation và connect/handshake timeout hữu hạn. |
| Request write/first byte/body | Response/read timeout và total call deadline; tránh slow-stream responses. |
| Retry/backoff | Chỉ transient errors, nằm trong **overall deadline**, không nhân tải AS. |
| API Gateway | Deadline ngoài lớn hơn RS budget hợp lý, tránh zombie work. |

### Circuit breaker không phải authentication fallback

```text
if acme_breaker_is_open:
    if permitted_verified_cache_entry_still_fresh:
        continue_authentication_with_policy_checks()
    else:
        deny_protected_request_with_dependency_error()
```

**Không cấu hình `breaker OPEN → accept token`**. Và đừng tạo **một global breaker** cho mọi issuer nếu lỗi của Acme không có lý do chặn Globex.

### Shared AS có giới hạn riêng

Ngay cả khi Acme/Globex dùng chung AS cluster, có thể giới hạn per-tenant concurrency/rate ở RS để tránh một tenant kéo cả cluster sập. Nhưng cần **tổng budget cho AS thật**; tách per-tenant pools thôi chưa đủ nếu mỗi pool cùng được cấp quá lớn.

## 22. Sender-constrained tokens: issuer đúng chưa đủ

Opaque token có thể là Bearer thuần hoặc token ràng buộc với Client key/certificate:

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "aud": ["api://orders"],
  "cnf": {
    "jkt": "DEMO_JWK_THUMBPRINT"
  }
}
```

### DPoP (RFC 9449)

Client phải cung cấp **DPoP proof JWT ký bằng khóa riêng**, với các ràng buộc:

- `htm` và `htu` khớp request hiện tại;
- `iat`/`jti` và nonce chống phát lại theo policy;
- `ath` ràng buộc proof với access token;
- JWK thumbprint khớp `cnf.jkt` của token;
- Issuer/tenant/audience vẫn được kiểm qua introspection/Resource Server policy.

**Không chỉ nhìn `cnf.jkt` rồi cho rằng proof đã được xác minh**. Với multi-tenant, DPoP proof cho path Acme không mặc định hợp lệ ở URL/path Globex; canonical URI tại Gateway phải được xử lý nhất quán và trust forwarded headers.

### mTLS-bound access tokens (RFC 8705)

RS xác thực **TLS Client certificate** và kiểm thumbprint với `cnf["x5t#S256"]` khi AS/token profile yêu cầu. Nếu Gateway termination làm backend không trực tiếp thấy certificate, cần một **kênh truyền chứng thực có integrity**; không tin `X-Client-Cert` do Internet gửi.

### Hai kênh mTLS không được nhầm

| Kênh | Vai trò |
|---|---|
| **RS→AS introspection mTLS** | AS xác thực danh tính RS được phép kiểm token. |
| **OAuth Client→RS token-bound mTLS** | RS kiểm người gửi request sở hữu certificate được token ràng buộc. |

Có mTLS ở RS→AS **không tự bảo vệ** bearer access token bị đánh cắp ở Client→RS.

## 23. Privacy và dữ liệu tenant trong introspection

Issuer-per-tenant có thể giúp AS **giảm tiết lộ claims**. Ví dụ Orders API chỉ cần:

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/acme",
  "tenant_id": "acme",
  "sub": "orders-user-7f2",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

Nếu không cần email, số điện thoại hoặc tên người dùng, AS không nên trả chúng trong introspection response cho Orders RS. **Opaque token không làm metadata trong `SecurityContext`, cache hoặc log tự động riêng tư**.

### Chủ thể định danh theo tenant

Một `sub` pseudonymous riêng theo tenant hoặc audience giúp giảm khả năng liên kết người dùng xuyên dịch vụ. Nhưng cần lưu ý:

- Pseudonym vẫn có thể là **personal data** nếu có mapping hoặc behavioral linkage.
- Không dùng một username/email chung làm `sub` mọi tenant chỉ vì tiện debug.
- Nếu một user có nhiều tenant memberships, ghi audit phải gắn **resource tenant** với actor context.
- Không trả toàn bộ `principal.getAttributes()` trong API response/debug endpoint.
- Không ghi raw `Authorization` header hoặc introspection POST `token` body vào log/APM.

### Mẫu log giảm thông tin

```json
{
  "request_id": "req-demo-9f8",
  "service": "orders-api",
  "trusted_tenant_bucket": "tenant-group-1",
  "issuer_alias": "as-acme",
  "introspection_outcome": "active",
  "tenant_binding_match": true,
  "audience_match": true,
  "object_authorization": "denied"
}
```

`trusted_tenant_bucket` chỉ là một tag nội bộ có **cardinality kiểm soát**; không dùng tenant/user IDs có số lượng vô hạn trong metric labels. Sự kiện audit cần tenant ID thật có thể lưu trong kho có quyền truy cập và retention riêng.

## 24. Migration issuer theo tenant: không tự nhận token cũ

Một tenant có thể đổi AS:

```text
Acme issuer v1:
    https://legacy-login.example.test/acme

Acme issuer v2:
    https://login.example.test/realms/acme
```

Khi migration, token cũ của issuer v1 có thể còn sống, trong khi các route mới đã trỏ sang v2. **Không tự fallback token từ AS v2 sang AS v1 khi v2 trả `active:false`** nếu chưa có kế hoạch trust/transition rõ. Đặc biệt không gửi token tới cả hai endpoints theo thứ tự ngẫu nhiên.

### Kế hoạch chuyển đổi có kiểm soát

1. Kiểm **inventory**: tenant, AS issuers, grant types, token TTL, refresh/revoke semantics, API audiences.
2. Tạo **registry version** cho issuer mới; AS discovery/metadata phải khớp expected issuer.
3. Provision RS introspection credentials/permissions **riêng** cho issuer v2.
4. Xác định rõ có chấp nhận **legacy issuer** trong giai đoạn quá độ không, ai duyệt và đến hạn nào.
5. Thiết kế route hoặc token routing profile **có thể phân biệt AS an toàn**; nếu opaque string không có tin cậy phân biệt, cân nhắc xin lại token/đổi grant, **không token fishing**.
6. Các API vẫn kiểm tenant_id/aud/scope/object ownership cho cả v1/v2 khi được phép.
7. Thay namespace cache (AS/issuer/policy version); không reuse positive cache từ v1 như v2.
8. Chạy tests với expired/revoked tokens v1 và active tokens v2; không “bảo toàn” token cũ bằng cách bỏ validation.
9. Canary deploy, theo dõi denial/mismatch/AS errors; có rollback theo policy cũ còn an toàn.
10. Hết migration window thì **revoke/disable v1 credentials/paths** nếu AS contract cho phép, invalidation cache liên quan.

### Khi có hai issuers cùng được chấp nhận

Đây là **hai trust domains được định nghĩa trước**, không phải fallback vô điều kiện. Mỗi issuer phải có validation chain, expiration bounds và ownership migration tương ứng. Nếu không có cách an toàn định tuyến raw opaque token vào đúng issuer, ưu tiên **re-issue token trên issuer mới** và sunset token cũ theo TTL.

## 25. Onboarding và offboarding tenant

Multi-tenant SaaS cần quy trình tenant lifecycle, không chỉ code resolver:

### Onboarding

```text
1. Admin creates tenant Acme in trusted control plane.
2. Register approved issuer and introspection endpoint.
3. Verify TLS, network egress and AS metadata issuer.
4. Provision RS credential with least introspection privilege.
5. Configure audience, scope, tenant claim contract.
6. Run connectivity + active/inactive + wrong-tenant tests.
7. Enable tenant route and release to callers.
```

### Offboarding/suspend

```text
1. Mark tenant disabled in trusted registry.
2. Stop accepting tenant routes (fail closed).
3. Revoke grants/access or force expiry according to AS policy.
4. Invalidate cached tenant managers, metadata and tokens.
5. Rotate/revoke RS introspection credential.
6. Apply retention/deletion policy to tenant data and audit logs.
7. Verify no other tenant sees Acme data or old route metadata.
```

**Chỉ xóa config tenant khỏi một RS chưa đủ** nếu cache/manager cũ còn nhận request. Tenant status cần được kiểm ở **đường xác thực mới**, và thay đổi registry phải propagate/invalidate phù hợp.

### Vì sao không dùng “unknown tenant → default issuer”?

Default issuer có thể trả `active:true` cho token không cùng tenant/resource, đặc biệt ở AS shared. Mặc định nên **deny unknown/suspended tenant**, báo lỗi không tiết lộ danh tính nội bộ, và metric riêng cho unknown tenant attempts.

## 26. Ranh giới của profile Client Credentials và delegated user

Mỗi tenant có thể cấp token cho:

- **End user delegated OAuth Client**: `sub` là user subject theo hợp đồng; `client_id` là Client app.
- **Machine-to-machine (Client Credentials)**: token đại diện cho service Client, có thể không có user `sub`.
- **Service invoking another RS on behalf of user**: cần delegation/token exchange/actor semantics rõ.

### Mẫu không an toàn

```text
if sub is null:
    sub = client_id    // tự tạo "user" để vượt owner check
```

**Không được làm vậy** trong user-owned resource API. Service principal cần **service authorization** và event/audit actor type riêng. Nếu một background job thao tác dữ liệu nhiều tenant, phải có **allowed tenant set** từ policy đáng tin, không dựa vào việc service có `SCOPE_orders:write` để ghi mọi tenant.

### Token exchange để đi từ RS sang RS

Theo **RFC 8693**, AS có thể hỗ trợ OAuth 2.0 Token Exchange để cấp token downstream với audience/scope phù hợp. Ví dụ Orders API muốn gọi Payments API:

```text
Client -> Orders (token A, aud=orders, tenant=acme)
Orders -> AS (exchange A for target audience payments)
AS -> Orders (token B, aud=payments, tenant=acme, reduced scopes)
Orders -> Payments (Bearer B)
Payments -> AS (introspect B under payments RS credential)
Payments verifies iss + tenant + aud + delegated actor policy
```

**Token Exchange không tự có** nếu AS không hỗ trợ. Không forward Orders bearer token vào Payments API khi `aud` không phù hợp hoặc tenant scope khác, dù cả hai RS có cùng issuer.

## 27. Unit test `TenantBindingIntrospector` bằng principal giả

Test lớp binding **issuer/tenant/audience** độc lập với HTTP AS để xác nhận exact matching:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class TenantBindingIntrospectorTest {

    private OpaqueTokenIntrospector fakeAs(
            String issuer, String tenant, String audience) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "usr_17",
            Map.of(
                "iss", issuer,
                "tenant_id", tenant,
                "sub", "usr_17",
                "aud", List.of(audience),
                "scope", "orders:read"),
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
    }

    @Test
    void acceptsExactlyExpectedTenantAndIssuer() {
        var inspector = new TenantBindingIntrospector(
            fakeAs("https://login.example.test/realms/acme",
                   "acme", "api://orders"),
            "https://login.example.test/realms/acme",
            "acme",
            "api://orders");

        assertEquals("usr_17",
                inspector.introspect("OPAQUE_TEST_TOKEN").getAttribute("sub"));
    }

    @Test
    void wrongIssuerIsDeniedEvenWhenAudienceAndTenantMatch() {
        var inspector = new TenantBindingIntrospector(
            fakeAs("https://login.example.test/realms/globex",
                   "acme", "api://orders"),
            "https://login.example.test/realms/acme",
            "acme",
            "api://orders");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("OPAQUE_TEST_TOKEN"));
    }

    @Test
    void wrongTenantIsDeniedEvenWithSameIssuer() {
        var inspector = new TenantBindingIntrospector(
            fakeAs("https://auth.example.test",
                   "globex", "api://orders"),
            "https://auth.example.test",
            "acme",
            "api://orders");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("OPAQUE_TEST_TOKEN"));
    }

    @Test
    void wrongAudienceIsDenied() {
        var inspector = new TenantBindingIntrospector(
            fakeAs("https://login.example.test/realms/acme",
                   "acme", "api://payments"),
            "https://login.example.test/realms/acme",
            "acme",
            "api://orders");

        assertThrows(BadOpaqueTokenException.class,
                () -> inspector.introspect("OPAQUE_TEST_TOKEN"));
    }
}
```

**Đây chỉ là unit test decorator.** `fakeAs` tạo principal được giả định đã xác minh, không gửi HTTP và không chứng minh cấu hình RS credential/TLS/introspection active đúng. Khi `iss` hoặc `tenant_id` thiếu, phải bổ sung test **fail closed**; khi tenant AS trả kiểu `URL`/`URI`, kiểm contract adapter.

### Kiểm trường hợp issuer prefix giống nhau

```text
Configured issuer: https://login.example.test/realms/acme
Actual issuer:     https://login.example.test/realms/acme-other
Expected:          REJECT
```

Một policy dùng `startsWith` sẽ sai; cần exact value được cấu hình và xác minh.

## 28. Unit test tenant resolver không tự chọn issuer dự phòng

`TenantAuthenticationManagerResolver` ở mục 16 cần test rằng **route unknown không được trả default manager**.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class TenantResolverTest {

    @Test
    void unknownTenantDoesNotFallbackToAcmeOrGlobex() {
        OpaqueTokenIntrospector fake = token -> {
            throw new AssertionError("Wrong AS was contacted");
        };

        var resolver = new TenantAuthenticationManagerResolver(fake, fake);

        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/t/unknown/orders/42");
        request.setServletPath("/t/unknown/orders/42");

        assertThrows(BadCredentialsException.class,
            () -> resolver.resolve(request).authenticate(
                new BearerTokenAuthenticationToken("opaque-test")));
    }

    @Test
    void acmeRouteResolvesAConfiguredManager() {
        OpaqueTokenIntrospector fake = token -> {
            throw new AssertionError("No authentication expected here");
        };

        var resolver = new TenantAuthenticationManagerResolver(fake, fake);
        MockHttpServletRequest request =
                new MockHttpServletRequest("GET", "/t/acme/orders/42");
        request.setServletPath("/t/acme/orders/42");

        assertNotNull(resolver.resolve(request));
    }
}
```

**Phạm vi test:** kiểm đường chọn manager và unknown-tenant rejection; không chứng minh Acme manager thực sự dùng Acme AS, vì hai `fake` giống nhau. Để kiểm **endpoint identity** cần integration test HTTP AS riêng ở mục sau.

### Những selector variants cần test thêm

```text
/t/acme/orders/42              -> acme
/t/globex/orders/42            -> globex
/t/unknown/orders/42           -> deny
/t/acme-other/orders/42        -> deny
/t/acme/orders/../globex/42    -> reject/canonicalize consistently
/T/Acme/orders/42              -> deny unless explicitly supported
```

Không cho một URL bị normalize khác nhau ở Gateway và backend khiến **resolver chọn Acme nhưng controller thực thi Globex action**. Nếu có prefix stripping/rewrite, test cả URL ở client và `getServletPath()` backend thực tế.

## 29. Integration test HTTP với hai AS giả

Để chứng minh đúng trust domain, nên dùng **hai fake introspection servers độc lập** như WireMock/MockWebServer.

### Cấu hình test

```text
Fake Acme AS:
    http://127.0.0.1:<acme-port>/introspect
    expected Basic credential: orders-rs-acme:test-secret-acme
    for AcmeToken:
        active=true
        iss=https://login.example.test/realms/acme
        tenant_id=acme
        aud=api://orders
        scope=orders:read

Fake Globex AS:
    http://127.0.0.1:<globex-port>/introspect
    expected Basic credential: orders-rs-globex:test-secret-globex
    for GlobexToken:
        active=true
        iss=https://login.example.test/realms/globex
        tenant_id=globex
        aud=api://orders
        scope=orders:read
```

**HTTP localhost chỉ dùng cho test**, production phải dùng HTTPS với certificate validation. Các test credentials là dữ liệu giả, không mang secret production vào source hoặc CI logs.

### Kịch bản bắt buộc

1. Gửi `GET /t/acme/orders/{id}` với `AcmeToken` qua real Spring filter chain.
2. Assert **Acme AS nhận đúng một `POST /introspect`** với token form parameter và RS credential Acme.
3. Assert **Globex AS nhận 0 request**, không có token egress cross-tenant.
4. Gửi `GlobexToken` tới `/t/globex/orders/{id}` và kiểm đối xứng.
5. Gửi `GlobexToken` tới Acme path: Acme AS có thể trả `active:false` hoặc test trả active với issuer/tenant sai; **RS phải deny trong cả hai trường hợp**.
6. Chứng minh không có **fallback từ Acme AS sang Globex AS** sau false/timeout.
7. AS HTTP 401 vì RS credential sai phải gây **dependency/auth config error**, không tạo principal và không cache global inactive.
8. AS timeout/503/malformed JSON phải **fail closed**, không trả data/side effects.
9. Đổi `@Order`/`securityMatcher` trong một test biến thể và kiểm bộ test **bắt được wrong-chain bug**.
10. Với wrong tenant hoặc owner, ngoài status còn assert repository không trả/ghi bản ghi của tenant khác.

### Tại sao không đủ nếu chỉ test HTTP 401?

Một system có thể trả HTTP 401 **sau khi gửi raw token Acme sang Globex AS**, gây **rò credential** mặc dù response cuối là deny. Vì vậy test phải assert **outbound URL và per-AS request count**, không chỉ response status.

### Test issuer/tenant mismatch từ AS trả `active:true`

```json
{
  "active": true,
  "iss": "https://login.example.test/realms/globex",
  "tenant_id": "globex",
  "aud": ["api://orders"],
  "scope": "orders:read"
}
```

Nếu response này đến từ Acme AS (misconfiguration/hỏng tenant isolation), **`TenantBindingIntrospector` phải deny**. AS `active:true` không được dùng để bypass provenance check.

## 30. Kiểm Spring Security MockMvc với `opaqueToken()`

`SecurityMockMvcRequestPostProcessors.opaqueToken()` tạo một **authentication fixture** để test authorization ở Controller/service. Nó **thường bỏ qua HTTP introspection thật**, do đó **không thể** chứng minh chọn đúng AS URI/RS credentials chỉ bằng test helper này.

### Ví dụ kiểm scope

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TenantAuthorizationMvcTest {
    @Autowired
    MockMvc mvc;

    @Test
    void missingOrdersScopeIsDenied() throws Exception {
        mvc.perform(get("/t/acme/orders/00000000-0000-0000-0000-000000000042")
            .with(opaqueToken()
                .attributes(attrs -> {
                    attrs.put("sub", "usr_17");
                    attrs.put("tenant_id", "acme");
                    attrs.put("iss", "https://login.example.test/realms/acme");
                    attrs.put("aud", List.of("api://orders"));
                })
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile:read"))))
            .andExpect(status().isForbidden());
    }
}
```

**Điều kiện:** ứng dụng test có route `GET /t/acme/orders/{UUID}`, filter chains như mục 15 và dependency `spring-security-test`. Kết quả chỉ chứng minh **route yêu cầu `SCOPE_orders:read`**, không chứng minh issuer/tenant decorator đã chạy. Nếu muốn test object authorization, dựng fixture order và kiểm `OrdersTenantPolicy` qua Spring-managed service bean.

### Không nhầm `@WithMockUser` với opaque principal

`@WithMockUser` thường tạo user authentication/authorities giả, **không tự có `OAuth2AuthenticatedPrincipal` với `iss`/`tenant_id`/`aud`**. Nó phù hợp một số tests scope đơn giản, không thay unit test typed principal hoặc HTTP introspection integration test.

## 31. Ma trận kiểm thử Issuer theo tenant

| ID | Tình huống | Kỳ vọng an toàn |
|---|---|---|
| **I01** | Acme token → Acme route, đúng issuer/tenant/aud/scope/owner. | Truy cập đúng dữ liệu sau authentication. |
| **I02** | Globex token → Globex route hợp lệ. | Truy cập riêng Globex. |
| **I03** | Acme token → Globex route. | Deny, không cho data xuyên tenant. |
| **I04** | Globex token → Acme route. | Deny, không cho data xuyên tenant. |
| **I05** | Cùng `sub=usr_17` tại hai issuers. | Không coi là cùng actor khi thiếu namespace. |
| **I06** | Issuer chung, token Acme có `tenant_id=acme`. | Globex resource denied dù `iss` đúng. |
| **I07** | `active:true`, `iss` sai issuer cấu hình. | Deny, không fallback AS khác. |
| **I08** | `active:true`, `iss` thiếu khi policy bắt buộc. | Deny/fail closed. |
| **I09** | `active:true`, `tenant_id` thiếu/sai kiểu. | Deny hoặc yêu cầu trusted mapping khác. |
| **I10** | `active:true`, `aud=api://payments` ở Orders. | Deny. |
| **I11** | Issuer prefix giống nhau: Acme và Acme-Other. | Exact compare, không substring. |
| **I12** | `aud` ở dạng String hoặc Collection. | Xử lý đúng schema; không match substring. |
| **I13** | AS trả `active:false`. | Deny; không thử issuer khác. |
| **I14** | AS HTTP 401 vì RS credential sai. | Fail closed, báo lỗi cấu hình. |
| **I15** | AS HTTP 429/500. | Không cache thành inactive/success. |
| **I16** | AS DNS/connect/read timeout. | Fail closed hoặc cache còn hạn được phép. |
| **I17** | Response `"active":"true"` string. | Protocol error, không authentication. |
| **I18** | Unknown tenant route. | Deny, không default issuer. |
| **I19** | Tenant disabled trong registry. | Deny kể cả manager cache cũ. |
| **I20** | `X-Issuer` chứa arbitrary URL. | Không HTTP egress ra URL do caller chỉ định. |
| **I21** | `X-Tenant-Id` tự khai không được xác minh. | Không tạo trusted tenant principal. |
| **I22** | Mismatch HTTP Host/forwarded host qua proxy. | Canonical/trusted routing không spoof. |
| **I23** | URL path traversal/normalization. | Không chọn AS A nhưng truy cập resource B. |
| **I24** | Token Acme gửi đến AS Globex do bug. | Test phát hiện wrong egress, không chỉ 401. |
| **I25** | Orders và Payments cùng issuer nhưng audience khác. | Không dùng token/orders scope tại Payments. |
| **I26** | Positive cache Acme bị Globex lookup. | Cache namespace ngăn cross-tenant success. |
| **I27** | Negative cache Acme bị Globex lookup. | Không cross-tenant false denial. |
| **I28** | AS trả `Cache-Control: no-store`. | Không lưu response/derived metadata trái policy. |
| **I29** | Token expired, cache entry còn. | Deny theo `exp`/TTL policy. |
| **I30** | Token revoked, AS replicas không đồng bộ. | Đo revocation freshness, không fail open. |
| **I31** | Tenant AS circuit breaker OPEN. | Fail closed; không chặn unrelated issuer nếu có cô lập. |
| **I32** | Token guessing độc hại từ một tenant. | Rate limiting/bulkhead, không tràn pools toàn SaaS. |
| **I33** | RS credential Acme bị rotate. | Globex identity/secret không bị thay nhầm. |
| **I34** | Registry entry bị đổi URI thành attacker URL. | Validation/allowlist/egress chặn SSRF. |
| **I35** | Issuer migration v1→v2, token v1 còn sống. | Không brute-force issuer; policy chuyển đổi được duyệt. |
| **I36** | Cache key dùng policy version cũ. | Invalidation/namespace version tránh stale config. |
| **I37** | Acme tenant bị suspend. | Không dùng manager cache cũ cho phép route. |
| **I38** | Token M2M không có user `sub`. | Service principal policy, không tạo user giả. |
| **I39** | DPoP-bound token thiếu proof. | Deny dù active đúng issuer/tenant. |
| **I40** | mTLS-bound token cert khác key binding. | Deny, không downgrade thành bearer. |
| **I41** | Gateway identity header bị Client spoof. | Strip/overwrite + backend trust check. |
| **I42** | Scope hợp lệ, sai order owner cùng tenant. | BOLA/IDOR denied. |
| **I43** | Scope hợp lệ, đúng owner alias nhưng sai tenant. | Cross-tenant denied. |
| **I44** | Token Acme từ RS→RS thiếu downstream audience. | Deny, dùng token exchange/service credential khi cần. |
| **I45** | HTTP 401 khi test bearer header malformed. | Không nhầm với AS `active:false`; không cache invalid kết quả giả. |
| **I46** | Service method self-invocation bypass `@PreAuthorize`. | Integration test phát hiện, không có side effect. |
| **I47** | Multi-tenant manager cache không giới hạn. | Capacity bounded, eviction/tenant suspension cleanup. |
| **I48** | Raw bearer token/secret được log khi debug issuer. | Privacy/secret redaction kiểm tra bắt lỗi. |

### Test ưu tiên cho rủi ro xuyên tenant

Ưu tiên **I03–I11, I18–I24, I26–I27, I34–I37 và I41–I44**: chúng bắt các lỗi **chọn sai AS, nhầm issuer/tenant, cache pollution, SSRF và object authorization**. Test phải quan sát **outbound HTTP requests, AS credentials và side effects**, chứ không chỉ HTTP 401/403.

## 32. Quy trình điều tra sự cố issuer/tenant mismatch

Tình huống điển hình: sau deployment, một số khách hàng Acme nhận 401 hoặc 403 dù vừa đăng nhập thành công.

### Bước 1: Xác định nơi từ chối

```text
Client -> Gateway -> Resource Server
    |
    +-- Bearer token header malformed/missing?
    +-- Wrong tenant route or Host canonicalization?
    +-- Wrong SecurityFilterChain / manager selected?
    +-- Wrong AS URI or RS introspection credential?
    +-- AS active:false versus dependency timeout/HTTP401?
    +-- AS active:true but iss/tenant/aud mismatch?
    +-- Scope missing?
    +-- Object tenant/owner policy denied?
```

**Đừng gộp mọi 401 thành token expired**. AS credential error, wrong issuer routing và token inactive là các vấn đề khác nhau; nếu gộp, Client có thể liên tục refresh token và tăng tải AS.

### Bước 2: Kiểm tra cấu hình an toàn

- Registry đang gắn Acme với issuer và URI nào? Thay đổi gần đây có được duyệt không?
- TLS/AS metadata có khớp expected issuer không?
- `@Qualifier`/`@Order`/`securityMatcher` có đúng tenant path sau Gateway rewrite?
- Response AS có `active:true` nhưng không có `iss`/`tenant_id` theo contract?
- Có cache positive/negative entries mang namespace v1 sau migration?
- Tenant có bị suspend, grant bị revoked hoặc AS replica lag?
- Credential introspection có bị rotate sai hoặc thiếu quyền truy vấn metadata?

**Không bật debug log toàn bộ HTTP headers/body** vì có raw Bearer token và client secret. Dùng request ID, issuer alias, AS cluster, outcome code, tenant-bound decision và thời gian call.

### Bước 3: Khôi phục không làm yếu authentication

1. Nếu wrong configuration, sửa registry qua **trusted change control** và canary deploy.
2. Nếu wrong AS credential, rotate đúng tenant/RS identity, không lấy tạm secret từ tenant khác.
3. Nếu issuer migration lỗi, chỉ chấp nhận issuer cũ theo **plan có hạn và phân tuyến an toàn**.
4. Nếu cache polluted, invalidate **namespace tenant/issuer/policy version liên quan**.
5. Nếu AS outage, fail closed và áp dụng bounded retries/verified cache theo policy; không skip introspection.
6. Nếu AS thiếu metadata bắt buộc, sửa AS contract hoặc dùng trusted mapping được duyệt; không tự điền `iss` từ request.
7. Test lại active/inactive, cross-tenant wrong-token, missing audience, expiry/revocation và no side effects.

### Bước 4: Postmortem và kiểm soát dài hạn

Ghi lại:

- Root cause: registry, issuer metadata, routing, RBAC, cache, AS liveness hay Client token issuance.
- Có token/secret nào bị gửi sai trust domain không? Nếu có, đánh giá incident và rotate/revoke cần thiết.
- Những tenants/RS nào bị ảnh hưởng và thời lượng deny/unauthorized access nếu có.
- Những tests/alerts nào còn thiếu (wrong AS outbound request, wrong-issuer active response, tenant binding mismatch).
- Cần cải tiến allowlist, key/version rotation, refresh/replication, metrics hoặc IAM permission như thế nào.

**Không rollback bằng cách tắt issuer/tenant/audience validator** nếu chưa có security-equivalent policy thay thế.

## 33. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Decode chuỗi opaque như JWT để lấy `iss`. | Không có schema/chứng cứ xác thực. | Chọn AS từ trusted route/registry, introspect. |
| Ghép `X-Issuer` thành HTTP introspection URL. | SSRF, rò raw token/RS credentials. | Allowlisted endpoints, egress policy. |
| Coi tenant path là bằng chứng thuộc tenant. | Cross-tenant access nếu không kiểm token. | Post-introspection binding của issuer/tenant/aud. |
| Chỉ kiểm `iss` khi nhiều tenant cùng issuer. | Shared-issuer cross-tenant access. | Bắt buộc `tenant_id`/trusted mapping. |
| Chỉ kiểm `tenant_id`, bỏ issuer. | Token của AS không đáng tin có thể được nhận. | Trusted AS + issuer provenance/binding. |
| So issuer bằng `startsWith`. | Prefix confusion Acme/Acme-Other. | Exact contract matching. |
| Nếu thiếu `iss` thì tự điền expected issuer từ request. | Che lỗi AS/misrouting. | Require claim hoặc proven AS endpoint contract. |
| AS Acme `active:false` → thử Globex AS. | Token exfiltration, confused deputy. | Không fallback khác issuer. |
| Một global `OpaqueTokenIntrospector` default cho mọi tenant. | Gửi token/credential sai AS. | Per-tenant manager/introspector hoặc trusted resolver. |
| Không giới hạn dynamic manager cache. | Memory/pool exhaustion theo số tenants. | Bounded managers, lifecycle và registry version. |
| Tenant suspended nhưng manager cache còn allow. | Tenant bị tắt vẫn truy cập. | Status check + immediate invalidation. |
| Dùng raw bearer token làm Redis key/log. | Credential leak và privacy incident. | Namespaced HMAC key, redaction. |
| Cache positive vượt `exp` hoặc revocation budget. | Token revoked/expired vẫn accepted. | TTL bounds, invalidation, AS consistency test. |
| Cache AS timeout thành `active:false`. | AS outage gây 401 dài cho valid users. | Phân biệt dependency error, không negative cache. |
| Scope đúng thì đọc mọi order tenant. | BOLA/IDOR. | Object ownership + tenant predicate. |
| Username/email dùng làm cross-issuer identity key. | Identity collision, PII leakage. | Namespaced `(issuer,tenant,sub)`/internal mapping. |
| Client Credentials thiếu `sub` thì tạo user giả. | Misattribution/privilege escalation. | Service principal policy riêng. |
| Có `cnf.jkt` nên bỏ DPoP proof. | Replay/stolen token reuse. | Proof validation từng request. |
| mTLS RS→AS được hiểu là token Client→RS sender-bound. | Bỏ kiểm key possession của Client. | Phân biệt hai hop. |
| Dùng `@WithMockUser` test để kết luận issuer routing đã đúng. | Không kiểm HTTP AS/credentials. | Fake AS integration + unit decorator tests. |
| Gateway tin headers từ Internet. | Tenant/subject spoofing. | Strip/overwrite, internal channel trust. |
| Migration bật accept-all issuer. | Nhận token issuer không được phép. | Migration window với allowlist và expiry. |

## 34. Checklist production và câu hỏi ôn tập

Trước khi đưa opaque access token multi-tenant vào production:

1. **Xác định mô hình issuer**: issuer riêng, issuer chung, hay migration/hybrid; không đồng nhất issuer với tenant.
2. **Giữ trusted registry** của tenant→AS endpoint/issuer/credential/audience; bảo vệ control plane và chống SSRF.
3. **Chọn AS trước introspection** bằng route/trust context đã được allowlist, không giải mã opaque token tùy ý hoặc gửi token sang nhiều AS.
4. **Phân biệt RS credential với OAuth Client `client_id`** và user subject; dùng least privilege per tenant/RS nếu AS hỗ trợ.
5. **Kiểm Boolean `active` thật**, không coi HTTP 200 là token hợp lệ; phân biệt false với timeout/HTTP errors.
6. **Kiểm issuer/tenant/audience chính xác** theo hợp đồng; `iss` tùy chọn theo RFC 7662 nhưng policy có thể bắt buộc.
7. **Nếu shared issuer**, yêu cầu trusted tenant binding; không cho `iss` một mình quyết định tenant.
8. **Dùng namespaced subject identity** theo issuer/tenant/`sub`, không username/email làm key toàn cục.
9. **Ánh xạ scope→authority** và kiểm tenant/object-level authorization ở service/repository.
10. **Nếu nhiều filter chains**, kiểm `@Order`, `securityMatcher`, `@Qualifier` và fallback deny.
11. **Nếu nhiều tenants động**, dùng resolver/manager registry bounded, versioned, không tạo manager vô hạn hoặc default issuer cho unknown tenant.
12. **Thiết lập HTTPS/TLS/secret rotation** RS→AS; đừng log credential/raw Bearer token.
13. **Cache có namespace issuer/RS/tenant/audience**, TTL ≤`exp`/revoke SLA, tuân thủ no-store và AS permission.
14. **Phân loại negative caching** chỉ cho AS strict inactive được phép; không cache local policy denial hoặc AS outage.
15. **Có timeout/circuit/bulkhead** theo tenant/AS, fail closed khi thiếu bằng chứng active hợp lệ.
16. **Nếu token sender-constrained**, kiểm DPoP/mTLS proof từng request theo URI/cert đúng.
17. **Gateway phải sanitize forwarded/identity headers**, backend kiểm trust và canonical path.
18. **Migration issuer phải có plan** cho token cũ, cache namespace, token re-issue và sunset policy.
19. **Test cross-tenant** gồm wrong issuer, wrong tenant, same sub, missing aud, AS URI egress, registry change và replay.
20. **Test không có side effects** khi authentication/authorization fail; không chỉ assert status.

### Câu hỏi ôn tập

**1. Vì sao không đọc `iss` từ opaque token như JWT?**  
Opaque access token không có định dạng claims tự mô tả được chuẩn bảo đảm. RS phải chọn trusted AS trước rồi introspect; nếu AS trả `iss` thì kiểm sau khi có response đã xác minh.

**2. Issuer riêng và tenant riêng có phải luôn trùng nhau?**  
Không. Một issuer có thể phục vụ nhiều tenants, hoặc từng tenant có issuer riêng. Vì thế identity/access policy phải biết quan hệ issuer–tenant thực tế.

**3. AS trả `active:true` nhưng `tenant_id=globex` cho request Acme thì sao?**  
Từ chối. Active không thay kiểm ranh giới tenant, audience, scope và ownership.

**4. Tại sao không dùng `X-Issuer` từ request để tạo URL introspection?**  
Nó là input do caller điều khiển, có thể gây SSRF và tiết lộ raw bearer token/RS credential tới attacker hoặc tenant khác.

**5. `iss` thiếu trong RFC 7662 response có phải AS vi phạm tiêu chuẩn?**  
Không nhất thiết; `iss` là optional theo RFC. Nhưng nếu API yêu cầu issuer metadata theo contract thì thiếu là **lỗi hợp đồng đối với ứng dụng** và phải fail closed, hoặc dùng một provenance contract khác đã kiểm chứng.

**6. Với shared issuer, chỉ kiểm issuer có đủ bảo vệ dữ liệu Acme/Globex không?**  
Không. Cần tenant binding đã xác minh, role/permission theo tenant và ownership theo đối tượng.

**7. Vì sao nên dùng khóa actor `(issuer,tenant,sub)`?**  
Cùng `sub` có thể đại diện những chủ thể khác nhau ở các trust domains; namespace tránh identity collision và cross-tenant ACL lỗi.

**8. Test MockMvc `opaqueToken()` có xác minh đúng introspection URI tenant không?**  
Không. Nó dựng authentication fixture và thường bypass HTTP introspection. Cần fake AS integration với hai endpoints để assert **request chỉ gửi đến đúng AS** và credential đúng.

**9. Nếu AS Acme timeout, có được thử AS Globex để giữ uptime không?**  
Không. Đó là trust domain khác, có thể làm lộ token. Chỉ trusted replicas của cùng issuer/AS theo hợp đồng failover được dùng; nếu không có kết quả đáng tin thì fail closed.

**10. Issuer đúng nhưng token DPoP thiếu proof có được xử lý nghiệp vụ không?**  
Không. Sender binding phải được xác minh từng request nếu token profile yêu cầu, cùng với các ràng buộc issuer/tenant/audience.

**Ghi nhớ cốt lõi:** **Issuer theo tenant là bài toán định tuyến đến đúng authority và ràng buộc metadata với đúng ranh giới dữ liệu**, không chỉ là gắn tenantId vào URL. Với **opaque token**, RS thường **không thể biết issuer từ chuỗi credential**: phải dùng registry/routing đáng tin để chọn AS, xác minh `active` qua introspection, rồi kiểm **issuer, tenant, audience, scope và quyền trên từng tài nguyên**. Cache/timeout/revocation, Gateway và sender-constrained tokens đều phải giữ nguyên cách ly tenant. Khi thiếu bằng chứng hợp lệ, **fail closed**.

### Tài liệu tham khảo chính thức

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — OAuth 2.0 Resource Server Multitenancy](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/multitenancy.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — SecurityFilterChain Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — SpringOpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html)
- [Spring Security API — AuthenticationManagerResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/authentication/AuthenticationManagerResolver.html)
- [Spring Security Test — OAuth2 MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)



