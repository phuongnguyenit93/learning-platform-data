# GitOps, trạng thái mong muốn và đối soát thay đổi ngoài luồng

> **Chương:** Quản lý manifest
>
> **Bối cảnh:** Kubernetes duy trì trạng thái mong muốn của workload qua API server và các controller. GitOps bổ sung một vòng điều khiển ở cấp cấu hình triển khai: phiên bản cấu hình đã được phê duyệt trong Git trở thành tham chiếu để đối chiếu với trạng thái thực trên cluster, phát hiện và xử lý các thay đổi không đi qua quy trình chuẩn.

## 1. Vấn đề: manifest trong Git và cluster không còn giống nhau

Giả sử một nhóm quản lý ứng dụng `checkout-api` bằng Git:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: app
          image: registry.example.invalid/checkout-api:1.8.3
          ports:
            - containerPort: 8080
~~~

Trong một đợt xử lý sự cố, người vận hành chạy:

~~~bash
kubectl -n orders scale deployment checkout-api --replicas=6
~~~

Cluster đang chạy 6 replica, nhưng Git vẫn khai báo 3. Đó là **thay đổi ngoài luồng** (*out-of-band change*) nếu nhóm đã thống nhất Git là nguồn quản lý trường `spec.replicas`.

Các câu hỏi quan trọng:

1. Vòng GitOps có phát hiện khác biệt này không?
2. Hệ thống sẽ tự đưa replica về 3, chỉ cảnh báo hay chờ phê duyệt?
3. Nếu HPA cũng điều khiển replicas thì đâu mới là trạng thái mong muốn đúng?
4. Người vận hành có thể lưu lại thay đổi khẩn cấp mà không bị GitOps ghi đè không?
5. Làm sao xác nhận trạng thái đã hội tụ và ứng dụng vẫn khỏe?

Câu trả lời phụ thuộc **cấu hình công cụ GitOps, phạm vi field ownership, controller đang quản lý tài nguyên và quy trình thay đổi**. GitOps không phải một nút bật lên là mọi giá trị trong YAML luôn được cưỡng chế.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích GitOps, source of truth, desired state và reconciliation loop.
- Phân biệt việc Kubernetes controller reconcile Pod/Deployment với việc GitOps controller reconcile manifest.
- Nhận diện drift do `kubectl edit`, `patch`, `scale`, Helm, operator, HPA hoặc webhook.
- Phân biệt **diff, sync, self-heal, prune, suspend** và rollback.
- Hiểu server-side apply, `managedFields` và quyền sở hữu field khi nhiều controller cùng sửa tài nguyên.
- Dùng lệnh chỉ đọc và lab an toàn để phát hiện, xử lý thay đổi ngoài luồng.
- Thiết kế quy trình thay đổi khẩn cấp, audit, phân quyền và bảo vệ dữ liệu.

## 2. GitOps là gì và không phải là gì?

**GitOps** là cách vận hành trong đó trạng thái hệ thống mong muốn được mô tả bằng cấu hình khai báo, có phiên bản, được xem xét và xác thực; một tác nhân tự động liên tục so sánh nguồn khai báo với hệ thống đích và đưa hệ thống về trạng thái được chấp nhận.

Với Kubernetes, nguồn khai báo thường là Git repository, chứa manifest YAML, Kustomize overlay, Helm chart/values hoặc tham chiếu artifact đã khóa phiên bản.

Một luồng làm việc phổ biến:

~~~mermaid
flowchart LR
    DEV["Developer / Platform team"] --> PR["Pull request<br/>review + CI checks"]
    PR --> G["Git repository<br/>desired manifests"]
    G --> R["GitOps controller<br/>fetch + render + diff"]
    R --> A["Kubernetes API"]
    A --> K["Controllers / scheduler / kubelet"]
    K --> W["Pods, Services,<br/>traffic, storage"]
    A --> O["Observed cluster state"]
    O --> R
    R --> S["Sync / health / drift status"]
    S --> DEV
~~~

Khác biệt với script triển khai chạy một lần:

| Cách triển khai | Nguồn thay đổi | Có đối soát liên tục? | Khi một người sửa ngoài luồng |
|---|---|---|---|
| Chạy `kubectl apply` thủ công | Manifest được đưa vào mỗi lần chạy | Không tự động nếu chỉ chạy lệnh một lần | Giữ thay đổi cho tới lúc có hành động tiếp theo |
| Pipeline CI/CD kiểu push | CI chủ động gọi API/Helm tới cluster | Phụ thuộc quy trình, không mặc định | Có thể không được phát hiện cho tới lần deploy tiếp |
| GitOps controller | Nguồn khai báo có phiên bản; controller theo dõi | Có, theo lịch/sự kiện và cấu hình | Có thể phát hiện drift; tự sửa hoặc cảnh báo tùy chế độ |
| HPA/Deployment/controller built-in | Tài nguyên API và controller tương ứng | Có, nhưng ở lớp workload cụ thể | Controller điều khiển các field và trạng thái nó sở hữu |

**GitOps không phải bản sao lưu dữ liệu ứng dụng.** Git có thể lưu định nghĩa PVC, nhưng không lưu bytes trong volume. Nó cũng không thay thế RBAC, chính sách bảo mật, kiểm tra readiness, backup database hoặc quy trình disaster recovery.

### 2.1. Nguồn chân lý và trạng thái mong muốn

- **Desired state:** cấu hình mà một nguồn có thẩm quyền mong hệ thống có, ví dụ image digest, resource limits, replicas hoặc rule NetworkPolicy.
- **Live state / observed state:** dữ liệu thực tại API server và tình trạng đang vận hành của tài nguyên.
- **Source of truth:** nơi nhóm thống nhất dùng để quyết định giá trị được quản lý. Trong GitOps thường là commit/branch/tag hoặc artifact được Git tham chiếu.
- **Reconciliation:** đọc desired và live state, tính chênh lệch, rồi áp dụng thay đổi nếu policy cho phép.
- **Drift:** sự khác biệt có ý nghĩa trong phạm vi controller được giao quản lý, không đơn giản là bất kỳ hai bản YAML nào có ký tự khác nhau.

Trong Kubernetes có nhiều desired state theo tầng. Deployment controller muốn số Pod như `Deployment.spec.replicas`; GitOps controller có thể muốn `Deployment.spec.replicas` giống Git. Nếu HPA cùng điều khiển `replicas`, phải định nghĩa rõ ai sở hữu field để tránh giằng co.

### 2.2. Một commit Git không tự đồng nghĩa đã deploy xong

Một commit có thể trải qua:

~~~text
Commit được merge
    → Source artifact fetch thành công
    → Render manifest thành công
    → Diff và policy kiểm tra
    → Apply/sync qua Kubernetes API
    → Built-in controllers thực hiện rollout
    → Pods Ready / Endpoints sẵn sàng
    → SLI ứng dụng trở lại ngưỡng
~~~

Từng bước có thể thất bại độc lập. Vì vậy nên tách:

1. **Source synced:** controller đọc đúng revision hay chưa.
2. **Manifest applied:** Kubernetes API đã nhận desired objects hay chưa.
3. **Workload healthy:** controller, Pod, storage và network đã phục vụ được chưa.
4. **Business successful:** request và giao dịch thực tế có đúng không.

Công cụ báo “Synced” không phải bằng chứng đầy đủ rằng người dùng không bị ảnh hưởng.

## 3. Vòng reconcile GitOps và vòng reconcile Kubernetes

Hai vòng điều khiển lồng nhau:

~~~mermaid
flowchart TD
    G["Git revision được phê duyệt"] --> R["GitOps reconcile"]
    R --> O{"Live manifest có đúng<br/>theo phạm vi quản lý?"}
    O -- "Khác và được phép sửa" --> A["Apply/Patch Kubernetes objects"]
    O -- "Đúng" --> H["Báo Synced / theo dõi health"]
    O -- "Khác nhưng policy không tự sửa" --> N["Báo Drift / OutOfSync<br/>chờ can thiệp"]
    A --> D["Deployment/StatefulSet/etc.<br/>built-in reconcile"]
    D --> P["Pod, endpoint, volume<br/>được tạo và phục vụ"]
    P --> R
    H --> R
~~~

Ví dụ:

- Git yêu cầu `replicas: 3`.
- GitOps controller áp dụng Deployment.
- Deployment controller tạo ReplicaSet và Pod.
- Scheduler chọn node; kubelet chạy container.
- Pod chưa Ready vì Secret thiếu thì **manifest có thể đã sync đúng**, nhưng ứng dụng chưa khỏe.

GitOps thường không trực tiếp tạo container; nó tạo/cập nhật các resource Kubernetes để những controller thích hợp thực hiện công việc.

### 3.1. Reconcile không phải thao tác chạy đúng một lần

Một controller GitOps có thể reconcile khi:

- Có commit/revision mới.
- Đến chu kỳ đồng bộ định kỳ.
- Phát hiện thay đổi live state.
- Người vận hành yêu cầu reconcile/sync theo quy trình được hỗ trợ.
- Một resource được quản lý bị xóa hoặc chỉnh sửa ngoài luồng.

Điểm kích hoạt và mức độ tự sửa phụ thuộc công cụ, version và policy. Không suy từ việc đã cài Argo CD/Flux rằng bất cứ thay đổi nào cũng bị sửa lại lập tức.

### 3.2. Thời điểm hội tụ phụ thuộc nhiều tầng

Giả sử controller GitOps kiểm tra theo chu kỳ 5 phút. Một thay đổi ngoài luồng có thể tồn tại cho tới khi controller nhìn thấy nó, hoặc có thể được phát hiện sớm hơn nhờ watch/event. Sau apply, Deployment vẫn cần thời gian rollout, pull image, chạy startup/readiness probes và cập nhật EndpointSlice.

**Eventual consistency** nghĩa là kết quả có thể không xuất hiện ngay, nhưng phải có điểm xác nhận hội tụ. Tránh viết test yêu cầu mọi Pod Ready ngay sau khi GitOps báo apply thành công.

## 4. Drift nào cần sửa và drift nào bình thường?

### 4.1. Không so sánh nguyên xi hai YAML

Tài nguyên live có nhiều trường do API server hoặc controller tạo:

~~~yaml
metadata:
  uid: 12345678-1234-1234-1234-123456789abc
  resourceVersion: "48152"
  generation: 7
  creationTimestamp: "2026-11-29T00:00:00Z"
status:
  readyReplicas: 3
~~~

Những trường như `uid`, `resourceVersion`, `managedFields`, `status` và defaulting có thể không có trong manifest Git. Điều đó **không** đồng nghĩa có drift cần chữa.

GitOps cần so sánh theo semantics và phạm vi field có ý nghĩa, đồng thời tôn trọng sự thay đổi mà controller khác được phép quản lý.

### 4.2. Phân loại nguồn khác biệt

| Nguồn thay đổi | Ví dụ | Có nên cưỡng chế giống Git? |
|---|---|---|
| Thao tác thủ công ngoài quy trình | `kubectl edit deployment` đổi image | Thường có, sau khi đánh giá thay đổi khẩn cấp |
| Controller hệ thống | Deployment cập nhật `status.availableReplicas` | Không; đó là observed status |
| Defaulting của API server | Thêm trường mặc định vào object | Thường không coi là drift cần sửa |
| Mutating admission webhook | Inject sidecar, annotation hoặc default | Phụ thuộc ownership và quy tắc chuẩn hóa |
| HPA | Cập nhật `scale.spec.replicas` của workload | Cần phân quyền field; không cưỡng chế replicas cố định nếu HPA là nguồn chính |
| Operator | Điều chỉnh resource con theo custom resource | Đừng để GitOps và Operator cùng kiểm soát những field xung đột |
| External controller | Cập nhật annotation, finalizer, endpoint | Xác minh contract; nhiều field là động và hợp lệ |
| Kustomize/Helm render thay đổi | Template hoặc values không được khóa, thứ tự biểu diễn | Cần deterministic render và so sánh có ý nghĩa |
| Resource bị xóa ngoài luồng | Người dùng xóa ConfigMap do Git quản lý | Thường nên khôi phục nếu không có lý do chủ đích |
| Resource thừa | Service không còn trong Git nhưng vẫn trong cluster | Xem policy prune, ownership và nguy cơ mất dữ liệu |

### 4.3. Ví dụ HPA và replicas

Một Deployment được autoscale bởi HPA:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api
  namespace: orders
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

Nếu Git cũng khai báo cố định `Deployment.spec.replicas: 3` và controller GitOps liên tục ép về 3, HPA có thể lại đặt thành 6 theo tải. Hai controller tranh nhau quản lý `replicas`, dẫn tới churn, nhiều API writes và scaling bất ổn.

Giải pháp thiết kế thường là **không yêu cầu GitOps cưỡng chế trường replicas trong khi HPA được giao quyền điều chỉnh**, ví dụ bỏ field `spec.replicas` khỏi manifest được quản lý khi phù hợp hoặc cấu hình ignore/field ownership theo công cụ. Tuy nhiên cần lưu ý hành vi của apply, defaulting và các lần rollout đầu tiên: kiểm thử kỹ ở môi trường không phải production trước khi thay đổi cách quản lý replicas.

Điều quan trọng không phải “ignore mọi khác biệt”, mà là **chỉ định đúng nguồn chân lý cho từng field**.

## 5. Các mức xử lý drift: detect, sync, self-heal, prune

Một hệ thống GitOps có thể vận hành theo nhiều chế độ:

| Khái niệm | Nghĩa | Rủi ro cần cân nhắc |
|---|---|---|
| **Detect/diff** | So sánh desired và live state; báo chênh lệch | Nếu chỉ cảnh báo, drift tồn tại cho tới khi được xử lý |
| **Manual sync** | Người có thẩm quyền phê duyệt áp dụng desired state | Có thể kéo dài cửa sổ drift nhưng tăng kiểm soát |
| **Auto sync** | Tự đồng bộ khi revision hoặc điều kiện chính sách thay đổi | Có thể áp dụng thay đổi không mong muốn nếu review Git yếu |
| **Self-heal** | Tự sửa thay đổi live state lệch khỏi desired state | Có thể ghi đè hotfix ngoài luồng hoặc field do controller khác sở hữu |
| **Prune** | Xóa object được quản lý không còn thuộc tập desired resources | Có thể xóa tài nguyên quan trọng hoặc kích hoạt mất dữ liệu |
| **Suspend/disable reconciliation** | Tạm ngừng đối soát với một phạm vi | Drift có thể tăng; cần thời hạn, lý do và đường tiếp tục an toàn |
| **Rollback/revert** | Khôi phục version desired state cũ trong nguồn có thẩm quyền | Không tự rollback dữ liệu ứng dụng hoặc DB schema |

Các từ khóa trên là khái niệm chung. **Cách cấu hình, mặc định và kết quả chính xác khác nhau giữa Argo CD, Flux và các công cụ khác.** Ví dụ tự sync khi có commit mới chưa chắc tự sửa live drift khi không có commit mới.

### 5.1. Prune là hành vi có hậu quả thực tế

Giả sử manifest Git của Service `checkout-api` bị xóa khỏi thư mục do controller quản lý. Nếu pruning được cho phép, vòng reconcile có thể xóa Service khỏi cluster. Nếu một PVC/Namespace/CRD/Custom Resource thuộc diện prune, hậu quả có thể lớn hơn nhiều.

Trước khi bật prune:

1. Biết controller có ownership đối với các resource nào.
2. Xác định vòng đời PV/PVC, dữ liệu ứng dụng và chính sách reclaim của storage.
3. Phân loại resource được phép xóa tự động và resource phải chờ phê duyệt.
4. Có backup/restore và cơ chế khôi phục khỏi xóa nhầm.
5. Xử lý tài nguyên finalizer, admission webhook và thứ tự dependency.

**Tắt prune không làm các resource cũ tự biến mất.** Khi một resource bị xóa khỏi Git nhưng live resource vẫn còn, đó có thể là trạng thái có chủ đích theo policy hoặc trở thành tài nguyên mồ côi cần quản trị riêng.

### 5.2. Self-heal và thay đổi khẩn cấp

Giả sử một kỹ sư patch image trực tiếp lên cluster để khắc phục lỗi:

~~~bash
kubectl -n orders set image deployment/checkout-api \
  app=registry.example.invalid/checkout-api:1.8.4
~~~

Nếu Git vẫn ghim image `1.8.3` và self-heal đang hoạt động trên field đó, controller có thể đưa image về `1.8.3`. Vòng ghi đè khiến incident nặng hơn.

Quy trình đúng là **ghi lại thay đổi khẩn cấp thành desired state được phê duyệt**, hoặc tạm suspend reconciliation theo cơ chế an toàn của công cụ, có thời hạn, phạm vi và quy trình khôi phục. Không disable toàn bộ GitOps cluster chỉ để sửa một Deployment nếu có cơ chế giới hạn nhỏ hơn.

## 6. Minh họa với Argo CD

**Argo CD** là một công cụ GitOps phổ biến. Nó định nghĩa custom resource `Application` để mô tả nguồn manifests, đích triển khai và chính sách đồng bộ. Các chi tiết sau giả định Argo CD đã được cài, namespace quản trị và API version phù hợp; không áp dụng manifest này lên một cluster không có CRD Argo CD.

Ví dụ Application đơn giản:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: checkout-api
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.org/platform/k8s-config.git
    targetRevision: main
    path: apps/checkout/overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: orders
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
~~~

Ý nghĩa:

- `repoURL` và `path` chỉ nơi lấy desired manifests. Địa chỉ trên là **ví dụ**, không phải repository thật.
- `targetRevision: main` dùng branch; đối với môi trường đòi hỏi tái lập chính xác, cần kiểm soát commit/release revision, PR và nguồn chart/image.
- `destination` chỉ cluster và namespace triển khai.
- `automated.selfHeal: true` cho phép cơ chế tự đồng bộ khi live resource lệch với desired state theo cấu hình Argo CD.
- `automated.prune: false` tránh tự động prune trong ví dụ, nhưng **không bảo đảm** mọi thao tác xóa được ngăn ở những đường vận hành khác.

Không xem `project: default` là cấu hình bảo mật mẫu cho production. Argo CD AppProject nên hạn chế source repositories, destinations, resource kinds và vai trò của người dùng theo nguyên tắc tối thiểu.

### 6.1. Sync status và Health status của Argo CD

Argo CD thường hiển thị các trạng thái như:

- **Synced / OutOfSync:** khác biệt giữa desired manifests đã render và live resource theo logic diff.
- **Healthy / Progressing / Degraded / Missing...:** đánh giá sức khỏe tài nguyên theo health assessment.
- **Sync operation status:** lần sync đang chạy, thành công hay gặp lỗi.

Một Application có thể **Synced nhưng Degraded**: manifest đã được áp dụng, nhưng Pod `CrashLoopBackOff` hoặc readiness thất bại. Ngược lại, một Application có thể OutOfSync vì một thay đổi live nhỏ mà workload vẫn xử lý request bình thường.

Kiểm tra Application nếu cluster có Argo CD:

~~~bash
kubectl -n argocd get applications.argoproj.io
kubectl -n argocd get application checkout-api -o yaml
kubectl -n orders get deployments,pods,services
~~~

Tài khoản cần quyền đọc tài nguyên tương ứng. Việc có `Application` CR không chứng minh controller Argo CD đang hoạt động; cần kiểm tra reconciliation và trạng thái ứng dụng.

### 6.2. Ignore differences: công cụ, không phải cách che lỗi

Argo CD có thể cấu hình ignore differences theo field, JSON pointer, JQ hoặc field manager tùy khả năng phiên bản. Điều này hữu ích cho những field động do HPA, mutating webhook hoặc controller khác quản lý.

Tuy nhiên:

- Ignore toàn bộ `spec` hoặc `metadata.annotations` có thể che drift gây lỗi hoặc bảo mật.
- Cần phân biệt diff customization và cách đồng bộ thực sự áp dụng các field đã ignore; tùy công cụ/option, chỉ ẩn diff chưa chắc ngăn việc sync ghi đè.
- Phải có giải thích về owner và kiểm thử khi nâng cấp controller.
- Khi nghi ngờ drift, xem cả nguồn, live object và chính sách ignore.

## 7. Minh họa với Flux

**Flux** thường quản lý nguồn Git qua `GitRepository` và tập manifest áp dụng qua `Kustomization`. Hai tài nguyên thuộc các API group của Flux; ví dụ sau **chỉ minh họa**, cần controller/CRD Flux phù hợp trước khi dùng.

~~~yaml
apiVersion: source.toolkit.fluxcd.io/v1
kind: GitRepository
metadata:
  name: platform-config
  namespace: flux-system
spec:
  interval: 1m
  url: https://git.example.org/platform/k8s-config.git
  ref:
    branch: main
---
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: checkout-staging
  namespace: flux-system
spec:
  interval: 5m
  path: ./apps/checkout/overlays/staging
  prune: false
  sourceRef:
    kind: GitRepository
    name: platform-config
  targetNamespace: orders
~~~

Đặc điểm đáng lưu ý:

- Source controller thu thập artifact từ GitRepository và quản lý revision tương ứng.
- Kustomize controller build/áp dụng resource theo desired state bằng cơ chế quản lý field phù hợp.
- `spec.interval` xác định chu kỳ đối soát cơ bản; có thể có trigger thủ công hoặc events tùy cấu hình.
- `prune: false` trong ví dụ tránh việc Kustomization tự xóa resource không còn trong desired set.
- Kustomization cũng có thể được suspend theo quy trình phù hợp khi bảo trì hoặc incident.

Một Flux Kustomization có thể phát hiện/sửa drift do thay đổi live resource trong phạm vi field do Flux quản lý, nhưng **kết quả phụ thuộc server-side apply ownership, các biến thể policy và controller khác**, không nên khẳng định Flux cưỡng chế mọi field trong mọi tình huống.

Kiểm tra read-only nếu có Flux:

~~~bash
kubectl -n flux-system get gitrepositories.source.toolkit.fluxcd.io
kubectl -n flux-system get kustomizations.kustomize.toolkit.fluxcd.io
kubectl -n flux-system describe kustomization checkout-staging
~~~

Tên namespace, API version và resource có thể khác theo bản cài đặt. Không tự sửa resource của tổ chức nếu chỉ đang học cách quan sát.

### 7.1. Argo CD và Flux không hoàn toàn giống nhau

| Điểm cần đối chiếu | Argo CD | Flux |
|---|---|---|
| API quản lý | `Application` và các tài nguyên liên quan | `GitRepository`, `Kustomization`, `HelmRelease` và nguồn khác |
| Đối soát | Controller đối chiếu nguồn/render/live; sync có cấu hình riêng | Các controller nguồn/kustomize/helm reconcile theo artifact, interval và policy |
| Sửa drift | Cấu hình sync/self-heal và ignore differences ảnh hưởng | Reconciliation và server-side apply ownership ảnh hưởng |
| Xóa resource không còn khai báo | Prune theo sync policy và tài nguyên | Prune theo Kustomization/Helm lifecycle và policy |
| Quan sát | Sync status, health, operation events | Ready conditions, revision, reconciliation status và Events |
| Tạm dừng | Theo cơ chế Argo CD và policy quản trị | Có thể suspend các đối tượng reconcile được hỗ trợ |

Không tìm một flag tên giống nhau ở hai công cụ rồi giả định ngữ nghĩa giống hệt. Phải hiểu **đường reconcile thực tế của controller đang dùng** và version cài đặt.

## 8. Đọc field ownership với Server-Side Apply

Kubernetes cho phép nhiều client/controller quản lý các field trên cùng object. **Server-Side Apply (SSA)** dùng `managedFields` để ghi nhận field manager và những field mà mỗi manager đang sở hữu theo ngữ nghĩa apply.

Ví dụ:

- GitOps manager áp dụng `spec.template.spec.containers[].image`.
- HPA cập nhật `spec.replicas` qua scale subresource.
- Deployment controller cập nhật `status`.
- Admission webhook bổ sung một vài field ở thời điểm request được chấp nhận.

Nếu có xung đột ownership của cùng field, một request SSA có thể trả `409 Conflict` trừ khi người gọi xử lý theo quy tắc của apply, chẳng hạn thỏa thuận ownership hoặc force-conflicts có kiểm soát.

### 8.1. Xem managedFields

~~~bash
kubectl -n orders get deployment checkout-api \
  -o yaml --show-managed-fields
~~~

Đọc `metadata.managedFields[]`:

- `manager` cho biết tên client/manager được khai báo.
- `operation` có thể là `Apply` hoặc `Update`.
- `apiVersion`, `fieldsType` và `fieldsV1` mô tả những phần field được quản lý.
- `subresource` có thể cho biết thao tác vào `status` hoặc `scale`.

**managedFields không phải audit log đầy đủ.** Nó không giải thích mọi thay đổi lịch sử, nguyên nhân nghiệp vụ hoặc người phê duyệt; nhiều hoạt động Update có thể thay đổi ownership theo hành vi API. Để tìm ai đã thao tác ngoài luồng, cần dùng audit events, Git history và log công cụ theo phạm vi có sẵn.

### 8.2. Field manager và cưỡng bức ownership

Ví dụ minh họa cú pháp SSA:

~~~bash
kubectl apply --server-side \
  --field-manager=platform-gitops \
  -f desired-deployment.yaml
~~~

Cờ `--field-manager` đặt tên manager cho hành động của lệnh `kubectl`; **không làm nó trở thành GitOps controller thực sự**. Nếu field đang do manager khác sở hữu, apply có thể báo conflict.

Không dùng `--force-conflicts` một cách máy móc để đẩy HPA, operator hoặc nhóm khác ra khỏi field ownership. Hãy xác định ai thực sự có quyền sở hữu field, cập nhật manifest/policy và điều phối thay đổi theo nguồn đã được phê duyệt.

### 8.3. Client-Side Apply và annotation last-applied

`kubectl apply` kiểu client-side truyền thống thường dựa vào annotation `kubectl.kubernetes.io/last-applied-configuration` để tính merge ba chiều. SSA sử dụng managedFields phía API server.

Hai chế độ có thể tạo khác biệt khi nhiều tool cùng quản lý tài nguyên:

- Client-side apply có thể dựa vào last-applied annotation của manager cũ.
- SSA có thể tạo conflict để chỉ ra ownership không rõ.
- Helm, GitOps và operator có cơ chế cập nhật khác nhau, không phải tất cả đều SSA.
- Việc chuyển một resource giữa các công cụ có thể cần kế hoạch **adoption/migration** để không vô tình xóa field hoặc tranh chấp ownership.

Phải kiểm tra live object, annotation, managedFields và phương thức apply của **tool thực tế**, không chỉ đọc file YAML nguồn.

## 9. Quy trình phát hiện drift từ CLI

Không cần triển khai GitOps controller để học cách kiểm tra khác biệt giữa manifest nguồn và object live. Tuy nhiên với GitOps thật, công cụ còn render Helm/Kustomize và áp dụng các quy tắc ignore/ownership riêng.

### 9.1. Xác định phạm vi

Giả sử Git quản lý ConfigMap `app-settings` trong namespace `lab-gitops`. File cấu hình muốn có:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: lab-gitops
data:
  APP_MODE: stable
  LOG_LEVEL: info
~~~

Đọc object live:

~~~bash
kubectl -n lab-gitops get configmap app-settings -o yaml
~~~

Nếu live `APP_MODE: debug` khác Git `APP_MODE: stable` thì đó là drift có ý nghĩa **nếu** Git được giao quản lý khóa này.

### 9.2. kubectl diff

Khi có manifest được cấp quyền và phù hợp với cluster:

~~~bash
kubectl diff -f app-settings.yaml
~~~

Kết quả `kubectl diff` có thể dùng để xem thay đổi giữa manifest được áp dụng theo cơ chế client/server và live state. Với `kubectl diff`, exit code thông thường là:

- `0`: không có khác biệt.
- `1`: có khác biệt.
- `>1`: có lỗi, chẳng hạn RBAC, schema hoặc API không sẵn sàng.

**Exit code 1 có thể là kết quả mong đợi của kiểm tra drift, không phải lệnh thất bại theo nghĩa hỏng hệ thống.** Trong pipeline, xử lý riêng trường hợp diff và lỗi để tránh bỏ qua sự cố.

Các yếu tố cần kiểm tra khi đọc diff:

- Resource và namespace có khớp manifest không.
- Diff là giá trị trong `spec/data` hay chỉ field runtime/default.
- Có admission webhook hoặc controller quản lý field khác không.
- Lệnh đang diff manifest raw, Kustomize output hay Helm render.
- File có chứa Secret không; tránh ghi nội dung diff nhạy cảm ra log CI.

### 9.3. Chỉ đọc để xác minh trước khi sửa

~~~bash
kubectl -n lab-gitops get configmap app-settings \
  -o jsonpath='{.data.APP_MODE}{"\n"}'
kubectl -n lab-gitops get configmap app-settings \
  -o yaml --show-managed-fields
kubectl -n lab-gitops describe configmap app-settings
~~~

`kubectl describe` có thể chưa nói rõ ai chỉnh sửa giá trị. Nếu cần xác định actor, dùng audit log của API server hoặc log controller/GitOps sẵn có.

## 10. Runbook khi phát hiện thay đổi ngoài luồng ở production

Giả sử GitOps báo Deployment `payment-api` OutOfSync ngay sau một incident. Đừng bấm Sync hoặc chạy `kubectl apply` ngay; trước hết xác định thay đổi là gì và có ai đang phụ thuộc vào nó.

### Bước 1 — Xác định desired revision và live object

Thu thập:

- Source repository, path, target revision/commit và thời điểm controller lấy artifact.
- Manifest đã render sau Helm/Kustomize, không chỉ file template chưa xử lý.
- Object live, namespace, resourceVersion, generation, labels, managedFields.
- Trạng thái sync/health của GitOps và các sự kiện reconcile gần đây.
- Lịch sử PR/release, thao tác khẩn cấp và controller khác có thể thay field.

Các lệnh đọc ứng dụng:

~~~bash
kubectl -n orders get deployment payment-api -o yaml
kubectl -n orders describe deployment payment-api
kubectl -n orders get pods -l app=payment-api -o wide
kubectl -n orders get events --sort-by=.lastTimestamp
~~~

Nếu chỉ đọc live YAML mà không có desired revision tương ứng, không thể kết luận cái gì đang drift theo đúng policy.

### Bước 2 — Phân loại drift

Hỏi:

1. Có phải thay đổi `spec.image`, `env`, `resources`, selector hay permission quan trọng?
2. Có phải `status`/default field/hook/annotation do controller hợp lệ cập nhật?
3. HPA/VPA/operator/sidecar injector có được giao ownership không?
4. Thay đổi live xuất hiện do hotfix có chủ đích nhưng chưa ghi Git hay do thao tác không được phê duyệt?
5. Resource có liên quan PVC, PV, Namespace, CRD hoặc dữ liệu phải tránh prune không?
6. GitOps hiện đang tự heal hay chờ sync thủ công? Có nguy cơ đồng bộ lại sẽ undo hotfix không?

Một drift nhỏ ở annotation do controller hệ thống không nên được xử lý giống thay image production trái phép.

### Bước 3 — Đánh giá ảnh hưởng và chọn hướng xử lý

| Trường hợp | Hướng xử lý |
|---|---|
| Live change trái phép, Git là desired state đúng | Phê duyệt sync/reconcile về Git, kiểm tra rollout và SLI |
| Hotfix đúng nhưng chưa lưu Git | Đưa hotfix vào PR/commit/revision được phê duyệt; xác nhận controller dùng revision mới |
| Controller khác có quyền sở hữu field | Cập nhật ownership/ignore rules và manifest, không dùng force để giành field |
| Git desired state có lỗi | Sửa/revert nguồn Git trước khi tiếp tục reconcile; tránh tự heal về cấu hình lỗi |
| Resource bị xóa ngoài luồng | Đánh giá phục hồi từ Git và phụ thuộc (Secret/PVC/CRD) |
| Resource thừa và prune sẽ xóa | Kiểm tra ownership, data retention, backup và blast radius trước khi prune |
| Chưa xác định nguyên nhân | Tạm dừng áp dụng thay đổi nguy hiểm trong phạm vi nhỏ nhất được phép, thu thập bằng chứng |

### Bước 4 — Khôi phục source of truth

Với hotfix cần giữ:

~~~text
Điều tra và xác nhận hotfix
    → Ghi patch vào manifest/values/overlay
    → PR + review + validation
    → Merge vào branch/revision mà controller theo dõi
    → Controller fetch và reconcile
    → So sánh live/desired
    → Xác nhận rollout, health và SLI
~~~

Nếu GitOps đang liên tục ghi đè hotfix trước khi PR kịp merge, có thể cần tạm tắt self-heal/suspend reconciliation **ở Application/Kustomization cụ thể** theo runbook và quyền cho phép. Ghi thời điểm bắt đầu, người phê duyệt, điều kiện khôi phục; tránh quên bật lại khiến drift tồn tại lâu dài.

### Bước 5 — Xác nhận không còn drift gây hại

Sau reconcile:

- Revision thực tế bằng revision mong muốn.
- Diff của những field thuộc ownership GitOps không còn hoặc đã được giải thích.
- Deployment/StatefulSet đã Available/Ready; Pod không CrashLoopBackOff/ImagePullBackOff.
- Service/EndpointSlice, DNS, storage, NetworkPolicy và admission vẫn bình thường.
- Tỷ lệ lỗi/latency của ứng dụng nằm trong ngưỡng; các giao dịch quan trọng thành công.
- Không có controller liên tục ghi đè cùng field hoặc tạo vòng reconcile.
- Audit/incident record ghi lại nguyên nhân, tác động và điều chỉnh để tránh tái diễn.

Không dùng “OutOfSync → Synced” làm tiêu chí duy nhất để đóng incident.

## 11. GitOps và môi trường nhiều tầng: base, overlays và promotion

Một repository có thể được tổ chức như sau:

~~~text
k8s-config/
  apps/
    checkout/
      base/
        deployment.yaml
        service.yaml
        kustomization.yaml
      overlays/
        dev/
          kustomization.yaml
          replicas-patch.yaml
        staging/
          kustomization.yaml
          image-patch.yaml
        prod/
          kustomization.yaml
          resource-patch.yaml
  clusters/
    dev/
      apps.yaml
    prod/
      apps.yaml
~~~

Ý nghĩa:

- **Base** định nghĩa phần chung của một workload.
- **Overlay** chỉ định thay đổi theo môi trường như image digest, replicas, resource limits hoặc hostname.
- **Cluster entrypoint** chỉ rõ tập artifact/môi trường cần đối soát.

Đây là cấu trúc ví dụ; Kustomize hỗ trợ nhiều cách tổ chức. Không nhất thiết phải đặt mọi cluster trong một repository hoặc một branch.

### 11.1. Render phải tái lập được

Cùng commit và cùng context build nên cho kết quả ổn định. Nếu template tự lấy thời điểm hiện tại, random string, chart version không khóa hoặc tham chiếu image tag mutable như `latest`, mỗi vòng render có thể phát sinh khác biệt không có PR.

Các phương pháp hữu ích:

- Ghim image bằng digest hoặc version đã được kiểm soát.
- Ghim Helm chart version và quản lý values theo môi trường.
- Không template secret bằng dữ liệu biến đổi ngẫu nhiên trong mỗi vòng sync nếu không có thiết kế quản trị vòng đời phù hợp.
- Dùng CI validation để kiểm tra render, schema và policy trước merge.
- Lưu kết quả build/release revision để dễ kiểm toán và rollback.

### 11.2. Promotion: từ staging lên production

Một phương án an toàn:

1. Build và kiểm thử image trong CI.
2. Đóng băng version/image digest.
3. Merge desired manifest cho dev/staging qua PR.
4. Quan sát rollout, health và SLI.
5. Tạo PR promotion sửa tham chiếu version ở prod.
6. Reviewer kiểm tra diff và rủi ro prune/CRD/schema.
7. Merge prod theo cửa sổ và policy, để controller reconcile.
8. Kiểm chứng production độc lập với kết quả “Synced”.

GitOps kiểm soát **cách thay đổi được áp dụng**, không tự bảo đảm phiên bản ứng dụng không có bug. Rollout strategy, readiness, graceful shutdown và khả năng rollback dữ liệu vẫn là phần cần thiết.

## 12. Bí mật, quyền truy cập và an toàn chuỗi cung ứng

### 12.1. Không commit Secret plaintext

File `Secret` dạng YAML có trường `data` base64; base64 không phải mã hóa bí mật. Nếu commit Secret thật vào Git, những người có quyền repo hoặc lịch sử commit có thể đọc và giải mã.

Các cách tiếp cận có thể gồm:

- External Secrets Operator tham chiếu Secret từ hệ thống quản lý bí mật.
- SOPS hoặc cơ chế mã hóa secret trong Git với key management và quyền giải mã được kiểm soát.
- Secret manager/KMS của cloud và workload identity.
- Sealed Secrets hoặc cơ chế tương đương, với kế hoạch backup và key rotation.

Chọn cách nào tùy threat model và vận hành. **Không mặc định GitOps controller cần quyền đọc plaintext Secret của mọi namespace**, và không ghi Secret vào diff/log/PR preview.

### 12.2. Tách quyền commit và quyền apply

Các vai trò thường khác nhau:

| Vai trò | Quyền điển hình | Nguy cơ nếu cấp quá rộng |
|---|---|---|
| Developer | Tạo PR thay cấu hình service | Có thể thay policy hoặc tạo resource có quyền cao nếu không review |
| Reviewer/approver | Phê duyệt thay đổi vào nhánh triển khai | Sai sót review ảnh hưởng production |
| CI | Build/test/render/scan artifact | Credential CI bị lộ có thể sửa nguồn |
| GitOps controller | Đọc desired source và apply resource trong phạm vi | Token/controller compromise có thể sửa nhiều workload |
| Cluster admin | Quản lý CRD, RBAC, control plane, emergency actions | Blast radius rất lớn |
| Incident responder | Break-glass theo quy trình có audit | Hotfix không lưu Git dễ bị ghi đè hoặc bỏ quên |

Kết hợp branch protection, signed commits/artifacts nếu phù hợp, policy-as-code, RBAC, network policy và các cơ chế admission. Git review có giá trị nhưng **không thay cho kiểm soát cấp quyền Kubernetes**.

### 12.3. Audit thay đổi ngoài luồng

Nguồn bằng chứng cần xem:

- Git commit/PR/review history.
- GitOps events, sync history và controller logs.
- Kubernetes API audit logs để xác định user/service account, verb và resource tại thời điểm thay đổi.
- ManagedFields để hiểu field manager hiện tại, nhưng không coi là lịch sử đầy đủ.
- Cloud provider audit logs khi thay đổi hạ tầng ngoài Kubernetes.

Nếu môi trường không bật API auditing từ trước, có thể không có đủ dữ liệu để xác định người thay đổi. Không suy diễn actor chỉ dựa vào `manager: kubectl`.

## 13. Những loại resource cần đặc biệt cẩn trọng khi prune/rollback

| Resource | Điều cần kiểm tra trước khi xóa/rollback |
|---|---|
| Namespace | Xóa Namespace có thể xóa hàng loạt tài nguyên namespaced, tạo ảnh hưởng lớn |
| CRD | Xóa CRD có thể xóa mọi custom resource thuộc kind trên cluster |
| Custom resource của Operator | Finalizer, external resource và dữ liệu thực tế do Operator quản lý |
| PVC/PV | Reclaim policy, snapshot/backup, dynamic provisioning, dữ liệu DB |
| StatefulSet | Identity, thứ tự rollout, volume, readiness, replication/quorum |
| Secret | Credentials/keys có được quản lý ngoài Git, rotation và giải mã được không |
| RBAC | Có khóa mất quyền controller hoặc người khôi phục không |
| NetworkPolicy | Có chặn DNS, API, storage hoặc ingress không |
| Ingress/Gateway | Có làm mất đường vào công khai hoặc TLS không |
| Service LoadBalancer | Có thay đổi địa chỉ ngoài cluster, DNS hoặc cloud resource không |
| Jobs và hooks | Có side effect hoặc dữ liệu nghiệp vụ không thể lặp lại không |

**Rollback manifest không tự rollback database schema hoặc dữ liệu.** Ví dụ app v2 đã migrate bảng sang schema v2, revert image về v1 có thể làm v1 không tương thích. Cần có chiến lược backward-compatible migration và phương án khôi phục dữ liệu riêng.

## 14. Bài thực hành: mô phỏng GitOps và thay đổi ngoài luồng

**Mục tiêu:** quan sát desired state, thay đổi thủ công, diff và vòng áp dụng lại trên một resource vô hại. Lab này dùng `ConfigMap` trong namespace riêng, không yêu cầu Argo CD/Flux đang chạy và không thao tác Pod/Secret production.

**Giới hạn:** đây là **mô phỏng reconciliation thủ công** bằng `kubectl apply`, không phải chứng minh một GitOps controller cụ thể có tự-heal hay không.

### 14.1. Chuẩn bị manifest trong thư mục thực hành

Tạo file `lab-gitops.yaml` với nội dung:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-gitops
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: lab-gitops
data:
  APP_MODE: stable
  LOG_LEVEL: info
~~~

Không đưa Secret thật vào lab. Nếu namespace `lab-gitops` đã tồn tại và chứa tài nguyên do nhóm khác sở hữu, **không sử dụng**; chọn một namespace lab riêng được phép tạo để tránh tác động ngoài phạm vi.

### 14.2. Áp dụng desired state lần đầu

~~~bash
kubectl apply -f lab-gitops.yaml
kubectl -n lab-gitops get configmap app-settings -o yaml
kubectl -n lab-gitops get configmap app-settings \
  -o jsonpath='{.data.APP_MODE}{"\n"}'
~~~

Kỳ vọng: `APP_MODE=stable`. Trong một hệ thống GitOps thực, manifest tương tự được lưu tại commit được quản lý và controller sẽ áp dụng thay bạn.

### 14.3. Thực hiện thay đổi ngoài luồng chỉ trong lab

~~~bash
kubectl -n lab-gitops patch configmap app-settings \
  --type=merge \
  -p '{"data":{"APP_MODE":"debug"}}'
kubectl -n lab-gitops get configmap app-settings \
  -o jsonpath='{.data.APP_MODE}{"\n"}'
~~~

Kỳ vọng: live state trở thành `debug` trong khi manifest `lab-gitops.yaml` vẫn muốn `stable`.

**Lưu ý shell:** mẫu quoting `-p '{"data":{"APP_MODE":"debug"}}'` phù hợp với shell Unix phổ biến; trong PowerShell/Windows cần escape JSON theo quy tắc shell hoặc dùng patch file/tùy chọn `--patch-file` của phiên bản kubectl tương thích. Mục đích lab là thay đổi giá trị trong ConfigMap, không kiểm tra cú pháp quote giữa các shell.

### 14.4. Quan sát drift

~~~bash
kubectl diff -f lab-gitops.yaml
kubectl -n lab-gitops get configmap app-settings -o yaml
~~~

Đọc phần diff của `APP_MODE` và bỏ qua khác biệt metadata mặc định nếu chúng không thuộc desired state. Với lệnh `kubectl diff`, exit code `1` thường là “có diff” và là kết quả mong đợi trong bước này.

Nếu diff báo lỗi API/RBAC hoặc render, cần phân biệt với “có drift”. Không áp dụng một manifest chưa kiểm tra vào cluster đang có tài nguyên tên trùng ngoài lab.

### 14.5. Mô phỏng reconcile về desired state

~~~bash
kubectl apply -f lab-gitops.yaml
kubectl -n lab-gitops get configmap app-settings \
  -o jsonpath='{.data.APP_MODE}{"\n"}'
kubectl diff -f lab-gitops.yaml
~~~

Kỳ vọng: sau apply, giá trị là `stable`; diff không còn thay đổi có ý nghĩa thuộc phạm vi khai báo.

Đây là diễn giải cơ bản của GitOps reconcile: nguồn mong muốn không thay đổi, live bị chỉnh ngoài luồng, sau đó controller (ở lab là người chạy `kubectl apply`) áp lại cấu hình mong muốn.

**Giới hạn cần nhớ:** với các tài nguyên phức tạp, một thay đổi ngoài luồng có thể tác động field khác owner, admission webhook hoặc apply conflicts; việc apply lại không phải lúc nào cũng ghi đè mọi field. Cần đọc live state và thông báo apply cụ thể.

### 14.6. Mô phỏng thay đổi có chủ đích qua nguồn manifest

Giờ sửa **file lab-gitops.yaml** (tương đương tạo PR rồi merge) để:

~~~yaml
data:
  APP_MODE: stable
  LOG_LEVEL: debug
~~~

Áp lại:

~~~bash
kubectl apply -f lab-gitops.yaml
kubectl -n lab-gitops get configmap app-settings -o yaml
kubectl diff -f lab-gitops.yaml
~~~

Lần này live thay đổi **theo nguồn mong muốn**, không phải drift. So sánh với bước 14.3: hai hành động cùng có thể làm ConfigMap thay đổi, nhưng chỉ một hành động làm thay đổi desired state có phiên bản/phê duyệt.

Trong lab đơn giản này, file trên máy chưa được commit Git. Nếu muốn làm bài GitOps đầy đủ, tạo commit trong một repository thử nghiệm và dùng môi trường Argo CD/Flux đã được tổ chức cấp quyền; không gắn thử nghiệm với repo triển khai production.

### 14.7. Dọn dẹp

Khi đã xác nhận namespace được tạo riêng cho lab và không có tài nguyên khác cần giữ:

~~~bash
kubectl delete namespace lab-gitops
~~~

Không xóa namespace có ứng dụng thật hoặc đang được một GitOps controller khác sở hữu. Nếu GitOps thực đang quản lý namespace lab, controller có thể tạo lại tài nguyên sau khi bạn xóa; phải xóa desired source/hoặc suspend theo đúng quy trình của môi trường thử nghiệm trước.

### 14.8. Tiêu chí hoàn thành

- Giải thích được khác nhau giữa sửa live object và sửa desired manifest.
- Thấy `kubectl diff` phát hiện thay đổi `APP_MODE` khi manifest khác live.
- Hiểu vì sao apply lại manifest có thể đưa giá trị trở về `stable`.
- Phân biệt công cụ reconcile thực tế với phép mô phỏng thủ công.
- Biết vì sao phải xác định field owner trước khi tự-heal hoặc force-conflicts.
- Nêu được quy trình đưa hotfix hợp lệ thành PR/commit và kiểm chứng rollout.

## 15. Ví dụ incident: một bản vá đúng bị controller hoàn tác

### 15.1. Timeline giả định

~~~text
14:00  Git prod khai báo checkout-api image v1.8.3, replicas=3.
14:03  Người trực sửa image trực tiếp lên v1.8.4 để xử lý lỗi nghiêm trọng.
14:04  Pods mới chạy v1.8.4, tỷ lệ lỗi giảm.
14:05  GitOps self-heal nhận thấy live image khác Git và áp v1.8.3.
14:07  Lỗi quay lại; người trực tiếp tục patch v1.8.4.
14:08  GitOps áp v1.8.3 lần nữa: tạo vòng lặp rollout.
~~~

Sự cố gốc không nhất thiết do GitOps hỏng. Controller đang thực hiện đúng policy đã cấu hình: đưa live về Git. Vấn đề là **quy trình hotfix không phối hợp với nguồn chân lý**.

### 15.2. Cách xử lý đúng

1. Dừng việc patch qua lại khi chưa biết cơ chế sync; xác nhận Application/Kustomization và policy ownership.
2. Nếu cần bảo vệ hotfix ngay, tạm ngừng self-heal/reconcile đúng phạm vi theo runbook được phê duyệt.
3. Tạo PR thay image về `v1.8.4` hoặc sửa cấu hình nguồn theo quyết định incident.
4. Review/merge và xác nhận desired revision đã được controller tải.
5. Re-enable reconciliation nếu đã suspend.
6. Quan sát Deployment rollout, Pod Ready và SLI để khẳng định không còn lặp rollout.
7. Cập nhật quy trình break-glass: ai có quyền làm gì, cách đưa hotfix trở lại Git và cách phát hiện controller ghi đè.

Trường hợp Git hiện đang đúng nhưng live bị thay đổi trái phép, hành động có thể là áp Git lại và audit. Quyết định phải dựa vào sự thật về lỗi, không phải ưu tiên Git hoặc live một cách máy móc.

## 16. Những lỗi hay gặp trong GitOps và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Git đã merge nhưng cluster không thay đổi | Controller không theo dõi đúng branch/path, fetch lỗi, suspend, sync cần approval | Kiểm tra revision, source conditions, controller logs và sync policy |
| Live bị hoàn tác sau `kubectl edit` | Self-heal/reconcile đang cưỡng chế field Git quản lý | Đưa thay đổi vào nguồn hoặc suspend có kiểm soát |
| Application báo Synced nhưng Pod không Ready | Image pull, Secret, scheduling, config hoặc probe lỗi | Kiểm tra child resources, readiness, Events và SLI |
| OutOfSync liên tục nhưng không thay đổi có ý nghĩa | Defaulting, mutating webhook, field động, render không ổn định | Phân tích diff và ownership; ignore có phạm vi khi thích hợp |
| Flux/Argo sync báo API conflict | SSA ownership, immutable field, admission hoặc webhook | Đọc thông báo; sửa contract hoặc kế hoạch migration, không force tùy tiện |
| HPA và GitOps cùng thay replicas | Hai nguồn desired state cho một field | Chọn owner, cập nhật manifest/ignore policy |
| Resource không còn Git nhưng còn trên cluster | Prune tắt, ownership khác hoặc reconcile chưa chạy | Xác định chính sách xóa và rủi ro dữ liệu |
| Resource bị xóa ngoài ý muốn sau sync | Prune và thay đổi desired set, render path/selector sai | Dừng thay đổi tiếp, khôi phục theo runbook, kiểm tra ownership |
| Nhiều controller sửa cùng annotation | Field ownership chưa thống nhất | Quy định field owner, sử dụng managedFields và audit |
| Diff hiển thị Secret | Pipeline/logging lộ dữ liệu nhạy cảm | Ẩn/mã hóa dữ liệu, điều chỉnh quyền và quy trình |
| Controller không đọc được Git | Credential, network, repository permission hoặc TLS | Kiểm tra source status và quyền truy cập |
| Controller không apply được resource | Kubernetes RBAC, CRD thiếu, quota, policy, webhook | Đọc Events, audit, controller logs, API response |
| Rollback Git nhưng database vẫn phiên bản mới | Schema/data không được rollback tự động | Thiết kế rollback/migration tương thích và backup dữ liệu |
| Hotfix đã merge mà GitOps tiếp tục dùng image cũ | Sai revision/path, cache, pinned artifact, Helm values khác | Kiểm tra manifest render thực và revision đang triển khai |

## 17. Kiểm soát thay đổi và phương án khẩn cấp

### 17.1. Đường thay đổi chuẩn

~~~mermaid
flowchart LR
    F["Change request"] --> P["Pull request"]
    P --> V["Validate schema,<br/>policy, render, tests"]
    V --> A["Approval / merge"]
    A --> G["Git revision"]
    G --> R["GitOps sync / reconcile"]
    R --> H["Health, SLI, audit"]
~~~

Các guardrail gợi ý:

1. Review bắt buộc cho production, không tự merge vào branch triển khai.
2. CI kiểm tra schema, policy, manifest render và khả năng tương thích version.
3. Ghim image digest/chart version, đảm bảo artifact có thể tái lập.
4. Tách account quản lý môi trường và giới hạn quyền deploy.
5. Chia nhỏ blast radius theo Application/Kustomization, namespace hoặc cluster.
6. Có policy prune, sync waves/order và health checks phù hợp.
7. Theo dõi controller errors, backlog, drift, số lần sync và rollback.
8. Có RPO/RTO cùng backup độc lập cho PVC/database/secret keys.

### 17.2. Break-glass không đồng nghĩa bỏ GitOps vĩnh viễn

Trong outage nghiêm trọng, người có quyền có thể phải sửa trực tiếp để cứu dịch vụ. Nhưng cần quy trình:

- Ghi nhận lý do, người thực hiện, thời điểm, phạm vi và kết quả.
- Biết controller nào có thể hoàn tác.
- Nếu cần suspend, đặt thời hạn và người chịu trách nhiệm bật lại.
- Chuyển thay đổi thành PR hoặc một commit hợp lệ ngay khi an toàn.
- Đối chiếu Git/live và khôi phục vòng reconcile.
- Kiểm tra SLI, audit, permission và mọi khác biệt còn lại sau incident.

Cách làm này giúp bảo toàn tính ứng biến của vận hành mà không đánh mất khả năng kiểm toán và trạng thái mong muốn dài hạn.

## 18. Thực hành với các tài nguyên có nhiều controller

### 18.1. GitOps và HPA

Lý tưởng là Git quản lý HPA policy như `minReplicas`, `maxReplicas` và metrics targets; HPA điều chỉnh scale thực tế. Khi quyết định field ownership, xem cả Deployment rollout, `kubectl apply` và hành vi lần tạo đầu.

Đừng mặc định một `ignoreDifferences` hẹp luôn giải quyết được tất cả trường hợp cập nhật replicas ở cả diff và apply. Cần thử cả:

- First apply khi Deployment chưa tồn tại.
- HPA tăng/giảm replicas.
- Thay image nhưng không thay autoscaling policy.
- Rollback image hoặc thay đổi HPA specification.
- Controller khởi động lại và resource adoption.

### 18.2. GitOps và Operator

Một Operator có thể nhận CR do GitOps quản lý:

~~~yaml
apiVersion: database.example.org/v1alpha1
kind: DatabaseCluster
metadata:
  name: orders-db
  namespace: orders
spec:
  instances: 3
  storageSize: 100Gi
~~~

GitOps nên quản lý **custom resource có thẩm quyền**; Operator quản lý StatefulSet, Service, Secret hoặc PVC con theo contract của nó. Nếu GitOps đồng thời khai báo thủ công toàn bộ resource con, hai controller có thể xung đột.

Ngoài ra, hãy kiểm tra chính sách delete của Operator: prune CR có thể kéo theo finalizer cleanup hoặc xóa dữ liệu bên ngoài. **Không xem mọi CR của Operator là an toàn để prune tự động**.

### 18.3. GitOps và webhook

Mutating webhook có thể inject sidecar, đặt securityContext, thay annotation hoặc thêm default. Nếu GitOps diff không hiểu đó là thay đổi được phép, Application có thể OutOfSync liên tục.

Không giải quyết bằng cách bỏ qua `spec.template` toàn bộ. Xác định chính xác field do webhook quản lý, hiệu lực của defaulting và cách GitOps/controller áp dụng các field ấy trong những lần sync sau.

## 19. Tự kiểm tra bằng tình huống

**Tình huống A — OutOfSync nhưng ứng dụng khỏe:** Deployment có `status.availableReplicas=3`, Git không lưu `status`. Công cụ hiển thị bản YAML khác nhau.

**Phân tích:** không được kết luận `status` là drift cần sửa chỉ vì khác text. Cần dùng cơ chế diff đúng semantics, bỏ qua observed status được controller quản lý.

**Tình huống B — Replica nhảy 3 ↔ 6:** Git khai báo `replicas: 3`, HPA muốn 6, GitOps tự apply lại 3 theo chu kỳ.

**Phân tích:** ownership của `spec.replicas` xung đột. Chọn nguồn điều khiển và điều chỉnh manifest/policy theo thiết kế autoscaling.

**Tình huống C — Bật prune rồi PVC biến mất:** Một người xóa resource khỏi thư mục Git để “dọn manifest”.

**Phân tích:** prune là hành động có thể xóa object thực, với rủi ro storage/dữ liệu. Cần inventory, protection, backup và quy trình approval trước khi bật.

**Tình huống D — Git đã merge nhưng cluster vẫn image cũ:** Application đang theo dõi branch `release` trong khi PR merge vào `main`.

**Phân tích:** source of truth mà controller thực sự theo dõi chưa đổi. Kiểm tra target revision, path, render và sync status.

**Tình huống E — Hotfix bị tự hoàn tác:** Kỹ sư patch live image mới, Argo CD có selfHeal, Git vẫn image cũ.

**Phân tích:** cập nhật source-of-truth và điều phối với self-heal; không patch lặp mãi.

**Tình huống F — Argo CD Synced nhưng Pod Pending:** Tất cả manifest đã áp dụng, nhưng scheduler báo thiếu CPU.

**Phân tích:** GitOps sync và runtime health là hai tầng khác nhau. Điều tra scheduling/capacity/PDB, không chỉ xem Application status.

**Tình huống G — Flux SSA báo conflict:** Một manager khác sở hữu field mà Kustomization muốn apply.

**Phân tích:** xem managedFields và hợp đồng ownership, không dùng force-conflicts trước khi xác nhận tác động.

**Tình huống H — Rollback commit nhưng database lỗi:** App v2 đã chạy migration không tương thích với v1; revert image về v1.

**Phân tích:** rollback Git không rollback dữ liệu hoặc schema. Cần chiến lược migration backward-compatible, backup/PITR và restore test.

**Tình huống I — Resource được tạo ngoài Git:** Một operator tạo Service do CR trong Git yêu cầu; Service không hiện trong nguồn Git.

**Phân tích:** Service có thể là tài nguyên con hợp lệ do Operator quản lý, không nên lập tức thêm vào Git rồi chiếm ownership.

**Tình huống J — Disable sync để cứu incident:** Người trực tạm suspend reconcile nhưng quên bật lại sau khi sửa.

**Phân tích:** drift có thể tồn tại vô thời hạn. Runbook phải có hạn hoàn tất, người chịu trách nhiệm và kiểm tra khôi phục reconciliation.

## 20. Checklist trước khi triển khai GitOps hoặc bật self-heal

### A. Desired state

- [ ] Đã xác định đúng repository, revision, path và công cụ render.
- [ ] Manifest tái lập được, image/chart version được kiểm soát.
- [ ] Có review/CI validation và người chịu trách nhiệm phê duyệt.
- [ ] Secret được bảo vệ, không tồn tại plaintext trong Git không an toàn.
- [ ] Có chiến lược quản lý nhiều môi trường/cluster và promotion.

### B. Ownership và reconciliation

- [ ] Đã phân loại các field do GitOps, HPA, Operator, webhook và built-in controller quản lý.
- [ ] Không có controller cạnh tranh trên những field quan trọng.
- [ ] Đã chọn detect-only, manual sync, auto sync và self-heal có chủ đích.
- [ ] Có policy prune bảo vệ Namespace, PVC, CRD, CR và dữ liệu quan trọng.
- [ ] Có kế hoạch adoption/migration nếu chuyển từ Helm/kubectl sang GitOps.
- [ ] Đã hiểu cơ chế retry, backoff và giới hạn tải Kubernetes API.
- [ ] Đã kiểm thử first apply, drift, controller restart và resource deletion.

### C. Vận hành

- [ ] Có dashboard cho source revision, reconcile errors, sync/health và drift.
- [ ] Có API audit hoặc log thay đổi ngoài luồng ở mức phù hợp.
- [ ] Có runbook xử lý hotfix, suspend/resume và rollback.
- [ ] Có health checks/readiness cùng SLI ứng dụng để kết luận thành công.
- [ ] Có backup/restore riêng cho database, PV, Secret và external systems.
- [ ] Có giới hạn quyền GitOps controller và quy trình bảo vệ branch/repository.
- [ ] Có cảnh báo khi một Application/Kustomization bị suspend quá lâu.

## 21. Nguyên tắc cần nhớ

1. **GitOps quản lý vòng đời cấu hình triển khai bằng vòng đối soát liên tục.** Nó bổ sung controller bên trên các controller Kubernetes, không thay thế chúng.
2. **Desired state và live state là hai khái niệm khác nhau.** Git là nguồn thẩm quyền trong phạm vi đã thỏa thuận; cluster chứa cả spec và status động.
3. **Drift phải được hiểu theo ownership.** Status, defaulting, HPA, Operator hoặc webhook có thể tạo khác biệt hợp lệ.
4. **Detect, sync, self-heal, prune là các quyết định riêng.** Không suy từ việc có GitOps rằng mọi drift sẽ được sửa và mọi object thừa sẽ bị xóa.
5. **Server-Side Apply và managedFields giúp hiểu tranh chấp field**, nhưng không thay thế Git audit, RBAC và hợp đồng giữa các controller.
6. **Hotfix ngoài luồng cần quay lại nguồn chân lý.** Khi phải suspend reconcile, phải có thời hạn và cách bật lại an toàn.
7. **Rollback manifest không khôi phục dữ liệu ứng dụng.** Đặc biệt cẩn thận với PVC, CRD, operator và database migration.
8. **Kết luận thành công bằng cả sync và sức khỏe dịch vụ.** Manifest giống Git chưa đủ nếu Pod, storage, networking hoặc nghiệp vụ đang lỗi.
9. **Vận hành an toàn đòi hỏi có kiểm chứng và giới hạn tác động.** Kiểm soát quyền, review PR, chia phạm vi reconcile, quan sát SLI và chuẩn bị rollback/restore.

Mô hình tư duy cuối cùng: **Git lưu trạng thái mong muốn đã được phê duyệt → GitOps controller đọc, so sánh và đối soát → Kubernetes controllers hiện thực hóa workload → hệ thống quan sát xác nhận trạng thái thực và trải nghiệm người dùng**. Khi phát hiện thay đổi ngoài luồng, hãy xác minh owner và ý đồ trước khi sửa; sau đó đưa hệ thống trở về một nguồn chân lý rõ ràng, nhất quán và có thể kiểm toán.
