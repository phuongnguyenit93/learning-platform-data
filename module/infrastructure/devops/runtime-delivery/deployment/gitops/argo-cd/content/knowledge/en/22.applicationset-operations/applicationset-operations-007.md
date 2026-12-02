# Phân nhóm RollingSync theo nhãn và giới hạn maxUpdate

RollingSync cho phép ApplicationSet điều phối việc sync theo từng nhóm Application. Bạn có thể triển khai nhóm dev trước, tiếp tục qua qa khi sức khỏe đạt yêu cầu, rồi mới mở phạm vi prod với số Application cập nhật đồng thời được giới hạn.

Thiết kế này cần hai quyết định rõ ràng: mỗi Application thuộc bước nào và một bước được phép cập nhật đồng thời bao nhiêu Application. Labels cùng matchExpressions giải quyết phần phân nhóm; maxUpdate giải quyết giới hạn trong từng nhóm. Chúng không tự giới hạn số Pod hay đánh giá chỉ số nghiệp vụ.

Bài học dùng một lab sáu Application, nhóm dev/qa/prod, workload Deployment có thời gian chờ sẵn sàng đủ để quan sát. Prod được đặt maxUpdate=0 ban đầu rồi mở qua thay đổi cấu hình đã review.

## 1. RollingSync điều phối giữa các Application

```mermaid
flowchart LR
    Desired[Thay đổi desired state] --> Dev[Nhóm dev]
    Dev -->|Application Healthy| QA[Nhóm qa với maxUpdate 1]
    QA -->|Cả nhóm Healthy| Prod[Nhóm prod với ngân sách riêng]
```

ApplicationSet controller quyết định Application nào được phát lệnh sync theo chiến lược. Application controller vẫn render, apply tài nguyên và đánh giá trạng thái Application. Việc rollout Pod bên trong một Deployment do controller Kubernetes tương ứng thực hiện.

Ba lớp điều khiển thường bị nhầm:

| Lớp | Ví dụ | Đơn vị được điều phối |
| --- | --- | --- |
| ApplicationSet RollingSync | dev → qa → prod | Application |
| Sync waves/hooks trong một Application | migration Job trước Deployment | Tài nguyên trong lần sync của Application |
| Deployment rolling update | maxSurge, maxUnavailable | Pod/ReplicaSet của Deployment |

maxUpdate=1 trên nhóm không có nghĩa chỉ một Pod được thay trên toàn hệ thống. Một Application có thể chứa nhiều Deployment, mỗi Deployment có nhiều replica hoặc surge Pod.

RollingSync sử dụng sức khỏe Application để tiến bước, không trực tiếp điều khiển tỷ lệ traffic hay thực hiện phân tích metrics kiểu canary. Muốn có smoke test hoặc kiểm tra nghiệp vụ, cần thiết kế hook/health gate và trách nhiệm vận hành phù hợp. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/).

## 2. Kiểm tra tính năng đã được bật

Tài liệu stable đánh dấu Progressive Syncs ở Beta từ Argo CD 3.3. Tính năng vẫn cần bật tường minh. Một lựa chọn cấu hình là bổ sung key này qua nguồn quản trị cài đặt Argo CD:

```yaml
data:
  applicationsetcontroller.enable.progressive.syncs: "true"
```

Đây là phần data của argocd-cmd-params-cm, không phải manifest đầy đủ để ghi đè ConfigMap hiện có. Các lựa chọn khác là cờ `--enable-progressive-syncs` hoặc biến môi trường tương ứng trên ApplicationSet controller. [Enabling Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/#enabling-progressive-syncs).

Quản trị viên cập nhật qua Helm/Kustomize hoặc cơ chế đang quản lý installation, triển khai controller theo quy trình đó và xác minh cấu hình hiệu lực. Việc thấy key trong một file local chưa chứng minh Pod controller đã dùng nó.

Trong lab, cần controller/CRD hỗ trợ strategy RollingSync, CLI tương thích server và tính năng đã bật. Nếu installation dùng chung chưa cho phép, chuẩn bị môi trường lab thích hợp; không sửa cấu hình toàn controller của production để thử một set.

## 3. Phân nhóm bằng labels của Application được sinh

Ví dụ template:

```yaml
template:
  metadata:
    labels:
      delivery.example.com/environment: '{{ .environment }}'
      delivery.example.com/cohort: '{{ .cohort }}'
```

Labels phải nằm trên Application được sinh, tức template.metadata.labels. Label đặt trên metadata của ApplicationSet không tự xuất hiện ở Application con. Label trên Deployment hoặc Pod cũng không thay thế label của Application trong việc phân nhóm RollingSync.

Một bước:

```yaml
- matchExpressions:
    - key: delivery.example.com/environment
      operator: In
      values: [qa]
  maxUpdate: 1
```

Nó chọn các Application có environment=qa. Nhiều expression trong một bước phải cùng đạt. Ví dụ thêm cohort In [standard] sẽ thu hẹp thành các Application qa thuộc cohort standard.

Thiết kế nhóm nên đáp ứng:

- Mỗi Application dự kiến tham gia rollout khớp đúng một bước.
- Tên label/key và giá trị có quy ước ổn định, không phụ thuộc commit hoặc trạng thái tạm.
- Nhóm không chồng lấn và có inventory số lượng trước triển khai.
- Application không khớp bước nào được phát hiện rõ, có quyết định vận hành riêng.

Application không thuộc bước nào không được RollingSync tự sync theo các bước đó. Không dùng việc thiếu label làm một cơ chế phê duyệt âm thầm; phải ghi rõ nó bị loại và ai sẽ xử lý.

Không mặc định mọi operator/semantics của generator post-selector đều áp dụng như nhau cho RollingSync steps. Tài liệu RollingSync mô tả In/NotIn và quy tắc kết hợp riêng; lab dùng In với các giá trị môi trường tách biệt để dễ chứng minh. [RollingSync strategy](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/#rollingsync).

## 4. Tính maxUpdate theo kích thước nhóm

maxUpdate có thể là số nguyên hoặc chuỗi phần trăm. Nếu không khai báo, mặc định là 100% trong nhóm. Đây là số Application được phép cập nhật đồng thời trong nhóm đang xử lý, không phải giới hạn tổng Application của set.

Với phần trăm dương, kết quả được làm tròn xuống nhưng tối thiểu một Application. [ApplicationSet strategy specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/).

| Số Application trong nhóm | maxUpdate | Giới hạn tính được |
| --- | --- | --- |
| 3 | 1 | 1 Application |
| 3 | "10%" | 1 Application |
| 7 | "30%" | 2 Application |
| 10 | "20%" | 2 Application |
| 2 | "100%" | 2 Application |
| 2 | 0 | Không tự bắt đầu sync Application của nhóm |

Viết phần trăm thành chuỗi có quote để thể hiện rõ kiểu. Với nhóm nhỏ, 10% vẫn có thể triển khai một phần đáng kể của nhóm; ba Application thì một Application đã chiếm khoảng một phần ba. Nếu cần ngân sách tuyệt đối dễ dự đoán, dùng số nguyên.

maxUpdate không phải một con số chung cho mọi nhóm, mọi set và mọi lệnh sync ngoài controller. Nhiều ApplicationSet cùng rollout có thể tạo tổng tải lớn dù mỗi set đều dùng giá trị nhỏ. Cần đánh giá thêm giới hạn controller, cluster và workload.

Thứ tự Application trong cùng nhóm không nên được dùng như hợp đồng nghiệp vụ. Nếu bắt buộc A trước B, tách thành bước/nhóm có ý nghĩa rõ ràng thay vì dựa tên hoặc thứ tự List generator.

## 5. maxUpdate=0 là gate điều phối, không phải phân quyền

Đặt zero làm controller không tự sync nhóm đó. Nó không tạo một yêu cầu approval ở Git host, không thu hồi quyền sync và không ngăn người có quyền thực hiện manual sync qua CLI/UI.

Một quy trình mở gate có thể chọn một trong hai hướng:

1. Sau khi review bằng chứng nhóm trước, thay maxUpdate từ 0 sang một ngân sách dương qua nguồn Git quản trị set.
2. Giữ 0 nhưng sync thủ công từng Application theo runbook được duyệt.

Hai hướng cần quyền, bằng chứng và người chịu trách nhiệm rõ ràng. Lab dùng hướng thứ nhất để tiếp tục quan sát controller điều phối nhóm prod.

RollingSync buộc auto-sync của các Application được sinh về trạng thái tắt và tạo sync operation theo cơ chế điều phối. Vì vậy, không khai báo automated trong template rồi mong nó đồng thời tuân theo một luồng auto-sync khác. Việc không có automated trong Application không có nghĩa RollingSync sẽ đứng yên; chính chiến lược có thể phát lệnh sync.

Sync windows và quyền thao tác vẫn có tác động. Khi nhóm đã đủ điều kiện nhưng chưa sync, xem window/operation/conditions thay vì tăng maxUpdate ngay.

## 6. Lab sáu Application với ba nhóm

### 6.1. Kết quả cần quan sát

| Nhóm | Application | maxUpdate ban đầu | Mục tiêu |
| --- | --- | --- | --- |
| dev | rs-dev | "100%" | Kiểm tra một đích trước |
| qa | rs-qa-a, rs-qa-b, rs-qa-c | 1 | Quan sát từng Application tiến tới Healthy |
| prod | rs-prod-a, rs-prod-b | 0 | Giữ gate cho tới khi được mở |

Các tên prod chỉ là mô phỏng trong cluster lab, không phải production thật. Mỗi Application có namespace riêng để không tranh workload cùng tên.

Cần Git, kubectl, jq và CLI argocd tương thích server. Các lệnh shell dùng Bash; PowerShell cần đổi cú pháp biến, quote và nối dòng. Đây là hướng dẫn thực hành, không phải lệnh đã chạy trên cluster của bạn.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
set -o pipefail
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Xác minh management cluster và installation đúng, Progressive Syncs đã bật. Destination nội bộ https://kubernetes.default.svc là cluster của installation đó.

Kiểm tra sáu namespace/tên Application chưa được đối tượng khác sử dụng rồi chuẩn bị namespace:

```bash
for ns in rs-dev rs-qa-a rs-qa-b rs-qa-c rs-prod-a rs-prod-b; do
  kubectl --context "$KUBE_CONTEXT" create namespace "$ns" || exit 1
done
```

Nếu namespace đã tồn tại, kiểm tra riêng rồi quyết định dùng lượt lab khác; không bỏ qua lỗi hàng loạt và tiếp tục trên workload thật.

### 6.2. Workload có trạng thái Progressing để quan sát

Repository lab:

```text
bootstrap/
  rolling-project.yaml
  rolling-appset.yaml
workloads/
  rolling-lab/
    deployment.yaml
```

File `workloads/rolling-lab/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rolling-demo
  labels:
    training.example.com/lab: rolling-sync
spec:
  replicas: 1
  minReadySeconds: 30
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: rolling-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: rolling-demo
        training.example.com/lab: rolling-sync
      annotations:
        training.example.com/release: v1
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: 5m
              memory: 8Mi
            limits:
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: [ALL]
```

Đây là Deployment Linux phục vụ quan sát controller, không có Service, traffic hay ứng dụng nghiệp vụ. Image pause chỉ dùng để có container đơn giản; nếu môi trường dùng registry được duyệt riêng, thay image phù hợp trước khi commit. Lịch sử image được công bố trong [Kubernetes pause changelog](https://github.com/kubernetes/kubernetes/blob/master/build/pause/CHANGELOG.md).

minReadySeconds làm Deployment cần thời gian duy trì trạng thái sẵn sàng trước khi tính replica là available. Điều đó giúp quan sát giai đoạn Progressing; nó không phải bài kiểm tra nghiệp vụ. Đổi annotation trong Pod template từ v1 sang v2 sẽ tạo rollout Deployment dù image giữ nguyên. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Commit/review và đưa workload lên main của repository lab trước khi tạo set. Thay URL git.example.com bên dưới bằng repository thật, cấu hình credential Git qua cơ chế quản trị riêng.

### 6.3. Project giới hạn namespace và kind

File `bootstrap/rolling-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rolling-lab
  namespace: argocd
spec:
  description: RollingSync lab over six reviewed namespaces
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rs-dev
    - server: https://kubernetes.default.svc
      namespace: rs-qa-a
    - server: https://kubernetes.default.svc
      namespace: rs-qa-b
    - server: https://kubernetes.default.svc
      namespace: rs-qa-c
    - server: https://kubernetes.default.svc
      namespace: rs-prod-a
    - server: https://kubernetes.default.svc
      namespace: rs-prod-b
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
```

ReplicaSet và Pod là dependent do Deployment controller quản lý, không phải manifest trực tiếp của Application trong lab. Project không cho tạo namespace; các namespace đã được bootstrap riêng.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/rolling-project.yaml
```

### 6.4. ApplicationSet với labels và maxUpdate rõ ràng

File `bootstrap/rolling-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: rolling-lab
  namespace: argocd
  labels:
    training.example.com/lab: rolling-sync
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - instance: dev
            environment: dev
          - instance: qa-a
            environment: qa
          - instance: qa-b
            environment: qa
          - instance: qa-c
            environment: qa
          - instance: prod-a
            environment: prod
          - instance: prod-b
            environment: prod
  strategy:
    type: RollingSync
    rollingSync:
      steps:
        - matchExpressions:
            - key: delivery.example.com/environment
              operator: In
              values: [dev]
          maxUpdate: "100%"
        - matchExpressions:
            - key: delivery.example.com/environment
              operator: In
              values: [qa]
          maxUpdate: 1
        - matchExpressions:
            - key: delivery.example.com/environment
              operator: In
              values: [prod]
          maxUpdate: 0
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'rs-{{ .instance }}'
      labels:
        delivery.example.com/environment: '{{ .environment }}'
        governance.example.com/set-key: rolling-lab
        training.example.com/lab: rolling-sync
    spec:
      project: rolling-lab
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: workloads/rolling-lab
        directory:
          recurse: false
      destination:
        server: https://kubernetes.default.svc
        namespace: 'rs-{{ .instance }}'
      syncPolicy: {}
```

preserveResourcesOnDeletion chỉ phục vụ chính sách giữ workload khi gỡ Application; nó không điều phối sync hoặc thay thế maxUpdate. Không khai báo deletionOrder Reverse trong lab này: thứ tự xóa là cấu hình vòng đời riêng, không suy luận từ thứ tự rollout.

### 6.5. Preview số lượng, nhãn và phạm vi nhóm

```bash
argocd appset generate bootstrap/rolling-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Đầu ra phải có đúng sáu tên rs-dev, rs-qa-a, rs-qa-b, rs-qa-c, rs-prod-a, rs-prod-b. Kiểm tra mỗi Application có đúng label delivery.example.com/environment, project rolling-lab, destination cùng tên Application và source workload đã chuẩn bị.

Phân nhóm mong đợi là 1/3/2; không có đối tượng thiếu label hoặc thuộc nhiều bước. Preview sinh Application giúp kiểm tra dữ liệu/template, không chứng minh controller đang bật Progressive Syncs hoặc các Deployment sẽ Healthy.

Có thể kiểm tra danh sách tên bằng dry-run hiện hành:

```bash
if ! argocd appset create bootstrap/rolling-appset.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > rolling-preview.json; then
  printf '%s\n' 'STOP: preview failed'
  exit 1
fi

if ! jq -e '
  (.status.resources | type == "array") and
  (([.status.resources[].name] | sort) ==
   (["rs-dev", "rs-qa-a", "rs-qa-b", "rs-qa-c",
     "rs-prod-a", "rs-prod-b"] | sort))
' rolling-preview.json; then
  printf '%s\n' 'STOP: unexpected generated Application set'
  exit 1
fi
```

Nếu phiên bản cho output khác, đối chiếu schema và command reference trước khi sửa bước kiểm tra. Không đổi output lỗi thành mảng rỗng rồi tiếp tục. Không apply các Application preview bằng tay song song với ApplicationSet. [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

### 6.6. Tạo set và để RollingSync điều phối

Sau review, apply manifest qua đường quản trị của lab:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/rolling-appset.yaml
```

Không gọi sync thủ công cho cả sáu Application để “khởi động”. RollingSync đã có thể phát lệnh sync dù template không khai báo automated. Một lần sync hàng loạt sẽ làm bài quan sát thứ tự mất ý nghĩa.

Xem trạng thái set:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset rolling-lab -o json \
  | jq '{strategy: .spec.strategy,
         conditions: .status.conditions,
         applications: .status.applicationStatus}'
```

Xem labels và trạng thái Application:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=rolling-lab \
  -L delivery.example.com/environment \
  -o custom-columns='NAME:.metadata.name,ENV:.metadata.labels.delivery\.example\.com/environment,SYNC:.status.sync.status,HEALTH:.status.health.status,OP:.status.operationState.phase'
```

Có thể dùng watch cùng giao diện Argo CD để ghi các lần chuyển trạng thái. Khi cần xác định một rollout cụ thể, ghi timestamp, revision và operation result; một ảnh chụp cuối cùng không chứng minh thứ tự đã diễn ra.

Kết quả cần quan sát:

1. Dev được sync và Deployment tiến tới Healthy.
2. Qa bắt đầu sau điều kiện của bước dev; trong nhóm qa, RollingSync không vượt ngân sách một Application đang cập nhật đồng thời.
3. Khi qa hoàn tất, prod vẫn chưa được controller bắt đầu sync vì maxUpdate=0.

Application prod có thể đã tồn tại ở tầng khai báo; điều cần chứng minh là workload prod chưa được triển khai bởi RollingSync trước khi mở gate. Đừng lấy việc có Application object làm bằng chứng gate thất bại.

Xem Deployment dev và một namespace qa:

```bash
kubectl --context "$KUBE_CONTEXT" -n rs-dev get deployment rolling-demo -o yaml
kubectl --context "$KUBE_CONTEXT" -n rs-qa-a get deployment rolling-demo -o yaml
```

minReadySeconds giúp tạo khoảng quan sát; thời gian thực tế còn phụ thuộc image pull, lịch controller, cluster capacity và health assessment. Không dự đoán một thứ tự qa-a/qa-b/qa-c bắt buộc nếu chưa có quy ước riêng đảm bảo điều đó.

## 7. Xác nhận dev/qa trước khi mở prod

Dùng wait để thu bằng chứng, không phát thêm operation sync:

```bash
argocd app wait rs-dev --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait rs-qa-a --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait rs-qa-b --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait rs-qa-c --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
```

Nếu wait timeout, xem trạng thái thực tế thay vì coi timeout là cho phép tiến tiếp. Cần kiểm tra revision và operation thành công, không chỉ một trạng thái Healthy có thể thuộc phiên bản cũ.

```bash
argocd app get rs-qa-a -o json --argocd-context "$ARGO_CONTEXT" \
  | jq '{name: .metadata.name,
         desired: .spec.source.targetRevision,
         comparedRevision: .status.sync.revision,
         sync: .status.sync.status,
         health: .status.health.status,
         operationPhase: .status.operationState.phase,
         syncedRevision: .status.operationState.syncResult.revision}'
```

Vì lab theo main, đối chiếu commit thực tế đã sync với commit workload được duyệt. Giữ main ổn định trong lượt quan sát, không merge nhiều phiên bản liên tiếp rồi suy luận mọi Application đã chạy cùng một revision.

Với các hệ thống cần promotion chặt chẽ, pin commit hoặc artifact đã được duyệt và dùng quy trình cập nhật revision rõ ràng. Một tên branch giống nhau ở sáu Application không tạo snapshot nguyên tử trên cả fleet.

Bằng chứng trước mở gate nên gồm:

```text
ApplicationSet và revision manifest quản trị: ...
Nhóm dev/qa đã kiểm tra: ...
Revision workload đã sync: ...
Operation thành công và health hiện tại: ...
Kết quả smoke test hoặc kiểm tra nghiệp vụ, nếu có: ...
Nhóm prod chưa được RollingSync phát sync mới: ...
Người cho phép mở gate và maxUpdate mới: ...
```

Trong lab, Deployment pause không cung cấp smoke test nghiệp vụ; kết luận chỉ giới hạn ở điều phối và health Kubernetes/Argo CD của tài nguyên mẫu.

## 8. Mở prod từ zero sang phần trăm

Tạo thay đổi cấu hình chỉ đổi bước prod:

```yaml
- matchExpressions:
    - key: delivery.example.com/environment
      operator: In
      values: [prod]
  maxUpdate: "50%"
```

Nhóm có hai Application nên ngân sách tính được là một. Preview lại để bảo đảm labels, tên và destination không thay đổi; review rồi cập nhật qua nguồn quản trị set:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/rolling-appset.yaml
```

Nếu ApplicationSet do một Application quản trị triển khai, thực hiện thay đổi và sync qua Application đó; không thêm đường apply trực tiếp ngoài quy trình của môi trường.

Quan sát RollingSync phát sync cho prod theo ngân sách, đợi từng Application Healthy và hoàn tất cả nhóm:

```bash
argocd app wait rs-prod-a --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait rs-prod-b --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
```

Không cần gọi `argocd app sync rs-prod-a rs-prod-b` cho bước này. Các lệnh wait không thay đổi desired state; chúng chỉ chờ các điều kiện đã yêu cầu.

Kiểm tra sáu Application cuối lượt:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=rolling-lab -o json \
  | jq '[.items[] | {name: .metadata.name,
       environment: .metadata.labels["delivery.example.com/environment"],
       sync: .status.sync.status, health: .status.health.status,
       revision: .status.sync.revision,
       operation: .status.operationState.phase}]'
```

Mỗi Application cần Synced/Healthy ở revision mục tiêu và operation phù hợp; xem từng Deployment để đối chiếu template annotation release=v1. Nhóm prod mở bằng thay đổi policy đã review, không phải tự được duyệt vì nhóm trước Healthy.

## 9. Lượt cập nhật v2 để quan sát lại giới hạn

Khi cả sáu Application đã hoàn tất v1, đưa maxUpdate của prod về 0 bằng thay đổi được review. Chờ cấu hình live cập nhật và bảo đảm không còn operation prod đang chạy trước khi bắt đầu lượt mới.

Đổi annotation trong Pod template của workload từ v1 sang v2:

```yaml
template:
  metadata:
    annotations:
      training.example.com/release: v2
```

Commit/review và merge workload. RollingSync có thể phản ứng với thay đổi source ngoài manifest ApplicationSet vì nó theo dõi trạng thái OutOfSync của Application. Chờ refresh/reconcile theo môi trường và theo dõi set/Application status.

Dev tiến qua rollout v2, tiếp đến qa với maxUpdate=1; prod vẫn chờ gate. Khi kiểm tra Deployment ở prod, Pod template vẫn phải là release=v1 cho tới khi bạn cho phép sync v2. Sau khi xác nhận dev/qa và revision đúng, mở prod về 50% như lượt đầu.

Sự khác biệt cần ghi lại:

| Tầng | Điều thay đổi trong lượt v2 |
| --- | --- |
| Workload Git | Pod template annotation v1 → v2 |
| Identity Application | Giữ nguyên |
| Desired revision được so sánh | Tiến tới commit workload mới |
| Controller phát sync | Theo bước và ngân sách RollingSync |
| Deployment/ReplicaSet | Kubernetes thực hiện rollout Pod |

maxUpdate=1 giới hạn Application được điều phối đồng thời. Trong một Application đang rollout, Deployment lab có maxSurge=1 nên có thể tạm thời tồn tại Pod cũ và Pod mới. Tổng Pod không phải thước đo trực tiếp của maxUpdate.

## 10. Thiết kế labels để nhóm không sai hoặc chồng lấn

Label môi trường nên đến từ dữ liệu generator được review rồi được đưa vào template.metadata.labels. Nếu dựa vào label trên cluster hoặc dữ liệu SCM, phải biết ai có quyền sửa nguồn đó.

Một thay đổi label qa → prod trong lúc rollout có thể đổi vị trí Application trong kế hoạch. Không coi relabel là thay đổi hiển thị đơn thuần. Review cùng inventory, ngân sách và revision đang triển khai.

Các trường hợp phải phát hiện trước apply:

| Sai lệch | Hậu quả có thể xảy ra |
| --- | --- |
| Template không tạo label environment | Application không khớp bước nào |
| Label đặt trên ApplicationSet thay vì Application | Nhóm thực tế không như dự kiến |
| Giá trị prod viết thành production | Lệch vocabulary, không thuộc bước prod |
| Bước đầu In [dev,qa], bước sau In [qa] | Qa nằm trong vùng chồng lấn, kế hoạch mơ hồ |
| Thêm matchExpressions khác nhưng thiếu label tương ứng | Nhóm co lại hoặc không chọn được app |
| Generator thêm nhiều app vào prod | Phần trăm tính trên nhóm mới, ngân sách tuyệt đối thay đổi |

Thay vì phụ thuộc vào cách một phiên bản xử lý overlap, thiết kế nhóm tách biệt và kiểm tra mỗi Application khớp đúng một bước. Nếu dùng In/NotIn phức tạp, lập bảng quyết định các giá trị/missing label theo tài liệu RollingSync của đúng phiên bản; không sao chép bộ lọc từ post-selector mà bỏ bước preview.

Trong CI/review, lưu danh sách tên và labels theo nhóm, phát hiện nhóm rỗng ngoài kế hoạch và Application không thuộc nhóm. Kiểm tra cả destination: label prod nhưng trỏ cluster dev vẫn là cấu hình sai dù selector khớp.

## 11. Health gate cần phản ánh đúng điều bạn muốn chờ

Healthy là tín hiệu được Argo CD tổng hợp từ các health check được áp dụng. Một Deployment available có thể chưa đáp ứng kiểm thử chức năng, dữ liệu hay SLO mà tổ chức cần.

RollingSync chỉ biết những tín hiệu Application cung cấp. Nếu cần đợi migration, smoke test hoặc kiểm tra phụ thuộc, thiết kế resource hooks/health assessment thích hợp và thử cả đường thất bại. Không gán Healthy trong custom health script chỉ để tiếp tục nhóm sau.

Đồng thời, Synced và Healthy khác nhau. Application có thể Synced nhưng Deployment đang Progressing/Degraded; hoặc workload cũ Healthy trong khi Application OutOfSync với revision mới. Bằng chứng promotion cần đủ revision, sync operation và health hiện tại.

Khi workload không có health check phản ánh rollout, các bước có thể trôi qua rất nhanh hoặc bị kẹt do trạng thái không như thiết kế. Lab dùng Deployment có thời gian minReadySeconds thay vì ConfigMap đơn lẻ để tạo tín hiệu quan sát được. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Không xem maxUpdate như một hệ thống auto-rollback. Nếu qa thất bại, xác định lỗi và quyết định sửa/revert desired state theo quy trình của bạn. Cần đánh giá dữ liệu và tương thích phiên bản; việc nhóm sau chưa được triển khai không tự đảo những thay đổi đã xảy ra ở nhóm trước.

## 12. Chẩn đoán nhóm đứng yên hoặc cập nhật ngoài dự kiến

| Hiện tượng | Điều kiểm tra trước |
| --- | --- |
| Không có progressive status/không thấy thứ tự | Feature flag hiệu lực, version controller/CRD, strategy live |
| Nhóm prod không sync | maxUpdate đang bằng 0; nhóm trước chưa đạt; sync window; operation error |
| Qa chạy nhiều app cùng lúc | Giá trị maxUpdate live, membership nhóm, manual sync/automation khác |
| Application không bao giờ được chọn | Labels trên Application và expression của từng bước |
| App Synced nhưng bước chưa tiến | Health, operation state, revision và trạng thái rollout của set |
| Template có automated nhưng live bị tắt | RollingSync cưỡng chế tắt auto-sync của Application được sinh |
| Gate zero vẫn có app được sync | Người/công cụ gọi manual sync hoặc operation đã được phát trước khi đóng gate |
| Giới hạn đúng nhưng cluster vẫn quá tải | Nhiều set, số tài nguyên/replica mỗi app và surge Pod |

Lệnh xem metadata và operation của một Application:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get application rs-qa-a -o json \
  | jq '{labels: .metadata.labels,
         syncPolicy: .spec.syncPolicy,
         requestedOperation: .operation,
         health: .status.health,
         sync: .status.sync,
         operationState: .status.operationState}'
```

requestedOperation là yêu cầu trên Application, còn operationState là trạng thái thực hiện. Kết hợp với status của set, events và log controller theo runbook; đừng chỉ nhìn một trường Healthy để kết luận toàn bộ nhóm đã cập nhật.

Đóng maxUpdate về 0 chỉ ngăn controller bắt đầu các lượt sync tiếp theo của nhóm theo chiến lược. Nó không hủy operation đã được phát, không thu hồi quyền sync và không hoàn tác tài nguyên đã apply. Nếu cần can thiệp một operation đang chạy, dùng quy trình xử lý sự cố cho đúng phiên bản rồi xác minh trạng thái thực tế.

Không đổi RollingSync sang AllAtOnce như một thao tác “refresh” vô hại: bạn đang thay chiến lược điều phối. Tương tự, tăng maxUpdate từ 1 lên 100% trong lúc lỗi là mở rộng phạm vi ảnh hưởng, cần quyết định và bằng chứng tương ứng.

## 13. Dọn lab không dựa vào maxUpdate

maxUpdate và thứ tự nhóm không định nghĩa toàn bộ chính sách xóa. Trước dọn, xác nhận không còn operation ngoài kế hoạch đang chạy, ghi inventory sáu Application và workload, gỡ set khỏi nguồn quản trị để không tái tạo.

Lab không khai báo Reverse deletion. Để xử lý từng Application tường minh, xóa set bằng orphan:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset rolling-lab --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=rolling-lab -o yaml
```

Chờ orphan hoàn tất và kiểm tra ownerReferences/finalizers. Sau khi xác nhận đúng sáu Application lab, chủ đích dọn workload bằng cascade từng tên:

```bash
for app in rs-dev rs-qa-a rs-qa-b rs-qa-c rs-prod-a rs-prod-b; do
  argocd app delete "$app" --cascade=true --argocd-context "$ARGO_CONTEXT" || exit 1
done
```

CLI cascade có thể thêm deletion finalizer dù set ban đầu bật preserveResourcesOnDeletion. Đây là yêu cầu dọn Deployment lab tường minh; không dùng tùy chọn này nếu muốn giữ workload. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Kiểm tra Deployment rolling-demo, ReplicaSet và Pod tương ứng không còn ở từng namespace đã sử dụng. Chỉ gỡ namespace/project sau khi chắc chắn không có phụ thuộc khác. Không thay feature flag toàn installation khi dọn một set nếu nhóm khác vẫn dùng Progressive Syncs.

## 14. Tự kiểm tra hiểu biết

**1. RollingSync nhìn labels trên đối tượng nào để chia nhóm?**

Application được sinh. Labels trên ApplicationSet hoặc Pod không tự thay thế metadata của Application.

**2. Nhóm ba Application với maxUpdate="10%" có đứng yên vì làm tròn về zero không?**

Không. Phần trăm dương có mức tối thiểu một Application.

**3. maxUpdate=0 có ngăn người có quyền bấm Sync không?**

Không. Nó là gate của cơ chế điều phối, không phải RBAC hay hệ thống approval.

**4. Template không bật automated có nghĩa workload sẽ không được RollingSync sync phải không?**

Không. RollingSync có thể tự tạo operation theo chiến lược, đồng thời buộc auto-sync Application về trạng thái tắt.

**5. maxUpdate=1 có nghĩa toàn cluster chỉ tạo một Pod mới không?**

Không. Đơn vị giới hạn là Application; mỗi Application có thể chứa nhiều workload và các workload có chính sách rolling update riêng.

**6. Healthy của phiên bản cũ có đủ cho promotion phiên bản mới không?**

Không. Cần đối chiếu desired/synced revision, operation và health của trạng thái hiện tại.

**7. Đưa maxUpdate về zero có hủy rollout đang chạy không?**

Không. Cần kiểm tra operation đã phát và xử lý theo runbook nếu muốn can thiệp; zero không phải rollback.

RollingSync dễ kiểm soát khi labels có quy ước rõ, nhóm không chồng lấn, maxUpdate được tính trên inventory thực tế và mỗi lần mở gate có bằng chứng revision/health. Giới hạn Application giúp thu hẹp phạm vi cập nhật đồng thời, còn độ an toàn của rollout phụ thuộc cả health check, quyền sync và thiết kế workload.