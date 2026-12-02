# Phân biệt quyền API Argo CD với Kubernetes RBAC trên cluster đích

Quyền gọi API Argo CD và quyền thao tác Kubernetes API là hai lớp khác nhau. Người dùng được phép sync một Application không đồng nghĩa credentials triển khai của Argo CD được tạo mọi tài nguyên trong cluster đích. Ngược lại, một người có kubeconfig quyền cao không tự nhận cùng quyền khi gọi Argo CD API.

Muốn chẩn đoán đúng, hãy xác định **API nào đang nhận yêu cầu, principal nào được API đó nhận diện, và action/verb nào đang được kiểm tra**. Bài này xây dựng mô hình hai lớp quyền, chỉ ra các trường hợp dùng credentials remote hoặc impersonation, rồi thực hành đối chiếu các quyết định quyền mà không cần phát hành token quản trị mới.

## 1. Một thao tác sync đi qua ít nhất hai quyết định quyền

```mermaid
sequenceDiagram
    participant U as Người dùng hoặc pipeline
    participant A as Argo CD API server
    participant C as Quy trình sync
    participant K as Kubernetes API đích
    U->>A: Yêu cầu sync Application
    A->>A: Xác thực và Argo CD RBAC
    A->>A: Kiểm tra project/window và điều kiện liên quan
    A->>C: Ghi nhận operation hợp lệ
    C->>K: Tạo/patch/xóa tài nguyên bằng credentials hiệu lực
    K->>K: Xác thực, authorization và admission
    K-->>C: Chấp nhận hoặc lỗi API
    C-->>U: Trạng thái operation
```

Hai principal có thể là:

```text
Argo CD nhận diện yêu cầu người dùng:
  subject = user-12345
  groups = [org:payments:deployers]

Kubernetes nhận diện yêu cầu triển khai:
  system:serviceaccount:rbac-layer-lab:lab-sync
```

Principal Kubernetes trên chỉ là ví dụ. Trong hệ thống thực tế, nó có thể đến từ service account của bản cài, credentials cluster remote, cơ chế cloud authentication hoặc service account được impersonate. Không thay tên principal trong lỗi bằng tên người bấm nút Sync chỉ vì người đó khởi tạo operation.

## 2. Hai hệ RBAC dùng đối tượng và cú pháp khác nhau

| Khía cạnh | Argo CD RBAC | Kubernetes RBAC |
|---|---|---|
| API đang bảo vệ | Argo CD API | Kubernetes API của cluster tương ứng |
| Principal thường thấy | SSO subject/groups, local account, role token phù hợp | User, group, service account hoặc danh tính qua cơ chế xác thực cluster |
| Nơi cấu hình | `argocd-rbac-cm`, roles của AppProject | Role, ClusterRole, RoleBinding, ClusterRoleBinding |
| Tài nguyên trong rule | `applications`, `projects`, `logs`, `exec`… | `configmaps`, `deployments`, `pods/log`… |
| Hành động | `get`, `sync`, `update`, `delete` hoặc action đặc thù | Các API verbs như `get`, `list`, `watch`, `create`, `patch`, `delete` |
| Phạm vi | Object quyền Argo CD, ví dụ `payments/checkout-prod` | API group, resource/subresource, namespace, có thể tên đối tượng |
| Người thực thi quyết định | Argo CD server/evaluator tương ứng | Kubernetes authorization layer |

Ví dụ Argo CD:

```csv
p, role:payments-deployer, applications, sync, payments/checkout-prod, allow
g, org:payments:deployers, role:payments-deployer
```

Ví dụ Kubernetes:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-writer
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "create", "patch", "update"]
```

Hai rule không thay thế nhau. Dòng Argo CD không tạo RoleBinding Kubernetes. Role Kubernetes không thêm một dòng `applications, sync` vào Argo CD. [Argo CD: RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/), [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### Cùng từ “role” không có nghĩa cùng vai trò

`role:payments-deployer` trong policy Argo CD không phải đối tượng Kubernetes Role tên `payments-deployer`. `proj:payments:deployer` là subject của role trong AppProject, cũng không phải một Kubernetes service account.

Nếu tổ chức dùng cùng tên nhóm ở cả IdP của Argo CD và cơ chế xác thực Kubernetes, quyền vẫn được quyết định bằng cấu hình của từng API. Việc trùng chuỗi nhóm không tự đồng bộ hai tập policy.

## 3. Nguồn credentials tại cluster đích

### Cluster chứa bản cài Argo CD

Ở một mô hình in-cluster, Argo CD có thể dùng credentials của service account liên quan đến thành phần chạy trong cluster. Nhưng đọc `serviceAccountName` của Pod controller chỉ cung cấp một phần bằng chứng; vẫn cần xem cấu hình cluster/destination và có impersonation hay không.

Không mặc định tên service account luôn giống nhau ở mọi cách cài. Helm chart, manifest tùy chỉnh hoặc cấu hình triển khai có thể thay tên và quyền.

### Cluster remote

Argo CD có cấu hình cluster được đăng ký, bao gồm server và cơ chế credentials. Tùy môi trường, cấu hình có thể dùng bearer token, certificate, exec provider hoặc tích hợp danh tính cloud. Không nên suy principal remote từ service account của Pod Argo CD ở cluster quản lý. [Argo CD: Declarative cluster setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

Ví dụ suy luận sai:

```text
Pod controller chạy với SA argocd-controller ở cluster quản lý
    -> kết luận mọi request đến remote cluster dùng chính SA đó
```

Điều cần xác minh là credentials thực tế mà cấu hình destination sử dụng và principal remote API nhận diện. Hai service account có cùng chuỗi tên ở hai cluster không làm credentials của chúng tự có thể dùng thay nhau.

### Khi có sync impersonation

Argo CD có tính năng dùng service account được cấu hình cho destination thông qua impersonation. Ví dụ phần mapping liên quan của AppProject:

```yaml
spec:
  destinationServiceAccounts:
    - server: https://kubernetes.default.svc
      namespace: rbac-layer-lab
      defaultServiceAccount: lab-sync
```

Mapping không tự bật tính năng và không tự tạo Role/RoleBinding. Cần phiên bản/CRD hỗ trợ, cấu hình hệ thống phù hợp và quyền impersonate của principal ban đầu. Service account được chọn vẫn cần quyền API cho những thao tác sẽ thực hiện. [Argo CD: Application Sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/).

Không bật tính năng toàn instance chỉ để thử một bài phân biệt quyền trên hệ thống dùng chung. Nếu cần lab tích hợp impersonation, chuẩn bị một bản cài cô lập hoặc dùng môi trường đã được người vận hành cấu hình cho mục đích đó.

### Hành vi phụ thuộc phiên bản

Cần ghi lại server version và cấu hình hiệu lực. Hướng dẫn nâng cấp Argo CD 3.4 lên 3.5 mô tả impersonation được mở rộng sang các thao tác server như đọc logs, events, xóa tài nguyên và resource actions, thay vì chỉ sync như trước. Vì thế, quyền Kubernetes cần cho các thao tác qua UI/API có thể thay đổi khi nâng cấp. [Argo CD: Impersonation extended to server operations](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/3.4-3.5/#impersonation-extended-to-server-operations).

Đồng thời, phải biết hành vi khi không có mapping phù hợp. Phiên bản/configuration có thể yêu cầu mapping hoặc cho fallback theo thiết lập enforcement; không đoán rằng mọi Application chắc chắn dùng một service account riêng chỉ vì flag impersonation đã bật.

## 4. Service account triển khai khác service account của workload

Manifest Deployment có thể khai báo:

```yaml
spec:
  template:
    spec:
      serviceAccountName: application-runtime
```

Field này chọn service account cho Pod workload, không phải lệnh yêu cầu Argo CD dùng `application-runtime` để patch Deployment trong sync.

| Danh tính | Công việc |
|---|---|
| Principal người dùng Argo CD | Yêu cầu get/sync/update/delete qua Argo CD API |
| Principal triển khai ở cluster đích | Gửi API request tạo/sửa/xóa tài nguyên theo operation |
| Service account của Pod ứng dụng | Được workload sử dụng theo cấu hình khi Pod chạy và gọi API nếu có |

Nếu lỗi sync nói principal triển khai không được patch Deployment, cấp quyền cho runtime service account chưa chắc tác động tới yêu cầu đang bị từ chối. Ngược lại, sync thành công không chứng minh ứng dụng bên trong Pod có quyền gọi Kubernetes API mà nó cần.

Phân biệt ba danh tính giúp tránh cấp nhầm quyền vào một RoleBinding chỉ vì tên service account trông liên quan đến ứng dụng.

## 5. Một action Argo CD có thể cần nhiều API verbs Kubernetes

Không có ánh xạ đơn giản “sync = create”. Một operation có thể cần đọc trạng thái, tạo tài nguyên chưa tồn tại, cập nhật tài nguyên có sẵn hoặc prune tài nguyên dư.

| Công việc qua Argo CD | Kiểm tra Argo CD tiêu biểu | API Kubernetes liên quan cần xác minh |
|---|---|---|
| Xem Application | `applications, get` | Việc hiển thị có thể dùng cache và hoạt động đọc của hệ thống; không suy trực tiếp quyền kubectl của người xem |
| Sync tạo ConfigMap mới | `applications, sync` | Đọc/discovery phù hợp và `create` ConfigMap |
| Sync cập nhật ConfigMap | `applications, sync` | `get`, `patch` hoặc `update` theo chiến lược thực tế |
| Sync có prune | `applications, sync` và điều kiện sync | `delete` tài nguyên cần prune, cùng các thao tác operation khác |
| Xem Pod logs qua Argo CD | `logs, get` theo policy | Quyền đọc Pod và `pods/log` của principal hiệu lực theo phiên bản |
| Exec qua Argo CD | `exec, create` theo cấu hình | Quyền subresource `pods/exec` của principal thực hiện |
| Resource action | Action cụ thể trong policy Argo CD | API verbs phụ thuộc action thực hiện |

Đây là bảng định hướng điều tra, không phải bộ quyền tối thiểu hoàn chỉnh cho mọi bản cài. Control plane còn có nhu cầu discovery/list/watch và những tài nguyên khác; không lấy một Role chỉ ghi ConfigMap của lab làm mẫu đầy đủ để đăng ký mọi cluster.

### Khác biệt về tên trong rule

- AppProject resource rule dùng `group` và Kind như `apps` + `Deployment`.
- Kubernetes Role dùng `apiGroups` và resource API như `apps` + `deployments`.
- Argo CD RBAC dùng resource của Argo CD như `applications` và object `project/app`.

Dùng sai một loại tên cho lớp khác là một nguyên nhân rule không có tác dụng.

## 6. Ma trận hai lớp quyền

Giả sử các điều kiện khác được giữ nguyên, xét một yêu cầu qua Argo CD API:

| Người dùng được Argo CD cho thao tác? | Principal triển khai được Kubernetes cho API request? | Kết quả cần hiểu |
|---|---|---|
| Không | Không | Yêu cầu bị chặn ở lớp Argo CD; chưa thể coi đã kiểm thử đường triển khai |
| Không | Có | Quyền controller không làm người dùng vượt được Argo CD RBAC |
| Có | Không | Operation có thể được khởi tạo nhưng thất bại ở Kubernetes API |
| Có | Có | Hai lớp quyền đã phù hợp cho các kiểm tra đó; vẫn cần project/window/render/admission và các bước khác |

Một `can-i` trả Yes ở một phía chỉ chứng minh quyết định cho bộ tham số đang hỏi tại phía đó. Nó không chứng minh object tồn tại, manifest hợp lệ hoặc mọi request của một sync phức tạp đều được phép.

### Quyền quản trị không tự biến đổi giữa hai hệ

`role:admin` của Argo CD không phải ClusterRole `cluster-admin` của Kubernetes. Kubernetes cluster-admin cũng không tự tạo một phiên đăng nhập admin Argo CD.

Tuy vậy, quyền rất rộng trên cluster chứa control plane có thể cho phép sửa ConfigMap/Secret hoặc workload Argo CD, qua đó tác động gián tiếp đến hệ thống. Hai lớp độc lập về cơ chế không có nghĩa người có quyền sửa chính control plane không thể ảnh hưởng đến cấu hình quyền. Cần đánh giá cả đường quản trị cấu hình khi thiết kế phân tách trách nhiệm.

## 7. Nhận diện lớp đang từ chối

### Lỗi quyền Argo CD

Dạng thông tin cần tìm:

```text
resource: applications
action: sync
object: rbac-layer-lab/layer-demo
subject: danh tính đăng nhập Argo CD
```

Nếu role chỉ có `get`, người dùng có thể đọc nhưng không sync. Việc thêm RoleBinding ConfigMap ở cluster đích không làm dòng policy sync xuất hiện trong Argo CD.

### Lỗi Kubernetes authorization

Ví dụ thông điệp đã dùng danh tính lab:

```text
configmaps "layer-demo" is forbidden:
User "system:serviceaccount:rbac-layer-lab:lab-sync"
cannot patch resource "configmaps" in API group ""
in the namespace "rbac-layer-lab"
```

Các phần có giá trị điều tra là principal, verb, API group, resource và namespace. Phải đối chiếu Role/RoleBinding hiệu lực cho principal đó ở đúng cluster.

### Lỗi project hoặc điều kiện triển khai

Nếu thông điệp nói repository/destination/resource không được project cho phép, hoặc sync đang bị window chặn, đó không phải cùng vấn đề với một RoleBinding Kubernetes thiếu `patch`.

### Lỗi trước bước RBAC

Timeout kết nối, TLS, token credentials cluster hết hạn hoặc lỗi xác thực Kubernetes cần được xử lý theo lớp tương ứng. Không cấp thêm `cluster-admin` để chữa lỗi certificate hoặc endpoint không truy cập được.

## 8. Ba context phải được ghi riêng

| Biến/ngữ cảnh | Ý nghĩa |
|---|---|
| `ARGO_CONTEXT` | Server và credentials của CLI Argo CD |
| `CONTROL_CONTEXT` | Kubeconfig trỏ cluster chứa các đối tượng Application/AppProject |
| `TARGET_CONTEXT` | Kubeconfig trỏ cluster đích của tài nguyên workload |

Hai cluster có thể trùng nhau nhưng vẫn cần biết mục đích từng lệnh. Đừng kiểm tra RoleBinding ở cluster quản lý trong khi lỗi phát sinh ở remote cluster đích.

Khi được hỗ trợ, có thể đọc principal kubectl hiện tại:

```bash
kubectl --context training-target auth whoami -o json
```

Đây là principal của kubeconfig đang gọi, không phải mặc định principal mà Argo CD đang dùng. [Kubernetes: kubectl auth whoami](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_whoami/).

Tương tự:

```bash
argocd account get-user-info --argocd-context training-argocd
```

Đây là thông tin phiên Argo CD hiện tại, không phải service account tại cluster đích. Nếu CLI dùng token môi trường, phải xác nhận principal thực tế nhưng không in giá trị token ra báo cáo.

## 9. Thực hành hai quyết định độc lập trong môi trường lab

Lab gồm hai phần:

- Một policy Argo CD cục bộ cho phép subject giả lập sync một Application.
- Một service account và Role riêng tại namespace lab để kiểm tra các Kubernetes verbs.

Hai phần **không tự liên kết service account lab với Argo CD đang chạy**. Ta dùng chúng để thấy thay quyền ở lớp này không sửa policy của lớp kia. Nếu muốn kiểm thử end-to-end, phải có môi trường đã cấu hình đúng principal triển khai như phần 10.

### 9.1. Policy Argo CD cục bộ

Lưu `argo-api-lab.csv`:

```csv
p, role:layer-deployer, applications, get, rbac-layer-lab/layer-demo, allow
p, role:layer-deployer, applications, sync, rbac-layer-lab/layer-demo, allow
g, lab:developer, role:layer-deployer
```

Kiểm tra:

```bash
argocd admin settings rbac validate --policy-file argo-api-lab.csv

argocd admin settings rbac can lab:developer sync applications rbac-layer-lab/layer-demo \
  --policy-file argo-api-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can lab:developer delete applications rbac-layer-lab/layer-demo \
  --policy-file argo-api-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false
```

Kỳ vọng sync Yes, delete No. Subject là chuỗi mô phỏng, không cần tạo tài khoản hoặc Application thật. Một số CLI vẫn cần cấu hình Kubernetes client hợp lệ để chạy nhóm admin settings; truyền policy file giữ rõ nguồn policy đang đánh giá, không áp dụng nó lên cluster. [Argo CD CLI: rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

Các ca No có thể trả exit code 1 theo CLI; đó là kết quả mong đợi, không phải lỗi cần sửa thành Yes.

### 9.2. Chuẩn bị namespace và principal Kubernetes riêng

Namespace `rbac-layer-lab` đã được chuẩn bị cho bài, không có dữ liệu hoặc workload thật. Người thực hiện phần này cần có quyền tạo những tài nguyên RBAC trong namespace lab và quyền impersonation cần thiết để hỏi dưới danh tính service account. Không cấp quyền rộng cho bản cài Argo CD chỉ để hoàn thành bài.

Các biến Bash:

```bash
TARGET_CONTEXT=training-target
TARGET_NAMESPACE=rbac-layer-lab
KUBE_PRINCIPAL=system:serviceaccount:rbac-layer-lab:lab-sync

kubectl --context "$TARGET_CONTEXT" get namespace "$TARGET_NAMESPACE"
```

Manifest `kube-rbac-lab.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: lab-sync
  namespace: rbac-layer-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: lab-configmap-access
  namespace: rbac-layer-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: lab-sync-binding
  namespace: rbac-layer-lab
subjects:
  - kind: ServiceAccount
    name: lab-sync
    namespace: rbac-layer-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: lab-configmap-access
```

Đọc manifest để xác nhận đúng namespace và chỉ có quyền ConfigMap đọc. Apply trong cluster lab bằng principal đã có quyền phù hợp:

```bash
kubectl --context "$TARGET_CONTEXT" apply -f kube-rbac-lab.yaml
```

Không có token được phát hành hoặc in ra trong bài. Tạo service account không tự cấp quyền create/patch ConfigMap; RoleBinding là liên kết cấp quyền đọc đã nêu.

### 9.3. Hỏi dưới đúng principal bằng impersonation

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i get configmaps --as="$KUBE_PRINCIPAL"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i create configmaps --as="$KUBE_PRINCIPAL"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i patch configmaps --as="$KUBE_PRINCIPAL"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i delete configmaps --as="$KUBE_PRINCIPAL"
```

Với principal lab không có các grant khác, kỳ vọng get Yes, create/patch/delete No. `kubectl auth can-i` hỗ trợ kiểm tra authorization và có ví dụ impersonate service account trong tài liệu Kubernetes. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

Nếu lệnh bị từ chối vì người gọi không có quyền impersonate, đó là **không thực hiện được phép kiểm tra dưới danh tính cần xét**, chưa phải kết luận `lab-sync` thiếu quyền ConfigMap. Ghi giới hạn và dùng kết quả do người vận hành có quyền phù hợp thu thập; không lấy token của một service account khác để thử thay.

Impersonation tự nó được Kubernetes bảo vệ bằng quyền riêng. Nếu dùng principal/claims khác trong môi trường thực tế, phải tái hiện đúng các thông tin liên quan đến authorization, không chỉ đoán một username. [Kubernetes: User impersonation](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#user-impersonation).

### 9.4. Vì sao bỏ `--as` có thể dẫn đến kết luận sai?

So sánh với:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  auth can-i patch configmaps
```

Kết quả ở đây là quyền của credentials kubectl hiện tại. Nếu người thực hành đang dùng tài khoản quản trị, nó có thể trả Yes trong khi `lab-sync` trả No. Đó là hai principal khác nhau, không phải hai công cụ mâu thuẫn.

Không viết trong báo cáo “controller có quyền patch vì tôi đã chạy kubectl được”. Phải ghi rõ principal đang được kiểm tra ở mỗi dòng.

### 9.5. Chỉ mở quyền Kubernetes trong lab

Trong Role của file lab, đổi verbs thành:

```yaml
verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
```

Giữ đúng resource ConfigMap và namespace lab, apply lại file rồi chạy các phép kiểm tra dưới `KUBE_PRINCIPAL`. Kỳ vọng create/patch/delete chuyển sang Yes nếu không có điều kiện khác ảnh hưởng authorization.

Bây giờ chạy lại phép kiểm tra Argo CD delete trong file CSV. Nó vẫn No vì bạn không sửa Argo CD policy. Ngược lại, sync trong file vẫn Yes dù trước đó principal Kubernetes chỉ được đọc.

Kubernetes RBAC là hệ quyền cộng dồn; một Role đọc không tạo ra deny cho những quyền mà principal đã nhận từ binding khác. Nếu kết quả ban đầu đã Yes cho patch/delete, kiểm tra các grant khác của principal, không xóa binding dùng chung để ép lab giống bảng. [Kubernetes: Role và ClusterRole](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#role-and-clusterrole).

### 9.6. Thu hẹp Argo policy, giữ nguyên Kubernetes Role

Xóa dòng sync khỏi file CSV lab, giữ get:

```csv
p, role:layer-deployer, applications, get, rbac-layer-lab/layer-demo, allow
g, lab:developer, role:layer-deployer
```

Validate và hỏi lại Argo sync. Kỳ vọng No. Kubernetes can-i patch dưới `lab-sync` vẫn Yes vì Role Kubernetes chưa đổi.

Bảng kết quả tổng hợp:

| Giai đoạn | Argo subject được sync theo file? | SA lab được patch ConfigMap? |
|---|---|---|
| CSV có sync, Role chỉ đọc | Yes | No |
| CSV có sync, Role thêm quyền ghi | Yes | Yes |
| CSV bỏ sync, Role vẫn có quyền ghi | No | Yes |

Đây là minh họa các quyết định riêng. Chưa có lời gọi sync thật sử dụng SA lab, nên không gọi nó là bằng chứng tích hợp Argo CD–Kubernetes đã thành công.

### 9.7. Dọn phần thực hành

Nếu SA/Role chỉ được tạo cho phần kiểm tra độc lập này và không được một Application hoặc quy trình nào sử dụng, xóa đúng các đối tượng lab:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  delete rolebinding/lab-sync-binding role/lab-configmap-access serviceaccount/lab-sync
```

Không xóa namespace do quy trình khác chuẩn bị. File CSV cục bộ không tạo quyền trên server nên không có quyền server nào cần thu hồi từ nó. Nếu đã sử dụng lab tích hợp ở phần sau, xử lý Application/tài nguyên theo kế hoạch trước khi xóa principal triển khai đang được nó tham chiếu.

## 10. Đối chiếu với Application thật khi đã có môi trường tích hợp

Phần này dành cho một Application lab đã được chuẩn bị, có principal triển khai được người vận hành xác nhận. Không tự sửa cluster credentials hoặc bật impersonation toàn hệ thống để nối SA ở phần 9 với production.

### 10.1. Kiểm tra phía người gọi Argo CD

```bash
ARGO_CONTEXT=training-argocd
APP_NAMESPACE=argocd
APP=layer-demo

argocd account get-user-info --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications rbac-layer-lab/layer-demo \
  --argocd-context "$ARGO_CONTEXT"

argocd app get "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Ghi project, destination, revision và trạng thái hiện có. Object quyền phải khớp mô hình Application namespace của bản cài; đừng suy từ tên namespace đích rằng đó luôn là project.

### 10.2. Xác nhận principal triển khai

Bằng chứng có thể gồm:

- Cơ chế authentication của cluster đã đăng ký, được xác nhận bởi người quản lý credentials.
- Cấu hình impersonation và destinationServiceAccounts hiệu lực nếu dùng.
- Thông điệp lỗi API có principal/verb/resource/namespace.
- Audit của Kubernetes khi đã được cấu hình và người điều tra có quyền đọc phù hợp.

Không in cluster Secret hoặc bearer token ra để xác định principal. Cần loại credentials và thông tin định danh liên quan, không cần phát tán giá trị bí mật. Audit có thể cung cấp bằng chứng về yêu cầu API và danh tính; không giả định mọi cluster đã bật audit hoặc ghi cùng mức dữ liệu. [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

### 10.3. Hỏi đúng Kubernetes verb ở đúng destination

Nếu lỗi nói không được patch ConfigMap, kiểm tra patch ConfigMap của principal hiệu lực tại namespace đó. Nếu lỗi nói list/watch để quan sát, chỉ thêm create không giải quyết được. Nếu lỗi là không được impersonate, phải kiểm tra principal ban đầu và quyền impersonation, không chỉ Role của SA đích.

Kết quả cần được ghép với policy project/window và nội dung manifest. Tránh mở một ClusterRoleBinding rộng khi vấn đề thực sự chỉ là một verb trên một loại namespaced resource đã xác định.

## 11. Quy trình điều tra một lần sync Forbidden

1. **Đọc nguồn lỗi.** Yêu cầu bị Argo CD API từ chối ngay, operation báo lỗi project, hay Kubernetes API đã từ chối một request cụ thể?
2. **Ghi đúng principal.** Phía Argo là user/group/role nào; phía Kubernetes là credentials hoặc SA hiệu lực nào?
3. **Ghi bộ tham số quyền.** Argo: resource/action/object. Kubernetes: verb/group/resource/subresource/namespace/name.
4. **Xác nhận destination.** Đọc đúng cluster và namespace; không dùng context thuận tiện nhưng khác đích.
5. **Kiểm tra quyền mà không ghi thử.** Dùng can-i phù hợp hoặc bằng chứng do người có quyền cung cấp.
6. **Kiểm tra lớp điều kiện khác.** AppProject, windows, authentication/TLS, admission và render.
7. **Sửa hẹp đúng nguồn.** Thay policy hoặc binding liên quan qua nguồn quản lý chính thức, rồi xác minh lại ca cho phép và ca phải bị từ chối.

Phiếu ghi chép:

```text
Application namespace/name/project:
Destination cluster/namespace:
Argo CD version và loại operation:
Principal người gọi Argo:
Kết quả quyền Argo resource/action/object:
Cơ chế credentials destination:
Impersonation/mapping/enforcement nếu có:
Principal Kubernetes hiệu lực:
Verb/group/resource/subresource/namespace/name bị từ chối:
Bằng chứng và kết quả kiểm tra:
Nguồn policy/binding cần sửa:
```

Một thay đổi đúng cần giải thích vì sao nó xử lý request bị từ chối và không vô tình mở các phạm vi khác. “Đã thêm admin và sync chạy được” không cung cấp bằng chứng về quyền tối thiểu cần thiết.

## 12. Tự kiểm tra hiểu biết

**1. `argocd account can-i sync ...` trả Yes, có đủ kết luận controller tạo được Namespace không?**

Không. Đó là quyết định quyền Argo CD. Còn project resource policy, principal Kubernetes, quyền create Namespace và các điều kiện khác.

**2. `kubectl auth can-i patch deployments` bằng tài khoản cá nhân trả Yes, có đủ kết luận Argo CD có quyền patch không?**

Không. Cần xác định principal mà Argo CD thực sự dùng ở destination và kiểm tra đúng principal đó.

**3. Thêm RoleBinding cho `application-runtime` có chắc sửa lỗi sync của `lab-sync` không?**

Không. Runtime SA của Pod và principal triển khai là hai danh tính khác nhau.

**4. Vì sao Role dùng `configmaps` nhưng AppProject rule dùng `ConfigMap`?**

Hai schema khác nhau: Kubernetes RBAC dùng resource API, AppProject rule loại tài nguyên dùng Kind.

**5. Impersonation bật có bảo đảm mọi thao tác ở mọi phiên bản dùng cùng principal như sync không?**

Không được giả định. Cần kiểm tra server version, mapping/enforcement và phạm vi thao tác được hỗ trợ; hướng dẫn nâng cấp 3.5 nêu thay đổi ở server operations.

**6. Có Kubernetes quyền ghi nhưng không có Argo CD sync thì có được sync qua Argo API không?**

Không từ quyền Kubernetes đó. Hai quyết định được thực thi bởi hai API khác nhau.

Khi phân tích quyền, hãy gắn mỗi kết luận với API, principal và thao tác cụ thể. Cách làm này giúp tách lỗi của người gọi Argo CD khỏi lỗi credentials triển khai và giữ các thay đổi quyền đúng phạm vi cần thiết.