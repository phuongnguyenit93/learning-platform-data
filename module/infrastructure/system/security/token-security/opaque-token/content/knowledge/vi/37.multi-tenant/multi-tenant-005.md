# Scope theo tenant trong OAuth 2.0 Opaque Access Token

## 1. Bài toán: có scope nhưng vẫn không được vào tenant khác

Một nền tảng SaaS phục vụ hai doanh nghiệp **Tenant Alpha** và **Tenant Beta**. Cả hai sử dụng một Documents API:

```http
GET /api/tenants/alpha/documents/42 HTTP/1.1
Host: documents-api.example.com
Authorization: Bearer opq_SYNTHETIC_ALPHA_TOKEN
```

Resource Server (RS) gửi opaque access token đến Authorization Server (AS) bằng introspection theo RFC 7662. Một response minh họa:

```json
{
  "active": true,
  "scope": "documents:read",
  "sub": "user-42",
  "client_id": "web-portal",
  "aud": "https://documents-api.example.com",
  "exp": 1893456000,
  "tenant_id": "alpha"
}
```

**`active=true` chưa đủ để đọc mọi tenant.** Scope `documents:read` chỉ cho biết khả năng thao tác được cấp cho token. Tenant binding `alpha` là một điều kiện riêng theo hợp đồng AS/RS, còn document 42 có thể bị object ACL hoặc membership chặn.

Nếu một ứng dụng chỉ kiểm:

```java
.requestMatchers(HttpMethod.GET, "/api/tenants/**/documents/**")
.hasAuthority("SCOPE_documents:read")
```

thì token của Alpha vẫn có thể vượt qua **route-level scope check** khi caller đổi path thành `/api/tenants/beta/documents/...`. Nếu business layer không kiểm tenant và object ownership, ứng dụng có nguy cơ **Broken Object Level Authorization (BOLA/IDOR)** xuyên khách hàng.

> **Nguyên tắc:** Quyền API là giao của **trạng thái token hợp lệ, đúng issuer/audience, đúng scope, đúng tenant binding, membership/role còn hiệu lực và quyền trên đối tượng thực**. Không dùng scope như giấy thông hành cho mọi tenant.

Bài thuộc chương **Multi-tenant**, đề mục **Scope theo tenant**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu module là hiểu opaque access token OAuth 2.0, phân biệt JWT, kiểm trạng thái qua introspection, quản lý scope, audience, thời hạn, thu hồi, cache và resilience an toàn.

## 2. Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Phân biệt OAuth scope, tenant identity, tenant membership và object authorization.
2. Phân tích introspection `active`/`scope`/`aud` với metadata tenant tùy chỉnh.
3. Xây policy `issuer × audience × tenant × scope × resource × action`.
4. So sánh single-tenant token với token đa tenant.
5. Chọn cách biểu diễn scope chung + tenant binding, namespaced scope hoặc tenant grants.
6. Thiết kế issuance, consent và chuyển tenant mà không tạo privilege escalation.
7. Phân biệt user-delegated token với M2M Client Credentials token.
8. Kiểm tenant source trong URL/path/header, chống confused deputy.
9. Triển khai Spring Security 6.x opaque introspector với tenant-aware authorization.
10. Chặn cross-tenant IDOR qua database queries và object ACL.
11. Xử lý revoke/expiry/membership change và caching theo tenant đúng SLO.
12. Viết tests, metrics và runbook để xác minh tenant isolation.

Ví dụ dựa trên **Java 17+, Spring Boot 3.x, Spring Security 6.x Servlet/MVC**. API Spring có thể thay đổi theo version, nên compile/test với dependency được khóa. WebFlux dùng reactive stack tương ứng.

## 3. Định nghĩa thuật ngữ, đừng trộn hai chiều quyền

| Thuật ngữ | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| Authorization Server (AS) | Ai phát token và xác minh trạng thái? | `https://auth.example.com`. |
| Resource Server (RS) | API nào nhận access token? | Documents API. |
| Issuer | Token đến từ trust domain nào? | `auth-main`. |
| Audience | Token cấp cho resource nào? | `https://documents-api.example.com`. |
| Subject | User/service nào được đại diện? | `user-42`. |
| OAuth Client | Ứng dụng nào lấy token? | `web-portal`. |
| Tenant | Dữ liệu thuộc khách hàng nào? | Alpha/Beta. |
| OAuth scope | Token được làm thao tác gì? | `documents:read`. |
| Membership | Principal còn thuộc tenant không? | User-42 là editor Alpha. |
| Tenant role | Principal có vai trò gì trong tenant? | viewer/editor/owner. |
| Object ACL | Có được đọc document cụ thể không? | Document 42 thuộc Alpha. |
| Opaque token | Bearer handle mà RS không tự giải mã tin cậy. | `opq_...`. |
| Introspection | AS kiểm trạng thái token, trả metadata cho authorized RS. | `POST /oauth2/introspect`. |

### 3.1. Tenant ID không phải OAuth standard field bắt buộc

`tenant_id` là **extension/application contract**, không phải trường bắt buộc của RFC 7662. AS có thể dùng metadata khác hoặc lưu trusted server-side binding. RS phải xác minh format, type, origin và semantics; không bịa tenant khi không được cung cấp.

### 3.2. Opaque token khác JWT

- Với JWT, RS có thể kiểm chữ ký/issuer/audience/expiry và claims locally theo policy nhưng revoke tức thì có thể đòi thêm mechanism.
- Với opaque token, RS thường cần AS introspection hoặc một verified cache snapshot có giới hạn.
- Cả hai vẫn phải kiểm tenant boundary, scope, membership, object ownership và sender-bound proof nếu profile yêu cầu.

### 3.3. Scope không tự chứng minh membership

Token `documents:read` không có nghĩa user có quyền đọc mọi document của mọi tenant. Tenant membership/role/object policies là những constraints khác.

## 4. Mô hình quyết định giao của các quyền

\[
\begin{aligned}
\operatorname{Permit}(T,R,O,A) ={}&
\operatorname{VerifiedActive}(T) \\
&\land \operatorname{TrustedIssuer}(T) \\
&\land \operatorname{AudienceMatches}(T,R) \\
&\land \operatorname{AllowedTypeAndTime}(T) \\
&\land \operatorname{TenantBound}(T,\operatorname{TenantOf}(O)) \\
&\land \operatorname{ScopeAllows}(T,A) \\
&\land \operatorname{MembershipAllows}(T,O,A) \\
&\land \operatorname{ObjectPolicyAllows}(T,O,A).
\end{aligned}
\]

Nếu token sender-constrained (DPoP/mTLS), còn phải xác minh proof người trình token ở request hiện tại.

```text
Effective permissions =
    token scopes
    INTERSECTION tenant-specific role/membership permissions
    INTERSECTION resource object ACL
    INTERSECTION issuer/audience/type/expiry constraints
    INTERSECTION sender proof policy (if required)
```

**Không dùng UNION.** Nếu user editor Alpha nhưng token chỉ `documents:read`, không tự bổ sung write. Nếu token write Alpha nhưng document thuộc Beta, không được ghi Beta.

### 4.1. Tenant lấy từ resource thực

Trong URL `/api/tenants/alpha/documents/42`, chuỗi `alpha` là yêu cầu do Client gửi, **không phải bằng chứng document thuộc Alpha**. Query dữ liệu phải có điều kiện tenant và kiểm tenant of record; không chỉ đọc row theo `id=42`.

### 4.2. Default deny

Thiếu tenant binding theo contract, không xác minh được membership hoặc thiếu scope → deny. Không tự dùng tenant đầu tiên, tenant default “public” hay trust tenant header để lấp lỗ hổng.

## 5. Một request đi qua những trust boundaries nào?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Documents Resource Server
    participant I as Opaque Token Introspector
    participant AS as Authorization Server
    participant P as Tenant Policy Service
    participant DB as Tenant Database

    C->>RS: GET /api/tenants/alpha/documents/42 Bearer T
    RS->>I: introspect(T)
    I->>AS: HTTPS POST form token=T + RS client authentication
    AS-->>I: HTTP 200 active=true tenant_id=alpha scope=documents:read
    I-->>RS: Verified principal and metadata
    RS->>RS: Check issuer, aud, type, exp, tenant, scope
    RS->>P: Verify subject/client membership and role in alpha
    P-->>RS: Decision
    RS->>DB: Find document WHERE tenant_id=alpha AND id=42
    DB-->>RS: Document or not found
    RS->>RS: Object ownership/ACL check
    RS-->>C: Data only if every constraint passes
```

Các trust boundary:

1. **Client → RS:** mọi path/query/header là untrusted, kể cả `X-Tenant-ID`.
2. **RS → AS:** gọi đúng AS HTTPS/introspection endpoint tin cậy, RS caller credential riêng.
3. **AS → RS:** metadata đã xác minh qua protocol/AS caller authorization mới dùng được.
4. **RS → tenant policy/data:** kiểm membership và document tenant từ nguồn authoritative.
5. **RS → Client:** không trả object/metadata của tenant khác qua lỗi hoặc debug endpoint.

## 6. Scope theo thao tác và role theo tenant

Giả sử một người dùng có:

| Tenant | Role | Role-allowed actions | Token Alpha được cấp |
|---|---|---|---|
| Alpha | Editor | read, write | `documents:read`. |
| Beta | Viewer | read | Không nằm trong token Alpha. |
| Gamma | Revoked | none | Không. |

Token Alpha chỉ read, dù người dùng có thể write theo role Alpha. Nó cũng không mở quyền read Beta dù người dùng là member Beta, trừ khi token được phát một cách rõ ràng cho Beta theo mô hình multi-tenant được phê duyệt.

### 6.1. Role phải gắn tenant

Một row `user_id=user-42, role=admin` toàn cục dễ dẫn tới privilege confusion nếu admin chỉ thuộc Alpha. Mô hình RBAC tốt hơn có `(tenant_id, subject_id, role)`, trừ global administrator được quản trị ở trust domain riêng.

### 6.2. Object authorization luôn là vòng cuối

Một user có `documents:read` và tenant membership Alpha vẫn không mặc nhiên xem document private của người khác. Resource-level ACL/business invariants còn phải được kiểm.

### 6.3. Issuer/audience không thay tenant

`aud=documents-api` chỉ xác định RS. `tenant_id=alpha` xác định ranh giới dữ liệu. Không so tenant với URL audience bằng substring.

## 7. Ba mô hình biểu diễn tenant scope

| Mô hình | Ví dụ | Lợi ích | Đổi lại |
|---|---|---|---|
| **A: Scope chung + single tenant binding** | `scope=documents:read`, `tenant_id=alpha`. | Đơn giản, blast radius nhỏ, exact match. | Chuyển tenant có thể cần token mới. |
| **B: Namespaced scope** | `tenant:alpha:documents:read`. | Permission thể hiện tenant trong tên. | Scope explosion, parser/policy phức tạp. |
| **C: Multi-tenant grants** | `tenant_grants=[{tenant_id,permissions}]`. | Hỗ trợ batch/multi-org workflows. | Metadata lớn, revoke/membership/cache phức tạp. |

Đây là **ba thiết kế ứng dụng**, không phải định dạng tenant mandatory theo RFC 6749/7662. Scope strings do AS và RS thống nhất nghĩa.

### 7.1. Lựa chọn mặc định thường dễ bảo vệ

Với SaaS APIs có dữ liệu nhạy cảm và user hoạt động trong một tenant mỗi lúc, pattern **A** thường dễ kiểm chứng hơn: một access token bound một tenant, generic operation scopes. Không phải quy tắc tuyệt đối; phải xem threat model và yêu cầu nghiệp vụ.

### 7.2. Pattern B không miễn object check

Một scope `tenant:alpha:documents:read` không tự chứng minh document trong request thuộc Alpha. Phải kiểm exact scope token và resource ownership.

### 7.3. Pattern C không được kiểm permission ở tenant bất kỳ

Một token có write ở Alpha và read ở Beta **không** có write ở Beta. Permission phải nằm trong **cùng grant entry của tenant mục tiêu**.

## 8. Pattern A: một opaque access token chỉ cho một tenant

Introspection response ví dụ:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "documents:read documents:write",
  "sub": "user-42",
  "client_id": "web-portal",
  "aud": "https://documents-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "tenant_id": "alpha",
  "tenant_binding_version": 12
}
```

`tenant_id` và `tenant_binding_version` là **custom metadata**. RFC 7662 không bảo đảm có các trường này.

### 8.1. Token Alpha không hợp lệ cho Beta

```http
GET /api/tenants/beta/documents/42
Authorization: Bearer <T-ALPHA>
```

RS phải deny vì `tenant_id=alpha` khác `requestedTenant=beta`. Việc user-42 cũng là member Beta không biến T-Alpha thành Beta token.

### 8.2. Điều kiện để permit Alpha

```text
trusted AS confirms active=true
AND expected resource audience is present
AND scope contains exact documents:read
AND tenant_id is exactly alpha
AND user/client remains eligible in Alpha
AND document 42 belongs to Alpha
AND object policy grants read
AND token not expired/revoked
```

### 8.3. Expiry/revoke/membership là ba sự kiện khác nhau

Token có thể `exp` chưa hết nhưng user vừa bị xóa khỏi Alpha, hoặc AS revoke cả grant. RS cache có thể stale; membership policy freshness, AS revoke events và cache TTL phải có budget rõ.

## 9. Pattern B: tenant trong tên scope — tránh “scope explosion”

Một AS và RS có thể thống nhất các chuỗi:

```text
tenant:alpha:documents:read
tenant:alpha:documents:write
tenant:beta:documents:read
```

Dấu hai chấm có thể xuất hiện trong scope-token theo RFC 6749. Tuy nhiên, `tenant:alpha:documents:read` là **quy ước do hệ thống định nghĩa**, không phải OAuth chuẩn hóa cách hiểu tenant/scope.

### 9.1. Đừng dùng substring matching

```java
// PHẢN VÍ DỤ: "alpha" có thể match cả "alpha-extra".
boolean allowed = scopeString.contains("tenant:" + tenantId);
```

Chuỗi chứa “alpha” chưa chứng minh **đúng tenant** hoặc action cụ thể. Các scope cần được phân tách thành tập các exact strings rồi so toàn phần.

### 9.2. Exact authority match

```java
String requiredScope =
    "tenant:" + canonicalTenantId + ":documents:read";

boolean allowed = authentication.getAuthorities()
    .stream()
    .anyMatch(a ->
        a.getAuthority().equals("SCOPE_" + requiredScope)
    );
```

Chỉ an toàn nếu `canonicalTenantId` đến từ trusted, validated routing and resource context và các authorities thực sự được map từ **verified AS response**.

### 9.3. Wildcard không mặc nhiên có nghĩa

`tenant:*:documents:read` chỉ là một scope string; OAuth 2.0 không quy định dấu `*` là wildcard tenant. Nếu policy nội bộ muốn hỗ trợ wildcard, phải có approval và isolation controls, tuyệt đối không suy diễn wildcard từ một chuỗi không được định nghĩa.

### 9.4. Quản trị tăng trưởng

Số strings lý thuyết có thể tăng theo `tenants × operations × products`. Với 100.000 tenants và 40 operations, có 4 triệu scope identifiers tiềm năng, làm phức tạp registration, consent, mapping, documentation và revocation. Không dùng pattern B chỉ để khỏi lưu tenant binding.

## 10. Pattern C: per-tenant grants trong một token

Một token đa tenant có thể mang extension:

```json
{
  "active": true,
  "scope": "documents:read",
  "aud": "https://documents-api.example.com",
  "sub": "user-42",
  "exp": 1893456000,
  "tenant_grants": [
    {
      "tenant_id": "alpha",
      "permissions": ["documents:read", "documents:write"]
    },
    {
      "tenant_id": "beta",
      "permissions": ["documents:read"]
    }
  ]
}
```

**`tenant_grants` là custom introspection metadata**, không phải RFC 7662 mandatory response. `scope` chung vẫn cần được áp như upper bound. Nếu token có `scope="documents:read"`, Alpha grant write không tự cho phép write.

### 10.1. Hai chiều phải giao nhau

```text
Can write Alpha =
    token.scope includes documents:write
    AND tenant_grants[alpha] includes documents:write
    AND user/client current policy authorizes write Alpha
    AND target document is owned by Alpha
```

Nếu scope chung chỉ read, phép giao trên vẫn deny write.

### 10.2. Không dùng quyền của Alpha để vào Beta

Sai:

```text
IF any tenant_grant has documents:write
AND requestedTenant is present somewhere
THEN allow write
```

Đúng: tìm **đúng tenant grant entry**, kiểm action trong entry đó và phạm vi token/action-wide scope.

### 10.3. Metadata minimization

Danh sách 10.000 tenant grants vừa là rủi ro privacy vừa gây tốn network/AS CPU/RS RAM. Một RS chỉ phục vụ Alpha có thể không cần nhìn tenant membership Beta. AS cần kiểm **introspection caller permissions** và giới hạn response phù hợp.

### 10.4. Revoke một tenant trong token đa tenant

Nếu user bị gỡ khỏi Beta, phải bảo đảm RS không tiếp tục tin grant cũ. Có thể revoke/reissue toàn token, dùng per-tenant epoch, fresh membership check hoặc hệ thống nhất quán tương ứng. Không chỉ sửa menu dropdown ở UI.

## 11. OAuth scope chuẩn nghĩa gì trong multi-tenant?

Theo RFC 6749, `scope` là một danh sách scope-token phân cách bằng ASCII space. Ví dụ:

```text
documents:read documents:write reports:export
```

### 11.1. Các lỗi parser thường gặp

- `scope.contains("read")` nhận nhầm `reports:read-all`.
- `scope.contains("tenant:alpha")` nhận nhầm `tenant:alpha-extra`.
- Lowercase/Unicode normalize tên scope khi contract yêu cầu exact matching.
- Tự map `ROLE_ADMIN` từ Client header thành OAuth scope.
- Xem `scope` vắng mặt là full access.
- Gộp permission của hai tenant từ metadata thành một global union.
- Cho phép `scope="*"` mà không có explicit AS/RS policy.

### 11.2. Resource audience khác tenant

RFC 8707 Resource Indicators có thể giúp ràng token cho đúng resource. `aud=documents-api` không chứng minh tenant Alpha; còn `tenant_id=alpha` không chứng minh token được dùng ở Billing API. **Phải kiểm cả hai**.

### 11.3. Token scopes là upper bound

Một user role Owner Alpha có `documents:delete` theo IAM nhưng OAuth Client chỉ được cấp `documents:read`. RS phải deny delete, không nhìn role mà bỏ hạn chế scope đã cấp.

## 12. AS cấp token phải kiểm tenant trước khi phát

AS không được nhận tham số `tenant=alpha` từ bất kỳ Client rồi tin đó là entitlement.

Một issuance pipeline:

```text
1. Authenticate subject (user or service principal).
2. Authenticate/authorize OAuth Client.
3. Obtain requested tenant (untrusted selection input).
4. Resolve canonical tenant ID via trusted registry.
5. Check current subject/client membership or delegation for tenant.
6. Check requested scopes against Client, user, consent, tenant policy.
7. Check audience/resource restrictions.
8. Set explicit tenant binding and fixed token/grant metadata.
9. Attach expiry, issuance context and revocation handle.
10. Store authoritative server-side token state, then issue opaque handle.
```

### 12.1. Quyền thực nhận là giao của các hạn chế

```text
Issued scopes =
    client-allowed scopes
    INTERSECTION requested scopes
    INTERSECTION subject/delegation permitted actions
    INTERSECTION tenant policy
    INTERSECTION consent-approved scopes (where applicable)
```

### 12.2. Không leak membership qua error

Khi Client yêu cầu tenant ID không được phép, AS nên có error semantics phù hợp và rate limit, không tiết lộ toàn bộ danh sách tenants mà user không có quyền biết.

### 12.3. Tenant selector là extension, không phải OAuth core

`tenant_id` hoặc `organization` trong authorization request nếu dùng là application/profile-specific parameter. AS phải xác minh server-side; không coi có query parameter tenant là chứng minh được phép truy cập.

### 12.4. Audit

Audit có thể ghi canonical tenant ID, Client ID, subject ID trong hệ thống protected audit với mục đích và retention rõ; **không ghi raw access token hoặc Client secret**.

## 13. Authorization Code + PKCE và chuyển tenant

Một web/mobile Client có thể cho user chọn Alpha rồi Beta.

```mermaid
sequenceDiagram
    autonumber
    participant User
    participant App as OAuth Client
    participant AS as Authorization Server
    participant RS as Documents Resource Server

    User->>App: Chọn Alpha
    App->>AS: Authorization request + PKCE + tenant selection
    AS->>AS: Verify Client + consent + membership Alpha
    AS-->>App: Authorization code
    App->>AS: Exchange code + code_verifier
    AS-->>App: Alpha-bound access token T-A
    App->>RS: GET /tenants/alpha/documents Bearer T-A
    RS->>AS: Introspect T-A
    AS-->>RS: active=true tenant_id=alpha scope=documents:read
    User->>App: Chuyển sang Beta
    App->>AS: Obtain appropriately authorized Beta token
    AS->>AS: Verify Beta membership, consent, scope
    AS-->>App: Beta-bound access token T-B
```

### 13.1. UI context không đổi token

Chọn Beta ở dropdown không sửa `tenant_id=alpha` server-side của T-A. Nếu middleware tiếp tục gửi T-A tới Beta, RS phải deny.

### 13.2. Giữ token theo context

Nếu Client quản lý nhiều access tokens, phải chọn đúng token theo tenant và audience. Không để multi-tab race thay token Beta vào request Alpha hoặc ghi raw token/secret vào URL, logs, crash reports.

### 13.3. Không giả định mỗi chuyển tenant cần login lại

User có thể vẫn có AS session/SSO và lấy token đúng grant mà không nhập lại mật khẩu, tùy AS/consent/security policy. **Nhưng phải có issuance/authorization decision hợp lệ cho tenant mới.**

### 13.4. Tenant membership bị thu hồi giữa session

Đổi tenant không được dựa vào membership data đã lưu vô hạn ở frontend. AS phải kiểm policy trong issuance/refresh; RS cần freshness strategy cho những thay đổi trong vòng đời access token.

## 14. Refresh token, token rotation và tenant boundary

Refresh token là credential để OAuth Client xin token mới tại AS, **không dùng làm access token gửi RS**.

### 14.1. Single tenant grant

Một refresh-token family của Alpha không nên được đổi thành Beta access token chỉ vì Client thêm `tenant_id=beta` nếu AS chưa thực hiện authorization mới thích hợp. AS phải ràng grant, Client, subject, consent và tenant policy.

### 14.2. Rotation/reuse detection

Refresh token rotation và reuse detection là lớp bảo vệ độc lập. Nếu phát hiện compromise, AS có thể revoke refresh family và access tokens/grants liên quan theo chính sách. RS cache phải tôn trọng revocation propagation.

### 14.3. Khi tenant bị xóa khỏi user

- AS cần ngăn refresh tạo token cho tenant không còn quyền.
- Existing access token có thể cần revoke hoặc tenant epoch invalidation.
- RS positive cache có thể còn active snapshot tới deadline được phê duyệt.
- Critical operations có thể yêu cầu fresh membership/online verification.
- Đo from authoritative removal commit → cuối cùng RS deny theo tenant security SLO.

### 14.4. Không để một refresh token cross-tenant thành supercredential

Nếu user làm trong nhiều tenants, xem xét cấp refresh-token families hoặc grants partitioned theo tenant. Multi-tenant grant có thể hợp lệ nhưng tăng blast radius; threat model và AS policy phải explicit.

## 15. Client Credentials/M2M: tenant thuộc Client policy chứ không phải user profile

Với `grant_type=client_credentials`, access token có thể đại diện **service principal**, không có human user `sub` theo contract.

```text
Client ID: integration-alpha-export
Allowed resource: invoices-api
Allowed tenant: alpha
Allowed scope: invoices:read
```

AS phải kiểm Client registration và entitlement tenant trước khi cấp token. RS introspects và kiểm `client_id`, `tenant_id`, `scope`, `aud` phù hợp.

### 15.1. Đừng suy tenant từ tên Client ID

`integration-alpha-export` chỉ là string tên, **không phải proof**. Phải lấy binding từ AS trusted issuance metadata và registration/policy.

### 15.2. Shared integrator phục vụ nhiều tenants

Một integrator có thể có per-tenant delegations, quota và expiry. RS không được chấp nhận `tenant=any` hoặc cross-tenant access chỉ vì Client được đăng ký global. Mỗi operation phải map tới một tenant được ủy quyền.

### 15.3. Global machine admin

Machine identity có quyền quản trị mọi tenant cần được quản lý riêng bằng least privilege, approval, audit, sender constraints, ngắn hạn và thường fresh-only. Không âm thầm dùng wildcard trong generic integration token.

## 16. Introspection response và trường tenant custom

Theo RFC 7662, RS gọi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_ALPHA_TOKEN&token_type_hint=access_token
```

AS trả (giả định):

```json
{
  "active": true,
  "scope": "documents:read",
  "client_id": "web-portal",
  "token_type": "Bearer",
  "sub": "user-42",
  "aud": "https://documents-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "tenant_id": "alpha",
  "tenant_membership_epoch": 12
}
```

### 16.1. Bắt buộc hiểu đúng `active`

`active` là Boolean. AS `HTTP 200 {"active":false}` nghĩa token không được xác nhận active theo AS policy; không cho fallback cached `active=true` cũ. Response thiếu `active` hoặc `"active":"true"` string là malformed theo strict parsing.

### 16.2. Các metadata khác có thể tùy chọn

RFC 7662 có các fields chuẩn/tùy chọn như `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`. Không giả định tất cả AS đều trả đủ. Nếu tenant authorization cần `tenant_id` hoặc role/epoch, AS/RS phải thiết lập **verified metadata contract** hoặc trusted binding khác; thiếu thì deny theo policy.

### 16.3. RS caller phải được authorize để introspect

Metadata có thể tiết lộ subject và tenant. AS cần xác thực/ủy quyền introspection caller; không cho Billing RS xem tất cả tenant grants của Documents API nếu không cần. Đừng dùng Client secret user-facing SPA để gọi introspection từ browser.

### 16.4. Token lạ, expired, revoked

`active=false` không bắt buộc cho biết vì sao inactive. Đừng bật debug endpoint công khai để phân biệt tenant unknown, revoked hay user disabled; tránh token enumeration và cross-tenant information leakage.

## 17. Nguồn tenant trong URL, host, header và body

Resource Server cần phân biệt **tenant được yêu cầu** với **tenant đã được AS xác minh**.

| Nguồn | Ví dụ | Mức tin cậy |
|---|---|---|
| URL path | `/tenants/alpha/documents/42`. | Client-controlled request target. |
| Subdomain | `alpha.api.example.com`. | Route context; chỉ tin sau proxy/host validation. |
| Header | `X-Tenant-ID: alpha`. | Untrusted nếu Client tự gửi. |
| JSON body | `{"tenant_id":"alpha"}`. | Untrusted input. |
| Introspection metadata | `tenant_id=alpha` từ AS tin cậy. | Verified assertion theo AS contract. |
| Authoritative DB row | `document.tenant_id=alpha`. | Trusted resource ownership nếu query isolation đúng. |
| Tenant registry/IAM | user membership Alpha. | Trusted policy source với freshness/consistency rõ. |

### 17.1. Không cho header override token tenant

```http
GET /api/tenants/beta/documents
Authorization: Bearer <T-ALPHA>
X-Tenant-ID: beta
```

Header Beta không thay đổi token tenant Alpha. Policy phải kiểm mismatch và deny.

### 17.2. Khi gateway đặt trusted tenant header

Nếu gateway đã xác thực request và set một header internal tenant context, RS chỉ được tin nó qua **authenticated hop (mTLS/network boundary), strip/overwrite mọi header do Client tự gửi, và bind với token/path**. Header internal vẫn không được thay object tenant check.

### 17.3. Host/header injection

Khi dùng subdomain, phải validate trusted proxy, `Host`/`X-Forwarded-Host`, allowed suffix **với boundary chuẩn**, IDNA và canonical tenant lookup. Không suy tenant bằng `host.startsWith("alpha")`.

### 17.4. Body tenant khi create resource

Client có thể gửi `tenant_id` trong POST, nhưng RS nên lấy authoritative tenant context đã xác minh và ngăn Client tạo object cho tenant khác. Trường hợp API cho phép chọn tenant phải validate đúng token grant trước khi ghi.

## 18. Canonical tenant ID và exact equality

Tenant IDs thường có slug/human-readable name/UUID khác nhau; mismatch hoặc alias ambiguity có thể tạo bypass.

### 18.1. Stable identifier

`tenant_id="alpha"` trong ví dụ là slug minh họa. Production có thể dùng UUID/opaque internal ID, tách `display_name` và canonical tenant ID.

### 18.2. Không so bằng tiền tố

`alpha` không bằng `alpha-extra`; `ALPHA` không tự bằng `alpha` trừ khi registry định nghĩa case canonicalization rõ. Không dùng substring, `startsWith` hay regex linh hoạt trên security-critical tenant binding.

### 18.3. Percent-encoded và path traversal

Một path tenant có thể chứa `%2F`, `..` hoặc double encoding. Route/framework phải normalize/validate đúng rồi map tới canonical tenant registry; không so raw path ở một layer và decoded path ở layer khác.

### 18.4. Khi tenant alias đổi tên

AS và RS nên liên kết theo stable ID. Alias update không được vô tình làm token Alpha cũ trỏ sang tenant mới cùng slug.

### 18.5. Tenant unknown không tự có giá trị mặc định

Unknown/inactive/deleted tenant → deny, không rơi về default tenant hoặc global dataset.

## 19. Audience và tenant: hai trục độc lập

Một token có:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "tenant_id": "alpha",
  "scope": "invoices:read"
}
```

Không được trình token này cho Documents API chỉ vì `tenant_id=alpha`. **Audience đúng phải được kiểm độc lập**.

### 19.1. Audience comparison

Nếu `aud` là string hoặc collection theo AS format, kiểm exact value membership. Không dùng `aud.startsWith("https://documents-api.example.com")`.

### 19.2. Multi-audience tokens

Nếu AS phát token cho nhiều resources, RS vẫn kiểm nó nằm trong audience list và scopes/tenant grants được giới hạn cho resource này. Multi-audience làm tăng blast radius nếu token bị lộ, cần justification/least privilege.

### 19.3. Multi-issuer deployments

AS-A và AS-B có thể phát tokens với cùng `tenant_id="alpha"`; điều đó **không** chứng minh cùng tenant thực tế. Cache/policy phải partition theo trusted issuer, tenant namespace và resource audience.

## 20. Tenant-aware authorization phải tiếp tục tới database

Một thiết kế sai:

```java
// PHẢN VÍ DỤ: kiểm scope rồi load object chỉ theo ID.
if (hasAuthority("SCOPE_documents:read")) {
    return repository.findById(documentId);
}
```

Nếu document ID toàn cục, Client ở Alpha có thể đoán ID của Beta. Đúng hơn, API phải xác minh tenant context rồi truy vấn **tenant-scoped**:

```sql
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE tenant_id = :verifiedTenantId
  AND id = :documentId;
```

### 20.1. Defense in depth ở DB

- Query có tenant predicate bắt buộc.
- Nếu dùng Postgres Row-Level Security, session tenant context phải đến từ trusted RS decision, không Client raw setting.
- ORM/repository APIs nên có `findByIdAndTenantId`, tránh generic findById trong protected flow.
- Transaction không được reuse DB connection với tenant session variable sai giữa requests; reset connection context.
- Object ACL còn phải kiểm owner/team/sharing flags, không chỉ tenant row.

### 20.2. Create/update/delete cũng phải tenant-scoped

Trên CREATE, server ghi canonical tenant từ verified policy; không trust JSON body tenant ID. UPDATE/DELETE cần predicate `WHERE tenant_id=? AND id=?` hoặc tương đương, tránh race và TOCTOU.

### 20.3. Reference IDs trong object

Nếu document Alpha tham chiếu invoice hoặc user Beta, phải kiểm reference object thuộc tenant/được cross-tenant share hợp lệ; không tự cho phép vì parent document đã đúng tenant.

### 20.4. Async jobs

Khi background job nhận tenant context, provenance phải là signed/trusted internal event hoặc database grant, không phải raw HTTP headers. Persist tenant scope trong job payload có integrity/authentication và TTL/revoke policy phù hợp.

## 21. Phân biệt authentication, tenant authorization và object authorization

Một lỗi trong hệ thống multi-tenant là nghĩ “token đã authenticated” tương đương “request được phép”.

### 21.1. Authentication

RS xác minh opaque token qua trusted AS introspection hoặc verified cache còn hạn:

```text
HTTP Bearer token T
  -> AS active=true
  -> trusted issuer, allowed audience, token kind, expiry
  -> OAuth2AuthenticatedPrincipal
```

### 21.2. Tenant authorization

Token T có `tenant_id=alpha`. Request hỏi Beta. Kết luận **tenant mismatch** cho dù principal đã authenticated. Nếu user được phép làm việc ở cả hai tenants, token/grant vẫn cần đúng binding.

### 21.3. Object authorization

Request Alpha đúng token và đúng scope, nhưng document 42 thuộc team private khác. Kết luận **object forbidden**. Đây là domain rule cần giữ ở service/database, không suy từ scope đơn giản.

### 21.4. Bảng quyết định

| Token | Audience | Tenant match | Scope | Membership/object | Kết quả |
|---|---|---|---|---|---|
| Inactive | Bất kỳ | Bất kỳ | Bất kỳ | Bất kỳ | Reject authentication. |
| Active | Billing, yêu cầu Documents | Có | Có | Có | Reject wrong audience. |
| Active | Documents | Alpha token, Beta path | Có | Có | Reject tenant mismatch. |
| Active | Documents | Có | Thiếu `documents:write` | Có | Reject insufficient scope. |
| Active | Documents | Có | Có | Không có membership | Reject. |
| Active | Documents | Có | Có | Document tenant khác | Reject. |
| Active | Documents | Có | Có | Đủ mọi policy | Permit. |

Không có một yếu tố nào được phép bỏ qua yếu tố còn lại.

## 22. Spring Boot cấu hình Opaque Token Resource Server

Với ứng dụng Servlet Spring Boot 3.x, một cấu hình thường gặp:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Các trường `spring.security.oauth2.resourceserver.opaquetoken.*` là các property Spring Boot thường dùng cho introspection.

### 22.1. Không commit secrets

Client secret của RS phải lấy từ secret manager/configtree/Kubernetes Secret phù hợp, không hardcode production secret vào YAML, image, scripts hay logs.

### 22.2. Introspection endpoint là trusted configuration

Không lấy URI AS từ `X-Tenant-ID` hoặc `?issuer=...` của Client. Nếu cho token chọn endpoint AS tùy ý sẽ thành **SSRF/token exfiltration**. Dùng trusted issuer registry và policy routing đã xác minh.

### 22.3. HTTP client errors

- AS HTTP 200 `active=false`: token không được xác nhận active, reject.
- AS HTTP 401/403: có thể RS introspection caller credential/permission lỗi, không tự suy user token expired.
- AS HTTP 429/5xx/timeout/TLS: dependency/trust failure, không tự cấp principal.
- HTTP 200 thiếu Boolean `active` hoặc invalid metadata: fail closed.

### 22.4. Cấu hình Boot không tự có tenant policy

Các properties trên **không tự kiểm `tenant_id` hay row ownership**. Cần code/authorization layer và negative tests riêng.

## 23. Spring Security: filter chain kiểm scope ở cấp route

```java
package example.documents.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DocumentSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            // Chỉ thích hợp API thuần Bearer không dùng
            // cookie/session browser authentication.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/api/tenants/*/documents/**")
                    .hasAuthority("SCOPE_documents:read")
                .requestMatchers(HttpMethod.POST,
                    "/api/tenants/*/documents/**")
                    .hasAuthority("SCOPE_documents:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

**Giới hạn quan trọng:** Đây **chỉ là lớp route/scope authorization**. Nó chưa kiểm `tenant_id` từ introspection, membership hay object ACL. Phải thêm kiểm tra trong service/method policy trước khi đọc/ghi dữ liệu.

### 23.1. Route patterns và order

`requestMatchers`/Ant-style vs path pattern behavior có thể khác theo Spring Security/framework version và servlet mapping; test mọi route/method thật. Nếu nhiều `SecurityFilterChain`, thứ tự `@Order` và `securityMatcher` quyết định chain nào chạy. Luôn có fallback deny policy cho routes ngoài dự kiến.

### 23.2. Không cho writes đi qua READ

Mọi POST/PUT/PATCH/DELETE phải có policy riêng; đừng dùng `anyRequest().authenticated()` ở cuối rồi tin scope check READ đã bảo vệ write routes.

### 23.3. CSRF

`csrf.disable()` chỉ phù hợp API Bearer stateless thật sự; ứng dụng BFF/browser có cookie authentication cần CSRF policy thích hợp. Đừng copy snippet rồi tắt CSRF cho mọi browser workflows.

## 24. Tùy biến OpaqueTokenIntrospector để kiểm metadata tenant

Với Spring Security 6.x triển khai `NimbusOpaqueTokenIntrospector` (API/constructor tùy version), có thể bọc delegate trong **một bean** để từ chối token sai audience hoặc tenant metadata thiếu.

```java
package example.documents.security;

import java.util.Collection;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class TenantIntrospectorConfig {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String secret
    ) {
        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(
                uri, clientId, secret
            );

        return token -> {
            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect(token);

            if (!matchesAudience(
                    principal.getAttribute("aud"),
                    "https://documents-api.example.com")) {
                throw new BadOpaqueTokenException(
                    "Token is not for this resource"
                );
            }

            Object tenant = principal.getAttribute("tenant_id");
            if (!(tenant instanceof String tenantId)
                    || tenantId.isBlank()) {
                throw new BadOpaqueTokenException(
                    "Required tenant binding is absent"
                );
            }

            // Không so với tenant path tại đây:
            // OpaqueTokenIntrospector chỉ nhận token, không route.
            // Tenant requested được kiểm ở authorization layer.
            return principal;
        };
    }

    private static boolean matchesAudience(
        Object actual, String expected
    ) {
        if (actual instanceof String value) {
            return expected.equals(value);
        }
        if (actual instanceof Collection<?> values) {
            return values.contains(expected);
        }
        return false;
    }
}
```

### 24.1. Vì sao decorator không cần hai beans?

Phương thức `@Bean` tạo delegate cục bộ, sau đó trả một wrapper. Không định nghĩa riêng hai `OpaqueTokenIntrospector` beans cùng type rồi inject vòng tròn. Khi dùng Client authentication khác Basic (mTLS, private_key_jwt), thay transport/delegate theo AS profile.

### 24.2. Đây chưa phải production-grade validator hoàn chỉnh

Ví dụ còn thiếu:

- Kiểm exact trusted issuer binding; mapping type `iss` có thể khác.
- Kiểm token kind và `exp` theo AS contract khi cache.
- Kiểm tenant membership epoch và revocation.
- Phân biệt single tenant và multi-tenant grants.
- Sender proof DPoP/mTLS nếu được yêu cầu.
- HTTP timeouts/TLS/size limits/circuit breaker và bounded cache.
- Metrics/log redaction và typed error mapping.
- Role/object authorization tại service layer.

**Chỉ dùng snapshot AS đã xác minh**, không tin `tenant_id` từ untrusted Client request.

### 24.3. M2M có thể thiếu `sub`

Decorator ở đây chỉ yêu cầu audience và tenant binding, không bắt buộc `sub`. Các route policy cho user vs service identity phải kiểm đúng AS contract; không giả định every token has a human subject.

## 25. Spring Security: tenant policy service cho user-delegated tokens

Tạo một policy component để kiểm **verified tenant** và **current membership** ở business layer.

```java
package example.documents.security;

import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Service;

@Service
public final class TenantAuthorization {

    private final TenantMembershipPolicy membershipPolicy;

    public TenantAuthorization(
        TenantMembershipPolicy membershipPolicy
    ) {
        this.membershipPolicy = membershipPolicy;
    }

    public void requireUserPermission(
        Authentication authentication,
        String canonicalTenantId,
        String requiredScope
    ) {
        if (authentication == null ||
            !(authentication.getPrincipal()
                instanceof OAuth2AuthenticatedPrincipal principal)) {
            throw new AccessDeniedException("Forbidden");
        }

        Object verifiedTenant =
            principal.getAttribute("tenant_id");

        if (!(verifiedTenant instanceof String tokenTenant)
                || !canonicalTenantId.equals(tokenTenant)) {
            throw new AccessDeniedException("Forbidden");
        }

        boolean exactAuthority = authentication.getAuthorities()
            .stream()
            .anyMatch(a -> a.getAuthority().equals(
                "SCOPE_" + requiredScope
            ));

        if (!exactAuthority) {
            throw new AccessDeniedException("Forbidden");
        }

        Object sub = principal.getAttribute("sub");
        if (!(sub instanceof String subjectId)
                || subjectId.isBlank()) {
            throw new AccessDeniedException("Forbidden");
        }

        if (!membershipPolicy.isAllowed(
            subjectId, canonicalTenantId, requiredScope
        )) {
            throw new AccessDeniedException("Forbidden");
        }
    }
}
```

`TenantMembershipPolicy` là **interface/application service do hệ thống tự xây**; nó phải lấy membership từ DB/IAM tin cậy với freshness/consistency được quy định. Đừng implement giả `return true` cho mọi user có `sub`.

### 25.1. Code chỉ minh họa user-delegated flow

M2M Client Credentials có thể không có `sub` và cần một policy khác dựa trên **verified Client identity + registered tenant entitlements**; không dùng một human-subject check để vô tình deny hoặc grant mọi machine clients.

### 25.2. Scope không tự thành current role

User có scope read nhưng role bị gỡ hôm nay → membership service phải deny nếu policy yêu cầu quyền hiện hành. Token đã xác minh trước đó không thay current tenant membership.

### 25.3. Vì sao không lấy tenant từ HTTP header?

Tham số `canonicalTenantId` của method phải đến từ trusted tenant resolution và đối chiếu resource. Nếu gọi policy với raw header do Client tự đặt mà không validate, code vẫn có thể sai.

### 25.4. Phân biệt 403 và 404

`AccessDeniedException` thường được map thành 403 trong authorized path; API có thể dùng safe 404 cho object không thuộc tenant để tránh resource enumeration. Chọn semantics nhất quán, không lộ sự tồn tại tenant/document của người khác.

## 26. Spring Controller + repository: kiểm tenant trong query

Một lớp service/controller tối giản minh họa user-delegated read:

```java
package example.documents.api;

import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/tenants/{tenantId}/documents")
public final class DocumentsController {

    private final TenantRegistry tenantRegistry;
    private final TenantAuthorization tenantAuthorization;
    private final DocumentRepository repository;
    private final DocumentAcl documentAcl;

    public DocumentsController(
        TenantRegistry tenantRegistry,
        TenantAuthorization tenantAuthorization,
        DocumentRepository repository,
        DocumentAcl documentAcl
    ) {
        this.tenantRegistry = tenantRegistry;
        this.tenantAuthorization = tenantAuthorization;
        this.repository = repository;
        this.documentAcl = documentAcl;
    }

    @GetMapping("/{documentId}")
    public DocumentDto read(
        @PathVariable String tenantId,
        @PathVariable UUID documentId,
        Authentication authentication
    ) {
        String canonicalTenantId =
            tenantRegistry.requireCanonicalId(tenantId);

        tenantAuthorization.requireUserPermission(
            authentication,
            canonicalTenantId,
            "documents:read"
        );

        // Repository bắt buộc lọc tenant trước khi trả record.
        Document doc = repository
            .findByIdAndTenantId(documentId, canonicalTenantId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND
            ));

        if (!documentAcl.canRead(authentication, doc)) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND
            );
        }

        return DocumentDto.from(doc);
    }
}
```

**Các types `TenantRegistry`, `TenantAuthorization`, `DocumentRepository`, `DocumentAcl`, `Document` và `DocumentDto` là các service/domain types minh họa**; chúng phải được triển khai và kiểm thử theo hệ thống. Imports/domain modules và constructor wiring cần chỉnh theo project thực.

### 26.1. Điều kiện SQL bắt buộc

```sql
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE tenant_id = :canonicalTenantId
  AND id = :documentId;
```

Không thay bằng `findById(documentId)` rồi trả ra response trước khi check tenant. Phải kiểm object ownership/ACL, không chỉ tenant predicate.

### 26.2. Chặn cross-tenant reference

Nếu document có `linked_invoice_id`, query invoice cũng phải tenant-scoped hoặc có explicit cross-tenant share policy. Không tự truyền ID từ Alpha sang Billing và coi service-to-service call đã được tin.

### 26.3. Chú ý transaction races

Tenant membership có thể bị hủy giữa policy check và DB mutation. Với critical write operations, cần transaction/conditional update/epoch check đủ mạnh; không coi hai SELECT rời rạc là atomic authorization.

### 26.4. Dùng phương thức riêng cho write

`POST`/`PUT`/`DELETE` phải gọi `requireUserPermission(..., "documents:write")` hoặc granular action cụ thể, đồng thời kiểm row tenant, object state và audit.

## 27. Tenant-aware policy với `@PreAuthorize`

Spring method security có thể thực hiện authz ở method boundary:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {}
```

Một service method có thể viết:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_documents:read') " +
    "and @tenantPolicy.canRead(authentication, #tenantId, #documentId)"
)
public DocumentDto readDocument(
    String tenantId,
    UUID documentId
) {
    // Method body vẫn nên truy vấn theo tenant và kiểm ACL.
    return documentService.fetchScoped(tenantId, documentId);
}
```

Đây là **mẫu minh họa**:

- `@tenantPolicy` phải là bean do application định nghĩa.
- Spring SpEL method parameter names đòi compiler metadata (ví dụ `-parameters`) hoặc cách biểu thị parameter name được framework hỗ trợ. Phải test method-security expression trên build thực.
- `canRead` phải kiểm verified tenant grant, membership và object policy, không chỉ query string `tenantId`.
- Annotations/service invocations qua self-invocation/internal calls có thể không đi qua AOP proxy tùy cấu hình; không dựa duy nhất vào decorator nếu có đường bypass.
- Trên method lỗi, không đưa raw token hoặc full principal vào error response.

### 27.1. Route-level + method-level = defense in depth

Route filter giúp reject thiếu scope sớm. Method authorization bảo vệ service methods, nhưng tenant-scoped queries và object ACL vẫn cần thiết. Các tầng có thể overlap; cần đặc tả trách nhiệm để không có trường hợp tất cả đều nghĩ tầng khác đã kiểm.

## 28. Tenant membership updates: token còn active nhưng quyền đã mất

Một user bị gỡ khỏi Tenant Alpha vào 10:00:05, trong khi access token `exp` tới 10:30.

```text
T0  10:00:00 AS introspect T active, tenant=alpha, scope=documents:read.
T1  10:00:05 IAM removes user from Alpha (authoritative commit).
T2  10:00:07 RS still has cached active snapshot.
T3  10:00:08 user calls Alpha documents.
```

Nếu RS chỉ dựa vào token snapshot mà không có membership freshness/revoke, có thể chấp nhận token sau khi quyền bị gỡ.

### 28.1. Ba chính sách phổ biến

- **Strong/fresh membership:** Mỗi critical request kiểm IAM/tenant policy store đủ nhất quán, chấp nhận availability trade-off.
- **Short TTL + invalidation:** RS cache membership hoặc token grant với bounded staleness, event invalidation/epoch version.
- **Revoke/reissue token:** AS revoke token/grant khi user membership thay đổi, RS introspection thấy inactive theo propagation budget.

Có thể kết hợp các cơ chế; cần định nghĩa rõ SLO từ **membership removal commit đến RS deny**, không chỉ từ access token `exp`.

### 28.2. Không để stale event hồi sinh membership

Nếu IAM phát `member_removed(version=12)`, một `member_active(version=11)` đến muộn không được overwrite tombstone. Có thể dùng version/CAS/epoch hoặc consistency mechanism tương đương; `version` là extension nội bộ, không mặc định OAuth chuẩn hóa.

### 28.3. Chưa biết membership thì sao?

Nếu policy đòi current membership mà IAM outage, không có verified positive evidence còn hạn đúng tier thì **fail closed**. Không cho toàn bộ user của tenant vào chỉ vì IAM không trả lời.

### 28.4. Scope vs role changes

Nếu user đổi viewer→editor, token chỉ `documents:read` không tự được nâng thành `documents:write`. Nếu editor→viewer, write access phải bị chặn theo current policy/revocation staleness, ngay cả khi token cũ có write scope.

## 29. Cache introspection theo tenant: ngăn cross-context reuse

Một cache không nên key theo `sub` hoặc token string đơn lẻ rồi sử dụng cho mọi trusted AS/RS contexts.

Một cache key logic:

```text
protectedKey = HMAC_SHA256(
  serverSecret,
  encode(
    trustedIssuerPartition,
    expectedAudience,
    tokenKind,
    rawOpaqueAccessToken
  )
)
```

Nếu cùng một service chạy nhiều tenant policy contexts, có thể cần thêm **tenant recipient/authorization context** vào key hoặc kiểm tenant binding/epoch nghiêm ngặt sau cache lookup. `encode(...)` phải có length boundaries rõ để tránh ambiguity.

### 29.1. Vì sao không dùng `sub`?

Một user có nhiều tokens với tenant/scope/expiry khác nhau. Cache theo subject cho phép T-Alpha lấy cached principal của T-Beta, vi phạm tenant isolation.

### 29.2. Vì sao không dùng raw token làm Redis key?

Bearer token là credential; nếu Redis diagnostics/backups/metrics rò key sẽ rò token. HMAC protected digest giảm nguy cơ này, nhưng keys/fingerprints vẫn là dữ liệu nhạy cảm có thể liên kết, không đưa vào metric labels công khai.

### 29.3. Cache verified snapshot phải giữ hạn cố định

`cacheNotAfter` không vượt `exp`, token AS validity upper bound, accepted revocation staleness budget và tenant membership freshness policy. L2→L1 promotion không được reset TTL.

### 29.4. Cache authority theo tenant

Một snapshot cho Alpha không tự áp vào Beta; nếu token multi-tenant, kiểm đúng per-tenant grant và membership. Cache authorization result `canRead(alpha,doc42)` phải có key/TTL/invalidation riêng nếu muốn cache, và có thể rủi ro hơn cache token metadata.

### 29.5. Negative cache

Chỉ cached `active=false` khi AS trả confirmed inactive và bound TTL/cardinality. Không negative-cache AS HTTP 401 caller/timeout/5xx/429 thành token inactive.

## 30. Revocation và tenant-scoped invalidation

Khi tenant Alpha được suspend hoặc user membership bị thu hồi:

1. AS/IAM commit authoritative state.
2. Revoke token/grant hoặc bump tenant/user membership epoch theo policy.
3. Publish invalidation/tombstone events tin cậy.
4. RS local L1, distributed L2 và policy cache nhận invalidation.
5. RS ngừng chấp nhận token sau event hoặc absolute TTL deadline.
6. Đo end-to-end effective denial latency trên các RS/regions.

### 30.1. Race stale write

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant Cache as Verified Cache
    participant IAM as Tenant IAM

    RS->>AS: Introspect T at version 11
    IAM->>AS: Remove membership Alpha / revoke version 12
    AS-->>IAM: Authoritative commit
    IAM->>Cache: Invalidate T / tombstone v12
    AS-->>RS: Old response active=true v11
    RS->>Cache: Attempt store active=true v11
    Cache-->>RS: Reject by version/fencing rule
    Note over RS: Deny T if known revoke overrides
```

Chỉ xóa cache key không đủ: request đang in-flight có thể ghi lại active cũ. Version/tombstone/fencing hoặc authoritative consistency phải ngăn hồi sinh.

### 30.2. Tenant-wide suspend

Nếu Alpha bị suspend, có thể phải invalidate toàn bộ grants/tokens của tenant bằng tenant epoch thay vì liệt kê từng token. Epoch phải trusted/monotonic theo policy, không do Client tự chọn.

### 30.3. SLO minh họa

Ví dụ "mọi RS chặn access của user bị gỡ khỏi tenant trong 5 giây" là **SLO nội bộ giả định**, không do RFC 7662 quy định. Nếu positive cache TTL 30 giây và không có guaranteed invalidation, hệ thống không thể khẳng định đạt.

### 30.4. Khi AS outage

Không có verified snapshot hợp lệ và đúng policy thì fail closed. Với action nhạy cảm (tenant admin, tài chính, cấp role), có thể yêu cầu fresh verification; cached snapshot còn TTL không được bỏ quy tắc này.

## 31. Multi-AS/multi-issuer: tránh tenant trùng tên giữa trust domains

AS-A và AS-B cùng có `tenant_id="alpha"`. Hai Alpha **không nhất thiết cùng một customer identity**.

### 31.1. Trusted issuer registry

- Issuer alias được cấu hình qua secure deployment/IAM.
- Mỗi AS có introspection endpoint allowlist, RS Client authentication riêng.
- Tenant identifier được namespaced với issuer/trust domain.
- Cache/policy không được dùng cùng `tenant_id` string để hợp nhất hai issuer.
- Không làm “thử tất cả AS cho tới khi active=true”.

### 31.2. Opaque token không cho giải mã issuer

Opaque token string không nên được parse bằng prefix arbitrary để chọn AS trừ khi AS đã định nghĩa trusted routing contract và app kiểm đúng format. Route selection cần trusted tenant/resource context, không từ unverified token claims.

### 31.3. SSRF qua tenant-to-AS mapping

Nếu Client truyền `X-Tenant-ID: http://attacker.test` và RS dùng nó làm introspection URL, raw bearer token và RS credential có thể bị gửi đi. Cố định allowlisted AS URLs, TLS/hostname verification, không auto-follow untrusted redirects.

### 31.4. Cross-region failover

Backup AS replica có thể chưa thấy revocation/tenant suspension. Failover chỉ tới trusted replica của cùng issuer và consistency đáp ứng SLO; không lấy availability đổi lấy accept revoked membership.

## 32. Sender-constrained access tokens không miễn tenant checks

Opaque Bearer token thuần có thể bị dùng lại bởi bất cứ ai giữ chuỗi. DPoP/mTLS-bound token tăng bảo vệ nhưng vẫn không thay tenant scope.

- **DPoP (RFC 9449):** RS kiểm proof signature, key thumbprint, HTTP method/URI, timestamp, `ath` và replay/nonce policy trong mỗi request.
- **mTLS-bound (RFC 8705):** RS kiểm Client certificate/key binding theo verified TLS context và `cnf` metadata nếu profile dùng.
- **Tenant boundary:** vẫn kiểm token tenant grant, current membership, scope và object ACL.
- **Cached introspection:** verified token status không thay DPoP proof mới/certificate binding ở request mới.

### 32.1. Gateway TLS termination

Nếu mTLS kết thúc tại gateway, RS chỉ tin certificate context forwarded qua authenticated trusted hops và phải strip spoofed forwarded headers do Client gửi.

### 32.2. Replay và tenant

Một token Alpha bị đánh cắp có thể bị thử ở Beta nhưng phải bị tenant mismatch deny. Sender constraints làm giảm replay của token đó ngay tại Alpha; hai lớp bảo vệ hỗ trợ nhau.

## 33. Delegated administration và cross-tenant access hợp lệ

Không phải mọi cross-tenant action đều là tấn công: một nhà cung cấp support hoặc billing aggregator có thể được cấp quyền quản trị nhiều tenants.

### 33.1. Quyền cross-tenant phải explicit

Ví dụ support operator có một danh sách **approved tenant assignments** trong IAM, được cấp limited scopes và thời hạn ngắn. Không cho global scope `tenant:*:admin` trừ khi có explicit design/security approval.

### 33.2. Just-in-time (JIT) access

Với nhạy cảm cao, bắt buộc approve/time-box, step-up MFA, reason/ticket, audit, fresh membership/tenant policy và revoke ngay khi hết phiên hỗ trợ.

### 33.3. Confused deputy

Một support backend có machine credential rộng, nhận user request `tenant=beta` rồi dùng credential của mình gọi Beta API mà không kiểm user được delegated Beta. Backend thành **confused deputy**. Phải truyền và kiểm end-user authorization context, không chỉ service identity.

### 33.4. Service-to-service authorization

Mọi downstream service phải kiểm intended audience, tenant grant và object-level policy; không chỉ vì request đến từ trusted gateway mà bỏ tenant check.

## 34. HTTP error semantics tránh rò dữ liệu tenant khác

| Tình huống | Loại lỗi | Response thường phù hợp |
|---|---|---|
| Thiếu bearer trên protected route. | Authentication absent. | 401 + Bearer challenge. |
| Token inactive/expired. | Authentication invalid. | 401 `invalid_token`. |
| AS timeout/5xx; không có verified evidence. | Verification unavailable. | Fail closed; 503 tùy custom error contract. |
| Active token nhưng thiếu `documents:read`. | Insufficient scope. | 403 `insufficient_scope`. |
| Token Alpha truy cập Beta. | Tenant authorization deny. | 403 hoặc safe 404 theo policy. |
| User Alpha không còn membership. | Tenant entitlement deny. | 403 hoặc safe 404. |
| Đúng tenant nhưng document private. | Object authorization deny. | 403 hoặc safe 404. |
| Tenant/document không tồn tại. | Resource not found. | 404, tránh enumeration. |

HTTP 401 của AS khi RS gọi introspection **không đồng nghĩa** HTTP 401 của RS cho Client. AS HTTP 401 có thể do RS Client secret sai.

### 34.1. Đừng lộ tenant tồn tại hay không

Nếu API trả 403 cho valid tenant Beta và 404 cho unknown tenant, attacker có thể enumerate. Khi cần, chọn safe 404 thống nhất cho không được phép biết resource/tenant, không đưa `tenant_id`/member list vào error body.

### 34.2. Ghi logs có phân tầng

Operator có thể cần biết `TENANT_MISMATCH`, `SCOPE_MISSING` hay `OBJECT_DENIED` trong protected audit. Client nhận thông báo ngắn gọn, không thấy role assignments của tenant khác.

### 34.3. Không tạo fallback identity

Khi introspection outage, không gán token vào tenant default hoặc `ROLE_ADMIN` để hệ thống tiếp tục chạy. **Fail closed** nếu không có verified snapshot đủ điều kiện và policy route cho phép.

## 35. Threat model: attacker tìm cách vượt ranh giới tenant

Trong SaaS multi-tenant, attacker có thể là:

- User hợp lệ của Tenant Alpha muốn đọc dữ liệu Beta.
- OAuth Client tích hợp được cấp scope hẹp, cố nâng tenant/action.
- Insider có tenant admin Alpha nhưng không có quyền Beta.
- Người đánh cắp bearer token Alpha và thử mọi tenant IDs.
- Service backend có credential rộng, bị lừa làm confused deputy.
- Attacker gây outage để tận dụng cache token/membership stale.
- Đối tác nhiều tenant có credentials bị lộ và thay đổi grant.

### 35.1. Đường tấn công phổ biến

| Kỹ thuật | Cách xảy ra | Biện pháp |
|---|---|---|
| **Cross-tenant IDOR** | Dùng ID document Beta ở route Alpha. | Tenant-scoped DB predicate + ACL. |
| **Tenant header spoofing** | Thêm `X-Tenant-ID: beta` để override token. | Không tin header từ Client; bind token/path/resource. |
| **Scope substring** | `tenant:alpha-extra` match `tenant:alpha`. | Exact scope string and canonical tenant. |
| **Scope union confusion** | Write Alpha + read Beta được ghép thành write Beta. | Per-tenant intersection, no union. |
| **Issuer mix-up** | Token AS-A dùng cache metadata AS-B. | Issuer partition, trusted registry and exact issuer/aud. |
| **Client/tenant mix-up** | Service Client “alpha” bị suy là tenant Alpha. | Trusted AS registration/policy binding. |
| **Confused deputy** | Backend rộng quyền xử lý request cho tenant không được delegated. | On-behalf-of/delegation checks and downstream authorization. |
| **Stale membership** | User bị gỡ nhưng cached role còn. | Short bounded TTL, tenant epoch, invalidation, fresh-only. |
| **Wildcard escalation** | `tenant:*:write` bị xem như admin mọi tenant. | Không wildcard mặc định, explicit privileged profile. |
| **Host/path ambiguity** | Proxy decode tenant khác service. | Canonical mapping, trusted proxy config. |
| **Resource reference leak** | Row Alpha liên kết resource Beta, service trả object. | Tenant-scoped FK/policy and sharing ACL. |
| **SSRF/introspection redirect** | Dynamic AS URI từ tenant input. | HTTPS allowlist, no untrusted redirects. |

### 35.2. Không chỉ tin route GET

Một GET endpoint có thể export hàng triệu records, chứa PII hoặc tenant secrets. Phân loại risk theo dữ liệu/thao tác, không chỉ HTTP method.

### 35.3. Tenant isolation là bất biến, không phải feature flag

Một setting `multitenancy.enabled=false` trong một API bảo vệ dữ liệu nhiều khách hàng có thể trở thành bypass. Các cổng bypass/impersonation phải có approval, audit, trusted identities và expire tự động.

## 36. Bảo mật token và quyền riêng tư của tenant metadata

Opaque token che nội dung khỏi người cầm token, **không làm raw token hết nhạy cảm**: bearer token có thể được replay nếu bị lộ.

### 36.1. Không log credentials

- Không log `Authorization: Bearer ...`.
- Không log outbound introspection form body `token=...`.
- Không log RS Basic client-secret hoặc mTLS private key.
- Không đưa raw token vào Redis keys hoặc Prometheus labels.
- Không ghi full introspection response chứa tên tenants, subject/roles/PII vào request logs.
- Không dùng untrusted tenant IDs làm high-cardinality metrics labels.

### 36.2. Tenant membership là metadata nhạy cảm

Một response chứa `tenant_grants=[alpha,beta,gamma]` có thể tiết lộ quan hệ thương mại của user. AS nên chỉ tiết lộ metadata cần cho authorized RS caller. RS phải thực hiện data minimization và retention/access controls.

### 36.3. Protected audit

Có thể ghi subject/client, canonical tenant ID, resource ID, action, decision class vào **restricted security audit** theo chính sách và quyền truy cập riêng. Không tự đẩy toàn bộ vào public dashboards, traces, analytics hoặc user-visible errors.

### 36.4. HMAC cache digest không là danh tính vô hại

HMAC(token) giảm rò raw token qua cache key, nhưng fingerprint vẫn có thể theo dõi một user/token qua thời gian và gây metric cardinality bùng nổ. Không dùng nó làm Prometheus label.

## 37. Observability: đo riêng scope và tenant denial

Metrics có thể có low-cardinality dimensions:

| Metric (tên minh họa) | Sự kiện | Label gợi ý |
|---|---|---|
| `oauth.opaque.introspection.total` | RS outbound introspection attempt/result. | Trusted issuer alias, result class. |
| `oauth.opaque.token.validation.total` | Active/inactive/invalid/wrong-aud. | Result class, route tier. |
| `oauth.tenant.authorization.total` | Tenant-specific authz decision. | allow/deny + reason class. |
| `oauth.tenant.membership.check.total` | DB/IAM membership decision. | allow/deny/dependency-error. |
| `oauth.tenant.object.denied.total` | Object ACL/tenant predicate denial. | Rule class, route template. |
| `oauth.tenant.cache.snapshot.age` | Age lúc cache positive được sử dụng. | Issuer alias, route tier. |
| `oauth.tenant.revocation.delay` | Authoritative membership revoke → last RS denial. | Region, risk tier. |
| `oauth.tenant.scope.mismatch.total` | Token scope không đủ. | Scope class, không raw scopes arbitrary. |
| `oauth.tenant.crossdomain.test.failure` | Synthetic isolation tests phát hiện allow trái phép. | Test class, environment. |

Đây là **tên do ứng dụng đặt**, không phải metrics mặc định Spring tự phát.

### 37.1. Tách authentication, tenant và object outcomes

Nếu token inactive, không báo tenant mismatch như nguyên nhân chính. Nếu token active nhưng tenant sai, không báo user token expired. Nếu đúng tenant nhưng document private, ghi object ACL denial, không trộn với authorization server outage.

### 37.2. Không lộ tenant ID trong public metric label

Có thể có hàng triệu tenants. Dùng `tenant_tier=enterprise|standard` hoặc trusted region/risk tier khi cần phân tích tổng, audit tenant-specific vào storage riêng được bảo vệ.

### 37.3. Alert security correctness

Một synthetic token Alpha truy cập được Beta, wrong-audience token được chấp nhận hoặc token known-revoked vẫn truy cập sau SLO là **security alarm**, không phải warning hit ratio.

### 37.4. SLO không lấy từ thời điểm HTTP 200 của revoke

Đo từ AS/IAM authoritative removal commit đến RS cuối cùng ngừng cho phép theo routes/regions phải bảo vệ; nếu có L1 cache, event queue và replica, test phải bao gồm tất cả.

## 38. Tenant switch, cache và race conditions

Một user có hai tabs:

```text
Tab A: current tenant Alpha, token T-Alpha.
Tab B: current tenant Beta, token T-Beta.
```

Một middleware global mutable `currentTenant` có thể đẩy T-Beta vào request Alpha trong một race.

### 38.1. Backend vẫn phải chặn

RS không được tin Client đã chọn đúng token. Nó kiểm `tenant_id` verified vs canonical tenant of resource. Cross-tab bug có thể trở thành 403 thay vì dữ liệu Beta bị trả nhầm.

### 38.2. Frontend token store

Token lookup key có thể gồm audience/tenant/trusted AS context; không dùng một biến `accessToken` toàn cục trong ứng dụng multi-tenant phức tạp mà không có selection policy rõ.

### 38.3. Cache của dữ liệu nghiệp vụ

Ngay cả khi token validation đúng, response cache như CDN/HTTP cache cũng có nguy cơ cross-tenant leakage nếu key không gồm tenant/authorization context. Cấu hình `Cache-Control: private/no-store` phù hợp với dữ liệu nhạy cảm và kiểm gateway cache keys.

### 38.4. Database connection reuse

Với RLS/session tenant variables, connection pool phải reset context khi trả connection. Một request Alpha không được để tenant session variable Alpha rò sang request Beta.

### 38.5. Async và message queue

Background task của Alpha phải chứa trusted tenant routing và được service IAM authorize; không tái dùng mutable ThreadLocal tenant context từ request trước.

## 39. Ma trận kiểm thử scope theo tenant: 80 tình huống

Các tests nên kiểm đồng thời **HTTP status, authenticated principal, trusted tenant binding, authority, query tenant predicate, controller side effects, cache/revoke behavior và log privacy**.

| # | Nhóm | Tình huống | Kết quả bắt buộc |
|---|---|---|---|
| 1 | Token | Thiếu Bearer token trên protected route. | 401/deny, không đọc data. |
| 2 | Token | Bearer header malformed. | Reject, không tạo principal. |
| 3 | Token | AS HTTP 200 `active=true`. | Chỉ qua authentication, tiếp tục policy. |
| 4 | Token | AS HTTP 200 `active=false`. | Reject, không fallback cached allow. |
| 5 | Token | AS `active="true"` String. | Protocol failure, không coerce. |
| 6 | Token | AS thiếu `active`. | Reject, không default allow. |
| 7 | Token | Token `exp` đã qua. | Reject, kể cả cache còn entry. |
| 8 | Token | Token `exp` đúng `now`. | Reject. |
| 9 | Token | AS introspection caller HTTP 401. | Caller config/dependency error, không inactive. |
| 10 | Token | AS 429/5xx/timeout. | Fail closed, không tạo principal. |
| 11 | Token | AS TLS certificate mismatch. | Fail closed, không trust-all. |
| 12 | Token | Refresh token bị trình như access token. | Reject token-type confusion. |
| 13 | Audience | Billing token dùng tại Documents API. | Reject wrong audience. |
| 14 | Audience | Audience giả có suffix `.attacker.test`. | Exact match reject. |
| 15 | Audience | `aud` là collection chứa intended resource. | Exact membership validation. |
| 16 | Audience | `aud` thiếu theo contract. | Deny hoặc verified binding tương đương. |
| 17 | Tenant | T-Alpha gọi path Alpha. | Qua tenant matching, còn object ACL. |
| 18 | Tenant | T-Alpha gọi path Beta. | Deny tenant mismatch. |
| 19 | Tenant | T-Alpha, `X-Tenant-ID=beta`. | Header không override token. |
| 20 | Tenant | Path Alpha, header Beta. | Không đổi tenant security context. |
| 21 | Tenant | Body POST chứa `tenant_id=beta`. | Không tạo Beta record bằng Alpha token. |
| 22 | Tenant | Path `alpha-extra`, token Alpha. | Reject exact mismatch. |
| 23 | Tenant | Case `ALPHA` vs `alpha`. | Canonical registry policy nhất quán. |
| 24 | Tenant | Encoded slash/double-decode tenant. | Reject ambiguous routing. |
| 25 | Tenant | Tenant không tồn tại. | Deny/safe 404, không fallback default. |
| 26 | Tenant | Tenant bị suspend. | Deny theo authoritative policy. |
| 27 | Tenant | Tenant slug đổi tên. | Stable internal tenant binding giữ an toàn. |
| 28 | Tenant | AS-A Alpha token tại AS-B Alpha context. | Deny cross-issuer mixup. |
| 29 | Tenant | User có Beta membership nhưng dùng T-Alpha. | Deny vì token binding vẫn Alpha. |
| 30 | Tenant | AS trả `tenant_id` kiểu number/list thay String. | Reject theo schema. |
| 31 | Scope | T-Alpha `documents:read` GET Alpha. | Qua scope, còn object checks. |
| 32 | Scope | T-Alpha chỉ read nhưng POST Alpha. | 403 insufficient scope. |
| 33 | Scope | T-Alpha write nhưng POST Beta. | Deny tenant. |
| 34 | Scope | `documents:read-all` match `documents:read`. | Exact match reject. |
| 35 | Scope | Namespaced `tenant:alpha-extra:...`. | Không match `tenant:alpha:...`. |
| 36 | Scope | Scope thiếu theo contract. | Deny, không default full access. |
| 37 | Scope | Scope wildcard `tenant:*:write` không đăng ký. | Không hiểu wildcard tự động. |
| 38 | Scope | Scope có case/Unicode variant. | Exact/canonical policy đúng. |
| 39 | Scope | Multi-grants Alpha write, Beta read, token-wide read. | Write Alpha vẫn deny do global scope. |
| 40 | Scope | Multi-grants Alpha write, Beta read, token-wide write. | Write Beta deny. |
| 41 | Membership | User viewer Alpha, token read. | Read nếu object policy đạt. |
| 42 | Membership | User viewer Alpha, token write. | Write deny theo role. |
| 43 | Membership | User editor Alpha, token chỉ read. | Write deny do token scope. |
| 44 | Membership | User bị gỡ khỏi Alpha. | Deny theo freshness/revoke policy. |
| 45 | Membership | IAM outage trên route fresh-required. | Fail closed. |
| 46 | Membership | Membership epoch mới hơn cached token. | Deny/invalidate stale. |
| 47 | Membership | Stale membership event đến sau revoke. | Tombstone/version thắng. |
| 48 | Membership | User không có Beta membership. | Deny bất chấp token Alpha active. |
| 49 | Object | Path Alpha với document thuộc Beta. | Query scoped không trả row. |
| 50 | Object | Document Alpha private với người dùng. | Deny object ACL. |
| 51 | Object | Document Alpha tham chiếu invoice Beta. | Cross-reference policy deny. |
| 52 | Object | DELETE theo ID nhưng thiếu tenant predicate. | Negative test bắt lỗi. |
| 53 | Object | Postgres RLS connection giữ tenant trước. | Context reset/invariant giữ. |
| 54 | Object | Async job sử dụng tenant từ untrusted header. | Reject untrusted context. |
| 55 | OAuth | AS cấp Alpha token từ Client-request tenant Beta. | Issuance policy deny. |
| 56 | OAuth | Client switch dropdown Beta, vẫn dùng Alpha token. | RS deny. |
| 57 | OAuth | Refresh Alpha grant xin Beta token tùy tiện. | AS authorize/deny theo grant. |
| 58 | OAuth | M2M Client không có `sub`. | Service identity policy riêng đúng. |
| 59 | OAuth | Client ID chứa “alpha” nhưng registered Beta. | Không parse Client ID thành tenant. |
| 60 | OAuth | Token audience đúng, tenant binding sai. | Deny tenant. |
| 61 | Cache | L1 hit T-Alpha dùng cho Alpha. | Validate exp/issuer/aud/tenant/revoke. |
| 62 | Cache | L1 T-Alpha dùng cho Beta. | Deny dù cache hit. |
| 63 | Cache | L2 entry được promote reset TTL. | Test fail, giữ fixed deadline. |
| 64 | Cache | Cache key chỉ theo `sub`. | Detect cross-token/tenant reuse. |
| 65 | Cache | Cache issuer partition thiếu. | Detect cross-AS collision/mix. |
| 66 | Cache | AS timeout negative-cached as inactive. | Reject incorrect state classification. |
| 67 | Cache | AS confirmed inactive sau positive cache. | Invalidate/deny. |
| 68 | Cache | Stale active write sau revoke tombstone. | Atomic fencing reject. |
| 69 | Cache | L1 invalidation event mất. | TTL vẫn bound security SLO. |
| 70 | Cache | Restore backup với cached grant cũ. | Không resurrect revoked access. |
| 71 | Abuse | X-Tenant-ID điều khiển AS URL. | SSRF/token exfiltration prevented. |
| 72 | Abuse | AS trả 307 untrusted redirect. | Không forward token/secret. |
| 73 | Abuse | Bearer token raw trong cache key/logs. | Redaction/security tests fail. |
| 74 | Abuse | Tenant ID/subject đưa vào metric label vô hạn. | Bound cardinality/privacy. |
| 75 | Abuse | App-wide admin fallback khi AS lỗi. | Fail closed, không permitAll. |
| 76 | Abuse | DPoP-bound token thiếu proof. | Deny, cache không miễn. |
| 77 | Abuse | mTLS-bound token thiếu verified certificate. | Deny. |
| 78 | E2E | Issue Alpha→read Alpha→attempt Beta. | Alpha permit, Beta deny. |
| 79 | E2E | Remove membership Alpha→revoke→multi-RS deny. | Đạt end-to-end security SLO. |
| 80 | E2E | Two issuers, same tenant slug, same API. | Trust isolation không mix metadata. |

### 39.1. Unit vs integration vs e2e

- **Unit:** exact scope parsing, tenant ID comparison, custom metadata validation, role intersection.
- **Integration:** raw Bearer header qua Spring filter + fake AS introspection + scoped repository, kiểm response/side effects.
- **E2E:** issue, introspect, switch tenant, member removal, revoke, cache invalidation trên nhiều RS/regions.
- **Concurrency:** stale in-flight introspection vs revoke/membership epoch, multi-tab switching, RLS connection reuse.
- **Chaos:** AS timeout/HTTP 429/5xx, Redis outage, AS stale replica, lost invalidation event.

### 39.2. `opaqueToken()` MockMvc helper không kiểm HTTP introspection

`spring-security-test` có thể tạo principal giả để test route/method authorization. Nhưng nó **không chứng minh AS HTTP call, custom tenant metadata parser, TLS, cache và revoke**. Dùng raw synthetic `Authorization: Bearer T` + fake AS/HTTP transport integration tests cho những phần đó.

### 39.3. Controller không được chạy khi fail

Với wrong tenant/scope/expiry/membership, kiểm cả HTTP status **và** số DB mutations, messages, downstream calls. Một test chỉ assert HTTP 403 trong khi service đã ghi row Beta là chưa đạt.

## 40. Case study A — Token Alpha đọc được tài liệu Beta vì thiếu tenant predicate

### 40.1. Bối cảnh

Documents API triển khai:

```java
@GetMapping("/api/tenants/{tenantId}/documents/{id}")
@PreAuthorize("hasAuthority('SCOPE_documents:read')")
DocumentDto get(@PathVariable String tenantId, @PathVariable UUID id) {
    return repository.findById(id)
        .map(DocumentDto::from)
        .orElseThrow();
}
```

User Alpha có token active với scope `documents:read`. Attacker đoán document ID Beta và gọi route `/api/tenants/alpha/documents/{betaId}`.

### 40.2. Vì sao bị lộ?

- Route kiểm scope nhưng không so `tenant_id` verified với path.
- Repository query `findById` không có tenant predicate.
- Không có object ACL.
- Việc Client ghi Alpha trên path không chứng minh row thuộc Alpha.

### 40.3. Sửa đúng lớp

Thêm verified `tenant_id` check, current membership check, query `findByIdAndTenantId` và object ACL; dùng safe 404/403. Test một Beta ID trên Alpha path và xác nhận **không có response body, không có side effects**.

### 40.4. Bài học

**Scope check là cần nhưng không đủ.** Cross-tenant BOLA thường nằm ở service/data access, không chỉ ở Bearer authentication.

## 41. Case study B — Scope string cho phép nhầm tenant có tiền tố

### 41.1. Bối cảnh

Một service dùng namespaced scopes:

```text
tenant:alpha-extra:documents:read
```

Kiểm:

```java
if (scopeString.contains("tenant:alpha")) {
    return allow();
}
```

### 41.2. Root cause

Substring matching không kiểm exact scope token, exact tenant ID hoặc exact action. Tên scope còn có thể chứa các ký tự đặc biệt được AS/RS định nghĩa.

### 41.3. Sửa

Dùng tokenized scope set/authorities, so exact `SCOPE_tenant:alpha:documents:read`, kiểm canonical tenant, resource ownership và membership. Thêm regression tests `alpha`/`alpha-extra`/`alpha2` và `documents:read-all`.

### 41.4. Bài học

**Không thể thay policy parser bằng `contains()`/`startsWith()`.**

## 42. Case study C — Dropdown đổi Beta nhưng request vẫn mang token Alpha

### 42.1. Bối cảnh

User thuộc Alpha và Beta, mỗi tenant có token riêng. Frontend dùng global `currentToken`; hai tabs chuyển tenant đồng thời.

### 42.2. Hiện tượng

Tab Beta gửi Alpha token trong request Beta. Đôi khi có HTTP 403, team đề nghị "nếu user thuộc cả hai thì cho phép bằng token cũ".

### 42.3. Rủi ro

Cho phép theo membership chung mà bỏ token tenant binding làm sai grant/audience isolation. Nếu user sau đó bị thu hồi Beta, logic này có thể tiếp tục cho phép vì cached user role stale.

### 42.4. Sửa

Client chọn token theo **trusted tenant+audience context** và tránh mutable global state. RS giữ strict tenant matching. Khi cần Beta, AS cấp Beta-bound token theo authorization/consent policy. Log mismatch sanitized để debug UX.

### 42.5. Bài học

**Một lỗi chọn token ở frontend phải trở thành deny an toàn ở backend, không được giải quyết bằng bỏ tenant boundary.**

## 43. Case study D — Member bị gỡ khỏi tenant nhưng introspection cache vẫn active

### 43.1. Bối cảnh

AS phát Alpha-bound token với TTL 30 phút, RS positive cache trong 30 giây. User bị remove khỏi Alpha, nhưng AS/RS không invalidation ngay.

### 43.2. Tác động

User có thể tiếp tục truy cập Alpha cho tới khi TTL/AS state phản ánh thay đổi; với dữ liệu nhạy cảm, điều này có thể vượt membership-removal SLO.

### 43.3. Sửa

- AS/IAM authoritative membership removal commit.
- Revoke token/grant liên quan hoặc bump tenant membership epoch.
- Event invalidation/tombstone tới các RS L1/L2.
- Fixed cache deadline không vượt accepted budget.
- Fresh membership check cho operation critical.
- Ground-truth synthetic probes đến từng RS/region.

### 43.4. Bài học

**Token còn active không đồng nghĩa quyền tenant còn hiệu lực ở thời điểm nghiệp vụ yêu cầu.** SLO phải bao gồm membership changes.

## 44. Case study E — Service token đa tenant trở thành confused deputy

### 44.1. Bối cảnh

Backend Support có machine token được phép đọc hồ sơ nhiều tenants. API:

```http
GET /support/export?tenant_id=beta
Authorization: Bearer <USER_ALPHA_TOKEN>
```

Backend Support chỉ xác minh user Alpha đã authenticated, sau đó dùng machine credential global để xuất dữ liệu Beta.

### 44.2. Vì sao nguy hiểm?

Machine token có quyền rộng hơn end-user token, backend trở thành **confused deputy**. Không có bước xác minh user/delegation được phép export Beta.

### 44.3. Sửa

- Verify on-behalf-of user/client authorization với Beta.
- Gắn explicit tenant selection và action-scoped delegation.
- Downstream RS kiểm audience, scopes, tenant grant và object policy.
- Dùng short-lived scoped service tokens khi có thể.
- Audit operator identity, target tenant, ticket/reason và output.
- Không trả data vào tenant khác chỉ vì service có quyền kỹ thuật.

### 44.4. Bài học

**Service-to-service trust không thay end-user tenant authorization.**

## 45. Case study F — Multi-issuer và Redis cache làm trộn hai Alpha

### 45.1. Bối cảnh

Nhà cung cấp kết nối AS-A và AS-B. Cả hai có tenant slug `alpha`, và một gateway cache introspection chỉ theo `sub` hoặc raw token string.

### 45.2. Tác động

Principal/tenant grants của AS-A có thể được dùng cho AS-B, hoặc token phát cho Billing được dùng ở Documents, dẫn tới cross-trust-domain substitution.

### 45.3. Sửa

Cache key có protected token digest + trusted issuer partition + audience/recipient context. Kiểm exact issuer/resource/tenant grant sau cache lookup, dùng Client credentials riêng cho AS, không tự gửi token tới nhiều AS để "thử".

### 45.4. Bài học

**Tên tenant chỉ có ý nghĩa trong đúng trust namespace và recipient context.**

## 46. Case study G — Global admin wildcard cấp quyền quá rộng

### 46.1. Bối cảnh

AS phát scope `tenant:*:documents:write` cho support user. Backend diễn giải `*` là "mọi tenant" mà không có review hoặc expiry/approval. Token bị lộ có thể ghi dữ liệu của tất cả tenants.

### 46.2. Rủi ro

Blast radius quá lớn, không có time-box, tenant-specific audit hoặc security step-up. OAuth không chuẩn hóa `*` tự động nên đây là quyền ứng dụng tự mở rộng.

### 46.3. Sửa

Thiết kế privileged operations riêng: explicit allowed tenants, MFA/step-up, just-in-time approval, short TTL, sender proof, audit, fresh verification, revoke/suspend toàn bộ nếu incident.

### 46.4. Bài học

**Tenant wildcard là năng lực đặc quyền phải được quản trị, không phải cú pháp tiện lợi của scope.**

## 47. Runbook khi phát hiện truy cập sai tenant

### Bước 1 — Xác nhận sự kiện

Đọc request ID, route template, service/region, AS trusted alias, decision classes. Không yêu cầu raw Bearer token trong ticket hoặc logs.

### Bước 2 — Xác định principal và token provenance

Từ protected audit xác định issuer/audience/Client/subject/tenant binding/scope đã verified, tránh sử dụng untrusted headers hoặc claims chưa introspect.

### Bước 3 — Phân biệt lỗi token với lỗi tenant

- Token inactive/expired: authentication failure.
- AS HTTP 401 caller: RS Client secret/permission issue.
- Token active, wrong audience: resource validation failure.
- Token active, wrong tenant: tenant authorization failure.
- Correct tenant, missing scope: scope authorization failure.
- Correct tenant/scope, wrong document: object ACL/data isolation failure.

### Bước 4 — Kiểm controller/repository

Tìm đường code có `findById` không tenant predicate, global data cache, thiếu object ACL, cross-tenant reference hoặc asynchronous worker thiếu tenant context.

### Bước 5 — Kiểm tenant routing

Kiểm trusted proxy/Host/X-Forwarded headers, canonical tenant registry và path decoding; bảo đảm Client không override tenant từ token.

### Bước 6 — Kiểm AS issuance

Xem Client permissions, consent, tenant-grant issuance và metadata `tenant_id`/`tenant_grants`. Nếu AS phát sai scopes/tenant, revoke affected tokens/grants và sửa policy.

### Bước 7 — Kiểm cache isolation

Kiểm L1/L2 keys có issuer/recipient namespace, fixed expiry, tenant epoch và invalidation. Không log raw cache keys nếu chứa token.

### Bước 8 — Kiểm membership changes

Xác định user/client vừa bị remove khỏi tenant không, AS token revoke có xảy ra, stale event/replica lag hoặc membership cache có vượt SLO không.

### Bước 9 — Chặn lan rộng

Dùng incident-approved controls: disable affected cross-tenant path, revoke exposed tokens, invalidate unsafe cache partitions, turn on fresh-only for critical routes. Không thay bằng global `permitAll` hoặc tắt TLS validation.

### Bước 10 — Kiểm dữ liệu đã rò

Dựa trên authorized audit và DB access logs đã giới hạn, xác định những objects/tenants bị truy cập, có download/export/update nào xảy ra; xử lý thông báo/pháp lý theo incident policy.

### Bước 11 — Chạy negative tests sau khôi phục

Thử token Alpha vào Beta, wrong scope/aud/issuer, stale membership, revoked token, async path, gateway forwarding. Kiểm không có unauthorized DB reads/writes.

### Bước 12 — Postmortem

Ghi trust boundary bị phá ở đâu, root cause, thời điểm, phạm vi tenant bị ảnh hưởng, mitigation, revocation SLO, tests/alerts cần thêm và owner. Không kết luận "opaque token không an toàn" nếu nguyên nhân là thiếu tenant-aware authorization.

## 48. Checklist thiết kế và code review

1. Có ràng buộc tenant rõ ràng trong AS/RS token metadata contract?
2. `tenant_id` được nhận là custom extension, không mặc định RFC bắt buộc?
3. Tenant selection của Client được AS server-side authorize?
4. AS issuance scope là giao của Client, subject/delegation, consent và tenant policy?
5. Có phân biệt `sub`, `client_id`, `tenant_id`, `aud`?
6. Client Credentials/M2M có service identity policy riêng?
7. Có chặn refresh Alpha grant tạo Beta token trái phép?
8. Một token single-tenant có không được dùng ở tenant khác?
9. Token multi-tenant có exact grant entry per tenant/action?
10. Scope namespaced có exact matching, không substring?
11. Không có wildcard `*` không được quản trị/approved?
12. Issuer/audience được kiểm độc lập tenant?
13. AS `active=true` được hiểu là authentication state, không auto authorization?
14. Không tin tenant ID do header/query/body/path cung cấp như permission?
15. Tenant slug được canonicalize qua trusted registry, không prefix match?
16. Gateway internal tenant header có authenticated hop và strip spoofed headers?
17. Database queries có tenant predicate và object ACL?
18. Create/update/delete tránh cross-tenant write/IDOR?
19. RLS/session variables được reset giữa pooled connections?
20. Async jobs có trusted tenant context và authorization?
21. Current membership/role policy được kiểm theo freshness SLO?
22. Role owner trong tenant A không tự thành global admin?
23. Scope chỉ upper bound, role không tự nâng token scope?
24. Sender-bound token proof được kiểm ở mỗi request?
25. Cache key có protected token digest + trusted issuer/recipient context?
26. Cache snapshot có immutable deadline không vượt `exp`/revocation budget?
27. Known revoke/tenant epoch tombstones có thắng cached allow?
28. Có atomic fencing ngăn stale cache writes?
29. Không negative-cache AS outage/caller auth 401 thành inactive?
30. Route admin/financial có fresh-only nếu policy yêu cầu?
31. AS introspection URI có HTTPS/allowlist và không untrusted redirect?
32. Không log raw Bearer token, Client secret, multi-tenant PII?
33. Metrics dùng low-cardinality trusted labels, không tenant ID arbitrary?
34. HTTP 401/403/safe 404 semantics không leak tenant existence?
35. Có raw Bearer + mock AS integration tests, không chỉ `opaqueToken()` helper?
36. Có tests token Alpha đọc Beta và Beta ID trên Alpha path?
37. Có tests current membership removal/revoke event và multi-node SLO?
38. Có tests multi-AS same tenant slug/cross-audience?
39. Có incident runbook và kill switch giới hạn phạm vi?
40. Có governance cho cross-tenant delegated support/global admin?

## 49. Những hiểu lầm thường gặp

| Hiểu lầm | Giải thích đúng |
|---|---|
| “Token `active=true` là đủ để truy cập mọi tenant.” | Active là token-state evidence, không thay tenant/resource authorization. |
| “`documents:read` cho phép đọc mọi tài liệu.” | Scope phải kết hợp tenant, membership và object ACL. |
| “`tenant_id` là claim RFC 7662 luôn có.” | Đây là custom metadata, cần explicit contract. |
| “`aud` là tenant ID.” | Audience định danh resource; tenant giới hạn data domain. |
| “`client_id` có chữ alpha thì thuộc Alpha.” | Client ID string không chứng minh tenant entitlement. |
| “`sub` chính là tenant.” | Subject thường là user/service; tenant là không gian quyền riêng. |
| “User là member Beta thì dùng Alpha token vào Beta được.” | Single-tenant token phải giữ binding Alpha; Beta cần token/grant hợp lệ. |
| “UI dropdown quyết định tenant security context.” | Client selection là untrusted, phải đối chiếu token và resource. |
| “`X-Tenant-ID` do Browser gửi đã đủ trusted.” | Header do Client điều khiển, không phải quyền. |
| “Gateway đã xác thực, service không cần check tenant.” | Downstream audience/tenant/object policy vẫn cần. |
| “`scope.contains("alpha")` là cách parse scope.” | Substring có thể match `alpha-extra` và bỏ action. |
| “`tenant:*:write` được OAuth chuẩn hóa.” | `*` không tự có wildcard semantics; đặc quyền phải explicit. |
| “Token multi-tenant có write Alpha, read Beta tức write Beta.” | Phải kiểm **permission trong entry đúng tenant**, giao với token-wide scope. |
| “Role editor Alpha tự bổ sung scope write.” | OAuth token scope là upper bound; không tự nâng quyền. |
| “Một user role admin là admin mọi tenant.” | Role phải gắn tenant, trừ global privileged design riêng. |
| “Kiểm token tenant trong filter là đủ.” | Query database còn cần tenant predicate và object ACL. |
| “ID document là UUID khó đoán, không cần IDOR check.” | Không được lấy unpredictability làm authorization. |
| “`findById` sau khi check path tenant là an toàn.” | Row thật có thể thuộc tenant khác; cần scoped query. |
| “Phân quyền trên GET thì POST cũng đã được chặn.” | Mỗi method/action cần policy. |
| “Postgres RLS tự động reset tenant context trong pool.” | Phải thiết kế và test connection/session isolation. |
| “Refresh token Alpha có thể xin Beta token bằng query.” | AS phải authorize tenant mới theo grant/Client/consent. |
| “M2M phải có human `sub`.” | Client Credentials có thể chỉ có service identity. |
| “Opaque token có thể parse tiền tố để biết tenant.” | Opaque token format không được Client/RS tự suy tin cậy. |
| “Cache theo user ID tốt vì giảm Redis keys.” | Một user có nhiều tokens/tenants/audiences; gây cross-token reuse. |
| “Cache active=true có thể tồn tại tới `exp` bất kể membership revoke.” | Quyền tenant thay đổi có thể cần revoke/epoch/freshness nghiêm hơn expiry. |
| “AS HTTP 401 nghĩa user bị revoke.” | Có thể RS introspection Client credential sai. |
| “AS timeout thì cho vào default tenant để giữ uptime.” | Fail-open, làm hỏng isolation. |
| “Thêm role vào principal khi AS lỗi là fallback.” | Không được tạo hay mở rộng quyền không có evidence. |
| “Token DPoP đã cached thì không cần kiểm proof mới.” | Sender proof vẫn phải kiểm ở mỗi request. |
| “Token Alpha bị dùng ở Beta chỉ là lỗi frontend.” | Backend bắt buộc deny theo tenant policy. |
| “Scope đúng có thể thay current membership.” | Tenant entitlement và token scope là hai ràng buộc độc lập. |
| “Log danh sách tenants không sao vì token opaque.” | Tenant memberships/PII vẫn nhạy cảm; raw bearer vẫn là credential. |

## 50. Câu hỏi tự kiểm tra và đáp án

**1. OAuth scope và tenant ID khác nhau thế nào?**  
**Trả lời:** Scope giới hạn thao tác được cấp cho token, tenant ID xác định không gian dữ liệu/entitlement. Phải kiểm cả hai.

**2. `active=true` theo introspection có đủ để cho phép đọc Beta không?**  
**Trả lời:** Không. Cần issuer/audience/type/exp, Beta binding/grant, membership và object ACL.

**3. `tenant_id` là field chuẩn RFC 7662 bắt buộc không?**  
**Trả lời:** Không; là extension. Nếu cần, AS và RS phải có verified metadata contract.

**4. Tại sao Client gửi `X-Tenant-ID=beta` không chứng minh quyền Beta?**  
**Trả lời:** Header do Client kiểm soát. Nó là input yêu cầu, không phải authoritative entitlement.

**5. Single-tenant token Alpha có thể dùng ở Beta nếu user có membership Beta?**  
**Trả lời:** Không. Token Alpha vẫn bound Alpha; Beta cần token/grant được AS cấp hợp lệ.

**6. `scope=documents:read` có cho đọc mọi document Alpha không?**  
**Trả lời:** Không; current membership/role, object ACL/ownership và data policy vẫn phải đạt.

**7. Vì sao `scope.contains("tenant:alpha")` nguy hiểm?**  
**Trả lời:** Có thể match `tenant:alpha-extra` và không kiểm action. Dùng exact scope token comparison.

**8. `tenant:*:documents:write` có nghĩa wildcard theo OAuth chuẩn không?**  
**Trả lời:** Không. Nếu ứng dụng định nghĩa wildcard phải có privileged policy và guardrails riêng.

**9. Token multi-tenant có Alpha write, Beta read. Có write Beta không?**  
**Trả lời:** Không. Kiểm grant entry đúng Beta, và token-wide scopes cũng phải cho phép write.

**10. Token metadata có tenant Alpha nhưng audience Billing, Documents API có nên nhận không?**  
**Trả lời:** Không; wrong audience phải reject độc lập với tenant.

**11. Tại sao `client_id` không thể thay `tenant_id`?**  
**Trả lời:** Một OAuth Client có thể có nhiều tenant grants, và tên Client không chứng minh registered entitlements.

**12. User editor Alpha nhưng OAuth token chỉ read. Có được write không?**  
**Trả lời:** Không, token scope là upper bound.

**13. Người dùng bị remove khỏi Alpha nhưng access token chưa `exp`. Xử lý thế nào?**  
**Trả lời:** AS revoke/grant epoch, RS membership freshness và cache invalidation/fresh-only theo accepted SLO.

**14. Vì sao không cache token introspection theo `sub` duy nhất?**  
**Trả lời:** Một subject có nhiều tokens/issuers/tenants/audiences/scopes, cache có thể lẫn quyền.

**15. Known revoked token và cached active snapshot cùng tồn tại thì ưu tiên gì?**  
**Trả lời:** Authoritative revoke/tombstone thắng; không fallback cached allow.

**16. AS HTTP 401 khi introspection có nghĩa Alpha token invalid không?**  
**Trả lời:** Không nhất thiết; có thể RS Client credentials/permissions lỗi, chưa có result về token.

**17. AS timeout và cache miss thì sao?**  
**Trả lời:** Fail closed, không tự tạo principal hoặc default tenant.

**18. Vì sao `findById(documentId)` chưa đủ dù route có tenant ID?**  
**Trả lời:** Row có thể thuộc tenant khác. Query cần tenant predicate và object ACL.

**19. Có thể dùng `@PreAuthorize` rồi bỏ scoped SQL query không?**  
**Trả lời:** Không nên. Defense in depth cần kiểm policy và data isolation tại repository/storage.

**20. M2M Client Credentials có phải luôn có human `sub` không?**  
**Trả lời:** Không. Phải kiểm service/client entitlements gắn tenant theo AS contract.

**21. AS-A và AS-B cùng có tenant slug Alpha có phải cùng tenant không?**  
**Trả lời:** Không. Tenant ID phải được namespaced trong trusted issuer/domain mapping.

**22. DPoP/mTLS-bound token đã active có cần kiểm proof từng request?**  
**Trả lời:** Có. Sender proof riêng không bị thay thế bởi cached token status.

**23. Vì sao response 403/404 có thể làm lộ tenant existence?**  
**Trả lời:** Khác biệt response theo tenant valid/invalid có thể tạo enumeration oracle. Dùng consistent safe error policy.

**24. Một test MockMvc `opaqueToken()` có chứng minh HTTP introspection không?**  
**Trả lời:** Không. Helper tạo principal giả; raw Bearer + fake AS integration mới kiểm HTTP path.

**25. Nguyên tắc quan trọng nhất của “scope theo tenant” là gì?**  
**Trả lời:** **Token active và scope hợp lệ vẫn chỉ được quyền trong tenant được AS/RS xác minh và trên đối tượng mà current membership/role/ACL cho phép.**

## 51. Bài thực hành

### 51.1. Bài A — Single tenant-bound access token

Dựng fake AS phát opaque token T-Alpha với `tenant_id=alpha` và `scope=documents:read`. Resource Server cho GET Alpha document đã được phép, nhưng từ chối GET Beta.

### 51.2. Bài B — Scope name exact comparison

Thử `tenant:alpha:documents:read`, `tenant:alpha-extra:documents:read`, `tenant:alpha:documents:read-all`, `tenant:beta:documents:write`. Viết unit test đảm bảo chỉ exact scope + tenant + action được phép.

### 51.3. Bài C — Multi-tenant grant intersection

Cho token có global scope `documents:read`, grants Alpha read/write và Beta read. Test write Alpha **vẫn deny** do token-wide read-only; write Beta deny do cả hai. Sau khi AS phát scope write hợp lệ riêng cho Alpha, test Alpha write có thể đi qua nếu membership/object policy đạt.

### 51.4. Bài D — Client Credentials

Tạo integration Client được cấp tenant Alpha và `invoices:read`. Thử Client tự gửi `tenant_id=beta`, xác minh AS/RS từ chối, không tin Client ID string.

### 51.5. Bài E — Document tenant predicate

Tạo document Alpha và Beta với IDs biết trước. Test `GET /api/tenants/alpha/documents/{betaId}` luôn không trả Beta record dù token Alpha active có read scope.

### 51.6. Bài F — Membership revoke

Giả lập user Alpha membership removal commit, AS revoke token/grant hoặc tăng epoch, L1/L2 invalidation. Đo thời điểm mọi RS từ chối token, cả trường hợp mất invalidation event.

### 51.7. Bài G — Stale in-flight introspection

Dùng concurrency barriers cho một response active cũ v11 về sau tombstone revoked v12. Assert atomic fencing reject cache write và RS không permit token.

### 51.8. Bài H — Multi-issuer same tenant slug

Cấu hình AS-A và AS-B đều có `tenant_id=alpha`. Test cache/policy không trộn claims, Client secrets hoặc authorization, kể cả token strings trùng về mặt dữ liệu synthetic.

### 51.9. Bài I — Header spoofing/gateway

Gửi `X-Tenant-ID` do Client tự đặt, `X-Forwarded-Host` giả và encoded path. Kiểm RS chỉ tin trusted proxy context đã sanitize và vẫn so verified token tenant.

### 51.10. Bài J — Privacy regression

Quét HTTP logs, Redis keys, metric labels, audit exporter. Bảo đảm raw Bearer token, RS Basic secret, full tenant_grants/subject PII không xuất hiện ở nơi không được phép; vẫn có decision reason class đủ cho SRE.

### 51.11. Bài K — Method security vs repository query

Test một method có `@PreAuthorize` pass cho Alpha nhưng repository lookup thiếu tenant predicate. Viết negative test bắt lỗi IDOR, sau đó sửa thành `findByIdAndTenantId` và object ACL.

### 51.12. Bài L — Cross-tenant delegated support

Mô phỏng support operator được approved truy cập Alpha nhưng không Beta. Service có machine credential rộng vẫn phải deny export Beta; sau khi có valid scoped delegation/step-up, test Alpha chỉ trong thời hạn cho phép.

## 52. Tài liệu tham khảo

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client roles, scope syntax/semantics, Client credentials, token issuance.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): response `active`, standard optional metadata và extension fields, authenticated caller.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token transport, `invalid_token`, `insufficient_scope` và token leakage risks.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, consistency/propagation considerations.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern security guidelines for OAuth 2.0, token leakage, audience and sender constraints.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions separate from tenant binding.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens versus opaque-token metadata strategy.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS token sender binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender proof and request-specific replay protection.
- [Spring Security Reference — Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): opaque Resource Server/introspection setup and customization.
- [Spring Security Reference — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): authorization decisions/manager concepts.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers/scope authorities.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@PreAuthorize`, method parameters and authorization.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, SecurityFilterChain.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): auto-configuration and resource server integration.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): cross-object access control problems relevant to tenant boundaries.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, server-side authorization.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe security audit and sensitive data redaction.

**Lưu ý:** Tenant scope naming, `tenant_id`/`tenant_grants`/`tenant_membership_epoch` và tenant-specific SLO trong bài là **thiết kế/hợp đồng ứng dụng**, không được chuẩn RFC 7662 tự động đảm bảo. Các API/framework code snippets phải được kiểm trên version dự án và đi qua đủ integration/security tests.

## 53. Kết luận: scope chỉ có nghĩa trong một tenant và resource context đã xác minh

Để thực thi **scope theo tenant** an toàn với opaque access token:

1. **Phân tách các chiều quyền:** OAuth scope biểu thị thao tác, tenant binding giới hạn customer domain, audience giới hạn Resource Server, membership/role/ACL giới hạn subject và object.
2. **Tin đúng nguồn:** Client cung cấp requested tenant là input, **AS verified metadata** cùng tenant registry/IAM và database resource ownership mới là authority.
3. **Cấp token có mục đích:** AS kiểm subject/Client entitlement, requested scopes, consent, tenant và audience trước issuance. Single-tenant tokens thường giảm blast radius; multi-tenant grants cần kiểm per-tenant intersection.
4. **Validate mọi request:** `active=true` không tự permit; kiểm exact scope, issuer/aud/type/expiry, tenant, current membership, object ACL và sender proof khi áp dụng.
5. **Chặn IDOR tại dữ liệu:** repository phải tenant-scoped, object ACL không được lược bỏ vì UUID khó đoán hay gateway đã xác thực.
6. **Cache/revoke có giới hạn:** HMAC key theo trusted issuer/recipient/token context, fixed TTL/expiry/revocation SLO, tombstone/version chống stale writes và no fail-open khi AS outage.
7. **Kiểm thử ranh giới thực:** token Alpha tại Beta, wrong audience/issuer, stale membership, multi-tenant permission intersection, async/gateway/RLS path; quan sát an toàn bằng metrics và audit không chứa token/PII.
8. **Quản trị quyền đặc biệt:** delegated support/global admin có approval, step-up, time-box, least privilege, fresh verification và audit.

**Một opaque access token đã được introspect thành công và có `documents:read` vẫn chỉ nên mở quyền đọc những tài liệu thuộc tenant mà token được cấp hợp lệ, khi subject/Client hiện có quyền và object policy cho phép. Đó là cốt lõi của scope theo tenant trong hệ thống OAuth 2.0 multi-tenant an toàn.**
