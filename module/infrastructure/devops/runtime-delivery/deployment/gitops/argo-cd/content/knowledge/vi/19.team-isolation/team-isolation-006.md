# Giới hạn thông tin xác thực repository hoặc cluster theo project

Trong một Argo CD dùng chung, mỗi project có thể cần repository và cluster connections riêng. Project-scoped repository/cluster giúp gắn một bản đăng ký kết nối với AppProject, hỗ trợ quản lý và sử dụng theo phạm vi. Nhưng field `project` không tự thu hẹp token ở Git provider, không thay Kubernetes RBAC và không biến Secret thành một kho bí mật độc lập với quản trị viên control plane.

Để thiết kế đúng, phải tách ba câu hỏi: project được tham chiếu nguồn/đích nào, Argo CD chọn kết nối và credentials nào, và credentials đó có quyền gì ở hệ thống bên ngoài. Bài này giải thích các lớp đó, những quyền ngầm đi kèm scoped resources, rồi xây dựng lab kiểm tra hai project bằng nguồn vô hại đã được chuẩn bị.

## 1. Bốn lớp phạm vi cần phân biệt

| Lớp | Ví dụ | Điều nó kiểm soát |
|---|---|---|
| Policy nguồn/đích của AppProject | `sourceRepos`, `destinations` | Nguồn và destination Application được sử dụng theo policy hiệu lực |
| Scope đăng ký kết nối | `project: alpha-cred-lab` trong repository/cluster Secret | Quan hệ bản đăng ký với project và các quyết định Argo CD liên quan |
| Quyền quản lý qua API Argo CD | `repositories, create` hoặc `clusters, update` | Ai được thêm/sửa/xóa kết nối trong phạm vi |
| Quyền credentials bên ngoài | Git token chỉ đọc một repo; RoleBinding Kubernetes giới hạn namespace | Hệ thống bên ngoài thực sự cho credentials làm gì |

Không suy từ một lớp rằng các lớp còn lại đã đúng. Repository scoped vào Alpha nhưng token có quyền ghi nhiều repo vẫn là credentials rộng hơn nhu cầu. Cluster scoped vào Alpha nhưng dùng credentials quyền cao vẫn giữ quyền cao đó tại Kubernetes nếu được dùng ngoài lớp kiểm soát Argo CD.

```mermaid
flowchart LR
    U[Người dùng hoặc automation] --> R[Argo CD RBAC quản lý kết nối]
    R --> E[Đăng ký repository hoặc cluster có project]
    A[Application và AppProject] --> E
    E --> C[Credentials thực tế]
    C --> X[Git provider hoặc Kubernetes API]
```

## 2. Project-scoped repository được biểu diễn thế nào?

Repository connection dùng Secret có label loại `repository`. Project nằm trong dữ liệu Secret, không phải namespace hay một label tự đặt.

Ví dụ **template minh họa**, chưa có credentials hợp lệ để áp dụng:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: alpha-lab-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  name: alpha-lab-config
  project: alpha-cred-lab
  url: https://git.example.com/alpha/credential-scope-lab.git
  username: "<INJECT_IDENTITY_FROM_APPROVED_SECRET_PROCESS>"
  password: "<INJECT_READ_ONLY_CREDENTIAL_FROM_APPROVED_SECRET_PROCESS>"
```

Các chuỗi trong dấu ngoặc là vị trí minh họa, không phải credentials thử nghiệm để chép vào cluster. Trong hệ thống thật, người vận hành cung cấp credentials qua quy trình secret phù hợp; không commit token plaintext chỉ vì repo cấu hình là private.

Tài liệu Argo CD mô tả repository có `project` được dùng theo quan hệ project phù hợp. CLI cũng có tùy chọn `--project` khi thêm repository. [Argo CD: Project scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

Hình dạng lệnh, không cần đưa credentials trực tiếp lên command line:

```text
argocd repo add <REPOSITORY_URL> --project <PROJECT_NAME> ...
```

Project của Application là `spec.project`, khác namespace `argocd` lưu Secret. Chuyển Secret sang namespace workload không phải cách tạo project scope cho connection của bản cài.

### Scoped repository ảnh hưởng policy nguồn hiệu lực

Đây không chỉ là nhãn lọc UI. Trong xử lý project hiện hành, repository gắn với project được bổ sung vào tập source repositories khi đánh giá. Quyền tự đăng ký repository vì thế có thể mở rộng nguồn mà project sử dụng, dù file AppProject ban đầu không liệt kê URL đó. [Mã nguồn: GetAppProjectByName](https://github.com/argoproj/argo-cd/blob/stable/util/argo/argo.go).

Cần xem policy hiệu lực và các deny rule nếu có, thay vì chỉ đọc `spec.sourceRepos` trong YAML rồi kết luận không có nguồn nào được phép. Quyền đăng ký connection là quyền ảnh hưởng phạm vi nguồn, không chỉ tác vụ nhập token.

## 3. Scoped credential không phải URL blacklist

Connection scoped vào Alpha không có nghĩa URL đó bị cấm tuyệt đối với mọi project khác. Cần xét:

- Repository có public hoặc đọc được không cần credentials không?
- Có connection không scoped cho cùng URL không?
- Có credential template phù hợp URL prefix không?
- Project khác có policy nguồn cho URL không?
- Chart dependencies hoặc remote bases có tạo đường truy cập khác không?

Ví dụ, Beta đọc một repo public bằng đường không cần token Alpha khi policy nguồn Beta cho phép. Điều đó chưa chứng minh Beta đã dùng scoped credential Alpha.

Lookup repository hiện hành ưu tiên connection đúng project và có đường fallback tới connection không scoped khi phù hợp. Nếu repository không có credentials riêng, Argo CD còn có thể bổ sung từ template. [Mã nguồn repository lookup](https://github.com/argoproj/argo-cd/blob/stable/util/db/repository_secrets.go), [mã nguồn bổ sung credentials](https://github.com/argoproj/argo-cd/blob/stable/util/db/repository.go).

### `repository` khác `repo-creds`

| Loại Secret | Vai trò |
|---|---|
| `argocd.argoproj.io/secret-type: repository` | Đăng ký một repository connection, có thể có `project` và credentials riêng |
| `argocd.argoproj.io/secret-type: repo-creds` | Credential template khớp URL prefix theo điều kiện chọn credentials |

Không mặc định thêm `project` tùy ý vào `repo-creds` sẽ tạo cùng semantics project-scoped repository. Dùng kiểu connection/field được phiên bản hỗ trợ và kiểm tra ca âm.

Templates khớp theo prefix; template khớp dài hơn được ưu tiên theo tài liệu. Một prefix rộng có thể phục vụ nhiều repo ngoài dự định nếu token cũng có quyền tương ứng. [Argo CD: Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates).

Dùng scope Argo CD để quản trị quan hệ project, đồng thời dùng Git credentials có quyền đọc đúng repo cần thiết. Khi kiểm chứng, xác định **đường credentials được dùng**, không chỉ xác nhận URL truy cập được.

## 4. Project-scoped cluster và destination ngầm

Cluster connection dùng Secret có label `cluster`. Ví dụ template chưa có credentials hợp lệ:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: alpha-lab-cluster
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: alpha-target-lab
  project: alpha-cred-lab
  server: https://alpha-kube.example.com:6443
  namespaces: alpha-cred-lab
  clusterResources: "false"
  config: |
    {
      "bearerToken": "<INJECT_LAB_CREDENTIAL_FROM_APPROVED_SECRET_PROCESS>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<INJECT_BASE64_CA_CERTIFICATE>"
      }
    }
```

Tùy môi trường, credentials có thể dùng cơ chế cloud/exec hoặc certificate thay vì bearer token. Không tạo token mới hoặc tắt kiểm tra TLS chỉ để hoàn thành bài. [Argo CD: Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

| Field | Ý nghĩa cần kiểm tra |
|---|---|
| `project` | Gắn đăng ký cluster với AppProject |
| `server` | Kubernetes API endpoint |
| `name` | Tên đăng ký cluster trong Argo CD |
| `namespaces` | Danh sách namespace connection được cấu hình quản lý/quan sát theo cơ chế Argo CD |
| `clusterResources` | Điều khiển xử lý tài nguyên cluster-scoped khi `namespaces` đã giới hạn |
| `config` | Cách kết nối, xác thực và cấu hình TLS/credentials |

`namespaces` và `clusterResources` không tạo RoleBinding tại cluster đích. Credentials thật vẫn cần quyền Kubernetes phù hợp; một field Argo CD giới hạn phạm vi không thay thế quyền tối thiểu ở hệ thống đích.

### Destination bổ sung khi đánh giá project

Project-scoped clusters có thể bổ sung destinations ngầm. Nếu cluster Secret không có `namespaces`, destination ngầm có thể là mọi namespace. Nếu có danh sách, các namespace tương ứng được bổ sung. Những mục ngầm này không nhất thiết xuất hiện trong declarative spec/UI của AppProject. [Argo CD: Implicit Destinations](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

```text
AppProject YAML có destinations: []
    + cluster connection scoped vào project
    + connection không hạn chế namespaces
    -> không được kết luận project không có destination hợp lệ
```

Không coi destinations khai báo và cluster scope luôn là hai tập độc lập được lấy giao đơn giản. Cần xét project hiệu lực đã bổ sung và các deny rule/quyền khác. Người được đăng ký cluster với namespace rộng có thể mở thêm phạm vi destination của project.

## 5. Bắt buộc chỉ dùng cluster thuộc project

```yaml
spec:
  permitOnlyProjectScopedClusters: true
```

Field này phục vụ yêu cầu Application chỉ deploy tới cluster gắn với cùng project. Nó không tạo connection/credentials. Nếu chưa có cluster scoped phù hợp, bật field có thể khiến Application hiện tại không còn destination hợp lệ. [Argo CD: permitOnlyProjectScopedClusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

| Tình huống | Điều cần hiểu |
|---|---|
| Alpha có cluster scoped Alpha | Alpha có thể nhận destination ngầm phù hợp connection |
| Beta có explicit destination trỏ cluster Alpha, chưa bắt buộc scoped cùng project | Không giả định riêng field project trên cluster đã chặn mọi cách dùng ngoài project |
| Beta bật permit-only, đích không thuộc Beta | Bị chặn theo điều kiện membership cluster, dù explicit destination khớp |

Muốn hai project chỉ dùng cluster riêng, thiết kế chính sách tương ứng cho cả hai và kiểm tra quyền credentials đích, không chỉ bật một flag ở Alpha.

### Không nhân bản cùng server để giả định credentials tách theo project

Lookup cluster đích liên quan đến server/name đăng ký. Đừng tạo hai cluster Secrets cùng API server, khác project rồi mặc định mỗi Application chắc chắn chọn credential riêng giống repository lookup. Kiểm tra mô hình đăng ký được phiên bản hỗ trợ và tính duy nhất endpoint/name; đăng ký trùng có thể gây lỗi hoặc lựa chọn ngoài dự định.

Nếu hai đội dùng chung Kubernetes cluster nhưng cần principal triển khai riêng, đánh giá credentials có phạm vi thích hợp, impersonation theo phiên bản hoặc kiến trúc control plane phù hợp. Không đặt ranh giới bảo mật lên một giả định lookup chưa kiểm chứng. [Argo CD: destination resolution](https://github.com/argoproj/argo-cd/blob/stable/util/argo/argo.go), [Sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/).

## 6. Quyền tự phục vụ cần giới hạn theo object

Argo CD RBAC có resource `repositories` và `clusters` cho quản lý connections. Ví dụ policy minh họa chỉ cho hai entry xác định:

```csv
p, role:alpha-connection-manager, repositories, get, alpha-cred-lab/https://git.example.com/alpha/credential-scope-lab.git, allow
p, role:alpha-connection-manager, repositories, create, alpha-cred-lab/https://git.example.com/alpha/credential-scope-lab.git, allow
p, role:alpha-connection-manager, repositories, update, alpha-cred-lab/https://git.example.com/alpha/credential-scope-lab.git, allow
p, role:alpha-connection-manager, clusters, get, alpha-cred-lab/https://alpha-kube.example.com:6443, allow
p, role:alpha-connection-manager, clusters, create, alpha-cred-lab/https://alpha-kube.example.com:6443, allow
p, role:alpha-connection-manager, clusters, update, alpha-cred-lab/https://alpha-kube.example.com:6443, allow
```

Mapping nhóm vào role được quản lý riêng. Ví dụ không cấp delete; nhu cầu xóa connection cần được xem xét theo vòng đời quản lý. Object của scoped cluster là `<project>/<server-url>`; unscoped cluster dùng server URL theo mô hình hiện hành. [Argo CD: RBAC clusters resource](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-clusters-resource).

Rule này chưa kiểm tra mọi nội dung connection. Người có quyền update có thể tác động credentials/namespace list theo các field được phép sửa; URL chính xác không tự giới hạn nội dung token hoặc namespace họ nhập. Cần lựa chọn chủ quản, review/validation và quyền thực tế ở hệ thống đích.

`argocd cluster add` cũng có thể chuẩn bị quyền tại cluster đích theo tùy chọn/phiên bản. Bài không dùng nó làm bước mặc định chỉ để gắn project; người vận hành chuẩn bị connection với quyền đã xem xét trước. [Argo CD CLI: cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

## 7. Secret và quản trị control plane

Field project không cách ly nội dung Secret khỏi người có quyền đọc Secret qua Kubernetes API ở namespace Argo CD. Vì vậy:

- Giới hạn Kubernetes quyền trực tiếp tới control plane.
- Không cho tenant đọc/sửa mọi Secret chỉ để tự đăng ký một repo.
- Dùng API self-service có RBAC hoặc luồng secret do nền tảng kiểm soát.
- Không in toàn bộ Secret YAML, `.data.config`, token hoặc private key vào log hỗ trợ.
- Dùng template/tham chiếu không bí mật trong tài liệu và nguồn cấu hình phù hợp.

Project scope không biến Git token thành read-only; quyền đó phải được giới hạn tại Git provider. Kubernetes Role/RoleBinding và principal hiệu lực quyết định quyền của cluster credentials. [Kubernetes: Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Nếu các miền không được cùng tin quản trị viên control plane hoặc nơi lưu credentials, project scope của shared instance có thể chưa đáp ứng; cần xem ranh giới kiến trúc bên ngoài nó.

## 8. Thực hành hai project với fixtures đã chuẩn bị

Lab dùng nguồn private vô hại và hai cluster endpoints lab khác nhau. Mục tiêu là kiểm tra source policy, credential selection và project membership của cluster riêng biệt. Không tạo token thật trong bài, không đăng ký cluster sản xuất và không cố đọc secret của đội khác.

### 8.1. Điều kiện đầu vào

Người vận hành chuẩn bị:

| Fixture | Project Alpha | Project Beta |
|---|---|---|
| Project | `alpha-cred-lab` | `beta-cred-lab` |
| Private repo chỉ có ConfigMap lab | `https://git.example.com/alpha/credential-scope-lab.git` | `https://git.example.com/beta/credential-scope-lab.git` |
| Repository Secret | `alpha-lab-repository` | `beta-lab-repository` |
| Cluster đăng ký | `alpha-target-lab` | `beta-target-lab` |
| Server URL khác nhau | `https://alpha-kube.example.com:6443` | `https://beta-kube.example.com:6443` |
| Cluster Secret | `alpha-lab-cluster` | `beta-lab-cluster` |
| Namespace workload đã tồn tại | `alpha-cred-lab` | `beta-cred-lab` |

Các URL là ví dụ cần thay bằng fixtures thật được phép dùng. Repository credentials chỉ đọc fixture tương ứng. Cluster credentials được chuẩn bị đủ cho ConfigMap trong namespace lab và nhu cầu discovery/quan sát cần thiết, không có quyền rộng chỉ vì bài học.

Để kiểm tra credential selection có ý nghĩa, không có unscoped connection hoặc credential template cho phép Beta đọc repo private Alpha. Nếu có đường hợp lệ khác, ghi nhận và thiết kế lại fixture; không xóa credentials dùng chung để ép kết quả.

Server/CRD hỗ trợ các field sử dụng. Các Application của bài đều manual sync, không có ApplicationSet/parent tự tái tạo, không remote base/dependency hoặc nội dung nhạy cảm. Cần quyền đọc thông tin không bí mật của connections và quản lý đúng project/Application lab.

### 8.2. Project manifests

Alpha:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: alpha-cred-lab
  namespace: argocd
spec:
  sourceRepos: []
  destinations: []
  permitOnlyProjectScopedClusters: true
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
```

Beta có cùng cấu trúc, đổi `metadata.name` thành `beta-cred-lab`. Source/destination sẽ được bổ sung qua scoped registrations đã chuẩn bị, giúp quan sát policy hiệu lực không chỉ là danh sách khai báo trong YAML.

Project được tạo qua nguồn quản lý lab; sau đó người vận hành tạo registrations theo template và thông tin thực tế. Cluster Secret Alpha có `project: alpha-cred-lab`, `namespaces: alpha-cred-lab`; Beta dùng cặp tương ứng. Không apply template chứa placeholder credentials.

### 8.3. Đọc thông tin không bí mật

Các lệnh dùng Bash:

```bash
CONTROL_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
ALPHA_TARGET_CONTEXT=training-alpha-target
BETA_TARGET_CONTEXT=training-beta-target

argocd version --argocd-context "$ARGO_CONTEXT"
argocd repo list --argocd-context "$ARGO_CONTEXT"
argocd cluster list --argocd-context "$ARGO_CONTEXT"
```

Quyền nhìn thấy entry qua API còn phụ thuộc RBAC của principal hiện tại. Tenant không thấy connection của project khác có thể là kết quả đúng; chưa phải lỗi đăng ký.

Người vận hành có quyền phù hợp có thể đọc riêng các field sau của đúng Secret lab:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get secret alpha-lab-repository \
  -o go-template='project={{index .data "project" | base64decode}}{{"\n"}}url={{index .data "url" | base64decode}}{{"\n"}}'

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get secret alpha-lab-cluster \
  -o go-template='project={{index .data "project" | base64decode}}{{"\n"}}server={{index .data "server" | base64decode}}{{"\n"}}namespaces={{index .data "namespaces" | base64decode}}{{"\n"}}clusterResources={{index .data "clusterResources" | base64decode}}{{"\n"}}'
```

Lặp với đúng tên Secret Beta. Chỉ đọc field định danh/phạm vi, không in password, private key hoặc config. Nếu không có quyền Secret, dùng thông tin được người vận hành trích lọc; không mở quyền đọc toàn namespace chỉ để làm lab.

Đọc project live để đối chiếu field khai báo và ghi rõ scoped registrations đang bổ sung nguồn/đích ngầm. Kiểm tra connection qua API có thể dùng `repo get --project` với URL cụ thể; trạng thái kết nối xanh chỉ chứng minh đường kết nối tương ứng hoạt động, chưa chứng minh quyền tối thiểu. [Argo CD CLI: repo get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_get/).

### 8.4. Nội dung repository lab

Mỗi repo có path `manifests` chứa ConfigMap; ví dụ Alpha:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: credential-scope-demo
  labels:
    training.example.com/lab: project-credentials
data:
  owner: alpha-lab
```

Không ghi namespace để Application dùng destination namespace đã chọn. Beta có cấu hình tương tự với `owner: beta-lab`. Cluster/namespace khác nhau giúp baseline không có ownership chồng chéo.

### 8.5. Application baseline

Alpha:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: alpha-credential-demo
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: alpha-cred-lab
  source:
    repoURL: https://git.example.com/alpha/credential-scope-lab.git
    targetRevision: main
    path: manifests
  destination:
    server: https://alpha-kube.example.com:6443
    namespace: alpha-cred-lab
  syncPolicy: {}
```

Beta dùng project/repo/server/namespace tương ứng và tên `beta-credential-demo`. Chỉ chọn server hoặc name trong Application destination theo schema hỗ trợ, không điền cả hai tùy ý.

Tạo Application qua bootstrap lab đã xem xét. Refresh, xem diff và sync Alpha:

```bash
argocd app get alpha-credential-demo --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app diff alpha-credential-demo \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync alpha-credential-demo \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$ALPHA_TARGET_CONTEXT" -n alpha-cred-lab \
  get configmap credential-scope-demo -o yaml
```

Lặp Beta theo thông tin tương ứng. Kỳ vọng mỗi project render/sync được ConfigMap của mình. Ghi revision, project, connection và destination. Không bật prune/force/replace để chữa lỗi connection.

`app diff` có thể dùng exit code riêng khi có khác biệt; đọc output để phân biệt với lỗi render/authentication. Nếu source/destination vẫn bị chặn, kiểm tra scope project và phiên bản trước khi thêm wildcard.

### 8.6. Ca âm nguồn: Beta tham chiếu repo Alpha

Fixture kiểm tra không automated sync và không có finalizer dọn tài nguyên:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: beta-cross-repository-check
  namespace: argocd
spec:
  project: beta-cred-lab
  source:
    repoURL: https://git.example.com/alpha/credential-scope-lab.git
    targetRevision: main
    path: manifests
  destination:
    server: https://beta-kube.example.com:6443
    namespace: beta-cred-lab
  syncPolicy: {}
```

Người quản lý lab tạo fixture qua Kubernetes API/bootstrap đúng phạm vi nếu cần quan sát spec bị từ chối. Argo CD API có thể từ chối ngay lúc tạo/validate; đó cũng là bằng chứng cần ghi. **Không sync fixture kiểm tra**.

Refresh/get để đọc lỗi. Khi Beta không có explicit source Alpha và chỉ nhận nguồn scoped Beta, kỳ vọng source policy chặn. Ca này chứng minh giới hạn nguồn, chưa chứng minh credential Alpha có dùng chéo hay không vì chưa đi tới bước truy cập nguồn hợp lệ.

### 8.7. Tách riêng ca kiểm tra credential selection

Chỉ trong project lab và repo private vô hại, người quản lý lab tạm thêm URL Alpha vào explicit sourceRepos Beta:

```yaml
spec:
  sourceRepos:
    - https://git.example.com/alpha/credential-scope-lab.git
```

Giữ mọi field khác, scoped registration Alpha vẫn thuộc Alpha. Refresh fixture bằng cơ chế hard refresh phù hợp:

```bash
argocd app get beta-cross-repository-check --hard-refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Khi fixture không public và không có global fallback/template cho Beta, kỳ vọng đọc/render repo Alpha không thành công vì không có credentials phù hợp. Không gọi sync dù output bất ngờ render được.

Nếu render thành công, tìm đường truy cập thật: repo có public không, global connection/template nào khớp, cache/status đã refresh đúng chưa, hay còn entry khác trong Beta? Thành công đọc URL chưa tự chứng minh scoped token Alpha bị lộ.

Khôi phục sourceRepos Beta về baseline. Đây là ngoại lệ có chủ đích để phân biệt hai lớp, không phải hướng dẫn tenant tự cho phép repo nhạy cảm của đội khác.

### 8.8. Ca âm cluster: explicit destination chưa đủ khi bắt buộc scoped

Tạo fixture Beta riêng dùng repo Beta nhưng trỏ server Alpha/namespace Alpha. Giữ manual, không finalizer và **không sync**.

Để tách đúng điều kiện permit-only, người quản lý lab có thể tạm thêm explicit destination Alpha vào Beta:

```yaml
spec:
  destinations:
    - server: https://alpha-kube.example.com:6443
      namespace: alpha-cred-lab
  permitOnlyProjectScopedClusters: true
```

Không tạo thêm cluster Secret cùng server với project Beta. Cluster Alpha vẫn thuộc Alpha. Khi refresh/validate fixture, kỳ vọng destination bị chặn do cluster không thuộc cùng project Beta, dù explicit destination vừa thêm khớp.

Ghi lớp từ chối và project/endpoint liên quan. Nếu lỗi chỉ là connection/TLS hoặc repo chưa đọc được, chưa đủ kết luận gate membership đã được kiểm thử. Khôi phục destinations Beta về baseline; không cần tắt permit-only hoặc sync chéo để chứng minh tác động.

### 8.9. Phạm vi namespace không cần ghi thử chéo

Baseline cluster Secret Alpha có `namespaces: alpha-cred-lab`. Đối chiếu destination ngầm với thiết kế. Xem xét một Application Alpha trỏ namespace khác sẽ bị lớp nào chặn; nếu thực hành, chỉ dùng fixture validate không sync trong môi trường cô lập.

Không bỏ namespaces của connection đang dùng để xem nó mở rộng ra sao. Thay đổi đó có thể ảnh hưởng nhiều Application. Bài đã chỉ ra hậu quả: connection không có namespace restriction có thể bổ sung wildcard destination vào project hiệu lực.

### 8.10. Dọn theo thứ tự giữ khả năng quản lý

1. Khôi phục sourceRepos/destinations tạm thời của Beta.
2. Xóa fixtures ca âm đã xác nhận chưa tạo workload, chọn non-cascade theo mục đích đó.
3. Nếu dọn baseline, xác nhận Application chỉ quản lý ConfigMap lab rồi dọn theo cơ chế vòng đời phù hợp.
4. Xác minh ConfigMap đã mất hoặc được bàn giao trước khi gỡ cluster connection.
5. Chỉ gỡ registrations lab khi không còn Application cần chúng.
6. Thu hồi credentials tại nơi phát hành nếu chúng chỉ phục vụ bài.

Xóa Secret kết nối không tương đương thu hồi token tại Git/cluster và không tự bảo đảm workload bị xóa. Gỡ cluster credentials quá sớm có thể khiến việc dọn không còn đường truy cập cần thiết.

Báo cáo tách bốn kết quả: source policy chặn, thiếu credential phù hợp, cluster membership chặn và Kubernetes permission thực tế. Không gom tất cả thành một nhãn “project isolation hoạt động”.

## 9. Luân chuyển và thu hồi credentials

Mỗi credentials cần có chủ quản, phạm vi, nơi phát hành và quy trình luân chuyển.

| Thao tác | Kiểm tra thêm |
|---|---|
| Đổi project của repository | Application đang dùng, global/template fallback còn tồn tại |
| Đổi project của cluster | Destination ngầm và permit-only gate bị ảnh hưởng |
| Thu hẹp/mở rộng namespaces | Phạm vi quan sát/đối soát, tài nguyên hiện có cần giữ/dọn |
| Thay token Git | Quyền token mới, connection status và refresh đúng project |
| Thay cluster credentials | Principal mới, TLS và API verbs cần cho operation |
| Xóa đăng ký Argo CD | Credentials ở nơi phát hành còn hiệu lực không, workload ai quản lý tiếp? |

Connection status xanh chưa đủ: token quá rộng cũng có thể kết nối thành công. Cần ca âm theo project/repo/namespace/action ngoài phạm vi mà thiết kế phải từ chối.

Nếu Secret do operator/secret manager đồng bộ, sửa đúng nguồn quản lý; patch tay có thể bị ghi đè. Giữ thay đổi scope có review và dấu vết vì nó có thể đổi quyền nguồn/đích hiệu lực của project.

## 10. ApplicationSet và nhiều source

Application nhiều source cần policy và credentials phù hợp cho toàn bộ tập source, không chỉ source đầu tiên. Chart dependencies/remote bases cũng nằm trong mô hình tin cậy và truy cập nguồn cần xem xét.

ApplicationSet Git generator có giới hạn khi trường project được template từ dữ liệu. Tài liệu hiện hành nêu trường hợp project templated cần repository không scoped cho generator tương ứng. Kiểm tra thiết kế/template đúng phiên bản trước khi đổi global connection thành scoped. [Argo CD: Project-scoped repository restrictions](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

Không bỏ scope chỉ để “cho chạy” mà chưa xem ai sửa nguồn generator và có thể chọn project rộng hơn không. Giữ template boundaries rõ, kiểm tra output và quyền của người quản lý nguồn.

## 11. Chẩn đoán theo lớp

| Triệu chứng | Kiểm tra ưu tiên |
|---|---|
| URL không được project cho phép | sourceRepos hiệu lực, scoped repos bổ sung, deny rules và project đúng tên |
| URL được phép nhưng Git yêu cầu authentication | Project connection, global fallback/template, token và quyền phía Git |
| Tenant không thấy entry trong list/UI | RBAC get repositories/clusters và object scoped |
| Cluster đăng ký nhưng destination bị chặn | Project của cluster, permit-only, namespace và policy hiệu lực |
| destinations rỗng nhưng deploy được | Scoped cluster có bổ sung destination ngầm không? |
| Nhiều namespace được chấp nhận ngoài dự kiến | Secret thiếu namespaces, policy khác hoặc credentials rộng |
| Kubernetes Forbidden khi sync | Principal, Role/RoleBinding, verb/resource/namespace tại cluster đích |
| Trùng URL/server làm kết quả khó hiểu | Entries, scope, fallback và lookup đúng phiên bản |
| Credentials quay về dữ liệu cũ sau luân chuyển | Operator/GitOps/secret manager đang ghi từ nguồn nào? |

Phiếu kiểm tra không chứa bí mật:

```text
Argo CD server/CRD version:
Application namespace/name/project:
Repository URL và project connection:
Unscoped connection/template liên quan:
Cluster name/server và project connection:
Namespaces/clusterResources:
permitOnlyProjectScopedClusters:
Nguồn policy hiệu lực và phần bổ sung ngầm:
Principal/loại quyền phía Git hoặc Kubernetes:
Ca cho phép và ca bị từ chối:
Chủ quản và quy trình luân chuyển/thu hồi:
```

## 12. Tự kiểm tra hiểu biết

**1. Đặt repository Secret ở namespace Alpha có tương đương `project: alpha` không?**

Không. Project scope là field được hỗ trợ trong đăng ký, không được suy từ namespace tùy ý.

**2. Beta đọc được repo public Alpha khi policy cho URL, có đủ kết luận token Alpha dùng chéo không?**

Không. Cần xác minh đường truy cập và credentials thật; public access/global fallback có thể giải thích kết quả.

**3. destinations rỗng trong YAML có chắc không deploy được ở đâu không?**

Không nếu project-scoped cluster bổ sung destination ngầm theo cấu hình hiệu lực.

**4. Muốn Beta chỉ dùng cluster Beta thì chỉ gắn project Alpha cho cluster Alpha đã đủ chưa?**

Không được giả định vậy. Cần policy Beta, permit-only khi phù hợp, các lớp quyền liên quan và ca kiểm chứng chéo.

**5. namespaces và clusterResources có thu hẹp quyền bearer token tại Kubernetes không?**

Không. Chúng là cấu hình xử lý của Argo CD; quyền credentials phải giới hạn tại authorization của cluster.

**6. Xóa repository connection có tự thu hồi token ở Git provider không?**

Không. Thu hồi tại nơi phát hành là một phần riêng của vòng đời credentials.

Project scope có giá trị khi đi cùng RBAC quản lý connections, policy nguồn/đích hiệu lực và credentials tối thiểu ở hệ thống bên ngoài. Kiểm tra quyền ngầm và đường fallback giúp tránh một cấu hình trông hẹp trong YAML nhưng rộng hơn khi hoạt động.