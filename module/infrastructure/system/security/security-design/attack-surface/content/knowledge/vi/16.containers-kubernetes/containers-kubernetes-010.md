# ServiceAccount

Trong Kubernetes, một Pod thường cần gọi Kubernetes API hoặc truy cập dịch vụ bên ngoài cluster. Để xác định workload nào đang thực hiện request, Kubernetes cung cấp ServiceAccount (SA) như một danh tính dành cho tiến trình chạy trong Pod. ServiceAccount có thể được gắn với quyền RBAC trong cluster hoặc được liên kết với danh tính cloud để workload truy cập tài nguyên bên ngoài.

**ServiceAccount** là đối tượng danh tính namespaced trong Kubernetes, đại diện cho một workload hoặc tiến trình thay vì một người dùng. Pod có thể sử dụng ServiceAccount để nhận token và xác thực với Kubernetes API hoặc với hệ thống identity bên ngoài khi có cấu hình federation phù hợp. Quyền của ServiceAccount đến từ các RoleBinding/ClusterRoleBinding, resource policy và các cơ chế identity được tích hợp.

ServiceAccount là một phần quan trọng của container và Kubernetes attack surface. Một Pod dùng service account có quyền rộng có thể trở thành đường truy cập vào Secret, workload khác, tài nguyên cluster hoặc cloud account. Người có quyền tạo Pod trong namespace cũng có thể có khả năng chọn ServiceAccount mà Pod sử dụng. Vì vậy, cần quản lý ServiceAccount như một danh tính có quyền: xác định owner, mục đích, token, trust boundary, RBAC binding, cloud role, vòng đời và hoạt động sử dụng.

## 1. ServiceAccount trong mô hình identity của Kubernetes

Kubernetes phân biệt danh tính con người hoặc client bên ngoài với danh tính dành cho workload. User identity thường được xác thực thông qua certificate, OIDC hoặc cơ chế identity tích hợp. ServiceAccount là đối tượng Kubernetes lưu trong API server và thường được dùng bởi Pod, controller hoặc automation.

Một ServiceAccount được định danh theo namespace và tên. Ví dụ, ServiceAccount tên invoice-worker trong namespace billing có username dạng:

~~~text
system:serviceaccount:billing:invoice-worker
~~~

Kubernetes cũng cung cấp các nhóm hệ thống liên quan tới ServiceAccount, chẳng hạn nhóm dành cho mọi service account hoặc service account trong một namespace. Không nên cấp quyền rộng cho các nhóm này nếu không có nhu cầu được xác minh.

### 1.1. ServiceAccount khác User

| Thuộc tính | User identity | ServiceAccount |
|---|---|---|
| Đại diện | Người dùng hoặc client bên ngoài | Workload hoặc tiến trình |
| Phạm vi | Có thể do identity provider bên ngoài quản lý | Đối tượng trong Kubernetes API |
| Vòng đời | Gắn với nhân sự, tổ chức hoặc client | Gắn với ứng dụng, Pod và namespace |
| Credential | Certificate, OIDC token hoặc cơ chế khác | Token được cấp cho ServiceAccount |
| Quyền | Thường gán qua RBAC hoặc identity provider | Thường gán qua RoleBinding/ClusterRoleBinding |
| Owner | Nhóm quản lý người dùng hoặc client | Nhóm sở hữu workload |

Không dùng ServiceAccount chung cho người vận hành đăng nhập tương tác. Người quản trị nên sử dụng danh tính cá nhân có MFA và audit; workload nên có ServiceAccount riêng để quyền và hoạt động có thể truy vết.

### 1.2. ServiceAccount không tự có quyền quản trị

Tạo ServiceAccount không đồng nghĩa cấp quyền truy cập cluster. Quyền được hình thành từ các binding, policy và điều kiện áp dụng. Một ServiceAccount mới thường không có quyền đọc mọi resource nếu không được gán quyền.

Tuy nhiên, cấu hình mặc định, binding của nhóm hệ thống, admission policy hoặc quyền được cấp qua workload identity có thể làm phạm vi thực tế rộng hơn dự kiến. Cần kiểm tra quyền hiệu lực chứ không chỉ nhìn YAML của ServiceAccount.

## 2. Vòng đời ServiceAccount trong Pod

Pod khai báo ServiceAccount qua trường serviceAccountName. Nếu không chỉ định, Kubernetes thường sử dụng ServiceAccount tên default trong namespace của Pod.

~~~mermaid
flowchart LR
  workload["Deployment / Job / Pod spec"] --> sa["ServiceAccount trong namespace"]
  sa --> token["Projected service account token"]
  token --> pod["Container trong Pod"]
  pod --> api["Kubernetes API server"]
  api --> authn["Authentication"]
  authn --> authz["Authorization / RBAC"]
  authz --> resource["Kubernetes resource"]
  pod --> cloud["Cloud identity federation"]
  cloud --> cloudapi["Cloud API / managed service"]
~~~

Luồng này cho thấy ServiceAccount có thể phục vụ hai miền quyền khác nhau: quyền truy cập Kubernetes API và quyền truy cập cloud service. Việc có token hợp lệ không tự động cấp quyền; API server hoặc cloud identity provider vẫn phải xác minh token và đánh giá policy.

### 2.1. ServiceAccount gắn với Pod

Khi Pod được tạo, Kubernetes xác định ServiceAccount trong cùng namespace. Kubelet và các thành phần liên quan có thể cung cấp token theo cấu hình cluster. Pod có thể sử dụng token đó để gọi API server.

Các điểm cần rà soát:

- Pod có khai báo ServiceAccount rõ ràng không?
- ServiceAccount có đúng owner và namespace không?
- Có cần gọi Kubernetes API không?
- Token có được mount vào container không?
- Container nào thực sự cần token?
- Pod có quyền truy cập cloud identity hoặc metadata endpoint không?
- Deployment, Job, CronJob và controller nào có thể tạo Pod với ServiceAccount đó?

### 2.2. ServiceAccount default

Mỗi namespace có ServiceAccount tên default. Pod không chỉ định serviceAccountName thường được gán ServiceAccount này. Nếu một ứng dụng không cần gọi Kubernetes API, nên tắt tự động mount token và cân nhắc dùng ServiceAccount riêng với quyền tối thiểu.

Không nên cấp quyền đặc biệt cho default ServiceAccount chỉ để một workload hoạt động. Điều đó có thể khiến mọi Pod không khai báo service account riêng trong namespace nhận cùng quyền.

### 2.3. Một ServiceAccount cho mỗi workload

Tách ServiceAccount theo ứng dụng, nhiệm vụ, môi trường và trust boundary giúp giảm phạm vi ảnh hưởng. Ví dụ, API upload, parser worker và approval service không nên dùng chung một ServiceAccount nếu quyền của chúng khác nhau.

Khi một workload bị xâm phạm, attacker chỉ nhận được quyền của danh tính workload đó nếu các ranh giới khác vẫn được bảo vệ. Dùng chung ServiceAccount làm tăng khả năng di chuyển ngang và khiến audit khó xác định thành phần nào đã thực hiện hành động.

## 3. Token của ServiceAccount

Token là credential mà workload dùng để chứng minh danh tính. Kubernetes hỗ trợ cơ chế cấp token thông qua TokenRequest API và projected volume. Cách quản lý token đã thay đổi qua các phiên bản Kubernetes; cần xác minh hành vi của cluster đang vận hành thay vì giả định mọi cluster đều dùng cùng một loại token.

### 3.1. Bound service account token

Bound service account token thường có các thuộc tính:

- Có thời hạn và được làm mới theo cơ chế hỗ trợ.
- Có thể gắn với Pod hoặc object cụ thể.
- Có audience để giới hạn bên nhận token.
- Có issuer xác định nguồn phát hành.
- Có subject đại diện ServiceAccount.
- Có thể bị vô hiệu khi object liên quan bị xóa hoặc khi token hết hạn, theo semantics của phiên bản và cơ chế xác minh.

Token ngắn hạn giảm cửa sổ sử dụng khi credential bị lộ. Tuy nhiên, nếu attacker kiểm soát Pod hoặc tiến trình đang chạy, họ có thể sử dụng token trong thời gian token còn hiệu lực hoặc lấy token mới nếu workload được phép.

### 3.2. Projected volume

Kubernetes có thể đưa token vào Pod qua projected volume. Token được cấp với audience và thời hạn phù hợp, sau đó được kubelet làm mới theo cơ chế của cluster. Ứng dụng nên đọc token từ vị trí được mount và xử lý việc token thay đổi theo thời gian.

Không nên sao chép token sang image, ConfigMap, log, source repository hoặc file chia sẻ rộng. Không nên giả định token tồn tại cố định trong suốt vòng đời Pod.

### 3.3. Token legacy dạng Secret

Các cluster cũ hoặc cấu hình tương thích có thể có token ServiceAccount được lưu trong Kubernetes Secret. Cơ chế token Secret dài hạn có rủi ro cao hơn token bound ngắn hạn vì credential có thể tồn tại lâu và khó xác định nơi đã sao chép.

Nên kiểm kê token legacy, xác định consumer, chuyển workload sang TokenRequest/projected token khi có thể và thu hồi token cũ theo quy trình. Một số phiên bản Kubernetes đã thay đổi hành vi tự động tạo Secret token; cần kiểm tra version và cấu hình thực tế.

### 3.4. Audience

Audience giới hạn hệ thống nào được phép chấp nhận token. Token dành cho Kubernetes API không nên được chấp nhận như token cloud nếu cloud identity provider không được cấu hình để xác minh audience riêng.

Khi dùng federation:

- Đặt audience đúng theo provider nhận token.
- Chỉ cho phép audience được yêu cầu trong trust policy.
- Không chấp nhận token có audience quá rộng.
- Xác minh issuer và subject cùng audience.
- Không chuyển token cho dịch vụ khác nếu chưa xác định semantics.

### 3.5. Bảo vệ token trong container

- Chỉ mount token vào container cần gọi API.
- Dùng read-only mount nếu phù hợp.
- Không log token hoặc đưa vào exception message.
- Giới hạn quyền đọc filesystem và process inspection.
- Không cho sidecar hoặc container phụ truy cập token nếu không cần.
- Hạn chế exec/debug vào Pod nhạy cảm.
- Không dùng token làm credential cho một mục đích khác ngoài audience đã xác định.

## 4. AutomountServiceAccountToken

Kubernetes có thể tự động mount token ServiceAccount vào Pod. Điều này thuận tiện nhưng có thể tạo credential không cần thiết trong mọi container.

### 4.1. Tắt automount khi không cần

Nếu ứng dụng không gọi Kubernetes API và không cần token ServiceAccount, hãy tắt automount ở Pod hoặc ServiceAccount theo khả năng của nền tảng.

Ví dụ Pod:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-renderer
  namespace: reporting
spec:
  automountServiceAccountToken: false
  containers:
    - name: renderer
      image: registry.example.internal/report/renderer@sha256:EXAMPLE_DIGEST
~~~

Ví dụ ServiceAccount:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-renderer
  namespace: reporting
automountServiceAccountToken: false
~~~

Các ví dụ dùng digest placeholder. Cấu hình ở Pod có thể override hành vi được kế thừa từ ServiceAccount tùy quy tắc API; cần xác minh manifest sau khi admission và controller xử lý.

### 4.2. Chỉ bật token cho container cần thiết

Trong Pod có nhiều container, không phải container nào cũng cần truy cập Kubernetes API. Có thể dùng projected volume và volumeMount chọn lọc để chỉ cung cấp token cho container cần nó, thay vì mount tự động vào mọi container.

### 4.3. Kiểm thử automount

Kiểm tra Pod spec sau khi admission, đường dẫn mount trong từng container và khả năng đọc token. Không chỉ dựa vào YAML nguồn vì mutating webhook hoặc controller có thể thay đổi Pod spec.

## 5. RBAC cho ServiceAccount

RBAC (Role-Based Access Control) quyết định danh tính nào được thực hiện hành động nào trên resource nào. ServiceAccount thường nhận quyền thông qua RoleBinding hoặc ClusterRoleBinding.

### 5.1. Role và ClusterRole

- Role định nghĩa quyền trong một namespace.
- ClusterRole có thể định nghĩa quyền ở phạm vi cluster hoặc quyền có thể được bind trong namespace.
- RoleBinding gán Role hoặc ClusterRole cho subject trong một namespace.
- ClusterRoleBinding gán ClusterRole ở phạm vi cluster.

Ưu tiên Role và RoleBinding khi workload chỉ cần truy cập resource trong namespace. ClusterRoleBinding có phạm vi rộng và cần được review kỹ.

### 5.2. Ví dụ quyền đọc ConfigMap trong namespace

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: billing
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
~~~

Binding cho ServiceAccount:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: invoice-worker-config-reader
  namespace: billing
subjects:
  - kind: ServiceAccount
    name: invoice-worker
    namespace: billing
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
~~~

Ví dụ chỉ cấp quyền đọc ConfigMap trong namespace billing. Nếu workload chỉ cần một ConfigMap, hãy cân nhắc thiết kế quyền hẹp hơn và kiểm tra khả năng truy cập thực tế. RBAC không phải lúc nào cũng giới hạn một object theo cách mong muốn khi cấp list/watch; cần hiểu semantics của resource và API.

### 5.3. Quyền verbs cần chú ý

Các verbs phổ biến gồm get, list, watch, create, update, patch, delete và deletecollection. Một số quyền nhạy cảm có thể mở đường leo thang:

- create pods hoặc workload controller.
- create trên serviceaccounts/token.
- get/list secrets.
- create hoặc patch rolebindings và clusterrolebindings.
- update/patch roles và clusterroles.
- impersonate users, groups hoặc serviceaccounts.
- bind hoặc escalate trong RBAC.
- update admission configuration hoặc webhook resources.
- truy cập nodes, pods/exec, pods/attach hoặc pods/portforward.

Không đánh giá quyền chỉ theo tên Role. Cần xem toàn bộ rules, aggregation, binding, nhóm hệ thống và quyền kế thừa.

### 5.4. Tránh wildcard

Quyền apiGroups: ["*"], resources: ["*"] hoặc verbs: ["*"] thường mở rộng phạm vi rất lớn. Nếu thật sự cần, phải có lý do, owner, thời hạn và kiểm soát bù. Tránh cấp quyền quản trị cluster cho ứng dụng nghiệp vụ.

### 5.5. Không cấp quyền cho mọi ServiceAccount

Các nhóm hệ thống như system:serviceaccounts hoặc system:serviceaccounts:<namespace> có thể bao gồm nhiều ServiceAccount. Binding quyền rộng cho các nhóm này khiến danh tính mới tạo trong namespace hoặc cluster có thể thừa hưởng quyền ngoài dự kiến.

Gắn quyền trực tiếp cho ServiceAccount cụ thể khi có thể. Nếu cần group binding, xác định chính xác thành viên, mục đích và tác động khi namespace tạo thêm workload.

## 6. Đường leo thang đặc quyền qua ServiceAccount

Một ServiceAccount có thể không có quyền trực tiếp nguy hiểm nhưng principal có thể kiểm soát workload dùng ServiceAccount đó. Vì vậy, cần phân tích ai có thể tạo, sửa, exec hoặc thay đổi Pod.

### 6.1. Quyền tạo Pod

Principal có quyền tạo Pod hoặc controller trong namespace có thể chỉ định ServiceAccount mà Pod sử dụng. Nếu namespace có ServiceAccount đặc quyền, quyền tạo workload có thể trở thành đường để chạy mã dưới danh tính đó.

Biện pháp:

- Giới hạn ai có thể tạo hoặc sửa Pod, Deployment, Job, CronJob và StatefulSet.
- Dùng admission policy để giới hạn ServiceAccount được workload sử dụng.
- Không đặt workload đặc quyền trong namespace mà nhiều nhóm có quyền tạo Pod.
- Tách namespace theo trust boundary và owner.
- Rà soát quyền patch workload template.

### 6.2. Quyền tạo token thay mặt ServiceAccount

Quyền gọi TokenRequest subresource serviceaccounts/token có thể cho phép principal yêu cầu token cho ServiceAccount. Nếu principal có thể mint token của service account đặc quyền, họ có thể dùng token đó để truy cập API trong phạm vi được cấp.

Không cấp create trên serviceaccounts/token một cách rộng rãi. Hạn chế principal, audience và thời hạn; audit các yêu cầu token; kiểm tra token được dùng ở đâu.

### 6.3. Quyền đọc Secret

Quyền get/list Secret có thể làm lộ credential ứng dụng, token legacy hoặc dữ liệu cấu hình nhạy cảm. Quyền list thường đặc biệt rộng vì có thể liệt kê nhiều Secret trong phạm vi được cấp.

Không cấp quyền đọc toàn bộ Secret cho workload chỉ để lấy một cấu hình. Ưu tiên mount Secret cụ thể hoặc external secret provider với identity riêng. Nhớ rằng Pod có thể truy cập Secret được mount dù ServiceAccount không có quyền đọc Secret qua Kubernetes API; kiểm tra cả Pod spec và RBAC.

### 6.4. Quyền exec và debug

Quyền pods/exec hoặc attach vào container có thể cho phép người dùng thực thi lệnh trong workload và đọc token, secret hoặc dữ liệu mà tiến trình truy cập được. Quyền debug cần được xem là quyền truy cập workload, không chỉ là thao tác hỗ trợ.

Hạn chế quyền exec theo namespace và workload; audit session; kiểm soát ephemeral container; không cho người không tin cậy debug Pod có quyền cao.

### 6.5. Quyền sửa RBAC

Principal có thể sửa Role, ClusterRole hoặc binding có thể cấp quyền cho mình hoặc cho một danh tính khác. Các quyền bind, escalate và impersonate cần được kiểm soát đặc biệt theo semantics RBAC của Kubernetes.

Tách quyền quản trị IAM/RBAC khỏi quyền triển khai ứng dụng. Pipeline thông thường không nên có quyền tự thay đổi ClusterRoleBinding hoặc tạo principal đặc quyền.

### 6.6. Attack path mẫu

~~~mermaid
flowchart TD
  user["Principal có quyền tạo workload"] --> pod["Tạo Pod trong namespace"]
  pod --> sa["Chọn ServiceAccount đặc quyền"]
  sa --> token["Pod nhận token"]
  token --> api["Gọi Kubernetes API"]
  api --> secrets["Đọc Secret hoặc sửa resource"]
  secrets --> lateral["Truy cập workload/dữ liệu khác"]
~~~

Đường này chỉ tồn tại khi policy thực tế cho phép từng bước. Kiểm thử cần xác định chính xác binding và admission rule nào ngăn chặn việc dùng ServiceAccount ngoài mục đích.

## 7. Namespace và trust boundary

ServiceAccount namespaced. Namespace thường được dùng để phân tách ứng dụng, môi trường hoặc nhóm owner, nhưng namespace không tự động là ranh giới bảo mật hoàn chỉnh.

### 7.1. Tách namespace theo mức tin cậy

Không nên đặt workload production, công cụ build không tin cậy và ứng dụng thử nghiệm trong cùng namespace nếu chúng có quyền hoặc dữ liệu khác nhau.

Xem xét tách theo:

- Môi trường development, staging và production.
- Team hoặc domain nghiệp vụ.
- Workload có quyền truy cập dữ liệu nhạy cảm.
- Job chạy mã do người dùng cung cấp.
- Công cụ quản trị và automation.
- Mức độ tin cậy của nguồn image hoặc pipeline.

### 7.2. Namespace không thay thế network isolation

Namespace giúp phân chia object và RBAC scope, nhưng Pod vẫn có thể giao tiếp qua network nếu CNI và NetworkPolicy không giới hạn. Cần kết hợp RBAC, NetworkPolicy, Pod Security, admission và node isolation theo threat model.

### 7.3. Namespace owner và quyền tạo ServiceAccount

Quyền tạo ServiceAccount có thể ảnh hưởng tới trust model, đặc biệt khi cloud federation cho phép ServiceAccount có tên/namespace cụ thể nhận cloud role. Người có quyền tạo hoặc thay đổi workload trong namespace có thể tìm cách sử dụng identity đã được liên kết.

Giới hạn quyền tạo, sửa và xóa ServiceAccount; bảo vệ annotation dùng cho federation; audit thay đổi; không xem tên ServiceAccount là một ranh giới đủ mạnh nếu principal có thể thay workload hoặc object liên quan.

## 8. Workload identity với cloud provider

ServiceAccount trong Kubernetes có thể được liên kết với danh tính cloud để Pod truy cập tài nguyên ngoài cluster mà không cần lưu access key dài hạn trong image hoặc Secret.

### 8.1. Nguyên tắc chung

Một mô hình workload identity thường gồm:

1. Kubernetes phát hành token cho ServiceAccount.
2. Token có issuer, subject và audience được xác định.
3. Cloud identity provider tin cậy issuer của cluster.
4. Trust policy giới hạn subject tới ServiceAccount và namespace cụ thể.
5. Workload đổi token lấy credential cloud tạm thời.
6. Cloud IAM policy giới hạn action và resource mà workload được truy cập.

Cần bảo vệ cả phía Kubernetes và cloud. Nếu attacker có thể tạo Pod với ServiceAccount được liên kết, họ có thể sử dụng cloud identity ngay cả khi không có quyền trực tiếp trên cloud IAM.

### 8.2. AWS EKS

Amazon EKS hỗ trợ mô hình IAM Roles for Service Accounts (IRSA) thông qua OIDC provider của cluster. Một ServiceAccount có thể được liên kết với IAM role; Pod sử dụng token web identity để nhận temporary credentials từ STS.

Rà soát:

- OIDC issuer của cluster và provider trust.
- Subject condition gắn đúng namespace và ServiceAccount.
- Audience đúng theo cấu hình STS.
- Annotation liên kết role có được kiểm soát không.
- IAM role có quyền tối thiểu không.
- Pod có thể truy cập node instance profile ngoài ý muốn không.
- Có kiểm soát IMDS và đường lấy credential từ node không.

### 8.3. Google Kubernetes Engine

GKE hỗ trợ Workload Identity Federation for GKE để workload dùng Kubernetes ServiceAccount liên kết với Google Cloud IAM principal hoặc service account theo cấu hình. Cần kiểm tra workload identity pool, provider, subject mapping, IAM binding và quyền impersonation.

Rà soát:

- Cluster và workload identity pool đúng môi trường.
- Namespace và Kubernetes ServiceAccount mapping chính xác.
- PrincipalSet hoặc member binding không quá rộng.
- Cloud IAM role chỉ cấp quyền cần thiết.
- Workload không thể dùng danh tính của workload khác.
- Thay đổi annotation hoặc binding được audit.

### 8.4. Azure Kubernetes Service

AKS có thể dùng Microsoft Entra Workload ID để federation token từ Kubernetes ServiceAccount với managed identity hoặc ứng dụng trong Entra. Cần giới hạn federated identity credential theo issuer, subject và audience.

Rà soát:

- OIDC issuer của cluster.
- Federated credential subject tương ứng đúng namespace và ServiceAccount.
- Audience đúng cấu hình.
- Azure role assignment có scope nhỏ nhất.
- ServiceAccount annotation và Pod label được kiểm soát.
- Workload không thể dùng managed identity khác.

### 8.5. Không dùng chung cloud identity

Tạo cloud identity riêng cho workload và nhiệm vụ. Một ServiceAccount không nên có quyền vừa đọc dữ liệu khách hàng, vừa triển khai cluster, vừa sửa IAM. Tách identity giúp thu hẹp phạm vi khi một ứng dụng bị xâm phạm.

## 9. Admission policy và Pod security

RBAC kiểm soát ai có thể gọi API action, còn admission control có thể kiểm tra object trước khi được lưu. Đây là lớp quan trọng để ngăn workload dùng ServiceAccount không phù hợp.

### 9.1. Policy cho ServiceAccount

Có thể đặt quy tắc:

- Workload phải khai báo ServiceAccount cụ thể.
- Chỉ workload được phê duyệt mới dùng ServiceAccount đặc quyền.
- Không dùng default ServiceAccount cho workload production.
- Không tự động mount token nếu không cần.
- ServiceAccount được federation phải có owner và annotation theo allowlist.
- Pod không được chạy với host namespace hoặc hostPath trái policy.
- Workload nhạy cảm phải chạy non-root và có security context phù hợp.

### 9.2. Pod Security Standards

Pod Security Standards cung cấp các profile như privileged, baseline và restricted. Profile restricted giúp giảm một số quyền runtime như chạy privileged, dùng host namespaces hoặc capability không cần thiết.

Pod Security không thay thế RBAC. Một Pod non-root vẫn có thể nhận ServiceAccount có quyền đọc Secret hoặc sửa resource. Cần đánh giá cả cấu hình Pod và quyền identity.

### 9.3. Admission controllers và policy engine

Kubernetes có thể dùng validating/mutating admission webhook hoặc policy engine để kiểm tra workload. Policy cần được version hóa, test và triển khai thận trọng để tránh chặn nhầm workload hợp lệ hoặc cho phép ngoại lệ quá rộng.

Ghi nhận policy nào kiểm soát:

- ServiceAccount được sử dụng.
- Token automount.
- Image registry và digest.
- Privileged mode, capabilities và hostPath.
- Namespace và workload labels.
- Annotation liên kết cloud identity.
- Resource requests/limits và security context.

## 10. Secret và ServiceAccount

ServiceAccount token và application secret là hai loại credential khác nhau. Không nên dùng một cơ chế để thay thế cơ chế kia.

### 10.1. Secret không tự gắn quyền RBAC

Một Pod có thể mount Secret được khai báo trong Pod spec nếu quyền tạo Pod và policy cho phép. Việc workload không có quyền get Secret qua API không có nghĩa nó không thể đọc Secret đã mount.

Rà soát:

- Ai có thể tạo Pod tham chiếu Secret?
- Secret có được mount vào container cần thiết không?
- Secret có được inject qua environment và có thể lộ trong debug không?
- Có external secret store hoặc CSI driver không?
- Có quyền đọc Secret ở API server không?
- Secret có được mã hóa at rest và audit không?

### 10.2. Không lưu token trong image

Không COPY token, kubeconfig hoặc credential vào image. Image thường được chia sẻ qua registry và có vòng đời dài hơn Pod; token trong image có thể bị lộ cho mọi người có quyền pull.

### 10.3. Rotation và revocation

Credential cần có vòng đời, thời hạn và quy trình thu hồi. Với projected token, để kubelet và client xử lý refresh theo cơ chế được hỗ trợ; ứng dụng không nên cache token vô thời hạn. Với cloud credential tạm thời, sử dụng refresh flow an toàn và giới hạn quyền.

Khi nghi lộ token, xác định issuer, audience, ServiceAccount, Pod và resource có thể truy cập; sau đó thu hồi hoặc vô hiệu credential theo khả năng của cluster/provider, xóa workload bị xâm phạm và kiểm tra audit log.

## 11. Quyền quản trị và các thao tác nhạy cảm

Các thao tác sau có thể thay đổi danh tính hoặc quyền hiệu lực:

- Tạo, sửa hoặc xóa ServiceAccount.
- Thay annotation hoặc label được dùng trong workload identity.
- Tạo token thông qua TokenRequest API.
- Tạo hoặc sửa Role, ClusterRole và binding.
- Tạo Pod/Deployment/Job với ServiceAccount cụ thể.
- Exec hoặc attach vào Pod.
- Đọc Secret hoặc sửa Pod spec.
- Thay admission webhook hoặc policy.
- Sửa OIDC issuer, cloud federation hoặc IAM binding.

Nên tách quyền quản trị identity khỏi quyền triển khai workload. Các thay đổi đặc quyền cần approval, audit và quy trình rollback. Không cho ứng dụng tự sửa policy hoặc tạo ServiceAccount mới có quyền rộng.

## 12. ServiceAccount inventory

Inventory cần liên kết ServiceAccount với Pod, owner, RBAC và cloud identity. Nếu chỉ lưu danh sách tên SA, tổ chức sẽ không biết danh tính đó được dùng ở đâu và có thể truy cập tài nguyên gì.

### 12.1. Trường thông tin nên có

| Trường | Mục đích |
|---|---|
| Cluster | Cluster chứa ServiceAccount |
| Namespace | Namespace sở hữu |
| Name | Tên ServiceAccount |
| UID | Định danh object hiện tại |
| Owner | Team hoặc service chịu trách nhiệm |
| Purpose | Nhiệm vụ của workload |
| Workloads | Pod, Deployment, Job, CronJob sử dụng |
| Automount | Trạng thái tự động mount token |
| Token type | Projected/bound hoặc legacy Secret |
| Audience/issuer | Bên nhận token và nguồn phát hành |
| RBAC bindings | RoleBinding/ClusterRoleBinding |
| Effective permissions | Action, resource và scope hiệu lực |
| Cloud identity | IAM role, managed identity hoặc principal liên kết |
| Secret access | Secret được mount hoặc đọc qua API |
| Namespace trust | Nhóm workload và mức độ tin cậy |
| Last used | Hoạt động gần nhất nếu có telemetry |
| Last reviewed | Ngày rà soát |
| Status | Active, deprecated hoặc unused |

Không lưu token hoặc private key vào inventory. Lưu reference, UID và metadata cần thiết để truy vết.

### 12.2. Ví dụ inventory

~~~yaml
service_account:
  cluster: prod-cluster-a
  namespace: billing
  name: invoice-worker
  owner: billing-platform
  purpose: parse-approved-invoice
  automount_service_account_token: false
  token:
    type: projected
    audience: cloud-workload-identity
  rbac:
    bindings:
      - role: invoice-config-reader
        scope: namespace
  cloud_identity:
    provider: workload-federation
    principal: invoice-worker-prod
    permissions:
      - object.read: billing-quarantine/job-scoped
      - object.write: billing-results/job-scoped
  status: active
~~~

Giá trị chỉ minh họa. Inventory thực tế cần được đối chiếu với API server, cloud IAM và workload đang chạy.

## 13. Audit và giám sát ServiceAccount

Audit log của Kubernetes API server và cloud provider giúp theo dõi việc sử dụng danh tính, cấp token, thay đổi RBAC và truy cập tài nguyên.

### 13.1. Sự kiện cần ghi

- Tạo, sửa và xóa ServiceAccount.
- TokenRequest hoặc yêu cầu cấp token.
- Tạo/sửa Role, ClusterRole và binding.
- Tạo hoặc sửa Pod với serviceAccountName.
- Thay đổi automountServiceAccountToken.
- Đọc Secret hoặc tạo Pod tham chiếu Secret.
- Exec/attach vào Pod.
- Thay đổi annotation phục vụ workload identity.
- Cloud token exchange, assume role hoặc managed identity use.
- Quyền truy cập tài nguyên cloud bằng workload principal.

### 13.2. Context hữu ích

- Username và groups đã xác thực.
- Namespace, ServiceAccount name và UID.
- Pod UID, workload owner và node.
- API verb, resource, subresource và response code.
- Source IP và user agent theo policy.
- Audience và issuer khi có thể ghi an toàn.
- Cloud principal, role/session và resource đích.
- Correlation ID, deployment revision hoặc ticket.

Không ghi token nguyên văn hoặc secret. Audit log cần có access control, retention và khả năng chống sửa/xóa trái phép.

### 13.3. Dấu hiệu bất thường

- Pod mới sử dụng ServiceAccount đặc quyền.
- ServiceAccount được gắn vào workload từ namespace hoặc owner bất thường.
- Tăng đột biến TokenRequest.
- Workload truy cập resource ngoài baseline.
- RoleBinding mới cấp quyền secrets, pods/exec hoặc RBAC administration.
- ServiceAccount token được sử dụng từ địa chỉ hoặc workload không mong đợi.
- Thay đổi federation annotation hoặc trust condition.
- Một ServiceAccount không còn owner vẫn được sử dụng.
- Pod có token mount dù ứng dụng không cần gọi API.

Kết hợp Kubernetes audit, cloud audit, network flow và runtime telemetry để phân biệt hoạt động triển khai hợp lệ với hành vi chiếm dụng danh tính.

## 14. Quy trình thiết kế ServiceAccount an toàn

### Bước 1: Xác định workload và nhu cầu identity

Xác định workload nào cần gọi Kubernetes API hoặc cloud API. Nếu không cần, tắt automount token. Không tạo ServiceAccount chỉ vì mọi Pod đều có một mặc định.

### Bước 2: Tạo danh tính riêng

Tạo ServiceAccount theo workload, namespace và môi trường. Đặt tên có ý nghĩa, owner và purpose. Không dùng default cho workload đặc quyền.

### Bước 3: Chọn token và audience

Ưu tiên token bound/projected ngắn hạn. Chọn audience phù hợp với API hoặc federation provider. Tránh token legacy dài hạn nếu không có lý do tương thích.

### Bước 4: Gán RBAC tối thiểu

Dùng Role/RoleBinding trong namespace khi đủ. Chỉ dùng ClusterRole/ClusterRoleBinding khi cần quyền cluster-scope. Review verbs nhạy cảm, wildcard và group binding.

### Bước 5: Liên kết cloud identity nếu cần

Ràng buộc issuer, subject, namespace, ServiceAccount và audience. Cấp cloud permission theo resource và action cụ thể.

### Bước 6: Bảo vệ Pod spec và namespace

Giới hạn ai có thể tạo workload với ServiceAccount đó. Dùng admission policy, Pod Security và NetworkPolicy phù hợp. Không để namespace có nhiều mức tin cậy chia sẻ role đặc quyền.

### Bước 7: Kiểm thử

Kiểm tra token mount, allow/deny RBAC, cloud federation, quyền tạo Pod, token minting và các đường leo thang. Kiểm thử cả workload hợp lệ và principal không được phép.

### Bước 8: Giám sát và review

Ghi audit, theo dõi sử dụng, review quyền và xóa identity không còn cần. Khi workload đổi owner hoặc bị decommission, thu hồi binding và cloud trust tương ứng.

## 15. Kiểm thử bảo mật ServiceAccount

Chỉ kiểm thử cluster, namespace và workload được phê duyệt. Dùng test ServiceAccount và namespace riêng; không thử lấy token hoặc leo thang trên production ngoài phạm vi.

### 15.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Default SA | Pod không chỉ định ServiceAccount | Không nhận quyền nhạy cảm ngoài policy |
| Automount | Workload không cần API token | Token không được mount |
| Token audience | Token có audience sai | API/provider từ chối |
| Token expiry | Token hết hạn | Không được chấp nhận |
| Namespace | Pod dùng ServiceAccount namespace khác | API validation từ chối |
| RBAC allow | SA gọi action nghiệp vụ cần thiết | Được phép |
| RBAC deny | SA thử action ngoài nhiệm vụ | Bị từ chối |
| Secret access | SA không cần đọc Secret | API access bị từ chối |
| Pod creation | Principal không được phép tạo workload đặc quyền | Bị chặn |
| TokenRequest | Principal không được mint token SA khác | Bị chặn |
| RBAC escalation | Principal sửa binding hoặc role đặc quyền | Bị chặn và audit |
| Impersonation | Principal impersonate SA khác | Bị từ chối |
| Exec/attach | Người không có quyền truy cập Pod | Bị từ chối |
| Cloud federation | Subject/issuer/audience không đúng | Không nhận cloud credential |
| Cloud scope | Workload truy cập resource ngoài allowlist | Cloud IAM từ chối |
| Admission | Pod dùng SA không được phê duyệt | Admission từ chối |
| Audit | SA tạo request hoặc policy change | Có event truy vết |
| Decommission | SA không còn được dùng | Binding và trust được thu hồi |

### 15.2. Kiểm tra quyền hiệu lực

Có thể dùng các công cụ kiểm tra quyền của Kubernetes như kubectl auth can-i với impersonation trong môi trường được phép, kết hợp đọc RoleBinding, ClusterRoleBinding và policy. Cần hiểu rằng một câu trả lời can-i không thay thế đánh giá mọi admission, resource policy hoặc cloud identity.

Ví dụ lệnh kiểm tra quyền ở môi trường thử nghiệm:

~~~bash
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:billing:invoice-worker \
  --namespace=billing

kubectl auth can-i list secrets \
  --as=system:serviceaccount:billing:invoice-worker \
  --namespace=billing
~~~

Lệnh impersonation yêu cầu quyền phù hợp và chỉ nên dùng bởi người kiểm thử được ủy quyền. Kết quả mong đợi là quyền đọc ConfigMap được cấp nếu cần, còn quyền list Secret bị từ chối nếu workload không có nhu cầu.

### 15.3. Kiểm thử attack path

Vẽ đường đi từ principal có quyền tạo Pod tới ServiceAccount nhạy cảm. Kiểm tra các bước: tạo workload, chọn SA, mount token, gọi API, đọc Secret hoặc nhận cloud credential. Xác định guardrail cụ thể chặn từng cạnh và lưu bằng chứng.

## 16. Xử lý sự cố ServiceAccount bị lạm dụng

Khi phát hiện token hoặc ServiceAccount bị sử dụng trái phép:

1. Xác định cluster, namespace, ServiceAccount, UID và Pod liên quan.
2. Xác định token type, issuer, audience và thời điểm phát hành nếu có.
3. Tìm TokenRequest, Pod creation, exec, Secret access và RBAC changes trong audit log.
4. Xác định quyền Kubernetes và cloud hiệu lực của danh tính.
5. Cách ly workload hoặc namespace theo quy trình.
6. Thu hồi cloud trust hoặc credential tạm thời theo khả năng provider.
7. Xóa hoặc thay Pod bị xâm phạm; xử lý token và binding theo cơ chế cluster.
8. Kiểm tra resource đã bị đọc, thay đổi hoặc xóa.
9. Kiểm tra principal nào có thể tạo lại Pod hoặc cấp token.
10. Khôi phục RBAC và trust policy từ cấu hình đã xác minh.
11. Bảo toàn audit log, manifest, image digest và runtime evidence.
12. Cập nhật inventory, owner và biện pháp ngăn tái diễn.

Không chỉ xóa Pod bị xâm phạm rồi coi sự cố đã kết thúc. Cần tìm nguồn quyền đã cho phép tạo Pod, truy cập token hoặc thay đổi binding.

## 17. Những sai lầm thường gặp

- **Dùng default ServiceAccount cho mọi workload:** quyền bị gom và khó kiểm soát.
- **Tự động mount token ở mọi Pod:** tạo credential không cần thiết.
- **Cấp ClusterRole rộng cho ứng dụng:** workload có thể tác động tới nhiều namespace hoặc cluster resource.
- **Cấp quyền list/get secrets:** có thể làm lộ credential của nhiều workload.
- **Cho phép tạo Pod tùy ý trong namespace nhạy cảm:** principal có thể chọn ServiceAccount đặc quyền.
- **Cho phép tạo token thay mặt SA khác:** mở đường lấy danh tính workload.
- **Dùng token legacy dài hạn:** tăng cửa sổ lạm dụng và khó thu hồi.
- **Không giới hạn audience:** token có thể được chấp nhận ngoài mục đích.
- **Dùng chung ServiceAccount giữa nhiều ứng dụng:** tăng blast radius và làm audit khó.
- **Chỉ kiểm tra RBAC:** bỏ qua quyền đọc Secret qua volume, exec và cloud federation.
- **Coi namespace là ranh giới tuyệt đối:** bỏ qua network, node, admission và quyền quản trị.
- **Không bảo vệ annotation federation:** workload có thể được liên kết với cloud identity ngoài dự kiến.
- **Không review binding cũ:** ServiceAccount không còn owner vẫn giữ quyền.

## 18. Checklist thiết kế và vận hành

Trước khi triển khai workload trên Kubernetes, hãy kiểm tra:

- [ ] Mỗi workload có owner và mục đích ServiceAccount rõ ràng.
- [ ] Workload không cần Kubernetes API đã tắt automount token.
- [ ] Không dùng default ServiceAccount cho workload nhạy cảm.
- [ ] Token dùng projected/bound mechanism và thời hạn phù hợp.
- [ ] Audience và issuer đúng với API/provider nhận token.
- [ ] Token không xuất hiện trong image, source, log hoặc artifact.
- [ ] ServiceAccount được tách theo workload, namespace và môi trường.
- [ ] RBAC chỉ cấp action/resource cần thiết.
- [ ] RoleBinding được ưu tiên thay ClusterRoleBinding khi đủ.
- [ ] Không có wildcard hoặc group binding quá rộng ngoài policy.
- [ ] Quyền secrets, pods/exec, serviceaccounts/token, bind, escalate và impersonate được review.
- [ ] Quyền tạo/sửa Pod và controller được kiểm soát.
- [ ] Admission policy giới hạn ServiceAccount được sử dụng.
- [ ] Pod Security và NetworkPolicy được áp dụng theo threat model.
- [ ] Cloud federation ràng buộc issuer, subject, audience và permission scope.
- [ ] Metadata service và node identity không bị workload không tin cậy truy cập.
- [ ] Kubernetes và cloud audit log được tập trung và bảo vệ.
- [ ] Inventory liên kết SA với Pod, RBAC, cloud identity và owner.
- [ ] Có quy trình rotation, revocation và decommission.
- [ ] Có kiểm thử allow/deny và attack path trong phạm vi được phép.

## 19. Ví dụ thực hành: ServiceAccount cho invoice worker

Giả sử một nền tảng Kubernetes có invoice API nhận tài liệu và worker xử lý hóa đơn. Worker chỉ cần đọc một object đầu vào, ghi kết quả và gửi trạng thái qua queue. Nó không cần quyền quản trị cluster.

### 19.1. Tạo ServiceAccount riêng

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-worker
  namespace: billing
automountServiceAccountToken: false
~~~

Nếu worker cần gọi cloud API thông qua workload identity, cấu hình token projected với audience được cloud provider yêu cầu. Không tự động bật Kubernetes API token nếu worker không cần gọi API server.

### 19.2. Cấp RBAC tối thiểu

Nếu worker cần đọc một ConfigMap cấu hình, cấp Role và RoleBinding riêng trong namespace. Không cấp quyền đọc Secret toàn namespace, sửa Deployment hoặc tạo RoleBinding.

### 19.3. Liên kết cloud identity

Trust policy chỉ chấp nhận subject tương ứng với ServiceAccount invoice-worker trong namespace billing và audience đã cấu hình. Cloud permission chỉ cho phép đọc object quarantine theo job scope và ghi object kết quả.

### 19.4. Giới hạn người có thể sử dụng identity

- Chỉ pipeline hoặc nhóm triển khai được phê duyệt mới sửa workload template.
- Admission policy chỉ cho workload invoice-worker đã xác định sử dụng ServiceAccount này.
- Người dùng thông thường không có quyền tạo Pod tùy ý trong namespace billing.
- Không cho workload khác sửa annotation hoặc federation mapping.
- Token chỉ được mount vào container worker cần dùng.

### 19.5. Kiểm thử

- Pod không có nhu cầu Kubernetes API không được mount token tự động.
- Principal ngoài pipeline không thể tạo Pod dùng invoice-worker.
- ServiceAccount không thể đọc Secret hoặc sửa RBAC.
- Token có audience sai không nhận cloud credential.
- Cloud role không thể đọc bucket hoặc tenant ngoài phạm vi.
- Audit log liên kết request với ServiceAccount, Pod và cloud principal.
- Khi worker decommission, binding và federation trust được thu hồi.

Ví dụ này cho thấy bảo vệ ServiceAccount cần phối hợp Kubernetes RBAC, Pod creation policy, token management và cloud IAM. Chỉ giới hạn quyền trong một lớp là chưa đủ nếu một lớp khác vẫn cho phép workload sử dụng danh tính đặc quyền.

## 20. Tự kiểm tra

1. ServiceAccount khác user identity như thế nào?
2. Vì sao cần tắt automountServiceAccountToken với workload không gọi Kubernetes API?
3. Projected/bound token có ưu điểm gì so với token Secret dài hạn?
4. Audience giúp giới hạn token được sử dụng ở đâu?
5. Quyền tạo Pod có thể dẫn tới việc sử dụng ServiceAccount đặc quyền ra sao?
6. Vì sao quyền create trên serviceaccounts/token cần được kiểm soát?
7. Namespace có phải là ranh giới bảo mật hoàn chỉnh không? Vì sao?
8. Workload identity federation cần ràng buộc những thuộc tính nào?
9. Cần kiểm tra những đường quyền nào ngoài RBAC trực tiếp?

ServiceAccount là danh tính của workload trong Kubernetes và thường là cầu nối tới quyền trong cluster hoặc cloud. Thiết kế an toàn tạo identity riêng, hạn chế token, dùng audience đúng, tắt automount khi không cần, cấp RBAC tối thiểu và kiểm soát ai có thể tạo workload sử dụng identity đó. Khi kết hợp admission policy, namespace isolation, cloud federation, audit và inventory, tổ chức có thể giảm khả năng token bị lạm dụng và ngăn một workload trở thành đường leo thang tới tài nguyên nhạy cảm.
