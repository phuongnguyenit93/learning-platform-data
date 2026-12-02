# Giới hạn sourceRepos theo nguồn được tin cậy

## Mục tiêu và bối cảnh

Một Application không nên được tự do lấy manifest từ mọi repository mà Argo CD có thể truy cập. Với AppProject, `spec.sourceRepos` là nơi khai báo những nguồn repository được sử dụng trong project. Đây là một phần của việc kiểm soát đầu vào GitOps: nguồn nào có thể trở thành trạng thái mong muốn để Argo CD phân phối vào cluster.

Bài học này thuộc chương AppProject của DEVOPS_ARGO_CD. Bạn sẽ cấu hình danh sách repository cụ thể, phân biệt quyền sử dụng nguồn với credential truy cập, kiểm tra Application nhiều nguồn và thực hành cả trường hợp cho phép lẫn từ chối.

Tình huống minh họa:

~~~text
Project: commerce
Repository triển khai được duyệt:
  https://git.example.com/platform/commerce-deploy.git

Repository values được duyệt:
  https://git.example.com/platform/commerce-values.git

Repository thử nghiệm:
  https://git.example.com/sandbox/unreviewed.git
~~~

Mục tiêu là project `commerce` dùng được hai nguồn đã xác định và từ chối nguồn thử nghiệm. Việc repository thử nghiệm cùng host, có nội dung YAML hợp lệ hoặc Argo CD đã có credential đọc nó không tự làm nguồn đó được phép trong project.

Các URL và tên trong bài là ví dụ. Khi thực hành, thay bằng repository lab do bạn kiểm soát.

## 1. sourceRepos nằm ở đâu trong quá trình phân phối?

Một Application tham chiếu AppProject qua `spec.project`. Khi kiểm tra nguồn, Argo CD đối chiếu repository của Application với cấu hình project, đồng thời còn kiểm tra destination và các quyền liên quan.

~~~mermaid
flowchart LR
    U[Application và nguồn sinh Application] --> P[AppProject được tham chiếu]
    P --> S[Kiểm tra sourceRepos]
    S --> R[Truy cập và render nguồn được phép]
    R --> K[Kiểm tra resource và destination]
    K --> C[Đồng bộ vào cluster]
    A[Credential, TLS, SSH trust và mạng] --> R
~~~

Sơ đồ là cách phân tách trách nhiệm, không khẳng định mọi lời gọi nội bộ thực hiện tuần tự đúng một lần. Điểm cần giữ là “được phép dùng repository” và “kết nối được repository” là hai điều kiện khác nhau.

AppProject còn giới hạn destination, loại resource và cung cấp project role. Project `default` khi mới được tạo thường rất rộng, gồm `sourceRepos: ['*']`. Vì vậy việc tạo project riêng phải đi cùng việc gắn đúng Application vào project đó. [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 1.1. Những field dễ nhầm

| Field | Nằm trên | Vai trò |
| --- | --- | --- |
| `spec.sourceRepos` | AppProject | Repository mà project cho phép sử dụng |
| `spec.project` | Application | Project mà Application thuộc về |
| `spec.source.repoURL` | Application một nguồn | URL nguồn của Application |
| `spec.sources[].repoURL` | Application nhiều nguồn | URL của từng nguồn |
| `spec.sourceNamespaces` | AppProject | Namespace chứa Application được phép tham chiếu project trong mô hình liên quan; không phải danh sách Git repository |

Không đặt `sourceRepos` vào Application rồi kỳ vọng project được giới hạn. Không dùng `sourceNamespaces` để kiểm soát host Git.

### 1.2. Một project không đồng nghĩa một credential

Project có thể cho phép một repository public mà không cần đăng ký credential riêng. Với repository private, Argo CD vẫn cần credential, TLS/SSH trust và đường mạng phù hợp.

Ngược lại, repository đã đăng ký và báo kết nối thành công vẫn có thể bị từ chối trong một project. Nếu sửa credential để xử lý lỗi “repository not permitted”, bạn đang sửa nhầm lớp.

## 2. Bắt đầu bằng danh sách URL cụ thể

Ví dụ AppProject:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: commerce
  namespace: argocd
spec:
  description: Nguồn triển khai và values đã được nhóm commerce xác định
  sourceRepos:
    - https://git.example.com/platform/commerce-deploy.git
    - https://git.example.com/platform/commerce-values.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: commerce-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Phần resource/destination trong ví dụ chỉ dành cho bài thử ConfigMap. Một project ứng dụng thật cần tập quyền được thiết kế riêng; thêm source được phép không tự cho phép Deployment, CRD hoặc namespace khác.

Application sử dụng project:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: commerce-demo
  namespace: argocd
spec:
  project: commerce
  source:
    repoURL: https://git.example.com/platform/commerce-deploy.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: manifests
  destination:
    server: https://kubernetes.default.svc
    namespace: commerce-lab
~~~

Với cấu hình chỉ gồm các URL dương cụ thể, hãy viết rõ kết quả mong muốn:

| Repository | Kết quả chính sách dự kiến |
| --- | --- |
| `platform/commerce-deploy.git` | Cho phép |
| `platform/commerce-values.git` | Cho phép |
| `sandbox/unreviewed.git` | Từ chối |
| `platform/commerce-deploy-copy.git` | Từ chối |
| Cùng repository nhưng host hoặc giao thức khác | Kiểm chứng URL và chuẩn hóa theo phiên bản, không tự giả định tương đương |

“URL cụ thể” ở đây nghĩa là không dùng wildcard để mở rộng phạm vi. Việc so khớp vẫn có bước chuẩn hóa URL, không phải so byte đơn giản.

### 2.1. Quyền ở mức repository, không ở mức path hoặc revision

Cấu hình sau cho phép repository:

~~~yaml
sourceRepos:
  - https://git.example.com/platform/commerce-deploy.git
~~~

Nó không biểu đạt “chỉ thư mục `production`”, “chỉ nhánh `main`” hoặc “chỉ chart `orders`”.

Trong Application:

~~~yaml
source:
  repoURL: https://git.example.com/platform/commerce-deploy.git
  path: environments/production
  targetRevision: main
~~~

`path` và `targetRevision` chọn đầu vào cho Application. Chúng không biến `sourceRepos` thành một ACL cho thư mục hoặc nhánh.

Không viết:

~~~yaml
sourceRepos:
  - https://git.example.com/platform/commerce-deploy.git/environments/production
~~~

rồi coi đó là quyền thư mục. Nếu các vùng trong một monorepo có mức tin cậy khác nhau, cần kết hợp quyền thay Application, quyền ghi Git, review, cách tổ chức repository và kiểm soát khác phù hợp.

### 2.2. Chuẩn hóa URL phải được kiểm chứng

Mã Argo CD chuẩn hóa URL trước khi so khớp. Hàm chuẩn hóa được đối chiếu có xử lý chữ hoa/thường, khoảng trắng, hậu tố `.git` và một số dạng SSH; chính chú thích của hàm cũng nói thuật toán có thể đổi giữa release. Không dùng khác biệt trình bày URL như một ranh giới tin cậy. [Mã NormalizeGitURL](https://github.com/argoproj/argo-cd/blob/master/util/git/git.go).

Nên thống nhất một dạng URL trong:

- AppProject.
- Application và ApplicationSet sinh Application.
- Khai báo repository/credential.
- Hồ sơ kiểm thử policy.

Việc hai URL được coi tương đương khi so sánh không bảo đảm cả hai đều kết nối thành công. Một số Git host, đáng chú ý là GitLab, cần hậu tố `.git` và Argo CD không theo loại redirect tương ứng. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Không đưa token/password vào URL trong `sourceRepos` hay Application. Quản lý credential qua cơ chế repository/secret của Argo CD.

## 3. Wildcard và phủ định cần có phép thử ngoài phạm vi

### 3.1. Wildcard mở rộng miền tin cậy

Các mẫu sau minh họa độ rộng khác nhau:

| Mẫu | Ý nghĩa cần xem xét |
| --- | --- |
| `'*'` | Mở mọi nguồn ở chiều repository |
| `'https://git.example.com/platform/*'` | Mở các repository ở một mức dưới đường dẫn platform theo quy tắc glob hiện hành |
| `'https://git.example.com/platform/**'` | Mở cả đường dẫn lồng nhiều mức |
| URL repository cụ thể | Phạm vi hẹp, dễ đối chiếu và kiểm kê |

Trong quy tắc hiện hành được đối chiếu, `/` là separator; `*` trong mẫu đường dẫn và `**` có phạm vi khác nhau. Riêng entry `'*'` được xử lý như cho phép mọi nguồn. Không dùng PowerShell `-like` hoặc regex tự viết làm bằng chứng rằng Argo CD sẽ match y hệt. [Mã so khớp source của AppProject](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/app_project_types.go).

Ví dụ mở cả organization có hệ quả quản trị: repository mới được tạo trong organization hoặc repository đổi chủ có thể rơi vào phạm vi cho phép mà không cần sửa project. Vì vậy quyền tạo/chuyển repository trong vùng đó cũng liên quan đến quyết định tin cậy.

### 3.2. Tài liệu mô tả deny có ưu tiên, nhưng phải kiểm chứng implementation

Argo CD hỗ trợ các entry bắt đầu bằng `!` để diễn đạt phủ định. Tài liệu Projects mô tả ý định là có một allow rule phù hợp và không có deny rule loại bỏ nguồn; `!*` là rule không hợp lệ.

Nếu dùng YAML, chuỗi bắt đầu bằng `!` phải được quote, ví dụ:

~~~yaml
sourceRepos:
  - 'https://git.example.com/platform/*'
  - '!https://git.example.com/platform/experimental.git'
~~~

Đây là ví dụ để phân tích policy, không phải cấu hình chính được khuyến nghị cho lab. Không coi danh sách này như firewall “rule cuối cùng thắng”: đổi thứ tự không phải cách vượt một deny phù hợp.

Có một khác biệt quan trọng khi đối chiếu mã: ở tag `v3.2.0` và `v3.3.0` đã đọc, `IsSourcePermitted` dùng kết quả của phép phủ định để cập nhật biến đánh dấu nguồn đã match. Một URL không khớp mẫu bị cấm có thể khiến biến đó thành true, dù nó không khớp allow dương. Đây là kết luận từ phân tích mã, không phải báo cáo đã chạy kiểm thử trên server của bạn. [Mã AppProject v3.2.0](https://github.com/argoproj/argo-cd/blob/v3.2.0/pkg/apis/application/v1alpha1/app_project_types.go), [mã AppProject v3.3.0](https://github.com/argoproj/argo-cd/blob/v3.3.0/pkg/apis/application/v1alpha1/app_project_types.go).

Hệ quả cho việc thiết kế bài thử:

~~~text
Policy có allow platform/* và deny experimental.git

Chỉ kiểm tra:
  commerce-deploy.git được phép
  experimental.git bị cấm
→ Chưa đủ

Phải kiểm tra thêm:
  sandbox/unreviewed.git
  host hoặc group ngoài phạm vi
→ Mới phát hiện được khả năng policy mở rộng ngoài ý định
~~~

Do đó, với yêu cầu “chỉ tin cậy một tập repository xác định”, bài dùng danh sách URL dương cụ thể làm cấu hình chính. Nếu cần phủ định, hãy đối chiếu đúng release/build đang chạy, kiểm tra nguồn ngoài allow và không triển khai policy cho đến khi kết quả phù hợp ý định.

Đừng suy rằng “danh sách chỉ có deny” là một allowlist đóng. Cũng đừng sao chép công thức mô tả trong tài liệu vào một bộ kiểm thử giả lập rồi coi kết quả đó là bằng chứng runtime.

### 3.3. Danh sách rỗng khác với wildcard

~~~yaml
sourceRepos: []
~~~

thể hiện không có nguồn trong danh sách project cục bộ. Đây khác hoàn toàn với:

~~~yaml
sourceRepos:
  - '*'
~~~

Khi môi trường dùng global project hoặc cơ chế kế thừa/cấu hình tổng hợp, cần kiểm tra policy hiệu lực cùng nguồn khai báo của nó. Không đánh giá project chỉ từ một file rời rồi bỏ qua cấu hình quản trị được áp dụng thêm.

Không sửa project `default` của toàn hệ thống thành rỗng chỉ để thực hành. Lab nên có project riêng để tránh ảnh hưởng Application đang dùng project đó.

## 4. Repository nào được coi là nguồn trong các kiểu Application?

### 4.1. Git một nguồn

~~~yaml
source:
  repoURL: https://git.example.com/platform/commerce-deploy.git
  targetRevision: main
  path: environments/lab
~~~

URL repository là giá trị cần nằm trong policy. Thư mục render và nhánh vẫn cần được quản trị, nhưng không thêm `path` vào entry sourceRepos như một ACL thư mục.

### 4.2. Helm repository

~~~yaml
source:
  repoURL: https://charts.example.com/approved
  chart: commerce
  targetRevision: 1.2.3
~~~

`repoURL` lúc này là URL Helm repository, không phải URL Git. Nếu project dùng nguồn đó, cần đưa URL tương ứng vào danh sách được phép. Việc cho phép một Git repository cùng hostname không tự cho phép mọi Helm repository trên host.

Đối với Helm OCI hoặc kiểu OCI source, hình thức URL khác theo loại source và cách cấu hình. Dùng giá trị repoURL thực tế đã được xác định cho phiên bản của bạn; không tự thêm/bỏ `oci://` hoặc đổi cấu trúc URL chỉ để khớp một mẫu rộng.

### 4.3. Multiple sources và repository values

Ví dụ Application lấy chart từ một nguồn và values từ Git:

~~~yaml
spec:
  project: commerce
  sources:
    - repoURL: https://charts.example.com/approved
      chart: commerce
      targetRevision: 1.2.3
      helm:
        valueFiles:
          - $values/environments/lab/values.yaml
    - repoURL: https://git.example.com/platform/commerce-values.git
      targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
      ref: values
  destination:
    server: https://kubernetes.default.svc
    namespace: commerce-lab
~~~

Project cần xem xét cả hai URL. Repository chỉ cung cấp values vẫn có thể làm thay đổi image, replica, resource, Secret reference hoặc cấu hình bảo mật của manifest render; nó vẫn là một đầu vào tin cậy.

Tài liệu multiple sources mô tả `ref` và cách dùng repository ngoài cho values. Không có `path` trên nguồn values không làm repository đó biến mất khỏi danh sách source của Application. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Mã kiểm tra quyền duyệt qua `spec.sources`, kiểm tra từng nguồn; với một số tính năng như Source Hydrator còn có nguồn dry/sync riêng. Vì vậy inventory cần phản ánh các nguồn thật của kiểu Application đang dùng. [Mã ValidatePermissions](https://github.com/argoproj/argo-cd/blob/master/util/argo/argo.go).

### 4.4. AppProject không tự trở thành sandbox cho mọi dependency

Repository chính có thể chứa:

- Helm chart dependency.
- Kustomize remote base hoặc component.
- Config Management Plugin tải thêm đầu vào.
- Script/công cụ render có hành vi riêng.

Allowlist repository không phải bằng chứng rằng mọi truy cập mạng gián tiếp đều bị giới hạn cùng cách. Tài liệu bảo mật Argo CD nêu rõ remote base và chart dependency là những đường cần đánh giá thêm; quyền ghi vào nguồn được tin cậy có thể ảnh hưởng đầu vào render và tài nguyên triển khai. [Argo CD Security: Git, Helm và dependency](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#git--helm-repositories).

Cần xác định dependency được pin/đưa vào nguồn ra sao, công cụ nào được bật và network/credential của môi trường render. Không suy rằng Kustomize truy cập được mọi private repository Argo CD đã đăng ký: private remote base còn có quy tắc credential riêng. [Kustomize Private Remote Bases](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#private-remote-bases).

`sourceRepos` cũng không là allowlist image registry. Một manifest hợp lệ từ repository được duyệt vẫn có thể tham chiếu image ngoài tổ chức nếu không có kiểm soát khác.

## 5. Xác định “nguồn được tin cậy” bằng quyền thay đổi nội dung

URL chỉ là tên của miền tin cậy. Trước khi đưa một nguồn vào project, cần trả lời:

| Câu hỏi | Lý do |
| --- | --- |
| Ai có quyền ghi, merge hoặc quản trị repository? | Những người đó có khả năng thay desired state |
| Nhánh/ref nào Application dùng và ai thay được nó? | HEAD/branch/tag có vòng đời khác commit SHA |
| Có review và bảo vệ nhánh phù hợp không? | Phân biệt người đề xuất với người đưa thay đổi vào nguồn triển khai |
| Repository có tải dependency ngoài không? | Nội dung render có thể phụ thuộc nguồn khác |
| Có hook hoặc plugin không? | Đầu vào có thể dẫn đến hành vi ngoài manifest đơn giản |
| URL/repository có thể bị chuyển, đổi chủ hoặc thay nội dung không? | Policy theo URL không tự đánh giá thay đổi tổ chức |
| Ai được sửa AppProject và spec.project? | Ngăn tự chuyển sang project rộng hơn |
| Có bằng chứng kiểm tra nguồn/chữ ký cần thiết không? | Allowlist URL không tự xác thực mọi commit/artifact |

Đây là các câu hỏi phục vụ thiết kế nguồn triển khai, không phải quy tắc rằng mọi repository phải có cùng một mô hình tổ chức.

Pin commit SHA giúp chọn đầu vào ổn định cho một lần triển khai. Nó không tự chứng minh commit đã được review hoặc ký hợp lệ. Nếu tổ chức cần kiểm tra chữ ký/source integrity, đó là lớp cấu hình và xác minh riêng.

### 5.1. Quyền sửa project là quyền thay ranh giới tin cậy

Nếu một người có thể tự thêm `'*'` vào project hoặc chuyển Application sang project rộng hơn, danh sách nguồn hẹp không đạt mục tiêu ban đầu.

Phân chia hợp lý thường gồm:

- Người/công cụ quản trị policy AppProject.
- Người cập nhật nội dung nguồn đã được phép.
- Tài khoản sync chỉ có quyền cần cho phạm vi ứng dụng.
- Nguồn Git quản lý Application/AppProject có review phù hợp.

AppProject không thay thế Argo CD RBAC hay Kubernetes RBAC. Project xác định một phần giới hạn ứng dụng; credential và quyền API còn quyết định hành động thực hiện được.

### 5.2. Project-scoped repository vẫn cần policy rõ

Gắn repository credential với một project là cách quản lý phạm vi sử dụng repository được đăng ký. Nó không có nghĩa sourceRepos đã được thiết kế đúng và mọi nội dung repository đó đều tự đáng tin.

Ngược lại, một URL trong sourceRepos không tạo credential hoặc tự cấp quyền đọc Git. Cần kiểm tra cả project scope của repository credential và policy nguồn khi chẩn đoán.

## 6. Thực hành: allowlist cụ thể và từ chối nguồn ngoài

### 6.1. Điều kiện và phạm vi lab

Lab dùng:

| Thành phần | Giá trị minh họa |
| --- | --- |
| Kubernetes context | `lab-k8s` |
| Argo CD context | `lab-cd` |
| Namespace control plane | `argocd` |
| Namespace đích | `source-policy-lab` |
| AppProject | `source-policy-lab` |
| Repository A | Nguồn đã duyệt |
| Repository B | Nguồn ngoài allowlist, vẫn truy cập được để phân biệt lỗi policy |
| Resource thử | ConfigMap, không có hook hoặc dữ liệu thật |

Cần hai repository lab do bạn kiểm soát. Đừng dùng repository có nội dung không biết trước để kiểm tra policy. Tài khoản thiết lập có quyền quản lý project/Application lab; credential triển khai có quyền ConfigMap tại namespace lab.

Tạo Namespace `source-policy-lab` một lần ngoài đường dẫn manifest workload. Các Application lab không dùng auto-sync hoặc Force/Replace.

### 6.2. Chuẩn bị hai nguồn có nội dung đơn giản

Repository A, tại `manifests/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: approved-source-marker
  namespace: source-policy-lab
data:
  source: approved-repository-a
~~~

Repository B, tại `manifests/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rejected-source-marker
  namespace: source-policy-lab
data:
  source: repository-b-outside-allowlist
~~~

Commit/push từng repository và ghi SHA riêng. Hai marker khác tên để tránh dùng cùng object làm kết quả cho hai phép thử.

Xác nhận repository B thực sự tồn tại, URL đúng và có thể truy cập trong điều kiện lab. Không dùng một URL không tồn tại làm phép thử duy nhất; lỗi mạng hoặc not found không chứng minh policy hoạt động.

### 6.3. Khai báo project chỉ cho A

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: source-policy-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/approved-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: source-policy-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Thay URL A bằng URL thật. Lưu thành `source-policy-project.yaml` ở nguồn quản trị riêng và apply:

~~~powershell
kubectl --context lab-k8s apply -f source-policy-project.yaml
if ($LASTEXITCODE -ne 0) { throw 'Không áp dụng được project lab' }

argocd proj get source-policy-lab --argocd-context lab-cd -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được project từ Argo CD' }
~~~

Đọc lại live policy. Nếu project bị GitOps quản lý, đảm bảo thay đổi ở đúng nguồn sở hữu; patch live có thể bị hoàn nguyên.

### 6.4. Tạo Application dùng nguồn A

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-allowed
  namespace: argocd
spec:
  project: source-policy-lab
  source:
    repoURL: https://git.example.com/platform/approved-lab.git
    targetRevision: REPLACE_WITH_A_FULL_COMMIT_SHA
    path: manifests
  destination:
    server: https://kubernetes.default.svc
    namespace: source-policy-lab
~~~

Thay URL/SHA; apply file Application, refresh rồi sync:

~~~powershell
argocd app get source-allowed --argocd-context lab-cd --refresh
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application A' }

argocd app sync source-allowed --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Nguồn A chưa sync thành công; kiểm tra lỗi cụ thể' }

kubectl --context lab-k8s -n source-policy-lab get configmap approved-source-marker -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Chưa có marker của nguồn A' }
~~~

Kết quả cần là manifest từ A được áp dụng vào đúng namespace. Nếu lỗi là destination hoặc resource kind, sửa cấu hình lab đúng phạm vi; không thêm wildcard nguồn để chữa lỗi không liên quan.

### 6.5. Tạo Application thử nguồn B qua Kubernetes API

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: source-rejected
  namespace: argocd
spec:
  project: source-policy-lab
  source:
    repoURL: https://git.example.com/sandbox/unapproved-lab.git
    targetRevision: REPLACE_WITH_B_FULL_COMMIT_SHA
    path: manifests
  destination:
    server: https://kubernetes.default.svc
    namespace: source-policy-lab
~~~

Không thêm URL B vào sourceRepos. Với lab này, apply CR qua `kubectl` để quan sát controller đánh giá:

~~~powershell
kubectl --context lab-k8s apply -f source-rejected-application.yaml
if ($LASTEXITCODE -ne 0) { throw 'Kubernetes không nhận CR; cần đọc lỗi trước' }

argocd app get source-rejected --argocd-context lab-cd --refresh
~~~

Kubernetes nhận một Application CR đúng schema không có nghĩa Argo CD cho phép triển khai nguồn đó. Nếu tạo qua Argo CD API/CLI, yêu cầu cũng có thể bị từ chối ngay trong validation trước khi CR được tạo. Hai đường vào có thời điểm phản hồi khác nhau.

Đọc điều kiện:

~~~powershell
$rawRejected = kubectl --context lab-k8s -n argocd get application source-rejected -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application thử nguồn B' }

$rejectedApp = $rawRejected | ConvertFrom-Json
$rejectedApp.status.conditions | Format-Table type, message -Wrap
~~~

Sau khi controller đã reconcile, cần thấy lý do liên quan repository không được phép trong project, thường là `InvalidSpecError` với URL/project tương ứng. Nếu chưa có, tiếp tục quan sát; đừng coi một status chưa được cập nhật là đã pass phép thử.

### 6.6. Thử sync bị chặn và kiểm tra marker không được tạo

Trước thử, xác nhận marker B chưa tồn tại trong namespace mới. Sau đó:

~~~powershell
$syncOutput = argocd app sync source-rejected --argocd-context lab-cd --prune=false --dry-run=false 2>&1
$syncExitCode = $LASTEXITCODE
$syncOutput

if ($syncExitCode -eq 0) {
    throw 'Sync nguồn B không bị chặn như dự kiến; dừng và kiểm tra policy hiệu lực'
}
~~~

Một exit code khác 0 chưa đủ. Cần đối chiếu điều kiện và output cho thấy nguyên nhân là source repository không được phép, thay vì mất kết nối server, thiếu quyền tài khoản hoặc sai SHA.

~~~powershell
$markerB = kubectl --context lab-k8s -n source-policy-lab get configmap rejected-source-marker --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Không kiểm tra được marker B' }
if ($markerB) { throw 'Marker B tồn tại ngoài dự kiến; cần xác định nguồn tạo' }
~~~

Tập bằng chứng đạt yêu cầu gồm:

- A thuộc đúng project và sync được.
- B thuộc cùng project nhưng có điều kiện từ chối đúng source.
- Thử sync B không triển khai được.
- Marker A tồn tại, marker B không tồn tại.
- Live sourceRepos không có `'*'` hoặc nguồn B ngoài ý định.

Không chỉ dùng việc marker B vắng mặt: Application chưa sync bao giờ cũng có thể chưa có marker dù policy đang mở.

### 6.7. Thử thêm URL ngoài phạm vi và nhiều nguồn

Lập bảng kiểm trên đúng release:

| Trường hợp | Kết quả mong muốn với allowlist A |
| --- | --- |
| A, SHA/path hợp lệ | Được phép ở chiều source |
| B cùng host, group khác | Bị từ chối |
| Repository tên gần giống A | Bị từ chối |
| Host khác | Bị từ chối |
| A với path không tồn tại | Qua kiểm tra source nhưng lỗi render/path, không phải lỗi allowlist |
| Multiple sources gồm A và B | B làm Application không hợp lệ ở chiều source |
| Repository values B, không có path | Vẫn phải bị từ chối nếu không được phép |
| URL SSH thay cho HTTPS | Kiểm tra theo normalization và policy thực tế, không tự cho là cùng quyền |

Nếu đang đánh giá policy có phủ định, hãy thêm một repository ngoài allow dương nhưng cũng không thuộc mẫu deny. Đây là ca bắt buộc để phát hiện phạm vi mở ngoài ý định đã phân tích ở phần 3.

Mọi repository dùng trong test đều cần nội dung lab kiểm soát được. Không sync một nguồn bất kỳ từ internet để kiểm tra pattern.

## 7. Inventory các nguồn trước khi siết project đang sử dụng

Không thay `sourceRepos: ['*']` bằng một danh sách ngắn trên production rồi mới tìm Application nào bị ảnh hưởng.

### 7.1. Đọc Application và tất cả repoURL

Ví dụ PowerShell đọc metadata cần thiết:

~~~powershell
$rawApplications = kubectl --context lab-k8s -n argocd get applications.argoproj.io -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được danh sách Application' }

$applications = $rawApplications | ConvertFrom-Json
$sourceInventory = @(
    foreach ($application in $applications.items) {
        if ($application.spec.project -ne 'commerce') { continue }

        if ($application.spec.sources) {
            $position = 0
            foreach ($source in $application.spec.sources) {
                $position++
                [PSCustomObject]@{
                    Application = $application.metadata.name
                    Namespace = $application.metadata.namespace
                    SourcePosition = $position
                    RepoURL = $source.repoURL
                    Revision = $source.targetRevision
                    Path = $source.path
                    Chart = $source.chart
                    Ref = $source.ref
                }
            }
        } elseif ($application.spec.source) {
            $source = $application.spec.source
            [PSCustomObject]@{
                Application = $application.metadata.name
                Namespace = $application.metadata.namespace
                SourcePosition = 1
                RepoURL = $source.repoURL
                Revision = $source.targetRevision
                Path = $source.path
                Chart = $source.chart
                Ref = $source.ref
            }
        }
    }
)
$sourceInventory | Sort-Object Application, SourcePosition | Format-Table -AutoSize
~~~

Đây là ví dụ cho Application nguồn thông thường trong namespace `argocd`. Nếu môi trường cho phép Application ở namespace khác, dùng phạm vi namespace được cấu hình và quyền đọc tương ứng. Nếu dùng Source Hydrator hoặc tính năng nguồn khác, bổ sung inventory cho các field đó.

Không bỏ qua ApplicationSet template hoặc pipeline chưa tạo Application ở thời điểm chụp. Inventory live là ảnh tại một thời điểm; nguồn sinh Application có thể tạo URL khác sau đó.

### 7.2. Triển khai policy theo tập đã biết

Một trình tự phù hợp:

1. Kiểm kê URL thực tế, credential scope và nguồn tạo Application.
2. Xác định chủ sở hữu và mức tin cậy của từng repository.
3. Chọn URL chuẩn và danh sách nguồn cụ thể.
4. Tách Application cần nguồn khác sang project phù hợp nếu thiết kế yêu cầu.
5. Thử trên project lab/canary cùng phiên bản và cơ chế kế thừa.
6. Chạy ca allow, deny và URL ngoài phạm vi.
7. Cập nhật policy ở nguồn khai báo và đọc lại live.
8. Refresh Application bị tác động, kiểm tra condition và revision.
9. Theo dõi việc tạo Application mới từ generator/pipeline.

Siết sourceRepos không tự có nghĩa workload đã triển khai sẽ bị xóa. Nó cũng không chứng minh mọi operation đang chạy đã bị hủy hoặc mọi cache cũ đã bị loại bỏ ngay lập tức. Với thay đổi đang ảnh hưởng môi trường, cần đánh giá operation và các đường thực thi liên quan ở phiên bản hiện tại.

Nếu policy làm gián đoạn nguồn hợp lệ, khôi phục tập URL đã được xác minh hoặc sửa nguồn cấu hình đúng, thay vì đặt `'*'` như cách chữa mặc định.

## 8. Chẩn đoán lỗi theo lớp

| Biểu hiện | Lớp cần kiểm tra | Cách phân biệt |
| --- | --- | --- |
| Repository not permitted in project | sourceRepos/project hiệu lực | Đọc spec.project, URL thực tế, policy/kế thừa |
| Authentication failed | Credential Git/Helm/OCI | Kiểm tra repository credential, không mở wildcard |
| TLS hoặc unknown host key | Trust của kết nối | Cấu hình CA/SSH host key đúng, không suy là lỗi source policy |
| Revision/path/chart không tìm thấy | Nội dung/định danh nguồn | Source có thể đã được phép nhưng render thất bại |
| Destination not permitted | Project destination | sourceRepos không sửa được lỗi này |
| Resource kind not permitted | Project resource policy | Giữ source allowlist, bổ sung đúng loại nếu được thiết kế |
| Một nguồn chart được phép nhưng values bị chặn | Multiple sources | Kiểm tra từng repoURL và ref |
| Pattern trông hẹp nhưng repo lạ dùng được | Glob/negation/policy hiệu lực | Test URL ngoài allow, kiểm tra release và source code |
| Repo đã add thành công nhưng app bị chặn | Kết nối khác quyền sử dụng | Kiểm tra sourceRepos và project scope của credential |
| Policy live khác Git | Nguồn sở hữu/automation | Sửa đúng AppProject manifest/Helm/Kustomize quản lý nó |

Không coi `Unknown`, `OutOfSync` hoặc exit code tổng quát là chẩn đoán cuối cùng. Đọc condition/message và nối nó đến URL/project cụ thể.

Nếu Application vẫn dùng `default`, kiểm thử sourceRepos của project `commerce` không nói gì về Application đó. Xác minh liên kết trước khi phân tích pattern.

## 9. Các lỗi thiết kế thường gặp

**Giữ `'*'` rồi thêm vài URL cụ thể.**

Các URL mới không thu hẹp entry mở mọi nguồn. Phải đánh giá toàn bộ danh sách.

**Dùng tổ chức Git làm ranh giới nhưng không quản trị ai được tạo repository.**

Wildcard organization có thể trao quyền triển khai gián tiếp cho nhiều người hơn dự kiến.

**Đặt path hoặc branch vào entry sourceRepos.**

Field này kiểm tra repository, không biểu đạt ACL đường dẫn/ref theo cách đó.

**Chỉ cho phép chart, quên repository values.**

Values là đầu vào có ảnh hưởng đến manifest. Multiple sources phải được kiểm kê đầy đủ.

**Mở sourceRepos để chữa lỗi credential.**

Cho phép nguồn không cung cấp credential. Hai lớp cần kiểm tra riêng.

**Giả định deny có cùng nghĩa ở mọi build.**

Tài liệu và implementation cần được đối chiếu; kiểm thử URL ngoài allow mới cho bằng chứng phạm vi thật.

**Cho phép repo đáng tin nhưng không xem dependency/plugin.**

Đầu vào render có thể đi qua các nguồn khác. Policy repo không tự thay thế kiểm soát tool và môi trường render.

**Cho người triển khai tự sửa project sang wildcard.**

Khả năng sửa policy hoặc chuyển project có thể làm mất ranh giới nguồn ban đầu.

## 10. Tự kiểm tra và tiêu chí hoàn thành

**Argo CD đã đọc được repository B, project có tự cho phép dùng B không?**

Không. Credential/kết nối và quyền sử dụng nguồn trong project là hai lớp.

**Cho phép một repository có nghĩa chỉ branch main được dùng?**

Không. sourceRepos không giới hạn branch hoặc path. Cần quản trị Application spec và quy trình Git tương ứng.

**Một Application lấy chart từ A và values từ B cần kiểm tra nguồn nào?**

Cả hai URL. B không có path vẫn là nguồn được khai báo và ảnh hưởng manifest.

**Policy có wildcard và deny, test repo được phép và repo cấm đều đúng. Đã đủ chưa?**

Chưa. Phải thử nguồn ngoài allow dương nhưng không khớp deny, cùng các biến thể URL liên quan, trên đúng release đang chạy.

**Một repository trong allowlist có bảo đảm mọi image và dependency đều được duyệt không?**

Không. Repository được phép là một miền tin cậy đầu vào; image, remote dependency, plugin và tính toàn vẹn nguồn cần lớp kiểm soát phù hợp.

**Có thể khóa default project trên hệ thống đang dùng để thử bài không?**

Không nên thực hành trên project dùng chung. Tạo project lab riêng và chỉ tác động Application lab.

Bạn hoàn thành bài khi có đủ các kết quả sau:

- AppProject có danh sách URL nguồn phù hợp và không có wildcard ngoài ý định.
- Application tham chiếu đúng project.
- Bạn phân biệt được source permission, repository credential và quyền sync.
- Lab cho phép A, chặn B với đúng lý do policy và không tạo marker B.
- Các nguồn values/chart cùng dependency được kiểm kê theo phạm vi cần thiết.
- Policy pattern được kiểm chứng cả trường hợp ngoài phạm vi.
- Người có quyền sửa AppProject/Application và nguồn Git đã được xác định.
- Thay đổi policy được lưu ở đúng nguồn khai báo và đọc lại live.

Một ranh giới nguồn có giá trị khi danh sách tin cậy khớp đúng đầu vào thực tế và các trường hợp ngoài ý định đã được kiểm chứng. AppProject cung cấp cơ chế kiểm soát repository; quyền thay đổi nội dung, revision, dependency và policy quyết định cơ chế đó bảo vệ được phạm vi nào trong vận hành GitOps.
