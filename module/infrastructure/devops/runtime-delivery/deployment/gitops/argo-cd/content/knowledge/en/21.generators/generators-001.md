# Sử dụng List generator cho tập tham số tường minh

List generator phù hợp khi bạn biết trước những Application cần tạo và muốn khai báo từng bộ tham số ngay trong manifest ApplicationSet. Mỗi element mô tả một lựa chọn cụ thể như ứng dụng, môi trường, revision hoặc namespace; template dùng bộ dữ liệu đó để tạo một Application.

Ưu điểm của cách này là dễ nhìn, dễ review và không phụ thuộc việc khám phá thư mục hay cluster để xác định tập ứng dụng. Đổi lại, người quản lý phải cập nhật danh sách khi có thêm hoặc bớt lựa chọn.

Bài thuộc chương **Generators** của module **DEVOPS_ARGO_CD**, hướng dẫn viết List generator, nối tham số với template, kiểm tra số lượng/danh tính Application và thực hành thay đổi tập khai báo trong GitOps.

## 1. Mỗi element là một bộ tham số hoàn chỉnh

Ví dụ dữ liệu:

```yaml
list:
  elements:
    - application: catalog
      environment: dev
      namespace: list-lab-dev
    - application: catalog
      environment: stage
      namespace: list-lab-stage
```

Có hai element, mỗi element chứa ba key. Với một template hợp lệ và không có bộ lọc loại bớt, dự kiến có hai Application tương ứng.

Đừng đọc danh sách này thành “mọi ứng dụng nhân với mọi môi trường”. Các cặp catalog/dev và catalog/stage đã được viết tường minh.

```mermaid
flowchart LR
    A[Element catalog dev] --> T[Template dùng chung]
    B[Element catalog stage] --> T
    T --> D[Application list-catalog-dev]
    T --> S[Application list-catalog-stage]
```

### Tên key do thiết kế lựa chọn

`application`, `environment` và `namespace` không phải những field bắt buộc có sẵn của List generator. Bạn có thể đặt key phù hợp rồi tham chiếu đúng tên trong template.

Không cần khai báo key `cluster` hoặc `url` nếu template không dùng chúng. Các ví dụ List đời cũ thường dùng hai tên ấy; cấu trúc hiện hành hỗ trợ những key khác cho bộ tham số. [List Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/).

### Có tên key chưa có nghĩa field Application đã nhận giá trị

Element có `namespace: list-lab-dev` không tự chuyển namespace đích. Cần có biểu thức sử dụng nó tại `template.spec.destination.namespace`.

Tương tự, một key `revision` không tự đổi source revision nếu template vẫn ghi giá trị cố định.

## 2. Khi nào nên chọn List?

List phù hợp với tập đích nhỏ hoặc được quyết định thủ công: vài môi trường lab, một nhóm cluster đã cấp hoặc các trường hợp ngoại lệ cần hiển thị rõ.

| Nhu cầu | Mức phù hợp của List |
|---|---|
| Hai môi trường đã biết, mỗi môi trường có path riêng | Phù hợp, khai báo từng hàng rõ ràng |
| Một số cặp app/đích được phê duyệt riêng | Phù hợp, tránh sinh mọi tổ hợp |
| Tự phát hiện mọi thư mục mới trong Git | Cần đánh giá Git generator |
| Tự chọn cluster theo registry/label | Cần đánh giá Cluster generator |
| Mọi tổ hợp hai tập dữ liệu | Cần đánh giá Matrix hoặc cấu trúc kết hợp phù hợp |
| Hàng trăm hàng giống nhau phải cập nhật lặp lại | Có thể cần nguồn dữ liệu hoặc generator khác |

### Tường minh giúp review nhưng không tự bảo đảm đúng

Người review nhìn thấy từng phần tử là một lợi thế. Tuy nhiên, danh sách vẫn có thể có path sai, namespace ngoài phạm vi hoặc tên Application trùng.

Cần kiểm tra giá trị và tập kết quả, không chỉ nhìn số dòng YAML.

### List không tự khám phá hoặc cấp phát cluster

Một element ghi server URL không tạo cluster trong registry Argo CD, không tạo kubeconfig và không cấp quyền Kubernetes. Đích cần được đăng ký và có quyền thực thi theo mô hình bản cài.

Trong bài thực hành, cả hai môi trường dùng cluster nội bộ đã có và namespace được chuẩn bị trước.

## 3. Manifest đầy đủ cho hai môi trường

Ví dụ sau dùng Go template và các tham số chuỗi để dễ theo dõi:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: explicit-list-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - application: catalog
            environment: dev
            destinationNamespace: list-lab-dev
            sourcePath: apps/catalog/dev
            revision: main
          - application: catalog
            environment: stage
            destinationNamespace: list-lab-stage
            sourcePath: apps/catalog/stage
            revision: main
  template:
    metadata:
      name: 'list-{{.application}}-{{.environment}}'
      labels:
        lesson: explicit-list
        environment: '{{.environment}}'
        owner-team: platform-lab
    spec:
      project: list-generator-lab
      source:
        repoURL: https://git.example.com/training/list-generator-labs.git
        targetRevision: '{{.revision}}'
        path: '{{.sourcePath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.destinationNamespace}}'
```

Thay repoURL bằng nguồn thật. Chuẩn bị project, namespace và source tương ứng theo lab trước khi sử dụng. Ví dụ không bật automated sync.

### Field cố định và field biến thiên

| Field | Nguồn giá trị trong ví dụ |
|---|---|
| Application name | Ghép application và environment của element |
| Project | Cố định list-generator-lab |
| Repository | Cố định repository lab |
| targetRevision | revision của element |
| source.path | sourcePath của element |
| destination.server | Cố định cluster nội bộ |
| destination.namespace | destinationNamespace của element |

Việc giữ project/repo/server cố định làm phạm vi bài rõ ràng. Nếu cần cho các field ấy biến thiên, phải quản lý quyền sửa tham số tương ứng.

### Kết quả dự kiến

| Application | Source path | Namespace workload |
|---|---|---|
| list-catalog-dev | apps/catalog/dev | list-lab-dev |
| list-catalog-stage | apps/catalog/stage | list-lab-stage |

ApplicationSet và Application con nằm trong mô hình control plane của lab ở `argocd`. Namespace workload là những giá trị destination riêng; không nhầm nó với nơi chứa Application CR.

## 4. Nối key với Go template và phát hiện thiếu dữ liệu

Với Go template, dùng dấu chấm khi tra key:

```yaml
name: 'list-{{.application}}-{{.environment}}'
```

Không trộn cú pháp cũ như `{{application}}` với cấu hình `goTemplate: true` rồi kỳ vọng chúng tương đương.

Tùy chọn:

```yaml
goTemplateOptions:
  - missingkey=error
```

giúp phát hiện key được tra nhưng không tồn tại. Cơ chế Go template được mô tả trong [Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

### Ví dụ thiếu key

Nếu một element viết:

```yaml
- application: catalog
  environment: stage
  destinationNamespace: list-lab-stage
  revision: main
```

nhưng template tra `.sourcePath`, cần sửa dữ liệu thiếu theo hợp đồng thay vì tắt kiểm tra rồi chấp nhận một path rỗng.

`missingkey=error` không kiểm tra path có tồn tại trong Git hoặc namespace có được cấp hay không. Đó là các điều kiện riêng.

### Field tùy chọn cần có cách lấy giá trị phù hợp

Giả sử suffix là tùy chọn, có thể dùng:

```yaml
name: 'list-{{.application}}-{{.environment}}{{dig "suffix" "" .}}'
```

Không để một suffix tùy ý làm thay đổi danh tính ứng dụng đang chạy mà chưa review. Định nghĩa cả ý nghĩa của field, không chỉ giá trị fallback.

### Quote những giá trị vốn là chuỗi

Nếu hợp đồng cần chuỗi như version hoặc một cờ dạng chữ, quote để YAML không tự suy kiểu ngoài ý định:

```yaml
revision: "1.2.3"
featureLabel: "false"
```

Khi giá trị là boolean thật, giữ nó là boolean có chủ đích. Không coi `false` và `"false"` là cùng kiểu.

## 5. Kiểu dữ liệu và dữ liệu lồng nhau

Ví dụ chính dùng toàn bộ key ở mức đơn giản. Khi cần nhóm dữ liệu trong nhánh Go template phù hợp, có thể khai báo:

```yaml
- application: catalog
  environment: dev
  values:
    tier: sandbox
    owner: team-red
```

Template chuỗi đọc:

```yaml
metadata:
  labels:
    tier: '{{.values.tier}}'
    owner-team: '{{.values.owner}}'
```

Ở nhánh Go template, mã List hiện hành giữ cấu trúc element; nhánh fasttemplate cũ có cách xử lý giá trị chuỗi và values khác. Kiểm tra phiên bản khi dùng boolean/list/object, nhất là khi chuyển từ cấu hình cũ. [List generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/list.go).

### Template thông thường vẫn có giới hạn kiểu field

Dữ liệu input có boolean không làm field boolean của Application tự hỗ trợ biểu thức chuỗi. Chẳng hạn:

```yaml
enabled: '{{.autoSync}}'
```

không phải cách trực tiếp hợp lệ để template boolean trong Application template.

Có thể dùng boolean cố định hoặc templatePatch khi thật sự cần giá trị biến thiên. Không cần thêm độ phức tạp đó cho một List chỉ khác path và namespace.

### Điều kiện với chuỗi false có thể gây nhầm

Nếu đầu vào là:

```yaml
autoSync: "false"
```

thì `if .autoSync` nhìn một chuỗi không rỗng, không phải boolean false. Với hợp đồng toàn chuỗi, so sánh rõ với chuỗi được cho phép. Với hợp đồng boolean, xác thực kiểu và dùng boolean thật.

Không đổi tùy ý kiểu giữa các element. Dữ liệu tường minh phải nhất quán để template có thể được hiểu và kiểm tra.

### Input values không tự là Helm values

Key `values` của một element chỉ là dữ liệu generator nếu được khai báo như trên. Nó không tự trở thành `spec.source.helm.values` hoặc `valuesObject` của Application.

Nếu mục đích là truyền cấu hình Helm, template hoặc patch phải ánh xạ dữ liệu đúng kiểu tới field Helm. Đọc Application sau render để kiểm chứng thay vì suy từ tên key.

## 6. Thiết kế danh tính ổn định cho từng element

Trong ví dụ, tên Application phụ thuộc:

```text
application + environment
```

Nó không phụ thuộc vị trí phần tử trong mảng. Việc đổi thứ tự hai element mà vẫn giữ mọi dữ liệu không có nghĩa cần đổi tên Application.

### Không dùng index làm danh tính lâu dài nếu không cần

Nếu tên app gắn với vị trí thứ nhất/thứ hai, chèn một phần tử có thể khiến tên của các app phía sau đổi. Chọn các key mang ý nghĩa ổn định hơn như app, môi trường và đích được cấp.

Khi cần nhiều cluster, tên phải chứa đủ ngữ cảnh để không trùng. Tên cluster dùng trong tên app cần được chuẩn hóa và kiểm tra tính duy nhất.

### Hai element khác nhau vẫn có thể sinh cùng một tên

Ví dụ dữ liệu:

```yaml
- application: catalog
  environment: dev
  sourcePath: apps/catalog/dev-a
- application: catalog
  environment: dev
  sourcePath: apps/catalog/dev-b
```

Nếu công thức tên chỉ dùng application/environment, cả hai đều muốn tạo cùng tên. Thay path không làm danh tính Application tự khác nhau.

Kiểm tra toàn bộ tập tên dự kiến. Không coi List là cơ chế tự loại trùng theo app name.

### Tên Application khác nhau vẫn có thể cùng nhắm một resource

Hai app có thể render cùng group/kind/namespace/name, nhất là khi dùng chung source path. Ví dụ hai Application đều render `ConfigMap/catalog-settings` trong cùng namespace.

Đối chiếu cả danh tính Application và danh tính workload. Trong baseline lab, namespace workload khác nhau nên hai ConfigMap cùng tên vẫn là hai object riêng.

## 7. Thêm, sửa và sắp xếp element có ý nghĩa gì?

| Thay đổi nguồn List | Điều cần quan sát |
|---|---|
| Thêm element có tên kết quả mới | Một Application mới dự kiến xuất hiện |
| Đổi revision/path, giữ nguyên tên | Desired spec của Application hiện có thay đổi |
| Đổi field nằm trong công thức tên | Có thể tạo danh tính Application mới và loại tên cũ |
| Đổi thứ tự element, giữ bộ dữ liệu | Không phải cơ chế sắp thứ tự triển khai |
| Bỏ element hoặc lọc khỏi kết quả | Application có thể rời tập mong muốn; cần xét lifecycle |

Một List tĩnh không tự đọc một file inventory bên ngoài để biết thành viên mới. Nếu List nằm trong Git, cơ chế quản trị phải đưa thay đổi manifest ApplicationSet vào cluster; generator dùng dữ liệu mà controller đang có.

### Thêm một app trong namespace đã cấp

Sau khi chuẩn bị source và tên resource riêng, có thể thêm element:

```yaml
- application: billing
  environment: dev
  destinationNamespace: list-lab-dev
  sourcePath: apps/billing/dev
  revision: main
```

Dự kiến có thêm `list-billing-dev`, còn hai app catalog giữ tên. Path mới cần render resource riêng, chẳng hạn `billing-settings`; không dùng lại ConfigMap của catalog.

### Đổi revision không có nghĩa lập tức sync trong mọi cấu hình

ApplicationSet cập nhật desired spec của Application theo policy của nó. Workload có được đồng bộ ngay còn phụ thuộc manual/automated sync, sync windows, quyền và trạng thái hệ thống.

Trong bài, không bật automated sync để người học phân biệt bước sinh/cập nhật Application với bước triển khai workload.

### Thứ tự trong mảng không phải thứ tự rollout

Đặt dev trước stage không tự buộc stage chờ dev Healthy. Nếu có yêu cầu phối hợp triển khai, thiết kế cơ chế phù hợp thay vì dùng vị trí element làm dependency.

Bản thân một danh sách tham số không phải workflow nhiều bước.

## 8. Selector lọc bộ tham số sau khi sinh

Có thể dùng post selector khi cần chỉ lấy những element thỏa điều kiện:

```yaml
generators:
  - list:
      elements:
        - application: catalog
          environment: dev
          destinationNamespace: list-lab-dev
          sourcePath: apps/catalog/dev
          revision: main
        - application: catalog
          environment: stage
          destinationNamespace: list-lab-stage
          sourcePath: apps/catalog/stage
          revision: main
    selector:
      matchLabels:
        environment: dev
```

`selector` nằm cùng cấp với `list` trong phần tử generator, không nằm trong `list.elements` và không phải label selector của Pod.

Trong ví dụ không có generator khác, chỉ bộ dev còn lại để tạo Application. Cơ chế này được mô tả tại [Post Selector all generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Post-Selector/).

### Selector dùng dữ liệu tham số

Key `environment` phải xuất hiện trong bộ tham số theo cách được generator hỗ trợ. Đặt label environment trên ApplicationSet ngoài cùng không tự thêm key đó vào từng element.

Khi đếm kết quả, tính các phần tử sau lọc. Đừng thấy hai element trong YAML rồi kết luận controller bắt buộc phải tạo hai app.

### Thay selector có thể làm giảm tập Application

Nếu baseline đã tạo stage, áp dụng selector chỉ dev có thể khiến stage rời tập mong muốn. Đây không chỉ là thay cách hiển thị danh sách trên UI.

Không áp dụng filter để “ẩn” app đang chạy mà chưa xem chính sách tạo/cập nhật/xóa và tài nguyên cần giữ. Trong lab có workload, hãy thử filter bằng preview hoặc bản riêng trước.

## 9. List riêng, nhiều List và danh sách động khác nhau

Hai element trong một List là hai bộ tường minh. Hai List generator cùng cấp cũng đóng góp những nhóm kết quả riêng; chúng không tự lấy từng phần của nhau để ghép một bộ.

Nếu cần kết hợp dữ liệu, phải dùng generator kết hợp có chủ đích. Không tách `applications` vào List thứ nhất và `namespaces` vào List thứ hai rồi mong ApplicationSet tự hiểu quan hệ giữa hai mảng.

### elementsYaml là lựa chọn khác với danh sách inline cơ bản

ApplicationSet có hỗ trợ `elementsYaml` để nhận danh sách YAML/JSON, có thể kết hợp với nguồn generator khác. Đó là cách mở rộng khi dữ liệu không còn được viết trực tiếp thành `elements` như baseline.

Không chỉ thay tên field rồi đưa vào một path file và chờ List tự đọc file. `elementsYaml` nhận nội dung danh sách theo cơ chế của cấu hình tương ứng.

Mã hiện hành nối các phần tử từ elementsYaml vào kết quả elements khi cả hai có dữ liệu. Vì vậy tránh coi hai field như hai bản thay thế tự loại nhau; kiểm tra số lượng và trùng tên khi dùng đồng thời.

### Chỉ chuyển sang động khi nhu cầu đã rõ

Nếu mục tiêu là quản lý vài bộ tham số được duyệt thủ công, List inline dễ đọc hơn một cấu trúc kết hợp nhiều tầng. Nếu số lượng tăng và phải sửa dữ liệu lặp lại, đánh giá nguồn dữ liệu phù hợp rồi giữ hợp đồng key/kiểu/tên ổn định.

Không chuyển nguồn bằng cách để hai ApplicationSet cùng quản lý một tập Application/workload mà chưa có kế hoạch bàn giao ownership.

## 10. Chuẩn bị lab hẹp để quan sát toàn bộ luồng

Lab dùng instance Argo CD riêng có ApplicationSet controller, CRD và CLI tương thích. Chuẩn bị:

```text
Control plane: argocd
Workload namespaces: list-lab-dev, list-lab-stage
Repository: nguồn lab đã thay repoURL thật
Project: list-generator-lab
ApplicationSet: explicit-list-lab
Application names: list-catalog-dev, list-catalog-stage
```

Người thực hiện có quyền quản trị lab để tạo project/ApplicationSet và quyền đọc/sync các app tương ứng. Không dùng tài nguyên đang có owner khác làm vật thử.

### 10.1. AppProject cho đúng resource của lab

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: list-generator-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/list-generator-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: list-lab-dev
    - server: https://kubernetes.default.svc
      namespace: list-lab-stage
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay URL cùng với ApplicationSet. Hai namespace được cấp trước; project không cho app lab triển khai Namespace hoặc những loại resource khác.

AppProject giới hạn source, destination và loại object của Application; một List hợp lệ không thay các giới hạn này. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 10.2. Nguồn workload theo từng element

Repository chứa:

```text
apps/catalog/dev/configmap.yaml
apps/catalog/stage/configmap.yaml
```

Manifest dev:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: list-lab-dev
data:
  environment: dev
  release: v1
```

Manifest stage:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: list-lab-stage
data:
  environment: stage
  release: v1
```

Đây là hai thư mục YAML thông thường, chưa cần Helm hoặc Kustomize. Nếu dùng công cụ render khác, giữ kết quả resource/namespace phù hợp project.

Commit/push nguồn trước khi sinh và sync Application. Nếu dùng revision khác main, cập nhật element để tham chiếu nguồn thật đã có.

## 11. Preview, tạo Application và đồng bộ workload

### 11.1. Preview tập Application

Lưu manifest đầy đủ phần 3 vào file lab, ví dụ `explicit-list-lab.yaml`. Với phiên bản và quyền hỗ trợ, dùng:

```bash
argocd appset generate explicit-list-lab.yaml -o yaml
```

Cấu hình kết nối tới đúng server/context và quyền tương ứng. Đây không phải lời cam kết công cụ là bộ render offline không cần API/credential. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Đối chiếu:

```text
Số Application: 2
Tên: list-catalog-dev, list-catalog-stage
Project: list-generator-lab
Repo: repository lab thực tế
Path: dev/stage đúng element
Revision: đúng giá trị của từng element
Destination: namespace được cấp tương ứng
Không có automated sync ngoài ý định
```

Preview chỉ kiểm tra một phần của luồng. Repo-server còn phải đọc/render nguồn, AppProject phải cho phép và Kubernetes phải chấp nhận workload khi sync.

### 11.2. Tạo ApplicationSet theo nguồn quản trị lab

Áp dụng qua GitOps hoặc cơ chế quản trị Kubernetes đã được giao cho lab. Không tạo hai Application con thủ công để thay việc kiểm chứng List.

Đọc đối tượng được tạo:

```bash
kubectl get applicationset explicit-list-lab -n argocd -o yaml
kubectl get application list-catalog-dev -n argocd -o yaml
kubectl get application list-catalog-stage -n argocd -o yaml
```

Kiểm tra condition, spec và ownerReferences. Nếu không có app, xác định lỗi sinh tham số/render hoặc quyền controller trước khi đi vào lỗi workload.

### 11.3. Sync và đọc ConfigMap thực tế

Với danh tính có quyền đúng phạm vi, xem app/diff rồi thực hiện:

```bash
argocd app get list-catalog-dev --refresh
argocd app sync list-catalog-dev
argocd app wait list-catalog-dev --sync --health --timeout 180
argocd app get list-catalog-stage --refresh
argocd app sync list-catalog-stage
argocd app wait list-catalog-stage --sync --health --timeout 180
```

Đọc hai ConfigMap bằng quyền Kubernetes phù hợp:

```bash
kubectl get configmap catalog-settings -n list-lab-dev -o yaml
kubectl get configmap catalog-settings -n list-lab-stage -o yaml
```

Đối chiếu data.environment, revision và tracking thực tế. Hai Application đã tồn tại không tự chứng minh source path, destination và workload đều đúng.

Nếu wait hết thời gian, đọc condition/message cụ thể. Timeout không tự xác định lớp lỗi.

## 12. Bài thực hành thay đổi tập tham số

### 12.1. Thêm billing/dev

Chuẩn bị path `apps/billing/dev` với một ConfigMap riêng:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-settings
  namespace: list-lab-dev
data:
  application: billing
  release: v1
```

Thêm element billing/dev ở phần 7 vào nguồn List. Preview dự kiến có ba tên: hai catalog cũ và `list-billing-dev` mới.

Sau khi nguồn ApplicationSet được cập nhật, kiểm tra rằng app mới do ApplicationSet quản lý. Đồng bộ billing có chủ đích rồi đọc ConfigMap mới; không để nó chiếm danh tính catalog-settings.

### 12.2. Sửa revision của một element

Tạo commit workload mới, ghi lại SHA thật, rồi đổi revision của riêng catalog/dev sang SHA đó. Preview phải giữ tên app và destination, chỉ thay source revision theo ý định.

Kiểm tra app stage không tự nhận cùng revision chỉ vì đứng cạnh trong List. Nếu template vẫn đặt targetRevision cố định, sửa element sẽ không có tác dụng lên field đó; đó là lỗi ánh xạ cần phát hiện.

### 12.3. Thử lỗi thiếu key và trùng tên bằng preview

Tạo bản thử chưa áp dụng để bỏ sourcePath của một element; quan sát lỗi từ missingkey=error. Tạo bản thử có hai bộ cùng application/environment; kiểm tra hai bộ không được chấp nhận như hai app có danh tính riêng.

Không dùng lỗi source repo hoặc thiếu quyền API để thay kết quả kiểm tra duplicate/render. Ghi rõ phép thử chạm lớp nào và kết quả thực tế của lớp ấy.

### 12.4. Quan sát việc sắp xếp lại

Đảo thứ tự các element trong bản preview, giữ nguyên dữ liệu. So sánh tập tên và spec sau render, không chỉ thứ tự hiển thị output.

Kết quả này giúp thấy tập tham số khác một chuỗi lệnh triển khai. Không cần chạy lại sync workload chỉ để chứng minh YAML đổi thứ tự.

## 13. Bỏ element là thay đổi lifecycle cần hiểu trước

Khi một element bị xóa, Application tương ứng có thể không còn trong tập mong muốn mà ApplicationSet sinh ra. Controller có được xóa/cập nhật Application hay không phụ thuộc chính sách đang áp dụng.

Workload có được giữ khi Application/ApplicationSet bị xóa còn liên quan ownerReferences, finalizer và cách xóa thực tế. Manual sync hoặc `prune: false` của Application không tự là bảo đảm giữ mọi resource trong những đường xóa ấy. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Không xóa element để tạm dừng sync

Nếu mục đích là dừng đồng bộ, hãy dùng cơ chế kiểm soát sync phù hợp với nguồn quản lý và phiên bản. Xóa khỏi danh sách là thay đổi thành viên của tập Application, không phải một nút pause tương đương.

Nếu app được sinh có auto-sync trong thiết kế khác, sửa Application con tạm thời cũng cần xét việc ApplicationSet sẽ ghi lại từ template.

### Thu hồi lab có kế hoạch

Trước khi bỏ billing hoặc catalog, ghi các Application/resource thuộc lab, dữ liệu cần giữ và hành vi xóa dự kiến. Dọn đúng phạm vi và xác nhận nguồn không sinh lại chúng.

Không chọn toàn bộ namespace control plane hoặc mọi Application theo wildcard chỉ vì lab dùng một số label chung. Thực hành lifecycle cần giữ danh tính rõ ràng như lúc tạo.

### Quyền sửa List là quyền có tác động triển khai

Thêm/đổi element có thể tạo app mới hoặc đổi nơi/source triển khai, tùy template. Quyền sửa ApplicationSet và nguồn của nó thuộc owner quản trị tương ứng; không coi List là một form ít quyền chỉ vì cú pháp đơn giản.

Tài liệu nhấn mạnh kiểm soát cả ApplicationSet và nguồn có thể tác động bộ sinh. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 14. Điều tra lỗi theo tầng và kết quả cần đạt

| Quan sát | Điều nên kiểm tra |
|---|---|
| Không sinh Application | Controller, condition của ApplicationSet, cấu trúc generator và template |
| Lỗi key không tồn tại | Tên key, dấu chấm Go template, từng element và field bắt buộc |
| Ít app hơn số element | Selector, lỗi render, trùng tên và tập đầu vào thực tế |
| Có key nhưng app không đổi | Template có dùng key vào đúng field hay đang ghi cố định? |
| App tên đúng nhưng triển khai nhầm đích | destination cuối và namespace thật trong manifest |
| List chứa server nhưng cluster không có | Registry/credential cluster; List không đăng ký cluster |
| Boolean hành xử như đúng dù ghi false | Đó là boolean thật hay chuỗi không rỗng? |
| Sửa Application con bị ghi lại | Nguồn List/template vẫn sinh field cũ |
| Thêm một app làm xung đột resource | Resource identity sau render, source path và namespace |
| Bỏ element gây tác động xóa | Policy ApplicationSet và lifecycle ownership/finalizer |

Khi gỡ lỗi, chọn một element cụ thể rồi lần theo bộ key → template → Application cuối → manifest workload → trạng thái live. Không đổi hàng loạt key, quyền project và sync options cùng lúc để thử may rủi.

Bạn hoàn thành chủ đề khi có thể dự đoán tập Application từ List, giải thích field nào cố định/biến thiên và chứng minh một thay đổi element chỉ tác động đúng phạm vi dự kiến. List generator phát huy giá trị khi mỗi bộ tham số dễ đọc, nhất quán về kiểu, có danh tính ổn định và được kiểm tra trong toàn bộ tập kết quả.