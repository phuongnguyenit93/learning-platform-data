# Phân biệt pruning khi đồng bộ với xóa Application

Trong Argo CD, bỏ một tài nguyên khỏi trạng thái mong muốn rồi đồng bộ có bật prune là một thao tác khác với xóa đối tượng `Application`. Thao tác đầu tiếp tục vòng đời Application và đưa tập tài nguyên live về đúng Git. Thao tác sau kết thúc đối tượng quản lý; tài nguyên triển khai có bị dọn theo hay không phụ thuộc cách xóa, finalizer và các chính sách giữ lại.

Sự khác biệt này rất quan trọng khi ngừng một dịch vụ, đổi cấu trúc repository, bàn giao quyền quản lý hoặc giữ lại dữ liệu. `automated.prune: false` không có nghĩa tài nguyên sẽ tồn tại khi Application bị cascade delete. Ngược lại, `Delete=false` trên tài nguyên không ngăn tài nguyên đó bị prune khỏi một Application vẫn đang tồn tại.

## 1. Hai thao tác, hai câu hỏi

Gọi tập tài nguyên mong muốn được render ở revision hiện tại là **D**, và tập tài nguyên live được Argo CD liên hệ với Application là **L**. Một mô hình giúp suy luận về prune là:

```text
Ứng viên prune = tài nguyên thuộc L nhưng không còn trong D
```

Đây là mô hình tập hợp để giải thích ý định, không phải toàn bộ thuật toán. Tracking, phạm vi được quản lý, lựa chọn sync, chính sách tài nguyên và quyền API vẫn ảnh hưởng kết quả.

Ví dụ, Application `store-staging` quản lý một Deployment, một Service và một ConfigMap. Commit mới bỏ ConfigMap:

- Application vẫn tồn tại.
- Deployment và Service vẫn nằm trong desired state.
- ConfigMap live trở thành tài nguyên dư cần xem xét.
- Sync có prune có thể xóa ConfigMap nếu không có chính sách chặn và controller có quyền.

Xóa `store-staging` đặt câu hỏi khác: có kết thúc việc quản lý và dọn các tài nguyên của Application hay chỉ bỏ đối tượng Application, giữ workload đang chạy?

| Khía cạnh | Pruning trong sync | Xóa Application có cascade | Xóa Application không cascade |
|---|---|---|---|
| Đối tượng thao tác chính | Trạng thái tài nguyên khi sync | Đối tượng `Application` và việc dọn tài nguyên do controller xử lý | Đối tượng `Application` |
| Application còn tồn tại sau hoàn tất? | Có | Không | Không |
| Tài nguyên nào được xem xét xóa? | Tài nguyên được quản lý nhưng không còn trong desired state | Tài nguyên nằm trong phạm vi xử lý xóa của Application, kể cả còn trong Git | Không yêu cầu Argo CD dọn workload theo Application |
| Vai trò của Git hiện tại | Xác định tập mong muốn để đối soát | Tài nguyên còn trong Git vẫn có thể bị xóa theo vòng đời Application | Git không tự tiếp tục đối soát nếu không còn Application quản lý |
| Cơ chế trọng tâm | Prune của sync operation hoặc automated sync | Finalizer xóa tài nguyên của Argo CD | Bỏ liên kết vòng đời dọn tài nguyên khi xóa Application |
| Sau thao tác cần xác minh | Danh sách tài nguyên và trạng thái sync | Application đã mất và tài nguyên nào đã xóa/được giữ | Application đã mất, tài nguyên còn và người chịu trách nhiệm tiếp theo |

## 2. Pruning là một phần của đối soát

Một commit xóa manifest chưa tự nó là lời gọi xóa tài nguyên Kubernetes. Argo CD cần render desired state, đối chiếu với live state và thực hiện sync theo chính sách.

Với manual sync, cờ `--prune` cho phép xóa tài nguyên dư của Application. Vì thế, cùng một revision có thể được sync mà chưa dọn tài nguyên dư, rồi thực hiện một lượt sync có prune sau khi đã xem xét phạm vi. [Argo CD CLI: app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

```bash
# Đồng bộ tài nguyên mong muốn; không yêu cầu prune ở lượt này
argocd app sync store-staging

# Có thể xóa tài nguyên dư của Application đã xác nhận
argocd app sync store-staging --prune
```

Các ví dụ ngắn trên giả định context và namespace Application đã đúng. Phần thực hành bên dưới luôn truyền chúng tường minh.

### Automated sync và automated prune khác nhau

Cấu hình minh họa:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

`prune: false` không bật dọn tài nguyên dư tự động. `selfHeal` phục vụ tự sửa drift theo desired state, không thay cho cờ prune. Có thể bật automated prune bằng `prune: true`; còn `allowEmpty` kiểm soát việc cho phép automated sync với prune đi đến tập target rỗng. [Argo CD: Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Những tùy chọn đó không phải hàng rào chung cho mọi con đường xóa. Chúng không ngăn một người có quyền gửi lệnh delete trực tiếp lên Kubernetes, và không quyết định việc cascade khi xóa Application.

Nếu xóa hoặc đổi sai path khiến manifest không render được, cần phân biệt **lỗi tạo desired state** với **desired state hợp lệ nhưng ít tài nguyên hơn**. Không coi mọi lỗi repository là bằng chứng Argo CD đã chấp nhận một tập rỗng. Hãy đọc điều kiện lỗi, revision và kết quả render trước khi hành động.

## 3. Xóa Application và vai trò của finalizer

Argo CD có thể xóa Application theo hai ý định rõ ràng:

```bash
# Xóa Application và yêu cầu dọn tài nguyên được quản lý theo cascade
argocd app delete store-staging --cascade=true

# Xóa Application, giữ tài nguyên triển khai
argocd app delete store-staging --cascade=false
```

CLI hiện hành có mặc định cascade bật. Khi làm việc vận hành, nên ghi rõ giá trị để người đọc lệnh thấy được ý định. `--propagation-policy` của lệnh delete nhận `foreground` hoặc `background`. [Argo CD CLI: app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

### Finalizer của Argo CD

Trên đối tượng Application có thể có:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Hoặc dùng biến thể background:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io/background
```

Khi Application bị yêu cầu xóa với finalizer tài nguyên này, application controller thực hiện công việc dọn tài nguyên. CLI cascade sử dụng cơ chế finalizer; non-cascade xử lý để không thực hiện cascade tài nguyên theo Application. [Argo CD: App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Cần đọc **metadata live** trước khi dùng `kubectl delete application`. Không thể suy ra kết quả chỉ từ việc câu lệnh không chứa chữ `cascade`: Application có finalizer vẫn có thể kích hoạt Argo CD dọn workload.

Ngược lại, nếu không có finalizer dọn tài nguyên, việc xóa đối tượng Application bằng Kubernetes API không mặc nhiên yêu cầu Argo CD dọn toàn bộ tài nguyên đã triển khai. Các quan hệ Kubernetes khác, controller khác và các finalizer khác vẫn cần được xem xét.

### Finalizer không phải một đoạn mã nằm trong API server

Khi nhận yêu cầu xóa đối tượng có finalizers, Kubernetes đặt `metadata.deletionTimestamp` và giữ đối tượng chờ các điều kiện hoàn tất. Controller chịu trách nhiệm thực hiện công việc tương ứng rồi gỡ finalizer của mình. Do đó, lệnh delete được API chấp nhận không chứng minh việc dọn đã hoàn thành. [Kubernetes: Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Ví dụ trạng thái cần điều tra:

```yaml
metadata:
  name: store-staging
  deletionTimestamp: "2026-11-30T09:00:00Z"
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Đó là Application đang trong tiến trình xóa, không phải một Application bình thường chỉ cần bấm sync lại. Không xem việc xóa finalizer bằng tay là bước sửa mặc định: nó có thể bỏ qua công việc dọn và để lại tài nguyên cần quản lý.

## 4. Hai nghĩa của cascade cần tách biệt

Có hai tầng thường bị gom vào cùng một từ:

1. **Argo CD dọn các tài nguyên thuộc Application.** Đây là việc application controller thực hiện theo finalizer và chính sách xóa.
2. **Kubernetes dọn dependent của một tài nguyên bị xóa.** Ví dụ, xóa Deployment có thể kéo theo ReplicaSet và Pod theo `ownerReferences` và propagation policy.

```mermaid
flowchart TD
    A[Yêu cầu xóa Application] --> B{Có thực hiện cascade của Argo CD?}
    B -->|Có| C[Controller xác định tài nguyên cần dọn]
    C --> D[Gửi yêu cầu xóa tới cluster đích]
    D --> E[Kubernetes xử lý finalizers và dependents]
    B -->|Không| F[Giữ workload và kết thúc đối tượng Application]
```

Chính sách foreground/background/orphan của Kubernetes mô tả xử lý dependent theo owner references. Nó không thay thế quyết định có thực hiện cascade của Argo CD hay không. [Kubernetes: Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Ví dụ cần tránh hiểu sai:

```bash
kubectl delete application store-staging --cascade=orphan
```

Cờ trên nói với Kubernetes về dependent của đối tượng Application. Nó không tự gỡ finalizer `resources-finalizer.argocd.argoproj.io` và không phải cách thay thế tương đương cho `argocd app delete ... --cascade=false`. Nếu finalizer Argo CD vẫn có mặt, controller vẫn có công việc xử lý tài nguyên theo cơ chế đó.

Tương tự, `PrunePropagationPolicy=orphan` là cấu hình cho propagation khi prune tài nguyên dư. Nó không có nghĩa “prune sẽ giữ nguyên chính tài nguyên bị prune”, cũng không quyết định giữ workload khi xóa Application.

## 5. `Prune=false` và `Delete=false` bảo vệ ở hai thời điểm khác nhau

Trên một tài nguyên, có thể khai báo:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
```

Tài nguyên không được prune theo tùy chọn này khi nó trở thành tài nguyên dư. Application có thể tiếp tục `OutOfSync` vì tài nguyên vẫn tồn tại ngoài desired state.

Cấu hình khác:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
```

Cấu hình này yêu cầu giữ tài nguyên khi dọn do xóa Application. Nó không đồng nghĩa cấm prune khi Application còn tồn tại. Hai lựa chọn có thể kết hợp bằng dấu phẩy trong một annotation. [Argo CD: Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

| Annotation trên tài nguyên | Khi bị bỏ khỏi desired state và sync có prune | Khi xóa Application có cascade |
|---|---|---|
| Không có hai tùy chọn | Có thể bị prune | Có thể bị dọn |
| `Prune=false` | Được giữ theo chính sách prune | Vẫn có thể bị dọn |
| `Delete=false` | Vẫn có thể bị prune | Được giữ theo chính sách xóa Application |
| `Prune=false,Delete=false` | Được giữ theo chính sách prune | Được giữ theo chính sách xóa Application |

Bảng giả định tài nguyên thông thường trong phạm vi quản lý, không có cơ chế giữ lại khác hoặc tác động gián tiếp từ tài nguyên cha. Đây là lý do bài thực hành dùng ConfigMap riêng, không dùng Namespace, PVC hoặc CRD để chứng minh ma trận.

### Annotation cần hiện diện đúng thời điểm

Nếu muốn thêm `Prune=false`, hãy đưa annotation vào manifest và sync trong khi tài nguyên vẫn còn trong desired state; xác minh annotation live, rồi mới bỏ manifest ở một thay đổi sau. Thêm annotation vào một file rồi xóa luôn file đó trong cùng commit không làm annotation tự xuất hiện trên tài nguyên live.

Tương tự, muốn giữ một tài nguyên khi xóa Application cần bảo đảm `Delete=false` đã được áp dụng và quan sát thấy trên tài nguyên trước yêu cầu xóa. Ý định chưa sync trong Git chưa phải bằng chứng controller sẽ đọc đúng chính sách trên đối tượng live.

### Giữ đối tượng không phải bảo vệ dữ liệu tuyệt đối

Ví dụ, đánh dấu một ConfigMap `Delete=false` nhưng để một Namespace chứa nó bị xóa vẫn có thể mất ConfigMap qua việc dọn Namespace. Với volume, việc giữ một PVC cũng không thay thế việc kiểm tra reclaim policy, controller lưu trữ và bản sao lưu dữ liệu.

Phải xem đường xóa gián tiếp: Namespace, owner references, operator hoặc hệ thống ngoài cluster. Một tùy chọn Argo CD không thể cấm mọi chủ thể có quyền xóa Kubernetes object.

## 6. Chính sách yêu cầu xác nhận

Ngoài giữ lại hoàn toàn, có hai lựa chọn yêu cầu xác nhận:

```yaml
# Chờ xác nhận trước prune
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm
```

```yaml
# Chờ xác nhận khi dọn do xóa Application
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Delete=confirm
```

Chúng vẫn áp dụng ở hai thời điểm tương ứng. Việc phê duyệt được thực hiện qua UI/CLI hoặc annotation `argocd.argoproj.io/deletion-approved` trên **Application** với timestamp theo định dạng ISO. [Argo CD: Resource Pruning With Confirmation và Resource Deletion With Confirmation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

Cần xem đúng danh sách tài nguyên đang chờ và revision trước khi phê duyệt. Không xem xác nhận là một dòng dữ liệu cố định cần chép sẵn vào template cho mọi lần triển khai. Nếu cần thao tác bằng CLI, kiểm tra lệnh `argocd app confirm-deletion --help` của phiên bản đang dùng và hiểu rằng xác nhận ở cấp Application có phạm vi cần được xem xét đầy đủ. [Mã nguồn chính thức của lệnh xác nhận](https://github.com/argoproj/argo-cd/blob/stable/cmd/argocd/commands/app.go).

Cờ `--yes` của lệnh delete bỏ lời nhắc tương tác CLI; không nên nhầm nó với một quy trình đánh giá tài nguyên đang yêu cầu `Prune=confirm` hoặc `Delete=confirm`. Thực hành bên dưới không dùng các tùy chọn xác nhận để kết quả giữ/xóa dễ quan sát.

## 7. ApplicationSet và App of Apps làm xuất hiện tầng quản lý phía trên

Một Application có thể là đầu ra của ApplicationSet hoặc tài nguyên do Application cha quản lý. Trước khi xóa bằng tay, cần biết có controller phía trên sẽ tạo lại nó hoặc sẽ xóa nó theo thay đổi nguồn hay không.

### ApplicationSet

Application do ApplicationSet tạo có owner reference về ApplicationSet. ApplicationSet có thể cấu hình:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: training-apps
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
  # generators và template được cấu hình riêng theo nhu cầu
```

Đây là tùy chọn ở `spec.syncPolicy` của **ApplicationSet**. Nó phục vụ giữ tài nguyên triển khai khi Application bị xóa bằng cách ngăn thêm finalizer dọn tài nguyên theo cơ chế ApplicationSet. Cần đọc finalizers thực tế của các Application đã tồn tại, đặc biệt khi thay cấu hình trên hệ thống đang chạy. [Argo CD: Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Xóa ApplicationSet bằng Kubernetes orphan propagation có thể giữ các Application con, nhưng finalizer trên từng Application con vẫn cần được xét khi chính Application con bị xóa sau đó. Đừng coi việc orphan một tầng là bảo đảm giữ tài nguyên ở mọi tầng.

Ngoài ra, chính sách hạn chế ApplicationSet cập nhật/xóa Application và chính sách giữ workload giải quyết những phần khác nhau. Khi muốn ngừng quản lý thật sự, phải điều chỉnh generator hoặc nguồn quản lý tương ứng; xóa một Application con bằng tay khi generator vẫn sinh nó có thể chỉ tạo ra một khoảng gián đoạn quản lý.

### App of Apps

Một Application cha có thể khai báo các Application con trong Git. Bỏ manifest của Application con rồi prune ở cha sẽ xóa **đối tượng Application con**. Nếu Application con có finalizer dọn tài nguyên, sự kiện đó có thể tiếp tục dọn workload của con.

Do đó, một hành động được mô tả là “prune ở cha” vẫn có thể trở thành “xóa Application có cascade ở con”. Cần xem toàn bộ chuỗi, không chỉ tên nút bấm trên Application cha. [Argo CD: Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

## 8. Thực hành: một Application và năm ConfigMap

Lab này làm rõ ba kết quả: prune tài nguyên dư; xóa Application có cascade; xóa Application không cascade. Các nhánh xóa ở cuối là **hai lựa chọn thay thế trên cùng baseline**, không phải hai lệnh cần chạy liên tiếp.

### 8.1. Chuẩn bị phạm vi riêng

Chuẩn bị một cluster lab và namespace đích `lifecycle-lab` đã tồn tại, một repository được phép dùng, Argo CD và AppProject `training` cho phép repository/cluster/namespace này. Không đưa Namespace vào tài nguyên Application của bài.

Application phải là standalone, không do ApplicationSet hoặc Application cha tạo lại. Path của nó chỉ chứa năm ConfigMap lab. Không có automated sync, automated prune, hook hoặc default sync option làm thay đổi các ví dụ. Các ConfigMap không chứa bí mật, không được workload thật sử dụng và không có controller khác quản lý.

Cấu trúc repository gợi ý:

```text
bootstrap/
  lifecycle-lab-application.yaml
lab/
  lifecycle/
    anchor.yaml
    candidates.yaml
```

Manifest Application đặt ngoài path `lab/lifecycle`, tránh vô tình để Application tự quản lý chính nó:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: lifecycle-lab
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: training
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/lifecycle
  destination:
    name: training-cluster
    namespace: lifecycle-lab
  syncPolicy: {}
```

Thay repository URL và cluster đăng ký bằng môi trường lab thực tế. `training-cluster` là tên cluster Argo CD đã đăng ký, không mặc nhiên là tên Kubernetes context. Namespace `argocd` là nơi lưu Application trong ví dụ, không phải namespace đích của ConfigMap.

### 8.2. Hai file tài nguyên

`lab/lifecycle/anchor.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-anchor
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
data:
  purpose: "Keep desired state non-empty during the prune exercise"
```

`lab/lifecycle/candidates.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-normal
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
data:
  policy: "No retention options"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-prune-protected
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  policy: "Keep during prune, eligible during Application deletion"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-delete-protected
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Delete=false
data:
  policy: "Eligible during prune, keep during Application deletion"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-both-protected
  namespace: lifecycle-lab
  labels:
    training.example.com/lab: lifecycle-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
data:
  policy: "Keep in both Argo CD lifecycle paths"
```

Đưa hai file qua luồng commit/push của repository. Ghi lại SHA của commit baseline, chẳng hạn trong biến `BASELINE_COMMIT`, để phục hồi file sau bài prune. Lưu manifest Application ngoài path workload và tạo Application qua quy trình bootstrap lab đã thống nhất.

### 8.3. Chốt ba context và kiểm tra trước sync

Các lệnh dưới dùng Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-target
ARGO_CONTEXT=training-argocd
APP_NAMESPACE=argocd
APP=lifecycle-lab
TARGET_NAMESPACE=lifecycle-lab

argocd version --argocd-context "$ARGO_CONTEXT"
argocd app get "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP" -o yaml
```

`CONTROL_CONTEXT` trỏ cluster chứa Application; `TARGET_CONTEXT` trỏ cluster đích; `ARGO_CONTEXT` trỏ server Argo CD. Kiểm tra repository, revision, path, destination, `ownerReferences`, `finalizers` và sync policy của Application live. Dừng nếu có tài nguyên hoặc tầng quản lý ngoài phạm vi lab.

Sync baseline:

```bash
argocd app diff "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$APP" --sync --timeout 120 \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

`app diff` có thể trả exit code biểu thị có khác biệt; đọc nội dung để phân biệt diff mong đợi với lỗi render. Baseline phải có đúng năm ConfigMap, không có Namespace hoặc tài nguyên dữ liệu khác cần xóa.

Đọc tài nguyên live và UID:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap -l training.example.com/lab=lifecycle-lab \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap lifecycle-prune-protected lifecycle-delete-protected \
  lifecycle-both-protected -o yaml
```

Xác minh các annotations đã xuất hiện trên tài nguyên live. Ghi UID để phân biệt tài nguyên được giữ nguyên với tài nguyên bị xóa rồi tạo lại.

### 8.4. Bỏ bốn candidate khỏi Git, sync chưa prune

Xóa riêng file `lab/lifecycle/candidates.yaml` khỏi Git và commit/push, giữ `anchor.yaml`. Commit mới render một ConfigMap anchor, không phải một tập desired state rỗng.

```bash
argocd app get "$APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Kỳ vọng cả bốn candidate vẫn còn khi lượt sync không yêu cầu prune và không có automation xóa khác. Application có khác biệt vì desired state chỉ còn anchor. Đọc kết quả operation, không kết luận “sync thành công nghĩa là mọi tài nguyên dư đã mất”.

### 8.5. Sync có prune

Đối chiếu diff: chỉ bốn ConfigMap candidate trở thành tài nguyên dư. Sau khi xác nhận đúng revision và phạm vi lab:

```bash
argocd app sync "$APP" --prune --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap -l training.example.com/lab=lifecycle-lab

argocd app get "$APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Kỳ vọng:

| ConfigMap | Sau sync có prune | Lý do |
|---|---|---|
| `lifecycle-anchor` | Còn | Vẫn trong desired state |
| `lifecycle-normal` | Mất | Tài nguyên dư, không có `Prune=false` |
| `lifecycle-prune-protected` | Còn | Có `Prune=false` |
| `lifecycle-delete-protected` | Mất | `Delete=false` không chặn prune |
| `lifecycle-both-protected` | Còn | Có `Prune=false` |

Application vẫn tồn tại. Nó có thể tiếp tục `OutOfSync` vì hai tài nguyên được giữ ngoài desired state. CLI có thể báo trạng thái chưa đồng bộ đầy đủ; hãy dùng bảng tài nguyên và lý do skip để giải thích, không lặp prune với force nhằm ép đạt `Synced`.

### 8.6. Phục hồi baseline trước bài xóa Application

Phục hồi `candidates.yaml` từ commit baseline bằng một commit mới trên nhánh đang được theo dõi. Ví dụ, khi `BASELINE_COMMIT` đã chứa đúng SHA được ghi ở bước đầu:

```bash
git restore --source="$BASELINE_COMMIT" -- lab/lifecycle/candidates.yaml
git add -- lab/lifecycle/candidates.yaml
git commit -m "Restore ConfigMaps for Application deletion exercise"
git push
```

Xem diff và sync không prune:

```bash
argocd app get "$APP" --refresh --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$APP" --sync --timeout 120 \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Phải thấy đủ năm ConfigMap và đúng annotations trước khi tiếp tục. Hai ConfigMap đã bị prune sẽ được tạo lại, có UID mới; hai tài nguyên được bảo vệ prune có thể giữ UID cũ. Đây là bằng chứng khác biệt giữa giữ tài nguyên và tái tạo nó.

### 8.7. Chọn nhánh A: xóa Application có cascade

Nhánh này yêu cầu Application lab vẫn chứa đúng năm ConfigMap đã xác minh. Git vẫn còn manifest baseline, nhưng thao tác sau có thể dọn tài nguyên dù chúng chưa bị bỏ khỏi Git:

```bash
argocd app delete "$APP" --cascade=true \
  --propagation-policy foreground --wait \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Đọc lời nhắc của CLI và tên Application trước khi xác nhận. Không dùng selector hoặc tên nhiều Application trong lab.

Sau hoàn tất, kiểm tra cả cluster quản lý và cluster đích:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap -l training.example.com/lab=lifecycle-lab
```

Kỳ vọng Application không còn; `get application` trả `NotFound`. Trong cluster đích, chỉ `lifecycle-delete-protected` và `lifecycle-both-protected` còn lại. `lifecycle-prune-protected` bị dọn vì bảo vệ prune không áp dụng cho lần xóa Application này. Namespace đích vẫn còn vì bài không giao nó cho Application quản lý.

Nếu Application đang `Terminating`, điều tra phần 9 thay vì tự coi bài đã hoàn tất. `--wait` có thể phải chờ các điều kiện xóa, nên cần quan sát từ terminal khác khi thao tác chưa trả về.

### 8.8. Nhánh B thay thế: xóa Application không cascade

Nhánh này bắt đầu từ baseline đủ năm ConfigMap và Application đang tồn tại. Không chạy nó ngay sau nhánh A trên cùng trạng thái đã xóa.

```bash
argocd app delete "$APP" --cascade=false --wait \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Đọc lại Application ở cluster quản lý và danh sách ConfigMap ở cluster đích. Kỳ vọng Application không còn, cả năm ConfigMap vẫn tồn tại với UID quan sát ở baseline.

Từ thời điểm đó, Application đã xóa không còn tiếp tục đối soát năm tài nguyên. Cần quyết định ai quản lý chúng tiếp: một quy trình bàn giao có kiểm tra ownership, hoặc dọn có chủ đích. Đừng để lại tài nguyên chỉ vì chúng “vẫn chạy” mà thiếu người chịu trách nhiệm, nguồn cấu hình và kế hoạch kết thúc.

### 8.9. Dọn phần còn lại của lab

Ghi rõ nhánh đã chọn và danh sách ConfigMap còn lại trước khi dọn. Vì Application đã không còn, chỉ bỏ file workload khỏi Git chưa xóa các ConfigMap được giữ.

Người thực hành có thể xóa trực tiếp **những ConfigMap lab đã xác nhận**, theo context và namespace đích. Không dùng lệnh xóa cả namespace để rút ngắn bước dọn, không xóa tài nguyên ngoài nhãn lab và không tái sử dụng tên Application cho một mục đích khác khi metadata quản lý cũ chưa được kiểm tra.

Cập nhật hoặc loại bỏ manifest bootstrap theo quy trình repository để người vận hành khác không vô tình tạo lại Application lab. Báo cáo gồm commit baseline, commit bỏ candidate, commit phục hồi, các UID và kết quả ở mỗi bước.

## 9. Khi prune hoặc xóa Application không hoàn tất

### 9.1. Đọc trạng thái trước khi thay đổi thêm

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP" -o yaml

kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  describe application "$APP"
```

Xem `deletionTimestamp`, `finalizers`, conditions, operation state và events. Với tài nguyên còn lại, đọc ở **cluster đích**:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap lifecycle-delete-protected -o yaml
```

Lệnh ConfigMap chỉ là ví dụ lab. Trong sự cố thật, dùng đúng kind/namespace/name được báo đang chờ, tránh liệt kê hoặc thao tác rộng không cần thiết.

### 9.2. Phân loại nguyên nhân

| Hiện tượng | Câu hỏi cần trả lời |
|---|---|
| Application vẫn còn nhưng tài nguyên dư chưa bị xóa | Operation có bật prune không? Có `Prune=false` hoặc chờ xác nhận không? |
| Application đang chờ xóa | Finalizer nào còn? Argo CD controller còn hoạt động và đọc được destination không? |
| Tài nguyên có `deletionTimestamp` nhưng chưa mất | Finalizer của chính tài nguyên hoặc dependent nào đang chờ? |
| Có lỗi `Forbidden` khi dọn | Credentials và quyền delete ở cluster đích có đúng không? |
| Workload còn sau cascade | Có `Delete=false`, chính sách giữ lại khác, tài nguyên ngoài phạm vi, hoặc đường xử lý đặc thù theo phiên bản không? |
| Application xuất hiện lại sau khi xóa | ApplicationSet, Application cha hoặc quy trình bootstrap nào vẫn sinh nó? |
| Chỉ xóa một Application con nhưng nhiều workload mất | Finalizer của con và chuỗi quản lý phía trên có được đánh giá trước không? |

Nếu thiếu quyền hoặc mất kết nối cluster đích, xử lý nguyên nhân đó trước. Nếu chờ controller của một tài nguyên dọn hệ thống ngoài Kubernetes, cần hiểu công việc của controller trước khi can thiệp finalizer. Background deletion không phải cách chứng minh tài nguyên đã sạch, và bỏ finalizer không khôi phục các tài nguyên đã bị xóa trước đó.

### 9.3. Không thể hoàn tác một yêu cầu delete bằng Git revert đơn thuần

Khi một đối tượng đã có `deletionTimestamp`, không coi việc đưa manifest trở lại Git là thao tác hủy yêu cầu xóa. Kubernetes không cho hồi sinh đối tượng đang bị xóa thành cùng một đối tượng bình thường; sau khi xóa cần tạo lại đối tượng tương tự nếu đó là ý định phục hồi. UID mới giúp nhận ra sự khác biệt. [Kubernetes: Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Với ConfigMap stateless trong lab, tạo lại có thể đủ để tiếp tục thử nghiệm. Với cơ sở dữ liệu, PVC hoặc hạ tầng ngoài cluster, manifest không phải bản sao của dữ liệu. Quy trình phục hồi cần dựa vào trạng thái thực tế và cơ chế khôi phục tương ứng.

## 10. Chọn hành động theo mục tiêu

| Mục tiêu | Hành động cần thiết kế |
|---|---|
| Bỏ một Service cũ nhưng tiếp tục quản lý ứng dụng | Bỏ khỏi desired state, xem diff và prune đúng phạm vi |
| Ngừng toàn bộ ứng dụng và dọn workload | Xem inventory/chính sách giữ lại, rồi xóa Application có cascade |
| Ngừng Argo CD quản lý nhưng giữ workload chạy | Xử lý nguồn sinh Application, chọn non-cascade và lập kế hoạch bàn giao |
| Giữ tài nguyên khi bỏ khỏi Git | Áp dụng và xác minh chính sách prune trước khi bỏ manifest |
| Giữ tài nguyên khi kết thúc Application | Áp dụng và xác minh chính sách delete trước yêu cầu xóa |
| Tránh xóa tài nguyên quan trọng khi chưa có đánh giá | Chọn cơ chế xác nhận đúng thời điểm prune hoặc Application deletion |
| Thấy Application kẹt xóa | Điều tra finalizers, controller, quyền và destination trước can thiệp |

Tự kiểm tra bằng bốn câu hỏi:

1. Nếu `automated.prune: false` nhưng Application có finalizer và bị cascade delete, Deployment còn trong Git có thể bị dọn không? **Có**; đây là con đường xóa Application.
2. Nếu ConfigMap có `Delete=false` rồi bị bỏ khỏi Git, manual sync có prune có thể xóa nó không? **Có**; cần `Prune=false` nếu muốn giữ ở thời điểm prune.
3. Nếu non-cascade delete giữ workload, workload còn tự được Application cũ sửa drift không? **Không**; đối tượng quản lý đó đã kết thúc.
4. Nếu prune ở Application cha xóa một Application con, chỉ nhìn cấu hình prune của workload có đủ không? **Không**; phải xét finalizer và chính sách delete của con.

Trước mỗi thao tác, hãy gọi đúng tên sự kiện: đối soát có prune, xóa Application có cascade, hay xóa Application và giữ tài nguyên. Sau đó xác minh kết quả bằng cả đối tượng Application lẫn tài nguyên ở cluster đích; trạng thái ở một phía chưa đủ mô tả toàn bộ vòng đời.