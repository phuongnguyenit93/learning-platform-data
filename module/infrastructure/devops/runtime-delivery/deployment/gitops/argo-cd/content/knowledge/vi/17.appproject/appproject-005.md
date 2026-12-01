# Quản lý project-scoped repositories và clusters

## Mục tiêu và bối cảnh

Khi nhiều nhóm dùng chung Argo CD, quản trị viên có thể muốn mỗi nhóm tự quản lý kết nối repository hoặc cluster trong phạm vi AppProject của mình. Project-scoped registration cung cấp khả năng đó thông qua field `project` của repository/cluster đã đăng ký.

Bài học thuộc chương AppProject của DEVOPS_ARGO_CD. Nội dung giúp bạn phân biệt ba lớp: ai được quản lý entry kết nối trong Argo CD, Application được sử dụng nguồn/đích nào, và credential thực tế có quyền gì ở Git hoặc Kubernetes. Bạn cũng sẽ kiểm tra quyền phát sinh ngầm từ scoped registration, thay vì chỉ đọc danh sách `sourceRepos` và `destinations` trong YAML.

Tình huống minh họa:

~~~text
Argo CD dùng chung
├── AppProject team-a
│   ├── Repository A gắn project team-a
│   └── Cluster entry A gắn project team-a
└── AppProject team-b
    ├── Repository B gắn project team-b
    └── Quy tắc sử dụng destination riêng
~~~

`team-a` là tên AppProject, không phải namespace cài Argo CD, Kubernetes context hay organization Git. Gắn một kết nối với project không tạo một Git server hoặc cluster vật lý mới.

## 1. Registration, policy và quyền backend là ba lớp

| Lớp | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| Entry kết nối trong Argo CD | Repository Secret, cluster Secret, field `project` | Kết nối nào thuộc phạm vi quản lý project? |
| Policy sử dụng của Application | Project hiệu lực, source/destination/resource rules | Application thuộc project được lấy gì và triển khai đi đâu? |
| Quyền ở hệ thống đích | Git token, SSH key, Kubernetes ServiceAccount/IAM | Khi gọi API, credential thực sự đọc/ghi được gì? |

Ví dụ, người được phép cập nhật cluster entry của `team-a` có thể thay endpoint hoặc credential trong phạm vi RBAC được cấp. Quyền đó khác với quyền sync Application và khác quyền quản trị Kubernetes cluster.

Tương tự, credential đọc Git chỉ đọc được tập repository mà Git provider cho phép. Field `project: team-a` không tự làm token Git mạnh lên hoặc giảm quyền token tại provider.

### 1.1. Entry không gắn project là unscoped

Ví dụ repository registration không có `project` là một entry dùng chung theo cơ chế Argo CD. Các Application/project còn phải thỏa policy liên quan mới dùng được; “unscoped” không có nghĩa mọi Application luôn được deploy từ nguồn đó.

Entry gắn `project` được quản lý theo phạm vi project tương ứng. Tính năng này phục vụ self-service khi RBAC đã được cấu hình phù hợp. [Argo CD Project-scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

### 1.2. Có quyền nhìn entry không đồng nghĩa có quyền deploy

Một người có thể được xem repository/cluster entry để chẩn đoán mà không có quyền tạo hoặc sync Application. Ngược lại, một tài khoản sync có thể không có quyền cập nhật credential.

Khi kiểm thử, dùng đúng danh tính của nhóm. Kết quả từ tài khoản admin không chứng minh rằng user project đã được giới hạn đúng.

## 2. Khai báo project-scoped repository

### 2.1. Qua CLI

Ví dụ đăng ký một repository Git:

~~~powershell
argocd repo add https://git.example.com/team-a/deployments.git --type git --project team-a --argocd-context shared-cd
~~~

Với repository private, bổ sung cơ chế xác thực phù hợp bằng quy trình credential của môi trường. Cờ `--project` xác định project của registration; `--name` chỉ là tên entry khi loại repository yêu cầu hoặc cho phép, không thay cho URL và project.

Ví dụ Helm repository:

~~~powershell
argocd repo add https://charts.example.com/team-a --type helm --name team-a-charts --project team-a --argocd-context shared-cd
~~~

CLI hỗ trợ `--project` cho repository; cách cấu hình Git/Helm/OCI và credential còn phụ thuộc loại nguồn. [Tham chiếu argocd repo add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_repo_add/).

Không dùng `--upsert` để ghi đè một entry đang phục vụ nhóm khác chỉ vì cùng URL hoặc tên hiển thị. Đọc scope và nguồn sở hữu trước khi cập nhật.

### 2.2. Qua Secret khai báo

Mẫu cấu trúc Git repository registration:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: team-a-deployments-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  name: team-a-deployments
  project: team-a
  url: https://git.example.com/team-a/deployments.git
  username: REPLACE_FROM_APPROVED_SECRET_SOURCE
  password: REPLACE_FROM_APPROVED_SECRET_SOURCE
~~~

Các giá trị credential là placeholder. Nạp bí mật bằng cơ chế secret được môi trường sử dụng; không commit token rõ vào Git chỉ vì manifest mang `kind: Secret`.

Những điểm cấu trúc cần kiểm tra:

- Secret nằm trong namespace Argo CD quan sát cấu hình, thường là `argocd`.
- Label phân loại là `argocd.argoproj.io/secret-type: repository`.
- Field scope là `stringData.project` khi viết manifest; sau lưu, giá trị nằm ở `data.project` dưới dạng base64.
- `metadata.namespace` của Secret không chọn AppProject.
- `metadata.name` của Secret không phải URL source mà Application dùng.

Repository có thể dùng SSH key hoặc cơ chế Git provider khác thay vì username/password. Không trộn nhiều cơ chế xác thực mà không biết credential nào đang được sử dụng.

### 2.3. Registration scoped bổ sung source vào project hiệu lực

Một điểm quan trọng: repository gắn project không chỉ là credential có nhãn. Trong mã được đối chiếu, khi Argo CD lấy project hiệu lực, URL của repository scoped được ghép vào tập `sourceRepos` trước khi đánh giá.

Do đó:

~~~yaml
spec:
  sourceRepos: []
~~~

trên AppProject không đủ chứng minh project không có nguồn nào nếu còn repository registration gắn project đó. Đây là cách hỗ trợ self-service: người được cấp quyền đăng ký repository có thể đưa nguồn vào phạm vi sử dụng project mà không trực tiếp sửa danh sách trong AppProject.

Mã xử lý cũng ghép cluster scoped vào destination như phần tiếp theo. [Mã GetAppProjectByName](https://github.com/argoproj/argo-cd/blob/master/util/argo/argo.go).

Hệ quả quản trị:

- Quyền create/update repository registration có ảnh hưởng đến ranh giới nguồn.
- Xóa URL khỏi YAML AppProject chưa chắc thu hồi nguồn nếu scoped registration còn.
- Inventory phải gồm cả AppProject, scoped entries và cấu hình kế thừa.
- Không dùng riêng màn hình danh sách source của project làm bằng chứng đầy đủ.

Nếu tổ chức muốn chỉ quản trị viên chọn nguồn, không cấp self-service registration rộng rồi kỳ vọng `sourceRepos` trong file cục bộ vẫn là hàng rào độc lập.

### 2.4. Scope của credential không là cấm truy cập mọi bản của URL

Với lookup repository, mã được đối chiếu ưu tiên entry có project phù hợp và có cơ chế fallback sang entry unscoped trong một số đường đọc. Credential template theo URL cũng là đầu vào cần kiểm kê. [Mã repository secret lookup](https://github.com/argoproj/argo-cd/blob/master/util/db/repository_secrets.go).

Vì vậy câu “repository A scoped cho team-a” cần hiểu đúng: registration đó có phạm vi project, không phải lệnh cấm toàn cục khiến team-b không bao giờ đọc được cùng URL bằng một đường khác.

Team-b vẫn có thể truy cập một repository public nếu policy cho phép, hoặc dùng credential riêng/unscoped phù hợp. Muốn đánh giá cách ly credential, phải xét toàn bộ registration, template và quyền tại Git provider.

Không tự thêm field `project` vào mọi `repo-creds` Secret rồi coi toàn bộ credential template đã trở thành project-scoped. Repository registration và credential template là hai loại cấu hình khác nhau.

## 3. Khai báo project-scoped cluster

### 3.1. Qua CLI và quyền trên cluster đích

Ví dụ cú pháp:

~~~powershell
argocd cluster add team-a-target-context --project team-a --name team-a-lab --namespace team-a-lab --service-account team-a-manager --system-namespace argocd-access --argocd-context shared-cd
~~~

Lệnh dùng hai ngữ cảnh khác nhau:

| Giá trị | Ý nghĩa |
| --- | --- |
| `team-a-target-context` | Kubernetes context chọn cluster cần đăng ký |
| `--argocd-context shared-cd` | Argo CD API server nhận registration |
| `--project team-a` | AppProject của cluster entry |
| `--namespace team-a-lab` | Namespace quản lý được khai báo cho entry |
| `--service-account` / `--system-namespace` | Danh tính Kubernetes đã được chuẩn bị cho quản lý resource |

Chỉ dùng ví dụ này khi ServiceAccount/quyền tương ứng đã được thiết lập và kiểm tra. Nếu không chỉ định ServiceAccount, CLI có thể tạo `argocd-manager` theo quy trình mặc định; không coi thêm `--project` là cách tự động làm quyền Kubernetes hẹp lại. [Tham chiếu argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

Một người có quyền đăng ký cluster trong Argo CD vẫn cần credential hợp lệ để Argo CD kết nối cluster đó. Quyền Argo CD không tự cấp quyền tại Kubernetes đích.

### 3.2. Qua Secret khai báo

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: team-a-target-cluster
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: team-a-lab
  project: team-a
  server: https://api.team-a.example.com:6443
  namespaces: team-a-lab
  clusterResources: "false"
  config: |
    {
      "bearerToken": "REPLACE_FROM_APPROVED_SECRET_SOURCE",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "REPLACE_WITH_BASE64_CA_DATA"
      }
    }
~~~

Mẫu cần được điền bằng credential/trust hợp lệ trước khi sử dụng. `config` là JSON nằm trong một giá trị Secret; `namespaces` là chuỗi các namespace phân cách bằng dấu phẩy nếu có nhiều namespace.

`server` phải là endpoint Argo CD thực sự truy cập được. Kubernetes context là tên local trong kubeconfig của người đăng ký, không phải giá trị thay thế cho server URL trong Application.

Các field `namespaces`, `clusterResources` và `project` có vai trò riêng. Tài liệu declarative setup mô tả giới hạn namespace và việc bật resource cấp cluster khi namespace được giới hạn. [Declarative Cluster Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

### 3.3. Destination ngầm: bỏ namespaces có thể mở rộng phạm vi

Project-scoped cluster bổ sung destination vào project khi đánh giá:

| Cluster registration | Destination bổ sung cần dự kiến |
| --- | --- |
| `project: team-a`, không giới hạn `namespaces` | Server của cluster với namespace `*` |
| `project: team-a`, `namespaces: team-a-lab` | Server của cluster với namespace `team-a-lab` |
| Không gắn project | Không được coi là scoped cluster của team-a chỉ vì có tên gần giống |

Những destination ngầm không nhất thiết được ghi trở lại `AppProject.spec.destinations` hoặc hiển thị như entry khai báo trong UI. Vì vậy AppProject có `destinations: []` vẫn có thể cho Application của project triển khai vào cluster scoped.

Điều cần kiểm tra không chỉ là “field project đã điền chưa”, mà còn “entry này làm quyền destination hiệu lực rộng đến đâu”.

### 3.4. permitOnlyProjectScopedClusters là điều kiện bổ sung

Ví dụ:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  sourceRepos: []
  destinations: []
  permitOnlyProjectScopedClusters: true
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

`permitOnlyProjectScopedClusters: true` yêu cầu destination cluster thuộc tập cluster scoped của project, bên cạnh việc destination phù hợp policy. Nếu không bật, một destination được cho phép bằng cấu hình khác có thể trỏ đến cluster không thuộc project.

Tài liệu mô tả tùy chọn này như cách giới hạn Application chỉ sync lên cluster thuộc cùng project. [Permit Only Project-scoped Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

Nó không có nghĩa:

- Project chỉ được dùng đúng một namespace.
- Credential Kubernetes đã bị giảm quyền.
- Resource cấp cluster được tự động cho phép.
- Hai project có namespace trùng tên sẽ được cách ly ở hạ tầng.

Nếu registration không giới hạn `namespaces`, bật `permitOnlyProjectScopedClusters` vẫn có thể cho project dùng nhiều namespace trên chính cluster scoped đó. Cần phối hợp cả scope, namespace, resource policy và quyền API.

### 3.5. Không giả định mỗi project là một bản credential độc lập của cùng cluster

Repository và cluster có các cơ chế tra cứu khác nhau. Mã cluster được đối chiếu tra cluster theo server URL; đây không phải cam kết mỗi project có một bản đăng ký/credential riêng cho cùng endpoint.

Đừng tự tạo nhiều cluster Secret cùng `server` cho nhiều project rồi coi đó là mô hình cách ly đã được hỗ trợ và chọn credential chắc chắn theo `Application.spec.project`. Phải kiểm tra khả năng và ràng buộc của phiên bản/cách triển khai. [Mã tra cứu cluster](https://github.com/argoproj/argo-cd/blob/master/util/db/cluster.go).

Với cluster dùng chung, cần thiết kế quản trị registration và giới hạn namespace/credential rõ ràng. Chỉ đổi `name` của entry không tạo một cluster vật lý khác.

## 4. Cấp RBAC cho người quản lý kết nối

### 4.1. Đối tượng RBAC khác tên hiển thị

| Loại entry | Đối tượng RBAC cần hiểu |
| --- | --- |
| Repository scoped | `<project>/<repository-url>` |
| Cluster scoped | `<project>/<server-url>` |
| Cluster unscoped | Server URL, không có prefix project |
| Application | Tập đối tượng theo cú pháp Application RBAC của môi trường |

Với cluster:

~~~text
Đúng loại định danh:
  team-a/https://api.team-a.example.com:6443

Tên hiển thị không thay thế server URL:
  team-a-lab
~~~

RBAC `clusters` kiểm soát việc quản lý/list entry qua API/UI/CLI. Mã tạo object dùng project và server URL, không dùng logical cluster name. [RBAC clusters resource](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-clusters-resource).

### 4.2. Ví dụ role chỉ quản lý kết nối cần thiết

Phần role sau có thể hợp nhất vào AppProject `team-a` do quản trị viên quản lý:

~~~yaml
spec:
  roles:
    - name: connections
      groups:
        - team-a-connection-maintainers
      policies:
        - p, proj:team-a:connections, repositories, get, team-a/https://git.example.com/team-a/*, allow
        - p, proj:team-a:connections, repositories, create, team-a/https://git.example.com/team-a/*, allow
        - p, proj:team-a:connections, repositories, update, team-a/https://git.example.com/team-a/*, allow
        - p, proj:team-a:connections, clusters, get, team-a/https://api.team-a.example.com:6443, allow
        - p, proj:team-a:connections, clusters, create, team-a/https://api.team-a.example.com:6443, allow
        - p, proj:team-a:connections, clusters, update, team-a/https://api.team-a.example.com:6443, allow
~~~

Đây là ví dụ quyền quản lý entry; không cấp quyền xóa hoặc sync Application trong cùng đoạn. Các quyền bổ sung cần được quyết định riêng theo vai trò.

Không thay cả `spec.roles` của project đang có bằng đoạn minh họa. Hợp nhất vào nguồn cấu hình quản trị và kiểm tra role/group thật.

Quyền create repository hoặc cluster scoped có thể mở rộng policy sử dụng hiệu lực. Do đó role này cần được xem là quyền quản trị kết nối có ảnh hưởng đến nguồn và đích của project, không chỉ quyền sửa một nhãn vô hại.

### 4.3. Argo CD RBAC không kiểm soát mọi đường sửa Kubernetes Secret

Nếu một người có quyền Kubernetes trực tiếp để tạo/patch Secret trong namespace cấu hình Argo CD, họ có thể đi vào đường khai báo ngoài API Argo CD. Chỉ kiểm thử CLI RBAC chưa đủ đánh giá quyền đó.

Cần xem quyền với:

- AppProject và Application CR.
- Repository/cluster Secrets trong namespace control plane.
- Nguồn Git/Helm/Kustomize quản lý các cấu hình trên.
- SSO group, default role và các policy cấp rộng khác.

Một danh tính có quyền rộng từ role khác có thể vẫn nhìn hoặc sửa entry ngoài project. Kiểm thử tổng quyền thực tế của tài khoản, không chỉ đọc một dòng policy vừa thêm.

## 5. Credential, trust và nguồn kế thừa

### 5.1. Repo scope không thay quyền Git provider

Gắn repo vào team-a không thu hồi quyền token ở Git provider. Nếu token có thể đọc nhiều repository, phạm vi provider vẫn rộng như vậy. Để thu hẹp credential, phải cấu hình tại provider và kiểm chứng quyền tương ứng.

Nếu repository là public, team-b có thể truy cập nội dung bằng cơ chế public nếu project hiệu lực của team-b cho phép. Đây không phải bằng chứng credential scoped của team-a bị dùng chéo.

Credential template và entry unscoped có thể tạo đường truy cập khác. Tài liệu declarative setup mô tả template theo URL prefix và cách chọn prefix phù hợp, vì vậy cần kiểm kê cả template khi đánh giá. [Repository Credentials](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#repository-credentials).

### 5.2. Cluster scope không thay Kubernetes RBAC

`namespaces` trong registration giới hạn cách Argo CD quản lý/quan sát theo cấu hình. Nó không sửa RoleBinding, ClusterRoleBinding hay IAM của credential tại cluster đích.

Vì vậy cần hai bằng chứng riêng:

~~~text
Application bị policy Argo CD chặn ngoài phạm vi
và
Credential thực sự không được phép làm các hành động ngoài phạm vi đã thiết kế
~~~

Kiểm tra quyền API bằng danh tính triển khai được chuẩn bị phù hợp, không xuất token ra log. Quyền đọc discovery, list/watch và quyền tạo/sửa/xóa loại resource có thể cần được xem riêng.

`clusterResources: "false"` khi dùng giới hạn namespaces không tự biến một token cluster-admin thành token namespace-only.

### 5.3. Policy hiệu lực gồm nhiều nguồn

Một bản kê đầy đủ có thể gồm:

~~~text
AppProject khai báo
+ global project/kế thừa
+ project-scoped repository registration
+ project-scoped cluster registration
+ các điều kiện resource/namespace/permitOnly
+ RBAC và credential thật
~~~

Đây không phải phép cộng quyền đơn giản cho mọi rule. Một số điều kiện vẫn có thể từ chối. Mục đích của danh sách là tránh bỏ sót nguồn cấu hình khi giải thích vì sao một Application được hoặc không được sử dụng kết nối.

## 6. Lưu ý với ApplicationSet

Project-scoped repository không tự phù hợp cho mọi Git generator. Nếu ApplicationSet cố định project tương ứng, có thể thiết kế việc dùng registration trong phạm vi đó theo khả năng phiên bản.

Nếu Git generator dùng project được template hóa, tài liệu nêu giới hạn: trường hợp này chỉ dùng repository không scoped cho generator. Cần xác định project đủ sớm để chọn kết nối đúng; không thể coi field `project` luôn được suy ra sau khi đọc nguồn mà nguồn đó lại cần project để được truy cập.

Ví dụ cần được đánh giá cẩn thận:

~~~yaml
spec:
  template:
    spec:
      project: '{{.project}}'
~~~

Không chuyển một credential nhạy cảm sang unscoped chỉ để làm lỗi generator biến mất mà chưa đánh giá phạm vi sử dụng.

Với cluster generator, project scope của cluster entry, quyền controller đọc Secret và field được template vào Application là các vấn đề khác nhau. Luôn kiểm tra Application cuối cùng có `spec.project` và destination đúng; việc chọn được một entry không tự chứng minh Application sinh ra được phép sync.

## 7. Thực hành kiểm tra scope và quyền sử dụng

### 7.1. Phạm vi lab

Lab giả định đã có:

- Argo CD context `shared-cd`, namespace control plane `argocd`.
- Kubernetes context quản trị control plane `management-lab`.
- Một cluster đích lab có endpoint và credential đã được quản trị viên chuẩn bị.
- Namespace đích `team-a-lab` tồn tại.
- Repository A chứa ConfigMap thử, do bạn kiểm soát.
- Tài khoản quản trị thiết lập và tài khoản nhóm để kiểm thử RBAC riêng.
- Không có auto-sync, hook hoặc Force/Replace trong Application lab.

Không cần tạo cluster vật lý mới để đọc bài. Phần đăng ký cần dùng một endpoint lab được phép và không ghi đè entry đang phục vụ môi trường khác.

Tập thử chỉ dùng ConfigMap. Không dùng namespace chứa dữ liệu thật.

### 7.2. Tạo project A có danh sách cục bộ rỗng

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: scoped-lab-a
  namespace: argocd
spec:
  sourceRepos: []
  destinations: []
  permitOnlyProjectScopedClusters: true
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Tạo file quản trị và apply vào control plane bằng đúng context. Nếu môi trường có global project áp vào project này, ghi lại và loại bỏ nhiễu trong thiết kế lab hoặc giải thích rõ policy kế thừa.

### 7.3. Đăng ký repository và cluster scoped cho A

Repository registration cần có:

~~~yaml
stringData:
  type: git
  project: scoped-lab-a
  url: https://git.example.com/lab/scoped-a.git
~~~

Cluster registration cần có:

~~~yaml
stringData:
  name: scoped-lab-target-a
  project: scoped-lab-a
  server: https://api.lab-a.example.com:6443
  namespaces: team-a-lab
  clusterResources: "false"
  config: REPLACE_WITH_VALID_JSON_AUTH_AND_TLS_CONFIG
~~~

Hai đoạn trên là phần dữ liệu minh họa, không phải Secret đầy đủ. Dùng cấu trúc đầy đủ ở phần 2/3 và nạp credential hợp lệ qua cơ chế quản trị của môi trường.

Sau đăng ký, đọc metadata đã chọn của entry. Không in toàn bộ `Secret.data` vào báo cáo để chứng minh có project.

### 7.4. Đọc inventory mà không in credential

Ví dụ PowerShell phía control plane:

~~~powershell
$rawEntries = kubectl --context management-lab -n argocd get secrets -l 'argocd.argoproj.io/secret-type in (repository,cluster)' -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được connection entries' }

$entries = $rawEntries | ConvertFrom-Json

function Read-EntryText {
    param($Entry, [string]$Key)
    $encoded = $Entry.data.$Key
    if ([string]::IsNullOrEmpty($encoded)) { return '' }
    [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($encoded))
}

$entryInventory = @(
    foreach ($entry in $entries.items) {
        $entryType = $entry.metadata.labels.'argocd.argoproj.io/secret-type'
        [PSCustomObject]@{
            SecretName = $entry.metadata.name
            EntryType = $entryType
            Project = Read-EntryText $entry 'project'
            Name = Read-EntryText $entry 'name'
            URL = if ($entryType -eq 'repository') {
                Read-EntryText $entry 'url'
            } else {
                Read-EntryText $entry 'server'
            }
            Namespaces = Read-EntryText $entry 'namespaces'
            ClusterResources = Read-EntryText $entry 'clusterResources'
        }
    }
)
$entryInventory | Format-Table -AutoSize
~~~

Người chạy lệnh này cần quyền đọc Secret và phải được phép quản trị cấu hình. Output chỉ chọn field không phải credential; dữ liệu raw trong phiên vẫn cần được bảo vệ theo quy trình môi trường.

Nếu không có quyền đọc Secret, dùng thông tin API/UI đã được cấp và nhờ người quản trị cung cấp inventory metadata phù hợp. Không tăng quyền của tài khoản nhóm chỉ để làm một lệnh chẩn đoán thuận tiện.

### 7.5. Chứng minh project A sử dụng kết nối của mình

Repository A có `manifests/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: scoped-a-marker
data:
  owner: scoped-lab-a
~~~

Không khai báo namespace trên ConfigMap để destination của Application quyết định namespace trong lab.

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scoped-a-demo
  namespace: argocd
spec:
  project: scoped-lab-a
  source:
    repoURL: https://git.example.com/lab/scoped-a.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: manifests
  destination:
    server: https://api.lab-a.example.com:6443
    namespace: team-a-lab
~~~

Thay URL, SHA và server; apply file quản trị rồi:

~~~powershell
argocd app get scoped-a-demo --argocd-context shared-cd --refresh
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application A' }

argocd app sync scoped-a-demo --argocd-context shared-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Sync A thất bại; đọc condition theo lớp' }
~~~

Đọc marker bằng Kubernetes context đích đã được xác định. Ghi lại:

- Project CR vẫn có sourceRepos/destinations cục bộ rỗng.
- Repository và cluster entry đều có project `scoped-lab-a`.
- Cluster entry chỉ định `team-a-lab`.
- Application đúng project và sync được ConfigMap ở namespace đó.

Đây là bằng chứng các entry scoped tham gia policy hiệu lực. Đừng kết luận rằng danh sách rỗng trong CR tương đương khóa toàn bộ nguồn/đích.

### 7.6. Thử namespace ngoài danh sách

Tạo Application lab khác dùng cùng nguồn và cluster nhưng destination namespace `team-other-lab`. Không sửa cluster registration sang wildcard để phép thử chạy được.

Sau refresh, kiểm tra điều kiện destination không được phép. Thử sync phải bị chặn vì đúng policy, không phải chỉ vì namespace chưa tồn tại hoặc credential không kết nối được.

Kiểm tra marker không xuất hiện tại namespace ngoài phạm vi nếu namespace đó được tạo sẵn cho phép thử. Không dùng resource của ứng dụng thật làm đối tượng kiểm tra.

### 7.7. Thử project B không được dùng cluster của A khi permitOnly bật

Để tách lỗi source và destination:

1. Tạo `scoped-lab-b` với `permitOnlyProjectScopedClusters: true`.
2. Chuẩn bị nguồn B mà project B được phép dùng và truy cập được.
3. Đặt destination khai báo của B trỏ tới server A và namespace lab phù hợp để phép thử không chỉ thất bại vì thiếu một entry destination.
4. Không đăng ký cluster A là scoped cluster của B.
5. Tạo Application B dùng nguồn B và destination A.
6. Refresh và kiểm tra lý do destination bị từ chối; thử sync không được áp dụng ConfigMap.

Ví dụ phần project B phục vụ kiểm thử:

~~~yaml
spec:
  sourceRepos:
    - https://git.example.com/lab/scoped-b.git
  destinations:
    - server: https://api.lab-a.example.com:6443
      namespace: team-a-lab
  permitOnlyProjectScopedClusters: true
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Điểm thử là destination khai báo có mặt nhưng cluster không thuộc tập scoped của B. Đừng dùng nguồn B không truy cập được rồi coi một lỗi authentication tổng quát là bằng chứng `permitOnlyProjectScopedClusters` hoạt động.

### 7.8. Thử quyền quản lý entry bằng tài khoản nhóm

Dùng đúng tài khoản nhóm, kiểm tra:

| Thao tác | Kết quả mong muốn theo role đã thiết kế |
| --- | --- |
| Xem entry trong project được cấp | Thành công |
| Tạo/update entry ở URL/server được cấp | Thành công trong lab |
| Quản lý entry của project khác | Từ chối |
| Tạo entry không có project bằng quyền scoped | Từ chối nếu không có quyền khác cấp thêm |
| Tự sửa AppProject để mở wildcard | Từ chối nếu vai trò không được cấp |
| Xóa entry khi role chỉ get/create/update | Từ chối |
| Sync Application khi role chỉ quản lý kết nối | Không tự được cấp |

Không dùng account admin để kết luận negative test đã đạt. Nếu có quyền từ default role hoặc group khác, ghi nhận tổng quyền đó trước khi diễn giải kết quả.

Khi gọi command thử, lưu `$LASTEXITCODE` ngay sau lệnh rồi đọc message để phân biệt RBAC denial với lỗi mạng, TLS hoặc credential.

## 8. Vòng đời registration và credential

### 8.1. Rotation phải giữ scope

Khi đổi token, SSH key, chứng thư hoặc cơ chế IAM:

1. Xác định entry, project, URL/server và các Application phụ thuộc.
2. Chuẩn bị credential mới với phạm vi backend đúng.
3. Cập nhật đúng Secret/API/source quản lý.
4. Đọc lại metadata để bảo đảm field project/namespaces không mất.
5. Kiểm tra kết nối, render và thao tác lab/canary phù hợp.
6. Thu hồi credential cũ theo quy trình hệ thống cung cấp.

Đừng tạo một entry unscoped tạm bằng credential mới rồi quên gỡ, vì nó có thể tạo fallback ngoài thiết kế.

Token hết hạn và cơ chế cấp lại là vấn đề vận hành thực. Không sao chép một token thời hạn ngắn vào cluster Secret rồi coi registration đã sẵn sàng cho quản lý lâu dài.

### 8.2. Bỏ registration không đồng nghĩa thu hồi credential tại backend

Xóa repository entry khỏi Argo CD không xóa Git repository và không tự thu hồi token ở Git provider.

Xóa cluster entry không xóa cluster vật lý hoặc workload đã triển khai, cũng không chứng minh ServiceAccount/RoleBinding/credential tại cluster đích đã được gỡ. Nếu bỏ kết nối quá sớm, controller có thể không còn khả năng reconcile hoặc cleanup các Application liên quan.

Trước decommission:

- Kiểm kê Application, ApplicationSet và pipeline phụ thuộc.
- Quyết định workload được giữ, bàn giao hay xóa.
- Hoàn tất cleanup cần kết nối khi credential còn hoạt động.
- Gỡ registration ở đúng scope và nguồn sở hữu.
- Thu hồi credential/quyền backend theo trách nhiệm riêng.
- Đối chiếu phần tài nguyên còn lại.

Không xóa cluster Secret để xử lý một Application đang kẹt finalizer. Việc mất thông tin đích có thể làm thay đổi đường cleanup và để resource ở lại; không phải bằng chứng xóa thành công.

### 8.3. Thay project là thay quyền hiệu lực

Đổi field `project` trên repository/cluster registration có thể ảnh hưởng project cũ, project mới và quyền quản lý entry. Đây không chỉ là đổi nhãn hiển thị.

Với cluster scoped, cần xét destination ngầm được thêm/bỏ. Với repository scoped, cần xét URL được ghép vào tập nguồn. Trong code API cluster, việc chuyển project còn kiểm tra quyền update ở project liên quan. [Mã quản lý cluster API](https://github.com/argoproj/argo-cd/blob/master/server/cluster/cluster.go).

Không thực hiện “chuyển tạm sang project khác” để vượt lỗi RBAC mà chưa đánh giá các Application phụ thuộc.

## 9. Chẩn đoán theo bằng chứng

| Hiện tượng | Điều cần kiểm tra |
| --- | --- |
| Entry không xuất hiện với user nhóm | Argo CD RBAC get, object project/URL/server, default role và scope thực |
| Admin thấy cluster nhưng Application bị chặn | Project hiệu lực, destination, permitOnly và resource rules |
| Project YAML rỗng nhưng app vẫn sync được | Scoped registrations, global project và policy hiệu lực |
| Cluster scoped deploy được namespace ngoài ý định | Field namespaces có thiếu/rỗng không, destination khác/kế thừa, phiên bản |
| Repository scoped vẫn đọc được từ project khác | Nguồn public, entry/credential unscoped, template, credential riêng và policy nguồn |
| Repo đã được đăng ký nhưng auth thất bại | Token/key/provider, URL chuẩn, trust và credential được chọn |
| Cluster test kết nối được nhưng sync Forbidden | Kubernetes RBAC/IAM theo verb/resource/namespace |
| RBAC dùng tên cluster nhưng không match | Đổi cách xác định object sang project/server URL đúng |
| Git generator lỗi sau khi scope repository | Project cố định hay templated, giới hạn generator và credential scope |
| Patch credential xong bị hoàn nguyên | Secret do GitOps/secret controller khác quản lý |
| Hai Secret cùng server gây kết quả khó hiểu | Mô hình đăng ký trùng endpoint và tra cứu của phiên bản, không suy project tự chọn credential |

Khi báo lỗi, ghi tên entry, project, URL/server, Application và loại điều kiện. Không cần ghi token/password/config JSON đầy đủ.

Một trạng thái kết nối `Successful` chỉ cho biết phép kiểm tra kết nối tương ứng đã đạt. Nó không chứng minh toàn bộ quyền triển khai, giới hạn namespace và cleanup đã được kiểm chứng.

## 10. Câu hỏi tự kiểm tra

**Thêm project vào repository Secret có phải chỉ đổi cách hiển thị không?**

Không. Registration có phạm vi project và còn có thể bổ sung source vào policy hiệu lực. Quyền quản lý registration cần được thiết kế tương ứng.

**AppProject có sourceRepos và destinations rỗng có chắc không dùng được gì không?**

Không nếu còn scoped registration hoặc cấu hình hiệu lực khác. Phải kiểm kê các nguồn policy.

**Cluster scoped cho team-a mà không có namespaces có mặc định chỉ deploy namespace team-a không?**

Không. Destination ngầm có thể là namespace `*`. Tên project không tự tạo giới hạn namespace.

**permitOnlyProjectScopedClusters có thay thế Kubernetes RBAC không?**

Không. Nó thêm điều kiện lựa chọn destination trong Argo CD. Quyền thật của credential tại API server cần được giới hạn và kiểm tra riêng.

**RBAC cluster nên dùng tên team-a-lab làm object không?**

Không theo cơ chế được mô tả ở đây. Object dùng server URL, có prefix project nếu entry scoped.

**Project khác đọc được repo public có chứng minh credential scoped bị rò không?**

Không. Cần kiểm tra policy và đường truy cập thực tế, gồm public access, entry unscoped và credential khác.

**Xóa cluster entry có tự xóa workload rồi thu hồi ServiceAccount không?**

Không. Registration, workload và credential backend có vòng đời riêng; cần kế hoạch decommission đủ các phần.

## 11. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Khai báo đúng field project trên repository/cluster registration.
- Phân biệt namespace control plane, AppProject, context và server URL.
- Giải thích nguồn/destination ngầm được scoped registration bổ sung.
- Đánh giá `namespaces` cùng `permitOnlyProjectScopedClusters` và quyền Kubernetes.
- Thiết kế role quản lý entry theo project/URL/server đúng, không dựa tên hiển thị.
- Chứng minh bằng lab một Application dùng được kết nối của project mình và bị chặn ở trường hợp ngoài phạm vi.
- Kiểm thử quyền bằng danh tính nhóm thật, không chỉ tài khoản admin.
- Rotation và gỡ registration mà vẫn giữ scope, ownership và kế hoạch backend rõ ràng.
- Nhận diện giới hạn ApplicationSet và các đường credential fallback liên quan.

Project-scoped repositories và clusters hỗ trợ trao quyền quản lý kết nối cho từng nhóm. Để dùng cơ chế đó đúng, cần theo dõi cả entry đã đăng ký, policy hiệu lực và quyền tại backend; một field project hoặc một danh sách YAML riêng lẻ không đủ mô tả toàn bộ phạm vi phân phối GitOps.
