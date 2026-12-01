# Quản lý ApplicationSet bằng Git và xác định người sở hữu

Một ApplicationSet có thể thay đổi cả một nhóm Application. Vì vậy, đưa YAML của set vào Git mới là bước đầu: cần biết đối tượng nào đưa YAML ấy vào cluster, ai được duyệt thay đổi, controller nào quản lý từng tầng và ai chịu trách nhiệm khi cần dừng hoặc bàn giao hệ thống.

Bài học này xây dựng một quy trình GitOps có đường đi rõ ràng từ commit đến ApplicationSet và các Application được sinh. Lab dùng hai môi trường với ConfigMap để quan sát ownership, không cần workload phức tạp. Sau bài học, bạn có thể tìm đúng nơi cần sửa, chứng minh thay đổi đã tới từng tầng và bàn giao trách nhiệm mà không vô tình tạo lại ứng dụng.

## 1. Tách bốn ý nghĩa của “người sở hữu”

Trong vận hành, cùng một từ ownership thường chỉ nhiều quan hệ khác nhau:

| Quan hệ | Câu hỏi cần trả lời | Bằng chứng phù hợp |
| --- | --- | --- |
| Trách nhiệm con người | Nhóm nào duyệt thay đổi, trực vận hành và xử lý sự cố? | Hồ sơ ownership, nhóm Git, quy tắc review, lịch trực |
| Nguồn khai báo | File, repository, revision nào quyết định cấu hình ApplicationSet? | Source của Application quản trị và manifest trong Git |
| Quản lý tài nguyên của Argo CD | Application nào đang theo dõi và sync ApplicationSet này? | Resource tree, trạng thái Application, metadata tracking theo cấu hình cài đặt |
| Quan hệ vòng đời Kubernetes | Application được sinh thuộc ApplicationSet nào? | `metadata.ownerReferences`, gồm tên và UID của set |

Một label như `governance.example.com/delivery-owner: platform-delivery` giúp truy vấn trách nhiệm. Nó không tự cấp quyền Argo CD, không thêm Git reviewer và không thay Kubernetes owner reference.

ApplicationSet controller gắn owner reference từ Application được sinh về set. Việc xóa set vì thế có thể ảnh hưởng tới Application và workload; cần xem thêm finalizer và chính sách xóa. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Với quan hệ Application quản trị → ApplicationSet, Argo CD thường dùng cơ chế resource tracking. Đừng kỳ vọng có owner reference Kubernetes từ set về Application quản trị để tìm ra nguồn Git. Cơ chế tracking có thể dùng annotation hoặc label tùy cấu hình cài đặt. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Ví dụ: nhóm platform chịu trách nhiệm template và controller; nhóm checkout chịu trách nhiệm nội dung ứng dụng. Application `fleet-owner` sync set `ownership-lab`, set sinh `owned-config-dev` và `owned-config-qa`. Đây là các vai trò bổ sung cho nhau, không phải bốn cách gọi của một đối tượng.

## 2. Thiết kế đường đi từ Git tới cluster

Một cấu trúc dễ theo dõi là:

```mermaid
flowchart TD
    Review[Người duyệt và quy tắc Git] --> Repo[Repository quản trị]
    Repo --> Parent[Application fleet-owner]
    Parent --> Set[ApplicationSet ownership-lab]
    Set --> Dev[Application owned-config-dev]
    Set --> QA[Application owned-config-qa]
    Dev --> DevCM[ConfigMap ở owner-dev]
    QA --> QACM[ConfigMap ở owner-qa]
```

Application quản trị đọc một thư mục Git chứa ApplicationSet. ApplicationSet controller đọc cấu hình set đang tồn tại trong cluster rồi sinh Application. Application controller tiếp tục xử lý source/destination của từng Application để sync workload.

Có ba sự kiện khác nhau cần xác minh:

1. Commit mới đã được merge vào revision mà Application quản trị theo dõi.
2. Application quản trị đã sync manifest ApplicationSet của commit đó.
3. Set đã reconcile các Application; mỗi Application đã triển khai revision workload mong muốn nếu có thay đổi workload.

`Synced` ở Application quản trị chỉ xác nhận trạng thái tài nguyên mà Application đó quản lý. Nó không tự chứng minh tất cả workload ở mọi Application con đã chạy đúng. Ngược lại, một Application con đang Healthy cũng không chứng minh set trong cluster trùng với Git.

Argo CD hỗ trợ khai báo Application và cấu hình bằng manifest Kubernetes. Lần bootstrap đầu tiên có thể do quản trị viên tạo Application quản trị; sau đó file được quản lý qua đường đi Git đã thống nhất. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/).

Đặt file bootstrap bên ngoài thư mục mà nó đọc để tránh vô tình làm Application quản trị chính nó trong lab. Chỉ định source path hẹp, không recurse toàn repository để gom cả project, workload và mọi set vào cùng một Application.

## 3. Xác định quyền sửa và quyền duyệt

Quyền ghi repository chứa ApplicationSet có tác động trực tiếp tới những gì controller được yêu cầu tạo. Template có thể thay project, source, destination hoặc số lượng Application. Vì thế, người sửa manifest quản trị cần được xem như người sửa cơ chế phân phối, không chỉ người sửa cấu hình của một workload.

Tài liệu ApplicationSet yêu cầu quản trị viên kiểm soát quyền sửa set và các nguồn dữ liệu của generator; đặc biệt lưu ý trường project được template hóa. Lab dùng project cố định, List generator và repository quản trị được bảo vệ để giảm các đầu vào cần kiểm tra. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Một mô hình trách nhiệm thực tế có thể gồm:

| Công việc | Nhóm chịu trách nhiệm chính | Người cần tham gia |
| --- | --- | --- |
| Template, generator, chính sách vòng đời | Nhóm platform delivery | Nhóm vận hành Argo CD, owner workload khi có tác động |
| Mã và cấu hình workload | Nhóm dịch vụ | Platform khi cần đổi destination hoặc quyền |
| Project, cluster credential, RBAC | Quản trị Argo CD | Nhóm bảo mật hoặc quản trị cluster theo tổ chức |
| Duyệt xóa môi trường, set hoặc đổi tên | Owner môi trường và platform | Người chịu trách nhiệm dữ liệu |
| Xử lý sự cố controller | Nhóm trực platform | Owner workload để đánh giá ảnh hưởng |

Bảng này là mẫu phân công, không phải cấu hình quyền. Cần ánh xạ nó thành nhóm Git, cơ chế review, Argo CD RBAC và Kubernetes RBAC đang thực thi.

Với GitHub, ví dụ `.github/CODEOWNERS`:

```text
/appsets/ownership-lab/ @example/platform-delivery
/bootstrap/ @example/platform-admins
/workloads/ownership-demo/ @example/demo-service
/docs/appset-ownership.md @example/platform-delivery
/.github/CODEOWNERS @example/platform-admins
```

Thay tổ chức và nhóm bằng giá trị thật. CODEOWNERS giúp yêu cầu review; muốn bắt buộc approval trước merge phải cấu hình cơ chế bảo vệ tương ứng trên Git host. Trên GitHub, liệt kê hai owner cùng một pattern không mặc nhiên yêu cầu cả hai nhóm cùng duyệt. Cần thiết kế rule riêng nếu tổ chức muốn nhiều bên phê duyệt. [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

Quyền API/UI Argo CD và quyền ghi trực tiếp Kubernetes là hai đường khác nhau. Rule Argo CD cho `applicationsets` không thay thế Kubernetes RBAC của tài khoản có thể `kubectl apply` set; quyền sync Application quản trị cũng là đường đưa manifest vào cluster. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

Một project cho phép tạo tài nguyên quản trị trong namespace Argo CD cần được quản lý như phạm vi đặc quyền. Giới hạn kind đầu ra giúp giảm lỗi cấu hình nhưng không biến repository chứa ApplicationSet thành khu vực an toàn để mọi người tùy ý sửa. [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

## 4. Ghi hồ sơ ownership đủ để trực vận hành sử dụng

Hồ sơ nên gắn với danh tính ổn định của set, không chỉ với tên người tạo commit đầu tiên. Ví dụ nội dung `docs/appset-ownership.md` của lab:

```yaml
identity:
  argoInstance: training-lab
  namespace: argocd
  applicationSet: ownership-lab
  managerApplication: fleet-owner
source:
  repository: https://git.example.com/platform/gitops-training.git
  revisionPolicy: protected-main
  manifestPath: appsets/ownership-lab/ownership-lab.yaml
responsibility:
  deliveryTeam: platform-delivery
  workloadTeam: demo-service
  escalation: platform-oncall
review:
  templateAndGenerator: platform-delivery
  projectAndCredentials: platform-admins
operations:
  runbook: https://docs.example.com/runbooks/ownership-lab
  emergencyChangeRecord: required
  retirementDecisionOwner: platform-delivery
```

Đây là hồ sơ mô tả do tổ chức tự định nghĩa, không phải CRD để apply. Các URL và tên nhóm chỉ là ví dụ.

Những thông tin hữu ích khác là phạm vi cluster/namespace, số Application dự kiến, danh sách phụ thuộc generator, người phê duyệt xóa và bằng chứng bàn giao gần nhất. Không ghi token, mật khẩu hoặc nội dung Secret vào hồ sơ hay annotation.

Dùng labels cho các khóa ngắn cần lọc, chẳng hạn team, môi trường, set-key. Dùng annotation cho URL hồ sơ hoặc runbook. Nếu khai báo metadata trên ApplicationSet mà muốn thấy nó trên Application con, phải khai báo tương ứng trong `spec.template.metadata`; đây là hai tầng metadata riêng.

## 5. Quy trình thay đổi qua Git

Một pull request tốt cần cho reviewer thấy tác động sinh ra, ngoài diff YAML. Với mỗi thay đổi, ghi rõ:

- Application nào được tạo, cập nhật hoặc không còn nằm trong đầu ra generator.
- Identity `namespace/name` của Application có thay đổi không.
- Project, source, destination và tự động sync/prune có thay đổi không.
- Có đầu vào bên ngoài Git manifest không: cluster labels, SCM, pull request, plugin hoặc repository generator khác.
- Cần ai sync và dùng bằng chứng nào để xác nhận hoàn tất.

Đường đi nên là sửa manifest → render/preview → review → merge → sync Application quản trị → quan sát ApplicationSet → kiểm tra Application và workload liên quan. Một bản preview thành công không chứng minh controller thực tế đã áp dụng hay credentials của workload đủ quyền.

Phân biệt ba nhóm policy:

| Vị trí | Điều khiển trực tiếp |
| --- | --- |
| `Application fleet-owner.spec.syncPolicy` | Sync manifest ApplicationSet từ Git vào cluster |
| `ApplicationSet.spec.syncPolicy` | Chính sách đối với Application được sinh và việc thêm finalizer bảo toàn workload |
| `ApplicationSet.spec.template.spec.syncPolicy` | Cấu hình sync của mỗi Application con đối với workload |

Tắt auto-sync ở `fleet-owner` không dừng một ApplicationSet đang có trong cluster. Tương tự, không cấu hình auto-sync workload không ngăn set tạo hoặc cập nhật đối tượng Application.

`applicationsSync: create-update` có thể chặn set xóa Application do đầu ra generator thay đổi. Nó không phải khóa xóa set, và cấu hình `--policy` của controller có thể ưu tiên hơn policy tại từng set nếu override chưa được cho phép. Kiểm tra policy hiệu lực trước khi dựa vào nó để bảo vệ vòng đời. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Trong lab, Application quản trị và Application con đều sync thủ công. Set vẫn reconcile bình thường; `preserveResourcesOnDeletion: true` được chọn cho tài nguyên mới của lab. Không dùng việc sửa policy xóa như một cách thay thế cho review danh sách đối tượng bị ảnh hưởng.

## 6. Lab: bootstrap một Application quản trị ApplicationSet

### 6.1. Chuẩn bị môi trường riêng

Chỉ chạy các ví dụ trong cluster lab đã xác định. Cần Argo CD và ApplicationSet controller hoạt động, CLI tương thích server, `kubectl`, Git và `jq`. Các đoạn shell dưới đây dùng Bash; PowerShell cần đổi cách gán biến, nối dòng và quote. Bài học chỉ đưa lệnh để người học thực hành.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Xác nhận Argo context trỏ đúng installation và Kubernetes context trỏ đúng management cluster. Destination `https://kubernetes.default.svc` trong lab là cluster nội bộ của installation, không phải cluster tùy ý từ context hiện tại của terminal.

Chuẩn bị repository có quyền đọc được Argo CD và cấu trúc:

```text
bootstrap/
  ownership-projects.yaml
  fleet-owner.yaml
appsets/
  ownership-lab/
    ownership-lab.yaml
workloads/
  ownership-demo/
    configmap.yaml
docs/
  appset-ownership.md
.github/
  CODEOWNERS
```

Thay mọi URL `git.example.com` bằng repository của bạn trong tất cả manifest và project. Credential đọc repository do quản trị viên cấu hình qua cơ chế quản lý Secret phù hợp; không đưa credential vào các file này.

Kiểm tra các tên `fleet-owner`, `ownership-lab`, `owned-config-dev`, `owned-config-qa` chưa được đối tượng khác sử dụng trong namespace `argocd`. Nếu đã tồn tại, dừng và xác định chủ quản trước, không ghi đè để “tiếp tục lab”. Chuẩn bị hai namespace `owner-dev`, `owner-qa` riêng; không dùng namespace có workload thật.

```bash
kubectl --context "$KUBE_CONTEXT" create namespace owner-dev
kubectl --context "$KUBE_CONTEXT" create namespace owner-qa
```

Nếu namespace đã có, xem nội dung và xác nhận nó được dành cho lab thay vì bỏ qua lỗi rồi tiếp tục.

### 6.2. Tạo project với phạm vi đầu ra cụ thể

Nội dung `bootstrap/ownership-projects.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: owner-admin
  namespace: argocd
spec:
  description: Admin-controlled ApplicationSet delivery lab
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: ApplicationSet
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: owner-workloads
  namespace: argocd
spec:
  description: ConfigMaps for ownership lab workloads
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: owner-dev
    - server: https://kubernetes.default.svc
      namespace: owner-qa
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project `owner-admin` chỉ cho Application quản trị triển khai kind ApplicationSet ở `argocd`. Quyền tạo ApplicationSet vẫn có ảnh hưởng quản trị lớn: một người sửa template có thể yêu cầu tạo Application trong project khác nếu không có kiểm soát bổ sung. Chỉ dùng project này cho repository và người duyệt quản trị đã được tin cậy.

Quản trị viên bootstrap project sau khi đã review manifest:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/ownership-projects.yaml
```

### 6.3. Khai báo workload tối thiểu

Nội dung `workloads/ownership-demo/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: ownership-demo
  labels:
    training.example.com/lab: appset-ownership
data:
  purpose: observe-management-ownership
```

Không khai báo namespace ở đây; hai Application sẽ đưa cùng manifest vào hai namespace riêng. Cùng tên ConfigMap ở hai namespace không phải cùng một đối tượng.

### 6.4. Khai báo ApplicationSet trong Git

Nội dung `appsets/ownership-lab/ownership-lab.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: ownership-lab
  namespace: argocd
  labels:
    governance.example.com/delivery-owner: platform-delivery
    governance.example.com/set-key: ownership-lab
  annotations:
    governance.example.com/owner-document: https://docs.example.com/owners/ownership-lab
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - environment: dev
            targetNamespace: owner-dev
          - environment: qa
            targetNamespace: owner-qa
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'owned-config-{{ .environment }}'
      labels:
        governance.example.com/delivery-owner: platform-delivery
        governance.example.com/workload-owner: demo-service
        governance.example.com/set-key: ownership-lab
        governance.example.com/environment: '{{ .environment }}'
      annotations:
        governance.example.com/owner-document: https://docs.example.com/owners/ownership-lab
    spec:
      project: owner-workloads
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: workloads/ownership-demo
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ .targetNamespace }}'
      syncPolicy: {}
```

Tên Application phụ thuộc môi trường ổn định, không phụ thuộc tên nhóm chịu trách nhiệm. Khi chuyển trách nhiệm cho nhóm khác, có thể đổi metadata và quyền mà giữ nguyên identity.

### 6.5. Khai báo Application quản trị

Nội dung `bootstrap/fleet-owner.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: fleet-owner
  namespace: argocd
  labels:
    governance.example.com/delivery-owner: platform-delivery
spec:
  project: owner-admin
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: appsets/ownership-lab
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Application này chưa bật auto-sync, chưa có deletion finalizer và chỉ đọc thư mục chứa một set. `FailOnSharedResource=true` hỗ trợ phát hiện tài nguyên đang được Application khác theo dõi; nó không kiểm tra toàn bộ nội dung generator hay quyền ghi Git. Không apply ApplicationSet riêng bằng `kubectl`: trong lab, nguồn đưa set vào cluster là `fleet-owner`.

### 6.6. Preview trước khi merge

Chạy từ checkout chứa thay đổi dự kiến. Kiểm tra syntax/CRD bằng công cụ đã chuẩn hóa trong tổ chức, rồi preview đầu ra ApplicationSet:

```bash
argocd appset generate appsets/ownership-lab/ownership-lab.yaml \
  -o yaml --argocd-context "$ARGO_CONTEXT"

argocd appset create appsets/ownership-lab/ownership-lab.yaml \
  --dry-run -o json --argocd-context "$ARGO_CONTEXT"
```

Lệnh `generate` dùng để xem các Application được render. `create --dry-run` preview mà không lưu set; đây không phải bước chuyển quyền quản lý sang CLI. Kiểm tra cú pháp với phiên bản CLI/server đang dùng. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [argocd appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

Đầu ra phải có đúng `owned-config-dev` và `owned-config-qa`, project `owner-workloads`, destination tương ứng `owner-dev` và `owner-qa`, không có `automated`. Kiểm tra labels/annotations ở cả set và template; không chỉ kiểm tra tên.

Với output dry-run hiện hành có `status.resources`, có thể kiểm tra số lượng và tên như sau:

```bash
if ! argocd appset create appsets/ownership-lab/ownership-lab.yaml \
  --dry-run -o json --argocd-context "$ARGO_CONTEXT" > ownership-preview.json; then
  printf '%s\n' 'STOP: preview failed; do not bootstrap'
  exit 1
fi

jq '.status.resources | map(.name) as $names |
    {total: ($names | length), names: $names,
     duplicates: ($names | group_by(.) | map(select(length > 1) | .[0]))}' \
  ownership-preview.json
```

Đây là bước xem bằng chứng, không phải một pipeline tự động đã hoàn chỉnh. Tổng phải bằng hai, danh sách đúng hai tên mong đợi và duplicates rỗng. Nếu field không có, JSON không hợp lệ, preview lỗi hoặc kết quả rỗng, dừng để kiểm tra phiên bản và dữ liệu; không diễn giải thành “không có lỗi”. Không dùng `--upsert` để vượt qua một đối tượng đang có chủ quản khác.

Lưu preview vào artifact riêng của PR nếu cần, tránh để file JSON sinh tạm nằm trong thư mục manifest ApplicationSet. Review cả diff Git và danh sách Application sinh ra. Nếu sau này dùng generator đọc nguồn động, cần ghi lại phiên bản hoặc snapshot đầu vào; commit của manifest set không tự khóa nội dung cluster labels hay repository generator khác.

### 6.7. Merge, bootstrap và sync Application quản trị

Đưa các file vào repository, review và merge trước khi tạo Application quản trị. Ghi commit trên `main` đã được duyệt; xác nhận source thực sự có thư mục `appsets/ownership-lab`.

Quản trị viên tạo Application quản trị một lần:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/fleet-owner.yaml

argocd app get fleet-owner --refresh --argocd-context "$ARGO_CONTEXT"
argocd app diff fleet-owner --argocd-context "$ARGO_CONTEXT"
```

Ở lần đầu, diff phải cho thấy tạo đúng một ApplicationSet `argocd/ownership-lab`. Không có Project hay workload bị gom vào Application này. `app diff` có thể trả mã thoát biểu thị có khác biệt; cần phân biệt diff dự kiến với lỗi kết nối/render. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Khi đã xác nhận đúng revision và diff:

```bash
argocd app sync fleet-owner --argocd-context "$ARGO_CONTEXT"
argocd app wait fleet-owner --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

argocd app get fleet-owner -o json --argocd-context "$ARGO_CONTEXT" \
  | jq '{source: .spec.source,
         comparedRevision: .status.sync.revision,
         operation: .status.operationState,
         resources: .status.resources}'
```

Đối chiếu revision của thao tác sync thành công với commit được duyệt. Branch có thể tiến lên trong khoảng review và sync; nếu có commit mới chưa được đánh giá, làm lại bước xem diff và ghi đúng revision đã áp dụng. Với môi trường cần một revision cố định, tổ chức có thể pin commit trong cấu hình quản trị và dùng quy trình cập nhật revision riêng.

Không thêm `--prune` ở bước bootstrap lab. Tùy chọn `FailOnSharedResource=true` được giải thích trong [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/); nếu nó phát hiện tài nguyên đã được Application khác quản lý, hãy tìm nguồn quản trị hiện có thay vì bỏ tùy chọn để ép sync.

### 6.8. Kiểm tra quan hệ quản lý ở từng tầng

Xem set và Application được sinh:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset ownership-lab -o yaml

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=ownership-lab \
  -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,PROJECT:.spec.project,DEST:.spec.destination.namespace'
```

Kết quả có đúng hai Application mới. Trong resource tree của `fleet-owner`, set xuất hiện là tài nguyên do nó quản lý. Tùy tracking method, metadata tracking của set phải phù hợp với Application quản trị và installation; chỉ đọc để kiểm tra, không tự sửa tracking key.

Lấy UID của set và kiểm tra owner reference trên một Application:

```bash
SET_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get applicationset ownership-lab -o jsonpath='{.metadata.uid}')
DEV_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-dev -o jsonpath='{.metadata.uid}')
QA_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-qa -o jsonpath='{.metadata.uid}')

kubectl --context "$KUBE_CONTEXT" -n argocd get application owned-config-dev -o json \
  | jq --arg uid "$SET_UID_BEFORE" \
    '{name: .metadata.name, ownerReferences: .metadata.ownerReferences,
      matchingControllerOwners:
        [(.metadata.ownerReferences // [])[] |
          select(.kind == "ApplicationSet" and .name == "ownership-lab" and
                 .uid == $uid and .controller == true)] | length}'
```

Các biến UID phải có giá trị, và `matchingControllerOwners` phải bằng một. Tên giống nhau chưa đủ: UID phân biệt lần tồn tại trước và sau khi tạo lại đối tượng. Nếu owner reference trỏ tới set khác hoặc UID cũ, dừng để điều tra; không sửa tay ownerReferences trong lab.

ApplicationSet đã tạo Application nhưng chưa triển khai ConfigMap vì Application con chưa bật auto-sync. Sync từng Application đã kiểm tra:

```bash
argocd app sync owned-config-dev --argocd-context "$ARGO_CONTEXT"
argocd app sync owned-config-qa --argocd-context "$ARGO_CONTEXT"

argocd app wait owned-config-dev --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait owned-config-qa --sync --timeout 120 \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n owner-dev get configmap ownership-demo -o yaml
kubectl --context "$KUBE_CONTEXT" -n owner-qa get configmap ownership-demo -o yaml
```

Xác nhận hai ConfigMap tồn tại đúng namespace. Labels của ApplicationSet/template không tự truyền xuống ConfigMap; workload có metadata từ manifest workload và cơ chế quản lý của Argo CD.

Lưu ba nhóm bằng chứng riêng: revision của Application quản trị, UID/conditions và đầu ra của set, revision sync của từng Application workload. Cùng theo dõi branch `main` không có nghĩa cả ba tầng luôn áp dụng cùng một commit vào cùng thời điểm.

## 7. Lab bàn giao trách nhiệm mà giữ nguyên identity

Giả sử nhóm `platform-delivery` bàn giao vận hành cho `runtime-delivery`; nhóm `demo-service` tiếp tục sở hữu nội dung workload. Đây là đổi trách nhiệm con người, không cần đổi tên set hoặc Application.

Tạo PR chỉ thay những thông tin liên quan:

1. Đổi `governance.example.com/delivery-owner` trên ApplicationSet và trong `template.metadata.labels` thành `runtime-delivery`.
2. Cập nhật hồ sơ ownership, runbook, đầu mối trực và CODEOWNERS.
3. Chuyển quyền nhóm thực tế theo quy trình của Git host, Argo CD và Kubernetes; kiểm tra bằng tài khoản đại diện.
4. Nếu metadata của `fleet-owner` cũng cần đổi, sửa file bootstrap và cập nhật qua chủ quản bootstrap đã xác định. Trong lab file này được quản trị viên bootstrap trực tiếp, không nằm trong source path của chính nó.

Không đổi `metadata.name`, namespace, generator environment, project, source, destination hay policy vòng đời trong cùng PR bàn giao này. Tách thay đổi kỹ thuật có tác động triển khai thành PR riêng để đánh giá được ảnh hưởng.

Preview lại set, so sánh trước/sau. Vẫn phải có hai tên cũ và cùng spec Application; khác biệt dự kiến nằm ở metadata trách nhiệm. Merge rồi refresh, xem diff và sync `fleet-owner` như trước. Vì đây là thay đổi template Application, set phải reconcile labels lên cả hai Application ngay cả khi workload vẫn sync thủ công.

Sau reconcile, kiểm tra danh sách:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=ownership-lab \
  -L governance.example.com/delivery-owner,governance.example.com/workload-owner
```

Đối chiếu UID để phát hiện việc tạo lại ngoài ý định:

```bash
SET_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get applicationset ownership-lab -o jsonpath='{.metadata.uid}')
DEV_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-dev -o jsonpath='{.metadata.uid}')
QA_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-qa -o jsonpath='{.metadata.uid}')

test -n "$SET_UID_BEFORE" && test "$SET_UID_BEFORE" = "$SET_UID_AFTER"
test -n "$DEV_UID_BEFORE" && test "$DEV_UID_BEFORE" = "$DEV_UID_AFTER"
test -n "$QA_UID_BEFORE" && test "$QA_UID_BEFORE" = "$QA_UID_AFTER"
```

Mỗi phép kiểm tra phải thành công. UID không đổi cùng với spec không đổi cho thấy thao tác bàn giao này giữ đối tượng hiện có. Nếu UID đổi, chưa được coi là bàn giao hoàn tất; kiểm tra thao tác delete/recreate, generator output và lịch sử sync.

Label mới là bằng chứng cấu hình metadata, không phải bằng chứng quyền đã hoạt động. Nhóm nhận phải thử đúng các hành động được giao, chẳng hạn xem trạng thái, gửi PR, được gọi review và thực hiện thao tác sync được phép. Nhóm cũ cần được thu hồi quyền không còn cần sau khi xác nhận có người tiếp nhận; giữ đầu mối liên hệ trong giai đoạn chuyển tiếp theo thỏa thuận.

Một biên bản ngắn nên ghi:

```text
ApplicationSet: training-lab / argocd / ownership-lab
Manager: argocd/fleet-owner
Git path and merged commit: ...
Outgoing delivery owner: platform-delivery
Incoming delivery owner: runtime-delivery
Workload owner: demo-service
Set/Application UIDs unchanged: ...
Git review and runtime permissions verified: ...
Runbook/on-call verified: ...
Open issues and next action owner: ...
```

## 8. Khi cần đổi repository, đường dẫn hoặc controller chủ quản

Đổi người chịu trách nhiệm khác với chuyển nguồn quản lý kỹ thuật. Chuyển repository, thay Application quản trị hoặc chuyển Application từ set này sang set khác cần kế hoạch riêng.

### 8.1. Chuyển file hoặc repository nhưng giữ cùng Application quản trị

Cách dễ theo dõi là giữ `fleet-owner` và identity `argocd/ownership-lab`, chuẩn bị nội dung tương đương ở nguồn mới rồi cập nhật source của Application quản trị qua chủ quản bootstrap. Kiểm tra credential, project sourceRepos, path, revision và output trước khi sync.

Ghi lại diff đầy đủ giữa nguồn cũ và mới. Không để một Application quản trị thứ hai đồng thời nhận cùng ApplicationSet. Nếu source mới bỏ sót manifest, việc bật prune có thể biến một thay đổi đường dẫn thành yêu cầu xóa set. Trong thời gian chuyển, đặt điểm kiểm soát sync và danh sách tài nguyên dự kiến rõ ràng; không dựa vào tên file giống nhau để suy luận nội dung giống nhau.

Sau chuyển, kiểm tra tracking vẫn trỏ về Application quản trị đã chọn, set và Application con giữ UID theo kế hoạch, không có nguồn cũ tiếp tục tái tạo hoặc sửa đối tượng. Lưu commit, cấu hình bootstrap mới và thời điểm kết thúc quyền ghi ở nguồn cũ.

### 8.2. Chuyển sang Application quản trị hoặc ApplicationSet khác

Đây là bàn giao controller, có khả năng thay quan hệ tracking hoặc owner reference. Cần inventory từng đối tượng, xác định cơ chế ngừng ghi ở chủ cũ, điều kiện nhận quản lý của chủ mới, ảnh hưởng finalizer và phương án quay lại.

Không có quy trình chung an toàn bằng cách “apply cùng YAML dưới tên set mới”. Set mới có UID khác; Application cũ có owner reference về set cũ. Hai bộ khai báo cùng tên Application có thể tạo xung đột, và hai Application khác tên vẫn có thể cùng quản lý một workload.

Không chép thủ công tracking annotation, xóa owner reference hoặc gỡ finalizer để vượt kiểm tra ownership. Các thao tác đó thay bằng chứng/vòng đời nhưng không tự đồng bộ Git, quyền truy cập và hành vi controller. Thiết kế migration riêng theo phiên bản và inventory thực tế, thử trong lab, rồi thực hiện theo runbook đã duyệt.

## 9. Xử lý drift và thay đổi khẩn cấp

Khi một thay đổi trực tiếp bị ghi đè, xác định tầng đang reconcile trước khi sửa lần nữa:

| Hiện tượng | Nguồn cần kiểm tra đầu tiên |
| --- | --- |
| Sửa ApplicationSet trong cluster rồi bị đổi lại | Git và sync policy của Application quản trị |
| Sửa spec Application con rồi bị đổi lại | Template/generator và policy hiệu lực của ApplicationSet |
| Sửa ConfigMap workload rồi bị đổi lại | Manifest và auto-sync/self-heal của Application workload |
| Sửa label owner mà nhóm chưa có quyền | Git host, SSO/Argo CD RBAC, Kubernetes RBAC tương ứng |
| Git đã merge nhưng set vẫn cũ | Revision, sync operation, render/repository error của Application quản trị |
| Set đã đúng nhưng số Application chưa đúng | Conditions, generator output, collision và policy của ApplicationSet |

Một thao tác khẩn cấp cần có người chịu trách nhiệm, phạm vi và thời hạn. Ghi desired/live trước khi sửa; xác định controller nào có thể ghi đè thay đổi; chọn cơ chế kiểm soát phù hợp với phiên bản và runbook hiện có. Dừng auto-sync của Application quản trị không dừng các vòng reconcile phía dưới.

Nếu cho phép chỉnh trực tiếp trong tình huống khẩn cấp, cần đưa thay đổi hợp lệ trở lại nguồn Git hoặc chủ động đưa live về desired sau khi hết sự cố. Ghi rõ trường nào được giữ tạm và ai sẽ xóa ngoại lệ. Không thêm ignore rule diện rộng chỉ để làm diff biến mất.

`ignoreApplicationDifferences` là cơ chế có giới hạn khi so sánh Application do set sinh; nó không loại bỏ toàn bộ quan hệ quản lý và không mặc nhiên bảo vệ mọi thay đổi trong list. Nếu dùng, cần xác định chính xác trường, giới hạn MergePatch và tác động khôi phục sau sự cố. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Revert commit là cách đưa cấu hình khai báo về phiên bản trước. Nó không bảo đảm khôi phục dữ liệu hay tái tạo đầy đủ tài nguyên đã bị xóa. Sau revert, vẫn xác minh parent, set, từng Application và workload; không chỉ nhìn trạng thái merge thành công.

## 10. Nghỉ hưu set và dọn lab

Xóa file ApplicationSet khỏi Git có thể dẫn tới prune set khi Application quản trị được sync với prune. Nếu set bị xóa, ownerReferences và finalizers quyết định các bước tiếp theo. `preserveResourcesOnDeletion: true` bảo toàn workload theo cơ chế không thêm deletion finalizer vào Application mới; nó không bảo đảm bản thân Application con sẽ còn khi xóa set. Luôn kiểm tra finalizer live. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Trong lab này, dọn theo từng lớp và không sử dụng prune dây chuyền:

1. Ghi inventory set, hai Application và hai ConfigMap. Xác nhận không có dữ liệu/tài nguyên ngoài lab cần giữ.
2. Tạo thay đổi Git để gỡ cấu hình bootstrap `fleet-owner` và set khỏi luồng quản trị đang hoạt động. Có thể lưu bản tham khảo ở vị trí tài liệu ngoài source path. Đảm bảo không có controller bootstrap bên ngoài tiếp tục tạo lại Application quản trị.
3. Xóa Application quản trị theo chế độ không cascade, giữ set để xử lý tường minh ở bước sau.
4. Xóa set bằng orphan để giữ Application con tạm thời.
5. Kiểm tra Application con không còn được set đang tồn tại điều khiển, rồi yêu cầu xóa cascade từng Application lab để dọn workload.

Các lệnh xóa chỉ thực hiện sau khi đã xác nhận đúng inventory:

```bash
argocd app delete fleet-owner --cascade=false \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset ownership-lab --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application owned-config-dev owned-config-qa -o yaml
```

Chờ quan hệ orphan hoàn tất và xem ownerReferences/finalizers thực tế. Sau đó, khi chủ đích là xóa cả ConfigMap lab:

```bash
argocd app delete owned-config-dev --cascade=true \
  --argocd-context "$ARGO_CONTEXT"
argocd app delete owned-config-qa --cascade=true \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n owner-dev get configmap ownership-demo
kubectl --context "$KUBE_CONTEXT" -n owner-qa get configmap ownership-demo
```

`--cascade=true` là yêu cầu xóa cả tài nguyên Application đang quản lý, kể cả khi trước đó set đã cấu hình bảo toàn workload. CLI có thể thêm deletion finalizer để thực hiện yêu cầu này. Đây là quyết định xóa tường minh của người dọn lab; không dùng tùy chọn đó nếu đang muốn giữ workload. Tham khảo [argocd app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

Kết quả mong đợi cuối cùng là set, ba Application và hai ConfigMap không còn; namespace có thể vẫn tồn tại. Chỉ gỡ project hoặc namespace lab sau khi kiểm tra không còn đối tượng khác sử dụng. Nếu còn tài nguyên, kiểm tra deletionTimestamp, finalizer, quyền và lỗi controller trước khi quyết định bước tiếp theo; không gỡ finalizer như cách dọn mặc định.

## 11. Tự kiểm tra hiểu biết

**1. File ApplicationSet đã nằm trong Git có nghĩa nó đang được quản lý bằng GitOps chưa?**

Chưa. Cần có đường đưa revision đó vào cluster, chủ quản rõ ràng, kiểm soát review và bằng chứng reconcile. Một YAML lưu trong repository nhưng vẫn apply tùy ý từ nhiều máy chưa tạo được quy trình quản trị nhất quán.

**2. Người tạo commit đầu tiên có phải người sở hữu lâu dài không?**

Không. Cần nhóm chịu trách nhiệm hiện tại, quyền thực tế, đầu mối vận hành và hồ sơ bàn giao. Lịch sử Git cho biết ai thay đổi, không tự phân công trách nhiệm hiện tại.

**3. Vì sao một owner label không đủ chứng minh Application thuộc set?**

Label phục vụ quản trị và truy vấn. Quan hệ controller của Application được sinh cần kiểm tra ownerReferences, đặc biệt UID của set. Quyền người dùng lại được kiểm tra ở hệ thống phân quyền tương ứng.

**4. Có thể dừng set bằng cách tắt auto-sync ở Application quản trị không?**

Không. Set đã tồn tại vẫn có thể reconcile. Cần xác định từng tầng cần kiểm soát và dùng cơ chế đúng với phạm vi đó.

**5. Vì sao đổi tên nhóm không nên kéo theo đổi tên Application?**

Trách nhiệm có thể đổi trong khi identity và workload giữ nguyên. Đổi identity có thể tạo vòng đời mới và ảnh hưởng tài nguyên cũ; dùng metadata và hồ sơ để biểu diễn thay đổi trách nhiệm.

**6. Parent Synced có chứng minh hai ConfigMap lab đã được triển khai không?**

Không. Cần kiểm tra Application con và ConfigMap tại destination; lab cố ý để Application con sync thủ công để quan sát sự khác biệt.

**7. Chuyển file sang repository mới cần kiểm tra gì ngoài nội dung YAML?**

Credential, quyền source của project, revision/path, tracking, nguồn cũ còn ghi hay không, quyền reviewer và tác động prune. Đồng thời kiểm tra UID và trạng thái sau chuyển.

Một ApplicationSet được quản trị tốt cần trả lời được ba câu: cấu hình nào đang có hiệu lực, controller nào được phép thay đổi đối tượng và nhóm nào chịu trách nhiệm cho thay đổi đó. Git, metadata và hồ sơ ownership cùng cung cấp bằng chứng, còn quyền thực tế và quy trình reconcile quyết định hệ thống vận hành ra sao.