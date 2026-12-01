# Rà soát quyền rộng của default project

## Mục tiêu và tình huống

AppProject `default` giúp bắt đầu với Argo CD nhanh, nhưng cấu hình ban đầu thường rộng hơn nhu cầu của một nhóm ứng dụng. Khi hệ thống phát triển từ lab thành nền tảng dùng chung, cần biết Application nào đang dựa vào phạm vi đó, ai có thể đưa ứng dụng mới vào project và cách thu hẹp mà vẫn duy trì vận hành.

Bài học này thuộc chương AppProject của DEVOPS_ARGO_CD. Bạn sẽ đọc quyền khai báo và quyền hiệu lực, kiểm kê các Application dùng default kể cả khi không ghi `spec.project`, lập phương án chuyển sang project cụ thể và kiểm chứng kết quả bằng cả trường hợp được phép lẫn bị chặn.

Tình huống minh họa:

~~~text
Argo CD dùng chung
├── default: source *, destination *, nhiều loại resource
├── app cũ: không ghi project hoặc ghi project: default
├── AppSet: tạo thêm Application theo template
└── nhóm muốn tách commerce-lab thành project có phạm vi rõ
~~~

Kết quả mong muốn là ứng dụng hợp lệ tiếp tục phân phối qua project được thiết kế, còn default không trở thành một đường chọn project rộng hơn ngoài ý định.

## 1. Ba thứ cùng tên default cần phân biệt

| Tên/cấu hình | Nằm ở đâu | Vai trò |
| --- | --- | --- |
| AppProject `default` | Resource AppProject của Argo CD | Giới hạn nguồn, destination, resource và các cấu hình project |
| `policy.default` | `argocd-rbac-cm` | Role mặc định mà người dùng nhận trong Argo CD RBAC |
| Namespace Kubernetes `default` | Cluster Kubernetes | Một namespace của workload |

Siết AppProject `default` không tự thay `policy.default`. Đổi namespace đích khỏi Kubernetes `default` không tự chuyển Application sang AppProject khác.

Ví dụ:

~~~yaml
spec:
  project: default
  destination:
    namespace: commerce
~~~

Application vẫn dùng AppProject `default`, dù workload ở namespace `commerce`.

Ngược lại:

~~~yaml
spec:
  project: commerce
  destination:
    namespace: default
~~~

Application dùng AppProject `commerce`. Namespace `default` ở đây là destination Kubernetes, không phải tên project.

## 2. Cấu hình khởi tạo rộng đến đâu?

Ví dụ cấu hình ban đầu được tài liệu Argo CD mô tả:

~~~yaml
spec:
  sourceRepos:
    - '*'
  destinations:
    - server: '*'
      namespace: '*'
  clusterResourceWhitelist:
    - group: '*'
      kind: '*'
~~~

Mỗi Application thuộc một project; nếu không chỉ định thì sử dụng `default`. Project này có thể sửa policy và là tên project được bảo lưu, không phải thứ nên xóa để thay cho việc quản lý quyền. [Argo CD: The Default Project](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#the-default-project).

Ba chiều rộng cần đánh giá:

| Chiều | Khả năng được mở ở cấp project | Giới hạn khác vẫn tồn tại |
| --- | --- | --- |
| Nguồn | Repository bất kỳ ở chiều source policy | Credential, trust, mạng và quy trình nguồn |
| Destination | Cluster/namespace rộng ở chiều project | Cluster đã đăng ký, quyền API và admission |
| Resource | Resource cấp cluster rộng; resource namespaced cần xem policy thực tế | Kubernetes RBAC, loại API và admission |

Không diễn giải cấu hình này thành “mọi người đều là cluster-admin”. Người dùng còn cần quyền Argo CD tương ứng, nguồn phải truy cập được và credential triển khai còn bị Kubernetes kiểm soát.

Tuy nhiên, nếu nhiều lớp đều rộng, default có thể trở thành đường phân phối vượt phạm vi nhóm mong muốn. Đó là điều cần chứng minh bằng inventory và kiểm thử, không chỉ bằng việc thấy dấu `*`.

### 2.1. Không ghi project vẫn là sử dụng default

Manifest sau không “đứng ngoài” AppProject:

~~~yaml
spec:
  source:
    repoURL: https://git.example.com/team/demo.git
    path: manifests
    targetRevision: main
  destination:
    server: https://kubernetes.default.svc
    namespace: commerce
~~~

Mã `GetProject` trả về tên default khi field project rỗng. Khi rà soát, phải tính cả giá trị không có/chuỗi rỗng, không chỉ tìm literal `project: default`. [Mã ApplicationSpec.GetProject](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/types.go).

Nguồn sinh Application cũng cần khai báo project tường minh. Việc sửa CR live chưa đủ nếu template hoặc pipeline lần sau tiếp tục bỏ field này.

### 2.2. Quyền resource namespaced cũng phải được đọc

Đừng chỉ xem `clusterResourceWhitelist` rồi kết luận phần còn lại đã đóng. Policy resource namespaced có cơ chế allow/deny riêng. Cấu hình thiếu danh sách hạn chế có thể vẫn cho nhiều loại resource namespaced.

Khi muốn chặn triển khai trên default, cần kiểm tra cả resource namespaced lẫn cấp cluster. Mã AppProject đánh giá allow và blacklist cho từng loại phạm vi. [Mã kiểm tra quyền resource AppProject](https://github.com/argoproj/argo-cd/blob/master/pkg/apis/application/v1alpha1/app_project_types.go).

## 3. Những đường làm quyền rộng trở thành tác động thực

### 3.1. Quyền tạo hoặc sửa Application

Một tài khoản có thể đưa Application vào default bằng:

- Tạo Application ghi `project: default`.
- Bỏ field project trong nguồn khai báo.
- Chuyển Application đang có từ project hẹp sang project khác nếu quyền cho phép.
- Sửa ApplicationSet/template/nguồn generator dẫn đến Application dùng default.

Vì vậy cần xem quyền create/update Application và quyền sửa nguồn sinh Application, không chỉ quyền sync.

Nếu một người chỉ có quyền sync một Application với source/destination đã được khóa phù hợp, tác động khác với người có thể thay toàn bộ spec. Quyền thật cần được đánh giá theo danh tính cụ thể.

### 3.2. Git được tin cậy và destination control plane

Nếu default cho phép nguồn rộng, người có khả năng đưa manifest từ nguồn đó vào Application có thể tác động đến những loại resource/destination mà các lớp quyền còn lại cho phép.

Đặc biệt cần rà soát destination chứa chính Argo CD và các resource quản trị như ConfigMap RBAC, Application, AppProject, repository/cluster Secrets. Đây là phạm vi quản trị nền tảng, cần được phân chia rõ khỏi workload sản phẩm.

Tài liệu bảo mật ApplicationSet cảnh báo rằng project quá ít hạn chế, kết hợp project field được template hóa và quyền sửa nguồn generator, có thể dẫn đến thay đổi cấu hình Argo CD. [ApplicationSet Security: Templated project](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/#templated-project-field).

Bài thực hành không cần triển khai resource quản trị để chứng minh rủi ro này. Có thể đánh giá quyền và dùng ConfigMap vô hại trong namespace lab riêng.

### 3.3. Credential Kubernetes quyết định tác động cuối

AppProject là một lớp policy. Nếu credential triển khai có quyền rộng, phạm vi cho phép của default đáng được chú ý hơn. Nếu credential đã hạn chế namespace và resource, phải ghi rõ giới hạn đó trong kết luận.

Tài liệu Argo CD phân biệt quyền cần cho controller và khả năng thu hẹp write privileges tại cluster đích. [Argo CD Security: Cluster RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#cluster-rbac).

Không tăng quyền credential chỉ để làm một phép thử “default rộng” thành công. Mục tiêu rà soát là mô tả phạm vi hiện tại và thiết kế phù hợp, không làm mọi lớp trở nên rộng.

## 4. Rà soát theo sáu nhóm bằng chứng

### 4.1. Policy khai báo và nguồn sở hữu

Đọc AppProject live:

~~~powershell
kubectl --context management-lab -n argocd get appproject default -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được AppProject default' }

argocd proj get default --argocd-context shared-cd -o yaml
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được project qua Argo CD' }
~~~

`management-lab` và `shared-cd` là tên minh họa cho Kubernetes context control plane và Argo CD context. Thay đúng instance đang được đánh giá.

Ghi lại:

- Source repos, destination và các pattern phủ định.
- Resource allow/blacklist theo namespace/cấp cluster.
- `sourceNamespaces` nếu sử dụng Application ở nhiều namespace.
- Project roles, nhóm và token metadata cần rà soát.
- Source integrity, sync window hoặc điều kiện khác đang có.
- Nguồn Git/Helm/Kustomize/controller nào quản lý AppProject.

Một patch live có thể bị source quản trị hoàn nguyên. Muốn thay quyền bền vững cần sửa đúng nguồn sở hữu.

### 4.2. Tập Application thực sự dùng default

Đọc Application trong toàn bộ phạm vi controller quản lý. Ví dụ dưới dùng `-A` khi người rà soát có quyền đọc các namespace cần thiết:

~~~powershell
$rawApps = kubectl --context management-lab get applications.argoproj.io -A -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được danh sách Application' }

$appList = $rawApps | ConvertFrom-Json
$defaultApps = @(
    foreach ($application in $appList.items) {
        $projectName = [string]$application.spec.project
        if ([string]::IsNullOrEmpty($projectName)) { $projectName = 'default' }
        if ($projectName -ne 'default') { continue }

        $repoURLs = @()
        if ($application.spec.sources) {
            $repoURLs = @($application.spec.sources | ForEach-Object { $_.repoURL })
        } elseif ($application.spec.source) {
            $repoURLs = @($application.spec.source.repoURL)
        }

        [PSCustomObject]@{
            Namespace = $application.metadata.namespace
            Application = $application.metadata.name
            UID = $application.metadata.uid
            EffectiveProject = $projectName
            RepoURLs = $repoURLs -join ','
            DestinationServer = $application.spec.destination.server
            DestinationName = $application.spec.destination.name
            DestinationNamespace = $application.spec.destination.namespace
            OwnerKinds = @($application.metadata.ownerReferences.kind) -join ','
            OwnerNames = @($application.metadata.ownerReferences.name) -join ','
            AutoSyncEnabledField = $application.spec.syncPolicy.automated.enabled
            HasAutomatedPolicy = $null -ne $application.spec.syncPolicy.automated
            OperationPhase = $application.status.operationState.phase
        }
    }
)
$defaultApps | Sort-Object Namespace, Application | Format-Table -AutoSize
~~~

Đây là inventory cho nguồn Application thông thường. Nếu sử dụng Source Hydrator hoặc kiểu nguồn khác, bổ sung các URL/field tương ứng.

Danh sách rỗng từ một tài khoản thiếu quyền không chứng minh không còn Application. Đối chiếu phạm vi watch của controller và lỗi truy vấn.

`automated.enabled` rỗng cũng không tự có nghĩa auto-sync tắt; phải đọc cả cấu trúc `automated` và semantics của phiên bản. Bảng này chỉ giúp tìm Application cần xem sâu, không tự chốt trạng thái vận hành.

### 4.3. Nguồn tạo Application trong tương lai

Tìm theo nguồn cấu hình quản trị:

- AppProject default có được một Application nền tảng quản lý không.
- ApplicationSet có template mặc định hoặc template trong từng generator không.
- Project field có được lấy từ tham số do người khác sửa được không.
- App of Apps có manifest con bỏ project không.
- CI có lệnh `app create`/`app set` nào không chỉ định project.
- Chart/Kustomize bootstrap có giá trị mặc định trả về default không.

Owner reference có thể chỉ ra ApplicationSet, nhưng App of Apps có thể thể hiện qua tracking và nguồn Git thay vì owner reference. Không có owner reference không đủ để kết luận CR hoàn toàn độc lập.

Rà soát cả template và một số Application đã render/sinh thực tế. Chỉ sửa CR hiện tại có thể không ngăn nguồn sinh đưa ứng dụng trở lại default.

### 4.4. Policy hiệu lực từ kế thừa và scoped entries

Project-scoped repository/cluster registrations có thể bổ sung nguồn và destination khi Argo CD đánh giá project. Global project cũng có thể bổ sung cấu hình.

Ví dụ:

~~~text
AppProject default khai báo sourceRepos: []
nhưng còn repository registration project: default
→ Nguồn đó có thể vẫn tham gia policy hiệu lực

AppProject default khai báo destinations: []
nhưng còn cluster registration project: default
→ Destination ngầm có thể vẫn xuất hiện
~~~

Mã `GetAppProjectByName` ghép scoped repository URL và cluster destination trước khi trả project dùng để đánh giá. [Mã tổng hợp project hiệu lực](https://github.com/argoproj/argo-cd/blob/master/util/argo/argo.go).

Vì vậy cần inventory metadata của repository/cluster registrations có `project: default`, global project liên quan và quyền tự đăng ký thêm entry. Không in token/password chỉ để kiểm tra field project.

Một cluster scoped không có danh sách namespaces có thể bổ sung destination namespace rộng. Khi siết default, xem cả registration và quyền người có thể tạo/update registration đó.

### 4.5. Argo CD RBAC và policy.default

Đọc các field RBAC cần thiết:

~~~powershell
$rawRbac = kubectl --context management-lab -n argocd get configmap argocd-rbac-cm -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được RBAC ConfigMap' }

$rbacConfig = $rawRbac | ConvertFrom-Json
$rbacConfig.data.'policy.default'
$rbacConfig.data.'policy.csv'
~~~

Nếu môi trường dùng các field `policy.<name>.csv` hoặc cơ chế hợp nhất khác, phải đọc đủ policy được nạp. Xem nhóm SSO và các quyền cấp rộng qua role khác.

`policy.default` cấp role mặc định cho người dùng xác thực; quyền từ policy mặc định không bị giảm bằng một deny bổ sung theo cách đánh giá được tài liệu mô tả. Đây là lý do phải rà soát role mặc định riêng với AppProject default. [Argo CD RBAC: Default Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

Nếu anonymous access được bật, cần xem nó nhận role nào. Không suy rằng khóa AppProject default đã xử lý xong quyền nhìn/sửa các resource Argo CD ở mức RBAC.

Dùng đúng tài khoản nhóm để hỏi quyền:

~~~powershell
argocd account can-i create applications 'default/review-demo' --argocd-context member-cd
argocd account can-i sync applications 'default/review-demo' --argocd-context member-cd
argocd account can-i update projects default --argocd-context member-cd
~~~

Lệnh `account can-i` hỏi quyền API của danh tính hiện tại. Nó không tự đánh giá đầy đủ nội dung source/destination/manifest của một Application. Nếu dùng Application ở namespace khác control plane, đối tượng RBAC có thể cần định dạng chứa namespace tương ứng. [Tham chiếu argocd account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

### 4.6. Quyền Kubernetes trực tiếp và backend

Người có quyền tạo/patch Application hoặc AppProject trực tiếp trong Kubernetes có một đường vào khác với API Argo CD. Quyền sửa Secret cấu hình hoặc nguồn Git quản trị Argo CD cũng cần được xem.

Ở cluster đích, ghi rõ quyền của credential triển khai theo namespace, loại resource và verb. Không kết luận phạm vi chỉ từ một dòng AppProject.

## 5. Viết kết luận rà soát có thể hành động

Một phát hiện nên nêu bốn phần:

~~~text
Cấu hình:
  default cho source/destination/resource nào

Đường sử dụng:
  danh tính/nguồn sinh Application nào có thể chọn default

Tác động có điều kiện:
  credential và API hiện có cho phép gì

Phương án:
  project đích, nguồn cần sửa, kiểm thử và thời điểm siết
~~~

Ví dụ:

> ApplicationSet của nhóm commerce sinh Application không ghi project, nên chúng dùng default. Default cho nhiều repository và namespace; credential triển khai có write ở hai namespace sản phẩm. Cần chuyển template sang project commerce với nguồn/destination rõ, kiểm thử ứng dụng hiện tại và Application sinh mới, rồi thu hẹp default sau khi không còn phụ thuộc.

Đây rõ hơn câu “default nguy hiểm, cần khóa”. Nó chỉ ra điều kiện tác động và công việc cụ thể.

Bảng kế hoạch:

| Nhóm Application | Project hiện tại | Project đích | Nguồn phải sửa | Bằng chứng cần có |
| --- | --- | --- | --- | --- |
| Commerce | default | commerce | AppSet/Git quản trị | Source, namespace và resource đúng; sync đạt |
| Platform bootstrap | default | platform-bootstrap | App of Apps | Đủ quyền quản trị cần thiết, người sửa nguồn được xác định |
| Lab cũ | default | lab hoặc dừng | Manifest độc lập | Người sở hữu quyết định giữ/xóa |
| Nguồn không rõ | default | Chưa quyết định | Cần truy ngược | Không siết mù trước khi xác định trách nhiệm |

Không mặc định đưa mọi ứng dụng vào một project mới vẫn có `'*'` ở tất cả chiều. Tên mới chỉ tạo tổ chức, chưa thu hẹp quyền.

## 6. Chuyển Application sang project cụ thể

### 6.1. Thiết kế project theo nhu cầu thật

Ví dụ project cho lab ConfigMap:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: commerce-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/default-review.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: default-review-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Production cần các loại resource thực tế và nguồn/destination phù hợp, gồm Helm chart/values, custom resource và resource do controller tạo khi cần cho quan sát. Không sao chép allowlist ConfigMap sang workload thật rồi coi lỗi sau đó là lỗi Argo CD.

Nếu Application cần quản lý tài nguyên nền tảng, đặt vào project quản trị với quyền và nguồn được quản lý phù hợp; đừng giải quyết bằng cách giữ default rộng cho mọi nhóm.

### 6.2. Chuyển đúng nguồn sở hữu

Với Application độc lập, đổi `spec.project` ở nguồn khai báo. Với ApplicationSet, đổi template hoặc nguồn tham số. Với App of Apps, đổi manifest con trong Git.

Có thể dùng CLI `app set --project` trong tình huống quản trị phù hợp, nhưng nếu nguồn khai báo còn giá trị cũ thì thay đổi live có thể bị ghi đè. Người thực hiện phải có quyền với project đích.

Giữ nguyên tên Application, namespace CR, repository, revision, destination và tập resource trong lần chuyển nếu mục tiêu chỉ thay project. Điều này giúp cô lập phép thử, giảm việc lẫn migration dữ liệu hoặc đổi ownership resource vào thay đổi policy.

### 6.3. Không cần xóa Application để đổi project

Chuyển project không đòi hỏi xóa rồi tạo lại Application. Xóa Application có thể kích hoạt resources finalizer/cascading deletion, làm thay đổi vòng đời workload và dữ liệu.

Nếu Application đang có operation chạy, đánh giá thời điểm chuyển và nguồn tự động có thể ghi tiếp. Việc siết policy không là lệnh tự dừng mọi operation đã bắt đầu.

Sau chuyển:

- Đọc `spec.project` live.
- Kiểm tra source/destination/resource được project mới cho phép.
- Kiểm tra condition và revision.
- Thực hiện thao tác sync đã xác định phạm vi.
- Đối chiếu UID và trạng thái resource nếu việc giữ object là yêu cầu.
- Xác nhận lần reconcile/generate tiếp theo không đưa Application về default.

## 7. Thu hẹp default sau khi xử lý phụ thuộc

### 7.1. Mẫu policy dành cho default không triển khai ứng dụng

Mẫu dưới minh họa ý định chặn triển khai bằng default sau khi các phụ thuộc đã được xử lý:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: default
  namespace: argocd
spec:
  sourceRepos: []
  sourceNamespaces: []
  destinations: []
  clusterResourceWhitelist: []
  clusterResourceBlacklist:
    - group: '*'
      kind: '*'
  namespaceResourceBlacklist:
    - group: '*'
      kind: '*'
~~~

Đoạn này cần được hợp nhất/áp dụng trong nguồn quản lý AppProject hiện tại, rồi đọc lại những field liên quan. Đừng giả định việc bỏ một field khỏi manifest mới sẽ xóa giá trị live do công cụ khác quản lý trước đó.

Mẫu dùng blacklist resource namespaced và cấp cluster tường minh để thể hiện ý định chặn resource. Nó không tự thu hồi credential Git/Kubernetes, xóa role token hoặc thay global RBAC.

Không dùng `sourceRepos: ['!*']` làm “deny all”: đó là rule không hợp lệ theo validation Argo CD. Danh sách source/destination rỗng cũng cần đi cùng việc rà soát scoped registrations và kế thừa như phần trước.

### 7.2. sourceNamespaces không là thay thế RBAC hoặc khóa resource

`sourceNamespaces` liên quan namespace chứa Application trong mô hình Application ở nhiều namespace. Nó không phải danh sách namespace workload.

Ứng dụng trong namespace control plane có cách đánh giá riêng; đừng coi `sourceNamespaces: []` là bằng chứng mọi Application đều bị cấm tham chiếu project. Kiểm chứng việc triển khai bằng source/destination/resource policy và quyền API phù hợp.

### 7.3. Giữ khả năng quản trị và khôi phục policy

Trước thay đổi cần có:

- Bản cấu hình cũ và nguồn commit đã xác định.
- Tài khoản quản trị phù hợp vẫn truy cập được control plane.
- Project đích và quyền của Application hợp lệ đã được kiểm chứng.
- Danh sách Application cố ý còn default, nếu có.
- Người chịu trách nhiệm xử lý lỗi và rollback policy cụ thể.

Rollback ở đây là thay lại policy đã xác định khi cần, không nhất thiết mở toàn bộ wildcard. Nếu policy mới làm một ứng dụng chưa chuyển bị chặn, ưu tiên xử lý đúng project/phụ thuộc đã biết.

Argo CD API có thể từ chối một thay đổi project khi nó làm source/destination của Application đang dùng trở thành không hợp lệ. Cần xử lý phụ thuộc và đọc lỗi; không dùng việc gửi patch trực tiếp qua Kubernetes như cách bỏ qua tín hiệu đó cho xong. [Mã cập nhật project](https://github.com/argoproj/argo-cd/blob/master/server/project/project.go).

## 8. Thực hành trên Argo CD lab riêng

### 8.1. Điều kiện

Phần đọc inventory có thể dùng cho rà soát môi trường được phép. Phần thay quyền default dưới đây chỉ thực hiện trên instance lab dành riêng, không có Application khác phụ thuộc.

Giả định:

| Thành phần | Tên lab |
| --- | --- |
| Kubernetes context của cluster lab | `lab-k8s` |
| Argo CD CLI context | `lab-cd` |
| Namespace control plane | `argocd` |
| Namespace workload | `default-review-lab` |
| Repository lab | `https://git.example.com/lab/default-review.git` |
| Application cần chuyển | `default-audit-demo` |
| Project đích | `commerce-lab` |

Không có auto-sync, hook, Force/Replace hay dữ liệu thật. Namespace workload được tạo riêng ngoài đường dẫn nguồn Application.

### 8.2. Chuẩn bị hai đường dẫn ConfigMap

Repository lab:

~~~text
default-review/
├── active/
│   └── config.yaml
└── blocked/
    └── config.yaml
~~~

`default-review/active/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: migrated-project-marker
  namespace: default-review-lab
data:
  stage: before-project-migration
~~~

`default-review/blocked/config.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: should-not-deploy-from-default
  namespace: default-review-lab
data:
  test: default-must-not-deploy
~~~

Commit/push và lấy SHA đầy đủ. Hai marker khác tên để không lẫn một resource đã tồn tại với kết quả phép thử mới.

### 8.3. Tạo Application dùng default và sync baseline

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: default-audit-demo
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/lab/default-review.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: default-review/active
  destination:
    server: https://kubernetes.default.svc
    namespace: default-review-lab
~~~

Apply manifest quản trị, kiểm tra đúng context và sync:

~~~powershell
argocd app sync default-audit-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Baseline lab chưa sync được' }

$rawAppBefore = kubectl --context lab-k8s -n argocd get application default-audit-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application baseline' }

$rawMarkerBefore = kubectl --context lab-k8s -n default-review-lab get configmap migrated-project-marker -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được ConfigMap baseline' }

$appBefore = $rawAppBefore | ConvertFrom-Json
$markerBefore = $rawMarkerBefore | ConvertFrom-Json
$appUidBefore = $appBefore.metadata.uid
$markerUidBefore = $markerBefore.metadata.uid
~~~

Nếu default của instance lab đã bị hạn chế sẵn, không mở rộng một môi trường dùng chung để ép phép thử này. Sử dụng instance riêng hoặc ghi rõ baseline hiện có và thiết kế lab phù hợp.

### 8.4. Tạo project hẹp và đổi spec.project

Tạo `commerce-lab` theo mẫu phần 6, với URL và namespace lab thật. Giữ ConfigMap là resource duy nhất cần thiết.

Sửa file quản trị Application:

~~~yaml
spec:
  project: commerce-lab
~~~

Hợp nhất thay đổi vào manifest đầy đủ, giữ các field khác. Apply rồi đọc lại:

~~~powershell
$rawAppAfter = kubectl --context lab-k8s -n argocd get application default-audit-demo -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Application sau chuyển' }

$appAfter = $rawAppAfter | ConvertFrom-Json
if ($appAfter.spec.project -ne 'commerce-lab') { throw 'Project live chưa đúng' }
if ($appAfter.metadata.uid -ne $appUidBefore) { throw 'Application đã bị tạo lại ngoài dự kiến' }

argocd app get default-audit-demo --argocd-context lab-cd --refresh
if ($LASTEXITCODE -ne 0) { throw 'Không refresh được Application đã chuyển' }

argocd app sync default-audit-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Project đích chưa đáp ứng ứng dụng lab' }
~~~

Kiểm tra ConfigMap vẫn cùng UID. Nếu UID đổi, cần điều tra thao tác ngoài phạm vi; không coi việc cùng tên là bằng chứng object đã được giữ.

### 8.5. Siết default trên instance lab

Chạy inventory để xác nhận không còn Application cần default trong instance lab. Xem cả nguồn sinh và scoped registrations/global project có liên quan.

Áp dụng policy default hạn chế ở phần 7 bằng nguồn quản trị của lab. Đọc lại YAML live và kiểm tra project `commerce-lab` không bị thay đổi ngoài ý định.

Không xóa AppProject default. Không xóa Application đã chuyển. Đây là thay đổi policy, không phải thao tác decommission workload.

### 8.6. Positive test: ứng dụng đã chuyển tiếp tục cập nhật

Đổi dữ liệu marker trong đường dẫn `active`:

~~~yaml
data:
  stage: after-default-restriction
~~~

Commit/push, lấy SHA mới và cập nhật `targetRevision` của Application đã chuyển qua nguồn khai báo. Refresh rồi sync:

~~~powershell
argocd app get default-audit-demo --argocd-context lab-cd --refresh
if ($LASTEXITCODE -ne 0) { throw 'Không refresh được positive test' }

argocd app sync default-audit-demo --argocd-context lab-cd --prune=false --dry-run=false
if ($LASTEXITCODE -ne 0) { throw 'Ứng dụng đã chuyển bị gián đoạn ngoài dự kiến' }

$rawPositive = kubectl --context lab-k8s -n default-review-lab get configmap migrated-project-marker -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được kết quả positive test' }

$positive = $rawPositive | ConvertFrom-Json
if ($positive.data.stage -ne 'after-default-restriction') { throw 'Dữ liệu marker chưa cập nhật' }
if ($positive.metadata.uid -ne $markerUidBefore) { throw 'Marker đã bị tái tạo ngoài dự kiến' }
~~~

Phép thử có thay đổi dữ liệu thật trong ConfigMap lab giúp chứng minh đường cập nhật hoạt động sau khi default bị siết, thay vì chỉ nhìn một trạng thái Synced cũ.

### 8.7. Negative test: Application mới dùng default bị chặn

Tạo Application lab mới trỏ vào đường dẫn `blocked`. Ví dụ cố ý bỏ `spec.project`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: omitted-project-probe
  namespace: argocd
spec:
  source:
    repoURL: https://git.example.com/lab/default-review.git
    targetRevision: REPLACE_WITH_FULL_COMMIT_SHA
    path: default-review/blocked
  destination:
    server: https://kubernetes.default.svc
    namespace: default-review-lab
~~~

Có thể Kubernetes nhận CR hợp lệ schema; Argo CD vẫn phải đánh giá theo default. Nếu tạo qua API Argo CD, validation có thể từ chối ngay trước khi CR được lưu. Chọn đường vào rõ để diễn giải kết quả.

Sau refresh và khi controller đã xử lý, đọc condition:

~~~powershell
$rawProbe = kubectl --context lab-k8s -n argocd get application omitted-project-probe -o json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được CR probe được tạo qua Kubernetes' }

$probe = $rawProbe | ConvertFrom-Json
$probe.status.conditions | Format-Table type, message -Wrap
~~~

Thử sync và lưu exit code ngay:

~~~powershell
$probeOutput = argocd app sync omitted-project-probe --argocd-context lab-cd --prune=false --dry-run=false 2>&1
$probeExitCode = $LASTEXITCODE
$probeOutput
if ($probeExitCode -eq 0) { throw 'Probe dùng default chưa bị chặn như dự kiến' }
~~~

Đọc message để bảo đảm lỗi liên quan project/source/destination/resource policy. Một lỗi token CLI hết hạn không chứng minh default đã được giới hạn.

Kiểm tra marker không có:

~~~powershell
$unexpectedMarker = kubectl --context lab-k8s -n default-review-lab get configmap should-not-deploy-from-default --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Không kiểm tra được negative marker' }
if ($unexpectedMarker) { throw 'Marker negative tồn tại ngoài dự kiến' }
~~~

Có thể thử thêm một probe ghi tường minh `project: default`. Cả bỏ field và ghi default đều phải đi vào policy đã thiết kế.

### 8.8. Kiểm thử quyền danh tính riêng

Kiểm tra bằng tài khoản nhóm rằng họ không được tự mở lại AppProject default hoặc chuyển sang project rộng khác ngoài vai trò.

Điều này khác negative test ở trên: tài khoản admin có thể được phép gửi yêu cầu sync ở tầng RBAC, nhưng controller vẫn từ chối manifest do AppProject. Một lần `can-i` trả “yes” không chứng minh source/destination/resource sẽ qua policy.

Kết quả lab cần lưu cả hai lớp, cùng phiên bản Argo CD và thời điểm kiểm tra.

## 9. Theo dõi sau thay đổi

Một thay đổi policy hoàn tất cần quan sát cả hiện tại và lần tạo Application tiếp theo.

Kiểm tra:

- Application cũ đã nằm ở project đích và vẫn cập nhật đúng revision.
- Generator/pipeline mới không sinh Application vào default ngoài ý định.
- Default policy không bị nguồn bootstrap/Helm/GitOps hoàn nguyên.
- Không có scoped repository/cluster mới gắn default ngoài kế hoạch.
- Không có condition mới về source/destination/resource trên các ứng dụng đã chuyển.
- Quyền quản trị default được giới hạn theo danh tính đã xác định.
- Các ngoại lệ còn dùng default có chủ sở hữu, lý do và thời điểm xem lại.

Không dùng số Application trong default bằng 0 làm tiêu chí duy nhất. Nếu người dùng hoặc template vẫn tạo được Application mới vào default rộng, đường phụ thuộc có thể quay lại sau lần triển khai tiếp theo.

Nếu siết policy làm cleanup/deletion bị ảnh hưởng, đọc resource permissions, finalizer và credential liên quan. Không dùng xóa Application hoặc gỡ finalizer như cách sửa lỗi quyền rộng mặc định.

## 10. Các ngộ nhận cần loại bỏ

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| default project giống Kubernetes namespace default | Hai đối tượng khác nhau |
| Không ghi project thì không dùng AppProject | Field rỗng được hiểu là default |
| Tạo project mới là đã giảm quyền | Phải giảm phạm vi source/destination/resource và quản trị quyền chọn project |
| Chỉ bỏ wildcard source là đủ | Còn destination, resource, scoped entries, kế thừa và RBAC |
| default project rộng nghĩa ai cũng cluster-admin | Tác động còn phụ thuộc danh tính, quyền API, credential và nguồn |
| policy.default là cấu hình AppProject | Đây là role mặc định trong Argo CD RBAC |
| Siết default tự thu hồi token và credential | Cần xử lý vòng đời credential/role riêng |
| Đổi project cần xóa/tạo lại Application | Có thể cập nhật field ở đúng nguồn sở hữu |
| can-i sync trả yes thì manifest sẽ được triển khai | RBAC API và AppProject policy là các lớp khác nhau |
| Một file AppProject có danh sách rỗng chứng minh quyền hiệu lực rỗng | Cần xem registration scoped và cấu hình tổng hợp |
| Application đang Synced cũ là đủ chứng minh không gián đoạn | Cần một cập nhật được kiểm soát và đọc kết quả mới |

## 11. Tự kiểm tra và tiêu chí hoàn thành

**Ứng dụng ở namespace commerce nhưng không khai báo project có còn liên quan default không?**

Có. Namespace workload không chọn AppProject; project rỗng được hiểu là default.

**Đã chuyển mọi Application live sang project khác, có thể dừng rà soát không?**

Chưa. Cần xem ApplicationSet, App of Apps, pipeline và quyền người có thể tạo Application mới hoặc sửa policy.

**sourceRepos và destinations đều rỗng có luôn khóa default không?**

Không thể kết luận từ hai field đó riêng lẻ. Scoped registrations và cấu hình hiệu lực khác còn cần được kiểm tra, cùng quyền resource và bằng chứng thực thi.

**Muốn thu hẹp default có nên xóa project đó không?**

Không dùng xóa project để thay quản lý policy. Default là tên bảo lưu trong Argo CD; thiết kế và kiểm chứng quyền hạn chế trên nó.

**Nếu Application cũ bị chặn sau siết, có nên mở lại tất cả wildcard không?**

Cần xác định phụ thuộc còn thiếu và khôi phục/sửa đúng phạm vi đã biết. Việc mở toàn bộ có thể làm mất mục tiêu thay đổi.

Bạn hoàn thành bài khi có một kết quả rà soát bao gồm:

- Policy default khai báo và các nguồn tạo quyền hiệu lực.
- Danh sách Application dùng default, kể cả field rỗng.
- Nguồn tạo Application hiện tại và trong tương lai.
- Quyền Argo CD RBAC, policy.default và quyền Kubernetes liên quan.
- Project đích, người sở hữu và kế hoạch chuyển từng nhóm ứng dụng.
- Positive test cho cập nhật ứng dụng hợp lệ sau chuyển.
- Negative test cho Application mới chọn default hoặc bỏ project.
- Bằng chứng UID/resource và condition phù hợp với mục tiêu.
- Nguồn quản trị policy, phương án khôi phục và theo dõi sau thay đổi.

Rà soát default project là công việc nối policy với cách ứng dụng thực sự được tạo và vận hành. Quyền được thu hẹp có ý nghĩa khi nguồn sinh Application, danh tính quản trị, credential và kiểm thử đều phù hợp với phạm vi phân phối GitOps đã chọn.
