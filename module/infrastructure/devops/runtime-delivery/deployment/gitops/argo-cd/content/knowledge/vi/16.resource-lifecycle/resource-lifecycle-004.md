# Nhận diện orphaned resources và tài nguyên dùng chung

Một cảnh báo orphaned resource cho biết Argo CD thấy tài nguyên ngoài quan hệ quản lý Application trong phạm vi theo dõi tương ứng. Nó chưa chứng minh tài nguyên vô dụng hoặc có thể xóa. Resource đó có thể do platform, operator hoặc công cụ khác duy trì có chủ đích.

Tài nguyên dùng chung cũng cần được hiểu rõ: nhiều ứng dụng có thể cùng sử dụng một dịch vụ mà chỉ một nguồn quản lý cấu hình; tình huống này khác với hai Application cùng ghi vào một object Kubernetes.

Bài học thuộc chương **Vòng đời tài nguyên** của module **DEVOPS_ARGO_CD**, tập trung vào phát hiện, phân loại và xác minh ownership trước khi nhận quản lý, bỏ qua cảnh báo, chuyển giao hoặc thu hồi tài nguyên.

## 1. Tách những khái niệm dễ bị gom chung

| Khái niệm | Cách hiểu trong điều tra |
|---|---|
| Orphaned theo Argo CD | Resource trong phạm vi monitor không được nhận diện thuộc Application phù hợp |
| Dependent theo Kubernetes | Resource có quan hệ owner/dependent với resource khác |
| Resource ngoài GitOps | Được cung cấp bằng công cụ/quy trình khác |
| Resource dùng chung | Nhiều bên sử dụng cùng một năng lực hoặc object |
| Resource bị tranh quản lý | Nhiều nguồn cùng muốn duy trì cùng danh tính object |
| Resource dư thừa | Đã xác minh không còn mục đích sử dụng theo lifecycle |

Không thay một khái niệm bằng khái niệm khác chỉ vì từ “orphan” gợi cảm giác không có ai chịu trách nhiệm.

Ví dụ một Secret được hệ thống certificate cấp cho nhiều workload có thể không có manifest riêng trong repository ứng dụng. Trước khi quyết định nó dư thừa, phải tìm nguồn sinh và những workload còn tham chiếu.

### Kubernetes ownerReferences là một trục riêng

Pod do ReplicaSet quản lý có quan hệ khác với ConfigMap top-level không thuộc Application. Kubernetes dùng ownerReferences cho quan hệ owner/dependent và lifecycle tương ứng. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

Một resource không có ownerReference vẫn có thể được một đội hoặc một công cụ ngoài Argo CD quản lý. Thiếu ownerReference không phải chứng nhận có thể xóa.

## 2. Phạm vi orphan monitoring của Argo CD

Tính năng tập trung vào top-level resource có phạm vi namespace trong namespace đích được monitor, không phải bộ kiểm kê hoàn chỉnh mọi tài sản của cluster hoặc cloud.

Nó được bật qua AppProject. Khi có orphan phù hợp và cảnh báo được bật, những Application trong project hướng tới namespace tương ứng có thể nhận cảnh báo. [Orphaned Resources Monitoring](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/).

Những giới hạn cần nhớ:

- Resource cấp cluster như CRD hoặc ClusterRole cần kiểm kê theo phạm vi riêng.
- Resource con trong quan hệ controller không nên được phân tích như những object top-level độc lập.
- Quyền quan sát, loại resource được phép và cấu hình loại trừ ảnh hưởng dữ liệu nhìn thấy.
- Một instance Argo CD không tự cung cấp mọi ngữ cảnh của công cụ/instance khác.

### Cảnh báo trên một app chưa chứng minh app đó tạo resource

Nếu nhiều Application cùng hướng tới một namespace dùng chung, một resource ngoài quan hệ quản lý có thể được thấy từ những Application đó. Cần chốt danh tính resource trước khi cộng số cảnh báo để tránh đếm cùng object nhiều lần.

Danh tính tối thiểu:

```text
cluster + group + kind + namespace + name
```

Thêm UID và thời điểm khi cần phân biệt object bị xóa/tạo lại.

## 3. Bật quan sát có phạm vi ở AppProject

Ví dụ phần liên quan:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-catalog
  namespace: argocd
spec:
  orphanedResources:
    warn: true
```

Đây chỉ là đoạn cấu hình tính năng; AppProject thật cần source, destination và chính sách tài nguyên phù hợp.

Có thể khởi đầu bằng:

```yaml
spec:
  orphanedResources:
    warn: false
```

`warn: false` tắt cảnh báo của tính năng nhưng không đồng nghĩa tắt khả năng xem danh sách orphaned. Điều này hữu ích khi cần phân loại hiện trạng trước khi đưa cảnh báo vào quy trình vận hành.

Cấu trúc orphan monitoring và các ignore rules được định nghĩa trong API AppProject. [Application API types](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/types.go).

### Không bật rộng rồi coi mọi kết quả là việc phải dọn

Một namespace nền tảng có nhiều tài nguyên ngoài Argo CD có thể làm monitor phát sinh nhiều dữ liệu và chi phí quan sát. Chọn những project/namespace có ownership đủ rõ để điều tra kết quả.

Khi thay AppProject, sửa nguồn thực sự quản lý nó. Một chỉnh sửa live có thể bị lớp GitOps cấp trên khôi phục nếu nguồn vẫn khác.

## 4. Xem danh sách bằng UI và CLI

Trong trang Application, dùng bộ lọc hiển thị orphaned resources theo UI của phiên bản đang vận hành. Đọc tên/namespace/kind, không chỉ số lượng warning.

CLI hiện hành hỗ trợ:

```bash
argocd app resources catalog-staging --orphaned
argocd app resources catalog-staging --output tree=detailed
```

Cờ `--orphaned` yêu cầu danh sách orphaned; dạng cây hỗ trợ đọc quan hệ resource. Xác minh những cờ được hỗ trợ ở phiên bản CLI/server thực tế. [argocd app resources](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_resources/).

Đọc thêm trạng thái Application/project:

```bash
argocd app get catalog-staging --refresh
kubectl get appproject team-catalog -n argocd -o yaml
```

### Đối chiếu với API trực tiếp

Một lượt đọc có mục tiêu:

```bash
kubectl get deployments,services,configmaps,secrets -n catalog-staging
kubectl get configmap unknown-settings -n catalog-staging -o yaml --show-managed-fields
```

Danh sách loại trên chỉ minh họa, không đầy đủ mọi API. Bổ sung loại resource thật mà hệ thống sử dụng; một lệnh kiểm kê ngắn không chứng minh toàn namespace đã được rà soát.

Với Secret, ưu tiên lấy metadata cần điều tra thay vì đưa toàn bộ dữ liệu vào hồ sơ. Ví dụ PowerShell:

```powershell
$secretState = kubectl get secret shared-tls -n catalog-staging -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Không đọc được Secret cần điều tra' }
$secretState.metadata |
    Select-Object name, namespace, uid, creationTimestamp, labels, annotations, ownerReferences
```

## 5. Đọc bằng chứng ownership theo nhiều lớp

Một resource cần được đối chiếu với:

| Bằng chứng | Điều có thể hỗ trợ | Điều chưa tự chứng minh |
|---|---|---|
| Tracking metadata | Liên kết với Application theo mode cấu hình | Ai sử dụng resource hoặc ai quyết định mọi field |
| ownerReferences | Controller/owner Kubernetes liên quan | Toàn bộ nguồn khai báo của tổ chức |
| managedFields | Workflow đã ghi những field | Chủ sở hữu vận hành đầy đủ |
| Desired manifest | Application nào đang khai báo danh tính đó | Tác dụng thực tế đã hoàn tất |
| Logs/events/audit phù hợp | Thời điểm và thao tác đã quan sát | Ý định business của mọi lần tạo |
| Hồ sơ platform/Git | Nguồn cung cấp, lịch sử và trách nhiệm | Nội dung live chưa đổi ngoài luồng |

Argo CD có các mode tracking khác nhau. Cần đọc key/method/installation của instance trước khi gán nghĩa cho một label giống tên ứng dụng. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

### Đừng biến thiếu metadata thành thiếu người dùng

Một ConfigMap tạo thủ công từ nhiều tháng trước vẫn có thể được một CronJob dùng. Một Service không có request ngay tại thời điểm quan sát vẫn có thể phục vụ tác vụ theo lịch.

Tìm tham chiếu và nhịp sử dụng theo loại tài nguyên. Một khoảng không có traffic ngắn không phải tiêu chí duy nhất để kết luận hết nhu cầu.

## 6. Tài nguyên dùng chung: nhiều consumer, một nguồn quyết định

Mô hình rõ ràng thường có dạng:

```mermaid
flowchart LR
    A[Nguồn quản lý platform] --> B[Tài nguyên dùng chung]
    B --> C[Ứng dụng A sử dụng]
    B --> D[Ứng dụng B sử dụng]
    B --> E[Ứng dụng C sử dụng]
```

Nhiều consumer không yêu cầu nhiều Application cùng áp dụng cùng manifest cho B.

Ví dụ:

| Tài nguyên/năng lực | Mô hình ownership cần mô tả |
|---|---|
| Namespace dùng chung | Ai duy trì metadata và ai có quyền thu hồi? |
| Certificate/Secret được cấp | Nguồn cấp, vòng đời rotation và các consumer |
| Gateway/controller chung | Chủ cấu hình nền và hợp đồng route của ứng dụng |
| CRD/operator | Chủ API cấp cluster và đội tạo CR |
| Database ngoài cluster | Chủ tài sản, credential và hợp đồng sử dụng |

Tài sản ngoài cluster có thể cần hồ sơ riêng; danh sách orphan Kubernetes không thay bộ kiểm kê đó.

### Ghi cả lifecycle của consumer

Một nguồn quản lý chung cần biết ứng dụng nào còn dùng resource. Khi thu hồi ứng dụng A, không để thao tác của A làm mất năng lực B và C còn cần.

Nếu namespace được chia sẻ, việc xóa Namespace tác động mọi tài nguyên bên trong theo cơ chế Kubernetes. Không coi nó là cách tiện nhất để xử lý một vài object chưa rõ ownership.

## 7. Tài nguyên bị tranh quản lý là vấn đề khác

Một xung đột thực sự có thể có dạng:

```text
Application A render Service catalog-staging/shared-api
Application B cũng render Service catalog-staging/shared-api
Hai nguồn muốn những giá trị khác nhau
```

Triệu chứng cần điều tra:

- Metadata tracking đổi sau những operation khác nhau.
- Live liên tục đổi về hai bộ giá trị.
- Diff của app này thay đổi sau lần sync app kia.
- Cảnh báo/resource result cho biết object liên quan Application khác.

Có thể dùng guard phù hợp:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Khi phát hiện resource đã được Application khác áp dụng, tùy chọn làm sync thất bại theo cơ chế đó. Nó giúp phát hiện xung đột nhưng không tự thiết kế nguồn quyết định mới. [FailOnSharedResource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

### Không giải quyết bằng tranh nhau gắn nhãn

Patch tracking từ A sang B trong khi cả hai nguồn vẫn khai báo object chỉ đổi một biểu hiện tạm thời. Cần thống nhất chủ sở hữu, cập nhật nguồn và đánh giá thao tác chuyển giao có thể gây prune.

Một resource của platform được nhiều app dùng có thể hoàn toàn hợp lệ. Hai app cùng cạnh tranh duy trì object là một thiết kế cần được sửa, không chỉ một cảnh báo nên ignore.

## 8. Hiểu ngoại lệ và nguyên nhân danh sách không đầy đủ

Không phải mọi object không nằm trong Git đều được báo như nhau. Phạm vi quyền/project, các ngoại lệ hệ thống, tracking và những ignore rules ảnh hưởng kết quả.

Ví dụ các ngoại lệ được tính năng mô tả có những resource hệ thống như ServiceAccount default, ConfigMap kube-root-ca.crt và một số object đặc thù khác. Resource namespaced bị project từ chối cũng có cách xử lý ngoại lệ tương ứng.

Controller hiện hành lọc theo phạm vi resource được phép, những exclusion và quan hệ với Application khác trước khi tạo danh sách/cảnh báo orphan. [Orphan processing trong controller](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

### Không có cảnh báo chưa phải bằng chứng sạch

Những khả năng cần kiểm tra:

```text
Monitor chưa bật hoặc warn đang false
Resource nằm ngoài scope/permission
Resource thuộc exception hoặc ignore rule
Resource được nhận diện do Application khác quản lý
Thông tin chưa được làm mới
```

Đối với CRD, ClusterRole hoặc tài sản cloud, cần một đường kiểm kê đúng loại. Không biến giới hạn của monitor thành khẳng định chúng không còn tồn tại.

## 9. Ignore rule chỉ dùng sau khi giải thích được ownership

Ví dụ một ConfigMap được workflow nền tảng cấp và đã có hồ sơ trách nhiệm:

```yaml
spec:
  orphanedResources:
    warn: true
    ignore:
      - group: ""
        kind: ConfigMap
        name: platform-provided-settings
```

Tên trong rule có thể là glob theo hỗ trợ của tính năng. Tuy vậy, ưu tiên phạm vi đủ nhỏ để không che object ngoài ý định.

Bản ghi đi kèm rule nên nêu:

| Thông tin | Ví dụ nội dung cần có |
|---|---|
| Chủ sở hữu | Đội/công cụ cấp resource |
| Nguồn cấp | Repository hoặc quy trình tương ứng |
| Consumer | Những workload/hệ thống dùng nó |
| Vòng đời | Cập nhật, rotation, thu hồi và bàn giao |
| Lý do ignore | Ngoài phạm vi GitOps của project có chủ đích |
| Điều kiện xem lại | Thay owner, migration hoặc hết nhu cầu |

Không thêm `kind: Secret, name: "*"` chỉ để mất mọi cảnh báo Secret. Nếu có nhiều resource sinh tự động, thiết kế rule theo đặc điểm đã xác minh và phạm vi project phù hợp.

### Ba hành động khác nhau

```text
Ignore trong orphan monitor → thay điều kiện hiển thị/cảnh báo của tính năng
Ignore diff                → thay cách đối chiếu desired/live
Prune/Delete protection    → thay hành vi lifecycle tương ứng
```

Một rule orphan ignore không nhận quản lý object, không sao lưu dữ liệu và không là cơ chế ngăn mọi đường xóa.

## 10. Phân loại để chọn hành động phù hợp

| Nhóm sau điều tra | Hướng xử lý |
|---|---|
| Được công cụ khác quản lý, vẫn cần dùng | Ghi owner/lifecycle; thêm ngoại lệ nhỏ nếu phù hợp |
| Lẽ ra thuộc GitOps nhưng chưa khai báo | Chuẩn bị adoption, review diff và quyền quản lý |
| Tracking bị mất sau migration | Điều tra nguồn/phiên bản và phục hồi liên kết theo quy trình |
| Được Application khác quản lý hợp lệ | Làm rõ phạm vi hiển thị, không nhận lại tùy tiện |
| Hai Application cùng muốn cùng object | Sửa kiến trúc ownership và kế hoạch chuyển giao |
| Chưa tìm được chủ sở hữu/consumer | Giữ trạng thái đang điều tra, bổ sung bằng chứng |
| Đã xác minh dư thừa | Lập kế hoạch thu hồi có phạm vi và phục hồi phù hợp |

“Chưa tìm được người nhận trách nhiệm” khác với “không còn ai sử dụng”. Tài nguyên có dữ liệu hoặc đường truy cập cần tiêu chí thu hồi cụ thể hơn tuổi object hoặc tên có chữ old.

### Adoption không chỉ là export YAML

Nguồn Git mới cần biểu đạt những field chủ sở hữu muốn quản lý, không chép nguyên UID/status/managedFields của live object. Trước sync, đọc những writer còn hoạt động và tác động của các field được khai báo.

Khi chuyển nguồn quản lý, bảo đảm nguồn cũ không tiếp tục prune hoặc ghi lại object. Cách nhận quyền cần giữ đúng danh tính/dữ liệu theo mục tiêu đã chọn.

## 11. Lab: nhìn thấy orphan, xác nhận resource nền tảng, rồi thu hẹp cảnh báo

Lab dùng namespace `gitops-orphan-lab` đã tồn tại, AppProject mới có scope nhỏ và Application riêng. Không thay project production để thực hành.

### 11.1. AppProject có monitor nhưng chưa cảnh báo

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: orphan-review-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: gitops-orphan-lab
  orphanedResources:
    warn: false
```

Thay repository bằng nguồn thật và tạo project theo quyền/quy trình lab. Những resource ở bài này chỉ là ConfigMap namespaced; không cần cấp quyền rộng cho resource cấp cluster.

### 11.2. Một resource được Application khai báo

Trong path `labs/orphan-review`, tạo:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: gitops-orphan-lab
data:
  origin: gitops-application
```

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orphan-review-lab
  namespace: argocd
spec:
  project: orphan-review-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/orphan-review
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-orphan-lab
```

Commit/push, tạo Application, review và sync theo mô hình lab:

```bash
argocd app diff orphan-review-lab
argocd app sync orphan-review-lab
kubectl get configmap app-settings -n gitops-orphan-lab -o yaml
```

Xác nhận resource được triển khai và tracking hợp lệ trước khi tạo các ví dụ ngoài desired.

### 11.3. Hai resource ngoài nguồn Application

Xác minh các tên chưa tồn tại rồi tạo:

```bash
kubectl create configmap platform-provided-settings -n gitops-orphan-lab --from-literal=origin=platform-lab
kubectl create configmap unclassified-settings -n gitops-orphan-lab --from-literal=origin=investigation-lab
```

Cả hai được tạo ngoài Application trong bài. Ghi rằng resource đầu mô phỏng một nguồn platform có owner/lifecycle đã biết; resource thứ hai mô phỏng một object cần điều tra tiếp.

Đọc:

```bash
argocd app get orphan-review-lab --refresh
argocd app resources orphan-review-lab --orphaned
kubectl get configmaps -n gitops-orphan-lab
```

Nếu instance/project có những chính sách khác, đối chiếu chúng trước khi giải thích danh sách. Khi monitor hoạt động phù hợp, cần nhìn thấy những resource ngoài quan hệ quản lý theo scope của lab.

Vì warn false, việc không thấy warning không phủ định kết quả orphan list. UI vẫn có thể cho xem thông tin khi tính năng được cấu hình như trên.

### 11.4. Bật warning và quan sát condition

Sửa nguồn sở hữu AppProject:

```diff
   orphanedResources:
-    warn: false
+    warn: true
```

Áp dụng theo quy trình lab, làm mới quan sát và đọc:

```bash
argocd app get orphan-review-lab --refresh
argocd app get orphan-review-lab -o yaml
argocd app resources orphan-review-lab --orphaned
```

Ghi condition/message và trạng thái sync riêng. Warning báo có object cần được xem xét; nó không tự có nghĩa manifest app-settings đang lệch và không tự là một operation dọn tài nguyên.

### 11.5. Ignore đúng một resource đã có owner

Sau khi ghi hồ sơ mô phỏng của platform-provided-settings, cập nhật project:

```yaml
orphanedResources:
  warn: true
  ignore:
    - group: ""
      kind: ConfigMap
      name: platform-provided-settings
```

Áp dụng/làm mới rồi đối chiếu:

- Resource nền tảng còn tồn tại trên API.
- Nó được loại khỏi phân loại orphan theo rule đã chọn.
- Resource unclassified vẫn cần điều tra.
- app-settings vẫn thuộc desired/tracking của Application.

Không có resource nào cần bị xóa để chứng minh rule hoạt động. Kiểm tra tồn tại thật giúp phân biệt ignore với cleanup.

### 11.6. Hoàn tất hồ sơ phân loại

Điền bảng:

| Resource | Argo CD quản lý? | Owner vận hành | Consumer | Quyết định |
|---|---|---|---|---|
| app-settings | Theo tracking đã xác minh | Đội ứng dụng lab | Ứng dụng lab | Giữ trong GitOps |
| platform-provided-settings | Ngoài Application lab | Platform lab đã mô tả | Theo hợp đồng lab | Ignore có lý do |
| unclassified-settings | Ngoài Application lab | Cần xác định trong bài tập | Cần điều tra | Chưa kết luận dư thừa |

Sau thực hành, quản lý/dọn đúng những object lab đã tạo theo phạm vi được xác minh. Không dùng bài này làm mẫu lệnh xóa hàng loạt mọi kết quả orphan.

## 12. Nhận diện resource dùng chung bằng một hồ sơ consumer

Với một Service hoặc Secret dùng chung, danh sách cần vượt ra ngoài một Application:

```text
Resource identity và UID:
Nguồn tạo/cập nhật:
Đội chịu trách nhiệm:
Application/workload consumer:
Mục đích và lịch sử sử dụng:
Cơ chế rotation hoặc thay thế:
Điều kiện thu hồi:
Phương án phục hồi:
```

Khi một consumer dừng dùng, cập nhật hồ sơ chứ không tự suy tài nguyên hết vòng đời. Nếu resource chung được chia thành resource riêng cho từng app, theo dõi bước chuyển tham chiếu trước khi loại bản chung.

### Dùng bằng chứng theo loại resource

Với Service, kiểm tra selector/EndpointSlice và đường gọi liên quan. Với ConfigMap/Secret, kiểm tra Pod template, controller sinh hoặc tác vụ theo lịch. Với CR, xem operator và tài sản nó điều khiển.

Không mặc định một lệnh tìm chuỗi tên trong một repository đã bao phủ consumer từ repository khác, script vận hành hoặc hệ thống ngoài cluster.

## 13. Điều tra cảnh báo nhiễu và ownership chưa rõ

| Quan sát | Điều cần kiểm tra |
|---|---|
| Một object được nhiều app báo | Những app có chung namespace đích không? |
| Đã thêm ignore nhưng vẫn báo | Group/kind/name, glob, project live và thời điểm refresh |
| Object khác biến mất khỏi danh sách sau rule | Rule có quá rộng không? |
| Resource có tracking mà vẫn khó phân loại | Mode, installation và danh tính annotation có khớp không? |
| Resource từ operator bị báo | Nó là top-level, ownerReference và nguồn sinh thế nào? |
| Không có orphan nhưng nghi có tài sản dư | Resource có thuộc scope/permission của monitor không? |
| Shared resource đổi giá trị liên tục | Có nhiều writer/Application cùng desired không? |
| Xóa rồi object được tạo lại | Controller/nguồn sở hữu nào vẫn đang reconcile? |

Việc xác định nguồn sinh thường có giá trị hơn xóa bản hiện tại. Nếu nguồn tạo vẫn hoạt động, thao tác xóa có thể chỉ làm resource trở lại mà không sửa lifecycle.

## 14. Kết quả cần đạt khi nhận diện orphan và resource chung

Bạn nên phân biệt được object ngoài tracking với object đã hết nhu cầu, xác định được ai quản lý resource dùng chung và phát hiện tình huống nhiều nguồn cùng tranh một danh tính Kubernetes.

Monitor cung cấp tín hiệu để điều tra. Khi tín hiệu đó được nối với tracking, quan hệ controller, nguồn khai báo và hồ sơ consumer, quyết định ignore/adopt/chuyển giao/thu hồi có thể được review bằng bằng chứng, giữ vòng đời tài nguyên rõ ràng trong GitOps.