# Sử dụng preserveResourcesOnDeletion theo mục đích giữ workload

`preserveResourcesOnDeletion` phù hợp khi bạn muốn Application do ApplicationSet sinh ra có thể được gỡ khỏi Argo CD mà workload vẫn tồn tại trong cluster. Ví dụ, một nhóm chuẩn bị bàn giao ứng dụng sang cơ chế quản lý khác hoặc cần giữ tài nguyên trong thời gian hoàn tất nghỉ hưu hệ thống.

Cờ này tác động một đoạn cụ thể của vòng đời xóa. Nó không giữ Application khỏi bị xóa, không dừng sync/prune khi Application còn hoạt động và không thay thế sao lưu dữ liệu. Để dùng đúng, cần kiểm tra cả cấu hình ApplicationSet, finalizer thực tế trên Application và nguồn nào vẫn có thể tạo lại hoặc sửa đối tượng.

## 1. Chọn kết quả mong muốn trước khi chọn cờ

Có ba mục tiêu khác nhau:

| Mục tiêu | Điều cần kiểm soát |
| --- | --- |
| Giữ workload khi Application được gỡ | Deletion finalizer của Application và preserveResourcesOnDeletion |
| Giữ Application tiếp tục quản lý workload khi xóa set | Owner reference, cách xóa set và chính sách quản lý Application |
| Tạm dừng thay đổi workload nhưng giữ quản lý | Sync policy và thao tác vận hành của Application còn tồn tại |

Đừng dùng một mục tiêu làm đại diện cho các mục tiêu còn lại. Nếu giữ Application, nó vẫn có thể sync source mới. Nếu xóa Application nhưng giữ workload, các tài nguyên có thể tiếp tục chạy mà không còn đối tượng Argo CD cũ quan sát hoặc sửa drift cho chúng.

Một quyết định giữ workload nên ghi rõ lý do, owner tiếp nhận, thời hạn và điều kiện dọn cuối cùng. “Giữ lại cho chắc” mà không có người quản lý dễ để lại tài nguyên ngoài inventory vận hành.

## 2. Hiểu chuỗi ApplicationSet → Application → workload

```mermaid
flowchart TD
    Set[ApplicationSet] -->|ownerReference Kubernetes| App[Application được sinh]
    App -->|tracking và sync của Argo CD| Workload[Tài nguyên workload]
    App -->|deletion finalizer nếu có| Delete[Xóa tài nguyên khi Application bị xóa]
```

Application được sinh có `metadata.ownerReferences` trỏ về ApplicationSet. Khi set bị xóa theo cách cascade, Kubernetes có thể xóa Application phụ thuộc. Đây là quan hệ vòng đời Kubernetes, không phải một label quản trị.

Application lại quản lý workload thông qua cơ chế tracking của Argo CD. Workload thường không cần owner reference Kubernetes về Application để được Argo CD sync hoặc prune; các đối tượng còn có thể ở cluster đích khác.

Hai finalizer của Argo CD cần nhận biết trên Application:

```text
resources-finalizer.argocd.argoproj.io
resources-finalizer.argocd.argoproj.io/background
```

Khi Application có deletion finalizer tương ứng, application controller thực hiện xóa tài nguyên của Application trước khi hoàn tất quá trình xóa theo cơ chế đó. Tham số background thay cách propagation, không mang nghĩa giữ workload. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Kubernetes finalizer là điều kiện trì hoãn việc hoàn tất xóa để controller thực hiện phần việc liên quan. Nó không phải bản sao lưu và không đảo ngược các lệnh xóa đã thực hiện. [Kubernetes Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

## 3. Đặt preserveResourcesOnDeletion đúng cấp

Cấu hình ở ApplicationSet:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: retention-lab
  namespace: argocd
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
  generators:
    # ...
  template:
    # ...
```

Đây là `spec.syncPolicy` của **ApplicationSet**, không phải `spec.template.spec.syncPolicy` của Application con. Cấu hình template spec.syncPolicy dùng cho sync workload; đặt cờ bảo toàn ở sai tầng không đạt mục đích.

Cơ chế được tài liệu mô tả là không tự thêm resources-finalizer vào Application được sinh khi preserveResourcesOnDeletion bật. Owner reference về set vẫn tồn tại. Vì thế, set bị xóa có thể kéo Application đi, trong khi workload được giữ lại vì không có đường xóa qua finalizer đó. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Không khai báo deletion finalizer trực tiếp trong template nếu mục tiêu là giữ workload:

```yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      finalizers:
        - resources-finalizer.argocd.argoproj.io
```

Đây là cấu hình có ý định trái nhau: cờ ngăn tự thêm finalizer, còn template lại yêu cầu finalizer có mặt. Renderer không dùng preserve=true để xóa finalizer đã được chính template khai báo. Vì vậy, phải kiểm tra cả template và metadata live. [ApplicationSet renderer implementation](https://github.com/argoproj/argo-cd/blob/stable/applicationset/utils/utils.go).

Không thêm một finalizer khác chỉ để ngăn cơ chế tự thêm của controller. Finalizer là một hợp đồng với controller chịu trách nhiệm xử lý; thêm giá trị tùy ý có thể khiến Application kẹt khi xóa.

## 4. Phân biệt các đường xóa và prune

| Tình huống | preserve=true quyết định điều gì? | Điều vẫn phải kiểm tra |
| --- | --- | --- |
| Application rời tập generator và bị set xóa | Giúp tránh xóa workload qua finalizer tự thêm của set | Policy hiệu lực có cho xóa Application; finalizer live |
| Xóa set theo cascade | Application vẫn có thể bị garbage collector xóa | Owner references, finalizer của từng Application |
| Xóa set bằng orphan | Giữ Application ở lại trong bước đó | Application còn hoạt động và finalizer vẫn cần xem |
| Dùng CLI xóa Application với cascade=true | Không ngăn yêu cầu cascade tường minh | CLI có thể thêm finalizer trước xóa |
| Sync/prune workload khi Application còn tồn tại | Không phải phạm vi bảo vệ của cờ | Auto-prune, manual prune và resource-level sync options |
| Xóa namespace chứa workload | Không bảo vệ tài nguyên trong namespace | Nguồn nào được phép xóa namespace |

### 4.1. applicationsSync và preserveResourcesOnDeletion khác nhau

`applicationsSync: create-update` có thể ngăn set xóa Application khi đầu ra generator thay đổi. `preserveResourcesOnDeletion` hướng tới workload khi Application bị xóa. Một cấu hình có thể dùng cả hai theo mục tiêu riêng, nhưng không nên suy luận cờ này thay thế cờ kia.

Policy cấp controller có thể được ưu tiên hơn policy khai báo ở từng set nếu override chưa được cho phép. Việc cấm xóa do thay tập generator cũng không đồng nghĩa cấm garbage collection khi set bị xóa. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### 4.2. Prune khi Application còn hoạt động

Nếu manifest một Service biến mất khỏi Git và Application sync với prune, cờ preserveResourcesOnDeletion không phải lệnh giữ Service đó. Application vẫn tồn tại và đang thực hiện reconcile workload theo source của nó.

Tắt auto-prune cũng không tự cấm một thao tác manual sync có prune được người dùng cho phép. Khi cần giữ một resource trong các tình huống sync hoặc Application deletion cụ thể, xem các sync options tương ứng như Prune=false hoặc Delete=false và hiểu đúng phạm vi từng option. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/), [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### 4.3. CLI cascade là quyết định xóa riêng

`argocd app delete` mặc định thực hiện cascade. Khi mục tiêu là gỡ quản lý nhưng giữ workload, phải lựa chọn non-cascade tường minh theo runbook. Yêu cầu cascade qua CLI có thể thêm deletion finalizer dù set trước đó bật preserve=true.

Không kiểm tra cờ của set rồi bỏ qua các tùy chọn trong dialog/UI hoặc CLI delete. Kết quả phụ thuộc thao tác thực sự được gửi cùng metadata live của Application.

## 5. Bật cờ sau khi Application đã tồn tại

Một cách hiểu dễ sai là cờ chỉ tác động Application tạo mới và finalizer cũ luôn tồn tại. Cách hiểu ngược lại cũng nguy hiểm: sửa YAML thành true là mọi Application chắc chắn đã an toàn ngay lập tức.

Trong mã nguồn stable được đối chiếu, controller cập nhật finalizers theo Application được sinh, ngoài những finalizer đặc biệt được bảo toàn theo logic controller. Vì vậy, nếu template không khai báo deletion finalizer và việc cập nhật được phép, chuyển false sang true có thể làm finalizer tự thêm trước đó được gỡ khi reconcile thành công. [ApplicationSet controller implementation](https://github.com/argoproj/argo-cd/blob/stable/applicationset/controllers/applicationset_controller.go).

Tuy nhiên, trước khi xóa vẫn phải xác minh:

1. Manifest live của set đã nhận cấu hình mới từ Git/chủ quản chưa.
2. Controller có reconcile thành công và policy có cho phép update Application không.
3. Template có finalizer khai báo trực tiếp hoặc có nguồn khác đang thêm lại không.
4. Từng Application đã có finalizer nào, UID nào và có deletionTimestamp chưa.
5. Phiên bản controller/CRD có hành vi đúng với runbook đã thử nghiệm không.

Với create-only hoặc update đang thất bại, metadata cũ có thể chưa đổi. Không tiếp tục xóa chỉ vì điều kiện trên file Git đã đúng.

Nếu Application đã có deletionTimestamp và quá trình xóa đang chạy, bật cờ không phải thao tác khôi phục. Workload có thể đã bị xóa một phần. Thu thập inventory còn lại, trạng thái operation và lỗi controller trước khi quyết định xử lý; không gỡ hàng loạt finalizer như cách hủy xóa mặc định.

## 6. Lab giữ ConfigMap khi Application được gỡ

### 6.1. Phạm vi và chuẩn bị

Dùng cluster lab riêng, Argo CD và ApplicationSet controller hoạt động, CLI tương thích server, kubectl và jq. Các lệnh dưới đây là Bash; PowerShell cần đổi cách gán biến, quote và nối dòng. Đây là hướng dẫn thực hành, không phải thao tác đã chạy trên cluster của bạn.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
set -o pipefail
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Xác nhận context của management cluster và installation. Destination nội bộ `https://kubernetes.default.svc` thuộc cluster của Argo CD installation đó.

Lab tạo hai Application retained-a/retained-b, mỗi Application triển khai một ConfigMap retention-demo vào retain-a/retain-b. Namespace chuẩn bị ngoài Application, không có dữ liệu thật hoặc storage cần giữ lâu dài.

Kiểm tra tên chưa thuộc chủ quản khác rồi tạo namespace:

```bash
kubectl --context "$KUBE_CONTEXT" create namespace retain-a
kubectl --context "$KUBE_CONTEXT" create namespace retain-b
```

Nếu đã tồn tại, kiểm tra nội dung và quyền sở hữu trước khi tiếp tục. Không dùng namespace đang chạy dịch vụ thật.

### 6.2. Manifest workload và project

Repository lab có cấu trúc:

```text
bootstrap/
  retention-project.yaml
  retention-appset.yaml
workloads/
  retention/
    configmap.yaml
```

File `workloads/retention/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retention-demo
  labels:
    training.example.com/lab: preserve-resources
data:
  purpose: observe-resource-retention
  message: keep-this-object-for-handoff
```

Không khai báo namespace trong manifest workload. Hai Application sẽ triển khai vào hai namespace khác nhau.

File `bootstrap/retention-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: retention-lab
  namespace: argocd
spec:
  description: Retain ConfigMaps when generated Applications are removed
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: retain-a
    - server: https://kubernetes.default.svc
      namespace: retain-b
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay URL ví dụ bằng repository thật trong tất cả manifest. Commit/review và đưa workload lên main trước khi sync. Credential Git được quản trị riêng, không ghi vào file này.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/retention-project.yaml
```

### 6.3. ApplicationSet bảo toàn workload

File `bootstrap/retention-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: retention-lab
  namespace: argocd
  labels:
    training.example.com/lab: preserve-resources
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - key: a
            targetNamespace: retain-a
          - key: b
            targetNamespace: retain-b
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'retained-{{ .key }}'
      labels:
        governance.example.com/set-key: retention-lab
        training.example.com/lab: preserve-resources
    spec:
      project: retention-lab
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: workloads/retention
        directory:
          recurse: false
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ .targetNamespace }}'
      syncPolicy: {}
```

Template không có finalizer và không bật auto-sync. Lab cần policy hiệu lực cho phép set xóa Application khi phần tử rời generator; quản trị viên kiểm tra cấu hình controller trước phần thử nghiệm đó. Không đổi policy toàn controller của một installation dùng chung chỉ để hoàn tất lab.

### 6.4. Preview, tạo set và kiểm tra finalizer

```bash
argocd appset generate bootstrap/retention-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Đầu ra phải đúng retained-a và retained-b, cùng project retention-lab, destination retain-a/retain-b, source workload đã chuẩn bị và không có deletion finalizer. Preview lỗi hoặc sinh đối tượng khác dự kiến thì dừng, không apply output Application riêng bằng tay.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/retention-appset.yaml

kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset retention-lab -o yaml
kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application retained-a retained-b -o json \
  | jq '.items[] | {name: .metadata.name, uid: .metadata.uid,
       owners: .metadata.ownerReferences, finalizers: (.metadata.finalizers // []),
       deletionTimestamp: .metadata.deletionTimestamp}'
```

Chờ reconcile. Mỗi Application phải có owner reference về set hiện tại, không có deletionTimestamp và trong lab phải có finalizers rỗng. Nếu có finalizer ngoài dự kiến, dừng để tìm nguồn thêm; không patch null theo thói quen.

Kiểm tra tự động điều kiện metadata tối thiểu của lab:

```bash
if ! kubectl --context "$KUBE_CONTEXT" -n argocd \
  get application retained-a retained-b -o json \
  | jq -e '(.items | length == 2) and
      all(.items[];
        .metadata.deletionTimestamp == null and
        ((.metadata.finalizers // []) | length == 0))'; then
  printf '%s\n' 'STOP: unexpected Application deletion state or finalizers'
  exit 1
fi
```

Phép kiểm tra này dùng finalizers rỗng vì lab không cần hook/finalizer nào khác. Runbook production cần phân loại rõ từng finalizer và controller chịu trách nhiệm thay vì áp dụng điều kiện rỗng cho mọi hệ thống.

### 6.5. Triển khai hai ConfigMap và lưu bằng chứng

Xem từng Application và diff; chỉ nên có một ConfigMap retention-demo ở namespace tương ứng. Sau khi xác nhận:

```bash
argocd app sync retained-a --argocd-context "$ARGO_CONTEXT"
argocd app sync retained-b --argocd-context "$ARGO_CONTEXT"
argocd app wait retained-a --sync --timeout 120 --argocd-context "$ARGO_CONTEXT"
argocd app wait retained-b --sync --timeout 120 --argocd-context "$ARGO_CONTEXT"

kubectl --context "$KUBE_CONTEXT" -n retain-a get configmap retention-demo -o yaml
kubectl --context "$KUBE_CONTEXT" -n retain-b get configmap retention-demo -o yaml
```

Lưu UID của từng ConfigMap trong phiên shell thực hành:

```bash
CM_A_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n retain-a \
  get configmap retention-demo -o jsonpath='{.metadata.uid}')
CM_B_UID_BEFORE=$(kubectl --context "$KUBE_CONTEXT" -n retain-b \
  get configmap retention-demo -o jsonpath='{.metadata.uid}')

if [ -z "$CM_A_UID_BEFORE" ] || [ -z "$CM_B_UID_BEFORE" ]; then
  printf '%s\n' 'STOP: missing baseline ConfigMap UID'
  exit 1
fi
```

Tên còn tồn tại sau thí nghiệm chưa đủ chứng minh tài nguyên được giữ nguyên: có thể nó đã bị xóa rồi được controller khác tạo lại. UID trước/sau giúp phân biệt hai trường hợp, còn data và trạng thái workload cho biết nội dung/chức năng có như mong đợi không.

Ghi thêm thời điểm, revision sync và inventory tài nguyên. Lab ConfigMap không có Pod hay dữ liệu lưu trữ; với workload thật cần cả bằng chứng khả dụng, dữ liệu và phụ thuộc, không chỉ UID của một đối tượng.

## 7. Thử Application rời tập generator nhưng workload còn

Thay List trong file `bootstrap/retention-appset.yaml` để chỉ giữ phần tử b:

```yaml
generators:
  - list:
      elements:
        - key: b
          targetNamespace: retain-b
```

Giữ nguyên preserveResourcesOnDeletion=true và template không có finalizer. Review thay đổi với tác động rõ ràng: Application retained-a sẽ rời tập, ConfigMap ở retain-a cần được giữ; retained-b vẫn quản lý namespace retain-b.

Preview lại toàn bộ manifest:

```bash
argocd appset generate bootstrap/retention-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Đầu ra phải có đúng retained-b, destination retain-b. Đây là thay đổi xóa có chủ đích trong lab; không thử bằng cách làm generator trả tập rỗng do lỗi credential hoặc regex.

Ngay trước apply, kiểm tra retained-a vẫn chưa có deletionTimestamp và finalizers vẫn rỗng. Sau đó cập nhật qua đường quản trị đã thống nhất:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/retention-appset.yaml

kubectl --context "$KUBE_CONTEXT" -n argocd wait \
  --for=delete application/retained-a --timeout=120s

kubectl --context "$KUBE_CONTEXT" -n argocd get application retained-b
kubectl --context "$KUBE_CONTEXT" -n retain-a get configmap retention-demo -o yaml
```

Kết quả mong đợi:

| Đối tượng | Sau reconcile |
| --- | --- |
| ApplicationSet retention-lab | Vẫn tồn tại, chỉ sinh b |
| Application retained-a | Đã được xóa |
| Application retained-b | Vẫn tồn tại |
| ConfigMap retain-a/retention-demo | Vẫn tồn tại |
| ConfigMap retain-b/retention-demo | Vẫn tồn tại, còn được retained-b quản lý |

Kiểm tra ConfigMap a không bị tạo lại:

```bash
CM_A_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n retain-a \
  get configmap retention-demo -o jsonpath='{.metadata.uid}')

if [ -z "$CM_A_UID_AFTER" ] || [ "$CM_A_UID_BEFORE" != "$CM_A_UID_AFTER" ]; then
  printf '%s\n' 'STOP: ConfigMap a is missing or was recreated'
  exit 1
fi
```

Nếu retained-a không bị xóa, kiểm tra policy hiệu lực và conditions của set trước khi kết luận preserve đã giữ Application. Cờ này không có mục tiêu giữ Application; policy không cho delete mới là một lý do khác.

Nếu Application đã mất nhưng ConfigMap còn, giữ lại bằng chứng tracking/labels của tài nguyên để phục vụ bàn giao. Metadata có thể vẫn nhắc Application cũ; nó không chứng minh Application đó còn đang quản lý tài nguyên.

## 8. Thử xóa set còn lại nhưng giữ workload

Tại bước này set chỉ sinh retained-b. Xác nhận không có Application quản trị hoặc quy trình bootstrap nào sẽ tạo lại set sau khi xóa. Nếu có, gỡ set khỏi nguồn quản trị theo review trước; không chỉ xóa live rồi chờ nó xuất hiện lại.

Kiểm tra lần cuối:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset retention-lab -o yaml
kubectl --context "$KUBE_CONTEXT" -n argocd get application retained-b -o json \
  | jq '{name: .metadata.name, owners: .metadata.ownerReferences,
         finalizers: (.metadata.finalizers // []),
         deletionTimestamp: .metadata.deletionTimestamp}'
```

Trong lab, retained-b phải có owner reference tới set hiện tại, không có finalizer và chưa xóa. Nếu khác, dừng để giải thích trạng thái trước khi gửi lệnh delete.

Xóa set theo cascade Kubernetes để quan sát Application phụ thuộc bị xóa, workload vẫn còn:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd delete applicationset retention-lab \
  --cascade=foreground --wait=true --timeout=120s

kubectl --context "$KUBE_CONTEXT" -n argocd get application retained-b
kubectl --context "$KUBE_CONTEXT" -n retain-b get configmap retention-demo -o yaml
```

Lệnh get Application phải trả NotFound, không phải lỗi quyền/kết nối bị hiểu nhầm thành không tồn tại. ConfigMap b vẫn còn. Kiểm tra UID:

```bash
CM_B_UID_AFTER=$(kubectl --context "$KUBE_CONTEXT" -n retain-b \
  get configmap retention-demo -o jsonpath='{.metadata.uid}')

if [ -z "$CM_B_UID_AFTER" ] || [ "$CM_B_UID_BEFORE" != "$CM_B_UID_AFTER" ]; then
  printf '%s\n' 'STOP: ConfigMap b is missing or was recreated'
  exit 1
fi
```

Kết quả cần ghi nhận là set và hai Application đã mất theo từng bước, hai ConfigMap vẫn giữ UID ban đầu và nội dung dự kiến. Không dùng `argocd app delete retained-b` với cascade mặc định trong thí nghiệm này: thao tác đó sẽ gửi một yêu cầu xóa workload khác với mục tiêu đang chứng minh.

Lab chứng minh một đường xóa cụ thể trong điều kiện kiểm soát được. Nó không chứng minh workload thật luôn khả dụng hoặc mọi loại tài nguyên đều có cùng vòng đời với ConfigMap.

## 9. Nếu muốn giữ cả Application, chọn orphan set

Đây là biến thể riêng, thực hiện trên một lượt lab khác hoặc môi trường thử nghiệm mới. Khi muốn bỏ set nhưng giữ Application tiếp tục quản lý workload, có thể xóa set bằng orphan:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset retention-lab --cascade=orphan
```

Kubernetes orphan giữ dependent theo cơ chế propagation thay vì xóa chúng cùng owner. Chờ và kiểm tra ownerReferences, Application status cùng nguồn quản trị còn lại. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

Orphan set không tự vô hiệu hóa auto-sync, không xóa finalizer của Application và không chuyển responsibility sang nhóm khác. Nếu Application cũ có deletion finalizer, lần xóa Application tiếp theo vẫn có thể kéo theo xóa workload. Nếu Application còn auto-sync, nó vẫn có thể áp dụng thay đổi từ Git.

Do đó, hai quy trình này có kết quả khác nhau:

| Quy trình | Application sau bước xóa set | Trách nhiệm tiếp theo |
| --- | --- | --- |
| Xóa set cascade, Application không có deletion finalizer | Application có thể bị xóa, workload được giữ | Phân công quản lý tài nguyên còn lại |
| Xóa set orphan | Application được giữ | Xác định nguồn quản trị Application và sync policy |

Không dùng orphan như tên gọi thay thế cho preserveResourcesOnDeletion. Một cái tác động quan hệ set/Application tại thao tác xóa; một cái tác động cách ApplicationSet cấu hình đường xóa workload.

## 10. Quy trình thay false thành true cho hệ thống đang có

Trước thay đổi, lập inventory từng Application thuộc UID set hiện tại và finalizers live. Đừng chỉ lọc theo label đặt thủ công rồi suy luận mọi đối tượng đó đều là con của set.

Một quy trình có thể review gồm:

1. Ghi rõ workload nào cần giữ, ai tiếp quản và lý do gỡ Application.
2. Xác định chủ quản của ApplicationSet và đưa preserveResourcesOnDeletion=true vào nguồn khai báo đúng.
3. Kiểm tra template không yêu cầu deletion finalizer; kiểm tra policy hiệu lực cho phép update.
4. Preview Application sẽ sinh, review thay đổi finalizers và các field khác trước apply.
5. Sync/apply set qua chủ quản, chờ reconcile thành công.
6. Đọc lại finalizers của từng Application; đối chiếu UID và bảo đảm chưa có deletionTimestamp.
7. Chỉ sau khi trạng thái live đạt điều kiện giữ workload mới thực hiện bước gỡ Application/set đã duyệt.

Không chỉ chạy một lệnh patch cờ rồi delete ngay trong cùng script mà không kiểm tra kết quả trung gian. Reconcile có độ trễ, update có thể bị policy/permission từ chối hoặc template vẫn thêm finalizer.

Nếu controller phiên bản đang dùng không đưa metadata về trạng thái mong muốn, dừng bước delete và xây dựng thao tác metadata riêng theo inventory cùng runbook được duyệt. Gỡ finalizer có thể là quyết định có chủ đích để giữ tài nguyên, nhưng phải biết chính xác finalizer nào, vì sao nó tồn tại và ai quản lý phần còn lại. Không xóa tất cả finalizers chỉ để lệnh delete hoàn tất.

Đổi true về false cũng phải review như thay chính sách vòng đời. Khi controller có thể cập nhật Application và template không có finalizer khác ảnh hưởng logic, deletion finalizer tự động có thể xuất hiện lại; lần xóa sau có thể dọn workload. Kiểm tra live sau mỗi lần chuyển chính sách, không chỉ khi chuyển sang chế độ giữ.

## 11. Sau khi giữ workload, quản lý nó bằng gì?

### 11.1. Giữ tài nguyên không đồng nghĩa giữ cơ chế GitOps

Sau lab, ConfigMap a và b còn trong cluster nhưng hai Application cũ đã mất. Argo CD không còn thực hiện vòng reconcile thông qua những Application đó. Metadata tracking có thể còn tham chiếu tên cũ; đó là dấu vết, không phải một controller đang hoạt động. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Với Deployment, các controller Kubernetes tương ứng vẫn có thể duy trì Pod theo spec hiện tại. Điều này khác việc GitOps tiếp tục so sánh và cập nhật spec Deployment theo Git. Cần phân biệt khả năng một workload tiếp tục chạy với việc nó còn được quản trị cấu hình đầy đủ.

Hồ sơ bàn giao nên có:

```text
Tài nguyên được giữ: group/kind/namespace/name và UID
Nguồn quản lý cũ: Argo instance, ApplicationSet và Application
Revision triển khai gần nhất: ...
Cách gỡ quản lý: ...
Finalizer/ownerReference đã xác minh: ...
Owner vận hành tiếp nhận: ...
Nguồn desired state tiếp theo: ...
Theo dõi drift và sự cố trong giai đoạn chuyển: ...
Thời hạn giữ và quyết định dọn: ...
```

### 11.2. Bàn giao sang Application khác hoặc công cụ khác

Trước khi nhận quản lý, kiểm tra manifest desired của chủ mới có biểu diễn đúng các tài nguyên còn lại không. Tài nguyên mà chủ mới coi là thừa có thể bị prune sau này; tài nguyên khác tên có thể bị tạo thêm thay vì tiếp quản đối tượng cũ.

Không sao chép tracking annotation hoặc gán owner reference bằng tay để giả lập việc bàn giao. Cần quy trình migration biết rõ installation, tracking method, identity, shared resources và hành vi sync/prune. Thử trong lab, so sánh diff rồi xác nhận UID và chức năng sau handoff.

Không để nguồn cũ tự tái tạo Application cùng tên trong khi chủ mới đã bắt đầu quản lý. Application mới cùng tên nhưng UID khác có thể lại nhắm các tài nguyên đã giữ; phải dự đoán trước tác động render/sync/prune của nó.

### 11.3. Bảo vệ dữ liệu là một quyết định riêng

preserveResourcesOnDeletion không tạo snapshot, backup, kiểm tra restore hay khóa xóa từ API Kubernetes. Với storage hoặc database, cần đánh giá dữ liệu và chính sách vòng đời của tài nguyên lưu trữ/ứng dụng riêng. Một PVC còn tồn tại không tự chứng minh database nhất quán hoặc đủ khả năng phục hồi.

Tài nguyên còn lại vẫn có thể bị xóa bởi thao tác trực tiếp, xóa namespace, controller/operator khác hoặc chính sách ngoài Argo CD. Chỉ giữ cờ trong manifest set không ngăn các đường đó.

## 12. Chẩn đoán khi kết quả khác dự kiến

| Hiện tượng | Hướng kiểm tra |
| --- | --- |
| preserve=true nhưng Application còn resources-finalizer | Template khai báo trực tiếp; reconcile/update chưa chạy; policy cấm update; nguồn khác thêm lại |
| Application không bị xóa khi rời generator | applicationsSync/policy controller có cấm delete; generation có lỗi; tập mong muốn thực tế chưa đổi |
| Set xóa nhưng Application còn | Orphan propagation, finalizers, policy và trạng thái garbage collection |
| Application đã mất, workload cũng mất | Finalizer live tại thời điểm xóa; CLI/UI cascade; prune trước đó; namespace hoặc controller khác |
| Workload còn tên cũ nhưng UID đổi | Tài nguyên có thể đã được tạo lại; xem events/audit và controller chủ quản |
| Workload còn nhưng thay đổi ngoài dự kiến | Còn Application/chủ quản khác; auto-sync hoặc operator khác đang hoạt động |
| Application kẹt deletionTimestamp | Controller phụ trách finalizer chưa hoàn tất; lỗi quyền/kết nối/tài nguyên đích |

Thông tin tối thiểu để điều tra:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset retention-lab -o yaml
kubectl --context "$KUBE_CONTEXT" -n argocd get application retained-b -o yaml
kubectl --context "$KUBE_CONTEXT" -n retain-b get configmap retention-demo -o yaml
```

Chỉ chạy lệnh cho đối tượng còn tồn tại; sau mỗi giai đoạn lab, NotFound ở đối tượng đã xóa là kết quả dự kiến. Ghi rõ timestamp, UID và tên cluster để không nhầm các lần tạo lại.

Nếu workload đang biến mất, đừng coi việc sửa cờ rồi refresh UI là bằng chứng đã hủy xóa. Cần kiểm tra actual state, operation/event và audit có sẵn của môi trường. Đừng dump toàn bộ Secret hoặc dữ liệu nhạy cảm để lập ticket sự cố.

## 13. Dọn phần còn lại của lab

Tại cuối đường lab chính, set và Applications đã không còn, hai ConfigMap vẫn được giữ. Sau khi thu bằng chứng, chủ đích chuyển sang dọn đúng hai tài nguyên đó.

Kiểm tra chúng còn đúng UID ban đầu, đúng namespace và label lab; xác nhận không có chủ mới tiếp nhận chúng. Sau đó xóa tên cụ thể:

```bash
kubectl --context "$KUBE_CONTEXT" -n retain-a delete configmap retention-demo
kubectl --context "$KUBE_CONTEXT" -n retain-b delete configmap retention-demo

kubectl --context "$KUBE_CONTEXT" -n retain-a get configmap retention-demo
kubectl --context "$KUBE_CONTEXT" -n retain-b get configmap retention-demo
```

Kết quả mong đợi là NotFound cho cả hai. Đây là thao tác dọn tường minh sau thí nghiệm giữ, không phải cờ tự hết hiệu lực. Không dùng một label selector rộng để xóa mọi tài nguyên có chữ retain trong tên.

Nếu bạn chọn biến thể giữ Application bằng orphan, hãy hoàn tất quyết định xóa/giữ Application và workload theo runbook của biến thể đó trước; không trộn bước dọn giữa hai đường mà chưa kiểm tra inventory.

Namespace và project chỉ được gỡ khi không còn tài nguyên hoặc Application khác dùng. Cập nhật nguồn bootstrap để set/Application không bị tạo lại trong lần triển khai tiếp theo. Giữ tài liệu và bằng chứng lab ngoài thư mục manifest đang được quản lý.

## 14. Tự kiểm tra hiểu biết

**1. preserveResourcesOnDeletion=true có giữ Application khi xóa set không?**

Không bảo đảm. Owner reference vẫn có thể khiến Application bị xóa; mục đích của cờ là tránh đường xóa workload qua finalizer tự thêm.

**2. Tắt auto-prune có đạt cùng mục tiêu không?**

Không. Auto-prune liên quan sync workload khi Application hoạt động; Application deletion dùng cơ chế khác.

**3. Vì sao template có finalizer vẫn nguy hiểm khi preserve=true?**

Cờ ngăn tự thêm finalizer, không hủy yêu cầu finalizer được khai báo trực tiếp trong template. Cần xem metadata live trước xóa.

**4. Bật cờ sau có chắc finalizer cũ luôn giữ nguyên không?**

Không. Controller có thể cập nhật finalizers theo đầu ra sinh nếu policy và reconcile cho phép. Cũng không được giả định nó đã đổi chỉ vì Git đổi; kiểm tra từng Application thực tế.

**5. Vì sao CLI delete cần chỉ định đúng cascade dù đã bật preserve?**

CLI cascade có thể thêm deletion finalizer để yêu cầu xóa workload. Đó là quyết định xóa riêng của thao tác người dùng.

**6. Workload cùng tên còn sau xóa có đủ chứng minh được giữ nguyên không?**

Chưa. Đối chiếu UID, data/trạng thái và nguồn quản lý để loại trừ việc bị xóa rồi tạo lại.

**7. Ai chịu trách nhiệm sau khi Application mất nhưng workload còn?**

Owner được chỉ định trong kế hoạch bàn giao hoặc nghỉ hưu. Tài nguyên còn tồn tại không tự có người quản lý cấu hình, drift và dọn cuối cùng.

Sử dụng preserveResourcesOnDeletion đúng nghĩa là chủ động chọn giữ workload ở một bước của vòng đời xóa. Bằng chứng quyết định nằm ở finalizer và quan hệ sở hữu thực tế, thao tác delete được gửi cùng kế hoạch quản lý tài nguyên còn lại.