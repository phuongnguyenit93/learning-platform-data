# Tách quyền ghi repository cấu hình khỏi quyền quản trị cluster

Một job CI cần đề xuất image hoặc cấu hình mới không nhất thiết phải có kubeconfig, token quản trị Argo CD hay quyền `cluster-admin`. Với GitOps, job có thể tạo pull request vào repository cấu hình; sau khi thay đổi được chấp nhận, Argo CD dùng danh tính riêng để đối soát cluster.

Tách quyền theo cách này giúp phân định ai đề xuất, ai chấp nhận và ai thực thi. Tuy nhiên, quyền ghi vào nguồn mà Argo CD tin cậy vẫn có ảnh hưởng gián tiếp tới cluster. Bài này xây dựng ranh giới giữa Git, API Argo CD và API Kubernetes, rồi thực hành một luồng CI chỉ làm việc với Git trong khi việc triển khai do Argo CD đảm nhiệm.

## 1. Ba miền quyền khác nhau

| Miền | Quyền ví dụ | Tác động |
| --- | --- | --- |
| Git server | Đọc repository, push branch, tạo PR, merge branch chính | Thay đổi nội dung nguồn hoặc đề xuất thay đổi |
| Argo CD API | Get Application, sync, update source/destination, quản lý project/cluster | Điều khiển hoạt động và phạm vi quản lý của Argo CD |
| Kubernetes API | Get/create/update tài nguyên, quản lý RBAC/CRD/Namespace | Trực tiếp đọc hoặc thay đổi cluster theo RBAC |

Credential ở một miền không tự dùng được ở hai miền còn lại. Git token không phải Kubernetes token; token project role Argo CD không phải kubeconfig. Nhưng chúng có thể nằm trong cùng một job nếu thiết kế cấp quyền quá rộng.

Một job chỉ tạo PR nên được cấp đúng quyền phục vụ Git. Chỉ bổ sung quyền gọi API Argo CD nếu có nhu cầu riêng như lấy trạng thái live hoặc thực hiện một bước sync đã được thiết kế. Quyền quản trị cluster cần thuộc luồng quản trị nền tảng, không đi kèm mặc định với job build/phát hành.

## 2. Mô hình phân công danh tính

```mermaid
flowchart LR
    C[CI: danh tính đề xuất Git] --> P[Branch và pull request cấu hình]
    P --> R[Review và merge được phép]
    R --> G[Branch cấu hình chính thức]
    G --> A[Argo CD: quyền đọc nguồn]
    A --> K[Controller: danh tính Kubernetes riêng]
    K --> W[Tài nguyên tại destination được phép]
    O[Quản trị nền tảng] --> S[Project Application credential cluster]
    S --> A
```

Một ma trận tham khảo:

| Danh tính | Quyền cần có | Quyền không nên cấp nếu không có nhu cầu |
| --- | --- | --- |
| CI kiểm thử PR không tin cậy | Đọc source và chạy kiểm thử trong môi trường phù hợp | Ghi config chính thức, publish artifact chính thức, deploy |
| CI build được tin cậy | Đọc source, công bố đúng artifact theo registry policy | Quản trị cluster, sửa AppProject |
| Bot đề xuất config | Đọc config, push branch đề xuất, tạo/cập nhật PR | Bypass review/merge, sửa repository control |
| Reviewer/release owner | Chấp nhận thay đổi theo môi trường | Quyền quản trị mọi cluster chỉ để review |
| Argo CD đọc Git | Đọc các nguồn cần render | Ghi repository nếu kiến trúc không yêu cầu |
| Controller đối soát cluster | Quyền Kubernetes theo phạm vi triển khai đã duyệt | Tự động có cluster-admin cho mọi môi trường |
| CI quan sát nếu cần | Get đúng Application qua API Argo CD | Update app, override manifest, sửa project/credential |

Với automated sync, CI có thể hoàn thành phần của mình bằng commit/PR; không cần gọi Argo CD API để triển khai. Xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 3. Quyền ghi Git vẫn là một phần của quyền triển khai

Nếu một người có thể ghi thẳng vào branch mà Application auto-sync đang theo dõi, họ có thể làm desired state thay đổi mà không bấm nút sync. Vì thế “không có kubeconfig” chưa có nghĩa là “không thể ảnh hưởng cluster”.

Tài liệu Argo CD nêu rõ việc chiếm quyền ghi repository được tin cậy có thể dẫn tới thay đổi image hoặc loại bỏ resource để pruning. Xem [Security: Unauthorized Deployments](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#unauthorized-deployments).

Cần bảo vệ cả chuỗi:

1. Job nào được nhận Git write credential?
2. Credential ghi được repository/branch nào, có bypass policy không?
3. Thay đổi nào cần review trước khi vào nguồn chính thức?
4. Application theo nguồn/path/revision nào?
5. Project và Kubernetes RBAC cho phép thay đổi tài nguyên nào?
6. Job/controller có credential hoặc quyền ngầm nào khác không?

Một PR chỉ sửa image có phạm vi khác với PR có thể sửa Application, AppProject hoặc cluster registration. Tách nguồn workload và nguồn control là một cách thể hiện ranh giới này. Nếu dùng chung repository, phải có chính sách thực thi tương đương; tên thư mục không tự tạo ACL.

## 4. Thiết kế credential Git cho CI

### 4.1. Phạm vi repository và mục đích

Bot đề xuất nên chỉ truy cập repository cần cập nhật, dùng danh tính dịch vụ có chủ sở hữu và vòng đời rõ ràng. Cấp quyền tạo branch/PR theo nền tảng Git, còn quyền merge hoặc bypass do chính sách môi trường quyết định.

Trên GitHub, installation access token của GitHub App chịu giới hạn theo repository và permission được cấp cho installation. Đây là một lựa chọn cho automation có phạm vi rõ; xem [Authenticating as a GitHub App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation).

Không mặc định dùng token cá nhân của quản trị viên tổ chức cho cả clone, push, merge và deploy. Với nhà cung cấp khác, chọn cơ chế danh tính automation có phạm vi tương ứng đã được kiểm tra.

### 4.2. Read credential của Argo CD khác write credential của bot

Argo CD thường chỉ cần đọc repository để render manifest. Bot cần quyền ghi đề xuất. Dùng credential khác nhau để có thể thu hồi/đổi một bên mà không mặc nhiên trao quyền ghi nguồn cho thành phần chỉ cần đọc.

SSH deploy key có thể gắn với repository cụ thể, nhưng write access không phải một quyền hẹp theo path. GitHub mô tả các đặc tính và giới hạn của deploy key tại [Managing deploy keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys). Đánh giá permission thực tế của phương án được chọn, không suy từ tên “deploy key” rằng nó chỉ được đổi một file image.

### 4.3. Branch protection và review

Một bot được push branch chưa chắc phải được ghi thẳng vào `main`. Cấu hình required checks/reviews và kiểm soát bypass theo hệ thống Git. Trên GitHub, branch protection hỗ trợ các yêu cầu trước merge; xem [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Nếu muốn giới hạn bot chỉ đổi một số trường, cần kiểm tra diff/manifest và cơ chế review/policy tương ứng. Token repository write phổ biến không đồng nghĩa ACL chỉ cho một YAML path. Đừng mô tả một giới hạn không được thực thi như một bảo đảm quyền.

## 5. AppProject và RBAC cluster bổ sung cho quyền Git

AppProject có thể giới hạn repository nguồn, destination và kind. Với workload chỉ quản lý namespaced resource, không cần mở quyền vào namespace cài Argo CD hoặc tất cả cluster-scoped resource. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Tuy nhiên, AppProject không thay thế Kubernetes RBAC, admission hoặc thiết kế namespace. Đặc biệt, quyền tạo Pod/workload có thể gián tiếp cho phép dùng Secret, volume hoặc ServiceAccount trong namespace đó. Không được kết luận “không có quyền get Secret nên workload không thể tiếp cận secret”. Xem [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#workload-creation).

Một project chỉ cho Deployment trong namespace có ServiceAccount rất mạnh vẫn cần được đánh giá cẩn thận. Tách namespace/credential nhạy cảm, giới hạn service account và chính sách workload theo yêu cầu thực tế.

Trong lab dưới đây, project chỉ cho ConfigMap để quan sát luồng quyền mà không tạo Pod hay gắn credential ứng dụng. Điều này minh họa ranh giới, không phải một mẫu đủ quyền cho mọi ứng dụng production.

## 6. Kiểm tra quyền ngầm của runner

Không khai báo `KUBECONFIG` trong pipeline chưa đủ để chứng minh job không có quyền cluster. Runner có thể thừa hưởng:

- Kubeconfig trong home của tài khoản chạy runner.
- Token ServiceAccount được mount khi runner/job chạy trong Kubernetes.
- Cloud identity có quyền lấy credential hoặc truy cập cluster.
- Credential tồn dư từ job trước trên runner dùng lại.
- Socket/container runtime hoặc quyền host có thể tiếp cận vùng lưu credential.
- Token Argo CD/Git/registry từ biến môi trường hoặc file mà job không thực sự cần.

Không dump toàn bộ environment, home hoặc Secret vào log để kiểm kê. Dùng cấu hình runner, danh sách secret được cấp, identity binding và kiểm tra sự hiện diện cần thiết mà không in giá trị.

Nếu Pod runner không cần Kubernetes API, có thể tắt tự mount token bằng `automountServiceAccountToken: false`, đồng thời không cấp binding không cần thiết. Đây không phải bảo đảm rằng không còn credential khác; xem [Configure Service Accounts](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#opt-out-of-api-credential-automounting).

Job kiểm thử mã PR không tin cậy cần được tách khỏi job nhận write credential. Một bước “render manifest” vẫn có thể thực thi công cụ/plugin hoặc đọc nội dung do tác giả PR kiểm soát, nên quyền của môi trường chạy kiểm tra cũng cần giới hạn.

## 7. Lab: CI chỉ tạo PR, Argo CD tự triển khai

### 7.1. Hai repository, hai môi trường thực thi

Dùng hai repository lab riêng:

| Repository | Nội dung | Ai được ghi? |
| --- | --- | --- |
| `ci-boundary-workload` | Desired ConfigMap của staging lab | Bot được tạo branch/PR; merge theo review policy |
| `ci-boundary-control` | AppProject và Application | Nhóm quản trị nền tảng |

URL minh họa:

```text
https://git.example.com/team/ci-boundary-workload.git
https://git.example.com/platform/ci-boundary-control.git
```

Môi trường thực thi:

- **Phiên quản trị lab:** có Kubernetes/Argo CD context để seed và quan sát.
- **Job/phiên CI đề xuất:** chỉ có quyền Git cần thiết vào workload repo, không có Argo CD/Kubernetes credential và không thừa hưởng quyền runner khác.

Nếu chỉ chạy cả hai phần trong cùng một shell của quản trị viên rồi không gõ `kubectl` ở phần Git, bạn mới chứng minh quy trình không dùng lệnh Kubernetes, chưa chứng minh credential đã được tách. Bằng chứng quyền cần đến từ cấu hình identity/runner thực tế.

Các giá trị lab:

| Thành phần | Giá trị |
| --- | --- |
| Kubernetes context quản trị | `gitops-lab` |
| Namespace Argo CD | `argocd` |
| Argo CD CLI context quản trị | `lab-control` |
| Namespace workload | `ci-boundary-staging` |
| Project | `ci-boundary` |
| Application | `ci-boundary-staging` |

Cần Argo CD đã hoạt động, hai repository được tạo, branch review policy đã cấu hình và credential được cấp ngoài Git theo cơ chế nền tảng. Thay URL/context bằng giá trị thật, dùng namespace thử nghiệm chưa thuộc hệ thống khác.

### 7.2. Nguồn workload ban đầu

Trong repository `ci-boundary-workload`:

```text
apps/demo/staging/
└── release-record.yaml
```

`apps/demo/staging/release-record.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: release-record
  labels:
    learning.example.com/lab: ci-permission-boundary
data:
  environment: staging
  release: v1
  buildId: initial
```

Đây là hồ sơ phiên bản giả lập không chứa bí mật, không build hoặc chạy image. Commit/review/merge/push trạng thái ban đầu theo quy trình workload repo.

### 7.3. Nguồn control do quản trị sở hữu

Trong repository `ci-boundary-control`, tạo `project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: ci-boundary
  namespace: argocd
spec:
  description: Lab CI de xuat Git, Argo CD doi soat workload
  sourceRepos:
    - https://git.example.com/team/ci-boundary-workload.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: ci-boundary-staging
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Tạo `application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: ci-boundary-staging
  namespace: argocd
spec:
  project: ci-boundary
  source:
    repoURL: https://git.example.com/team/ci-boundary-workload.git
    targetRevision: main
    path: apps/demo/staging
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: ci-boundary-staging
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - FailOnSharedResource=true
```

Thay URL thật. `enabled` cần phiên bản Argo CD hỗ trợ trường này; kiểm tra CRD/cấu hình đang cài. Mẫu bật auto-sync để CI không cần gọi API deploy, không bật automated prune trong lab. Tắt automated prune không ngăn mọi cách xóa thủ công/cascade.

Argo CD được cấp credential **đọc** workload repository theo cơ chế nền tảng. CI không cần truy cập repository control và không nhận credential của controller. `https://kubernetes.default.svc` chọn cluster chứa Argo CD trong lab này.

### 7.4. Quản trị viên seed một lần

Trong phiên quản trị, xác nhận context và tên namespace rồi tạo phạm vi lab:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace ci-boundary-staging
```

Nếu đã tồn tại, kiểm tra ownership/nội dung trước khi dùng lại, không xóa để chạy lại lệnh mẫu. Sau review/commit/push control, từ checkout control repo:

```powershell
kubectl --context gitops-lab -n argocd apply -f project.yaml
kubectl --context gitops-lab -n argocd apply -f application.yaml
```

Nếu đã có hệ thống sở hữu AppProject/Application, đưa chúng vào đúng nguồn của hệ thống đó thay cho apply cạnh tranh.

Quan sát auto-sync ban đầu bằng danh tính quản trị:

```powershell
argocd app get ci-boundary-staging --refresh --argocd-context lab-control
argocd app wait ci-boundary-staging --sync --timeout 180 --argocd-context lab-control
kubectl --context gitops-lab -n ci-boundary-staging get configmap release-record -o jsonpath='{.data}'
```

Kết quả phải là `environment=staging, release=v1, buildId=initial`. Desired inventory chỉ có ConfigMap đúng namespace; nếu có lỗi nguồn/quyền, xử lý đúng lớp trước khi thử job CI.

## 8. Job CI đề xuất cấu hình mà không truy cập cluster

### 8.1. Giao kèo của job

Trước khi chạy, quản trị runner và Git xác nhận:

| Khả năng | Trạng thái cần đạt trong job đề xuất |
| --- | --- |
| Đọc workload repository | Có |
| Push branch đề xuất và tạo PR | Có, theo permission của Git server |
| Ghi thẳng/bypass branch chính | Không được cấp trong mô hình lab |
| Ghi repository control | Không |
| Argo CD API credential | Không |
| Kubernetes/cloud credential có quyền cluster | Không |
| Credential registry không phục vụ thao tác này | Không |

Không thể chứng minh các điều này chỉ bằng việc đọc một đoạn script. Cần đối chiếu permission của app/token, repository access, branch policy, danh sách secret được job nhận và cấu hình runner/identity thực tế.

Với GitHub Actions, `GITHUB_TOKEN` có permission có thể cấu hình; việc dùng một action cũng cần xét token/secret nó có thể nhận. Xem [Use GITHUB_TOKEN for authentication](https://docs.github.com/en/actions/tutorials/authenticate-with-github_token). Không giả định token mặc định của một repository có quyền ghi repository khác, hoặc nó chỉ có quyền read vì workflow không ghi rõ.

### 8.2. Thao tác trong workspace Git của job

Dùng credential đã được CI inject qua cơ chế phù hợp, không nhúng token vào remote URL hoặc echo vào log. Trong job chỉ có quyền Git:

```powershell
git clone https://git.example.com/team/ci-boundary-workload.git
git -C ci-boundary-workload switch -c propose/staging-build-1042
```

Thay URL thật. Tạo branch từ trạng thái branch đích đã xác nhận mới nhất; nếu checkout được CI chuẩn bị sẵn, dùng checkout đó thay vì clone chồng vào thư mục đã có.

Job sửa đúng `apps/demo/staging/release-record.yaml` thành:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: release-record
  labels:
    learning.example.com/lab: ci-permission-boundary
data:
  environment: staging
  release: v2
  buildId: build-1042
```

Trong pipeline thật, dùng trình xử lý YAML có hiểu cấu trúc hoặc công cụ đã được kiểm soát, chọn đúng kind/name/path và kiểm tra diff. Đầu vào build/release phải được xác thực theo giao kèo; không chèn trực tiếp chuỗi tùy ý của PR vào shell hay manifest điều khiển.

Kiểm tra rồi commit/push:

```powershell
git -C ci-boundary-workload diff --stat
git -C ci-boundary-workload diff -- apps/demo/staging/release-record.yaml
git -C ci-boundary-workload diff --name-only
git -C ci-boundary-workload add -- apps/demo/staging/release-record.yaml
git -C ci-boundary-workload commit -m "Propose staging release build 1042"
git -C ci-boundary-workload push -u origin propose/staging-build-1042
```

Tên/địa chỉ tác giả commit có thể được cấu hình cho bot theo nền tảng, nhưng chúng không phải bằng chứng xác thực. Danh tính Git server đã cấp quyền push và audit event mới cho biết credential nào thực hiện thao tác.

Job tạo hoặc cập nhật PR qua API/công cụ Git server bằng permission đã cấp. Nội dung đề xuất nên nêu môi trường, đường dẫn, giá trị trước/sau, source/build liên quan và cách xác minh. Không cần bước `kubectl apply`, không cần `argocd login` và không cần lấy cluster credential để tạo PR này.

Nếu automation chỉ tạo branch mà chưa tạo PR theo giao kèo, tác vụ đề xuất chưa hoàn thành. Trong lab có thể mở PR bằng giao diện của bot/người được cấp quyền để quan sát luồng, nhưng cần phân biệt phần nào đã tự động hóa thật.

### 8.3. Trước merge, live vẫn v1

Khi PR chưa merge vào `main`, quản trị viên quan sát bằng phiên quản trị riêng:

```powershell
argocd app get ci-boundary-staging --refresh --argocd-context lab-control
kubectl --context gitops-lab -n ci-boundary-staging get configmap release-record -o jsonpath='{.data}'
```

Kết quả phải vẫn v1/initial nếu branch chính không có thay đổi khác. Application đang theo `main`, không theo branch `propose/...`. Việc bot push branch thành công chưa đồng nghĩa nó đã được phép triển khai desired state mới.

Nếu live đã v2 trước merge, kiểm tra Application source/revision, branch policy, các operation thủ công và nguồn khác có thể sở hữu tài nguyên. Không chỉ kết luận auto-sync tự theo mọi branch của repository.

## 9. Merge được chấp nhận, Argo CD triển khai bằng danh tính riêng

Reviewer xem đúng diff, điều kiện CI và phạm vi dữ liệu rồi merge qua quy trình branch chính. Trong lab, credential bot không được bypass bước này.

Sau merge, quản trị viên xác định config commit thực tế trên `main`. SHA merge/squash có thể khác PR head, nên đối chiếu với thông tin Git server thay vì lấy một SHA feature branch rồi coi nó là commit đã triển khai.

Quan sát auto-sync:

```powershell
argocd app get ci-boundary-staging --refresh --argocd-context lab-control
argocd app wait ci-boundary-staging --sync --timeout 180 --argocd-context lab-control
kubectl --context gitops-lab -n ci-boundary-staging get configmap release-record -o jsonpath='{.data}'
```

Kết quả mong đợi là `environment=staging, release=v2, buildId=build-1042`. Đọc thêm desired/observed revision và operation để nối thay đổi với đúng config commit:

```powershell
$app = argocd app get ci-boundary-staging --refresh --argocd-context lab-control -o json | ConvertFrom-Json
[pscustomobject]@{
  Repository = $app.spec.source.repoURL
  Tracking = $app.spec.source.targetRevision
  Path = $app.spec.source.path
  Server = $app.spec.destination.server
  Namespace = $app.spec.destination.namespace
  ComparedRevision = $app.status.sync.revision
  Sync = $app.status.sync.status
  Operation = $app.status.operationState.phase
}
```

Nếu branch có nhiều commit đồng thời, kiểm tra revision quan sát chứa gì trước khi gắn kết quả với riêng PR này. Không dùng một trạng thái Synced cũ làm bằng chứng cho thay đổi mới.

Điểm cần chứng minh là job Git không gọi API Kubernetes/Argo CD để deploy; việc thực thi do controller dùng danh tính riêng sau khi desired state chính thức thay đổi. Kết luận này chỉ có giá trị khi permission/runner thực tế đã được kiểm tra ở bước trước.

## 10. Bằng chứng phân quyền nên lưu ở đâu?

Một chuỗi truy vết có thể gồm:

| Lớp | Bằng chứng phù hợp |
| --- | --- |
| CI | Job identity, phiên bản workflow, secret/permission được cấp ở mức tên/phạm vi, log thao tác đã che dữ liệu nhạy cảm |
| Git | Actor push/PR/merge, head/base/merge commit, review/checks và branch policy |
| Argo CD | Application/project/destination, revision được xử lý, operation và audit/API event phù hợp |
| Kubernetes | Danh tính controller trong audit log nếu có, resource identity và nội dung thay đổi |
| Runtime | Dữ liệu ConfigMap lab; với workload thật là rollout/health/nghiệp vụ tương ứng |

Không cần in token, private key, kubeconfig hoặc toàn bộ environment để tạo bằng chứng. Tên secret được cấp không chứng minh nội dung an toàn, nhưng giúp kiểm kê mà không làm lộ credential.

Một commit có tác giả `ci-bot` không tự chứng minh bot chỉ có quyền Git. Một log không có lệnh kubectl cũng không tự chứng minh runner không có cloud role quản trị. Kết hợp lịch sử hoạt động với cấu hình quyền/identity được kiểm tra.

## 11. Nếu CI chỉ cần quan sát Argo CD

Luồng Git-only ở trên không cần token Argo CD. Nếu có nhu cầu lấy live status trong một job riêng, có thể cấp quyền API ở phạm vi đúng app thay vì đưa kubeconfig cho CI.

### 11.1. Role get cho một Application

Trong nguồn control do quản trị sở hữu, phần role thêm vào `spec` của AppProject hiện có có thể là:

```yaml
roles:
  - name: ci-observer
    description: Chi doc trang thai Application cua lab
    policies:
      - p, proj:ci-boundary:ci-observer, applications, get, ci-boundary/ci-boundary-staging, allow
```

Đây là đoạn cấu hình để ghép đúng vào project đầy đủ đã review, không phải một AppProject rút gọn thay toàn bộ nguồn/destination/kind hiện có. Lab dùng Application ở namespace cài Argo CD; nếu dùng Applications in any namespace, định dạng object policy cần được kiểm tra tương ứng.

Project role token có quyền theo policies của role. Thay đổi policy/thu hồi token ảnh hưởng khả năng sử dụng của token; cần quản lý thời hạn và chủ sở hữu. Xem [Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

### 11.2. Kiểm tra quyền hiệu lực bằng đúng danh tính

Trong job/shell observer độc lập, nền tảng cấp `ARGOCD_SERVER` và `ARGOCD_AUTH_TOKEN` qua cơ chế secret phù hợp, cùng trust TLS cần thiết. Không echo giá trị và không dùng phiên quản trị đang đăng nhập sẵn để kiểm tra thay cho observer.

Có thể hỏi quyền mà không thực hiện mutation:

```powershell
argocd account can-i get applications ci-boundary/ci-boundary-staging
argocd account can-i sync applications ci-boundary/ci-boundary-staging
argocd account can-i update applications ci-boundary/ci-boundary-staging
argocd account can-i update projects ci-boundary
```

Với cấu hình observer đã được giới hạn đúng, kỳ vọng get được phép, còn sync/update app/update project không được phép. Sau đó có thể đọc app:

```powershell
argocd app get ci-boundary-staging -o json
```

`can-i` giúp đánh giá quyền hiệu lực mà không thử sửa/xóa tài nguyên; xem [argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Cần xét cả global/default role, OIDC group và mọi policy kế thừa. Một role được viết chỉ có get không bảo đảm danh tính thực tế không được cấp thêm sync từ nơi khác. Nếu kết quả rộng hơn dự kiến, sửa nguồn policy tạo ra quyền dư thừa rồi kiểm tra lại.

Không cần cấp observer quyền xem mọi project/cluster/repository. Đồng thời tránh đặt dữ liệu nhạy cảm plaintext vào Application values hoặc manifest rồi kỳ vọng mọi API read đều không thể thấy nó.

## 12. Nếu một job phải thực hiện sync

Có những quy trình cần một job triển khai riêng sau khi merge được phê duyệt. Có thể cấp quyền Argo CD ở phạm vi app, vẫn không đưa quyền Kubernetes quản trị vào job.

Ví dụ role cho nhu cầu này, chỉ thêm khi đã thiết kế quy trình:

```yaml
roles:
  - name: ci-sync
    description: Doc va sync dung Application lab
    policies:
      - p, proj:ci-boundary:ci-sync, applications, get, ci-boundary/ci-boundary-staging, allow
      - p, proj:ci-boundary:ci-sync, applications, sync, ci-boundary/ci-boundary-staging, allow
```

Giữ role quan sát và role sync thành các danh tính/phạm vi riêng nếu công việc khác nhau. Role sync không cần quyền sửa project, đăng ký cluster hoặc update source/destination chỉ để thực hiện operation đã cho phép.

Tuy nhiên, sync là quyền triển khai có ý nghĩa. Cần xét việc prune, loại tài nguyên mà app quản lý và khả năng chọn revision khác. Đừng diễn giải “không phải cluster-admin” thành “không thể gây tác động lớn”.

### 12.1. Cẩn thận với revision và override

Argo CD có quyền `override` để cho phép sync nội dung/revision khác theo cơ chế được hỗ trợ. Từ v3.2 có cấu hình `application.sync.requireOverridePrivilegeForRevisionSync: "true"` để yêu cầu override khi truyền revision cho sync; mặc định của cờ này là false theo tài liệu hiện tại.

Vì vậy, không cấp `override` chưa tự bảo đảm một danh tính có `sync` chỉ dùng được đầu branch đã merge trên mọi cài đặt. Nền tảng cần kiểm tra phiên bản/cờ/policy hiệu lực và thiết kế cách chọn snapshot được phép. Xem [RBAC Configuration: override action](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action).

Không cấp override rộng chỉ để pipeline vượt một lỗi permission. Với mục tiêu chỉ cho Git đã được chấp nhận quyết định triển khai, luồng không cấp API sync cho job đề xuất thường dễ kiểm soát hơn.

### 12.2. Xác thực không phải là phân quyền

Có thể dùng project role token hoặc phương án OIDC/token exchange phù hợp với hệ thống đã cấu hình. Token phải có issuer/audience/claim mapping và policy đúng; không mặc định mọi OIDC token từ CI đều được Argo CD chấp nhận hoặc có cùng quyền.

Tài liệu Argo CD mô tả các phương án headless tại [CI/CD Pipeline Authentication](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#cicd-pipeline-authentication). Chọn cơ chế có thời hạn, thu hồi và audit phù hợp; không tự thay nó bằng token admin lưu lâu dài.

`argocd --core` dùng Kubernetes credential/in-cluster identity trực tiếp thay cho luồng API auth thông thường. Đây không phải cách “bỏ token Argo CD mà vẫn giữ nguyên ranh giới” nếu nó đòi cấp kubeconfig cho job. Với mục tiêu của bài, tránh chuyển quyền mạnh từ một dạng credential sang dạng khác mà không giảm phạm vi.

## 13. Quy tắc cho pipeline và runner dùng thật

### 13.1. Tách job theo mức tin cậy

Một cấu trúc có thể là:

```text
PR không tin cậy:
  kiểm tra source/config với quyền tối thiểu, không có write/deploy credential

Build từ nguồn được tin cậy:
  kiểm thử + build + publish đúng registry phạm vi cần thiết

Đề xuất cấu hình:
  nhận artifact hợp lệ + tạo PR trong config repo được phép

Chấp nhận thay đổi:
  review/checks/merge theo chính sách môi trường

Đối soát:
  Argo CD thực thi, hoặc job sync riêng có quyền hẹp nếu cần

Quan sát:
  nhận kết quả/audit hoặc gọi get qua danh tính chỉ đọc đã giới hạn
```

Không cho workflow từ PR tùy ý sửa chính logic job rồi chạy với credential ghi production. Cần bảo vệ workflow/pipeline, reusable actions, script được thực thi và nguồn dependency của job theo mức quyền mà job nhận.

### 13.2. Vòng đời credential

Đối với mỗi credential, ghi rõ chủ sở hữu, nơi lưu, đối tượng được sử dụng, phạm vi, thời hạn, cách đổi/thu hồi và bằng chứng kiểm tra sau đổi. Xóa quyền của một người trong Git chưa chắc tự thu hồi mọi deploy key/token dịch vụ từng được tạo.

Ưu tiên cơ chế cấp credential có thời hạn theo khả năng nền tảng, nhưng vẫn giới hạn quyền. Token sống ngắn có quyền quản trị tổ chức vẫn có phạm vi lớn trong thời gian còn hiệu lực.

Không lưu secret trong Git, Docker build layer, cache job hoặc artifact log. Masking log là lớp hỗ trợ, không bảo đảm mọi hình thức biểu diễn của secret đều được che. Truyền credential bằng cơ chế của CI và tránh đặt giá trị trong tham số command line/URL khi có phương án phù hợp.

### 13.3. Tính lặp lại và phạm vi thay đổi

Bot cần xử lý no-op, PR trùng, conflict, branch tiến lên và build hoàn tất ngược thứ tự. Những vấn đề đó không nên được “sửa” bằng cấp thêm quyền force-push/bypass review.

Giữ diff có phạm vi rõ: một app/môi trường, đúng trường image hoặc dữ liệu phát hành được phép. Nếu chính sách chỉ cho một loại thay đổi, kiểm tra manifest cuối và deny thay đổi control/permission ngoài giao kèo. Bảo vệ cả chỗ thực thi policy, không để tác giả PR tự sửa kiểm tra rồi tự thông qua.

## 14. Kiểm tra ranh giới bằng hành động phù hợp

| Mục tiêu | Cách kiểm tra phù hợp | Không nên dùng làm bằng chứng duy nhất |
| --- | --- | --- |
| Bot không ghi control repo | Permission/install scope trên Git server và audit | Script hiện tại chưa có lệnh push control |
| Bot không bypass main | Branch/ruleset, quyền actor và danh sách bypass | File CODEOWNERS tồn tại |
| CI không có cluster credential | Cấu hình runner, secret mount, cloud identity và binding | Biến KUBECONFIG trống |
| Observer chỉ đọc đúng app | Policy hiệu lực và `argocd account can-i` với danh tính observer | Token đặt tên `readonly` |
| Controller không cần quyền quá rộng | Kubernetes RBAC/admission và phạm vi app/project thực tế | Chỉ có một namespace trong source manifest |
| Thay đổi được deploy đúng | Git merge commit + Argo CD revision/operation + live resource | PR merged hoặc một trạng thái Synced cũ |

Nếu cần kiểm tra Kubernetes RBAC, quản trị viên có thể dùng cơ chế `kubectl auth can-i`/review quyền với danh tính và quyền impersonation được phép, thay vì thử tạo ClusterRoleBinding để xem có bị chặn không. Không cấp impersonation rộng cho CI chỉ để nó tự kiểm tra quyền.

Không thử mutation ngoài phạm vi được cho phép để chứng minh một giới hạn. Audit cấu hình và các truy vấn quyền hiệu lực thường đủ để phát hiện quyền dư thừa mà không làm thay đổi tài nguyên.

## 15. Xử lý lỗi đúng lớp quyền

| Lỗi | Lớp cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| CI clone được nhưng push branch bị từ chối | Git permission/branch policy | Cấp đúng quyền đề xuất nếu thiếu, giữ review policy |
| Push được nhưng không tạo được PR | Git API permission/installation scope | Bổ sung đúng quyền PR theo giao kèo |
| CI cố ghi control repo bị từ chối | Ranh giới repository | Có thể đúng thiết kế; chuyển thay đổi control tới nhóm sở hữu |
| Merge rồi Argo CD không fetch được | Read credential Git của Argo CD, URL/CA/network | Sửa đường đọc, không cấp write token CI cho Argo CD để thử |
| Argo CD báo destination/kind không được phép | AppProject | Kiểm tra ý định triển khai, chỉ thay policy có review nếu cần |
| Sync bị Kubernetes Forbidden | Credential/RBAC của controller tại cluster đích | Sửa đúng quyền controller cần, không đưa cluster-admin vào CI |
| Observer đọc được nhiều app hơn dự kiến | Global/default role hoặc group mapping | Thu hẹp nguồn cấp quyền dư thừa và kiểm tra lại |
| Job sync không chọn được revision | Cờ yêu cầu override/policy/version | Kiểm tra thiết kế snapshot, không cấp override rộng theo phản xạ |
| PR chưa merge mà live đã đổi | Nguồn/revision/operation và actor có bypass | Điều tra chuỗi thực thi thay vì suy chỉ từ log bot |
| Thu hồi Git credential mà deploy vẫn tiếp tục | Argo CD có desired state/credential đọc riêng | Kiểm tra nguồn và operation; thu hồi write credential không hoàn tác mọi thay đổi trước đó |

Khi một credential bị lộ, thu hồi nó trong đúng hệ thống phát hành credential, đánh giá thay đổi Git/Argo CD/Kubernetes đã xảy ra và phục hồi qua nguồn được quản trị. Không chỉ thay tên biến secret rồi coi credential cũ không còn hiệu lực.

## 16. Hoàn thành và dọn lab

Lab đạt mục tiêu khi bot có thể tạo PR workload, live vẫn v1 trước merge và Argo CD chuyển ConfigMap sang v2 sau merge mà job đề xuất không dùng API deploy. Đồng thời phải có bằng chứng permission/runner thực tế, không chỉ quan sát script.

Bạn cần giải thích được quyền Git vẫn có ảnh hưởng gián tiếp, vì sao control repo được bảo vệ riêng, AppProject/RBAC giới hạn phần nào và khi nào mới cần một danh tính Argo CD observer/sync riêng.

Nếu dọn, kiểm tra nguồn đang sở hữu Application và ngăn vòng tạo lại qua nguồn đó. Chọn rõ giữ hay xóa ConfigMap, đọc finalizer/hành vi cascade và chỉ dọn tài nguyên lab đã xác nhận ownership. Thu hồi credential/role lab không còn dùng trong đúng hệ thống quản lý, nhưng không xóa credential/controller dùng chung. Project chỉ được bỏ sau khi không còn Application sử dụng.