# Xác định quyền sở hữu tài nguyên bằng resource tracking

Resource tracking là cơ chế Argo CD liên kết những resource live với Application quản lý chúng. Liên kết này giúp hệ thống đối chiếu desired/live, nhận diện tài nguyên không còn trong nguồn và xử lý vòng đời theo cấu hình.

Trước khi sửa, chuyển giao hoặc prune một object, người vận hành cần xác định Application nào đang theo dõi nó và bằng chứng nào làm cơ sở cho kết luận đó. Một namespace đích, tên file hoặc label ứng dụng thông thường chưa đủ để chứng minh ownership theo Argo CD.

Bài học thuộc chương **Vòng đời tài nguyên** của module **DEVOPS_ARGO_CD**, tập trung vào cách đọc tracking metadata và nối nó với nguồn Git, trạng thái Application cùng trách nhiệm vận hành.

## 1. Phân biệt bốn loại quan hệ quản lý

| Quan hệ | Câu hỏi | Dữ liệu thường xem |
|---|---|---|
| Argo CD resource tracking | Object live được liên kết với Application nào? | Tracking annotation/label theo cấu hình |
| Kubernetes owner/dependent | Object này do resource cha nào sở hữu theo API? | `metadata.ownerReferences` |
| Field management | Workflow nào quản lý từng nhóm field? | `metadata.managedFields` |
| Quyền truy cập | Danh tính nào được phép đọc/ghi/xóa? | RBAC và credential thực thi |

Những quan hệ có thể cùng tồn tại nhưng không thay thế nhau. Ví dụ Deployment thuộc Application, ReplicaSet có ownerReference tới Deployment, còn replica count có thể do một workflow autoscaling duy trì.

OwnerReferences phục vụ quan hệ owner/dependent của Kubernetes; resource tracking không phải việc Argo CD tạo ownerReference từ mọi workload tới Application. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

### Theo dõi một object không có nghĩa quyết định mọi field

ManagedFields ghi nhận quản lý field theo workflow, đặc biệt trong server-side apply. Nó có vai trò khác với liên kết object/Application. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Tương tự, tracking không cấp quyền RBAC và không ngăn một danh tính khác có quyền API ghi vào cùng resource. Cần thiết kế phạm vi quản lý ngoài việc đọc metadata.

## 2. Bắt đầu bằng định danh resource đầy đủ

Trước khi tìm Application, chốt đối tượng đang điều tra:

```text
Cluster
API group + kind
Namespace nếu resource có phạm vi namespace
Name
UID nếu cần phân biệt những lần tạo lại
```

Hai ConfigMap cùng tên ở hai namespace không phải cùng object. Hai resource cùng tên trên hai cluster cũng không phải cùng object. UID giúp nhận ra object cũ đã bị xóa và tên đó được tạo lại.

Bản ghi ví dụ:

```text
Cluster: staging-cluster
Group/kind: apps/Deployment
Namespace/name: catalog-staging/catalog-api
UID: giá trị đọc từ object live
```

Nếu chỉ gửi ảnh cây resource không có cluster hoặc namespace, người nhận có thể gắn ownership với sai môi trường.

### Desired là một bằng chứng khác với live tracking

Resource đang xuất hiện trong nguồn Application cho biết ý định khai báo hiện tại. Tracking metadata trên live cho biết liên kết đang được hệ thống nhận diện.

Resource mới chưa có live, resource vừa chuyển nguồn hoặc object bị công cụ khác sửa metadata cần được đọc cả hai phía. Đừng kết luận “không có tracking nên Argo CD không bao giờ chạm tới” nếu một Application vẫn đang khai báo cùng danh tính đó.

## 3. Ba phương pháp tracking chính

Argo CD hỗ trợ các phương pháp:

| Phương pháp | Dữ liệu dùng để nhận diện liên kết |
|---|---|
| `annotation` | Annotation tracking có thông tin resource |
| `annotation+label` | Annotation dùng cho tracking, label bổ sung phục vụ thông tin/tích hợp |
| `label` | Label theo key được cấu hình |

Tài liệu hiện hành mô tả annotation là phương pháp mặc định. Tuy nhiên, hệ thống đã cài có thể dùng cấu hình tường minh hoặc hành vi mặc định theo phiên bản trước. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Đọc cấu hình hiệu lực trước khi suy từ một key quen thuộc. Trong `annotation+label`, label có mặt không có nghĩa nó là nguồn quyết định tracking.

### Cấu hình thuộc instance, không chỉ một Application

Những key liên quan trong Argo CD ConfigMap gồm:

```yaml
data:
  application.resourceTrackingMethod: annotation
  application.instanceLabelKey: app.kubernetes.io/instance
```

Đây là đoạn minh họa vị trí cấu hình, không phải yêu cầu thay toàn bộ ConfigMap của một instance đang hoạt động. Đối chiếu tài liệu cấu hình cùng phiên bản. [argocd-cm reference](https://raw.githubusercontent.com/argoproj/argo-cd/stable/docs/operator-manual/argocd-cm.yaml).

## 4. Đọc tracking annotation theo danh tính nó tham chiếu

Annotation thường gặp:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/tracking-id: catalog-staging:apps/Deployment:catalog-staging/catalog-api
```

Có thể đọc ví dụ thành:

```text
Application được tham chiếu: catalog-staging
Group/kind:                 apps/Deployment
Namespace/name:             catalog-staging/catalog-api
```

Đối với core API group, phần group có thể trống:

```yaml
argocd.argoproj.io/tracking-id: tracking-lab:/ConfigMap:gitops-tracking-lab/tracking-owned
```

Đây là ví dụ để đọc, không phải hướng dẫn tự đóng dấu nhận quyền lên object đang dùng chung. Tracking ID nên được đối chiếu với metadata do đường sync thật tạo ra và cấu hình instance.

Cơ chế build/parse tracking ID ghi nhận Application, group, kind, namespace và name. [Resource tracking implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/util/argo/resource_tracking.go).

### Không suy API version từ annotation

Tracking ID không phải bản ghi toàn bộ nguồn triển khai hoặc cấu hình API. Để biết version nguồn/manifest, đọc Application và operation tương ứng.

Với resource cấp cluster hoặc Application được cấu hình ở namespace khác mặc định, đừng tự dựng chuỗi theo trí nhớ. Đọc giá trị hệ thống thực sự tạo và quy tắc của phiên bản đang vận hành.

## 5. Label tracking và label nghiệp vụ có thể khác nhau

Trong mode label, key mặc định quen thuộc là:

```text
app.kubernetes.io/instance
```

Instance có thể chọn key khác, chẳng hạn:

```yaml
data:
  application.instanceLabelKey: argocd.argoproj.io/instance
```

Một chart hoặc operator cũng có thể dùng instance label cho mục đích riêng. Nếu trùng key có ý nghĩa tracking, việc đổi label có thể ảnh hưởng liên kết mà Argo CD nhận diện.

### Label có ràng buộc của Kubernetes

Label value có giới hạn và cú pháp riêng, gồm giới hạn độ dài 63 ký tự. Do đó, không mặc định tên Application dài sẽ luôn được biểu diễn nguyên vẹn trong label. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Hành vi validation hoặc rút gọn cần được đối chiếu theo mode/phiên bản; đừng dùng prefix bị cắt làm định danh duy nhất. Annotation+label có thể cung cấp label thông tin nhưng vẫn dùng annotation làm nguồn tracking.

### Tách key theo mục đích vận hành

Một key như `learning.example.com/application` có thể phục vụ phân loại trong lab. Nó không trở thành tracking key chỉ vì giá trị trùng tên Application.

Khi thay instance label key trong hệ thống thật, cần review những selector của Service, workload, NetworkPolicy hoặc tích hợp đang tham chiếu key cũ. Không sửa key tracking toàn instance như một cách xử lý cục bộ chưa được kiểm kê.

## 6. Nhiều Argo CD instance cần ngữ cảnh installation

Hai instance có thể cùng kết nối một cluster. Tên Application giống nhau ở hai nơi chưa đủ để xác định ai quản lý một object.

Cấu hình liên quan:

```yaml
data:
  installationID: staging-delivery
```

Resource được quản lý theo cơ chế tương ứng có thể mang annotation:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/installation-id: staging-delivery
```

Installation ID giúp phân biệt phạm vi nhận diện giữa các cài đặt. Nó vẫn không phải khóa ngăn mọi API write từ instance khác hoặc công cụ ngoài.

Khi điều tra, ghi:

```text
Argo CD instance → installation ID → Application → resource identity
```

Nếu không có quyền xem cấu hình instance, phối hợp với bên vận hành Argo CD để xác nhận. Đừng suy một instance là owner chỉ vì nó có thể kết nối cluster hoặc hiển thị object trên một màn hình.

### Không đổi installation ID để chuyển giao âm thầm

Thay ID là thay đổi ở phạm vi hệ thống nhận diện. Cần kiểm kê resource hiện hữu, kế hoạch metadata mới và việc đối chiếu sau chuyển đổi.

Khi nhiều instance vẫn cùng khai báo một object, đổi cách nhận diện chưa sửa việc nguồn desired đang cạnh tranh.

## 7. Annotation được sao chép có thể không tham chiếu chính object

Giả sử một công cụ sao chép ConfigMap từ namespace nguồn sang namespace khác và giữ nguyên annotation:

```text
Object gốc: namespace-a/settings
Tracking:   app-a:/ConfigMap:namespace-a/settings

Object sao chép: namespace-b/settings
Tracking còn nguyên: app-a:/ConfigMap:namespace-a/settings
```

Với annotation-based tracking, tracking trên bản sao không khớp danh tính bản sao. Tài liệu mô tả trường hợp này không tác động sync status và không được đánh dấu prune như một resource tự tham chiếu hợp lệ của Application gốc.

Điều này hỗ trợ những công cụ sao chép resource giữa namespace. Tuy nhiên, quan sát được annotation không tự đủ để gọi bản sao là resource được Application gốc quản lý theo cách giống bản gốc.

### Đối chiếu đủ group/kind/namespace/name

Nếu chỉ tách tên Application từ đầu chuỗi rồi bỏ phần resource phía sau, bạn có thể bỏ sót điểm quan trọng nhất trong trường hợp sao chép.

Trong controller có logic xác định resource tự tham chiếu trước khi đưa vào những quyết định đối chiếu liên quan. [Resource state processing](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/state.go).

Không tạo annotation sai danh tính để cố tránh prune. Nó làm mất độ tin cậy của bằng chứng và chưa xác định ai chịu trách nhiệm cập nhật object.

## 8. Cây resource không chỉ chứa resource được khai báo trực tiếp

Một Application có thể khai báo Deployment nhưng UI còn hiển thị ReplicaSet và Pod nhờ quan hệ của Kubernetes:

```mermaid
flowchart TD
    A[Application] -->|tracking và desired| B[Deployment]
    B -->|ownerReferences| C[ReplicaSet]
    C -->|ownerReferences| D[Pod]
```

Những cạnh không có cùng nghĩa. Argo CD có thể quan sát resource con mà không có manifest Git riêng cho từng Pod đó.

Trước khi sửa hoặc đưa resource con vào repository, hỏi:

- Nó do controller nào tạo?
- Desired nên nằm ở resource cha hay ở object con?
- Nếu sửa con, controller cha có tạo lại hoặc ghi đè không?
- Nó có tracking riêng hay chỉ xuất hiện qua quan hệ cha/con?

### Operator và tài sản được sinh

Với custom resource, operator có thể tạo Deployment, Secret hoặc tài nguyên ngoài cluster. Tracking CR không tự là bản kê đầy đủ mọi tài sản hoặc hiệu ứng do operator thực hiện.

Muốn xử lý lifecycle, nối Application với CR, CR với controller/tài nguyên sinh ra và hợp đồng cleanup của operator. Không dùng hình cây làm bằng chứng rằng mọi đối tượng có cùng cách prune.

## 9. Từ tracking tới quyết định prune có thêm điều kiện

Mô hình khái niệm:

```text
Object live được nhận diện thuộc Application
                 +
Không còn danh tính tương ứng trong desired hiện tại
                 ↓
Ứng viên cần đánh giá pruning
```

Còn phải xét quyền, lựa chọn prune, scope operation, options giữ resource, yêu cầu xác nhận và lifecycle Kubernetes. Tracking không phải lệnh xóa ngay lập tức.

Ngược lại, object không được Application này theo dõi và không thuộc desired của nó không tự trở thành đối tượng prune chỉ vì ở cùng namespace đích.

### Tracking sai có hai kiểu hệ quả

| Hệ quả | Ví dụ điều tra |
|---|---|
| Nhận sai phạm vi | Label do công cụ khác sao chép bị hiểu như ownership |
| Mất liên kết cần có | Metadata bị xóa/đổi khiến resource cũ khó được nhận diện |

Cả hai đều cần sửa nguồn gốc metadata và phạm vi quản lý. Không chỉ làm cho màu sync chuyển xanh rồi bỏ những object chưa có bên chịu trách nhiệm.

### Ownership dùng cho quyết định lifecycle cần thêm con người

Báo cáo “được Application A tracking” là kết luận kỹ thuật. Trước xóa một resource có dữ liệu hoặc dùng chung, vẫn cần biết ai đang sử dụng và ai có trách nhiệm chuyển giao/khôi phục.

## 10. Một resource có hai Application cùng khai báo

Nếu hai source render cùng cluster/group/kind/namespace/name, có thể hình thành cạnh tranh trên cùng object dù tên Application khác nhau.

Triệu chứng có thể gồm:

- Tracking metadata đổi qua lại.
- Cấu hình live thay đổi sau những operation khác nhau.
- Hai Application có diff khó giải thích.
- Một Application thấy resource đang liên kết với Application khác.

Có thể dùng cơ chế bảo vệ phù hợp:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Tùy chọn này giúp thất bại sync khi Argo CD phát hiện resource đã được Application khác áp dụng. Nó không thay toàn bộ việc thiết kế ownership hoặc bảo vệ khỏi công cụ ngoài Argo CD. [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

### Chuyển giao cần sửa cả hai đầu

Không chỉ đổi annotation từ tên A sang tên B. Một kế hoạch chuyển giao nên xác định nguồn nào ngừng khai báo, thao tác nào có thể prune, nguồn nào tiếp nhận và cách xác minh dữ liệu/live identity được giữ theo mục tiêu.

Hai bên tiếp tục reconcile desired trái nhau sẽ còn cạnh tranh dù đã từng patch một giá trị metadata đúng trong chốc lát.

## 11. Orphaned resource là tín hiệu điều tra, không phải lệnh xóa

Orphaned resources monitoring của Argo CD giúp phát hiện những top-level resource namespaced không thuộc Application theo phạm vi tính năng. Cấu hình nằm ở AppProject và có những ngoại lệ/bộ lọc riêng. [Orphaned Resources Monitoring](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/).

Cần phân biệt:

```text
Resource chưa được Argo CD quản lý
Resource được một công cụ khác quản lý có chủ đích
Resource dư thừa sau một lần migration sai
```

Cả ba có thể cần cách xử lý khác nhau. Không có tracking Argo CD không đồng nghĩa không có chủ sở hữu vận hành.

### Điều cần hỏi trước khi nhận quản lý

- Resource có nằm trong nguồn Git mong muốn không?
- Giá trị hiện tại có khác nội dung định áp dụng không?
- Một controller/công cụ khác còn ghi vào nó không?
- Có dữ liệu, địa chỉ hoặc danh tính cần giữ không?
- Khi nhận tracking, lifecycle prune/delete sẽ thay đổi thế nào?

Adoption nên đi qua khai báo và thao tác được kiểm chứng. Không biến việc gắn một key metadata thành toàn bộ quy trình nhận quyền.

## 12. Đổi tracking method là thay đổi phạm vi instance

Ví dụ chuyển từ label sang annotation cần một kế hoạch cập nhật metadata của resource đang có, không chỉ đổi một dòng cấu hình rồi giả định mọi object đã chuyển xong.

Tài liệu nâng cấp Argo CD 3.0 mô tả thay đổi mặc định sang annotation và những tình huống resource có thể bị bỏ lại nếu lần chuyển chưa cập nhật đầy đủ, đặc biệt khi có tối ưu chỉ apply resource lệch. [v2.14 to 3.0: annotation tracking](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#use-annotation-based-tracking-by-default).

Kế hoạch nên gồm:

1. Ghi phương pháp/label key/installation ID đang dùng.
2. Kiểm kê Application và resource có liên quan.
3. Đối chiếu hướng dẫn đúng phiên bản chuyển đổi.
4. Thực hiện những bước sync/migration cần thiết có phạm vi rõ.
5. Xác nhận tracking mới trên mẫu đại diện và kiểm tra phần dư thừa.
6. Giữ bằng chứng trước khi cho phép các quyết định xóa tiếp theo.

Không lấy việc app đang Synced làm bằng chứng mọi object đã được gắn metadata theo cơ chế mới. Trạng thái so sánh nội dung và quá trình chuyển tracking cần được kiểm tra riêng.

## 13. Lab: cùng namespace và label nghiệp vụ chưa phải cùng ownership

Lab dùng namespace `gitops-tracking-lab` đã tồn tại, một Application riêng và ConfigMap mới chưa có bên quản lý khác. Giữ tracking mode của instance hiện hành; không đổi cấu hình toàn hệ thống để làm bài.

### 13.1. Ghi cấu hình tracking hiệu lực

Nếu có quyền, chỉ đọc những field liên quan. Ví dụ PowerShell:

```powershell
$settings = kubectl get configmap argocd-cm -n argocd -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được cấu hình Argo CD' }
$settings.data.'application.resourceTrackingMethod'
$settings.data.'application.instanceLabelKey'
$settings.data.installationID
```

Field trống cần được giải thích bằng default của phiên bản đang cài, không tự suy nó luôn là label hoặc luôn là annotation. Nếu không có quyền, lấy xác nhận từ bên quản lý instance trước khi diễn giải lab.

### 13.2. Nguồn ConfigMap được Application quản lý

Trong path `labs/resource-tracking`, tạo `kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - owned.yaml
```

`owned.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: tracking-owned
  namespace: gitops-tracking-lab
  labels:
    learning.example.com/application: tracking-lab
data:
  origin: git
```

Không tự điền tracking annotation/label dành riêng cho Argo CD. Để đường sync của hệ thống tạo metadata tương ứng.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: tracking-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/resource-tracking
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-tracking-lab
```

Thay repository, kiểm tra project/quyền và tạo Application theo quy trình lab. Ví dụ không bật automated sync để có thể ghi mốc từng thao tác.

Commit/push rồi review/sync:

```bash
argocd app diff tracking-lab
argocd app sync tracking-lab
kubectl get configmap tracking-owned -n gitops-tracking-lab -o yaml --show-managed-fields
argocd app get tracking-lab -o tree
```

Đọc metadata dựa trên mode thực tế; ghi Application ID, resource identity, installation nếu có và UID.

### 13.3. Tạo ConfigMap ngoài desired có cùng label nghiệp vụ

Xác minh tên `tracking-outside` chưa tồn tại rồi tạo resource lab:

```bash
kubectl create configmap tracking-outside -n gitops-tracking-lab --from-literal=origin=manual-lab
kubectl label configmap tracking-outside -n gitops-tracking-lab learning.example.com/application=tracking-lab
kubectl get configmap tracking-outside -n gitops-tracking-lab -o yaml
```

Key `learning.example.com/application` ở đây chỉ là label nghiệp vụ của bài. Trước thực hành, bảo đảm instance không được cấu hình dùng chính key này cho tracking.

So sánh hai object:

| Thuộc tính | tracking-owned | tracking-outside |
|---|---|---|
| Namespace | Giống nhau | Giống nhau |
| Label nghiệp vụ mẫu | tracking-lab | tracking-lab |
| Nằm trong desired của Application | Có | Không |
| Tracking do sync Application tạo | Cần đọc theo mode | Không được giả định chỉ từ label nghiệp vụ |

Nếu orphan monitoring đã bật, resource ngoài có thể được hiển thị theo tính năng đó. Nếu chưa bật, không dùng việc thiếu dòng UI để kết luận object không tồn tại.

### 13.4. Quan sát ứng viên prune từ resource từng được quản lý

Sửa `kustomization.yaml` trong Git thành:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources: []
```

Commit/push revision mới và xác nhận render rỗng thành công. File owned.yaml có thể còn trong repository nhưng không còn được build vào desired.

```bash
argocd app get tracking-lab --refresh --show-operation
argocd app manifests tracking-lab
argocd app diff tracking-lab
argocd app sync tracking-lab --prune --dry-run
```

Chỉ trong lab riêng này, sau khi xác minh ứng viên xóa đúng là tracking-owned và không có tài nguyên dùng chung, thực hiện:

```bash
argocd app sync tracking-lab --prune
kubectl get configmap tracking-owned -n gitops-tracking-lab
kubectl get configmap tracking-outside -n gitops-tracking-lab -o yaml
```

Resource từng được Application theo dõi và không còn desired là đối tượng cần được đánh giá prune; ConfigMap ngoài không tự nằm trong tập đó vì chung namespace/label nghiệp vụ.

Phân biệt NotFound của object đã xóa với lỗi quyền hoặc kết nối. Ghi kết quả operation và trạng thái hai object cùng thời điểm.

### 13.5. Hoàn tất lab có trách nhiệm

Đưa nguồn về trạng thái muốn giữ sau bài thực hành. Nếu dọn ConfigMap tạo ngoài Application, làm theo phạm vi lab đã xác minh; đừng trông chờ Application tự nhận/xóa nó chỉ vì tên label giống nhau.

Điểm cần chứng minh là cách xác định ownership bằng nhiều bằng chứng, không phải khả năng xóa mọi object trong namespace.

## 14. Một quy trình đọc ownership trên hệ thống thật

```text
Chốt resource identity
        ↓
Đọc tracking method/key/installation của instance
        ↓
Đọc metadata live và đối chiếu tham chiếu chính object
        ↓
Tìm Application/nguồn/manifest liên quan
        ↓
Đọc ownerReferences và managedFields theo mục tiêu điều tra
        ↓
Xác nhận chủ sở hữu vận hành trước quyết định lifecycle
```

Những chẩn đoán cần tránh:

| Kết luận vội | Kiểm tra còn thiếu |
|---|---|
| Có instance label nên chắc thuộc app | Mode tracking và key hiệu lực |
| Ở namespace đích nên app quản lý | Desired và tracking của object |
| Tracking nói app A nên A quyết định mọi field | Field management và controller khác |
| Pod trong cây app có manifest Git riêng | Quan hệ owner/dependent |
| Bản sao có annotation nên sẽ prune cùng bản gốc | Annotation có khớp danh tính bản sao không? |
| Không có tracking nên không ai dùng | Chủ sở hữu ngoài Argo CD |
| Đổi metadata là chuyển giao xong | Hai nguồn còn reconcile và lifecycle xóa |
| Đổi tracking mode xong mọi object đã cập nhật | Bằng chứng migration/sync trên live |

## 15. Kết quả cần đạt khi xác định ownership

Bạn nên trả lời được instance nào nhận diện resource, Application nào liên quan, metadata nào có ý nghĩa tracking và resource nằm ở đâu trong nguồn desired.

Khi tách tracking khỏi ownerReferences, field management và quyền API, quyết định sửa/chuyển giao/xóa có cơ sở rõ hơn. Git giữ ý định quản lý, còn metadata live cùng trạng thái Application giúp kiểm chứng phạm vi đó trong vòng đời tài nguyên Kubernetes.