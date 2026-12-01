# Chuẩn bị quy trình thêm, đổi và thu hồi quyền truy cập

Quyền truy cập thay đổi liên tục trong suốt vòng đời của một dịch vụ và của những người vận hành dịch vụ đó. Nhân viên mới cần được cấp quyền đúng vai trò; một kỹ sư chuyển team cần bỏ quyền cũ và nhận quyền mới; nhân sự nghỉ việc, vendor kết thúc hợp đồng hoặc workload bị decommission cần được thu hồi quyền kịp thời. Nếu quy trình chỉ tập trung vào cấp quyền mà thiếu thay đổi và thu hồi, quyền tích lũy theo thời gian, tài khoản cũ vẫn hoạt động và người dùng có thể giữ quyền production vượt quá nhu cầu.

**Chuẩn bị quy trình thêm, đổi và thu hồi quyền truy cập** là việc xác định cách yêu cầu, xác minh, phê duyệt, cấp, điều chỉnh, rà soát và thu hồi quyền đối với hệ thống, dữ liệu và tài nguyên. Quy trình cần liên kết danh tính với vai trò và mục đích công việc, giới hạn quyền theo phạm vi/thời gian, ghi lại người quyết định và người thực thi, đồng thời xác minh kết quả trên các hệ thống liên quan.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quản lý quyền là một phần của vận hành thường nhật và khả năng duy trì dịch vụ production. Module tập trung vào ownership, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy quyền truy cập phải giúp đúng người thực hiện đúng thao tác khi cần, đồng thời bảo vệ dữ liệu, production và công cụ ứng phó. Operational Readiness Review (ORR) cần xác nhận quy trình joiner-mover-leaver, quyền đặc quyền, tài khoản máy, quyền khẩn cấp và bằng chứng audit đã được chuẩn bị, kiểm thử.

## 1. Vòng đời quyền truy cập: Joiner, Mover, Leaver

Quyền truy cập cần được quản lý theo sự kiện vòng đời, không phải chỉ theo yêu cầu riêng lẻ.

| Sự kiện | Ý nghĩa | Hành động chính |
|---|---|---|
| Joiner | Người dùng hoặc đối tác bắt đầu làm việc | Xác minh danh tính, gán vai trò, cấp quyền tối thiểu cần thiết |
| Mover | Người dùng đổi team, chức năng, dự án hoặc trách nhiệm | Đánh giá lại quyền cũ, thu hồi quyền không còn cần và cấp quyền mới |
| Leaver | Người dùng hoặc đối tác kết thúc quan hệ làm việc | Vô hiệu hóa danh tính, thu hồi phiên/token/credential và xử lý quyền sở hữu tài nguyên |
| Temporary access | Quyền cần trong một khoảng thời gian hoặc tác vụ | Cấp có thời hạn, tự hết hiệu lực và ghi nhận mục đích |
| Emergency access | Quyền đặc biệt để ứng phó sự cố | Dùng cơ chế break-glass có kiểm soát, audit và review sau sử dụng |
| Workload lifecycle | Service account, bot, pipeline hoặc workload được tạo/thay đổi/xóa | Gắn owner, scope, credential lifecycle và thu hồi khi workload ngừng hoạt động |

### 1.1. Joiner: cấp quyền khi bắt đầu

Quy trình joiner cần bắt đầu từ một nguồn sự kiện đáng tin cậy như hệ thống nhân sự, hợp đồng đối tác hoặc quy trình onboarding được phê duyệt. Không tạo quyền production chỉ dựa trên tin nhắn không xác thực.

Các bước thường gồm:

1. Xác minh người dùng, đơn vị, trạng thái làm việc và ngày bắt đầu.
2. Xác định role/job function, service/team và môi trường cần truy cập.
3. Ánh xạ role sang nhóm/quyền đã được định nghĩa.
4. Yêu cầu owner của hệ thống/dữ liệu phê duyệt các quyền nhạy cảm.
5. Tạo hoặc liên kết danh tính cá nhân duy nhất.
6. Cấp quyền qua identity provider/IAM theo policy.
7. Yêu cầu MFA hoặc authentication strength phù hợp.
8. Kiểm tra người dùng có đúng quyền và không có quyền ngoài phạm vi.
9. Thông báo cách truy cập an toàn và quy trình yêu cầu quyền bổ sung.
10. Lưu request, approval, kết quả provision và thời điểm hoàn tất.

Không gán trực tiếp một nhóm quyền rộng như `production-admin` chỉ vì người mới thuộc team platform. Hãy dùng role công việc và nhiệm vụ cụ thể để chọn quyền.

### 1.2. Mover: thay đổi quyền khi vai trò thay đổi

Đổi team hoặc trách nhiệm có thể làm quyền cũ trở nên không phù hợp. Quy trình mover cần đánh giá quyền theo cả hai chiều:

- Quyền nào cần thêm cho vai trò mới?
- Quyền nào phải bỏ vì trách nhiệm cũ đã kết thúc?

Không chỉ thêm nhóm mới mà giữ nguyên tất cả nhóm cũ. Cách làm đó tạo privilege accumulation. Với quyền nhạy cảm, có thể cần thu hồi quyền cũ trước hoặc đồng thời với việc cấp quyền mới, tùy yêu cầu bàn giao và continuity.

Ví dụ, một kỹ sư chuyển từ team analytics sang team payment platform có thể cần quyền đọc dashboard payment và truy cập repository mới. Họ không mặc nhiên cần giữ quyền đọc dữ liệu analytics nhạy cảm hoặc quyền quản trị pipeline cũ.

### 1.3. Leaver: thu hồi khi kết thúc quan hệ

Quy trình leaver phải có trigger và thời điểm hiệu lực rõ. Tùy loại nghỉ việc/đối tác, thời điểm khóa quyền có thể cần phối hợp với HR, legal, security và service owner. Với trường hợp khẩn cấp hoặc nghi ngờ compromise, quy trình security incident có thể yêu cầu thu hồi ngay theo thẩm quyền.

Các bước thường gồm:

1. Xác nhận danh tính, ngày/giờ hiệu lực và phạm vi hệ thống.
2. Disable hoặc suspend tài khoản theo policy.
3. Thu hồi session, refresh token, API token, SSH key, certificate và credential liên quan.
4. Xóa membership khỏi group, role, cloud account, SaaS và production tooling.
5. Thu hồi quyền truy cập vật lý hoặc thiết bị nếu thuộc phạm vi.
6. Chuyển quyền sở hữu repository, dashboard, job, alert, secret và tài nguyên cần duy trì.
7. Xác minh downstream application đã nhận lệnh deprovision.
8. Kiểm tra audit log và các credential không gắn trực tiếp với danh tính chính.
9. Ghi nhận exception hoặc quyền còn tồn tại có owner và deadline.

Disable tài khoản trong identity provider chưa chắc đã thu hồi mọi token hoặc local account ở hệ thống downstream. Cần có bước xác minh coverage và xử lý lỗi đồng bộ.

## 2. Authentication, authorization và access scope

Quy trình quyền cần phân biệt xác minh danh tính với quyết định người đó được phép làm gì.

- **Authentication (AuthN):** xác minh chủ thể là ai hoặc workload nào đang gọi.
- **Authorization (AuthZ):** quyết định chủ thể được phép thực hiện hành động nào trên resource nào trong ngữ cảnh nào.
- **Access scope:** giới hạn quyền theo environment, resource, tenant, operation, data class hoặc thời gian.
- **Entitlement:** tập quyền được cấp cho một identity/role.
- **Session/token:** thông tin xác thực tạm thời đại diện cho một phiên hoặc quyền đã được cấp.

Đăng nhập thành công không có nghĩa mọi API đều được phép. Ngược lại, xóa membership khỏi một group không nhất thiết làm token đã phát hành mất hiệu lực ngay lập tức nếu hệ thống không hỗ trợ revocation hoặc session invalidation.

### 2.1. Danh tính con người và workload

| Chủ thể | Ví dụ | Kiểm soát cần có |
|---|---|---|
| Human identity | Nhân viên, on-call, contractor | Danh tính cá nhân duy nhất, MFA, lifecycle và access review |
| Service/workload identity | Service account, managed identity, workload identity | Owner, audience/scope, credential rotation và quyền tối thiểu |
| Automation identity | CI/CD pipeline, bot, remediation worker | Quyền theo operation, môi trường và workflow version |
| Vendor identity | Tài khoản support hoặc integration partner | Sponsor nội bộ, thời hạn, scope và audit |
| Emergency identity | Break-glass account/role | Bảo vệ đặc biệt, kích hoạt có lý do, giám sát và review |

Không dùng tài khoản chia sẻ cho nhiều người nếu cần truy vết actor. Với tài khoản kỹ thuật, phải biết workload nào sử dụng và team nào chịu trách nhiệm.

### 2.2. RBAC và ABAC

**Role-Based Access Control (RBAC)** gán quyền thông qua role như `service-observer`, `deployment-operator` hoặc `database-reader`. RBAC dễ quản lý khi chức năng ổn định và role có định nghĩa rõ.

**Attribute-Based Access Control (ABAC)** quyết định theo thuộc tính của subject, resource, action và context, ví dụ team, environment, tenant, data classification, location hoặc change window.

Hai mô hình có thể kết hợp. Role xác định nhóm quyền cơ bản; policy ABAC giới hạn thêm resource, tenant, thời gian hoặc điều kiện. Tránh tạo quá nhiều role gần giống nhau hoặc dùng attribute không được cập nhật từ nguồn đáng tin cậy.

### 2.3. Quyền theo environment và data class

Phân biệt rõ:

- Development/test/staging/production.
- Read-only/read-write/admin.
- Public/internal/confidential/restricted data.
- Single tenant/multiple tenant/shared platform.
- Routine operation/high-impact operation.

Quyền ở staging không tự động bao gồm production. Quyền đọc log cũng có thể nhạy cảm nếu log chứa token, personal data hoặc business payload. Gán quyền theo resource và data classification, không chỉ theo tên hệ thống.

## 3. Nguyên tắc thiết kế quyền

### 3.1. Least privilege

Chủ thể chỉ được cấp quyền cần thiết để hoàn thành nhiệm vụ đã xác định. Áp dụng theo action, resource và thời gian, không chỉ theo tên role.

Ví dụ:

- On-call có quyền đọc dashboard/log và restart một workload stateless theo runbook, nhưng không mặc nhiên có quyền sửa database ledger.
- Developer có quyền deploy vào staging; production deployment yêu cầu workflow và approval riêng.
- Data analyst chỉ truy cập dataset được phê duyệt, không có quyền export toàn bộ production database.
- Vendor support chỉ được cấp quyền vào tenant/resource liên quan trong support window.

### 3.2. Need-to-know và need-to-use

Quyền đọc dữ liệu nhạy cảm cần có mục đích rõ. Người có thể vận hành service không nhất thiết cần xem mọi payload người dùng. Dùng metadata, aggregate hoặc masked view khi đủ cho nhiệm vụ.

### 3.3. Separation of duties

Tách các nhiệm vụ có xung đột, đặc biệt khi một hành động có thể thay đổi quyền, dữ liệu hoặc audit. Ví dụ:

- Người yêu cầu quyền production không tự phê duyệt yêu cầu của mình nếu policy yêu cầu độc lập.
- Người tạo credential không tự phê duyệt việc cấp quyền rộng cho credential đó.
- Người triển khai thay đổi quyền đặc quyền không đồng thời xóa audit evidence.
- Người thực hiện break-glass cần có post-use review bởi vai trò độc lập.

Separation of duties cần phù hợp quy mô team và mức rủi ro; không tạo quy trình phê duyệt nhiều tầng cho mọi quyền read-only ít rủi ro.

### 3.4. Default deny và fail closed

Nếu không có policy cho phép rõ ràng, từ chối truy cập. Nếu không xác minh được identity, resource, approval hoặc thời hạn, không thực hiện side effect. Không dùng wildcard hoặc quyền mặc định rộng để xử lý lỗi policy.

### 3.5. Quyền có thời hạn

Quyền tạm thời cần có expiry bắt buộc, owner và lý do. Hệ thống phải tự thu hồi hoặc tạo escalation nếu không thể thu hồi đúng hạn. Không để quyền tạm thời biến thành quyền vĩnh viễn vì workflow cleanup không chạy.

## 4. Quy trình yêu cầu cấp quyền

Một access request tốt cần đủ thông tin để owner đánh giá nhu cầu và rủi ro.

### 4.1. Request contract

Yêu cầu nên có:

| Trường | Nội dung |
|---|---|
| Request ID | Định danh duy nhất |
| Requester | Người/hệ thống gửi yêu cầu |
| Beneficiary | Danh tính hoặc workload sẽ nhận quyền |
| Business justification | Nhiệm vụ cần thực hiện và lý do |
| Target system/resource | Service, project, cluster, dataset, tenant hoặc API |
| Requested action | Read, write, deploy, approve, administer… |
| Environment | Dev, staging, production hoặc phạm vi khác |
| Data classification | Mức nhạy cảm của dữ liệu |
| Role/scope | Role hoặc policy cần cấp |
| Duration | Thời điểm bắt đầu và kết thúc |
| Change/incident reference | Ticket hoặc incident liên quan nếu có |
| Approvers | Owner/data owner/security approver theo policy |
| Risk/impact | Tác động nếu quyền bị lạm dụng hoặc cấp sai |

Không chấp nhận lý do chung chung như “cần quyền để làm việc”. Requester cần nêu operation và resource cụ thể, nhưng không nên đưa secret hoặc dữ liệu nhạy cảm vào phần mô tả.

### 4.2. Xác minh trước phê duyệt

Approver kiểm tra:

- Beneficiary có quan hệ làm việc/hợp đồng hợp lệ không.
- Requester có quyền yêu cầu thay mặt beneficiary không.
- Resource và data owner là ai.
- Role có phù hợp nhiệm vụ không.
- Có quyền sẵn có nào đáp ứng nhu cầu không.
- Quyền có xung đột với trách nhiệm khác không.
- Có cần MFA, privileged access workflow hoặc dual approval không.
- Thời hạn và ngày hết hiệu lực có hợp lý không.

### 4.3. Phê duyệt theo rủi ro

| Loại quyền | Phê duyệt tham khảo |
|---|---|
| Read-only dữ liệu nội bộ thông thường | Manager/team owner theo policy |
| Read-only dữ liệu nhạy cảm | Data owner và owner của hệ thống |
| Production operator | Service owner/platform owner và change policy nếu cần |
| Production admin/root | Privileged access approver, dual control hoặc security review theo policy |
| Vendor access | Internal sponsor, system owner và security/data owner theo phạm vi |
| Break-glass | Emergency authority theo policy, sau đó post-use review |

Không coi manager approval là thay thế cho data owner hoặc system owner. Người phê duyệt phải có thẩm quyền đối với loại tài nguyên và rủi ro liên quan.

### 4.4. Provisioning và xác minh

Sau approval:

1. Kiểm tra request chưa hết hạn hoặc bị hủy.
2. Xác minh approval gắn đúng beneficiary, scope và role.
3. Cấp quyền qua IAM/identity workflow có audit.
4. Kiểm tra group/role mapping ở hệ thống đích.
5. Kiểm tra quyền thực tế bằng policy evaluation hoặc access test phù hợp.
6. Xác minh MFA/session requirement nếu áp dụng.
7. Thông báo kết quả và expiry date.
8. Đóng request với evidence và actor.

Provisioning nên idempotent để retry không tạo group membership hoặc entitlement trùng. Nếu downstream provisioning timeout, kiểm tra trạng thái trước khi gửi lại lệnh.

## 5. Quy trình thay đổi quyền

Thay đổi quyền cần được quản lý như một thay đổi có phạm vi, không phải thêm role tùy tiện.

### 5.1. Các trường hợp phổ biến

- Người dùng chuyển team hoặc project.
- Thay đổi trách nhiệm/on-call rotation.
- Tăng hoặc giảm phạm vi tenant/region.
- Nâng từ read-only sang write hoặc operator.
- Vendor đổi nhân sự support.
- Service account chuyển owner hoặc đổi chức năng.
- Tài nguyên chuyển môi trường hoặc classification.

### 5.2. Reconcile quyền cũ và mới

Trước khi áp dụng, tạo diff:

- Entitlement hiện tại.
- Entitlement cần giữ.
- Entitlement cần thêm.
- Entitlement cần thu hồi.
- Quyền không xác định owner hoặc không còn usage.
- Xung đột policy và thời gian chuyển tiếp.

Diff cần được review theo rủi ro. Với mover, không chỉ thêm role mới; cần xử lý quyền cũ và các token/session đang đại diện cho quyền cũ.

### 5.3. Chuyển đổi không làm gián đoạn công việc

Một số thay đổi cần phối hợp để không làm gián đoạn ca trực hoặc pipeline. Có thể giữ quyền cũ trong một cửa sổ bàn giao ngắn nếu owner phê duyệt, nhưng phải có:

- Lý do cụ thể.
- Scope giới hạn.
- Thời điểm thu hồi đã định.
- Người chịu trách nhiệm.
- Alert nếu quyền còn tồn tại quá hạn.

Không để “bàn giao” trở thành ngoại lệ vô thời hạn.

## 6. Quy trình thu hồi quyền

Thu hồi phải bao phủ mọi đường truy cập, không chỉ xóa một group membership.

### 6.1. Các lớp cần kiểm tra

- Identity provider và directory account.
- SSO sessions, refresh tokens và active sessions.
- Cloud IAM roles, access keys và temporary credentials.
- Local accounts trên host, database, appliance và SaaS.
- SSH keys, certificates, VPN profiles và device access.
- API keys, OAuth grants, PATs và webhook credentials do người đó sở hữu.
- Repository, CI/CD, artifact registry và deployment permissions.
- Database roles, data warehouse và analytics tools.
- Incident, monitoring, ticketing và vendor support portals.
- Shared resource ownership, scheduled jobs và automation.

### 6.2. Thứ tự thu hồi

Thứ tự cụ thể tùy policy và incident, nhưng cần phối hợp để chặn khả năng truy cập trong khi vẫn giữ hoạt động cần thiết. Ví dụ:

1. Nhận sự kiện leaver/mover đã xác thực và xác định effective time.
2. Disable identity hoặc chặn authentication theo policy.
3. Revoke session/refresh token và credential có thể tiếp tục hoạt động.
4. Thu hồi group membership, role và local/downstream access.
5. Rotate secret/key dùng chung nếu người đó từng biết hoặc có thể truy cập.
6. Chuyển ownership tài nguyên cần duy trì.
7. Xác minh tất cả hệ thống downstream đã áp dụng thay đổi.
8. Ghi exception, lỗi đồng bộ và người chịu trách nhiệm xử lý.

Với trường hợp nghi ngờ compromise, security incident process có thể yêu cầu khóa/revoke ngay trước khi hoàn tất các bước ownership transfer. Continuity của service được xử lý song song bởi owner khác.

### 6.3. Token và session có thể còn hiệu lực

Xóa quyền trong directory không luôn làm token đã cấp mất hiệu lực ngay. Kiểm tra:

- Token TTL và refresh behavior.
- Session revocation/introspection support.
- Cache của group/role membership ở ứng dụng.
- API key hoặc personal access token độc lập với SSO.
- Local account hoặc credential đã được copy ra ngoài hệ thống quản lý.

Nếu không thể revoke ngay, cần biện pháp giảm thiểu như disable principal, rotate credential, chặn network path hoặc chờ token expiry trong giới hạn policy, đồng thời ghi risk và deadline.

### 6.4. Không xóa identity trước khi xử lý ownership

Trước khi xóa vĩnh viễn tài khoản, chuyển quyền sở hữu repository, dashboard, alert, service account, job, document và các tài nguyên cần duy trì. Lưu audit theo retention policy. Có thể disable trước và xóa sau khi đã hoàn thành các bước giữ lại dữ liệu/ownership hợp lệ.

## 7. Quyền đặc quyền và Just-in-Time access

Quyền admin, root, database owner hoặc cloud administrator có thể gây tác động lớn. Nên giới hạn thời gian và kiểm soát cách kích hoạt.

### 7.1. Privileged Access Management (PAM)

PAM có thể cung cấp:

- Vault hoặc broker cho credential đặc quyền.
- Session recording/command audit theo policy.
- Approval và checkout workflow.
- Credential rotation sau sử dụng.
- Access policy theo target, thời gian và lý do.
- Revoke session và quyền khi kết thúc.

PAM không thay thế least privilege. Nếu một role quá rộng, việc cấp nó qua PAM vẫn có thể tạo rủi ro lớn.

### 7.2. Just-in-Time (JIT) access

JIT cấp quyền ngay trước khi thực hiện một nhiệm vụ và tự hết hạn sau khoảng thời gian đã duyệt.

Một quy trình JIT cần:

1. Requester chọn resource, action, lý do và thời lượng.
2. Policy xác định approver và yêu cầu MFA/step-up authentication.
3. Hệ thống cấp quyền tạm thời đúng scope.
4. Ghi session/command/audit theo policy.
5. Tự thu hồi khi hết hạn hoặc khi task hoàn tất.
6. Xác minh entitlement đã bị xóa và token/session không còn dùng được.

JIT giảm quyền thường trực nhưng cần kiểm tra clock, expiry processing và downstream propagation. Nếu cleanup job bị lỗi, phải có alert và quy trình thu hồi thủ công.

### 7.3. Break-glass access

Break-glass dùng khi đường truy cập bình thường không hoạt động hoặc incident cần quyền khẩn cấp. Tài khoản/role này phải:

- Được định nghĩa và bảo vệ trước incident.
- Chỉ dùng cho mục đích và scope khẩn cấp.
- Có cơ chế xác thực mạnh và lưu credential an toàn.
- Có người/role được phép kích hoạt.
- Ghi lại actor, lý do, thời gian và thao tác.
- Gửi alert khi được sử dụng.
- Có review độc lập sau khi sử dụng.
- Thu hồi/rotate credential và đóng phiên khi kết thúc.

Không dùng break-glass như tài khoản quản trị thường ngày. Không lưu password hoặc recovery code trong runbook chung.

## 8. Service account, bot và workload identity

Tài khoản máy thường tồn tại lâu hơn người dùng và dễ bị bỏ quên khi service thay đổi.

### 8.1. Metadata bắt buộc

Mỗi non-human identity cần:

- Identity ID và loại workload.
- Business/technical purpose.
- Owner chính và backup team.
- Service/repository/pipeline sử dụng.
- Resource, action và environment scope.
- Credential source và rotation method.
- Token/key/certificate expiry hoặc rotation policy.
- Last-used/last-verified.
- Decommission trigger và cleanup procedure.

### 8.2. Ưu tiên workload identity

Nếu nền tảng hỗ trợ, dùng managed identity, federation hoặc short-lived token thay cho static key dài hạn. Giới hạn audience, subject, repository, branch, environment hoặc workload attributes để token chỉ được cấp cho workload mong muốn.

### 8.3. Rotation và thu hồi

Khi workload đổi owner hoặc decommission:

1. Xác định tất cả consumer của identity.
2. Chuyển sang identity mới nếu cần continuity.
3. Cập nhật secret/config và xác minh consumer.
4. Thu hồi credential cũ.
5. Xác minh không còn usage.
6. Xóa policy, role binding và automation trigger không còn cần.
7. Cập nhật inventory và audit.

Không thu hồi service identity chỉ vì owner cá nhân nghỉ việc nếu workload vẫn cần hoạt động. Chuyển ownership sang team và rotation credential theo policy.

## 9. Vendor và contractor access

Truy cập của bên thứ ba cần có sponsor nội bộ và giới hạn theo hợp đồng/nhiệm vụ.

Kiểm soát nên gồm:

- Xác minh danh tính và tổ chức của người truy cập.
- Sponsor/business owner và system owner.
- Scope theo tenant, resource, environment và operation.
- Thời hạn gắn với support window/hợp đồng.
- MFA và thiết bị/session policy phù hợp.
- Không dùng shared account nếu cần attribution.
- Session/audit logging và giám sát theo policy.
- Quy trình gia hạn hoặc thu hồi khi vendor đổi nhân sự/kết thúc hợp đồng.
- Xử lý credential mà vendor đã từng truy cập.

Khi support access được cấp cho vendor, cần xác định họ có thể xem dữ liệu nào, tải dữ liệu không, thực hiện thay đổi nào và ai giám sát. Không cấp quyền production rộng chỉ để vendor “tự điều tra”.

## 10. Access review và recertification

Quyền đúng tại thời điểm cấp có thể không còn đúng sau nhiều tháng. Access review giúp owner xác nhận quyền còn cần thiết.

### 10.1. Phạm vi review

- Quyền production và privileged roles.
- Quyền đọc dữ liệu restricted/confidential.
- Vendor/contractor accounts.
- Service accounts và workload identities.
- Break-glass accounts.
- Local accounts và quyền ngoài SSO/IAM trung tâm.
- Group có quyền kế thừa hoặc nested membership.
- Tài khoản inactive nhưng vẫn có entitlement.

### 10.2. Câu hỏi reviewer cần trả lời

- Identity còn tồn tại và còn hợp lệ không?
- Owner có xác nhận người/workload vẫn cần quyền không?
- Role/action/scope còn đúng với nhiệm vụ không?
- Có quyền không dùng hoặc quyền trùng không?
- Quyền có cần thời hạn ngắn hơn không?
- Có xung đột separation of duties không?
- Credential/token có còn hoạt động và được quản lý không?
- Hệ thống downstream có đồng bộ với nguồn IAM không?

### 10.3. Kết quả review

Mỗi entitlement cần một kết quả rõ:

- `RETAIN`: giữ nguyên với lý do và owner.
- `REDUCE`: thu hẹp role/scope.
- `REVOKE`: thu hồi quyền.
- `REPLACE`: chuyển sang role/identity khác.
- `INVESTIGATE`: thiếu dữ liệu hoặc owner không xác nhận.

Không coi việc gửi email review là hoàn thành. Cần theo dõi response, thực hiện thay đổi và xác minh quyền thực tế đã được cập nhật.

### 10.4. Tần suất theo rủi ro

Quyền đặc quyền, production admin, vendor access và restricted data cần review thường xuyên hơn quyền read-only ít rủi ro. Tần suất phải theo policy của tổ chức và yêu cầu pháp lý/hợp đồng; không có một chu kỳ phù hợp cho mọi loại quyền.

## 11. Audit trail và bằng chứng

Quy trình quyền phải trả lời được ai yêu cầu, ai phê duyệt, ai thực thi, quyền nào thay đổi và khi nào.

### 11.1. Audit event

Một event nên có:

- Request/approval ID.
- Subject/requester/beneficiary identity.
- Actor thực thi provisioning/deprovisioning.
- Resource, role, action và scope.
- Previous state và new state.
- Reason/business justification.
- Approver và authority reference.
- Effective time, expiry và completion time.
- Result/error và downstream systems đã cập nhật.
- Correlation ID để liên kết các hệ thống.

Không ghi password, token, private key hoặc secret vào audit. Lưu metadata và secure reference.

### 11.2. Integrity và retention

Audit log cần được bảo vệ khỏi sửa/xóa trái phép và giữ theo retention policy. Hệ thống cần đồng bộ thời gian đủ tốt để liên kết event xuyên nhiều nền tảng. Quyền đọc audit cũng cần giới hạn và được ghi nhận.

### 11.3. Bằng chứng hoàn tất

Một request chỉ nên đóng khi có bằng chứng tương ứng:

- Provisioning: entitlement xuất hiện đúng trên hệ thống đích.
- Change: quyền cũ được gỡ, quyền mới đúng scope.
- Revocation: session/credential/group/downstream access đã bị vô hiệu hóa hoặc exception có owner/deadline.
- JIT: quyền tự hết hạn và đã xác minh bị thu hồi.
- Access review: quyết định đã được thực hiện, không chỉ được ghi nhận.

## 12. Tự động hóa quy trình quyền

Workflow có thể giảm thời gian và sai sót nếu giữ nguyên policy gate.

### 12.1. Luồng tổng quát

```mermaid
flowchart TD
    A[HR, contract or access request event] --> B[Verify requester and beneficiary]
    B --> C[Resolve role, resource and scope]
    C --> D[Evaluate policy and conflicts]
    D --> E{Approval required?}
    E -->|Yes| F[Collect owner/security/data approval]
    E -->|No| G[Provision or change entitlement]
    F --> H{Approved and still valid?}
    H -->|No| X[Reject or request clarification]
    H -->|Yes| G
    G --> I[Verify target system and effective permissions]
    I --> J[Record audit and notify owner]
    K[Leaver, expiry or revoke request] --> L[Disable/revoke identity and sessions]
    L --> M[Remove downstream roles and credentials]
    M --> N[Verify revocation and transfer ownership]
    N --> O[Record evidence and close]
```

### 12.2. Idempotency và retry

Mỗi request cần ID ổn định. Retry provisioning không được tạo entitlement trùng; retry revoke cần tiếp tục kiểm tra các hệ thống downstream. Nếu API timeout sau khi thay đổi đã commit, đọc trạng thái hiện tại trước khi gửi lại lệnh.

### 12.3. Downstream propagation

Một người có thể có quyền trong directory, cloud IAM, database, SaaS và local account. Workflow cần theo dõi từng connector/system:

- `PENDING`: chưa gửi hoặc đang chờ.
- `APPLIED`: hệ thống đích xác nhận.
- `FAILED_RETRYABLE`: lỗi tạm thời, retry theo policy.
- `FAILED_FINAL`: cần xử lý thủ công.
- `UNKNOWN`: không xác định thao tác đã commit chưa.
- `EXCEPTION`: có lý do được phê duyệt để giữ quyền tạm thời.

Không đánh dấu toàn bộ leaver request hoàn tất khi một hệ thống quan trọng vẫn `UNKNOWN` mà không có owner và escalation.

### 12.4. Fail closed khi nguồn sự kiện không đáng tin

Nếu HR event, contract end date hoặc requester identity không xác thực được, không tự cấp quyền. Nếu sự kiện leaver có độ tin cậy thấp nhưng có dấu hiệu security risk, chuyển security/HR escalation theo policy để xác minh nhanh, không tự bỏ qua hoặc tự diễn giải dữ liệu.

## 13. Metrics và cảnh báo cho access lifecycle

Theo dõi cả tốc độ xử lý và chất lượng kiểm soát.

| Nhóm | Metric/indicator | Câu hỏi |
|---|---|---|
| Request | Request count, approval wait, completion time | Yêu cầu được xử lý đúng hạn không? |
| Provisioning | Success/failure, downstream propagation lag | Quyền đã xuất hiện đúng ở hệ thống đích chưa? |
| Revocation | Time-to-disable, token/session revocation lag | Quyền có bị thu hồi kịp thời không? |
| Orphan access | Entitlement không có owner hoặc beneficiary hợp lệ | Có quyền mồ côi không? |
| Privilege | Admin count, standing privilege, JIT usage | Quyền đặc quyền có bị mở rộng không? |
| Temporary access | Expired-but-active entitlement | Quyền tạm thời có bị giữ quá hạn không? |
| Review | Review completion, overdue decision, revoke backlog | Owner đã xác nhận quyền chưa? |
| Service identity | Owner coverage, last-used, credential age | Tài khoản máy có được quản lý không? |
| Vendor access | Active external identities, expiry and sponsor coverage | Vendor access còn hợp lệ không? |
| Audit | Missing events, ingestion delay, retention status | Có thể truy vết thay đổi quyền không? |

Alert cần route đến identity/IAM owner, service owner hoặc security theo loại lỗi. Ví dụ: leaver provisioning không hoàn tất trong SLA; privileged role không có approval; JIT entitlement còn active sau expiry; audit pipeline ngừng ingest; hoặc vendor account vượt ngày kết thúc.

Không dùng một con số “số lượng tài khoản” để đánh giá posture. Cần phân đoạn theo loại identity, quyền, owner và criticality.

## 14. Runbook xử lý các tình huống quyền truy cập

### 14.1. Người dùng không truy cập được sau khi cấp quyền

1. Xác minh danh tính và request ID.
2. Kiểm tra approval, role, scope và effective time.
3. Kiểm tra group membership/entitlement ở identity provider.
4. Kiểm tra downstream sync, token claims và application policy cache.
5. Xác định lỗi AuthN hay AuthZ.
6. Không cấp admin rộng để khắc phục tạm thời.
7. Sửa mapping/scope theo owner approval và kiểm tra lại.
8. Ghi evidence và đóng request.

### 14.2. Mover vẫn giữ quyền cũ

1. Xác nhận sự kiện thay đổi vai trò và ngày hiệu lực.
2. Xuất entitlement hiện tại và so với role mới.
3. Xác định quyền cũ không còn cần và quyền xung đột.
4. Xin owner phê duyệt nếu có exception bàn giao.
5. Thu hồi quyền cũ và token/session liên quan.
6. Kiểm tra các hệ thống downstream/local account.
7. Ghi quyền còn lại, owner và expiry nếu exception được duyệt.

### 14.3. Leaver nhưng downstream account còn hoạt động

1. Xác nhận leaver event và effective time.
2. Đánh giá risk/urgency với HR/security theo policy.
3. Disable identity chính và revoke session/token phù hợp.
4. Xác định hệ thống downstream chưa nhận deprovision.
5. Thu hồi local account, API key, SSH key hoặc role còn hiệu lực.
6. Rotate shared secret nếu người dùng từng biết hoặc có quyền đọc.
7. Chuyển ownership tài nguyên cần duy trì.
8. Xác minh truy cập bị từ chối và audit được ghi.
9. Ghi exception và escalation nếu còn hệ thống chưa xử lý.

### 14.4. Break-glass được sử dụng

1. Xác minh incident và actor theo policy.
2. Ghi activation time, reason, scope và authority.
3. Giám sát session/command theo quy định.
4. Khi kết thúc, disable/revoke session và credential tạm.
5. Kiểm tra thay đổi đã thực hiện và tác động.
6. Rotate credential nếu policy yêu cầu.
7. Thực hiện post-use review và action items.

## 15. Ví dụ: cấp quyền production operator cho on-call

Một kỹ sư được thêm vào lịch on-call của `order-platform`. Họ cần quan sát SLI, xem log và thực hiện một số thao tác phục hồi có giới hạn.

Quy trình có thể:

1. Nhận sự kiện on-call assignment từ schedule đã được quản lý.
2. Xác minh người dùng là thành viên hợp lệ của team.
3. Gán role `order-service-observer` cho quyền đọc dashboard/log đã mask.
4. Cấp role `order-service-operator` qua JIT khi cần thao tác cụ thể.
5. Yêu cầu MFA/step-up và approval nếu hành động thuộc nhóm high-impact.
6. Giới hạn target theo service/region và thời lượng ca trực hoặc task.
7. Ghi session/audit và thông báo owner.
8. Khi kết thúc rotation, thu hồi JIT/temporary entitlement và kiểm tra không còn quyền thừa.

Kỹ sư không mặc nhiên nhận database admin hoặc quyền export dữ liệu người dùng chỉ vì đang trực on-call.

## 16. Ví dụ: thu hồi quyền của contractor

Một contractor kết thúc hợp đồng vào thời điểm đã xác định. Họ từng truy cập repository, staging, production support portal và vendor collaboration workspace.

Quy trình cần:

1. Nhận end-date từ contract/HR source đã xác thực.
2. Xác định sponsor và toàn bộ hệ thống trong access inventory.
3. Disable identity tại thời điểm hiệu lực theo policy.
4. Revoke SSO sessions, tokens, SSH keys và personal access tokens.
5. Xóa membership ở repository, cloud, staging, support portal và workspace.
6. Kiểm tra local account và credential mà contractor có thể đã truy cập.
7. Chuyển ownership issue, dashboard hoặc artifact cần duy trì.
8. Xác minh downstream systems đã áp dụng thay đổi.
9. Ghi nhận exception nếu vendor support cần giữ quyền cho người khác trong cùng tổ chức.

Không thu hồi toàn bộ vendor organization account nếu chỉ một contractor rời dự án; cần xác định đúng beneficiary và scope.

## 17. Mẫu access request

```yaml
access_request:
  request_id: "AR-[identifier]"
  requester: "[verified identity]"
  beneficiary: "[person or workload identity]"
  beneficiary_type: human
  business_justification: "[specific task and purpose]"
  target:
    system: order-platform
    resource: production-observability
    environment: production
    tenant_scope: "[approved scope]"
  requested_entitlement:
    role: order-service-observer
    actions: [read_dashboard, read_masked_logs]
    data_classification: internal
  validity:
    starts_at: "[UTC timestamp]"
    expires_at: "[UTC timestamp]"
  references:
    team_assignment: "[HR/on-call reference]"
    change_or_incident: "[optional reference]"
  approvals:
    - role: service-owner
      status: approved
      actor: "[approver identity]"
      at: "[UTC timestamp]"
  execution:
    status: pending
    executor: "[IAM workflow identity]"
    target_systems: ["[identity provider]", "[observability platform]"]
```

Đây là mẫu minh họa. Không đưa token, password hoặc dữ liệu nhạy cảm vào request. Approval thực tế cần được kiểm tra từ hệ thống phê duyệt có thẩm quyền, không chỉ tin vào trường văn bản.

## 18. Mẫu access change/revocation record

```yaml
access_change:
  change_id: "AC-[identifier]"
  subject: "[identity reference]"
  event_type: mover  # joiner | mover | leaver | expiry | emergency
  effective_at: "[UTC timestamp]"
  previous_entitlements:
    - "[old role/resource]"
  desired_entitlements:
    - "[role/resource to retain or add]"
  revoke_entitlements:
    - "[role/resource to remove]"
  approvals:
    required: true
    references: ["[approval IDs]"]
  downstream_results:
    - system: "[target system]"
      status: applied  # pending | applied | failed | unknown | exception
      verified_at: "[UTC timestamp]"
  sessions_and_credentials:
    sessions_revoked: true
    tokens_revoked: "[verified/not-supported/unknown]"
    keys_rotated: "[not-required/completed/pending]"
  ownership_transfer:
    completed: true
    reference: "[handoff reference]"
  outcome: completed
  evidence_reference: "[restricted audit reference]"
```

## 19. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ thêm quyền, không bỏ quyền cũ | Privilege accumulation | Mover workflow phải có entitlement diff và revoke step |
| Cấp quyền theo team name chung | Người dùng nhận scope rộng hơn nhiệm vụ | Role theo function/resource và data class |
| Manager tự duyệt mọi quyền | Bỏ qua system/data owner và separation of duties | Approval theo loại tài nguyên và rủi ro |
| Dùng shared account | Không truy vết được actor | Identity cá nhân/workload riêng |
| Xóa group nhưng không revoke token | Session/token cũ vẫn hoạt động | Kiểm tra token/session/local credentials |
| Disable IdP nhưng bỏ sót local account | Đường truy cập ngoài SSO vẫn mở | Downstream inventory và verification |
| Quyền tạm thời không tự hết hạn | Temporary privilege thành standing privilege | Expiry enforcement và overdue alert |
| Break-glass dùng thường xuyên | Bỏ qua kiểm soát bình thường | Monitor, review và rotate sau sử dụng |
| Không chuyển ownership trước khi xóa tài khoản | Mất quyền quản trị resource/job/alert | Ownership transfer và staged deprovision |
| Không review service account | Credential mồ côi tồn tại lâu | Owner, last-used và decommission lifecycle |
| Đóng request khi API trả success | Downstream có thể chưa áp dụng quyền | Kiểm tra effective permission trên hệ thống đích |
| Access review chỉ gửi email | Quyền không được thay đổi thực tế | Theo dõi decision, execution và evidence |

## 20. Checklist ORR cho quy trình thêm, đổi và thu hồi quyền

Reviewer cần xác nhận:

1. Có quy trình joiner-mover-leaver với trigger, owner và effective time rõ ràng.
2. Human identity, workload identity, vendor identity và emergency identity được phân biệt.
3. Authentication và authorization được kiểm soát riêng.
4. RBAC/ABAC role, resource scope, environment và data classification được định nghĩa.
5. Access request có beneficiary, purpose, target, action, duration và approval phù hợp.
6. Least privilege, need-to-know và separation of duties được áp dụng theo risk tier.
7. Provisioning/change/revocation có xác minh trên tất cả downstream systems.
8. Mover workflow thu hồi quyền cũ và xử lý token/session liên quan.
9. Leaver workflow revoke identity, sessions, credentials, local accounts và vendor access theo policy.
10. Ownership tài nguyên được chuyển trước khi xóa identity khi cần.
11. Privileged access có PAM/JIT hoặc control tương đương, expiry và audit.
12. Break-glass có authority, alert, scope, credential protection và post-use review.
13. Service accounts có owner, scope, credential lifecycle và decommission path.
14. Vendor/contractor access có sponsor, expiry, MFA và audit.
15. Access review có reviewer, decision, remediation và evidence.
16. Audit trail ghi actor, approver, scope, previous/new state và kết quả mà không lưu secret.
17. Có alert cho leaver failure, orphan privilege, expired temporary access và audit pipeline gap.
18. Runbook xử lý access failure, mover, leaver và break-glass đã được kiểm thử.

Các thiếu sót có thể chặn phát hành gồm: không có quy trình thu hồi khi người dùng rời tổ chức; quyền production không có owner/approval; không thể revoke token hoặc local account; quyền đặc quyền tồn tại thường trực mà không có kiểm soát; service account không có owner; hoặc không có bằng chứng xác minh downstream access đã bị thu hồi. Ngoại lệ cần người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

## 21. Tiêu chí hoàn thành

Quy trình quản lý quyền sẵn sàng cho production khi nhóm có thể trả lời và chứng minh:

- Sự kiện nào tạo yêu cầu cấp, đổi hoặc thu hồi quyền?
- Danh tính và beneficiary được xác minh từ nguồn nào?
- Ai sở hữu resource/data và ai có quyền phê duyệt?
- Role, action, scope, environment và thời hạn nào được cấp?
- Quyền cũ nào phải bỏ khi người dùng chuyển vai trò?
- Khi leaver xảy ra, session, token, key, local account và downstream access được thu hồi thế nào?
- Ai chịu trách nhiệm với service account và vendor identity?
- Quyền đặc quyền được cấp JIT hoặc break-glass ra sao?
- Access review phát hiện và xử lý quyền không còn cần như thế nào?
- Bằng chứng nào chứng minh quyền thực tế đã được thêm, đổi hoặc thu hồi?
- Nếu hệ thống downstream không phản hồi, ai nhận alert và cách xử lý là gì?

Quy trình thêm, đổi và thu hồi quyền tốt giúp đội vận hành duy trì khả năng truy cập cần thiết mà không để quyền tồn tại vượt quá nhiệm vụ. Khi danh tính, owner, approval, scope, expiry, downstream verification và audit được quản lý xuyên suốt vòng đời, ORR có thể xác nhận các thao tác production được thực hiện bởi đúng chủ thể và quyền truy cập có thể được thu hồi đáng tin cậy khi không còn cần thiết.
