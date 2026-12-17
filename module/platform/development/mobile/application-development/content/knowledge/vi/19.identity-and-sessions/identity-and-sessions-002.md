# Phân biệt xác thực danh tính với phân quyền truy cập

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **identification**, **authentication (AuthN)**, **authorization (AuthZ)** và **session management**.
2. Giải thích vì sao một người đăng nhập hợp lệ, có token hoặc vượt qua Face ID vẫn **không tự có quyền trên mọi tài nguyên**.
3. Thiết kế các điều kiện phân quyền theo chủ thể, hành động, tenant, dự án, người sở hữu và trạng thái báo cáo.
4. Phân biệt OAuth 2.0, OpenID Connect, ID token, access token, refresh token, scopes và claims.
5. Mô tả luồng Authorization Code + PKCE trong ứng dụng Android/iOS, gồm state, nonce và redirect URI.
6. Phân biệt RBAC, ABAC và quan hệ theo tài nguyên; áp least privilege, default deny và separation of duties.
7. Nhận biết BOLA/IDOR, mass assignment và truy cập chéo tenant trong backend API.
8. Xử lý HTTP 401/403/404, session refresh và quyền bị thu hồi mà không tạo vòng lặp.
9. Sử dụng Kotlin/Retrofit và Swift/URLSession, bảo vệ credential trong Android/iOS và tránh stale results.
10. Thiết kế quyền khi offline, mở notification/deep link/widget, đổi tài khoản và đồng bộ nền.
11. Xây dựng test matrix, case study, bài tập và checklist phát hành.

**Bối cảnh mô-đun:** Đây là bài học của chương **Danh tính và phiên** trong **MOBILE_APPLICATION_DEVELOPMENT** về thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, bao gồm SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu ngoại tuyến và tác vụ nền.

**Ứng dụng minh họa:** **FieldReports**, phần mềm tạo và kiểm tra biên bản công trình. Có nhân viên, quản lý và quản trị tổ chức, nhiều tenant, bản nháp offline và đường vào từ thông báo hoặc widget. Các danh tính/tài nguyên trong bài đều là giả định giáo dục.

## 1. Tình huống: đăng nhập hợp lệ nhưng không được xem report

Giả sử:

- **An** thuộc tenant **X**, được phân công công trình **P-X1**, sở hữu báo cáo **R-104**.
- **Bình** thuộc tenant **Y**, đăng nhập bằng passkey thành công.
- Bình nhận link **https://reports.example.org/reports/R-104** trong tin nhắn.
- Bình có access token hợp lệ nhưng **không có membership tenant X**.

Nếu API chỉ xác minh token rồi trả R-104, Bình đọc được dữ liệu của An. Đây là **lỗi phân quyền truy cập**, không phải lỗi xác thực danh tính. Bình đúng là Bình, nhưng không có quyền đọc tài nguyên đó.

~~~mermaid
flowchart TD
    R["GET /reports/R-104"] --> AUTHN["Xác thực token/session"]
    AUTHN --> V{"AuthN hợp lệ?"}
    V -- "Không" --> S401["401: cần xác thực"]
    V -- "Có" --> AUTHZ["Kiểm tra tenant, project,<br/>resource, action, role, policy"]
    AUTHZ --> A{"Được phép read R-104?"}
    A -- "Không" --> DENY["403 hoặc 404 theo chính sách"]
    A -- "Có" --> OK["200: trả các trường được phép"]
~~~

**Chốt khái niệm:** AuthN trả lời **ai đang yêu cầu**; AuthZ trả lời **được làm gì trên tài nguyên nào trong ngữ cảnh nào**.

## 2. Bốn lớp danh tính và truy cập

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Identification** | Người dùng tự khai mình là ai? | Nhập email hoặc chọn account |
| **Authentication (AuthN)** | Bằng chứng nào xác minh danh tính? | Mật khẩu + MFA, passkey, OIDC |
| **Authorization (AuthZ)** | Danh tính đó có quyền thực hiện hành động trên tài nguyên? | An được xem R-104, Bình không |
| **Session management** | Duy trì, làm mới, hủy trạng thái đã xác thực thế nào? | Access token, refresh token, logout |

Một số thuật ngữ khác:

- **Principal/subject:** chủ thể được backend xác minh.
- **Credential:** thông tin/bằng chứng như secret, token, khóa passkey.
- **Role:** vai trò, ví dụ quản lý trong một tổ chức.
- **Permission:** khả năng cụ thể, ví dụ reports:approve.
- **Scope:** phạm vi ủy quyền của access token theo API contract.
- **Claim:** thuộc tính do bên có thẩm quyền phát hành và phải được kiểm chứng.
- **Identity proofing:** xác minh một người ngoài đời trước khi cấp identity; khác với đăng nhập vào tài khoản đã tồn tại.
- **Audit:** ghi lại quyết định truy cập/hành động theo chính sách, không thay kiểm tra quyền.

### 2.1. Ví dụ chuỗi hoạt động

~~~text
Bình nhập email.
  → Identification.

Bình dùng passkey, authorization server kiểm tra challenge và chữ ký.
  → Authentication.

Bình dùng access token gọi GET R-104.
  → API phải thực hiện Authorization.

Bình đăng xuất, token local bị xóa hoặc bị thu hồi theo contract.
  → Session management.
~~~

## 3. Quyết định AuthZ cần chủ thể, đối tượng, hành động và ngữ cảnh

~~~text
Subject:
  userId, accountId, tenant memberships,
  roles, project assignments, MFA recency

Resource:
  reportId, tenantId, projectId,
  ownerId, classification, status, revision

Action:
  read, create, update, approve, export,
  delete, downloadAttachment

Context:
  active tenant, session state, current time,
  policy version, offline conditions
~~~

Một ví dụ policy:

> Nhân viên được sửa một biên bản khi họ thuộc tenant của biên bản, được giao project tương ứng, có permission write và biên bản chưa bị khóa.

~~~mermaid
flowchart LR
    S["Subject: An"] --> P["Policy decision"]
    R["Resource: R-104"] --> P
    A["Action: update"] --> P
    C["Context: tenant / status"] --> P
    P --> D{"Allow / Deny"}
~~~

**Không chỉ kiểm tra role == manager.** Một người là manager ở tenant X vẫn có thể bị từ chối đối với tenant Y hoặc báo cáo thuộc dự án không được giao.

## 4. Luồng xử lý end-to-end

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Android/iOS
    participant IDP as Identity provider
    participant API as Backend API
    participant POLICY as Policy service
    participant DB as Repository
    U->>APP: Chọn đăng nhập
    APP->>IDP: OIDC + PKCE
    IDP->>U: Xác thực / MFA
    U->>IDP: Hoàn thành xác thực
    IDP-->>APP: Authorization code / token response
    APP->>APP: Kiểm tra callback và quản lý session
    APP->>API: GET R-104 + access token
    API->>API: Verify token, issuer, audience, expiry
    API->>POLICY: canRead(principal, R-104)?
    POLICY->>DB: Đọc tenant, owner, project, status
    DB-->>POLICY: Attributes
    POLICY-->>API: Allow / Deny
    API-->>APP: 200 hoặc 403/404
~~~

Đây là luồng minh họa. Một hệ thống có thể dùng token opaque, JWT, session cookie/BFF hoặc nhiều service khác nhau. **Backend là nơi thực thi quyền dữ liệu server**; client chỉ hỗ trợ trải nghiệm và bảo vệ state cục bộ.

## 5. Danh tính ổn định không nhất thiết là email

Không dùng email/tên hiển thị như khóa bảo mật duy nhất vì:

- Email có thể đổi, bị thu hồi hoặc chưa verify.
- Tên hiển thị không duy nhất.
- Một người có nhiều tài khoản tại nhiều identity providers.
- Một người có thể thuộc nhiều tenant với quyền khác nhau.

Trong OIDC, **issuer (iss) + subject (sub)** là tham chiếu có ý nghĩa trong phạm vi một nhà phát hành đã được xác minh. Backend có thể ánh xạ chúng sang internal account ID.

~~~text
Identity from IdP:
  iss = https://id.example.org
  sub = user-123

Internal principal:
  accountId = account-A

Memberships:
  tenant X → staff, project P-X1
  tenant Y → viewer, project P-Y2
~~~

**Không tin sub/tenant/role chỉ vì chúng xuất hiện trong JSON do client tự gửi.**

## 6. OAuth 2.0 và OpenID Connect có mục đích khác nhau

### 6.1. OAuth 2.0

OAuth 2.0 là framework **delegated authorization**. Client được cấp access token theo một flow, sau đó dùng nó gọi resource server.

OAuth 2.0 tự thân **không định nghĩa đầy đủ xác thực danh tính người dùng**. Không coi mọi access token là bằng chứng OIDC về ai đăng nhập.

### 6.2. OpenID Connect

OpenID Connect (OIDC) cung cấp lớp xác thực/danh tính trên OAuth 2.0, thường dùng **ID token** cùng quy tắc issuer/audience/nonce liên quan.

| Credential | Vai trò | Không nên dùng như |
| --- | --- | --- |
| **ID token** | Thông tin về sự kiện xác thực/danh tính cho client | Bearer token để gọi mọi resource API |
| **Access token** | Gọi resource server có audience/contract phù hợp | Bằng chứng được phép đọc mọi object |
| **Refresh token** | Yêu cầu token mới tại authorization server | Credential cho API nghiệp vụ |
| **Session cookie** | Trạng thái phiên web/BFF | Biện pháp tự động ngăn mọi CSRF/session theft |

### 6.3. Scopes không phải quyền trên mọi đối tượng

~~~text
scope = "reports:read reports:write"
~~~

Scope có thể cho biết client được cấp khả năng gọi loại API nào, nhưng **effective permission** thường còn phụ thuộc:

\[
Allow = TokenValid \land ScopeAllowsAction
\land MembershipActive \land TenantMatches
\land ObjectPolicyAllows
\]

Một token có reports:read **không** tự cho Bình đọc R-104 thuộc tenant X.

## 7. Backend phải xác minh token đúng ngữ cảnh

Một JWT payload minh họa:

~~~json
{
  "iss": "https://id.example.org",
  "sub": "user-123",
  "aud": "fieldreports-api",
  "exp": 1900000000,
  "scope": "reports:read reports:write",
  "tenant": "org-x"
}
~~~

Đây chỉ là JSON mẫu, **không phải JWT đã ký**.

Nếu backend nhận JWT, phải kiểm tra theo API contract:

1. Chữ ký và thuật toán được allowlist.
2. Issuer đúng nhà phát hành tin cậy.
3. Audience đúng resource server.
4. exp, nbf, iat và clock skew theo chính sách.
5. Token type, client, scopes/claims khi cần.
6. Session revocation hoặc policy freshness tương ứng threat model.
7. **Object-level authorization** trên report, tenant và action.

**Đọc/giải mã JWT không phải xác minh chữ ký.** Với token opaque, backend thường dùng introspection/session service hoặc phương án tương đương.

### 7.1. Claim có thể đã cũ

Role manager có thể được gỡ sau lúc access token được phát. JWT vẫn hợp lệ về chữ ký và hạn dùng nhưng **quyền thực tế đã bị thu hồi**. Tùy rủi ro, backend có thể cần membership lookup, policy version/epoch, token ngắn hạn hoặc revocation strategy.

## 8. Đăng nhập native với Authorization Code + PKCE

Android/iOS thường dùng **Authorization Code + PKCE** trong system browser/authentication session, thay vì tự nhúng WebView để thu mật khẩu nếu provider không cho phép.

~~~mermaid
sequenceDiagram
    participant APP as Mobile app
    participant BROWSER as System browser/auth session
    participant AS as Authorization server
    APP->>APP: Tạo state và code_verifier
    APP->>APP: Tính code_challenge S256
    APP->>BROWSER: Authorization request
    BROWSER->>AS: Code challenge, redirect URI, state
    AS->>BROWSER: Login/MFA
    AS-->>BROWSER: Redirect code + state
    BROWSER-->>APP: Callback
    APP->>APP: Kiểm tra state/issuer và flow context
    APP->>AS: Token exchange + code_verifier
    AS-->>APP: Token response
    APP->>APP: Xác minh OIDC response và tạo session
~~~

### 8.1. PKCE, state, nonce, redirect

- **PKCE:** ràng buộc authorization code với client đã khởi tạo flow bằng verifier/challenge.
- **state:** liên kết callback với request ban đầu, giúp chống injection/CSRF hoặc nhầm luồng.
- **nonce:** dùng trong OIDC để ràng buộc ID token và giảm replay trong flow/profile tương ứng.
- **Redirect URI:** phải được đăng ký và kiểm tra đúng quy tắc provider.
- **Issuer:** phải đối chiếu chính xác, nhất là khi tích hợp nhiều IdP.

PKCE **không thay** state, nonce, issuer, redirect validation hoặc TLS.

### 8.2. Nền tảng

- **Android:** system browser/Custom Tabs và thư viện OIDC phù hợp, như AppAuth-Android; dùng redirect/App Links theo cấu hình.
- **iOS:** ASWebAuthenticationSession/AuthenticationServices và callback theo quy định.
- **Public client:** không nhúng client secret quyền cao vào app binary rồi coi là bí mật.

## 9. Passkeys, MFA và sinh trắc học là AuthN

### 9.1. Passkeys

Passkey thường dựa trên WebAuthn/FIDO, dùng challenge và chữ ký của khóa được bảo vệ trong hệ thống credential. Server xác minh challenge, RP ID/origin và các yếu tố giao thức.

- Android dùng **Credential Manager** khi thích hợp.
- iOS dùng **AuthenticationServices** theo hệ sinh thái Apple.

Một passkey có sẵn trên thiết bị **không** có nghĩa backend đã xác thực thành công hoặc cấp quyền report.

### 9.2. BiometricPrompt, Face ID và Touch ID

Sinh trắc học có thể mở khóa Keychain/Keystore item hoặc xác thực một thao tác cục bộ. Nó không thay token/phiên server và không tự cấp quyền tenant.

### 9.3. Step-up

Một lệnh nhạy cảm như export toàn tổ chức có thể yêu cầu MFA gần đây. Nhưng vẫn phải có permission **reports:export** và phạm vi tenant hợp lệ. **AuthN mạnh hơn không làm AuthZ rộng hơn.**

## 10. RBAC: vai trò theo phạm vi

Ví dụ role của FieldReports:

| Vai trò | Đọc | Sửa | Duyệt | Export |
| --- | --- | --- | --- | --- |
| Staff | Report được phân công | Report mình tạo chưa khóa | Không | Theo policy |
| Manager | Dự án quản lý | Trong phạm vi được giao | Khi có quyền cụ thể | Có thể giới hạn |
| Tenant-admin | Theo chính sách tổ chức | Theo quyền quản trị | Không mặc nhiên vượt SoD | Theo policy |

**Role là điều kiện đầu vào, không phải toàn bộ quyết định.** Tenant-admin X không tự có quyền trên tenant Y.

### 10.1. RBAC và các điều kiện bổ sung

~~~text
canApprove =
    roleAllows("reports:approve")
    AND memberOf(report.tenantId)
    AND assignedTo(report.projectId)
    AND report.status == PENDING_APPROVAL
    AND principal.id != report.createdBy  (nếu SoD áp dụng)
~~~

## 11. ABAC và ReBAC

**ABAC:** tính quyền dựa trên thuộc tính của principal/resource/action/context.

~~~text
principal.active
AND principal.tenantId == report.tenantId
AND report.projectId in principal.assignedProjects
AND report.status != LOCKED
~~~

**ReBAC:** dựa trên quan hệ, như thành viên dự án, quản lý của người tạo hoặc nhóm được chia sẻ.

Có thể phối hợp RBAC để mô tả quyền tính năng, ABAC để kiểm tra trạng thái và ReBAC cho phân công. **Viết rule bằng nghiệp vụ, kiểm thử rule và dùng nhất quán trên mọi endpoint.**

## 12. Least privilege, default deny, separation of duties

1. **Least privilege:** cấp đủ quyền để làm việc, không cấp reports:* mặc định.
2. **Default deny:** không có rule allow rõ thì deny.
3. **Separation of duties:** người tạo không tự duyệt nếu workflow quy định.
4. **Scoped delegation:** quyền tạm thời phải có phạm vi/thời hạn/cách thu hồi.
5. **Defense in depth:** UI, API, service, database và audit bổ trợ nhau.
6. **Fail securely:** khi hệ thống policy lỗi, không chuyển sang allow-all.

**Admin không đồng nghĩa superuser mọi tenant và mọi dữ liệu.** Phải mô tả quyền admin theo phạm vi.

## 13. BOLA/IDOR: đọc object chỉ theo ID là nguy hiểm

**Broken Object Level Authorization (BOLA)** xảy ra khi API chấp nhận object ID do client gửi nhưng không kiểm tra principal có quyền đối với object đó.

~~~http
GET /api/reports/R-104 HTTP/1.1
Host: reports.example.org
Authorization: Bearer <valid-token-of-Binh>
~~~

**Sai:**

~~~text
principal = verifyJwt(request)
report = database.findById(requestedId)
return report
~~~

**Đúng hơn:**

~~~text
principal = authenticate(request)
tenant = validateActiveMembership(principal, request)
report = repository.findByIdWithinTenant(requestedId, tenant)

if report missing:
    return safe 404

if !policy.canRead(principal, report):
    return safe 403 or masked 404

return onlyAuthorizedFields(report)
~~~

**UUID khó đoán không phải quyền truy cập**. ID có thể lộ qua email, link, notification, screenshot, log hoặc QR code.

### 13.1. Đừng quên các endpoint gián tiếp

Bảo vệ cả:

- List/search/dashboard count;
- Export CSV/PDF;
- File và attachment downloads;
- Thumbnail/CDN URLs;
- GraphQL nested objects;
- Batch endpoints;
- Notification payload có dữ liệu;
- API thống kê tổng hợp.

Một màn hình chi tiết an toàn nhưng endpoint export không lọc tenant vẫn là **lỗ hổng phân quyền**.

## 14. Multi-tenant: phải xác minh membership

Một user có thể thuộc nhiều tenant:

~~~text
account A:
  tenant X → staff, project P-X1
  tenant Y → viewer, project P-Y2

activeTenant = X
~~~

Không coi tenantId do client gửi là bằng chứng membership.

### 14.1. Luồng đúng

1. Authenticate principal.
2. Xác minh principal là thành viên hoạt động của tenant được chọn.
3. Bind tenant vào query/resource authorization.
4. Kiểm tra project/owner/status và action.
5. Chỉ trả field được phép.
6. Cache/outbox gắn account/tenant.
7. Audit theo tenant context đã xác minh.

### 14.2. Ví dụ lỗi

~~~http
GET /api/reports/R-104?tenantId=Y
Authorization: Bearer <token-of-user-only-in-X>
~~~

Nếu backend dùng tenantId=Y để SELECT mà không kiểm tra membership, user có thể đọc dữ liệu tenant khác.

## 15. Policy Enforcement Point và Policy Decision Point

- **PEP:** điểm bắt buộc thực thi kết quả allow/deny ở API/service.
- **PDP:** thành phần tính quyết định từ policy.
- **PIP:** nguồn thuộc tính user, membership, project, resource status.
- **PAP:** quản lý policy có kiểm soát.

~~~mermaid
flowchart TD
    CALL["API request"] --> PEP["PEP: authenticate/enforce"]
    PEP --> PDP["PDP: evaluate policy"]
    PDP --> PIP["Membership/resource attributes"]
    PIP --> PDP
    PDP -- "Deny" --> STOP["403/404"]
    PDP -- "Allow" --> DB["Scoped read/write"]
    DB --> DTO["Field-level filtering"]
    DTO --> RESP["Authorized response"]
~~~

Không cần tách thành microservices nếu ứng dụng nhỏ. Có thể viết policy module trong backend nhưng **phải dùng tập trung và nhất quán**.

### 15.1. Time-of-check/time-of-use

Quyền có thể thay đổi giữa lúc kiểm tra và commit. Đối với thao tác nhạy cảm, cần đánh giá kiểm tra trong transaction hoặc sát điểm ghi, kèm revision/locking khi thích hợp.

## 16. Backend mẫu: đọc và sửa report

~~~text
function readReport(request, id):
    principal = verifyAccessToken(request)
    if principal invalid: return 401

    tenant = verifyTenantMembership(principal, request)
    if tenant invalid: return 403

    report = repository.findInTenant(id, tenant)
    if report missing: return 404

    if !policy.canRead(principal, report):
        return safe 403 or masked 404

    return 200, allowedDto(principal, report)
~~~

Với lệnh sửa:

~~~text
function updateReport(request, id, patch):
    principal = verifyAccessToken(request)
    tenant = verifyTenantMembership(principal, request)

    BEGIN TRANSACTION
      report = loadForUpdateWithinTenant(id, tenant)
      require policy.canUpdate(principal, report)
      require report.status != LOCKED
      checkRevisionOrIfMatch(request, report)
      data = validateAllowlistedFields(patch)
      applyChanges(data)
    COMMIT

    return updatedDto
~~~

Đây là pseudocode; production cần transaction rollback, xử lý lỗi và auditing.

### 16.1. Mass assignment

Client có thể gửi:

~~~json
{
  "title": "Biên bản",
  "tenantId": "another-tenant",
  "ownerId": "another-user",
  "isApproved": true,
  "role": "admin"
}
~~~

Nếu server tự ghi mọi field vào entity, user có thể vượt quyền.

**Biện pháp:** Input DTO chỉ có field cho phép, không nhận owner/tenant/role tùy ý. Những field nhạy cảm đi qua workflow hoặc endpoint có authorization riêng.

## 17. Data access phải scoped đúng

Một truy vấn chỉ theo ID:

~~~sql
SELECT * FROM reports WHERE id = :id;
~~~

chưa thể chứng minh object-level authorization.

Một bước hạn chế cơ bản:

~~~sql
SELECT id, tenant_id, project_id, owner_id, status, title
FROM reports
WHERE id = :id
  AND tenant_id = :verified_tenant;
~~~

Có thể còn phải kiểm tra project membership, ownership hoặc row-level policy. Query cho danh sách nên lọc trước pagination/count để không lộ số lượng item bị cấm.

**Database Row-Level Security** là công cụ phòng vệ bổ sung khi được cấu hình đúng principal context, connection pooling và policy; nó **không thay tự động API authorization**.

## 18. HTTP 401 khác 403 và 404

| Mã | Ý nghĩa | Hành vi client |
| --- | --- | --- |
| **401 Unauthorized** | Thiếu/credential không hợp lệ hoặc expired; Bearer challenge nếu phù hợp | Refresh hoặc re-auth theo policy |
| **403 Forbidden** | Đã hiểu yêu cầu nhưng bị từ chối quyền | Không retry login vô hạn |
| **404 Not Found** | Không có object hoặc API chọn che sự tồn tại của object bị cấm | UI an toàn, không tiết lộ resource |
| **409 Conflict** | Business/version conflict | Giải quyết xung đột |
| **412 Precondition Failed** | If-Match/ETag chưa đúng | Đồng bộ revision |
| **429 Too Many Requests** | Rate limit | Backoff/Retry-After theo contract |

### 18.1. Một vòng lặp sai

~~~text
GET R-104 → 403
refresh token → GET R-104 → 403
refresh token → ...
~~~

**403 thường là vấn đề AuthZ**, token mới không tự đem lại quyền report. Không dùng refresh vô hạn để cố vượt policy.

## 19. Android: Retrofit chỉ mang credential, không tự cấp quyền

~~~kotlin
import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.Header
import retrofit2.http.Path

data class ReportDto(
    val id: String,
    val tenantId: String,
    val title: String
)

interface ReportsApi {
    @GET("api/reports/{id}")
    suspend fun getReport(
        @Header("Authorization") auth: String,
        @Path("id") reportId: String
    ): Response<ReportDto>
}
~~~

Client gửi access token theo contract, backend vẫn phải xác minh **principal + quyền trên R-104**.

### 19.1. Kotlin: tránh kết quả từ account trước

~~~kotlin
sealed interface ReportResult {
    data class Ready(val report: ReportDto) : ReportResult
    data object NeedsLogin : ReportResult
    data object Forbidden : ReportResult
    data object NotFound : ReportResult
    data object Unavailable : ReportResult
}

data class SessionSnapshot(
    val accountId: String,
    val tenantId: String,
    val token: String,
    val generation: Long
)

interface SessionReader {
    suspend fun current(): SessionSnapshot?
}

suspend fun loadReport(
    id: String,
    api: ReportsApi,
    sessions: SessionReader
): ReportResult {
    val before = sessions.current()
        ?: return ReportResult.NeedsLogin

    val response = api.getReport(
        auth = "Bearer " + before.token,
        reportId = id
    )

    val after = sessions.current()

    if (after == null ||
        after.accountId != before.accountId ||
        after.tenantId != before.tenantId ||
        after.generation != before.generation) {
        return ReportResult.NeedsLogin
    }

    return when (response.code()) {
        200 -> response.body()
            ?.let(ReportResult::Ready)
            ?: ReportResult.Unavailable
        401 -> ReportResult.NeedsLogin
        403 -> ReportResult.Forbidden
        404 -> ReportResult.NotFound
        else -> ReportResult.Unavailable
    }
}
~~~

**Giới hạn ví dụ:** Chưa có exception/cancellation handling, refresh single-flight và UI state reducer. Một sản phẩm thực cần tách session-changed khỏi needs-login khi UX yêu cầu. **Generation chỉ chống stale UI**, không thay backend authorization.

### 19.2. Android storage

- Dùng **Android Keystore** để bảo vệ khóa, kết hợp mã hóa và vòng đời khóa theo threat model.
- Không đặt refresh token ở SharedPreferences không mã hóa, logcat hoặc Intent extras.
- Không coi **DataStore** mặc định là kho secret đã mã hóa.
- Cân nhắc backup/restore, thiết bị bị khóa và worker nền.
- Khi logout hoặc đổi account, không cho worker cũ sử dụng token mới cho dữ liệu cũ.

## 20. iOS: URLSession và Keychain

~~~swift
import Foundation

struct ReportDTO: Decodable, Sendable {
    let id: String
    let tenantId: String
    let title: String
}

enum AccessError: Error {
    case needsLogin
    case forbidden
    case notFound
    case unexpected(Int)
}

func fetchReport(
    id: String,
    token: String,
    session: URLSession = .shared
) async throws -> ReportDTO {
    guard let encoded = id.addingPercentEncoding(
        withAllowedCharacters: .urlPathAllowed
    ), let url = URL(
        string: "https://reports.example.org/api/reports/" + encoded
    ) else {
        throw URLError(.badURL)
    }

    var request = URLRequest(url: url)
    request.httpMethod = "GET"
    request.setValue(
        "Bearer " + token,
        forHTTPHeaderField: "Authorization"
    )

    let (data, response) = try await session.data(for: request)
    guard let http = response as? HTTPURLResponse else {
        throw URLError(.badServerResponse)
    }

    switch http.statusCode {
    case 200:
        return try JSONDecoder().decode(
            ReportDTO.self, from: data
        )
    case 401: throw AccessError.needsLogin
    case 403: throw AccessError.forbidden
    case 404: throw AccessError.notFound
    default: throw AccessError.unexpected(http.statusCode)
    }
}
~~~

**Giới hạn:** Hàm chưa validate ID theo schema riêng và chưa bảo vệ against late result. UI/coordinator cần so sánh account/tenant/generation sau await; không log token hoặc dữ liệu riêng tư.

### 20.1. Keychain và LocalAuthentication

- Lưu credential trong **Keychain** theo accessibility class/access control phù hợp.
- **LocalAuthentication** có thể bảo vệ thao tác/cấp quyền mở khóa item tại thiết bị.
- Không lưu refresh token trong **UserDefaults**.
- Cân nhắc backup/synchronization, background use và logout.
- **ASWebAuthenticationSession** hỗ trợ browser-based authentication flow.

**Face ID thành công không biến 403 thành 200** nếu AuthZ server không cho phép.

## 21. Ẩn nút trên UI chỉ cải thiện UX

~~~text
if role != "manager":
    hide("Approve")
~~~

Đây không phải security enforcement vì:

- Client có thể bị sửa hoặc API được gọi bên ngoài.
- Role ở cache có thể cũ.
- Manager tenant X không tự có quyền tenant Y.
- Report có thể LOCKED hoặc do chính manager đó tạo.
- Một người có quyền read chưa chắc có quyền approve.

Backend phải kiểm tra **POST /reports/{id}/approve** theo principal, action, resource, context và workflow. App integrity/attestation có thể hỗ trợ risk assessment nhưng **không thay AuthN/AuthZ**.

## 22. Quyền có thể bị thu hồi trong phiên

Một token còn hạn nhưng:

- Role manager đã bị gỡ.
- User rời tenant.
- Report đổi owner.
- Project assignment bị thu hồi.
- Biên bản chuyển trạng thái khóa.
- Quyền export bị tắt.
- Session bị revoke.

**JWT hợp lệ về chữ ký và thời hạn không bảo đảm quyền thực tế còn nguyên.**

### 22.1. Lựa chọn cập nhật quyền

- Backend kiểm tra membership/policy mới với action nhạy cảm.
- Token ngắn hạn và revocation/refresh theo threat model.
- Policy version/epoch hoặc cache invalidation.
- Cache permission có TTL và giới hạn phù hợp.
- Kiểm tra authorization sát thời điểm commit khi cần.

Cần định nghĩa **độ trễ thu hồi quyền** được chấp nhận theo rủi ro dữ liệu.

## 23. Refresh token rotation và nhiều request 401

~~~text
Request A → 401
Request B → 401
Request C → 401
~~~

Nếu mỗi request refresh độc lập bằng refresh token cũ, có thể gây race với provider dùng token rotation.

**Single-flight refresh:**

1. Gắn refresh với session/account generation.
2. Chỉ một refresh operation cho cùng session.
3. Request khác đợi kết quả hoặc retry theo policy.
4. Cập nhật access/refresh token nhất quán tại storage.
5. Sau logout/account switch, không áp token cũ vào session mới.
6. Retry thao tác ghi chỉ khi có idempotency/contract an toàn.
7. Nếu refresh bị từ chối, re-auth thay vì loop.

401 do sai audience/issuer thường là lỗi cấu hình/credential khác, **không tự khắc phục** bằng refresh.

## 24. Logout: local và remote

### 24.1. Local logout

- Cancel/đổi generation của task UI.
- Không render response của account cũ.
- Xóa credential local hoặc khóa theo policy.
- Cache và outbox phân vùng account.
- Làm mới widget/notification nếu chứa dữ liệu cũ.
- Giữ hoặc xóa bản nháp theo chính sách, tránh mất dữ liệu trái kỳ vọng.

### 24.2. Server revocation

Xóa token trên thiết bị **không tự đảm bảo** token đã bị thu hồi tại server. Nếu cần, gọi revocation/session termination API theo provider, kết hợp expiry/revocation strategy.

**Không dùng logout để tự động chuyển bản nháp của A sang B**.

## 25. Ngoại tuyến và phân quyền

Khi offline, ứng dụng có thể có cache hợp lệ theo chính sách nhưng không thể luôn kiểm chứng sự thay đổi quyền tại server.

| Điều kiện | Cách xử lý |
| --- | --- |
| An đã cache report và được phép xem offline | Xem local theo account/tenant policy |
| Bình đăng nhập, cache chỉ thuộc An | Không hiển thị cache An |
| Quyền An bị thu hồi trên server khi thiết bị offline | Theo hạn mức quyền offline đã thiết kế, không giả định vô hạn |
| Lưu bản nháp offline | Commit local với outbox; chưa coi được server chấp nhận |
| Đồng bộ sau khi quyền bị thu hồi | Server re-authorize và có thể trả 403 |
| Dữ liệu bắt buộc online | Không hiển thị khi chưa kiểm chứng theo policy |

### 25.1. Gắn dữ liệu với account

~~~text
CacheKey:
  accountId + tenantId + reportId + revision

OutboxCommand:
  accountId + tenantId + operationId + payload
~~~

Đây là tổ chức logic; còn cần storage/encryption/lifecycle tương ứng. Không dùng token B để upload command được tạo bởi An.

## 26. Deep link, notification và widget

Một notification có thể mang:

~~~json
{
  "type": "report.reminder",
  "reportId": "R-104",
  "tenantHint": "org-x"
}
~~~

Payload chỉ cung cấp **gợi ý điều hướng**, không phải quyền truy cập.

**Quy trình:**

1. Parse và validate route.
2. Chờ app/scene/session sẵn sàng.
3. Xác định principal hiện tại.
4. Nếu payload thuộc account khác, không tự cấp quyền hoặc đổi account âm thầm.
5. Backend kiểm tra AuthN/AuthZ trên R-104.
6. Không có quyền → hiển thị an toàn, không mở cache của account khác.
7. Có quyền → tải dữ liệu theo policy.
8. Giữ bản nháp chưa lưu của màn hình hiện tại khi mở link mới.

**Android App Links/iOS Universal Links chỉ xác minh quan hệ domain–app**, không xác minh user được phép đọc report.

## 27. Account switch và stale results

~~~mermaid
sequenceDiagram
    actor U as User
    participant UI as Mobile
    participant API as API
    participant S as SessionStore
    U->>UI: An mở R-104
    UI->>API: GET R-104 với token An
    U->>S: Logout An, login Bình
    S-->>UI: Session generation đổi
    API-->>UI: Response An về muộn
    UI->>S: Account/tenant/generation còn khớp?
    S-->>UI: Không
    UI-->>U: Không render R-104 của An
~~~

Có **hai hàng rào bảo vệ**:

- Backend chỉ cung cấp dữ liệu nếu request có quyền tại thời điểm xử lý.
- Client chỉ render response nếu session/scene hiện tại **vẫn tương ứng**.

Ngay cả response 200 hợp lệ của An trước logout cũng không được hiển thị trong phiên Bình.

### 27.1. Worker nền

- Không dùng token B để gửi outbox A.
- Không ghi sync status vào tài khoản khác.
- Không lấy tenant hint từ URL làm credential.
- Nếu worker đang chạy khi session đổi, kiểm tra account scope/cancellation/reconciliation.

## 28. Hành động nhạy cảm cần AuthN đủ mới và AuthZ

Ví dụ duyệt report:

~~~text
canApprove(principal, report):
    principal.active
    AND principal.memberOf(report.tenantId)
    AND principal.hasPermission("reports:approve")
    AND principal.assignedTo(report.projectId)
    AND report.status == PENDING_APPROVAL
    AND principal.id != report.createdBy (nếu SoD)
    AND principal.strongAuthRecent (nếu step-up cần)
~~~

Biometric/MFA tăng độ tin cậy xác thực, nhưng **không cấp thêm permission approve**. Thao tác ghi cũng cần version check và idempotency khi có thể được retry.

## 29. Kiểm thử AuthN khác kiểm thử AuthZ

**Kiểm thử AuthN:**

- Credential thiếu/hết hạn/sai chữ ký/sai issuer/sai audience.
- ID token dùng nhầm làm access token.
- Redirect state/nonce sai.
- PKCE verifier sai.
- Refresh token bị thu hồi/rotation race.
- Passkey challenge không được server chấp nhận.
- Login callback đến sau khi account switch.

**Kiểm thử AuthZ:**

- Token Bình hợp lệ nhưng R-104 thuộc An.
- Admin X truy cập dữ liệu tenant Y.
- User có reports:read nhưng không có project membership.
- Có quyền read nhưng gọi export/approve.
- JSON tự gửi isAdmin hoặc ownerId.
- Report bị khóa; policy/role vừa bị thu hồi.
- List/search/export/attachment có lọc tenant/permission.
- Policy service lỗi và default deny.

**Kiểm thử mobile:** offline cache, notification cũ, deep link, account switch, process death, worker credentials, widget, Keychain/Keystore.

## 30. Ma trận 40 tình huống kiểm thử

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| **IAM01** | Không có credential | 401 theo contract |
| **IAM02** | JWT sai chữ ký/issuer | Từ chối |
| **IAM03** | JWT audience sai | Resource API từ chối |
| **IAM04** | ID token thay access token | Không tự được gọi API |
| **IAM05** | Access token hết hạn | Refresh/re-auth đúng |
| **IAM06** | Refresh token revoked | Không loop |
| **IAM07** | Ba request cùng nhận 401 | Single-flight refresh |
| **IAM08** | OIDC state sai | Không tạo session |
| **IAM09** | OIDC nonce/issuer sai | Từ chối |
| **IAM10** | PKCE verifier sai | Không đổi code thành token |
| **IAM11** | Token Bình hợp lệ mở R-104 của An | Từ chối |
| **IAM12** | Có read scope nhưng không thuộc project | Từ chối |
| **IAM13** | Admin X mở report Y | Từ chối |
| **IAM14** | Đổi tenantId trong body/query | Không vượt membership |
| **IAM15** | Đoán UUID report khác | Không vượt object policy |
| **IAM16** | List/search nhiều tenant | Chỉ items/count được phép |
| **IAM17** | Attachment URL đoán được | Cần authorization |
| **IAM18** | Chỉ có read mà gọi export | Từ chối |
| **IAM19** | Tự duyệt report khi SoD cấm | Từ chối |
| **IAM20** | Report LOCKED, vẫn có write role | Theo trạng thái/policy |
| **IAM21** | Request isAdmin=true | Không leo quyền |
| **IAM22** | Role revoked khi token còn hạn | Theo revocation policy |
| **IAM23** | A logout, B login, response A về muộn | Không render |
| **IAM24** | Cache A còn khi B login | Không hiển thị |
| **IAM25** | Widget/notification A trong phiên B | Phân quyền lại |
| **IAM26** | Offline cache đúng account | Theo offline policy |
| **IAM27** | Offline command sau khi quyền revoked | Server từ chối |
| **IAM28** | Session hết hạn khi đang nhập | Không mất draft đã commit |
| **IAM29** | API trả 403 | Không refresh vô hạn |
| **IAM30** | 404 dùng để mask resource | Không lộ existence |
| **IAM31** | Chuyển active tenant | Cache/outbox/scene đúng phạm vi |
| **IAM32** | Logout khi worker chưa ack | Không dùng token B cho A |
| **IAM33** | Access token lọt log/analytics | Phát hiện và khắc phục |
| **IAM34** | Android Activity bị tái tạo | Session/context đúng |
| **IAM35** | iPad hai scene mở link | Không render nhầm scene |
| **IAM36** | Policy service lỗi | Fail securely |
| **IAM37** | Export PDF có nhiều đối tượng | Lọc quyền từng object |
| **IAM38** | Approve cần step-up | AuthN và AuthZ đều đạt |
| **IAM39** | Offline logout/login lại | Đúng chính sách local data |
| **IAM40** | Quyền đổi giữa check và commit | Giữ invariants |

### 30.1. Tách cấp kiểm thử

- Unit tests cho policy decision.
- API integration tests với principal, DB và tenancy.
- Security tests cho BOLA/IDOR, mass assignment, function authorization.
- UI tests cho 401/403, account switching và trạng thái offline.
- Device tests cho native credential storage, login callback và lifecycle.

Một test sử dụng fake API luôn trả 200 **không chứng minh authorization trên server hoạt động**.

## 31. Case study: hai tổ chức và một report

### 31.1. Dữ kiện

~~~text
Tenant X:
  An: staff, project P-X1
  R-104: tenant X, project P-X1, owner An

Tenant Y:
  Bình: manager, project P-Y1
  R-205: tenant Y, project P-Y1, owner Bình
~~~

Bình đăng nhập hợp lệ và có scope reports:read; Bình nhận link R-104.

**Thiết kế sai:**

~~~text
verifyToken()
if scope has reports:read:
    return findById(requestedReportId)
~~~

**Thiết kế đúng hơn:**

~~~text
principal = verifyToken()
tenant = verifyActiveMembership(principal)
report = findWithinTenant(requestedReportId, tenant)

if report missing:
    return safe 404

if not policy.canRead(principal, report):
    return safe 403 or masked 404

return allowedFields(report)
~~~

Nếu Bình thuộc tenant X nhưng không được giao P-X1, vẫn không tự được đọc R-104.

### 31.2. Kiểm tra sau logout

1. An mở R-104 và gửi request.
2. An logout, Bình login.
3. Response của An về.
4. Client so sánh account/tenant/generation.
5. UI Bình không được render R-104.
6. Worker của An không dùng token Bình.

**Tiêu chí nghiệm thu:** Không rò qua list/detail/export/attachment, không nhầm quyền giữa tenant, role/UI không thay API enforcement.

## 32. Bài tập thực hành

### 32.1. Đề bài

FieldReports có Android Kotlin/Retrofit, iOS Swift/URLSession, OIDC Authorization Code + PKCE, ba roles staff/manager/tenant-admin và nhiều tenant. Report có ownerId, projectId, tenantId và trạng thái DRAFT/LOCKED. App có deep link, widget, notification và offline cache.

Nhóm đang triển khai:

~~~text
Frontend:
    if token != null: show all reports
    if role == manager: show Approve

Backend:
    verifyToken()
    SELECT report WHERE id = requestedId
    allow update if body.ownerId == principal.id

Android:
    token saved in unencrypted preferences

iOS:
    token saved in UserDefaults

Login:
    embedded WebView asks for password
    callback accepted without state validation

Offline:
    all accounts use same cache and outbox
~~~

**Nhiệm vụ:**

1. Tìm ít nhất 12 lỗi thuộc AuthN, AuthZ, session và dữ liệu.
2. Giải thích sự khác nhau giữa identification, AuthN, AuthZ và session.
3. Phân biệt access token, ID token, refresh token và scope.
4. Vẽ flow Authorization Code + PKCE, state, nonce và system browser.
5. Viết policy canRead và canApprove theo tenant/project/status/SoD.
6. Viết pseudocode GET report có object-level authorization.
7. Giải thích vì sao UUID khó đoán không thay quyền.
8. Phân biệt 401/403/404 và cách xử lý đúng trong UI.
9. Thiết kế Android/iOS secure storage và refresh rotation.
10. Thiết kế account-scoped cache/outbox và xử lý notification A trong phiên B.
11. Giải quyết role bị revoked khi JWT còn hạn.
12. Viết test BOLA/mass assignment/attachment/list/export.
13. Viết ít nhất 15 ca kiểm thử AuthN/AuthZ/offline/lifecycle.
14. Đề xuất release gate chống rò dữ liệu dù đã login hợp lệ.

### 32.2. Tự đối chiếu

<details>
<summary>Mở sau khi tự hoàn thành</summary>

**Lỗi trọng tâm:** Token tồn tại bị xem là quyền; server chỉ verify token; client tự quyết định role; ownerId từ body giả mạo; thiếu project/tenant scoping; token lưu không mã hóa; WebView tự thu mật khẩu; callback thiếu state; cache/outbox xuyên account; không bảo vệ export/file.

**Sửa:** OIDC native system browser + PKCE; state/nonce validation; storage theo platform. Backend dùng principal, action, resource, context để quyết định quyền. UI ẩn nút chỉ giúp UX.

**Offline/account:** Dữ liệu local và outbox gắn account/tenant; re-authorize khi sync; không dùng token B cho lệnh A.

**Test:** Token sai, login callback sai, BOLA/IDOR, mass assignment, wrong tenant, 401/403, stale session, notification cũ và offline.

</details>

## 33. Checklist áp dụng

- [ ] Phân biệt identification, AuthN, AuthZ và session management.
- [ ] Không xem token hợp lệ là quyền trên mọi tài nguyên.
- [ ] Native login dùng OAuth/OIDC flow phù hợp, PKCE và browser/session hệ thống.
- [ ] Kiểm tra state, nonce, issuer, audience, redirect và token validation đúng.
- [ ] ID token không bị dùng thay access token cho API.
- [ ] Không nhúng client secret có quyền cao trong app.
- [ ] Backend xác thực rồi phân quyền cho từng action/resource.
- [ ] Role/scope/claim không bị coi là quyền toàn cục.
- [ ] RBAC/ABAC/relationships có policy và tests.
- [ ] Least privilege, default deny, separation of duties.
- [ ] Mọi endpoint list/detail/update/approve/export/attachment có authorization.
- [ ] Không chỉ ẩn nút UI; backend có enforcement.
- [ ] Tenant, owner, project, trạng thái lấy từ nguồn đáng tin.
- [ ] Không có BOLA/IDOR hoặc mass assignment.
- [ ] 401, 403, 404 được phân biệt; không refresh vô hạn.
- [ ] Quyền bị revoked có cơ chế cập nhật theo SLA.
- [ ] Token/secret được bảo vệ bằng Android Keystore/encryption hoặc iOS Keychain.
- [ ] Không log password/token/Authorization header hoặc payload riêng tư.
- [ ] Sinh trắc học không bị nhầm thành authorization backend.
- [ ] Refresh có single-flight, rotation và session scope.
- [ ] Logout có invalidate UI state và xử lý cache/outbox.
- [ ] Response cũ không render sai account/tenant/scene.
- [ ] Dữ liệu offline được phân vùng theo account/tenant.
- [ ] Deep links, notification và widget không tự cấp quyền.
- [ ] Offline sync được re-authorize tại server.
- [ ] Step-up AuthN cho hành động nhạy cảm không thay AuthZ.
- [ ] Có tests token invalid, callback mismatch, 401/403.
- [ ] Có tests cross-tenant, object-level, export/file, mass assignment.
- [ ] Có tests account switch, process death, offline và role revoked.
- [ ] Audit an toàn và release gate cho access control.

## Tài liệu tham khảo chính thức

1. [OAuth 2.0 — RFC 6749](https://www.rfc-editor.org/rfc/rfc6749).
2. [PKCE — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636).
3. [OAuth 2.0 for Native Apps — RFC 8252](https://www.rfc-editor.org/rfc/rfc8252).
4. [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700).
5. [Bearer Token Usage — RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).
6. [OAuth Token Revocation — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009).
7. [OAuth Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662).
8. [JWT — RFC 7519](https://www.rfc-editor.org/rfc/rfc7519).
9. [JWT Best Current Practices — RFC 8725](https://www.rfc-editor.org/rfc/rfc8725).
10. [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html).
11. [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html).
12. [W3C WebAuthn](https://www.w3.org/TR/webauthn-3/).
13. [OWASP API1:2023 BOLA](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/).
14. [OWASP API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/).
15. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
16. [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).
17. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
18. [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html).
19. [Android Credential Manager](https://developer.android.com/identity/sign-in/credential-manager).
20. [Android Keystore](https://developer.android.com/privacy-and-security/keystore).
21. [Android Biometric Authentication](https://developer.android.com/identity/sign-in/biometric-auth).
22. [Android App Links](https://developer.android.com/training/app-links/about).
23. [Apple AuthenticationServices](https://developer.apple.com/documentation/authenticationservices).
24. [Apple LocalAuthentication](https://developer.apple.com/documentation/localauthentication).
25. [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
26. [Apple Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
27. [Apple URLSession](https://developer.apple.com/documentation/foundation/urlsession).
28. [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
29. [PostgreSQL Row-Level Security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

**Ghi nhớ:** **Xác thực danh tính** xác minh ai đưa yêu cầu. **Phân quyền** xác định người đó được thực hiện hành động gì trên tài nguyên nào trong tenant/ngữ cảnh nào. Access token hợp lệ, Face ID, vai trò hiển thị trên app, UUID, URL sâu và cache local không tự tạo quyền. Muốn bảo vệ dữ liệu Android/iOS cần kết hợp **session an toàn, backend authorization, tenant/object scoping và kiểm thử đối kháng liên tục**.
