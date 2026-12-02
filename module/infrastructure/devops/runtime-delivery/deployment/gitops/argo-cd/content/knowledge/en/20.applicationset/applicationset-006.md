# Tùy biến source, destination và project theo tham số được kiểm soát

ApplicationSet có thể tạo nhiều Application dùng repository, path, revision, cluster, namespace hoặc AppProject khác nhau. Khả năng này hữu ích khi một chuẩn triển khai cần phục vụ nhiều nhóm và môi trường, nhưng các tham số ấy đồng thời quyết định phạm vi quyền của ứng dụng được sinh.

Một biểu thức như `project: '{{.project}}'` chỉ thay giá trị. Nó không tự kiểm tra ai có quyền chọn project đó. Tương tự, một destination render đúng YAML chưa chứng minh đội được phép triển khai tới nơi đó.

Bài thuộc chương **ApplicationSet** của module **DEVOPS_ARGO_CD**, hướng dẫn thiết kế tham số có nguồn quản lý rõ ràng, giữ quan hệ giữa source/destination/project và kiểm chứng Application cuối cùng trong luồng GitOps.

## 1. Ba nhóm field cần kiểm soát cùng nhau

Một Application có thể được mô tả bằng bộ lựa chọn:

```text
Project
+ nguồn cấu hình và revision
+ cluster/namespace đích
```

Ví dụ một bộ hợp lệ cho Red dev:

```yaml
project: red-dev
sourceRepo: https://git.example.com/teams/red-workloads.git
sourcePath: apps/catalog/overlays/dev
sourceRevision: main
destinationServer: https://kubernetes.default.svc
destinationNamespace: red-dev
```

Các tên `sourceRepo`, `sourcePath` và `destinationServer` ở đây là tham số của thiết kế bài, không phải field tự động có sẵn từ mọi generator.

### Ý nghĩa của từng nhóm

| Nhóm | Những lựa chọn thường gặp | Điều cần biết |
|---|---|---|
| source | repoURL, path/chart, targetRevision, values/overlay | Nguồn nào được đọc và render? |
| destination | server hoặc name, namespace | Resource sẽ được áp dụng vào đâu? |
| project | Tên AppProject của Application | Những giới hạn và role nào được áp dụng? |

Chỉ kiểm tra từng chuỗi thuộc một danh sách độc lập có thể chưa đủ. `red-dev` và `red-stage` đều là namespace hợp lệ trong hệ thống, nhưng ghép project dev với namespace stage có thể trái thiết kế.

### Kiểm soát một bộ quan hệ, không chỉ một tập giá trị

Một bảng ánh xạ được quản lý có thể quy định:

| Đội/môi trường | Project | Repo | Path | Namespace |
|---|---|---|---|---|
| Red/dev | red-dev | red-workloads.git | apps/catalog/overlays/dev | red-dev |
| Red/stage | red-stage | red-workloads.git | apps/catalog/overlays/stage | red-stage |

Khi thêm cluster, server cũng là một phần của mỗi hàng. Không tạo mọi tổ hợp từ các cột rồi coi chúng đều được cấp quyền.

## 2. Chọn mức tùy biến nhỏ nhất đáp ứng nhu cầu

Có ba cách thiết kế phổ biến:

| Cách | Trường hợp phù hợp | Quyền kiểm soát cần có |
|---|---|---|
| Cố định project/repo/đích, chỉ biến thiên app hoặc revision | Một nhóm trong một phạm vi ổn định | Hợp đồng đầu vào nhỏ, quyền sửa nguồn phù hợp |
| Cố định phần lớn field, chọn một profile đã cấp | Nhiều môi trường có ánh xạ rõ | Catalog profile do owner quản lý |
| Template cả project, source và destination | Bộ sinh do platform quản trị cho nhiều phạm vi | Kiểm soát toàn bộ nguồn tham số và kiểm tra kết quả |

Không cần template project nếu mỗi ApplicationSet chỉ phục vụ một project. Tách ApplicationSet theo ranh giới quyền thường làm việc review và phân quyền đơn giản hơn.

### Tham số của tenant khác catalog của platform

Một form tự phục vụ có thể chỉ cho người dùng chọn:

```json
{
  "application": "catalog",
  "profile": "red-dev",
  "revision": "<commit đã kiểm tra>"
}
```

Hệ thống quản trị đối chiếu profile được cấp để tạo bộ đầy đủ. Người dùng không được tự đổi `profile` thành một project bất kỳ rồi được tin cậy chỉ vì chuỗi có định dạng hợp lệ.

Tách rõ phần người dùng đề xuất, phần ánh xạ đã được cấp và phần kết quả cuối được controller tiêu thụ. Nếu các phần nằm chung repository, quyền review/merge phải giữ được ranh giới đó.

## 3. Xác định nguồn gốc và owner của tham số

Ví dụ luồng có kiểm soát:

```mermaid
flowchart TD
    A[Đội đề xuất app, profile và revision] --> B[Kiểm tra quyền dùng profile]
    C[Catalog do platform quản lý] --> B
    B --> D[Kiểm tra bộ source, destination, project]
    D --> E[Review và merge nguồn được bảo vệ]
    E --> F[Generator đọc dữ liệu đã duyệt]
    F --> G[ApplicationSet render Application]
    G --> H[AppProject và quyền cluster kiểm tra phạm vi]
    H --> I[Đối soát workload]
```

Bảng ownership mẫu:

| Dữ liệu | Người có thể đề xuất | Người quyết định cuối |
|---|---|---|
| Revision workload của app đã đăng ký | Đội ứng dụng hoặc pipeline được giao | Reviewer/phê duyệt phát hành theo môi trường |
| Repository mới | Owner ứng dụng | Owner catalog và chính sách nguồn |
| Cluster/namespace mới | Đội có nhu cầu | Chủ quản đích và platform |
| Project mới hoặc chuyển project | Owner ứng dụng | Người quản trị project/phân quyền |
| Công thức template và generator scope | Platform | Owner cơ chế sinh Application |

Đây là thiết kế quy trình mẫu; Argo CD không tự tạo những vai trò nghiệp vụ này từ tên file hoặc tên nhánh.

### Một nhãn approved không tự là phê duyệt

Annotation hoặc field ghi ticket hữu ích để truy vết. Nếu chính người yêu cầu sửa được nó, field đó chưa chứng minh quyết định của người có thẩm quyền.

Điều kiện merge phải được thực thi ở hệ thống quản lý nguồn. Ví dụ GitHub có required reviews/checks và cấu hình bypass cần được đánh giá theo quyền thực tế. [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

## 4. Tùy biến source đúng loại nguồn

Với Git chứa manifest, Kustomize hoặc Helm chart trong repository:

```yaml
source:
  repoURL: '{{.sourceRepo}}'
  targetRevision: '{{.sourceRevision}}'
  path: '{{.sourcePath}}'
```

`sourcePath` trỏ tới nơi cấu hình ứng dụng được render. `sourceRevision` là revision của repository workload, không tự là revision mà Git generator đang theo dõi.

### Repository của generator và repository của Application có thể khác nhau

Ví dụ:

```text
Generator đọc: platform/deployment-catalog.git, nhánh main
Application đọc: teams/red-workloads.git, commit hoặc nhánh đã chọn
```

Git generator đọc dữ liệu để biết cần sinh app nào. Application source được repo-server dùng để tạo manifest của workload. Hai đường có mục đích, quyền đọc và dấu vết revision riêng.

Không đánh dấu một catalog commit đã được duyệt rồi suy rằng mọi commit workload mà nó tham chiếu cũng đã được duyệt.

### Git-hosted Helm chart và chart repository khác nhau

Nếu chart nằm trong Git, dùng Git URL và path tới chart. Nếu lấy chart trực tiếp từ Helm repository, dùng trường `chart` và `targetRevision` là phiên bản chart; không coi path Git là trường chọn chart tương đương.

Ví dụ cấu trúc Helm repository:

```yaml
source:
  repoURL: '{{.chartRepo}}'
  chart: '{{.chartName}}'
  targetRevision: '{{.chartVersion}}'
```

Các cấu trúc source được mô tả trong [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### Repository được cho phép chưa phải ACL theo path

AppProject giới hạn repository nguồn, nhưng không tự biến mỗi thư mục trong repository thành một phạm vi quyền độc lập. Nếu nhiều đội có thể sửa những path ảnh hưởng cùng ứng dụng, cần kiểm soát quyền Git, template path và kết quả render tương ứng.

Trong catalog, nên đối chiếu path đúng với app/profile, thay vì chỉ kiểm tra không rỗng. Giá trị được quote đúng vẫn có thể trỏ tới nguồn ngoài ý định.

### Revision cần được kiểm tra theo môi trường

Một nhánh như `main` tiếp tục thay đổi khi có commit mới. Một tag có thể cần chính sách bảo vệ riêng. Commit đầy đủ giúp xác định nguồn Git cụ thể nhưng vẫn cần kiểm tra commit tồn tại và đáp ứng điều kiện phát hành.

Với chart dependency, Kustomize remote base hoặc nhiều nguồn, cần biết các đầu vào thực tế đã được giải quyết ra sao. Pin một SHA không tự cố định mọi artifact hoặc dependency mà nguồn đó đọc.

## 5. Tùy biến destination mà không nhầm các namespace

Destination thường có dạng:

```yaml
destination:
  server: '{{.destinationServer}}'
  namespace: '{{.destinationNamespace}}'
```

Hoặc chọn cluster bằng tên đã đăng ký:

```yaml
destination:
  name: '{{.destinationName}}'
  namespace: '{{.destinationNamespace}}'
```

Chọn một cách xác định cluster cho cấu trúc Application; không điền cả name và server rồi suy rằng đó là phép kiểm tra hai điều kiện đồng thời.

### Cluster cần được đăng ký và có quyền thực thi phù hợp

Một URL render đúng không tự đăng ký cluster hoặc tạo credential. Cluster identity, kết nối, credential và quyền Kubernetes của Argo CD phải được quản trị ở lớp cấu hình cluster. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

Không đặt bearer token, kubeconfig hoặc credential chọn theo request vào file tham số thông thường.

### Namespace của Application khác namespace workload

Trong ví dụ bài:

```text
ApplicationSet CR: argocd
Application CR được sinh: argocd
Workload: red-dev hoặc red-stage
```

`destination.namespace` chỉ định nơi triển khai workload theo cơ chế của Application. Nó không chuyển Application CR ra khỏi control plane.

Nếu dùng tính năng quản lý Application ngoài control plane, phải xét thêm namespace scope/sourceNamespaces theo mô hình đó; không suy từ destination workload rằng feature đã được bật.

### Namespace trong manifest có thể đã được đặt sẵn

Destination namespace không tự viết lại mọi `metadata.namespace` đã có trong manifest nguồn. Khi chọn profile dev/stage, phải render và đọc namespace thật của resource.

Một overlay stage trỏ tới namespace dev vẫn là dữ liệu cần phát hiện, dù tên Application có chữ stage. AppProject cần kiểm tra resource theo phạm vi cho phép, đồng thời pipeline nên báo sai mapping trước khi sync.

### CreateNamespace không thay quyết định cấp namespace

Bài chuẩn bị namespace trước. Nếu bật tự tạo namespace ở thiết kế khác, cần xác định ai được cấp namespace nào và policy metadata/quota đi cùng.

Không coi một biến `destinationNamespace` tự do kết hợp CreateNamespace là quy trình cấp phát đã được kiểm soát.

## 6. Tùy biến project là tùy biến ranh giới chính sách

`template.spec.project` chọn AppProject cho Application:

```yaml
spec:
  template:
    spec:
      project: '{{.project}}'
```

AppProject xác định những giới hạn ứng dụng và role liên quan. Vì vậy người có thể tác động tham số project có thể tác động project mà Application được sinh sẽ sử dụng.

Tài liệu ApplicationSet yêu cầu quản trị viên kiểm soát nguồn của generator khi project không được cố định trong template. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

### Tên có prefix đúng chưa chứng minh được cấp quyền

Kiểm tra project bắt đầu bằng `red-` không đủ thay một danh mục profile được phê duyệt. Một project mới tên phù hợp nhưng có destination hoặc loại resource rộng hơn vẫn làm thay đổi ranh giới.

Review cả policy của project và ai được sửa project. Dữ liệu catalog đúng hôm nay có thể dẫn tới quyền khác sau khi policy project đổi.

### Không fallback về default để che dữ liệu thiếu

Với project bắt buộc, nên để lỗi thiếu tham số được phát hiện. Không tự dùng `default` khi key project mất hoặc không tìm thấy ánh xạ.

Fallback có thể làm một lỗi catalog trở thành lựa chọn project ngoài ý định. Nếu có profile mặc định hợp lệ, định nghĩa nó rõ trong hợp đồng và kiểm tra như một lựa chọn được cấp.

### templatePatch không dùng để chuyển project

Tài liệu không hỗ trợ thay `spec.project` qua templatePatch. Đặt project ở template phù hợp và kiểm soát nguồn giá trị tại đó. [Templates — Template Patch](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch).

Điều này không làm những field source/destination biến thiên trở nên tự an toàn. Vẫn cần kiểm tra chúng trong bộ cuối cùng.

## 7. Phân biệt API Argo CD và đường quản trị Kubernetes

Có ít nhất hai đường ghi khác nhau:

| Đường | Lớp quyền đầu vào chính |
|---|---|
| UI/CLI/API Argo CD tạo ApplicationSet | Argo CD RBAC và kiểm tra của API |
| GitOps quản trị hoặc kubectl ghi ApplicationSet CR | Kubernetes authorization/admission của danh tính ghi |

Cấp quyền trên một đường không tự tương đương quyền trên đường còn lại.

### API có giới hạn với project được templated

Mã server hiện hành từ chối ApplicationSet có project chứa biểu thức template trong bước validation API. Đường Generate của API cũng gọi bước validation này; vì vậy `argocd appset generate` không nên được coi là chắc chắn preview được manifest project động trong mọi bản cài. [ApplicationSet API implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/applicationset/applicationset.go).

Đây là điểm cần kiểm tra theo phiên bản, không phải lý do cấp thêm quyền ghi Kubernetes cho tenant để lách quy tắc API.

Trong ví dụ project động của bài, platform quản trị CR qua nguồn Kubernetes đã được ủy quyền trong lab riêng. Người dùng thông thường không được giao quyền sửa ApplicationSet hoặc project tùy ý.

### Giữ lựa chọn cố định project khi cần phân quyền API đơn giản

Một ApplicationSet có project cố định thường dễ nối với policy `applicationsets` theo project hơn. Tài liệu RBAC giải thích quyền tạo ApplicationSet có thể dẫn tới tạo Application qua bộ sinh. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

Khi không cần project động, có thể tạo một bộ sinh cho red-dev và một bộ sinh cho red-stage. Cấu hình dài hơn chút nhưng ranh giới và quyền review có thể rõ hơn.

### Kubernetes RBAC cần được xem riêng

Quyền create/update/patch ApplicationSet, AppProject hoặc cấu hình Argo CD qua Kubernetes phải thuộc đúng danh tính quản trị. Không suy từ việc người dùng thiếu quyền API Argo CD rằng họ không có đường sửa CR.

Kubernetes áp dụng Role/ClusterRole và binding theo cơ chế riêng. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

## 8. Catalog mẫu do platform sở hữu

Ví dụ dùng repository catalog riêng:

```text
platform/deployment-catalog.git
  approved/
    red/
      dev/
        catalog.json
      stage/
        catalog.json
```

Hai file được review bởi owner của catalog/phạm vi đích. Đội ứng dụng gửi đề xuất theo quy trình, không có direct push không kiểm soát vào nhánh mà generator theo dõi.

File dev:

```json
{
  "id": "red-catalog-dev",
  "application": "catalog",
  "environment": "dev",
  "project": "red-dev",
  "sourceRepo": "https://git.example.com/teams/red-workloads.git",
  "sourcePath": "apps/catalog/overlays/dev",
  "sourceRevision": "main",
  "destinationServer": "https://kubernetes.default.svc",
  "destinationNamespace": "red-dev"
}
```

File stage:

```json
{
  "id": "red-catalog-stage",
  "application": "catalog",
  "environment": "stage",
  "project": "red-stage",
  "sourceRepo": "https://git.example.com/teams/red-workloads.git",
  "sourcePath": "apps/catalog/overlays/stage",
  "sourceRevision": "main",
  "destinationServer": "https://kubernetes.default.svc",
  "destinationNamespace": "red-stage"
}
```

Các URL là ví dụ và phải thay bằng nguồn thật. `main` chỉ giúp lab dễ quan sát; môi trường cần phát hành có thể yêu cầu commit hoặc version được duyệt theo chính sách.

### Đây là dữ liệu có thẩm quyền, không phải form tùy ý

Catalog đã chứa bộ giá trị đầy đủ. Người duyệt phải kiểm tra quan hệ của chúng, không chỉ định dạng JSON.

Nếu chuyển sang tự phục vụ bằng profile, bộ đầy đủ được lấy từ ánh xạ do platform quản lý. Đừng cho request của đội ghi đè lại các field vừa được lấy từ profile.

### Hợp đồng kiểm tra mẫu

```text
- Chỉ có các key đã định nghĩa, kiểu string đúng và không bỏ key bắt buộc.
- id duy nhất, hợp lệ và khớp ứng dụng/môi trường đã đăng ký.
- profile Red/dev chỉ dùng bộ project/repo/path/server/namespace Red/dev.
- revision tồn tại và đáp ứng điều kiện của môi trường.
- Số Application trong tập sau thay đổi nằm trong mức được cấp.
- Source không bổ sung công cụ hoặc đầu vào ngoài danh mục ngoài ý định.
```

Đây là các điều kiện cần triển khai tại CI/đường quản trị của catalog; bản thân Git file generator không tự biến chúng thành chính sách nghiệp vụ.

## 9. ApplicationSet sử dụng bộ tham số đã duyệt

Ví dụ đọc các file JSON ở đúng hai mức thư mục của Red:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: red-controlled-deployments
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/platform/deployment-catalog.git
        revision: main
        files:
          - path: approved/red/*/*.json
  template:
    metadata:
      name: '{{.id}}'
      labels:
        owner-team: red
        environment: '{{.environment}}'
    spec:
      project: '{{.project}}'
      source:
        repoURL: '{{.sourceRepo}}'
        targetRevision: '{{.sourceRevision}}'
        path: '{{.sourcePath}}'
      destination:
        server: '{{.destinationServer}}'
        namespace: '{{.destinationNamespace}}'
```

Ví dụ không bật automated sync. Nó sinh Application để quan sát rồi đồng bộ có chủ đích trong lab. Thiết kế thực tế có thể chọn automated sync sau khi review đường promotion và quyền thay revision.

### missingkey=error không phải enum hay authorization

Nếu thiếu sourcePath, template có thể báo lỗi. Nếu sourcePath tồn tại nhưng chỉ tới path sai, cấu hình này chưa tự biết lựa chọn đó ngoài hợp đồng.

Go template giúp render và báo lỗi lookup theo tùy chọn; không tự kiểm tra quyền của người đã commit dữ liệu. [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### Kiểm tra pattern của Git generator trên bản cài

Cấu trúc lab chỉ có dev/stage với pattern một cấp môi trường. Xem tập file thực được match và Application được sinh, nhất là khi bản cài dùng tùy chọn globbing khác.

Thêm một file mới trong phạm vi generator có thể thêm Application. Xóa/di chuyển file có thể làm Application rời tập mong muốn. Phạm vi đường dẫn cũng là một phần của thay đổi cần review.

### Không mặc định label owner chứng minh quyền sở hữu

Label `owner-team: red` do template cố định giúp theo dõi, nhưng không thay authorization. Template hoặc policy mapping bị sửa sai vẫn có thể tạo app mang label Red mà nhắm tới nơi khác.

Quyền sở hữu phải được nối với catalog, project, nguồn workload và quyền ở đích.

## 10. Credential của generator cần được đánh giá riêng

Nếu Git generator cần credential để đọc repository và project trong template có biểu thức, tài liệu yêu cầu repository dùng cho đường đó được đăng ký theo dạng không gắn project cụ thể. Không mặc định repository credential gắn red-dev sẽ được dùng để đọc catalog cho project động. [Git Generator — Repository credentials for ApplicationSets](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#repository-credentials-for-applicationsets).

Quản trị viên cấp quyền đọc đúng repository catalog bằng cơ chế của bản cài; không nhúng credential vào JSON. Đánh giá riêng repository workload và project sau render theo cấu hình credential thực tế.

### Quyền đọc nguồn không thay source policy

Credential trả lời thành phần Argo CD có đọc được repo hay không. AppProject/source policy trả lời ứng dụng có được dùng nguồn tương ứng hay không. Hai kết quả cần được kiểm tra riêng.

Nếu repository đọc được nhưng bị policy chặn, sửa mapping hoặc đề xuất policy đúng quy trình. Không mở mọi source chỉ để che lỗi credential hoặc project.

### Không bỏ qua các giới hạn liên quan templated project

Tài liệu Git generator cũng nêu giới hạn signature verification khi project được templated. Vì vậy không coi việc source workload có cơ chế xác minh ở thiết kế khác là bằng chứng catalog động đã tự có cùng lớp xác minh. Kiểm tra khả năng đúng phiên bản và mô hình nguồn đang dùng.

Để giảm nhu cầu credential không gắn project hoặc giảm độ rộng catalog, có thể chọn thiết kế project cố định nếu nó đáp ứng bài toán.

## 11. AppProject giới hạn từng bộ nguồn và đích

Hai project lab:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: red-dev
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/teams/red-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: red-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: red-stage
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/teams/red-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: red-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Chúng cho phép lab ConfigMap ở đúng namespace; namespace được cấp trước. AppProject là lớp giới hạn source/destination/resource của Application. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### Mỗi hàng destination là một cặp

Không tách danh sách server và namespace rồi suy mọi tổ hợp đều được phép. Trong ví dụ mỗi project chỉ có một cặp rõ ràng để quan sát.

Nếu môi trường có project-scoped cluster hoặc chính sách toàn cục, kiểm kê cả cấu hình liên quan khi đánh giá quyền hiệu lực; không chỉ đọc một đoạn destinations được trích ra.

### Project không biết người đề xuất có được chọn nó không

Một Application ở red-stage dùng project red-stage, source và destination đều hợp lệ có thể vượt qua policy của chính project ấy. Điều này không tự chứng minh người tạo request được phép chọn môi trường stage.

Do đó cần kiểm tra quyền dùng profile trước khi dữ liệu vào nguồn generator. AppProject và quyền sửa catalog cùng bảo vệ một thiết kế, mỗi lớp trả lời câu hỏi khác nhau.

### Đánh giá quyền quản trị project

Thay policy project có thể làm quyền của cả tập app thay đổi mà template không đổi. Quyền sửa AppProject, source registry, cluster registry và binding phải thuộc đúng owner.

Không xử lý một yêu cầu app mới bằng cách mở wildcard repo/cluster/resource cho project rồi bỏ quên sau khi sự cố hết.

## 12. Nhiều source cần kiểm soát toàn bộ tập đầu vào

Nếu chuyển từ `source` sang `sources`, phải kiểm tra từng nguồn. Một app có thể kết hợp chart và values từ repo khác; dữ liệu values cũng tác động manifest cuối.

Khi `sources` được dùng, Argo CD bỏ qua field `source` dạng số ít. Không sửa `source.repoURL` rồi kết luận nguồn hiệu lực đã được đổi nếu Application vẫn có sources. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

### Hợp đồng source cần nêu cả vai trò

Ví dụ thiết kế có thể quy định:

```text
Nguồn 1: chart đã được cấp, version cụ thể
Nguồn 2: repo values Red, revision đã duyệt, ref cố định
Không thêm nguồn thứ ba qua request thông thường
```

Kiểm tra URL, revision, ref, path và kết quả render của cả tập. Việc chỉ một source tạo manifest trực tiếp không làm nguồn values trở thành dữ liệu không có ảnh hưởng.

### Không dùng templatePatch tùy ý thay nguyên bộ source từ input thô

Nếu cần danh sách động, serialize/escape đúng kiểu và xác thực schema/phạm vi trước. `toJson` giúp biểu diễn chuỗi/cấu trúc, nhưng không tự quyết định nguồn được phép.

Đừng để một field `customPatch` do người dùng nhập có thể ghi đè source/destination rộng hơn hợp đồng mà reviewer đang nghĩ mình phê duyệt.

## 13. Kiểm tra kết quả cuối và các đường từ chối

Trước thay đổi, lập inventory theo Application:

```text
Tên và namespace Application:
Project cuối:
Mọi source hiệu lực, revision và path/chart:
Destination cluster đã giải quyết và namespace:
Namespace thật/loại resource sau render:
Owner nguồn catalog, template và workload:
Sync policy và thay đổi lifecycle:
```

So sánh tập trước/sau: app mới, app bị loại, app đổi project, đổi source hoặc đổi destination. Không chỉ so vài dòng template.

### Kiểm tra dựa trên quan hệ

Một pipeline có thể thực hiện:

1. Xác minh schema và danh tính người có quyền sửa path/request.
2. Nối request với profile được cấp; từ chối profile không thuộc phạm vi.
3. Kiểm tra toàn bộ bộ project/source/destination khớp catalog.
4. Kiểm tra revision và render Application bằng cơ chế tương thích phiên bản.
5. Render workload để đọc resource identity, loại resource và namespace thật.
6. Đối chiếu policy hiệu lực và xuất diff cuối cho reviewer.

Nếu cần chặn đường ghi Kubernetes hợp lệ ngoài CI, dùng admission policy được thiết kế đúng phạm vi. Kubernetes có cơ chế ValidatingAdmissionPolicy khai báo điều kiện tại admission; không tự biết mọi quan hệ nghiệp vụ nếu chưa được biểu diễn trong policy/dữ liệu. [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

### Ma trận từ chối mẫu

| Đầu vào thử | Lớp mong đợi phát hiện |
|---|---|
| Project không nằm trong profile được cấp | Kiểm tra quyền dùng profile/catalog |
| red-dev ghép destination red-stage | Kiểm tra bộ mapping; project cũng cần từ chối đích ngoài phạm vi |
| Repo khác dù path giống | Source mapping và AppProject source policy |
| Path khác trong repo đã cho phép | Hợp đồng path/render checks, không dựa vào repo allowlist đơn lẻ |
| Revision không tồn tại | Kiểm tra nguồn trước merge hoặc lỗi đọc nguồn khi reconcile |
| Manifest dev ghi namespace stage | Render checks và chính sách resource/destination |
| Thêm file ngoài số app được cấp | Kiểm tra toàn bộ tập kết quả |
| Tenant sửa template/project trực tiếp | Quyền quản trị nguồn/Kubernetes phù hợp |

Mỗi phép thử nên có kết quả mong đợi tại một lớp cụ thể. Một lỗi mạng hoặc credential không chứng minh project đã chặn đúng mapping.

## 14. Lab: hai profile, hai project và cùng ứng dụng catalog

Lab dùng instance thực hành riêng, namespace workload `red-dev` và `red-stage` đã được cấp. Platform là owner của CR ApplicationSet có project động và toàn bộ catalog được generator đọc.

Chuẩn bị project phần 11, catalog phần 8 và ApplicationSet phần 9. Thay URL thống nhất; không dùng repository hoặc tài nguyên đang thuộc bài triển khai khác.

### 14.1. Nguồn workload tối thiểu

Repository Red chứa:

```text
apps/catalog/overlays/dev/configmap.yaml
apps/catalog/overlays/stage/configmap.yaml
```

Manifest dev:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: red-dev
data:
  environment: dev
  release: lab-v1
```

Manifest stage:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: red-stage
data:
  environment: stage
  release: lab-v1
```

Đây là hai thư mục YAML thông thường của lab, chưa cần Kustomize file. Nếu tổ chức dùng Kustomize/Helm, chuẩn bị nguồn tương ứng và kiểm tra namespace sau render.

### 14.2. Quan sát render theo đường hỗ trợ

Với project động, không mặc định CLI Generate sẽ qua validation API như đã giải thích. Có thể dùng công cụ render phù hợp đã được kiểm chứng trong CI hoặc controller lab cô lập để quan sát kết quả.

Trong lab này, platform tạo CR qua nguồn quản trị Kubernetes đã được cấp; Application không có automated sync. Đây là bước tạo đối tượng trong lab để xem kết quả controller, chưa phải triển khai workload.

Kiểm tra:

```bash
kubectl get applicationset red-controlled-deployments -n argocd -o yaml
kubectl get application red-catalog-dev -n argocd -o yaml
kubectl get application red-catalog-stage -n argocd -o yaml
```

Đối chiếu bảng:

| Application | Project | Source path | Destination namespace |
|---|---|---|---|
| red-catalog-dev | red-dev | apps/catalog/overlays/dev | red-dev |
| red-catalog-stage | red-stage | apps/catalog/overlays/stage | red-stage |

Cả hai phải dùng repo workload Red và cluster server đã cấp. Đọc condition thực tế nếu thiếu app hoặc generator báo lỗi; không mở thêm quyền trước khi biết lớp nào lỗi.

### 14.3. Đồng bộ baseline có chủ đích

Với danh tính lab có quyền đọc/sync đúng hai Application, xem nguồn/diff rồi thực hiện:

```bash
argocd app get red-catalog-dev --refresh
argocd app sync red-catalog-dev
argocd app wait red-catalog-dev --sync --health --timeout 180
argocd app get red-catalog-stage --refresh
argocd app sync red-catalog-stage
argocd app wait red-catalog-stage --sync --health --timeout 180
```

Người có quyền Kubernetes đọc hai ConfigMap:

```bash
kubectl get configmap catalog-settings -n red-dev -o yaml
kubectl get configmap catalog-settings -n red-stage -o yaml
```

Đối chiếu namespace, data và tracking thực tế. Tên ConfigMap giống nhau ở hai namespace không phải cùng một object.

### 14.4. Thử mapping sai ngoài baseline

Trước hết, gửi một đề xuất thử ghép project red-dev với destination red-stage qua đường kiểm tra catalog. Kỳ vọng check quan hệ thất bại trước merge.

Nếu cần quan sát lớp AppProject riêng, quản trị lab tạo bản thử mang tên riêng và nguồn catalog thử đã được giới hạn. Không sửa bản baseline và không bật auto-sync. Đọc lỗi đích không được phép mà không mở rộng project.

Để kiểm tra quyền chọn project, thử một request mà người đề xuất không được dùng profile stage. Nó phải bị từ chối ở đường cấp profile, kể cả bộ red-stage tự nó hợp lệ với AppProject.

Không dùng việc project chặn một tuple sai để suy rằng mọi lựa chọn project hợp lệ đã được phân quyền cho người đề xuất.

### 14.5. Kiểm tra phương án project cố định

Nếu cần trải nghiệm API/CLI theo project, tạo một thiết kế riêng chỉ đọc file Red/dev và cố định `project: red-dev`; không đồng thời quản lý cùng Application với bản project động.

Với manifest project cố định và phiên bản hỗ trợ, CLI có thể dùng lệnh Generate theo quyền đã cấp:

```bash
argocd appset generate red-dev-fixed.yaml -o yaml
```

Lệnh preview vẫn phụ thuộc khả năng, kết nối và quyền của bản cài. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

So sánh độ rõ ràng của quyền và cách quản trị hai thiết kế trước khi chọn mô hình cho production.

## 15. Điều tra lỗi và thay đổi phạm vi đang chạy

| Quan sát | Điều cần xác minh |
|---|---|
| Render ra repo/path ngoài ý định | Nguồn tham số, mapping và override/templatePatch hiệu lực |
| Catalog đọc được nhưng workload repo lỗi | Credential/permission của hai đường nguồn riêng |
| API từ chối project template | Validation API và mô hình project động của phiên bản |
| AppProject từ chối repository | Repo cuối cùng, project cuối cùng và source policy |
| Destination đúng tên nhưng sai cluster | Cách giải quyết name/server và registry cluster |
| App ở dev nhưng resource chỉ stage | Namespace thật trong manifest/overlay |
| Project cho phép nhưng người yêu cầu không nên được chọn | Đường cấp profile và quyền sửa nguồn generator |
| Chuyển repo/project rồi app lỗi quyền | Credential scope và policy của bộ lựa chọn mới |
| App mới và cũ cùng quản lý resource | Danh tính Application/resource và thay đổi nguồn quản lý |

### Đổi destination không phải tự động di chuyển tài nguyên

Đổi namespace hoặc cluster đích có thể làm tập resource mong muốn thay đổi danh tính. Không coi thao tác này tự sao chép dữ liệu, dọn đích cũ hoặc chuyển consumer.

Kiểm kê resource/data, ownership, operation đang chạy và cách giữ/dọn tài nguyên cũ. Nếu có StatefulSet/PVC, migration dữ liệu là phần công việc riêng với điều kiện phục hồi rõ ràng.

### Đổi project ảnh hưởng quyền liên quan

Ngay cả khi resource không đổi, project mới có thể có source/destination/resource policy khác, role khác hoặc credential có phạm vi khác. Kiểm tra cả quyền thao tác của người vận hành sau chuyển.

Không chuyển tạm sang project rộng để “qua sync” rồi quên xem lại nguồn Git đang mô tả gì.

### Đổi tên hoặc bỏ file còn liên quan lifecycle

Nếu tên Application được sinh đổi hoặc file rời phạm vi generator, controller có thể xử lý tập Application khác. Tác động xóa còn phụ thuộc chính sách ApplicationSet và quan hệ ownership/finalizer; không được suy từ việc manual sync đang bật hay prune đang tắt. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Xem diff tập Application trước khi merge thay đổi catalog. Khi cần phục hồi, sửa nguồn có thẩm quyền và kiểm tra cả desired state lẫn tài nguyên live.

## 16. Kết quả cần đạt

Bạn cần phân biệt tham số làm thay đổi dữ liệu triển khai với tham số làm thay đổi phạm vi quyền. Source, destination và project phải được kiểm tra như một bộ lựa chọn gắn với owner/profile, không chỉ là những chuỗi render được.

Một thiết kế đạt yêu cầu có nguồn tham số được quản lý, quyền chọn profile rõ ràng, AppProject phù hợp, credential được cấp đúng đường và bằng chứng Application cuối cùng. Khi cần project động, hãy quản trị toàn bộ nguồn sinh theo mức quyền của nó; khi project cố định đáp ứng nhu cầu, dùng ranh giới đơn giản đó để giảm công việc vận hành.