# Đánh giá quyền truy cập, cô lập nhóm và tích hợp hệ thống danh tính

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, nền tảng điều phối không chỉ cần chạy container và tự phục hồi workload. Nền tảng còn phải xác định đúng ai được đăng nhập, họ được phép thao tác gì, nhóm nào được quản lý tài nguyên nào và workload dùng danh tính nào khi gọi API hoặc dịch vụ bên ngoài.

Khi lựa chọn nền tảng Kubernetes, cần đánh giá đồng thời tích hợp hệ thống danh tính, phân quyền, cô lập tenant, quản lý vòng đời tài khoản, audit và khả năng vận hành nhiều cluster. Một nền tảng có nhiều tính năng RBAC nhưng không đồng bộ được nhóm từ Identity Provider (IdP), không thu hồi quyền kịp thời hoặc không tạo được ranh giới giữa các nhóm vẫn có thể gây rủi ro vận hành.

## 1. Ba câu hỏi bảo mật cần giải quyết

Mô hình truy cập phải trả lời ba câu hỏi:

1. **Authentication — Ai đang truy cập?** Xác minh danh tính người dùng, workload hoặc hệ thống tự động.
2. **Authorization — Danh tính đó được làm gì?** Kiểm tra quyền đọc, tạo, cập nhật, xóa hoặc thực hiện hành động trên tài nguyên.
3. **Admission — Yêu cầu có phù hợp chính sách không?** Kiểm tra hoặc biến đổi object trước khi API server lưu object, ví dụ chặn privileged Pod hoặc bắt buộc metadata.

Ba lớp có chức năng khác nhau. Đăng nhập thành công không đồng nghĩa có quyền deploy; có quyền tạo Deployment không đồng nghĩa manifest được phép dùng hostPath; một Pod được admission chấp nhận cũng không có nghĩa nó được phép truy cập mọi dịch vụ mạng.

## 2. Luồng xác thực và phân quyền trong Kubernetes

Khi người dùng gửi request tới Kubernetes API:

1. Client kết nối tới API endpoint và gửi credential.
2. API server xác thực credential để xác định username, UID và group.
3. Authorization kiểm tra quyền của danh tính đối với verb, API group, resource, namespace và resource name.
4. Nếu request tạo hoặc cập nhật object, admission controllers/webhooks kiểm tra chính sách.
5. API server thực hiện thao tác và ghi trạng thái vào storage nếu request hợp lệ.
6. Audit policy có thể ghi lại request và kết quả theo cấu hình.

~~~~mermaid
flowchart TD
    A[User hoặc workload] --> B[Credential]
    B --> C[Authentication]
    C -->|Danh tính hợp lệ| D[Authorization: RBAC]
    C -->|Không hợp lệ| X[Từ chối]
    D -->|Không có quyền| X
    D -->|Được phép| E[Admission policy]
    E -->|Vi phạm policy| X
    E -->|Hợp lệ| F[API server lưu object]
    F --> G[Audit và controller reconcile]
~~~~

Authentication trả về danh tính; RBAC quyết định quyền; admission đánh giá nội dung object. Không nên dùng một lớp thay cho lớp khác.

## 3. Các loại danh tính cần quản lý

Trong một cluster thường có ít nhất ba nhóm danh tính:

| Danh tính | Ví dụ | Cách quản lý phù hợp |
|---|---|---|
| Human identity | Developer, SRE, security operator | IdP tập trung, MFA, nhóm tổ chức và quyền ngắn hạn |
| Workload identity | Pod, controller, operator | Kubernetes ServiceAccount và token ngắn hạn |
| Machine/integration identity | CI/CD runner, automation, monitoring system | OIDC federation, ServiceAccount hoặc credential riêng có rotation |

Không dùng tài khoản cá nhân cho workload hoặc dùng chung một kubeconfig admin cho cả nhóm. Human identity cần gắn với nhân sự và quy trình joiner/mover/leaver; workload identity cần gắn với service và quyền tối thiểu; machine identity cần có owner, phạm vi và lịch xoay vòng.

## 4. Kubernetes không tự quản lý tài khoản người dùng

Kubernetes API không có object User hoặc Group thông thường để tạo tài khoản người dùng như tạo Pod hay Namespace. API server nhận username và group từ authenticator được cấu hình, sau đó RBAC dùng các giá trị này trong RoleBinding hoặc ClusterRoleBinding.

Các subject thường gặp trong RBAC:

- User: một danh tính người dùng do authenticator cung cấp.
- Group: nhóm do IdP hoặc authenticator cung cấp.
- ServiceAccount: danh tính dành cho workload trong một namespace.

Vì vậy, danh sách nhân sự, MFA, khóa tài khoản và membership nên được quản lý ở IdP hoặc hệ thống IAM trung tâm. Không tạo một kubeconfig riêng rồi phân phát lâu dài cho từng nhân viên như quy trình cấp tài khoản chính.

## 5. Giao thức và cơ chế tích hợp danh tính

| Cơ chế | Công dụng | Điểm cần đánh giá |
|---|---|---|
| OpenID Connect (OIDC) | Đưa danh tính và claim từ IdP tới API server | Issuer, audience, username/group claims, token expiry và JWKS rotation |
| SAML 2.0 | SSO doanh nghiệp, thường dùng qua portal hoặc identity broker | Kubernetes API server không dùng SAML trực tiếp như authenticator mặc định; thường cần broker chuyển sang OIDC hoặc webhook |
| LDAP/Active Directory | Directory và group nguồn của tổ chức | Thường tích hợp qua IdP, broker hoặc authentication webhook/proxy |
| X.509 client certificate | Chứng thư client để xác thực | Phân phối, thu hồi, rotation và mapping subject/group |
| Authentication webhook | Gọi dịch vụ ngoài để xác minh credential | Availability, timeout, cache, bảo mật kết nối và failure behavior |
| Cloud IAM integration | Dùng danh tính IAM của nhà cung cấp cloud để truy cập cluster | Group mapping, token flow, audit và khả năng di chuyển giữa nền tảng |

OIDC thường là lựa chọn phù hợp cho human access vì nhiều IdP doanh nghiệp hỗ trợ sẵn. Nếu tổ chức dùng SAML hoặc LDAP, có thể đặt identity broker/SSO gateway chuyển danh tính sang OIDC hoặc tích hợp qua webhook được kiểm soát. Cần kiểm tra đúng khả năng của bản Kubernetes hoặc dịch vụ managed đang chọn.

## 6. Tích hợp OIDC cho người dùng

Với OIDC, IdP phát hành ID token có issuer, audience, subject và các claim. Client thường dùng một exec credential plugin để thực hiện đăng nhập và lấy token; kubeconfig gọi plugin đó khi cần credential.

API server được cấu hình để tin cậy issuer, kiểm tra audience và đọc claim username/group. Các tham số phổ biến ở cluster tự quản lý có thể gồm:

~~~~text
--oidc-issuer-url=https://id.example.com/
--oidc-client-id=kubernetes-prod
--oidc-username-claim=preferred_username
--oidc-groups-claim=groups
~~~~

Đây là ví dụ khái niệm, không phải lệnh triển khai hoàn chỉnh. Tên issuer, client ID, claim, CA và prefix cần khớp cấu hình IdP cũng như cách cài đặt API server. Managed Kubernetes có thể cung cấp quy trình IAM riêng và không cho sửa trực tiếp các cờ API server.

Các điểm cần kiểm tra:

- Issuer URL dùng HTTPS và trùng với claim iss trong token.
- Audience của token đúng với client ID mà API server tin cậy.
- Username claim ổn định, duy nhất và không phụ thuộc tên hiển thị có thể đổi.
- Group claim chứa đúng nhóm được phép ánh xạ vào RBAC.
- Token có thời hạn ngắn và client có thể refresh theo chính sách IdP.
- JWKS/key rotation hoạt động và API server lấy được public key mới.
- Đồng hồ hệ thống được đồng bộ để tránh token bị coi là chưa hợp lệ hoặc hết hạn.

Không dùng email hoặc display name có thể thay đổi làm định danh duy nhất nếu tổ chức có immutable subject/employee ID phù hợp hơn. Không ghi ID token, refresh token hoặc client secret vào Git.

## 7. SAML và LDAP thường cần lớp trung gian

Nhiều tổ chức dùng SAML cho SSO và LDAP/Active Directory làm directory. Kubernetes API server không xử lý trực tiếp mọi luồng SAML/LDAP như một ứng dụng web SSO thông thường.

Mô hình phổ biến:

1. Người dùng đăng nhập qua IdP doanh nghiệp bằng SAML/OIDC.
2. Identity broker hoặc portal xác minh session và MFA.
3. Broker phát hành OIDC token phù hợp cho Kubernetes hoặc cung cấp credential plugin.
4. API server xác minh token và ánh xạ username/group claims.
5. RBAC áp dụng quyền theo group.

Một mô hình khác dùng authentication proxy/webhook. Khi lựa chọn, cần kiểm tra broker có hỗ trợ logout, token expiry, group claim, key rotation, high availability và audit hay không. Proxy không được trở thành một điểm lỗi đơn hoặc một thành phần có quyền impersonate tùy ý mà không kiểm soát.

## 8. Group claim và quy ước nhóm trong IdP

Nên quản lý quyền theo group thay vì bind trực tiếp từng cá nhân. Ví dụ:

| Group IdP | Phạm vi đề xuất | Quyền |
|---|---|---|
| platform-viewers | Cluster hoặc nhiều namespace | Xem trạng thái theo phạm vi được duyệt |
| team-payments-developers | payments-dev | Xem log và deploy workload dev |
| team-payments-prod-readonly | payments-prod | Quan sát workload production |
| team-payments-oncall | payments-prod | Quyền xử lý sự cố có giới hạn |
| platform-operators | Cluster | Vận hành node và thành phần nền tảng theo vai trò |
| security-auditors | Cluster | Đọc audit và cấu hình bảo mật được phép |
| breakglass-admins | Cluster | Quyền khẩn cấp, kích hoạt có kiểm soát |

Tên nhóm là ví dụ. Quy ước thực tế cần ổn định, có owner và tránh nhập nhằng giữa nhóm developer, operator và administrator.

API server chỉ nhận những group có trong token hoặc do authenticator cung cấp. Nếu token không chứa group claim, group bị cắt do giới hạn token hoặc tên group khác chữ hoa/thường, RoleBinding có thể không khớp. Kiểm tra danh tính thực tế mà API server nhìn thấy trước khi sửa RBAC.

## 9. RBAC: Role và RoleBinding

RBAC là cơ chế authorization tích hợp của Kubernetes. Một rule xác định:

- apiGroups: nhóm API chứa resource.
- resources: loại tài nguyên, ví dụ pods hoặc deployments.
- verbs: hành động, ví dụ get, list, watch, create, update, patch, delete.
- resourceNames: giới hạn theo tên object trong một số trường hợp.

Role có phạm vi trong một namespace. RoleBinding gắn Role hoặc ClusterRole vào User, Group hoặc ServiceAccount trong namespace của RoleBinding.

Ví dụ Role chỉ cho phép nhóm quan sát xem Deployment, Pod, Service và log trong namespace payments-dev:

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-observer
  namespace: payments-dev
rules:
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods", "services", "events", "pods/log"]
    verbs: ["get", "list", "watch"]
~~~~

Gắn Role cho group do IdP cung cấp:

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payments-dev-observers
  namespace: payments-dev
subjects:
  - kind: Group
    name: team-payments-developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: workload-observer
  apiGroup: rbac.authorization.k8s.io
~~~~

Khi nhân viên được thêm hoặc xóa khỏi group ở IdP, quyền RBAC tương ứng thay đổi theo token mới và cơ chế refresh/expiry. Cần kiểm tra thời gian thu hồi thực tế; không giả định mọi token hiện hữu mất hiệu lực ngay khi group membership thay đổi.

## 10. ClusterRole và phạm vi quyền

ClusterRole có thể mô tả quyền cho resource cluster-scoped hoặc quyền có thể dùng trong nhiều namespace. Cách bind quyết định phạm vi:

| Binding | Subject được cấp quyền | Phạm vi |
|---|---|---|
| RoleBinding tham chiếu Role | User, Group hoặc ServiceAccount | Một namespace |
| RoleBinding tham chiếu ClusterRole | User, Group hoặc ServiceAccount | Namespace chứa RoleBinding |
| ClusterRoleBinding tham chiếu ClusterRole | User, Group hoặc ServiceAccount | Toàn cluster |

Một ClusterRole chỉ có quyền đọc Pod vẫn có thể được bind qua RoleBinding trong từng namespace để tái sử dụng rule mà không cấp quyền toàn cluster.

Không dùng ClusterRoleBinding cho nhóm developer chỉ vì thuận tiện. Quyền xem Node, Namespace, PersistentVolume hoặc tài nguyên cluster-scoped cần được cấp có chủ đích.

## 11. RBAC là additive và không có luật deny

Kubernetes RBAC cộng dồn các quyền được cấp qua mọi RoleBinding và ClusterRoleBinding. RBAC không có rule deny để một Role phủ định quyền được cấp bởi Role khác.

Do đó:

- Một user thuộc nhiều group sẽ nhận hợp các quyền của các group.
- Gỡ một RoleBinding không thu hồi quyền nếu binding khác vẫn cấp cùng quyền.
- Group admin quá rộng có thể làm vô hiệu mô hình least privilege.
- Cần kiểm tra cả direct user binding, group binding và ServiceAccount binding.

Không chỉ xem một Role rồi kết luận user có quyền gì. Hãy đánh giá toàn bộ binding và group membership của danh tính.

## 12. Những quyền RBAC có thể tạo rủi ro leo thang

Một số quyền cần review kỹ:

- create pods, deployments, jobs hoặc workloads: có thể cho phép chạy container với ServiceAccount hoặc mount Secret trong namespace.
- get/list secrets: có thể lộ credential và certificate.
- create/update serviceaccounts hoặc create token: có thể tạo hoặc lấy token của workload identity khác.
- create/update rolebindings: có thể tự gắn quyền cao hơn nếu có quyền phù hợp.
- escalate: có thể tạo/cập nhật role với quyền vượt quá quyền hiện tại.
- bind: có thể gắn Role/ClusterRole mà caller không có quyền tương ứng.
- impersonate: có thể giả lập user, group hoặc ServiceAccount khác.
- update nodes hoặc certificate signing requests: có thể ảnh hưởng trust và node identity.

Đặc biệt, người có quyền tạo Pod trong namespace có thể gián tiếp đọc Secret mà Pod được phép mount, dù họ không có quyền get Secret trực tiếp. Vì vậy, RBAC phải xét cả khả năng tạo workload và ServiceAccount, không chỉ quyền đọc API object.

## 13. Tách quyền quan sát, triển khai và quản trị

Một mô hình quyền thực tế có thể chia:

| Vai trò | Công việc | Phạm vi quyền thường gặp |
|---|---|---|
| Viewer | Xem trạng thái, event và log | get/list/watch với tài nguyên được phép |
| Developer | Triển khai ứng dụng trong namespace dev | Thay đổi workload và cấu hình được giao |
| Release operator | Thực hiện release/rollback production | Quyền cập nhật workload theo quy trình |
| On-call | Xử lý incident | Scale, rollback, xem log và thao tác giới hạn |
| Namespace owner | Quản lý tài nguyên và thành viên trong phạm vi namespace | Quyền quản trị namespace có kiểm soát |
| Platform operator | Quản lý node, network, storage và policy | Quyền cluster-scoped theo chức năng |
| Security auditor | Kiểm tra cấu hình và audit | Quyền đọc cần thiết, không sửa workload |
| Break-glass administrator | Khôi phục khi quyền thường ngày không đủ | Quyền cao có thời hạn và audit |

Không mặc định cấp quyền admin cho mọi người trong team. Dùng group riêng cho production và dev; quyền cao cần approval, thời hạn và bằng chứng audit.

## 14. Namespace là một lớp cô lập, không phải ranh giới tuyệt đối

Namespace tách nhóm object trong Kubernetes API và hỗ trợ RoleBinding, ResourceQuota, LimitRange, NetworkPolicy cùng Pod Security Admission. Tuy nhiên, các Pod ở hai namespace vẫn có thể chạy trên cùng node và chia sẻ kernel.

Mức cô lập cần chọn theo loại workload:

| Mức | Cách triển khai | Phù hợp |
|---|---|---|
| Logical isolation | Namespace, RBAC, quota, labels | Team nội bộ có mức tin cậy tương đương |
| Policy/network isolation | Namespace kết hợp PSA, NetworkPolicy, admission policy và Secret boundaries | Team cần giới hạn giao tiếp và cấu hình |
| Node isolation | Node pool riêng, taint/toleration, affinity và node hardening | Workload có yêu cầu tài nguyên hoặc độ tin cậy khác biệt |
| Runtime isolation | Sandbox runtime như gVisor/Kata nếu nền tảng hỗ trợ | Workload chạy mã ít tin cậy |
| Cluster isolation | Cluster hoặc control plane riêng | Tenant có yêu cầu tuân thủ, dữ liệu hoặc rủi ro tách biệt cao |

Không chọn cluster riêng cho mọi nhóm nếu chi phí và vận hành không phù hợp; cũng không coi namespace là đủ cho tenant không tin cậy. Đánh giá theo threat model, dữ liệu, compliance, mức ảnh hưởng khi compromise và năng lực vận hành.

## 15. Cô lập network giữa các nhóm

NetworkPolicy giới hạn ingress/egress giữa Pod và Namespace khi CNI hỗ trợ. Một mô hình thường dùng là default deny cho namespace nhạy cảm, sau đó mở đúng luồng cần thiết:

~~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: payments-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~~

Sau đó tạo allow policy cho gateway, DNS, database và dịch vụ phụ thuộc. NetworkPolicy không thay thế authentication, authorization hoặc TLS; nó chỉ giới hạn đường đi mạng. Cần kiểm tra CNI thực thi policy, đặc biệt khi dùng nhiều cluster hoặc overlay network.

## 16. Cô lập Pod và node

Để giảm nguy cơ một workload ảnh hưởng node hoặc tenant khác:

- Áp dụng Pod Security Admission theo mức phù hợp, thường hướng tới Restricted cho ứng dụng thông thường.
- Chạy container non-root, drop capabilities và dùng seccomp profile phù hợp.
- Chặn privileged, hostPath rộng, hostNetwork và hostPID nếu không có ngoại lệ được duyệt.
- Dùng node pool riêng cho workload nhạy cảm; kiểm soát ai được sửa node label và toleration.
- Dùng RuntimeClass sandbox khi workload không tin cậy cần thêm lớp cô lập.
- Giới hạn DaemonSet đặc quyền và quyền truy cập socket container runtime.

Taint/toleration chỉ điều khiển scheduling; người có quyền sửa Pod có thể thêm toleration nếu admission không chặn. Vì vậy cần bảo vệ cả Pod spec, node labels và policy.

## 17. Cô lập Secret và dữ liệu

Secret trong namespace không tự được mã hóa theo mọi cấu hình cluster và không tự ngăn người có quyền tạo Pod đọc Secret. Cần kết hợp:

- RBAC hạn chế get/list/watch Secret.
- Admission policy giới hạn ServiceAccount và Secret reference nếu cần.
- Mount đúng Secret vào đúng container.
- Encryption at rest và key management.
- External Secret Manager khi phù hợp.
- NetworkPolicy giới hạn đường tới database và service nhạy cảm.
- Audit việc đọc Secret và thay đổi RoleBinding.

Nếu nhiều team dùng chung database, cấp credential riêng theo service và quyền database tối thiểu. Tránh một Secret dùng chung cho nhiều namespace vì khó thu hồi theo từng team.

## 18. Workload identity với ServiceAccount

ServiceAccount là danh tính của workload khi gọi Kubernetes API. Mỗi ứng dụng nên dùng ServiceAccount riêng thay vì mặc định dùng chung quyền của default ServiceAccount.

Ví dụ tạo ServiceAccount và tắt tự động mount token khi workload không cần Kubernetes API:

~~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payments-api
  namespace: payments-prod
automountServiceAccountToken: false
~~~~

Nếu workload cần gọi Kubernetes API, tạo Role/RoleBinding chỉ cấp quyền cần thiết và mount token theo nhu cầu. Kubernetes hỗ trợ projected, time-bound ServiceAccount token; token nên có audience phù hợp và được cấp theo cơ chế hiện đại thay cho token dài hạn không cần thiết.

## 19. Workload identity tới dịch vụ cloud

Ứng dụng trong Pod có thể cần truy cập object storage, secret manager, queue hoặc database cloud. Cách an toàn là dùng workload identity federation nếu cloud provider và cluster hỗ trợ:

1. Pod chạy dưới ServiceAccount riêng.
2. Kubernetes cấp projected token có issuer và audience xác định.
3. Cloud IAM tin cậy issuer và subject/claim được cấu hình.
4. Workload đổi token lấy credential ngắn hạn cho đúng cloud role.
5. Quyền cloud role chỉ cho phép thao tác cần thiết.

Các nền tảng managed có thể cung cấp cơ chế tích hợp riêng, ví dụ ánh xạ ServiceAccount với IAM role hoặc workload identity pool. Cần đánh giá cách cấu hình trust, token audience, rotation, audit và mức phụ thuộc vào nhà cung cấp.

Không nhúng access key dài hạn vào image, ConfigMap hoặc environment variable nếu có thể dùng federation. Nếu buộc phải dùng credential tĩnh, phải có owner, secret manager, rotation, giới hạn quyền và quy trình thu hồi.

## 20. Vòng đời danh tính: Joiner, Mover, Leaver

Tích hợp IdP chỉ có giá trị khi quyền theo kịp thay đổi nhân sự:

| Sự kiện | Hành động danh tính | Hành động Kubernetes |
|---|---|---|
| Joiner | Tạo tài khoản, MFA, thêm group theo vai trò | Group được ánh xạ tới RoleBinding phù hợp |
| Mover | Thay đổi team, môi trường hoặc trách nhiệm | Gỡ group cũ, thêm group mới và review quyền tồn dư |
| Leaver | Disable tài khoản, thu hồi session và credential | Gỡ membership, thu hồi quyền tạm, xử lý token/certificate theo chính sách |
| Contractor hết hạn | Tự động hết hiệu lực hợp đồng | Thu hồi group và access theo ngày kết thúc |
| Break-glass | Kích hoạt quyền khẩn cấp có approval | Cấp quyền tạm, ghi audit và tự động hết hạn |

Không dựa vào thao tác thủ công của quản trị cluster để cập nhật từng RoleBinding khi nhân sự thay đổi. Dùng group trung tâm và quy trình đồng bộ; định kỳ phát hiện binding tới user/group không còn tồn tại.

## 21. Thời gian thu hồi quyền và token expiry

Thu hồi group membership không nhất thiết làm token đang phát hành mất hiệu lực ngay. Thời gian thực tế phụ thuộc:

- Thời hạn ID token/access token.
- Cách client refresh token.
- Cách API server kiểm tra chữ ký và thời hạn token.
- Cơ chế cache của authenticator hoặc webhook.
- Session revocation ở IdP và khả năng client tiếp tục dùng credential đã có.

Đối với quyền nhạy cảm, chọn token lifetime phù hợp, có quy trình disable account và revoke session ở IdP, thu hồi certificate nếu dùng X.509, và audit hoạt động sau thời điểm leaver. Kiểm thử thời gian từ lúc disable user tới lúc API từ chối request cuối cùng.

## 22. MFA, conditional access và bảo vệ phiên đăng nhập

MFA và conditional access thường được thực thi ở IdP, không phải RBAC. Nền tảng nên tích hợp được với chính sách IdP để áp dụng:

- MFA cho truy cập cluster production và quyền quản trị.
- Thiết bị hoặc network posture theo chính sách tổ chức.
- Step-up authentication khi kích hoạt break-glass.
- Session lifetime và refresh policy.
- Risk-based access và cảnh báo đăng nhập bất thường.
- Quy trình thu hồi session khi tài khoản bị khóa.

Không xem MFA là biện pháp thay thế least-privilege RBAC. Người dùng đã xác thực mạnh vẫn chỉ nên có quyền đúng vai trò.

## 23. Audit và truy vết hành động

Audit log ghi nhận ai gửi request, tới API nào, dùng verb gì, trên resource nào và kết quả ra sao theo audit policy. Cần có:

- Username, UID, group và source IP.
- Verb, API group, resource, namespace và object name.
- Timestamp và response status.
- User agent hoặc thông tin client nếu được ghi nhận.
- Request/response body ở mức phù hợp với chính sách dữ liệu.
- Correlation với IdP sign-in log và hệ thống ticket/change.

Không ghi toàn bộ request/response body một cách không chọn lọc nếu chúng có thể chứa Secret hoặc dữ liệu cá nhân. Chọn audit level phù hợp, bảo vệ log khỏi sửa/xóa, đồng bộ thời gian và lưu giữ theo yêu cầu compliance.

Audit cần trả lời được: ai đã tạo RoleBinding, ai thay đổi Pod Security label, ai đọc Secret, ai tạo Pod với ServiceAccount đặc quyền và ai thực hiện thao tác break-glass.

## 24. Break-glass access

Break-glass là quyền khẩn cấp khi quyền thông thường không đủ để khôi phục dịch vụ. Cần thiết kế trước:

- Danh tính riêng và được bảo vệ bằng MFA mạnh.
- Credential lưu trong vault hoặc cơ chế emergency access.
- Approval theo incident severity và người có thẩm quyền.
- Thời hạn ngắn, tự hết hạn hoặc tự thu hồi.
- Audit đầy đủ và cảnh báo khi kích hoạt.
- Runbook ghi rõ thao tác được phép và cách rollback.
- Review sau sự cố và xoay vòng credential nếu cần.

Không dùng tài khoản admin dùng chung cho vận hành hằng ngày. Không để break-glass group luôn được bind cluster-admin mà không có cơ chế kiểm soát activation.

## 25. Tích hợp danh tính trong môi trường nhiều cluster

Khi có nhiều cluster dev, staging, production hoặc cluster theo region, cần một mô hình thống nhất:

- Dùng một IdP hoặc trust federation nhất quán.
- Chuẩn hóa group names và mapping roles.
- Dùng GitOps hoặc policy controller để phân phối RBAC baseline.
- Giới hạn cluster-admin theo cluster và vai trò.
- Đồng bộ audit log về hệ thống tập trung.
- Tách quyền production khỏi dev/test.
- Theo dõi group và RoleBinding không còn owner.

Central identity không có nghĩa mọi cluster phải cấp cùng quyền. Cùng một group có thể được bind read-only ở cluster production và deploy quyền cao hơn ở dev. Mapping cần rõ ràng và có review.

## 26. So sánh các kiểu nền tảng khi lựa chọn

| Tiêu chí | Kubernetes tự quản lý | Managed Kubernetes | Nền tảng Kubernetes enterprise |
|---|---|---|---|
| Tích hợp IdP | Tự cấu hình OIDC/webhook/certificate | Thường có IAM integration của nhà cung cấp | Có thể có portal, broker và directory integration |
| RBAC | Toàn quyền thiết kế nhưng phải tự vận hành | Kubernetes RBAC cộng lớp IAM của provider | Có thể thêm project/tenant role ở lớp quản trị |
| Vòng đời user/group | Tự xây quy trình và đồng bộ | Phụ thuộc IAM và dịch vụ cluster | Có thể hỗ trợ centralized access workflow |
| Multi-tenancy | Tự ghép namespace, policy và node isolation | Có thể cung cấp baseline, nhưng cần kiểm tra phạm vi | Có thể có abstraction cho project/tenant |
| Workload identity | Tự cấu hình federation và token | Thường có tích hợp cloud IAM thuận tiện | Phụ thuộc platform và cloud integration |
| Audit | Tự cấu hình, lưu trữ và bảo vệ | Có thể tích hợp audit với cloud logging | Có thể có audit tập trung nhiều cluster |
| Vận hành control plane | Tổ chức tự chịu trách nhiệm | Provider vận hành phần control plane | Phụ thuộc mô hình sản phẩm và hợp đồng hỗ trợ |
| Tùy biến | Rất linh hoạt | Có giới hạn theo dịch vụ | Thường có guardrail và abstraction riêng |
| Chi phí/lock-in | Chi phí nhân lực vận hành cao hơn, ít phụ thuộc dịch vụ managed | Phí dịch vụ và mức phụ thuộc cloud provider | Phí nền tảng, licensing và mức phụ thuộc hệ sinh thái |

Không có loại nền tảng tốt nhất cho mọi tổ chức. Managed Kubernetes có thể giảm công việc vận hành control plane nhưng không tự giải quyết RBAC, network isolation hoặc quyền ứng dụng. Enterprise platform có thể đơn giản hóa quản trị đa cluster nhưng cần kiểm tra mức tương thích Kubernetes API, tính di động của policy và chi phí.

## 27. Bộ tiêu chí đánh giá nền tảng

Chấm điểm từng tiêu chí theo mức độ đáp ứng, ví dụ 0 là không hỗ trợ, 1 là cần tự phát triển nhiều, 2 là hỗ trợ một phần và 3 là đáp ứng đầy đủ có bằng chứng:

| Nhóm | Câu hỏi đánh giá | Bằng chứng cần có |
|---|---|---|
| Identity integration | Hỗ trợ IdP hiện tại qua OIDC, broker, webhook hoặc IAM? | Demo đăng nhập và claim mapping |
| Group lifecycle | Group thay đổi có cập nhật quyền đúng hạn? | Test joiner/mover/leaver |
| MFA/session | Có tận dụng MFA, conditional access và token expiry của IdP? | Chính sách IdP và test session |
| RBAC granularity | Có quyền namespace và cluster-scoped rõ ràng? | Role/RoleBinding và auth can-i |
| Privilege escalation | Có phát hiện quyền create pod, bind, escalate, impersonate và đọc Secret nguy hiểm? | Permission review và policy test |
| Tenant isolation | Có NetworkPolicy, PSA, quota, node pool và runtime boundary? | Test cross-namespace và workload escape controls |
| Workload identity | Có ServiceAccount token ngắn hạn và cloud federation? | Demo truy cập cloud không dùng static key |
| Audit | Có audit user/group/action và export tập trung? | Log mẫu và retention policy |
| Availability | Auth path phụ thuộc IdP/webhook nào khi control plane hoặc network lỗi? | Failure test và recovery design |
| Multi-cluster | Có thể phân phối role/policy nhất quán và tách quyền production? | Demo trên ít nhất hai cluster |
| Portability | Cấu hình có phụ thuộc vendor-specific API không? | Export manifest và migration test |
| Operations | Ai quản lý certificate, key rotation, IdP outage và access review? | RACI, runbook và support model |

Không chỉ chấm điểm theo danh sách tính năng. Cần yêu cầu bằng chứng bằng demo, cấu hình thật và failure test.

## 28. Kịch bản PoC cần thực hiện

Một PoC nên có ít nhất các tình huống:

1. Người dùng đăng nhập bằng IdP hiện tại và nhận đúng username/group.
2. User thuộc nhóm developer chỉ deploy được trong namespace dev.
3. User read-only ở production không thể sửa Deployment hoặc đọc Secret.
4. User bị gỡ khỏi group và quyền bị thu hồi trong thời gian mục tiêu.
5. Người có quyền tạo Pod không thể dùng ServiceAccount đặc quyền trái phép.
6. Team A không truy cập được service riêng của Team B khi NetworkPolicy chặn.
7. Admission từ chối privileged Pod, hostPath trái policy và workload thiếu metadata.
8. Workload dùng ServiceAccount riêng để gọi cloud API bằng federation, không cần static key.
9. Audit log truy ra người thay đổi RoleBinding và người đọc Secret.
10. IdP hoặc authentication webhook mất kết nối; xác định rõ request mới bị ảnh hưởng ra sao và cách break-glass.
11. Người dùng break-glass kích hoạt quyền, thao tác được audit và quyền hết hạn.
12. Cùng group có quyền khác nhau trên cluster dev và production.

Kết quả PoC cần lưu expected behavior, actual behavior, thời gian thu hồi quyền, lỗi quan sát được và hành động khắc phục.

## 29. Những câu hỏi cần trả lời trước khi chọn nền tảng

- IdP hiện tại là gì và có hỗ trợ OIDC, SAML, LDAP hoặc federation nào?
- API server hoặc managed service xác thực human identity bằng cơ chế nào?
- Group claim được đồng bộ ra sao và có giới hạn số lượng group trong token không?
- Có thể tách developer, operator, auditor và break-glass không?
- Quyền được cấp theo namespace, project hay toàn cluster?
- Ai có thể tạo RoleBinding, ClusterRoleBinding, ServiceAccount và token?
- Có policy ngăn privileged, hostPath, host namespace và Secret access không?
- CNI có thực thi NetworkPolicy và hỗ trợ kiểm soát traffic liên cluster không?
- Workload identity có dùng token ngắn hạn và cloud federation không?
- Audit log có thể xuất về SIEM hoặc hệ thống lưu trữ tập trung không?
- Khi IdP, broker hoặc webhook lỗi, tác động tới API access là gì?
- Ai vận hành key rotation, certificate, group sync và access review?
- Có thể chuyển workload và policy sang nền tảng khác mà không viết lại toàn bộ không?

## 30. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng kubeconfig admin chung | Không truy được người thực hiện và khó thu hồi | Human identity riêng qua IdP |
| Bind trực tiếp từng user | Khó quản lý khi nhân sự thay đổi | Bind group ổn định |
| Coi đăng nhập thành công là đủ | User có thể thiếu hoặc thừa quyền | Kiểm thử authentication và authorization riêng |
| Cấp cluster-admin cho team | Một nhóm có thể ảnh hưởng toàn cluster | Role/RoleBinding theo namespace |
| Coi namespace là sandbox hoàn chỉnh | Bỏ sót rủi ro kernel, node và network | Kết hợp PSA, NetworkPolicy, node/runtime isolation |
| Không kiểm tra quyền tạo Pod | Có thể gián tiếp đọc Secret hoặc dùng ServiceAccount mạnh | Review workload creation và admission |
| Dùng token/certificate dài hạn | Credential bị lộ khó thu hồi | Token ngắn hạn, federation và rotation |
| Tích hợp SAML/LDAP không qua broker đúng cách | Luồng đăng nhập khó vận hành hoặc không được API server hỗ trợ | Dùng OIDC broker hoặc webhook được kiểm soát |
| Không có audit tập trung | Khó điều tra thay đổi và truy cập | Bật audit, bảo vệ và export log |
| Break-glass luôn hoạt động | Quyền khẩn cấp trở thành quyền thường ngày | Approval, expiry, alert và review |
| Không kiểm tra IdP outage | Mất khả năng truy cập khi có sự cố | Failure test và recovery path |

## 31. Checklist lựa chọn và triển khai

**Identity**

- IdP và giao thức tích hợp đã được xác nhận?
- Username và group claims ổn định, duy nhất và đúng?
- MFA, conditional access, token expiry và key rotation hoạt động?
- Joiner/mover/leaver có quy trình tự động và đo được thời gian thu hồi?
- Human identity, workload identity và machine identity được tách riêng?

**Authorization**

- RBAC chia quyền theo vai trò và namespace?
- ClusterRoleBinding được giới hạn cho nhu cầu cluster-wide?
- Có review quyền create, secrets, serviceaccounts, bind, escalate và impersonate?
- Group membership và mọi binding được rà soát định kỳ?
- Quyền production tách biệt khỏi dev/test?

**Isolation**

- Namespace có quota, PSA và NetworkPolicy phù hợp?
- CNI thực thi NetworkPolicy?
- Node pool, runtime sandbox hoặc cluster riêng được cân nhắc theo threat model?
- Secret, storage và cloud IAM được giới hạn theo workload?
- Admission policy chặn cấu hình rủi ro?

**Operations**

- Audit log có đủ thông tin và được bảo vệ?
- Có runbook IdP outage, certificate expiry và break-glass?
- Có access review và thu hồi credential?
- Có PoC kiểm tra cả happy path và failure path?
- Có bằng chứng về portability, support và tổng chi phí?

## 32. Những điểm cần nắm vững

- Authentication xác minh danh tính; authorization quyết định quyền; admission kiểm tra chính sách của object.
- Kubernetes nhận human user/group từ authenticator bên ngoài; RBAC không phải hệ thống quản lý tài khoản.
- OIDC thường là đường tích hợp human identity trực tiếp; SAML/LDAP thường cần broker, proxy hoặc webhook phù hợp.
- Role/RoleBinding giới hạn quyền trong namespace; ClusterRoleBinding có thể cấp quyền trên toàn cluster.
- RBAC cộng dồn quyền và không có luật deny; phải kiểm tra toàn bộ group membership và binding.
- Quyền tạo Pod, đọc Secret, tạo ServiceAccount, bind, escalate và impersonate cần được review như quyền nhạy cảm.
- Namespace hỗ trợ multi-tenancy nhưng không tạo ranh giới kernel hoàn chỉnh; cần thêm network, Pod, node, runtime hoặc cluster isolation theo rủi ro.
- Workload identity nên dùng ServiceAccount và token ngắn hạn; federation giảm nhu cầu credential cloud tĩnh.
- MFA, lifecycle, audit, token expiry và break-glass là yêu cầu vận hành, không chỉ là tính năng đăng nhập.
- Lựa chọn nền tảng cần được xác minh bằng PoC cho group mapping, quyền thực tế, thu hồi access, tenant isolation, audit và failure behavior.

Nền tảng phù hợp là nền tảng tích hợp được danh tính tổ chức, cấp quyền đúng phạm vi, cô lập workload theo mức rủi ro và cung cấp bằng chứng audit có thể kiểm tra. Quyết định nên dựa trên các kịch bản truy cập thực tế và khả năng vận hành lâu dài của đội ngũ.
