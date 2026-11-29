# kube-controller-manager cùng các vòng điều khiển tài nguyên

Kubernetes vận hành theo **trạng thái mong muốn** (desired state): người dùng khai báo hệ thống cần có gì, còn các thành phần trong cluster liên tục quan sát thực tế và đưa hệ thống tiến gần đến trạng thái đó. `kube-controller-manager` là một thành phần cốt lõi của control plane, chạy nhiều **controller** chịu trách nhiệm thực hiện công việc điều hòa này.

Bài học thuộc chương **Kiến trúc cụm**. Sau khi học, bạn có thể:

- Giải thích vị trí và trách nhiệm của `kube-controller-manager` trong cluster; phân biệt nó với `kube-apiserver`, `kube-scheduler` và `kubelet`.
- Mô tả chính xác một **vòng điều khiển** (control loop/reconciliation loop), từ sự kiện thay đổi tài nguyên đến hành động cập nhật qua API.
- Theo dấu quan hệ giữa `Deployment`, `ReplicaSet`, `Pod` và những controller liên quan.
- Nhận biết các controller cho node, workload, namespace, lưu trữ, networking và autoscaling.
- Dùng `kubectl` để kiểm tra `spec`, `status`, `ownerReferences`, sự kiện và dấu hiệu controller chưa hội tụ.
- Phân tích sự cố theo ranh giới trách nhiệm, tránh sửa trực tiếp những tài nguyên đang được controller khác quản lý.

## 1. kube-controller-manager đứng ở đâu trong kiến trúc cụm?

Control plane của Kubernetes gồm nhiều thành phần phối hợp với nhau. `kube-controller-manager` là tiến trình tập hợp nhiều controller có nhiệm vụ theo dõi tài nguyên qua **Kubernetes API** và thực hiện các thay đổi cần thiết để duy trì hoặc tiến đến trạng thái mong muốn.

| Thành phần | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| `kube-apiserver` | Cổng đọc/ghi API, xác thực, phân quyền, admission và giao tiếp với kho dữ liệu cluster | Nhận khai báo `Deployment` có 3 replica |
| `etcd` | Lưu trữ bền vững trạng thái tài nguyên của cluster | Lưu bản ghi của `Deployment`, `ReplicaSet`, `Pod` |
| **`kube-controller-manager`** | Chạy các controller để điều hòa tài nguyên qua API | Tạo `ReplicaSet` cho `Deployment`, duy trì số `Pod` qua ReplicaSet controller |
| `kube-scheduler` | Chọn node phù hợp cho `Pod` chưa được gán node | Gán Pod vào một worker node |
| `kubelet` | Đảm bảo container trên node chạy theo PodSpec và báo trạng thái | Khởi chạy container, báo Pod Ready/NotReady |
| CNI, `kube-proxy` hoặc dataplane tương đương | Thực thi kết nối mạng và chuyển tiếp lưu lượng theo cơ chế triển khai của cluster | Đưa traffic Service tới các Pod đích |

Điểm cần phân biệt: **controller quyết định cần tạo/cập nhật/xóa đối tượng API nào**, còn scheduler quyết định Pod chạy trên node nào và kubelet thực thi container tại node đó. `kube-controller-manager` không tự chạy container, không trực tiếp xếp lịch Pod và không ghi thẳng vào `etcd`.

Một cụm điển hình có luồng điều phối như sau:

~~~mermaid
flowchart TB
    U["Người dùng / CI-CD / GitOps"] -->|"Gửi trạng thái mong muốn"| API["kube-apiserver"]
    API <-->|"Lưu / đọc trạng thái"| ETCD[("etcd")]
    subgraph KCM["kube-controller-manager"]
        DC["Deployment controller"]
        RC["ReplicaSet controller"]
        O["Các controller khác"]
    end
    API -->|"Watch Deployment"| DC
    DC -->|"Tạo / cập nhật ReplicaSet"| API
    API -->|"Watch ReplicaSet và Pod"| RC
    RC -->|"Tạo / xóa Pod"| API
    API <-->|"Đọc / cập nhật các tài nguyên khác"| O
    API -->|"Pod chưa được gán node"| S["kube-scheduler"]
    S -->|"Binding / gán node"| API
    API -->|"Pod đã gán node"| K["kubelet trên node"]
    K -->|"Cập nhật Pod status"| API
~~~

Sơ đồ thể hiện **luồng logic**, không có nghĩa API server chủ động gửi một thông điệp riêng đến từng controller. Trong thực tế, controller dùng cơ chế `list/watch` và cache để nhận biết thay đổi từ API server.

### Phân biệt với cloud-controller-manager

Trong cluster tích hợp nhà cung cấp cloud, nhiều vòng điều khiển liên quan hạ tầng cloud, chẳng hạn quản lý node từ cloud, route hoặc LoadBalancer, có thể chạy trong **`cloud-controller-manager`**. Các controller đó không mặc nhiên nằm trong `kube-controller-manager` của mọi cluster. Vai trò cụ thể tùy phiên bản, bản phân phối Kubernetes và cloud provider.

## 2. Bản chất của vòng điều khiển: quan sát, so sánh, điều hòa

Một controller thường thực hiện chu trình:

1. **Quan sát (observe):** đọc tài nguyên liên quan từ API hoặc từ bộ nhớ cache đồng bộ với API.
2. **So sánh (diff):** xác định chênh lệch giữa trạng thái mong muốn và trạng thái đang quan sát.
3. **Điều hòa (reconcile):** gửi yêu cầu tạo, cập nhật hoặc xóa đối tượng qua API để giảm chênh lệch.
4. **Lặp lại:** xử lý sự kiện tiếp theo, thử lại khi lỗi hoặc tái kiểm tra theo cơ chế của controller.

Ví dụ, `ReplicaSet` có `spec.replicas: 3` nhưng chỉ còn hai Pod hoạt động hợp lệ. ReplicaSet controller quan sát thiếu một Pod và tạo thêm Pod mới. Nếu có đúng ba Pod phù hợp và không cần cập nhật gì, vòng điều khiển có thể kết thúc **mà không thực hiện thay đổi**.

### spec và status khác nhau như thế nào?

| Trường | Ý nghĩa | Ai thường cập nhật? |
| --- | --- | --- |
| `metadata` | Tên, namespace, labels, annotations, UID, generation, ownerReferences… | Người dùng và nhiều thành phần hệ thống |
| `spec` | Trạng thái hoặc cấu hình **mong muốn** | Người dùng, GitOps hoặc controller cấp trên; đôi khi HPA cập nhật số replica qua Scale API |
| `status` | Thông tin **quan sát được** và tiến trình thực hiện | Controller hoặc thành phần hệ thống chịu trách nhiệm |

Không phải mọi tài nguyên đều có đầy đủ `spec` và `status` giống nhau; hãy xem định nghĩa API của từng loại tài nguyên. Với các workload phổ biến, việc đọc đồng thời `spec` và `status` là nền tảng để chẩn đoán.

Ví dụ với Deployment:

- `spec.replicas = 3`: người dùng muốn ba replica.
- `status.replicas = 3`: controller đang ghi nhận ba Pod tương ứng.
- `status.readyReplicas = 2`: chỉ hai Pod đã vượt qua điều kiện Ready.
- `status.availableReplicas = 2`: hai Pod đã đáp ứng điều kiện Available (có xét `minReadySeconds` nếu được cấu hình).

**Có đủ đối tượng Pod không đồng nghĩa ứng dụng sẵn sàng phục vụ.** Một Pod có thể tồn tại nhưng Pending, ImagePullBackOff, CrashLoopBackOff hoặc chưa Ready.

### Vòng lặp phải chịu được việc chạy lại

Controller được thiết kế dựa trên một số tính chất:

- **Idempotency:** chạy `reconcile` nhiều lần với cùng trạng thái không được tạo hàng loạt tài nguyên trùng lặp.
- **Eventual consistency:** hệ thống có thể cần thời gian để hội tụ; thay đổi thường không có hiệu lực tức thời.
- **Level-based reconciliation:** quyết định dựa trên trạng thái hiện tại, không phụ thuộc tuyệt đối vào việc đã nhận đủ mọi sự kiện trung gian.
- **Retry và rate limiting:** lỗi tạm thời, API timeout hoặc xung đột khi cập nhật thường dẫn đến đưa khóa tài nguyên trở lại hàng đợi và thử lại theo giới hạn.
- **Optimistic concurrency:** `metadata.resourceVersion` giúp phát hiện cập nhật cạnh tranh; controller cần đọc lại trạng thái và tính toán lại thay vì ghi đè tùy tiện.

Pseudocode dưới đây mô tả ý tưởng chung, **không phải mã nguồn chính thức** của Kubernetes:

~~~text
Khi nhận sự kiện thay đổi Deployment:
    đưa khóa namespace/name vào workqueue

Với mỗi khóa được lấy từ workqueue:
    đọc trạng thái Deployment hiện tại
    nếu đối tượng không còn tồn tại:
        xử lý dọn dẹp cần thiết rồi kết thúc
    tìm các ReplicaSet thuộc Deployment
    tính thay đổi cần thiết theo spec, chiến lược rollout và trạng thái hiện tại
    gửi yêu cầu cập nhật ReplicaSet/Deployment status qua API
    nếu gặp lỗi tạm thời hoặc resourceVersion conflict:
        lên lịch thử lại
    nếu thành công:
        chờ sự kiện tiếp theo hoặc thời điểm cần tái kiểm tra
~~~

Trong các controller thực tế, **shared informer**, cache và `workqueue` giúp tránh liên tục quét toàn bộ cluster. Sự kiện watch thường **kích hoạt việc xếp hàng**, chứ không có nghĩa controller chỉ hành động một lần duy nhất cho mỗi sự kiện. Đừng giả định mọi sự kiện đều đến đúng một lần hoặc luôn theo một chuỗi thời gian đơn giản.

### generation và observedGeneration

Với Deployment, `metadata.generation` biểu thị phiên bản mong muốn của đối tượng sau những thay đổi có liên quan đến `spec`. `status.observedGeneration` cho biết thế hệ cấu hình mà Deployment controller đã quan sát/xử lý. Khi `observedGeneration` còn thấp hơn `generation`, kết quả `status` có thể chưa phản ánh cấu hình mới nhất.

**Lưu ý:** `observedGeneration` bắt kịp `generation` chỉ thể hiện controller đã quan sát phiên bản đó, **không chứng minh toàn bộ Pod đã Ready**. Cần đọc thêm conditions, replicas và kết quả rollout.

## 3. Các controller chính và tài nguyên chúng điều hòa

Trong Kubernetes upstream, một tiến trình `kube-controller-manager` chạy nhiều controller độc lập về logic. Không nên hiểu đây là một vòng lặp duy nhất xử lý mọi loại đối tượng theo cùng quy tắc.

| Controller / nhóm controller | Quan sát và điều hòa | Cách nhận biết trong thực tế |
| --- | --- | --- |
| **Deployment controller** | Đảm bảo các ReplicaSet phù hợp với chiến lược cập nhật Deployment | Deployment thay đổi template → tạo/điều chỉnh ReplicaSet cho bản mới và cũ |
| **ReplicaSet controller** | Đảm bảo số Pod hợp lệ khớp `spec.replicas` của ReplicaSet | Pod bị xóa → tạo Pod thay thế |
| **StatefulSet controller** | Điều phối Pod có tên/identity ổn định, thứ tự tạo/xóa/cập nhật và template của PVC khi áp dụng | `web-0`, `web-1` với danh tính cố định |
| **DaemonSet controller** | Duy trì Pod trên các node đủ điều kiện | Agent log/monitoring chạy theo node |
| **Job controller** | Theo dõi số lần hoàn thành, các Pod chạy tác vụ và chính sách retry/backoff | Batch Job hoàn thành hoặc thất bại |
| **CronJob controller** | Tạo Job theo lịch và chính sách cho phép | Job định kỳ theo `schedule` |
| **Node lifecycle / taint-related controllers** | Theo dõi tình trạng node, cập nhật trạng thái/taint và các hành động xử lý Pod theo quy tắc tương ứng | Node mất liên lạc, Pod có thể bị ảnh hưởng bởi `NoExecute` taint |
| **Namespace controller** | Thực hiện tiến trình dọn tài nguyên khi xóa namespace | Namespace ở trạng thái `Terminating` |
| **Garbage collector** | Thu gom đối tượng phụ thuộc dựa vào `ownerReferences` và chính sách xóa | ReplicaSet/Pod phụ thuộc được dọn khi xóa owner |
| **PersistentVolume controller** | Điều hòa liên kết PV/PVC và các trạng thái vòng đời lưu trữ | PVC được bind với PV phù hợp |
| **EndpointSlice controller** | Duy trì EndpointSlice cho Service có selector | Danh sách endpoint đổi khi các Pod đích thay đổi |
| **HorizontalPodAutoscaler controller** | Đọc metric qua API metrics phù hợp và cập nhật số replica của scale target | HPA yêu cầu Deployment tăng/giảm replica |

Danh sách trên mang tính định hướng học tập, không phải danh mục đầy đủ. Một số vòng điều khiển có thể được tắt, chuyển sang tiến trình khác hoặc được triển khai khác nhau tùy bản phân phối và phiên bản cluster.

Các điểm dễ nhầm:

1. **Deployment không trực tiếp duy trì Pod.** Deployment controller quản lý ReplicaSet; **ReplicaSet controller** mới là vòng điều khiển chủ yếu giữ số Pod phù hợp.
2. **HPA không tạo ra CPU/memory metric.** Nó cần nguồn metric như Metrics API do metrics-server cung cấp hoặc adapter cho custom/external metrics; HPA controller mới dùng metric để tính số replica đề xuất.
3. **EndpointSlice controller không chuyển tiếp gói tin.** Nó duy trì mô tả endpoint trong API; dataplane của cluster thực hiện đường đi của traffic.
4. **Node controller không thay cho scheduler/kubelet.** Khi node sự cố, xử lý trạng thái node, taint/eviction, chọn node mới và chạy container là những công đoạn có thành phần chịu trách nhiệm khác nhau.
5. **PVC được bind không có nghĩa dữ liệu tự gắn vào container.** CSI drivers, external controllers, kubelet và các cơ chế attach/mount khác còn tham gia vào vòng đời volume.

## 4. Luồng điều khiển đầy đủ: Deployment → ReplicaSet → Pod

Giả sử bạn khai báo một Deployment tên `web` với ba replica. Khi gửi YAML qua API server:

1. API server xác thực, kiểm tra admission và lưu trạng thái tài nguyên.
2. **Deployment controller** nhận biết Deployment, tạo ReplicaSet mới (nếu cần), điều phối số replica ở ReplicaSet theo chiến lược rollout.
3. **ReplicaSet controller** quan sát số Pod thuộc ReplicaSet và tạo đủ Pod dựa trên `spec.template`.
4. **Scheduler** tìm node phù hợp cho Pod chưa có `spec.nodeName`, có xét tài nguyên, taint/toleration, affinity và các ràng buộc liên quan.
5. **Kubelet** ở node được chọn tải image, khởi chạy container, chạy health probe và cập nhật Pod status.
6. **Các controller** tiếp tục quan sát kết quả, cập nhật trạng thái ReplicaSet/Deployment và điều hòa khi có thay đổi mới.

Nếu xóa một Pod, ReplicaSet controller thường tạo một Pod **mới** với UID và tên khác để duy trì số lượng. Nếu container bên trong một Pod đang tồn tại bị crash, trước tiên **kubelet** xử lý restart theo `restartPolicy`; ReplicaSet không nhất thiết tạo Pod khác chỉ vì container rơi vào CrashLoopBackOff.

### Ví dụ manifest

Tạo file `web.yaml` trên máy có `kubectl` để thử trong một namespace lab:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  labels:
    app: web
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 80
~~~

Trong ví dụ này:

- `spec.replicas: 3` là mục tiêu điều hòa số Pod của workload.
- `selector.matchLabels` phải khớp labels trong `template.metadata.labels` để ReplicaSet nhận đúng Pod.
- `maxSurge: 1` cho phép tạm có thêm tối đa một Pod so với số mong muốn khi rolling update; `maxUnavailable: 0` yêu cầu không chủ động làm giảm số Pod khả dụng so với mục tiêu trong quá trình cập nhật. Nếu thiếu tài nguyên cho Pod tăng thêm, rollout có thể chờ.
- `readinessProbe` quyết định tín hiệu Ready ở container; nó ảnh hưởng tới tính sẵn sàng của Pod/Deployment và thông thường ảnh hưởng tới endpoint sẵn sàng của Service.
- `Service` có selector `app: web`; EndpointSlice controller duy trì các endpoint tương ứng. Việc định tuyến traffic được đảm nhận bởi dataplane networking.
- `nginx:stable` được dùng cho bài thực hành đơn giản; ở môi trường vận hành cần có chính sách phiên bản image xác định rõ ràng, ưu tiên pin digest để kiểm soát thay đổi.

Có thể đọc quan hệ sở hữu qua `metadata.ownerReferences`:

~~~text
Deployment/web
  └── ReplicaSet/web-<pod-template-hash>  (owner: Deployment)
        ├── Pod/web-<hash>-<suffix>       (owner: ReplicaSet)
        ├── Pod/web-<hash>-<suffix>       (owner: ReplicaSet)
        └── Pod/web-<hash>-<suffix>       (owner: ReplicaSet)
~~~

Hash và suffix do hệ thống sinh ra, không có giá trị cố định. `Service` trong ví dụ **không phải con của Deployment**, dù cùng dùng label `app: web`.

### Khi cập nhật phiên bản Deployment

Khi `spec.template` thay đổi, Deployment controller thường tạo ReplicaSet mới, tăng dần replica của bản mới và giảm replica bản cũ theo `strategy`. Mọi thao tác vẫn phải đi qua API server và phụ thuộc scheduler, kubelet, readiness, tài nguyên node. Vì thế:

- `Deployment.status.updatedReplicas` cho biết số replica thuộc Pod template mới.
- `Deployment.status.readyReplicas` phản ánh số Pod Ready.
- `Deployment.status.availableReplicas` phản ánh số Pod Available.
- `Progressing` / `Available` và `reason` trong `status.conditions` giúp hiểu rollout đang tiến triển hay bị chặn.

Chỉ kiểm tra số Pod Running là **chưa đủ** để kết luận rollout thành công; nên dùng thêm `kubectl rollout status` và các trường status.

## 5. Thực hành quan sát vòng điều khiển trên cluster

Điều kiện: có cluster thử nghiệm, `kubectl` truy cập được và quyền tạo namespace/workload. Các lệnh dưới đây dùng namespace `kcm-lab` riêng để tránh ảnh hưởng ứng dụng khác.

### Bước 1: Triển khai và quan sát quan hệ sở hữu

~~~bash
kubectl create namespace kcm-lab
kubectl -n kcm-lab apply -f web.yaml
kubectl -n kcm-lab get deployment,replicaset,pod -l app=web -o wide
kubectl -n kcm-lab rollout status deployment/web
kubectl -n kcm-lab describe deployment web
~~~

Kỳ vọng: Deployment `web` có một ReplicaSet ứng với template hiện tại, ReplicaSet có ba Pod khi hệ thống đủ tài nguyên. Trong lúc hội tụ có thể tạm thấy ít Pod hơn hoặc Pod chưa Ready.

Đọc chi tiết các trạng thái:

~~~bash
kubectl -n kcm-lab get deployment web -o yaml
kubectl -n kcm-lab get replicaset -l app=web -o yaml
kubectl -n kcm-lab get pods -l app=web -o wide
kubectl -n kcm-lab get endpointslices -l kubernetes.io/service-name=web
~~~

Ở Deployment, tìm `spec.replicas`, `status.replicas`, `status.readyReplicas`, `status.availableReplicas`, `metadata.generation` và `status.observedGeneration`. Ở ReplicaSet và Pod, tìm `ownerReferences` để biết controller cấp trên.

### Bước 2: Xóa một Pod để quan sát self-healing

Đầu tiên liệt kê tên Pod:

~~~bash
kubectl -n kcm-lab get pods -l app=web
~~~

Sau đó thay `<TEN_POD>` bằng một tên Pod thực có trong kết quả:

~~~bash
kubectl -n kcm-lab delete pod <TEN_POD>
kubectl -n kcm-lab get pods -l app=web -w
~~~

Quan sát Pod cũ chuyển sang Terminating, một Pod mới được tạo và sau đó tiến đến Ready nếu cluster đủ tài nguyên. Dùng `Ctrl+C` để thoát lệnh watch. **Kube-controller-manager không khôi phục chính Pod cũ**; ReplicaSet controller tạo đối tượng thay thế để đáp ứng desired state.

### Bước 3: Thay desired state và xem controller hội tụ

~~~bash
kubectl -n kcm-lab scale deployment/web --replicas=5
kubectl -n kcm-lab get deployment,replicaset,pod -l app=web -w
~~~

Trong một phiên terminal khác, nếu có, kiểm tra:

~~~bash
kubectl -n kcm-lab describe deployment web
kubectl -n kcm-lab get events --sort-by=.lastTimestamp
~~~

Lúc mới scale, `spec.replicas` có thể đã là `5` trong khi `readyReplicas` chưa đạt `5`. Khi hệ thống đủ điều kiện, ReplicaSet controller tạo Pod bổ sung, scheduler gán node, kubelet khởi chạy và cập nhật status; cuối cùng các chỉ số sẽ hội tụ.

### Bước 4: Theo dõi rolling update

~~~bash
kubectl -n kcm-lab rollout restart deployment/web
kubectl -n kcm-lab rollout status deployment/web
kubectl -n kcm-lab get replicaset -l app=web
kubectl -n kcm-lab describe deployment web
~~~

`rollout restart` cập nhật annotation trong Pod template, do đó sinh ra một thế hệ rollout mới. Bạn sẽ thấy ReplicaSet mới tăng dần replica và ReplicaSet cũ giảm về 0 theo chiến lược cập nhật. Nếu pod tăng thêm không schedule được hoặc readiness không đạt, rollout có thể kéo dài hay báo lỗi tiến độ.

### Bước 5: Dọn lab

~~~bash
kubectl delete namespace kcm-lab
~~~

Lệnh này xóa toàn bộ tài nguyên trong namespace lab vừa tạo. Chỉ chạy sau khi kết thúc thực hành và bảo đảm namespace đó không chứa công việc cần giữ.

## 6. Workqueue, watch và cách các controller phối hợp

Mô hình hoạt động thực tế của nhiều controller thường gồm các lớp sau:

~~~mermaid
flowchart LR
    API["Kubernetes API"] -->|"LIST + WATCH"| INF["Informer / cache"]
    INF -->|"Sự kiện tài nguyên"| Q["Rate-limited workqueue"]
    Q --> R["Reconcile(namespace/name)"]
    R -->|"Đọc trạng thái hiện tại"| INF
    R -->|"Create / Patch / Update / Delete"| API
    R -.->|"Lỗi tạm thời: requeue"| Q
~~~

**Informer/cache:** controller có thể đọc thông tin nhất quán ở mức cuối cùng từ bộ nhớ cache; cache giúp giảm truy vấn API. Vì cache có thể trễ, controller phải chịu được tình huống đọc dữ liệu chưa mới nhất và xung đột khi cập nhật.

**Khóa hàng đợi:** thay vì giữ nguyên toàn bộ nội dung của mọi sự kiện, hàng đợi thường chứa khóa đối tượng, ví dụ `namespace/name`. Worker lấy khóa và tính toán theo trạng thái được đọc lúc xử lý.

**Một sự kiện có thể gây nhiều vòng điều khiển:** tạo một Deployment không trực tiếp hoàn tất mọi thứ trong một lệnh gọi. Deployment controller tạo ReplicaSet; sự xuất hiện ReplicaSet kích hoạt ReplicaSet controller; Pod sinh ra làm scheduler/kubelet và nhiều controller khác tiếp tục làm việc.

**Sự cố API/server hoặc tắc hàng đợi:** controller có thể không kịp hội tụ ngay. Vì vậy cần kiểm tra cả trạng thái workload lẫn sức khỏe control plane. Một lần `kubectl apply` thành công chỉ chứng minh API đã chấp nhận yêu cầu, không chứng minh rollout đã hoàn thành.

### Nhiều vòng điều khiển trên cùng một tài nguyên

Một đối tượng có thể được nhiều thành phần đọc và cập nhật, nhưng mỗi controller nên chịu trách nhiệm những phần trạng thái hoặc hành vi xác định:

- Deployment controller quản lý ReplicaSet và trạng thái rollout.
- ReplicaSet controller quản lý số Pod của ReplicaSet.
- HPA controller cập nhật số replica mong muốn qua `scale` subresource của workload đích.
- Scheduler gán Pod chưa được lịch lên node.
- Kubelet cập nhật Pod status theo việc chạy container.

Nếu bạn liên tục `kubectl scale` trong khi HPA đang hoạt động, số replica có thể sớm bị HPA điều chỉnh trở lại theo metric. Tương tự, sửa trực tiếp Pod do ReplicaSet quản lý thường không phải thay đổi bền vững: khi Pod bị thay thế, Pod mới được sinh từ **Pod template** ở controller cấp trên.

## 7. Tính sẵn sàng cao của kube-controller-manager

Trong control plane có HA, có thể chạy nhiều instance `kube-controller-manager`. Các controller cần tránh việc nhiều instance đồng thời thực hiện cùng vai trò điều phối một cách xung đột. Kubernetes dùng cơ chế **leader election**, thường thông qua đối tượng `Lease` trong API, để chọn instance đang giữ vai trò chủ động cho các vòng điều khiển được quản lý bởi cơ chế bầu leader.

Khi leader không thể tiếp tục giữ lease, instance khác có thể giành quyền và tiếp tục điều hòa. Vì vòng điều khiển đọc trạng thái hiện tại và có khả năng chạy lại, quá trình chuyển leader không đòi hỏi phải phát lại nguyên vẹn mọi sự kiện cũ. Trong quá trình chuyển đổi vẫn có thể có độ trễ hội tụ.

Để hiểu giới hạn:

- **Leader election** giúp tránh nhiều instance cùng chủ động quản lý một tập controller; nó không tự sửa lỗi ứng dụng bên trong Pod.
- **API server/etcd** phải đủ khả dụng để controller quan sát và ghi trạng thái; khi mất kết nối, controller không thể hoàn tất reconciliation bình thường.
- **Số instance và cách triển khai** phụ thuộc cluster: kubeadm thường chạy control plane component dưới dạng static Pod, còn managed Kubernetes có thể che giấu việc truy cập trực tiếp.
- **Quyền truy cập API** của controller manager có phạm vi rộng; cấu hình xác thực, phân quyền và quyền truy cập endpoint quản trị phải tuân theo mô hình bảo mật control plane. Không cấp cho tài khoản học viên quyền controller manager chỉ để xem trạng thái workload.

## 8. Đọc tín hiệu hội tụ và tìm đúng điểm lỗi

Khi workload không đạt trạng thái mong muốn, xác định **khâu nào trong chuỗi** chưa thực hiện được công việc.

| Triệu chứng quan sát | Khâu cần kiểm tra | Hướng kiểm tra tiếp |
| --- | --- | --- |
| Có Deployment, chưa có ReplicaSet | Deployment reconciliation, quyền/admission, sức khỏe control plane | `kubectl describe deployment`, events, log controller manager nếu có quyền |
| Có ReplicaSet nhưng số Pod thiếu | ReplicaSet reconciliation, quota, admission, lỗi tạo Pod | `kubectl describe rs`, events và trạng thái API |
| Pod tồn tại nhưng `Pending` | Scheduler, capacity, taint/toleration, affinity, volume binding | `kubectl describe pod`, `kubectl get nodes`, events |
| Pod `Running` nhưng chưa `Ready` | Readiness probe, app/dependency, port, network nội bộ | `kubectl describe pod` và `kubectl logs` |
| Container `CrashLoopBackOff` | Lỗi process/container, cấu hình, dependency | `kubectl logs --previous`, exit code, restartCount |
| `readyReplicas` thấp, rollout chưa hoàn tất | Phân biệt Pod chưa tạo, chưa schedule, image pull, readiness hoặc thiếu capacity | `rollout status`, `describe deployment`, `get pods` |
| HPA không scale đúng kỳ vọng | Metric pipeline, HPA conditions, giới hạn min/max, scaling behavior | `kubectl describe hpa`; Metrics API/adapter |
| Pod biến mất rồi được tạo lại liên tục | Workload controller đang bù số replica hoặc workload/job có lỗi | OwnerReferences, Pod events, logs, Job/backoff |
| Namespace kẹt `Terminating` | Tài nguyên tồn đọng, finalizer, API discovery hoặc controller liên quan | Xem `status.conditions`, tài nguyên và finalizers |
| Node `NotReady`, Pod chưa chuyển nơi khác | Node lifecycle, taints/tolerations, thời gian chờ, scheduler, volume constraints | `kubectl describe node` và trạng thái từng Pod |

### Quy trình chẩn đoán gợi ý

**(1) Đọc desired state và observed state:**

~~~bash
kubectl -n <NAMESPACE> get deployment <NAME> -o yaml
kubectl -n <NAMESPACE> describe deployment <NAME>
~~~

So sánh `spec.replicas` với các trường `status.*Replicas` và `generation` với `observedGeneration`. Nếu status chưa kịp cập nhật, chờ một khoảng phù hợp và quan sát lại; nếu kéo dài, kiểm tra sự kiện hoặc health của control plane.

**(2) Lần theo owner và các đối tượng con:**

~~~bash
kubectl -n <NAMESPACE> get rs,pod -l app=<APP_LABEL> -o wide
kubectl -n <NAMESPACE> describe rs <REPLICASET_NAME>
kubectl -n <NAMESPACE> describe pod <POD_NAME>
~~~

Labels chỉ giúp lọc nhanh; **`ownerReferences` và selector** mới giúp kết luận quan hệ quản lý. Tránh giả định mọi Pod cùng label đều là con của một ReplicaSet.

**(3) Xem events, log và trạng thái ở đúng lớp:**

~~~bash
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> logs <POD_NAME> --all-containers=true
kubectl -n <NAMESPACE> logs <POD_NAME> --previous
kubectl get nodes
~~~

`--previous` chỉ có ý nghĩa khi có container instance trước đó để đọc log. Sự kiện Kubernetes có thời gian lưu giữ hữu hạn, có thể bị gộp và không phải nhật ký bất biến của mọi thay đổi.

**(4) Chỉ đi đến log của controller manager khi dấu hiệu thực sự nằm ở lớp điều hòa:** nếu workload controller không tạo/cập nhật tài nguyên con dù API đã nhận spec hợp lệ, kiểm tra trạng thái leader/controller manager, lỗi watch/API, quota/admission hoặc các sự kiện liên quan. Trên cluster tự quản lý, control plane logs có thể đọc từ static Pod/node; trên managed cluster hãy dùng tính năng log/monitoring được nhà cung cấp hỗ trợ. Không giả định mọi người dùng có quyền truy cập trực tiếp control plane.

### Một tình huống dễ phân tích nhầm

Deployment muốn **3 replica**, và thực tế tồn tại **3 Pod**, nhưng một Pod mắc `ImagePullBackOff`. Deployment/ReplicaSet controller không cần tạo Pod thứ tư chỉ vì Pod thứ ba chưa Ready. Kết quả có thể là `status.replicas = 3` và `status.readyReplicas = 2`. Vấn đề chính nằm ở **khả năng kéo image của Pod**, không nhất thiết ở ReplicaSet controller.

Ngược lại, nếu một Pod bị **xóa** hoàn toàn, số Pod do ReplicaSet sở hữu giảm; vòng điều khiển ReplicaSet sẽ tạo Pod mới. Hai triệu chứng nhìn bề ngoài đều là “thiếu một replica sẵn sàng”, nhưng cần hai hướng khắc phục khác nhau.

## 9. Các nguyên tắc vận hành an toàn

1. **Sửa đối tượng sở hữu mong muốn:** cập nhật Deployment/StatefulSet/DaemonSet hoặc cấu hình GitOps nguồn; tránh thay đổi trực tiếp Pod được sinh tự động với kỳ vọng thay đổi sẽ bền vững.
2. **Đợi hội tụ trước khi kết luận:** dùng `rollout status`, conditions, `observedGeneration` và số replica sẵn sàng, không chỉ dựa vào mã thoát thành công của `kubectl apply`.
3. **Hiểu chủ sở hữu của trường cấu hình:** khi HPA đang quản lý số replica, thay đổi `spec.replicas` thủ công có thể bị điều chỉnh tiếp; khi GitOps quản lý manifest, thay đổi tại cluster có thể bị đồng bộ ngược.
4. **Cẩn thận với finalizers và ownerReferences:** finalizer có thể giữ đối tượng ở trạng thái đang xóa để hoàn tất cleanup. Xóa cưỡng bức finalizer có thể bỏ qua quá trình dọn phụ thuộc; chỉ dùng khi đã hiểu hậu quả.
5. **Tính trước sức chứa cho rolling update:** `maxSurge`, `maxUnavailable`, Pod requests, quota và node capacity ảnh hưởng trực tiếp tốc độ hội tụ và khả năng giữ dịch vụ sẵn sàng.
6. **Theo dõi đúng lớp:** controller manager cần metrics/log riêng; scheduler, kubelet, CSI và networking cũng có chỉ báo riêng. Một rollout bị kẹt có thể do nhiều lớp khác nhau.
7. **Giữ phân quyền tối thiểu:** tài khoản ứng dụng và người vận hành chỉ nên có RBAC cần thiết. `kube-controller-manager` dùng danh tính/credential của control plane, không phải ServiceAccount tùy tiện của workload.

## 10. Tổng kết khái niệm

Mô hình quan trọng nhất cần ghi nhớ là:

~~~text
Khai báo mong muốn (spec)
    → lưu qua kube-apiserver
    → controller quan sát và reconcile
    → tài nguyên con / hành động tiếp theo được tạo hoặc điều chỉnh
    → scheduler / kubelet / các thành phần khác thực thi phần việc của mình
    → status phản ánh tình hình mới
    → controller tiếp tục reconcile cho tới khi hội tụ hoặc có lỗi cần xử lý
~~~

**`kube-controller-manager` là “bộ điều hòa” nhiều loại tài nguyên, không phải bộ thực thi mọi công việc trong cluster.** Việc hiểu rõ giới hạn của từng controller, cách đọc chênh lệch giữa `spec` và `status`, cùng chuỗi Deployment → ReplicaSet → Pod giúp bạn triển khai, cập nhật, giám sát và khắc phục sự cố Kubernetes dựa trên nguyên tắc trạng thái mong muốn.
