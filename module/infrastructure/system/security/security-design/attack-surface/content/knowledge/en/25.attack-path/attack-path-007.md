# Management path: quản lý và giảm đường tấn công qua mặt phẳng quản trị

**Management path** là chuỗi thành phần, danh tính, quyền và kết nối cho phép con người hoặc hệ thống quản trị quan sát, cấu hình, triển khai, vận hành và khôi phục tài nguyên. Đường này có thể đi qua identity provider, thiết bị quản trị, VPN hoặc ZTNA, bastion, privileged access management (PAM), cổng quản trị, API điều khiển, hệ thống orchestration, CI/CD, Infrastructure as Code (IaC), secret manager và control plane của cloud.

Trong phân tích attack path, management path cần được xem như một đường có khả năng biến quyền truy cập ban đầu thành quyền kiểm soát rộng hơn. Một tài khoản helpdesk bị chiếm có thể truy cập portal; portal có thể cấp quyền tạm thời; quyền đó có thể cho phép thay đổi cấu hình cluster; cluster có thể đọc secret hoặc triển khai workload; workload có thể tiếp cận dữ liệu production. Mỗi bước có điều kiện và ranh giới tin cậy riêng. Nếu chỉ kiểm kê tài khoản admin hoặc chỉ rà soát firewall, tổ chức có thể bỏ sót chuỗi phụ thuộc khiến một quyền tưởng như giới hạn trở thành quyền điều khiển hạ tầng.

Bài học này tập trung vào cách kiểm kê, mô hình hóa, xác minh, giám sát và giảm attack path qua mặt phẳng quản trị của ứng dụng, API, cloud, danh tính, mạng và chuỗi cung ứng.

## 1. Management path trong mô hình attack path

Management plane là tập hợp giao diện, API, dịch vụ và quyền dùng để điều khiển tài nguyên. Nó khác với data plane xử lý lưu lượng hoặc giao dịch nghiệp vụ, dù hai mặt phẳng có thể chia sẻ hạ tầng và identity. Một lỗ hổng trong management plane thường có phạm vi tác động lớn vì cho phép thay đổi cấu hình, cấp quyền, triển khai phần mềm, tạo credential hoặc điều khiển nhiều workload.

Một management path có thể được biểu diễn như chuỗi:

~~~text
Initial foothold
  -> trusted access channel
  -> management identity
  -> privileged session or delegated role
  -> management interface/API
  -> control-plane action
  -> managed resource
  -> expanded access or business impact
~~~

Đây là mô hình phân tích, không phải một đường cố định. Một hệ thống có thể có nhiều điểm bắt đầu và nhiều nhánh. Attack path có thể bắt đầu từ:

- Tài khoản nhân viên hoặc nhà thầu bị chiếm.
- Thiết bị quản trị không được bảo vệ đầy đủ.
- VPN, ZTNA, bastion hoặc remote support gateway.
- Service account, automation identity hoặc CI/CD runner.
- Cloud console, control-plane API hoặc orchestration endpoint.
- Công cụ quản trị database, network, endpoint hoặc security platform.
- Quy trình break-glass hoặc tài khoản khôi phục.
- Secret, token hoặc certificate bị lộ trong pipeline.

Mục tiêu kiểm kê là xác định đường nào có thể dẫn đến hành động quản trị có ảnh hưởng, điều kiện nào cho phép chuyển từ bước này sang bước tiếp theo và kiểm soát nào ngăn hoặc phát hiện chuỗi đó.

### 1.1. Phân biệt management path với data path

Data path chủ yếu mô tả dữ liệu đi từ nguồn đến consumer và các phép xử lý trên đường đi. Management path mô tả ai hoặc thành phần nào có thể điều khiển hệ thống tạo, chuyển, lưu, bảo vệ hoặc xử lý dữ liệu.

Ví dụ:

| Khía cạnh | Data path | Management path |
|---|---|---|
| Đối tượng chính | Request, event, file, record | Identity, session, role, config, command |
| Thành phần | API, queue, database, ETL | IdP, PAM, bastion, admin API, control plane |
| Hành động | Read, write, transform, publish | Grant, configure, deploy, rotate, disable |
| Rủi ro | Disclosure, tampering, loss | Privilege escalation, control-plane takeover |
| Bằng chứng | Data lineage, access log, event trace | Session audit, role change, command/action log |
| Kiểm soát | Data authorization, encryption, validation | MFA, JIT, approval, device trust, least privilege |

Hai loại đường có thể giao nhau. Một management path có thể cấp quyền đọc data path, thay đổi route của dữ liệu hoặc tắt logging bảo vệ data path. Vì vậy cần liên kết inventory của hai mặt phẳng khi phân tích tác động.

### 1.2. Management path không chỉ dành cho con người

Automation có thể có quyền cao hơn nhân viên thông thường. Deployment runner, configuration controller, backup job, cloud function hoặc service account có thể tạo tài nguyên, đọc secret, cập nhật policy và gọi management API.

Mỗi automation identity cần có owner, mục đích, phạm vi, thời hạn, nguồn thực thi, cách xác thực, quyền đích và cơ chế thu hồi. Không giả định một tác vụ tự động là an toàn chỉ vì không có người đăng nhập tương tác.

## 2. Thành phần của management path

Kiểm kê theo lớp giúp tìm các điểm nối và quyền chuyển tiếp. Một đường điển hình có thể gồm các lớp sau:

| Lớp | Thành phần thường gặp | Câu hỏi bảo mật |
|---|---|---|
| Identity source | IdP, directory, federation, MFA | Ai xác thực và phát claim? |
| Admin endpoint | Laptop quản trị, VDI, PAW | Thiết bị nào được phép mở phiên? |
| Access broker | VPN, ZTNA, bastion, proxy | Ai được kết nối đến đâu? |
| Privilege broker | PAM, JIT, approval workflow | Ai cấp quyền, trong bao lâu? |
| Management interface | Console, admin portal, CLI, API | Những hành động nào có thể thực hiện? |
| Control plane | Cloud API, Kubernetes API, hypervisor | Quyền điều khiển bao phủ tài nguyên nào? |
| Automation | CI/CD, IaC, orchestrator, runbook | Code và job nào có thể thay đổi môi trường? |
| Secret service | Vault, KMS, certificate authority | Identity nào có thể lấy hoặc dùng credential? |
| Evidence and monitoring | Audit, SIEM, session recording | Có thể phát hiện và truy vết hành động không? |
| Recovery | Break-glass, backup admin, recovery console | Khôi phục bằng quyền nào và ai giám sát? |

### 2.1. Identity provider và federation

IdP có thể phát token, session cookie, group membership và claims được các management service tin cậy. Nếu một nguồn identity có quyền sửa group hoặc federation mapping, nó có thể tác động đến nhiều hệ thống downstream.

Kiểm kê:

- Nguồn danh tính chính và các nguồn đồng bộ.
- Federation trust, SAML/OIDC application và signing key.
- Group, role mapping, claim transformation và provisioning.
- MFA policy, authentication strength và session lifetime.
- Quyền helpdesk reset MFA, đổi yếu tố hoặc khôi phục tài khoản.
- Quy trình joiner/mover/leaver và deprovisioning.
- Tài khoản local, emergency và tài khoản không liên kết IdP.

Một group được đồng bộ tự động có thể tạo quyền admin trong cloud hoặc platform. Theo dõi thay đổi group, mapping và provisioning như thay đổi management path.

### 2.2. Thiết bị quản trị và access channel

Thiết bị quản trị thường lưu session, token, certificate, SSH key và công cụ có quyền cao. Thiết bị bị xâm nhập có thể cho phép attacker sử dụng phiên đã xác thực mà không cần đánh cắp password.

Xác định:

- Thiết bị được quản lý, compliance state và owner.
- PAW/VDI dành riêng cho tác vụ đặc quyền.
- EDR, disk encryption, patch level và local admin policy.
- Clipboard, drive mapping, browser extension và local forwarding.
- SSH agent, browser profile, cached token và certificate store.
- Remote access channel, split tunneling và network segmentation.
- Thiết bị nhà thầu, hỗ trợ từ xa và thiết bị ngoài tổ chức.

Quyền quản trị production nên yêu cầu thiết bị đáp ứng posture được định nghĩa. Không cho một thiết bị không được quản lý giữ token có thể điều khiển toàn bộ tenant hoặc cluster.

### 2.3. Bastion, VPN và ZTNA

Bastion hoặc access broker tạo điểm kiểm soát kết nối đến management endpoint. Tuy nhiên, việc đi qua bastion không tự chứng minh người dùng có quyền với mọi tài nguyên phía sau.

Kiểm tra:

- Authentication và device posture trước khi cấp phiên.
- Mapping identity đến target host, port, protocol và environment.
- Session duration, idle timeout và re-authentication.
- SSH/RDP recording hoặc command audit phù hợp.
- Port forwarding, tunneling, clipboard và file transfer.
- Quyền local admin trên bastion.
- Cách cập nhật, quản trị và giám sát bastion.
- Khả năng truy cập trực tiếp bỏ qua broker.
- Quy tắc từ mạng người dùng, vendor và workload.

Mỗi kết nối cần có scope cụ thể. Một người được phép vào bastion không đồng nghĩa có quyền truy cập mọi subnet hoặc mọi máy chủ.

### 2.4. PAM và privileged session

PAM có thể cấp credential, mở session, ghi nhận phê duyệt và thu hồi quyền. Cần đánh giá cả quyền quản trị PAM vì người điều khiển policy hoặc vault có thể thay đổi cách cấp mọi đặc quyền.

Kiểm tra:

- Credential vault và quyền checkout.
- JIT/JEA (Just-in-Time/Just-Enough Administration).
- Approval, ticket, reason và dual control.
- Thời hạn quyền, auto-expiry và session termination.
- Password/key rotation sau session.
- Break-glass account và kiểm soát hậu kiểm.
- Quyền chỉnh policy, onboard target và bỏ recording.
- Service account dùng để kết nối target.
- Cách PAM ghi audit và gửi log độc lập.

Không để một người có thể tự cấp quyền, tự phê duyệt, sử dụng quyền và xóa bằng chứng của chính phiên đó.

## 3. Xác định ranh giới tin cậy và quan hệ phụ thuộc

Management path thường đi qua nhiều miền quản trị khác nhau. Ví dụ, IdP do nhóm identity quản lý, PAM do security vận hành, cloud account do platform quản lý và production workload do application team sở hữu. Một đường tấn công có thể đi qua các miền này dù mỗi nhóm chỉ nhìn thấy phần việc của mình.

Lập sơ đồ trust boundary theo:

- Tổ chức, business unit và tenant.
- Cloud account, subscription, project và region.
- Production, staging, development và sandbox.
- Network zone và management subnet.
- Identity domain và federation boundary.
- Control plane và workload/data plane.
- Internal administrator và external vendor.
- Human identity và workload identity.

Với mỗi boundary, ghi rõ:

- Identity được tin cậy và cách xác minh.
- Claim/group/role được chấp nhận.
- Action được phép đi qua boundary.
- Policy enforcement point.
- Network path và protocol.
- Audit source và owner.
- Cách revoke trust hoặc chặn đường khi có incident.

~~~mermaid
flowchart LR
    U[Admin or vendor identity] --> I[Identity provider and MFA]
    I --> D[Managed admin device]
    D --> A[VPN, ZTNA or bastion]
    A --> P[PAM and JIT approval]
    P --> M[Management portal or API]
    M --> C[Cloud or platform control plane]
    C --> R[Managed resources]
    P --> S[Session audit]
    M --> L[Management audit]
    C --> L
    L --> X[Independent monitoring]
~~~

Sơ đồ trên là một mẫu tham khảo. Trong thực tế, có thể có đường trực tiếp từ automation runner đến control plane, đường vendor support hoặc đường recovery không đi qua các bước giống phiên quản trị thông thường. Phải mô hình hóa theo luồng thực tế.

## 4. Kiểm kê management interface và control plane

Mọi giao diện có thể thay đổi trạng thái hệ thống đều cần được đưa vào inventory, kể cả giao diện không có UI.

Các loại interface:

- Web console và admin portal.
- REST, GraphQL, gRPC hoặc cloud management API.
- CLI, SSH, RDP, WinRM và remote shell.
- Kubernetes API server, operator và admission controller.
- Hypervisor, storage, network và firewall controller.
- Database administration endpoint.
- Endpoint management, EDR, backup và monitoring console.
- DNS, certificate authority, KMS và secret management API.
- CI/CD control plane, artifact registry và deployment controller.
- IaC state backend, configuration repository và policy engine.
- Support portal, vendor remote access và emergency console.

Inventory nên ghi nhận:

| Thuộc tính | Nội dung cần ghi |
|---|---|
| Interface | Tên, loại, URL/endpoint, protocol |
| Owner | Team chịu trách nhiệm và escalation contact |
| Environment | Account, project, cluster, region, tier |
| Exposure | Internet, private network, broker-only, local |
| Identity | Human, service, federated, certificate |
| Authentication | MFA, mTLS, workload identity, session |
| Authorization | Role, scope, resource boundary, policy |
| Actions | Read, create, update, delete, grant, deploy |
| Dependencies | IdP, PAM, DNS, KMS, CI/CD, secrets |
| Logging | Authentication, action, API audit, session |
| Recovery | Backup admin, break-glass, fallback route |

Đừng chỉ kiểm kê URL. Một CLI có thể gọi API quản trị trực tiếp; một SDK hoặc automation job có thể thực hiện hành động giống console. Cần inventory cả API operation và identity có thể gọi chúng.

### 4.1. Public exposure và private exposure

Management endpoint public có thể chịu rủi ro scanning, credential attack và khai thác lỗ hổng từ Internet. Endpoint private vẫn có thể bị tiếp cận qua VPN, peering, compromised workload, misconfigured route hoặc account khác trong cùng network.

Không dùng nhãn “internal” như kết luận an toàn. Ghi rõ nguồn có thể kết nối, route, identity, policy và control plane action mà endpoint chấp nhận.

### 4.2. Shadow management interface

Một interface cũ có thể còn tồn tại sau khi chuyển sang portal mới: local admin page, legacy API, debug endpoint, node port, management port hoặc endpoint chỉ dùng khi hỗ trợ. Xác minh bằng inventory, config, network flow, DNS, certificate, code reference và audit. Interface không còn owner hoặc không còn mục đích cần được đưa vào quy trình decommission.

## 5. Mô hình hóa danh tính và quyền đặc quyền

Attack path thường hình thành từ quyền tích lũy hoặc khả năng chuyển đổi identity. Cần lập ma trận principal-action-resource, bao gồm cả quyền gián tiếp.

Phân loại principal:

- Nhân viên, quản trị viên và nhà thầu.
- Nhóm đồng bộ từ directory.
- Service account và workload identity.
- CI/CD runner và deployment bot.
- Cloud function, operator và controller.
- Vendor support identity.
- Break-glass và recovery identity.
- Local account hoặc legacy credential.

Với mỗi principal, ghi:

- Owner, purpose và sponsor.
- Authentication method và credential type.
- Role/group/claim trực tiếp và được kế thừa.
- Quyền có thể assume, impersonate hoặc delegate.
- Resource scope và environment.
- Quyền đọc/ghi secret hoặc cấp identity khác.
- Thời gian sống, rotation, revocation và inactivity.
- Nơi credential được lưu hoặc sử dụng.
- Audit event và quy trình review.

### 5.1. Effective permission

Role gán trực tiếp không phản ánh toàn bộ quyền. Effective permission có thể đến từ group, nested group, inherited role, wildcard policy, resource policy, organization policy, service account impersonation hoặc trust relationship.

Đánh giá quyền bằng cách hợp nhất các nguồn policy thực tế. Kiểm tra cả deny rule, condition, tag, resource scope và policy precedence. Không kết luận “read-only” nếu principal có thể sửa role, tạo credential hoặc triển khai workload với quyền cao hơn.

### 5.2. Quyền chuyển tiếp

Một principal có thể không phải admin nhưng có quyền:

- Thêm thành viên vào group có đặc quyền.
- Cấp role hoặc sửa policy binding.
- Tạo service account hoặc key.
- Impersonate workload identity.
- Sửa pipeline chạy với quyền cao.
- Thay đổi image hoặc artifact được production tin cậy.
- Sửa DNS, route, proxy hoặc certificate.
- Tắt audit, EDR hoặc policy enforcement.

Các quyền này có thể tạo bước chuyển tiếp trong attack graph. Đánh giá hành động mà principal có thể kích hoạt, không chỉ tên role.

### 5.3. Delegation, impersonation và trust policy

Federation, role assumption và service account impersonation tạo cạnh giữa các identity. Ghi rõ ai được assume ai, điều kiện audience/subject, source account, external ID, token lifetime và scope. Tránh trust policy rộng, wildcard principal hoặc điều kiện không ràng buộc environment.

Định kỳ rà soát trust relationship không còn owner hoặc được tạo cho migration đã kết thúc. Mỗi quan hệ phải có purpose, expiry hoặc review date.

## 6. Privilege escalation trong management path

Privilege escalation có thể diễn ra qua nhiều cơ chế:

- Tự thêm vào group hoặc role có quyền cao.
- Sửa policy hoặc trust relationship.
- Tạo credential mới cho principal đặc quyền.
- Impersonate service account có quyền rộng.
- Thay đổi deployment để workload chạy với identity mạnh hơn.
- Sửa CI/CD workflow hoặc runner để thực thi code trong ngữ cảnh đặc quyền.
- Lạm dụng quyền quản trị secret, KMS hoặc certificate.
- Thay đổi admission policy, operator hoặc cluster role.
- Chiếm backup/recovery path có quyền khôi phục toàn bộ môi trường.

Cần phân biệt:

- **Direct privilege:** quyền được gán trực tiếp.
- **Inherited privilege:** quyền kế thừa qua group hoặc hierarchy.
- **Delegated privilege:** quyền cấp hoặc chuyển cho principal khác.
- **Execution privilege:** khả năng chạy code trong workload có identity đặc quyền.
- **Policy control privilege:** khả năng sửa quy tắc quyết định quyền.
- **Evidence control privilege:** khả năng tắt hoặc xóa audit về hành động.

Một principal có thể không đọc dữ liệu trực tiếp nhưng có quyền sửa policy để cấp quyền đọc cho mình. Đây là đường tấn công cần được đưa vào mô hình.

### 6.1. Toxic combination

Một số quyền riêng lẻ có vẻ ít rủi ro nhưng kết hợp lại tạo đường nguy hiểm. Ví dụ:

- Có thể sửa pipeline + pipeline có quyền deploy production.
- Có thể sửa group + group đó được ánh xạ thành cloud admin.
- Có thể tạo service account + có thể gán role rộng cho account.
- Có thể đọc secret + có thể truy cập management endpoint.
- Có thể sửa logging policy + có thể thay đổi chính audit destination.
- Có thể sửa DNS/certificate + có thể điều khiển endpoint quản trị.

Tạo danh sách toxic combination theo platform và business impact. Không chỉ dựa vào role name; cần xác minh từng permission và chuỗi hành động có thể thực hiện.

## 7. Remote access, vendor và support path

Nhà cung cấp và nhóm hỗ trợ thường cần truy cập từ xa để bảo trì, xử lý sự cố hoặc triển khai bản cập nhật. Những đường này có thể tồn tại lâu hơn dự kiến và có quyền truy cập vào nhiều môi trường.

Kiểm kê:

- Vendor, sponsor nội bộ và hợp đồng hỗ trợ.
- Identity riêng cho từng cá nhân, không dùng account chung.
- MFA, device posture và access broker.
- Target system, port, environment và time window.
- Approval, ticket, reason và session recording.
- Quyền file transfer, clipboard, command và tunnel.
- Credential dùng chung hoặc service account liên quan.
- Cách kết thúc session, thu hồi quyền và xác nhận offboarding.
- Quy trình emergency support và hậu kiểm.

Kiểm soát:

- Cấp quyền theo ticket, target và khoảng thời gian cụ thể.
- Yêu cầu MFA mạnh và thiết bị được chấp nhận.
- Không cho vendor truy cập trực tiếp từ Internet đến management endpoint.
- Dùng broker có ghi nhận session và lệnh phù hợp.
- Chặn lateral access ngoài target đã phê duyệt.
- Thu hồi access khi hết hợp đồng hoặc thay đổi nhân sự.
- Review access định kỳ với owner nội bộ.
- Theo dõi login ngoài khung giờ, vị trí hoặc thiết bị bất thường.

Vendor support path cần có owner nội bộ chịu trách nhiệm. Không để vendor tự phê duyệt quyền hoặc tự xác định phạm vi truy cập.

## 8. Cloud management path

Cloud control plane thường cung cấp API để quản lý identity, network, compute, storage, database, key, logging và policy. Một identity có quyền rộng trên organization hoặc subscription có thể ảnh hưởng đến nhiều workload cùng lúc.

Kiểm kê theo hierarchy:

- Organization/tenant và root account.
- Folder, management group, subscription, account hoặc project.
- IAM principal, group, role, policy và trust relationship.
- Network, route, firewall, private endpoint và DNS.
- Compute, Kubernetes, serverless và managed service.
- Storage, database, backup và data lake.
- KMS, secret manager và certificate service.
- Logging, monitoring, security service và audit configuration.
- IaC state, deployment pipeline và cloud automation.

Các câu hỏi trọng tâm:

- Ai có thể tạo hoặc sửa IAM policy?
- Ai có thể tạo access key, token hoặc service account?
- Ai có thể assume role hoặc impersonate principal?
- Ai có thể thay đổi network route hoặc public exposure?
- Ai có thể sửa KMS policy hoặc grant key usage?
- Ai có thể thay đổi audit, log sink hoặc retention?
- Ai có thể tạo workload chạy với privileged identity?
- Ai có thể sửa organization policy hoặc guardrail?
- Ai có thể khôi phục backup hoặc tạo bản sao dữ liệu?
- Có đường quản trị nào bypass identity broker không?

### 8.1. Root và organization-level access

Root hoặc organization administrator có thể thay đổi nhiều control plane cùng lúc. Tách tài khoản root khỏi hoạt động hằng ngày; bảo vệ MFA và recovery method; giới hạn số người biết quy trình; giám sát mọi lần sử dụng; và kiểm tra độc lập sau mỗi lần break-glass.

Không lưu credential root trong script, CI/CD variable hoặc shared password vault không có kiểm soát dual custody. Recovery contact và email của root cũng thuộc management path.

### 8.2. Cross-account và cross-project trust

Một role ở account A có thể assume role ở account B; deployment pipeline ở project trung tâm có thể thay đổi workload của nhiều project. Vẽ trust graph xuyên account, kiểm tra external principal, condition, audience, source identity và permission boundary. Xác định đường đi từ môi trường có mức bảo vệ thấp sang production.

### 8.3. Control-plane API và data-plane side effect

Một thao tác control plane có thể làm lộ data plane: tạo public bucket, thay firewall, đổi database parameter, tạo snapshot hoặc cấp quyền đọc secret. Mỗi management action cần được đánh giá theo tác động cuối cùng lên dữ liệu và dịch vụ.

## 9. Kubernetes, container và orchestration management path

Kubernetes API server và các controller là management plane cho cluster. Quyền tạo workload hoặc sửa cấu hình có thể cho phép sử dụng service account, mount volume, thay đổi network policy hoặc tác động đến node.

Kiểm kê:

- Cluster API endpoint và network exposure.
- Authentication provider, client certificate và service account token.
- ClusterRole, RoleBinding, ClusterRoleBinding và impersonation.
- Admission controller, webhook và policy engine.
- Node, kubelet, container runtime và management port.
- Operator, controller, DaemonSet và privileged workload.
- Secret, ConfigMap, volume, CSI driver và storage class.
- GitOps controller, Helm release và deployment identity.
- Audit policy, control-plane log và cluster event.

Đánh giá quyền theo verb, resource, namespace và scope. Các quyền như create pod, create rolebinding, patch deployment, exec vào pod, đọc secret hoặc impersonate user có thể tạo các đường chuyển tiếp khác nhau.

### 9.1. Workload identity và service account

Pod có thể nhận service account token và dùng token đó gọi API hoặc cloud service. Kiểm tra token projection, audience, expiration, automount policy, role binding và khả năng lấy credential từ workload khác. Mỗi workload chỉ nên nhận identity cần cho chức năng của nó.

### 9.2. Admission và controller

Admission webhook hoặc operator có thể thay đổi workload trước khi chạy. Người có quyền sửa webhook, controller image hoặc policy có thể ảnh hưởng đến mọi resource đi qua. Bảo vệ webhook endpoint, certificate, image provenance, configuration và deployment permission.

### 9.3. GitOps và deployment reconciliation

GitOps controller có thể liên tục áp trạng thái từ repository vào cluster. Repository write access, branch protection, signing, approval và controller identity đều thuộc management path. Một commit được merge có thể tạo quyền hoặc workload mới dù không ai trực tiếp thao tác trên cluster.

## 10. CI/CD, IaC và software delivery management path

Pipeline build/deploy thường có quyền truy cập source, artifact registry, signing key, secret, cloud API và production environment. Đây là đường chuyển từ quyền sửa code/config thành quyền thay đổi hệ thống đang chạy.

Inventory:

- Source repository và quyền write/admin.
- Branch protection, required review và CODEOWNERS.
- Workflow definition, reusable workflow và runner.
- Build agent, container image và package cache.
- Artifact registry, signing service và provenance.
- Environment approval, deployment credential và secret.
- IaC repository, state backend và plan/apply identity.
- GitOps controller và production deployment target.
- Self-hosted runner, network egress và local cache.
- Release process, rollback và emergency deploy.

Kiểm soát:

- Tách quyền sửa pipeline khỏi quyền phê duyệt production.
- Dùng ephemeral runner và làm sạch workspace sau job.
- Không dùng long-lived cloud key nếu workload federation có thể đáp ứng.
- Giới hạn quyền runner theo repository, environment và thời gian.
- Bảo vệ secret theo environment; không đưa secret production vào pull request không tin cậy.
- Pin action, dependency và image theo version/digest.
- Yêu cầu provenance và xác minh artifact trước deploy.
- Tách build identity, signing identity và deployment identity.
- Bảo vệ IaC state và plan artifact như dữ liệu nhạy cảm.
- Audit thay đổi pipeline, environment protection và deployment policy.

### 10.1. Pull request và pipeline từ fork

Pipeline chạy trên code do người ngoài kiểm soát không được nhận secret hoặc token có quyền production. Tách workflow kiểm thử không đặc quyền khỏi workflow phát hành; giới hạn permission token; review workflow change; và không cho untrusted job ghi vào cache/artifact được trusted release sử dụng mà thiếu xác minh.

### 10.2. IaC state và plan

State có thể chứa resource attribute, secret hoặc metadata nhạy cảm. Plan có thể tiết lộ cấu hình và cho thấy thay đổi quyền. Giới hạn read/write state, encryption, locking, versioning và audit. Chỉ identity đã phê duyệt mới được apply; kiểm tra drift và plan trước khi thay đổi production.

## 11. Secret, certificate và key management path

Secret manager, KMS và certificate authority thường là điểm nối giữa identity và quyền truy cập hệ thống. Nếu management path có thể tạo credential, đọc secret hoặc sửa policy key, attacker có thể mở rộng quyền mà không cần khai thác trực tiếp workload.

Kiểm kê:

- Secret store, namespace, mount và access policy.
- KMS key, key policy, grant và rotation schedule.
- Certificate authority, enrollment profile và issuance permission.
- SSH CA, client certificate và workload certificate.
- Secret injection vào CI/CD, pod, VM và function.
- Credential cache, local file, environment và backup.
- Recovery key, escrow và emergency procedure.
- Audit event cho read, decrypt, grant, rotate và revoke.

Kiểm soát:

- Tách quyền quản lý key khỏi quyền sử dụng key khi phù hợp.
- Giới hạn secret theo workload identity, path và purpose.
- Dùng credential ngắn hạn và tự động rotate.
- Không cho deployment job đọc secret không thuộc environment của nó.
- Bảo vệ CA signing key và enrollment policy.
- Theo dõi certificate issuance bất thường hoặc key grant mới.
- Thu hồi credential khi principal, runner hoặc workload bị xâm nhập.
- Test quy trình rotation/revocation và xác minh consumer cập nhật đúng.

Một identity có thể không đọc được secret trực tiếp nhưng có quyền sửa workload để secret được mount vào nơi nó kiểm soát. Cần đưa quyền triển khai và quyền secret vào cùng attack graph.

## 12. Network management path

Network controller, firewall manager, DNS platform, load balancer, service mesh và SDN controller có thể thay đổi khả năng kết nối giữa các thành phần. Quyền quản trị mạng có thể mở đường đến management endpoint hoặc làm giả vị trí của dịch vụ.

Kiểm kê:

- Firewall/security group và network ACL.
- Route table, peering, transit gateway và VPN.
- DNS zone, resolver, delegation và record management.
- Load balancer, reverse proxy và ingress controller.
- Service mesh, sidecar policy và certificate distribution.
- Network controller, SDN và cloud network API.
- Remote access gateway và management subnet.
- Flow log, DNS log và configuration audit.

Đánh giá:

- Ai có thể tạo route hoặc mở port?
- Ai có thể đổi DNS cho management hostname?
- Ai có thể thay certificate hoặc trust anchor?
- Ai có thể thêm peering hoặc kết nối vendor?
- Ai có thể tắt egress control hoặc network policy?
- Có management endpoint nào bị lộ do thay đổi cấu hình?
- Có đường vòng qua IPv6, alternate interface hoặc legacy route không?

Thay đổi network policy phải có owner, scope, reason, review và rollback. Kiểm tra cả cấu hình khai báo lẫn effective route/firewall sau triển khai.

## 13. Break-glass và recovery management path

Break-glass là đường truy cập khẩn cấp khi hệ thống identity, PAM hoặc management broker chính không hoạt động. Nó cần thiết cho khả năng khôi phục nhưng có thể trở thành đường bypass nếu credential luôn sẵn, quyền quá rộng hoặc không có hậu kiểm.

Thiết kế tối thiểu:

- Xác định tình huống được phép sử dụng.
- Chỉ định custodian và người phê duyệt độc lập.
- Bảo vệ credential bằng cơ chế tách quyền hoặc dual custody.
- Dùng MFA hoặc hardware-backed authentication khi có thể.
- Ghi nhận thời điểm, người sử dụng, lý do, scope và action.
- Cảnh báo ngay khi break-glass được sử dụng.
- Giới hạn thời gian và thu hồi/rotate credential sau phiên.
- Hậu kiểm độc lập và lưu bằng chứng.
- Kiểm thử recovery định kỳ trong môi trường kiểm soát.

Recovery path còn bao gồm backup console, hypervisor, backup software, identity recovery, DNS failover và cloud support channel. Nếu recovery identity có thể thay đổi audit hoặc restore dữ liệu, phải đưa nó vào attack path model.

## 14. Quản lý cấu hình và policy của management plane

Management path phụ thuộc vào cấu hình của IdP, access broker, PAM, portal, API, cloud policy và monitoring. Một thay đổi policy có thể mở rộng nhiều đường cùng lúc.

Các loại thay đổi cần quản lý:

- Authentication/MFA/session policy.
- Group/role mapping và federation trust.
- Network allowlist, route và proxy.
- Admin API scope và rate limit.
- PAM approval, duration và target mapping.
- Service account permission và impersonation.
- CI/CD environment protection và runner policy.
- Cloud organization policy, SCP hoặc guardrail.
- Kubernetes RBAC, admission và service account.
- Audit destination, retention và alert suppression.

Mỗi thay đổi nên có:

1. Owner và mục đích nghiệp vụ.
2. Resource/environment chịu tác động.
3. Quyền trước và sau thay đổi.
4. Attack path mới có thể mở ra.
5. Approval phù hợp với mức ảnh hưởng.
6. Test và evidence sau triển khai.
7. Rollback và thời hạn nếu là exception.
8. Audit độc lập với hệ thống bị thay đổi.

Không cho một policy change tự tắt cơ chế kiểm soát hoặc audit mà không có một đường phê duyệt độc lập.

## 15. Xây dựng attack graph cho management path

Attack graph mô tả các node và edge thể hiện điều kiện chuyển từ một trạng thái sang trạng thái khác. Node có thể là principal, device, session, service, role, interface, resource hoặc business asset. Edge có thể là authenticate, connect, assume, delegate, modify, deploy, read-secret hoặc disable-control.

Một mô hình đơn giản:

~~~mermaid
flowchart TD
    A[Compromised employee account] --> B[IdP session]
    B --> C[Remote access broker]
    C --> D[Privileged access request]
    D --> E[Approved admin session]
    E --> F[Cloud management API]
    F --> G[Change workload identity]
    G --> H[Deploy workload]
    H --> I[Access protected resource]
    F --> J[Audit policy change]
    J --> K[Reduced visibility]
~~~

Sơ đồ chỉ mô tả quan hệ giả định để minh họa. Trong assessment thực tế, mỗi edge cần bằng chứng: policy, log, route, configuration, role binding hoặc kết quả kiểm thử được phê duyệt.

### 15.1. Thuộc tính của node

Mỗi node nên có:

- ID ổn định và loại node.
- Owner/team và environment.
- Criticality và data classification.
- Trust level và exposure.
- Identity hoặc resource identifier.
- Quyền hiện có và quyền có thể đạt được.
- Control đang bảo vệ node.
- Evidence source và thời điểm xác minh.

### 15.2. Thuộc tính của edge

Mỗi edge nên có:

- Action hoặc quan hệ.
- Principal thực hiện.
- Điều kiện tiên quyết.
- Permission/policy cho phép.
- Network path hoặc protocol.
- MFA, approval hoặc device condition.
- Thời hạn session/credential.
- Audit event dự kiến.
- Evidence xác minh và confidence.

### 15.3. Điều kiện và nhánh

Không nối hai node chỉ vì chúng có liên quan về mặt tổ chức. Một edge cần điều kiện thực thi rõ. Ví dụ, quyền sửa deployment chỉ dẫn đến quyền truy cập secret nếu workload có thể mount secret đó, identity của workload có quyền phù hợp và attacker có khả năng điều khiển nội dung được triển khai.

Ghi nhận điều kiện thiếu, điều kiện đã được chứng minh và điều kiện chưa xác minh. Không trình bày một chuỗi giả định như một attack path đã xác nhận.

## 16. Phân tích khả năng khai thác và tác động

Đánh giá attack path theo toàn bộ chuỗi, không chỉ điểm yếu riêng lẻ. Một đường có thể cần nhiều điều kiện nhưng vẫn nguy hiểm nếu các bước tự động, khó phát hiện hoặc dẫn đến tài sản có giá trị cao.

Các yếu tố phân tích:

- **Reachability:** điểm bắt đầu có thể tiếp cận từ đâu?
- **Identity assurance:** attacker cần chiếm identity nào và mức bảo vệ ra sao?
- **Privilege transition:** có thể chuyển sang quyền cao hơn không?
- **Scope expansion:** một quyền có thể ảnh hưởng bao nhiêu account, cluster hoặc tenant?
- **Persistence:** quyền/session/credential có tồn tại sau khi kết thúc phiên không?
- **Control bypass:** có thể bypass MFA, approval, PAM hoặc network boundary không?
- **Detection:** hành động có audit và alert kịp thời không?
- **Business impact:** dữ liệu, dịch vụ và hoạt động nào bị ảnh hưởng?
- **Recovery:** có thể cô lập và khôi phục mà không phụ thuộc đường bị xâm nhập không?

Không cộng điểm rủi ro máy móc từ từng node. Một đường có điểm đầu vào ít khả năng nhưng kết thúc ở organization admin hoặc signing key có thể cần ưu tiên cao do tác động. Ngược lại, một đường có nhiều bước nhưng bị chặn bởi approval độc lập và credential ngắn hạn có thể có khả năng thực thi thấp hơn.

### 16.1. Blast radius

Blast radius là phạm vi tài nguyên hoặc nghiệp vụ có thể bị ảnh hưởng sau khi một node bị kiểm soát. Với management path, cần đánh giá:

- Số lượng account/project/cluster chịu quyền.
- Số tenant và loại dữ liệu có thể tiếp cận.
- Số workload có thể deploy hoặc restart.
- Số secret/key có thể đọc hoặc sử dụng.
- Khả năng thay đổi network và identity policy.
- Khả năng tắt audit, backup hoặc security control.
- Mức độ phụ thuộc của dịch vụ khác vào control plane.

### 16.2. Single point of control

Một số node có quyền điều khiển rộng: IdP admin, organization root, PAM administrator, CI/CD deployment identity, KMS administrator hoặc cluster admin. Đánh dấu các node này và kiểm tra có separation of duties, independent audit, recovery path và alert riêng hay không.

## 17. Phát hiện management path bằng nguồn dữ liệu

Không có một nguồn đơn lẻ mô tả đầy đủ management path. Cần kết hợp inventory, policy, network và event telemetry.

Nguồn dữ liệu thường dùng:

- Identity directory, IdP application và sign-in log.
- IAM policy, group membership và role binding.
- PAM session, checkout và approval record.
- VPN/ZTNA/bastion connection log.
- EDR device inventory và device posture.
- Cloud audit log và organization policy.
- Kubernetes audit, RBAC và workload inventory.
- CI/CD run, artifact provenance và deployment history.
- Secret manager, KMS và certificate audit.
- Firewall, DNS, route và network flow log.
- CMDB, asset inventory và service ownership.
- Change management, ticket và incident record.

Chuẩn hóa các event về actor, target, action, source device, session, approval, environment, result và timestamp. Dùng correlation ID hoặc session ID để nối sự kiện từ nhiều hệ thống. Đồng bộ thời gian và ghi rõ ingestion time để tránh kết luận sai về thứ tự hành động.

### 17.1. Tìm đường trực tiếp và đường gián tiếp

Đường trực tiếp gồm đăng nhập vào admin portal hoặc gọi management API. Đường gián tiếp gồm sửa group, thay workflow, tạo service account, đổi DNS, thay secret reference hoặc deploy workload có quyền cao.

Tìm cả quan hệ “có thể thay đổi ai có quyền” và “có thể thay đổi thành phần thực thi với quyền của ai”. Đây là hai dạng edge thường bị bỏ sót khi chỉ phân tích login và role assignment.

### 17.2. Xử lý dữ liệu thiếu

Nếu không có log session hoặc không biết effective permission, đánh dấu edge là chưa xác minh. Không suy ra “không thể xảy ra” chỉ vì không tìm thấy event. Ghi rõ nguồn dữ liệu còn thiếu, owner cần xác nhận và cách thu thập evidence trong assessment tiếp theo.

## 18. Kiểm soát phòng ngừa

Kiểm soát hiệu quả nên làm giảm số node đặc quyền, giảm số cạnh có thể chuyển quyền và giảm phạm vi của mỗi edge.

### 18.1. Identity và authentication

- Bắt buộc MFA phù hợp với mức rủi ro cho admin action.
- Ưu tiên phishing-resistant authentication cho privileged identity.
- Tách admin identity khỏi tài khoản dùng hằng ngày.
- Dùng device posture và session risk.
- Giới hạn session lifetime và refresh token.
- Thu hồi session khi offboarding hoặc phát hiện compromise.
- Bảo vệ recovery channel và helpdesk reset.
- Theo dõi thay đổi MFA, federation và group mapping.

### 18.2. Least privilege và JIT

- Tách role theo nhiệm vụ, environment và resource.
- Cấp quyền Just-in-Time với expiry tự động.
- Dùng Just-Enough Administration để giới hạn action.
- Hạn chế wildcard resource và wildcard action.
- Yêu cầu approval độc lập cho quyền có blast radius lớn.
- Review nested group, inherited role và trust policy.
- Loại bỏ tài khoản và role không còn owner.
- Thu hồi quyền sau khi hoàn thành task.

### 18.3. Network và device

- Chỉ cho phép management endpoint qua access broker được quản lý.
- Tách management network khỏi user/workload network.
- Giới hạn egress từ bastion và runner.
- Yêu cầu thiết bị compliant cho privileged session.
- Chặn direct path và legacy management port không cần thiết.
- Theo dõi thay đổi route, DNS, firewall và proxy.
- Dùng ephemeral admin workstation hoặc clean session khi phù hợp.

### 18.4. Management API

- Authentication mạnh và authorization theo action/resource.
- Scope token theo API, environment và thời gian.
- Không dùng shared API key lâu dài.
- Kiểm tra audience, issuer, subject và token binding khi hỗ trợ.
- Rate limit và cảnh báo hành động nhạy cảm.
- Audit thay đổi role, policy, secret, network và logging.
- Chặn API cũ hoặc operation không còn dùng.
- Không để API admin chỉ được bảo vệ bằng network location.

### 18.5. Automation và CI/CD

- Tách build, test, sign và deploy identity.
- Dùng runner ngắn hạn, cô lập và không chia sẻ workspace.
- Bảo vệ branch, workflow, artifact và environment approval.
- Pin dependency/action/image và xác minh provenance.
- Giới hạn secret và cloud permission theo job.
- Yêu cầu review cho thay đổi pipeline và IaC.
- Không chạy code untrusted với production credential.
- Audit deployment và policy change.

## 19. Kiểm soát phát hiện và phản ứng

Management path có thể bị lạm dụng mà không tạo lưu lượng data plane bất thường. Detection cần theo dõi hành động quản trị, quan hệ identity và thay đổi control plane.

Tín hiệu cần quan sát:

- Admin login từ thiết bị, vị trí hoặc thời gian bất thường.
- MFA reset, factor enrollment hoặc recovery method change.
- Group/role/policy binding mới hoặc tăng quyền.
- Role assumption/impersonation bất thường.
- Service account/key/token mới được tạo.
- PAM approval ngoài quy trình hoặc session kéo dài.
- Bastion session đến target chưa từng truy cập.
- Runner hoặc pipeline gọi API ngoài scope.
- Deployment image hoặc artifact không có provenance.
- Thay đổi network route, DNS, firewall hoặc public exposure.
- KMS grant, secret access hoặc certificate issuance bất thường.
- Audit logging, EDR hoặc monitoring bị disable.
- Break-glass sử dụng ngoài incident đã phê duyệt.

### 19.1. Detection theo chuỗi

Một event đơn lẻ có thể hợp lệ. Kết hợp event theo session, actor, device và target để phát hiện chuỗi như:

1. MFA reset hoặc thêm authentication factor.
2. Login từ thiết bị mới.
3. JIT privilege request hoặc role assumption.
4. Thay đổi policy hoặc service account.
5. Deployment hoặc secret access.
6. Thay đổi audit destination hoặc security control.

Tạo correlation rule dựa trên sequence, thời gian và quan hệ identity. Tránh chỉ cảnh báo theo tên role; cần xét actor, target, environment và action thực tế.

### 19.2. Bảo vệ audit độc lập

Gửi audit quan trọng đến account hoặc hệ thống mà management operator không thể tự sửa hoặc xóa. Tách quyền quản lý logging khỏi quyền thực hiện management action. Theo dõi log gap, ingestion delay, source disable và thay đổi retention.

### 19.3. Phản ứng khi management path bị xâm nhập

Runbook nên xác định cách:

- Revoke session, token, key và certificate.
- Tạm dừng JIT grant, runner hoặc automation bị nghi ngờ.
- Chặn access channel hoặc management endpoint cụ thể.
- Khôi phục role/policy từ trạng thái đã biết.
- Xác minh deployment, workload identity, secret và network change.
- Bảo toàn audit, session recording và forensic evidence.
- Kiểm tra persistence ở group, key, federation, runner và controller.
- Xác nhận data plane và business service không còn bị điều khiển.
- Khôi phục access an toàn qua recovery path độc lập.

Không chỉ reset password của tài khoản đầu tiên. Nếu attacker đã tạo service account, trust relationship, runner hoặc credential khác, đường quản trị vẫn có thể tồn tại.

## 20. Quản lý thay đổi và vòng đời management path

Management path thay đổi khi thêm cloud account, vendor, cluster, admin portal, automation job hoặc phương thức recovery. Một thay đổi nhỏ trong group mapping hoặc runner permission có thể mở đường mới mà không thay đổi network topology.

Vòng đời tham khảo:

1. **Đăng ký:** ghi interface, principal, owner, resource và purpose.
2. **Phân loại:** xác định criticality, blast radius và data impact.
3. **Mô hình hóa:** ghi node, edge, trust boundary và điều kiện chuyển tiếp.
4. **Đánh giá:** xác định privilege escalation, bypass và toxic combination.
5. **Phê duyệt:** yêu cầu owner và reviewer độc lập theo mức tác động.
6. **Triển khai:** áp policy, JIT, network/device control và audit.
7. **Xác minh:** kiểm tra effective permission và thử đường hợp lệ/không hợp lệ.
8. **Giám sát:** theo dõi identity, session, API và configuration drift.
9. **Rà soát:** đánh giá quyền, vendor, automation và recovery định kỳ.
10. **Ngừng sử dụng:** thu hồi identity, credential, route, endpoint và trust relationship.

Mỗi thay đổi cần lưu actor, reviewer, ticket, target, permission trước/sau, version, thời điểm và kết quả kiểm tra. Đối với thay đổi khẩn cấp, ghi nhận lý do và thực hiện hậu kiểm ngay sau khi ổn định dịch vụ.

## 21. Ưu tiên remediation theo attack path

Không phải mọi node đều có mức ưu tiên giống nhau. Ưu tiên nên dựa trên khả năng mở đường, tác động cuối cùng và khả năng kiểm soát.

Một cách đánh giá thực tế:

| Yếu tố | Câu hỏi | Dấu hiệu ưu tiên cao |
|---|---|---|
| Entry exposure | Điểm bắt đầu dễ tiếp cận đến đâu? | Internet-facing, vendor hoặc identity phổ biến |
| Identity assurance | Có thể chiếm hoặc giả mạo principal không? | MFA yếu, shared account, long-lived token |
| Transition power | Có thể cấp quyền hoặc đổi policy không? | Role grant, impersonation, pipeline write |
| Reach | Có bao nhiêu resource bị ảnh hưởng? | Organization, multi-account, cluster-wide |
| Impact | Hành động cuối cùng gây hậu quả gì? | Secret, signing key, production data, security control |
| Detection gap | Có phát hiện chuỗi hành động không? | Audit thiếu, log cùng quyền quản trị |
| Recovery | Có thể cô lập/khôi phục độc lập không? | Recovery phụ thuộc cùng identity/control plane |

Các remediation thường có tác động lớn:

- Tắt hoặc giới hạn interface quản trị không cần thiết.
- Loại bỏ trust relationship rộng và quyền impersonation dư thừa.
- Chuyển long-lived credential sang workload identity/JIT.
- Tách quyền author, approve, deploy và audit.
- Tách management plane khỏi network người dùng và workload.
- Bắt buộc device posture và phishing-resistant MFA.
- Giới hạn service account và CI/CD runner theo resource.
- Bảo vệ organization/root, PAM, KMS và recovery identity.
- Chuyển audit đến nơi độc lập.
- Loại bỏ đường bypass và legacy endpoint.

### 21.1. Chặn cạnh có giá trị cao

Đôi khi không thể thay đổi mọi node ngay. Ưu tiên cạnh có thể chuyển quyền hoặc mở rộng blast radius: group-to-role mapping, assume-role trust, pipeline-to-production deployment, workload-to-secret access hoặc admin-to-audit configuration. Một kiểm soát ở cạnh có thể cắt nhiều đường cùng lúc.

### 21.2. Đo hiệu quả remediation

Sau khi thay đổi, cập nhật attack graph và kiểm tra:

- Cạnh bị loại bỏ hay chỉ chuyển sang endpoint khác?
- Có đường thay thế qua CLI/API hoặc automation không?
- Effective permission đã thay đổi trên mọi account/cluster chưa?
- Token/session cũ đã bị thu hồi chưa?
- Audit và alert vẫn hoạt động?
- Break-glass vẫn dùng được trong tình huống hợp lệ?
- Có tạo thêm dependency hoặc single point of failure không?

Không đánh dấu đường đã đóng chỉ vì policy file đã thay đổi. Cần xác minh hành vi runtime và bằng chứng phù hợp.

## 22. Kịch bản minh họa

Các kịch bản sau mô tả cách phân tích đường quản trị. Đây là mô hình học tập; không phải chỉ dẫn khai thác một hệ thống cụ thể.

### 22.1. Helpdesk đến cloud administrator

**Điểm bắt đầu:** tài khoản helpdesk có quyền reset MFA hoặc cập nhật thuộc tính người dùng.

**Chuỗi điều kiện cần đánh giá:**

1. Helpdesk có thể thay đổi yếu tố xác thực của privileged identity không?
2. Có xác minh danh tính người yêu cầu và approval độc lập không?
3. Sự kiện reset có alert và audit riêng không?
4. Identity sau reset có thể đăng nhập vào admin portal không?
5. Admin portal có yêu cầu device trust và phishing-resistant MFA không?
6. Role cloud có thể được cấp JIT và có scope giới hạn không?

**Tác động có thể có:** nếu các bước không được kiểm soát, một thao tác hỗ trợ tài khoản có thể trở thành bước đầu của quyền quản trị cloud.

**Biện pháp:** tách helpdesk khỏi recovery của privileged account, yêu cầu dual approval, thông báo out-of-band, giới hạn quyền reset và giám sát chuỗi reset-to-admin-login.

### 22.2. Repository write đến production deployment

**Điểm bắt đầu:** một contributor có quyền sửa workflow hoặc script trong repository.

**Chuỗi điều kiện cần đánh giá:**

1. Pull request có thể thay workflow chạy trên runner nào?
2. Runner có nhận secret hoặc token production không?
3. Có thể sửa artifact hoặc cache được release pipeline tin cậy không?
4. Có required review cho workflow, IaC và deployment manifest không?
5. Deployment identity có thể cập nhật tài nguyên nào?
6. Có xác minh provenance/signature trước khi deploy không?

**Tác động có thể có:** quyền ghi source hoặc pipeline có thể chuyển thành quyền thay đổi production workload.

**Biện pháp:** tách untrusted CI khỏi release CI, bảo vệ workflow, dùng ephemeral runner, giới hạn token và tách phê duyệt deploy.

### 22.3. Kubernetes deployment đến secret access

**Điểm bắt đầu:** principal có quyền cập nhật deployment trong namespace.

**Chuỗi điều kiện cần đánh giá:**

1. Deployment có thể thay image, command, volume hoặc service account không?
2. Service account được gắn có quyền đọc secret hoặc gọi cloud API không?
3. Pod có thể truy cập node, metadata service hoặc namespace khác không?
4. Admission policy có giới hạn privileged container và host mount không?
5. Audit có ghi actor, diff và rollout không?

**Tác động có thể có:** quyền sửa workload có thể biến thành khả năng sử dụng identity của workload và truy cập tài nguyên mà identity đó được phép.

**Biện pháp:** tách quyền deploy khỏi quyền sửa service account, giới hạn secret mount, enforce admission policy, dùng workload identity scope hẹp và giám sát deployment change.

### 22.4. PAM administrator đến audit suppression

**Điểm bắt đầu:** một operator có quyền quản trị PAM và cấu hình recording.

**Chuỗi điều kiện cần đánh giá:**

1. Operator có thể tắt recording hoặc thay đổi target policy không?
2. Có approval độc lập cho thay đổi PAM policy không?
3. Audit PAM có được gửi đến hệ thống khác không?
4. Người quản trị có thể xóa hoặc sửa audit sau khi dùng quyền không?
5. Có alert khi session recording dừng hoặc log source biến mất không?

**Tác động có thể có:** người điều khiển đặc quyền có thể làm giảm khả năng phát hiện và điều tra chính hành động của mình.

**Biện pháp:** tách PAM administration khỏi session use, immutable/independent audit, dual control và cảnh báo khi recording hoặc log forwarding thay đổi.

### 22.5. Vendor remote access đến production

**Điểm bắt đầu:** vendor account được cấp quyền hỗ trợ từ xa.

**Chuỗi điều kiện cần đánh giá:**

1. Account có thuộc một cá nhân cụ thể và có sponsor không?
2. MFA và device posture có được enforce không?
3. Access broker giới hạn target và thời gian không?
4. Có thể mở tunnel đến subnet khác không?
5. Có thể dùng credential trên host để truy cập hệ thống tiếp theo không?
6. Quyền được thu hồi sau ticket và khi vendor offboard không?

**Tác động có thể có:** một session hỗ trợ hợp lệ có thể mở đường lateral movement nếu scope, tunnel và local credential không được kiểm soát.

**Biện pháp:** identity riêng, JIT, target allowlist, session recording, chặn lateral route, credential rotation và review của sponsor.

## 23. Kiểm thử management path có phạm vi

Kiểm thử cần được phê duyệt, xác định principal, target, environment, time window và hành động được phép. Mục tiêu là xác minh kiểm soát ngăn hoặc ghi nhận chuyển tiếp quyền, không thực hiện thay đổi phá hoại.

Các bước:

1. Đối chiếu inventory với interface, identity, role, trust và network path.
2. Xác minh effective permission bằng principal test.
3. Kiểm tra MFA, device posture và session lifetime.
4. Thử access broker với target ngoài allowlist bằng tài khoản test.
5. Kiểm tra JIT approval, expiry và revoke.
6. Xác minh không thể tự cấp và tự phê duyệt quyền đặc quyền.
7. Kiểm tra group mapping, role assumption và impersonation trong phạm vi.
8. Xác minh service account chỉ có quyền cần thiết.
9. Kiểm tra runner không nhận secret production từ untrusted workflow.
10. Xác minh deployment approval và artifact provenance.
11. Kiểm tra cloud policy và Kubernetes RBAC với test principal.
12. Xác minh network change cần approval và tạo audit.
13. Kiểm tra break-glass alert, recording, expiry và hậu kiểm.
14. Kiểm tra audit được gửi đến hệ thống độc lập.
15. Mô phỏng revoke session/token và xác nhận access bị chặn.
16. Cập nhật attack graph theo kết quả thực tế.

Không sử dụng tài khoản production thật để thử quyền ngoài scope. Dùng test identity, non-production resource và change window được duyệt. Nếu cần xác minh một quyền nguy hiểm, ưu tiên policy evaluation hoặc mô phỏng trước khi thực hiện hành động thay đổi tài nguyên.

### 23.1. Evidence cần lưu

Evidence nên bao gồm:

- Inventory record và owner xác nhận.
- Role/policy snapshot đã loại bỏ secret.
- Network route và access broker configuration.
- JIT request, approval và expiry event.
- Session ID và audit reference.
- Pipeline run, artifact digest và deployment record.
- API action log và control-plane audit.
- Kết quả test principal được phép/bị từ chối.
- Attack graph trước và sau remediation.
- Exception, limitation và ngày cần review lại.

Không đưa token, password, private key hoặc raw session secret vào báo cáo kiểm thử.

## 24. Attack path pattern và dấu hiệu cảnh báo

| Pattern | Dấu hiệu cấu hình hoặc hành vi | Kiểm soát ưu tiên |
|---|---|---|
| Identity recovery abuse | Helpdesk reset privileged MFA | Dual approval, out-of-band alert |
| Group-to-admin escalation | Group membership ánh xạ thành role rộng | Change approval, membership audit |
| Token/role impersonation | Trust policy wildcard hoặc scope rộng | Condition chặt, short-lived token |
| Bastion pivot | Tunnel/forwarding vượt target | Target allowlist, session policy |
| Pipeline-to-production | Contributor sửa workflow có secret | Workflow protection, isolated runner |
| Workload identity abuse | Deploy quyền rộng hoặc mount secret | RBAC, admission, workload identity |
| Control-plane takeover | Principal sửa IAM/network/logging | Separation of duties, independent audit |
| Vendor lateral movement | Remote session có route rộng | JIT, segmented access, recording |
| Secret control path | Có thể sửa workload hoặc key policy | Tách quyền deploy/use/admin key |
| Audit suppression | Có thể tắt recording hoặc đổi sink | Immutable audit, independent alert |
| Recovery path abuse | Break-glass không expiry hoặc hậu kiểm | Dual custody, alert, rotation |
| Legacy management access | Endpoint cũ không owner | Decommission, discovery và monitoring |

## 25. Ví dụ management path inventory

Ví dụ YAML dưới đây mô tả một đường quản trị giả định cho cloud production. Các giá trị chỉ minh họa cấu trúc inventory.

~~~yaml
management_path:
  id: mp-cloud-prod-001
  name: production-cloud-admin
  owner_team: platform-security
  environment: production
  criticality: critical

  entry:
    type: human_identity
    identity_provider: corporate-idp
    authentication:
      mfa: phishing-resistant
      session_max_minutes: 60
    device:
      required: managed-admin-workstation
      posture_check: required

  access_channel:
    type: ztna
    target_allowlist:
      - cloud-admin-portal
      - approved-management-api
    direct_access: denied
    session_recording: required

  privilege:
    broker: pam
    just_in_time: true
    approval_count: 2
    max_grant_minutes: 30
    auto_revoke: true

  management_interface:
    type: cloud-control-plane
    allowed_actions:
      - inspect-resource
      - update-approved-configuration
    prohibited_actions:
      - disable-independent-audit
      - modify-root-recovery

  identity_scope:
    account_scope: production-account
    role: scoped-platform-operator
    impersonation: denied
    long_lived_keys: prohibited

  evidence:
    identity_events: required
    session_events: required
    control_plane_audit: independent-sink
    alert_on_privilege_change: true

  recovery:
    break_glass: separate-process
    dual_custody: true
    post_use_review: required
~~~

Inventory không tự enforce policy. Cần đối chiếu với IdP, ZTNA, PAM, cloud IAM và audit thực tế. Nếu một thành phần chưa hỗ trợ thuộc tính được khai báo, ghi nhận gap và kiểm soát bù.

## 26. Ví dụ attack graph dạng dữ liệu

Một graph có thể được lưu dưới dạng node/edge để truy vấn, so sánh giữa các lần review hoặc tạo báo cáo. Ví dụ JSON sau dùng các node giả.

~~~json
{
  "graph_id": "management-path-example",
  "nodes": [
    {
      "id": "n1",
      "type": "identity",
      "name": "employee-account",
      "trust": "authenticated-user"
    },
    {
      "id": "n2",
      "type": "access-broker",
      "name": "ztna-gateway"
    },
    {
      "id": "n3",
      "type": "privilege-broker",
      "name": "pam-jit"
    },
    {
      "id": "n4",
      "type": "management-api",
      "name": "cloud-control-plane"
    },
    {
      "id": "n5",
      "type": "resource",
      "name": "production-workload"
    }
  ],
  "edges": [
    {
      "from": "n1",
      "to": "n2",
      "action": "connect",
      "condition": "device-compliant-and-mfa"
    },
    {
      "from": "n2",
      "to": "n3",
      "action": "request-privilege",
      "condition": "approved-ticket"
    },
    {
      "from": "n3",
      "to": "n4",
      "action": "open-scoped-session",
      "condition": "jit-grant-active"
    },
    {
      "from": "n4",
      "to": "n5",
      "action": "update-approved-resource",
      "condition": "resource-scope-matches"
    }
  ]
}
~~~

Trong graph thực tế, thêm evidence reference, confidence, owner, validity period và policy version cho từng edge. Không đưa secret hoặc dữ liệu định danh cá nhân không cần thiết vào graph.

## 27. Chỉ số theo dõi management path

Các chỉ số nên giúp phát hiện mức độ mở rộng và chất lượng kiểm soát, không chỉ đếm số tài khoản admin.

| Chỉ số | Ý nghĩa |
|---|---|
| Privileged identities có owner | Tỷ lệ identity đặc quyền có người chịu trách nhiệm |
| JIT grant không expiry | Quyền tạm thời thiếu thời hạn thu hồi |
| Direct management endpoint | Endpoint có thể truy cập ngoài broker |
| Cross-account trust chưa review | Quan hệ trust có thể mở đường giữa account |
| Service account có key dài hạn | Workload identity còn phụ thuộc credential lâu dài |
| Pipeline có production permission | Số workflow/runner có thể thay đổi production |
| Break-glass usage | Tần suất và tính hợp lệ của truy cập khẩn cấp |
| Management action có audit | Mức độ bao phủ audit của hành động nhạy cảm |
| Audit source gap | Nguồn log bị mất hoặc ngừng gửi |
| Attack path critical chưa xử lý | Đường đã xác minh dẫn đến tài sản quan trọng |
| Remediation recurrence | Lỗi đường quản trị tái xuất hiện sau khi đóng |

Định nghĩa owner, nguồn đo, chu kỳ, ngưỡng và cách xử lý cho mỗi chỉ số. Không dùng một tỷ lệ tổng hợp để che giấu một đường duy nhất có thể điều khiển toàn bộ môi trường.

## 28. Checklist kiểm kê và quản lý Management path

- [ ] Đã liệt kê IdP, federation, group mapping và recovery channel.
- [ ] Đã xác định thiết bị quản trị và yêu cầu device posture.
- [ ] Đã kiểm kê VPN, ZTNA, bastion, proxy và remote support.
- [ ] Đã liệt kê PAM, JIT/JEA, approval và session recording.
- [ ] Đã kiểm kê mọi portal, CLI, API và management endpoint.
- [ ] Đã xác định control plane của cloud, Kubernetes, network, storage và database.
- [ ] Đã liệt kê human, vendor, service và automation identity.
- [ ] Đã phân tích effective permission, inheritance, delegation và impersonation.
- [ ] Đã xác định quyền có thể cấp quyền, tạo credential hoặc sửa policy.
- [ ] Đã kiểm kê CI/CD, IaC, runner, artifact registry và GitOps.
- [ ] Đã đánh giá secret manager, KMS, CA và certificate issuance path.
- [ ] Đã kiểm tra direct path, legacy endpoint và network bypass.
- [ ] Đã mô hình hóa trust boundary, node, edge và điều kiện chuyển tiếp.
- [ ] Đã ghi evidence và confidence cho từng edge quan trọng.
- [ ] Đã xác định toxic combination và blast radius.
- [ ] Đã bảo vệ root, organization admin và break-glass.
- [ ] Đã tách quyền author, approve, deploy, operate và audit.
- [ ] Đã có alert cho role change, impersonation, secret access và audit suppression.
- [ ] Đã chuyển audit quan trọng đến hệ thống độc lập.
- [ ] Đã kiểm thử JIT expiry, session revoke và access deny bằng test identity.
- [ ] Đã có runbook cô lập management path bị xâm nhập.
- [ ] Đã xác minh remediation trên effective permission và runtime.
- [ ] Đã có owner, review date và quy trình decommission cho từng interface.
- [ ] Đã đo attack path critical còn mở và thời gian xử lý.

## Kết luận

Management path là chuỗi danh tính, thiết bị, access broker, quyền đặc quyền, management interface, control plane và automation có thể điều khiển tài nguyên. Một điểm yếu trong helpdesk, federation, bastion, PAM, CI/CD, workload identity hoặc recovery process có thể trở thành bước chuyển tiếp đến quyền quản trị rộng. Cần kiểm kê cả giao diện trực tiếp lẫn đường gián tiếp; mô hình hóa node, edge, trust boundary và điều kiện thực thi; đánh giá effective permission cùng toxic combination; giới hạn quyền bằng MFA mạnh, device trust, JIT và least privilege; tách quyền sửa, phê duyệt, triển khai và audit; đồng thời giám sát chuỗi hành động quản trị. Sau mỗi remediation, phải xác minh đường đã bị cắt trên cấu hình runtime và không còn đường thay thế qua API, CLI hoặc automation.

