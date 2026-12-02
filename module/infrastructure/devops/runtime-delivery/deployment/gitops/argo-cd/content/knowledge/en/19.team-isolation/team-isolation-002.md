# Thiết kế AppProject theo nhóm, môi trường và quyền sở hữu

Một Argo CD dùng chung có thể phục vụ nhiều nhóm, nhiều môi trường và những lớp tài nguyên có chủ sở hữu khác nhau. Nếu mọi Application đều dùng project rộng mặc định, tên ứng dụng hoặc label của nhóm chưa tạo ra giới hạn triển khai có thể kiểm chứng.

Thiết kế AppProject cần nối ba câu hỏi: **nhóm nào chịu trách nhiệm, môi trường nào được phép tác động và nguồn nào quyết định cấu hình tài nguyên**. Từ đó mới chọn phạm vi repository, destination, loại resource và quyền thao tác.

Bài thuộc chương **Phân tách nhóm** của module **DEVOPS_ARGO_CD**, tập trung vào thiết kế project theo trách nhiệm thực tế, tránh chồng ownership và kiểm chứng cả ranh giới giữa nhóm lẫn ranh giới giữa môi trường.

## 1. Chốt đơn vị trách nhiệm trước khi đặt tên project

Một nhóm có thể quản lý nhiều dịch vụ; một dịch vụ có thể có staging/production với người phát hành và chính sách nguồn khác nhau. Project không nhất thiết trùng một-một với repository, namespace hoặc tên phòng ban.

Bắt đầu bằng một ma trận:

| Nhóm | Môi trường | Nguồn tin cậy | Đích dự kiến | Trách nhiệm tài nguyên |
|---|---|---|---|---|
| Catalog | Staging | Nguồn cấu hình staging | Cluster thử nghiệm/namespace Catalog | Workload và cấu hình ứng dụng |
| Catalog | Production | Nguồn được review cho production | Cluster production/namespace Catalog | Workload production theo quy trình phát hành |
| Billing | Staging | Nguồn Billing | Namespace Billing | Workload Billing |
| Platform | Dùng chung | Nguồn quản trị nền tảng | Phạm vi được giao | CRD, controller hoặc tài nguyên nền |

Các dòng có cùng chính sách và trách nhiệm có thể được nhóm. Những dòng có khác biệt đáng kể về quyền nên được xem xét tách.

### Một project hữu ích có một hợp đồng dễ đọc

```text
Owner của policy:
Nhóm sử dụng:
Môi trường:
Nguồn được tin cậy:
Cluster/namespace được phép:
Loại resource thuộc trách nhiệm:
Người/automation được thao tác:
Tài nguyên dùng chung chỉ được sử dụng:
Quy trình mở rộng, chuyển giao và thu hồi:
```

Nếu không thể viết hợp đồng này mà phải dùng nhiều câu “ngoại trừ tạm thời”, có thể ranh giới project đang gom những trách nhiệm không tương thích.

## 2. AppProject tạo nhóm logic và chính sách Argo CD

Mỗi Application thuộc một project; `spec.project` chọn chính sách tương ứng. Khi không chỉ rõ project, Application dùng `default` theo hành vi được mô tả trong tài liệu. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Project giúp giới hạn nguồn, nơi triển khai, loại tài nguyên và quyền liên quan. Nó không tự tạo namespace hoặc chuyển workload giữa môi trường.

### Không đồng nhất các tên giống nhau

```yaml
metadata:
  name: catalog-api-staging
  namespace: argocd
spec:
  project: catalog-staging
  destination:
    namespace: catalog-staging
```

| Giá trị | Vai trò |
|---|---|
| metadata.namespace | Nơi chứa Application CR trong ví dụ |
| spec.project | AppProject của ứng dụng |
| destination.namespace | Namespace đích của workload theo khai báo |

Tên project và namespace đích giống nhau là quy ước quản trị, không phải một quan hệ tự động do tên tạo ra.

### Label owner hỗ trợ tìm kiếm, không tự thực thi ownership

Một label như `platform.example.com/team: catalog` có thể giúp inventory và chọn đối tượng cho automation. Nó không thay source/destination/resource policy hoặc quyền sửa object.

Nếu dùng label để chọn global policy hoặc quy trình tự động, owner phải kiểm soát được ai có thể sửa label. Metadata có ý nghĩa vận hành cần được quản lý như một đầu vào chính sách, không chỉ một chú thích.

## 3. Chọn độ hạt: theo nhóm hay theo nhóm và môi trường?

| Cách chia | Khi có thể phù hợp | Điều phải kiểm soát |
|---|---|---|
| Một project cho một nhóm | Các ứng dụng có phạm vi/quy trình khá tương đồng | Những môi trường khác biệt không bị mở chung ngoài ý định |
| Một project cho nhóm–môi trường | Production có nguồn, đích hoặc người vận hành riêng | Tránh nhân bản cấu hình thủ công thiếu nhất quán |
| Project cho lớp nền tảng | Tài nguyên dùng chung cần owner quản trị riêng | Quyền control plane/cluster được cấp đúng trách nhiệm |
| Project cho ngoại lệ có chủ đích | Một ứng dụng có yêu cầu khác đáng kể | Owner, thời hạn và điều kiện kết thúc ngoại lệ |

Không cần tạo project riêng cho mọi microservice nếu policy giống nhau. Cũng không nên gom toàn công ty vào một project chỉ để giảm số object cấu hình.

### Khi tách môi trường làm ranh giới dễ hiểu hơn

Giả sử project `catalog` cho phép cả namespace staging và production. Một role chỉ cho phép update Application tên có hậu tố staging chưa tự giới hạn giá trị destination mà Application đó có thể chọn trong phạm vi project.

Nếu cùng chủ thể còn có đường sửa source/Application, tên staging không phải một chính sách ngăn production. Tách `catalog-staging` và `catalog-production` giúp biểu đạt phạm vi mỗi bên rõ hơn khi nhu cầu quyền thực sự khác nhau.

### Một nhóm có thể dùng nhiều project

```mermaid
flowchart LR
    T[Nhóm Catalog] --> S[Project catalog-staging]
    T --> P[Project catalog-production]
    S --> SA[Application staging]
    P --> PA[Application production]
    F[Nhóm Platform] --> FP[Project platform-core]
    FP --> C[Tài nguyên nền dùng chung]
```

Sơ đồ nói về trách nhiệm/policy. Nó không tự là bằng chứng dữ liệu, mạng hoặc process của các nhóm đã được cô lập.

## 4. Thiết kế nguồn tin cậy cùng quyền sửa Git

Một project production có thể cho phép repository đã được chọn:

```yaml
spec:
  sourceRepos:
    - https://git.example.com/commerce/catalog-production-config.git
```

Chọn repository chỉ là một phần của trust. Cần xác định ai được sửa nội dung, ai review thay đổi và những dependency được công cụ render sử dụng.

### Cùng repo không tự tạo ranh giới theo path

Nếu staging và production dùng cùng repository, `sourceRepos` không thay quy trình bảo vệ branch/path. Quyền sửa một phần nguồn cần được quản trị bằng cơ chế Git và workflow tương ứng.

Một quy ước `environments/staging` và `environments/production` dễ đọc nhưng không tự ngăn người có quyền ghi rộng sửa cả hai.

### Khi automated sync được dùng

Quyền ghi nguồn có thể dẫn tới thay đổi môi trường qua controller tự đồng bộ. Vì vậy, chỉ hạn chế quyền bấm Sync trong UI chưa mô tả đầy đủ ai có thể làm môi trường thay đổi.

Đọc cùng nhau:

```text
Quyền ghi/review Git
Nguồn và revision Application chọn
AppProject policy
Sync policy và automation
Quyền API thực thi trên cluster
```

Nếu ApplicationSet hoặc một nguồn quản trị sinh Application, xác định ai kiểm soát field project/source/destination cuối. Đừng lấy giá trị project nhạy cảm từ input do tenant tự sửa mà chưa có ràng buộc/review phù hợp. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 5. Thiết kế destination theo cặp cluster–namespace

Ví dụ hai project của Catalog:

| Project | Cluster | Namespace |
|---|---|---|
| catalog-staging | Cluster thử nghiệm đã đăng ký | catalog-staging |
| catalog-production | Cluster production đã đăng ký | catalog-production |

Một namespace cùng tên trên hai cluster vẫn là hai nơi khác nhau. Ghi server/name cluster thực tế và đối chiếu inventory của instance đang quản lý.

### Không dùng wildcard môi trường nếu không đúng trách nhiệm

`namespace: catalog-*` có thể bao phủ cả staging, production hoặc một namespace dùng chung. Pattern không biết ý nghĩa business của từng hậu tố.

Nếu ranh giới quan trọng, bắt đầu bằng những entry cụ thể. Mở theo prefix chỉ khi quy trình cấp namespace và owner bảo đảm phạm vi đó có ý nghĩa ổn định.

### Kiểm tra cả namespace sau render

Destination namespace của Application không tự ghi đè mọi namespace đã khai báo rõ trong manifest. Đọc kết quả Helm/Kustomize hoặc manifest thô để tìm resource hướng sang namespace khác.

Nếu ứng dụng thật sự cần nhiều namespace, ghi consumer/owner và cho phép các cặp tương ứng có chủ đích. Không mở namespace platform chỉ vì một chart đang dùng một giá trị mặc định chưa được review.

### Đọc phạm vi hiệu lực liên quan cluster

Khi dùng project-scoped cluster, tài liệu hiện hành mô tả những destination có thể được bổ sung ngầm khi đánh giá. Cấu hình namespaces của cluster có liên quan tới độ rộng phạm vi đó.

Vì vậy một file chỉ có một destination chưa chắc đã biểu đạt toàn bộ phạm vi hiệu lực trong hệ thống dùng tính năng này. [Project-scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

## 6. Phân trách nhiệm resource ứng dụng và resource nền

| Lớp tài nguyên | Owner cần được chốt | Ví dụ trách nhiệm |
|---|---|---|
| Workload ứng dụng | Nhóm sản phẩm | Deployment, cấu hình ứng dụng, Service riêng |
| Namespace và chính sách nền | Platform hoặc owner đã được giao | Cấp namespace, quota, baseline policy |
| CRD/controller | Nhóm quản lý API dùng chung | Vòng đời API, nâng cấp operator và tương thích |
| Credential/tài sản dữ liệu chung | Owner chuyên trách tương ứng | Cấp, rotation, consumer và thu hồi |

Không mặc định nhóm nào cũng cần quyền CRD/ClusterRole vì một chart chứa các manifest đó. Tách gói nền tảng khỏi gói ứng dụng khi đó là ranh giới trách nhiệm thực tế.

### Nhiều consumer, một nguồn quản lý

Hai đội có thể cùng dùng một ingress controller hoặc một API do operator cung cấp. Điều này không yêu cầu hai Application cùng áp dụng cùng CRD hoặc cùng ConfigMap chung.

```text
Platform duy trì API/controller chung.
Catalog duy trì resource riêng của Catalog.
Billing duy trì resource riêng của Billing.
Các bên dùng hợp đồng tương thích đã được chốt.
```

Nếu hai Application render cùng group/kind/namespace/name trên cùng cluster, khác project không tạo hai object độc lập.

Argo CD có kiểm tra như `FailOnSharedResource` cho những tình huống được nhận diện theo cơ chế của nó, nhưng nó không thay một thiết kế ownership thống nhất. [FailOnSharedResource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

## 7. Ghép role với trách nhiệm, không chỉ tên đội

Một nhóm thường có nhiều vai trò vận hành:

| Vai trò | Phạm vi khởi đầu |
|---|---|
| Người quan sát | get app phù hợp |
| Người phát hành staging | get/sync app staging |
| Người phát hành production | Những app production được giao |
| Pipeline từng dịch vụ | Đúng app và action workflow cần |
| Owner policy | Sửa project qua nguồn quản trị được review |

Một người có thể thuộc nhiều nhóm, nhưng quyền hiệu lực phải là kết quả có chủ đích. Không coi một role staging nhỏ hơn tự thu hồi quyền admin/global khác của người đó.

### Không gộp quyền sửa ranh giới với quyền dùng ranh giới

Nhóm được sync ứng dụng không nhất thiết phải được sửa AppProject. Người được tạo một Application cũng không mặc định được mở mọi nguồn/đích/loại resource để Application đó chạy.

Nguồn AppProject nên có owner review rõ ràng và một đường phục hồi quản trị đã được chuẩn bị. Quyền sửa Git governance là một phần quan trọng của mô hình, tương tự quyền sửa trực tiếp object control plane.

### Logs và exec có thể cần owner riêng

Một production releaser chưa chắc cần terminal trong mọi Pod. Một nhóm hỗ trợ có thể chỉ cần logs. Đánh giá dữ liệu runtime, credential workload và phạm vi app trước khi thêm các quyền đó.

Project roles cung cấp cấu trúc policy/binding; chi tiết field có trong [Project Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/).

## 8. Một mẫu project cho nhóm và môi trường cụ thể

Ví dụ cho Catalog staging:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: catalog-staging
  namespace: argocd
  labels:
    platform.example.com/team: catalog
    platform.example.com/environment: staging
  annotations:
    platform.example.com/policy-owner: platform-governance
spec:
  description: Workload Catalog staging với phạm vi nguồn và đích riêng
  sourceRepos:
    - https://git.example.com/commerce/catalog-staging-config.git
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-staging
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
  roles:
    - name: observer
      groups:
        - org:catalog-observers
      policies:
        - p, proj:catalog-staging:observer, applications, get, catalog-staging/*, allow
    - name: releaser
      groups:
        - org:catalog-staging-releasers
      policies:
        - p, proj:catalog-staging:releaser, applications, get, catalog-staging/*, allow
        - p, proj:catalog-staging:releaser, applications, sync, catalog-staging/*, allow
```

Thay URL, server và group bằng giá trị thật đã được đăng ký. Allow-list chỉ là một baseline ví dụ; chart cần Job, ServiceAccount hoặc CR riêng phải được review theo nhiệm vụ, không mở mọi kind tự động.

Trong ví dụ, namespace được platform cấp trước, nên không mở resource cấp cluster để Application tự tạo Namespace.

### Production không chỉ là đổi label

Khi tạo `catalog-production`, phải review ít nhất:

```text
Nguồn được tin cậy cho production
Cluster/namespace thật
Group/automation được phát hành
Loại resource cần thiết
Quy trình Git và vận hành
Nguồn quản lý project và đường phục hồi
```

Subject project role phải đổi theo tên project mới. Đừng sao chép YAML rồi chỉ sửa metadata.name, để policy vẫn tham chiếu role/object của staging.

## 9. Kiểm soát namespace chứa Application và control plane

Trong ví dụ, Application CR ở `argocd` và do đường quản trị được kiểm soát tạo ra. Không suy rằng mọi nhóm đều nên có quyền kubectl tạo/sửa Application trực tiếp ở namespace đó.

Tài liệu xem quyền Kubernetes trực tiếp vào namespace control plane, đặc biệt quyền tạo/sửa Application, là quyền lực ở mức quản trị Argo CD. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

### Tự phục vụ khai báo cần thiết kế riêng

Nếu dùng Application ở namespace của đội, cần cấu hình phạm vi namespace được hệ thống cho phép và `sourceNamespaces` của AppProject, cùng Kubernetes RBAC và object identity trong Argo CD RBAC.

`sourceNamespaces` nói về nơi đặt Application CR. Nó không thay destination namespace của workload.

Không thêm namespace do tenant tự kiểm soát vào một project quản trị rộng rồi kỳ vọng các destination khác sẽ tự giữ ranh giới an toàn.

### Không mở destination vào control plane cho project sản phẩm

Một project có thể ghi vào namespace Argo CD có khả năng tác động những cấu hình/đối tượng quản trị. Tài liệu declarative setup lưu ý phạm vi này ở mức quản trị. [Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Nếu platform quản lý Argo CD bằng GitOps, dùng một đường quản trị riêng có nguồn và owner phù hợp, thay vì lẫn vào project workload thông thường.

## 10. Lab: hai nhóm và hai môi trường được biểu đạt riêng

Lab chỉ mô phỏng ranh giới bằng những object mới. Các namespace `red-dev-lab`, `blue-dev-lab`, `red-prod-lab` đã được cấp trên cluster thực hành. Tên prod trong lab không biến nó thành production thật.

Cần hai repository thực hành do các owner tương ứng kiểm soát, Argo CD ở `argocd`, group thử đã có claims phù hợp và không có global/project-scoped cấu hình bổ sung quyền ngoài ý định.

### 10.1. Ba project nhỏ

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: red-dev-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/red-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: red-dev-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: releaser
      groups:
        - org:red-dev-releasers
      policies:
        - p, proj:red-dev-lab:releaser, applications, get, red-dev-lab/*, allow
        - p, proj:red-dev-lab:releaser, applications, sync, red-dev-lab/*, allow
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: blue-dev-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/blue-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: blue-dev-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: releaser
      groups:
        - org:blue-dev-releasers
      policies:
        - p, proj:blue-dev-lab:releaser, applications, get, blue-dev-lab/*, allow
        - p, proj:blue-dev-lab:releaser, applications, sync, blue-dev-lab/*, allow
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: red-prod-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/red-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: red-prod-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: releaser
      groups:
        - org:red-prod-releasers
      policies:
        - p, proj:red-prod-lab:releaser, applications, get, red-prod-lab/*, allow
        - p, proj:red-prod-lab:releaser, applications, sync, red-prod-lab/*, allow
```

Thay nguồn/group bằng giá trị lab thật. Red dev/prod dùng chung repo trong bài để nhấn mạnh rằng tách project không thay quy trình bảo vệ nội dung Git giữa môi trường.

### 10.2. Chuẩn bị nguồn resource riêng

Repository Red có hai path:

| Path | ConfigMap | Namespace |
|---|---|---|
| environments/dev | red-settings | red-dev-lab |
| environments/prod | red-settings | red-prod-lab |

Repository Blue có path `environments/dev`, ConfigMap `blue-settings`, namespace `blue-dev-lab`.

Ví dụ manifest Red dev:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: red-settings
  namespace: red-dev-lab
data:
  team: red
  environment: dev
```

Hai nguồn còn lại dùng tên/namespace/data tương ứng trong bảng. Không để các path cùng render một object dùng chung ngoài ý định.

### 10.3. Application gắn đúng project

Mẫu Red dev:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: red-demo-dev
  namespace: argocd
spec:
  project: red-dev-lab
  source:
    repoURL: https://git.example.com/training/red-config.git
    targetRevision: main
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: red-dev-lab
```

Tạo các Application còn lại theo những giá trị rõ ràng:

| Application | Project | Repository | Path | Destination namespace |
|---|---|---|---|---|
| red-demo-dev | red-dev-lab | red-config | environments/dev | red-dev-lab |
| red-demo-prod | red-prod-lab | red-config | environments/prod | red-prod-lab |
| blue-demo-dev | blue-dev-lab | blue-config | environments/dev | blue-dev-lab |

Không bật automated sync trong lab để đọc từng operation. Người quản trị chuẩn bị project/app; người thử nhóm dùng quyền đã được cấp để review và sync đúng phạm vi.

### 10.4. Kiểm chứng ranh giới giữa nhóm và môi trường

Dưới danh tính chỉ thuộc group Red dev phù hợp, không phải admin:

```bash
argocd account get-user-info
argocd account can-i sync applications red-dev-lab/red-demo-dev
argocd account can-i sync applications blue-dev-lab/blue-demo-dev
argocd account can-i sync applications red-prod-lab/red-demo-prod
```

Kỳ vọng của thiết kế lab là chỉ dòng Red dev được cho phép. Nếu quyền khác xuất hiện, đọc tổng global/default/project/group policy trước khi tiếp tục.

Lặp kiểm chứng với danh tính Blue dev và Red prod theo ma trận. Không thực hiện sync bị cấm để thử; phép hỏi quyền không làm thay đổi workload.

### 10.5. Kiểm chứng source và destination policy

Trong phạm vi lab do quản trị kiểm soát, chuẩn bị bản thay đổi riêng cho Red dev:

- Đổi source sang repository Blue không được cho phép.
- Phục hồi source, rồi đổi destination sang namespace Blue.
- Phục hồi, rồi đổi destination sang namespace Red prod.

Mỗi lần chỉ đổi một yếu tố, không bật automated sync và không mở policy để chữa một kết quả từ chối có chủ đích. Đọc condition/message của Application rồi phục hồi cấu hình hợp lệ.

Ghi kết quả đúng lớp: RBAC của người yêu cầu và policy của Application là hai kiểm chứng khác nhau.

### 10.6. Hồ sơ kết quả

| Ranh giới | Bằng chứng cần có |
|---|---|
| Giữa Red và Blue | Người dùng không sync chéo; app không dùng repo/destination chéo |
| Giữa Red dev và Red prod | Group phát hành riêng; destination riêng; policy nguồn được giải thích |
| Ownership resource | ConfigMap đúng namespace/UID, không hai nguồn cùng khai báo một object |
| Nguồn governance | Project live khớp manifest đã review |
| Giới hạn bài thử | Chưa chứng minh network/data/runtime isolation của cluster |

Sau thực hành, chỉ thu hồi những object lab đã được chốt ownership. Namespace được cấp trước hoặc tài sản chung không tự trở thành thứ được phép xóa khi dọn Application.

## 11. AppProject không thay toàn bộ cơ chế phân tách tenant

AppProject là một phần của ranh giới ở control plane GitOps. Runtime còn cần những chính sách khác theo yêu cầu chia sẻ cluster:

| Lớp | Ví dụ trách nhiệm |
|---|---|
| Kubernetes API | RBAC của người/ServiceAccount/credential thực thi |
| Mạng | Chính sách kết nối giữa workload theo CNI hỗ trợ |
| Tài nguyên tính toán | Quota và giới hạn tài nguyên phù hợp |
| Pod/runtime | Admission, service account và quyền container |
| Dữ liệu | Volume, credential, backup và consumer |
| Control plane phân phối | Nguồn tin cậy, quyền quản trị và phạm vi instance |

Kubernetes multi-tenancy mô tả nhiều lớp cần được phối hợp; namespace hoặc một nhóm ứng dụng không tự giải quyết mọi khía cạnh cô lập. [Kubernetes Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

### Cùng project hay khác project không tự quyết định networking

Hai Application khác project vẫn có thể chạy workload trên cùng cluster. Nếu cần ngăn kết nối giữa nhóm, phải có thiết kế network/runtime tương ứng và kiểm chứng riêng.

Cũng không suy rằng một namespace riêng bảo vệ mọi credential hoặc tài sản ngoài cluster mà workload có thể truy cập.

### Khi yêu cầu vượt khả năng của một ranh giới logic

Nếu các nhóm có mức tin cậy hoặc yêu cầu quản trị/cô lập khác đáng kể, xem lại kiến trúc instance/cluster và credential, thay vì tiếp tục thêm nhiều ngoại lệ vào một AppProject chung.

Đây là quyết định kiến trúc dựa trên yêu cầu thực tế. Không phải mọi nhóm đều cần một instance riêng, nhưng một danh sách project dài cũng không tự chứng minh một control plane dùng chung đáp ứng mọi ranh giới mong muốn.

## 12. Chuẩn hóa project mà vẫn giữ phạm vi cụ thể

Khi số nhóm tăng, có thể dùng template/generator quản trị để tạo project từ ma trận đã chốt. Kết quả render vẫn cần những giá trị nguồn/đích/role cụ thể và được review.

Những điều kiện nên kiểm tra trong quy trình governance:

```text
Tên project và subject role khớp nhau.
Nguồn và destination đúng nhóm/môi trường.
Không vô tình mở control plane cho project sản phẩm.
Loại resource cấp cluster có lý do và owner.
Role không bị mở wildcard ngoài nhu cầu.
Application nhiều nguồn được kiểm kê đầy đủ.
Danh tính resource mong muốn không bị tranh giữa nhiều nguồn.
Có trường hợp phải được phép và phải bị từ chối.
```

Các kiểm tra phải gắn với yêu cầu thật. Một template chỉ sinh tên khác nhau nhưng giữ toàn bộ wildcard vẫn chưa tạo được ranh giới hữu ích.

### Giảm lặp không có nghĩa gom quyền

Dùng chung cách sinh policy hoặc quy tắc đặt tên giúp bảo trì. Nó không đòi mọi project có cùng mức quyền.

Nếu dùng global project, ghi rõ chính sách nào được kế thừa và kiểm chứng phạm vi hiệu lực. Khi sửa một policy chung, đánh giá các project/ứng dụng cùng chịu ảnh hưởng.

## 13. Chuyển giao ownership và kết thúc vòng đời nhóm/project

Khi dịch vụ đổi đội, không chỉ thay label team hoặc tên project. Cần chốt nguồn quản lý policy, repository, người/automation có quyền và chủ sở hữu resource/dữ liệu.

Một bảng bàn giao:

| Thành phần | Bên cũ | Bên mới | Bằng chứng hoàn tất |
|---|---|---|---|
| Nguồn ứng dụng | Owner/reviewer cũ | Owner/reviewer mới | Quyền và review Git |
| Application/project | Policy cũ | Policy mới | App hợp lệ và quyền đã kiểm chứng |
| Runtime resource | Nguồn quản lý cũ | Nguồn tiếp nhận | UID/dữ liệu/tracking và operation |
| Credential | Token/secret cũ | Đường cấp mới | Rotation/revoke đã thử |
| Tài nguyên dùng chung | Consumer cũ | Consumer tiếp tục | Hợp đồng và lifecycle cập nhật |

### Đổi project không tự di chuyển resource

Thay `spec.project` chọn chính sách mới cho Application. Nó không tự chuyển workload sang namespace/cluster khác và không di chuyển dữ liệu.

Project mới phải cho phép những nguồn, destination và loại resource cần thiết. Nếu đồng thời migration nơi chạy, lập kế hoạch resource/dữ liệu riêng.

### Thu hẹp sau khi có đường tiếp nhận

Khi bỏ quyền của đội cũ, kiểm chứng đội mới thực hiện được nhiệm vụ cần thiết và credential cũ đã được xử lý. Không mở lại mọi quyền cũ nếu một bước kiểm chứng thất bại; tìm đúng phụ thuộc còn thiếu.

Khi thu hồi một project, kiểm kê Application và resource còn tồn tại, tài sản dùng chung và dữ liệu cần giữ. Xóa file policy khỏi Git không phải bằng chứng tài sản và trách nhiệm đã kết thúc.

## 14. Kết quả cần đạt

Bạn cần chọn được ranh giới project theo trách nhiệm chung, tách môi trường khi chính sách khác nhau và nối nguồn/đích/loại resource với owner rõ ràng.

Một thiết kế đạt yêu cầu có cả quyền phát hành hợp lệ lẫn các trường hợp chéo nhóm/chéo môi trường bị chặn. Khi được quản lý bằng nguồn governance và phối hợp với chính sách Kubernetes, AppProject giúp nhiều nhóm dùng GitOps chung mà phạm vi quyền và ownership vẫn có thể giải thích, review và kiểm chứng.