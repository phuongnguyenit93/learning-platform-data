# Lựa chọn client-side apply và server-side apply theo quyền quản lý trường

Chọn cách apply cần bắt đầu bằng câu hỏi: ai được duy trì những trường nào trên resource? Nếu Git, HPA, operator và công cụ khác cùng ghi vào một field nhưng không có thỏa thuận, thay đổi chế độ apply chưa tự giải quyết được việc tranh quyền.

Bài học thuộc chương **Tùy chọn đồng bộ** của module **DEVOPS_ARGO_CD**. Bạn sẽ so sánh client-side apply với server-side apply, đọc dấu vết field management và lựa chọn cấu hình Argo CD dựa trên phạm vi quản lý thực tế.

## 1. Phân biệt ba nghĩa của quyền và ownership

| Khái niệm | Câu hỏi | Bằng chứng thường dùng |
|---|---|---|
| Quyền Kubernetes/RBAC | Danh tính này có được tạo, patch, cập nhật resource không? | Role, binding, thông báo Forbidden |
| Argo CD resource tracking | Application nào đang theo dõi resource này? | Tracking annotation/label theo cấu hình instance |
| Field management | Workflow nào đang quản lý những field nào? | `metadata.managedFields` và hành vi apply |

Một resource thuộc Application không có nghĩa mọi field đều do Application quyết định. Ví dụ Deployment có cấu hình Pod từ Git, số replicas do HPA điều chỉnh và status do controller Kubernetes ghi.

Ngược lại, có tên manager trong managedFields không cấp thêm quyền RBAC. Field ownership là cơ chế phối hợp cập nhật dữ liệu, không phải hàng rào phân quyền bảo mật ở mức từng field.

### Bắt đầu bằng một bảng trách nhiệm

| Field hoặc nhóm field | Nguồn quyết định | Workflow ghi |
|---|---|---|
| Image và cấu hình container của ứng dụng | Repository triển khai | Argo CD |
| Replica count khi dùng autoscaling | Chính sách HPA và số liệu | HPA/controller tương ứng |
| Một annotation vận hành riêng | Hệ thống quản lý annotation đó | Workflow của hệ thống |
| Status và điều kiện runtime | Trạng thái thực tế | Controller Kubernetes/operator |

Bảng là ví dụ thiết kế. Trên hệ thống thật, phải xác minh field cụ thể, schema và những bên đang ghi trước khi lựa chọn apply.

## 2. Client-side apply tính thay đổi ở phía client

Với client-side apply, công cụ tính patch dựa trên manifest mong muốn, object live và cấu hình được lưu ở annotation:

```text
kubectl.kubernetes.io/last-applied-configuration
```

Ba nguồn dữ liệu giúp công cụ nhận diện field cần đặt hoặc bỏ đi khi cấu hình thay đổi. Tài liệu Kubernetes mô tả cơ chế này trong quản lý khai báo bằng file. [Declarative Management of Kubernetes Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/).

```mermaid
flowchart LR
    A[Manifest mới] --> D[Client tính patch]
    B[Live object] --> D
    C[Last-applied configuration] --> D
    D --> E[API server nhận patch]
    E --> F[Object sau cập nhật]
```

Đặc điểm cần đánh giá:

- Annotation lưu một bản cấu hình trước, vì vậy kích thước và lịch sử của nó có ảnh hưởng.
- Field bị loại khỏi cấu hình có thể được xử lý khác với field chưa từng được khai báo.
- Một thay đổi live ngoài luồng apply cần được hiểu cùng dữ liệu cấu hình trước đó.

Client-side apply vẫn làm việc với API server; từ “client-side” nói về nơi tính logic apply, không có nghĩa bỏ qua validation, admission hoặc quyền của Kubernetes.

### managedFields vẫn có thể tồn tại

Không dùng sự xuất hiện của managedFields làm bằng chứng duy nhất rằng resource đã được áp dụng bằng SSA. Những thao tác ghi khác cũng có thể được API server ghi nhận với operation Update.

Muốn hiểu chế độ hiện tại, đọc cả policy/options, operation thực thi, last-applied và các entry managedFields liên quan.

## 3. Server-side apply gửi ý định và để API server quản lý merge

Server-side apply, gọi tắt SSA, gửi phần object thể hiện ý định quản lý kèm một field manager. API server thực hiện merge và ghi thông tin field management trên object.

Những khái niệm cần nắm:

| Khái niệm | Cách đọc |
|---|---|
| Field manager | Danh tính workflow apply, không nhất thiết là một tài khoản người dùng |
| Managed fields | Tập field được ghi nhận gắn với manager/operation |
| Conflict | Apply muốn đổi field mà manager khác đang quản lý |
| Forced conflict resolution | Cho phép ghi đè giá trị xung đột và nhận ownership tương ứng |

Nếu nhiều manager cùng khai báo một giá trị, có thể hình thành ownership chung. Bỏ field khỏi ý định của một manager còn phải xét những manager khác và giá trị mặc định. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

```mermaid
flowchart LR
    A[Ý định của manager A] --> C[API server merge theo schema và ownership]
    B[Ý định của manager B] --> C
    C --> D[Giá trị live]
    C --> E[Managed fields]
```

SSA cung cấp thông tin để phối hợp nhiều bên. Thiết kế những bên đó cùng muốn giá trị khác nhau cho cùng field vẫn cần một quyết định vận hành.

## 4. So sánh theo vấn đề thực tế cần giải quyết

| Tiêu chí | Client-side apply | Server-side apply |
|---|---|---|
| Cơ sở tính apply | Manifest, live và last-applied | Ý định manager, live, schema và field management |
| Dấu vết quan trọng | Last-applied cùng thông tin ghi API | ManagedFields cùng manager/operation |
| Trường hợp nhiều writer | Cần hiểu patch và lịch sử cấu hình | Cần hiểu ownership, conflict và force policy |
| Resource rất lớn | Có thể gặp giới hạn annotation | Tránh phụ thuộc bản cấu hình trong last-applied cho SSA |
| Bỏ field khỏi manifest | Cần xét cấu hình trước | Cần xét ownership trước và manager khác |
| Điều cần chứng minh | Patch không xóa/ghi sai field | Ý định và việc nhận ownership đúng phạm vi |

Argo CD mặc định dùng client-side apply; có thể chọn SSA bằng sync option. Một động cơ dùng SSA là resource quá lớn cho cách lưu cấu hình ở annotation hoặc cần quản lý một phần resource. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Không chọn chế độ chỉ theo ý tưởng “mới hơn thì phù hợp hơn”. Với một resource đang ổn định, lựa chọn thay đổi cần chỉ ra vấn đề cụ thể và cách kiểm chứng kết quả.

## 5. Điểm quan trọng: SSA trong Argo CD có thể nhận ownership bằng force-conflicts

Một lệnh kubectl SSA thông thường có thể báo conflict khi muốn đổi field của manager khác. Trong đường apply SSA hiện hành của Argo CD, cơ chế apply bật xử lý force conflicts. Vì vậy, không hứa rằng bật SSA sẽ khiến Argo CD dừng trước mọi field do công cụ khác quản lý. [Cấu hình ApplyOptions trong GitOps Engine](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/utils/kube/resource_ops.go).

Ví dụ khái niệm:

```text
Live replicas = 8, HPA đang điều chỉnh
Git khai báo replicas = 3
Argo CD apply ý định chứa replicas = 3
```

Câu hỏi đầu tiên phải là Git có nên khai báo field này nữa không. Chỉ bật SSA không biểu đạt ý định nhường replica count cho HPA.

### Phân biệt force-conflicts và xóa/tạo lại

Force conflicts trong SSA điều khiển việc giải quyết xung đột ownership ở API. Nó khác với những tùy chọn có thể dùng cách delete/create hoặc replace resource.

Một phép apply nhận ownership thành công có thể giữ nguyên object nhưng thay đổi field quan trọng. “Không tạo lại resource” chưa chứng minh không có tác động vận hành.

### Một lựa chọn thiết kế cần được ghi rõ

Nếu Argo CD là bên quyết định field, desired phải chứa giá trị đúng và bên khác cần ngừng tranh ghi field đó. Nếu controller khác quyết định field, manifest và chính sách diff/sync cần thể hiện ranh giới tương ứng.

Đừng dùng conflict như một cơ chế phối hợp duy nhất khi đường triển khai chủ động force conflicts.

## 6. Đọc managedFields ở object thật

Lệnh đọc minh họa:

```bash
kubectl get deployment catalog -n catalog-staging -o yaml --show-managed-fields
```

Những field thường hữu ích trong một entry:

```yaml
manager: example-workflow
operation: Apply
apiVersion: apps/v1
fieldsType: FieldsV1
fieldsV1:
  f:spec:
    f:replicas: {}
```

Đây là đoạn minh họa cấu trúc, không phải manifest nên chép vào Git. Tên manager thực tế phải lấy từ resource đang điều tra.

Khi đọc, xác định:

1. Entry nào có field đang quan tâm.
2. Operation là Apply hay Update.
3. Những manager khác có cùng field không.
4. Giá trị live, giá trị Git và những lần ghi tiếp theo.
5. API version và schema có ảnh hưởng tới cấu trúc field không.

Không đọc timestamp như nhật ký đầy đủ của mọi lần ghi. ManagedFields phục vụ quản lý field hiện hành, không thay hệ thống audit toàn bộ lịch sử.

### Tên manager không thay việc tìm chủ sở hữu

Một tên như controller hay một công cụ CLI cho biết workflow kỹ thuật. Vẫn cần biết đội nào vận hành workflow đó và vì sao nó ghi field.

Hai công cụ dùng cùng field-manager name có thể làm ranh giới trách nhiệm khó quan sát hơn. Trong lab, dùng tên rõ ràng cho từng workflow để nhìn được hành vi.

## 7. Schema quyết định độ nhỏ của quyền quản lý field

Không phải mọi map/list đều có thể chia quyền ở mức phần tử như nhau. Một nhóm dữ liệu có thể được schema xem là atomic, trong khi nhóm khác cho phép quản lý theo key hoặc item.

Ví dụ khái niệm:

```text
Một danh sách atomic:
  manager có thể quản lý cả danh sách như một đơn vị

Một danh sách map theo key:
  những item khác nhau có thể có manager khác nhau
```

Với custom resource, cần đọc schema CRD và các khai báo topology/merge tương ứng. Không suy hành vi từ hình thức YAML giống một danh sách thông thường. [CustomResourceDefinitions và schema](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/).

Điều này đặc biệt quan trọng khi operator và Git cùng cung cấp cấu hình vào một custom resource. Một thay đổi tưởng như chỉ thêm một phần tử có thể tác động quyền quản lý một vùng lớn hơn mong đợi.

Khi nâng cấp CRD/operator, kiểm tra lại những ranh giới đã dựa vào schema, thay vì chỉ xác nhận manifest vẫn parse được.

## 8. Khai báo lựa chọn apply trong Argo CD

Bật SSA ở cấp Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
```

Bật cho một resource:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=true
data:
  mode: staging
```

Nếu cấp Application đã bật, resource có thể khai báo ngoại lệ:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=false
```

Các annotation và option cần được lưu ở nguồn sở hữu manifest. Kiểm tra những option khác: `Replace=true` được ưu tiên hơn SSA theo tài liệu, nên nhìn toàn bộ cấu hình hiệu lực thay vì chỉ tìm một dòng ServerSideApply.

### Strategy khác với nhịp khởi phát operation

Manual sync và automated sync quyết định cách operation được yêu cầu. CSA/SSA quyết định cách những resource tương ứng được apply.

Thay chế độ apply không đương nhiên tạo một operation tự động nếu Application đang Synced. Nếu mục tiêu là chuyển quyền quản lý, cần có bước triển khai được yêu cầu và theo dõi rõ ràng theo quy trình môi trường.

## 9. Migration từ CSA sang SSA cần được đánh giá riêng

Trên resource đã tồn tại, lịch sử field management và last-applied ảnh hưởng việc chuyển đổi. Đánh giá migration cần gồm:

- Manager cũ còn hoạt động không.
- Những field nào thực sự cần chuyển sang Argo CD.
- Có manager khác vẫn phải giữ quyền không.
- Giá trị live và desired có khác nhau ngoài ý định không.
- Cách quay lại vận hành nếu kết quả không phù hợp.

Argo CD có hỗ trợ client-side apply migration. Tài liệu stable hiện hành mô tả chuyển các entry phù hợp từ client-side manager sang manager SSA; cách triển khai cụ thể phụ thuộc phiên bản. Trong mã hiện hành, có đường xử lý migration trước apply SSA. [Cơ chế migration trong sync context](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

Theo tài liệu stable tại thời điểm đối chiếu, option để tắt migration là:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
      - ClientSideApplyMigration=false
```

Xác nhận option và cơ chế đúng với phiên bản Argo CD đã cài trước khi dùng. Không suy rằng một tên option trong bài cũ sẽ có cùng tác dụng trên mọi bản.

### Nhận ownership phải theo mục tiêu

Migration không phải lý do để lấy toàn bộ field của một operator vẫn đang hoạt động. Nếu muốn chuyển giao, cần cập nhật bên sở hữu cũ, thiết kế field intent mới và xác minh kết quả sau sync.

Không xóa managedFields thủ công như cách xử lý thông thường để làm mất xung đột. Việc đó làm mất thông tin cần cho phối hợp và chưa sửa được nguyên nhân nhiều bên cùng ghi.

## 10. Khi nhường field cho controller khác

Ví dụ HPA quản lý replica count minh họa việc phân định trách nhiệm:

```text
Git/Argo CD: cấu hình workload cần giữ
HPA: điều chỉnh số replicas trong phạm vi autoscaling
```

Cần đánh giá cả manifest, ownership hiện hành và chính sách đối chiếu. Việc bỏ một field mà manager từng quản lý có thể làm thay đổi giá trị hoặc quyền; do đó, bàn giao cần được quan sát ở môi trường phù hợp thay vì chỉ xóa một dòng YAML rồi giả định mọi thứ được giữ nguyên.

Những câu hỏi cụ thể:

| Câu hỏi | Bằng chứng cần lấy |
|---|---|
| Ai đang quản lý replicas? | ManagedFields, HPA và hoạt động controller |
| Git còn render replicas không? | Manifest cuối từ Argo CD |
| Field có default hoặc hành vi khi bỏ không? | Schema, thử nghiệm có kiểm soát |
| Argo CD còn gửi field đó trong sync không? | Policy/options và kết quả thực thi |
| Autoscaling có tiếp tục hoạt động không? | HPA conditions và replica count sau thay đổi |

### Ignore diff và apply ownership là hai quyết định

Bỏ qua một khác biệt để Application không báo lệch chưa tự chứng minh Argo CD ngừng gửi field trong mọi lần sync. Nếu dựa vào ignoreDifferences/RespectIgnoreDifferences, phải kiểm tra chính sách hiệu lực cùng manifest và trạng thái live.

Tương tự, server-side diff là cách đối chiếu; nó không đồng nghĩa đã bật SSA cho bước apply. Hai lựa chọn cần được đọc riêng. [Diff Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/diff-strategies/).

## 11. Đánh giá trước khi chuyển một nhóm resource

Có thể dùng bảng quyết định sau:

| Tình huống | Điều cần làm rõ trước khi chọn |
|---|---|
| Resource do một workflow quản lý, CSA đang ổn | Có vấn đề cụ thể nào cần thay đổi không? |
| Gặp giới hạn last-applied/annotation | Kích thước, SSA và kế hoạch migration |
| Resource có nhiều workflow ghi | Bảng field ownership và force policy |
| Custom resource phức tạp | Schema, topology và operator behavior |
| Muốn apply một phần object | Phần intent và object hợp lệ khi merge/tạo mới |
| Gặp immutable field | Nguyên nhân bất biến và kế hoạch thay đổi resource |
| API trả Forbidden | Quyền danh tính thực thi, không chỉ chế độ apply |
| Có field bị ghi qua ghi lại | Nguồn cạnh tranh và ranh giới cần sửa |

SSA không tự bỏ qua immutable field, admission hoặc yêu cầu hợp lệ của API. `Validate=false` cũng không phải quyền ghi dữ liệu mà API server không chấp nhận.

Đối với partial manifest, đặc biệt cần phân biệt patch một object đã có đủ cấu trúc với tạo một object mới còn thiếu field bắt buộc.

### Preview đúng mục tiêu

`kubectl apply --server-side --dry-run=server` hỗ trợ thử xử lý tại API mà không lưu thay đổi. Field manager và force options phải phù hợp mục tiêu đánh giá. [kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/).

Ví dụ dùng một manager riêng để quan sát conflict trong lab:

```bash
kubectl apply --server-side --dry-run=server --field-manager=lab-review -f proposed.yaml
```

Một conflict từ manager review riêng không tự chứng minh Argo CD sẽ gặp cùng lỗi, vì manager và force policy có thể khác. Ngược lại, preview dùng force thành công chưa chứng minh việc nhận ownership là đúng ý định.

Argo CD có đường xử lý dry-run riêng; trong implementation hiện hành, lựa chọn SSA cho apply có khác biệt với bước dry-run. Không lấy một lần `app sync --dry-run` làm bằng chứng duy nhất về toàn bộ chuyển quyền SSA sẽ xảy ra.

## 12. Lab Kubernetes: hai manager và một conflict

Lab dùng namespace `gitops-field-lab` đã tồn tại và ConfigMap riêng. Các lệnh dưới chỉ phục vụ quan sát field management, không tác động workload production.

### 12.1. Manager A quản lý message

File `manager-a.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: field-owner-lab
  namespace: gitops-field-lab
data:
  message: from-a
```

Áp dụng:

```bash
kubectl apply --server-side --field-manager=lab-a -f manager-a.yaml
kubectl get configmap field-owner-lab -n gitops-field-lab -o yaml --show-managed-fields
```

Ghi manager nào có `data.message` và giá trị hiện tại.

### 12.2. Manager B quản lý một key khác

File `manager-b.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: field-owner-lab
  namespace: gitops-field-lab
data:
  integration: from-b
```

```bash
kubectl apply --server-side --field-manager=lab-b -f manager-b.yaml
kubectl get configmap field-owner-lab -n gitops-field-lab -o yaml --show-managed-fields
```

Kiểm tra cả hai key và vùng field của từng manager. Mục tiêu là thấy hai workflow cùng quản lý một object nhưng có phần intent khác nhau.

### 12.3. B yêu cầu đổi field của A

Sửa file B, giữ key B đã quản lý và thêm message khác:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: field-owner-lab
  namespace: gitops-field-lab
data:
  integration: from-b
  message: from-b
```

```bash
kubectl apply --server-side --field-manager=lab-b -f manager-b.yaml
```

Với ownership đã quan sát, lệnh không force dự kiến báo conflict cho field cạnh tranh. Đọc message, kiểm tra giá trị live và xác định manager đang có quyền field tương ứng.

Không bỏ key integration trong lần thay đổi này: nó là một phần intent B đang quản lý, và việc bỏ nó sẽ đưa thêm một biến vào bài thực hành.

### 12.4. Quan sát việc nhận quyền có chủ đích trong lab

Sau khi xác nhận chỉ là resource lab và đã quyết định B nhận quản lý message:

```bash
kubectl apply --server-side --force-conflicts --field-manager=lab-b -f manager-b.yaml
kubectl get configmap field-owner-lab -n gitops-field-lab -o yaml --show-managed-fields
```

So sánh giá trị message và ownership trước/sau. Sau bàn giao, cập nhật quy trình A để nó không tiếp tục khẳng định giá trị cũ cho field đã chuyển.

Đây là sự chuyển trách nhiệm cần được quyết định, không phải mẹo làm mất mọi thông báo conflict.

## 13. Lab Argo CD: bật SSA cho một resource riêng

Dùng repository và Application lab độc lập, namespace `gitops-field-lab` đã tồn tại. Tạo một ConfigMap khác trong nguồn workload:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argo-apply-lab
  namespace: gitops-field-lab
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=true
data:
  release: lab-v1
```

Application minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: argo-apply-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/argo-apply
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-field-lab
```

Thay repository/path bằng nguồn thật, kiểm tra quyền và tạo Application theo quy trình lab. Ví dụ không bật automated sync để có thể chủ động quan sát từng lượt.

Review manifest/diff rồi sync:

```bash
argocd app diff argo-apply-lab
argocd app sync argo-apply-lab
argocd app get argo-apply-lab --show-operation
kubectl get configmap argo-apply-lab -n gitops-field-lab -o yaml --show-managed-fields
```

Xác nhận chế độ được yêu cầu, kết quả operation và manager/field thực tế. Tạo commit đổi `release` sang `lab-v2`, sync và quan sát cập nhật.

Resource này được tạo mới để tách việc học cấu hình SSA khỏi migration của resource cũ. Nếu muốn thử migration, làm thành lượt riêng: ghi trạng thái CSA, kiểm tra lựa chọn migration đúng phiên bản rồi mới chuyển.

### Liên hệ với lab conflict

Đừng lấy conflict của lệnh kubectl không force ở lab trước làm dự đoán rằng Argo CD sẽ tự dừng tương tự. Đối chiếu manager, force policy và scope field của chính đường apply Argo CD.

## 14. Kết luận lựa chọn cần có bằng chứng ownership

Một quyết định tốt mô tả resource nào đổi chế độ, field nào Argo CD quản lý, field nào thuộc controller khác, cách xử lý migration và cách xác minh sau sync.

CSA cần được hiểu cùng last-applied và patch; SSA cần được hiểu cùng schema, managedFields và force policy. Khi ranh giới field đã rõ, việc chọn apply trở thành một phần của thiết kế vận hành có thể kiểm chứng, giúp Git và những controller khác phối hợp theo trách nhiệm đã xác định.