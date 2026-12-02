# Phạm vi hỗ trợ của tài nguyên cấp Pod hoặc thay đổi tài nguyên tại chỗ theo phiên bản

> **Chương: Tài nguyên tính toán.** Bài thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế Kubernetes điều phối Pod, Deployment và Service tới networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Nội dung tập trung vào hai khả năng không nên đánh đồng: **khai báo ngân sách CPU/memory tại cấp Pod** và **điều chỉnh tài nguyên một Pod đang chạy mà không tạo Pod thay thế**. Tính khả dụng của từng khả năng phụ thuộc phiên bản Kubernetes, feature gate, node/runtime, loại tài nguyên và chính sách vận hành.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt `spec.containers[].resources` với `Pod.spec.resources`, bao gồm vai trò request, limit và tài nguyên được hỗ trợ.
2. Tra cứu các mốc alpha/beta/stable của `PodLevelResources`, `InPlacePodVerticalScaling` và `InPlacePodLevelResourcesVerticalScaling`; hiểu vì sao hỗ trợ API, feature gate và kubelet phải được kiểm chứng riêng.
3. Giải thích cách scheduler, kubelet và cgroup xử lý ngân sách cấp Pod so với giới hạn từng container.
4. Thực hiện thay đổi CPU/memory container bằng **Pod `/resize` subresource** trên cluster hỗ trợ, theo dõi `spec`, `status` và các điều kiện `PodResizePending`/`PodResizeInProgress`.
5. Phân biệt resize cấp **container** với resize **tổng ngân sách cấp Pod**; hiểu `resizePolicy`, restart, QoS, thiếu dung lượng node và giới hạn hệ điều hành.
6. Lựa chọn giữa **resize tại chỗ** và **sửa Pod template rồi rollout Pod mới** khi làm việc với Deployment, StatefulSet, HPA/VPA hoặc GitOps.
7. Thực hành manifest và lệnh `kubectl` có kiểm tra an toàn trước khi ghi tài nguyên.

## 1. Ba thao tác gần giống nhau nhưng không phải một

Giả sử Pod có container `api` và `log-agent`. Ban đầu mỗi container có request/limit riêng; sau thời gian vận hành, nhóm nhận thấy `api` cần CPU lớn hơn nhưng không muốn cắt kết nối đang xử lý.

Có ba hướng hành động cần phân biệt:

| Hướng | Cấu hình đích | Ý nghĩa | Khả năng làm gián đoạn |
|---|---|---|---|
| **Khai báo tài nguyên container** | `spec.containers[].resources.requests/limits` | Phân bổ CPU/memory cho từng container; được dùng rộng rãi ở các Kubernetes trước đây. | Khi sửa Pod template của Deployment, thường tạo Pod mới theo rollout. |
| **Khai báo tài nguyên cấp Pod** | `spec.resources.requests/limits` trong **PodSpec** | Đặt ngân sách tổng cho Pod, có thể để các container chia sẻ tài nguyên còn trống trong giới hạn chung. | Khai báo khi tạo Pod không đồng nghĩa resize một Pod đã chạy. |
| **Resize tài nguyên tại chỗ** | Cập nhật **Pod `/resize` subresource** | Yêu cầu kubelet thay đổi CPU/memory của container hoặc ngân sách cấp Pod **trong Pod hiện tại**, khi phiên bản hỗ trợ. | Có thể tránh thay Pod, nhưng có thể cần restart **container**, bị trì hoãn hoặc từ chối. |

**Sai lầm phổ biến:** thấy `Pod.spec.resources` được API chấp nhận rồi suy ra `kubectl edit pod` có thể tăng CPU của một Pod đang chạy. Khả năng **khai báo tài nguyên cấp Pod** và khả năng **resize tại chỗ** có **feature gate và mốc phát hành riêng**.

```mermaid
flowchart TD
    A["Muốn đổi tài nguyên workload"] --> B{"Đang tạo Pod mới hay sửa Pod đang chạy?"}
    B -->|"Tạo Pod"| C["Dùng container resources<br/>hoặc Pod.spec.resources nếu được hỗ trợ"]
    B -->|"Pod đang chạy"| D{"Cluster hỗ trợ Pod /resize?"}
    D -->|"Không"| E["Sửa controller Pod template<br/>và rollout thay Pod"]
    D -->|"Có"| F{"Đổi mức nào?"}
    F -->|"Container CPU/memory"| G["InPlacePodVerticalScaling"]
    F -->|"Pod-level CPU/memory"| H["InPlacePodLevelResourcesVerticalScaling<br/>và các điều kiện tiên quyết"]
    G --> I["Kiểm tra conditions và resources thực tế"]
    H --> I
```

Trong các bước thực hành, **không thử đổi tài nguyên bằng cách sửa trực tiếp status hoặc kubelet/cgroup ở node**. Kubernetes phải là nguồn quản lý trạng thái mong muốn; kubelet và runtime chịu trách nhiệm áp giới hạn.

## 2. Bảng tương thích theo phiên bản: đọc đúng feature state

Các mốc dưới đây đối chiếu tài liệu Kubernetes upstream tới **v1.37**. Feature state chỉ mô tả **khả năng của upstream**; cluster managed có thể dùng phiên bản thấp hơn, cấu hình gate khác, runtime chưa hỗ trợ hoặc policy từ chối. Luôn dùng phiên bản **cluster thực tế** làm cơ sở.

| Khả năng | v1.27–v1.31 | v1.32 | v1.33 | v1.34 | v1.35 | v1.36–v1.37 |
|---|---|---|---|---|---|---|
| **Tài nguyên theo từng container** `containers[].resources` | Sử dụng thông thường | Sử dụng thông thường | Sử dụng thông thường | Sử dụng thông thường | Sử dụng thông thường | Sử dụng thông thường |
| **Pod-level resources** `PodLevelResources` | Chưa có upstream như tính năng này | **Alpha**, mặc định tắt | **Alpha**, mặc định tắt | **Beta**, mặc định bật | **Beta**, mặc định bật | **Beta**, mặc định bật |
| **Resize CPU/memory của container tại chỗ** `InPlacePodVerticalScaling` | **Alpha từ v1.27**, mặc định tắt | **Alpha**, mặc định tắt | **Beta**, mặc định bật | **Beta**, mặc định bật | **Stable**, bật cố định | **Stable**, bật cố định |
| **Resize ngân sách cấp Pod tại chỗ** `InPlacePodLevelResourcesVerticalScaling` | Chưa có | Chưa có | Chưa có | Chưa có | **Alpha**, mặc định tắt | **Beta từ v1.36**, mặc định bật |
| **Pod-level resource managers/NUMA** `PodLevelResourceManagers` | Chưa có | Chưa có | Chưa có | Chưa có | Chưa có | Alpha v1.36; Beta v1.37 (mặc định tắt), cần kiểm tra riêng |

**Các mốc có tính chất quyết định:**

- **v1.32:** Pod-level resource budget ra mắt alpha, cần bật `PodLevelResources` và kiểm tra mọi component liên quan; chưa phải tính năng mặc định phổ quát.
- **v1.34:** `PodLevelResources` lên beta, mặc định bật trong upstream. Có thể khai báo `Pod.spec.resources` trên cụm đáp ứng yêu cầu.
- **v1.35:** `InPlacePodVerticalScaling` cho CPU/memory **container** đạt stable; feature gate được khóa và không còn tắt bằng cách cấu hình gate như trước.
- **v1.36:** in-place resize **cấp Pod** lên beta mặc định bật với gate `InPlacePodLevelResourcesVerticalScaling`, nhưng vẫn có điều kiện từ controller/node/runtime.
- **v1.37:** phạm vi tài nguyên cấp Pod vẫn là CPU, memory, hugepages; resize tại chỗ cơ bản vẫn chỉ hỗ trợ **CPU và memory**, với giới hạn tùy loại container/node.

**Không suy ngược:** câu “Kubernetes v1.35 hỗ trợ in-place resize” **không** tự có nghĩa v1.35 hỗ trợ resize ngân sách cấp Pod mà không bật gate alpha riêng. Ngược lại, hỗ trợ `PodLevelResources` ở v1.34 **không** tự làm mọi trường của PodSpec trở thành mutable khi Pod chạy.

### 2.1 Feature state và feature gate khác nhau

- **Alpha:** thường mặc định tắt, API/hành vi có thể thay đổi, không phù hợp production mặc định.
- **Beta:** thường mặc định bật ở upstream nhưng **không** cam kết mọi tổ hợp CRI, OS, policy của cluster đều hoạt động.
- **Stable:** API/hành vi đã đạt mức ổn định theo chuẩn upstream; vẫn phải kiểm tra node, quotas, runtime, unsupported resource types và giới hạn hệ thống.
- **Feature gate:** cờ cấu hình thành phần Kubernetes, ví dụ `PodLevelResources`, `InPlacePodLevelResourcesVerticalScaling`. Cần được bật trên những component liên quan theo tài liệu phiên bản.
- **Gate bị khóa:** với `InPlacePodVerticalScaling` stable từ v1.35, việc đặt gate sang `false` không còn vô hiệu hóa chức năng như giai đoạn alpha.

Với các tính năng Pod-level trên cụm có nhiều phiên bản node, **không chỉ nhìn `kubectl version --client`** để kết luận. Cần đối chiếu phiên bản API server, kubelet trên node dự kiến, chính sách feature gates do nhà cung cấp cấu hình và **thử một Pod lab**.

## 3. Resource requests/limits ở cấp container

Pod truyền thống khai báo tài nguyên cho từng container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: container-budget-example
  namespace: compute-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 30; done"]
      resources:
        requests:
          cpu: "150m"
          memory: "96Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
    - name: agent
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 30; done"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
```

Ví dụ trên có **hai container chạy song song**:

- Tổng request CPU thường tính từ 150m + 50m = **200m**, tổng request memory = **128Mi** cho các container ứng dụng thông thường, nếu bỏ qua init containers, Pod overhead và các quy tắc đặc biệt.
- Giới hạn CPU/memory từng container được thực thi ở cấp tương ứng; giới hạn CPU có thể gây **throttling**, vượt giới hạn memory có thể gây **OOM kill**.
- Scheduler quan tâm **request** khi quyết định node còn chỗ; nó không dùng mức CPU thực đang thấp để bảo đảm một request lớn có thể được schedule.
- Tổng request của Pod với init containers, sidecars và overhead **không phải lúc nào cũng là phép cộng đơn giản**. Cần xem tài liệu effective Pod requests/limits khi cấu trúc Pod phức tạp.

**Đơn vị cần tránh nhầm:** `100m` CPU = 0,1 CPU; `100Mi` memory là 100 mebibyte. `500m` CPU không phải 500 CPU. Với memory, `M` và `Mi` khác nhau; `400m` memory **không** có nghĩa 400Mi.

### 3.1 Request, limit và QoS

| Trường | Dùng ở đâu? | Hiệu ứng thực tế |
|---|---|---|
| `requests.cpu` | Scheduling; chia sẻ CPU khi tranh chấp. | Ảnh hưởng vị trí Pod, quyền ưu tiên CPU theo trọng số. |
| `limits.cpu` | Runtime/kernel cgroups ở Linux. | Giới hạn CPU time; quá tải thường bị throttle, không phải OOM. |
| `requests.memory` | Scheduling và một phần hành vi memory protection tùy hệ thống. | Không phải một vùng RAM vật lý “đặt riêng” tuyệt đối như reservation hard. |
| `limits.memory` | Runtime/kernel cgroups ở Linux. | Khi vượt giới hạn, có thể bị OOM kill; app phải có headroom. |
| `status.qosClass` | Phân loại Guaranteed/Burstable/BestEffort khi tạo Pod. | Ảnh hưởng xử lý thiếu tài nguyên; resize tại chỗ không được tự ý chuyển QoS class. |

Các giá trị còn chịu ảnh hưởng **LimitRange**, **ResourceQuota**, Pod overhead, requests của init containers và chính sách admission. Cấu hình hợp lệ về YAML chưa đảm bảo admission hoặc kubelet chấp nhận yêu cầu tài nguyên.

## 4. Pod-level resources: một ngân sách chung cho Pod

Với `PodLevelResources`, đặt `resources` **trực tiếp dưới `Pod.spec`**, ngang hàng với `containers`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-budget-demo
  namespace: compute-lab
spec:
  resources:                # Cấp Pod; không phải Pod.spec.containers[].resources
    requests:
      cpu: "300m"
      memory: "256Mi"
    limits:
      cpu: "800m"
      memory: "512Mi"
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 30; done"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
    - name: helper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while true; do sleep 30; done"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "300m"
          memory: "128Mi"
```

Phần **Pod-level** cho phép budget CPU 300m request / 800m limit và memory 256Mi request / 512Mi limit. Hai container vẫn có giới hạn riêng, nhưng có thể chia sẻ phần tài nguyên chung còn trống theo cơ chế enforcement. Các số đã được chọn để không vượt ngân sách Pod, phù hợp ví dụ thực hành.

### 4.1 Quy tắc ưu tiên khi khai báo cả hai tầng

Theo mô hình Pod-level resources trên các phiên bản hỗ trợ:

1. Với **loại tài nguyên được khai báo ở cấp Pod**, giá trị Pod-level được ưu tiên khi tính request/limit hiệu lực ở cấp **Pod**; không đơn thuần cộng Pod-level request thêm vào tổng request container.
2. Container vẫn có thể có **giới hạn riêng**; container không thể tùy tiện vượt giới hạn cgroup của nó chỉ vì phần Pod còn rảnh.
3. Pod-level limit là **ranh giới tổng**; tổng giới hạn container có thể lớn hơn giới hạn Pod vì không nhất thiết mọi container đều đạt đỉnh cùng lúc. Riêng mỗi giới hạn container phải tuân theo ràng buộc API khi resize.
4. Với **loại tài nguyên không khai báo ở Pod-level**, effective request/limit tiếp tục được tính theo các quy tắc container/init containers và overhead tương ứng.
5. QoS và OOM score chịu ảnh hưởng của tài nguyên ở cả hai tầng. Không lấy công thức QoS từ manifest cũ áp máy móc khi Pod-level resources đã được khai báo.

**Ví dụ tư duy:** Pod cấp request CPU 300m trong khi app 100m và helper 50m. Scheduler không cộng thành 450m chỉ vì cả hai tầng cùng có request; với CPU tại Pod-level, ngân sách Pod được ưu tiên trong mô hình hỗ trợ. Nhưng nếu app có limit CPU 500m, nó vẫn chịu giới hạn đó ngay cả khi limit Pod là 800m.

### 4.2 Loại tài nguyên nào được cấp Pod-level?

Trong phạm vi Kubernetes v1.37, `Pod.spec.resources` hỗ trợ:

- `cpu`;
- `memory`;
- `hugepages-<size>`, khi node/ứng dụng thực sự dùng huge pages.

**Không** suy rộng thành hỗ trợ `ephemeral-storage`, GPU, thiết bị mở rộng hoặc bất kỳ extended resource nào ở Pod-level chỉ vì chúng được khai báo ở cấp container. Với GPU/thiết bị, phải tham khảo cơ chế cấp tài nguyên theo device plugin/Dynamic Resource Allocation phù hợp.

**Lưu ý:** hugepages có quy tắc request/limit đặc thù, không được overcommit như CPU; chúng có thể được khai báo Pod-level trên phiên bản hỗ trợ, **nhưng không thuộc loại được in-place resize cơ bản** trong hướng dẫn này.

### 4.3 Hạn chế OS và resource managers

- Theo tài liệu upstream v1.37, **Pod-level resources không hỗ trợ Windows Pods**. Không dùng manifest này làm mặc định cho node Windows.
- Nếu cần NUMA alignment, CPU Manager/Memory Manager/Topology Manager, phải kiểm tra thêm `PodLevelResourceManagers` và policy runtime; **không** mặc định suy rằng Pod-level CPU/memory tự áp các chính sách topology như container-level.
- `PodLevelResourceManagers` là một feature gate **riêng**: alpha v1.36, beta v1.37 nhưng mặc định tắt trong bảng gate hiện hành. Việc Pod-level resources hỗ trợ beta không có nghĩa quản lý NUMA cấp Pod đã đồng thời bật.
- Cần kiểm tra support của kubelet trên **tất cả node đủ điều kiện** nếu cluster chạy mixed-version trong thời gian nâng cấp.

### 4.4 Pod-level resources trong Deployment đặt ở đâu?

Nếu dùng Deployment, cấu hình là `Deployment.spec.template.spec.resources`, vì nó nằm trong **Pod template**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: compute-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      resources:
        requests:
          cpu: "300m"
          memory: "256Mi"
        limits:
          cpu: "800m"
          memory: "512Mi"
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "150m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
```

Đây là manifest cho **cluster có hỗ trợ Pod-level resources**. Đổi `Deployment.spec.template.spec.resources` có thể khiến Deployment tạo revision/Pod mới theo RollingUpdate; **không đồng nghĩa tự resize những Pod đang chạy** bằng `/resize`. Vì vậy phải phân biệt cập nhật controller template với lệnh resize trực tiếp Pod hiện hữu.

## 5. In-place resize ở cấp container: thay CPU/memory trong Pod đang chạy

### 5.1 Vì sao cần subresource riêng?

Trước khi có hỗ trợ in-place resize, cách thông thường để đổi request/limit cho ứng dụng là sửa Pod template của controller (Deployment, StatefulSet...) rồi thay Pod. Với `InPlacePodVerticalScaling`, một số trường CPU/memory có thể đổi trên **Pod hiện hữu** qua API `pods/resize`.

Đường đi:

```mermaid
sequenceDiagram
    participant O as Operator / automation
    participant API as API server
    participant K as Kubelet trên node
    participant CRI as Container runtime / cgroup
    O->>API: PATCH Pod /resize (CPU/memory)
    API-->>O: Lưu desired resources, tăng generation
    K->>API: Theo dõi Pod spec mới
    K->>K: Kiểm tra policy, capacity, QoS
    alt Có thể thực thi
        K->>CRI: Điều chỉnh cgroup hoặc restart container theo resizePolicy
        K->>API: Cập nhật status resources / observedGeneration
    else Tạm chưa đủ tài nguyên
        K->>API: PodResizePending: Deferred
    else Không thể đáp ứng trên node
        K->>API: PodResizePending: Infeasible
    end
```

**Điểm quan trọng:** lệnh patch **thành công ở API** chỉ chứng minh yêu cầu mong muốn đã được lưu, **không chứng minh kubelet áp xong**. Pod có thể tồn tại trạng thái spec mới nhưng tài nguyên đang cấp ở runtime vẫn là mức cũ.

### 5.2 Ví dụ Pod có thể resize

Lưu tệp `container-resize.yaml` cho cluster lab có hỗ trợ. Ví dụ chọn QoS Guaranteed: requests và limits bằng nhau đối với CPU và memory.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: container-resize-demo
  namespace: compute-lab
  labels:
    app: container-resize-demo
spec:
  containers:
    - name: sleeper
      image: registry.k8s.io/pause:3.9
      resizePolicy:
        - resourceName: cpu
          restartPolicy: NotRequired
        - resourceName: memory
          restartPolicy: RestartContainer
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
```

Ý nghĩa:

- `resizePolicy` đặt **trên container**, không phải `Pod.spec.resources`.
- `NotRequired` đối với CPU có nghĩa kubelet cố thay CPU mà **không restart container**, nếu runtime/nền tảng đáp ứng.
- `RestartContainer` đối với memory cho phép restart container khi resize memory; container vẫn nằm trong **cùng Pod** nếu các điều kiện cho phép.
- Nếu thiếu `resizePolicy` cho một tài nguyên, mặc định là `NotRequired`.
- Không đặt `RestartContainer` cho Pod có `spec.restartPolicy: Never` theo quy tắc API liên quan. Với ví dụ này, Pod dùng restartPolicy mặc định `Always`.

### 5.3 Thực hiện CPU resize qua `/resize`

Sau khi Pod đã `Running`, thử tăng CPU 100m → 200m ở **cả request và limit**, giữ nguyên memory:

```bash
# LỆNH GHI; chỉ chạy trong lab được phép và khi cluster hỗ trợ resize.
kubectl patch pod container-resize-demo -n compute-lab \
  --subresource=resize --type=merge \
  -p '{"spec":{"containers":[{"name":"sleeper","resources":{"requests":{"cpu":"200m"},"limits":{"cpu":"200m"}}}]}}'
```

Lệnh minh họa cú pháp shell POSIX/Bash; khi dùng PowerShell, cần điều chỉnh cách quote JSON và ký tự nối dòng theo shell. `kubectl --subresource=resize` đòi hỏi client hỗ trợ (tài liệu upstream nêu `kubectl >= v1.32`).

Vì Pod đang là Guaranteed, thay **request và limit cùng nhau** giữ được điều kiện QoS; chỉ tăng request lên 200m nhưng giữ limit 100m sẽ không hợp lệ, và chuyển QoS không được hỗ trợ qua resize.

### 5.4 Quan sát sau khi resize

```bash
kubectl get pod container-resize-demo -n compute-lab -o yaml
kubectl describe pod container-resize-demo -n compute-lab
kubectl get pod container-resize-demo -n compute-lab \
  -o jsonpath='{.status.containerStatuses[0].resources}'
kubectl get pod container-resize-demo -n compute-lab \
  -o jsonpath='{.status.containerStatuses[0].restartCount}'
```

Phải so:

| Nguồn | Trường | Cần biết |
|---|---|---|
| Mong muốn | `spec.containers[0].resources` | Yêu cầu mới đã được API chấp nhận. |
| Đã cấp/thực thi | `status.containerStatuses[0].resources` | Kubelet báo tài nguyên thực đã áp cho container. |
| Kế toán phân bổ | `status.containerStatuses[0].allocatedResources` nếu có | Thông tin cấp phát được kubelet ghi, chủ yếu phục vụ điều phối. |
| Tiến độ | `status.conditions` | Xem `PodResizePending` / `PodResizeInProgress`, reason và message. |
| Phiên bản yêu cầu | `metadata.generation` và `status.observedGeneration` khi hỗ trợ | Xác định kubelet đã quan sát spec thế hệ nào. |
| Khởi động lại | `restartCount`, containerID/startedAt và log | Xác minh có restart ngoài dự kiến hay không. |

Nếu `spec` đã là CPU 200m nhưng `status.containerStatuses[].resources` vẫn 100m, **đừng thông báo resize đã hoàn tất**. Đọc condition và Node events, xem liệu request đang Deferred/InProgress hoặc bị Infeasible.

### 5.5 Điều kiện `PodResizePending` và `PodResizeInProgress`

| Condition/reason | Nghĩa | Hướng xử lý |
|---|---|---|
| `PodResizePending` / `Deferred` | Kubelet chưa đủ điều kiện thực hiện ngay, có thể thử lại khi node còn thêm tài nguyên. | Kiểm tra allocatable, workloads khác, đợi theo SLO hoặc giảm request/đổi node qua rollout. |
| `PodResizePending` / `Infeasible` | Yêu cầu không thể đáp ứng trên node hiện tại, ví dụ lớn hơn capacity node. | Đặt mức khả thi hoặc chuyển workload sang node phù hợp bằng thay Pod/rollout có kiểm soát. |
| `PodResizeInProgress` | Đã bắt đầu thực hiện, vẫn đang áp thay đổi. | Quan sát status và container behavior, không coi API patch là hoàn thành. |
| Không còn condition pending/in-progress, status phản ánh mức mới | Tín hiệu resize đã hoàn tất theo kubelet. | Kiểm tra thêm metric, QoS, throttling/OOM, request thật. |

Kubelet có thể retry những resize `Deferred`; với phiên bản/tính năng khác nhau, scheduler/preemption cho resize có hành vi bổ sung. Không dựa vào scheduler sẽ tự evict workload khác để nhường tài nguyên nếu cluster **không** bật các feature gate riêng và chính sách PriorityClass phù hợp.

## 6. In-place resize ngân sách cấp Pod: một tính năng khác

Khi `PodLevelResources` đã được bật, Pod có thể đặt ngân sách CPU/memory tổng. Nhưng **đổi ngân sách đó sau khi Pod đã chạy** cần `InPlacePodLevelResourcesVerticalScaling` và các điều kiện phiên bản tương ứng.

Đây là thay đổi `Pod.spec.resources`, **không phải** `spec.containers[].resources`.

### 6.1 Ví dụ resize Pod-level CPU

Giả sử `pod-budget-demo` ở phần 4 đã được tạo trên cluster hỗ trợ **Pod-level in-place resize** và `spec.resources` ban đầu:

```yaml
spec:
  resources:
    requests:
      cpu: "300m"
      memory: "256Mi"
    limits:
      cpu: "800m"
      memory: "512Mi"
```

Trong cluster lab đã xác nhận hỗ trợ, có thể tăng ngân sách CPU Pod:

```bash
# LỆNH GHI. Chỉ chạy sau khi kiểm tra gate, quota và tài nguyên node.
kubectl patch pod pod-budget-demo -n compute-lab \
  --subresource=resize --type=merge \
  -p '{"spec":{"resources":{"requests":{"cpu":"400m"},"limits":{"cpu":"1000m"}}}}'
```

Lệnh chỉ thay **request/limit CPU cấp Pod**; không thay `memory` hay từng container. Giá trị mới cần đáp ứng quy tắc API, quota và capacity.

**Khác với container resize:** thay ngân sách Pod-level chỉ điều chỉnh giới hạn tổng ở cấp Pod, **không tự yêu cầu restart các container**. Nếu **đồng thời đổi** tài nguyên từng container, `resizePolicy` của **container** vẫn quyết định khi nào cần restart.

### 6.2 Kiểm tra ràng buộc giữa Pod và container

Theo tài liệu resize cấp Pod v1.37:

- **Pod-level requests** sau resize phải **≥ tổng requests tương ứng của các container**, theo quy tắc validation hỗ trợ; ví dụ yêu cầu Pod CPU 100m khi các container đang yêu cầu tổng 150m sẽ không hợp lệ.
- Với **Pod-level limits**, **mỗi giới hạn của từng container** không được lớn hơn limit Pod tương ứng; nhưng **tổng** giới hạn container **có thể** lớn hơn limit Pod để chia sẻ idle capacity.
- Với tài nguyên không hỗ trợ resize, phải thay Pod/rollout thay vì cố patch.
- Các giới hạn QoS, loại container, node/OS và resource managers vẫn áp dụng.

Ví dụ trong bài, app request 100m và helper 50m, nên Pod CPU request 400m đáp ứng điều kiện tổng request 150m. App limit 500m và helper 300m đều ≤ Pod limit 1000m.

### 6.3 Điều kiện tiên quyết trong phiên bản mới

Trên upstream v1.37, tài liệu thao tác Pod-level resize yêu cầu các feature gate liên quan, bao gồm:

- `PodLevelResources`;
- `InPlacePodVerticalScaling`;
- `InPlacePodLevelResourcesVerticalScaling`;
- `NodeDeclaredFeatures` và khả năng node/runtime tương ứng.

Dù gate mặc định bật trong bản upstream phù hợp, một managed cluster vẫn có thể không cho phép bật/tùy chỉnh feature gate, có node không hỗ trợ, hoặc có policy admission từ chối. Đừng lấy phiên bản `kubectl` làm bằng chứng duy nhất. Nếu yêu cầu trên nhiều node, phải bảo đảm tính tương thích node và đường scheduling; nếu không, giữ cách **thay Pod từ controller template**.

## 7. Giới hạn và ngoại lệ theo phiên bản cần hiểu trước khi resize

Các khả năng resize được mô tả tại đây áp dụng chủ yếu cho **CPU và memory**; không có nghĩa mọi thuộc tính Pod đều đổi được. Bảng dưới đây chỉ ra những câu trả lời thường bị nói quá:

| Tình huống | Kết luận an toàn | Vì sao |
|---|---|---|
| **Tăng CPU request/limit** | Có thể in-place trên bản hỗ trợ; vẫn có thể Deferred/Infeasible nếu node thiếu capacity. | Controller/kubelet phải đảm bảo phân bổ; không vượt allocatable tùy ý. |
| **Giảm CPU limit** | Có thể áp giới hạn mới mà không thay Pod nếu chính sách cho phép. | App có thể bị throttle mạnh hơn và tăng latency. |
| **Tăng memory limit** | Có thể in-place; cân nhắc `resizePolicy` và behavior runtime/app. | Giới hạn cgroup có thể thay, nhưng JVM/heap hoặc cache không tự thay cấu hình nội bộ. |
| **Giảm memory limit** | Rủi ro cao, không bảo đảm tránh OOM nếu usage gần/vượt limit. | Kubelet có kiểm tra best-effort nhưng có race và áp lực memory đang hoạt động. |
| **Đổi QoS từ BestEffort sang Burstable** | Không coi là thao tác resize hợp lệ. | QoS của Pod hiện hữu cố định theo lúc tạo. |
| **Giảm request/limit Guaranteed không đồng bộ** | Không hợp lệ hoặc gây vi phạm phân loại QoS. | Guaranteed cần giữ requests=limits cho CPU/memory theo quy tắc. |
| **Resize ephemeral-storage, GPU hoặc hugepages** | Không thuộc nhóm in-place CPU/memory cơ bản. | Cần cơ chế/tài nguyên khác; hugepages được khai báo Pod-level nhưng không tự resize như CPU. |
| **Windows Pod** | Không hỗ trợ Pod-level resources/in-place resize như Linux trong phạm vi upstream v1.37. | Khác biệt hệ điều hành và runtime. |
| **Static CPU/Memory Manager policy** | Có thể chặn in-place resize. | Tài nguyên/NUMA được cấp theo policy không thể thay tùy ý. |
| **Pod dùng swap** | Có giới hạn riêng cho memory requests và `resizePolicy`. | Không bảo đảm memory resize theo mọi cấu hình swap. |
| **Ephemeral container** | Không resize theo cơ chế này. | Debug container không được quản lý như app container thường. |
| **Init container** | Khả năng thay đổi khác giữa v1.35/v1.36/v1.37; phải đọc bản docs tương ứng. | Hỗ trợ resize init container đã tiến triển, không suy từ container thường. |

**Lưu ý về init container:** trong hướng dẫn v1.36, non-restartable init container chưa hỗ trợ in-place resize; tài liệu v1.37 đã mở rộng phạm vi cho một số init container **đang chạy**, nhưng không cho restart policy `RestartContainer` đối với non-restartable init. Cần kiểm tra phiên bản và feature gate, không làm ví dụ lab trên init container production.

Ngoài ra, tại v1.37 có những feature gate alpha **riêng** cho trường hợp như resize `emptyDir medium: Memory` hoặc scheduler preemption cho request đang Deferred. Không trộn chúng vào câu khẳng định “resize CPU/memory đã stable” vì các trường hợp bổ sung này không nhất thiết được bật.

### 7.1 Resize không phải bảo đảm “không gián đoạn”

- Pod UID/IP có thể giữ nguyên khi resize tại chỗ, **nhưng container vẫn có thể restart** nếu `resizePolicy` cho phép hoặc runtime/app gặp lỗi.
- CPU quota thay đổi có thể gây throttling và làm readiness probe chậm hơn.
- Giảm memory limit khi heap đang lớn có thể gây OOMKill; tăng memory limit không tự cấu hình heap JVM, memory pool ứng dụng hoặc garbage collector.
- Một resize `Deferred` có thể kéo dài; nếu không có timeout/alert, hệ thống vận hành có thể nhầm spec mới là giới hạn đang thực thi.
- Phụ thuộc node/runtime cgroup, OS và các policy khác không tự biến mất chỉ vì API server hỗ trợ subresource.

## 8. Kịch bản thực hành trên cluster lab

> **Không chạy lệnh ghi trên production chỉ để thử tính năng mới.** Bài tập yêu cầu cluster/namespace lab được cấp phép. Chia thành hai nhánh: **A** khai báo Pod-level resources (v1.34+ có gate), **B** resize CPU container (v1.35+ stable hoặc bản beta đã được bật). Nhánh **C** resize Pod-level tại chỗ chỉ chạy khi cluster đáp ứng v1.36+ và mọi gate/node liên quan.

### Bước 1 — Kiểm tra phiên bản và context (chỉ đọc)

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes -o custom-columns=NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,OS:.status.nodeInfo.operatingSystem
kubectl get namespace compute-lab
```

Nếu có quyền xem các API resource/schema:

```bash
kubectl explain pod.spec.resources
kubectl explain pod.spec.containers.resources
kubectl explain pod.spec.containers.resizePolicy
kubectl get --raw /version
```

**Không nhầm:** `kubectl explain` thấy field trong schema **không xác nhận** gate đã bật trên mọi node; `kubectl version` cũng không nêu rõ runtime và toàn bộ gates. Hỏi đội platform/cluster admin về feature gate và tham khảo tài liệu Kubernetes **đúng minor version**. Với cluster self-managed, kiểm tra cấu hình component tương ứng qua quy trình quản trị, không sửa flag control plane hoặc kubelet trực tiếp trong bài lab.

Nếu namespace chưa có, chỉ tạo trên lab được phép:

```bash
kubectl create namespace compute-lab
```

### Bước 2 — Nhánh A: tạo Pod ngân sách cấp Pod

Chỉ khi cluster hỗ trợ `PodLevelResources`, lưu manifest `pod-budget-demo.yaml` ở phần 4 và kiểm tra:

```bash
kubectl apply --dry-run=server -f pod-budget-demo.yaml
kubectl diff -f pod-budget-demo.yaml

# LỆNH GHI, chỉ dùng cluster lab:
kubectl apply -f pod-budget-demo.yaml

# Các lệnh chỉ đọc:
kubectl get pod pod-budget-demo -n compute-lab -o wide
kubectl describe pod pod-budget-demo -n compute-lab
kubectl get pod pod-budget-demo -n compute-lab -o yaml
```

Dùng cùng tên tệp bạn đã lưu. `--dry-run=server` kiểm tra phần lớn schema/admission nhưng không chứng minh Pod được schedule hoặc node/runtime enforce đủ mọi yêu cầu. `kubectl diff` có thể trả exit code 1 khi có thay đổi dự kiến.

Đọc `.spec.resources` và container resources cùng `.status.qosClass`. Nếu Pod Pending vì CPU/memory request, tìm thông điệp `FailedScheduling` và capacity; đừng đổi thành `requests=0` để vượt qua chính sách mà không hiểu ảnh hưởng.

### Bước 3 — Nhánh B: tạo Pod rồi resize CPU của container

Lưu `container-resize.yaml` từ phần 5.2 và kiểm tra:

```bash
kubectl apply --dry-run=server -f container-resize.yaml
kubectl diff -f container-resize.yaml

# LỆNH GHI, dùng namespace lab:
kubectl apply -f container-resize.yaml

# Kiểm tra Pod Running trước khi resize:
kubectl get pod container-resize-demo -n compute-lab -o wide
kubectl get pod container-resize-demo -n compute-lab -o yaml
```

Ghi nhận `metadata.uid`, CPU/memory ở `spec`, `status.containerStatuses[*].resources`, `restartCount`, `status.qosClass`. Chạy lệnh `kubectl patch ... --subresource=resize` từ phần 5.3 **chỉ khi** xác nhận phiên bản và quyền ghi subresource.

Sau patch, quan sát bằng lệnh phần 5.4 cho tới khi status kubelet phản ánh CPU 200m hoặc điều kiện báo lỗi. Không ghi “thành công” khi chỉ có kết quả API patch.

### Bước 4 — Nhánh C: resize Pod-level khi gate được hỗ trợ

Chỉ trên cluster hỗ trợ `InPlacePodLevelResourcesVerticalScaling`, dùng Pod `pod-budget-demo` đã chạy từ nhánh A:

```bash
# Xem trạng thái trước khi ghi:
kubectl get pod pod-budget-demo -n compute-lab -o yaml

# LỆNH GHI, dùng lệnh ở phần 6.1 khi đủ điều kiện:
# kubectl patch pod pod-budget-demo ... --subresource=resize ...

# Kiểm tra sau khi patch:
kubectl get pod pod-budget-demo -n compute-lab -o yaml
kubectl describe pod pod-budget-demo -n compute-lab
```

Lệnh patch đầy đủ đã có trong phần 6.1; dòng ở đây là chú thích nhắc bước, **không** phải lệnh trực tiếp chạy. Đặc biệt đối chiếu Pod-level `spec.resources`, resize conditions, kubelet status và các limit/runtime metrics được phép quan sát. Không dựa vào `kubectl top` để chứng minh **limit mới**: metrics-server chủ yếu cho biết usage, không phải mọi giá trị cgroup.

### Bước 5 — Dọn dẹp đúng phạm vi

Chỉ xóa những Pod lab do bạn tạo, không xóa namespace chia sẻ:

```bash
kubectl delete pod pod-budget-demo container-resize-demo -n compute-lab --ignore-not-found
```

Nếu còn Deployment `web` ở phần minh họa do bạn tự triển khai trong lab, cần dọn riêng bằng quy trình được phép. **Không** thử delete/recreate production Pod để quan sát resize vì có thể gây gián đoạn và mất state gắn với Pod.

## 9. Deployment, HPA, VPA và GitOps: ai sở hữu tài nguyên mong muốn?

Điều quan trọng trong vận hành thực tế: **in-place patch Pod** thay đổi trạng thái của **một Pod hiện hữu**, còn Deployment/StatefulSet quản lý **Pod template cho các Pod được tạo sau này**.

### 9.1 Khi một Pod do Deployment sở hữu

Một Deployment có Pod template CPU 100m, nhưng người vận hành in-place resize một Pod lên 200m:

- Pod đang chạy có thể được kubelet cấp 200m nếu request được chấp nhận.
- **Deployment template vẫn ghi 100m** nếu chưa sửa.
- Khi Pod bị thay vì rollout, scale hoặc node failure, Pod mới có thể trở lại 100m.
- Nếu muốn trạng thái dài hạn **nhất quán và có thể tái lập**, cập nhật nguồn Deployment template/Helm/GitOps theo quy trình. Nhưng đổi template lại có thể tạo revision/rollout và Pod mới; không được hứa rằng update template tự động đồng bộ in-place cho Pod đang chạy.

Đây là lý do phải xác định **nguồn chân lý** trước khi dùng `kubectl patch pod --subresource=resize` trên workload controller-managed.

### 9.2 HPA và VPA không tương đương

| Cơ chế | Nó điều chỉnh gì? | Liên hệ với resize |
|---|---|---|
| **HPA** | Số replica dựa trên metric (CPU utilization hoặc metric khác). | Không đồng nghĩa tự thay CPU request/limit; thay request có thể ảnh hưởng chỉ số CPU utilization của HPA. |
| **VPA** | Đề xuất/điều chỉnh request tài nguyên theo dữ liệu sử dụng, tùy bản VPA và update mode. | Một số phiên bản/controller có hỗ trợ in-place hoặc chế độ như `InPlaceOrRecreate`; phải kiểm tra plugin/policy thực tế. |
| **Deployment RollingUpdate** | Quản lý các Pod/ReplicaSet khi template đổi. | Có thể tạo Pod mới với request/limit mới, không yêu cầu feature gate resize tại chỗ. |
| **Pod `/resize`** | Điều chỉnh CPU/memory của Pod đang chạy khi hỗ trợ. | Không tự cập nhật bản khai báo controller hay Git. |

Không để một automation in-place resize, VPA và GitOps **cùng ghi** giá trị tài nguyên mà không có quy tắc ownership/priority. Nếu hai nguồn liên tục ghi đè, có thể dẫn đến drift và thay đổi không ổn định.

### 9.3 Tác động tới quota, HPA và cost

- **Quota:** request lớn hơn có thể bị admission/kiểm tra quota từ chối hoặc làm namespace thiếu ngân sách; kiểm tra `ResourceQuota` và `LimitRange` theo phiên bản/gate hỗ trợ.
- **Capacity:** CPU/memory request mới có thể khiến node không đủ chỗ hoặc làm scheduler khó đặt Pod khác.
- **HPA CPU utilization:** CPU usage tính tỷ lệ theo request, nên thay request có thể làm thay đổi tỷ lệ hiển thị dù usage không thay.
- **Giới hạn CPU:** tăng limit có thể giảm throttling nếu node còn CPU; giảm limit có thể tăng latency và làm readiness timeout.
- **Memory:** giảm limit có rủi ro OOM; tăng memory không bảo đảm ứng dụng tự tăng heap hay cải thiện hiệu suất.
- **Chi phí:** requests cao hơn có thể giảm khả năng bin packing, tăng nhu cầu node/cluster autoscaler dù CPU thực không tăng.

## 10. Chẩn đoán thất bại theo đúng lớp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xác minh |
|---|---|---|
| `unknown field "resources"` dưới PodSpec | Cluster/version không hỗ trợ `PodLevelResources` hoặc gate/schema không phù hợp; cũng có thể sai indent. | `kubectl version`, `kubectl explain pod.spec.resources`, server dry-run, feature gates. |
| `unknown flag: --subresource` | Client `kubectl` quá cũ. | Kiểm tra client version; dùng bản tương thích đã được tổ chức duyệt. |
| API báo resize không được phép | Server chưa hỗ trợ subresource, gate tắt, policy/admission hoặc quyền RBAC thiếu. | Xem error status, API server version và quyền `pods/resize`. |
| `Forbidden` với `pods/resize` | RBAC thiếu quyền trên subresource. | `kubectl auth can-i patch pods/resize -n compute-lab`; xin đúng quyền tối thiểu. |
| `spec` mới nhưng `status.resources` cũ | Kubelet chưa xử lý xong, Deferred/Infeasible hoặc lỗi runtime. | Pod conditions, `status.observedGeneration`, events và node capacity. |
| `PodResizePending: Deferred` | Node chưa đủ tài nguyên ngay. | Xem allocatable, request workload khác, kế hoạch giảm tải/rollout node lớn hơn. |
| `PodResizePending: Infeasible` | Yêu cầu lớn hơn khả năng của node hiện tại hoặc policy cứng. | Điều chỉnh mức khả thi hoặc di chuyển workload có kiểm soát. |
| Resize CPU thành công nhưng latency xấu hơn | CPU limit mới quá thấp hoặc app/GC chịu áp lực. | CPU throttling, workload metric và readiness. |
| Resize memory làm restart/OOM | `resizePolicy: RestartContainer` hoặc giảm limit dưới usage, race OOM. | `restartCount`, events, memory working set, log và policy. |
| Thử đổi QoS bị từ chối | Guaranteed/Burstable/BestEffort class không được chuyển trong in-place resize. | Giữ rule QoS cũ hoặc thay Pod có kiểm soát. |
| Pod-level request nhỏ hơn tổng container requests | Validation của Pod-level resize không cho phép. | Đối chiếu từng container, init/sidecar liên quan và budget Pod. |
| Pod-level limit nhỏ hơn limit container riêng | Không đáp ứng ràng buộc Pod-level limit vs individual container limit. | Điều chỉnh limit ở đúng tầng, không giảm dưới từng container. |
| Pod đang dùng Windows/static CPU manager | Resize không được hỗ trợ với tổ hợp này. | OS, kubelet policy, tài liệu runtime; chọn rollout thay Pod. |
| Deployment mới quay về resource cũ | Chỉ patch Pod, chưa sửa Pod template/Git. | So `Deployment.spec.template.spec.containers[].resources` hoặc `spec.template.spec.resources` với Pod. |
| `kubectl top` không phản ánh limit | `top` báo usage, không phải toàn bộ limit/allocated resource. | Xem Pod status/metrics cgroup theo quyền, không chỉ CPU usage. |
| Server dry-run thành công nhưng Pod Pending | Capacity, quota, image, scheduling, runtime hoặc gate node khác. | Pod events, node/kubelet version, requests và pressure. |

### 10.1 Quy trình điều tra không sửa bừa

1. **Đúng cluster và node:** current context, API version, kubelet version/OS, gate đúng?
2. **Đúng field:** đang đổi `Pod.spec.resources` hay `Pod.spec.containers[].resources`? Có sai indent trong Deployment template?
3. **Đúng loại tài nguyên:** CPU/memory/hugepages; cái nào chỉ khai báo, cái nào hỗ trợ resize tại chỗ?
4. **Đúng quyền:** có RBAC `patch pods/resize`, quota, admission? Đừng xin `cluster-admin` chỉ để thử.
5. **Đúng desired spec:** API đã chấp nhận và tăng `metadata.generation` chưa?
6. **Đúng runtime:** `status.containerStatuses[].resources`/allocated, conditions, events, node capacity, cgroup?
7. **Đúng ứng dụng:** restartCount, readiness, latency, CPU throttle/OOM, heap và connection draining?
8. **Đúng nguồn chân lý:** Deployment/StatefulSet/Helm/GitOps/VPA có ghi đè hoặc tạo Pod mới không?

## 11. Chọn cơ chế nào trong từng tình huống?

### Tình huống A — Cần tăng CPU cho Pod API nhưng giữ kết nối hiện hữu

Cluster chạy Kubernetes v1.35+ phù hợp, Pod ở Linux node, `cpu resizePolicy: NotRequired`, node còn tài nguyên. Có thể cân nhắc **container-level in-place resize qua `/resize`** cho Pod đang chạy, xác nhận status và latency, rồi cập nhật controller template theo quy trình dài hạn. Nếu Pod nằm trên node thiếu capacity và request Deferred, không coi lệnh patch là giải pháp tức thời.

### Tình huống B — Hai container chia sẻ ngân sách chung

Một app có container chính và sidecar; nhu cầu CPU của mỗi container thay đổi luân phiên. Trên cluster v1.34+ đã bật `PodLevelResources`, ngân sách cấp Pod cho CPU/memory có thể giúp chia sẻ phần chưa sử dụng giữa các container trong giới hạn chung. Nếu có static CPU/NUMA policy, phải đánh giá thêm feature `PodLevelResourceManagers` và các ràng buộc node; không áp mặc định.

### Tình huống C — Muốn đổi ngân sách Pod khi đang chạy

Ở cluster v1.34 có PodLevelResources beta nhưng **chưa có** Pod-level in-place resize beta. Không được tự giả định `kubectl patch pod --subresource=resize` sẽ đổi `Pod.spec.resources`. Với v1.36+ có hỗ trợ gate/node thích hợp, có thể thử trên lab. Nếu không, cập nhật controller Pod template và thay Pod theo chiến lược.

### Tình huống D — Giảm memory limit để “tối ưu chi phí”

Memory usage Pod đang cao và application heap không thể thu nhỏ an toàn. In-place giảm limit có rủi ro OOM; kubelet best-effort không bảo đảm an toàn. Nên đo working set/heap, cấu hình app và đánh giá thay Pod có kiểm soát, hoặc điều chỉnh dần cùng giám sát.

### Tình huống E — Cluster mixed-version

API server đã nâng cấp nhưng một số node còn kubelet cũ/Windows. Pod-level config có thể được API hiểu nhưng workload trên node không tương thích. Chỉ định node pool hỗ trợ, kiểm tra gate/node capability và chạy thử trước khi mở rộng. Không lấy phiên bản control plane cao nhất làm cam kết cho mọi node.

## 12. Bài tập thực hành và câu hỏi tự kiểm tra

### 12.1 Bài tập tính toán

**Bài 1:** Một Pod có hai container. App request 200m CPU/128Mi, sidecar request 50m CPU/32Mi. Không có init containers đặc biệt và không khai báo Pod-level resources. Hỏi request CPU/memory gần đúng của Pod (chưa tính overhead) là bao nhiêu?

**Gợi ý:** 250m CPU và 160Mi memory theo trường hợp hai container thông thường; nếu có init containers/sidecar đặc biệt thì dùng quy tắc effective Pod resource.

**Bài 2:** Pod-level CPU request = 400m, hai container lần lượt request 200m và 100m. Có nên scheduler cộng thành 700m? Vì sao?

**Gợi ý:** Không; với CPU đã khai báo ở Pod-level, Pod budget được ưu tiên cho resource đó. Cần kiểm tra cả validation và admission theo phiên bản.

**Bài 3:** Pod-level CPU limit = 600m, app limit = 400m, helper limit = 400m. Tổng limit container là 800m. Manifest có nhất thiết bị coi sai vì tổng 800m lớn hơn limit Pod 600m không?

**Gợi ý:** Không nhất thiết: từng container không vượt 600m, tổng limit có thể lớn hơn ngân sách Pod vì chia sẻ; lúc cả hai sử dụng tối đa, giới hạn tổng Pod vẫn áp dụng.

### 12.2 Bài tập theo phiên bản

1. Cluster v1.32 chưa bật feature gate. Có nên dùng `Pod.spec.resources` trong manifest chung không?
2. Cluster v1.34 beta hỗ trợ Pod-level budget. Có thể mặc định resize ngân sách Pod đã chạy qua `/resize` không?
3. Cluster v1.35 stable hỗ trợ container CPU/memory in-place. Pod-Level in-place có chắc bật mặc định không?
4. Cluster v1.36 beta và feature gate đủ. Trường nào được patch cho Pod-level CPU? Trường nào là container-level?
5. Vì sao phiên bản `kubectl` mới không chứng minh kubelet trên node hỗ trợ tính năng?
6. Nếu gate `PodLevelResources` bật nhưng `PodLevelResourceManagers` tắt, có nên hứa NUMA alignment cấp Pod giống container-level không?
7. Tại sao Windows Pod không thể dùng mặc định cùng manifest Pod-level/resize như Linux trên v1.37?
8. Tại sao có thể chọn rollout thay Pod dù cluster hỗ trợ in-place resize?
9. In-place resize CPU có thể làm thay đổi QoS class của Pod đang tồn tại không?
10. Nếu `PodResizePending: Infeasible`, nên làm gì để không vượt node capacity?
11. Vì sao `kubectl rollout status deployment/...` và `kubectl patch pod --subresource=resize` là hai quy trình khác nhau?
12. Cần lưu dấu những gì để xác nhận resize thực sự có hiệu lực ở runtime và ứng dụng?

**Đáp án ngắn:** (1) Không nên mặc định; cần bật gate và thử đúng môi trường. (2) Không; pod-level in-place có feature gate riêng từ v1.35 alpha/v1.36 beta. (3) Không, là hai tính năng khác. (4) Pod-level là `Pod.spec.resources`; container-level là `spec.containers[].resources`. (5) API server/kubelet/runtime/gate khác nhau. (6) Không, quản lý NUMA cấp Pod có gate riêng. (7) Phạm vi hỗ trợ Windows khác Linux. (8) Để thay PodSpec khác, bảo đảm template tái lập, hoặc do giới hạn runtime/QoS/chính sách. (9) Không. (10) Giảm request, chọn node lớn hơn/rollout theo quy trình và giám sát. (11) Một bên cập nhật controller/Pod template và theo dõi rollout, bên kia yêu cầu đổi tài nguyên Pod hiện hữu. (12) Spec, status.resources, conditions, observedGeneration, restartCount, CPU throttle/OOM và request/latency thực.

## Tài liệu tham khảo chính thức

- [Kubernetes: Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — request/limit, `Pod.spec.resources`, loại tài nguyên được hỗ trợ và runtime enforcement.
- [Kubernetes: Assign Pod-level CPU and memory resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-pod-level-resources/) — Pod-level feature gate, tương quan với container-level và các giới hạn.
- [Kubernetes: Resize CPU and Memory Resources assigned to Containers](https://kubernetes.io/docs/tasks/configure-pod-container/resize-container-resources/) — container `resizePolicy`, `/resize`, trạng thái và hạn chế.
- [Kubernetes: Resize CPU and Memory Resources assigned to Pods](https://kubernetes.io/docs/tasks/configure-pod-container/resize-pod-resources/) — Pod-level in-place resize, validation và điều kiện prerequisite.
- [Kubernetes: Feature Gates](https://kubernetes.io/docs/reference/command-line-tools-reference/feature-gates/) — mốc alpha/beta/stable của từng feature gate.
- [Kubernetes: Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — các điều kiện Pod và cơ chế resize.
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — ngân sách namespace và admission.
- [Kubernetes: Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Pod template, rollout và khả năng tái lập trạng thái.

## Kết luận

**Hỗ trợ tài nguyên cấp Pod không đồng nghĩa hỗ trợ resize cấp Pod tại chỗ.** `PodLevelResources` cho phép khai báo ngân sách CPU/memory/hugepages ở `Pod.spec.resources` trên các bản hỗ trợ; `InPlacePodVerticalScaling` điều chỉnh CPU/memory của **container** qua `pods/resize`; còn `InPlacePodLevelResourcesVerticalScaling` cho phép đổi **ngân sách cấp Pod** khi gate và node/runtime đáp ứng. Trong mọi trường hợp, **API patch thành công không có nghĩa kubelet đã áp xong**: phải đối chiếu desired spec, allocated/actual status, resize conditions, restart và sức khỏe ứng dụng. Với Deployment/GitOps, phải quản lý đồng thời **Pod hiện tại** và **Pod template cho lần tạo sau**. Kiểm tra phiên bản/gate và dùng lab trước khi thay đổi production giúp giữ trạng thái mong muốn và vận hành Kubernetes an toàn.
