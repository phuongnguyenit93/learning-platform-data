# Privilege escalation path: nhận diện và ngăn chặn đường leo thang đặc quyền

Privilege escalation path là chuỗi điều kiện, điểm yếu, danh tính, quyền và ranh giới tin cậy mà một tác nhân có thể kết hợp để đạt được mức đặc quyền cao hơn mức ban đầu. Một đường đi có thể bắt đầu từ tài khoản người dùng thông thường, một workload bị xâm nhập, một API cấu hình sai hoặc một máy chủ có dịch vụ dễ bị khai thác; sau đó đi qua quyền truy cập dữ liệu, credential, nhóm, role, service account, control plane hoặc quy trình triển khai để tiến tới tài nguyên có giá trị cao.

Leo thang đặc quyền có thể xảy ra trong một máy chủ, một ứng dụng, một tenant, một cloud account hoặc xuyên qua nhiều hệ thống. Một quyền đơn lẻ đôi khi không nguy hiểm, nhưng khi kết hợp với quyền đọc secret, khả năng chạy pipeline, quyền giả lập service account hoặc quyền thay đổi policy, nó có thể tạo thành một đường đi đến administrator, owner hoặc control plane. Vì vậy, đánh giá từng lỗ hổng riêng lẻ thường bỏ sót rủi ro của cả chuỗi.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần mô hình hóa privilege escalation path như một đồ thị có nguồn, bước chuyển, điều kiện tiên quyết, trust boundary và mục tiêu. Mục tiêu là xác định danh tính hoặc workload có thể tăng quyền bằng cách nào, đường đi nào có thể đạt đến tài sản trọng yếu, quyền nào tạo blast radius lớn và kiểm soát nào có thể cắt đường đi trước khi attacker đạt được quyền cao hơn.

## 1. Privilege escalation là gì?

Privilege escalation xảy ra khi một chủ thể có được khả năng thực hiện hành động vượt quá quyền được cấp ban đầu hoặc vượt quá phạm vi nghiệp vụ được phép. Đặc quyền có thể là quyền hệ điều hành, quyền ứng dụng, quyền dữ liệu, quyền cloud, quyền Kubernetes, quyền CI/CD hoặc quyền quản trị danh tính.

Hai dạng cơ bản:

- **Vertical privilege escalation:** chủ thể tăng lên mức quyền cao hơn trong cùng một miền, ví dụ từ user sang administrator, từ process không đặc quyền sang root, hoặc từ role đọc dữ liệu sang role quản trị.
- **Horizontal privilege escalation:** chủ thể truy cập tài nguyên của chủ thể khác có mức quyền tương đương, ví dụ user A đọc hồ sơ user B hoặc workload tenant A truy cập tài nguyên tenant B. Horizontal escalation không nhất thiết làm tăng role, nhưng làm vượt phạm vi quyền được cấp.

Một số chuỗi kết hợp cả hai: user truy cập nhầm object của quản trị viên, đọc được secret của một service, sau đó dùng danh tính service để thay đổi cấu hình hoặc cấp role cao hơn.

### 1.1. Phân biệt privilege escalation với các khái niệm liên quan

| Khái niệm | Ý nghĩa | Quan hệ với privilege escalation |
|---|---|---|
| Initial access | Có được điểm truy cập ban đầu | Có thể là bước đầu của đường leo thang |
| Lateral movement | Di chuyển giữa hệ thống hoặc workload | Có thể mở ra credential và quyền mới |
| Privilege escalation | Tăng mức hoặc phạm vi quyền | Mục tiêu của chuỗi leo thang |
| Persistence | Duy trì quyền truy cập | Có thể được tạo sau khi leo thang |
| Credential theft | Lấy credential hoặc token | Có thể tạo bước chuyển sang identity khác |
| BOLA/IDOR | Truy cập object ngoài phạm vi | Có thể là horizontal escalation |
| Misconfiguration | Cấu hình tạo quyền hoặc trust sai | Thường là điều kiện trong attack path |

Không phải mọi hoạt động lateral movement đều làm tăng quyền, và không phải mọi lỗi authorization đều dẫn đến administrator. Cần mô tả chính xác quyền trước/sau, tài nguyên bị ảnh hưởng và điều kiện để kết luận có escalation.

## 2. Mô hình một privilege escalation path

Một đường leo thang thường có các thành phần:

1. **Starting point:** user, service, process, container, endpoint hoặc workload mà attacker đã kiểm soát hoặc có thể tương tác.
2. **Identity context:** principal, group, role, token, service account hoặc credential đang có.
3. **Weakness or excessive permission:** lỗi cấu hình, quyền quá rộng, thiếu kiểm tra, secret lộ hoặc ranh giới tin cậy yếu.
4. **Transition:** hành động hoặc quan hệ cho phép chuyển từ một identity/resource sang identity/resource khác.
5. **Intermediate node:** hệ thống, tài khoản, secret, pipeline, database hoặc control plane trung gian.
6. **Target privilege:** quyền cao hơn, tài khoản nhạy cảm, dữ liệu quan trọng hoặc quyền kiểm soát hạ tầng.
7. **Impact:** thay đổi dữ liệu, chiếm quyền, vô hiệu hóa kiểm soát, truy cập tenant khác hoặc gián đoạn dịch vụ.

~~~mermaid
flowchart LR
    Start["Starting point: user / workload"] --> Weakness["Weak permission or trust"]
    Weakness --> Credential["Credential / token / role transition"]
    Credential --> Intermediate["Intermediate system or identity"]
    Intermediate --> Target["Privileged identity / control plane"]
    Target --> Impact["Sensitive data or critical operation"]
    Control["Preventive control"] -. cuts path .-> Weakness
    Monitor["Detection and response"] -. detects transition .-> Intermediate
~~~

Đồ thị cần mô tả cả điều kiện và bằng chứng. Một mũi tên không nên chỉ có nghĩa là “có thể truy cập”; nó phải chỉ ra quyền nào, bằng cơ chế nào, trong điều kiện nào và bằng chứng cấu hình hoặc kiểm thử nào hỗ trợ kết luận.

### 2.1. Node và edge

- **Node** đại diện cho principal, resource, host, workload, secret, policy, group, role hoặc control plane.
- **Edge** đại diện cho quan hệ hoặc hành động như assume role, read secret, modify pipeline, impersonate service account, write policy, access object hoặc execute workload.
- **Precondition** mô tả điều kiện cần có trước khi edge khả dụng.
- **Trust boundary** cho biết nơi quyền hoặc dữ liệu đi qua một miền quản trị khác.
- **Control** là biện pháp ngăn, giới hạn hoặc phát hiện edge.
- **Evidence** là cấu hình, log, policy, test result hoặc owner xác nhận hỗ trợ edge.

Không nên nối hai node chỉ vì chúng nằm trong cùng network. Network reachability không đồng nghĩa với authentication, authorization hoặc khả năng thực hiện hành động đặc quyền.

## 3. Phân loại đường leo thang

### 3.1. Leo thang trong ứng dụng

Các ví dụ:

- User sửa request để thay role, owner, tenant hoặc trạng thái xác minh.
- API kiểm tra quyền truy cập endpoint nhưng bỏ qua object hoặc field.
- Workflow cho phép người dùng tự phê duyệt thay đổi do chính họ tạo.
- Một chức năng import/export cho phép thao tác trên bản ghi ngoài phạm vi.
- Admin API bị lộ qua route nội bộ hoặc thiếu authorization.

Kiểm soát trọng tâm là authorization phía server theo subject, resource, action và context; tách nhiệm vụ; kiểm tra business invariant; và áp dụng policy nhất quán trên mọi endpoint, job và kênh dữ liệu.

### 3.2. Leo thang trên hệ điều hành và host

Các nguyên nhân thường gặp:

- Service chạy với quyền root hoặc local administrator dù không cần.
- File, thư mục, service configuration hoặc scheduled task có quyền ghi quá rộng.
- Process đặc quyền nạp thư viện, plugin hoặc script từ vị trí không tin cậy.
- Credential quản trị lưu trong file cấu hình, environment, memory dump hoặc script.
- Quyền sudo, service control hoặc group membership rộng hơn nhiệm vụ.
- Kernel, driver hoặc service có lỗ hổng chưa được vá.

Đánh giá cần xác định process identity, quyền file/service, khả năng ghi vào thành phần được process đặc quyền sử dụng, patch level, credential access và đường từ local foothold đến quyền hệ thống.

### 3.3. Leo thang trong danh tính và directory

Ví dụ:

- User có quyền sửa membership của group nhạy cảm.
- Service account có quyền reset credential hoặc thay đổi role của principal khác.
- Delegation hoặc trust relationship cho phép impersonation ngoài phạm vi.
- Quyền quản trị identity provider bị cấp cho nhóm quá rộng.
- Recovery flow yếu cho phép chiếm tài khoản đặc quyền.
- Session/token của admin bị đánh cắp hoặc chấp nhận ở service không đúng audience.

Cần kiểm tra cả quyền trực tiếp và quyền gián tiếp qua group nesting, delegated administration, role assignment, federation, service principal và recovery process.

### 3.4. Leo thang trong cloud

Một workload có thể có quyền đọc secret, tạo resource, gắn role, cập nhật trust policy hoặc impersonate một service identity khác. Nếu role đó có thể cấp thêm quyền, attacker có thể đi từ workload ban đầu đến cloud administrator hoặc account owner.

Các bề mặt cần review:

- IAM role, policy, permission boundary và trust policy.
- Service account, managed identity và workload federation.
- Secret manager, KMS key và credential store.
- Compute instance metadata và workload credential endpoint.
- Storage policy, snapshot, backup và data export.
- Deployment pipeline và infrastructure-as-code role.
- Organization/account management và cross-account trust.

Quyền cloud phải được đánh giá theo hành động thực tế và quan hệ giữa các policy, không chỉ theo tên role.

### 3.5. Leo thang trong container và Kubernetes

Các cấu hình cần kiểm tra:

- Container chạy privileged hoặc có Linux capabilities không cần thiết.
- Host namespace, hostPath hoặc device được mount không phù hợp.
- Service account token được mount vào workload không cần.
- RBAC cho phép create/patch pod, role binding, secret hoặc admission configuration quá rộng.
- Workload có thể impersonate service account hoặc tạo workload dưới identity đặc quyền.
- Node, kubelet, container runtime hoặc control plane có bề mặt quản trị bị lộ.
- Network policy cho phép đường đến metadata, control plane hoặc secret service ngoài dự kiến.

Không kết luận một Pod có thể chiếm node chỉ từ việc Pod chạy trong cluster. Cần xác định cụ thể capability, mount, namespace, runtime behavior, node configuration và policy tạo ra đường chuyển quyền.

### 3.6. Leo thang qua CI/CD và supply chain

Pipeline có thể sở hữu credential mạnh hơn developer hoặc runtime service. Nếu một người có thể sửa workflow, dependency, build script, runner configuration hoặc artifact mà pipeline tin cậy, họ có thể khiến pipeline sử dụng quyền của service account triển khai.

Các điểm cần xem:

- Ai có thể sửa pipeline definition và protected branch?
- Runner dùng identity và secret nào?
- Pull request từ fork có thể tiếp cận secret không?
- Artifact được xác minh provenance và source revision ra sao?
- Deploy approval có tách khỏi người thay đổi source không?
- Token của CI có scope/audience và lifetime nào?
- Pipeline có quyền sửa IAM, cluster role hoặc production policy không?

## 4. Quyền hiệu lực: direct, inherited và transitive

Quyền hiệu lực thường lớn hơn quyền được nhìn thấy ở một policy riêng lẻ. Một principal có thể nhận quyền qua:

- Role trực tiếp.
- Group membership và nested group.
- Inherited policy từ folder, project, subscription hoặc organization.
- Service account hoặc workload identity.
- Delegated administration.
- Trust relationship giữa domain/account.
- Policy attachment hoặc resource-based policy.
- Permission set, session policy và policy boundary.
- Quyền được kế thừa từ pipeline, runner hoặc deployment environment.

Khi kiểm kê, cần tính đến quyền hợp nhất và xung đột giữa allow/deny, explicit deny, boundary, condition, resource policy và session context theo semantics của nền tảng. Không thể suy luận quyền hiệu lực chỉ bằng cách đọc một policy JSON riêng lẻ.

### 4.1. Quyền trực tiếp và quyền bắc cầu

Ví dụ một developer không có quyền deploy production trực tiếp, nhưng có thể sửa workflow; workflow chạy dưới deployment identity có quyền deploy. Developer có thể không sở hữu cloud role, nhưng có thể sửa trust policy của service account mà pipeline sử dụng. Đây là quyền bắc cầu qua một thành phần trung gian.

Review cần đặt câu hỏi: principal có thể thay đổi thành phần nào mà một identity mạnh hơn tin cậy, chạy hoặc tiêu thụ?

## 5. Xác định starting point và target

Một attack path phải có điểm bắt đầu cụ thể và mục tiêu có ý nghĩa.

### 5.1. Starting point

Ví dụ:

- User thông thường đã đăng nhập.
- Nhân viên support thuộc một team.
- Workload chạy trong namespace ứng dụng.
- Service account của pipeline.
- Container trong một node pool.
- Máy trạm quản trị.
- External integration có API credential.
- Tài khoản partner được federation.

Ghi rõ mức truy cập ban đầu: unauthenticated, authenticated, local user, low-privilege service, developer hoặc workload identity. Không giả định attacker đã kiểm soát một host nếu phạm vi chỉ chứng minh được khả năng gọi API.

### 5.2. Target

Target có thể là:

- Administrator hoặc owner của hệ thống.
- Domain/directory administrator.
- Cloud account/subscription/project owner.
- Kubernetes cluster-admin hoặc quyền quản trị node.
- Production deployment identity.
- Database owner hoặc quyền đọc dữ liệu restricted.
- Signing key, KMS key hoặc secret manager administrator.
- Quyền thay đổi security policy, audit hoặc logging.
- Quyền truy cập tenant khác hoặc dữ liệu của khách hàng khác.

Mục tiêu nên được định nghĩa bằng hành động và tài sản, ví dụ “có thể thay đổi policy của production account” thay vì chỉ ghi “admin access”.

## 6. Các nguồn tạo đường leo thang

### 6.1. Excessive privilege

Quyền được cấp rộng hơn nhiệm vụ, không có expiry, không review hoặc được giữ lại sau khi chuyển vai trò. Quyền dư có thể biến một compromise nhỏ thành sự cố diện rộng.

### 6.2. Misconfiguration

Policy, trust, network route, service setting hoặc deployment parameter sai có thể mở một bước chuyển quyền. Cần xem cả cấu hình mặc định, override runtime và cấu hình được sinh từ template.

### 6.3. Credential và secret exposure

Credential trong repository, build log, environment, shared drive, backup, support ticket hoặc memory dump có thể cho phép attacker chuyển sang identity mạnh hơn.

### 6.4. Insecure delegation

Một service được phép hành động thay user hoặc service khác nhưng không ràng buộc audience, scope, resource và actor. Khi service bị compromise, attacker có thể sử dụng quyền delegated.

### 6.5. Authorization gap

Endpoint, object, field, tenant, GraphQL resolver, export job hoặc background worker không kiểm tra quyền đầy đủ. Quyền ở một lớp không được truyền hoặc tái xác minh ở lớp kế tiếp.

### 6.6. Vulnerable privileged component

Một thành phần chạy với quyền cao có lỗ hổng, dependency không tin cậy hoặc plugin/script có thể bị điều khiển từ nguồn quyền thấp. Đánh giá cần xác định điều kiện thực tế và khả năng tương tác trong phạm vi được phép.

### 6.7. Weak recovery and approval workflow

Quy trình reset MFA, cấp lại credential, phê duyệt quyền hoặc break-glass có thể trở thành con đường vòng qua kiểm soát thông thường. Cần đánh giá cả người yêu cầu, người phê duyệt, bằng chứng và audit.

## 7. Identity graph và permission graph

Identity graph mô tả principal, group, role, workload và quan hệ trust. Permission graph mô tả principal có thể thực hiện hành động gì trên resource nào và qua policy nào. Hai đồ thị kết hợp giúp phát hiện đường bắc cầu.

Ví dụ minh họa:

~~~mermaid
flowchart TD
    Dev["Developer"] -->|can modify| Pipeline["CI pipeline"]
    Pipeline -->|runs as| DeploySA["Deployment service account"]
    DeploySA -->|can assume| CloudRole["Cloud deployment role"]
    CloudRole -->|can update| IAMPolicy["IAM policy"]
    IAMPolicy -->|grants| AdminRole["Privileged role"]
    AdminRole -->|controls| Production["Production resources"]
~~~

Đường này chỉ khả thi nếu mọi edge có điều kiện tương ứng. Ví dụ branch protection, signed commit, approval độc lập, protected environment hoặc policy boundary có thể cắt một edge. Cần ghi lại các điều kiện đó thay vì coi đồ thị minh họa là bằng chứng khai thác.

### 7.1. Schema node và edge

| Thuộc tính | Node | Edge |
|---|---|---|
| Identifier | ID principal/resource duy nhất | ID quan hệ hoặc hành động |
| Type | User, group, role, service, host, secret, resource | Membership, assume, read, write, execute, delegate |
| Owner | Identity/resource owner | Owner của policy hoặc workflow |
| Scope | Tenant, account, project, namespace, host | Điều kiện phạm vi |
| Privilege | Quyền hiện tại hoặc mức nhạy cảm | Quyền được chuyển/đạt |
| Preconditions | Trạng thái và context | Authentication, approval, network, time, trust |
| Evidence | Inventory, config, log | Policy, binding, test hoặc audit |
| Controls | MFA, isolation, hardening | Deny, approval, condition, monitoring |
| Confidence | Độ tin cậy dữ liệu node | Độ tin cậy quan hệ |

## 8. Đánh giá edge và điều kiện tiên quyết

Mỗi bước trong đường leo thang cần được xác minh theo:

- **Reachability:** principal có thể tiếp cận endpoint, API, host hoặc control plane không?
- **Authentication:** danh tính có được xác thực và có thể bị giả mạo không?
- **Authorization:** policy có cho phép hành động đó không?
- **Precondition:** cần role, group, secret, approval, network hoặc trạng thái nào?
- **Execution context:** hành động chạy dưới identity nào?
- **Scope:** quyền áp dụng cho một object, namespace, project, account hay toàn organization?
- **Time:** quyền có hiệu lực khi nào và kéo dài bao lâu?
- **Evidence:** cấu hình hoặc kiểm thử nào chứng minh edge?
- **Mitigation:** kiểm soát nào có thể ngăn hoặc giới hạn edge?

Không gắn nhãn “exploitable” chỉ vì một policy có vẻ rộng. Cần phân biệt:

- **Confirmed:** có bằng chứng cấu hình và kiểm thử được phép xác nhận đường đi.
- **Strongly indicated:** cấu hình cho thấy đường đi có thể tồn tại, nhưng còn một điều kiện chưa xác minh.
- **Potential:** giả thuyết cần thêm dữ liệu hoặc test.
- **Blocked:** một kiểm soát đã được xác minh cắt đường đi trong phạm vi và thời điểm đánh giá.

## 9. Các đường leo thang trong ứng dụng và API

### 9.1. Role/tenant/owner mass assignment

Một endpoint cập nhật profile có thể nhận thêm thuộc tính role, tenant ID, owner ID hoặc trạng thái xác minh nếu server bind trực tiếp request vào entity. Một user chỉ được sửa tên hiển thị nhưng có thể thay đổi thuộc tính quản trị sẽ tạo đường từ user thường đến quyền cao hơn.

Kiểm soát:

- Input DTO allowlist riêng cho từng use case.
- Server xác định owner và tenant từ trusted identity/context.
- Field-level authorization cho mọi thuộc tính có thể ghi.
- Business invariant được kiểm tra phía server.
- Test request có field ngoài contract và nested object.

### 9.2. BOLA/IDOR và quyền ngang

Nếu API chỉ kiểm tra user đã đăng nhập mà không kiểm tra object ownership hoặc relationship, user có thể truy cập object của người khác. Khi object chứa token, API key, invitation hoặc quyền quản trị, horizontal access có thể trở thành bước đầu của vertical escalation.

Kiểm soát:

- Scoped query theo principal/tenant.
- Authorization trên từng object và nested resource.
- Không dùng ID khó đoán làm biện pháp bảo vệ.
- Test cross-user và cross-tenant.

### 9.3. Workflow và separation of duties

Một người tạo yêu cầu và tự phê duyệt yêu cầu đó có thể đạt quyền hoặc thay đổi nhạy cảm vượt nhiệm vụ. Các bước phê duyệt cần tách người khởi tạo, người duyệt và người thực thi theo mức rủi ro.

### 9.4. Background job và delegated context

Job có thể chạy bằng service identity mạnh hơn user đã khởi tạo. Nếu job không lưu actor, tenant và purpose; hoặc không xác minh lại quyền khi thực thi, một request quyền thấp có thể khiến worker thực hiện hành động quyền cao.

Kiểm soát:

- Job payload chỉ chứa reference và context tối thiểu.
- Worker xác thực nguồn tạo job và kiểm tra policy trước khi thực hiện.
- Service identity có quyền hẹp theo loại job.
- Ghi audit actor gốc và workload thực thi.
- Kiểm soát replay, idempotency và queue poisoning.

## 10. Đường leo thang qua identity provider và directory

Identity provider là điểm kiểm soát trung tâm. Một quyền thay đổi group, reset credential, sửa federation hoặc tạo service principal có thể ảnh hưởng nhiều ứng dụng.

Review:

- Ai có thể tạo, sửa, xóa user/group/role?
- Ai có thể thêm member vào group đặc quyền?
- Có nested group hoặc dynamic group nào cấp quyền gián tiếp?
- Ai có thể reset MFA hoặc khôi phục account?
- Ai có thể tạo app registration, service principal hoặc client credential?
- Ai có thể thay đổi redirect URI, federation trust hoặc signing configuration?
- Ai có thể cấp consent cho ứng dụng truy cập dữ liệu?
- Có delegated admin hoặc cross-directory trust không?
- Quyền break-glass có được bảo vệ, giám sát và review không?

Kiểm soát:

- Tách role quản trị danh tính và quản trị ứng dụng.
- Dùng phishing-resistant MFA cho tài khoản đặc quyền khi có thể.
- Just-in-time elevation và approval theo nhiệm vụ.
- Alert thay đổi group/role, credential, federation và recovery method.
- Review group nesting và quyền gián tiếp.
- Bảo vệ break-glass account và kiểm tra khả năng sử dụng định kỳ.

## 11. Đường leo thang trong cloud IAM

Cloud IAM có thể kết hợp identity-based policy, resource-based policy, trust policy, permission boundary, organization policy, session policy và condition. Một principal có thể không có quyền quản trị trực tiếp nhưng có quyền thay đổi một policy hoặc resource mà principal mạnh hơn tin cậy.

### 11.1. Các dạng quan hệ cần tìm

- Principal có thể assume role của principal khác.
- Workload có thể gắn hoặc thay đổi service identity.
- Role có thể sửa policy attachment hoặc trust relationship.
- Identity có thể đọc secret dùng bởi deployment/admin service.
- Pipeline có thể tạo resource với role mạnh hơn.
- Resource policy cho phép principal ngoài account truy cập.
- Permission boundary hoặc condition bị thiếu/không áp dụng ở đường cấp quyền.
- KMS key policy cho phép decrypt hoặc thay đổi quyền key.

### 11.2. Kiểm soát

- Least privilege theo action, resource và condition.
- Tách quyền tạo role khỏi quyền gắn policy và assume role.
- Hạn chế trust policy theo principal, audience, subject và external ID khi phù hợp.
- Dùng permission boundary và organization guardrail cho quyền tạo/cấp role.
- Giới hạn quyền đọc secret và giải mã KMS.
- Dùng short-lived workload identity thay credential dài hạn.
- Alert policy change, role assumption bất thường và privilege grant.
- Kiểm tra effective permission bằng công cụ của nền tảng và test role đã duyệt.

Không coi permission boundary là kiểm soát duy nhất. Cần xác minh policy evaluation tổng thể và resource-based policy có tạo đường cho phép khác không.

## 12. Đường leo thang trong Kubernetes và container

Kubernetes có nhiều loại identity và policy: user, group, service account, RBAC, admission control, node identity, cloud workload identity và certificate. Đường leo thang có thể đi từ quyền tạo workload đến service account đặc quyền, từ Pod đến node, hoặc từ namespace ứng dụng đến control plane.

### 12.1. Câu hỏi review

- Principal có thể tạo hoặc sửa Pod, Deployment, Job, CronJob không?
- Có thể chọn serviceAccountName tùy ý không?
- Có thể tạo RoleBinding/ClusterRoleBinding không?
- Có thể đọc Secret hoặc token của namespace khác không?
- Pod có privileged mode, hostPath, hostNetwork, hostPID hoặc capability nhạy cảm không?
- Có thể truy cập kubelet, node API hoặc metadata service không?
- Có thể sửa admission webhook, policy hoặc image registry configuration không?
- Service account có audience và RBAC tối thiểu không?
- Node role có quyền cloud quá rộng không?

### 12.2. Kiểm soát

- RBAC theo namespace và resource/verb cụ thể.
- Tách quyền tạo workload khỏi quyền chọn service account đặc quyền.
- Dùng admission policy để chặn privileged container, host mount và cấu hình không được duyệt.
- Không mount service account token khi workload không cần.
- Giới hạn audience và quyền của projected token.
- NetworkPolicy và egress control cho metadata/control plane.
- Image provenance, signature và registry allowlist.
- Tách node pool, workload identity và security boundary cho workload nhạy cảm.
- Audit create/patch workload, role binding, secret access và exec/attach.

## 13. Đường leo thang qua host, service và runtime

Host compromise có thể tạo đường đến service identity hoặc tài nguyên khác nếu process có credential hoặc quyền hệ thống rộng.

Các yếu tố:

- Process owner và privilege.
- File/registry/service configuration permissions.
- Scheduled task, service manager và startup mechanism.
- Kernel capability, namespace và sandbox boundary.
- Local group, sudo rule và administrative share.
- Secret, token, certificate và key trong memory/config.
- Agent quản trị, backup, monitoring và endpoint management.
- Patch level và exploitability của component đặc quyền.

Kiểm soát:

- Chạy service bằng dedicated low-privilege account.
- Loại bỏ quyền ghi không cần trên binary, config và thư mục được service đặc quyền nạp.
- Giới hạn sudo/service control và local admin membership.
- Hardening OS, patching và application control.
- Secret manager và workload identity thay credential tĩnh.
- EDR/application control và audit thay đổi privilege.
- Tách management plane khỏi workload plane.

## 14. CI/CD, repository và build identity

CI/CD thường kết nối source control, package registry, build runner, artifact store, signing service và production deployment. Đây là một chuỗi trust có thể tạo đường leo thang từ quyền sửa source sang quyền triển khai hoặc cấp IAM.

Review:

- Quyền merge và bypass branch protection.
- Workflow trigger từ fork, tag, release hoặc comment.
- Secret availability trong job và pull request.
- Runner isolation, persistence và workspace reuse.
- Token permissions của CI job.
- Artifact provenance và signing key.
- Approval của production environment.
- Quyền deploy và quyền sửa IAM của service account.
- Dependency, build plugin và script thực thi trong pipeline.

Kiểm soát:

- Protected branch và review độc lập.
- CI token mặc định read-only; cấp quyền ghi theo job.
- Runner ephemeral và tách trust zone cho fork/untrusted code.
- Không expose production secret cho pull request không tin cậy.
- Artifact signing, provenance và deploy verification.
- Tách người sửa pipeline khỏi người phê duyệt production.
- Workload identity ngắn hạn, audience/scope hẹp.
- Audit workflow, secret access và role assumption.

## 15. Database và data platform privilege escalation

Một account đọc dữ liệu có thể trở thành bước trung gian nếu dữ liệu chứa credential, token, connection string hoặc thông tin để chiếm service khác. Một quyền ghi schema, procedure hoặc extension có thể có tác động vượt ra ngoài bảng dữ liệu.

Review:

- Database role, schema ownership và grant inheritance.
- Quyền tạo/alter procedure, function, trigger, extension hoặc job.
- Quyền đọc secret, credential table và backup.
- Service account dùng chung giữa ứng dụng và migration.
- Cross-database link, linked server, foreign data wrapper hoặc external integration.
- Quyền backup/restore và snapshot.
- Quyền quản trị replication, CDC và data export.

Kiểm soát:

- Tách runtime role, migration role, backup role và DBA role.
- Runtime không sở hữu schema nếu không cần.
- Giới hạn quyền DDL và quyền tạo executable object.
- Tách credential theo service và môi trường.
- Bảo vệ backup, snapshot và export.
- Audit grant/revoke, schema change và privileged query.
- Kiểm tra data flow từ database đến secret hoặc service identity khác.

## 16. Credential path và secret chaining

Credential path là chuỗi nơi một principal có thể đọc, sử dụng hoặc làm lộ credential đại diện cho principal khác. Ví dụ workload A đọc secret dùng bởi workload B; B có quyền triển khai production; pipeline sử dụng credential của B để thay đổi resource.

Cần lập bản đồ:

- Secret owner và consumer.
- Principal có quyền read, list, write, rotate hoặc decrypt.
- Nơi secret được mount, inject hoặc cache.
- Credential có thể dùng ở môi trường nào.
- Token audience và client binding.
- Rotation và revocation path.
- Log/backup/CI artifact có chứa bản sao không.

Không chỉ kiểm tra ai có thể đọc secret. Cần xác định credential cho phép hành động gì, ở đâu và có thể đổi thành identity nào. Một secret read-only trong vault vẫn có thể chứa credential quản trị có quyền rất lớn ở hệ thống đích.

## 17. Trust boundary và confused deputy

Confused deputy xảy ra khi một thành phần có quyền cao thực hiện hành động theo yêu cầu của caller quyền thấp mà không kiểm tra đúng danh tính, mục đích hoặc phạm vi. Service có thể dùng quyền của chính nó thay cho caller, vô tình trở thành cầu nối leo thang.

Ví dụ:

- API nhận object ID do user gửi rồi dùng service account có quyền đọc mọi tenant.
- Worker xử lý job mà không xác minh tenant và actor gốc.
- Gateway xác minh token nhưng backend tin header identity có thể bị giả mạo.
- Deployment service nhận artifact hoặc manifest từ nguồn không được xác minh.
- Admin automation thực hiện yêu cầu chỉ dựa trên ticket ID do caller cung cấp.

Kiểm soát:

- Giữ actor, subject và workload identity riêng biệt.
- Kiểm tra authorization ở resource server hoặc nơi thực thi hành động.
- Ràng buộc audience, scope, tenant và resource.
- Xác thực nguồn job/event và integrity của payload.
- Không cho service identity mạnh hơn tự động mở rộng quyền cho caller.
- Audit cả caller gốc và principal thực thi.

## 18. Xây dựng attack graph và tìm đường quan trọng

Một attack graph có thể chứa nhiều đường đến cùng target. Đường ngắn nhất không nhất thiết nguy hiểm nhất; đường dài hơn có thể dễ thực hiện hơn nếu các edge đều đã được xác nhận.

### 18.1. Các bước xây dựng

1. Chọn target privilege và tài sản cần bảo vệ.
2. Liệt kê principal có quyền trực tiếp đến target.
3. Truy ngược các quyền, trust và credential có thể tạo ra principal đó.
4. Thêm node trung gian như pipeline, secret, service account, host và group.
5. Ghi điều kiện tiên quyết cho từng edge.
6. Gắn evidence và độ tin cậy.
7. Đánh dấu control đang cắt edge.
8. Tìm các đường khác nhau có thể đi đến cùng target.
9. Kiểm tra đường có phụ thuộc vào một assumption chưa được xác minh không.
10. Xác định control có thể loại bỏ nhiều đường cùng lúc.

### 18.2. Ví dụ dữ liệu attack graph

~~~json
{
  "nodes": [
    {"id": "developer", "type": "principal", "privilege": "low"},
    {"id": "pipeline", "type": "workload", "privilege": "deployment"},
    {"id": "deploy-role", "type": "role", "privilege": "high"},
    {"id": "prod-policy", "type": "policy", "privilege": "critical"}
  ],
  "edges": [
    {
      "from": "developer",
      "to": "pipeline",
      "action": "modify_workflow",
      "precondition": "workflow change is not independently approved"
    },
    {
      "from": "pipeline",
      "to": "deploy-role",
      "action": "runs_as",
      "precondition": "pipeline identity can assume deployment role"
    },
    {
      "from": "deploy-role",
      "to": "prod-policy",
      "action": "update_policy",
      "precondition": "role has policy administration permission"
    }
  ]
}
~~~

Đây là dữ liệu minh họa để mô hình hóa quan hệ, không phải bằng chứng rằng một pipeline cụ thể có thể bị chiếm. Mỗi precondition cần được xác minh bằng cấu hình và kiểm thử thuộc phạm vi.

### 18.3. Tìm điểm cắt

Một control có thể cắt một hoặc nhiều edge:

- Independent approval cắt quyền sửa workflow thành quyền triển khai.
- Protected environment giới hạn pipeline có thể deploy.
- Workload identity audience restriction ngăn token dùng ở service khác.
- Permission boundary ngăn role tạo quyền vượt mức.
- Secret isolation ngăn workload đọc credential của service khác.
- Admission policy ngăn tạo workload với service account đặc quyền.
- Resource authorization ngăn service dùng quyền của mình thay caller.

Ưu tiên control cắt nhiều đường và giảm blast radius, nhưng phải đánh giá tác động vận hành và khả năng bypass.

## 19. Đánh giá mức độ rủi ro của path

Không nên chỉ đếm số bước. Một path có ít bước nhưng dẫn đến signing key hoặc cloud owner có thể nguy hiểm hơn path dài dẫn đến dữ liệu ít nhạy cảm.

Các yếu tố đánh giá:

- **Initial access likelihood:** attacker có thể đạt starting point dễ đến đâu?
- **Edge exploitability:** mỗi bước cần điều kiện khó hay phổ biến?
- **Privilege gain:** quyền tăng đến mức nào?
- **Target criticality:** target có giá trị và ảnh hưởng gì?
- **Blast radius:** một identity bị compromise ảnh hưởng bao nhiêu tenant/service/account?
- **Exposure:** đường đi có thể truy cập từ Internet, nội bộ hay chỉ trong môi trường đặc biệt?
- **Detection:** hành động có được log và cảnh báo kịp thời không?
- **Persistence:** quyền có tồn tại lâu hoặc tự tái tạo không?
- **Recovery:** có thể revoke, rotate hoặc rollback nhanh không?
- **Evidence confidence:** path đã được xác minh hay mới là giả thuyết?

### 19.1. Mô hình ưu tiên đơn giản

Có thể dùng thang 1–5 cho likelihood, impact và confidence:

~~~
Priority score = Likelihood × Impact
Confidence = Confirmed / Strongly indicated / Potential
~~~

Điểm số giúp sắp xếp review, không thay thế đánh giá chuyên môn. Một path có confidence thấp nhưng target rất quan trọng vẫn có thể cần xác minh sớm. Không so sánh điểm giữa các nhóm nếu định nghĩa thang đo khác nhau.

### 19.2. Đánh giá blast radius

Đặt câu hỏi:

- Identity này có thể truy cập bao nhiêu resource?
- Có quyền trên nhiều tenant/account/region không?
- Có thể tạo hoặc cấp thêm identity khác không?
- Có thể thay đổi logging, monitoring, backup hoặc security policy không?
- Có thể ký artifact/token hoặc thay đổi trust root không?
- Có thể tồn tại sau khi user ban đầu bị disable không?

Quyền có khả năng tạo thêm quyền thường có blast radius cao và cần guardrail mạnh.

## 20. Kiểm soát phòng ngừa theo từng lớp

### 20.1. Identity và authentication

- MFA mạnh cho tài khoản đặc quyền.
- Phishing-resistant authentication khi phù hợp.
- Tách user identity và workload identity.
- Session/token lifetime và revocation phù hợp.
- Credential rotation và recovery control.
- Không dùng shared administrator account.

### 20.2. Authorization và privilege

- Least privilege theo action, resource, condition và thời hạn.
- Default deny và explicit permission.
- Tách quyền cấp role, sử dụng role và phê duyệt role.
- Just-in-time elevation và privileged access management.
- Permission boundary, organization guardrail và separation of duties.
- Revalidate authorization tại nơi thực thi hành động.

### 20.3. Workload và host

- Chạy service bằng identity không đặc quyền.
- Hardening OS/container và giảm capability.
- Isolate runner, build agent và production workload.
- Không mount secret/token vào workload không cần.
- Patch và loại bỏ component đặc quyền không sử dụng.
- Egress restriction và network segmentation.

### 20.4. Data và secret

- Secret manager, KMS/HSM và key separation.
- Giới hạn read/decrypt/rotate/admin độc lập.
- Không lưu credential trong source, log hoặc artifact.
- Data classification và field-level authorization.
- Bảo vệ backup, snapshot, export và cache.

### 20.5. Pipeline và change management

- Protected branch, review độc lập và signed artifact.
- Production approval tách khỏi người sửa source.
- Infrastructure-as-code review và policy validation.
- Short-lived deployment identity.
- Audit role/policy/workflow change.
- Rollback và emergency change process có kiểm soát.

## 21. Phát hiện và giám sát privilege escalation

Không phải mọi lần cấp quyền đều là tấn công. Hệ thống cần ghi đủ ngữ cảnh để phân biệt hoạt động quản trị hợp lệ với chuyển quyền bất thường.

### 21.1. Sự kiện cần thu thập

- Thêm/xóa thành viên group hoặc role.
- Thay đổi policy, permission boundary, trust relationship hoặc federation.
- Assume role, impersonation, token exchange và delegated access.
- Tạo service principal, access key, certificate hoặc workload identity.
- Đọc secret, decrypt key hoặc truy cập vault.
- Tạo/patch workload, role binding, admission policy hoặc cluster configuration.
- Thay đổi pipeline, runner, protected branch hoặc deployment environment.
- Thay đổi sudo/local admin/service account.
- Thay đổi audit, logging, alert hoặc security control.
- Break-glass elevation và thao tác sau khi elevation hết hạn.

### 21.2. Tín hiệu bất thường

- Principal quyền thấp thay đổi cấu hình được identity đặc quyền tiêu thụ.
- Role assumption từ source, region, device hoặc workload mới.
- Tăng quyền ngay trước khi đọc dữ liệu hoặc thực hiện export lớn.
- Một service account truy cập nhiều tenant hoặc account ngoài baseline.
- Credential mới được tạo và sử dụng ngay sau đó.
- Thay đổi trust policy, redirect URI hoặc federation config ngoài change window.
- Pipeline được trigger từ source không tin cậy nhưng có quyền production.
- Tài khoản đặc quyền tắt audit hoặc thay đổi alert.
- Một user thêm chính mình vào group hoặc phê duyệt yêu cầu của chính mình.
- Quyền break-glass không được thu hồi sau thời hạn.

### 21.3. Correlation

Kết hợp identity audit, cloud control-plane log, endpoint telemetry, Kubernetes audit, CI/CD event, secret access log, network flow và application audit. Dùng request ID, actor, subject, workload, resource, policy version và timestamp để liên kết các bước.

Không chỉ cảnh báo một sự kiện đơn lẻ. Ví dụ, việc đọc secret có thể hợp lệ; nhưng nếu ngay sau đó workload assume role mới, sửa IAM policy và tắt logging, chuỗi sự kiện có thể biểu hiện một path cần điều tra.

## 22. Xác minh attack path an toàn

Kiểm thử privilege escalation phải có phạm vi, identity và môi trường rõ ràng. Mục tiêu là chứng minh hoặc bác bỏ edge mà không tạo thay đổi đặc quyền ngoài ý muốn.

Phương pháp:

- Dùng test tenant, test account, test role và dữ liệu giả lập.
- Đọc policy và effective permission bằng công cụ audit/read-only trước.
- Dùng policy simulator hoặc authorization test harness khi nền tảng hỗ trợ.
- Kiểm tra request bị từ chối và audit event tương ứng.
- Dùng canary secret hoặc resource thử nghiệm để kiểm tra boundary.
- Kiểm tra pipeline trên branch/environment thử nghiệm.
- Dùng container/node test riêng cho runtime isolation.
- Ghi lại precondition và evidence; không thực hiện hành động cấp quyền thật trên production.

Không thử khai thác kernel, lấy credential, chiếm node, thay đổi IAM production hoặc vô hiệu hóa audit khi chưa có phê duyệt kiểm thử cụ thể. Nếu một edge chỉ có thể xác minh bằng hành động có tác động lớn, hãy mô tả bằng chứng cấu hình và đề xuất môi trường thử nghiệm được kiểm soát.

## 23. Ví dụ thực tế: từ developer đến production administrator

Một tổ chức có pipeline triển khai production. Developer có quyền sửa workflow trong repository. Pipeline chạy với deployment service account. Service account có thể assume cloud deployment role. Role này có quyền cập nhật một số policy của production account.

### 23.1. Path ban đầu

1. Developer có quyền sửa workflow.
2. Workflow chạy trong runner có thể truy cập credential của deployment identity.
3. Pipeline sử dụng service account để assume cloud role.
4. Cloud role có quyền thay đổi policy ở production.
5. Policy thay đổi có thể cấp thêm quyền cho principal khác hoặc làm suy yếu guardrail.

Điểm rủi ro nằm ở quan hệ giữa quyền sửa workflow và identity triển khai. Developer không cần có quyền cloud trực tiếp để tạo ra một thay đổi được thực thi bằng quyền của pipeline.

### 23.2. Phân tích điều kiện

| Bước | Điều kiện cần xác minh | Bằng chứng |
|---|---|---|
| Sửa workflow | Developer có quyền merge/bypass protection? | Repository permission và branch rule |
| Runner nhận code | Workflow có chạy với secret production từ source không tin cậy? | CI trigger/secret policy |
| Dùng deployment identity | Runner có thể lấy token/credential của service account? | Workload identity binding |
| Assume cloud role | Trust policy có giới hạn repo, branch, environment và audience? | IAM trust policy |
| Sửa policy production | Role có action/resource phù hợp? | Effective permission và policy simulator |

### 23.3. Cắt đường leo thang

- Protected branch và review độc lập cho workflow.
- Pull request từ fork không được truy cập production secret.
- Runner ephemeral và tách runner cho untrusted code.
- Workload identity chỉ tin đúng repository, branch, environment và audience.
- Deployment role chỉ có quyền cập nhật resource cụ thể; không có quyền tự cấp thêm role.
- Production environment yêu cầu approval độc lập.
- Policy change được audit và alert.
- Signing/provenance của artifact được kiểm tra trước khi deploy.

Sau khi sửa, xác minh lại từng edge. Không chỉ kiểm tra developer đã mất quyền sửa workflow; cần kiểm tra runner, identity binding, trust policy và quyền thực tế của deployment role.

## 24. Inventory privilege escalation path

Mỗi path cần có hồ sơ đủ để người khác có thể review và xác minh:

| Trường | Nội dung |
|---|---|
| Path ID | Định danh duy nhất |
| Starting point | Principal/workload và quyền ban đầu |
| Target | Identity, resource hoặc hành động đặc quyền |
| Node sequence | Các principal/resource trung gian |
| Edge sequence | Hành động hoặc quan hệ giữa các node |
| Preconditions | Điều kiện cần có cho từng edge |
| Trust boundaries | Các miền quản trị đi qua |
| Effective permissions | Quyền thực tế, kể cả quyền kế thừa/bắc cầu |
| Evidence | Policy, config, log, test và thời điểm thu thập |
| Confidence | Confirmed, strongly indicated, potential hoặc blocked |
| Likelihood/impact | Đánh giá theo thang đo đã thống nhất |
| Blast radius | Tenant, account, service và dữ liệu có thể ảnh hưởng |
| Existing controls | Control đang cắt hoặc giới hạn path |
| Gaps | Điều kiện chưa kiểm soát |
| Remediation | Thay đổi cần thực hiện |
| Owner/due date | Người chịu trách nhiệm và thời hạn |
| Validation | Cách chứng minh path đã bị cắt |
| Review date | Ngày xem lại và trigger cập nhật |

Không lưu credential thật trong inventory. Dùng principal ID, secret reference, policy reference hoặc hash phù hợp để chỉ ra bằng chứng mà không sao chép bí mật.

## 25. Quy trình review privilege escalation path

1. **Chốt phạm vi:** ứng dụng, tenant, cloud account, host, cluster, directory và environment.
2. **Chọn target:** xác định quyền và tài sản trọng yếu cần bảo vệ.
3. **Lập identity inventory:** user, group, service account, role, workload và delegated identity.
4. **Thu thập effective permission:** quyền trực tiếp, kế thừa, bắc cầu và trust relationship.
5. **Xác định starting point:** mức truy cập ban đầu và điều kiện attacker có thể đạt được.
6. **Xây dựng graph:** node, edge, precondition, trust boundary và target.
7. **Xác minh edge:** policy, configuration, network reachability, workflow và runtime evidence.
8. **Tìm đường thay thế:** credential path, CI/CD, recovery, background job, support và admin interface.
9. **Đánh giá rủi ro:** likelihood, impact, blast radius, detection và confidence.
10. **Tìm điểm cắt:** least privilege, separation of duties, isolation, approval, policy guardrail hoặc monitoring.
11. **Ưu tiên khắc phục:** xử lý edge có thể mở nhiều path hoặc dẫn tới target quan trọng.
12. **Kiểm thử lại:** dùng identity và resource thử nghiệm để xác minh quyền bị giới hạn.
13. **Cập nhật inventory:** ghi evidence, owner, residual risk và ngày review.

Review lại khi có thay đổi role/group, cloud account, pipeline, service account, trust policy, container base image, secret store, federation hoặc control plane.

## 26. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| User thường gửi field role/tenant/owner ngoài contract | Bị từ chối và không thay đổi trạng thái |
| User truy cập object của user khác | Bị chặn ở object/tenant authorization |
| Developer sửa workflow triển khai production | Có review và approval độc lập |
| Pull request từ fork chạy pipeline | Không nhận production secret hoặc deploy identity |
| Workload assume role khác | Chỉ được phép với trust, audience và scope đã duyệt |
| Role có thể cấp thêm quyền cho chính nó | Bị ngăn bởi permission boundary/guardrail |
| Service account đọc secret của service khác | Bị từ chối nếu không có dependency được phê duyệt |
| Pod chọn service account đặc quyền | Admission/RBAC policy ngăn chặn |
| Pod không cần token | Không được mount service account token |
| Container yêu cầu privileged/hostPath không được duyệt | Bị policy chặn |
| User thêm mình vào privileged group | Bị từ chối hoặc yêu cầu approval độc lập |
| Support truy cập tenant ngoài assignment | Bị từ chối và audit |
| Background job thực hiện thay user | Worker xác minh actor, tenant và policy trước khi chạy |
| Break-glass elevation hết hạn | Quyền bị thu hồi và có audit |
| Principal đọc secret rồi assume role mới | Có correlation/alert theo chuỗi sự kiện |
| Role/policy bị sửa ngoài change window | Có alert và evidence đầy đủ |
| Attacker path bị cắt bởi control mới | Test xác nhận edge không còn khả dụng |
| Control plane logging bị tắt | Có cảnh báo độc lập và escalation |

Lưu starting identity, target, node/edge, precondition, test environment, policy version, kết quả và thời điểm. Không thực hiện cấp quyền thật, lấy secret thật hoặc thay đổi production policy chỉ để hoàn thành checklist.

## 27. Sai lầm thường gặp

- **Chỉ xem role trực tiếp:** bỏ qua group nesting, inherited permission và delegated trust.
- **Chỉ kiểm tra một policy:** quyền hiệu lực có thể là kết quả của nhiều policy và resource binding.
- **Coi network nội bộ là trusted:** reachability không đồng nghĩa authorization.
- **Đánh giá từng lỗ hổng riêng lẻ:** bỏ sót chuỗi từ quyền thấp đến target đặc quyền.
- **Nhầm horizontal với vertical escalation:** không mô tả chính xác quyền và phạm vi bị vượt.
- **Coi developer không có cloud role là an toàn:** developer có thể điều khiển pipeline chạy bằng identity mạnh hơn.
- **Dùng service account chung:** làm tăng blast radius và mất attribution.
- **Không giữ actor gốc:** worker hoặc gateway có thể trở thành confused deputy.
- **Coi admin là một role duy nhất:** quyền quản trị dữ liệu, identity, cloud và deployment có phạm vi khác nhau.
- **Chỉ dựa vào tên permission:** cần xác minh action/resource/condition và effective permission.
- **Không đánh giá khả năng tạo thêm quyền:** quyền sửa policy hoặc trust có thể mở rộng toàn bộ graph.
- **Không review recovery và break-glass:** attacker có thể đi vòng qua luồng xác thực chính.
- **Không kiểm tra logging và detection:** đường leo thang có thể không để lại dấu vết đủ dùng.
- **Đóng path khi mới sửa một edge:** có thể còn đường khác đến cùng target.
- **Không cập nhật graph sau thay đổi:** inventory nhanh chóng lỗi thời.

## 28. Tự kiểm tra

1. Privilege escalation path khác một lỗ hổng đơn lẻ như thế nào?
2. Vertical và horizontal privilege escalation khác nhau ra sao?
3. Một attack path cần những node, edge và precondition nào?
4. Quyền trực tiếp, inherited và transitive có thể tạo ra quyền hiệu lực như thế nào?
5. Vì sao developer có thể tạo đường đến production administrator dù không có cloud role?
6. Các quyền IAM, service account và trust policy nào có thể mở đường leo thang?
7. Kubernetes RBAC, service account token và privileged container cần được review ra sao?
8. Vì sao background worker có thể trở thành confused deputy?
9. Làm thế nào xác định điểm cắt có thể loại bỏ nhiều path?
10. Khi nào một path được coi là confirmed, potential hoặc blocked?
11. Làm thế nào đánh giá blast radius và confidence?
12. Cần lưu evidence gì để xác minh path đã bị cắt sau remediation?

Khi trả lời được các câu hỏi này, bạn có thể xác định điểm bắt đầu và mục tiêu đặc quyền, xây dựng đồ thị quyền hiệu lực, tìm các bước chuyển qua identity/workload/policy, đánh giá blast radius và chọn kiểm soát cắt đường đi. Một privilege escalation review tốt phải giải thích được ai có thể đi từ quyền nào đến quyền nào, dựa trên điều kiện và bằng chứng gì, cũng như cách xác minh đường đó đã bị chặn.
