# RBAC binding

Trong Kubernetes, Role-Based Access Control (RBAC) quyết định một danh tính được phép thực hiện hành động nào trên tài nguyên hoặc API nào. Quyền được mô tả bằng Role hoặc ClusterRole, sau đó được gắn cho user, group hoặc ServiceAccount thông qua RoleBinding hoặc ClusterRoleBinding. Các binding này tạo nên một phần quan trọng của attack surface vì chỉ một thay đổi nhỏ về subject, scope hoặc quyền được gắn cũng có thể mở rộng khả năng đọc dữ liệu, điều khiển workload hoặc quản trị cluster.

**RBAC binding** là đối tượng Kubernetes liên kết một hoặc nhiều subject với một Role hoặc ClusterRole. Binding xác định ai nhận quyền và phạm vi mà quyền có hiệu lực. RoleBinding áp dụng trong một namespace; ClusterRoleBinding áp dụng trên phạm vi cluster. Việc đánh giá RBAC binding phải xem cả quyền trong role, danh tính được bind, namespace, khả năng gián tiếp và các đường leo thang quyền.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê RBAC binding giúp trả lời danh tính nào có thể đọc, tạo, sửa, xóa hoặc thực thi thao tác trên workload, secret, node và control plane; quyền đó áp dụng ở đâu; ai có thể cấp thêm quyền; và thay đổi được kiểm soát bằng cách nào. Mục tiêu là giới hạn quyền theo nhiệm vụ, giảm blast radius khi credential hoặc workload bị xâm nhập và phát hiện binding vượt quá phạm vi dự kiến.

## 1. Kubernetes RBAC gồm những thành phần nào?

RBAC trong Kubernetes có bốn loại đối tượng cốt lõi:

- **Role:** tập hợp rule cho phép các hành động trên tài nguyên trong một namespace.
- **ClusterRole:** tập hợp rule có thể mô tả quyền cho tài nguyên namespaced, tài nguyên cấp cluster hoặc non-resource URL.
- **RoleBinding:** gắn một Role hoặc ClusterRole cho subject trong một namespace cụ thể.
- **ClusterRoleBinding:** gắn ClusterRole cho subject trên phạm vi cluster.

Subject thường là:

- **User:** danh tính người dùng do cơ chế authentication bên ngoài cung cấp.
- **Group:** nhóm danh tính do authenticator cung cấp.
- **ServiceAccount:** danh tính workload được Kubernetes quản lý trong một namespace.

RBAC là authorization layer. Nó không tự xác thực người dùng. API server trước hết xác định danh tính qua authentication, sau đó authorization kiểm tra quyền theo các rule được cấp. Một binding không làm cho credential hợp lệ; nó chỉ quyết định quyền của danh tính đã được xác thực.

### Mô hình quyền

~~~~mermaid
flowchart TD
    S["Subject: User / Group / ServiceAccount"] --> B["RoleBinding hoặc ClusterRoleBinding"]
    B --> R["Role hoặc ClusterRole"]
    R --> P["Rules: API groups, resources, verbs, resourceNames"]
    P --> A["Kubernetes API authorization"]
    A --> O["Cho phép hoặc từ chối request"]
    classDef identity fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef policy fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class S identity
    class B,R,P,A,O policy
~~~~

Sơ đồ mô tả quan hệ khái niệm. Trong hệ thống thật, một subject có thể nhận quyền từ nhiều binding; các quyền được cộng dồn theo mô hình allow. Cần kiểm tra toàn bộ binding có hiệu lực, không chỉ một RoleBinding được chọn riêng lẻ.

## 2. RoleBinding và ClusterRoleBinding khác nhau thế nào?

Khác biệt quan trọng nhất là scope của binding.

| Đối tượng | Role được tham chiếu | Subject nhận quyền | Phạm vi hiệu lực |
|---|---|---|---|
| RoleBinding | Role cùng namespace hoặc ClusterRole | User, Group, ServiceAccount | Namespace chứa RoleBinding |
| ClusterRoleBinding | ClusterRole | User, Group, ServiceAccount | Toàn cluster theo rule của ClusterRole |

Một RoleBinding có thể tham chiếu ClusterRole. Khi đó, rule của ClusterRole được áp dụng trong namespace của RoleBinding, đối với tài nguyên namespaced. Đây là cách phổ biến để tái sử dụng một bộ quyền chung mà vẫn giới hạn phạm vi theo namespace.

Ngược lại, ClusterRoleBinding gắn ClusterRole ở phạm vi cluster. Nếu ClusterRole chứa quyền trên pods, secrets hoặc deployments, subject có thể có quyền đó trong mọi namespace theo rule tương ứng. Nếu ClusterRole có quyền trên nodes hoặc cluster-scoped resource, quyền đó cũng có thể có hiệu lực trên tài nguyên cấp cluster.

### Ví dụ Role và RoleBinding trong một namespace

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-reader
  namespace: finance
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-binding
  namespace: finance
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: finance
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: report-reader
~~~~

Trong ví dụ, ServiceAccount report-worker nhận quyền đọc danh sách Pod trong namespace finance. Binding không cấp quyền tương tự trong namespace khác.

### Ví dụ dùng ClusterRole nhưng giới hạn bằng RoleBinding

~~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: namespace-pod-observer
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: finance-pod-observer
  namespace: finance
subjects:
  - kind: Group
    name: finance-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: namespace-pod-observer
~~~~

ClusterRole định nghĩa rule dùng lại được, nhưng RoleBinding giới hạn quyền của group trong namespace finance. Cần nhớ rằng một subject có thể nhận thêm quyền từ binding khác ở namespace hoặc cluster scope.

## 3. Phạm vi namespaced và cluster-scoped

Không phải mọi Kubernetes resource đều thuộc namespace. Một số tài nguyên như Pod, Deployment, Secret và ConfigMap là namespaced; một số tài nguyên như Node, Namespace, PersistentVolume, CustomResourceDefinition và ClusterRole là cluster-scoped.

Khi đánh giá quyền, cần phân biệt:

- Rule cho tài nguyên namespaced được gắn qua RoleBinding sẽ giới hạn trong namespace của binding.
- Rule cho tài nguyên namespaced được gắn qua ClusterRoleBinding có thể áp dụng trên mọi namespace.
- Quyền trên cluster-scoped resource cần được mô tả bằng ClusterRole và binding phù hợp.
- Non-resource URL như một số API path không thuộc resource thông thường và cần rule riêng.

Một RoleBinding không thể biến quyền trên cluster-scoped resource thành quyền namespaced. Cấu hình Role với rule nhắm tới tài nguyên cluster-scoped không tạo ra quyền hợp lệ cho loại tài nguyên đó; cần thiết kế đúng loại role và binding.

### Câu hỏi khi review scope

1. Role được tạo trong namespace nào?
2. Binding nằm trong namespace nào?
3. RoleRef là Role hay ClusterRole?
4. Subject là user, group hay ServiceAccount?
5. ServiceAccount có namespace nào?
6. Rule nhắm tới tài nguyên namespaced hay cluster-scoped?
7. Subject còn nhận quyền từ ClusterRoleBinding hoặc RoleBinding nào khác?
8. Có quyền gián tiếp thông qua tạo workload, exec hoặc cấp token không?

Không kết luận scope chỉ từ tên Role hoặc tên binding. Phải đọc metadata namespace, roleRef, subjects và nội dung rule.

## 4. Cấu trúc rule: API groups, resources và verbs

Một RBAC rule thường xác định ba thành phần:

- apiGroups: API group chứa tài nguyên. Core API group được biểu diễn bằng chuỗi rỗng.
- resources: tài nguyên hoặc subresource như pods, deployments, pods/log hoặc pods/exec.
- verbs: hành động như get, list, watch, create, update, patch, delete hoặc các verb đặc biệt.

Ví dụ:

~~~~yaml
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~~

Rule đầu cho phép đọc Deployment thuộc API group apps; rule thứ hai cho phép đọc log của Pod trong core API group. Đọc log không đồng nghĩa với quyền exec vào container. Cần tách rõ subresource và hành động.

### Một số verbs thường gặp

| Verb | Ý nghĩa tổng quát | Lưu ý bảo mật |
|---|---|---|
| get | Đọc một object | Có thể làm lộ cấu hình hoặc dữ liệu |
| list | Liệt kê object | Có thể đọc hàng loạt object trong scope |
| watch | Theo dõi thay đổi | Có thể quan sát liên tục dữ liệu mới |
| create | Tạo object | Tùy resource, có thể tạo workload hoặc cấp quyền gián tiếp |
| update | Thay thế/cập nhật object | Có thể sửa cấu hình hoặc trạng thái |
| patch | Cập nhật một phần object | Có thể thay đổi trường nhạy cảm |
| delete | Xóa object | Có thể gây gián đoạn hoặc mất dữ liệu |
| deletecollection | Xóa tập object | Tác động rộng trong scope |
| bind | Gắn role cho subject | Có thể cấp quyền mà caller không sở hữu |
| escalate | Tạo/sửa role vượt quyền hiện có | Là đường leo thang quyền cần kiểm soát |
| impersonate | Giả lập user, group hoặc ServiceAccount | Có thể sử dụng quyền của danh tính khác |
| approve | Phê duyệt một số CertificateSigningRequest | Có thể ảnh hưởng cấp chứng thư |
| use | Sử dụng một số policy resource | Ý nghĩa tùy loại resource/API |

RBAC verb là tên hành động authorization của Kubernetes, không phải lúc nào cũng tương ứng một HTTP method duy nhất. Ví dụ patch có thể dùng HTTP PATCH, nhưng việc đánh giá quyền phải dựa trên API resource, subresource và verb trong request authorization attributes.

## 5. Subresource có thể mở thêm khả năng gì?

Kubernetes có nhiều subresource với quyền và tác động khác nhau. Một role chỉ cho phép đọc Pod có phạm vi khác role cho phép tương tác với pods/exec.

| Resource/subresource | Tác dụng | Rủi ro cần xem xét |
|---|---|---|
| pods/log | Đọc log container | Log có thể chứa token, dữ liệu cá nhân hoặc thông tin nội bộ |
| pods/exec | Thực thi lệnh trong container | Có thể tương tác với process và dữ liệu mà container truy cập được |
| pods/attach | Gắn vào process/container stream | Có thể quan sát hoặc tương tác với phiên đang chạy |
| pods/portforward | Chuyển tiếp cổng tới Pod | Có thể mở đường tới service hoặc debug endpoint nội bộ |
| pods/ephemeralcontainers | Thêm ephemeral container để debug | Có thể tăng khả năng quan sát hoặc tương tác với workload |
| deployments/scale | Thay đổi số replica | Có thể gây gián đoạn hoặc tăng workload |
| serviceaccounts/token | Tạo token cho ServiceAccount | Có thể cấp credential cho workload identity |
| certificatesigningrequests/approval | Phê duyệt yêu cầu chứng thư | Có thể ảnh hưởng danh tính dựa trên certificate |
| nodes/proxy | Proxy tới endpoint trên Node | Có thể mở đường truy cập tới API hoặc dịch vụ node |

Tên và hành vi cụ thể phụ thuộc phiên bản Kubernetes và API được bật. Khi review, dùng danh sách API resource/subresource thực tế của cluster.

## 6. Subject và ServiceAccount binding

ServiceAccount đại diện cho workload hoặc process chạy trong cluster. Mỗi ServiceAccount thuộc một namespace và có thể được gắn quyền qua RoleBinding hoặc ClusterRoleBinding.

Ví dụ Pod sử dụng ServiceAccount:

~~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-worker
  namespace: billing
automountServiceAccountToken: false
~~~~

Nếu workload không cần gọi Kubernetes API, có thể tắt tự động mount token cho ServiceAccount hoặc Pod theo thiết kế. Nếu cần token, nên dùng cơ chế token ngắn hạn được projected và tự xoay vòng theo nền tảng, giới hạn audience và scope.

### Các điểm cần kiểm tra

- ServiceAccount nào được gắn vào mỗi Deployment, Job, CronJob, StatefulSet hoặc Pod?
- Workload có dùng default ServiceAccount không?
- Token có được mount tự động không?
- Có workload nào dùng chung một ServiceAccount có quyền rộng không?
- Binding có gắn ServiceAccount từ namespace khác không?
- ServiceAccount có quyền tạo token cho ServiceAccount khác không?
- Workload identity có thể truy cập cloud API hoặc secret store nào?
- ServiceAccount cũ còn tồn tại sau khi workload bị xóa không?

Không nên dùng một ServiceAccount quản trị chung cho nhiều ứng dụng. Nếu một workload bị xâm nhập, credential dùng chung làm tăng phạm vi quyền và gây khó thu hồi chính xác hơn.

### Token ngắn hạn và workload identity

Kubernetes hiện đại hỗ trợ token ServiceAccount có thời hạn và audience, thường được cấp qua TokenRequest hoặc projected service account token. Token được tự động làm mới theo cơ chế của kubelet và API server. Hãy dùng cơ chế được nền tảng hỗ trợ thay vì lưu token dài hạn trong Secret nếu không có yêu cầu tương thích đặc biệt.

Khi workload cần truy cập cloud resource, ưu tiên workload identity hoặc federation để đổi token Kubernetes lấy credential có scope hẹp. Không nhúng cloud access key dài hạn vào image hoặc environment nếu có thể dùng identity federation.

## 7. Binding cho user và group

Danh tính user và group thường do OIDC, certificate, webhook hoặc authenticator bên ngoài cung cấp. Kubernetes RBAC tham chiếu tên user/group như authenticator gửi lên; nó không tự tạo hoặc quản lý vòng đời nhân sự.

Điểm cần rà soát:

- Group claim từ identity provider có đúng format và namespace không?
- Có group chung như system:authenticated hoặc nhóm rộng tương tự được gắn quyền nhạy cảm không?
- Nhân sự rời tổ chức có bị thu hồi group membership ở identity provider không?
- Có tên user trùng, alias hoặc mapping khác nhau giữa môi trường không?
- Vendor/contractor có được gắn vào group quản trị không?
- Group lồng nhau có làm mở rộng quyền ngoài dự kiến không?
- Quy trình đồng bộ group có thể tạo binding sai hoặc giữ quyền cũ không?

Tránh bind quyền quản trị cho group quá rộng. Khi dùng group từ IdP, xác minh claim thực tế của token và quy trình thu hồi membership.

## 8. Quyền rộng và wildcard

Wildcard trong RBAC có thể làm quyền tự mở rộng khi API resource hoặc verb mới xuất hiện. Ví dụ:

~~~~yaml
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]
~~~~

Rule này cho phép rất rộng trong phạm vi binding. Nếu gắn bằng ClusterRoleBinding, tác động có thể bao phủ nhiều loại tài nguyên và phạm vi cluster. Tránh dùng wildcard trong role thông thường; nếu có ngoại lệ, cần chứng minh nhu cầu, owner, thời hạn và kiểm soát bù trừ.

### Các mẫu quyền cần xem xét kỹ

- get, list, watch trên secrets ở nhiều namespace.
- create trên pods, deployments, jobs hoặc daemonsets.
- patch hoặc update trên roles, clusterroles và bindings.
- bind, escalate hoặc impersonate.
- create trên serviceaccounts/token.
- pods/exec, pods/attach, pods/portforward.
- nodes/proxy hoặc quyền quản lý Node.
- Quyền đọc hoặc sửa admission configuration, webhook và policy.
- Quyền sửa CRD hoặc custom resource có controller đặc quyền.

list và watch trên Secret có thể làm lộ nội dung Secret trong phạm vi được cấp. Không giả định chỉ get mới có rủi ro đọc dữ liệu.

## 9. Quyền gián tiếp và đường leo thang quyền

Đánh giá RBAC không thể chỉ nhìn tên verb. Một số quyền có thể dẫn tới khả năng sử dụng quyền của workload hoặc ServiceAccount khác.

### Tạo workload

Người có quyền tạo Pod hoặc sửa Deployment có thể chọn ServiceAccount mà workload sử dụng trong namespace, mount Secret hoặc ConfigMap mà Pod được phép tham chiếu và tạo container với image/command do họ kiểm soát. Tùy policy admission, runtime và quyền của ServiceAccount, điều này có thể trở thành đường truy cập dữ liệu hoặc API vượt quá quyền trực tiếp của caller.

Vì vậy, quyền create pods, create deployments, patch deployments, create jobs hoặc sửa Pod template cần được xem xét cùng:

- ServiceAccount mà workload có thể sử dụng.
- Secret/ConfigMap được workload tham chiếu.
- Admission policy và image policy.
- Runtime privilege, hostPath, hostNetwork, capabilities và security context.
- NetworkPolicy và egress.
- Quyền của node và cloud workload identity.

### Đọc Secret

Quyền đọc Secret có thể tiết lộ credential database, API key, TLS private key hoặc token. Đọc Secret ở một namespace có thể mở đường tới dịch vụ ngoài cluster nếu credential đó có quyền tương ứng.

### Sửa RBAC

Quyền tạo/sửa Role hoặc ClusterRole không đồng nghĩa caller được phép tự cấp mọi quyền. Kubernetes có kiểm tra chống privilege escalation: việc tạo/sửa role với quyền mà caller không có thường bị chặn trừ khi caller có verb escalate trên resource role tương ứng. Việc tạo binding tới role mà caller không sở hữu quyền có thể bị chặn nếu caller không có verb bind phù hợp. Cần kiểm tra cả các quyền đặc biệt này.

### Impersonation

Quyền impersonate cho phép request được thực hiện như một user, group hoặc ServiceAccount khác theo phạm vi được cấp. Đây là quyền nhạy cảm vì có thể khiến audit và authorization phản ánh danh tính bị giả lập. Chỉ cấp cho công cụ hoặc nhóm vận hành có nhu cầu rõ và giám sát đầy đủ.

### ServiceAccount token

Quyền tạo token cho ServiceAccount có thể tạo credential để sử dụng danh tính đó. Review create trên serviceaccounts/token cùng quyền của ServiceAccount đích, namespace và audience.

## 10. RBAC là additive, không có deny rule

Kubernetes RBAC chủ yếu cấp quyền theo mô hình additive: nếu một request được cho phép bởi một trong các authorizer/policy có liên quan theo cấu hình, RBAC không có rule deny để phủ định một allow từ binding khác. Một RoleBinding hạn chế trong namespace không xóa quyền cluster-wide mà subject nhận từ ClusterRoleBinding.

Ví dụ, nếu một user có quyền đọc Pod toàn cluster từ ClusterRoleBinding và đồng thời chỉ có quyền đọc một số Pod trong RoleBinding cụ thể, quyền rộng hơn vẫn có hiệu lực. Xóa hoặc thu hẹp RoleBinding cục bộ không thu hồi quyền đến từ binding khác.

Điều này khiến việc review toàn bộ binding và các authorizer được cấu hình trở nên cần thiết. Khi cần hạn chế quyền, phải thu hồi nguồn allow rộng hoặc dùng cơ chế policy/admission phù hợp; không thể thêm một RoleBinding deny để chặn.

## 11. Default roles và system bindings

Kubernetes tạo một số ClusterRole và ClusterRoleBinding mặc định, gồm các role dành cho người dùng cơ bản, controller và thành phần hệ thống. Tên thường bắt đầu bằng system: đối với tài nguyên hệ thống.

Các điểm cần lưu ý:

- Không xóa hoặc sửa system role/binding mặc định nếu chưa hiểu dependency và cơ chế reconciliation.
- Một số role mặc định được API server tự động cập nhật khi khởi động để bổ sung rule mới.
- Role view, edit và admin có phạm vi khác nhau; không nên coi tên role là mô tả đầy đủ mọi tác động.
- Role cluster-admin có quyền quản trị rất rộng; binding role này cho user/group/ServiceAccount phải được kiểm soát nghiêm ngặt.
- Một số default binding dành cho group hệ thống hoặc service account namespace kube-system.
- Quyền của controller có thể cần thiết để cluster hoạt động; phải phân biệt quyền hệ thống cần thiết với binding do người dùng tạo.

Khi kiểm kê, đánh dấu nguồn tạo (default/system, platform-managed, IaC hoặc manual) và không tự động xem mọi binding có tiền tố system: là an toàn. Cần đối chiếu phiên bản cluster và cấu hình thực tế.

## 12. Aggregated ClusterRole

Kubernetes hỗ trợ aggregation rule cho ClusterRole. Một ClusterRole có thể chọn các ClusterRole khác theo label selector và hợp nhất rule của chúng. Cơ chế này thường được dùng để mở rộng các role mặc định hoặc cung cấp quyền cho extension API.

Điểm cần kiểm tra:

- ClusterRole nào có aggregationRule?
- Label selector chọn những ClusterRole nào?
- Ai có quyền gắn label hoặc sửa các ClusterRole được chọn?
- ClusterRole mới có thể tự động làm rộng quyền của role tổng hợp không?
- Có custom controller hoặc extension nào quản lý aggregation không?
- Thay đổi label có được audit và review không?

Một ClusterRole aggregation có thể thay đổi quyền hiệu lực mà không cần sửa trực tiếp role tổng hợp. Vì vậy, inventory cần tính cả nguồn rule được chọn và quyền của người có thể thay đổi label.

## 13. ServiceAccount, namespace và multi-tenancy

Namespace giúp tổ chức tài nguyên và là một phần của ranh giới scope RBAC, nhưng namespace không tự tạo isolation hoàn chỉnh.

Để giới hạn tenant hoặc nhóm workload:

- Dùng namespace riêng theo ứng dụng hoặc tenant khi phù hợp.
- Tạo ServiceAccount riêng cho từng workload và nhiệm vụ.
- Gắn RoleBinding trong namespace thay vì ClusterRoleBinding khi đủ dùng.
- Hạn chế quyền tạo Pod hoặc thay đổi Pod template.
- Dùng NetworkPolicy để giới hạn giao tiếp giữa namespace.
- Áp dụng quota và admission policy cho workload.
- Hạn chế đọc Secret và truy cập storage theo namespace/resource.
- Kiểm tra cluster-scoped resource và quyền quản trị không bị dùng chung quá rộng.

Một RoleBinding trong namespace team-a không giới hạn tác động của một ServiceAccount nếu ServiceAccount đó đồng thời nhận quyền cluster-wide từ binding khác. Cần đánh giá danh tính trên toàn cluster và mọi nguồn cấp quyền.

## 14. Admission control và RBAC phối hợp ra sao?

RBAC trả lời caller có được phép gọi API action hay không. Admission control có thể kiểm tra hoặc từ chối object sau authorization nhưng trước khi lưu. Hai lớp giải quyết những câu hỏi khác nhau.

Ví dụ:

- RBAC cho phép một nhóm tạo Deployment trong namespace.
- Admission policy yêu cầu image đến từ registry được duyệt, không dùng privileged container và không mount hostPath.
- NetworkPolicy giới hạn lưu lượng giữa Pod.
- Runtime security giám sát hành vi của container.

RBAC không thay thế admission policy. Nếu user có quyền tạo workload, hãy xác minh policy ngăn các cấu hình làm tăng quyền như privileged mode, host namespace, hostPath hoặc ServiceAccount không được phép. Ngược lại, admission policy không tự cấp quyền gọi API; RBAC vẫn cần giới hạn ai được tạo hoặc sửa object.

## 15. Quyền quản trị các đối tượng RBAC

Những quyền cho phép thay đổi RBAC cần được xem là quyền control plane nhạy cảm.

Các resource và verb đáng chú ý:

- roles và clusterroles: create, update, patch, delete.
- rolebindings và clusterrolebindings: create, update, patch, delete.
- bind: gắn role có quyền vượt quá quyền caller hiện tại.
- escalate: tạo hoặc sửa role để có quyền rộng hơn quyền caller.
- impersonate: giả lập user, group hoặc ServiceAccount.
- serviceaccounts/token: tạo token cho ServiceAccount.
- certificatesigningrequests: tạo, đọc, approve hoặc sign theo policy.

Không cấp quyền wildcard trên rbac.authorization.k8s.io cho nhóm vận hành thông thường. Tách vai trò quan sát, quản lý binding trong namespace và quản trị RBAC cluster-wide.

### Phân tách nhiệm vụ

- Platform team quản lý ClusterRole và ClusterRoleBinding dùng chung.
- Application owner quản lý Role/RoleBinding trong namespace được giao theo policy.
- Security reviewer xem xét thay đổi quyền nhạy cảm hoặc mở rộng scope.
- CI/CD identity chỉ được apply manifest trong phạm vi được thiết kế.
- Break-glass identity được bảo vệ, giám sát và chỉ dùng trong tình huống có kiểm soát.

Mô hình cụ thể tùy tổ chức, nhưng phải xác định rõ ai được tạo role, ai được bind role và ai có thể cấp quyền cao hơn.

## 16. Discovery và inventory RBAC binding

Không nên chỉ xuất danh sách RoleBinding. Cần xây dựng quan hệ giữa subject, binding, role, rule, namespace và khả năng gián tiếp.

### Nguồn khám phá

- Role và ClusterRole API objects.
- RoleBinding và ClusterRoleBinding.
- ServiceAccount trong mọi namespace.
- Pod/Deployment/Job/CronJob spec và serviceAccountName.
- Identity provider group mapping và authentication configuration.
- Kubernetes audit log.
- Admission policy và webhook.
- CRD/controller có thể tạo hoặc thay đổi RBAC.
- Git/IaC repository và deployment pipeline.
- Cloud workload identity/federation configuration.

### Trường inventory nên ghi

| Trường | Nội dung |
|---|---|
| Binding ID | Namespace/name hoặc cluster-scoped name |
| Binding kind | RoleBinding hay ClusterRoleBinding |
| Namespace | Namespace chứa RoleBinding; để trống với ClusterRoleBinding |
| RoleRef kind/name | Role hoặc ClusterRole được tham chiếu |
| Subjects | User, Group, ServiceAccount và namespace của ServiceAccount |
| Effective rules | API groups, resources, subresources, verbs, resourceNames |
| Scope | Namespace, cluster-scoped resource hoặc non-resource URL |
| Workload association | Pod/Deployment/Job sử dụng ServiceAccount |
| Indirect capability | Tạo workload, exec, token, bind, escalate, impersonate |
| Source/owner | IaC, platform controller, system default hoặc manual |
| Environment/tenant | Cluster, environment và nhóm sử dụng |
| Last reviewed | Thời điểm và người rà soát |
| Evidence | Manifest, API snapshot, audit event và test result |
| Status | Active, exception, stale, revoked hoặc under review |

### Đối chiếu desired state và actual state

- Desired state: manifest hoặc IaC được review.
- Actual state: object đang tồn tại trong API server.
- Effective access: quyền mà danh tính thực sự có khi tính tất cả binding và authorizer.

Ba góc nhìn có thể khác nhau. Một binding manual có thể không có trong Git; một manifest có thể đã bị xóa nhưng object vẫn tồn tại; một ServiceAccount có thể nhận thêm quyền từ ClusterRoleBinding khác. Inventory cần chỉ rõ nguồn và thời điểm quan sát.

## 17. Phương pháp đánh giá effective permission

Đánh giá một subject cần tổng hợp tất cả RoleBinding trong namespace liên quan và ClusterRoleBinding trên cluster. Với workload, cần xác định ServiceAccount thực tế được Pod sử dụng, không chỉ nhìn ServiceAccount tồn tại.

Các bước:

1. Xác định danh tính user/group hoặc ServiceAccount.
2. Thu thập mọi RoleBinding và ClusterRoleBinding tham chiếu subject hoặc group chứa subject.
3. Resolve roleRef để lấy toàn bộ rule.
4. Tách tài nguyên namespaced, cluster-scoped, subresource và non-resource URL.
5. Kiểm tra wildcard và các verb đặc biệt.
6. Xác định quyền gián tiếp qua create/patch workload, exec, token hoặc quản lý RBAC.
7. Kiểm tra admission, network và runtime policy ảnh hưởng khả năng khai thác quyền.
8. So sánh với nhiệm vụ nghiệp vụ và xác định quyền không cần thiết.
9. Ghi bằng chứng và đề xuất thu hẹp.

### Công cụ hỗ trợ

Lệnh kubectl auth can-i có thể kiểm tra một hành động cụ thể:

~~~~bash
kubectl auth can-i list pods -n finance --as=system:serviceaccount:finance:report-worker
kubectl auth can-i get secrets -n finance --as=system:serviceaccount:finance:report-worker
kubectl auth can-i create pods -n finance --as=system:serviceaccount:finance:report-worker
~~~~

Tùy chọn --as thực hiện kiểm tra impersonation. Người chạy cần có quyền impersonate danh tính tương ứng; không cấp quyền này chỉ để tiện kiểm tra. Có thể dùng công cụ audit hoặc phân tích manifest trong môi trường được cấp quyền để tổng hợp permission mà không cần impersonate.

kubectl auth can-i --list có thể hiển thị các quyền được nhận diện cho một context/identity, nhưng kết quả không thay thế việc đọc toàn bộ binding, kiểm tra admission và đánh giá quyền gián tiếp. Kiểm tra phải chạy đúng cluster, namespace và credential dự kiến.

## 18. Controlled validation và kiểm thử

Kiểm tra RBAC cần có phạm vi cluster, namespace, identity và môi trường rõ ràng. Ưu tiên đọc cấu hình, policy-as-code và test trong cluster staging. Không thử thao tác destructive hoặc leo thang quyền trên production để chứng minh rủi ro.

### Các trường hợp kiểm tra

- Subject chỉ có quyền trong namespace được giao.
- RoleBinding tham chiếu ClusterRole vẫn bị giới hạn theo namespace.
- ClusterRoleBinding không cấp quyền rộng ngoài nhu cầu.
- Không có binding ngoài dự kiến cho system:authenticated hoặc group rộng.
- ServiceAccount của workload chỉ có quyền API cần thiết.
- Workload không cần Kubernetes API thì không tự động mount token.
- Quyền đọc Secret không rộng hơn nhu cầu.
- Quyền create/patch workload không cho phép sử dụng ServiceAccount đặc quyền hoặc cấu hình runtime trái policy.
- Không có quyền bind, escalate hoặc impersonate không cần thiết.
- Không có quyền tạo token cho ServiceAccount ngoài phạm vi.
- Rule wildcard không xuất hiện ngoài ngoại lệ được duyệt.
- Default/system binding được giữ đúng theo phiên bản và baseline nền tảng.
- Aggregated ClusterRole không bị mở rộng qua label ngoài ý muốn.
- Audit ghi nhận thay đổi Role, ClusterRole và binding.

### Tiêu chí hoàn tất

- Mỗi binding có owner, purpose và scope.
- Subject được xác định đúng và có vòng đời.
- RoleRef trỏ tới role hợp lệ, rule đã review.
- Effective permission phù hợp với nhiệm vụ.
- Quyền gián tiếp và đường leo thang đã được đánh giá.
- Ngoại lệ có approval, expiry và biện pháp bù trừ.
- Thay đổi được quản lý qua IaC hoặc quy trình có audit.

## 19. Lỗi cấu hình thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Dùng ClusterRoleBinding thay cho RoleBinding | Quyền namespaced có thể mở rộng toàn cluster | Giới hạn bằng RoleBinding nếu đủ dùng |
| Bind cluster-admin cho ServiceAccount ứng dụng | Workload có quyền quản trị cluster | ServiceAccount riêng và Role tối thiểu |
| Bind group quá rộng | Nhiều danh tính nhận quyền nhạy cảm | Thu hẹp group và xác minh IdP claim |
| Wildcard trên API group/resource/verb | Quyền tự mở rộng khi API mới xuất hiện | Allowlist rule cụ thể |
| Cho phép đọc Secret toàn namespace | Lộ credential và dữ liệu nhạy cảm | Giới hạn resource/namespace và tránh list/watch |
| Cho phép tạo workload không giới hạn | Có thể sử dụng ServiceAccount hoặc dữ liệu mà workload truy cập được | RBAC hẹp và admission policy |
| Cấp pods/exec hoặc portforward rộng | Tương tác trực tiếp với workload | Chỉ cấp cho operator cần thiết và audit |
| Cấp bind/escalate/impersonate không kiểm soát | Có thể mở rộng quyền hoặc giả lập danh tính | Tách nhiệm vụ và review đặc biệt |
| ServiceAccount dùng chung nhiều workload | Credential compromise ảnh hưởng nhiều service | Một identity theo workload/nhiệm vụ |
| Token dài hạn lưu trong Secret không cần thiết | Credential khó xoay vòng và thu hồi | Projected token ngắn hạn hoặc workload identity |
| Binding manual ngoài IaC | Config drift và khó truy nguyên | Drift detection và source of truth |
| Không tính quyền từ binding khác | Đánh giá thấp effective permission | Tổng hợp toàn bộ binding và group membership |

## 20. Ưu tiên rủi ro

Mức ưu tiên cần dựa trên scope, quyền, danh tính, khả năng gián tiếp và mức quan trọng của tài nguyên.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| ServiceAccount workload có ClusterRoleBinding tới cluster-admin | Workload compromise có thể ảnh hưởng toàn cluster | Rất cao |
| Group rộng có quyền đọc Secret trên nhiều namespace | Lộ credential và dữ liệu | Cao |
| User có create workload trong namespace chứa ServiceAccount đặc quyền | Có thể tạo workload dùng danh tính có quyền cao | Cao |
| Nhiều người có impersonate nhóm quản trị | Có thể sử dụng quyền của danh tính khác | Cao |
| RoleBinding giới hạn namespace với quyền đọc Pod cần thiết | Scope và chức năng hẹp hơn | Theo dõi định kỳ |
| Role có wildcard nhưng chỉ bind trong namespace thử nghiệm | Vẫn có rủi ro mở rộng theo API; cần xác minh nhu cầu | Trung bình hoặc cao tùy resource |
| Binding không có owner và không rõ mục đích | Khó đánh giá, thu hồi và kiểm soát thay đổi | Rà soát sớm |

Không đánh giá rủi ro chỉ theo số lượng quyền hoặc tên role. Cần xác định danh tính có thể làm gì, trên tài nguyên nào, thông qua đường trực tiếp hay gián tiếp và tác động khi credential bị lộ.

## 21. Quản lý thay đổi và vòng đời binding

RBAC binding cần được quản lý như cấu hình bảo mật quan trọng. Một binding mới có thể thay đổi quyền ngay khi API server chấp nhận object.

| Giai đoạn | Việc cần làm |
|---|---|
| Yêu cầu | Ghi subject, resource, action, namespace và business purpose |
| Thiết kế | Chọn Role/ClusterRole và binding scope tối thiểu |
| Review | Resolve effective permission, wildcard, subresource và đường gián tiếp |
| Phê duyệt | Owner và security/platform reviewer xác nhận khi cần |
| Triển khai | Apply qua GitOps/IaC hoặc quy trình có audit |
| Xác minh | Kiểm tra effective permission và workload behavior |
| Rà soát | Đối chiếu owner, group membership và nhiệm vụ hiện tại |
| Thu hồi | Xóa binding/quyền không còn cần và xác minh credential liên quan |

Khi nhân sự rời nhóm, workload bị xóa hoặc dự án kết thúc, phải rà soát cả binding, ServiceAccount, token, secret và group membership. Xóa một RoleBinding không thu hồi quyền mà subject nhận từ binding khác.

### Kiểm soát drift

- Lưu manifest RBAC trong repository có review.
- Bật audit cho create/update/patch/delete Role, ClusterRole và binding.
- So sánh object runtime với desired state.
- Phát hiện binding không có trong source of truth.
- Cảnh báo khi xuất hiện ClusterRoleBinding mới hoặc role có wildcard.
- Yêu cầu expiry cho quyền tạm thời.
- Ghi lại lý do, ticket và người phê duyệt.

## 22. Ví dụ áp dụng: quyền cho report worker

Một ứng dụng trong namespace finance có worker tạo báo cáo. Worker cần đọc metadata của Pod phục vụ kiểm tra trạng thái, nhưng không cần đọc Secret, sửa Deployment hoặc quản trị cluster. Ban đầu, nhóm bind ClusterRole edit cho ServiceAccount của worker thông qua ClusterRoleBinding.

Khi review, nhóm xác định quyền hiện tại rộng hơn nhiệm vụ. Worker có thể tạo/sửa nhiều loại object trong phạm vi rộng, và quyền đó làm tăng khả năng sử dụng workload để truy cập tài nguyên khác.

Nhóm thiết kế lại:

| Thành phần | Trước | Sau |
|---|---|---|
| Subject | ServiceAccount dùng chung | report-worker riêng trong finance |
| Binding | ClusterRoleBinding | RoleBinding trong finance |
| Role | ClusterRole edit | Role chỉ đọc Pod metadata cần thiết |
| Secrets | Có thể truy cập theo quyền rộng | Không cấp quyền đọc Secret |
| Workload | Dùng identity chung | ServiceAccount riêng, token chỉ mount khi cần |
| Change control | Manifest không rõ owner | GitOps review, owner và audit |

Nhóm tạo Role chỉ có get, list và watch trên Pod trong namespace finance, sau đó gắn qua RoleBinding. Họ xác minh worker không thể đọc Secret, tạo Pod hoặc truy cập Pod ở namespace khác. Nếu worker không cần gọi Kubernetes API trong hoạt động thường ngày, nhóm tắt automount token và chỉ bật cơ chế identity phù hợp cho tác vụ cần thiết.

Kiểm thử staging dùng ServiceAccount và dữ liệu giả lập. Nhóm kiểm tra permission bằng kubectl auth can-i với identity thử nghiệm có quyền impersonate phù hợp, đối chiếu manifest với object runtime và xác minh audit log ghi nhận thay đổi binding. ClusterRoleBinding cũ được gỡ sau khi xác nhận không còn workload phụ thuộc.

Ví dụ cho thấy giảm quyền cần bắt đầu từ nhiệm vụ thực tế, sau đó chọn Role, binding scope và ServiceAccount phù hợp. Đổi ClusterRole edit thành Role nhỏ hơn sẽ không đủ nếu subject vẫn nhận quyền rộng từ binding khác.

## 23. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số RoleBinding và ClusterRoleBinding theo cluster/namespace.
- Tỷ lệ binding có owner và business purpose.
- Số ClusterRoleBinding gắn cho ServiceAccount ứng dụng.
- Số subject có quyền cluster-admin hoặc quyền tương đương.
- Số binding có wildcard resource/API group/verb.
- Số subject có quyền đọc Secret, exec, port-forward hoặc tạo token.
- Số role/binding có bind, escalate hoặc impersonate.
- Tỷ lệ workload dùng ServiceAccount riêng.
- Tỷ lệ workload không cần API đã tắt automount token.
- Số binding manual ngoài source of truth.
- Số binding tạm thời quá hạn hoặc không được review.
- Thời gian thu hồi quyền sau khi workload/user không còn nhu cầu.

Chỉ số cần có mẫu số và phạm vi rõ ràng. Ví dụ, số binding có owner chỉ có ý nghĩa nếu inventory bao phủ cả namespace, cluster-scoped object và binding do controller tạo.

## 24. Danh sách tự kiểm tra

Trước khi coi RBAC binding đã được quản lý, hãy kiểm tra:

1. Đã kiểm kê Role, ClusterRole, RoleBinding và ClusterRoleBinding trên toàn cluster chưa?
2. Mỗi binding có subject, roleRef, namespace, owner và purpose rõ ràng không?
3. Có phân biệt đúng RoleBinding giới hạn namespace và ClusterRoleBinding cluster-wide không?
4. Đã phân biệt namespaced resource, cluster-scoped resource và non-resource URL chưa?
5. Rule có API group, resource, subresource và verb cụ thể không?
6. Có wildcard hoặc quyền get/list/watch Secret ngoài nhu cầu không?
7. Quyền create/patch workload có thể sử dụng ServiceAccount hoặc tài nguyên nhạy cảm không?
8. Có quyền pods/exec, attach, port-forward, bind, escalate, impersonate hoặc serviceaccounts/token không cần thiết không?
9. ServiceAccount có riêng cho workload, namespace và nhiệm vụ không?
10. Token có thời hạn, audience và mount policy phù hợp không?
11. Effective permission đã tính tất cả binding và group membership chưa?
12. Default/system role và aggregated ClusterRole có được bảo vệ khỏi thay đổi ngoài ý muốn không?
13. Admission policy có giới hạn workload mà subject được phép tạo không?
14. Desired state, actual state và audit log có được đối chiếu không?
15. Binding tạm thời có expiry, review và quy trình thu hồi không?

Nếu chưa thể trả lời, hãy ghi rõ subject, binding, roleRef, namespace, rule và người chịu trách nhiệm xác minh. Một RBAC-binding inventory hữu ích phải cho biết danh tính nào có thể thực hiện hành động nào trên tài nguyên nào, quyền đến từ binding nào, có đường leo thang gián tiếp nào và cách thu hồi quyền khi nhiệm vụ kết thúc.
