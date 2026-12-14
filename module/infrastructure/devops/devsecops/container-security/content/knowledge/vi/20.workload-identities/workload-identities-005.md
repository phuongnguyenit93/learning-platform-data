# RBAC cho quyền đọc, sửa và tạo tài nguyên

## 1. Vì sao RBAC là lớp bảo vệ danh tính workload?

Một container đã dùng image được ký, quét lỗ hổng và chạy với UID không phải root vẫn có thể trở thành đường tấn công vào Kubernetes nếu ServiceAccount của nó được cấp quyền quá rộng. Một lỗ hổng trong API frontend có thể bị khai thác để lấy token Kubernetes được mount trong Pod, rồi gọi API server theo quyền của ServiceAccount. Nếu danh tính đó được đọc mọi Secret, sửa Deployment hoặc tạo Pod đặc quyền, kẻ tấn công có thể ảnh hưởng tới những workload khác mà không cần chiếm quyền root ở node.

**Role-Based Access Control (RBAC)** xác định một **chủ thể (subject)** được thực hiện **hành động (verb)** nào trên **tài nguyên (resource)** trong **phạm vi (scope)** nào. Trong Kubernetes, danh tính workload thường là **ServiceAccount**. RBAC giúp phân biệt rõ việc **đọc**, **sửa** và **tạo** tài nguyên, thay vì gán một role có toàn quyền vì ứng dụng cần gọi API.

Bài **RBAC cho quyền đọc, sửa và tạo tài nguyên**, thuộc chương **Danh tính workload** của module **DEVSECOPS_CONTAINER_SECURITY**, tiếp nối những lớp phòng vệ build/image/SBOM/registry, secrets, Pod Security, runtime hardening và network segmentation. **RBAC không thay thế các lớp đó**: nó quyết định quyền của danh tính tại Kubernetes API, không tự hạn chế mọi syscall trong container, đường tới database hay quyền truy cập file trên node.

**Mục tiêu học tập:**

1. Giải thích luồng API authentication → authorization (RBAC) → admission và vai trò ServiceAccount token.
2. Phân biệt **Role**, **ClusterRole**, **RoleBinding**, **ClusterRoleBinding** và cách quyền được cộng gộp.
3. Thiết kế quyền **get/list/watch**, **create**, **update/patch**, **delete**, quyền trên subresource và giới hạn bằng **resourceNames**.
4. Nhận diện quyền nhạy cảm dẫn tới leo thang đặc quyền: **secrets**, **pods/exec**, **pods/portforward**, **serviceaccounts/token**, **nodes/proxy**, **roles/clusterroles** và workload mutation.
5. Thực hành tạo các ServiceAccount đọc, sửa và tạo ConfigMap riêng biệt; chứng minh quyền hợp lệ và quyền bị từ chối.
6. Thực hành gắn ServiceAccount tối thiểu cho Pod, kiểm tra token được mount hay không và giới hạn quyền thực tế.
7. Lập ma trận quyền, audit, policy gate, kiểm thử âm và runbook khi token/RoleBinding bị lộ hoặc bị cấp sai.

**Phạm vi thực hành:** Các lệnh chỉ dành cho cluster test/staging, namespace do người học tự tạo và principal có quyền quản trị phạm vi lab. Không áp dụng mẫu RoleBinding, impersonation hoặc cleanup lên production khi chưa có phê duyệt. Không tạo token dài hạn, không in bearer token/Secret ra log.

## 2. Luồng bảo mật khi Pod gọi Kubernetes API

Một request từ workload đi qua nhiều bước, mỗi bước kiểm tra một vấn đề khác nhau:

~~~mermaid
sequenceDiagram
    participant P as Pod / workload
    participant S as ServiceAccount token
    participant A as Kubernetes API server
    participant R as RBAC authorizer
    participant D as Admission policy
    participant E as Kubernetes state
    P->>S: Đọc credential được cấp khi cần
    P->>A: HTTPS request kèm token
    A->>A: Authentication: xác định identity
    A->>R: Authorization: verb/resource/namespace?
    R-->>A: Allow hoặc No opinion/deny
    A->>D: Mutating/Validating admission (với request phù hợp)
    D-->>A: Allow hoặc reject
    A->>E: Thực hiện API operation được chấp nhận
    A-->>P: Kết quả hoặc lỗi 401/403/validation
~~~

**Lưu ý:** Sơ đồ là mô hình rút gọn. Một request đọc thường không chạy các admission plugin theo cùng cách với thao tác tạo/sửa. Kubernetes có thể cấu hình nhiều authorizer; RBAC không phải lúc nào cũng là authorizer duy nhất. Việc một request được RBAC cho phép **chưa chứng minh** đã qua admission, quota, validation, storage hoặc kết nối mạng.

### 2.1. ServiceAccount không phải Linux user

ServiceAccount là **Kubernetes API identity**, thường được biểu diễn như:

~~~text
system:serviceaccount:<namespace>:<serviceaccount-name>
~~~

Ví dụ ServiceAccount **report-reader** ở namespace **orders** có username **system:serviceaccount:orders:report-reader**. UID/GID của tiến trình bên trong container (ví dụ 10001) là danh tính Linux filesystem **khác** với ServiceAccount. Chạy container non-root không tự thu hồi quyền **get secrets** của ServiceAccount; ngược lại, một Pod có token ServiceAccount ít quyền cũng không tự bảo vệ kernel khỏi container privileged.

ServiceAccount thường thuộc nhóm **system:serviceaccounts** và **system:serviceaccounts:<namespace>** cùng nhóm authenticated khi xác thực. Cấp quyền cho nhóm rộng như **system:serviceaccounts** có thể vô tình mở quyền cho rất nhiều Pod.

### 2.2. Token gắn danh tính và có audience/vòng đời

Các cluster Kubernetes hiện đại thường sử dụng **projected, bound ServiceAccount tokens** được phát qua TokenRequest API và có thời hạn, audience, binding theo đối tượng theo cơ chế hỗ trợ. Kubelet có thể làm mới token được mount trong volume theo vòng đời. **Không hardcode hoặc copy token vào image, ConfigMap, Git, CI logs hay Kubernetes Secret thủ công** để làm API client.

Các token legacy không hết hạn có thể vẫn tồn tại ở cluster cũ hoặc cấu hình đặc biệt; cần inventory và loại bỏ theo quy trình. Mặc định ServiceAccount **default** của namespace thường có quyền API rất ít, nhưng RoleBinding/ClusterRoleBinding bổ sung có thể làm thay đổi điều đó. Không dựa vào tên **default** để kết luận quyền an toàn.

### 2.3. Tên tài nguyên không phải một danh tính mạnh

Một Pod trong namespace có thể chọn **serviceAccountName** theo PodSpec nếu người tạo Pod được phép và không có cơ chế ràng buộc bổ sung. Do đó người có quyền **tạo Pod** có thể gián tiếp tận dụng các ServiceAccount mạnh trong cùng namespace bằng cách tạo Pod sử dụng chúng. Kubernetes RBAC thông thường **không** tự có cơ chế “use service account X” giới hạn riêng cho việc chọn **serviceAccountName** trên Pod.

Hệ quả: cấp quyền **create pods**, **create jobs** hoặc **update deployments** cho workload/CI cần được xem xét như một quyền có thể ảnh hưởng **PodSpec** và danh tính runtime, không chỉ là quyền thay một YAML vô hại. Kết hợp admission policy, chia namespace theo mức tin cậy và bảo vệ ServiceAccount mạnh.

## 3. Bốn đối tượng RBAC cần phân biệt

| Đối tượng | Phạm vi tồn tại | Chức năng |
| --- | --- | --- |
| **Role** | Namespace | Mô tả các quy tắc quyền trên tài nguyên namespace và một số quy tắc phù hợp |
| **ClusterRole** | Cluster | Mô tả quyền cluster-scoped, namespace-scoped có thể tái sử dụng và non-resource URL |
| **RoleBinding** | Namespace | Gán một Role **hoặc ClusterRole** cho subject, có hiệu lực trong namespace của Binding |
| **ClusterRoleBinding** | Cluster | Gán ClusterRole cho subject ở phạm vi toàn cluster hoặc tài nguyên cluster-scoped phù hợp |

**Điểm cần ghi nhớ:** Một **RoleBinding tham chiếu ClusterRole** không biến nó thành cấp quyền trên mọi namespace. Phạm vi áp dụng vẫn là namespace của RoleBinding. Ngược lại, **ClusterRoleBinding** có thể làm các quyền namespace-scoped áp dụng trên mọi namespace — đây là chỗ thường xảy ra overprivilege.

### 3.1. Cấu trúc của một rule

~~~yaml
apiGroups: [""]
resources: ["configmaps"]
verbs: ["get", "list"]
~~~

- **apiGroups:** Nhóm API của tài nguyên; core API group là chuỗi rỗng **""**. Với Deployment thường là **apps**, với NetworkPolicy là **networking.k8s.io**.
- **resources:** Loại resource ở dạng plural của Kubernetes API, ví dụ **pods**, **secrets**, **configmaps**, **deployments**, **jobs**.
- **verbs:** Các hành động API cho phép. Kubernetes phân biệt **get** với **list** và **patch** với **update**.
- **resourceNames:** Tùy chọn giới hạn theo tên cho các thao tác mà API/authorizer hỗ trợ; có giới hạn quan trọng ở mục 5.

### 3.2. Namespace và cluster scope

- **pods**, **configmaps**, **secrets**, **deployments**, **jobs**, **roles**, **rolebindings** là các ví dụ resource namespace-scoped.
- **nodes**, **namespaces**, **persistentvolumes**, **clusterroles**, **clusterrolebindings** là ví dụ cluster-scoped.
- Cần tra API discovery để xác định chính xác group/resource/subresource trên phiên bản đang chạy, không suy luận chỉ từ tên đường dẫn.
- Một **Role** không cấp quyền đọc/sửa các đối tượng cluster-scoped như Node trên toàn cluster; dùng ClusterRole được ràng buộc phù hợp và xem xét phạm vi đặc quyền trước khi cấp.

### 3.3. RoleBinding ví dụ tối thiểu

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-reader
  namespace: orders
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-reader-configmaps
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: orders-reader
    namespace: orders
roleRef:
  kind: Role
  name: config-reader
  apiGroup: rbac.authorization.k8s.io
~~~

Đây là mẫu lý thuyết; namespace **orders** phải tồn tại và có policy phù hợp trước khi áp dụng. Nó **không** cấp quyền đọc Secrets, sửa ConfigMap hoặc tạo Pod. Subject được chỉ rõ namespace; sai namespace của subject là lỗi thường gặp khi sao chép YAML.

**roleRef là immutable** sau khi tạo Binding. Nếu muốn chuyển sang Role khác, thông thường cần thay Binding bằng quy trình thay đổi thích hợp; không dựa vào việc patch tùy tiện field này.

## 4. Verbs: quyền đọc, sửa, tạo và xóa khác nhau thế nào?

| Verb | Ý nghĩa | Nguy cơ/điểm kiểm soát |
| --- | --- | --- |
| **get** | Đọc một đối tượng được xác định | Có thể lộ payload, metadata, thông tin nhạy cảm |
| **list** | Liệt kê một tập đối tượng cùng payload trong phản hồi | Dễ thu thập hàng loạt dữ liệu, thường rộng hơn get một tên |
| **watch** | Theo dõi thay đổi resource liên tục | Có thể nhìn nội dung object/event theo thời gian |
| **create** | Tạo resource mới | Tùy loại resource, có thể tạo workload, token request, policy hoặc dữ liệu nhạy cảm |
| **update** | Thay thế/cập nhật resource bằng thao tác API update | Có thể sửa nhiều field, chịu resourceVersion/concurrency |
| **patch** | Sửa một phần resource theo cơ chế patch | Ít payload gửi lên hơn không đồng nghĩa ít quyền tác động |
| **delete** | Xóa một object | Nguy cơ downtime, mất dữ liệu hoặc thay chính sách |
| **deletecollection** | Xóa tập resource | Phạm vi rộng; tránh nếu không cần |
| **bind** | Liên quan ràng buộc role có quyền người tạo chưa giữ | Nguy cơ leo thang RBAC, phải hạn chặt |
| **escalate** | Cho phép tạo/sửa Role/ClusterRole vượt quyền hiện có trong cơ chế bảo vệ RBAC | Nguy cơ trao đặc quyền vượt mức |
| **impersonate** | Gửi request dưới danh tính khác khi được cấp | Dùng để kiểm tra/admin nhưng cũng là quyền nhạy cảm |
| **approve/sign** | Thao tác đặc thù như phê duyệt/ký CertificateSigningRequest theo API | Có thể tạo certificate với danh tính/quyền nhạy cảm |

**Các verb được đánh giá cùng tài nguyên/subresource, không độc lập.** Có **patch configmaps** không đồng nghĩa **patch deployments**; **get pods** không đồng nghĩa **get pods/log** hay **create pods/exec**.

### 4.1. Đọc không phải quyền vô hại

Quyền **get/list/watch secrets** có thể làm lộ thông tin xác thực; trường **data** của Kubernetes Secret thường biểu diễn bằng Base64, **không phải mã hóa an toàn dành cho người đọc API**. Quyền đọc một ConfigMap cũng có thể lộ endpoint nội bộ, feature flag hoặc token nếu đội phát triển đặt nhầm secret vào đó.

- Cần đọc đúng một Secret? Xem xét **get** cùng **resourceNames** nếu bắt buộc và dùng cơ chế mount/projection phù hợp; tránh **list/watch**.
- Ứng dụng chỉ cần file cấu hình? Có thể mount ConfigMap qua PodSpec và bỏ quyền gọi API trực tiếp.
- Controller cần theo dõi tài nguyên? Có thể cần **list/watch**, nhưng phải giới hạn resource/namespace và audit các trường dữ liệu nó đọc.
- Không cấp **view** theo thói quen trước khi phân tích. Built-in **view** thường không bao gồm đọc Secret nhưng vẫn có thể nhiều quyền đọc không cần thiết.

### 4.2. Sửa bằng update/patch không phải cấp quyền vào một field

Kubernetes RBAC cấp quyền ở mức resource + verb (và tên khi được hỗ trợ), **không mặc định giới hạn field** trong PodSpec/Deployment. Nếu một CI role được **patch deployment web-api**, nó có thể thay image, command, environment, volumeMount, ServiceAccount hoặc nhiều field khác mà API cho phép — tùy admission và validation.

**Dùng admission policy** để ép CI chỉ đổi các field được duyệt, cấm privileged/hostPath, chỉ chọn image registry/digest cho phép, không gắn ServiceAccount mạnh. Không gọi quyền **patch** là an toàn hơn **update** chỉ vì patch payload ngắn.

### 4.3. Tạo resource có thể tạo tác động gián tiếp

Quyền **create pods** hoặc **create deployments** có thể cho phép chạy code trong cluster. Nếu namespace có ServiceAccount mạnh, node có quyền rộng hoặc chính sách runtime lỏng, người có quyền tạo Pod có thể dùng các khả năng đó để lấy thông tin hoặc ảnh hưởng tài nguyên khác. Vì vậy:

1. Giới hạn ai được create Pod/Job/Deployment.
2. Bật Pod Security Admission và admission policy về image/privileged/hostPath/ServiceAccount.
3. Hạn quyền của ServiceAccount trong namespace và chia namespace theo trust boundary.
4. Tách quyền deployment của CI khỏi quyền quản trị Secret/RBAC.
5. Có audit khi PodSpec thay đổi ở các trường nhạy cảm.

## 5. resourceNames: giới hạn theo tên, nhưng không giới hạn mọi thao tác

**resourceNames** có thể yêu cầu quyền chỉ trên một tên cụ thể:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: one-config-editor
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get", "update", "patch"]
~~~

Role này cho phép các hành động liệt kê trên **ConfigMap tên app-settings**, nhưng **không tự cấp create**. Cần hiểu ba giới hạn:

1. **Không thể giới hạn create theo tên bằng resourceNames.** Trong quá trình authorization của request create, tên tài nguyên có thể chưa được xác định theo cách cần cho điều kiện resourceNames; Kubernetes RBAC không dùng resourceNames để cho create một tên cụ thể. Nếu cần “chỉ được tạo ConfigMap tên X”, dùng admission/webhook hoặc quy trình kiểm soát riêng. Tránh đưa **create** vào cùng rule có **resourceNames** rồi kỳ vọng hoạt động.
2. **Không thể giới hạn deletecollection bằng resourceNames** theo cơ chế RBAC chuẩn.
3. Với **list/watch** bị ràng buộc bởi resourceNames, client cần gửi **field selector metadata.name=...** khớp tên được phép, nếu không authorization thường từ chối. Không dùng quyền get một object để suy rằng list mọi object được phép.

Ví dụ riêng về list một đối tượng theo tên:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: one-config-list
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["list", "watch"]
~~~

Client được cấp Role này phải thực hiện truy vấn với **metadata.name** đúng mục tiêu, ví dụ:

~~~bash
kubectl -n demo get configmaps \
  --field-selector metadata.name=app-settings
~~~

Nếu request không dùng selector đó, sẽ không thỏa rule **resourceNames**. Dùng các ví dụ này để giải thích policy, **không áp dụng lên namespace demo production**. Nếu một Role khác cấp **list** không hạn tên, quyền rộng hơn sẽ có hiệu lực do RBAC có tính cộng gộp.

## 6. Quyền trên subresource và non-resource URL

### 6.1. Subresources có tác dụng riêng

| Resource/subresource | Verb thường cần | Tình huống cần cảnh giác |
| --- | --- | --- |
| **pods/log** | **get** | Log có thể chứa token, dữ liệu cá nhân |
| **pods/exec** | **create** với cách gọi exec thông dụng | Chạy lệnh trong container, có thể đọc secret/mount |
| **pods/attach** | **create** với cách gọi attach thông dụng | Gắn vào tiến trình container |
| **pods/portforward** | **create** với cách gọi port-forward thông dụng | Mở đường qua API server đến Pod, có thể bypass dự định về publish service |
| **pods/ephemeralcontainers** | Thường **update/patch** theo API | Thêm debug container, nhạy cảm với quyền và Pod policy |
| **deployments/scale** | **get/update/patch** theo thao tác | Thay số replica, ảnh hưởng availability/cost |
| **serviceaccounts/token** | **create** cho TokenRequest | Có thể yêu cầu token cho ServiceAccount nếu được cấp quyền |
| **nodes/proxy** | Verb phù hợp request qua node proxy | Đường đặc quyền tới kubelet; không cấp rộng |
| **certificatesigningrequests/approval** | Verb approve/update theo API | Phê duyệt chứng thư có thể cấp danh tính mạnh |

Chi tiết giao thức/verb có thể khác giữa API version và client (ví dụ exec/port-forward qua các kiểu kết nối). Kiểm tra API request thực tế và audit; không mặc định **get pods** đã cho exec. 

Ví dụ Role đọc log của một Pod có tên cụ thể (cần kiểm chứng nhu cầu và cách ánh xạ tên):

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: one-pod-log-reader
  namespace: app-space
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    resourceNames: ["api-0"]
    verbs: ["get"]
~~~

Không dùng **resources: ["pods/*"]**, **verbs: ["*"]** hoặc **apiGroups: ["*"]** theo thói quen. Wildcard có thể bao gồm resource/subresource mới được thêm trong tương lai, làm thay đổi quyền hiệu lực sau nâng cấp cluster.

### 6.2. Non-resource URLs

Một số API endpoint không phải Kubernetes resource, ví dụ đường health/metadata của API server. **ClusterRole** có thể dùng **nonResourceURLs** cùng verbs tương ứng. Đây là phạm vi khác các rule **resources**; đừng sao chép wildcard **nonResourceURLs: ["*"]** vào role của ứng dụng.

### 6.3. Quyền RBAC không chi phối mọi giao diện quản trị

Một Pod có thể gọi **Docker socket** được mount, database bằng credential app hoặc node metadata qua mạng; Kubernetes RBAC không trực tiếp kiểm soát các đường đó. Đường trực tiếp tới kubelet hoặc host endpoint cũng cần firewall, authentication/authorization riêng và Pod runtime hardening. Tư duy least privilege phải trải qua **API, kernel, network, secret và storage**.

## 7. Cơ chế cộng quyền và các đường leo thang RBAC

### 7.1. Kubernetes RBAC không có rule deny tường minh

Các Role/ClusterRoleBinding **cho phép** quyền; chúng không có field **deny** để ghi đè một allow rộng. Nếu cùng ServiceAccount có:

- RoleBinding A: get một ConfigMap;
- RoleBinding B: list mọi ConfigMap trong namespace;
- ClusterRoleBinding C: view nhiều resource ở mọi namespace;

thì quyền hiệu lực là **hợp** các rule phù hợp. Một Role bị thu hẹp không tự khắc phục ClusterRoleBinding vẫn đang cấp quyền rộng.

### 7.2. Ngăn privilege escalation khi tạo Role/Binding

Kubernetes có những kiểm tra đặc biệt khi tạo/sửa RBAC objects: một người không thể mặc nhiên tạo Role có quyền vượt quá quyền họ đang sở hữu, hoặc bind Role vượt quyền, trừ khi có quyền bổ sung phù hợp như **escalate** hoặc **bind**. Tuy vậy, cấp những verb này hoặc wildcard làm vô hiệu một phần hàng rào chống leo thang đó.

Kiểm soát:

- Chỉ platform/security admin hoặc controller được tin cậy mới được sửa Role/ClusterRole/Binding mạnh.
- Theo dõi **escalate**, **bind**, **impersonate** và **serviceaccounts/token** như quyền nhạy cảm.
- Audit binding cấp quyền cho nhóm lớn như **system:authenticated**, **system:serviceaccounts** hoặc default ServiceAccount.
- Không xem tên Role như **readonly**, **operator** hoặc **dev** là bằng chứng quyền; phải đọc rules và mọi binding thực tế.
- Nếu có wildcard/role aggregation, rà soát sau khi cập nhật Kubernetes hoặc cài CRD mới.

### 7.3. ClusterRole aggregation và built-in roles

Kubernetes có các ClusterRole mặc định như **view**, **edit**, **admin**, **cluster-admin**. Một số role có thể được tổng hợp qua label aggregation; thay đổi ClusterRole và cài controller/CRD có thể làm quyền hiệu lực của aggregate role thay đổi theo thời gian.

- **view** thường dành cho quyền đọc nhiều tài nguyên nhưng không gồm Secret; vẫn rộng hơn nhu cầu đọc một ConfigMap.
- **edit** có thể đọc Secret và sửa nhiều workload trong namespace, đủ để tạo đường leo thang qua Pod/ServiceAccount.
- **admin** là quyền quản trị namespace rộng; không nên cấp cho ứng dụng.
- **cluster-admin** có quyền rất rộng ở cluster; tuyệt đối không dùng làm giải pháp nhanh khi một Pod báo Forbidden.

Phạm vi/quy tắc chính xác phụ thuộc phiên bản và việc cluster đã tùy chỉnh hay chưa. **Đọc cấu hình Role hiệu lực và xác minh qua quyền thực tế, không chỉ dựa vào tên built-in**.

### 7.4. Tấn công gián tiếp qua workload creation

Ngay cả khi tài khoản không có **get secrets**, quyền **create Pod** có thể giúp chạy một container có volume Secret được khai báo, hoặc sử dụng một ServiceAccount đã có quyền cao trong namespace nếu admission và ranh giới môi trường không ngăn. Quyền patch Deployment cũng có thể cho thay image/command để chạy mã trong Pod hiện hữu.

Các biện pháp bổ sung: Pod Security Restricted, ValidatingAdmissionPolicy/OPA/Kyverno theo triển khai, service account isolation, giới hạn namespace, policy chặn tham chiếu Secret nhạy cảm, danh tính runtime và audit PodSpec.

## 8. Thiết kế ma trận quyền theo đúng nhu cầu ứng dụng

Xét hệ thống ecommerce có bốn loại workload:

| Workload/danh tính | Hành động cần | Phạm vi phù hợp | Điều phải từ chối |
| --- | --- | --- | --- |
| **web-api** | Không cần gọi Kubernetes API | Token không mount, không RoleBinding | Secret, Pod, Role, ClusterRole |
| **config-watcher** | get/list/watch ConfigMap cấu hình | Namespace của ứng dụng; chọn resource cần | write/create/delete ConfigMap, đọc Secret |
| **config-operator** | get/patch một ConfigMap | resourceNames cụ thể và namespace | create ConfigMap mới, sửa Deployment |
| **release-ci** | get/patch Deployment do team quản lý | Namespace staging/prod được duyệt, tên Deployment chính xác | tạo RoleBinding/privileged Pod, sửa Secret |
| **namespace-provisioner** | create một số resource cần thiết | Job/namespace được kiểm soát, có admission | cluster-wide create hay grant RBAC tùy ý |
| **platform-controller** | Điều phối tài nguyên cụ thể theo CRD | ClusterRole scoped đúng loại API nếu cần | wildcard toàn cluster không giới hạn |

**Đặt câu hỏi trước mỗi quyền:**

1. Ứng dụng thực sự cần gọi Kubernetes API hay chỉ cần file ConfigMap/Secret được mount?
2. Cần **get một tên** hay cần **list/watch toàn loại resource**?
3. Cần **patch** một đối tượng có sẵn hay **create** đối tượng mới?
4. Có cần xem giá trị Secret thô không? Có thể dùng projection/mount thay cho quyền get?
5. Điều gì xảy ra nếu token bị lấy bởi một container bị khai thác?
6. Quyền này có cho phép thay PodSpec, ServiceAccount hoặc RoleBinding gián tiếp không?
7. Khi workload đổi namespace hoặc API version, quyền sẽ được cập nhật/thu hồi ra sao?

### 8.1. Mẫu permission contract

~~~text
Workload: payments/config-operator
Identity: system:serviceaccount:payments:config-operator
Need: patch ConfigMap app-settings để đổi feature flag đã duyệt
Namespace: payments
Rules: apiGroups=[""], resources=["configmaps"],
       resourceNames=["app-settings"], verbs=["get","patch"]
Denied: create, delete, secrets, pods/exec, roles, nodes
Controls: admission bảo vệ field nhạy cảm; audit patch;
          image digest verified; token ngắn hạn
Owner: payments platform team
Review: mỗi quý và sau mỗi lần thay đổi controller
~~~

Một hợp đồng quyền bằng văn bản tạo cơ sở cho test, code review và cảnh báo drift. Nếu không mô tả được vì sao cần một verb, chưa nên thêm verb đó vào Role.

## 9. Lab A — ba ServiceAccount riêng cho quyền đọc, sửa và tạo ConfigMap

### 9.1. Mục tiêu và an toàn

Lab chứng minh:

1. **reader** đọc ConfigMap được nhưng không tạo/sửa và không đọc Secret;
2. **editor** chỉ get/patch/update ConfigMap **app-settings**, không được sửa tên khác hoặc tạo mới;
3. **creator** có thể tạo ConfigMap mới trong namespace nhưng không được get/patch nếu không cấp thêm quyền;
4. một RoleBinding trong namespace không tự cấp quyền sang namespace khác.

**Điều kiện:** Kubernetes test/staging, **kubectl** và quyền tạo namespace, ServiceAccount, Role, RoleBinding, ConfigMap trong namespace test. Để dùng **kubectl --as** hoặc **kubectl auth can-i --as**, người điều hành phải có quyền **impersonate** được admin phê duyệt. Không tự xin cluster-admin hoặc in ServiceAccount bearer token nếu không có quyền impersonation.

**Phạm vi:** Dùng namespace **rbac-lab-005**. Nếu namespace đã tồn tại hoặc thuộc người khác, dừng, chọn tên khác và thay nhất quán trong toàn bộ manifest/lệnh; **không** xóa namespace người khác.

### 9.2. Tạo namespace, ba account và một ConfigMap mẫu

~~~bash
kubectl create namespace rbac-lab-005

kubectl -n rbac-lab-005 create serviceaccount cm-reader
kubectl -n rbac-lab-005 create serviceaccount cm-editor
kubectl -n rbac-lab-005 create serviceaccount cm-creator

kubectl -n rbac-lab-005 create configmap app-settings \
  --from-literal=MODE=baseline

kubectl -n rbac-lab-005 create configmap unrelated-config \
  --from-literal=MODE=untouched
~~~

Đây là dữ liệu giả, không chứa token hoặc thông tin production. Để thử quyền cụ thể, cần giữ hai ConfigMap **app-settings** và **unrelated-config** tách biệt.

### 9.3. Tạo ba Role với quyền khác nhau

Lưu manifest bên dưới thành **rbac-roles-005.yaml** trong thư mục thực hành riêng (không ghi vào repository tài liệu của module):

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: cm-read-only
  namespace: rbac-lab-005
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: cm-edit-one
  namespace: rbac-lab-005
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get", "update", "patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: cm-create-only
  namespace: rbac-lab-005
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-reader
  namespace: rbac-lab-005
subjects:
  - kind: ServiceAccount
    name: cm-reader
    namespace: rbac-lab-005
roleRef:
  kind: Role
  name: cm-read-only
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-editor
  namespace: rbac-lab-005
subjects:
  - kind: ServiceAccount
    name: cm-editor
    namespace: rbac-lab-005
roleRef:
  kind: Role
  name: cm-edit-one
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-creator
  namespace: rbac-lab-005
subjects:
  - kind: ServiceAccount
    name: cm-creator
    namespace: rbac-lab-005
roleRef:
  kind: Role
  name: cm-create-only
  apiGroup: rbac.authorization.k8s.io
~~~

Áp dụng và kiểm tra rule:

~~~bash
kubectl apply -f rbac-roles-005.yaml

kubectl -n rbac-lab-005 get role,rolebinding,serviceaccount
kubectl -n rbac-lab-005 describe role cm-read-only
kubectl -n rbac-lab-005 describe role cm-edit-one
kubectl -n rbac-lab-005 describe role cm-create-only
~~~

**Không có Secret/Pod/Deployment quyền nào được cấp trong các Role trên.**

### 9.4. Kiểm thử quyền reader

~~~bash
# Positive: reader được đọc ConfigMap.
kubectl auth can-i get configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

kubectl auth can-i list configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

# Negative: reader không được tạo/sửa ConfigMap.
kubectl auth can-i create configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

kubectl auth can-i patch configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

# Negative: không đọc Secret và không đi sang namespace default.
kubectl auth can-i get secrets \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-reader

kubectl auth can-i get configmaps \
  -n default \
  --as=system:serviceaccount:rbac-lab-005:cm-reader
~~~

**Kỳ vọng:** Hai lệnh đầu **yes**, bốn lệnh sau **no**. Nếu gặp lỗi **cannot impersonate**, đó là lỗi quyền của người chạy lab và **không phải** bằng chứng ServiceAccount không được phép; cần admin có quyền hợp lệ chạy test.

### 9.5. Kiểm thử quyền editor

~~~bash
# Chỉ get/patch/update đúng app-settings.
kubectl auth can-i get configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor

kubectl auth can-i patch configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor

# Các quyền không được có:
kubectl auth can-i patch configmaps \
  --resource-name=unrelated-config \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor

kubectl auth can-i create configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor

kubectl auth can-i list configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-editor
~~~

**Kỳ vọng:** Hai lệnh đầu **yes**, ba lệnh sau **no**. Editor có **get** của một resourceName nhưng không có **list**, nên list toàn bộ ConfigMap vẫn bị chặn. **resourceNames** không tự tạo danh sách đối tượng được phép mà client có thể enumerate.

Nếu có quyền impersonate và đã xác nhận namespace là của lab, có thể kiểm thử thao tác sửa thực tế:

~~~bash
kubectl --as=system:serviceaccount:rbac-lab-005:cm-editor \
  -n rbac-lab-005 \
  patch configmap app-settings \
  --type=merge \
  -p '{"data":{"MODE":"limited"}}'

# Đọc bằng principal admin lab để xác minh kết quả.
kubectl -n rbac-lab-005 get configmap app-settings -o yaml
kubectl -n rbac-lab-005 get configmap unrelated-config -o yaml
~~~

**Kỳ vọng:** Chỉ **app-settings** có **MODE: limited**; **unrelated-config** không thay đổi. Nếu patch thật bị lỗi khác 403 (admission, field validation, network), cần phân biệt lỗi với RBAC và xem audit.

### 9.6. Kiểm thử quyền creator

~~~bash
# Positive: create mọi ConfigMap trong phạm vi namespace.
kubectl auth can-i create configmaps \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-creator

# Negative: không get, patch, delete ConfigMap.
kubectl auth can-i get configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-creator

kubectl auth can-i patch configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-creator

kubectl auth can-i delete configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:cm-creator
~~~

**Kỳ vọng:** Lệnh thứ nhất **yes**, các lệnh sau **no**. Quyền create **không thể bị ràng buộc chỉ được tạo tên app-settings bằng resourceNames**; để giới hạn tên/prefix phải có admission policy. Ngay cả ConfigMap create cũng có thể bị dùng để gây chiếm quota hoặc đưa cấu hình sai vào hệ thống nếu một controller khác tin các resource mới mà không kiểm tra nguồn.

Có thể thực hiện một lần create với identity được phép (trên namespace lab):

~~~bash
kubectl --as=system:serviceaccount:rbac-lab-005:cm-creator \
  -n rbac-lab-005 \
  create configmap created-by-creator \
  --from-literal=LAB=ok

kubectl -n rbac-lab-005 get configmap created-by-creator -o yaml
~~~

### 9.7. Bảng nghiệm thu

| Identity | get/list ConfigMap | patch app-settings | patch unrelated | create ConfigMap | get Secret | get Pod ngoài namespace |
| --- | --- | --- | --- | --- | --- | --- |
| **cm-reader** | Có (get/list) | Không | Không | Không | Không | Không |
| **cm-editor** | Có, **chỉ get app-settings** | Có | Không | Không | Không | Không |
| **cm-creator** | Không | Không | Không | Có, trong namespace lab | Không | Không |

**Phân biệt test:** Một kết quả **no** từ **kubectl auth can-i** là phán quyết authorization cho request mô phỏng theo identity; nó không chứng minh workload bị chặn ở lớp mạng, admission hay node filesystem. Một **yes** cũng không bảo đảm thao tác thực tế sẽ thành công nếu admission/quota/concurrency chặn.

### 9.8. Dọn đúng namespace lab

~~~bash
# Chỉ khi namespace này do bạn tạo và không chứa tài nguyên của người khác:
kubectl delete namespace rbac-lab-005
~~~

Không chạy cleanup nếu có tài nguyên bất ngờ hoặc namespace đã tồn tại trước lab. Lệnh này xóa toàn bộ resource namespace đó; xem owner và lưu bằng chứng kiểm thử trước khi dọn. Không dùng **kubectl delete --all -A**.

## 10. Lab B — ServiceAccount của Pod và việc mount token

**Mục tiêu:** Chứng minh rằng ServiceAccount identity được gán cho Pod nhưng **không nhất thiết phải mount token** vào container. Từ đó tách hai câu hỏi:

- Identity này có quyền API gì theo RBAC?
- Tiến trình container có thật sự nhận credential để gửi API request hay không?

**Điều kiện:** Namespace lab riêng như mục 9 (nếu đã dọn thì tạo lại), có quyền tạo Pod/ServiceAccount/Role/RoleBinding. Sử dụng image BusyBox thử nghiệm; không dùng token của production.

### 10.1. Một Pod không cần Kubernetes API

Lưu manifest sau thành **workload-token-005.yaml** trong thư mục thực hành:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-runtime-005
  namespace: rbac-lab-005
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: app-one-config-read
  namespace: rbac-lab-005
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: app-one-config-read-binding
  namespace: rbac-lab-005
subjects:
  - kind: ServiceAccount
    name: app-runtime-005
    namespace: rbac-lab-005
roleRef:
  kind: Role
  name: app-one-config-read
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: v1
kind: Pod
metadata:
  name: app-runtime-005
  namespace: rbac-lab-005
spec:
  serviceAccountName: app-runtime-005
  automountServiceAccountToken: false
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "3600"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

**Giải thích:**

- Pod có **serviceAccountName** nhưng **automountServiceAccountToken: false**, nên không tự động được cấp token vào đường mount ServiceAccount mặc định.
- Role cho phép get **app-settings**; nếu tiến trình không có token hoặc phương thức xác thực khác, nó không thể tự dùng quyền đó để gọi Kubernetes API.
- Cờ token không ngăn một người có quyền sửa PodSpec chủ động khai báo **projected serviceAccountToken volume** hoặc thay đổi container. Admission policy và quyền create/patch Pod vẫn cần được bảo vệ.

### 10.2. Kiểm tra ở môi trường lab

~~~bash
# Nếu đã dọn Lab A, tạo lại namespace riêng của bạn khi nó chưa tồn tại:
# kubectl create namespace rbac-lab-005
# Xác minh namespace hiện có thuộc phạm vi lab trước khi áp dụng manifest.
kubectl get namespace rbac-lab-005

kubectl apply -f workload-token-005.yaml

kubectl -n rbac-lab-005 wait \
  --for=condition=Ready pod/app-runtime-005 --timeout=90s

# Không in token hay file credentials ra stdout.
kubectl -n rbac-lab-005 exec app-runtime-005 -- \
  sh -ec '
    if test -e /var/run/secrets/kubernetes.io/serviceaccount/token; then
      echo "FAIL: unexpected default token mount"
      exit 1
    fi
    echo "PASS: default token not mounted"
  '
~~~

**Kỳ vọng:** In **PASS: default token not mounted**. Nếu admission webhook của tổ chức tự thêm credential qua một cơ chế khác, test này chỉ xác minh đường token mặc định; kiểm tra PodSpec thực tế và policy, không suy luận container không có bất kỳ credential nào.

Xác minh danh tính **có** quyền get một ConfigMap nhưng **không** đọc Secret:

~~~bash
kubectl auth can-i get configmaps \
  --resource-name=app-settings \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:app-runtime-005

kubectl auth can-i get secrets \
  -n rbac-lab-005 \
  --as=system:serviceaccount:rbac-lab-005:app-runtime-005
~~~

**Kỳ vọng:** **yes** cho get app-settings, **no** cho get Secret. Không tạo bearer token thủ công để làm test RBAC. Nếu không có quyền impersonation, yêu cầu admin kiểm chứng; không diễn giải lỗi impersonation thành **no**.

### 10.3. Khi ứng dụng thật sự cần token

Nếu ứng dụng chủ động gọi Kubernetes API, có thể cần một projected ServiceAccount token có lifetime ngắn và audience phù hợp. Fragment sau **chỉ minh họa** cấu hình Pod, không phải manifest độc lập:

~~~yaml
spec:
  automountServiceAccountToken: false
  volumes:
    - name: api-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              expirationSeconds: 3600
  containers:
    - name: controller
      volumeMounts:
        - name: api-identity
          mountPath: /var/run/identity
          readOnly: true
~~~

**Điều cần lưu ý:**

- Token được phát theo identity của ServiceAccount của Pod và có audience/expiration phù hợp; nếu không đặt audience, projection dùng audience mặc định được cấu hình cho API server. Với dịch vụ ngoài API server, phải chọn audience đúng nơi nhận và cấu hình TokenReview/validation.
- Token trong projected volume là credential: cần hạn quyền file/process và không đưa vào log/tracing.
- **expirationSeconds** yêu cầu token vòng đời ngắn; kubelet thường làm mới token, ứng dụng phải đọc lại token khi cần thay vì cache vô hạn.
- Để gọi API qua TLS, ứng dụng cũng cần cấu hình trusted CA và endpoint phù hợp. Token không thay chứng thư máy chủ.
- **automountServiceAccountToken: false** ngăn mount mặc định, không phủ định một **volume projection được khai báo rõ**.
- App không cần Kubernetes API thì tốt nhất không đưa token vào process ngay từ đầu.

### 10.4. Vì sao mounted ConfigMap khác API RBAC?

Kubelet có thể lấy ConfigMap/Secret cho Pod theo quyền của node/PodSpec rồi cung cấp dưới dạng volume hoặc env. Điều đó **không** có nghĩa ServiceAccount của Pod được quyền **get secrets** qua Kubernetes API. Tuy nhiên, nếu một container đọc được volume chứa Secret, secret vẫn có thể bị lấy tại runtime dù Role không cấp get secrets. Vì vậy, review **PodSpec, volume mounts, container isolation, file permissions và quyền API** là những nhiệm vụ riêng.

## 11. Quyền RBAC và admission: hai câu hỏi độc lập

RBAC trả lời **“Ai được gửi request tạo/sửa tài nguyên loại này?”**. Admission/policy trả lời **“Đối tượng mới hoặc bản sửa này có hợp lệ, đủ an toàn và tuân thủ quy tắc?”**.

Ví dụ: một CI controller có quyền **create deployments** trong namespace staging. RBAC không tự ép:

- Image phải đến từ registry được phê duyệt và dùng digest;
- Container không được privileged, không mount hostPath hoặc Docker socket;
- Pod phải chọn ServiceAccount ít quyền;
- Chỉ namespace/tên Deployment đã được phê duyệt;
- Resource requests/limits, seccomp, non-root, no-new-privileges được cấu hình.

Kết hợp **Pod Security Admission**, admission policy chính thức/engine như Kyverno hoặc Gatekeeper theo nền tảng, GitOps review và kiểm soát CI. Namespace có nhiều tenant không tin cậy nên tránh dùng ServiceAccount đặc quyền chung, vì create Pod có thể mở đường tận dụng identity đó.

### 11.1. Policy thiết kế cho create ConfigMap theo tên

RBAC **không thể** ràng buộc **create configmaps** vào **resourceNames**. Nếu nghiệp vụ yêu cầu controller chỉ tạo tên bắt đầu **generated-**, có thể dùng admission rule theo **request.operation=CREATE**, resource ConfigMap, namespace cụ thể và **object.metadata.name** tuân theo prefix/regex được duyệt.

~~~yaml
# Chỉ là các điều kiện logic, KHÔNG phải manifest admission engine chạy trực tiếp.
admissionPolicy:
  match:
    apiGroup: ""
    resource: configmaps
    namespace: rbac-lab-005
    operation: CREATE
    serviceAccount: cm-creator
  validate:
    nameStartsWith: generated-
    denyUnexpectedOwnerReferences: true
    rejectSecretsInConfigMaps: true
~~~

Phần **rejectSecretsInConfigMaps** muốn hoạt động phải có rule/schema cụ thể; không thể khẳng định mọi giá trị mang tên “SECRET” được phát hiện đầy đủ. Để ngăn secret leakage, cần quy trình cấu hình và secret manager đúng.

### 11.2. Policy sửa Deployment chỉ đổi field cho phép

Một CI role có quyền patch một Deployment cần được bảo vệ bởi admission, GitOps và quy trình release vì RBAC không có field-level allowlist. Ví dụ danh sách kiểm tra:

- Tên image/registry/digest phải khớp artifact đã scan và ký.
- **serviceAccountName**, **securityContext**, **hostNetwork**, **volumes**, **hostPath**, **initContainers** không được thay đổi ngoài change request.
- Không đưa token/plaintext secret vào env trực tiếp.
- Ký/tạo attestation release của commit đã được review.
- Audit ai patch, từ pipeline nào, thời điểm và diff PodSpec.

**Không coi YAML logic trong bài là admission rule đã được thực thi.** Cần triển khai bằng cú pháp đúng engine/version và thử cả request hợp lệ lẫn request bị chặn ở cluster test.

## 12. Phân quyền trong các hệ thống CI/CD và GitOps

### 12.1. Pipeline không nên dùng cluster-admin

Một CI runner làm nhiệm vụ rollout Deployment trong namespace **payments-prod** không cần quyền quản trị node, Secret toàn cluster hoặc ClusterRoleBinding. Tạo riêng identity và phạm vi rõ:

- get/patch Deployment có tên cụ thể cho bước rollout nếu thật sự cần;
- get ReplicaSet/Pod/Deployment status hoặc watch những resource cần thiết để chờ rollout;
- không get/list Secrets nếu secrets do một hệ thống chuyên trách cấp;
- không create Pod/RoleBinding/ClusterRole nếu không có yêu cầu được review;
- token/credential ngắn hạn, tách job build code không tin cậy với job deploy.

### 12.2. Ví dụ Role chỉ get/patch một Deployment

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deploy-one-app
  namespace: payments-prod
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["payments-api"]
    verbs: ["get", "patch"]
~~~

Role này **chưa** có Binding và không có quyền đọc Pod/ReplicaSet để theo dõi rollout chi tiết. Để pipeline thật chạy **kubectl rollout status**, có thể cần thêm **watch** đúng resourceName hoặc các quyền đọc khác theo cách client hoạt động; kiểm tra audit request trước khi cấp. **Không** tự thêm wildcard chỉ để lệnh không lỗi.

Mặt khác, **patch deployment** vẫn có thể đổi nhiều field PodSpec, nên admission và change review là bắt buộc cho môi trường prod.

### 12.3. Phân quyền GitOps controller

GitOps controller có thể cần quyền read/modify nhiều loại resource. Đừng gán cluster-admin cho tất cả instance theo mặc định; có thể phân tách controller per-namespace, application project, quyền source repo, scope và policy theo loại resource. Nếu controller cần quản lý CRD/ClusterRole, đó là quyền cluster-scope cần review và audit độc lập.

**Chiến lược:** Chỉ cho repo tin cậy quyết định resource quan trọng, dùng protected branches/review, pin commit, ký artifact khi cần và giới hạn quyền API của controller. Một tài khoản quá quyền cộng với repo bị chiếm quyền tạo ra chuỗi tấn công nguy hiểm.

## 13. RBAC với Secret, Kubernetes API proxy và danh tính ngoài cluster

### 13.1. Tài nguyên nhạy cảm cần review riêng

- **secrets:** Quyền get/list/watch tiết lộ nội dung Secret, cần hạn chặt và audit.
- **serviceaccounts/token:** Quyền create đối với token request có thể cho phép lấy credential cho ServiceAccount mục tiêu nếu được cấp; kiểm tra đối tượng và audience.
- **pods/exec**, **pods/attach**, **pods/portforward:** Có thể trở thành đường đọc Secret, chạy code hoặc tiếp cận service không công khai.
- **nodes/proxy**, **nodes/log**, **nodes/stats** hoặc subresources node tùy phiên bản: Có thể tiếp cận kubelet/host management hoặc dữ liệu node.
- **roles**, **rolebindings**, **clusterroles**, **clusterrolebindings:** Sai quyền có thể khiến subject tự mở rộng đặc quyền.
- **certificatesigningrequests**, **certificatesigningrequests/approval:** Có thể ảnh hưởng cấp chứng thư cho danh tính nhạy cảm.
- **validatingwebhookconfigurations**, **mutatingwebhookconfigurations**, **validatingadmissionpolicies** và policy bindings: Có thể làm thay đổi lớp admission nếu được cấp quyền.
- **persistentvolumeclaims**, **volumesnapshots**: Có thể tạo bản sao dữ liệu nhạy cảm tùy CSI và quyền mount sau đó.

Bảng kiểm soát của tổ chức nên đánh dấu những resource/subresource này với severity riêng thay vì phân loại mọi **get** là “low-risk”.

### 13.2. RBAC không tự cấp quyền cloud IAM

Kubernetes ServiceAccount và cloud workload identity/IAM có thể được liên kết qua provider-specific integration (ví dụ EKS IRSA/Pod Identity, GKE Workload Identity Federation, Azure Workload Identity), nhưng đây là **hai tầng ủy quyền khác nhau**.

Một ServiceAccount không có quyền Kubernetes API vẫn có thể có quyền object storage hoặc KMS qua cloud identity; ngược lại, RoleBinding cho quyền get ConfigMap không tự cấp quyền cloud bucket. Cần kiểm toán **cả RBAC lẫn IAM trust/policy và audience/subject claims**. Không dùng quyền IAM admin của node làm lối tắt cho Pod.

### 13.3. Impersonation là công cụ kiểm thử, không phải mặc định

**kubectl auth can-i --as=...** giúp một admin được ủy quyền kiểm tra RBAC hiệu lực của identity khác mà không cần token của identity đó. Nhưng quyền **impersonate** là đặc quyền có thể rất nguy hiểm; không cấp rộng cho developer chỉ để chạy lab.

Tương tự, **kubectl auth can-i --list --as=...** có thể hỗ trợ rà soát nhưng kết quả chịu tác động từ authorizer/context và quyền impersonation; để kết luận an toàn cần đối chiếu RoleBindings, ClusterRoleBindings, admission và hành vi API thực.

## 14. Triển khai RBAC an toàn theo vòng đời workload

### 14.1. Trước khi đưa ứng dụng lên cluster

1. Lập danh sách Kubernetes API call bắt buộc, từng resource/subresource và verb.
2. Chọn ServiceAccount riêng cho workload, không dùng default nếu có nhu cầu API quyền cao.
3. Tạo Role ở namespace khi đủ; dùng ClusterRole với RoleBinding nếu cần tái sử dụng quyền namespace.
4. Hạn **get** một tên bằng **resourceNames** khi thực sự có thể; chỉ dùng **list/watch** khi controller cần đồng bộ resource và chấp nhận phạm vi dữ liệu.
5. Không cấp **create**, **update**, **patch**, **delete** nếu ứng dụng chỉ cần đọc.
6. Xem xét rủi ro gián tiếp từ create Pod/Deployment/Job/RoleBinding và các token/Secret sẵn có.
7. Thêm admission/Pod Security, network policy, TLS, runtime hardening và image verification.
8. Kiểm thử positive/negative trước khi cấp quyền cho namespace production.

### 14.2. Sau khi triển khai

- Thu thập API audit events về **user.username**, **verb**, **resource**, **subresource**, **namespace**, response status, userAgent và source IP.
- Không tự động cấp quyền bổ sung mỗi khi có lỗi **Forbidden**; đối chiếu request với permission contract.
- Giám sát quyền không được sử dụng trong thời gian dài và đề xuất thu hồi.
- Rà soát ClusterRoleBindings, wildcard permissions, aggregate roles sau mỗi nâng cấp hoặc cài CRD mới.
- Đối chiếu image digest/SBOM/provenance của controller vì controller có quyền API cũng là tài sản supply-chain nhạy cảm.
- Thay/thu hồi credential khi workload bị compromise, bảo đảm TokenReview/token audience và rotation được thiết kế đúng.
- Xóa RoleBinding khi workload kết thúc, không để identity “mồ côi” được cấp quyền.

## 15. Giám sát, cảnh báo và phát hiện cấp quyền quá rộng

| Sự kiện/tín hiệu | Rủi ro | Hành động |
| --- | --- | --- |
| ServiceAccount app được bind vào **cluster-admin** | Có thể kiểm soát cluster | Chặn thay đổi, điều tra binding và người tạo |
| Xuất hiện Role có **verbs: ["*"]**, **resources: ["*"]** | Quyền quá rộng và có thể mở rộng theo API mới | Review bắt buộc, thu hẹp |
| Thêm **bind/escalate/impersonate** | Nguy cơ tự mở rộng quyền | Cảnh báo mức cao, xác minh change request |
| Pod nghiệp vụ gọi **get/list secrets** hàng loạt | Rò dữ liệu/token | Kiểm tra process, audit, network và token |
| Workload dùng **pods/exec/portforward** bất thường | Di chuyển ngang và đọc dữ liệu | Xác minh chủ thể, thời điểm, lý do |
| CI patch Deployment ngoài nhánh/giờ release | Thay workload trái phép | Freeze pipeline, audit GitOps và RBAC |
| SA yêu cầu token qua **serviceaccounts/token** bất thường | Có thể phát credential không theo luồng | Kiểm tra subject, audience và TokenRequest audit |
| Token của Pod được dùng từ nguồn IP không mong đợi | Có thể đã lộ token | Khoanh vùng, rà audit, rotate/restart workload |
| Một **RoleBinding** mới trỏ tới ClusterRole nhạy cảm | Quyền namespace bị mở rộng | So sánh permission contract và change request |
| Role thay đổi ngay sau khi cài CRD mới | Wildcard/aggregation tăng quyền | Review rule hiệu lực và capability mới |

**Cẩn thận với log:** API audit có thể chứa metadata nhạy cảm, request body hoặc thông tin identity. Giới hạn mức ghi log, quyền xem và retention; tránh công bố bearer token hoặc dữ liệu Secret trong ticket/analytics.

### 15.1. Kiểm tra trạng thái RBAC theo phạm vi

~~~bash
# Chỉ trong namespace bạn được quyền audit.
kubectl -n YOUR_NAMESPACE get role,rolebinding

# Cluster-scope chỉ khi principal audit được phép:
kubectl get clusterrolebinding

# Xem effective permissions của principal hiện tại.
kubectl auth can-i --list --namespace=YOUR_NAMESPACE
~~~

**YOUR_NAMESPACE** là placeholder. Với danh sách quyền rộng hoặc số lượng Binding lớn, ưu tiên công cụ phân tích RBAC read-only đã được đội platform phê duyệt. Không dùng một script tự động gỡ role production chỉ vì grep thấy **"*"**: cần xác nhận nguồn cấp, owner và tác động.

## 16. Troubleshooting: 401, 403, resourceNames và admission

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| API trả **401 Unauthorized** | Token hết hạn, audience sai, credential không hợp lệ | Kiểm tra authn, projected token lifecycle, thời gian và audience |
| API trả **403 Forbidden** | Đã xác thực nhưng authorizer không cho phép | Đối chiếu verb/resource/subresource/namespace qua can-i và audit |
| **get** một ConfigMap PASS nhưng **list** FAIL | Role có get không có list hoặc resourceNames hạn chế | Đọc Role, xem selector request |
| **patch app-settings** PASS nhưng tên khác FAIL | resourceNames đang hoạt động đúng | Kiểm tra tên và namespace thực tế |
| **create** với Role có resourceNames bị từ chối | RBAC không dùng resourceNames để hạn create | Tách rule create và dùng admission kiểm soát tên |
| **patch Deployment** được RBAC cho phép nhưng API reject | Admission/validation/field immutability hoặc conflict | Xem status, audit, admission policy và resourceVersion |
| Lab **--as** báo cannot impersonate | Người chạy lab không được dùng danh tính mô phỏng | Yêu cầu admin được ủy quyền, không coi là kết quả no |
| Pod không có token trong đường mount mặc định | automount false hoặc cấu hình token projection khác | Đọc PodSpec/projected volumes, không in raw token |
| App có quyền get nhưng không kết nối API | DNS/network/TLS/CA/token mounting khác RBAC | Kiểm tra riêng các tầng |
| Một SA có quyền rộng dù Role mới rất hẹp | Binding khác hoặc ClusterRoleBinding/aggregation | Audit toàn bộ quyền hiệu lực, không chỉ Role vừa tạo |
| Controller cần watch nhưng chỉ được list | Thiếu watch hoặc client cần field selector | Đối chiếu exact API request/Role và resourceNames |
| App không được get Secret nhưng vẫn đọc nội dung Secret | Secret đã được mount qua PodSpec hoặc credentials khác | Kiểm tra volumes/env, API audit, Pod rights |

**Cách chẩn đoán có kỷ luật:**

1. Ghi identity, namespace, API group, resource, subresource, verb và resourceName.
2. Phân biệt request **không xác thực** với **thiếu quyền**; 401 khác 403.
3. Kiểm tra API discovery, Role/Binding hiệu lực, nhóm của user/ServiceAccount.
4. Dùng **kubectl auth can-i** với principal được ủy quyền, không dùng token thật tùy tiện.
5. Nếu authorization có quyền nhưng thao tác fail, xem admission, quota, validation, TLS và network.
6. Chỉ cấp thêm **đúng verb/resource/name** có bằng chứng cần thiết; không thêm cluster-admin để chữa lỗi.

## 17. Runbook khi ServiceAccount token bị lộ hoặc RBAC bị sửa trái phép

**Tình huống:** Một API Pod bị khai thác; log phát hiện identity **system:serviceaccount:payments:api** đã dùng **list secrets** ngoài nhu cầu, trong khi có RoleBinding mới trỏ tới ClusterRole nhạy cảm.

1. **Khoanh vùng sự kiện:** Thu thập Pod UID, namespace, image digest, node, ServiceAccount, nguồn API request, timestamps, audit event và đối tượng RoleBinding. Không paste bearer token hoặc Secret value vào log.
2. **Ngăn cấp quyền thêm:** Tạm dừng rollout/workload nghi ngờ, chặn RoleBinding mới theo change process, rà mọi binding hiệu lực và quyền create Pod/Role/TokenRequest.
3. **Đánh giá dữ liệu lộ:** Xác định Secret nào đã đọc, credential nào được sử dụng, kết nối ngoài và hành vi tạo/sửa Pod/Deployment.
4. **Thu hồi identity/credential:** Gỡ quyền dư, xoá/rotate các credential đã lộ, thay Pod/token theo quy trình. Với bound token, việc xóa Pod/đối tượng liên quan có thể làm token mất hiệu lực theo cơ chế validation; vẫn phải xác minh theo cấu hình cluster và xem xét token legacy.
5. **Điều tra nguồn:** Xem lỗ hổng image/app, runtime events, hostPath, ServiceAccount mount, cloud workload identity và log API server.
6. **Khôi phục least privilege:** Tạo Role đúng permission contract, test âm/dương trước khi bật lại workload và review admission/namespace design.
7. **Giữ chứng cứ:** API audit, manifest thay đổi, Git commit, image digest và log IR được bảo vệ.
8. **Ngăn tái diễn:** Admission chặn RoleBinding mạnh, policy TokenRequest, workload identity isolation, branch protection và alert drift.

**Không chỉ xoay token rồi kết luận đã an toàn nếu Pod vẫn bị chiếm quyền.** Kẻ tấn công có thể đọc token mới, khai thác Secret đã mount hoặc dùng một cloud credential khác. Cần khắc phục nguồn tấn công và rà cả danh tính/đường truy cập ngoài Kubernetes RBAC.

## 18. Checklist RBAC cho DevSecOps container

### Danh tính

- [ ] Mỗi workload cần API có ServiceAccount riêng; workload không cần API dùng **automountServiceAccountToken: false** khi thích hợp.
- [ ] Token ngắn hạn/projected với audience đúng; không đưa token vào image, Git, CI artifact hoặc log.
- [ ] Không chia sẻ ServiceAccount đặc quyền cho Pod không tin cậy trong cùng namespace.
- [ ] Cloud IAM identity tách khỏi Kubernetes RBAC và có permission review riêng.
- [ ] Có owner, mục đích, vòng đời và ngày rà soát mỗi ServiceAccount.

### Quyền đọc/sửa/tạo

- [ ] **get/list/watch** được phân biệt rõ; tránh list/watch khi chỉ cần get một tên.
- [ ] **create** chỉ cấp cho controller/CI thực sự cần; tên/schema bị hạn bởi admission nếu cần.
- [ ] **update/patch** chỉ cấp resource/name cần thiết, bảo vệ field nhạy cảm bằng admission.
- [ ] **delete/deletecollection** chỉ cấp khi cần dọn đúng tài nguyên, có backup và audit.
- [ ] **resourceNames** được dùng đúng, không nhầm giới hạn của create/list/watch.
- [ ] Không có wildcard role hoặc ClusterRoleBinding rộng nếu không có ngoại lệ được duyệt.

### Tài nguyên nhạy cảm và leo thang

- [ ] Secret get/list/watch, TokenRequest và Pod create/patch đều được review theo rủi ro.
- [ ] **pods/exec**, **pods/portforward**, **pods/attach**, **nodes/proxy** bị chặn khi không cần.
- [ ] Quyền **bind**, **escalate**, **impersonate** có owner và audit riêng.
- [ ] RoleBinding/ClusterRoleBinding được review cùng thực tế quyền cấp, không chỉ tên role.
- [ ] Có admission/Pod Security bảo vệ ServiceAccountName, image, hostPath và privileged.
- [ ] Namespace/Pod labels và nhóm subject không thể bị principal không tin cậy lợi dụng.

### Kiểm chứng và vận hành

- [ ] Positive tests thành công cho mọi API operation cần thiết.
- [ ] Negative tests **no** cho Secret/exec/token/RBAC/node quyền không cần.
- [ ] Đã phân biệt lỗi impersonation với kết quả authorization.
- [ ] CNI/network/TLS/CA được kiểm tra riêng; RBAC không được xem là firewall.
- [ ] Có audit cho RBAC binding drift, token request bất thường và patch workload.
- [ ] Có runbook thu hồi quyền/token, xem xét Secret/cloud IAM và phục hồi workload.
- [ ] Quyền của CI, GitOps, backup, scanning và monitoring controller được review sau nâng cấp cluster.

## 19. Bài tập tình huống có rubric

**Bối cảnh:** Một nền tảng đơn hàng có:

- **catalog-api:** chỉ cần đọc một ConfigMap, không gọi API server ở runtime nếu ConfigMap có thể mount.
- **price-controller:** cần watch ConfigMap thuộc namespace **catalog** và patch đúng ConfigMap **price-rules**.
- **release-runner:** cần cập nhật Deployment **catalog-api** từ pipeline sau khi quét/ký image.
- **ops-dashboard:** chỉ xem trạng thái Pod và log của workload được cấp quyền.
- **backup-controller:** cần quản lý một số VolumeSnapshot namespace-scoped theo CSI được phê duyệt.

Hiện tất cả sử dụng ServiceAccount **default** có một ClusterRoleBinding **edit** rộng; developer đề xuất nâng thành **cluster-admin** vì có lỗi Forbidden khi gọi **pods/log**.

**Nhiệm vụ:**

1. Lập ma trận subject → resource/subresource → verb → namespace/name cho từng thành phần.
2. Giải thích vì sao lỗi **get pods/log** không đòi cluster-admin, và cách cấp đúng subresource/verb.
3. Thiết kế RoleBindings thay cho ClusterRoleBinding edit; tách ServiceAccount cho từng workload.
4. Với **price-controller**, phân biệt **list/watch** cho toàn tập với **patch** một resourceName; đề xuất hai rule nếu cần.
5. Với **release-runner**, đưa ra ranh giới admission khi được patch Deployment và cơ chế tránh thay serviceAccountName/hostPath.
6. Với **catalog-api**, cân nhắc bỏ API token mount và dùng ConfigMap volume nếu phù hợp.
7. Với **backup-controller**, nêu nguy cơ đọc bản sao nhạy cảm và quyền tạo/mount PVC sau restore.
8. Viết positive/negative test bằng **kubectl auth can-i** và một phép thực thi an toàn trên namespace lab.
9. Thiết kế alert khi người dùng cấp **bind/escalate/impersonate** hoặc **nodes/proxy**.
10. Viết runbook nếu ServiceAccount token đã lộ và binding bị thay đổi.

### Rubric nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Đúng phạm vi | Namespace/ClusterRole/Binding dùng hợp lý; không có cluster-admin tùy tiện |
| Phân quyền đọc | get/list/watch tách theo nhu cầu; Secret không bị lộ |
| Phân quyền sửa | update/patch có resourceNames khi có thể, admission giới hạn field |
| Phân quyền tạo | create được nhận diện là quyền nhạy cảm, không giả định resourceNames đủ |
| Subresource | Có pods/log, pods/exec, serviceaccounts/token và nodes/proxy trong review |
| Danh tính | ServiceAccount riêng, projected token/automount chính xác |
| Kiểm thử | Test hợp lệ PASS, test trái phép FAIL và có cách phân biệt impersonation errors |
| Chuỗi cung ứng/runtime | Image/Pod Security/network policy/CI boundary được kết hợp |
| Vận hành | Audit/alert, permission contract, rollback và IR thực tế |

### Câu hỏi tự kiểm tra

1. Sự khác nhau giữa ServiceAccount identity và UID/GID chạy process container là gì?
2. Vì sao một RoleBinding tới ClusterRole vẫn chỉ cấp quyền trong namespace của RoleBinding?
3. **get**, **list** và **watch** có thể làm lộ mức dữ liệu khác nhau thế nào?
4. Vì sao **patch** không mặc nhiên an toàn hơn **update** khi áp dụng cho Deployment?
5. Có thể dùng **resourceNames** để chỉ cấp **create ConfigMap** tên **app-settings** không? Cần lớp gì thay thế?
6. Vì sao Role có **get secrets** là quyền có rủi ro cao dù Secret data hiển thị dưới dạng Base64?
7. Vì sao **create pods**, dù không có get Secret, vẫn có thể gây nguy hiểm?
8. **pods/log**, **pods/exec**, **pods/portforward** và **nodes/proxy** là những subresource khác nhau thế nào?
9. Nếu **kubectl auth can-i --as** báo **cannot impersonate**, kết luận ServiceAccount không có quyền được không?
10. Vì sao bật **automountServiceAccountToken: false** chưa đủ nếu Pod vẫn được cấp một projected token thủ công hoặc cloud credential?
11. Trong RBAC, hai RoleBinding cho một SA có cộng quyền hay role hẹp hơn sẽ ghi đè role rộng?
12. Khi token bị lộ, tại sao phải sửa nguyên nhân compromise chứ không chỉ restart Pod?

## 20. Tài liệu đối chiếu và ghi nhớ

**Nguồn chính thức để kiểm tra cú pháp và hành vi theo phiên bản Kubernetes:**

- Kubernetes — RBAC Authorization: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Service Accounts: https://kubernetes.io/docs/concepts/security/service-accounts/
- Kubernetes — Configure Service Accounts for Pods: https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/
- Kubernetes — Using RBAC Authorization: https://kubernetes.io/docs/reference/access-authn-authz/rbac/#role-and-clusterrole
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubectl — auth can-i: https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/

**Ghi nhớ:**

- **Kubernetes RBAC là allowlist của identity + verb + resource + scope.** Không có deny rule tường minh để ghi đè một Binding rộng.
- **Đọc, sửa và tạo là ba mức quyền khác nhau.** Phân biệt get/list/watch; patch/update; create/delete và quyền subresource.
- **resourceNames không ràng buộc create**, và list/watch ràng buộc tên cần field selector phù hợp. Khi cần kiểm soát tên/field lúc tạo hay sửa, dùng admission.
- **Có quyền tạo Pod/patch Deployment có thể mở đường chạy code hoặc sử dụng ServiceAccount mạnh.** Kết hợp Pod Security, admission, namespace isolation và audit.
- **ServiceAccount token là credential**, không để trong image/log; không tự mount token khi ứng dụng không cần Kubernetes API.
- **Kiểm thử cả phép được phép và bị từ chối** bằng principal được ủy quyền, rồi rà quyền hiệu lực, Secret/token, Node, CI và cloud IAM.
