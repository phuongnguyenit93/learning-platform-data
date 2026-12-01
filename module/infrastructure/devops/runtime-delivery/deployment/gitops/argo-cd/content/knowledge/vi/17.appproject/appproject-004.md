# Cho phép hoặc chặn loại tài nguyên cấp namespace và cấp cluster

AppProject cho phép Argo CD giới hạn loại đối tượng mà các Application trong project được quản lý. Quy tắc này giúp tách quyền triển khai workload thông thường khỏi quyền tạo tài nguyên có phạm vi rộng như Namespace, ClusterRole hoặc CustomResourceDefinition.

Muốn viết policy đúng, cần trả lời ba câu hỏi theo thứ tự: tài nguyên thuộc API group nào, Kind nào và scope nào? Sau đó chọn đúng danh sách cho phép hoặc chặn của AppProject. Một rule đúng tên nhưng đặt vào danh sách sai scope không tạo ra giới hạn như mong muốn.

Bài này giải thích bốn field policy, cách đọc kết quả khi allow và deny cùng khớp, ranh giới với Kubernetes RBAC, rồi thực hành các ca được phép và bị từ chối trong project riêng.

## 1. Scope do loại API quyết định

Kubernetes có tài nguyên namespaced và cluster-scoped. Namespace tổ chức các đối tượng có scope namespaced; các loại như Node hoặc Namespace không nằm bên trong một namespace. [Kubernetes: Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

| Tài nguyên | API group | Scope | Điểm dễ nhầm |
|---|---|---|---|
| ConfigMap | `""` | Namespaced | Core API group là chuỗi rỗng |
| Service | `""` | Namespaced | Không dùng group `v1` |
| Deployment | `apps` | Namespaced | Kind là `Deployment`, không phải `deployments` |
| NetworkPolicy | `networking.k8s.io` | Namespaced | Không thuộc core API group |
| Role, RoleBinding | `rbac.authorization.k8s.io` | Namespaced | Có chữ RBAC nhưng vẫn có scope namespace |
| ClusterRole, ClusterRoleBinding | `rbac.authorization.k8s.io` | Cluster | Khác Role và RoleBinding |
| Namespace | `""` | Cluster | Bản thân đối tượng Namespace là cluster-scoped |
| CustomResourceDefinition | `apiextensions.k8s.io` | Cluster | Định nghĩa API, không phải mọi instance của API đó |
| StorageClass | `storage.k8s.io` | Cluster | Destination namespace không giới hạn đối tượng này |

Không xác định scope bằng việc file có dòng `metadata.namespace` hay không. Một Deployment không ghi namespace vẫn là loại namespaced; namespace có thể được bổ sung từ ngữ cảnh triển khai. Thêm `metadata.namespace` vào manifest Namespace không biến nó thành tài nguyên namespaced.

Đọc API discovery của cluster đích:

```bash
kubectl --context training-target api-resources --namespaced=true -o wide
kubectl --context training-target api-resources --namespaced=false -o wide
```

Xem cột API version, namespaced và kind. Nếu không có quyền discovery hoặc API chưa được cài, ghi rõ giới hạn đó, không đoán scope từ tên thư mục chứa manifest.

### CRD và custom resource là hai loại cần cấp quyền riêng

Ví dụ CRD định nghĩa `Widget` trong group `training.example.com`. Chính CRD là `apiextensions.k8s.io/CustomResourceDefinition`, scope cluster. Những Widget được tạo theo API đó có scope namespaced hoặc cluster theo cấu hình CRD.

Cho phép `Widget` không có nghĩa cho phép cài CRD. Cho phép cài CRD cũng không tự động cho phép mọi Widget. Hãy kiểm tra scope của API đã đăng ký và viết rule cho từng loại cần quản lý. [Kubernetes: Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/).

## 2. Viết `group` và `kind` đúng

Một rule loại tài nguyên sử dụng API group và Kind, không sử dụng toàn bộ `apiVersion`:

```yaml
# Manifest workload
apiVersion: apps/v1
kind: Deployment
```

```yaml
# Rule trong AppProject
group: apps
kind: Deployment
```

Với core API:

```yaml
# Manifest workload
apiVersion: v1
kind: ConfigMap
```

```yaml
# Rule trong AppProject
group: ""
kind: ConfigMap
```

Các lỗi thường gặp:

| Rule sai | Lý do |
|---|---|
| `group: apps/v1` | Đã đưa version vào group |
| `group: v1` cho ConfigMap | Core group phải rỗng |
| `kind: deployments` | Dùng tên resource số nhiều thay cho Kind |
| `kind: deployment` | Không khớp cách viết Kind `Deployment` |
| Chặn Namespace trong `namespaceResourceBlacklist` | Đặt sai scope |
| Chặn NetworkPolicy với `group: ""` | Sai group của API hiện hành |

Wildcard phải được ghi như chuỗi YAML:

```yaml
group: "*"
kind: "*"
```

Hai wildcard ở đây nghĩa là khớp mọi group và kind trong danh sách có scope tương ứng. Nó không tự đổi scope và không cấp quyền Kubernetes API.

## 3. Bốn field policy của AppProject

Tên field của API vẫn dùng `Whitelist` và `Blacklist`. Trong diễn giải, ta gọi chúng là danh sách cho phép và danh sách chặn.

| Field | Đối tượng được xét | Vai trò |
|---|---|---|
| `namespaceResourceWhitelist` | Loại namespaced | Giới hạn tập loại được phép khi dùng allowlist tường minh |
| `namespaceResourceBlacklist` | Loại namespaced | Loại bỏ các loại không được quản lý |
| `clusterResourceWhitelist` | Loại cluster-scoped | Xác định tập loại được phép |
| `clusterResourceBlacklist` | Loại cluster-scoped | Chặn các loại khớp, kể cả khi allowlist cũng cho phép |

Các field được mô tả trong ví dụ AppProject và kiểu API chính thức. Một số phiên bản còn hỗ trợ hạn chế theo tên đối tượng cluster-scoped; bài này tập trung group/kind, không yêu cầu phần mở rộng theo tên. Kiểm tra CRD và server của môi trường trước khi dùng field phụ thuộc phiên bản. [Argo CD: Project specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/), [manifest project mẫu chính thức](https://github.com/argoproj/argo-cd/blob/stable/docs/operator-manual/project.yaml).

### Tài nguyên cấp cluster: cần được cho phép và không bị chặn

Mô hình quyết định:

```text
Được phép theo loại
    = có rule cluster allowlist khớp
      VÀ không có rule cluster denylist khớp
```

Nếu cluster allowlist không có rule nào, không có loại cluster-scoped nào được cho phép theo danh sách đó. Chỉ thêm một deny rule không tạo ra quyền cho các loại cluster khác.

Ví dụ chỉ cho phép Namespace ở tầng loại tài nguyên:

```yaml
spec:
  clusterResourceWhitelist:
    - group: ""
      kind: Namespace
```

Điều này không cho phép ClusterRole hoặc CRD. Nó cũng không giới hạn tên Namespace chỉ bằng destination namespace của Application; Namespace là đối tượng cluster-scoped. Nếu cần hạn chế chi tiết hơn, dùng cơ chế hỗ trợ đúng phiên bản cùng Kubernetes RBAC/admission phù hợp.

### Tài nguyên namespaced: chú ý allowlist không khai báo và danh sách rỗng

Khi không khai báo namespace allowlist, mô hình truyền thống là cho phép các loại namespaced trừ các loại bị blacklist chặn. Khi khai báo allowlist tường minh, loại tài nguyên phải nằm trong tập cho phép và không bị denylist chặn.

Không gộp “không khai báo field” với “khai báo danh sách rỗng” thành một quy tắc chung. Trong mã nguồn hiện hành, allowlist namespaced `nil` và danh sách rỗng tường minh được phân biệt; danh sách rỗng không tạo ra loại được cho phép. Kiểm tra cấu hình live sau khi đi qua công cụ tạo YAML/API thay vì suy từ template đầu vào. [Mã nguồn AppProject: IsGroupKindNamePermitted](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/app_project_types.go).

Nếu muốn biểu đạt rõ “chặn mọi loại namespaced”, một rule deny wildcard là minh họa dễ đọc:

```yaml
spec:
  namespaceResourceBlacklist:
    - group: "*"
      kind: "*"
```

Không dùng đoạn rút gọn này để thay toàn bộ project đang chạy. Khi sửa project, phải giữ các field và phạm vi quản lý đã được xem xét.

## 4. Allow và deny cùng khớp: deny chặn

Giả sử:

```yaml
spec:
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
  namespaceResourceBlacklist:
    - group: ""
      kind: Service
```

Kết quả ở tầng loại tài nguyên:

| Loại | Khớp allowlist? | Khớp denylist? | Kết quả |
|---|---|---|---|
| ConfigMap | Có | Không | Cho phép |
| Service | Có | Có | Chặn |
| Secret | Không | Không | Chặn do không nằm trong allowlist tường minh |
| Deployment | Không | Không | Chặn do không nằm trong allowlist tường minh |

Thứ tự các hàng YAML không làm rule cho phép thắng rule chặn. Không dùng một wildcard deny rồi thêm allow cụ thể với kỳ vọng allow đó là ngoại lệ ưu tiên cao hơn.

Ví dụ cluster:

```yaml
spec:
  clusterResourceWhitelist:
    - group: "*"
      kind: "*"
  clusterResourceBlacklist:
    - group: rbac.authorization.k8s.io
      kind: "*"
```

ClusterRole và ClusterRoleBinding bị chặn theo group, nhưng wildcard allow vẫn mở rất nhiều loại khác. Ví dụ này minh họa logic, không phải cấu hình khuyến nghị cho project ứng dụng thông thường. Một allowlist hẹp thường giúp nhìn rõ các khả năng mà project được cấp hơn.

## 5. AppProject là một lớp kiểm soát, không thay Kubernetes RBAC

Để một thao tác triển khai thực hiện được, cần xét nhiều lớp:

```mermaid
flowchart LR
    U[Người dùng hoặc pipeline] --> R[Quyền thao tác Application trong Argo CD]
    R --> P[AppProject: nguồn, đích, loại tài nguyên]
    P --> K[Kubernetes API: credentials và RBAC]
    K --> A[Admission và kiểm tra API]
    A --> O[Đối tượng live]
```

Bảng phân biệt:

| Cơ chế | Câu hỏi |
|---|---|
| Argo CD RBAC | Người dùng này có được sync hoặc sửa Application/project không? |
| AppProject resource rules | Application thuộc project có được quản lý loại này không? |
| Kubernetes RBAC | Credentials dùng ở cluster đích có được thực hiện verb trên resource không? |
| Admission/API validation | Nội dung đối tượng có được chấp nhận theo các policy và quy tắc API không? |

Cho phép ConfigMap trong project không cấp cho service account của Argo CD quyền `create` hoặc `patch` ConfigMap. Ngược lại, credentials có quyền Kubernetes rộng không làm một loại tài nguyên bị AppProject chặn trở thành hợp lệ cho Application đó. Kubernetes RBAC quyết định quyền dựa trên principal và policy API tương ứng. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

AppProject cũng không phải một admission controller cho mọi yêu cầu trực tiếp vào cluster. Người dùng có quyền Kubernetes độc lập có thể gọi API ngoài Argo CD theo quyền của họ. Muốn thực thi giới hạn cho mọi đường ghi cần thiết kế các lớp quyền và admission tương ứng.

### Giới hạn theo Kind không kiểm tra mọi nội dung Pod spec

Cho phép Deployment tức là cho phép một manifest có Pod template. Chặn loại Pod trong project không ngăn Deployment controller tạo Pod phụ thuộc của Deployment hợp lệ. Tương tự, chặn Role không tự đánh giá mọi quyền của service account mà một workload sử dụng.

Những yêu cầu như cấm container đặc quyền, cấm hostPath hoặc giới hạn service account cần policy nội dung phù hợp ở lớp Kubernetes. Danh sách loại tài nguyên không thay thế việc đó.

### Ai được sửa project cũng là một phần mô hình quyền

Nếu một đội có thể tự mở rộng allowlist hoặc chuyển Application sang project rộng hơn, các giới hạn ban đầu có thể bị thay đổi theo quyền họ đang có. Phân quyền sửa AppProject và nguồn Git quản lý nó cần phù hợp mục tiêu vận hành. Không cho Application thông thường tự quản lý AppProject của mình chỉ vì cả hai đều là tài nguyên namespaced.

## 6. Chọn policy cho một project ứng dụng

Một hướng thiết kế là bắt đầu với các loại workload cần dùng, không cấp cluster resources nếu chưa có nhu cầu rõ ràng, rồi bổ sung có xem xét.

Ví dụ rút gọn:

```yaml
spec:
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
  namespaceResourceBlacklist:
    - group: rbac.authorization.k8s.io
      kind: Role
    - group: rbac.authorization.k8s.io
      kind: RoleBinding
  clusterResourceWhitelist: []
```

Danh sách trên chỉ là một ví dụ, không đủ cho mọi chart. Một chart có thể render ServiceAccount, Ingress, HPA hoặc Job; cần đọc output thực tế, không mở wildcard chỉ vì sync đầu báo thiếu một loại.

Việc liệt kê ReplicaSet/Pod còn liên quan đến quan sát cây tài nguyên. Tài liệu hiện hành cho biết allowlist namespaced có thể lọc các child resource hiển thị trong cây UI; Deployment có thể được thấy nhưng các node con bị ẩn nếu loại của chúng không được phép. Tài nguyên vẫn có thể tồn tại trong cluster. [Argo CD: Projects, resource permissions](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Không kết luận Pod bị xóa chỉ vì không thấy trong cây. Đồng thời, thêm Pod vào allowlist mở quyền quản lý trực tiếp loại Pod cho Application, không chỉ thay đổi hình thức hiển thị. Cần cân nhắc cả observability lẫn tập loại được phép.

## 7. Thực hành ba Application trong project riêng

Lab tách ba Application để mỗi kết quả dễ giải thích:

1. ConfigMap được phép.
2. Service nằm trong allowlist nhưng bị denylist chặn.
3. Namespace nằm trong allowlist cluster nhưng bị denylist cluster chặn; sau đó được cho phép bằng một thay đổi project đã kiểm soát.

Không có workload thật hoặc Secret. Namespace `project-types-lab` đã được chuẩn bị; Namespace `project-types-extra` chưa tồn tại và chỉ được tạo trong giai đoạn cho phép. Không sử dụng hoặc sửa project `default` hay project dùng chung.

### 7.1. Chuẩn bị context và repository

Lab dùng cluster chứa Argo CD làm cluster đích để URL `https://kubernetes.default.svc` có ý nghĩa rõ ràng. Nếu dùng cluster từ xa, phải thay bằng server URL đăng ký tương ứng và kiểm tra credentials riêng.

Các lệnh dùng Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
PROJECT=resource-types-lab
TARGET_NAMESPACE=project-types-lab

argocd version --argocd-context "$ARGO_CONTEXT"
kubectl --context "$TARGET_CONTEXT" get namespace "$TARGET_NAMESPACE"
kubectl --context "$TARGET_CONTEXT" get namespace project-types-extra
```

Lệnh cuối phải cho biết Namespace extra chưa tồn tại. Nếu đã tồn tại, không nhận nó vào lab; chọn tên riêng và sửa nhất quán các ví dụ. Người thực hành cần quyền quản lý project lab và Applications tương ứng. Credentials Argo CD ở cluster đích cần được chuẩn bị để phân biệt lỗi project với lỗi Kubernetes RBAC; không cấp cluster-admin chỉ để làm bài.

Cấu trúc repository gợi ý:

```text
bootstrap/
  resource-types-project.yaml
  resource-types-applications.yaml
lab/
  project-types-allowed/
    configmap.yaml
  project-types-service-denied/
    service.yaml
  project-types-cluster/
    namespace.yaml
```

Manifest bootstrap nằm ngoài các path workload. Các Application không automated sync, không ApplicationSet hoặc Application cha tự thay đổi cấu hình trong lúc thực hành.

### 7.2. Project ban đầu

`bootstrap/resource-types-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: resource-types-lab
  namespace: argocd
spec:
  description: "Observe resource type allow and deny policies in an isolated lab"
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: project-types-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
  namespaceResourceBlacklist:
    - group: ""
      kind: Service
  clusterResourceWhitelist:
    - group: ""
      kind: Namespace
  clusterResourceBlacklist:
    - group: ""
      kind: Namespace
```

Cố ý để Namespace vừa được allow vừa bị deny để quan sát precedence. Đây là cấu hình minh họa cho project lab, không phải một mẫu cần sao chép cho mọi đội.

Thay URL bằng repository thực tế và giữ nó khớp chính xác với Applications. Đưa manifest qua quy trình Git của lab rồi tạo/update project bằng đường quản lý đã thống nhất. Nếu dùng Kubernetes CLI trong lab:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/resource-types-project.yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get appproject "$PROJECT" -o yaml
```

Đọc lại cấu hình live. Nếu CRD/server không nhận field đang dùng, kiểm tra phiên bản và schema trước; không bỏ rule deny chỉ để lệnh apply hết lỗi.

### 7.3. Ba manifest workload

`lab/project-types-allowed/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: project-types-allowed
  namespace: project-types-lab
  labels:
    training.example.com/lab: project-resource-types
data:
  message: "ConfigMap is allowed by this project"
```

`lab/project-types-service-denied/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: project-types-denied
  namespace: project-types-lab
  labels:
    training.example.com/lab: project-resource-types
spec:
  type: ClusterIP
  selector:
    training.example.com/nonexistent-workload: project-resource-types
  ports:
    - name: example
      port: 8080
      targetPort: 8080
```

Service chỉ là đối tượng thử policy; không có workload phía sau và không yêu cầu LoadBalancer.

`lab/project-types-cluster/namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: project-types-extra
  labels:
    training.example.com/lab: project-resource-types
```

Namespace không có `metadata.namespace`. Application destination namespace vẫn là `project-types-lab`; đối tượng Namespace cần tạo tên `project-types-extra` là cluster-scoped. Điều này làm rõ rằng destination namespace và quyền quản lý Kind Namespace không phải cùng một giới hạn.

Commit/push các file workload trước khi sync. Ghi revision dùng trong từng lần quan sát.

### 7.4. Application mẫu và hai bản tương ứng

Ví dụ Application ConfigMap:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: project-types-allowed
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: resource-types-lab
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/project-types-allowed
  destination:
    server: https://kubernetes.default.svc
    namespace: project-types-lab
  syncPolicy: {}
```

Tạo thêm hai Application theo cùng cấu trúc, chỉ đổi tên/path như bảng:

| Tên Application | Path |
|---|---|
| `project-types-allowed` | `lab/project-types-allowed` |
| `project-types-service-denied` | `lab/project-types-service-denied` |
| `project-types-cluster` | `lab/project-types-cluster` |

Cả ba dùng đúng project, repository và destination ở ví dụ. Không bật `CreateNamespace=true`; namespace đích đã được chuẩn bị. Việc tự tạo Namespace là một thao tác loại tài nguyên riêng cần được xét policy, không phải cách vượt qua giới hạn cluster resources.

### 7.5. Ca ConfigMap được phép

```bash
argocd app get project-types-allowed --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app diff project-types-allowed \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync project-types-allowed \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap project-types-allowed -o yaml
```

Kỳ vọng ConfigMap tồn tại và có dữ liệu đúng revision. Nếu có lỗi `Forbidden`, kiểm tra credentials/RBAC ở cluster đích; allowlist của project không cấp quyền API thiếu đó.

`app diff` có thể trả exit code biểu thị có khác biệt; đọc output để phân biệt diff dự kiến với lỗi render. Không cần bật prune, force hoặc replace trong lab.

### 7.6. Ca Service bị chặn dù có allow

```bash
argocd app sync project-types-service-denied \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app get project-types-service-denied --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get service project-types-denied
```

Kỳ vọng Argo CD báo loại tài nguyên không được project cho phép và Service chưa tồn tại. Thông điệp/condition cụ thể có thể khác theo phiên bản; cần ghi nguyên nhân có nhắc đúng resource/project, không chỉ ghi chung “sync lỗi”.

Nếu Service đã tồn tại trước hoặc xuất hiện qua một nguồn khác, không kết luận policy đã cho phép nó. Đối chiếu thời điểm, UID và nguồn tạo. Lab phải bắt đầu với danh tính tài nguyên chưa được dùng.

### 7.7. Ca Namespace bị deny chặn

```bash
argocd app sync project-types-cluster \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app get project-types-cluster --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" get namespace project-types-extra
```

Kỳ vọng Namespace extra chưa tồn tại. Nó khớp cluster allowlist nhưng cũng khớp cluster denylist. Destination namespace hợp lệ không làm deny rule mất hiệu lực.

Không sửa `metadata.namespace` của manifest Namespace, không thêm `SkipDryRunOnMissingResource` và không tắt validation để cố vượt lỗi. Đây là quyết định policy, không phải lỗi thiếu API hoặc format manifest.

### 7.8. Cho phép Namespace bằng thay đổi hẹp của project lab

Trong project lab, bỏ đúng rule Namespace khỏi `clusterResourceBlacklist`. Ví dụ cấu hình sau thay đổi có:

```yaml
spec:
  clusterResourceWhitelist:
    - group: ""
      kind: Namespace
  clusterResourceBlacklist: []
```

Giữ nguyên repository, destinations, namespace allowlist và deny rule Service. Đưa thay đổi qua nguồn Git/quy trình của lab, apply lại đúng AppProject và đọc cấu hình live.

Sau đó refresh và sync riêng Application cluster:

```bash
argocd app get project-types-cluster --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app diff project-types-cluster \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync project-types-cluster \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" get namespace project-types-extra -o yaml
```

Kỳ vọng Namespace được tạo nếu Kubernetes RBAC và admission cũng cho phép. Việc Service vẫn bị deny không thay đổi. Nếu Namespace chưa tạo được, phân biệt lỗi project còn hiệu lực, lỗi quyền Kubernetes và lỗi admission trước khi sửa thêm policy.

### 7.9. Dọn đúng thứ tự

Namespace extra chỉ phục vụ bài và không được nhận workload khác. Trước khi dọn, xác nhận không có workload/dữ liệu của người khác trong đó; các đối tượng mặc định do Kubernetes tạo không phải lý do để tự nhận tài nguyên khác vào lab.

Dọn Application cluster trong khi project vẫn cho phép nó quản lý Namespace:

```bash
argocd app delete project-types-cluster --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Kiểm tra Namespace extra đã mất. Sau đó dọn Application ConfigMap có cascade; Application Service bị chặn chưa tạo tài nguyên thì kết thúc theo phạm vi đã xác nhận. Không xóa Namespace đích `project-types-lab` nếu nó do quy trình khác chuẩn bị.

Chỉ thu hẹp/xóa project lab sau khi các Application tham chiếu đã được xử lý. Thu hồi loại tài nguyên trước khi hoàn tất dọn có thể khiến tài nguyên hiện có nằm ngoài phạm vi quản lý được phép và làm kết quả dọn khó giải thích hơn.

Báo cáo lab cần có phiên bản server/CRD, cấu hình project trước/sau, revision workload, kết quả từng ca và bằng chứng ở cluster đích. Không chỉ chụp một dấu `Synced` hoặc một dòng lỗi.

## 8. Thay đổi policy không phải thao tác dọn tài nguyên

Nếu một Service đã tồn tại và sau đó project chặn Service, đừng giả định Service sẽ tự biến mất. Resource permission là chính sách điều khiển việc Argo CD quản lý tài nguyên; việc thu hồi quyền không tự tương đương một yêu cầu xóa Kubernetes object.

Cần xem tác động lên reconcile, cây tài nguyên, sync và dọn tài nguyên theo phiên bản. Một thay đổi hẹp trong AppProject có thể ảnh hưởng nhiều Application cùng sử dụng project đó. Vì thế:

- Liệt kê Application liên quan trước khi siết policy.
- Render các nguồn để biết loại đang dùng, kể cả hook và custom resource.
- Xác định tài nguyên nào cần giữ, chuyển quản lý hoặc dọn trước.
- Thử ở project/môi trường cô lập rồi mở rộng theo phạm vi đã xem xét.
- Sau thay đổi, đọc cả Application status lẫn inventory live.

Không thêm wildcard vào `default` để chữa nhanh một lỗi của một Application. Một yêu cầu mới cần được đánh giá theo loại API, mục đích sử dụng và các lớp quyền liên quan.

## 9. Chẩn đoán từ lỗi đến lớp kiểm soát

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| `resource ... is not permitted in project` hoặc thông điệp tương tự | AppProject đúng tên, group/kind/scope, rule allow/deny hiệu lực |
| `Forbidden` từ Kubernetes API | Principal/credentials, verb, resource và namespace ở cluster đích |
| Không tìm thấy kind/API | API discovery, CRD đã cài, version được phục vụ |
| Tạo được Deployment nhưng không thấy Pod trong UI | Project lọc child resource hay Pod thực sự chưa chạy? Đọc trực tiếp cluster |
| Cho phép Namespace nhưng không tạo được namespace đích tự động | Quyền Namespace, project policy và cấu hình tạo namespace thực tế |
| Rule mới lưu nhưng hành vi chưa như dự kiến | Cấu hình live, nguồn Git có ghi đè, project kế thừa nếu dùng, refresh Application |
| Chart nâng cấp đột nhiên bị chặn | So sánh manifest render trước/sau xem có thêm loại/group mới không |
| Cấm Role nhưng workload vẫn có quyền cao | Service account đang dùng, bindings hiện có và Pod spec/admission |

Các lệnh đọc hữu ích:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get appproject "$PROJECT" -o yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application project-types-cluster -o yaml

kubectl --context "$TARGET_CONTEXT" api-resources -o wide
```

Khi xem Kubernetes quyền bằng `kubectl auth can-i`, nhớ rằng mặc định đó là quyền của credentials kubectl hiện tại. Nó không tự là quyền của Argo CD controller hoặc credentials remote cluster. Chỉ dùng impersonation khi có quyền và biết chính xác principal cần kiểm tra; không suy rộng từ việc tài khoản cá nhân của bạn tạo được đối tượng.

## 10. Tự kiểm tra hiểu biết

**1. Muốn chặn mọi ClusterRole thì có đặt rule vào `namespaceResourceBlacklist` được không?**

Không. ClusterRole là cluster-scoped. Cần xét cluster resource policy, đồng thời kiểm tra Kubernetes RBAC liên quan.

**2. `namespaceResourceWhitelist` có Service, blacklist cũng có Service. Đổi thứ tự YAML có cho Service đi qua không?**

Không. Điều kiện cho phép cần không khớp deny rule; thứ tự không biến allow thành ngoại lệ thắng deny.

**3. Project cho phép `group: apps, kind: Deployment`, có được hiểu là chỉ Deployment `apps/v1` không?**

Rule này định danh group/kind, không chứa version. Nếu cần kiểm soát version/nội dung API theo yêu cầu cụ thể, phải dùng cơ chế phù hợp khác.

**4. Destination namespace là `team-a`, vậy có tự giới hạn một Namespace manifest chỉ được tạo tên `team-a` không?**

Không. Namespace object là cluster-scoped. Quyền loại Namespace và giới hạn destination là các phần khác nhau.

**5. Allowlist không khai báo và allowlist rỗng tường minh có nên được coi luôn giống nhau không?**

Không. Cần đọc semantics đúng field, phiên bản và cấu hình live. Với namespaced allowlist, mã nguồn hiện hành có phân biệt các trạng thái này.

**6. Project chặn Pod thì Deployment controller có bị chặn tạo Pod bằng chính AppProject đó không?**

Không theo cách một admission policy áp dụng cho toàn cluster. AppProject điều khiển Application Argo CD; cần các lớp Kubernetes policy để kiểm soát nội dung và hành vi tạo workload.

Chính sách loại tài nguyên rõ ràng cần đúng group, đúng Kind và đúng scope, cùng một tập allow/deny có thể giải thích. Khi kiểm chứng, luôn ghép quyết định của AppProject với quyền Kubernetes thực tế và tài nguyên live để biết lớp nào cho phép hoặc từ chối thao tác.