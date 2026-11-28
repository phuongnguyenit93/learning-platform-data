# Control plane path

Control plane path là đường đi qua các thành phần quản trị và điều khiển quyết định hệ thống được tạo, cấu hình, cấp quyền, định tuyến, triển khai và vận hành như thế nào. Đường này có thể bắt đầu từ tài khoản người dùng, pipeline CI/CD, API quản trị, identity provider, service account hoặc hệ thống tự động hóa; sau đó đi qua IAM, policy engine, orchestrator, cloud management API, registry, secret manager, DNS, network controller và cuối cùng tác động đến workload hoặc dữ liệu.

Trong attack path, control plane thường có mức ảnh hưởng lớn hơn một workload riêng lẻ vì nó có thể thay đổi nhiều tài nguyên, cấp identity, mở rộng quyền, sửa policy hoặc triển khai code. Một attacker không nhất thiết phải khai thác trực tiếp máy chủ production; họ có thể chiếm một pipeline, một role có quyền gán role, một tài khoản quản trị hoặc một API quản lý cấu hình rồi đi theo chuỗi quyền để điều khiển hạ tầng.

Mục tiêu là nhận diện các node, edge, trust boundary và điều kiện cho phép một principal tác động tới control plane; tìm đường từ điểm vào có thể bị chiếm đến mục tiêu có giá trị cao; sau đó giảm khả năng di chuyển, nâng quyền và duy trì quyền kiểm soát. Việc phân tích cần bao gồm cả đường người dùng, workload, automation, federation, quản trị khẩn cấp và các dịch vụ trung gian.

## 1. Control plane là gì?

Control plane là lớp quản trị và điều phối trạng thái mong muốn của hệ thống. Nó cung cấp API, controller, policy và workflow để tạo, thay đổi, xóa, cấp quyền hoặc điều phối tài nguyên. Data plane thực thi hoạt động phục vụ người dùng hoặc xử lý dữ liệu theo cấu hình do control plane quản lý.

Ví dụ:

- Cloud management API tạo VM, network, storage, database và IAM role.
- Kubernetes API server quản lý Pod, Deployment, Secret, RBAC và admission policy.
- IAM/IdP quản lý user, group, role, federation và session.
- CI/CD control plane quản lý workflow, runner, artifact và deployment.
- Network controller quản lý route, firewall, load balancer và DNS.
- Secret manager quản lý secret, key, certificate và policy truy cập.
- SaaS admin console quản lý tenant, integration, user và data export.

Control plane có thể phân tán trên nhiều tài khoản, cluster, SaaS và hệ thống nội bộ. Cần xác định nơi lưu trạng thái, nơi thực thi policy, API quản trị và identity có quyền thay đổi chúng.

## 2. Control plane và data plane

| Khía cạnh | Control plane | Data plane |
|---|---|---|
| Vai trò | Quản lý cấu hình và trạng thái | Xử lý traffic hoặc workload |
| Ví dụ | IAM API, Kubernetes API, deployment controller | Application, Pod, database query |
| Quyền điển hình | Create, update, delete, assign, configure | Read, write, execute theo ứng dụng |
| Tác động | Có thể ảnh hưởng nhiều resource | Thường tác động tới resource hoặc request cụ thể |
| Rủi ro | Privilege escalation, policy tampering, persistence | Data theft, code execution, service abuse |

Ranh giới này không phải lúc nào cũng tách biệt hoàn toàn. Một API có thể vừa quản lý cấu hình vừa xử lý dữ liệu; một controller có thể chạy trong cluster nhưng có quyền gọi cloud management API. Khi lập sơ đồ, phân loại theo chức năng và quyền thực tế, không chỉ theo tên sản phẩm.

## 3. Control plane path là gì trong attack path?

Control plane path là chuỗi các bước mà một principal có thể đi qua để tác động tới control plane hoặc dùng control plane để thay đổi tài nguyên khác. Mỗi bước cần một capability, ví dụ:

- Xác thực hoặc chiếm được session của principal.
- Gọi một API hoặc thực thi một workflow.
- Đọc secret hoặc assume một identity khác.
- Thay đổi group membership, role assignment hoặc policy.
- Tạo workload, sửa image hoặc thay deployment configuration.
- Thay route, DNS, firewall hoặc trust relationship.
- Đọc dữ liệu hoặc điều khiển workload mục tiêu.

Một đường có thể đi qua nhiều hệ thống. Ví dụ, quyền sửa workflow có thể dẫn đến thực thi code trong runner; runner có federation trust với cloud; cloud role có quyền cập nhật deployment; deployment mới có thể chạy dưới service identity mạnh. Phân tích phải làm rõ từng điều kiện, thay vì chỉ kết luận chung rằng pipeline “có quyền cloud”.

## 4. Thành phần và node trong control plane graph

Các node thường gặp:

| Nhóm node | Ví dụ | Vai trò trong đường tấn công |
|---|---|---|
| Principal | User, group, service account, workload identity | Nguồn hoặc trung gian của quyền |
| Identity system | IdP, federation broker, token service | Xác thực và phát token |
| Authorization | IAM, RBAC, policy engine | Quyết định quyền |
| Management API | Cloud API, Kubernetes API, SaaS admin API | Thay đổi trạng thái |
| Automation | CI/CD, IaC runner, operator | Thực thi thay đổi |
| Artifact | Source repo, package registry, container registry | Nguồn code/cấu hình |
| Secret/key service | Vault, KMS, CA | Cung cấp credential hoặc key |
| Network control | DNS, route, firewall, gateway | Thay đổi đường truy cập |
| Target resource | Cluster, database, storage, production workload | Mục tiêu bị tác động |
| Evidence system | Audit log, SIEM, policy monitor | Phát hiện và điều tra |

Mỗi node cần owner, environment, trust domain, privilege, exposure và bằng chứng cấu hình. Đừng bỏ qua node trung gian như runner, connector, identity proxy hoặc policy deployment job.

## 5. Edge và quan hệ quyền

Edge biểu diễn quan hệ cho phép một node tác động đến node khác. Edge có thể là:

- Principal là thành viên của group.
- Group được gán role trên scope.
- Role có permission gọi management API.
- Workflow có thể assume workload identity.
- Service account có quyền đọc secret.
- Controller có quyền tạo resource.
- Repository có quyền phát hành artifact.
- Artifact được deployment controller tin cậy.
- Admin API có thể thay đổi policy hoặc trust.

Edge cần mô tả action, scope, condition, thời hạn, nguồn cấp quyền và cách xác minh. Một đường chỉ tồn tại khi tất cả edge và điều kiện liên quan đồng thời hợp lệ. Nếu một edge yêu cầu MFA, approval hoặc protected branch, ghi rõ điều kiện đó vào graph.

## 6. Trust boundary trong control plane

Trust boundary là nơi quyền quản trị, identity, dữ liệu hoặc mức tin cậy thay đổi. Các boundary quan trọng:

- Corporate identity tới cloud tenant.
- Developer workstation tới source repository.
- Repository tới CI runner.
- CI runner tới cloud federation.
- Cloud account tới account khác.
- Kubernetes namespace tới cluster scope.
- Workload identity tới secret manager.
- SaaS tenant tới integration bên thứ ba.
- Production control plane tới support/vendor access.
- Management network tới data plane.

Mỗi boundary cần xác định ai kiểm soát, xác thực gì, policy nào được áp dụng, dữ liệu nào đi qua và audit nằm ở đâu. Không coi hai thành phần cùng một VPC, cluster hoặc organization là cùng trust domain nếu quyền quản trị khác nhau.

## 7. Entry point và initial access

Control plane path thường bắt đầu từ một điểm vào có thể bị chiếm hoặc bị lạm dụng:

- Phishing hoặc session theft từ tài khoản nhân viên.
- API key hoặc refresh token bị lộ.
- Repository, package hoặc dependency bị compromise.
- CI workflow chạy code không tin cậy.
- Public admin endpoint hoặc webhook misconfiguration.
- External federation trust quá rộng.
- Service account credential bị lộ trong image/log.
- Vendor/support account có quyền quản trị.
- Laptop hoặc runner có quyền truy cập management API.

Inventory entry point cần ghi exposure, authentication, owner, protection, rate limit, logging và khả năng tạo session/token. Phân biệt lỗ hổng đã được xác minh với giả định trong threat model.

## 8. Identity path và token exchange

Identity path mô tả cách principal có được identity hoặc chuyển sang identity khác. Một đường có thể gồm user login, IdP, token broker, federation, role assumption và downstream service identity.

Rà soát:

- Issuer, subject, audience và trust domain có được giới hạn không?
- Token có thời hạn ngắn và scope phù hợp không?
- Principal nào được impersonate hoặc assume role?
- Federation condition có ràng buộc repository, branch, workload, tenant hoặc audience không?
- Token exchange có thể mở rộng scope hoặc thay đổi subject không?
- Refresh/session có bị revoke khi account bị disable không?
- Có thể tạo credential mới cho principal mạnh hơn không?

Không suy luận identity chỉ từ tên service account hoặc claim do client tự khai. Xác minh token source, signature, audience, condition và mapping tới principal thực tế.

## 9. IAM path và quyền quản trị quyền

Quyền quản trị IAM thường có khả năng tạo hoặc mở rộng quyền cho principal khác. Những action nhạy cảm gồm:

- Tạo, sửa và xóa role assignment.
- Sửa role definition, permission set hoặc policy.
- Quản lý group membership và nested group.
- Tạo service account, access key hoặc client credential.
- Thay federation trust hoặc identity provider.
- Impersonate/assume principal khác.
- Thay permission boundary, deny policy hoặc condition.
- Tắt hoặc thay đổi audit logging.

Phân tích không chỉ tìm principal đang có role admin. Cần tìm principal có thể đạt quyền admin qua chuỗi action trung gian, kể cả khi từng quyền riêng lẻ có vẻ hạn chế.

## 10. Cloud management API path

Cloud control plane thường cung cấp API quản lý resource theo organization, folder, account/subscription, project và resource scope. Assignment ở scope cha có thể tác động tới nhiều resource con.

Rà soát:

- Management API nào public hoặc có thể truy cập từ runner/workload?
- Role nào có quyền create/update/delete resource?
- Ai có thể gán role hoặc pass/assume role?
- Có cross-account trust và delegated administrator không?
- Policy condition và permission boundary có giới hạn scope không?
- Có thể sửa network, logging, key hoặc backup policy không?
- IaC state và deployment pipeline có thể thay đổi gì?

Tách quyền provisioning khỏi runtime. Một application workload thường không cần quyền quản lý IAM, network hay audit chỉ vì nó chạy trong cloud account.

## 11. Kubernetes control plane path

Kubernetes control plane bao gồm API server, authentication/authorization, admission, scheduler, controllers và etcd. Quyền Kubernetes có thể dẫn tới quyền trên workload, Secret, node hoặc cloud identity gắn với cluster.

Các đường cần kiểm tra:

- Principal có quyền tạo Pod trong namespace nhạy cảm không?
- Có thể mount Secret hoặc host path không?
- Có quyền `exec`, `attach`, `port-forward` hoặc đọc log nhạy cảm không?
- Có thể tạo/sửa RoleBinding hoặc ClusterRoleBinding không?
- Có quyền `bind`, `escalate` hoặc `impersonate` không?
- Workload có thể truy cập node identity hoặc metadata service không?
- Admission policy và image policy có thể bị thay đổi không?
- Controller/operator có quyền cluster-wide hoặc cloud-wide không?

Một quyền tạo Pod có thể trở thành đường tới credential nếu namespace cho phép mount Secret hoặc workload identity có quyền rộng. Cần phân tích permission kết hợp và policy thực thi ở cluster.

## 12. CI/CD và software delivery control plane

CI/CD là control plane vì nó quyết định code nào được build, ký, publish và triển khai. Workflow, runner, artifact registry, environment approval và deployment identity đều là node trong graph.

Rà soát:

- Ai có thể sửa workflow hoặc pipeline template?
- Pull request từ fork có chạy trên runner có secret không?
- Runner có quyền truy cập cloud metadata hoặc management API không?
- Token federation có giới hạn repository, branch, workflow và audience không?
- Ai có thể approve production deployment?
- Artifact có được ký và xác minh provenance không?
- Deployment controller tin nguồn artifact nào?
- Có thể thay runner image, action, plugin hoặc dependency không?

Phân tách build/test không tin cậy khỏi publish/sign/deploy. Không để một pipeline identity vừa sửa policy bảo vệ pipeline vừa tự phê duyệt thay đổi của nó.

## 13. Repository, artifact registry và deployment trust

Source repository và artifact registry là nguồn mà control plane có thể tin để triển khai code. Nếu attacker kiểm soát source, dependency hoặc artifact, họ có thể dùng deployment path để chạy code dưới identity của workload.

Kiểm soát:

- Protected branch, code owner và review độc lập.
- Commit/tag signing khi phù hợp.
- Dependency pinning và provenance verification.
- Registry ACL riêng theo project/environment.
- Artifact immutable hoặc digest-pinned.
- Scan và policy gate trước khi publish/deploy.
- Deployment chỉ chấp nhận artifact từ nguồn được phê duyệt.
- Audit việc thay đổi registry, signing key và deployment source.

Một artifact có chữ ký hợp lệ vẫn cần xác minh ai đã ký, nguồn build và policy phát hành. Chữ ký không thay thế provenance hoặc review.

## 14. Secret manager, KMS và certificate authority path

Secret manager, KMS và CA là control plane có thể cấp credential, ký token, giải mã dữ liệu hoặc phát hành certificate. Quyền quản trị policy hoặc key có thể tạo đường tới nhiều hệ thống.

Rà soát:

- Ai có quyền đọc, export, rotate, disable hoặc destroy key?
- Ai có thể sửa key policy hoặc secret access policy?
- Workload identity nào được phép gọi cryptographic operation?
- Có thể cấp certificate cho hostname/workload ngoài scope không?
- Secret reference có thể bị thay đổi để trỏ sang secret khác không?
- Backup, replica và audit của key service được bảo vệ thế nào?
- Có tách quyền key custodian, operator và application consumer không?

Ưu tiên non-exportable key và quyền dùng key theo operation khi phù hợp. Tách quyền đọc secret khỏi quyền quản lý policy và quyền xóa key.

## 15. Network, DNS và routing control plane

Network control plane điều khiển cách traffic đi giữa client, service và management endpoint. Thay đổi route, firewall, DNS, gateway hoặc load balancer có thể mở đường truy cập mới hoặc chuyển traffic tới endpoint giả.

Rà soát:

- Ai có thể thay route table, security group, firewall và peering?
- DNS zone và record có owner, approval và audit không?
- Có thể tạo public listener hoặc mở management port không?
- Load balancer backend có thể trỏ sang target ngoài trust domain không?
- Network policy có thể bị bypass qua host network hoặc alternate interface không?
- Có thể thay private endpoint hoặc proxy configuration không?
- Egress policy có giới hạn metadata service và external destination không?

Thay đổi network cần được xem xét như thay đổi quyền truy cập. Một route mới có thể làm management API hoặc data store tiếp cận được từ workload trước đó không có quyền.

## 16. SaaS admin và integration control plane

SaaS admin console, SCIM provisioning, SSO configuration, OAuth app, webhook, marketplace integration và data export đều có thể điều khiển identity hoặc dữ liệu.

Rà soát:

- Ai có quyền tạo OAuth app hoặc integration?
- Integration được cấp scope nào?
- SCIM có thể tạo, disable hoặc thay group membership ra sao?
- SSO/SAML/OIDC trust có thể bị sửa bởi ai?
- Admin role có thể export toàn bộ tenant data không?
- Vendor support có access path nào và thời hạn ra sao?
- Webhook destination và signing secret được quản lý thế nào?

External integration cần owner, purpose, scope, expiry, review và revoke plan. Không để ứng dụng cũ giữ quyền đọc/ghi tenant sau khi project kết thúc.

## 17. Policy engine và admission control

Policy engine quyết định thay đổi nào được phép đi vào hệ thống. Ví dụ cloud policy, Kubernetes admission controller, CI policy gate và IaC policy check.

Rà soát:

- Ai có thể sửa policy hoặc exception?
- Policy có fail-open khi service unavailable không?
- Có thể bỏ qua gate bằng API, console hoặc deployment path khác không?
- Policy có kiểm tra principal, resource, environment và data classification không?
- Exception có owner, expiry và audit không?
- Policy bundle được ký hoặc version-control không?
- Thay đổi policy có được test trước khi rollout không?

Policy chỉ hiệu quả nếu mọi đường thay đổi đều đi qua enforcement point hoặc có detection cho bypass. Xác định cả control path chính và path khẩn cấp.

## 18. Controller, operator và automation identity

Controller/operator thường chạy liên tục để reconcile desired state. Chúng có thể có quyền rộng để sửa resource khi phát hiện drift.

Kiểm soát:

- Mỗi controller có service identity riêng.
- Quyền chỉ bao phủ resource và namespace cần quản lý.
- Không dùng cluster-admin hoặc cloud-admin mặc định.
- Config source và controller image được bảo vệ.
- Reconcile loop có rate limit và audit.
- Secret và token của controller có TTL/rotation phù hợp.
- Operator không được phép tự thay đổi policy bảo vệ chính nó nếu không có control độc lập.

Compromise controller có thể tạo persistence vì controller liên tục áp lại trạng thái do attacker kiểm soát. Điều tra cần xem cả desired state, controller permission và resource thực tế.

## 19. Cross-account và delegated administration

Delegation cho phép một principal hoặc service quản trị tài nguyên ở account/tenant khác. Nó hữu ích cho platform team và vendor nhưng mở rộng trust graph.

Rà soát:

- Principal gốc và account đích là ai?
- Role assumption có condition và external ID/audience phù hợp không?
- Có wildcard principal hoặc trust quá rộng không?
- Delegated admin có thể cấp quyền tiếp cho principal khác không?
- Quyền có giới hạn resource, action và thời gian không?
- Ai phê duyệt và review delegation?
- Khi integration kết thúc, trust và assignment được thu hồi thế nào?

Theo dõi chuỗi delegation nhiều bước. Một principal có thể không có quyền trực tiếp trên production nhưng có thể assume role qua broker hoặc account trung gian.

## 20. Control plane persistence

Persistence là khả năng duy trì quyền kiểm soát sau khi initial access bị phát hiện hoặc credential ban đầu bị thu hồi. Trong control plane, persistence có thể tồn tại dưới dạng:

- User, group membership hoặc role assignment mới.
- Service account, API key, OAuth client hoặc federation trust.
- CI workflow, runner registration hoặc deployment token.
- Admission policy, controller hoặc scheduled automation bị sửa.
- DNS record, route, webhook hoặc connector mới.
- Secret, certificate hoặc signing key được tạo thêm.
- Audit rule hoặc alert bị tắt.

Incident response cần inventory baseline và lịch sử thay đổi để phát hiện persistence. Chỉ reset password hoặc xóa một role assignment có thể không đủ nếu attacker đã tạo identity hoặc đường cấp quyền khác.

## 21. Attack path graph và attack tree

Graph thể hiện node và edge thực tế; attack tree thể hiện mục tiêu và các điều kiện cần để đạt mục tiêu. Hai cách có thể kết hợp.

Ví dụ graph:

```mermaid
flowchart TD
    A[Compromised developer account] --> B[Modify pipeline]
    B --> C[Trusted CI runner]
    C --> D[Federated workload identity]
    D --> E[Cloud deploy role]
    E --> F[Update production workload]
    F --> G[Workload identity access]
    G --> H[Sensitive data resource]
    I[Protected branch review] -. blocks .-> B
    J[Restricted federation claims] -. blocks .-> D
    K[Deployment approval] -. constrains .-> F
```

Với mỗi edge, ghi precondition, evidence, owner, permission, likelihood và control. Không kết luận một đường khả thi chỉ vì các node tồn tại; phải xác minh principal có thể thực hiện action và điều kiện có thể được thỏa mãn.

## 22. Preconditions và evidence

Một control plane path cần được đánh giá bằng bằng chứng cụ thể:

- IAM policy hoặc role binding thực tế.
- Group membership và inheritance.
- Trust/federation configuration.
- API permission và scope.
- Pipeline workflow, runner permission và environment rule.
- Network route, endpoint và firewall policy.
- Secret access policy và key permission.
- Audit event, deployment record và resource state.

Phân loại mỗi edge là confirmed, inferred hoặc unknown. Ghi ngày quan sát, nguồn evidence, environment và cách kiểm tra. Không biến giả định thành kết luận chắc chắn.

## 23. Đánh giá blast radius và đường ngắn nhất

Đường ngắn nhất không phải lúc nào cũng nguy hiểm nhất. Một đường có nhiều bước nhưng ít kiểm soát độc lập có thể dễ khai thác hơn đường ngắn có MFA, approval và logging đáng tin cậy.

Đánh giá:

- Quyền cao nhất có thể đạt được.
- Số lượng resource/tenant bị ảnh hưởng.
- Khả năng đọc hoặc thay đổi dữ liệu.
- Khả năng tạo principal hoặc persistence.
- Thời gian và số điều kiện cần vượt qua.
- Mức độ độc lập của control giữa các bước.
- Khả năng phát hiện và thu hồi.
- Mức tin cậy của evidence.

Ưu tiên đường có quyền quản trị identity, signing key, production deployment, audit, backup hoặc dữ liệu quan trọng; đặc biệt khi một principal có thể kiểm soát nhiều control plane cùng lúc.

## 24. Least privilege và privilege separation

Giảm đường tấn công bằng cách giới hạn mỗi principal vào nhiệm vụ, resource và thời gian cần thiết.

Nguyên tắc:

- Tách runtime role, deployment role và IAM administration role.
- Tách build, test, publish, sign và deploy identity.
- Tách quyền tạo assignment khỏi quyền phê duyệt.
- Giới hạn scope ở resource hoặc namespace cần thiết.
- Dùng JIT/PIM cho quyền nhạy cảm.
- Hạn chế wildcard permission và broad trust.
- Tách break-glass khỏi hoạt động thường ngày.
- Thu hồi role, key và federation khi workload kết thúc.

Least privilege cần xét quyền gián tiếp. Một role không có quyền đọc secret nhưng có quyền tạo Pod trong namespace mount được Secret vẫn có thể có đường tới credential.

## 25. Control plane isolation và management access

Management endpoint cần có lớp bảo vệ riêng với traffic ứng dụng thông thường.

Biện pháp:

- Hạn chế management API qua private endpoint, VPN hoặc identity-aware proxy khi phù hợp.
- Yêu cầu strong authentication và MFA cho admin.
- Tách management network và workload network.
- Dùng privileged workstation hoặc hardened admin device cho thao tác quan trọng.
- Hạn chế source IP/device/session theo policy.
- Chặn workload thông thường truy cập metadata/control endpoint không cần thiết.
- Có break-glass path được audit và kiểm tra riêng.
- Giám sát truy cập từ vị trí hoặc principal bất thường.

Network isolation không thay thế IAM. Một principal có credential hợp lệ vẫn có thể gây hại nếu quyền quá rộng; ngược lại, IAM tốt vẫn cần bảo vệ endpoint khỏi truy cập không cần thiết.

## 26. Change management và approval

Thay đổi control plane cần có owner, mục đích, phạm vi, impact analysis, approval và rollback.

Một change record nên gồm:

- Principal/automation tạo thay đổi.
- Resource, role, policy hoặc topology bị tác động.
- Trạng thái trước/sau và expected effect.
- Ticket, justification và approver.
- Environment, scope và thời gian áp dụng.
- Test evidence và rollout result.
- Rollback hoặc recovery plan.
- Monitoring và người chịu trách nhiệm.

Thay đổi IAM, federation, CI/CD trust, network route, audit, key policy và admission control cần review theo mức rủi ro. Tránh để người tạo thay đổi tự phê duyệt chính thay đổi nhạy cảm.

## 27. Audit và tamper resistance

Audit phải ghi lại ai đã thay đổi control plane, qua API nào, trên resource nào, từ đâu và kết quả ra sao.

Nên theo dõi:

- Login, MFA, token issuance và role assumption.
- Role/group/policy/trust changes.
- Management API create/update/delete.
- CI workflow, runner, artifact và deployment changes.
- Secret/key/CA policy và access events.
- DNS, route, firewall, gateway và connector changes.
- Kubernetes RBAC, admission, controller và workload spec changes.
- Audit configuration, retention và export changes.

Gửi log tới hệ thống độc lập mà principal đang quản trị không thể tùy ý xóa. Có cảnh báo khi logging bị tắt, sink thay đổi hoặc quyền truy cập audit bị mở rộng.

## 28. Configuration drift và desired state

Configuration drift xảy ra khi trạng thái thực tế khác trạng thái được phê duyệt hoặc khai báo. Drift có thể là lỗi vận hành hoặc dấu hiệu attacker đã thay control plane.

Kiểm soát:

- Quản lý cấu hình bằng IaC/version control khi phù hợp.
- So sánh runtime state với desired state.
- Phát hiện role, trust, route, listener, policy và controller mới.
- Ghi nhận thay đổi ngoài pipeline chuẩn.
- Có owner và expiry cho exception.
- Reconcile chỉ sau khi xác minh thay đổi không hợp lệ.
- Giữ lịch sử để điều tra và rollback.

Không tự động overwrite mọi drift mà chưa đánh giá. Nếu attacker kiểm soát source of truth hoặc pipeline, reconcile mù quáng có thể tiếp tục áp dụng cấu hình độc hại.

## 29. Detection engineering cho control plane path

Detection nên tập trung vào hành vi mở rộng quyền hoặc thay đổi trust:

- User thường tạo role admin hoặc thay đổi IAM policy.
- Workload tạo credential hoặc assume role không thuộc nhiệm vụ.
- Pipeline từ branch không được bảo vệ nhận production identity.
- External principal được thêm vào trust policy.
- Controller hoặc service account nhận quyền cluster-wide.
- Management API được gọi từ runner/workload không mong đợi.
- Audit log bị tắt hoặc đổi destination.
- DNS/route/firewall thay đổi ngoài change window.
- Secret/key policy hoặc signing key thay đổi bất thường.

Detection cần baseline theo principal, environment và lịch triển khai. Tránh chỉ cảnh báo theo tên role; cần kết hợp actor, action, scope, source và change record.

## 30. Attack path review và threat modeling

Một buổi review có thể thực hiện theo trình tự:

1. Chọn mục tiêu cần bảo vệ, ví dụ production cluster hoặc signing key.
2. Xác định control plane và data plane quản lý mục tiêu.
3. Liệt kê entry point, principal và external trust.
4. Lập node/edge graph từ entry point tới mục tiêu.
5. Ghi permission, scope, condition và evidence cho từng edge.
6. Xác định các đường có thể nâng quyền, chuyển tenant hoặc tạo persistence.
7. Đánh giá blast radius, khả năng phát hiện và khả năng thu hồi.
8. Chọn control cắt đường hoặc giảm quyền ở nhiều bước.
9. Gán owner, deadline và evidence cho remediation.
10. Kiểm thử lại trong sandbox hoặc scope được phê duyệt.

Review nên bao gồm platform, IAM, security, application, cloud, CI/CD và owner dữ liệu. Một nhóm đơn lẻ thường không nhìn thấy toàn bộ chuỗi delegation.

## 31. Kiểm thử control plane path có phạm vi

Kiểm thử phải xác định rõ account, tenant, cluster, repository, principal, API và hành động được phép. Ưu tiên read-only inspection, policy simulation và sandbox.

Kế hoạch nên ghi:

- Mục tiêu và trust domain trong scope.
- Entry principal và target resource.
- Các edge cần xác minh.
- Permission hoặc policy được kiểm tra.
- Read-only hay thay đổi trong sandbox.
- Không tạo admin assignment, credential hoặc persistence trên production.
- Không tắt audit, policy gate hoặc security control.
- Giới hạn request, thời gian và tác động.
- Điều kiện dừng, owner, rollback và contact.
- Evidence lưu policy/config metadata, không lưu secret.

Các bước xác minh an toàn:

1. Thu thập role, group, federation, pipeline và management API configuration trong scope.
2. Tính effective access và delegated permission.
3. Dùng policy simulator hoặc canary principal để kiểm tra allow/deny.
4. Xác minh protected branch, runner trust và deployment approval.
5. Kiểm tra scope của service account/controller và secret access.
6. Kiểm tra đường network tới management endpoint và metadata service.
7. Xác minh audit ghi actor, action, resource và result.
8. Thử control cắt đường trong sandbox, rồi xác nhận target không còn reachable theo path đó.
9. Sau khắc phục, lặp lại kiểm tra và cập nhật graph.

Không thực hiện privilege escalation thực tế trên tenant/cluster production ngoài phê duyệt. Dùng test identity, dry-run và môi trường cô lập.

## 32. Ứng phó khi control plane bị compromise

Khi phát hiện principal hoặc automation bị chiếm, cần xác định phạm vi quyền đã có và mọi thay đổi được thực hiện qua control plane.

Quy trình:

1. Xác định principal, session/token, entry point và thời điểm compromise.
2. Bảo toàn IAM, management API, CI/CD, network và audit logs.
3. Revoke session, token, key hoặc federation trust bị ảnh hưởng.
4. Disable hoặc cô lập runner, integration, controller hoặc principal bị chiếm.
5. Xác định role/policy/group/resource/route/secret nào đã thay đổi.
6. Tìm persistence như user, key, OAuth app, workflow, connector hoặc DNS record mới.
7. Xác định workload và dữ liệu bị truy cập hoặc triển khai code.
8. Khôi phục policy/config từ nguồn đã xác minh và review độc lập.
9. Rotate credential/key và xác minh mọi consumer đã chuyển.
10. Kiểm tra audit integrity và khả năng attacker đã tắt detection.
11. Kiểm tra downstream resource và session đã được phát hành.
12. Cập nhật graph, detection, policy và access review.

Không chỉ reset mật khẩu của principal ban đầu. Attacker có thể đã tạo identity mới, thay trust policy hoặc để lại pipeline/controller tiếp tục cấp quyền.

## 33. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên theo khả năng đi từ entry point tới control plane quan trọng, quyền đạt được, số resource bị ảnh hưởng và độ độc lập của các kiểm soát trên đường.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Initial access | Entry point có public, phơi nhiễm hoặc dễ bị chiếm không? |
| Identity | Principal và token có ràng buộc đúng trust domain không? |
| Privilege | Có thể tạo role, credential hoặc policy mới không? |
| Scope | Quyền ở resource, project, account hay organization level? |
| Delegation | Có thể assume/impersonate principal khác không? |
| Automation | Pipeline/controller có quyền vượt nhiệm vụ không? |
| Persistence | Có thể tạo identity, key, workflow hoặc trust mới không? |
| Impact | Có thể thay workload, network, key, audit hoặc dữ liệu không? |
| Detection | Thay đổi có được ghi và cảnh báo không? |
| Recovery | Có thể revoke, rollback và xác minh trạng thái không? |

Các đường cần ưu tiên cao:

- Developer hoặc CI runner có thể đạt production deploy identity mà thiếu approval độc lập.
- Principal có quyền sửa trust/federation và gán role ở scope rộng.
- Workload có thể đọc secret rồi assume identity mạnh hơn.
- Kubernetes workload có đường tới node/cloud identity hoặc cluster-admin.
- Connector có thể copy dữ liệu sang tenant/account ngoài dự kiến.
- Control plane admin có thể tắt audit hoặc thay log destination.
- Vendor/external principal có quyền quản trị không có expiry.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Số control plane principal có quyền admin active | Đo privileged footprint |
| Tỷ lệ management access dùng MFA/JIT | Đo kiểm soát truy cập |
| Số principal có thể gán role hoặc sửa trust | Theo dõi quyền nâng cấp |
| Tỷ lệ pipeline có federation condition và approval | Đo CI trust |
| Số path tới production không có control độc lập | Đo exposure |
| Tỷ lệ control plane change có actor/ticket/audit | Đo traceability |
| Số drift hoặc change ngoài workflow | Phát hiện tampering |
| Thời gian revoke identity và restore policy | Đo containment |
| Số external delegation quá hạn | Theo dõi trust lifecycle |
| Tỷ lệ graph edge có evidence và owner | Đo chất lượng attack path inventory |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không chỉ đếm số admin; cần biết principal nào có thể trở thành admin qua đường gián tiếp.

## 34. Ví dụ thực hành: từ pipeline tới production cluster

Một nhóm phát triển dùng repository để build container và triển khai lên Kubernetes production. Pipeline được cấu hình để lấy cloud token thông qua OIDC federation. Token cho phép assume role triển khai; role này có quyền cập nhật deployment và sửa một số resource cluster. Runner có thể chạy workflow từ pull request.

Review phát hiện workflow từ nhánh không được bảo vệ có thể được thực thi trên runner có quyền production. Federation condition chỉ kiểm tra repository, không kiểm tra branch hoặc workflow. Deployment role cũng có quyền đọc Secret trong namespace ứng dụng.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Pull request chạy trên runner tin cậy | Code không tin cậy có thể lấy token | Tách runner và workflow untrusted |
| Federation chỉ giới hạn repository | Workflow/branch ngoài ý muốn có thể assume role | Ràng buộc subject, branch, workflow và audience |
| Deployment role đọc Secret | Pipeline compromise có thể lấy credential runtime | Tách deploy permission khỏi secret read |
| Role sửa workload production | Có thể triển khai image hoặc command độc hại | Protected environment và approval độc lập |
| Audit chỉ lưu ở cùng account | Admin bị chiếm có thể làm mất evidence | Gửi log tới hệ thống độc lập |

Nhóm tách CI test khỏi deploy workflow, giới hạn federation theo protected branch và workflow cụ thể, chuyển deployment sang role chỉ cập nhật resource cần thiết, loại bỏ quyền đọc Secret và yêu cầu approval production. Audit được gửi tới hệ thống độc lập. Kiểm thử sandbox xác nhận workflow từ branch không tin cậy không lấy được production token và deploy identity không thể đọc Secret.

Ví dụ cho thấy control plane path có thể đi từ source code tới workload identity, rồi tới cluster resource. Cắt một hoặc nhiều edge bằng trust condition, permission separation và approval làm giảm đáng kể khả năng leo thang.

## 35. Sai lầm thường gặp

- **Chỉ bảo vệ data plane:** bỏ qua IAM, CI/CD, policy và management API.
- **Coi control plane nội bộ là trusted:** management endpoint vẫn cần identity và authorization.
- **Chỉ xem role hiện tại:** bỏ sót quyền tạo role, group hoặc trust mới.
- **Không tính quyền gián tiếp:** bỏ sót nested group, federation và delegated admin.
- **Dùng chung automation identity:** một runner hoặc controller có thể tác động nhiều domain.
- **Để pipeline tự phê duyệt thay đổi:** thiếu separation of duties.
- **Cấp quyền cluster/account-wide cho controller:** blast radius vượt nhiệm vụ.
- **Không kiểm soát source of truth:** attacker có thể sửa IaC rồi reconcile lại.
- **Chỉ audit login:** bỏ sót policy, route, role, workflow và key changes.
- **Không xem DLQ/connector/replay:** bỏ sót đường data copy và control path phụ.
- **Coi MFA là đủ:** session/token đã bị chiếm vẫn có thể dùng trong phạm vi quyền.
- **Không inventory external trust:** vendor và SaaS integration có thể giữ quyền lâu dài.
- **Khôi phục bằng rollback mù:** có thể áp lại cấu hình độc hại từ source bị compromise.

## 36. Checklist quản lý control plane path

- [ ] Đã phân biệt control plane và data plane theo chức năng thực tế.
- [ ] Đã kiểm kê principal, IdP, IAM, management API, automation và target resource.
- [ ] Mỗi node/edge có owner, scope, condition và evidence.
- [ ] Entry point và initial access assumptions được ghi rõ.
- [ ] Trust boundary giữa user, cloud, cluster, CI/CD, SaaS và vendor được xác định.
- [ ] Effective permission bao gồm group, inheritance, federation và delegation.
- [ ] Quyền tạo role, credential, trust và policy được giới hạn.
- [ ] Runtime, deployment và IAM administration identity được tách.
- [ ] CI/CD runner, repository, artifact và deployment trust được kiểm soát.
- [ ] Kubernetes controller, service account, RBAC và admission policy được review.
- [ ] Secret manager, KMS và CA policy có separation of duties.
- [ ] Network, DNS, route, firewall và management endpoint có owner/approval.
- [ ] External delegation và SaaS integration có scope, expiry và review.
- [ ] Policy engine có kiểm soát bypass, exception và fail behavior.
- [ ] Privileged management access dùng MFA/JIT và break-glass có audit.
- [ ] Control plane change được ghi actor, action, resource, ticket và result.
- [ ] Audit log được bảo vệ khỏi principal đang quản trị.
- [ ] Configuration drift và change ngoài workflow được phát hiện.
- [ ] Attack path graph phân biệt confirmed, inferred và unknown edge.
- [ ] Blast radius và khả năng persistence được đánh giá.
- [ ] Kiểm thử dùng sandbox/canary và không leo thang quyền production ngoài scope.
- [ ] Incident response bao gồm revoke identity, tìm persistence và khôi phục control plane.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Control plane path mô tả cách một principal hoặc hệ thống tự động có thể đi qua các quan hệ identity, permission, API và cấu hình để thay đổi tài nguyên quan trọng. Khi tổ chức lập graph có evidence, giới hạn delegation, tách quyền quản trị, bảo vệ pipeline và management endpoint, giám sát thay đổi và kiểm tra persistence, các đường từ initial access tới quyền điều khiển production trở nên khó thực hiện hơn và dễ phát hiện, thu hồi hơn.
