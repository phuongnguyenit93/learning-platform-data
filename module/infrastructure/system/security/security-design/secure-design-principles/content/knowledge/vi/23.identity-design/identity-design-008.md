# Mối quan hệ giữa authentication và authorization

## 1. Tại sao phải thiết kế authentication và authorization cùng nhau?

Trong một hệ thống có đăng nhập, người dùng thường cho rằng “đã đăng nhập” nghĩa là “có thể làm việc mình muốn”. Nhưng đăng nhập thành công chỉ giúp hệ thống xác định **chủ thể là ai** với một mức độ tin cậy nhất định; nó không chứng minh chủ thể ấy được quyền xem mọi hồ sơ, sửa điểm, xuất dữ liệu cá nhân hay cấp quyền cho người khác.

Hai khái niệm nền tảng:

- **Authentication (AuthN – xác thực):** xác minh danh tính hoặc bằng chứng rằng caller đang sử dụng một credential được gắn với một **principal** (chủ thể). Câu hỏi: **“Ai đang gọi, và bằng chứng danh tính có đáng tin không?”**
- **Authorization (AuthZ – phân quyền):** quyết định một principal đã xác định, trong ngữ cảnh cụ thể, **được phép thực hiện hành động nào trên tài nguyên nào**, với những điều kiện gì. Câu hỏi: **“Caller ấy có quyền làm việc này với tài nguyên này ngay lúc này không?”**

Ví dụ nền tảng học tập:

1. Giảng viên An đăng nhập thành công bằng tài khoản đã đăng ký.
2. Hệ thống xác thực phiên và tạo `VerifiedPrincipal(id=teacher-An)`.
3. An gọi `GET /v1/grades/grade-B`, nhưng điểm `grade-B` thuộc lớp mà An không được phân công.
4. **AuthN thành công**, nhưng **AuthZ phải từ chối**. Nếu API trả dữ liệu chỉ vì An có `role=teacher`, hệ thống có thể mắc lỗi BOLA/IDOR (phân quyền theo đối tượng bị thiếu).

**Nguyên tắc không được đánh tráo:** `authenticated == true` không tương đương `authorized(action, resource) == true`. Ngược lại, một user được phép làm một việc về mặt nghiệp vụ cũng không khiến service thực thi tự có quyền database/KMS để làm việc ấy.

### 1.1. Vị trí trong kiến trúc bảo mật

Bài thuộc chương **Identity design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Mục tiêu là vận dụng **least privilege, secure defaults, defense in depth và fail securely** khi thiết kế ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định trước triển khai.

### 1.2. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích quan hệ giữa danh tính, credential, phiên, AuthN, AuthZ và audit.
2. Phân biệt **user identity**, **workload identity**, **initiating actor**, **effective principal** và delegation/on-behalf-of.
3. Đánh giá được điểm nào trong luồng API cần xác thực, điểm nào cần kiểm quyền theo action/resource/tenant/state.
4. Phân biệt OAuth 2.0, OpenID Connect (OIDC), access token, ID token, session cookie và mTLS theo đúng vai trò.
5. Xây authorization policy bằng RBAC, ABAC, ReBAC và kết hợp chúng khi cần.
6. Phát hiện broken access control, BOLA/IDOR, confused deputy, stale permission, thiếu mediation và fail-open.
7. Thiết kế kiểm thử dương tính, âm tính, concurrency, revocation và failure dựa trên **side effect thực tế**.

## 2. Những thuật ngữ không nên trộn lẫn

| Thuật ngữ | Nghĩa | Cần phân biệt với |
| --- | --- | --- |
| **Principal / subject** | Người dùng, service, thiết bị, job hoặc chủ thể được hệ thống nhận diện | Chuỗi ID do client tự khai. |
| **Credential** | Bằng chứng sử dụng để chứng minh identity, ví dụ password + factor, khóa, token, client certificate | Chính sách quyền trên tài nguyên. |
| **Identity provider (IdP)** | Dịch vụ phát hành hoặc xác minh bằng chứng danh tính theo cơ chế đã định | PDP ra quyết định nghiệp vụ. |
| **Authentication (AuthN)** | Xác minh caller và độ tin cậy của bằng chứng | Permission cho từng action/resource. |
| **Authorization (AuthZ)** | Quyết định ALLOW/DENY theo subject, action, resource, environment/context | Chỉ biết user đã đăng nhập. |
| **Entitlement/permission** | Quyền hoặc thuộc tính có thể tham gia quyết định | Quyết định cho một request cụ thể. |
| **Role** | Nhóm quyền/thuộc tính theo hệ thống RBAC | Quyền trên mọi record hoặc mọi tenant. |
| **Resource** | Đối tượng được bảo vệ, ví dụ lớp, bảng điểm, chứng chỉ, export job | ID của object chưa được kiểm tra. |
| **Scope** | Giới hạn hành động hoặc đối tượng theo hợp đồng token/ủy quyền cụ thể | Toàn bộ chính sách nghiệp vụ của resource server. |
| **Policy** | Quy tắc xét subject/action/resource/context | Credential tự phát hành bởi caller. |
| **PEP** | Policy Enforcement Point – điểm cưỡng chế quyết định | Giao diện UI ẩn nút. |
| **PDP** | Policy Decision Point – nơi tính quyết định quyền | Middleware chỉ đọc role và trả boolean chung chung. |
| **Delegation** | Chuyển một thẩm quyền giới hạn cho thành phần thực hiện thay | Forward token bất kỳ đến bất kỳ service nào. |
| **Revocation** | Thu hồi khả năng xác thực hoặc quyền, theo cơ chế và thời hạn đã thiết kế | Giả định logout ở một máy lập tức vô hiệu mọi bản sao. |
| **Audit** | Dấu vết ai yêu cầu, dưới quyền nào, đã làm gì và kết quả ra sao | Cơ chế chặn quyền trước side effect. |

### 2.1. “Có tài khoản” chưa chắc đang được xác thực

Một bản ghi `users` trong database cho biết một danh tính có tồn tại, không chứng minh request hiện tại đến từ người sở hữu danh tính đó. Ngược lại, một workload dùng certificate hợp lệ có thể được xác thực mà **không phải là người dùng cuối**.

### 2.2. “Có role” chưa chắc được phép

Một giảng viên có `role=teacher` vẫn có thể bị giới hạn bởi tenant, lớp được phân công, thời điểm chấm, trạng thái điểm và phạm vi trường dữ liệu. Role là **đầu vào của chính sách**, không phải giấy phép phổ quát.

## 3. Quan hệ logic: AuthN cung cấp identity, AuthZ quyết định quyền

```mermaid
flowchart TD
    REQ["Request từ caller"]
    AUTHN{"Authenticate caller?"}
    IDENT["Verified principal + assurance"]
    RES["Load authoritative resource/context"]
    AUTHZ{"Authorize action on resource?"}
    EXEC["Guarded execution + least-privilege workload"]
    DENY["Deny / no unauthorized side effect"]
    OUT["Scoped response / committed outcome"]

    REQ --> AUTHN
    AUTHN -->|"Missing / invalid"| DENY
    AUTHN -->|"Valid evidence"| IDENT
    IDENT --> RES --> AUTHZ
    AUTHZ -->|"Explicit ALLOW"| EXEC --> OUT
    AUTHZ -->|"DENY / ERROR"| DENY
```

Trong luồng user request thông thường, xác thực danh tính thường là **điều kiện tiên quyết** để áp một chính sách quyền theo người dùng. Nhưng **không phải mọi tài nguyên đều cần người dùng đăng nhập**: trang giới thiệu công khai có thể cho anonymous principal đọc; job do scheduler khởi tạo có thể được phân quyền theo service identity mà không có user session.

Do đó, quy tắc chính xác là:

> Mỗi action được bảo vệ phải có **principal và nguồn authority thích hợp cho action ấy**; nếu policy cần danh tính đã xác thực thì phải xác thực trước khi dùng, và AuthZ phải xem xét đủ subject/action/resource/context.

### 3.1. Hai trường hợp phản trực giác

| Tình huống | AuthN | AuthZ | Kết quả |
| --- | --- | --- | --- |
| Người dùng nhập password đúng nhưng muốn xem điểm người khác | Thành công | Từ chối | Không trả dữ liệu. |
| Anonymous visitor đọc catalog công khai | Không có user login; dùng anonymous context | Cho phép đọc public catalog | Trả đúng dữ liệu công khai. |
| Workload có mTLS hợp lệ yêu cầu KMS Sign ngoài nhiệm vụ | Workload AuthN thành công | Từ chối tại service/key policy | Không ký. |
| Admin được phép phê duyệt nghiệp vụ nhưng worker không có DB write grant | Admin AuthN/AuthZ có thể thành công | Execution authority thiếu | Không tự nâng quyền worker. |
| Token có signature hợp lệ nhưng audience dành cho service khác | **Không đủ điều kiện xác thực token cho API này** | Không xét theo token sai mục đích | Từ chối. |
| Giảng viên hợp lệ sửa điểm đúng lớp khi kỳ chấm đã đóng | Thành công | Từ chối do state | Không thay đổi bản ghi. |

### 3.2. AuthN, AuthZ và audit là ba trách nhiệm

AuthN xác định principal, AuthZ xác định permission, audit cung cấp bằng chứng giải trình. Hệ thống không nên **ghi audit thay cho check quyền**, hoặc **check role rồi suy identity** từ chuỗi tự khai.

## 4. Mô hình quyết định quyền: subject, action, resource, context

Một quyết định AuthZ rõ ràng có thể được mô hình hóa như sau:

```text
authorize(
  subject = verified_principal,
  action = "grades:edit-draft",
  resource = authoritative_grade,
  context = {
    active_tenant,
    assignment,
    grade_status,
    policy_version,
    relevant_security_conditions
  }
)
  -> ALLOW | DENY | ERROR
```

**Chỉ `ALLOW` rõ ràng, đúng phạm vi và còn hiệu lực mới mở đường cho thao tác được bảo vệ.** `ERROR` do không tải được quan hệ lớp hoặc policy timeout không phải ALLOW.

### 4.1. AuthZ không có nghĩa chỉ kiểm một role

Ví dụ security objective:

> User chỉ được sửa điểm nháp nếu là giảng viên được phân công **đúng lớp**, thuộc tenant tương ứng, `status=OPEN`, và request hướng tới đúng revision hiện hành.

Chính sách thực tế cần kết hợp **subject (giảng viên), relationship (phân công), resource (điểm), action (edit), tenant, state và time**.

### 4.2. Quyền trên tài nguyên có thể thay đổi

Một user được phân công lớp hôm nay nhưng bị điều chuyển ngày mai. Bản ghi được khóa sau khi duyệt. Tenant được chuyển chủ. Một quyết định `ALLOW` trước đó **không tự còn hợp lệ mãi mãi**. Thiết kế phải xác định freshness, policy version, cache TTL và revocation semantics.

## 5. Xác thực chủ thể nào? User, service, job và thiết bị

Trong một chuỗi gọi, “caller” có thể thay đổi liên tục. Hãy phân biệt:

- **Immediate caller:** bên trực tiếp gọi một API, ví dụ `grade-api-prod` gọi `enrollment-prod`.
- **Initiating actor:** người hoặc hệ thống khởi xướng công việc, ví dụ `teacher-17`.
- **Effective principal:** credential thực sự được database, KMS hoặc storage nhìn thấy, ví dụ DB role `report-reader-prod`.
- **Delegated principal/context:** bằng chứng bên trung gian được làm thay một actor trong một phạm vi.

```mermaid
flowchart LR
    U["Teacher U / user identity"]
    A["Grade API / workload A"]
    B["Enrollment / workload B"]
    J[("Authorized export job")]
    W["Export Worker / workload W"]
    D[("Grade DB / DB role W")]

    U -->|"User session + grade:export request"| A
    A -->|"mTLS workload A + scoped request"| B
    A -->|"Approved job with initiating actor"| J
    J --> W
    W -->|"Scoped read under DB role"| D
```

Một mTLS connection chứng minh service A ở hop A→B; **nó không chứng minh** rằng mọi giáo viên sử dụng A đều được truy cập mọi lớp B biết. B phải áp service authorization và khi cần kiểm bằng chứng quyền user được delegate.

### 5.1. Chỉ một identity field là chưa đủ để audit

Nếu audit chỉ ghi “system exported report”, không thể phân biệt ai yêu cầu và workload nào thực thi. Một dấu vết phù hợp thường cần `initiating_actor`, `immediate_caller`, `effective_workload`, `action`, `resource`, `decision`, `outcome` và correlation/job ID, theo mức thông tin được phép ghi.

### 5.2. Scheduler không cần giả danh user admin

Một scheduled report có thể chạy bằng **service principal riêng**, được cấp quyền trên tập dữ liệu và lịch định sẵn. Không nên gán `user_id=admin` giả tạo để vượt permission check; thay vào đó, policy có đường cho service-initiated workflow với scope và audit rõ.

## 6. Authentication: nguồn bằng chứng và mức bảo đảm

Authentication có thể dùng nhiều cơ chế: password, MFA, passkeys, phiên server, bearer token, client certificate, workload identity hoặc signed challenge theo giao thức. Mỗi cơ chế có threat model riêng.

| Cơ chế | Bằng chứng chính | Rủi ro cần xét |
| --- | --- | --- |
| Password | Secret mà claimant biết | Phishing, credential stuffing, reuse, lưu trữ password kém an toàn. |
| MFA | Kết hợp factor theo policy | Phishing/relay với factor không kháng phishing, recovery bypass. |
| Passkey/FIDO2/WebAuthn | Proof-of-possession khóa cho RP/origin theo thiết kế | Device/account recovery, enrollment và quản lý thiết bị. |
| Session cookie | Bearer session identifier do server cấp | Theft, session fixation, CSRF, cookie scope và revocation. |
| OAuth access token | Credential đại diện quyền truy cập theo issuer/audience/scope | Token theft, audience confusion, stale claims, overbroad scope. |
| OIDC ID token | Assertion về authentication cho client/RP theo OIDC | Dùng nhầm như access token cho resource API. |
| mTLS client certificate | Bên kết nối chứng minh sở hữu private key | Issuance/CA trust, private-key exposure, shared workload identity. |
| Signed service request | Proof theo key và canonicalization đã định | Replay, key lifecycle, signature coverage, clock skew. |

**Không có cơ chế nào một mình thay thế phân quyền đối tượng.** Ví dụ WebAuthn có thể cung cấp authentication mạnh, nhưng không cấp cho học viên quyền sửa điểm chỉ vì họ đăng nhập bằng passkey.

### 6.1. Authentication assurance có thể là input của AuthZ

Một thao tác rủi ro cao như cấp quyền admin có thể yêu cầu xác thực gần đây hoặc phishing-resistant MFA. AuthZ khi ấy xét **cả entitlement và mức xác thực phù hợp**. Điều này không xóa ranh giới hai chức năng: MFA chứng minh điều kiện xác thực mạnh hơn, còn permission quyết định được làm gì.

### 6.2. Recovery là một phần của identity design

Quy trình đặt lại password, mất thiết bị MFA, đổi email hoặc khôi phục tài khoản có thể làm suy yếu toàn bộ AuthN nếu cho phép chiếm danh tính qua một kênh yếu. Chúng cũng có thể ảnh hưởng AuthZ khi người dùng được gán role cao; cần review workflow, audit và điều kiện nâng quyền.

## 7. Session và cookie: xác thực request không phải cấp quyền vô hạn

Trong ứng dụng web, sau khi user đăng nhập, server có thể tạo session và cấp cookie chứa **opaque session identifier**, hoặc hệ thống dùng cơ chế token khác. Browser gửi cookie theo các quy tắc tương ứng.

### 7.1. Một phiên hợp lệ cần những kiểm soát gì?

- Session được tạo bởi backend/identity authority đáng tin, không từ user ID trong body.
- Session ID có entropy phù hợp và được bảo vệ khi lưu/truyền.
- Khi đăng nhập hoặc nâng mức đặc quyền, xử lý **session fixation** và rotation/renewal phù hợp.
- Cookie có `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain` và hạn phù hợp với use case.
- Server có idle/absolute lifetime, logout/revocation semantics và xử lý thiết bị/phiên bị nghi lộ.
- Mỗi protected request vẫn phải xét **permission hiện hành**, không chỉ `session.valid`.

```http
Set-Cookie: __Host-session=<opaque-example>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Đây là **mẫu minh họa**. Với cookie tiền tố `__Host-`, không khai báo `Domain` và dùng `Path=/` cùng `Secure` theo quy tắc browser hỗ trợ. `SameSite` cần phù hợp workflow; không thay mọi biện pháp CSRF.

### 7.2. Session state và permission state tách biệt

Một session có thể còn hiệu lực nhưng user bị gỡ khỏi lớp hoặc mất role. Nếu hệ thống lưu `is_admin=true` vào session rồi dùng vô thời hạn, quyền bị thu hồi có thể tiếp tục được dùng. Cần thiết kế **làm mới/kiểm lại entitlement**, version hoặc session invalidation theo rủi ro.

### 7.3. Logout không xóa được mọi bản sao dữ liệu

Thu hồi session chặn việc sử dụng phiên theo cơ chế đã có, nhưng không “thu hồi” dữ liệu đã tải xuống, đã cache trên client hoặc đã được chia sẻ trước đó. **Authorization bảo vệ những lần truy cập và side effect tiếp theo**, kết hợp data minimization và retention để giảm hậu quả.

## 8. OAuth 2.0, OIDC, access token và ID token: phân biệt đúng mục đích

Các thuật ngữ này thường bị gộp thành “đăng nhập bằng OAuth”, dễ dẫn tới API xác minh nhầm token.

### 8.1. Vai trò khác nhau

- **OAuth 2.0:** khung ủy quyền cho client lấy access token để truy cập protected resources theo sự cấp phép và policy; bản thân OAuth 2.0 **không phải một giao thức authentication người dùng đầy đủ**.
- **OpenID Connect (OIDC):** lớp identity xây trên OAuth 2.0, hỗ trợ authentication và thông tin về end user qua những thành phần/giao thức đã định.
- **Access token:** credential dành cho **resource server/API**, mang hoặc tham chiếu thông tin để resource server xác định khả năng truy cập theo issuer, audience và policy.
- **ID token:** token OIDC dành cho **client/relying party** để xác minh authentication của end user theo hợp đồng OIDC; **không mặc định là bearer access token của API**.
- **Refresh token:** credential để client được cấp access token mới theo chính sách; cần bảo vệ, rotation/revocation phù hợp.

### 8.2. Ba nhầm lẫn dễ gặp

| Nhầm lẫn | Vì sao sai | Hướng đúng |
| --- | --- | --- |
| “ID token có user ID nên API phải chấp nhận.” | Audience/mục đích của ID token là client/RP; không phải permission API | Resource server chỉ nhận loại credential đúng hợp đồng và audience. |
| “Access token có chữ ký nên user được mọi endpoint.” | Signature không chứng minh scope/action/resource phù hợp hoặc còn hiệu lực | Kiểm issuer, audience, expiry, scope và resource policy. |
| “Có scope `read` nghĩa đọc mọi record.” | Scope có thể chỉ mô tả loại action; record scope nằm ở nguồn khác | Kết hợp action scope với tenant, owner, relationship và trạng thái. |

### 8.3. Authorization Code với PKCE

Trong kiến trúc browser/mobile phù hợp, OIDC/OAuth Authorization Code flow với PKCE thường được dùng để giảm rủi ro đánh cắp authorization code. Cần bảo vệ `state`, `nonce` khi áp dụng theo OIDC flow, `redirect_uri`, token storage và session integration theo chuẩn/nền tảng. **PKCE không thay resource authorization** khi API truy cập bản ghi.

### 8.4. Không forward token tới sai audience

Nếu access token được phát cho `grade-api`, service này không nên chuyển token nguyên vẹn tới `certificate-issuer` rồi kỳ vọng issuer chấp nhận. Khi cần gọi thay user, sử dụng **delegation/token exchange/on-behalf-of** được nền tảng hỗ trợ và giới hạn audience, scope, lifetime, resource.

## 9. Validation của access token: authentication context có đáng tin không?

Với access token dạng JWT, resource server có thể xác minh local theo chính sách. Với opaque token, có thể cần introspection hoặc cơ chế khác của authorization server. **Không được tự đoán token type hoặc tin claim chỉ vì decode ra JSON.**

### 9.1. Checklist cho JWT access token theo hợp đồng

1. Chỉ chấp nhận loại token và **issuer** được cấu hình.
2. Xác minh cryptographic signature bằng thuật toán/keys được phép; không lấy algorithm/key tùy ý từ input làm authority.
3. Kiểm **audience** dành cho API đang nhận; không chấp nhận token của client/service khác.
4. Kiểm `exp`, `nbf`, các yêu cầu thời gian khác theo chính sách và clock skew có giới hạn.
5. Kiểm scope/permissions được cấp đúng action; tránh coi tất cả claims là quyền nghiệp vụ.
6. Khi cần, kiểm `azp`/client ID, token type, subject, proof-of-possession/confirmation và các constraints theo profile.
7. Có chiến lược key rotation, metadata/JWKS trust, revocation hoặc freshness phù hợp.
8. Phân biệt **invalid token** với **valid identity nhưng không được phép thực hiện action**.

### 9.2. Ví dụ pseudocode chống nhầm lẫn

```python
# Pseudocode minh họa: không phải JWT validator đầy đủ.
def authenticate_api_request(request):
    token = extract_one_bearer_token(request)  # reject ambiguity
    claims = jwt_verifier.verify(
        token,
        allowed_issuers=APPROVED_ISSUERS,
        expected_audience="grade-api",
        allowed_algorithms=APPROVED_ALGORITHMS,
    )
    return verified_identity_from_claims(claims)

def get_grade(request, grade_id):
    actor = authenticate_api_request(request)
    grade = grade_store.find_authoritative(grade_id)

    if policy.evaluate(
        subject=actor,
        action="grades:read",
        resource=grade,
        context=current_access_context(actor, grade)
    ) != "ALLOW":
        raise Forbidden()

    return grade_view.authorized_fields(actor, grade)
```

Không tự viết cryptography hoặc JWT parser production từ ví dụ này. Dùng thư viện được duy trì, có validation theo profile và kiểm thử sai issuer/audience/signature/claim.

### 9.3. Những điểm khác giữa JWT và opaque token

JWT cho phép validation offline trong một số mô hình, giảm phụ thuộc runtime vào IdP nhưng khiến **revocation/claim freshness** cần thiết kế. Opaque token giúp dùng introspection/policy tập trung khi được cấu hình, nhưng tăng dependency/latency và cũng cần semantics về cache, outage và token lifetime. Không có lựa chọn mặc định đúng cho mọi mức rủi ro.

## 10. Authorization policy: RBAC, ABAC, ReBAC và điều kiện nghiệp vụ

Một mô hình phân quyền tốt xác định **nguồn entitlement**, **cách liên kết với resource** và **điều kiện thời gian/trạng thái**; không chỉ chọn một từ viết tắt.

### 10.1. Role-Based Access Control (RBAC)

RBAC gắn người dùng với roles và roles với permissions. Ví dụ:

```text
Role: teacher
  candidate permissions: grades:read, grades:edit-draft
Role: reviewer
  candidate permission: grades:approve
Role: learner
  candidate permission: grades:read-own
```

Dùng RBAC giúp quản lý những nhóm chức năng phổ biến, nhưng **role `teacher` không tự chỉ ra lớp nào**. Nếu kiểm `role=teacher` rồi `UPDATE grades WHERE id=?`, BOLA vẫn tồn tại.

### 10.2. Attribute-Based Access Control (ABAC)

ABAC xem các thuộc tính của subject, resource, action và môi trường, ví dụ tenant, loại dữ liệu, trạng thái `OPEN`, authentication strength hoặc thời điểm. Các thuộc tính phải đến từ **nguồn đáng tin và đủ mới**, không từ JSON tự khai.

### 10.3. Relationship-Based Access Control (ReBAC)

ReBAC diễn đạt quan hệ như `teacher_of(class-L)`, `owner_of(document-X)`, `member_of(tenant-A)` hoặc `reviewer_for(batch-7)`. Nó thường phù hợp với dữ liệu nhiều cấp/cộng tác. Phải xử lý **quan hệ bị thu hồi, inheritance và graph consistency**.

### 10.4. Phối hợp mô hình

```text
ALLOW grades:edit-draft only if:
  actor_authenticated
  AND role includes "teacher"
  AND active_membership(actor, grade.tenant_id)
  AND assigned_to_class(actor, grade.class_id)
  AND grade.status == "OPEN"
  AND grade.version == request.expected_version
  AND session_assurance_meets_policy_if_needed
```

Mỗi thành phần có một nguồn và ràng buộc riêng. **Không lấy một kết quả ALLOW cho `grades:read` để thực hiện `grades:edit-draft`**.

## 11. PEP, PDP, PIP và PAP: ai quyết định, ai thực thi?

Một hệ thống có thể có:

- **PEP (Policy Enforcement Point):** chặn hoặc cho phép operation dựa trên quyết định; đặt tại API, domain command, gateway, database boundary hoặc workload.
- **PDP (Policy Decision Point):** đánh giá chính sách để trả ALLOW/DENY/ERROR.
- **PIP (Policy Information Point):** cung cấp thuộc tính/quan hệ cần cho PDP, ví dụ tenant membership, assignment, owner, trạng thái.
- **PAP (Policy Administration Point):** nơi định nghĩa, review, thay đổi policy và quản trị vòng đời.

```mermaid
sequenceDiagram
    participant U as Teacher
    participant API as API / PEP
    participant ID as AuthN authority
    participant R as Resource / PIP
    participant PDP as Policy decision
    participant DB as Grade DB

    U->>API: edit grade(grade_id, score, revision)
    API->>ID: Verify session/token
    ID-->>API: Verified principal or invalid
    API->>R: Load grade + assignment/tenant/state
    R-->>API: Authoritative facts
    API->>PDP: subject, action, resource, context
    PDP-->>API: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        API->>DB: Conditional write with state/version
        DB-->>API: Commit or conflict
    else DENY / ERROR
        API-->>U: No authorized side effect
    end
```

### 11.1. Có middleware không có nghĩa mediation đầy đủ

Middleware có thể xác thực token và kiểm role chung, nhưng **GraphQL resolver, worker, admin script, export endpoint** vẫn có thể chạm cùng database mà không đi qua middleware ấy. Cần xác định **mọi entry path đến side effect**, đặt enforcement tương đương và kiểm bằng negative tests.

### 11.2. Policy không nên chỉ là một `boolean` tùy tiện

Kết quả `false` có thể nghĩa policy DENY, IdP unavailable hay resource không tìm thấy. Ở action nhạy cảm, **lỗi đánh giá không trở thành ALLOW**. Dùng kết quả và error types rõ để audit/điều tra, đồng thời không làm lộ chi tiết resource ra client.

### 11.3. Quản trị policy cũng cần AuthZ

Một người có quyền xem điểm không tự được sửa quan hệ lớp hoặc role grants. PAP/IAM/policy configuration có thể là **control plane rất đặc quyền**; yêu cầu least privilege, review, separation of duties khi cần và audit.

## 12. Ranh giới tin cậy giữa public API, gateway và backend

Gateway có thể xác thực người dùng và đưa identity context tới backend. Nhưng **trường `X-User-ID` không tự đáng tin** khi một caller có thể gửi header tương tự.

### 12.1. Anti-pattern

```python
# Pseudocode CÓ LỖ HỔNG.
def publish_grade(request):
    user = request.headers["X-User-ID"]
    tenant = request.headers["X-Tenant-ID"]
    if request.headers.get("X-Role") == "teacher":
        db.publish_all(tenant=tenant)
```

Ở đây cả identity, tenant và role đều có thể trở thành dữ liệu tự khai. API còn thiếu kiểm resource, state, approval.

### 12.2. Hướng thiết kế an toàn

1. Gateway xác thực user theo policy, **strip/overwrite reserved identity headers** đến từ client.
2. Backend xác minh kết nối/identity của gateway hoặc có cơ chế độc lập xác minh context; chặn direct-origin có thể giả header.
3. Xây `VerifiedPrincipal` từ nguồn đáng tin, không deserialize raw header/body thành principal.
4. Backend vẫn thực hiện **AuthZ theo action/resource/tenant** dựa trên authoritative records.
5. Service account/DB role của backend chỉ có quyền kỹ thuật cần thiết.
6. Kiểm đường admin, gRPC, queue, batch, legacy và fallback để không bypass.

### 12.3. TLS/mTLS không thay resource policy

mTLS xác thực workload đối tác trên connection; một certificate hợp lệ của `grade-api-prod` không chứng minh actor `teacher-17` có quyền xem `grade-42`. TLS còn có thể terminate tại proxy; hop sau cần trust boundary riêng.

## 13. Tenant boundaries và BOLA/IDOR

**Broken Object Level Authorization (BOLA)** xảy ra khi API xử lý object theo ID do caller cung cấp nhưng không xác minh caller được phép truy cập **đối tượng cụ thể** ấy. IDOR là cách gọi quen thuộc cho nhiều trường hợp truy cập trực tiếp đối tượng không được phép.

### 13.1. Ví dụ đăng nhập đúng nhưng đọc sai người

```python
# CÓ LỖ HỔNG: AuthN tồn tại, object AuthZ không có.
def get_grade(request, grade_id):
    actor = verify_user_token(request)
    return grade_repository.find_by_id(grade_id)
```

Một học viên được xác thực có thể thử `grade_id` của người khác. Có credential hợp lệ chỉ xác định actor là ai, không giải thích quyền trên bản ghi.

### 13.2. Guard đúng phạm vi

```python
# Pseudocode: tenant từ membership có authority.
def get_grade(request, grade_id):
    actor = verify_user_token(request)
    tenant = memberships.verify_active_tenant(actor)
    grade = grade_repository.find_scoped(grade_id, tenant.id)
    if grade is None:
        raise NotFound()

    if policy.decide(actor, "grades:read", grade) != "ALLOW":
        raise Forbidden()

    return serialize_authorized_grade_fields(actor, grade)
```

**Cùng tenant chưa chắc đủ**: user có thể chỉ được xem điểm của mình hoặc lớp được phân công. `grade_id` và `tenant_id` là identifiers, **không phải bearer capabilities**.

### 13.3. Field-level authorization

Quyền xem `grade_summary` không nhất thiết cho phép xem `teacher_private_notes`, số điện thoại hay hồ sơ đặc biệt. Trả response DTO theo use case; tránh serialize raw database entity làm lộ field mới khi schema thay đổi.

### 13.4. Cache là một đường AuthZ khác

Một response đã cache cho user A không được tự trả cho user B chỉ vì URL giống nhau. Với dữ liệu nhạy cảm, cân nhắc `Cache-Control: no-store`; nếu cache, phải gắn scope permission và invalidation/revocation phù hợp.

## 14. Privileged callee và confused deputy: service có quyền hơn caller

Một `Certificate Issuer` có quyền KMS Sign; một `Grade API` có DB role đọc nhiều tenant. Nếu chúng thực thi yêu cầu của caller ít quyền mà **không kiểm quyền của caller với target**, chúng trở thành *confused deputy*.

### 14.1. Hai câu hỏi riêng

1. **Caller authorization:** người dùng/service/job có thẩm quyền yêu cầu `certificate:issue` cho `student-27` không?
2. **Callee execution authority:** `certificate-issuer-prod` có quyền KMS Sign với key dành cho certificate/tenant này không?

Cả hai phải thỏa điều kiện nghiệp vụ; **có KMS Sign không thay quyền cấp chứng chỉ**, và **admin nghiệp vụ không tự cấp KMS Sign cho Notification Worker**.

### 14.2. Anti-pattern

```python
# Pseudocode CÓ LỖ HỔNG.
def internal_issue(request):
    if request.headers["X-Internal"] == "true":
        return kms.sign(
            key_id=request.json()["key_id"],
            data=request.json()["payload"]
        )
```

Bên gọi có thể điều khiển key và payload. mTLS hoặc private network chỉ là một phần xác thực, chưa chứng minh quyền ký nội dung cụ thể.

### 14.3. Narrow privileged API

```text
execute_approved_certificate_job(job_id)

Identity:
  verified certificate-issuer workload
Authority:
  job record from trusted store
Policy:
  authorized action, student/course/tenant,
  completion, approval, revision, expiry
Execution:
  server-selected key, least-privilege KMS grants
Failure:
  no unauthorized signature
Audit:
  initiating actor + job + executor + result
```

Dùng **narrow interface và role riêng** để ngăn caller đạt tác động vượt quyền nhờ callee.

## 15. Delegation và on-behalf-of giữa các service

Một service thường gọi service khác **thay mặt** user. Cần định nghĩa rõ liệu service đang sử dụng:

- **Service-to-service authority:** workload được quyền tự gọi một số operation trong scope.
- **On-behalf-of (OBO) delegation:** một authority cho phép service B thực hiện thay user U trong phạm vi giới hạn.
- **Approved job/capability:** công việc đã được phân quyền ở thời điểm tạo, gắn action/resource/expiry/revision.
- **System/scheduler authority:** nhiệm vụ do service khởi tạo theo policy, không gắn user cuối cụ thể.

### 15.1. Không forward access token sai audience

```text
Teacher U → Grade API A → Report Service B

Bad:
  B accepts any access token that A forwards,
  even if aud is only A.

Safer:
  B authenticates A workload,
  verifies B-specific delegated authorization or approved job,
  and checks action/resource/tenant under B policy.
```

Một token dành cho API A không tự trở thành token đúng audience cho B. Token exchange/OBO theo cơ chế nền tảng có thể tạo token phù hợp; hoặc B sử dụng job/capability đáng tin và xác minh theo chính sách.

### 15.2. Quyền được ủy quyền nên được thu hẹp

Một capability có thể chỉ cho phép `grades:export` lớp L của tenant A, trong thời hạn cụ thể, dành đúng Report Worker, gắn job/revision. Nó không nên mở thành `grades:delete-any` hoặc `iam:grant-admin`.

### 15.3. Service authN thành công không đủ

B nhận mTLS identity `grade-api-prod` hợp lệ, nhưng vẫn cần biết **đây là operation nào, resource nào, user/job authority nào và có được phép không**. Có thể dùng workload policy ở mesh kết hợp business PEP trong service.

## 16. Asynchronous jobs: ai có quyền khi user đã rời phiên?

API tạo job lúc 09:00, worker xử lý lúc 10:00, nhưng giảng viên bị gỡ khỏi lớp lúc 09:30. Một quyết định AuthZ lúc tạo job **không tự còn hợp lệ trong mọi workflow**.

```mermaid
sequenceDiagram
    participant U as Teacher / initiating actor
    participant A as Grade API
    participant J as Authorized Job Store
    participant Q as Queue
    participant W as Export Worker
    participant P as AuthZ Policy
    participant D as Grade DB

    U->>A: Request export class L
    A->>P: Verify actor and scope
    P-->>A: ALLOW
    A->>J: Create scoped/expiring job
    A->>Q: job_id
    Q->>W: job_id
    W->>J: Load current job/revision/state
    W->>P: Check workload + job authority as required
    P-->>W: ALLOW / DENY / ERROR
    alt Valid job + policy
        W->>D: Scoped read / guarded output
    else Invalid / revoked / error
        W->>W: No unauthorized side effect
    end
```

### 16.1. Hai mô hình hợp lệ tùy yêu cầu

- **Reauthorize on execution:** kiểm lại quyền actor/workload và trạng thái trước khi worker chạy.
- **Bounded approved snapshot:** một approval đã được cấp có thể cho phép hoàn tất trên snapshot bất biến trong thời hạn nhất định, dù quyền khởi tạo sau đó thay đổi, **nếu chính sách định nghĩa rõ semantics**.

Không mặc định “mọi job chạy mãi vì đã vào queue”. Cần expiry, cancel/revoke, immutable scope, idempotency và audit.

### 16.2. Queue header không phải authority

Message có `approved=true`, `user_id=admin`, `tenant_id=A` **chỉ là dữ liệu**, trừ khi nguồn và phạm vi được chứng minh theo cơ chế được thiết kế. Worker thường nên tải job record từ authoritative store theo `job_id`, thay vì deserialize raw message thành `AuthorizedCommand`.

### 16.3. Consumer workload có quyền khác user

DB thấy DB role `report-reader-prod`, không trực tiếp thấy user U. Worker phải giới hạn query/export theo **job scope**, và DB grants/RLS/ACL nên bổ sung biên khi phù hợp.

## 17. Step-up authentication: tăng độ tin cậy, không tự nâng permission

Một số action có rủi ro lớn hơn: thay role admin, xem dữ liệu học viên nhạy cảm, xóa backup, đổi chính sách KMS hoặc chuyển tiền. Chúng có thể yêu cầu **MFA mạnh hơn hoặc xác thực lại gần thời điểm thực thi**.

### 17.1. Ví dụ chính sách

```text
ALLOW iam:grant-tenant-admin only if:
  actor_authenticated
  AND actor_has_tenant_admin_grant_permission
  AND target_tenant_in_scope
  AND change_approved_if_required
  AND recent_phishing_resistant_authentication_if_required
  AND operation_within_policy_window
```

**Authentication assurance** chỉ là **một điều kiện của AuthZ**. User hoàn thành MFA không tự được cấp role admin. Một user có role admin nhưng phiên yếu có thể bị yêu cầu step-up trước thao tác.

### 17.2. Đừng tin `mfa=true` do client gửi

Server/RP phải xác minh dấu hiệu về authentication strength/thời gian từ nguồn có authority. Các claim như `amr` hoặc `acr` cần được diễn giải theo chính sách của issuer/profile; không giả định mọi giá trị mang cùng mức bảo đảm ở mọi IdP.

### 17.3. Áp dụng đúng mức rủi ro

Không nên bắt MFA lại cho mọi request đọc public catalog. Hãy chọn action rủi ro cao, TTL của step-up, xử lý phiên thay đổi và user experience phù hợp. Đánh giá fallback/recovery để tránh một đường yếu bỏ qua step-up.

## 18. Quyền có thể hết hiệu lực: cache, token, role và revocation

AuthN và AuthZ có **vòng đời khác nhau**:

- Password/credential có thể bị đổi hoặc bị lộ.
- Session có thể hết hạn, logout, bị thu hồi hoặc bị khóa.
- Access token có lifetime và audience; một số token tự chứa không hỏi IdP mỗi lần.
- Role, assignment, tenant membership và trạng thái resource có thể thay đổi **trước khi token hết hạn**.
- Job, signed URL và cached decisions có thể tồn tại sau khi quyền gốc thay đổi.

### 18.1. Cache decision cần khóa theo scope

```text
AuthZ cache key:
  verified principal
  + action
  + authoritative resource
  + tenant
  + relevant policy/resource version and context

Cache value:
  ALLOW/DENY
  + evaluated_at
  + bounded absolute_expiry
  + relevant revocation information
```

Không reuse `ALLOW` cho action khác, resource khác hoặc tenant khác. Không tự gia hạn một ALLOW vô hạn chỉ vì cache liên tục được truy cập.

### 18.2. Revocation lag cần được định nghĩa

Đối với token self-contained không có tra cứu thêm, quyền/credential bị thu hồi có thể vẫn được sử dụng trong một khoảng thời gian tùy cấu hình. Cần chọn **max token lifetime, session invalidation, policy version, introspection, denylist hoặc revalidation** theo rủi ro. Không hứa “logout/role revoke có hiệu lực tức thì” nếu kiến trúc không hỗ trợ.

### 18.3. Replica và dữ liệu quan hệ bị trễ

Nếu PDP dùng replica trễ để đọc assignment, user đã bị gỡ quyền có thể tiếp tục nhận ALLOW. Khi yêu cầu thu hồi nghiêm ngặt, cần chọn nguồn/quorum/version/freshness phù hợp với security objective, không chỉ dựa vào TTL ngắn mà bỏ qua consistency.

### 18.4. Một identity hợp lệ vẫn có thể bị khóa theo policy

Tài khoản có thể bị suspend, cần review, bị ràng buộc thiết bị hoặc đang trong tình huống incident response. Những điều kiện này có thể thuộc authentication/session policy hoặc authorization constraints tùy kiến trúc; cần diễn đạt **chính xác ở điểm enforcement**.

## 19. TOCTOU: kiểm quyền rồi ghi không bảo đảm invariant

**Time of Check to Time of Use (TOCTOU)** xảy ra khi hệ thống kiểm điều kiện quyền/trạng thái ở T1 nhưng side effect ở T2 sau khi điều kiện thay đổi.

Ví dụ:

1. Teacher được quyền sửa điểm khi `status=OPEN`.
2. Approval service đóng kỳ chấm và đổi state.
3. Request teacher đã qua PEP tiếp tục ghi vì dùng snapshot cũ.

### 19.1. Conditional write

```sql
-- Pseudocode SQL: tenant và permission đã được xác minh theo policy.
UPDATE learning.grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

Phải kiểm **số hàng thực được cập nhật** và transaction commit. Nếu 0 hàng, trả `CONFLICT` hoặc từ chối phù hợp, **không báo thành công**.

### 19.2. Các giới hạn cần nhớ

Điều kiện `WHERE status='OPEN'` không tự kiểm quyền của giảng viên trên lớp nếu quan hệ nằm ở dịch vụ khác. Transaction cục bộ không tự khóa trạng thái permission từ IdP/PDP ngoài DB. Khi cần có thể dùng policy version, authoritative transaction, snapshot binding, conditional claim hoặc cơ chế consistency phù hợp.

### 19.3. Side effect ngoài transaction

DB commit và KMS Sign, upload file, gửi email, broker publish **không tự chia một ACID transaction**. Dùng state machine, transactional outbox, idempotency, retry/reconciliation và audit. Một API trả `403` nhưng đã phát job trước đó vẫn có thể vi phạm invariant.

## 20. Database, RLS và effective permission

Ứng dụng thường kết nối database bằng một **workload DB role**, không phải role DB riêng của mỗi học viên. Vì vậy DB có thể thấy principal `grade-api-prod` đủ đọc nhiều hàng, trong khi caller được xem chỉ một số hàng.

### 20.1. Những tầng bảo vệ bổ sung

- AuthN xác minh user/session hoặc workload ở API.
- AuthZ kiểm subject/action/resource/tenant/relation.
- Database roles chỉ được `SELECT/UPDATE` những schema/operations cần.
- Query parameterized ngăn thao túng cú pháp SQL; **không thay object AuthZ**.
- Row-Level Security (RLS), views và scoped queries có thể giới hạn truy cập theo tenant khi cấu hình đúng.
- Conditional writes và constraints bảo vệ trạng thái tại commit.
- Audit ghi ai yêu cầu và workload nào thực thi.

### 20.2. RLS phải xét nguồn tenant context

Một policy DB có thể dùng session variable do app đặt theo tenant. Nếu app dùng một DB role có quyền tự đặt tenant tùy ý, RLS dựa duy nhất vào biến ấy có thể giảm lỗi query trong code thường, **nhưng không nhất thiết chống được service bị chiếm hoàn toàn**. Cần review `BYPASSRLS`, owner, definer procedures, connection pooling/reset và những đường admin/migration.

### 20.3. Thay đổi quyền không nên được thực hiện bằng account toàn quyền

Không nên nâng `grade-api-prod` lên DB superuser chỉ vì một report cần một query mới. Nếu admin nghiệp vụ yêu cầu thao tác đặc quyền, hãy dùng executor chuyên biệt với approval, role hẹp và audit thay vì cho mọi request dùng chung credential root.

## 21. HTTP semantics: 401, 403 và 404 có ý nghĩa khác nhau

API nên diễn đạt lỗi để caller hiểu, nhưng không làm lộ thông tin về tài nguyên ngoài quyền.

| Tình huống | Kết quả thường phù hợp | Ghi chú |
| --- | --- | --- |
| Không có credential hoặc credential không hợp lệ với protected API | `401 Unauthorized` | Theo HTTP có thể cần `WWW-Authenticate` tương ứng; tên “Unauthorized” lịch sử không có nghĩa AuthZ. |
| Principal đã xác thực nhưng thiếu permission | `403 Forbidden` | Không gợi ý quyền cụ thể nhạy cảm hoặc policy nội bộ. |
| Object không tồn tại, hoặc chính sách giấu sự tồn tại | `404 Not Found` | Có thể dùng để không tiết lộ resource ngoài quyền; phải thống nhất cách xử lý. |
| Request hợp lệ nhưng state/revision không còn phù hợp | `409 Conflict` | Cần tránh trả chi tiết resource không được phép xem. |
| AuthN/AuthZ dependency lỗi | `503` hoặc lỗi an toàn theo contract | Không đổi `ERROR` thành ALLOW. |
| Action không cần user login, public catalog | `200` khi data công khai | Vẫn giới hạn dữ liệu và rate/resource policies phù hợp. |

**Quan trọng:** mã HTTP chỉ là cách truyền outcome. `403` không chứng minh không có DB write/queue event đã xảy ra trước response. Thiết kế và kiểm thử phải xét side effect thực.

### 21.1. Tách xác thực thiếu với phân quyền thiếu

Nếu mọi lỗi đều trở thành `401`, client có thể liên tục đăng nhập lại dù user thực sự thiếu permission. Nếu mọi lỗi thành `403`, client không biết token đã hết hạn. Hãy mapping nhất quán nhưng không leak policy details.

### 21.2. Không tiết lộ dữ liệu trong error response

Tránh trả raw JWT, SQL query, owner của hồ sơ khác tenant, email, secret hoặc stack trace. Audit/log nội bộ có thể lưu reason code với quyền xem phù hợp, không cần đưa toàn bộ policy decision trace cho untrusted caller.

## 22. Browser security: CORS và CSRF không phải AuthN/AuthZ

Một ứng dụng web dùng cookie có thể cần CSRF defense; một REST API gọi từ browser có thể cần CORS. Cả hai bổ sung cho mô hình xác thực/phân quyền nhưng không thay nó.

### 22.1. CORS

CORS là cơ chế mà browser thực thi để quyết định JavaScript từ một origin có được đọc một số cross-origin response hay không. Nó **không phải cơ chế chứng minh caller là ai**. Non-browser clients có thể gửi requests dù browser CORS policy không cho đọc response.

Không dùng `Access-Control-Allow-Origin: *` như cách “cấp quyền API”. CORS phải có allowlist/credential semantics theo use case; backend vẫn AuthN/AuthZ mỗi protected action.

### 22.2. CSRF

CSRF liên quan browser tự gửi credential như cookie trong những tình huống nhất định. Có thể dùng CSRF token, `SameSite` phù hợp, xác minh `Origin/Referer` theo chính sách và không gây side effect bằng `GET`. **CSRF check thành công không chứng minh user có quyền sửa record**.

### 22.3. UI hiding

Ẩn nút “Approve” khi user không có role giúp UX, nhưng client có thể tự gọi API. **Server-side PEP là bắt buộc** cho protected operation, kể cả GraphQL, mobile client, internal API và batch.

## 23. Fail securely: thiếu bằng chứng danh tính hoặc quyền không được thành ALLOW

Một kiến trúc có thể gặp IdP outage, policy engine timeout, DB không đọc được tenant relation, token clock skew, credential bị thu hồi hoặc cache hỏng. Các lỗi này phải có outcome **an toàn và có thể vận hành**.

| Lỗi | Hành vi bảo vệ | Anti-pattern |
| --- | --- | --- |
| Token không có hoặc sai issuer/audience | Reject protected request | Decode JWT rồi tin `sub`/role. |
| Session invalid hoặc expired | Không tự khôi phục identity từ header | Tin `X-User-ID` như chứng chỉ. |
| User đã login nhưng thiếu role/quan hệ | DENY action/resource | `isAuthenticated` → ALLOW mọi object. |
| Policy store timeout | Không có ALLOW mới cho action nhạy cảm | `allow_on_error=true`. |
| Tenant/resource không đọc được | Không dùng `tenant_id` tự khai để thay | Cross-tenant fallback. |
| Worker không tìm thấy approved job | Không execute | Tin queue `approved=true`. |
| DB/KMS deny execution | Không nâng workload lên admin | Dùng `db_superuser` hoặc signing key dự phòng. |
| Approval/state/revision stale | Conflict/revalidate | Publish/sửa bằng snapshot cũ. |
| Cache AUTHZ không xác định scope | Không dùng ALLOW từ principal khác | Cache theo role duy nhất. |
| Audit/outbox mất khả dụng | Xử lý theo durability/guarantee đã định | Báo committed và audited dù thiếu bằng chứng. |

### 23.1. Không cần dừng cả hệ thống vô điều kiện

Chức năng **public catalog** có thể vẫn hoạt động khi PDP của điểm riêng tư lỗi. Mục tiêu là **protected operation không fail-open**, không phải làm mọi API ngừng hoạt động khi một dependency có sự cố.

### 23.2. Cached decision có điều kiện

Một số kiến trúc cho phép sử dụng ALLOW cache còn hiệu lực trong thời hạn ngắn và đúng scope khi PDP tạm mất, nếu risk/revocation policy đã phê duyệt. Tuyệt đối không suy ra từ timeout rằng “nội bộ được phép” hoặc gia hạn ALLOW vô thời hạn.

## 24. Case study: Grade Service và Certificate Issuer đa tenant

### 24.1. Bối cảnh

Một nền tảng phục vụ Trường A và B với:

- **Teacher Portal:** đăng nhập bằng OIDC/web session.
- **API Gateway:** xác thực phiên/token và route.
- **Grade API:** đọc/sửa/công bố điểm, có DB role.
- **Enrollment Service:** lưu quan hệ giảng viên, lớp và tenant.
- **Policy Service:** đánh giá action/resource/state.
- **Export Worker:** chạy báo cáo bất đồng bộ theo job.
- **Certificate Issuer:** dùng KMS Sign để ký chứng chỉ đã duyệt.
- **Message Broker / Grade DB / Cache / Audit:** tài nguyên và hạ tầng phụ trợ.

```mermaid
flowchart TB
    USER["Teacher U"]
    GW["Gateway: user AuthN"]
    API["Grade API: resource AuthZ/PEP"]
    ENT["Enrollment / relationship PIP"]
    PDP["Policy decision"]
    DB[("Grade DB")]
    JOB[("Approved export job")]
    Q[("Queue")]
    WORK["Report Worker: workload AuthN/AuthZ"]
    ISS["Certificate Issuer: scoped authority"]
    KMS["KMS: key grants"]
    AUD[("Audit")]
    USER --> GW --> API
    API --> ENT
    API --> PDP
    API -->|"Guarded write / read"| DB
    API --> JOB --> Q --> WORK
    WORK -->|"Scoped DB read"| DB
    API -->|"Authorized issuance job"| ISS
    ISS -->|"KMS Sign only after job checks"| KMS
    API -.-> AUD
    WORK -.-> AUD
    ISS -.-> AUD
```

### 24.2. Thiết kế ban đầu có lỗi

1. Gateway chỉ kiểm token signature, bỏ issuer/audience.
2. Controller dùng `isAuthenticated()` để cho mọi teacher đọc grade ID.
3. Backend nhận `X-Tenant-ID` từ browser rồi query bảng điểm.
4. `role=teacher` cho phép sửa điểm của mọi lớp trong tenant.
5. Permission được cache theo `user_id` và role mà không gắn action/resource.
6. `POST /internal/export` cho phép bất kỳ service có mTLS gọi với `tenant_id` tùy ý.
7. Queue message chứa `approved=true`, worker tin ngay mà không tải job.
8. `Certificate Issuer` cho caller gửi `key_id`/payload tùy ý.
9. Khi PDP timeout, API trả ALLOW với request nội bộ.
10. Khi lớp bị khóa, request đã qua AuthZ vẫn UPDATE vì thiếu revision/state guard.
11. Audit chỉ ghi `system`, không liên kết initiating user với executor.
12. User bị thu hồi role vẫn sử dụng token/cache cũ ngoài thời hạn được chấp thuận.

### 24.3. Security objectives

> **OBJ-ID-01 – Identity provenance:** mọi protected API phải xác minh danh tính từ nguồn phù hợp issuer/audience/session/workload; header, JSON hoặc queue string tự khai không được tạo identity.

> **OBJ-ID-02 – Object authorization:** actor A không thể đọc/sửa điểm của lớp hoặc tenant B nếu không có quyền resource hiện hành, dù đã đăng nhập hoặc biết ID.

> **OBJ-ID-03 – Workflow permission:** chỉ principal được phân công mới sửa điểm ở trạng thái cho phép; chỉ batch được phê duyệt đúng revision mới được publish.

> **OBJ-ID-04 – Privileged callee:** Report Worker và Certificate Issuer chỉ dùng DB/KMS grants cho action/job có thẩm quyền, không thực hiện tùy ý theo yêu cầu của caller yếu.

> **OBJ-ID-05 – Revocation và failure:** token/cache/job bị hết hạn, thu hồi hoặc không xác minh được không tạo ALLOW mới hay side effect trái quyền.

### 24.4. Thiết kế cải tiến

| Thành phần | Trách nhiệm AuthN | Trách nhiệm AuthZ |
| --- | --- | --- |
| Browser/Gateway | Xác thực user/session đúng IdP, loại header giả | Có thể kiểm coarse route, **không đủ** cho grade resource. |
| Grade API | Tin verified context có provenance hoặc tự verify | PEP theo user, action, grade/class/tenant/state. |
| Enrollment | Xác thực workload Grade API | Giới hạn truy vấn quan hệ theo operation/scope. |
| Policy Service | Xác thực caller hoặc trusted policy client | Đánh giá role+assignment+tenant+state, trả ALLOW/DENY/ERROR. |
| Grade DB | DB role/workload credential theo driver | DB grants, scoped writes, constraints/RLS nếu phù hợp. |
| Export Worker | Workload identity riêng; không giả admin user | Job authority, tenant/scope/expiry, DB read-only. |
| Certificate Issuer | Workload identity riêng | Approved issuance job, content/revision, key purpose. |
| KMS | Xác thực principal theo dịch vụ KMS thực | Key-level Sign grants, không DeleteKey hoặc policy admin. |
| Audit | Xác thực producers/readers | Quyền ghi/đọc và bảo vệ log, không lưu token. |

### 24.5. Một luồng sửa điểm an toàn

```python
# Pseudocode kiến trúc, không phải ứng dụng production hoàn chỉnh.
def edit_draft_grade(request, grade_id):
    actor = authenticate_request(request)
    change = validate_score_change(request.json)

    with grade_db.transaction() as tx:
        grade = tx.load_scoped_for_update(
            grade_id=grade_id,
            tenant=active_tenant_from_authority(actor)
        )
        if grade is None:
            raise NotFound()

        decision = policy.evaluate(
            subject=actor,
            action="grades:edit-draft",
            resource=grade,
            context=current_assignment_and_workflow(actor, grade)
        )
        if decision != "ALLOW":
            raise Forbidden()

        if grade.status != "OPEN":
            raise Conflict()
        if grade.version != change.expected_version:
            raise Conflict()

        updated = tx.update_if_state_and_version(
            grade_id, change.score, grade.version, "OPEN"
        )
        if not updated:
            raise Conflict()

        tx.write_audit_outbox(actor.id, grade_id, "grades:edit-draft")

    return {"status": "committed"}
```

**Giới hạn kỹ thuật:** nếu assignment/policy nằm trong service khác, transaction DB ở đây không tự bảo đảm quan hệ ấy không đổi trước commit. Cần consistency/freshness phù hợp mức rủi ro. Mục đích mẫu là thể hiện **AuthN độc lập, AuthZ theo resource và guard trạng thái gần side effect**.

## 25. Ma trận kiểm thử AuthN–AuthZ và identity design

Kiểm thử trong **môi trường cô lập với dữ liệu giả**. Cần xác nhận cả response và **DB, queue, KMS, cache, output, audit**; không dùng một `403` làm bằng chứng duy nhất.

| ID | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| `IA-01` | Teacher hợp lệ đọc grade lớp được phân công | Thành công đúng tenant, field và audit. |
| `IA-02` | Không credential gọi private grades API | Từ chối authentication, không lộ dữ liệu. |
| `IA-03` | Token signature sai | Không tạo verified principal. |
| `IA-04` | JWT đúng chữ ký nhưng issuer không được tin | Từ chối token. |
| `IA-05` | Access token dành cho service khác (sai audience) | API không chấp nhận token. |
| `IA-06` | ID token OIDC được gửi làm bearer API access token | Từ chối nếu không thuộc loại token API chấp nhận. |
| `IA-07` | Token hết hạn hoặc chưa có hiệu lực | Từ chối theo validation policy. |
| `IA-08` | Hai `Authorization` headers mâu thuẫn | Không chọn tùy tiện/không bypass AuthN. |
| `IA-09` | User tự gửi `X-User-ID=admin` | Không trở thành admin. |
| `IA-10` | User tự gửi `X-Tenant-ID=school-B` | Không có quyền dữ liệu B. |
| `IA-11` | User login đúng nhưng có role learner, thử edit grades | AuthZ từ chối. |
| `IA-12` | Teacher có role nhưng không được phân công lớp | Không đọc/sửa bản ghi trái quan hệ. |
| `IA-13` | Teacher A gọi trực tiếp grade ID của B | Chặn BOLA/IDOR. |
| `IA-14` | User tenant A có grade ID tenant B | Chặn cross-tenant access qua mọi route. |
| `IA-15` | User được đọc điểm tóm tắt thử đọc private notes | Field-level policy không lộ dữ liệu. |
| `IA-16` | User cố patch `role`, `tenant_id`, `approved` | Không mass-assign field server-owned. |
| `IA-17` | User có permission `grades:read` thử `grades:publish` | Không dùng quyền đọc thay quyền công bố. |
| `IA-18` | Phiên còn hợp lệ nhưng role/assignment bị thu hồi | Tuân thủ revocation/freshness objective; không ALLOW quá hạn. |
| `IA-19` | Cache ALLOW từ grade L được dùng cho grade M | Từ chối reuse khác resource/scope. |
| `IA-20` | Cache ALLOW của action read bị dùng cho update | Không reuse khác action. |
| `IA-21` | Resource chuyển tenant/owner sau khi kiểm quyền | Guard/recheck bảo vệ invariant. |
| `IA-22` | Grade đổi `OPEN → CLOSED` trước khi commit | Không ghi nhờ state/version protection. |
| `IA-23` | Approval cho revision 4, payload đã thành revision 5 | Không publish nội dung chưa duyệt. |
| `IA-24` | User có role admin nhưng phiên thiếu step-up bắt buộc | Yêu cầu xác thực mạnh hơn, không cấp quyền tự động. |
| `IA-25` | User không có quyền dù đã hoàn thành MFA | AuthZ vẫn DENY. |
| `IA-26` | Service có mTLS hợp lệ nhưng không có permission action | Service AuthZ từ chối. |
| `IA-27` | Client token dành cho A bị forward sang service B | B từ chối sai audience/delegation. |
| `IA-28` | Internal endpoint bỏ Gateway nhưng tin header `X-Role` | Không bypass AuthN/AuthZ. |
| `IA-29` | Queue message có `approved=true` nhưng Job Store không có job | Worker không execute. |
| `IA-30` | Job hết hạn/bị hủy rồi mới được worker nhận | Không có side effect trái policy. |
| `IA-31` | Hai workers xử lý cùng job | Idempotency/claim không tạo tác động lặp trái contract. |
| `IA-32` | Preview Worker yêu cầu Issuer ký raw payload | Signer/KMS từ chối theo role/action/job. |
| `IA-33` | Notification Worker cố dùng KMS Sign | KMS grant không cho phép. |
| `IA-34` | PDP timeout hoặc quan hệ lớp không đọc được | Không fail-open. |
| `IA-35` | IdP/authentication backend unavailable | Không tự dựng identity từ header/user ID. |
| `IA-36` | User B nhận cached grade view của A | Cache isolation ngăn rò dữ liệu. |
| `IA-37` | REST và GraphQL/legacy gọi cùng side effect | Có guard tương đương, không bypass. |
| `IA-38` | Admin script sửa dữ liệu ngoài approved workflow | Bị hạn chế hoặc yêu cầu authority riêng/audit. |
| `IA-39` | Public catalog được gọi không login | Cho phép đúng phạm vi anonymous/public. |
| `IA-40` | Request hợp lệ qua API→job→worker | Có outcome đúng, scope đúng, actor/workload audit đầy đủ. |

### 25.1. Bốn trục test bổ sung

- **Identity:** không token, sai issuer/audience, token hết hạn, session revoked, workload sai identity, step-up thiếu.
- **Authorization:** role thiếu, relationship thiếu, wrong tenant, wrong resource, field-level permission, approval mismatch.
- **Entry path:** REST, GraphQL, gRPC, direct-origin, queue, worker, admin, database procedure, cache/export.
- **State/failure:** policy unavailable, stale replica, concurrent update, duplicate event, KMS failure, job expiry/revocation.

### 25.2. Kiểm side effect sau khi từ chối

Với tất cả negative tests, xác nhận không có unauthorized DB row changes, audit/outbox/queue events, KMS Sign, signed download capability hoặc dữ liệu cross-tenant trong cache. Với job xử lý muộn, kiểm tra cả kết quả **sau retry và replay**.

### 25.3. Property-based authorization testing

```python
# Pseudocode: oracle kỳ vọng nên độc lập đủ với production policy.
for actor, action, resource, state in generated_test_matrix:
    expected = specification.evaluate(actor, action, resource, state)
    result = system.perform_under_test_identity(
        actor, action, resource, state
    )

    assert result.permission_outcome == expected.permission_outcome
    if expected.permission_outcome != "ALLOW":
        assert not result.unauthorized_side_effects
```

Tránh để specification gọi lại **chính policy implementation đang được test**, vì khi policy sai thì test có thể đồng thời sai. Dùng ma trận đặc tả/fixtures độc lập cho kỳ vọng.

## 26. Logging, audit và quan sát: đừng lộ identity credentials

AuthN/AuthZ giúp chặn thao tác trái quyền; audit giúp giải thích quyết định và điều tra sự cố. Một audit event có thể ghi:

```json
{
  "correlation_id": "req-example-42",
  "initiating_actor": "teacher-17",
  "immediate_caller": "grade-api-prod",
  "effective_workload": "grade-writer-prod",
  "action": "grades:edit-draft",
  "resource_ref": "grade-42",
  "tenant_scope": "school-A",
  "authorization_decision": "ALLOW",
  "result": "COMMITTED",
  "policy_revision": "rev-19"
}
```

Đây là **cấu trúc minh họa** và chỉ được ghi các trường nếu được phép theo data classification. Không ghi raw password, session cookie, access/refresh token, full JWT, private key, thông tin sức khỏe/điểm cá nhân nếu không cần.

### 26.1. Thước đo hữu ích

| Chỉ số | Cách dùng | Dấu hiệu cảnh báo |
| --- | --- | --- |
| **Protected endpoint coverage** | Tỷ lệ entry paths nhạy cảm có AuthN/AuthZ và tests | Một worker/admin/legacy route bỏ guard. |
| **Invalid token causes** | Sai issuer, audience, signature, expiry | Cấu hình sai hoặc nhiều request bất thường. |
| **AuthZ DENY theo action/resource** | Phát hiện cố truy cập ngoài quyền | BOLA/privilege probing hoặc policy drift. |
| **Cross-tenant negative-test coverage** | Bảo vệ isolation từng resource/route/cache | Test chỉ xét login, thiếu object permissions. |
| **Policy evaluation ERROR rate** | Nhận biết IdP/PDP/PIP outage | Fail-open fallback bị kích hoạt. |
| **Revocation propagation lag** | Đo quyền cũ còn dùng được bao lâu | Vượt maximum window đã chấp thuận. |
| **Stale decision / cache incidents** | Kiểm object/action cache keys và versions | ALLOW reused sai resource. |
| **Step-up completion/denial** | Cân bằng assurance và UX | Admin action thành công không có step-up bắt buộc. |
| **Service account privilege drift** | So DB/KMS/IAM grants với nhiệm vụ | Wildcard grants và shared admin roles. |
| **Unauthorized side effect count** | Kết hợp DB/KMS/outbox evidence | Response DENY nhưng đã gây tác động. |
| **AuthN/AuthZ p95/p99 latency** | Theo dõi SLO và tối ưu hợp lệ | Nhóm phát triển bỏ check để giảm độ trễ. |
| **Audit linkage completeness** | Actor–caller–executor–resource–outcome | Chỉ ghi “system changed record”. |

### 26.2. Monitoring không thay permission enforcement

Một SIEM cảnh báo sau khi cấp role admin trái phép không ngăn được thay đổi. Cần PEP chặn trước side effect, DB/KMS grants giảm blast radius và audit để phát hiện/điều tra điều vẫn xảy ra.

## 27. Quy trình review kiến trúc AuthN–AuthZ trước triển khai

### Bước 1. Định nghĩa tài sản và security objectives

Liệt kê điểm, hồ sơ cá nhân, tài liệu riêng, chứng chỉ, IAM roles, signing keys, backup và dữ liệu xuất. Viết **ai được action nào trên resource nào, trong trạng thái nào** và hành vi phải chặn.

### Bước 2. Lập bản đồ principal

Liệt kê user, anonymous, API clients, workloads, schedulers, CI/CD, operators và admin tools. Phân biệt initiating actor, immediate caller, delegated authority và execution principal ở DB/KMS.

### Bước 3. Kiểm kê credentials và identity authorities

User sessions, OIDC issuer, access/ID tokens, API keys, mTLS certificates, DB credentials, KMS principals. Xác định issuer, audience, TTL, key/secret lifecycle, rotation và revocation.

### Bước 4. Vẽ Data Flow Diagram và trust boundaries

Client, CDN, Gateway, public API, internal RPC, policy/relationship store, worker, broker, database, cache, logging và đối tác. Đánh dấu ai có thể chèn header, sửa message, cung cấp identity hoặc phát hành permissions.

### Bước 5. Chọn AuthN contract theo từng entry path

Public browser, mobile app, workload mTLS, webhook, scheduled job và admin console **không nhất thiết dùng cùng authentication method**. Mỗi contract cần caller type, credential validation và failure semantics.

### Bước 6. Xây AuthZ policy theo action/resource

Kết hợp role, relationship, tenant, ownership, trạng thái, approval và thời gian theo dữ liệu có thẩm quyền. Tránh chỉ `role=admin` hoặc `isAuthenticated`.

### Bước 7. Xác định PEP/PDP/PIP và đường bypass

Đánh dấu nơi enforcement, nơi quyết định, nguồn thuộc tính và chủ sở hữu policy. Kiểm mọi đường tới side effect, kể cả batch, GraphQL, worker, internal và migration.

### Bước 8. Thiết kế freshness và quyền thu hồi

Token TTL, session expiry, role/version change, policy cache, replica consistency, job snapshot/reauthorization và revalidation checkpoint. Ghi thời hạn thu hồi tối đa theo threat model.

### Bước 9. Bảo vệ commit và quyền thực thi

DB role/RLS, conditional writes, outbox, idempotency, KMS grants, object ACL, service account isolation và admin workflows. AuthN/AuthZ ở controller không đủ nếu callee có quyền vô hạn và dễ bị lừa.

### Bước 10. Định nghĩa failure semantics

Token không hợp lệ, PDP unavailable, DB timeout, KMS deny, job stale: chỉ explicit ALLOW được tiếp tục protected operation. Thông báo lỗi không lộ dữ liệu nhạy cảm.

### Bước 11. Kiểm thử kết hợp và hồi quy

Dùng matrix identity × action × resource × entry path × state/failure. Test direct-origin, cross-tenant, wrong audience, role revoke, concurrency và side effect thực.

### Bước 12. Đánh giá vận hành, trade-off và quản trị

Đo latency, availability, key/role lifecycle, privilege drift và audit. Review mọi thay đổi schema, identity provider, service role, tenant model, API hoặc policy. Có owner rõ cho AuthN, AuthZ, DB grants và incident response.

## 28. Bài tập thực hành: “Đã đăng nhập” nhưng có thật được phép?

Nền tảng học tập có `Teacher Portal`, `Grade API`, `Enrollment Service`, `Report Worker`, `Certificate Issuer`, `Policy Service`, `Grade DB` và KMS.

Thiết kế ban đầu:

1. Browser dùng OIDC đăng nhập; API chấp nhận mọi JWT có chữ ký từ một bộ key rộng mà không kiểm audience.
2. Gateway gửi `X-User-ID`, nhưng backend cũng nhận header từ direct-origin route.
3. Teacher `role=teacher` đọc được mọi grade ID.
4. `tenant_id` lấy từ JSON body.
5. Quyền edit được cache chỉ theo `user_id`.
6. Sau khi duyệt revision 4, API vẫn publish revision 5.
7. `Report Worker` đọc queue message `approved=true` và xuất toàn bộ tenant.
8. `Certificate Issuer` ký raw payload do Notification Worker gửi nhờ mTLS hợp lệ.
9. Khi PDP timeout, hệ thống cho internal calls chạy.
10. Quyền bị thu hồi nhưng token/job cũ không có giới hạn hiệu lực rõ ràng.
11. DB dùng chung `platform-admin` cho API, worker và migration.
12. Audit chỉ ghi `system`, không biết initiating user.

### 28.1. Nhiệm vụ

1. Với từng lỗi, phân biệt **AuthN failure, AuthZ failure, delegation failure hoặc execution privilege failure**; có thể có nhiều loại cùng lúc.
2. Viết ba security objectives: identity provenance, object/tenant authorization và privileged execution.
3. Đề xuất token validation cho Grade API; giải thích ID token và access token có mục đích khác nhau.
4. Thiết kế AuthZ policy cho `grades:edit-draft` theo role, assignment, tenant, `status=OPEN`, revision.
5. Viết contract cho `Grade API → Report Worker` gồm initiating actor, workload identity, job scope, expiry, revocation và idempotency.
6. Đề xuất cách Certificate Issuer ngăn confused deputy và giới hạn KMS grants.
7. Nêu bốn negative tests, hai failure tests, một concurrency/replay test và một positive test; phải kiểm DB/KMS/queue/output.
8. Xác định bốn metrics và một trade-off giữa permission freshness, latency và availability.

### 28.2. Gợi ý giải

| Lỗi | Bản chất | Kiểm soát |
| --- | --- | --- |
| JWT sai audience | Token validation/AuthN context | Issuer/audience/type/signature/expiry đúng profile. |
| Identity header tự khai | Identity provenance | Strip reserved headers, verified gateway hop, chặn direct-origin. |
| Teacher đọc mọi grade | Object AuthZ | Subject/action/resource/assignment, tenant/relationship. |
| Tenant trong body | Trust boundary/AuthZ | Resolve tenant từ membership/resource có authority. |
| Cache quyền theo user | AuthZ freshness/scoping | Cache theo action/resource/context/version/expiry. |
| Approval stale | Workflow authorization | Bind approval với revision, guarded state transition. |
| Queue `approved=true` | Delegation/job authority | Load approved job, scope, expiry/revocation, workload permission. |
| Signer tin mTLS | Confused deputy | Narrow issued job API, server-selected key, KMS grants. |
| PDP timeout → allow | Fail-open | Chỉ explicit ALLOW; thông báo lỗi/hoãn. |
| Quyền bị thu hồi còn dùng | Identity/permission lifecycle | TTL, reauthorization/approved snapshot semantics. |
| DB admin dùng chung | Execution least privilege | DB roles theo workload và operation. |
| Audit chỉ `system` | Accountability | Liên kết actor/caller/executor/action/resource/outcome. |

**Objective mẫu:**

- `OBJ-LAB-ID`: không request nào có thể tự tạo verified identity bằng token sai audience hoặc header tự khai.
- `OBJ-LAB-AUTHZ`: actor không thể đọc/sửa điểm ngoài tenant/lớp/permission và trạng thái đã quy định dù đăng nhập thành công.
- `OBJ-LAB-EXEC`: worker và Issuer chỉ thực thi approved jobs trong scope; không dùng DB/KMS grants cho payload tùy ý.

**Test mẫu:** access token sai audience; role teacher sai lớp; user A gọi grade B; Notification Worker yêu cầu Sign; PDP timeout; IdP outage/direct-origin; hai worker xử lý cùng job revision; teacher hợp lệ sửa đúng bản nháp. Kiểm **DB rows, queue/outbox, KMS Sign count, output và audit**.

## 29. Những sai lầm phổ biến

**1. “Authenticated đồng nghĩa authorized.”** Login/verified token không cấp quyền xem mọi object. Phải kiểm action/resource/tenant/state.

**2. “Role admin luôn có mọi quyền.”** Admin có thể theo tenant, môi trường hoặc chức năng; control-plane permissions cũng có boundary riêng.

**3. “ID token dùng được cho mọi API.”** OIDC ID token và OAuth access token có audience, purpose và validation contract khác nhau.

**4. “JWT có chữ ký đúng nên không cần kiểm gì khác.”** Cần issuer, audience, lifetime, token type/profile, scopes và business policy.

**5. “Scope `read` nghĩa đọc mọi bản ghi.”** Scope hành động không tự cấp quyền trên resource mà caller biết ID.

**6. “mTLS có nghĩa service được làm mọi điều.”** mTLS xác thực workload kết nối; business AuthZ và delegated user context vẫn cần.

**7. “Đã kiểm quyền ở gateway.”** Gateway không nhất thiết có đủ dữ liệu quan hệ/approval và không bảo vệ đường worker/DB bypass.

**8. “Tenant trong header hoặc body chắc đúng.”** Tenant context phải có provenance và được đối chiếu membership/resource.

**9. “MFA mạnh cho phép bỏ resource permission.”** Assurance cao hơn không tự cấp entitlement.

**10. “Token chưa hết hạn thì role vẫn còn.”** Permission có thể bị thu hồi hoặc resource đổi trạng thái; cần freshness/revocation semantics.

**11. “Queue message mang approved=true là quyền.”** Worker phải xác minh job authority và workload identity.

**12. “DB admin role tiện hơn nên dùng chung.”** Quyền callee quá rộng làm tăng blast radius và confused deputy.

**13. “Đã trả 403 là không có side effect.”** Event có thể đã được gửi trước quyết định; cần test DB/KMS/outbox.

**14. “Policy timeout thì default ALLOW để giữ uptime.”** Đây là fail-open; protected action phải không thực thi khi thiếu ALLOW có hiệu lực.

**15. “CORS/ẩn nút là bảo vệ API.”** Browser restrictions/UI chỉ bổ sung; backend vẫn phải AuthN/AuthZ.

**16. “Permission decision cache chỉ cần user ID.”** Phải ràng buộc action, resource, tenant, policy version/context và TTL.

**17. “Anonymous nghĩa là không có chính sách.”** Public actions cũng cần scope dữ liệu và rate/abuse controls phù hợp.

**18. “Chỉ cần test happy path.”** Rủi ro tập trung ở sai tenant, role stale, token confusion, bypass, concurrency và outage.

## 30. Checklist review “Mối quan hệ giữa authentication và authorization”

- [ ] Định nghĩa rõ **principal, credential, verified identity, resource, action, context** cho từng protected operation.
- [ ] Có phân biệt AuthN (ai gọi) và AuthZ (được làm gì trên resource nào) trong contract/code/tests.
- [ ] Anonymous access chỉ dành cho tài nguyên công khai đã được định nghĩa; không mặc định mọi endpoint cần hoặc không cần login.
- [ ] Public APIs xác minh issuer/audience/expiry/type của token theo hợp đồng; không dùng ID token sai mục đích.
- [ ] Workload mTLS/API keys/credentials có identity riêng, không đồng nhất với user identity hoặc admin quyền nghiệp vụ.
- [ ] Header danh tính/tenant/role có provenance đáng tin; không có direct-origin giả identity.
- [ ] Permission policy sử dụng role, relationship, tenant, owner, state, time/approval theo nguồn có thẩm quyền.
- [ ] Mỗi action/resource có AuthZ tương ứng; không dùng một boolean `isAuthenticated` cho mọi protected operation.
- [ ] `grades:read` không cấp `grades:publish`; field-level permission và output DTO được xét.
- [ ] RBAC/ABAC/ReBAC được chọn theo nhu cầu; role/claim không thay quan hệ đối tượng.
- [ ] Có PEP/PDP/PIP ownership và enforcement tại mọi REST, gRPC, GraphQL, worker, batch, admin path.
- [ ] User sessions có lifetime, cookie flags, CSRF policy, rotation và revocation theo yêu cầu.
- [ ] Delegation/OBO có issuer/audience/scope/resource/expiry phù hợp; không forward token sai audience.
- [ ] Service-initiated jobs dùng principal/policy riêng, không mạo danh một admin user giả.
- [ ] Job/message không tự tạo permission; worker xác minh job state, revision, expiry và identity.
- [ ] Callee DB/KMS/storage grants tối thiểu, không sử dụng shared root/admin role cho mọi service.
- [ ] Điều kiện state/revision/approval được giữ tại điểm ghi, có concurrency/TOCTOU guard.
- [ ] Token/session/role/assignment revocation, decision caching và replica staleness có giới hạn hiệu lực đo được.
- [ ] Step-up MFA là điều kiện assurance khi cần, không tự nâng role hoặc bỏ resource authorization.
- [ ] PDP/IdP/DB/KMS lỗi không tạo ALLOW hoặc credential fallback quyền cao.
- [ ] API phân biệt credential invalid, permission denied, hidden resource và conflict theo security/error contract.
- [ ] CORS, CSRF, cache, logging và browser behavior được review nhưng không thay backend AuthZ.
- [ ] Audit liên kết initiating actor, immediate caller, executor, action/resource/decision/outcome mà không log credential.
- [ ] Positive/negative/failure/concurrency/revocation tests bao gồm sai issuer/audience, BOLA, cross-tenant và stale permissions.
- [ ] Test xác minh **side effect cuối**, không chỉ response code: DB, queue, KMS, cache, file và audit.
- [ ] Có metrics, owner và security review khi thay IdP, token scopes, roles, policy, worker hoặc database grants.
- [ ] Giả định trust boundaries, độ trễ thu hồi, rủi ro credential/CA compromise và trade-off vận hành được ghi nhận.

**Kết luận:** **Authentication** xác lập một danh tính có bằng chứng; **authorization** quyết định danh tính đó **được phép thực hiện hành động cụ thể trên tài nguyên cụ thể trong ngữ cảnh hiện tại hay không**. Hai chức năng liên hệ chặt chẽ nhưng không thay thế nhau: AuthN mạnh chưa đủ khi AuthZ thiếu object/tenant guard; AuthZ hợp lý cũng không an toàn nếu identity hoặc attribute bị giả. Thiết kế Identity an toàn cần **nguồn danh tính đáng tin, policy theo action/resource, thực thi không thể dễ dàng bypass, quyền workload tối thiểu, khả năng thu hồi và xử lý lỗi bảo vệ**. Mức bảo đảm cuối cùng phải được kiểm chứng bằng test và dấu vết side effect trên mọi đường của kiến trúc.
