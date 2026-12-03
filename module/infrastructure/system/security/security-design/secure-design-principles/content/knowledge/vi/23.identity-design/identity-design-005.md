# Identity lifecycle

## 1. Identity lifecycle là gì và tại sao là quyết định kiến trúc bảo mật?

**Identity lifecycle (vòng đời danh tính)** là toàn bộ quá trình một chủ thể được **ghi nhận, xác minh, cấp tài khoản, xác thực, nhận quyền, thay đổi trạng thái, giám sát, thu hồi và chấm dứt quyền truy cập** trong hệ thống. Chủ thể có thể là người dùng, nhân viên, đối tác, khách hàng, một dịch vụ, workload, automation bot, thiết bị hoặc tài khoản khẩn cấp.

Một lỗi bảo mật không nhất thiết nằm ở thuật toán đăng nhập. Người dùng có thể đăng nhập bằng MFA rất mạnh nhưng vẫn còn **quyền quản trị sau khi chuyển bộ phận**; tài khoản của nhân viên đã nghỉ việc có thể bị vô hiệu ở nhà cung cấp danh tính nhưng **API token, phiên đang hoạt động, database account hoặc quyền của bên thứ ba** vẫn còn hiệu lực. Một service account có thể được tạo cho tác vụ ngắn hạn rồi trở thành **credential tồn tại vô hạn**, được sao chép vào pipeline và khó thu hồi.

**Thiết kế vòng đời danh tính** vì vậy phải trả lời được:

- **Ai/cái gì là chủ thể?** Danh tính này đại diện cho con người, workload, máy móc hay một tác vụ?
- **Nguồn nào có quyền khẳng định chủ thể tồn tại và được phép tham gia?** HR, tenant administrator, identity provider (IdP), workload control plane, đăng ký khách hàng?
- **Danh tính được gắn với authenticator/credential và quyền như thế nào?**
- **Ai được thay đổi thuộc tính, nhóm, vai trò và phạm vi tenant?**
- **Khi chuyển vị trí, thu hồi quyền, tài khoản bị khóa hoặc workload bị xóa**, những session, token, keys, delegated grants và dữ liệu dẫn xuất nào phải thay đổi?
- **Làm sao chứng minh thay đổi đã tới mọi điểm thực thi (PEP)**, kể cả ứng dụng cũ, queue worker, cache, VPN, DB, KMS và nhà cung cấp bên ngoài?

Bài **“Identity lifecycle”** thuộc chương **Identity design** của module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Nội dung gắn với mục tiêu của module: vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**; xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá quyết định kiến trúc trước triển khai.

Sau bài học, bạn có thể:

1. Mô hình hóa các trạng thái và transition của danh tính **người dùng** và **workload**, phân biệt trạng thái tài khoản với quyền truy cập thực tế.
2. Thiết kế **provisioning, identity proofing, authentication enrollment, federation, access assignment, re-certification và deprovisioning**.
3. Bảo vệ quá trình **đổi tên, đổi email, chuyển tenant, liên kết tài khoản, khôi phục tài khoản, mất authenticator và đổi vai trò**.
4. Xác định vòng đời của **mật khẩu, passkey/MFA, session, refresh token, API key, certificate và machine identity**.
5. Xử lý **thu hồi và lan truyền thay đổi quyền** tới các ứng dụng/điểm thực thi trong thời hạn được cam kết, không mặc định SSO logout là xóa mọi phiên.
6. Phân tích **orphan accounts, stale privileges, token replay, SCIM/federation drift, service-account sprawl** và thiết kế kiểm thử theo threat model.

### Nguyên tắc cốt lõi

**Identity có vòng đời; quyền không được tồn tại dài hơn thẩm quyền cấp quyền.** Việc một account có thể xác thực thành công chỉ chứng minh một phần; **quyền thực thi** còn cần chủ thể, action, resource, tenant, mục đích và điều kiện hiện hành.

## 2. Phân biệt identity, account, authenticator, session và authorization

Một con người có thể sở hữu nhiều tài khoản; một workload có thể luân chuyển nhiều credential; một account đã bị disable vẫn có thể còn bearer token hợp lệ trong một vài kiến trúc. Không nên dùng cùng từ “identity” để thay cho mọi yếu tố.

| Khái niệm | Ý nghĩa | Ví dụ | Không tự đồng nghĩa |
| --- | --- | --- | --- |
| **Subject / principal** | Thực thể được hệ thống nhận diện | User U, service billing-worker | Có quyền mọi hành động |
| **Identity record** | Bản ghi định danh ổn định và thuộc tính liên quan | Subject ID, tenant membership, trạng thái | Email là định danh không đổi |
| **Account** | Cách một hệ thống lưu và quản lý quyền/trạng thái cho subject | User account trong SaaS, DB user | Subject vẫn có quyền khi account disabled |
| **Authenticator** | Bằng chứng hoặc phương tiện chứng minh danh tính | Passkey, password, TOTP, hardware key | Quyền trên tất cả tài nguyên |
| **Credential** | Vật liệu/khẳng định danh tính hoặc thẩm quyền trong giao thức | X.509 cert, OAuth token, API key | Mọi token đều là session |
| **Session** | Trạng thái đăng nhập/phiên tương tác đã được thiết lập | Cookie/session ID, IdP session | Session bên thứ ba tự mất khi IdP logout |
| **Access grant** | Quyền được trao theo policy, role/group, scope | Read order của tenant A | Giữ mãi sau khi chuyển vai trò |
| **Delegation** | Cho chủ thể/hệ thống khác hành động trong phạm vi quy định | App được gọi API thay user | Service tự nâng quyền vượt user |
| **Entitlement** | Tập quyền cụ thể ở ứng dụng/hạ tầng | Membership, DB role, KMS grant | Group trong IdP đã đồng bộ đầy đủ |
| **Authoritative source** | Nguồn được giao trách nhiệm khẳng định thuộc tính cụ thể | HR với trạng thái nhân viên; registry với tenant | Một nguồn tự đúng cho tất cả thuộc tính |

Ví dụ: khi nhân viên chuyển từ Support sang Finance, **subject ID không đổi**, nhưng **entitlements và approval authority** có thể cần đổi ngay. Nếu ứng dụng gắn quyền trực tiếp vào email hoặc giữ cache `is_support=true` quá lâu, quyền cũ có thể tiếp tục dù nhân viên đã dùng MFA đăng nhập tài khoản hợp lệ.

### Danh tính người khác nhau với danh tính máy

- **Human identity:** cần onboarding, account recovery, enrollment/reauthentication, chuyển vị trí, nghỉ việc, xử lý người dùng mất thiết bị, quyền đại diện và bảo vệ dữ liệu cá nhân.
- **Workload identity:** cần quản lý code/deployment, nguồn cấp identity (cluster/cloud), service account, issuer/audience, token/cert TTL, key rotation, môi trường và ownership.
- **Device identity:** có thể dùng chứng thư hoặc attestation, trạng thái quản lý, mất thiết bị và remote revoke; **thiết bị hợp lệ không thay người dùng được phân quyền**.
- **Automation/robot identity:** cần owner con người/tổ chức, nhiệm vụ, expiry, khả năng phát hiện tác vụ không còn cần thiết và cơ chế thay thế khi owner rời công ty.

**Nguyên tắc:** không tạo một generic “system user” rồi cho mọi batch/cron/worker/CI sử dụng. Điều này làm mất khả năng xác định **ai chịu trách nhiệm** và làm rộng blast radius khi credential bị lộ.

## 3. Các trạng thái của human identity và những transition quan trọng

Một identity lifecycle phải có **state machine** với transition hợp lệ, không chỉ trường boolean `active`. Những state dưới đây là **mô hình tham khảo**, không phải chuẩn bắt buộc cho mọi ứng dụng.

~~~mermaid
stateDiagram-v2
    [*] --> Requested: invitation / sign-up
    Requested --> PendingVerification: onboarding accepted
    PendingVerification --> Active: identity proofing + enrollment complete
    PendingVerification --> Expired: invitation expired
    Active --> Suspended: risk / temporary restriction
    Suspended --> Active: authorized reactivation
    Active --> Restricted: role or risk change
    Restricted --> Active: authorization restored
    Active --> Deprovisioning: offboarding / termination
    Restricted --> Deprovisioning: account closure
    Suspended --> Deprovisioning: termination
    Deprovisioning --> Disabled: access revoked and confirmed
    Disabled --> Retired: policy retention reached
    Retired --> [*]
    Expired --> [*]
~~~

**Thực tế có thể có thêm các trạng thái** như invite revoked, credential reset required, security hold, dormant hoặc pending deletion. Đặc biệt cần phân biệt:

1. **Không cho đăng nhập mới**.
2. **Không cho sử dụng session/token cũ**.
3. **Không còn application/infrastructure entitlements**.
4. **Không còn quyền delegated/API/service grants**.
5. **Đã hoàn thành các nghĩa vụ lưu giữ/xóa dữ liệu của account**.

Năm điều trên **không tự xảy ra đồng thời** khi đổi một flag account.

### Bảng transition

| Transition | Ai/nguồn có quyền yêu cầu | Điều cần xác minh | Tác động bắt buộc |
| --- | --- | --- | --- |
| Requested → Pending | Người đăng ký/tenant admin/hệ tuyển dụng | Invitation ownership, anti-abuse, tenant scope | Tạo record tối thiểu, chưa cấp quyền mặc định nhạy cảm |
| Pending → Active | Enrollment workflow được phép | Proofing phù hợp rủi ro, authenticator, account binding | Cấp quyền tối thiểu, audit |
| Active → RoleChanged | Manager/data owner và approval theo policy | Subject, role cũ/mới, SoD, thời hạn | Thu hồi quyền cũ, cấp quyền mới đúng scope |
| Active → Suspended | Security/identity workflow, chính sách rủi ro | Sự kiện và chủ thể đúng, chống nhầm account | Chặn đường mới và xử lý active sessions/tokens |
| Suspended → Active | Người có thẩm quyền reactivation | Xác minh lại identity/risk, credential reset nếu cần | Không khôi phục quyền nhạy cảm bị thu hồi theo mặc định |
| Active → Deprovisioning | HR/tenant owner hoặc chủ tài khoản đủ quyền | Employment/contract state, legal/business holds | Thu hồi grants, sessions, API keys, downstream access |
| Deprovisioning → Disabled | Orchestrator sau đối soát | Mọi hệ thống bắt buộc đã xác nhận hoặc có remediation | Không còn khả năng thực thi protected actions |
| Disabled → Retired | Data retention/policy owner | Retention và nghĩa vụ áp dụng | Xử lý identity record, audit và data lifecycle theo chính sách |

Nếu hệ thống chỉ cho phép trạng thái “active/inactive”, vẫn phải **mô tả những side effects** của mỗi thay đổi. Ví dụ `active=false` ở IdP **không chứng minh** refresh token của vendor bị thu hồi, database password đã đổi hay cloud role đã bị gỡ.

## 4. Trust boundaries trong vòng đời identity

Identity đi qua nhiều thành phần khác nhau: nguồn nhân sự hoặc tenant registry, IdP, ứng dụng, policy engine, token issuer, gateway, session store, database, KMS, logs và SaaS bên thứ ba.

~~~mermaid
flowchart LR
    HR[HR / Tenant Admin] -->|B1 lifecycle event| IGA[Identity Governance / Provisioning]
    IGA -->|B2 account+attributes| IDP[Identity Provider]
    IDP -->|B3 tokens/session| GATE[Gateway / Login]
    GATE -->|B4 verified actor| APP[Application / PEP]
    APP -->|B5 decision| PDP[Authorization Policy]
    APP -->|B6 scoped access| DATA[(Protected Data)]
    IGA -->|B7 SCIM/API provisioning| SAAS[Downstream SaaS]
    IGA -->|B8 grants| CLOUD[Cloud/DB/KMS IAM]
    IDP -->|B9 identity proof and authn| USER[User / Authenticator]
    IGA -->|B10 revocation events| REV[Revocation & Reconciliation]
    REV -->|B11 active sessions| GATE
    REV -->|B12 external grants| SAAS
    REV -->|B13 workload credentials| CLOUD
    OPS[SecOps / Approval] -->|B14 governance| IGA
~~~

B1–B14 là **nhãn minh họa** để phân tích. Khi một thuộc tính băng qua boundary phải xác định **ai được quyền khẳng định giá trị**, **ai xác minh**, **hiệu lực bao lâu** và **hành động nào chịu ảnh hưởng**.

| Boundary | Giả định dễ sai | Control |
| --- | --- | --- |
| HR/tenant admin → provisioning | Event “employee active” cho phép mọi quyền | Chỉ tin trạng thái nhân sự theo source có thẩm quyền; entitlement riêng |
| Provisioning → IdP/SCIM | Update thành công ở upstream tức downstream cập nhật | Version/idempotency, trạng thái từng connector và đối soát |
| IdP → application | JWT hợp lệ nghĩa là Permit trên mọi object | Authn riêng, PEP action/resource/tenant |
| Browser → identity recovery | Email mới chứng minh sở hữu tài khoản cũ | Recovery proofing, chống takeover/account linking |
| Token issuer → API | Token còn exp nghĩa là account chưa bị khóa | Revocation semantics, TTL, session state, policy/risk |
| Workload → cloud IAM | “Internal service” được dùng bất kỳ key/role | Workload identity, grants/resource constraints |
| Admin → identity store | Admin bất kỳ được cấp global role không cần review | JIT, MFA, separation of duties, audit |
| Deprovisioning → vendor | Đã disable IdP nghĩa là tất cả vendor mất quyền | Downstream confirmation và stale-access tests |

**Một lớp trên sơ đồ không tự động truyền trust cho lớp dưới.** Service có thể tin IdP đã xác thực principal, nhưng vẫn phải kiểm tra action/resource, tenant và trạng thái quyền hiện hành. SaaS nhận SCIM event phải xác minh nguồn và quyền thay đổi, không coi mọi payload là lệnh được phê duyệt.

## 5. Identity proofing, enrollment và liên kết đúng chủ thể

**Identity proofing** trả lời *“Chủ thể thực sự là ai đối với mục đích này?”*, khác với **authentication** trả lời *“Người đang truy cập có kiểm soát authenticator gắn với account hay không?”*.

Mức proofing phụ thuộc loại dịch vụ và rủi ro: một tài khoản đọc thông tin công khai có thể không cần xác minh danh tính ngoài email; quyền điều hành tài chính, quản trị hoặc xem dữ liệu nhạy cảm có thể yêu cầu quy trình mạnh hơn. Không nên thu thập giấy tờ tùy thân quá mức chỉ vì “bảo mật”, vì chính tài liệu proofing là **dữ liệu nhạy cảm cần retention và quyền riêng**.

### Onboarding người dùng

1. **Nhận lời mời/đăng ký:** nonce/token invitation có thời hạn, ràng buộc tenant, intended role và nguồn mời.
2. **Xác minh binding:** tenant admin/IdP/nguồn nhân sự được phép liên kết subject với tổ chức, không dựa trên domain email tự khai duy nhất.
3. **Xác minh khả năng kiểm soát authenticator:** đăng ký passkey/MFA hoặc phương thức được chính sách cho phép.
4. **Cấp identity ID ổn định:** tránh dùng email/phone làm primary key bảo mật có thể tái cấp.
5. **Cấp quyền tối thiểu:** default deny với action nhạy cảm; yêu cầu approval/SoD cho quyền mạnh.
6. **Ghi chứng cứ:** nguồn, time, credential type, verifier, creator/approver, tenant, grant expiry và audit tối thiểu.
7. **Chống replay:** invitation chỉ dùng đúng mục đích, một lần khi thiết kế yêu cầu, timeout và revoke.

### Account linking là một boundary có nguy cơ takeover

Một user có thể liên kết tài khoản doanh nghiệp với social login, SSO khác hoặc đổi từ email sang passkey. **Không nối hai account chỉ vì email giống nhau**: email có thể được đổi, tái cấp, chưa được xác minh hoặc bị IdP khác khẳng định với mức bảo đảm khác.

| Tình huống | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Email mới trùng email cũ | Người khác nhận địa chỉ email đã tái cấp | Identity ID ổn định, proofing và linkage workflow |
| Hai IdP cùng đưa `email=admin@company` | Sai issuer/subject binding | Dựa trên `issuer + subject` đáng tin và policy liên kết |
| User liên kết social login khi đang đăng nhập | Session bị chiếm, attacker gắn authenticator của mình | Re-authentication mạnh, step-up, thông báo và audit |
| Tenant admin mời người ngoài | Invitation được chuyển tiếp hoặc lộ | Scope, expiry, one-time use và review entitlement |
| Khôi phục account qua support ticket | Social engineering/helpdesk bypass | Recovery procedures độc lập, dual approval cho trường hợp rủi ro |
| Gộp hai account có lịch sử dữ liệu | Cross-tenant hoặc privilege merging | Approval và merge semantics theo data owner; không union mọi quyền |

**Không gộp entitlements kiểu phép hợp tự động** khi link account, đặc biệt với account thuộc hai tenant. Linking là thay đổi danh tính/thẩm quyền có thể làm rộng quyền, nên cần authorization, data ownership và test BOLA/cross-tenant riêng.

## 6. Provisioning, entitlement và nguyên tắc mặc định an toàn

Provisioning không phải chỉ tạo record `users`. Nó có thể cấp **app account, tenant membership, role/group, license, database grants, KMS permissions, VPN, SaaS access, SSH keys, cloud IAM và local credentials**.

### Hai bước phải tách

1. **Identity/account provisioning:** chủ thể được nhận diện và có thể đăng nhập hoặc có tài khoản tồn tại.
2. **Entitlement provisioning:** chủ thể được thực hiện một hành động cụ thể trong tài nguyên, tenant, môi trường và khoảng thời gian được duyệt.

Ví dụ một nhân viên vào công ty nên có account IdP và quyền vào tài liệu onboarding, nhưng **không tự có quyền export customer database**. Một service account được tạo cho nightly report không cần quyền rotate KMS keys hay mở API production admin.

### Ma trận grant theo phạm vi

| Grant | Subject | Resource/scope | Cần phê duyệt | Hạn/review |
| --- | --- | --- | --- | --- |
| Basic employee access | Human identity sau onboarding | Công cụ nội bộ cơ bản | Workflow HR/manager theo policy | Review khi chuyển/nghỉ |
| Tenant customer admin | Tenant principal | Một tenant xác định | Tenant owner/organization admin | Review định kỳ hoặc theo sự kiện |
| Refund approver | Nhân sự được phân trách nhiệm | Order/amount threshold/tenant | Independent approval/SoD nếu yêu cầu | JIT/expiry hoặc review định kỳ |
| Data export | User/service workload | Dataset/projection/purpose | Data owner/approver | Ngắn hạn, theo nhiệm vụ |
| KMS sign | Workload identity | Key và action cụ thể | Security/key owner | Rotation/review |
| Production deploy | CI/deployer identity | Environment + artifact policy | Release workflow | Time-bound/role review |
| Break-glass | Emergency operator | Tác vụ, vùng và thời gian cụ thể | JIT và hậu kiểm | Hết hạn tự động |

**Một role cấp theo tên mà không kèm tenant, resource hoặc thời hạn** thường quá rộng đối với quyền nhạy cảm. Nếu dùng RBAC, cần kết hợp ABAC/ReBAC/resource checks hoặc entitlement scope phù hợp, không coi “thuộc nhóm Support” là Permit cho mọi customer/order.

### Provisioning as a controlled workflow

~~~text
Authoritative source event
  -> Verify origin, subject, tenant and event version
  -> Derive baseline identity state
  -> Evaluate requested entitlements against policy
  -> Obtain required approval / separation of duties
  -> Apply grants to IdP, apps, DB, cloud and SaaS
  -> Verify effective access at enforcement points
  -> Audit and schedule recertification / expiry
~~~

Không trao toàn bộ quyền của connector provisioning cho caller bên ngoài. Orchestrator có thể nắm credential mạnh để cập nhật nhiều hệ thống; phải bảo vệ **tác vụ được phép, nguồn lệnh, payload integrity, operator approval, audit** và giới hạn blast radius nếu nó bị chiếm.

## 7. Joiner–Mover–Leaver (JML): thay đổi vai trò là một sự kiện thu hồi

Ba tình huống nhân sự thường được gọi là **Joiner, Mover, Leaver**, nhưng chúng còn áp dụng cho contractor, partner, khách hàng B2B và automation có chủ sở hữu:

- **Joiner:** tạo identity, enrollment, baseline privileges.
- **Mover:** chuyển nhiệm vụ/bộ phận/tenant/trách nhiệm; kiểm tra lại **toàn bộ quyền cũ** và yêu cầu quyền mới.
- **Leaver:** đóng quan hệ cần quyền, thu hồi access; xử lý session, credential, dữ liệu và tài nguyên được sở hữu.

### Mover không phải “cấp role mới rồi giữ role cũ”

Giả sử Alice chuyển từ Support sang Finance. Role Support cho phép đọc lịch sử ticket; Finance cho phép chuẩn bị lệnh hoàn. Nếu hai quyền được giữ vô hạn, Alice có thể vừa **đề xuất**, vừa **phê duyệt hoặc thực thi** một số quy trình mà chính sách yêu cầu tách người.

| Bước | Sai lầm | Hành vi thiết kế phù hợp |
| --- | --- | --- |
| Nhận sự kiện chuyển vai trò | Gắn thêm nhóm Finance | So sánh entitlement cũ–mới, thu hồi grant không còn phù hợp |
| Xử lý approval workflow | Coi approval role cũ vẫn hợp lệ | Kiểm tra SoD theo trách nhiệm mới, vô hiệu approval không còn hợp lệ khi policy yêu cầu |
| Cập nhật session | Không làm gì vì user vẫn active | Refresh/re-evaluate authorization context, invalidate stale privilege |
| Đối soát SaaS/DB | Chỉ cập nhật IdP groups | Xác minh quyền hiệu lực tại ứng dụng/DB/vendor |
| Data ownership | Giữ tài nguyên riêng và API tokens cũ | Chuyển owner, rotate/revoke credentials theo policy |

### Leaver phải xử lý nhiều loại quyền

~~~mermaid
sequenceDiagram
    participant HR as HR / Tenant Owner
    participant IGA as Lifecycle Orchestrator
    participant IDP as IdP
    participant APP as Apps / Sessions
    participant IAM as Cloud DB KMS
    participant VEN as Vendors
    HR->>IGA: Verified termination / offboarding event
    IGA->>IGA: Bind subject, tenant, effective time
    IGA->>IDP: Disable account and authenticators as required
    IGA->>APP: Revoke app grants, sessions and refresh tokens
    IGA->>IAM: Remove roles, keys and delegated privileges
    IGA->>VEN: Disable or delete downstream access
    IDP-->>IGA: Acknowledged state
    APP-->>IGA: Revocation / session state
    IAM-->>IGA: Effective grants checked
    VEN-->>IGA: Downstream confirmation or pending
    IGA->>IGA: Reconcile, escalate unresolved access
~~~

Đây không phải giao thức đồng bộ/atomic có sẵn. Một connector vendor có thể chỉ xác nhận đã **nhận lệnh** chứ chưa chứng minh đã cắt quyền; cần status, retry, timeout, kiểm tra effective access và escalation. Ưu tiên **chặn đường có tác động cao** trước nếu deprovisioning mất thời gian, không đợi “mọi bước thành công” rồi mới bắt đầu hạn chế access.

### Một hồ sơ offboarding cần xét

| Tài sản hoặc quyền | Kiểm tra sau offboarding |
| --- | --- |
| SSO/IdP | Tài khoản không thể xác thực mới; authenticator/recovery được xử lý theo policy |
| Application sessions | Active session/cookie, refresh tokens, device sessions bị thu hồi theo yêu cầu |
| API/Personal access tokens | Token do user tạo trong Git, SaaS, analytics, CI, cloud bị thu hồi |
| Cloud IAM/DB roles | Effective memberships/grants không còn |
| SSH keys/certificates/VPN | Từ chối đường truy cập độc lập với SSO |
| Delegated app grants | Consent/third-party app token không còn quyền trái phép |
| Queue/automation | Scheduled tasks, service account owner và job credentials được reassigned/revoked |
| Shared docs/exports | Link chia sẻ, role dữ liệu, downloaded content và ownership được xử lý |
| Vendor accounts | Xác nhận disable/revoke trong thời hạn cam kết |
| Audit/retention | Giữ bằng chứng tối thiểu theo policy, không tự xóa mọi lịch sử giao dịch |

**Account termination không đồng nghĩa data erasure tuyệt đối.** Dữ liệu nghiệp vụ, giao dịch và audit có thể phải được giữ theo chính sách phù hợp; thông tin cá nhân và dữ liệu về account cần retention/deletion riêng. Không dùng việc phải giữ audit làm lý do giữ quyền truy cập hoạt động.

## 8. Identity federation và SCIM: nguồn danh tính khác nguồn cấp quyền

Trong SSO doanh nghiệp, một ứng dụng có thể sử dụng **OIDC** hoặc **SAML** để xác thực người dùng, còn provisioning dùng **SCIM** hoặc API riêng để tạo/vô hiệu account và cập nhật nhóm. Cần phân biệt:

- **Federation:** IdP cấp assertion/token để service dựa vào làm bằng chứng danh tính theo issuer/audience/expiry/điều kiện.
- **Provisioning:** tạo/cập nhật/disable downstream account và thuộc tính.
- **Authorization:** service quyết định user/workload được làm gì trên tài nguyên ứng dụng, có thể dựa trên entitlement đồng bộ nhưng vẫn phải xác minh scope.

**SSO có tác dụng với đăng nhập không mặc định có nghĩa mọi account đã được provision/disable chính xác.**

### Bảng lỗi thường gặp

| Cơ chế | Rủi ro | Control |
| --- | --- | --- |
| OIDC/OAuth tokens | Sai issuer/audience, chấp nhận token của tenant khác | Verify issuer, audience, signature, expiry, client/subject binding |
| SAML assertion | Sai audience/recipient, replay hoặc IdP không được tin | Kiểm tra chữ ký, issuer, destination, thời hạn, replay theo thiết kế |
| SCIM connector | Sync một chiều, retry fail, group mapping sai | Authenticated connector, version, reconciliation, error queue |
| JIT account provisioning | Lần login đầu tạo account với quyền default rộng | Phân quyền baseline tối thiểu, tenant mapping được xác minh |
| Account deactivation | IdP disabled, app vẫn active/local login | Disable downstream login và local credentials theo policy |
| Multi-IdP federation | Email collision, issuer/subject trùng tên | Dùng liên kết identity ổn định theo issuer + subject và tenant |
| SCIM group assignment | Group có quyền admin đổi tên hoặc nhận người ngoài | Review group ownership, scope, approval, mapping |
| Offline/legacy app | Không nhận disable events hoặc dùng local password | Migration plan, polling/reconciliation, direct access tests |

Không giả định các chuẩn trên tự cung cấp **revoke tức thời** ở mọi ứng dụng. SAML/OIDC thường cấp bằng chứng có hạn; ứng dụng có thể tạo session riêng. SCIM có thể cập nhật account nhưng không nhất thiết cắt mọi active session. Cần thiết kế **thời hạn và điểm kiểm tra** theo rủi ro.

### Nguồn thẩm quyền cho mỗi thuộc tính

| Thuộc tính | Nguồn đáng tin theo thiết kế minh họa | Không nên lấy duy nhất từ |
| --- | --- | --- |
| Employment/contract status | HR/contract lifecycle đã xác minh | Trường profile người dùng tự sửa |
| Tenant organization membership | Tenant registry và admin được ủy quyền | Email domain hoặc claim tenant tự khai |
| Primary immutable subject ID | IdP/internal identity registry đã thiết lập | Email/phone có thể đổi hoặc tái cấp |
| Application role | App policy, entitlement catalog và approval workflow | Một claim role chưa được đối chiếu source/issuer |
| Resource ownership | Protected business database/resource registry | Header object_owner do client gửi |
| Workload identity | Workload identity provider/control plane | Hostname, IP hoặc X-Service-Name tự khai |
| Permission expiry/revoke status | Authority/revocation store đáng tin | Cached group membership vô hạn |

Không có một nguồn “cao nhất” cho mọi thuộc tính. **HR không nên tự quyết định quyền đọc customer PII** nếu điều này thuộc data owner; tenant admin không thể tự cấp cloud infrastructure root chỉ vì quản lý nhóm người dùng trong SaaS.

## 9. Authenticator enrollment, MFA, recovery và đổi thiết bị

Danh tính chỉ hữu ích khi chủ thể có phương thức xác thực phù hợp và **quá trình thay authenticator không trở thành đường bypass**. Một tài khoản có passkey mạnh vẫn dễ bị takeover nếu helpdesk có thể reset tất cả authenticator chỉ bằng một email dễ giả.

### Các thời điểm nhạy cảm

1. **Đăng ký authenticator ban đầu:** cần bảo đảm người đang enrollment là đúng subject của account.
2. **Thêm authenticator mới:** yêu cầu session đủ bảo đảm hoặc step-up authentication, cảnh báo và lưu audit.
3. **Thay số điện thoại/email recovery:** kiểm chứng chủ thể và bảo vệ khỏi account takeover.
4. **Mất thiết bị:** khôi phục bằng phương án đã duyệt, không mặc định giảm mức bảo đảm vì người dùng đang bị khóa.
5. **Đổi password/passkey:** revoke hoặc hạn chế các phiên/credential không còn an toàn theo policy.
6. **Phát hiện compromise:** khóa account hoặc thu hồi authenticators, sessions và delegated credentials thích hợp.

### Phân biệt mức bảo đảm của phương thức xác thực

| Phương thức | Đặc tính | Hạn chế cần xem xét |
| --- | --- | --- |
| Password | Dễ triển khai và phục hồi | Phishing, credential stuffing, tái sử dụng, quản lý secret |
| TOTP app | Tăng bảo đảm so với chỉ password | Có thể bị phishing/realtime relay, thiết bị bị chiếm |
| SMS OTP | Có thể hữu ích trong một số ngữ cảnh | SIM swap, social engineering, bảo đảm nguồn nhận khác nhau |
| Passkey/FIDO2/WebAuthn | Có cơ chế ràng buộc nguồn gốc và chống phishing mạnh hơn trong điều kiện dùng đúng | Enrollment/recovery, sync ecosystem, compromised endpoint vẫn là rủi ro |
| Hardware-backed authenticator | Có thể bảo vệ private key trước xuất ra thiết bị | Mất thiết bị, quy trình dự phòng, policy người dùng |
| Certificate/mTLS cho workload | Xác minh peer workload theo trust store | Không thay authorization nghiệp vụ, cần rotation/revoke |

**Không nên gọi mọi MFA là “phishing-resistant”.** Mức mạnh phụ thuộc phương thức, quy trình thiết lập, thiết bị, máy chủ và khả năng recovery; nhất là thao tác admin, payment hoặc key management nên chọn mức bảo đảm phù hợp threat model.

### Recovery là một privileged action

~~~text
User requests recovery
  -> Verify existing subject through approved recovery factors
  -> Detect risk: device, location, recent changes, privileged role
  -> Require additional checks/independent approval when needed
  -> Issue limited, expiring recovery capability
  -> Bind new authenticator and revoke compromised ones
  -> Review active sessions, tokens, delegated access
  -> Notify subject and record non-secret audit metadata
~~~

Với recovery token, cần giới hạn **scope, thời hạn, số lần dùng và khả năng replay**, không để token reset password tự động cấp thêm role. Thông báo người dùng giúp phát hiện thay đổi ngoài dự kiến nhưng **không thay thế kiểm tra quyền trước thao tác**.

**Rủi ro đặc biệt:** người có thể sửa địa chỉ email recovery rồi ngay lập tức kích hoạt reset có thể tiếp quản account. Cần ràng buộc thay đổi kênh liên hệ với re-authentication và cách xử lý an toàn theo risk policy.

## 10. Session và token lifecycle: account disabled chưa chắc mọi access biến mất

Các lớp session/token khác nhau có **thời gian sống và cơ chế thu hồi riêng**:

| Artifact | Ai cấp/giữ | Đặc điểm vòng đời | Thu hồi cần kiểm tra |
| --- | --- | --- | --- |
| IdP browser session | IdP và browser | Duy trì SSO | Logout/terminate IdP session |
| App session cookie | Application session service | Có thể tồn tại sau IdP logout | Server-side session store/expiry hoặc app session policy |
| Short-lived access token | Authorization server/token issuer | Bearer hoặc proof-of-possession theo giao thức | Expiry, token validation, optional introspection/denylist |
| Refresh token | Authorization server/client | Cấp access tokens mới | Rotation, binding, reuse detection, revoke |
| API key/PAT | Product/service account | Thường dài hạn nếu không thiết kế TTL | Inventory, explicit revoke, expiry, usage audit |
| Delegation/capability | Authority service | Quyền theo scope/resource/action | Audience/scope, expiry, revocation policy |
| Workload certificate | CA/workload identity provider | Danh tính service, rotate định kỳ | Trust roots, short TTL, revocation nếu hệ thống hỗ trợ |
| DB/cloud credentials | IAM/DB/KMS | Role grants hoặc lease | Disable role, expire lease, kill sessions khi cần |

**JWT tự chứa** thường được API xác minh chữ ký/audience/expiry tại chỗ. Nếu không có mechanism tra trạng thái token/session, token có thể tiếp tục dùng tới hạn **ngay cả khi IdP account bị disable**. Không tuyên bố “revoke ngay” nếu chưa có cách buộc mọi PEP kiểm tra trạng thái thu hồi.

### Các chiến lược thu hồi

- **Token TTL ngắn:** giới hạn thời gian còn hiệu lực nhưng không tự thu hồi lập tức token đã cấp.
- **Introspection hoặc stateful session lookup:** có thể kiểm tra status gần mỗi request, đánh đổi latency/availability và dependency.
- **Versioned grants/session epochs:** ứng dụng từ chối token chứa version cũ nếu điểm thực thi kiểm tra version hiện hành.
- **Denylist:** nhận diện các token/ID bị thu hồi, cần TTL, đồng bộ và hiệu năng theo rủi ro.
- **Credential rotation:** dừng cấp token mới hoặc vô hiệu key, nhưng có thể ảnh hưởng nhiều subject cùng issuer/key; nên chọn blast radius hợp lý.
- **Refresh token rotation/reuse detection:** giảm nguy cơ token bị tái sử dụng và giúp phát hiện compromise, không tự bảo đảm mọi access token đã cấp bị chặn.

### Ví dụ guard với trạng thái quyền

~~~python
# Pseudocode: verify JWT/session theo chuẩn và key store thực tế.
def require_order_read(request, order_ref):
    identity = verified_identity_from_request(request)
    if identity is None:
        return unauthenticated()

    # Theo threat model, PEP tra epoch/revocation/policy
    # thay vì chỉ dựa vào chữ ký token còn hạn.
    state = trusted_identity_state.get(identity.subject_id)
    if state is None or state.disabled or state.session_epoch != identity.epoch:
        return deny_without_data()

    order = repository.find_within_verified_scope(
        order_ref, identity.tenant_scope
    )
    if order is None:
        return not_found_without_cross_tenant_leak()

    if not authorization.permit(identity, "orders.read", order):
        return deny_without_data()
    return project_permitted_fields(identity, order)
~~~

Mô hình guard có thể dùng cache ngắn và cụ thể thay vì truy vấn nguồn identity mọi lần. Tuy nhiên khi **identity state service không khả dụng** và không thể xác minh điều kiện bắt buộc, protected action **không được tự chuyển thành Permit**. Chính sách có thể cho phép một số chức năng không nhạy cảm ở chế độ suy giảm; phải nói rõ đâu là hành động vẫn được phép.

### Logout là sự kiện nhiều hệ thống

Một thao tác logout có thể chỉ xóa session của **một ứng dụng**. Global logout/SLO giữa IdP và ứng dụng phụ thuộc giao thức và triển khai; cần test riêng nếu tổ chức yêu cầu. Một app A logout không mặc nhiên đóng session ở app B; một signed URL đã cấp có thể tiếp tục hoạt động tới hạn hoặc cho tới khi có cơ chế revoke tương ứng.

## 11. Access reviews, dormant identities và quyền cấp tạm thời

Identity lifecycle không chỉ chạy khi có thay đổi nhân sự. Các quyền có thể **trôi** theo thời gian vì:

- Nhóm mới được cấp quyền dựa trên wildcard hoặc inherited permission.
- Service account không còn owner nhưng vẫn có API key hợp lệ.
- Tenant chuyển gói sản phẩm nhưng entitlement cũ vẫn còn.
- Contractor hết hợp đồng song chưa bị disable ở vendor.
- Một emergency grant được giữ mãi sau sự cố.
- Dự án/role mới tạo dẫn đến user giữ đồng thời những quyền không nên kết hợp.

### Re-certification cần đánh giá quyền hiệu lực

| Review item | Chủ thể phê duyệt phù hợp | Bằng chứng |
| --- | --- | --- |
| Nhân viên còn làm việc/contract còn hiệu lực | HR/manager | Employment/contract status |
| Role truy cập dữ liệu nhạy cảm | Data owner và role owner | Business need, project, resource/tenant |
| Privileged/admin access | Security/IAM và system owner | Justification, SoD, TTL, last use |
| Workload role/key | Service owner + platform/security | Deployment owner, effective grants, TTL |
| SaaS accounts/vendor access | App owner / tenant owner | Downstream account listing, effective access |
| Dormant accounts | Account owner/lifecycle governance | Last use, contract state, exceptions |

**Last login không chứng minh account không được dùng:** API keys, tokens, scheduled jobs hoặc delegated grants có thể hoạt động mà không tạo sự kiện interactive login. Cần phân biệt human last-login, token-use, account activity, automation owner và log coverage.

### Just-in-time và just-enough access

Với quyền nhạy cảm, cấp theo **request đã được duyệt, thời hạn hữu hạn và scope nhỏ** thay vì quyền thường trực. Ví dụ operator được quyền **restart service X trong 30 phút** không đồng nghĩa quyền đọc toàn bộ database. Khi TTL hết, phải xác minh quyền không còn ở IAM/DB/KMS hoặc session tương ứng; chỉ xóa một record yêu cầu JIT không đủ.

### Separation of duties trong vòng đời

Một principal không nên mặc nhiên có cả quyền **yêu cầu, tự duyệt, tự cấp và tự xóa audit** của một access grant. Với quyền rủi ro cao, dùng dual control/approval hoặc kiểm soát thay thế hợp lý. Review approval **cũng có vòng đời**: duyệt trên role/resource/purpose/version nào, bao lâu, có còn hiệu lực sau khi đổi scope không?

## 12. Workload identity, service accounts và machine credential lifecycle

Machine identity là một trong các nguồn rủi ro thường bị bỏ quên vì **không có “ngày nghỉ việc” tự nhiên**. Một API key của integration có thể tiếp tục hoạt động nhiều năm dù deployment hoặc owner đã biến mất.

### Các loại machine identities

| Loại | Ví dụ | Vòng đời cần quản lý |
| --- | --- | --- |
| Cloud workload identity | Service role, federated token | Deployment binding, audience, session duration, IAM grants |
| Kubernetes service account | Pod identity/tokens | Namespace/cluster binding, audience, pod lifecycle, least privilege |
| TLS/service certificate | Service mesh mTLS, private key | Issuance, issuer trust, renewal, expiry, revocation |
| CI/CD identity | Runner, build job, deploy pipeline | Repo/ref/environment binding, protected artifacts, short-lived creds |
| API integration key | Vendor webhook, external API | Owner, scope, IP/environment if applicable, rotation/revoke |
| Database service user | Runtime role, migrations role | Privileges, expiry/rotation, connection/session termination |
| Scheduled automation/bot | Report job, notification bot | Human/business owner, job scope, deletion and stale detection |
| Device identity | Managed laptop, IoT gateway | Device enrollment, posture policy, lost-device revoke |

### Ưu tiên identity ngắn hạn được cấp cho workload

~~~text
Authenticated deployment / workload instance
  -> Verify workload provenance and attested identity as applicable
  -> Exchange or issue time-bound scoped credential
  -> Access only required API/DB/KMS resource
  -> Renew/rotate within approved lifetime
  -> Revoke or expire on deployment deletion/compromise
  -> Reconcile grants and stale instances
~~~

Managed/workload identity có thể giảm nhu cầu phát **static long-lived secrets**. Tuy nhiên, một token ngắn hạn được cấp từ **service account có quyền global admin** vẫn không thực hiện least privilege. Quyền phải ràng buộc **workload, environment, audience, action và resource**.

### Bootstrap identity và deployment

Một pod mới không được tin chỉ vì xuất hiện trong private cluster. Kiểm tra ai có quyền tạo/mount service account, chọn image, sửa deployment labels, impersonate workload hoặc thay admission policy. Nếu CI runner từ branch không được duyệt có thể yêu cầu production role, thời hạn token ngắn **không giải quyết sai privilege boundary**.

### Rotation và owner chuyển giao

1. Định danh **owner**, mục đích, resource scope, môi trường và dependency cho từng machine identity.
2. Cấp một credential mới đúng quyền; thực hiện **controlled overlap** nếu hệ thống cần không downtime.
3. Xác minh consumer mới hoạt động; quan sát sử dụng credential cũ.
4. Revoke key/cert/token cũ theo quy trình, kiểm tra quyền ở destination.
5. Cập nhật inventory và audit; loại bỏ bản copy secret cũ trong CI config, app settings, deployment artifact nếu có.
6. Khi owner rời nhóm, **reassign hoặc retire automation**, review grants và mục đích; không giữ credential không còn ai chịu trách nhiệm.

**Không rotate bằng cách in raw secret vào log.** Chỉ dùng key ID/version hoặc fingerprint được phê duyệt để xác minh chuyển tiếp. Hệ thống phải xử lý token/cert expiry, clock skew phù hợp và nguồn trust roots; không tự fallback sang root credential vì rotation lỗi.

## 13. Deprovisioning orchestration: thu hồi là một workflow có trạng thái

**Deprovisioning** đúng nghĩa không chỉ là lệnh `disable(user)` chạy một lần. Một người có thể có nhiều quyền ở nhiều hệ thống và chính các connector dùng quyền quản trị cũng có thể lỗi, retry, mất mạng hoặc phản hồi không rõ.

### Bất biến của thu hồi

| Mã | Bất biến | Bằng chứng |
| --- | --- | --- |
| L01 | Subject đã được xác minh đúng, không disable nhầm account/tenant | Stable IDs, source/tenant binding |
| L02 | Khi có termination hợp lệ, đường access có rủi ro cao bị chặn theo thời hạn policy | Gateway/IdP/PEP tests và observed timestamps |
| L03 | Quyền người dùng ở mọi downstream app bắt buộc bị thu hồi hoặc có trạng thái unresolved/escalation | Per-target reconciliation |
| L04 | API keys, PAT, sessions, delegated grants và device credentials được xem xét riêng | Inventory và revoke evidence |
| L05 | Connector timeout không bị coi là thành công | Retry state, error queue, owner |
| L06 | Sự kiện cũ không được re-enable account đã bị offboard bởi version mới | Sequence/version/tombstone |
| L07 | Rehire/reactivation là workflow mới có thẩm quyền, không khôi phục tất cả quyền cũ | Re-approval và fresh entitlements |
| L08 | Automation còn cần dùng phải đổi owner/credential, không để orphan | Ownership and service-account review |
| L09 | Thông tin identity/audit được giữ/xóa theo policy dữ liệu riêng | Retention and deletion evidence |
| L10 | Khi thiếu thông tin policy/trạng thái xác minh, protected actions không mặc định được cho phép | Fail-secure tests |

### State machine của một yêu cầu thu hồi

~~~mermaid
stateDiagram-v2
    [*] --> Initiated
    Initiated --> Validated: verified source/subject/scope
    Initiated --> Rejected: unauthorized or inconsistent event
    Validated --> HighRiskBlocked: high-risk access restrictions applied
    HighRiskBlocked --> FanOut: revoke to all required systems
    FanOut --> Reconciled: effective state confirmed everywhere
    FanOut --> Partial: one or more targets unresolved
    Partial --> FanOut: bounded retry or operator repair
    Partial --> Escalated: SLA exceeded / high-risk exception
    Escalated --> Reconciled: remediated and verified
    Reconciled --> Closed
    Closed --> [*]
    Rejected --> [*]
~~~

Điểm quan trọng là **Partial không được báo Completed**. Nếu SaaS không thể xác nhận đã disable, cần giữ owner, sự cố, thời hạn xử lý và biện pháp tạm hạn chế (ví dụ chặn federated access, thu hồi token, network restriction theo threat model) nếu có khả năng.

### Thiết kế sự kiện lifecycle có integrity

~~~json
{
  "event_id": "idlife-409",
  "subject_ref": "usr-148",
  "tenant_ref": "org-71",
  "event_type": "identity.deactivate",
  "effective_at": "2026-12-03T08:00:00Z",
  "source": "trusted-hr-lifecycle",
  "subject_version": 27,
  "change_ref": "offboard-902"
}
~~~

JSON này là **metadata mẫu, không phải proof**. Consumer cần xác minh **nguồn sự kiện, quyền producer, tenant/subject mapping, version, integrity và replay**, không nhận `source` do caller tự khai làm bằng chứng. Nếu subject_version=26 đến sau version=27 thì không được vô tình re-enable account.

### Pseudocode reconcile hiệu lực downstream

~~~python
def apply_offboarding(event, trusted_source):
    command = verify_lifecycle_event(event, trusted_source)
    if command is None:
        return reject_without_identity_mutation()

    with identity_store.transaction() as tx:
        state = tx.load_subject_for_update(command.subject_ref)
        if state is None or state.tenant != command.tenant_ref:
            return refuse_without_side_effect()
        if command.version <= state.lifecycle_version:
            return already_processed_or_stale()

        tx.mark_access_blocked(
            subject=state,
            lifecycle_version=command.version,
            reason_ref=command.change_ref,
        )
        tx.enqueue_revoke_outbox(
            subject_ref=state.id, lifecycle_version=command.version
        )
        tx.commit()

    # Downstream actions có retry, per-target evidence và
    # kiểm tra quyền hiệu lực; không coi 'message sent' là success.
    return schedule_downstream_reconciliation(command.subject_ref)
~~~

Không thể sử dụng một DB transaction cho toàn bộ SaaS/IdP/cloud. **Transactional outbox, at-least-once delivery, idempotency, per-target state và reconciliation** thường hữu ích; vẫn phải xử lý trường hợp downstream API trả thành công nhưng session còn hoạt động hoặc access chưa cập nhật.

### Thứ tự thao tác khi offboarding khẩn cấp

Trong sự kiện compromise/termination khẩn, thực hành phù hợp là **chặn khả năng tiếp tục truy cập ở control points quan trọng càng sớm càng tốt** rồi đối soát những hệ còn lại; không đợi hoàn tất việc xóa license hoặc chuyển file owner mới disable account. Thứ tự cụ thể phụ thuộc business continuity và threat model.

## 14. Privileged identity, break-glass và sự tách biệt control plane

Một operator có thể được quyền cập nhật policy, tạo service account, gán group, restore backup hoặc rotate key. Những quyền này có thể **thay đổi hệ thống phân quyền** và thường có blast radius lớn hơn quyền sử dụng ứng dụng.

### Phân biệt các đặc quyền

| Đặc quyền | Công việc hợp lệ | Rủi ro nếu gộp chung |
| --- | --- | --- |
| Identity operator | Provision/disable account thông thường | Tự cấp tenant/global admin và che dấu |
| Entitlement approver | Duyệt grant cho resource đã định | Tự cấp và tự duyệt |
| Credential/key manager | Quản lý key lifecycle, grants theo vai trò | Dùng quyền quản trị để decrypt dữ liệu |
| Application operator | Restart, deploy, cấu hình workload | Tắt PEP, đổi issuer/audience, tải secrets |
| Database administrator | Backup/migration và vận hành DB | Đọc mọi tenant rồi xuất dữ liệu |
| Security auditor | Xem bằng chứng/audit | Sửa/xóa log hoặc grant admin |
| Break-glass responder | Khôi phục trong sự cố khẩn theo runbook | Quyền thường trực, không approval, không hậu kiểm |

Một identity **có quyền tạo administrator mới** có thể gây tác động tương tự administrator dù không trực tiếp thuộc nhóm admin. **Privileged access review phải xem cả các quyền gián tiếp**, như quyền sửa IdP mapping, CI pipeline, workload service account, trust policy hoặc network route.

### Quy trình khẩn cấp không phải cờ bypass

~~~text
Emergency request
  -> Verify operator and specific incident
  -> Strong re-authentication and approval as applicable
  -> Issue time-bound, scoped role
  -> Continuous monitoring/audit of privileged actions
  -> Expire/revoke role and sessions
  -> Independent post-incident review
~~~

Break-glass account có thể cần cơ chế hoạt động khi IdP chính gặp sự cố, nhưng phải **cách ly credential, hạn chế nguồn sử dụng, bảo vệ mạnh, kiểm tra định kỳ và audit**. Không đặt global admin password hardcode trong ứng dụng để “tránh mất quyền”; không cho session emergency kéo dài sau khi sự cố kết thúc.

### Quyền quản trị danh tính cũng có lifecycle

Thời hạn JIT, approver, MFA method, resource scope, reason, ticket, reviewer và trạng thái thu hồi phải được lưu theo policy. Khi operator rời nhóm, cần xem xét **standing privileges lẫn các privileged sessions và machine identities do họ sở hữu**.

## 15. Multi-tenant identity: chuyển tổ chức, đổi domain và tài khoản bị tái cấp

Trong SaaS B2B, một user có thể thuộc nhiều tenant với vai trò khác nhau. Nếu dựa trên email domain hoặc chỉ một `user_id` trên mọi tổ chức mà không quản lý membership đúng, hệ thống có thể:

- Đưa người dùng sang tenant mới và vẫn giữ grant tenant cũ.
- Tái cấp email/domain cho người khác nhưng dùng lại quyền được gắn với email cũ.
- Gộp hai account có cùng email ở các IdP khác nhau rồi union quyền.
- Chấp nhận token của organization A để thực hiện action ở B.
- Giữ API key từng cấp cho một organization sau khi membership bị thu hồi.

### Mô hình identity và membership

~~~text
Global Subject ID (stable, non-recycled)
  + Authenticator bindings (issuer/subject/device)
  + Tenant Memberships:
      Tenant A -> Member -> orders.read scoped
      Tenant B -> Approver -> approval scoped
  + Session and token scopes
  + Per-tenant grants, expiry and review
~~~

Không mặc định **global user** được hợp tất cả quyền từ mọi tenant khi một request thiếu tenant context. Mỗi protected operation cần lựa chọn tenant đáng tin và xác nhận membership, action, resource ownership. Tenant admin A không có quyền reset authenticator/role thuộc B trừ khi chính sách B cho phép.

### Tenant lifecycle ảnh hưởng identity lifecycle

Khi tenant được **offboard, sáp nhập, đổi IdP hoặc chuyển domain**, cần xét các identity:

1. Membership của mọi user, guest, service account và delegated app.
2. SSO federation trust và mapping issuer/subject của tenant.
3. API keys, webhook credentials, machine-to-machine integration.
4. Data ownership và quyền shared datasets/cross-tenant collaboration.
5. Session/cache/authorization policy đang giữ tenant mapping cũ.
6. Các job đang chạy, file exports và signed URLs đã phát theo tenant.
7. Retention/audit và xử lý tài khoản nếu user thuộc nhiều tenant.

**Xóa tenant A không đồng nghĩa xóa toàn bộ global user U** nếu U vẫn có membership hợp lệ ở B; ngược lại, việc U còn ở B **không cho phép giữ quyền hoặc dữ liệu của A**.

### Chống identity collision và account takeover

Sử dụng định danh nội bộ ổn định, không tái sử dụng; trong federation liên kết **issuer + subject** theo contract đáng tin, xem email là thuộc tính thay đổi. Khi đổi IdP, phải xác thực **mapping migration** bằng quy trình được duyệt, tránh tự nối account chỉ vì cùng email. Những trường hợp guest/external identities cần đặc biệt chú ý vì nhà quản trị nguồn email có thể thay đổi.

## 16. Identity failures: fail secure nhưng vẫn có phương án khôi phục

Identity infrastructure là dependency nhạy cảm. Nếu IdP, policy engine, SCIM connector, KMS hoặc session store lỗi, hệ thống không được tự cho phép thao tác bảo vệ dưới danh nghĩa “duy trì availability”.

| Tình huống | Anti-pattern | Hành vi an toàn |
| --- | --- | --- |
| IdP không phản hồi khi login | Cho login với bất kỳ email tự khai | Không tạo authenticated session từ claim chưa được kiểm chứng |
| JWKS/key rotation gặp lỗi | Tắt signature validation | Chỉ sử dụng trust keys/TTL đã được kiểm soát; deny khi không thể xác minh |
| Token hết hạn | Bỏ qua `exp` vì clock/network lỗi | Từ chối hoặc refresh bằng nguồn đáng tin theo policy |
| SCIM disable downstream timeout | Đánh dấu completed và bỏ qua | Giữ Partial/Retry/Escalate; chặn đường rủi ro cao |
| Authorization PDP lỗi | Dùng cache Permit vô hạn hoặc default allow | Không thực hiện protected action thiếu valid authority |
| Revocation store không khả dụng | Chấp nhận mọi token vì chữ ký còn đúng | Hành vi theo policy rủi ro; deny protected action nếu trạng thái bắt buộc không xác minh |
| MFA recovery thất bại | Helpdesk cấp admin login tạm không kiểm chứng | Recovery workflow có kiểm soát, không hạ bảo đảm tùy tiện |
| Workload token/cert hết hạn | Dùng static global admin key | Renew đúng grant hoặc tạm ngừng protected operation |
| Role mapping thiếu tenant | Chọn tenant mặc định/toàn hệ | Không cấp quyền trên tài sản bảo vệ |
| Identity lifecycle event đến sai thứ tự | Re-enable subject theo sự kiện cũ | Version/sequence/cas, reject stale event |
| Admin mất SSO | Bật permanent bypass | Break-glass giới hạn với audit và kiểm tra độc lập |

### Khi nào có thể sử dụng cache?

Cache **identity/entitlement/authorization** có thể hợp lý để giảm phụ thuộc mạng. Điều kiện là có **scope, phiên bản, TTL, cơ chế invalidation và rủi ro thu hồi được chấp nhận**. Chẳng hạn dữ liệu public có thể tiếp tục phục vụ khi IdP không khả dụng, còn API hoàn tiền phải dừng nếu không xác minh được người thực thi và approval.

Không có quy tắc mặc định “mọi token bị revoke ngay”: cần ghi **cửa sổ tồn tại tối đa của session/token/grant**, điểm kiểm tra và SLA thu hồi cho từng loại rủi ro.

## 17. Threat model cho vòng đời: tấn công vào transition chứ không chỉ login

Sử dụng nhóm STRIDE hoặc abuse cases theo dòng đời để hỏi đâu là lối tăng quyền. Ví dụ:

| Giai đoạn | Tình huống lạm dụng | Kiểm soát |
| --- | --- | --- |
| Invitation | Attacker đoán/đánh cắp link mời, vào sai tenant | One-time/short-lived invitation, identity/tenant binding |
| Registration | Account mass creation, fake identities | Rate limits, risk checks, proofing phù hợp |
| Account linking | Tái cấp email để chiếm account cũ | Verified issuer/subject, reauth/approval |
| Authenticator enrollment | Attacker thêm passkey của mình vào account victim | Step-up, notification, protected session |
| Password/MFA recovery | Social engineering helpdesk | Approved recovery proof, audit, independent checks |
| Token issuance | Token sai audience hoặc wildcard scope | Issuer/audience/scope validation |
| Authorization assignment | Self-approve global admin role | SoD, owner-based grants, JIT |
| Role change | Stale grants, dual roles vi phạm SoD | Revoke old entitlements, recertify, effective access tests |
| Federation/SCIM | Fail sync hoặc IdP spoofing | Source authentication, versioning, reconciliation |
| Offboarding | SSO disabled nhưng PAT/session còn dùng | Full credential/session/access inventory và revoke |
| Workload provisioning | Low-trust CI branch assume production role | Deployment identity trust, IAM conditions |
| Credential rotation | Old key không bị thu hồi | Expiry/revoke evidence, consumers, deprecate |
| Rehire | Account cũ và grants cũ tự bật lại | New onboarding proof + fresh grants |
| Backup/restore | Identity store restore bản active cũ | Reconcile with lifecycle/revocation state |
| Emergency access | Permanent break-glass hoặc xóa audit | Strong MFA, JIT, audit, post-review |

### Sự khác biệt giữa sự cố authentication và authorization

**Authentication compromise:** attacker có được authenticator/token của subject hoặc tạo session giả. Cần thu hồi sessions/credentials, kiểm tra thay authenticator, điều tra lạm dụng.

**Authorization compromise:** subject được xác thực đúng nhưng có role/grant vượt quyền do policy, mapping, group hoặc connector. Chỉ reset password **không sửa** quyền sai. Cần thu hồi grant, kiểm tra side effects, nguồn cấp và quyền gián tiếp.

**Lifecycle compromise:** workflow dùng dữ liệu cũ hoặc sai nguồn khiến account được bật lại sau khi nghỉ, hoặc merge nhầm user/tenant. Cần sửa nguồn sự thật, version, transition guard và đối soát nhiều hệ.

## 18. Evidence, observability và chỉ số quản trị lifecycle

Một hệ thống có thể chứa nhiều trạng thái “disabled” trong các bảng khác nhau nhưng vẫn chưa chứng minh **đã thu hồi quyền thực tế**. Bằng chứng cần kết nối yêu cầu, chủ thể, policy, target và kết quả.

### Audit record minh họa

~~~json
{
  "event_type": "identity.access.revoked",
  "lifecycle_change_ref": "offboard-902",
  "subject_ref": "usr-148",
  "tenant_ref": "org-71",
  "source_version": 27,
  "target_system": "billing-saas",
  "action": "revoke-entitlement",
  "entitlement_ref": "billing-approver",
  "outcome": "confirmed",
  "checked_at": "2026-12-03T08:03:15Z",
  "policy_version": "access-41"
}
~~~

Không ghi **password, MFA recovery secret, private key, raw token, PII không cần thiết** vào audit. ID, role và tên hệ thống cũng có thể nhạy cảm; áp IAM, retention và chống sửa/xóa không có quyền với kho audit.

### Chỉ số và giới hạn

| Chỉ số | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| Provisioning latency | Từ approval tới entitlement hiệu lực | Chỉ nhìn connector 200, chưa test quyền thực |
| High-risk revoke latency | Từ termination/risk event tới việc chặn action nhạy cảm | Dùng time-to-IdP-disable thay vì time-to-PEP-deny |
| Unresolved downstream targets | Số vendor/app chưa xác minh thu hồi | Bỏ legacy accounts khỏi mẫu số |
| Orphan machine identities | Identity không có business/deployment owner hợp lệ | Chỉ dựa last-login; automation vẫn chạy |
| Expired grants still effective | Quyền hết hạn mà còn thực thi | DB/cache/session chưa đồng bộ |
| Access review coverage | Tỷ lệ entitlements được review theo lịch | Reviewer bấm duyệt tất cả không chứng minh least privilege |
| Authenticator reset anomalies | Thay MFA/recovery không thường lệ | False positives; cần policy điều tra và bảo mật dữ liệu |
| Long-lived credential exposure | Số static keys tồn tại ngoài chính sách | Không bao phủ secret copies trong CI, logs, vendor |
| Break-glass use | Quyền khẩn cấp và thời gian tồn tại | Có thể thiếu audit ở thời điểm IdP outage |

### Không tuyên bố “100%” khi chưa kiểm kê đầy đủ

Một chỉ số `100% revoked` chỉ đúng nếu đã biết toàn bộ **IdP accounts, local app accounts, SCIM targets, PATs, service accounts, cloud roles, DB sessions, vendor accounts và delegated grants** liên quan. Khi một hệ thống chưa thể truy xuất trạng thái, phải ghi **Unresolved**; không được tự tính là không có quyền.

### Phương án giám sát

- Correlation ID nối event từ HR/tenant owner → orchestration → IdP/SCIM → PEP → target application.
- Theo dõi thời gian từ grant/revoke được phê duyệt tới **effective access**.
- Alert khi reactivation bất thường, nhiều MFA resets, consent/grants tăng đột biến hoặc account bị disable còn hoạt động.
- Dùng **định danh ổn định và pseudonymous references** trong telemetry; không cần đưa full thông tin cá nhân vào mọi log.
- Thử hàng tháng/quý theo policy với **principal test và hệ thống thật**, không chỉ nhìn logs từ upstream.

## 19. Quy trình review Identity lifecycle trước khi triển khai

Khi một sản phẩm muốn tích hợp IdP mới, mở tenant SSO, tạo một machine identity hoặc thêm quyền admin, cần review các **transition và đường thực thi**, không chỉ UI login.

### Bước 1 — Lập danh mục identity và tài sản

Với mỗi nhóm principal, ghi:

- **Human:** nhân viên, contractor, guest, khách hàng, tenant admin, support và privileged operator.
- **Non-human:** deployment workload, service account, CI/CD, vendor integration, webhook, bot, thiết bị và break-glass.
- **Tài sản:** application accounts, sensitive resources, group membership, DB roles, cloud permissions, KMS grants, session/tokens, vendor access, identity attributes và audit.

**Không trộn subject ID của user với ID của credential hoặc session.** Một subject có nhiều credential và session; một workload có thể có nhiều deployment instances nhưng cùng principal hoặc vai trò được quản lý.

### Bước 2 — Vẽ nguồn thẩm quyền cho từng thuộc tính

Đối với account state, employment state, tenant membership, resource ownership, group/role, approval, authenticator và token revocation, ghi rõ **nguồn dữ liệu nào có trách nhiệm cấp/cập nhật**, ai xác minh và phiên bản nào. Không dùng email domain hoặc header tenant do client tự khai thay cho một registry đã được xác minh.

### Bước 3 — Vẽ lifecycle transitions và điểm side effect

~~~text
Requested -> Verified -> Active -> RoleChanged/Suspended
                               -> Deprovisioning -> Disabled/Retired

Song song:
  Authenticator -> Enrolled/Rotated/Revoked
  Session       -> Created/Refreshed/Expired/Revoked
  Grant         -> Requested/Approved/Effective/Expired/Revoked
  Workload      -> Created/Deployed/Rotated/Retired
  Downstream    -> Pending/Applied/Verified/Partial/Failed
~~~

Với mỗi transition, xem **entry points**: UI, HR events, admin API, SCIM, scripts, queue, CI, vendor, recovery workflow, break-glass. Điểm nào có thể sửa **quyền hoặc authenticator** phải có PEP/authority riêng.

### Bước 4 — Xác minh ranh giới với data/control plane

- Identity Provider có thẩm quyền khẳng định những thuộc tính nào?
- Application PEP có kiểm tra action/resource/tenant hoặc chỉ tin role claim?
- Quyền cloud/DB/KMS có bị ràng buộc vào đúng workload và environment?
- Provisioning connector có thể cấp global admin hay đọc secret ngoài mục đích không?
- Có direct path không qua SSO (local password, old API key, SSH/VPN, database user)?
- Vendor/local apps có phiên riêng hoặc API key của người dùng không?
- Admin có thể tự sửa policy và audit để che thao tác cấp quyền không?

### Bước 5 — Định nghĩa failure và reconciliation

Ghi cách xử lý khi:

| Sự kiện lỗi | Kết quả phải được xác định |
| --- | --- |
| HR/tenant event thiếu subject ID, sai tenant, đến trễ | Không áp thay đổi trái account; retry/triage theo policy |
| IdP/SCIM timeout | Không đánh dấu thành công; per-target status rõ |
| Grant chưa được duyệt | Không cấp role nhạy cảm do default policy |
| Authenticator recovery không xác minh được | Không cấp session/đổi MFA ngoài thẩm quyền |
| Revocation state chưa đồng bộ | Chặn protected actions theo risk/expiry contract, không fail-open |
| Token/cert rotation thất bại | Không fallback sang admin credential/static secret toàn hệ |
| Downstream vendor không báo hiệu lực | Trạng thái Unresolved và escalation/compensating controls |
| Rehire sau deactivation | Không tự tái cấp entitlement cũ; đánh giá như workflow mới |

### Bước 6 — Thiết kế verification ở nơi thực thi

Một request **disable account** được API trả 200 không chứng minh đã xong. Hãy thử bằng **token/session/grant thật của principal test** trên API hoặc tài sản đích, xác minh bị Deny theo policy sau thời hạn đã định. Đối với workload, thử sử dụng role/key cũ trên DB/KMS/cloud. Đối với vendor, dùng API query account state và test access được cho phép trong phạm vi có thể.

### Bước 7 — Ghi evidence và ADR

Chốt **đường chưa chứng minh**, owner, SLA, false positive/negative, hiệu lực của token đã cấp, fallback/break-glass và tradeoff availability–security. Không tuyên bố production compliant chỉ từ source code hoặc schema state machine.

## 20. Ma trận kiểm thử Identity lifecycle

Các ca dưới đây sử dụng tài khoản thử, identity/workload test, tenant A/B và môi trường được cấp phép. Không tiến hành xóa/disable account thật hoặc phá KMS/IdP production ngoài quy trình được cho phép. **Từng ca cần quan sát quyền hiệu lực, không chỉ response của provisioning API.**

| Mã | Tình huống | Kết quả/bằng chứng mong đợi |
| --- | --- | --- |
| I01 | User mới được mời vào tenant A đúng phạm vi | Invitation hợp lệ, không cấp quyền nhạy cảm trước enrollment/approval |
| I02 | Invitation hết hạn hoặc đã dùng bị replay | Không tạo/activate account hoặc grant lần nữa |
| I03 | Invitation dành cho A được gửi để tham gia B | Tenant binding ngăn mở membership trái quyền |
| I04 | User tự khai email domain thuộc doanh nghiệp | Không tự nhận quyền tenant admin qua domain tự khai |
| I05 | Hai IdP có user cùng email nhưng subject khác | Không tự merge account/union entitlements |
| I06 | User thay địa chỉ email được dùng làm login | Internal subject và grants ổn định, không nhầm account |
| I07 | Email cũ được tái cấp cho người khác | Người mới không nhận quyền/account cũ |
| I08 | User liên kết social/enterprise login khi session bị lạm dụng | Reauth/step-up/linkage kiểm soát account takeover |
| I09 | User A có quyền Read đúng order A | Permit đúng data fields, không từ chối sai chức năng hợp lệ |
| I10 | User A đổi order/tenant sang B | Resource/tenant authorization tại PEP từ chối |
| I11 | Role mới được cấp nhưng thiếu required approval | Không có entitlement hiệu lực trái quy định |
| I12 | Role mới xung đột SoD với role cũ | Transition loại bỏ/kiểm soát quyền kết hợp trái policy |
| I13 | Employee chuyển từ Support sang Finance | Grants cũ được thu hồi, quyền mới đúng phạm vi |
| I14 | Role bị thu hồi nhưng JWT cũ còn hạn | Hành vi phù hợp TTL/revocation contract, không hứa sai |
| I15 | App session còn tồn tại sau IdP account disable | App session/access theo policy bị chặn hoặc hết trong cửa sổ đã định |
| I16 | Refresh token đã revoke được dùng lại | Không cấp access mới; phát hiện reuse nếu hệ thống hỗ trợ |
| I17 | API key/PAT gắn user đã offboard | Không còn quyền truy cập API sau SLA thu hồi |
| I18 | Cloud/DB role của user đã nghỉ vẫn tồn tại | Effective grants không còn hoặc status unresolved có remediation |
| I19 | Local password trong legacy app vẫn dùng sau SSO disable | Đường bypass được vô hiệu hoặc kiểm soát tương đương |
| I20 | SCIM disable connector trả timeout | Không đánh dấu Completed; retry/escalation rõ |
| I21 | SCIM event version cũ đến sau deactivation mới | Không re-enable user hoặc role cũ |
| I22 | Downstream SaaS đã nhận lệnh disable nhưng chưa cắt session | Reconciliation phát hiện trạng thái chưa hiệu lực |
| I23 | Account được rehire/reactivate | Fresh proof/grants, không tự mở lại admin access cũ |
| I24 | User bị suspend do nghi compromise | Sessions/authenticators/API tokens được xử lý theo risk workflow |
| I25 | Thêm passkey mới vào account admin | Reauth/step-up, notification và audit bắt buộc |
| I26 | Helpdesk thử recovery chỉ dựa trên email mới đổi | Không cho takeover khi chưa đủ proof/approval |
| I27 | TOTP/SMS bị phishing relay giả lập trong test được phép | Mức bảo đảm phù hợp và step-up cho action rủi ro cao |
| I28 | Token hợp chữ ký nhưng sai issuer hoặc audience | Không chấp nhận identity/role sai trust boundary |
| I29 | Access token hết hạn/thiếu signature hợp lệ | Không tạo authenticated principal hoặc Permit |
| I30 | IdP/JWKS timeout hoặc cache expired | Không mặc định bỏ xác minh cho protected API |
| I31 | Authorization PDP trả Deny/Indeterminate/NotApplicable | Không tạo protected side effect |
| I32 | Identity/revocation state store không phản hồi | Guard tuân thủ fail-secure policy, không cấp quyền rộng |
| I33 | User A dùng token có scope của A ở tenant B | Tenant-bound authz chặn |
| I34 | User có quyền nhiều tenant chọn sai context | Không union quyền hoặc mặc định any-tenant |
| I35 | Tenant A bị offboard, user vẫn ở B | Thu hồi grants A mà không vô hiệu quyền B hợp lệ |
| I36 | Workload lạ tự gửi X-Service-Name=trusted | Không giả mạo workload identity |
| I37 | CI từ branch không được duyệt yêu cầu prod IAM role | Deployment/federation trust policy từ chối |
| I38 | Service account của staging gọi production KMS | Sai environment/key/action grant bị từ chối |
| I39 | Workload cert/token hết hạn | Renew đúng grant hoặc Deny; không fallback static admin key |
| I40 | Service account owner rời tổ chức | Identity được reassign có review hoặc retire; không orphan |
| I41 | Static API key rotate, consumer vẫn dùng key cũ | Key cũ hết hiệu lực theo kế hoạch; evidence tại API đích |
| I42 | Một role có quyền tạo admin group dù không thuộc nhóm admin | Review phát hiện quyền nâng đặc quyền gián tiếp |
| I43 | Admin thử tự cấp và tự duyệt production export role | SoD/approval hoặc compensating control đúng policy |
| I44 | Break-glass kích hoạt rồi hết hạn | JIT scope, audit/hậu kiểm và revoke effective |
| I45 | Operator account bị offboard nhưng emergency session còn | Session/role khẩn cấp được xử lý riêng |
| I46 | Queue lifecycle event bị replay hoặc sửa tenant | Provenance/version/scope ngăn mutate sai account |
| I47 | Connector provisioning credential bị lộ giả lập | Blast radius giới hạn bởi app/resource policy và kiểm soát admin |
| I48 | Identity DB restore bản snapshot trước khi user bị disable | Reconciliation giữ trạng thái access mới nhất, không mở lại |
| I49 | Dormant human account nhưng PAT còn được dùng | Inventory/activity nhận diện non-interactive access |
| I50 | Access review chứng nhận quyền nhưng policy đổi ngay sau | Reviewer data, effective grants và drift detection phối hợp |
| I51 | Logout app A khi app B còn session | Hành vi minh bạch theo SLO/global logout policy, không hứa quá |
| I52 | Signed URL hoặc delegated grant sống sau user disable | Xử lý theo capability/revoke/expiry contract, không lộ file trái quyền |
| I53 | Job đã tạo trước offboarding chạy sau đó | Execution authority/transaction policy kiểm tra đúng |
| I54 | Thử role đúng quyền tiếp tục làm tác vụ đã phê duyệt | Permit trong phạm vi, không làm hỏng chức năng nghiệp vụ |

### Kịch bản kiểm thử race theo thời gian

~~~text
T0  User U đăng nhập, nhận access token và app session.
T1  U được quyền xem report của tenant A.
T2  Offboarding event hợp lệ được áp ở authoritative source.
T3  IdP disable account nhưng app session và PAT vẫn tồn tại.
T4  U thử API bằng access token cũ, session cookie và PAT.
T5  Connector SaaS trả "accepted" nhưng app khác vẫn active.
T6  Reconciliation chạy và xác minh quyền thực tế.

Cần ghi:
  - thời gian T2 -> PEP từ chối protected action;
  - session/token nào còn dùng, vì sao;
  - trạng thái per-target và escalation;
  - điều kiện release/khắc phục.
~~~

**Không đánh giá đạt chỉ vì IdP trả “disabled”.** Kiểm tra **API, DB, cloud, vendor và user-facing sessions** theo các đường được biết. Mỗi đường chưa quan sát được phải có owner, limitation và kế hoạch test/mitigation.

### Bằng chứng phải có cả Permit và Deny

- **Deny:** account disabled không tạo export/refund/payment, không đọc DB ngoài quyền, không dùng cloud role cũ, không cấp token mới.
- **Permit:** nhân viên mới có thể dùng ứng dụng baseline; người được duyệt có đúng quyền tài nguyên, workload mới rotate không downtime theo mục tiêu.
- **Failure:** SCIM/PDP/IdP offline không làm mở quyền, manifest báo partial chính xác, job retry idempotent.
- **Concurrency:** role thay giữa một request, session/permission cache, HR events out-of-order và rehire không gây privilege resurrection.
- **Observability:** audit đủ nguồn/target/version/action/outcome nhưng không chứa authenticator secrets.

### Kiểm tra thu hồi ở điểm thực thi

Ví dụ kiểm thử **effective access** bằng subject test:

~~~text
Given: subject U có grants g1/g2 ở app A, app B và DB.
When:  verified offboarding event version=27 được commit.
Then:
  New SSO login = denied.
  Existing app sessions/tokens = denied hoặc hết trong hạn đã định.
  DB/cloud/KMS operations ngoài quyền = denied.
  Downstream app grants = removed/disabled và verified.
  Any failed connector = Partial, không báo Completed.
  Stale event version=26 = no reactivation.
  Audit = change reference, owner, target outcomes, timestamps.
~~~

**Giới hạn:** test một tập principal và target hữu hạn không chứng minh mọi tài khoản ngoài inventory đã thu hồi. Kết hợp access inventory, connector coverage, token/key lists, direct routes và kiểm toán đợt định kỳ.

## 21. Bài thực hành tổng hợp: Identity lifecycle cho SaaS đa tenant

### Bối cảnh giả định

Một SaaS bán hàng phục vụ tổ chức **A, B, C** có nhân viên, customer users, external partners, operator và nhiều service accounts. Hệ thống gồm:

- **HR/Contract system:** quản lý trạng thái nhân viên và đối tác nội bộ.
- **Enterprise IdP:** cấp SSO qua OIDC, một số khách sử dụng SAML với IdP riêng.
- **Identity Governance/SCIM connector:** provision accounts và groups cho ứng dụng và vendor.
- **Orders/Payments/Reporting:** APIs có gateway JWT validation, data per tenant.
- **Application session store:** cookies/session riêng, TTL dài hơn access token.
- **Cloud IAM/DB/KMS:** service accounts, API keys, DB users, key grants.
- **CI/CD:** runner có thể deploy workload và cấp một số service roles.
- **Legacy Support Portal:** cho phép đăng nhập local password và tạo personal access token.
- **Email/Analytics SaaS:** các vendor có local accounts được provision qua API.
- **Emergency Admin:** một account khẩn cấp có global privileges.

Nhóm Security nhận thấy 12 vấn đề:

1. Mọi user được gán `user_id=email`; email có thể đổi hoặc tái cấp.
2. Khi đăng ký SSO enterprise, app tự merge account nếu email từ hai IdP giống nhau.
3. Invitation vào tenant B không bị ràng buộc đúng organization ID.
4. Khi nhân viên Support chuyển sang Finance, workflow **chỉ thêm** role Finance, không xóa Support.
5. Refund approver role có thể do chính người yêu cầu tự duyệt qua admin UI.
6. SSO disable không chấm dứt session trên Orders và refresh token của Reporting.
7. Legacy Support Portal còn local password và PAT sau khi account IdP bị disable.
8. SCIM connector trả HTTP 202 nhưng orchestration báo toàn bộ targets đã deprovision.
9. Service account của Report Worker dùng long-lived credential có quyền đọc mọi tenant/KMS key.
10. CI runner của mọi branch có thể assume role production deploy.
11. Khi PDP/IdP lỗi, API fallback tới `role=internal_user` và cho phép export.
12. Emergency Admin là tài khoản chung, password giữ trong tài liệu team và không audit individual actor.

**Mục tiêu thiết kế:** một user hoặc workload chỉ có những quyền cần cho việc được phê duyệt, trong khoảng thời gian cần thiết. Khi thẩm quyền thay đổi hoặc mất, các đường truy cập thực tế phải bị hạn chế theo rủi ro/SLA đã đặt, không chỉ thay một trạng thái trong IdP.

### Phần A — Xây identity inventory và trust model

Tạo một bảng gồm ít nhất:

| Identity class | Source thẩm quyền | Ví dụ tài sản/entitlements | Thời điểm review/revoke |
| --- | --- | --- | --- |
| Employee human | HR + tenant/app governance | Workspace, Orders, Finance | Join/move/leave, role review |
| External contractor | Contract registry + sponsor | Support tools có scope/expiry | Contract end, owner change |
| Customer user | Tenant IdP/registration + tenant registry | Order data thuộc organization | Membership change, account closure |
| Privileged operator | IAM/Security + approval workflow | Production policies, KMS grants | JIT expiry, incident, role change |
| Reporting worker | Workload identity control plane | Tenant-bound report generation | Deployment, rotate, retire |
| CI deployer | Build/release provenance | Specific environment deploy | Pipeline/branch trust change |
| Vendor integration | App owner + vendor IAM | Data sync, notifications | Contract/credential rotation |
| Emergency account | Security/incident authority | Limited incident recovery | Emergency expiry và hậu kiểm |

Sau đó vẽ DFD: **source → IdP/IGA → applications/PEP → DB/KMS/vendor**, song song các đường **SCIM, sessions, tokens, CI và direct legacy access**. Mỗi mũi tên phải ghi identity, grant, nguồn chứng cứ, thời hạn và hành vi lỗi.

### Phần B — Thiết kế state machines

Viết state machine riêng cho:

1. **Human identity:** Requested → Verified → Active → Moved/Suspended → Deprovisioning → Disabled/Retired.
2. **Application entitlement:** Requested → Approved → Effective → Expired/Revoked → VerifiedRemoved.
3. **Authenticator:** PendingEnrollment → Active → Rotated/Compromised → Revoked.
4. **App session/refresh token:** Issued → Active/Rotated → Expired/Revoked.
5. **Workload identity:** Proposed → Approved → Deployed → Rotating → Retired.
6. **Downstream deprovision:** Initiated → Sent → Verified/Partial/Escalated.

Với mỗi transition, chỉ rõ **actor có thẩm quyền, precondition, side effect, version/idempotency, failure behavior, audit**.

### Phần C — Sửa onboarding và account linking

Đề xuất một thiết kế:

- Dùng **stable subject ID không tái sử dụng**, không dựa vào email làm khóa quyền.
- Liên kết SSO theo **issuer/subject và tenant mapping đáng tin**; không auto-merge chỉ vì email match.
- Invitation có scope/TTL, ràng buộc tenant và role được người có quyền mời phê duyệt.
- Authenticator enrollment/recovery dùng security checks phù hợp, không để email-change trở thành bước takeover.
- JIT-provisioned account có baseline scope nhỏ; quyền admin/exports cần approval riêng.

Giải thích vì sao user có quyền ở A và B **không đồng nghĩa request thiếu tenant được quyền hợp tất cả grants**.

### Phần D — Thiết kế JML, session revoke và SCIM

Mô tả workflow cho hai tình huống:

**Tình huống 1 — Role mover:** Bob đang là Support của tenant A, chuyển sang Finance và được yêu cầu trở thành refund approver. Hệ thống phải thu hồi các grants cũ không còn cần, xét SoD và re-evaluate sessions/tokens; không “cộng quyền” vô hạn.

**Tình huống 2 — Urgent leaver:** một contractor bị chấm dứt hợp đồng giữa phiên; IdP bị lỗi một phần, một SaaS không đáp ứng API disable. Cần chặn đường rủi ro cao, bắt đầu revoke IdP/app sessions/tokens/PAT/cloud grants, theo dõi trạng thái connector Partial và escalation. Không đợi vendor xong mới làm các bước khác.

Tạo một **per-target revocation manifest**:

~~~yaml
offboarding:
  change_id: offboard-902
  subject_ref: usr-148
  tenant_ref: org-71
  lifecycle_version: 27
  requested_by: trusted-contract-source
  high_risk_access_blocked: true
  targets:
    idp: verified-disabled
    orders-app-sessions: verified-revoked
    reporting-refresh-tokens: verified-revoked
    support-portal-pat: retry-required
    cloud-iam: verified-revoked
    email-saas: pending-confirmation
  overall_status: partial
  owner: identity-governance
~~~

Đây là **mẫu dữ liệu, không phải bằng chứng thực thi**. Hãy đề xuất cách kiểm tra effective grants của từng target, hạn xử lý và việc không tái tạo quyền khi event cũ đến sau.

### Phần E — Workload identity và CI

Sửa Report Worker và CI:

- Worker dùng **workload identity có hạn và scope đúng dataset/tenant** hoặc một kiến trúc thực thi có PEP theo mỗi job, thay long-lived admin key.
- Service account có owner, deployment reference, expiry/review, audit và quy trình rotate/retire.
- CI deploy role chỉ được assume từ **trusted workflow/ref/environment** đã được phê duyệt; job từ branch không tin cậy không truy cập credential production.
- Workload API token/cert không tự mang quyền người dùng cuối; job export vẫn cần **execution authority** và resource checks riêng.
- Khi đổi workload image/service account, review lại identity binding, grants và trust boundaries.

### Phần F — Kiểm thử và đánh giá before/after

Chọn ít nhất **18 ca I01–I54**, bắt buộc bao gồm:

- Account linking với hai issuer cùng email.
- Tenant invitation và user A cố dùng token của A ở B.
- Mover giữ role cũ gây vi phạm SoD.
- Urgent offboarding nhưng app session/PAT còn hoạt động.
- SCIM trả accepted nhưng downstream chưa disable.
- Token hợp chữ ký nhưng sai audience hoặc hết hạn.
- Recovery/MFA reset rủi ro cao.
- Workload/CI assume prod role sai.
- Emergency role được cấp, hết hạn và audit.
- PDP/IdP mất kết nối.
- Stale lifecycle event và restore từ backup trước deactivation.
- **Permit** hợp lệ cho user mới và workload được cấp quyền.

Đo ba thuộc tính trước/sau:

1. **Time to effective revoke:** từ sự kiện đã được xác minh tới khi API/DB/KMS/vendor thực sự từ chối theo policy.
2. **Privilege blast radius:** một user session, PAT hoặc workload credential bị lộ giả lập có thể dùng những grants nào?
3. **Unresolved targets:** số account/keys/sessions/vendor grants chưa đối soát, có owner/SLA không?

Không đưa ra con số SLA tùy tiện: chốt theo **độ nhạy tài sản và yêu cầu thực tế**. Với target bên ngoài không thể test trực tiếp, chỉ ghi bằng chứng có được và giới hạn, không khẳng định revoke tức thời.

### Phần G — Chọn kiến trúc

| Phương án | Cách triển khai | Điểm mạnh | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **A – Chỉ đồng bộ nhóm ở IdP** | Role app suy từ group claims, logout tự nguyện | Ít thành phần, dễ bắt đầu | Stale app sessions/tokens, local accounts, workload và vendor chưa được kiểm soát |
| **B – Identity governance + per-resource PEP + reconciliation** | Authoritative events, stable IDs, scoped grants, lifecycle orchestrator, sessions/revoke và target inventory | Có kiểm soát đa ứng dụng và bằng chứng access thực tế | Thêm integration, mapping, latency, retry, owner và monitoring |
| **C – B + tách mạnh machine identity/tenant/control plane** | Short-lived workload federation, separate KMS/roles/accounts theo vùng nhạy cảm | Giảm blast radius ở threat model rủi ro cao | Tăng vận hành, complexity, key/role management, recovery |

Lựa chọn **B làm nền tảng minh họa**, và cân nhắc **C** cho vùng có hậu quả cao. Không biến kiến trúc thành một identity “global root” cho mọi connector chỉ để dễ quản lý.

**Tiêu chí đạt:** bạn chứng minh được **không còn quyền trái hạn** qua cả đường interactive và non-interactive; thay đổi vai trò không tích lũy quyền; machine identity không tồn tại vô chủ; và những luồng được cấp quyền hợp lệ vẫn vận hành.

## 22. Mẫu Architecture Decision Record (ADR)

~~~text
ADR-SEC-IDENTITY-LIFECYCLE-005
Tên: Quản lý identity lifecycle xuyên human, workload và SaaS

Bối cảnh:
  Nền tảng SaaS nhiều tenant với SSO, local sessions, SCIM,
  Cloud/DB/KMS grants, CI identities và vendor accounts.
  Lỗi JML, token/session revoke và machine-key rotation có thể
  để quyền vượt scope sau role change hoặc termination.

Tài sản:
  Human identities, account recovery, authenticators,
  sessions/tokens, PII, business objects, production access,
  privileged credentials, customer/vendor systems và audit.

Trust boundaries:
  HR/Tenant Owner->IGA; IGA->IdP; IdP->App/Gateway;
  User->MFA Recovery; IGA->SCIM/Vendor; App->Resource PEP;
  Workload->Cloud/DB/KMS; Admin/CI->Identity Control Plane.

Threats:
  Email reuse/account collision; invitation misuse;
  recovery takeover; stale role/session/token; OAuth scope misuse;
  SCIM partial failure; machine-key sprawl; admin self-approval;
  event replay; reactivation after restore; wrong-tenant access.

Bất biến:
  L01-L10. Account/grants có source và owner đáng tin.
  Không tự union role/tenant hoặc auto-link theo email.
  Mỗi protected action có PEP action/resource/tenant.
  Mover thu hồi quyền cũ, leaver chặn active access theo policy.
  Downstream failure không bị báo completed.
  No default allow/admin credential fallback.

Phương án:
  A. Chỉ dựa group claims ở IdP và manual offboarding.
  B. Identity lifecycle state machine + authoritative source
     + per-target provisioning/reconciliation + revocation/session
     controls + scoped grants + periodic certification.
  C. B và tăng isolation bằng short-lived workload identities,
     separate roles/keys/tenant accounts cho miền rủi ro cao.

Quyết định minh họa:
  Chọn B làm baseline, C theo risk assessment.
  Stable subject ID không tái sử dụng; federation binding rõ.
  Joiner chỉ nhận baseline permission tối thiểu.
  Mover phải review xóa quyền cũ, xét SoD.
  Leaver chặn high-risk paths sớm và theo dõi per-target state.
  Token/session/grant revoke có expiry/SLA được công bố đúng.
  Machine identities có owner, TTL, scope, rotate/review.
  Break-glass JIT, MFA, audit và post-review theo policy.

Tradeoff:
  Tăng số connector, complexity và nhu cầu đối soát/giám sát.
  Recheck token/grants có chi phí/latency và ảnh hưởng availability.
  Short-lived credentials yêu cầu renewal and reliable identity infra.
  Vendor API có thể không hỗ trợ revoke gần tức thời.

Rủi ro tồn dư:
  Độ trễ thu hồi của tokens/sessions/vendor;
  shadow accounts chưa kiểm kê; dữ liệu đã tải khỏi hệ thống;
  admin/control plane tập trung; identity source compromise;
  backup restore hoặc old event tái mở quyền nếu guard lỗi.

Evidence:
  Identity inventory, entitlement catalog, trust matrix,
  JML transition logs, SCIM/vendor effective access checks,
  tests I01-I54, OAuth/SSO/session review, machine IAM grants,
  rotate/revoke tests, break-glass audit và reconciliation reports.

Release gate:
  Valid onboarding và Permit paths hoạt động.
  Không có bypass đã biết ở các đường được kiểm kê.
  Các quyền nhạy cảm được revoke trong policy/SLA đã định.
  Mọi target chưa xác minh có owner, hạn và mitigation.

Owner:
  Identity Engineering, IAM/Security, HR, Tenant Owners,
  Business App Owners, Platform/SRE, Compliance và Vendor Owners.
~~~

ADR là **mẫu học tập**, không phải chứng nhận môi trường production đã đạt yêu cầu. Khi áp dụng cần điền issuer, tenant model, IdP/SCIM providers, authn policies, actual TTL/revoke windows, IAM roles, status reconciliation, số liệu thực, các ngoại lệ và quy định áp dụng.

## 23. Checklist nghiệm thu thiết kế Identity lifecycle

### Danh tính và nguồn thẩm quyền

- [ ] Có inventory cho **human, customer, guest, contractor, workload, CI, device và break-glass identities**.
- [ ] Mỗi identity có **owner, mục đích, môi trường, tenant, nguồn chứng cứ và trạng thái vòng đời** phù hợp.
- [ ] Subject ID nội bộ ổn định, không tái sử dụng; email/phone chỉ là thuộc tính có thể thay đổi.
- [ ] Federation account linking không tự merge theo email; issuer/subject/tenant binding được xác minh.
- [ ] Invitation có resource/tenant/role scope và thời hạn; link không thể replay ngoài policy.
- [ ] Identity proofing và account recovery phù hợp rủi ro, không thu thập dữ liệu quá mức.
- [ ] Nguồn HR/tenant registry chỉ có quyền khẳng định thuộc tính được giao, không tự quyết định mọi entitlement.

### Cấp quyền, chuyển vai trò và thu hồi

- [ ] Tạo account tách biệt với cấp entitlement; baseline grant là **least privilege**.
- [ ] Privileged/data export grants có action/resource/tenant/purpose và expiry/review phù hợp.
- [ ] Workflow grant/revoke có authorized requester, approver, provenance, version và audit.
- [ ] Role mover **thu hồi grant cũ**, không chỉ cộng thêm role mới; kiểm tra SoD.
- [ ] Account disable không bị nhầm với **session/token/API key/DB/cloud/vendor access** đều đã bị vô hiệu.
- [ ] Deprovisioning có **per-target status** và xác minh effective grants; không coi HTTP 200/202 là bằng chứng hoàn tất.
- [ ] Stale, duplicate hoặc out-of-order lifecycle events không thể re-enable access ngoài ý muốn.
- [ ] Rehire/reactivation cần chứng minh subject và xét duyệt quyền mới; không khôi phục admin grants cũ mặc định.
- [ ] Deprovisioning partial có owner, cảnh báo, hạn và compensating controls phù hợp.
- [ ] Account closure và **data retention/deletion** có policy riêng, không xóa audit hoặc giữ quyền trái phép.

### Authenticator, sessions và federation

- [ ] Authenticator enrollment, replacement và account recovery có re-authentication/step-up theo rủi ro.
- [ ] Phương thức MFA được phân loại đúng; không tự gọi SMS/TOTP là phishing-resistant.
- [ ] Token validation kiểm tra signature/trust issuer, audience, expiry và các thuộc tính/giao thức bắt buộc.
- [ ] Application sessions, refresh tokens, PATs, OAuth grants và URL/capabilities có **cửa sổ hiệu lực/revoke được định nghĩa**.
- [ ] Logout/SSO/SLO semantics được mô tả và test thực tế, không hứa logout toàn hệ thống nếu không hỗ trợ.
- [ ] Các cache quyền có scope/version/TTL/invalidation; không sử dụng stale Permit vô hạn.
- [ ] Multi-tenant account không union quyền ngoài request context được xác minh.

### Workloads và control plane

- [ ] Không có service accounts dùng chung global admin không cần thiết; runtime/migration/CI identities được tách theo nhiệm vụ.
- [ ] Workload identities gắn với deployment/provenance, audience, action, resource và environment.
- [ ] Static credentials có inventory, owner, rotation, expiry và lịch retire; ưu tiên scoped short-lived credentials khi khả thi.
- [ ] CI pipeline/repository branch không tin cậy không thể assume production role.
- [ ] Orphan bots, dormant service accounts, old SSH keys và vendor integrations có lịch review.
- [ ] Privileged users không thể tự cấp–tự duyệt–tự che dấu bằng việc sửa audit nếu policy yêu cầu SoD.
- [ ] Break-glass có MFA/bảo vệ mạnh, quyền có hạn, theo dõi và hậu kiểm; không là bypass production thường trực.
- [ ] Khi identity/credential/PDP/SCIM lỗi, protected actions **không mặc định được cho phép**.

### Bằng chứng và vận hành

- [ ] Từng lifecycle transition được trace từ nguồn tới IdP, apps, cloud/DB/KMS và vendor.
- [ ] Đã test Permit, Deny, stale token/session, role change, compromised identity, recovery và offboarding.
- [ ] Với revoke, đã thử bằng **identity và quyền thật ở target**, không chỉ kiểm tra request status.
- [ ] Effective revoke window/SLA, connector lag và các ngoại lệ được công bố trung thực.
- [ ] Access certification đánh giá role hiệu lực và quyền gián tiếp, không chỉ group name/last login.
- [ ] Audit đủ subject/action/resource/target/version/outcome nhưng không chứa password, secret, raw token.
- [ ] Mọi direct/legacy/local-account path, vendor integration và emergency path đã được kiểm kê.
- [ ] ADR ghi rủi ro tồn dư, tradeoff latency/availability, quyền control plane và điều kiện release.

### Các câu hỏi quyết định trước release

Nếu câu trả lời của một trong các câu sau là “không rõ”, hãy ghi **Unresolved** kèm owner và phương án xử lý:

1. Một nhân viên bị offboard có thể còn sử dụng **session, PAT, DB user, cloud role hoặc vendor account** nào không?
2. Một workload có thể tạo lại credential/role đã thu hồi bằng quyền CI hoặc service-account administration không?
3. Một bản ghi từ IdP/SCIM cũ có thể **bật lại account** đã bị vô hiệu vì đến trễ không?
4. Account được liên kết theo **định danh nguồn ổn định** hay chỉ email có thể bị tái cấp?
5. Một user thuộc nhiều tenant có thể sử dụng **quyền của A để đọc resource B** không?
6. Nếu **IdP/PDP/SCIM** mất kết nối, đâu là những action vẫn được phục vụ và có chứng cứ authority nào?
7. Nếu một emergency principal bị chiếm, hậu quả tới đâu và **ai có thể thu hồi** nó?
8. Có thể chứng minh “đã revoke” bằng truy vấn hoặc thử quyền tại **đích cuối** không?

## 24. Câu hỏi tự đánh giá và kết luận

1. Identity lifecycle khác một màn hình login/logout ở những điểm nào?
2. Phân biệt **principal, account, authenticator, credential, session, entitlement và delegation** bằng một ví dụ.
3. Vì sao một employee account đã disable ở IdP vẫn có thể tiếp tục truy cập ứng dụng?
4. Sự khác biệt giữa **identity proofing** và **authentication** là gì?
5. Vì sao không nên dùng email làm immutable primary key cho việc phân quyền?
6. Khi hai IdP có cùng email, làm sao tránh merge nhầm subject và quyền?
7. Invitation vào tenant A cần ràng buộc những thuộc tính nào để không bị dùng ở B?
8. Tại sao enrollment một passkey mới vào account admin cần bảo vệ như một privileged action?
9. Passkey và TOTP có khả năng chống phishing khác nhau như thế nào?
10. Vì sao quy trình account recovery có thể làm vô hiệu tác dụng của MFA mạnh nếu không kiểm soát?
11. Joiner và entitlement provisioning khác nhau như thế nào?
12. Khi nhân viên chuyển bộ phận, vì sao chỉ cấp thêm role mới là rủi ro?
13. **Separation of duties** giúp gì trong access request/approval và quyền hoàn tiền?
14. Vì sao role `read-only` có thể vẫn quá rộng với dữ liệu nhiều tenant?
15. SCIM disable được vendor nhận thành công có đủ chứng minh access đã bị cắt không?
16. Một provisioning connector có quyền tạo admin users tạo rủi ro gì nếu bị chiếm?
17. Khác biệt giữa access token, refresh token, browser SSO session và app session là gì?
18. Tại sao một self-contained JWT có thể còn hiệu lực tới expiry dù account đã disable?
19. Những cách thiết kế thu hồi có thể cân nhắc và tradeoff về latency/availability?
20. Vì sao cần kiểm tra cả PAT, SSH keys, DB roles và cloud grants khi leaver?
21. Một guest thuộc nhiều tenant bị offboard khỏi A có cần xóa cả global user không?
22. Tại sao rehire không nên tự khôi phục các quyền administrator cũ?
23. Quyền service account cần gắn với những thuộc tính nào ngoài service name?
24. Static API key và workload identity ngắn hạn khác nhau ra sao về vòng đời và blast radius?
25. Nếu CI từ branch không được duyệt có thể assume production role, token ngắn hạn đã giải quyết rủi ro chưa?
26. Vì sao một dormant user không có login gần đây vẫn có thể là identity hoạt động?
27. Break-glass account cần cân bằng thế nào giữa khôi phục dịch vụ và kiểm soát đặc quyền?
28. Khi SCIM hoặc IdP lỗi, ứng dụng bảo vệ dữ liệu nhạy cảm nên xử lý thế nào?
29. Tại sao xóa identity record không tự giải quyết retention và audit?
30. Out-of-order lifecycle events có thể mở lại quyền như thế nào?
31. Một identity DB restore snapshot cũ cần những bước reconciliation gì trước khi cho phép login?
32. Phân biệt **deprovisioning requested**, **connector accepted**, **entitlement removed** và **PEP denies access**.
33. Làm sao xây metric hiệu quả để đo thời gian revoke ở đích thay vì chỉ đo IdP?
34. Khi một API trả Deny nhưng đã tạo file export hoặc event nhạy cảm, test có đạt không?
35. Với một workload có quyền dùng KMS Sign, vì sao vẫn cần kiểm tra scope và business intent?
36. Mô hình này hỗ trợ **least privilege, secure defaults, defense in depth, fail secure và trust boundaries** bằng những quyết định cụ thể nào?

**Ghi nhớ:** **Identity lifecycle là kiểm soát quyền truy cập xuyên suốt sự tồn tại và sự thay đổi của chủ thể**, không chỉ xác thực ở lần login. Một thiết kế an toàn biết **ai cấp định danh, ai duyệt quyền, quyền có hiệu lực đến đâu và khi nào bị thu hồi**, rồi kiểm chứng điều đó tại các ứng dụng, session, token, DB, KMS, worker và nhà cung cấp bên ngoài. Hãy dùng **định danh ổn định, entitlement có phạm vi, transition được kiểm soát, credential ngắn hạn khi phù hợp, reconciliation và audit**, không coi account disabled hoặc connector success là bằng chứng đã đóng mọi đường truy cập. Đó là cách gắn Identity design với **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure và giảm bề mặt tấn công** trước khi triển khai.





