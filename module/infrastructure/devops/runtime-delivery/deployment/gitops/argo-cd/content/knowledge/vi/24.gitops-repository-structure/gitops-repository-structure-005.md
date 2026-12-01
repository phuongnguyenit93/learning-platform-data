# Phân biệt App of Apps và ApplicationSet theo nguồn sinh ứng dụng

App of Apps và ApplicationSet đều có thể tạo nhiều Application, nhưng dùng hai cơ chế khác nhau. Với App of Apps, một Application cha render và đồng bộ các đối tượng Application con như resource thông thường. Với ApplicationSet, một controller chuyên biệt lấy tham số từ generator, áp template và quản lý tập Application được sinh.

Phân biệt đúng giúp biết cần sửa nguồn nào, controller nào sẽ ghi lại child Application và thay đổi nào có thể tạo hoặc xóa ứng dụng. Đây cũng là nền tảng để tổ chức repository GitOps, kiểm soát quyền bootstrap, phát hiện drift và quản lý vòng đời.

Không nên rút gọn thành “App of Apps tĩnh, ApplicationSet động”. App of Apps có thể dùng Helm hoặc Kustomize để render danh sách Application; ApplicationSet có thể dùng List generator cố định. Điểm phân biệt chính là nguồn đầu vào, bước biến đổi và chủ thể đối soát Application.

## 1. Hai luồng tạo Application

### App of Apps: Application là resource đầu ra của Application cha

~~~mermaid
flowchart LR
    G["Git: YAML / Helm / Kustomize"] --> R["Render source của Application cha"]
    R --> C["Manifest Application con"]
    C --> P["Application controller sync cha"]
    P --> A["Application con tồn tại"]
    A --> W["Application controller sync workload của từng con"]
~~~

Application cha trỏ tới một path chứa Application YAML hoặc cấu hình render ra chúng. Cha dùng cùng cơ chế source, diff và sync của một Application thông thường.

Không có kind `AppOfApps` riêng. Đây là pattern sử dụng `kind: Application`.

Ví dụ:

~~~text
root-app
    → payments-dev Application
    → payments-prod Application
    → reporting Application
~~~

Nguồn có thể liệt kê từng child manifest hoặc dùng Helm values/loop để sinh chúng. Số file viết tay không phải tiêu chí quyết định pattern.

### ApplicationSet: generator tạo tham số, template tạo Application

~~~mermaid
flowchart LR
    I["List / Git inventory / cluster Secret / SCM API"] --> G["Generator và selector"]
    G --> V["Các bộ tham số"]
    T["ApplicationSet template"] --> S["ApplicationSet controller"]
    V --> S
    S --> A["Application được sinh"]
    A --> W["Application controller sync workload"]
~~~

Ví dụ:

~~~text
Cluster generator:
    west → name/server/labels
    east → name/server/labels

Template:
    Application cho một cluster

Kết quả:
    payments-west Application
    payments-east Application
~~~

ApplicationSet controller quản lý các đối tượng Application. Nó không thay Application controller trong việc sync Deployment, Service hoặc ConfigMap của ứng dụng. [ApplicationSet integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

Không cần “sync ApplicationSet” theo nghĩa một operation workload giống `argocd app sync`. Khi ApplicationSet CR được tạo/cập nhật, controller đối soát generator, template và policy. Các Application được sinh có vòng sync riêng.

## 2. So sánh theo nguồn sinh và vòng điều khiển

| Khía cạnh | App of Apps | ApplicationSet |
|---|---|---|
| Đối tượng điều khiển chính | Application cha | ApplicationSet CR |
| Đầu vào trực tiếp | Source cha render ra manifest Application | Generator cho tham số, template cho cấu trúc Application |
| Ai quản lý child Application? | Application controller khi cha sync | ApplicationSet controller theo policy |
| Công cụ sinh | YAML, Helm, Kustomize hoặc công cụ source phù hợp | List, Cluster, Git, PR, SCM và các generator được hỗ trợ |
| Thay danh sách child | Thay output source cha rồi cho cha sync | Thay input generator/template hoặc inventory |
| Danh sách cố định | Có thể | Có thể, ví dụ List |
| Input thay đổi theo dữ liệu | Có thể qua quy trình/render phù hợp | Các generator đối soát nguồn tương ứng |
| Sync workload | Operation/policy riêng của child | Operation/policy riêng của child |
| Liên kết quản lý child | Resource tracking của Argo CD cho cha | Owner reference về ApplicationSet và logic controller |
| Giới hạn sửa/xóa child | Chính sách sync/prune/resource của cha | applicationsSync, ignore/preserve fields và cấu hình controller |
| Kết hợp | Root có thể quản lý ApplicationSet | Set có thể được root quản lý |

Một folder chứa 50 Application YAML chưa đủ để gọi là App of Apps. Cần một Application cha thực sự quản lý đầu ra đó. Nếu một pipeline áp trực tiếp 50 file, đó có thể là quy trình khác.

Một YAML có danh sách 50 môi trường cũng chưa đủ để gọi là App of Apps. Nếu đó là `generators.list.elements`, nó là input ApplicationSet.

## 3. Nguồn nào chịu trách nhiệm cho một field?

### Với App of Apps

Giả sử source của root:

~~~text
bootstrap/children/
├── payments-dev.yaml
└── payments-prod.yaml
~~~

Muốn đổi namespace của `payments-prod`, sửa child manifest hoặc dữ liệu/template render ra child đó. Sau khi publish source, root cần sync theo operation/policy để cập nhật Application con.

Sửa live child có thể tạo drift so với output root. Lần sync phù hợp sau đó có thể ghi lại field. Nếu dùng ignore differences, phải hiểu cả hành vi diff lẫn sync; đừng mặc định bỏ qua diff là ngăn mọi ghi đè.

### Với ApplicationSet

Giả sử List element cung cấp namespace:

~~~yaml
generators:
  - list:
      elements:
        - environment: prod
          namespace: payments
~~~

Template sử dụng:

~~~yaml
destination:
  namespace: '{{.namespace}}'
~~~

Muốn thay namespace, sửa element hoặc nguồn sinh element và cập nhật object ApplicationSet bằng nguồn quản lý của nó. Nếu namespace cố định trong template, sửa template. Nếu nó đến từ label cluster, label là một đầu vào triển khai có quyền lực.

Sửa live child có thể bị ApplicationSet ghi lại nếu policy cho phép update và không có ngoại lệ tương ứng.

### Truy ngược field trước khi sửa

Cần biết field đến từ đâu:

~~~text
Child manifest viết tay
Helm values/Kustomize patch của root
ApplicationSet template
Bộ tham số generator
Metadata cluster hoặc API inventory
Ngoại lệ cho phép sửa live
~~~

Đọc riêng YAML live của child thường không đủ để xác định nguồn điều khiển cuối cùng.

## 4. Sinh Application, sync workload và health là ba việc khác nhau

Cả hai mô hình có thể tạo Application nhưng workload vẫn lỗi vì Git, source path, project, target permission, API version, image hoặc runtime.

Kiểm tra theo chuỗi:

~~~text
Application đã được tạo đúng chưa?
    → desired source/destination có đúng không?
    → sync workload có thành công không?
    → resource và dịch vụ có đạt health không?
~~~

### Sync root không tự sync mọi child

Root có thể Synced vì manifest Application con khớp Git. Child vẫn OutOfSync vì workload chưa được sync.

Nếu child có autosync, nó có thể bắt đầu theo vòng riêng. Nếu child không có autosync, cần operation riêng hoặc cơ chế điều phối khác.

ApplicationSet cũng tương tự: condition sinh/cập nhật thành công không có nghĩa mọi workload trong set đã Healthy.

### Health cây cần được thiết kế

Không mặc định health của root là phép AND của mọi descendant. Tài liệu Argo CD lưu ý health assessment của `argoproj.io/Application` không còn như một built-in mặc định từ thay đổi trước đây; nếu dùng App of Apps và sync waves để điều phối, cần đánh giá customization đúng phiên bản. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Wave trên child Application liên quan thứ tự resource trong sync root. Muốn chờ workload của child khỏe ở revision mới, cần gate phản ánh đúng sync/health của revision đó. Thứ tự ghi Application CR không phải giao dịch triển khai xuyên ứng dụng.

Với ApplicationSet, Progressive Syncs/RollingSync là tính năng điều phối riêng nếu được phiên bản và cấu hình hỗ trợ. Nó không tự có chỉ vì dùng Cluster generator.

## 5. Lab: hai nguồn sinh, bốn namespace riêng

Lab dùng cùng workload ConfigMap cho hai mô hình, nhưng tách namespace để không chồng ownership:

| Nguồn sinh | Application | Namespace workload |
|---|---|---|
| App of Apps | aoa-dev | aoa-dev |
| App of Apps | aoa-prod | aoa-prod |
| ApplicationSet | set-dev | set-dev |
| ApplicationSet | set-prod | set-prod |

Các tên dev/prod chỉ là tên lab, không phải chỉ thị dùng target production.

### Chuẩn bị

Cần:

- Argo CD lab có ApplicationSet controller.
- Repo thử nghiệm Argo CD đọc được.
- Bốn namespace đã được bootstrap.
- Project `workloads-lab` cho đúng repo, target, namespace và kind ConfigMap.
- Project `bootstrap-lab` cho nguồn được admin quản lý và Application CR trong namespace quản lý.
- Quyền target phù hợp.
- Policy `create-update` của set đã được xác nhận hiệu lực.
- Không có automation khác ghi bốn Application.
- Các ví dụ ban đầu chưa bật autosync.

Quyền ghi Application/ApplicationSet trong namespace Argo CD là quyền nhạy cảm. Project bootstrap chỉ giới hạn kind không tự giới hạn mọi field bên trong Application con. Source bootstrap phải được quản trị và review.

Cây repo:

~~~text
comparison-lab/
├── workload/
│   └── configmap.yaml
├── app-of-apps/
│   └── children/
│       ├── aoa-dev.yaml
│       └── aoa-prod.yaml
├── application-sets/
│   └── workload-factory.yaml
└── bootstrap/
    └── aoa-root.yaml
~~~

Không đặt root manifest vào chính source root một cách không chủ đích.

Repo URL minh họa là `https://github.com/example/argo-pattern-comparison.git` và branch `main`. Thay URL trước thực hành. Branch giúp quan sát các vòng thay đổi; với release cần kiểm soát có thể pin revision theo kế hoạch.

### Workload chung

`workload/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: delivery-demo
data:
  version: "one"
~~~

Manifest không hardcode namespace; mỗi Application chọn namespace riêng. ConfigMap dùng để kiểm chứng nguồn sinh và sync, không đo runtime của dịch vụ HTTP.

## 6. Nhánh A: Application cha render các child

### Hai manifest Application trong Git

`app-of-apps/children/aoa-dev.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: aoa-dev
  namespace: argocd
  labels:
    lab.example.com/pattern: app-of-apps
spec:
  project: workloads-lab
  source:
    repoURL: https://github.com/example/argo-pattern-comparison.git
    targetRevision: main
    path: workload
  destination:
    server: https://kubernetes.default.svc
    namespace: aoa-dev
~~~

`app-of-apps/children/aoa-prod.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: aoa-prod
  namespace: argocd
  labels:
    lab.example.com/pattern: app-of-apps
spec:
  project: workloads-lab
  source:
    repoURL: https://github.com/example/argo-pattern-comparison.git
    targetRevision: main
    path: workload
  destination:
    server: https://kubernetes.default.svc
    namespace: aoa-prod
~~~

Không có automated sync trong hai child. Lab chưa khai báo resources finalizer; vẫn phải đọc live state trước thao tác xóa vì hệ thống hoặc người vận hành có thể đã thay nó.

### Root Application

`bootstrap/aoa-root.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: aoa-root
  namespace: argocd
spec:
  project: bootstrap-lab
  source:
    repoURL: https://github.com/example/argo-pattern-comparison.git
    targetRevision: main
    path: app-of-apps/children
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
~~~

Project root phải cho phép source và kind `argoproj.io/Application` trong namespace quản lý. Project của child không tự kế thừa từ root.

Commit/push source rồi tạo và sync root:

~~~bash
kubectl --context=argocd-lab apply -f bootstrap/aoa-root.yaml

argocd app diff aoa-root
argocd app sync aoa-root
~~~

Kỳ vọng tạo `aoa-dev` và `aoa-prod`, còn workload chưa nhất thiết tồn tại:

~~~bash
kubectl --context=argocd-lab -n argocd \
  get applications -l lab.example.com/pattern=app-of-apps

kubectl --context=argocd-lab -n aoa-dev get configmaps
kubectl --context=argocd-lab -n aoa-prod get configmaps
~~~

Sync từng child:

~~~bash
argocd app sync aoa-dev
argocd app sync aoa-prod

kubectl --context=argocd-lab -n aoa-dev get configmap delivery-demo
kubectl --context=argocd-lab -n aoa-prod get configmap delivery-demo
~~~

Bằng chứng cần ghi: root sync tạo Application; child sync tạo ConfigMap theo luồng lab.

### Thay YAML bằng Helm/Kustomize vẫn là App of Apps

Có thể render cùng hai Application từ chart hoặc kustomization:

~~~text
Values/patches trong source
    → renderer tạo Application CR
    → root sync các Application CR
~~~

Đó vẫn là App of Apps. Template hoặc vòng lặp không tự biến một source thành ApplicationSet. Luôn kiểm tra output renderer thay vì chỉ nhìn input values.

## 7. Nhánh B: generator và template tạo các child

`application-sets/workload-factory.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: workload-factory
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - environment: dev
            namespace: set-dev
          - environment: prod
            namespace: set-prod
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'set-{{.environment}}'
      labels:
        lab.example.com/pattern: applicationset
    spec:
      project: workloads-lab
      source:
        repoURL: https://github.com/example/argo-pattern-comparison.git
        targetRevision: main
        path: workload
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{.namespace}}'
~~~

Danh sách tham số ở ngay trong object. Không có một manifest Application viết riêng cho mỗi element.

Preview rồi apply:

~~~bash
argocd appset generate application-sets/workload-factory.yaml -o yaml

kubectl --context=argocd-lab \
  apply -f application-sets/workload-factory.yaml
~~~

Kỳ vọng controller sinh `set-dev` và `set-prod`. Không cần một operation sync root để mỗi element thành Application sau khi set được áp.

Kiểm tra condition và owner:

~~~bash
kubectl --context=argocd-lab -n argocd \
  get applicationset workload-factory -o json |
  jq '.status.conditions // []'

kubectl --context=argocd-lab -n argocd \
  get applications -l lab.example.com/pattern=applicationset -o json |
  jq '.items[] | {
    name: .metadata.name,
    ownerReferences: .metadata.ownerReferences,
    source: .spec.source,
    destination: .spec.destination,
    finalizers: .metadata.finalizers
  }'
~~~

Owner reference cần trỏ đúng UID set. Policy trong YAML phải được đối chiếu với policy/override hiệu lực của controller.

Sync workload riêng:

~~~bash
argocd app sync set-dev
argocd app sync set-prod

kubectl --context=argocd-lab -n set-dev get configmap delivery-demo
kubectl --context=argocd-lab -n set-prod get configmap delivery-demo
~~~

Bốn ConfigMap cùng tên nằm trong bốn namespace, không tranh chấp ownership.

## 8. Thử thay đổi workload và thay danh sách Application

### Chỉ thay workload source

Đổi ConfigMap:

~~~yaml
data:
  version: "two"
~~~

Commit/push rồi refresh và xem diff:

~~~bash
argocd app get aoa-root --refresh
argocd app diff aoa-root

argocd app diff aoa-dev
argocd app diff set-dev
~~~

Kỳ vọng về mô hình:

- Root vẫn có thể Synced vì các Application manifest không đổi.
- Set không cần thêm element/sửa template để child thấy branch workload thay đổi.
- Child theo `main` phát hiện desired ConfigMap khác live.
- Vì chưa có autosync, cần sync child để cập nhật.

Nếu child pin SHA, commit mới trên main chưa tự được chọn. Cần đổi targetRevision ở nguồn điều khiển đúng: child manifest hoặc template/input set.

### Thêm một child

Với App of Apps:

1. Thêm child manifest hoặc dữ liệu render.
2. Preview output.
3. Cho root sync theo quy trình.
4. Kiểm tra child mới và sync workload.

Với ApplicationSet List:

1. Thêm List element.
2. Cập nhật object set qua nguồn quản lý.
3. Controller sinh child.
4. Kiểm tra child mới và sync workload.

Nếu chỉ commit List YAML lên Git nhưng object set đang được áp thủ công và không có root/automation quản lý, commit chưa tự cập nhật set live. Phải biết writer của set.

Với Cluster/PR generator, membership hoặc PR có thể đổi tập child mà template không thay. Các input runtime đó cần được kiểm soát và quan sát. [Generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/).

### Sửa live child

| Đối tượng bị sửa | Vòng có thể đưa về desired |
|---|---|
| Application con của root | Diff/sync root theo cấu hình |
| Application do set sinh | Đối soát set theo update policy và ignore/preserve rules |
| Workload resource | Sync/self-heal của child Application |

Tắt autosync child không tự dừng root hoặc set sửa spec child. Dừng root sync không tự dừng child đã có automation. [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 9. Tập đầu vào co lại và chính sách xóa

### App of Apps

Khi child không còn trong output root:

- Child không còn là resource desired của root.
- Root sync có prune có thể xóa child.
- Không prune có thể giữ child, tùy thao tác/policy.
- Finalizer của child liên quan cleanup workload khi child bị xóa.

Tắt prune của child không phải bảo vệ chung trước việc root xóa đối tượng child Application.

### ApplicationSet

Khi generator không còn sinh child:

- Policy cho phép delete có thể khiến set xóa child.
- `create-update` giữ child khỏi đường xóa do co tập nếu có hiệu lực.
- Child được giữ vẫn có thể sync workload theo spec cũ.
- Xóa set còn có đường Kubernetes garbage collection theo owner reference; chặn co tập không chặn mọi đường xóa.

| Input bị loại | Cấu hình | Kết quả cần dự kiến |
|---|---|---|
| Child mất khỏi output root | Root sync không prune | Child có thể còn |
| Child mất khỏi output root | Root sync có prune | Child có thể bị xóa |
| Child mất khỏi generator | create-update hiệu lực | Child được giữ khỏi delete do co tập |
| Child mất khỏi generator | Policy cho phép delete | Child có thể bị xóa |

“App of Apps luôn xóa, ApplicationSet luôn giữ” là kết luận sai. Phải đọc policy và tác nhân xóa.

Nếu thử trong lab, chỉ chọn một child, ghi UID/finalizer, xác nhận đúng namespace và quyết định giữ/xóa workload. Nhánh App of Apps chưa khai báo child finalizer; set chọn preserve resource. Đọc live state trước thao tác, rồi kiểm kê resource còn lại.

## 10. Ownership và chuỗi xóa

### App of Apps

~~~text
Root Application
    --Argo CD resource tracking/sync/prune-->
Child Application
    --resources finalizer nếu có-->
Workload
~~~

Không mặc định root có Kubernetes ownerReference tới mọi child. Resource tracking của Argo CD khác native garbage collection.

### ApplicationSet

~~~text
ApplicationSet
    --ownerReference và controller-->
Generated Application
    --resources finalizer nếu có-->
Workload
~~~

Owner reference của Application về set không phải owner reference trực tiếp của mọi workload remote về set. Argo CD quản lý bước workload qua Application.

`preserveResourcesOnDeletion` điều chỉnh cơ chế resources finalizer của Application do set sinh. Nó không biến set thành chỉ đọc và không ngăn mọi việc xóa child. [ApplicationSet deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Kiểm tra finalizer và deletion timestamp thực tế. Không gỡ finalizer hàng loạt để làm hết trạng thái terminating; có thể để workload không còn được quản lý.

## 11. Kết hợp: root quản lý ApplicationSet

~~~mermaid
flowchart TD
    G["Git bootstrap được quản trị"] --> R["Root Application"]
    R --> S["ApplicationSet CR"]
    I["Inventory / cluster labels / Git / API"] --> S
    S --> A["Generated Application A"]
    S --> B["Generated Application B"]
    A --> W1["Workload A"]
    B --> W2["Workload B"]
~~~

Ở đây:

- Root quản lý manifest set.
- Set controller quản lý Application được sinh.
- Application controller quản lý workload.

Ví dụ cây repo:

~~~text
bootstrap/render/
├── appproject.yaml
└── application-set.yaml
inventory/targets/
workloads/payments/
~~~

Nếu root render cả AppProject/ApplicationSet thì đây là tầng bootstrap quản lý control-plane resources; không nhất thiết là App of Apps thuần chỉ gồm Application con.

### Một child không nên có hai writer

Tránh:

~~~text
Root source chứa Application payments-prod
    đồng thời
ApplicationSet cũng sinh Application payments-prod
~~~

Hai bên có thể cùng ghi source, destination, labels hoặc sync policy. Một controller sửa lại đầu ra của controller kia làm drift và ownership khó giải thích.

Khi kết hợp, root nên quản lý set, không đồng thời quản lý bản sao child do set đó sinh.

Nếu Helm render ApplicationSet có Go Template, có hai tầng template. Kiểm tra output root để biểu thức dành cho set còn đúng và chưa bị Helm xử lý nhầm. Xem output từng tầng.

### Dừng root không dừng factory

Sau khi set tồn tại, input external của generator có thể tiếp tục đổi. Tắt autosync root chỉ tác động một đường cập nhật manifest set; không tự dừng set controller.

Child cũng có thể tiếp tục sync workload dù root/set không đổi. Mỗi vòng điều khiển cần cơ chế giữ/dừng phù hợp trong sự cố.

## 12. Quyền của nguồn sinh Application

### App of Apps

Người sửa source root có thể ảnh hưởng:

- Project của child.
- Repo/path/revision.
- Destination.
- Sync policy/finalizer.
- Những Application mới được bootstrap.

Quyền merge nguồn root cần được quản trị như quyền bootstrap. Tài liệu Argo CD nhấn mạnh review chặt, đặc biệt project của child. [Cluster bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

### ApplicationSet

Người sửa template/input nhạy cảm có thể ảnh hưởng các field tương tự. Inventory hoặc label cluster chọn được project quá rộng có thể vượt phạm vi dự kiến.

Cần cân nhắc:

- Cố định project/destination khi người sửa input không được chọn chúng.
- Schema, allowlist, tên duy nhất và preview tập tạo/xóa.
- Quyền sửa set, inventory, cluster metadata.
- Argo CD RBAC, AppProject và target authorization.
- Không đặt credential thật vào input công khai.

Set không tự đăng ký cluster, tạo namespace target hoặc cấp quyền target chỉ vì generator nhắc tới chúng. Bootstrap đó cần cơ chế riêng. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

## 13. Chọn theo nguồn dữ liệu và trách nhiệm

| Nhu cầu | Hướng để bắt đầu |
|---|---|
| Danh mục nhỏ, child khác nhau nhiều, admin liệt kê rõ | App of Apps có thể đơn giản |
| Một mẫu Application triển khai nhiều cluster | ApplicationSet Cluster/List/Git phù hợp |
| Preview theo vòng đời PR | ApplicationSet PR với quyền/cleanup rõ |
| Chart Git render bộ Application bootstrap đặc thù | App of Apps vẫn hợp lệ |
| Inventory thay đổi, template được chuẩn hóa | ApplicationSet giảm lặp và quản lý membership |
| Git quản lý định nghĩa ApplicationSet | Root Application quản lý set |
| Gate rollout theo health/nghiệp vụ | Đánh giá điều phối riêng, không suy từ cây cha-con |
| Cách ly mạnh | Thiết kế source/project/credential/instance và kiểm chứng |

App of Apps không thành lỗi vì danh sách ít thay đổi. ApplicationSet không thành thừa vì List cố định. Chọn theo nơi dữ liệu được sinh, quyền sở hữu và cơ chế đối soát.

Tài liệu bootstrap có hướng dẫn ApplicationSet với cluster labels và App of Apps theo bối cảnh. Không biến khuyến nghị thành tuyên bố một pattern đã bị loại bỏ.

## 14. Điều tra bằng đúng nguồn và controller

| Triệu chứng | App of Apps | ApplicationSet |
|---|---|---|
| Child chưa xuất hiện | Root render/source/project/sync | Generator/selector/template/condition/policy |
| Child bị sửa lại | Output root và lần sync | Template/input/update policy/ignore rules |
| Child có nhưng workload chưa có | Source/operation/policy child | Cùng kiểm tra source/operation/policy child |
| Parent trông tốt nhưng workload lỗi | Health/sync child và gate | Condition set khác health workload |
| Child mất sau input đổi | Output root/prune/finalizer | Tập generator/delete policy/owner reference |
| Tắt parent mà workload vẫn đổi | Child automation độc lập | Child automation độc lập |
| Số child giảm bất thường | Output root mất manifest nào? | Generator lỗi hay thành công trả tập thiếu/rỗng? |

Quy trình đọc bằng chứng:

1. Xác định child theo tên/UID.
2. Xem owner references và tracking metadata.
3. Tìm nguồn điều khiển field.
4. Kiểm tra output render hoặc params/template.
5. Kiểm tra controller/policy hiệu lực.
6. Tách thay đổi Application khỏi workload operation.
7. Kiểm tra deletion timestamp/finalizer trước phục hồi.
8. Xác nhận desired revision sau xử lý.

Không sửa nhiều nơi cho tới khi hết drift. Xác định một nguồn chịu trách nhiệm cho mỗi field và đóng ngoại lệ tạm thời có kiểm chứng.

## 15. Chuyển giữa hai mô hình

Chuyển App of Apps sang set là chuyển quyền quản lý Application, không chỉ đổi định dạng YAML.

~~~text
Kiểm kê Application/resource
    → dựng template/input cho output tương đương
    → preview tên/project/source/destination
    → chuẩn bị dừng ghi và policy xóa
    → rút child khỏi nguồn cũ không prune nhầm
    → thiết lập nguồn mới theo semantics đã kiểm chứng
    → kiểm tra owner/tracking/spec
    → khôi phục automation
    → dọn cấu hình cũ
~~~

Phải đánh giá cách adoption/update của phiên bản. Không mặc định set nhận mọi Application cùng tên bất kể owner, project hoặc policy. Đổi tên child để né conflict có thể tạo Application mới quản lý workload cũ.

Chuyển ngược cần xử lý owner reference và nguy cơ garbage collection từ set cũ. Xóa set không bảo đảm child ở lại; preserve resource không đồng nghĩa preserve Application.

Diễn tập trên lab với resource không quan trọng. Bằng chứng gồm UID Application, owner/tracking, source/destination, finalizer và resource identity trước/sau.

## 16. Tiêu chí lab và cleanup

Lab đạt khi chứng minh được:

1. Root sync sinh child từ Application manifests.
2. Set controller sinh child từ params/template.
3. Child sync workload theo operation riêng.
4. Hai nhóm không chồng ownership.
5. Đổi workload source khác đổi danh sách Application.
6. Root Synced/set condition tốt không thay bằng chứng workload.
7. Biết sửa root source, template hay generator input.
8. Giải thích được policy và chuỗi xóa.
9. Kết hợp root quản lý set không tạo writer trùng.
10. Quyền bootstrap/input được kiểm soát.

Trước cleanup, kiểm kê bốn ConfigMap và finalizer của Application. Quyết định giữ/xóa workload rồi thực hiện đúng phạm vi khi kết nối và quyền còn hoạt động. Resource được giữ sau khi Application mất phải được dọn có chủ đích.

Không xóa namespace `argocd` để dọn lab. Không xóa root/set trước khi hiểu vòng đời child. Dọn source hoặc automation để chúng không sinh lại đối tượng đã xóa thủ công.

## 17. Câu hỏi tự kiểm tra

1. Vì sao Helm render Application chưa làm App of Apps thành ApplicationSet?
2. List cố định khác danh sách child YAML ở bước đối soát nào?
3. Root Synced và child OutOfSync đang so sánh hai tập gì?
4. Đổi workload source và đổi source sinh Application tác động vòng nào?
5. Vì sao bỏ element không có nghĩa child luôn bị xóa?
6. Resource tracking khác ownerReference về set thế nào?
7. Tắt autosync root có dừng set lấy input mới không?
8. Vì sao quyền tạo Application trong namespace Argo CD nhạy cảm?
9. Khi kết hợp, root nên quản lý đối tượng nào trực tiếp?
10. Cần kiểm chứng gì trước khi chuyển child sang nguồn sinh mới?

## Tài liệu tham khảo

- [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/): App of Apps, source render và quyền bootstrap.
- [ApplicationSet Integration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/): vai trò hai controller.
- [Generators](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators/): nguồn tham số.
- [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/): template/input và phân quyền.
- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): policy chỉnh/xóa child.
- [ApplicationSet Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/): owner reference/finalizer.
- [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/): health Application và bootstrap.
- [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): vòng đồng bộ workload.
