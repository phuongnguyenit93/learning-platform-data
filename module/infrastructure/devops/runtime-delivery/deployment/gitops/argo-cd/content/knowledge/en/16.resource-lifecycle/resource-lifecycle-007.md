# Lựa chọn xóa foreground, background hoặc giữ workload

Khi kết thúc một Application trong Argo CD, quyết định quan trọng đầu tiên là có muốn dọn workload hay muốn tiếp tục giữ chúng chạy. Nếu cần dọn, foreground và background điều khiển cách truyền yêu cầu xóa đến các quan hệ phụ thuộc; nếu cần giữ, phải chọn non-cascade và chuẩn bị người quản lý tiếp theo.

Ba lựa chọn không đơn thuần tương ứng với “chậm”, “nhanh” và “an toàn”. Foreground cung cấp một cách chờ theo quan hệ owner/dependent; background vẫn phải tuân thủ finalizers; non-cascade chấm dứt đối soát của Application nhưng để lại trách nhiệm vận hành. Bài này tập trung chọn phương thức theo mục tiêu, quan sát tiến trình và xác định khi nào có đủ bằng chứng để kết thúc công việc.

## 1. Mô hình hai tầng xóa

Một Application Argo CD có thể quản lý Deployment và ConfigMap. Deployment controller của Kubernetes tạo ReplicaSet, rồi ReplicaSet controller tạo Pod.

```mermaid
flowchart TD
    A[Application Argo CD] -.tracking.-> D[Deployment]
    A -.tracking.-> C[ConfigMap]
    D -->|ownerReferences| R[ReplicaSet]
    R -->|ownerReferences| P[Pod]
```

Đường tracking và đường owner reference có vai trò khác nhau:

- Argo CD liên hệ tài nguyên với Application để quản lý trạng thái mong muốn và vòng đời của chúng.
- Kubernetes sử dụng owner references để xử lý tài nguyên phụ thuộc khi một owner bị xóa.

Không giả định mọi tài nguyên trong cây UI đều có owner reference trực tiếp đến Application. Các tham chiếu owner của Kubernetes gồm tên và UID, cần được đọc trên đối tượng live. [Kubernetes: Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/), [Argo CD: Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Khi cascade delete Application, application controller xác định các tài nguyên thuộc phạm vi xử lý và gửi yêu cầu xóa đến cluster đích. Propagation policy tiếp tục ảnh hưởng cách Kubernetes dọn dependent của tài nguyên bị xóa. Vì vậy, việc Application mất khỏi UI và việc mọi Pod, volume hoặc tài nguyên ngoài cluster đã được dọn không phải cùng một bằng chứng.

## 2. Hiểu foreground và background ở tầng Kubernetes

### Foreground

Với foreground cascading deletion, owner đi vào trạng thái đang xóa, có `deletionTimestamp` và finalizer foreground của Kubernetes. Owner còn được thấy qua API trong khi garbage collector xử lý các dependent có thể chặn việc xóa owner.

Cần hiểu giới hạn: các dependent có `blockOwnerDeletion=true` và nằm trong cache của garbage collector mới tham gia chặn theo cơ chế này. Không coi foreground là một giao dịch bao trùm mọi đối tượng trong cluster hoặc mọi dịch vụ ngoài Kubernetes. [Kubernetes: Foreground cascading deletion](https://kubernetes.io/docs/concepts/architecture/garbage-collection/#foreground-cascading-deletion).

Mô hình quan sát:

```text
Yêu cầu xóa owner
    -> owner đang xóa
    -> xử lý dependent liên quan
    -> owner biến mất khi các điều kiện xóa của nó đã hoàn tất
```

### Background

Với background cascading deletion, owner có thể được xóa trước khi dependent được garbage collector dọn xong. Nếu chính owner có finalizer cần hoàn tất, finalizer vẫn có thể giữ nó ở trạng thái đang xóa.

Background cho phép cách tiến hành bất đồng bộ theo quan hệ phụ thuộc. Nó không vô hiệu hóa finalizer, không bỏ kiểm tra quyền API và không bảo đảm mọi lần xóa sẽ hoàn thành nhanh hơn. [Kubernetes: Background cascading deletion](https://kubernetes.io/docs/concepts/architecture/garbage-collection/#background-cascading-deletion).

Mô hình quan sát:

```text
Yêu cầu xóa owner
    -> owner có thể biến mất
    -> dependent tiếp tục được dọn
    -> phải theo dõi riêng phần còn lại
```

## 3. Ánh xạ sang Argo CD

Argo CD sử dụng finalizer để thực hiện dọn tài nguyên khi Application bị xóa:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Biến thể background:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io/background
```

Dùng một lựa chọn phù hợp, không thêm cả hai để mong có thêm mức bảo vệ. Tài liệu Argo CD mô tả finalizer thứ nhất dùng foreground và biến thể `/background` dùng background cho cascading deletion. [Argo CD: About The Deletion Finalizer](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/#about-the-deletion-finalizer).

Các lệnh minh họa thể hiện rõ ý định:

```bash
# Dọn tài nguyên với foreground propagation
argocd app delete example-app --cascade=true --propagation-policy foreground

# Dọn tài nguyên với background propagation
argocd app delete example-app --cascade=true --propagation-policy background

# Giữ workload, xóa đối tượng Application
argocd app delete example-app --cascade=false
```

CLI hiện hành mặc định cascade bật và propagation foreground. `--wait` chờ Application được xóa; nó không phải lời khẳng định độc lập rằng mọi tài nguyên bên ngoài danh sách quản lý đã được dọn. Thực hành bên dưới truyền context, namespace Application và phương thức xóa tường minh. [Argo CD CLI: app delete](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_delete/).

### Background không có nghĩa Application luôn biến mất tức thì

Không được suy trực tiếp từ “Kubernetes có thể xóa owner trước dependent” thành “Application Argo CD chắc chắn mất ngay”. Trong mã nguồn nhánh `stable` được tra cứu, application controller đổi propagation policy của yêu cầu xóa tài nguyên sang background nhưng vẫn kiểm tra các đối tượng managed còn lại trước khi gỡ finalizer cascade. Một tài nguyên managed đang bị giữ bởi finalizer có thể khiến Application tiếp tục chờ. [Mã nguồn chính thức: finalizeApplicationDeletion](https://github.com/argoproj/argo-cd/blob/stable/controller/appcontroller.go).

Đây là điểm cần đối chiếu đúng phiên bản server khi diễn giải mô tả rút gọn trên UI hoặc tài liệu. Hai điều có thể đồng thời đúng:

1. Một Deployment đã biến mất trong background deletion, trong khi Pod phụ thuộc còn đang được dọn.
2. Application Argo CD vẫn chưa mất vì một ConfigMap được quản lý trực tiếp đang chờ finalizer.

Quyết định vận hành phải dựa trên danh sách đối tượng và điều kiện hoàn tất, không dựa vào giả định thời gian cố định của tên policy.

## 4. Giữ workload bằng non-cascade

Non-cascade phục vụ mục tiêu kết thúc đối tượng Application mà không yêu cầu Argo CD dọn các tài nguyên triển khai theo vòng đời đó.

Sau khi Application mất:

- Deployment và các controller Kubernetes vẫn có thể tiếp tục duy trì workload hiện có.
- Application đã xóa không còn render Git, so sánh drift hoặc sync để phục hồi cấu hình.
- Các tài nguyên có thể tiếp tục mang tracking metadata cũ; điều đó không chứng minh vẫn có một Application đang hoạt động quản lý chúng.
- Cần một chủ thể chịu trách nhiệm tiếp theo và kế hoạch dọn hoặc bàn giao rõ ràng.

Ví dụ, ReplicaSet controller vẫn có thể tạo Pod thay cho một Pod chết, nhưng nếu ai đó sửa số replica của Deployment thì Application đã xóa không còn sửa thay đổi đó về Git. Giữ khả năng tự duy trì của Kubernetes và giữ đối soát GitOps là hai mục tiêu khác nhau.

Non-cascade thích hợp khi chuyển sang một hệ thống quản lý khác hoặc giữ dịch vụ trong thời gian chuyển tiếp. Nó không tự thực hiện chuyển quyền sở hữu sang Application mới, không cập nhật nguồn cấu hình của đội nhận và không tạo bản sao lưu dữ liệu.

### Không nhầm với Kubernetes orphan propagation

```bash
kubectl delete application example-app --cascade=orphan
```

Câu lệnh trên áp dụng orphan propagation của Kubernetes cho dependent của đối tượng Application. Nó không tự xử lý finalizer cascade của Argo CD theo ý định non-cascade. Application còn finalizer Argo CD vẫn có thể kích hoạt controller dọn tài nguyên.

Nếu mục tiêu là giữ workload khi xóa Application bằng giao diện Argo CD, chọn non-cascade tường minh và xác minh kết quả ở cluster đích. Nếu phải làm qua Kubernetes API, cần một kế hoạch xử lý đúng các finalizer đang tồn tại; không chép một lệnh xóa toàn bộ finalizers mà chưa đọc ý nghĩa từng key.

## 5. Chọn theo mục tiêu và khả năng quan sát

| Tình huống | Lựa chọn thường phù hợp | Điều cần chứng minh |
|---|---|---|
| Kết thúc môi trường dùng thử và muốn theo dõi việc dọn qua owner/dependent | Cascade foreground | Các đối tượng cần dọn đã mất; phần giữ lại đã được ghi rõ |
| Dọn một tập workload stateless, có hệ thống theo dõi phần xóa tiếp diễn | Cascade background | Không bỏ sót dependent hoặc tài nguyên còn tính phí sau khi owner mất |
| Bàn giao dịch vụ đang chạy sang cách quản lý khác | Non-cascade | Workload còn nguyên, Application cũ không được tạo lại, bên nhận đã nhận trách nhiệm |
| Chỉ muốn tạm ngừng tự sync nhưng vẫn cần Application và thông tin trạng thái | Điều chỉnh sync policy theo nguồn quản lý | Không dùng xóa Application chỉ để tạm ngừng automation |
| Chỉ bỏ một tài nguyên cũ nhưng tiếp tục quản lý ứng dụng | Sync có prune đúng phạm vi | Không xóa Application để thay cho thay đổi desired state |
| Application kẹt xóa vì finalizer hoặc thiếu quyền | Điều tra nguyên nhân | Không đổi sang background với kỳ vọng bỏ qua điều kiện dọn |
| Chưa biết ai sử dụng tài nguyên hoặc có dữ liệu cần giữ | Hoàn thiện inventory và mục tiêu giữ/xóa trước | Có quyết định cụ thể cho tài nguyên liên quan, không đoán bằng tên môi trường |

### Ba ví dụ quyết định

**Môi trường preview đã hết hạn.** Deployment và Service chỉ phục vụ nhánh thử, không có dữ liệu cần giữ. Nếu có thể theo dõi đến khi không còn tài nguyên thuộc môi trường, foreground thường dễ liên hệ tiến trình với đối tượng đang xóa. Background cũng có thể phù hợp khi bộ phận vận hành theo dõi phần dọn bất đồng bộ. Cần kiểm tra riêng tài nguyên như load balancer nếu có; mất Service object chưa phải bằng chứng cuối cùng về hệ thống ngoài cluster.

**Đổi nền tảng quản lý một dịch vụ đang chạy.** Mục tiêu là duy trì workload. Chọn non-cascade, chuẩn bị nguồn cấu hình cho bên nhận, kiểm tra danh tính tài nguyên và chỉ để một chủ thể ghi cấu hình tại một thời điểm. Không bật Application mới trước rồi xóa Application cũ có cascade với hy vọng controller sẽ tự phân biệt ý định bàn giao.

**Xóa môi trường có dữ liệu lưu trữ.** Không chọn policy chỉ vì muốn thao tác kết thúc nhanh. Trước hết phải quyết định dữ liệu nào giữ, tài nguyên nào chịu trách nhiệm dọn và ai xác minh khôi phục. Foreground/background mô tả tiến trình xóa; chúng không thể thay cho quyết định retention hay backup.

## 6. Ba mức bằng chứng hoàn tất

Một thao tác xóa có thể đã đi qua mức đầu nhưng chưa hoàn tất các mức sau:

| Mức | Bằng chứng | Chưa chứng minh được điều gì? |
|---|---|---|
| 1. Yêu cầu được chấp nhận | CLI/API trả về hoặc có `deletionTimestamp` | Chưa chứng minh đối tượng hay dependent đã mất |
| 2. Đối tượng Application đã mất | Kubernetes API của cluster quản lý trả `NotFound` đúng namespace/name | Chưa chứng minh toàn bộ tài nguyên ở cluster đích hoặc ngoài cluster đã sạch |
| 3. Mục tiêu vận hành đã đạt | Inventory đối chiếu: những tài nguyên cần mất đã mất, những tài nguyên cần giữ còn đúng trạng thái | Cần thêm kiểm tra dữ liệu/dịch vụ nếu chúng nằm ngoài inventory Kubernetes |

Với non-cascade, mức 3 có nghĩa giữ được tài nguyên đúng ý định và hoàn tất trách nhiệm quản lý tiếp theo. Không áp dụng tiêu chí “không còn gì” cho một thao tác chủ đích giữ workload.

Ghi lại tên và UID trước thay đổi khi cần chứng minh tài nguyên được giữ nguyên. Một Deployment có cùng tên nhưng UID mới là đối tượng được tạo lại, không phải bằng chứng giữ nguyên workload ban đầu.

## 7. Thực hành quan sát ba phương thức trong môi trường cô lập

Lab dùng một Deployment không cung cấp dịch vụ thật và một ConfigMap có **finalizer giả lập riêng của bài**. Finalizer này cố ý tạo điểm chờ quan sát; không có công việc dọn hệ thống ngoài cluster phía sau nó. Bài sẽ gỡ đúng key giả lập sau khi đã quan sát, không thao tác các finalizer của hệ thống.

Có thể chạy một trường hợp trước. Muốn so sánh cả ba, tạo ba Application riêng với namespace đích khác nhau:

| Trường hợp | Tên Application | Namespace đích |
|---|---|---|
| Foreground | `delete-foreground-lab` | `delete-foreground-lab` |
| Background | `delete-background-lab` | `delete-background-lab` |
| Giữ workload | `delete-keep-lab` | `delete-keep-lab` |

Mỗi namespace đã được chuẩn bị riêng, không có workload hoặc dữ liệu khác. Application không quản lý Namespace. Không dùng ApplicationSet, Application cha, automated sync, hook, tùy chọn giữ/xác nhận xóa hoặc công cụ khác tự tạo lại Application trong lab.

### 7.1. Manifest chung trong Git

Đặt hai tài nguyên trong path riêng `lab/delete-policy`. Không ghi namespace vào chúng; mỗi Application đích sẽ dùng namespace đã chỉ định.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: deletion-demo
  labels:
    training.example.com/lab: delete-policy
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: deletion-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: deletion-demo
        training.example.com/lab: delete-policy
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 5
      securityContext:
        runAsNonRoot: true
        runAsUser: 65535
        runAsGroup: 65535
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: 10m
              memory: 8Mi
            limits:
              cpu: 100m
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: deletion-observer
  labels:
    training.example.com/lab: delete-policy
  finalizers:
    - training.example.com/cleanup-required
data:
  purpose: "A lab-only finalizer that the learner releases after observation"
```

Image pause là ví dụ workload tối thiểu; thay bằng image tương đương đã được phép dùng nếu cluster yêu cầu registry hoặc digest riêng. Tag `3.10` có trong nguồn build pause của Kubernetes; bài không yêu cầu nó là phiên bản mới nhất. [Nguồn Kubernetes pause](https://github.com/kubernetes/kubernetes/blob/v1.31.0/build/pause/Makefile).

Đưa manifest vào Git bằng quy trình commit/push của repository. Nếu admission policy không cho phép finalizer giả lập, bỏ phần quan sát điểm chờ sau khi trao đổi với người phụ trách lab; không thay chính sách toàn cluster để vượt qua giới hạn đó.

### 7.2. Application mẫu

Lưu manifest Application ngoài path `lab/delete-policy`. Ví dụ foreground:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: delete-foreground-lab
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: training
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/delete-policy
  destination:
    name: training-cluster
    namespace: delete-foreground-lab
  syncPolicy: {}
```

Thay URL, project và cluster đăng ký theo môi trường thực tế. Để thử trường hợp khác, đổi cả tên Application và destination namespace theo bảng. Ba Application có thể dùng cùng path vì danh tính tài nguyên đích nằm trong ba namespace khác nhau. Không cho hai Application cùng khai báo các tài nguyên này trong một namespace.

### 7.3. Khởi tạo biến và đọc baseline

Các ví dụ dùng Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-target
ARGO_CONTEXT=training-argocd
APP_NAMESPACE=argocd

# Ví dụ đang quan sát foreground; đổi cả hai cho trường hợp khác
APP=delete-foreground-lab
TARGET_NAMESPACE=delete-foreground-lab

argocd version --argocd-context "$ARGO_CONTEXT"
argocd app get "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP" -o yaml
```

Xác nhận `CONTROL_CONTEXT` là cluster chứa Application, `TARGET_CONTEXT` là cluster đích và `ARGO_CONTEXT` là server Argo CD tương ứng. Kiểm tra owner references, finalizers, sync policy, repository, revision và destination của Application live.

Sync và chờ baseline:

```bash
argocd app diff "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$APP_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  rollout status deployment/deletion-demo --timeout=120s
```

Đọc diff để chắc rằng chỉ hai tài nguyên trực tiếp được quản lý. Nếu `app diff` báo có khác biệt, cần phân biệt exit code báo diff với lỗi đọc hoặc render. Chỉ tiếp tục khi Deployment hoạt động và ConfigMap có đúng finalizer giả lập.

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment/deletion-demo configmap/deletion-observer -o yaml

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment,replicaset,pod,configmap \
  -l training.example.com/lab=delete-policy \
  -o custom-columns=KIND:.kind,NAME:.metadata.name,UID:.metadata.uid,DELETING:.metadata.deletionTimestamp
```

Đọc `ownerReferences` của ReplicaSet và Pod để nối chuỗi với Deployment. Nhãn lab chỉ là cách thu hẹp truy vấn; UID và owner references giải thích quan hệ thực tế. Ghi lại thời điểm quan sát, UID Deployment và UID ConfigMap.

### 7.4. Foreground: quan sát điểm chờ

Chỉ dùng Application foreground của bảng:

```bash
argocd app delete "$APP" --cascade=true \
  --propagation-policy foreground \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Không thêm `--wait` ở bước này để có thể đọc tiến trình ngay sau khi yêu cầu được gửi. Nếu CLI vẫn đang chờ ở môi trường cụ thể, dùng một terminal khác cho các lệnh quan sát. Đọc tên Application trong lời nhắc trước khi xác nhận.

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP" -o yaml

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap deletion-observer -o yaml

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment,replicaset,pod \
  -l training.example.com/lab=delete-policy
```

ConfigMap `deletion-observer` sẽ chờ finalizer giả lập khi đã được yêu cầu xóa. Application có thể vẫn tồn tại trong tiến trình dọn. Deployment và các dependent có thể đã mất nhanh hoặc đang kết thúc; không yêu cầu một snapshot bắt buộc phải thấy mọi cấp đồng thời `Terminating`.

Điều cần giải thích là: có yêu cầu xóa, nhưng một tài nguyên managed vẫn chưa hoàn tất. Đừng ghi kết quả “xóa xong” chỉ vì lệnh CLI đã trả về.

### 7.5. Background: quan sát cùng điểm chờ

Bắt đầu từ baseline độc lập của Application `delete-background-lab`, đổi đúng `APP` và `TARGET_NAMESPACE`, rồi:

```bash
argocd app delete "$APP" --cascade=true \
  --propagation-policy background \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Đọc Application, ConfigMap, Deployment, ReplicaSet và Pod bằng các lệnh quan sát ở trên. Kiểm tra finalizer propagation của Application nếu đối tượng còn tồn tại. ConfigMap giả lập vẫn có thể giữ Application trong tiến trình dọn dù policy là background.

Đối với Deployment, owner có thể mất trong khi garbage collector còn xử lý dependent. Ở cluster lab nhanh, cả chuỗi có thể mất trước lần đọc đầu tiên; đó không phải lỗi của bài. Không tạo kết luận “foreground nhanh hơn/background nhanh hơn” từ một lần đo với hai đối tượng nhỏ.

Kết quả có giá trị là xác nhận background không bỏ qua finalizer trên tài nguyên managed, và tiêu chí dọn cuối cùng vẫn cần đọc ở cluster đích.

### 7.6. Gỡ đúng finalizer giả lập để hoàn tất hai nhánh cascade

Chỉ thực hiện cho đúng ConfigMap của trường hợp lab đã yêu cầu xóa. Trước hết xác nhận:

- Application, context và namespace đang đọc là của trường hợp đó.
- ConfigMap có `deletionTimestamp`.
- Finalizers của ConfigMap chỉ có `training.example.com/cleanup-required`.
- Đây là finalizer do bài học tạo, không có công việc dọn ngoài cluster đang bị bỏ qua.

Đọc lại:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap deletion-observer \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}{.metadata.finalizers}{"\n"}'
```

Gỡ đúng key bằng JSON Patch có điều kiện kiểm tra toàn bộ danh sách hiện tại:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  patch configmap deletion-observer --type=json \
  -p='[{"op":"test","path":"/metadata/finalizers","value":["training.example.com/cleanup-required"]},{"op":"remove","path":"/metadata/finalizers/0"}]'
```

Nếu phép `test` thất bại, dừng lại và đọc trạng thái mới; không đổi lệnh thành gán toàn bộ finalizers bằng rỗng. Nếu đối tượng đã mất thì xác minh đúng danh tính trước khi coi công việc hoàn tất. Việc gỡ key ở lab này hợp lệ vì ta đã hiểu và chủ động hoàn tất mục đích giả lập của nó. Không áp dụng công thức cho finalizer lưu trữ, cloud resource hoặc operator trong production.

Chờ có giới hạn rồi đọc tài nguyên còn lại:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  wait --for=delete application/"$APP" --timeout=120s

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment,replicaset,pod,configmap \
  -l training.example.com/lab=delete-policy
```

Kỳ vọng Application đã mất và không còn tài nguyên lab trong namespace của nhánh cascade. Nếu còn đối tượng, ghi lại kind/name/UID/deletionTimestamp/finalizers; điều tra trước khi lặp xóa hoặc thay policy.

### 7.7. Non-cascade: giữ baseline

Bắt đầu từ Application `delete-keep-lab` và namespace tương ứng đã sync baseline:

```bash
argocd app delete "$APP" --cascade=false --wait \
  --app-namespace "$APP_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Sau đó:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$APP_NAMESPACE" \
  get application "$APP"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get deployment,replicaset,pod,configmap \
  -l training.example.com/lab=delete-policy \
  -o custom-columns=KIND:.kind,NAME:.metadata.name,UID:.metadata.uid,DELETING:.metadata.deletionTimestamp
```

Kỳ vọng Application trả `NotFound`, Deployment và ConfigMap vẫn còn với UID baseline, không có `deletionTimestamp` do thao tác non-cascade. Pod có thể thay đổi vì các sự kiện Kubernetes độc lập; nếu xảy ra, đọc events và owner references để giải thích thay vì gán tất cả thay đổi cho Argo CD.

ConfigMap ở nhánh này còn finalizer giả lập nhưng chưa bị yêu cầu xóa. Khi kết thúc lab, đọc lại đúng ConfigMap và gỡ riêng key giả lập bằng phép patch có `test` ở trên. Application đã không còn nên nó không sync lại key từ Git.

Nếu muốn dọn tài nguyên đã giữ, xác nhận lại đúng namespace lab và xóa hai tài nguyên trực tiếp bằng danh tính cụ thể:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  delete deployment deletion-demo --cascade=foreground

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  delete configmap deletion-observer
```

Không xóa cả namespace như cách thay thế cho việc kiểm tra tài nguyên còn lại. Cập nhật manifest bootstrap theo quy trình repository để Application lab không bị ai đó tạo lại ngoài ý muốn.

### 7.8. Phiếu kết quả

| Dữ liệu ghi lại | Mục đích |
|---|---|
| Phiên bản server Argo CD và Kubernetes | Giải thích khác biệt triển khai |
| Application namespace/name, destination cluster/namespace | Chứng minh đúng phạm vi |
| Revision baseline và danh sách tài nguyên | Phân biệt thay đổi Git với thao tác xóa |
| Policy yêu cầu và finalizer Application quan sát được | Đối chiếu ý định với cơ chế thực tế |
| Thời điểm yêu cầu, UID, deletionTimestamp của đối tượng | Mô tả tiến trình thay vì đoán từ UI |
| Đối tượng còn khi ConfigMap giả lập chờ | Chứng minh finalizer vẫn có tác dụng |
| Inventory sau cùng hoặc inventory giữ lại | Kết luận theo đúng mục tiêu từng nhánh |

## 8. Bàn giao khi giữ workload

Một lần non-cascade delete có kết quả kỹ thuật đúng vẫn chưa đủ cho một lần bàn giao vận hành. Chuẩn bị tối thiểu:

1. **Xác định nguồn sinh Application.** Nếu ApplicationSet, Application cha hoặc bootstrap vẫn sinh nó, xử lý nguồn đó theo thiết kế để tránh tái tạo ngoài ý muốn.
2. **Ghi nhận inventory.** Lưu danh tính, UID, namespace, tracking method, cấu hình retention và tài nguyên liên quan ngoài cluster nếu có.
3. **Chốt nguồn cấu hình tiếp theo.** Đội nhận cần biết manifest hoặc công cụ nào trở thành nguồn mong muốn sau thời điểm bàn giao.
4. **Chỉ định một chủ thể ghi.** Tránh hai Application hoặc hai hệ thống cùng áp dụng cấu hình trái nhau lên cùng tài nguyên.
5. **Kiểm tra diff trước khi nhận quản lý.** Đặc biệt chú ý selector, immutable fields, dữ liệu và các tùy chọn replace/force có thể tái tạo đối tượng.
6. **Xác minh sau bàn giao.** Workload phục vụ đúng, đối soát mới hoạt động, và công cụ cũ không tái tạo hoặc dọn lại tài nguyên.

Không tự sửa tracking annotation để tuyên bố việc bàn giao đã xong. Cần thiết kế nhận quản lý phù hợp phiên bản và hệ thống đích, có bằng chứng về trạng thái mong muốn và các thay đổi dự kiến.

Với ApplicationSet, `spec.syncPolicy.preserveResourcesOnDeletion` là một cơ chế liên quan đến việc không thêm finalizer dọn tài nguyên vào Application sinh ra. Nó không tương đương thao tác bàn giao tất cả tài nguyên hiện có; vẫn cần kiểm tra owner references và finalizers thực tế. [Argo CD: Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

## 9. Điều tra khi tiến trình không như dự kiến

| Triệu chứng | Hướng đọc bằng chứng |
|---|---|
| Background mà Application vẫn `Terminating` | Managed object nào còn? Có finalizer, xác nhận xóa, lỗi quyền hoặc kết nối không? |
| Foreground chờ lâu | Owner/dependent nào đang chặn? `blockOwnerDeletion` và finalizer của đối tượng đó là gì? |
| Application mất nhưng Pod còn | Pod là dependent đang được dọn, hay thuộc controller khác? Đọc UID và owner references |
| Non-cascade nhưng workload mất | Có Namespace/owner/controller khác xóa? Có luồng automation khác không? Kiểm tra events và audit nếu có |
| Application xuất hiện lại | Đọc ApplicationSet, Application cha hoặc nguồn bootstrap đã biết; sửa đúng nguồn |
| CLI/API báo `Forbidden` | Kiểm tra quyền của chủ thể yêu cầu và credentials ở cluster đích |
| Muốn đổi policy sau khi đã gửi delete | Đọc trạng thái thực tế; không coi đổi metadata là thao tác đảo ngược các yêu cầu xóa đã gửi |

Finalizer là điều kiện để controller hoàn tất công việc trước khi Kubernetes xóa đối tượng. Sau khi `deletionTimestamp` đã được đặt, không thể đơn giản xóa timestamp để phục hồi đối tượng như trước. Nếu đối tượng đã mất, tạo lại sẽ là đối tượng mới, cần kiểm tra dữ liệu và tác động đi kèm. [Kubernetes: Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Một quy trình sự cố tốt phải nói rõ phần nào đã xóa và phần nào còn chờ. “Chuyển sang background để thoát kẹt” không phải một giả thuyết đầy đủ nếu chưa chỉ ra điều kiện nào đang chặn và vì sao propagation policy sẽ thay đổi điều kiện đó.

## 10. Tự kiểm tra quyết định

**1. Muốn dọn môi trường nhưng cần kiểm tra các tài nguyên trước khi kết thúc phiếu vận hành, có bắt buộc foreground mới kiểm tra được không?**

Không. Cả hai phương thức cascade đều cần kiểm tra inventory sau cùng. Foreground hữu ích cho cách chờ qua owner/dependent, còn background cần theo dõi phần dọn tiếp diễn; lựa chọn phụ thuộc quy trình và khả năng quan sát.

**2. Background có bỏ qua finalizer của một Custom Resource đang dọn cloud database không?**

Không. Cần hiểu controller và công việc dọn của tài nguyên đó. Thời điểm owner Kubernetes mất và trạng thái database ngoài cluster là các bằng chứng khác nhau.

**3. Sau non-cascade, một Pod chết được ReplicaSet tạo lại. Có thể kết luận Argo CD vẫn self-heal không?**

Không. Đó có thể là hoạt động bình thường của Kubernetes controller. Phải phân biệt duy trì replica với đối soát GitOps của Application.

**4. Có thể dùng `kubectl delete application --cascade=orphan` thay cho lựa chọn non-cascade của Argo CD mà không đọc finalizer không?**

Không. Kubernetes orphan propagation và finalizer dọn tài nguyên Argo CD nằm ở hai tầng khác nhau.

**5. Application đã `NotFound`, có đủ kết luận không còn tài nguyên tính phí ngoài cluster không?**

Không. Cần đối chiếu inventory và hệ thống cung cấp tài nguyên liên quan. Tên propagation policy không thay thế bằng chứng dọn thực tế.

Lựa chọn đúng bắt đầu từ trạng thái cuối cần đạt: dọn workload, dọn bất đồng bộ có theo dõi, hay giữ workload và bàn giao. Sau đó chọn cơ chế tương ứng, ghi rõ phạm vi và kiểm tra cả cluster quản lý lẫn cluster đích để kết luận.