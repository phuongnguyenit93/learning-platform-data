# Least privilege

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích nguyên tắc least privilege và liên hệ nó với attack surface, blast radius và trust boundary.
- Xác định principal, action, resource, scope, condition và thời hạn của một quyền.
- Thiết kế quyền cho human user, service identity, automation, container và vendor.
- Áp dụng RBAC, ABAC, resource-level authorization và separation of duties.
- Giới hạn quyền quản trị bằng just-in-time access, privileged access management và step-up authentication.
- Thu hẹp IAM permission, database grant, network access, secret access và quyền trên storage.
- Quản lý quyền theo vòng đời: cấp, thay đổi, review, revoke và xử lý credential compromise.
- Phát hiện quyền dư, shared account, stale grant và privilege escalation.
- Kiểm thử quyền allow/deny theo principal, action, resource và context.
- Đo lường và duy trì least privilege khi hệ thống, team và workload thay đổi.

## 1. Least privilege là gì?

**Least privilege** là nguyên tắc cấp cho mỗi user, process, service hoặc workload lượng quyền tối thiểu cần thiết để hoàn thành nhiệm vụ được giao, trong phạm vi tài nguyên và thời gian phù hợp. Quyền phải được giới hạn theo action, resource, tenant, environment và context; chỉ cấp thêm khi có nhu cầu được xác minh.

Least privilege là một nền tảng của **hardening controls** vì nó giảm khả năng một identity bị lạm dụng để truy cập tài sản khác hoặc thực hiện hành động ngoài mục đích ban đầu. Nếu một service bị compromise nhưng chỉ có quyền đọc một nhóm object cụ thể, attacker khó dùng service đó để thay đổi IAM, đọc secret hoặc truy cập toàn bộ tenant.

Nguyên tắc này áp dụng cho human identity, service account, CI/CD runner, container, database user, cloud role, API token, vendor access và cả quyền của operator.

### 1.1. Quyền tối thiểu không có nghĩa là chỉ cấp quyền đọc

Một job có thể cần ghi dữ liệu nhưng chỉ vào một prefix, table hoặc resource cụ thể. Một operator có thể cần restart một service nhưng không cần sửa network policy. Cần cấp đúng action và resource, không chỉ phân loại read/write chung.

### 1.2. Least privilege và deny by default

Deny by default nghĩa là quyền không được cấp rõ ràng thì bị từ chối. Least privilege xác định tập quyền cần thiết nhỏ nhất. Hai nguyên tắc bổ trợ nhau: mặc định từ chối, sau đó cấp quyền cụ thể theo nhiệm vụ.

### 1.3. Quyền là một phần của attack surface

Mỗi role, token, key, policy, group membership và trust relationship tạo ra một khả năng truy cập. Inventory quyền giúp tìm các đường đi từ principal tới asset và xác định quyền nào có thể tạo privilege escalation hoặc lateral movement.

## 2. Mô hình quyền: principal, action, resource và context

Một quyết định authorization cần xác định ai thực hiện hành động gì trên tài nguyên nào trong điều kiện nào.

### 2.1. Các thành phần

- **Principal:** user, group, service identity, workload hoặc delegated actor.
- **Action:** read, write, delete, export, approve, deploy, decrypt, administer.
- **Resource:** record, file, database, bucket, API, namespace, account hoặc system.
- **Scope:** tenant, project, environment, region, resource prefix hoặc collection.
- **Context:** thời gian, device, network, authentication assurance, ticket hoặc job.
- **Decision:** allow, deny hoặc require additional approval/step-up.

### 2.2. Ví dụ

Một service báo cáo cần đọc object trong prefix của tenant được giao. Quyền hợp lý có thể là read trên một prefix cụ thể trong production account. Quyền list toàn bộ bucket, delete object, đổi bucket policy hoặc decrypt key của mọi tenant không cần thiết cho nhiệm vụ đó.

### 2.3. Scope phải được enforce

Ghi scope trong policy là chưa đủ nếu application bỏ qua resource context. Destination service cần kiểm tra resource ID, tenant và action trước khi thực hiện. Không tin tenant ID hoặc role do caller tự khai trong request.

### 2.4. Quyền hiệu lực

Quyền hiệu lực là hợp của role, group, direct grant, inherited policy, resource policy, token claim và delegated access. Phải đánh giá effective permission thay vì chỉ xem một role riêng lẻ.

## 3. Phân loại identity và quyền

Mỗi loại principal có cách cấp và review quyền khác nhau.

| Identity | Ví dụ | Kiểm soát chính |
|---|---|---|
| Human user | Employee, operator, support | SSO, MFA, role, access review |
| Privileged human | Security admin, cloud admin | PAM, JIT, approval, session audit |
| Service identity | Microservice, API client | Workload identity, scope, audience |
| Automation | CI job, scheduler, bot | Short-lived credential, job-specific role |
| Container/workload | Pod, VM, function | Runtime identity, namespace/resource scope |
| Vendor/partner | External support, integration | Federation, expiry, tenant scope |
| Emergency identity | Break-glass account | Custody, MFA, alert, post-review |

### 3.1. Không dùng shared identity

Shared account làm mất attribution và khiến quyền của một người hoặc workload có thể bị dùng bởi nhiều actor. Dùng identity riêng hoặc delegated identity có thể truy vết.

### 3.2. Tách human và workload

Human administrator không nên dùng cùng credential với service hoặc scheduled job. Tách identity giúp giới hạn scope, rotation và audit theo mục đích.

### 3.3. Identity không hoạt động

Tài khoản, service principal hoặc key không còn owner cần được disable/revoke sau khi xác minh dependency. Không giữ quyền vô thời hạn chỉ vì chưa rõ ai sử dụng.

## 4. Phân biệt quyền cần thiết và quyền dư

Least privilege bắt đầu bằng việc hiểu nhiệm vụ thật sự.

### 4.1. Task-based analysis

Với mỗi principal, ghi:

- Nhiệm vụ nghiệp vụ.
- Hệ thống và resource cần truy cập.
- Action cần thực hiện.
- Tần suất và thời lượng.
- Environment và tenant.
- Dependency và failure behavior.
- Owner và người phê duyệt.

### 4.2. Usage telemetry

Dùng audit log, cloud access analyzer, database audit và application telemetry để xem quyền nào thực sự được sử dụng. Usage thấp không tự động chứng minh quyền dư; tác vụ hiếm như DR hoặc key rotation có thể vẫn cần.

### 4.3. Compare granted vs used

So sánh quyền được cấp với hành động đã sử dụng trong một khoảng thời gian đại diện. Xác định quyền không cần, quyền quá rộng và quyền có thể thay bằng scope hẹp hơn.

### 4.4. Không tự động thu hẹp dựa trên một snapshot

Một lần quan sát không bao phủ mọi chu kỳ. Kết hợp owner confirmation, scheduled workflow, DR test và incident response requirement trước khi xóa quyền.

## 5. RBAC và role design

Role-Based Access Control (RBAC) gán quyền cho role rồi gán principal vào role.

### 5.1. Role theo nhiệm vụ

Tạo role dựa trên công việc: report reader, deployment operator, incident responder, tenant support hoặc key custodian. Tránh role tổng quát như superuser cho mọi hoạt động thường ngày.

### 5.2. Role composition

Một user có thể nhận nhiều role. Đánh giá tổng quyền khi role kết hợp, tránh việc hai role riêng lẻ tưởng như an toàn nhưng kết hợp tạo quyền quản trị.

### 5.3. Role hierarchy

Role kế thừa cần rõ ràng và có giới hạn. Kiểm tra role con không vô tình nhận quyền nhạy cảm từ role cha.

### 5.4. Role sprawl

Quá nhiều role khó review và dễ tạo exception. Dùng role catalog, naming convention, owner và version. Tách role theo service/environment khi quyền khác nhau đáng kể.

### 5.5. Role review

Định kỳ xác nhận membership, purpose, owner và effective permission. Gỡ membership khi người dùng chuyển team, nghỉ việc hoặc thay nhiệm vụ.

## 6. ABAC và contextual authorization

Attribute-Based Access Control (ABAC) dùng thuộc tính của principal, resource, action và context để quyết định quyền.

### 6.1. Attribute examples

- Principal: team, job function, clearance, employment status.
- Resource: tenant, owner, classification, environment.
- Action: read, approve, delete, export.
- Context: device posture, network zone, time, ticket, MFA strength.

### 6.2. Policy example

Một support operator chỉ xem file của tenant được giao khi có ticket hợp lệ, session MFA gần đây và quyền hỗ trợ còn hiệu lực. Policy cần được thực thi phía server và audit decision.

### 6.3. Attribute integrity

Không tin attribute do client tự gửi. Lấy role, tenant, device posture và employment status từ nguồn identity/configuration đáng tin hoặc xác minh chữ ký/context.

### 6.4. Policy complexity

ABAC linh hoạt nhưng policy phức tạp có thể khó kiểm thử. Dùng policy-as-code, test allow/deny, review và versioning. Khi policy service lỗi, xác định fail-closed behavior.

## 7. Resource-level và tenant-level least privilege

Role chung không đủ để bảo vệ dữ liệu và resource.

### 7.1. Object-level authorization

Mỗi request cần kiểm tra principal có quyền trên object cụ thể không. Không dựa vào ID khó đoán hoặc việc user đã gọi được endpoint.

### 7.2. Tenant isolation

Tenant context phải được lấy từ identity đã xác minh hoặc mapping server-side. Query cần scope theo tenant và resource ownership. Kiểm tra bulk operation và nested object.

### 7.3. Field-level permission

Một user có thể đọc hồ sơ nhưng không được đọc credential, payment reference hoặc security metadata. Dùng projection/field policy để chỉ trả dữ liệu cần thiết.

### 7.4. Collection và list access

Quyền đọc một object không đồng nghĩa quyền list toàn bộ collection. Giới hạn pagination, filter và export theo scope.

### 7.5. Cross-tenant exception

Cross-tenant access cần purpose, approval, thời hạn, scope và audit riêng. Không dùng role admin tổng quát để bỏ qua tenant boundary.

## 8. Privileged access management và just-in-time access

Quyền đặc quyền nên được cấp khi cần và thu hồi sau khi hoàn thành.

### 8.1. JIT access

Just-in-time access cấp quyền tạm thời cho task có thời hạn. Yêu cầu thường gồm ticket/change reference, reason, scope, approver và expiry.

### 8.2. PAM

Privileged Access Management có thể quản lý credential, session recording, approval, password rotation và privileged workflow. Cần bảo vệ chính hệ thống PAM vì nó kiểm soát quyền cao.

### 8.3. Step-up authentication

Với grant role, key export, data purge hoặc security policy change, yêu cầu MFA/reauthentication phù hợp. Authentication assurance cần gắn với action và thời hạn.

### 8.4. Session control

Giới hạn session lifetime, idle timeout, concurrent session và source context. Ghi lại actor, target, command/action và result theo policy.

### 8.5. No standing privilege

Giảm quyền admin thường trực. Giữ emergency access riêng, có custody, MFA, alert và post-review. Không dùng break-glass cho công việc hàng ngày.

## 9. Service identity và workload privilege

Service identity thường chạy liên tục và có thể tạo blast radius lớn khi bị compromise.

### 9.1. Identity theo service

Tạo identity riêng cho mỗi service hoặc workload. Không dùng một service account cho nhiều ứng dụng hoặc tenant khác nhau.

### 9.2. Scope theo task

Worker gửi email chỉ cần quyền gửi qua provider. Parser đọc file chỉ cần quyền đọc object cụ thể và ghi output vào vùng riêng. Không cấp quyền quản trị storage hoặc database nếu không cần.

### 9.3. Workload identity

Ưu tiên workload identity hoặc federation thay cho static key. Giới hạn issuer, subject, audience, environment và trust condition.

### 9.4. Token lifetime

Dùng credential ngắn hạn, tự động rotate và revoke. Tránh lưu token dài hạn trong image, source hoặc configuration file.

### 9.5. Caller context

Nếu service gọi downstream thay mặt user, giữ delegated context và kiểm tra quyền tại destination. Không để service account rộng trở thành confused deputy.

## 10. Cloud IAM least privilege

Cloud IAM thường có nhiều lớp policy và trust relationship.

### 10.1. Action và resource

Giới hạn action cần thiết và resource cụ thể. Tránh wildcard action/resource nếu không có lý do rõ và approval.

### 10.2. Conditions

Dùng condition theo account, region, tag, network, principal, encryption context hoặc session context khi nền tảng hỗ trợ. Test cả trường hợp allow và deny.

### 10.3. Trust policy

Giới hạn ai có thể assume role, federation subject và token audience. Không để principal ngoài tổ chức hoặc mọi workload cùng assume một role.

### 10.4. Resource policy và key policy

IAM role hẹp không đủ nếu bucket, queue hoặc KMS key policy mở rộng quyền. Đánh giá effective permission trên cả identity policy và resource policy.

### 10.5. Root và organization admin

Hạn chế sử dụng root account, organization admin và break-glass. Bảo vệ MFA, custody, alert và quy trình phê duyệt.

## 11. Container, Kubernetes và host privilege

Runtime privilege ảnh hưởng trực tiếp đến khả năng attacker mở rộng từ container sang node hoặc cluster.

### 11.1. Container

- Chạy non-root khi có thể.
- Drop Linux capability không cần.
- Tránh privileged mode.
- Không mount host filesystem hoặc runtime socket tùy tiện.
- Dùng read-only root filesystem khi phù hợp.
- Giới hạn CPU, memory, process và writable path.

### 11.2. Kubernetes RBAC

Tách role theo namespace và resource. Tránh cluster-admin cho service account. Giới hạn create pods, exec, secrets, role binding và admission control.

### 11.3. Workload identity

Tách service account theo workload. Không mount token tự động nếu không cần. Giới hạn token audience và quyền truy cập cloud API.

### 11.4. Node và host access

Hạn chế SSH, hostPath, debug container và node admin. Dùng access gateway/JIT và audit khi cần quản trị.

### 11.5. Admission và policy

Dùng policy để chặn privileged container, host namespace, unsafe volume và service account không được phép. Kiểm tra policy drift và exception expiry.

## 12. Database và storage permission

Dữ liệu cần được bảo vệ theo action, schema, table, row, object và key.

### 12.1. Database account

Tách application user, migration user, reporting user và DBA. Runtime application không nên dùng owner/superuser account.

### 12.2. Read/write scope

Chỉ cấp SELECT/INSERT/UPDATE/DELETE cần thiết trên schema/table. Dùng row-level security hoặc tenant-scoped query khi phù hợp. Hạn chế quyền DDL và quyền grant cho application.

### 12.3. Storage permission

Giới hạn bucket/container/prefix, object action và tenant. Tách upload, read, scan, promote, delete và administer.

### 12.4. Encryption key

Chỉ principal cần thiết mới có quyền decrypt. Tách key theo purpose/environment/tenant khi phù hợp và audit decrypt operation.

### 12.5. Backup và export

Backup operator không mặc nhiên cần quyền truy cập mọi dữ liệu plaintext. Tách quyền tạo, restore, export và delete backup.

## 13. Network và management privilege

Network access cũng là một quyền cần cấp tối thiểu.

### 13.1. Network path

Chỉ mở source/destination/port/protocol cần thiết. Tránh unrestricted egress hoặc access tới management network từ application workload.

### 13.2. Admin network

Tách management plane khỏi data plane. Dùng access gateway, MFA, JIT và source restriction cho admin endpoint.

### 13.3. Service-to-service

Xác thực workload identity và authorize action/resource ở destination. Internal network không phải bằng chứng đủ về quyền.

### 13.4. DNS và proxy

Giới hạn ai có thể thay DNS, proxy route và egress policy. Quyền quản trị network control plane cần tách khỏi quyền vận hành application.

### 13.5. Network exception

Rule tạm cần owner, purpose, expiry và alert. Review định kỳ để loại bỏ rule không còn cần.

## 14. Secret, key và certificate access

Quyền đọc secret có thể tương đương quyền truy cập vào nhiều hệ thống downstream.

### 14.1. Secret scope

Mỗi workload chỉ đọc secret cần thiết. Tách secret theo environment, service và tenant. Không dùng shared vault credential cho mọi workload.

### 14.2. Key usage

Phân biệt encrypt, decrypt, sign, verify và administer. Một service chỉ cần verify signature không nên có quyền dùng private signing key.

### 14.3. Certificate lifecycle

Giới hạn quyền issue, renew, revoke và export private key. Theo dõi certificate có SAN/subject quá rộng.

### 14.4. Rotation và revocation

Khi service hoặc user không còn cần quyền, revoke secret/key/token và xác định consumer. Không chỉ xóa reference mà để credential cũ vẫn còn hiệu lực.

### 14.5. Secret access audit

Ghi principal, secret ID, operation, time và result; không ghi secret value. Alert khi principal đọc secret ngoài baseline.

## 15. CI/CD và developer privilege

Build/release identity có thể thay đổi code và production workload.

### 15.1. Pipeline permissions

Tách quyền đọc source, build, publish artifact, sign, deploy và administer. Mỗi job chỉ nhận permission cần cho stage đó.

### 15.2. Untrusted pull request

Không cấp production secret hoặc deployment permission cho workflow chạy code từ fork/untrusted source. Tách runner và cache theo trust level.

### 15.3. Developer access

Developer cần quyền trên repository và môi trường phù hợp, không mặc định có production admin. Dùng JIT hoặc approval cho production debug/deploy khi cần.

### 15.4. Artifact registry

Tách push, pull, delete và admin. Release pipeline chỉ được push vào repository cần thiết. Deployment chỉ chấp nhận artifact đã ký/được phê duyệt.

### 15.5. IaC permissions

Giới hạn quyền của deployment identity theo stack/account. Review policy change và tránh role có thể sửa chính control đang giới hạn nó.

## 16. API, application và business permission

Least privilege cần xuất hiện trong logic nghiệp vụ, không chỉ IAM.

### 16.1. Action-level permission

Phân biệt view, update, approve, export, delete, grant-role và impersonate. Không dùng một role admin cho mọi action.

### 16.2. Object-level permission

Kiểm tra ownership và tenant scope cho từng resource. Không dựa vào ID khó đoán hoặc hidden UI control.

### 16.3. Field-level permission

Chỉ trả field cần thiết và không cho mass assignment vào server-owned field như role, owner, tenant hoặc security state.

### 16.4. Delegation

Khi support hoặc service hành động thay user, ghi actor gốc, subject được đại diện, purpose, scope và expiry. Không làm mất caller context.

### 16.5. Approval và separation of duties

Tách request, approve và execute với action có impact cao. Không để một principal tự cấp cho mình quyền vượt role ceiling.

## 17. Quyền theo vòng đời identity

Quyền phải thay đổi theo nhiệm vụ và trạng thái của principal.

### 17.1. Joiner

Cấp quyền theo job function và role được phê duyệt. Không sao chép toàn bộ quyền của người tiền nhiệm.

### 17.2. Mover

Khi chuyển team hoặc role, thu hồi quyền cũ đồng thời cấp quyền mới. Tránh tích lũy permission qua nhiều vị trí.

### 17.3. Leaver

Disable account, revoke session/token/key, remove group membership và xử lý delegated access. Kiểm tra local account và vendor identity ngoài IdP chính.

### 17.4. Workload lifecycle

Khi service/job ngừng, revoke service principal, secret, certificate, role trust, queue ACL và storage permission. Xử lý artifact, cache và backup liên quan.

### 17.5. Temporary access

Gắn expiry và tự động thu hồi. Không dựa vào lời nhắc thủ công để kết thúc quyền tạm thời.

## 18. Access review và entitlement governance

Least privilege cần được duy trì bằng review định kỳ và theo sự kiện.

### 18.1. Review scope

Review user, group, role, service principal, API key, token, database grant, cloud policy, storage ACL và vendor access.

### 18.2. Owner attestation

Owner xác nhận purpose, scope, usage, business need và expiry. Review phải hiển thị effective permission và inherited grant.

### 18.3. Risk-based cadence

Quyền admin, cross-tenant, production, key management và data export cần review thường xuyên hơn quyền đọc dữ liệu ít nhạy cảm.

### 18.4. Orphan và stale access

Tìm principal không owner, account không hoạt động, role không còn consumer, key sắp hết hạn hoặc trust relationship không có mục đích.

### 18.5. Evidence

Lưu người review, quyết định, quyền bị thu hồi, exception và ngày review tiếp theo. Không coi việc gửi email nhắc review là bằng chứng đã hoàn thành.

## 19. Monitoring và phát hiện privilege abuse

### 19.1. Sự kiện cần ghi

- Role/group membership change.
- IAM policy và trust relationship change.
- Assume-role/token exchange.
- Secret/key read/decrypt/sign.
- Admin API và privileged action.
- Database grant và storage ACL change.
- Container privilege/host access.
- CI/CD permission và deployment identity.
- JIT/PAM request, approval và session.

### 19.2. Dấu hiệu bất thường

- Principal truy cập resource ngoài baseline.
- Role được cấp ngay trước khi export/delete.
- Service account gọi management API không thuộc nhiệm vụ.
- Token có audience/scope khác thường.
- Nhiều denied request trước một privileged success.
- Credential cũ được dùng sau khi đã retire.
- Workload truy cập secret hoặc tenant khác.

### 19.3. Correlation

Liên kết actor, session, request, job, resource, approval và policy decision. Một permission change đơn lẻ có thể hợp lệ; kết hợp với secret read và data export có thể là chuỗi đáng điều tra.

### 19.4. Response

Revoke token/session, disable principal, remove role, rotate secret, isolate workload và preserve audit evidence. Xác định downstream credential hoặc artifact bị ảnh hưởng.

## 20. Triển khai least privilege theo từng bước

Không nên thu hẹp quyền hàng loạt mà không hiểu dependency.

### 20.1. Baseline

Thu thập granted permission, usage telemetry, owner, dependency và current policy. Phân loại quyền theo risk.

### 20.2. Observe và simulate

Dùng policy simulation, access analyzer hoặc audit-only mode để dự đoán deny trước khi enforce. Xác định request hợp lệ bị ảnh hưởng.

### 20.3. Narrow scope

Thu hẹp action, resource, tenant, environment và condition từng bước. Tách shared identity trước khi thu hẹp quyền của nó.

### 20.4. Canary rollout

Áp dụng cho một service hoặc nhóm nhỏ. Theo dõi denied request, error rate và business workflow.

### 20.5. Remove stale grant

Sau khi xác minh, xóa quyền dư và credential cũ. Cập nhật IaC/policy source để quyền không được tạo lại.

### 20.6. Continuous review

Đặt owner, expiry, review cadence và drift detection. Reassess khi service, team hoặc data flow thay đổi.

## 21. Kiểm thử least privilege có phạm vi

Kiểm thử cần xác định principal, action, resource, tenant, environment và policy. Dùng test account/resource; không thử vượt quyền trên dữ liệu production ngoài phạm vi được phép.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Principal | User/service không có grant | Bị từ chối |
| Action | Read role gọi delete/export | Bị từ chối |
| Resource | Principal truy cập object ngoài scope | Bị từ chối |
| Tenant | Tenant A truy cập resource tenant B | Bị từ chối |
| Field | Request sửa role/owner/tenant | Field server-owned không đổi |
| RBAC | Role kết hợp tạo quyền ngoài policy | Phát hiện và chặn |
| ABAC | Attribute không đáng tin hoặc stale | Không được dùng để allow |
| JIT | Quyền hết expiry | Tự động revoke |
| Token | Sai audience/issuer/scope | Destination từ chối |
| Service | Workload gọi downstream ngoài nhiệm vụ | Bị từ chối |
| Cloud IAM | Wildcard action/resource | Policy review/gate chặn |
| Kubernetes | Pod yêu cầu privileged/host access | Admission policy chặn |
| Secret | Principal đọc secret không liên quan | Bị từ chối và audit |
| CI/CD | PR không tin cậy yêu cầu deploy secret | Không được cấp |
| Revocation | Token cũ sau khi revoke | Không còn được chấp nhận |
| Review | Principal không owner hoặc stale grant | Được phát hiện |
| Monitoring | Privileged action ngoài baseline | Alert/correlation hoạt động |
| Recovery | Break-glass access | Có MFA, expiry và audit |

### 21.1. Ma trận quyền

Tạo ma trận principal/action/resource cho từng service. Bao gồm allow và deny case, delegated access, tenant boundary và emergency path.

### 21.2. Kiểm thử sau thay đổi

Đánh giá lại khi thêm role, service, tenant, API, data store, cloud account, workload, vendor hoặc automation. Kiểm tra sau khi đổi identity provider, policy engine, token claim và deployment pipeline.

## 22. Ví dụ: thu hẹp quyền của report worker

Một worker tạo báo cáo định kỳ cho tenant. Worker đọc dữ liệu từ database, lấy template từ object storage và ghi report vào bucket riêng.

### 22.1. Thiết kế có rủi ro

- Dùng service account chung cho nhiều worker.
- Database account có quyền đọc/ghi toàn bộ schema.
- Storage role cho phép list/read/write/delete toàn bộ bucket.
- Worker có thể đọc secret của các service khác.
- Token không giới hạn audience và lifetime.
- Không có access review hoặc audit theo tenant.

Một worker bị compromise có thể đọc dữ liệu tenant khác, xóa object hoặc lấy credential của workload khác.

### 22.2. Thiết kế least privilege

1. Tạo identity riêng cho report worker theo environment.
2. Database grant chỉ cho phép đọc view/table cần thiết.
3. Query luôn scope theo tenant được xác minh.
4. Storage role chỉ đọc template prefix và ghi report prefix.
5. Không cấp delete hoặc bucket administration nếu không cần.
6. Secret chỉ chứa credential của dependency cần thiết.
7. Token ngắn hạn với audience cụ thể.
8. Giới hạn network egress tới database, storage và telemetry.
9. Audit tenant, report job, object và result.
10. Review permission theo chu kỳ và revoke khi worker ngừng.

### 22.3. Luồng tham khảo

~~~text
Scheduled report job
        |
        v
Dedicated workload identity
        |
        +----> Read-only scoped database view
        |
        +----> Read approved template prefix
        |
        v
Generate tenant-scoped report
        |
        v
Write-only report destination
        |
        v
Audit + retention
~~~

### 22.4. Xác minh

Kiểm tra worker đọc được đúng view/template, ghi được đúng prefix, không list hoặc delete bucket khác, không đọc secret của service khác và không truy cập tenant ngoài scope. Kiểm tra token hết hạn và identity bị revoke sau khi job/service retire.

## 23. Sai lầm thường gặp

- **Cấp admin để tránh lỗi permission:** tăng blast radius và che giấu dependency.
- **Chỉ review role name:** bỏ qua inherited và resource policy.
- **Dùng shared service account:** mất attribution và mở rộng quyền giữa workload.
- **Chỉ giới hạn action, không giới hạn resource:** principal vẫn có thể tác động toàn bộ tenant.
- **Tin client-supplied tenant/role:** authorization có thể bị giả mạo.
- **Không revalidate ở destination:** service trung gian trở thành confused deputy.
- **JIT không có expiry:** quyền tạm thời trở thành standing privilege.
- **Không thu hồi token/session:** role bị xóa nhưng credential cũ còn hiệu lực.
- **Quyền cloud wildcard:** khó chứng minh nhiệm vụ cần toàn bộ action/resource.
- **Quên database, storage và KMS:** application role hẹp nhưng data plane vẫn mở rộng.
- **Cho CI/CD quyền production mặc định:** pull request hoặc runner compromise có thể deploy tùy ý.
- **Không kiểm tra role combination:** nhiều role cùng tạo quyền vượt policy.
- **Không có access review:** quyền dư tích lũy theo thời gian.
- **Thu hẹp hàng loạt không canary:** có thể làm gián đoạn production.
- **Không đo effective permission:** policy mới không thay đổi quyền thực tế như dự kiến.

## 24. Checklist rà soát Least privilege

- [ ] Mỗi principal có owner, purpose và nhiệm vụ rõ.
- [ ] Quyền được mô tả theo principal, action, resource, scope và context.
- [ ] Effective permission bao gồm inherited/direct/resource policy được đánh giá.
- [ ] RBAC role được thiết kế theo nhiệm vụ và không có role quá rộng.
- [ ] ABAC attribute lấy từ nguồn đáng tin và policy có test.
- [ ] Resource/tenant/field-level authorization được enforce.
- [ ] Human, service, automation, vendor và emergency identity được tách.
- [ ] Service identity riêng theo workload/environment/job.
- [ ] Token có audience, scope và lifetime phù hợp.
- [ ] JIT/PAM/step-up áp dụng cho privileged action.
- [ ] Cloud IAM, trust policy và resource policy không có wildcard không cần thiết.
- [ ] Kubernetes/container/host privilege được giới hạn.
- [ ] Database, storage, backup và KMS grant theo nhiệm vụ.
- [ ] Network ingress/egress chỉ mở flow cần thiết.
- [ ] Secret, key và certificate có scope, rotation và revocation.
- [ ] CI/CD runner và deployment identity có quyền tối thiểu.
- [ ] Joiner/mover/leaver và workload retirement có revoke workflow.
- [ ] Temporary access có expiry và auto-revoke.
- [ ] Access review bao gồm orphan/stale grant và role combination.
- [ ] Privileged activity và permission change có audit/alert.
- [ ] Có quy trình revoke token, isolate workload và preserve evidence.
- [ ] Policy được rollout qua simulation/canary và có rollback.
- [ ] Kiểm thử allow/deny theo principal/action/resource/tenant.
- [ ] Quyền được retest sau thay đổi và theo lịch.

## Kết luận

Least privilege giới hạn quyền thực tế của mỗi principal theo nhiệm vụ, action, resource, tenant, context và thời gian. Nguyên tắc này cần được áp dụng đồng bộ cho human user, service identity, cloud IAM, container, database, storage, network, secret và CI/CD. RBAC/ABAC, JIT/PAM, resource-level authorization, short-lived credential và access review giúp tránh quyền dư tích lũy. Việc thu hẹp quyền cần dựa trên usage evidence, policy simulation, canary và retest để không làm gián đoạn hoạt động hợp lệ. Khi quyền được inventory, audit, revoke và đánh giá liên tục, một identity bị compromise sẽ khó trở thành đường truy cập rộng tới các tài sản khác.

