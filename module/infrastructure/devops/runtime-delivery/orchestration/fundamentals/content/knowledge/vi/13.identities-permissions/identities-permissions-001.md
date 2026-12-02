# Phân biệt danh tính người vận hành, hệ thống tự động và workload

Trong một cluster Kubernetes, nhiều chủ thể cùng gửi yêu cầu đến API và sử dụng tài nguyên: kỹ sư vận hành chạy `kubectl`, pipeline CI/CD phát hành phiên bản, controller theo dõi trạng thái cluster, và Pod cần gọi Kubernetes API hoặc dịch vụ bên ngoài. Nếu tất cả cùng dùng một tài khoản quản trị, rất khó xác định ai đã thực hiện thay đổi, giới hạn quyền phù hợp và thu hồi quyền khi một thành phần không còn cần truy cập.

Vì vậy, cần phân biệt rõ **danh tính người vận hành**, **danh tính hệ thống tự động** và **danh tính workload**. Mỗi loại đại diện cho một chủ thể khác nhau, có vòng đời và nhu cầu quyền riêng. Kubernetes xác thực chủ thể qua API server, sau đó áp dụng cơ chế authorization như RBAC để quyết định chủ thể có được phép thực hiện hành động trên resource hay không.

Trong module **DevOps Orchestration Fundamentals**, người học cần hiểu cách cluster quản lý workload, rollout, tự phục hồi và phân quyền. Bài học này tập trung vào việc nhận diện chủ thể gửi yêu cầu, phân biệt danh tính Kubernetes với danh tính hệ điều hành hoặc cloud, và thiết kế quyền truy cập theo nguyên tắc tối thiểu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt danh tính của con người, hệ thống tự động và ứng dụng đang chạy trong Pod.
- Giải thích cách Kubernetes xác thực người dùng và ServiceAccount.
- Phân biệt authentication với authorization và vai trò của RBAC.
- Chọn phạm vi quyền phù hợp cho người vận hành, pipeline và workload.
- Sử dụng ServiceAccount, Role, ClusterRole và binding trong một ví dụ triển khai.
- Kiểm tra danh tính và quyền hiệu lực, đồng thời phát hiện cấu hình cấp quyền quá rộng.

## 1. Ba nhóm chủ thể trong một cluster

Một cluster có thể phục vụ nhiều nhóm chủ thể. Trước khi tạo Role hoặc cấp credential, hãy xác định chính xác chủ thể nào cần gọi API, gọi từ đâu và cần thao tác gì.

### Danh tính người vận hành

Đây là danh tính của người thật như kỹ sư nền tảng, SRE, quản trị viên cluster hoặc developer được phép xem trạng thái workload. Danh tính thường đến từ hệ thống định danh doanh nghiệp hoặc nhà cung cấp danh tính hỗ trợ OIDC, chứng thư client hay cơ chế xác thực tích hợp.

Một người có thể thuộc nhiều nhóm như `platform-admins`, `developers` hoặc `read-only-operators`. Nhóm giúp quản lý quyền theo vai trò công việc thay vì gán quyền riêng lẻ cho từng cá nhân. Khi nhân sự chuyển nhóm hoặc rời tổ chức, quyền có thể được điều chỉnh tại hệ thống định danh trung tâm.

Ví dụ nhu cầu:

- Developer chỉ xem Pod, log và Deployment trong namespace của nhóm.
- On-call operator được xem tài nguyên và thực hiện một số thao tác khôi phục có kiểm soát.
- Cluster administrator quản lý node, namespace, RBAC và cấu hình toàn cluster.

Không nên dùng một kubeconfig quản trị chung cho cả nhóm. Credential dùng chung làm mất khả năng quy trách nhiệm, gây khó khăn khi rotation và khiến việc thu hồi quyền của một cá nhân ảnh hưởng đến mọi người khác.

### Danh tính hệ thống tự động

Đây là danh tính của thành phần phần mềm thực hiện hành động thay cho con người hoặc theo lịch, chẳng hạn:

- CI/CD pipeline tạo hoặc cập nhật Deployment.
- GitOps controller đồng bộ manifest từ Git.
- Operator theo dõi custom resource và quản lý ứng dụng.
- Công cụ backup đọc trạng thái PVC hoặc tạo snapshot.
- Automation job kiểm tra trạng thái cluster và gửi kết quả về hệ thống quản lý.

Hệ thống tự động có thể chạy trong hoặc ngoài cluster. Pipeline bên ngoài thường xác thực bằng OIDC federation, chứng thư hoặc credential do nền tảng CI cấp. Controller chạy trong cluster thường dùng ServiceAccount. Cần cấp danh tính riêng cho từng pipeline hoặc controller theo đúng phạm vi nhiệm vụ.

Không nên để pipeline triển khai ứng dụng dùng tài khoản `cluster-admin` chỉ vì cấu hình ban đầu thuận tiện. Nếu pipeline chỉ cập nhật Deployment trong namespace `shop`, quyền của nó nên giới hạn vào resource và namespace đó. Quyền đọc Secret, tạo RoleBinding hoặc thay đổi tài nguyên cluster-wide chỉ được cấp khi quy trình thực sự cần và có kiểm soát.

### Danh tính workload

Đây là danh tính mà ứng dụng hoặc tiến trình chạy trong Pod sử dụng khi truy cập tài nguyên. Trong Kubernetes, danh tính phổ biến cho workload gọi Kubernetes API là **ServiceAccount**.

Ví dụ:

- Một controller cần đọc Pod và tạo ConfigMap trong namespace.
- Một ứng dụng cần đọc thông tin từ Kubernetes API để discovery dịch vụ.
- Một Pod cần lấy credential từ cloud secret manager hoặc truy cập object storage bằng workload identity.

Không phải workload nào cũng cần gọi Kubernetes API. Một web server chỉ nhận HTTP request có thể không cần token ServiceAccount. Nếu không cần API, nên tắt tự động mount token để giảm credential có sẵn trong container.

## 2. Danh tính Kubernetes khác danh tính hệ điều hành và cloud

Một Pod có thể liên quan đến nhiều lớp danh tính khác nhau:

| Lớp danh tính | Đại diện cho ai/cái gì? | Ví dụ |
|---|---|---|
| Kubernetes API identity | Chủ thể gọi API server | User/group từ OIDC, ServiceAccount |
| Linux process identity | User/group chạy tiến trình trong container | UID 10001, GID 10001 |
| Node identity | Máy hoặc node tham gia cluster | Node credential, kubelet identity |
| Cloud workload identity | Workload truy cập API của cloud provider | Federated identity gắn với ServiceAccount |
| Application identity | Danh tính ở tầng nghiệp vụ hoặc dịch vụ | OAuth client, mTLS certificate, API principal |

Các lớp này có thể liên kết nhưng không tự động đồng nhất. `runAsUser: 10001` trong Pod security context chỉ đặt UID của tiến trình trong container; nó không cấp quyền Kubernetes API cho UID đó. Tương tự, một ServiceAccount cho phép Pod xác thực với API server không có nghĩa tiến trình trong container chạy dưới Linux user cùng tên.

Một Pod có thể dùng ServiceAccount để gọi Kubernetes API, đồng thời dùng workload identity để truy cập object storage trên cloud, và chạy tiến trình dưới UID không phải root. Ba cơ chế giải quyết ba ranh giới bảo mật khác nhau.

## 3. Authentication và Authorization là hai bước khác nhau

Khi một client gửi yêu cầu đến Kubernetes API server, cluster cần trả lời hai câu hỏi:

1. **Authentication (xác thực):** yêu cầu đến từ danh tính nào?
2. **Authorization (phân quyền):** danh tính đó có được phép thực hiện hành động này trên tài nguyên đó không?

Authentication thành công không có nghĩa yêu cầu được phép. Một developer có thể đăng nhập hợp lệ nhưng không có quyền xóa Pod trong namespace production. Ngược lại, RoleBinding có thể khai báo quyền phù hợp nhưng client vẫn không sử dụng được nếu credential không xác thực được.

```mermaid
flowchart TD
    A[Client gui request den API server] --> B[Authentication]
    B --> C{Xac dinh duoc danh tinh?}
    C -->|Khong| D[Tu choi: Unauthorized]
    C -->|Co| E[Authorization]
    E --> F{Co quyen thuc hien?}
    F -->|Khong| G[Tu choi: Forbidden]
    F -->|Co| H[Admission va validation]
    H --> I[Thuc hien thao tac neu hop le]
```

Sau authorization, request còn có thể đi qua admission control, validation và các bước xử lý API khác. Vì vậy, có quyền theo RBAC không bảo đảm mọi yêu cầu đều được chấp nhận; policy hoặc validation vẫn có thể từ chối.

## 4. Kubernetes biểu diễn các loại danh tính như thế nào?

### User và Group

Kubernetes không cung cấp API resource `User` hoặc `Group` để tạo người dùng như cách tạo Pod hay ServiceAccount. Danh tính người dùng thường được cung cấp bởi authenticator được cấu hình trên API server hoặc nhà cung cấp cluster.

Sau khi xác thực, API server nhận được thông tin như username và group membership. Authorizer sử dụng những thông tin đó để đánh giá quyền. Ví dụ, danh tính có username `linh@example.com` và group `developers` có thể được RoleBinding gắn với Role chỉ đọc trong namespace `shop`.

Do User/Group thường nằm ở hệ thống bên ngoài, việc thêm hoặc xóa nhân sự nên được quản lý tại identity provider. Kubernetes RBAC tham chiếu username hoặc group tương ứng; nó không thay thế quy trình vòng đời tài khoản doanh nghiệp.

### ServiceAccount

ServiceAccount là API resource namespaced, dùng để cung cấp danh tính cho tiến trình chạy trong Pod hoặc automation trong cluster. Mỗi namespace có một ServiceAccount tên `default` được tạo sẵn. Nếu Pod không chỉ định `spec.serviceAccountName`, Pod thường sử dụng ServiceAccount `default` của namespace đó.

Có thể tạo ServiceAccount riêng:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-reader
  namespace: shop
automountServiceAccountToken: false
```

Sau đó gắn vào Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-sync
  namespace: shop
spec:
  serviceAccountName: catalog-reader
  automountServiceAccountToken: false
  containers:
    - name: sync
      image: registry.example.com/shop/catalog-sync:1.0.0
      command: ["./sync"]
```

Ví dụ này cố ý tắt token tự động mount. Nếu ứng dụng cần gọi Kubernetes API, có thể bật lại ở Pod hoặc ServiceAccount, hoặc dùng projected ServiceAccount token với audience và thời hạn phù hợp. Nếu không gọi API, giữ token ở trạng thái không được mount sẽ giảm credential không cần thiết trong container.

### Token của ServiceAccount

Các Kubernetes version hiện đại sử dụng TokenRequest API và projected volume để cấp token ServiceAccount có thời hạn, audience và ràng buộc phù hợp. Kubelet có thể luân chuyển token được project khi gần hết hạn. Cách này an toàn hơn việc tạo token dài hạn và lưu trong Secret để dùng mãi.

Không nên mặc định tạo Secret kiểu `kubernetes.io/service-account-token` cho mọi ServiceAccount. Token dài hạn có thể tồn tại lâu sau khi workload hoặc người quản lý thay đổi. Chỉ dùng khi có yêu cầu tương thích đặc biệt và đã có kế hoạch bảo vệ, rotation, thu hồi.

## 5. RBAC: cấp quyền dựa trên vai trò

Role-Based Access Control (RBAC) là cơ chế authorization phổ biến trong Kubernetes. RBAC mô tả quyền qua các rule, sau đó liên kết rule với User, Group hoặc ServiceAccount bằng binding.

Các thành phần chính:

- **Role:** tập hợp quyền trong một namespace.
- **ClusterRole:** tập hợp quyền có thể áp dụng ở phạm vi cluster hoặc được tham chiếu từ RoleBinding trong namespace.
- **RoleBinding:** gắn Role hoặc ClusterRole với subject trong một namespace.
- **ClusterRoleBinding:** gắn ClusterRole với subject ở phạm vi toàn cluster.

RBAC chủ yếu là mô hình cộng quyền: một subject có thể nhận quyền từ nhiều binding và các quyền được cộng lại. Kubernetes RBAC không có rule từ chối để ghi đè quyền được cấp từ binding khác. Vì vậy, muốn giảm quyền phải rà soát toàn bộ binding liên quan, không chỉ thêm một Role mới.

### Ví dụ: developer chỉ đọc workload trong namespace

Role sau cho phép đọc Pod, Deployment, ReplicaSet và xem log Pod trong namespace `shop`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: workload-viewer
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods", "pods/log"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
```

RoleBinding gắn Role với group `developers`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: developers-view-workloads
  namespace: shop
subjects:
  - kind: Group
    name: developers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: workload-viewer
  apiGroup: rbac.authorization.k8s.io
```

Các thành viên đã được identity provider xác thực và nhận group `developers` có thể xem các resource được khai báo trong namespace `shop`. Binding này không tự cấp quyền tương tự trong namespace khác.

### Ví dụ: pipeline chỉ cập nhật Deployment trong một namespace

Tạo ServiceAccount cho pipeline trong namespace `shop`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-deployer
  namespace: shop
automountServiceAccountToken: false
```

Role giới hạn quyền quản lý Deployment:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: deployment-updater
  namespace: shop
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch", "update"]
```

RoleBinding gắn quyền với ServiceAccount:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-pipeline-deployer
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: catalog-deployer
    namespace: shop
roleRef:
  kind: Role
  name: deployment-updater
  apiGroup: rbac.authorization.k8s.io
```

Pipeline cần một cách xác thực an toàn để có được danh tính ServiceAccount này. Nếu pipeline chạy ngoài cluster, không nên sao chép token dài hạn vào biến CI. Có thể dùng OIDC federation hoặc cơ chế credential ngắn hạn được nền tảng hỗ trợ để đổi lấy token có audience phù hợp. Nếu pipeline chạy trong cluster, Pod có thể sử dụng ServiceAccount trực tiếp và chỉ mount token khi thực sự cần gọi API.

Role ở ví dụ giả định Deployment đã tồn tại và pipeline chỉ cập nhật phiên bản hoặc cấu hình của Deployment đó. Role không cấp quyền tạo Deployment mới, đọc Secret, sửa Service, tạo RoleBinding hoặc thay đổi tài nguyên cluster-wide. Nếu quy trình cần tạo Deployment, hãy bổ sung verb `create` sau khi xác định rõ nhu cầu; không thêm quyền rộng theo thói quen.

ServiceAccount trong ví dụ đặt `automountServiceAccountToken: false` để không tự mount token vào Pod một cách mặc định. Nếu pipeline chạy dưới dạng Pod trong cluster và cần gọi Kubernetes API bằng ServiceAccount này, Pod đó phải bật mount token một cách tường minh, chẳng hạn đặt `spec.automountServiceAccountToken: true`, hoặc khai báo projected token phù hợp. Nếu pipeline chạy bên ngoài cluster, dùng cơ chế federation/token ngắn hạn thay vì lưu token dài hạn.

## 6. Quyền trong namespace và quyền toàn cluster

Phạm vi của binding quyết định phạm vi áp dụng quyền:

| Binding | Role được tham chiếu | Phạm vi quyền |
|---|---|---|
| RoleBinding | Role | Namespace chứa RoleBinding |
| RoleBinding | ClusterRole | Namespace chứa RoleBinding, theo các rule áp dụng được cho resource namespaced |
| ClusterRoleBinding | ClusterRole | Toàn cluster, gồm quyền trên resource cluster-scoped và namespaced theo rule |

Ví dụ, `ClusterRole` chứa quyền đọc Pod có thể được tham chiếu bằng RoleBinding trong namespace `shop`, nhờ đó quyền đọc Pod chỉ có hiệu lực trong namespace đó. Nếu dùng ClusterRoleBinding cho cùng ClusterRole, quyền có thể áp dụng trên tất cả namespace.

Một số tài nguyên là cluster-scoped, ví dụ Node, PersistentVolume, Namespace và ClusterRole. Role namespaced không thể cấp quyền truy cập cluster-scoped resource. Muốn cấp quyền trên các tài nguyên đó cần ClusterRole và binding phù hợp.

Nên bắt đầu từ namespace scope. Chỉ dùng ClusterRoleBinding khi nhiệm vụ thực sự cần quản lý toàn cluster, chẳng hạn controller cần theo dõi Node hoặc operator quản lý resource ở nhiều namespace.

## 7. Danh tính workload truy cập dịch vụ bên ngoài

ServiceAccount token có thể dùng để xác thực với Kubernetes API. Nhưng nếu ứng dụng cần truy cập cloud object storage, message service hoặc secret manager, không nên mặc định dùng quyền của node hoặc nhúng access key tĩnh vào image.

Nhiều nền tảng hỗ trợ **workload identity federation**: workload trình bày danh tính Kubernetes đã được xác thực, thường dựa trên ServiceAccount token có audience phù hợp; cloud identity provider xác minh token và cấp credential ngắn hạn cho một principal cloud. Cách cấu hình cụ thể phụ thuộc nhà cung cấp và cluster.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant W as Workload Pod
    participant K as Kubernetes API / Token issuer
    participant I as Cloud identity provider
    participant R as Cloud resource
    W->>K: Nhan projected ServiceAccount token
    W->>I: Trinh token voi audience phu hop
    I->>I: Xac minh issuer, subject va claims
    I-->>W: Cap credential ngan han
    W->>R: Goi API bang cloud identity
    R-->>W: Tra ket qua theo IAM policy
```

Điểm quan trọng là quyền Kubernetes và quyền cloud là hai lớp authorization riêng:

- RBAC quyết định Pod có được gọi Kubernetes API để đọc Pod, Secret hoặc cập nhật resource hay không.
- IAM/policy của cloud quyết định workload có được đọc bucket, ghi object hoặc truy cập dịch vụ cloud hay không.

Một Pod có thể không có quyền đọc bất kỳ resource Kubernetes nào nhưng vẫn có quyền ghi vào một bucket cụ thể qua cloud workload identity. Ngược lại, quyền đọc Pod trong cluster không tự cấp quyền truy cập bucket.

## 8. Nguyên tắc cấp quyền tối thiểu

Least privilege nghĩa là mỗi chủ thể chỉ có đúng quyền cần để hoàn thành nhiệm vụ, trong đúng phạm vi và thời gian cần thiết.

Một số nguyên tắc thực tế:

- **Tách danh tính theo nhiệm vụ:** mỗi pipeline, controller và workload quan trọng nên có ServiceAccount hoặc principal riêng.
- **Không dùng mặc định quyền quản trị:** tránh `cluster-admin` cho pipeline hoặc ứng dụng nếu không có lý do rõ ràng.
- **Giới hạn namespace:** dùng Role và RoleBinding khi có thể; chỉ cấp ClusterRoleBinding cho tác vụ cluster-wide.
- **Chọn đúng verbs:** `get` không giống `list` hoặc `watch`; `patch`/`update` có thể thay đổi cấu hình; `delete` cần được xem xét riêng.
- **Hạn chế Secret:** quyền đọc Secret có thể làm lộ credential của nhiều workload trong namespace; không cấp kèm quyền xem Pod một cách tùy tiện.
- **Dùng credential ngắn hạn:** ưu tiên OIDC, TokenRequest và federation thay cho token hoặc key tĩnh tồn tại lâu.
- **Tắt token không cần thiết:** đặt `automountServiceAccountToken: false` cho Pod không gọi Kubernetes API.
- **Rà soát và thu hồi:** xóa binding, thu hồi credential hoặc vô hiệu hóa principal khi nhiệm vụ kết thúc.
- **Ghi nhận và kiểm toán:** dùng audit log, lịch sử GitOps/CI và log định danh để truy vết thay đổi.

Đặc biệt cẩn trọng với quyền `create` trên Pod hoặc workload controller. Một chủ thể có thể tạo Pod chạy dưới ServiceAccount có quyền cao hơn nếu policy không giới hạn việc gán ServiceAccount. Tương tự, quyền tạo hoặc sửa RoleBinding có thể dẫn đến tự cấp thêm quyền. Cần xem xét quyền trên `serviceaccounts`, `secrets`, `pods`, workload controllers và RBAC resources như một tập liên quan.

## 9. Kiểm tra danh tính và quyền hiệu lực

Không nên suy luận quyền chỉ từ tên Role hoặc nội dung manifest. Hãy kiểm tra danh tính mà API server thực sự nhận và hỏi authorization engine về hành động cụ thể.

Một số lệnh hữu ích:

```bash
kubectl auth whoami
kubectl auth can-i get pods -n shop
kubectl auth can-i patch deployments.apps -n shop
kubectl auth can-i get secrets -n shop
kubectl get role,rolebinding -n shop
kubectl get clusterrole,clusterrolebinding
```

`kubectl auth whoami` hiển thị thông tin danh tính của client hiện tại nếu cluster/client version hỗ trợ. `kubectl auth can-i` kiểm tra quyền của danh tính đang dùng. Quản trị viên có thể kiểm tra cho subject cụ thể bằng tùy chọn `--as` hoặc `--as-group`, nhưng việc impersonation chỉ hoạt động khi người gọi có quyền impersonate tương ứng.

Ví dụ kiểm tra ServiceAccount của pipeline:

```bash
kubectl auth can-i patch deployments.apps \
  --as=system:serviceaccount:shop:catalog-deployer \
  -n shop

kubectl auth can-i get secrets \
  --as=system:serviceaccount:shop:catalog-deployer \
  -n shop
```

Kết quả mong muốn là `yes` cho quyền cập nhật Deployment và `no` cho quyền đọc Secret, theo Role đã khai báo ở ví dụ. Đây là phép kiểm tra authorization; nó không chứng minh pipeline đã có credential hợp lệ để xác thực bằng danh tính đó.

Để kiểm tra ServiceAccount được gắn vào Pod:

```bash
kubectl get pod catalog-sync -n shop \
  -o jsonpath='{.spec.serviceAccountName}'

kubectl describe pod catalog-sync -n shop
```

Không cần in token ra terminal để xác nhận danh tính. Hãy kiểm tra `serviceAccountName`, projected volume, cấu hình automount và quyền hiệu lực.

## 10. Chẩn đoán sự cố truy cập

| Biểu hiện | Lớp cần kiểm tra | Nguyên nhân có thể |
|---|---|---|
| `Unauthorized` | Authentication | Credential hết hạn, issuer/audience sai, chứng thư hoặc token không hợp lệ |
| `Forbidden` | Authorization | Thiếu Role/ClusterRole hoặc binding, sai namespace, thiếu verb/resource |
| Pod không có token trong filesystem | ServiceAccount token projection | Automount bị tắt, cấu hình projected volume hoặc token audience không phù hợp |
| Workload gọi cloud API bị từ chối | Cloud workload identity/IAM | Subject mapping, issuer, audience hoặc IAM policy sai |
| Developer xem được namespace khác | RBAC scope | Có ClusterRoleBinding hoặc binding bổ sung cấp quyền rộng |
| Pipeline có thể đọc Secret không cần thiết | Least privilege | Role dùng wildcard hoặc quyền Secret được cấp chung |
| Pod dùng ServiceAccount mặc định | Pod specification | Không khai báo `serviceAccountName` hoặc chart/manifest bỏ sót |

Quy trình điều tra:

1. Xác định request được gửi bởi người, pipeline hay Pod; ghi lại namespace, resource, verb và thời điểm.
2. Xác minh danh tính client bằng `kubectl auth whoami` hoặc log/audit của identity provider.
3. Phân biệt lỗi xác thực (`Unauthorized`) với lỗi phân quyền (`Forbidden`).
4. Kiểm tra ServiceAccount của Pod, token projection, issuer và audience nếu workload identity được dùng.
5. Kiểm tra Role, ClusterRole, RoleBinding và ClusterRoleBinding liên quan; tính cả quyền được kế thừa từ group.
6. Dùng `kubectl auth can-i` để xác nhận hành động cụ thể.
7. Kiểm tra admission policy hoặc policy của cloud nếu authorization đã cho phép nhưng request vẫn bị từ chối.
8. Sau khi sửa, kiểm tra lại quyền cần có và quyền không được phép có.

Không chia sẻ token, kubeconfig client key hoặc nội dung Secret khi gửi log sự cố. Khi cần cung cấp bằng chứng, che credential và chỉ giữ thông tin định danh không nhạy cảm, resource, verb, namespace và mã lỗi.

## 11. Những lỗi thiết kế thường gặp

**Dùng chung tài khoản admin cho người và pipeline.** Không thể phân biệt hành động và khó thu hồi quyền theo chủ thể. Hãy tách danh tính con người và automation.

**Cho mọi Pod dùng ServiceAccount `default`.** Các workload có thể vô tình dùng chung quyền nếu ServiceAccount mặc định được cấp binding. Tạo ServiceAccount riêng theo nhiệm vụ và không cấp quyền cho default nếu không cần.

**Coi UID trong container là danh tính Kubernetes.** `runAsUser` kiểm soát user của tiến trình Linux; ServiceAccount hoặc user/group đã xác thực mới là danh tính dùng cho Kubernetes API.

**Cấp `cluster-admin` để sửa lỗi Forbidden.** Cách này che giấu quyền thiếu cụ thể và mở rộng tác động khi credential bị lộ. Hãy thêm đúng resource và verb trong đúng namespace.

**Dùng token ServiceAccount dài hạn trong CI.** Token có thể bị sao chép và tồn tại sau khi pipeline không còn cần quyền. Ưu tiên federation hoặc token ngắn hạn.

**Cho rằng RoleBinding chỉ cấp quyền từ Role namespaced.** RoleBinding cũng có thể tham chiếu ClusterRole; quyền vẫn giới hạn theo namespace của binding đối với resource namespaced. Cần đọc cả `roleRef` và loại binding.

**Cho rằng RBAC có quyền deny để thu hồi quyền khác.** RBAC là mô hình cộng quyền. Phải rà soát và gỡ binding đã cấp quyền rộng thay vì thêm một rule từ chối.

**Cấp quyền đọc Secret cùng quyền xem workload.** Secret có thể chứa password, token hoặc private key. Chỉ cấp quyền này cho chủ thể thực sự cần và kiểm soát audit.

## 12. Nguyên tắc vận hành danh tính và quyền

- **Nhận diện chủ thể trước khi cấp quyền:** xác định người, pipeline, controller hay workload đang cần truy cập.
- **Tách các lớp danh tính:** Kubernetes API, Linux process, node, cloud workload và application identity có mục tiêu khác nhau.
- **Xác thực tập trung cho con người:** dùng identity provider và group; không dùng kubeconfig chia sẻ.
- **Dùng ServiceAccount riêng cho workload:** chỉ mount token khi cần gọi Kubernetes API.
- **Phân quyền theo nhiệm vụ và phạm vi:** ưu tiên Role/RoleBinding; chỉ dùng quyền cluster-wide khi thực sự cần.
- **Giới hạn credential:** dùng token ngắn hạn, OIDC federation, rotation và thu hồi khi kết thúc nhiệm vụ.
- **Kiểm tra quyền hiệu lực:** dùng `kubectl auth can-i`, audit log và kiểm tra binding thực tế.
- **Theo dõi thay đổi:** ghi lại ai hoặc hệ thống nào đã thay đổi workload, RBAC và cấu hình bảo mật.

Danh tính người vận hành đại diện cho con người; danh tính hệ thống tự động đại diện cho pipeline hoặc controller; danh tính workload đại diện cho tiến trình chạy trong Pod. Khi tách rõ ba nhóm, liên kết đúng với authentication và RBAC, rồi cấp quyền tối thiểu theo namespace và nhiệm vụ, cluster dễ kiểm soát hơn và sự cố credential có phạm vi ảnh hưởng nhỏ hơn.
