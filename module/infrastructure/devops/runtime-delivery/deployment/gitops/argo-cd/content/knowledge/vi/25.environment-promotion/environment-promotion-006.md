# Phối hợp Argo Rollouts cho canary hoặc blue-green khi có yêu cầu

Argo CD đưa cấu hình đã được chấp nhận trong Git tới Kubernetes. Khi cần kiểm soát cách phiên bản mới nhận traffic, dừng để quan sát hoặc tự đánh giá trước khi tiếp tục, có thể phối hợp Argo Rollouts. Hai công cụ đảm nhiệm hai vòng đối soát khác nhau: Argo CD quản lý desired manifest, còn Rollouts thực hiện chiến lược phát hành của workload.

Không phải mọi dịch vụ đều cần thêm controller và chiến lược progressive delivery. Bài này giúp xác định khi nào đáng dùng, thực hành canary có điểm dừng qua Argo CD, rồi đối chiếu với blue-green và các yêu cầu traffic/analysis khi triển khai thực tế.

## 1. Chọn chiến lược từ yêu cầu cụ thể

| Nhu cầu | Cách tiếp cận có thể phù hợp | Điều kiện cần xét |
| --- | --- | --- |
| Thay Pod dần, không cần gate/traffic shaping đặc biệt | Deployment RollingUpdate | Readiness, capacity và tiêu chí rollout cơ bản |
| Đưa phiên bản mới tới một phần traffic rồi tăng dần | Rollouts canary | Đo lường theo phiên bản, khả năng dừng/abort, router nếu cần tỷ lệ traffic chính xác |
| Chuẩn bị stack mới qua đường preview rồi chuyển Service active | Rollouts blue-green | Capacity đồng thời, kiểm tra preview, hành vi chuyển route và dữ liệu tương thích |
| Chỉ chuyển artifact từ staging sang production | PR/GitOps promotion | Không mặc nhiên cần canary hoặc blue-green |

Thêm Rollouts khi có yêu cầu có thể kiểm chứng: ai quyết định tiếp tục, quan sát chỉ số nào, bao lâu đủ mẫu và làm gì khi tín hiệu không đạt. Một chuỗi pause không có tiêu chí quyết định chỉ kéo dài deployment mà chưa tạo thêm bằng chứng.

Canary và blue-green cũng không tự giải quyết migration dữ liệu không tương thích, side effect của message consumer hoặc quan hệ giữa nhiều dịch vụ. Cần thiết kế tương thích trước/sau phiên bản và cách phục hồi riêng.

## 2. Phân công Argo CD, Rollouts và hạ tầng traffic

| Thành phần | Trách nhiệm chính | Không tự thay thế |
| --- | --- | --- |
| Git/PR | Nguồn manifest, lựa chọn image/strategy và lịch sử phê duyệt | Kết quả runtime |
| Argo CD | Render và sync manifest như Rollout, Service, AnalysisTemplate khi được cấp quyền | Thuật toán canary/blue-green |
| Rollouts controller | Theo dõi Rollout, quản lý ReplicaSet/Pod, bước phát hành, Service/router liên quan | Review/ghi thay đổi Git |
| Traffic provider | Thực thi route/weight theo tích hợp | Chất lượng của phiên bản ứng dụng |
| Metric provider/analysis | Cung cấp và đánh giá tín hiệu theo cấu hình | Chính sách tốt nếu query/threshold sai |
| Người/automation vận hành | Quyết định promote/abort theo quyền và quy trình | Desired state bền vững trong Git |

Rollouts là controller độc lập, có thể dùng cùng Argo CD nhưng không tự được cài vì Argo CD đã có mặt. Mỗi cluster dùng workload Rollout cần CRD và controller phù hợp trong cluster đó. Xem [Argo Rollouts FAQ](https://argo-rollouts.readthedocs.io/en/stable/FAQ/).

```mermaid
flowchart LR
    G[Git: image và strategy] --> A[Argo CD]
    A --> R[Rollout resource]
    R --> C[Rollouts controller]
    C --> S[Stable và canary hoặc preview ReplicaSet]
    C --> T[Service hoặc traffic router]
    M[Metric provider] --> N[AnalysisRun]
    N --> C
    O[Promote hoặc abort được phép] --> C
```

Một lần `argocd app sync` áp dụng cấu hình Rollout. Nó không đồng nghĩa bước canary đã hoàn tất, cũng không thay cho một lệnh promote ở điểm dừng của Rollouts.

## 3. Canary và blue-green khác nhau thế nào?

### 3.1. Canary

Canary đưa phiên bản mới vào theo các bước. Một thiết kế có thể là 25%, dừng quan sát, 50%, dừng quan sát, rồi hoàn tất. `pause: {}` chờ tiếp tục thủ công; pause có duration sẽ chờ khoảng thời gian cấu hình rồi tiếp tục nếu các điều kiện khác cho phép.

Không có traffic router, Rollouts dùng số replica stable/canary để xấp xỉ trọng số. Với ít replica, tỷ lệ biểu diễn bị làm tròn; tỷ lệ Pod cũng không bảo đảm tỷ lệ request đo được. Kết nối dài, session affinity và phân phối traffic có thể làm kết quả khác. Xem [Canary](https://argo-rollouts.readthedocs.io/en/stable/features/canary/).

Nếu yêu cầu “1% request tới phiên bản mới”, cần chọn và kiểm thử traffic routing được hỗ trợ thay vì chỉ đặt `setWeight: 1` với bốn Pod. Replica capacity và traffic weight cần được thiết kế cùng nhau.

### 3.2. Blue-green

Blue-green giữ phiên bản đang phục vụ qua active Service và cho phép truy cập phiên bản mới qua preview Service. Khi được promote, controller chuyển active Service tới phiên bản mới. Có thể giữ ReplicaSet cũ một khoảng thời gian trước khi scale down.

Preview giúp kiểm tra trước khi chuyển active, nhưng không mô phỏng hoàn toàn traffic production. Chuyển selector/route có thời gian lan truyền, và đặc tính ingress/load balancer cụ thể cần được kiểm chứng. Xem [BlueGreen](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/).

Tên blue/green không phải hai môi trường GitOps như staging/production. Chúng là hai phiên bản trong chiến lược phát hành tại một môi trường đích.

## 4. Đọc trạng thái ở cả hai công cụ

| Trạng thái ví dụ | Ý nghĩa cần hiểu |
| --- | --- |
| Argo CD OutOfSync | Manifest live chưa khớp desired state được so sánh |
| Argo CD Synced, Rollout Paused | Spec đã được áp dụng, rollout đang chờ gate có chủ ý |
| Rollout Progressing | Controller còn đang thay đổi hoặc chờ tài nguyên/điều kiện |
| Rollout Healthy | Rollout đạt tiêu chí health mà controller/health check đánh giá |
| Rollout Degraded sau abort | Bản mong muốn chưa được chấp nhận, dù stable có thể đang phục vụ tốt |

Argo CD có health customization cho Rollout và có thể hiển thị trạng thái paused là `Suspended`. Kiểm tra hành vi của phiên bản/cấu hình đang cài; không đổi health check thành luôn Healthy để một pipeline đi qua pause. Có thể tham khảo [health check Rollout trong Argo CD](https://github.com/argoproj/argo-cd/blob/master/resource_customizations/argoproj.io/Rollout/health.lua).

Một lệnh chờ `--health` có thể chờ mãi hoặc timeout khi rollout đang pause đúng kế hoạch. Ở gate, hãy kiểm tra pause reason, revision và tín hiệu cần quan sát; sau promote mới chờ health hoàn tất.

## 5. Lab canary cơ bản qua Git và Argo CD

### 5.1. Điều kiện

Lab không dùng ingress/service mesh và không chứng minh tỷ lệ request chính xác. Nó quan sát các bước của Rollout bằng replica, pause và promote/abort trong một namespace thử nghiệm.

Cần chuẩn bị:

- Argo CD đang hoạt động và đọc được config repository.
- CRD/controller Argo Rollouts đã được nhóm nền tảng cài ở cluster lab với phiên bản tương thích.
- Kubectl plugin `argo rollouts` tương thích đã có trên máy vận hành.
- Cluster pull được image demo, đủ capacity cho bốn replica cùng phần surge trong cập nhật.
- Quyền được phép xem, promote và abort Rollout trong namespace lab.

Nếu chưa có Rollouts, chuẩn bị theo [Installation](https://argo-rollouts.readthedocs.io/en/stable/installation/) bằng release đã được chọn/ghim và quy trình nền tảng. Không đặt CRD/controller cluster-wide vào Application workload chỉ để lab tự có đủ quyền.

Các giá trị minh họa:

| Thành phần | Giá trị |
| --- | --- |
| Config repository | `https://git.example.com/platform/rollout-gitops-demo.git` |
| Kubernetes context | `gitops-lab` |
| Namespace Argo CD | `argocd` |
| Argo CD CLI context | `lab-control` |
| Namespace workload | `rollout-gitops-lab` |
| Application/project | `rollout-gitops-lab` |
| Rollout/Service | `canary-demo` |

Thay URL/context bằng giá trị thật, dùng namespace riêng chưa thuộc ứng dụng khác. `https://kubernetes.default.svc` trong Application chọn cluster chứa Argo CD của lab.

Kiểm tra các thành phần đã cài:

```powershell
kubectl --context gitops-lab get crd rollouts.argoproj.io
kubectl --context gitops-lab -n argo-rollouts get deployment argo-rollouts
kubectl argo rollouts version --context gitops-lab
```

Tên namespace/deployment controller có thể khác nếu nền tảng cài tùy biến; dùng tên thực tế đã được cung cấp. Chỉ có CRD mà controller không hoạt động thì Rollout có thể tồn tại nhưng không tạo tiến triển phát hành.

### 5.2. Tổ chức nguồn lab

```text
rollout-gitops-demo/
├── apps/canary-demo/
│   ├── rollout.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

Application chỉ đọc `apps/canary-demo`, không đọc `control/` hoặc tài nguyên cài controller. Bài tạo Rollout mới, không đổi trực tiếp một Deployment đang chạy thành Rollout cùng selector.

Các image màu `argoproj/rollouts-demo:blue`, `:yellow`, `:red` là image demo được tài liệu dùng để quan sát. Với phát hành thực tế, chọn artifact đã kiểm thử và pin digest theo chính sách; không xem tag demo là bảo đảm bất biến hoặc chất lượng production.

### 5.3. Rollout có hai điểm dừng thủ công

`apps/canary-demo/rollout.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: canary-demo
  labels:
    learning.example.com/lab: rollout-gitops
spec:
  replicas: 4
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: canary-demo
  template:
    metadata:
      labels:
        app: canary-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: demo
          image: argoproj/rollouts-demo:blue
          imagePullPolicy: Always
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
  strategy:
    canary:
      maxSurge: 1
      maxUnavailable: 0
      steps:
        - setWeight: 25
        - pause: {}
        - setWeight: 50
        - pause: {}
        - setWeight: 100
```

`apps/canary-demo/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: canary-demo
spec:
  selector:
    app: canary-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

Service chọn các Pod sẵn sàng phù hợp selector của cả stable/canary. Không có `trafficRouting`, `stableService` hoặc `canaryService` riêng trong lab basic canary này. Các bước điều khiển việc thay replica; không có bộ định tuyến áp đúng 25% HTTP request.

Các bước canary được dùng khi cập nhật; lần tạo Rollout đầu tiên thiết lập phiên bản ban đầu làm stable mà không chạy chuỗi canary như một lần nâng cấp đã có stable. Tham khảo [Rollout Spec](https://argo-rollouts.readthedocs.io/en/stable/features/specification/).

### 5.4. Project/Application workload

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rollout-gitops-lab
  namespace: argocd
spec:
  description: Lab phoi hop Argo CD va Argo Rollouts
  sourceRepos:
    - https://git.example.com/platform/rollout-gitops-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rollout-gitops-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: Rollout
    - group: ""
      kind: Service
```

`control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: rollout-gitops-lab
  namespace: argocd
spec:
  project: rollout-gitops-lab
  source:
    repoURL: https://git.example.com/platform/rollout-gitops-demo.git
    targetRevision: main
    path: apps/canary-demo
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: rollout-gitops-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay repository URL thật. Application không bật automated sync để quan sát rõ việc Git thay đổi, Argo CD sync và Rollouts tiến qua gate. Project chỉ cho manifest Rollout/Service của lab; quyền của Rollouts controller để tạo ReplicaSet/Pod là lớp Kubernetes RBAC riêng do nền tảng cấp.

Không thêm ReplicaSet/Pod do controller sinh ra vào Git để quản lý cạnh tranh. Không để Deployment và Rollout có selector chồng nhau trong cùng namespace.

## 6. Thiết lập blue làm stable

Review/commit/push đầy đủ nguồn, rồi kiểm tra context/tên trước khi tạo namespace:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace rollout-gitops-lab
```

Nếu namespace đã tồn tại, kiểm tra ownership và nội dung trước khi dùng lại, không xóa để chạy lại mẫu. Với lab seed độc lập:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
argocd app manifests rollout-gitops-lab --argocd-context lab-control
argocd app diff rollout-gitops-lab --argocd-context lab-control
```

Nếu Application đã do App of Apps/ApplicationSet sở hữu, đưa thay đổi qua nguồn đó thay cho apply tay. Desired manifest chỉ có Rollout/Service đúng tên và destination namespace lab. Dừng nếu diff cho thấy tài nguyên không liên quan hoặc xung đột ownership.

Lấy config commit đã review và push, giữ nguồn ổn định trong lúc quan sát:

```powershell
git fetch origin
$blueConfigCommit = git rev-parse origin/main
argocd app sync rollout-gitops-lab --revision $blueConfigCommit --async --argocd-context lab-control
```

`--async` chỉ gửi operation; cần kiểm tra kết quả riêng:

```powershell
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts status canary-demo --context gitops-lab -n rollout-gitops-lab --timeout 180s
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
```

Khi đường cơ sở sẵn sàng, Rollout cần có stable blue, replica sẵn sàng và app đã sync đúng cấu hình. Nếu image pull/readiness/scheduling lỗi, xử lý trước khi thử cập nhật. Đừng bắt đầu canary khi chưa có stable hoạt động.

## 7. Cập nhật yellow qua Git và quan sát pause

### 7.1. Đổi đúng Pod template

Tạo branch/PR cấu hình, chỉ đổi image container `demo` trong `apps/canary-demo/rollout.yaml`:

```yaml
image: argoproj/rollouts-demo:yellow
```

Review diff, merge và push theo quy trình repository. Không dùng `kubectl argo rollouts set image` để tạo thay đổi bền vững trong lab GitOps này; image mong muốn phải được phản ánh trong nguồn Argo CD quản lý.

Sau merge, lấy đúng config commit chứa yellow và đối chiếu App/revision/path:

```powershell
git fetch origin
$yellowConfigCommit = git rev-parse origin/main
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
argocd app diff rollout-gitops-lab --argocd-context lab-control
```

Nếu branch có thay đổi đồng thời, xác định snapshot được phép triển khai, không mặc định đầu branch hiện tại là PR vừa review. Diff của lab chỉ được đổi image, không đổi selector, Service, destination hoặc strategy ngoài kế hoạch.

Sync cấu hình mới:

```powershell
argocd app sync rollout-gitops-lab --revision $yellowConfigCommit --async --argocd-context lab-control
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
```

### 7.2. Điểm dừng 25%

Chờ Rollout tới pause đầu tiên, rồi đọc:

```powershell
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl --context gitops-lab -n rollout-gitops-lab get replicasets -l app=canary-demo
kubectl --context gitops-lab -n rollout-gitops-lab get pods -l app=canary-demo
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
```

Cần thấy stable blue và canary yellow, current step tại pause sau mức 25%. Replica thực tế có thể trải qua trạng thái surge/scale/readiness trước khi ổn định; dùng output controller thay vì suy từ tổng số Pod ở một thời điểm bất kỳ.

Argo CD có thể đã Synced trong khi health hiển thị Suspended vì gate có chủ ý. Đây không phải yêu cầu sync đi sync lại hoặc sửa Git để bỏ pause. Đọc current step, stable/current hash và điều kiện Rollout để xác nhận đúng revision đang được đánh giá.

Có thể xem selected status mà không dump toàn bộ tài nguyên:

```powershell
$rollout = kubectl --context gitops-lab -n rollout-gitops-lab get rollout canary-demo -o json | ConvertFrom-Json
[pscustomobject]@{
  DesiredImage = $rollout.spec.template.spec.containers[0].image
  StableHash = $rollout.status.stableRS
  CurrentHash = $rollout.status.currentPodHash
  Step = $rollout.status.currentStepIndex
  Phase = $rollout.status.phase
}
$rollout.status.pauseConditions
```

`currentStepIndex` cần được đối chiếu với mảng steps của revision thực tế, không chỉ đọc con số rồi suy ra tỷ lệ traffic.

### 7.3. Quan sát ứng dụng trong lab

Mở port-forward ở terminal riêng:

```powershell
kubectl --context gitops-lab -n rollout-gitops-lab port-forward service/canary-demo 18080:80
```

Ở terminal khác:

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:18080/'
```

Đây là kiểm tra truy cập HTTP cơ bản. Port-forward tới Service chọn đường tới một Pod; không dùng nó để đo phân phối request giữa stable/canary. Lab cũng chưa có traffic router nên không có bằng chứng “đúng 25% request” chỉ từ `setWeight: 25`.

Trong hệ thống thật, tại gate phải có tiêu chí đo được: số mẫu tối thiểu, error/latency theo phiên bản, thời gian quan sát, cảnh báo và người quyết định. So sánh đúng revision canary với stable, tránh gom hai nhóm vào một metric làm lỗi canary bị che lấp.

## 8. Promote từng gate rồi xác nhận stable mới

Sau khi kiểm tra đạt tiêu chí của gate 25%, người có quyền tiếp tục:

```powershell
kubectl argo rollouts promote canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
```

Controller tiến tới mức 50% và pause thứ hai. Đợi các điều kiện replica/readiness ổn định, xác nhận đúng stable/canary và đánh giá lại trước khi promote lần nữa:

```powershell
kubectl argo rollouts promote canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts status canary-demo --context gitops-lab -n rollout-gitops-lab --timeout 180s
```

Sau khi hoàn tất, yellow phải trở thành stable mới. Kiểm tra Rollout và app:

```powershell
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
argocd app wait rollout-gitops-lab --sync --health --timeout 180 --argocd-context lab-control
```

Không dùng `promote --full` trong luồng gate bình thường: tùy chọn đó có thể bỏ qua các bước/analysis còn lại. Nó cần được xem như thao tác vượt quy trình, chỉ dùng khi có tình huống và quyền phù hợp. Các lệnh promote/abort được mô tả trong [Basic Usage](https://argo-rollouts.readthedocs.io/en/stable/getting-started/).

Promote ở đây là quyết định runtime cho revision Rollout hiện tại. Nó không chuyển artifact sang một namespace production khác hoặc tạo PR promotion môi trường. Hai loại chuyển tiếp này cần được ghi nhận riêng.

## 9. Thử abort và hiểu quan hệ với Git

### 9.1. Tạo cập nhật red để luyện thao tác

Khi yellow đã stable, tạo PR mới đổi image thành:

```yaml
image: argoproj/rollouts-demo:red
```

Image màu red trong bài chỉ là một phiên bản demo để tập abort, không có nghĩa nó tự có lỗi. Sau review/merge, xác định config commit, xem diff rồi sync app như bước yellow.

Chờ canary red tới pause đầu tiên, rồi thực hiện quyết định abort giả lập:

```powershell
kubectl argo rollouts abort canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
```

Controller phục hồi việc phục vụ bằng stable yellow theo chiến lược/capacity, còn red không được promote. Quan sát replica và readiness tới khi ổn định; không giả định lệnh đã trả về là traffic khôi phục tức thì trong mọi hạ tầng.

### 9.2. Vì sao có thể Synced và Degraded cùng lúc?

Sau abort, trạng thái điển hình:

| Lớp | Giá trị |
| --- | --- |
| Image trong Git | Red |
| `Rollout.spec.template` live | Red |
| Stable đang phục vụ | Yellow |
| Argo CD sync | Có thể vẫn Synced vì desired/live spec khớp |
| Rollout health | Degraded vì bản mong muốn chưa hoàn tất |

Rollouts không ghi lại Git khi abort/rollback. Nó quản lý runtime và status, không tự sửa desired image trong repository. Argo CD cũng không nhất thiết tạo vòng lặp áp red mãi chỉ vì stable đang phục vụ yellow: spec live vẫn là red như Git, còn trạng thái abort thuộc Rollouts. Xem [Rollbacks FAQ](https://argo-rollouts.readthedocs.io/en/stable/FAQ/#rollbacks).

Đừng sửa trực tiếp ReplicaSet hoặc ép một status Healthy để xóa dấu hiệu bản phát hành không đạt. Cần giữ bằng chứng revision nào đã bị abort và vì sao.

### 9.3. Chọn cách tiếp tục sau abort

Có ba hướng cần quyết định rõ:

- Giữ trạng thái abort trong khi điều tra, với stable phục vụ và cảnh báo phù hợp.
- Sửa nguyên nhân rồi phát hành một revision mới qua Git.
- Tạo PR đưa desired image về stable yellow đã biết hoạt động, review và sync để thống nhất lại ý định cấu hình.

Trong lab, dùng hướng thứ ba để hoàn tất: trả image về yellow trong Git, merge, kiểm tra diff rồi sync đúng commit. Rollouts có thể nhận diện việc quay về stable và xử lý nhanh theo trạng thái/history hiện có; vẫn kiểm tra kết quả thực tế.

Retry một rollout bị abort là một quyết định riêng, cần xác nhận nguyên nhân đã được xử lý. Không cấu hình pipeline tự retry liên tục hoặc dùng full promote để che một analysis không đạt. Quay image về trước cũng không hoàn tác dữ liệu hay side effect đã phát sinh.

## 10. Mẫu blue-green độc lập

Phần này minh họa chiến lược khác, không yêu cầu thêm vào app canary đang chạy. Nếu muốn thực hành, dùng path/Application riêng và capacity đã chuẩn bị; giữ resource/selector khác để hai chiến lược không quản lý cùng workload.

Cây nguồn tham khảo:

```text
apps/bluegreen-demo/
├── rollout.yaml
├── active-service.yaml
└── preview-service.yaml
```

### 10.1. Rollout và hai Service

`rollout.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: bluegreen-demo
spec:
  replicas: 3
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: bluegreen-demo
  template:
    metadata:
      labels:
        app: bluegreen-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: demo
          image: argoproj/rollouts-demo:blue
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
  strategy:
    blueGreen:
      activeService: bluegreen-demo-active
      previewService: bluegreen-demo-preview
      autoPromotionEnabled: false
      scaleDownDelaySeconds: 30
```

`active-service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: bluegreen-demo-active
spec:
  selector:
    app: bluegreen-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

`preview-service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: bluegreen-demo-preview
spec:
  selector:
    app: bluegreen-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

`activeService` là đường phục vụ chính, còn `previewService` hỗ trợ kiểm tra stack mới trước promotion. Rollouts bổ sung/chuyển selector hash để trỏ tới ReplicaSet tương ứng. Không điền hash của một ReplicaSet cũ vào manifest Git.

`autoPromotionEnabled: false` tạo gate trước chuyển active trong cập nhật. Khoảng giữ stack cũ giúp các thay đổi Service/route lan truyền; nó không phải bảo đảm không gián đoạn cho mọi load balancer hoặc kết nối dài. Với hạ tầng cụ thể, phải kiểm chứng đường traffic và hành vi scale down.

### 10.2. Quyền sở hữu trường Service

Git giữ selector ứng dụng nền tảng `app: bluegreen-demo`; controller quản lý khóa hash thay đổi theo revision. Khi cấu hình Argo CD gây diff hoặc ghi đè trường do Rollouts điều khiển, cần giới hạn ignore đúng trường thay vì bỏ qua cả Service.

Ví dụ một Application blue-green độc lập, dùng cùng namespace/project lab đã chuẩn bị:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bluegreen-gitops-lab
  namespace: argocd
spec:
  project: rollout-gitops-lab
  source:
    repoURL: https://git.example.com/platform/rollout-gitops-demo.git
    targetRevision: main
    path: apps/bluegreen-demo
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: rollout-gitops-lab
  ignoreDifferences:
    - group: ""
      kind: Service
      name: bluegreen-demo-active
      namespace: rollout-gitops-lab
      jsonPointers:
        - /spec/selector/rollouts-pod-template-hash
    - group: ""
      kind: Service
      name: bluegreen-demo-preview
      namespace: rollout-gitops-lab
      jsonPointers:
        - /spec/selector/rollouts-pod-template-hash
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
      - FailOnSharedResource=true
```

Thay Git URL trước khi dùng. Xác minh với phiên bản/controller/metadata thực tế; chỉ ignore đúng trường controller sở hữu. Giữ label `app`, ports, resource identity và các trường khác trong phạm vi review/diff.

`ignoreDifferences` tác động so sánh, còn `RespectIgnoreDifferences=true` giúp tôn trọng phần ignore khi sync tài nguyên đã tồn tại. Không dùng một rule bỏ qua toàn bộ `spec.selector` hoặc toàn bộ routing để làm app luôn Synced.

### 10.3. Chuỗi kiểm chứng blue-green

Đưa blue thành stable và xác nhận active Service đang phục vụ đúng trước lần cập nhật. Sau đó qua Git đổi image yellow, review/sync Application blue-green, rồi:

1. Xác nhận preview Service trỏ tới ReplicaSet yellow sẵn sàng.
2. Xác nhận active Service vẫn trỏ stable blue trước gate.
3. Kiểm tra preview qua đường được phép và các tiêu chí đã quy định.
4. Promote `bluegreen-demo` bằng plugin với context/namespace đúng.
5. Kiểm tra active Service chuyển tới yellow và các endpoint/traffic thực tế đúng.
6. Quan sát stack cũ được giữ/scale down theo cấu hình và điều kiện controller.

Lệnh vận hành sau khi đã xác nhận đúng gate:

```powershell
kubectl argo rollouts get rollout bluegreen-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts promote bluegreen-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts status bluegreen-demo --context gitops-lab -n rollout-gitops-lab --timeout 180s
```

Không tự đổi DNS/Service selector bằng tay để giả lập promotion song song với controller. Preview có thể cần kiểm soát truy cập riêng; đừng để việc tạo preview vô tình mở một đường public chưa được phê duyệt.

## 11. Khi cần tỷ lệ traffic chính xác

Rollouts có các tích hợp traffic management như ingress/service mesh/provider được hỗ trợ. Chọn tích hợp dựa trên hạ tầng thực tế, phiên bản, quyền và kiểu traffic; không chỉ thêm tên provider vào Rollout rồi kỳ vọng cluster tự có router.

Với canary có traffic routing, thường có stable Service, canary Service và cấu hình route/weight tương ứng. Controller điều chỉnh selector và một số trường của router. Cần xác định rành mạch Git quản lý phần cấu trúc nào, Rollouts quản lý phần trọng số nào. Xem [Traffic Management](https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/).

Ví dụ với Istio, Rollouts có thể cập nhật weight của route; nếu GitOps áp lại weight tĩnh trong khi rollout đang chạy có thể gây đổi traffic tạm thời rồi controller sửa lại. Tài liệu tích hợp mô tả ignore differences cùng các sync option phù hợp; xem [Integrating with GitOps](https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/istio/#integrating-with-gitops).

Giới hạn rule ở đúng resource/route/field controller sở hữu. Không ignore toàn bộ VirtualService vì có thể che sai destination, host hoặc chính sách route. `ApplyOutOfSyncOnly` có thể giảm việc apply tài nguyên không cần đổi, nhưng không thay cho việc phân công quyền sở hữu trường.

Ngay cả khi router có weight, tiêu chí kiểm chứng còn gồm traffic thực tế, readiness và session/connection behavior. Đừng đồng nhất cấu hình weight với bằng chứng người dùng đã nhận đúng tỷ lệ trong một khoảng mẫu ngắn.

## 12. Thêm AnalysisTemplate khi đã có tín hiệu đáng tin

Rollouts có thể tạo AnalysisRun từ AnalysisTemplate để đánh giá metric, HTTP/job hoặc provider khác. Analysis có thể chạy theo bước, chạy nền hoặc trước/sau promotion blue-green theo cấu hình. Xem [Analysis Overview](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/).

Một kế hoạch analysis cần trả lời:

| Nội dung | Câu hỏi thiết kế |
| --- | --- |
| Đối tượng đo | Có tách đúng canary/stable và revision hiện tại không? |
| Lượng dữ liệu | Có đủ request/mẫu để kết luận không? |
| Cửa sổ quan sát | Đủ để phản ánh vấn đề cần phát hiện chưa? |
| Ngưỡng | Thành công/thất bại/inconclusive được xác định thế nào? |
| Provider lỗi | Query timeout, auth error, dữ liệu rỗng/NaN xử lý ra sao? |
| Quyết định | Khi nào pause, abort hoặc cần người can thiệp? |
| Quyền | Ai được sửa query/template và ai được vượt gate? |

Không sao chép một query Prometheus và ngưỡng từ ví dụ rồi xem như tiêu chuẩn cho mọi dịch vụ. Query không khớp label, mẫu quá ít hoặc xử lý dữ liệu rỗng như thành công có thể tạo cảm giác an toàn sai.

Git lưu AnalysisTemplate và tham số được phép; Rollouts tạo AnalysisRun runtime. Chỉ cấp thêm kind/credential cần thiết theo phạm vi, không mở AppProject tất cả tài nguyên vì một metric provider cần truy cập. Credential query/provider cần theo cơ chế secret của nền tảng.

Khi AnalysisRun không đạt, đọc từng metric và trạng thái measurement trước khi quyết định retry. Một gate không xác định kết quả khác với một gate đã chứng minh thành công. Nếu policy cho phép can thiệp thủ công, phải lưu lý do và revision liên quan.

## 13. Kế hoạch đưa vào môi trường thật

Trước khi thay Deployment đang phục vụ bằng Rollout, kiểm kê selector, Service, HPA, PodDisruptionBudget, owner/controller hiện tại và đường traffic. Không chỉ đổi `kind: Deployment` thành `kind: Rollout` rồi để cả hai cùng quản lý replica có selector chồng nhau.

Một kế hoạch tối thiểu cần có:

- Phiên bản controller/CRD/plugin phù hợp, cùng chủ sở hữu nâng cấp và quyền cluster.
- Nguồn Git chọn image/strategy, quy trình PR và người được promote/abort/retry.
- Capacity cho stable/canary hoặc active/preview, kể cả surge và tình huống abort.
- Cơ chế traffic phù hợp loại request, kết nối và yêu cầu phân phối.
- Health/readiness/analysis có ý nghĩa với dịch vụ, cùng bằng chứng kết thúc rollout.
- Tính tương thích dữ liệu và cách phục hồi khi phiên bản mới đã tạo side effect.
- Cách xử lý phiên bản mới tới trong lúc phiên bản cũ đang pause/analysis.
- Phân công rõ các trường Service/router giữa Git và controller.

Một Rollout quản lý vòng đời của một workload, không tự điều phối rollback có hiểu dependency của toàn bộ sản phẩm nhiều dịch vụ. Cần thiết kế tương thích và phối hợp phát hành ở lớp cao hơn nếu có yêu cầu đó.

## 14. Chẩn đoán theo tầng

| Hiện tượng | Kiểm tra | Hướng hiểu/xử lý |
| --- | --- | --- |
| Không nhận kind Rollout | CRD ở cluster đích và phiên bản manifest | Chuẩn bị CRD đúng quy trình nền tảng trước workload |
| Rollout tồn tại nhưng không có tiến triển | Controller chạy/phạm vi watch/RBAC và condition | Argo CD đã apply CR không chứng minh controller đang xử lý |
| Argo CD Synced nhưng app Suspended | PauseConditions, current step/revision | Có thể đúng gate; kiểm tra tiêu chí rồi promote nếu được phép |
| Chờ health bị timeout ở pause | Gate có chủ ý hoặc chưa đủ điều kiện | Không bỏ pause chỉ để lệnh wait thành công |
| Đặt 1% nhưng thấy nhiều request tới canary | Có router không, replica rounding, connection/session | Phân biệt basic replica canary với traffic weight |
| Promote nhưng chưa thấy stable mới | Readiness, replica/analysis/route đang chờ | Đọc Rollout tree/status và điều kiện thực tế |
| Abort rồi vẫn Degraded | Desired revision khác stable đang phục vụ | Đây có thể là trạng thái đúng, chọn cách tiếp tục qua Git/quy trình |
| Service/router liên tục đổi qua lại | Git sync và Rollouts cùng quản lý trường động | Thu hẹp ownership/ignore và kiểm tra sync option |
| Blue-green preview tốt nhưng active lỗi | Route/ingress/credential/domain hoặc session khác nhau | Kiểm tra đường active thực tế và điều kiện switch |
| Analysis thất bại hoặc inconclusive | Query, label revision, lượng mẫu, provider error | Điều tra metric và chính sách, không full promote mặc định |
| Rollout kẹt vì capacity | Quota, scheduling, surge, số stable/canary/preview | Bổ sung/điều chỉnh capacity theo kế hoạch, không đánh đồng với lỗi image |

## 15. Hoàn thành và dọn lab

Bài canary đạt mục tiêu khi bạn chứng minh được blue stable ban đầu, yellow đi qua hai gate bằng thay đổi Git và promote có chủ ý, rồi trở thành stable. Bài tập abort cần chỉ ra red là desired spec nhưng yellow vẫn stable sau abort, và giải thích vì sao sync/health khác nhau.

Với blue-green, cần phân biệt active/preview, kiểm tra selector/runtime trước và sau promotion, đồng thời không để Git ghi đè trường động mà controller sở hữu. Với cả hai chiến lược, nêu rõ giới hạn của kiểm tra lab và các yêu cầu traffic/analysis còn thiếu trước triển khai thật.

Nếu dọn, dừng port-forward, kiểm tra nguồn sở hữu Application và ngăn vòng tạo lại qua nguồn đó. Chọn rõ giữ hay xóa workload, đọc finalizer và resource inventory thực tế, rồi dọn đúng Application/Rollout/Service của lab theo chính sách cascade. Xác minh ReplicaSet/Pod và tài nguyên route liên quan đã được xử lý. Không xóa CRD, Rollouts controller hoặc credential dùng chung chỉ để dọn bài thực hành.