# Phân biệt gián đoạn có chủ đích với sự cố ngoài dự kiến

> **Chương:** Khả dụng và gián đoạn
>
> **Phạm vi:** Kubernetes trong vận hành DevOps: duy trì khả dụng của workload khi cập nhật Deployment, bảo trì node, thay đổi số replica và khi xảy ra lỗi ngoài dự kiến. Bài học tập trung vào cách phân loại sự kiện, chọn biện pháp kiểm soát phù hợp và kiểm chứng tác động đối với người dùng.

## 1. Vì sao phải phân biệt hai loại gián đoạn?

Một ứng dụng đang chạy trên Kubernetes có thể mất khả dụng khi container hoặc Pod dừng phục vụ yêu cầu. Tuy nhiên, nguyên nhân dẫn tới trạng thái đó rất khác nhau:

- Nhân sự vận hành lên lịch bảo trì node và yêu cầu di chuyển Pod để làm việc an toàn.
- Pipeline triển khai phiên bản mới và controller thay thế các Pod theo chiến lược rolling update.
- Một node bị mất nguồn, kết nối mạng bị chia cắt, container bị OOM hoặc ứng dụng crash.
- Một thay đổi có chủ đích vô tình làm lộ bug, khiến các Pod mới không thể Ready.

Trường hợp thứ nhất và thứ hai có **hành động được chủ động khởi phát** và có thể lập kế hoạch. Trường hợp thứ ba là **sự cố ngoài dự kiến**. Trường hợp thứ tư có cả hai chiều: thao tác rollout được lên kế hoạch, nhưng việc ứng dụng mất khả dụng là hậu quả ngoài dự kiến.

Vì vậy cần tách hai câu hỏi:

1. **Sự kiện nào khiến Pod dừng, được thay thế hoặc ngừng nhận traffic?** Đây là trục *nguyên nhân và khả năng kiểm soát*.
2. **Người dùng có bị ảnh hưởng không, ảnh hưởng bao lâu và bao nhiêu?** Đây là trục *kết quả khả dụng*.

Một sự kiện chủ động không bảo đảm không có downtime. Ngược lại, một node chết bất ngờ có thể không gây lỗi cho người dùng nếu hệ thống còn replica khỏe ở những failure domain khác.

### Mục tiêu sau bài học

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **voluntary disruption** (gián đoạn có chủ đích) và **involuntary disruption** (gián đoạn ngoài dự kiến) trong Kubernetes.
2. Giải thích vì sao **PodDisruptionBudget (PDB)**, **Eviction API**, chiến lược **RollingUpdate** và các cơ chế phục hồi không giải quyết cùng một loại vấn đề.
3. Đọc trạng thái Deployment, Pod, PDB và node để xác định tác động thực tế thay vì chỉ dựa vào một Event.
4. Lập runbook bảo trì node và xử lý node outage, kiểm tra readiness, EndpointSlice và SLI trước/sau can thiệp.
5. Thực hành rollout trong namespace riêng và quan sát ngân sách gián đoạn của ứng dụng nhiều replica.

## 2. Khái niệm: voluntary và involuntary disruption

### 2.1. Gián đoạn có chủ đích

**Voluntary disruption** là việc Pod bị dừng hoặc loại khỏi phục vụ do một hành động vận hành/chuyển đổi được khởi phát có ý thức. Tùy con đường thực hiện, có thể có cơ chế điều phối trước khi Pod bị dừng.

Ví dụ phổ biến:

- Bảo trì node bằng `kubectl drain` để di dời workload.
- Hệ thống quản lý node sử dụng **Eviction API** để giải phóng Pod trước khi thay thế node.
- Người vận hành chủ động xóa Pod hoặc scale down một workload.
- Cập nhật Pod template, dẫn tới rollout thay thế Pod.
- Thay đổi quy mô hoặc cấu trúc cluster bằng công cụ điều phối có thao tác di dời Pod.

Không phải mọi hành động trên đều được PDB chặn. **PDB chủ yếu được thực thi qua Eviction API**; xóa trực tiếp Pod, giảm replica hoặc cơ chế rolling update có thể đi theo con đường khác và không bị PDB làm bộ điều khiển chặn thao tác.

Trong thực tế, mục tiêu của hành động có chủ đích là bảo trì, tối ưu hay nâng cấp; **mất traffic/khả dụng ngoài mong muốn vẫn cần được xem là sự cố** để điều tra.

### 2.2. Gián đoạn ngoài dự kiến

**Involuntary disruption** xảy ra khi Pod trở nên không khả dụng vì lỗi hoặc thay đổi ngoài khả năng điều phối trước của workload:

- Node mất nguồn, hỏng phần cứng hoặc kernel panic.
- Node bị ngắt mạng, mất liên hệ với control plane.
- Container bị OOMKilled, lỗi runtime hoặc crash liên tục.
- Cạn đĩa, memory pressure và các điều kiện node dẫn tới lỗi hoặc eviction do áp lực tài nguyên.
- Lỗi kết nối đến phụ thuộc, storage hay mạng làm ứng dụng không thể phục vụ request.
- Lỗi hệ thống khiến Pod mất trạng thái Ready dù không có kế hoạch bảo trì.

Một số lỗi gây dừng Pod; một số chỉ làm Pod còn chạy nhưng không thể phục vụ traffic. Với mục tiêu **khả dụng**, cả hai đều đáng theo dõi.

Kubernetes có thể tự phục hồi bằng cách restart container, tạo Pod thay thế, chuyển workload sang node khác hoặc cập nhật EndpointSlice. Tốc độ và mức độ phục hồi phụ thuộc workload controller, node, scheduler, capacity, readiness và tình trạng của những dependency.

### 2.3. Bảng so sánh

| Khía cạnh | Có chủ đích | Ngoài dự kiến |
|---|---|---|
| Nguồn kích hoạt | Kế hoạch bảo trì, rollout, scale, yêu cầu eviction | Lỗi ứng dụng, node, mạng, bộ nhớ, storage |
| Có thể chọn thời điểm? | Thường có | Thường không |
| Có thể kiểm soát trình tự? | Có thể, qua rollout/eviction/runbook | Chủ yếu là phòng ngừa và phục hồi sau lỗi |
| PDB có bảo vệ? | Với eviction qua Eviction API, theo điều kiện | Không ngăn được sự cố; Pod không Ready vẫn ảnh hưởng ngân sách |
| Cơ chế then chốt | PDB, Eviction API, rollout strategy, graceful shutdown | Replica, health probes, scheduling, self-healing, failure-domain spread |
| Tín hiệu xác minh | PDB, rollout, Events, số Pod Ready, SLI | Events node/Pod, restart/termination reason, health, SLI |
| Rủi ro điển hình | Evict quá nhiều Pod, cấu hình drain/rollout sai | Hỏng nhiều replica, node outage, nghẽn dependency |
| Mục tiêu | Giới hạn tác động của thay đổi đã lên kế hoạch | Chịu lỗi, phát hiện nhanh, khôi phục dịch vụ |

**Không nên phân loại chỉ từ cột `STATUS` của `kubectl get pods`.** Cùng một `Terminating` hoặc `Pending` có thể xuất hiện trong nhiều kịch bản. Cần biết ai/điều gì khởi phát, có lịch bảo trì hay rollout nào và mức ảnh hưởng người dùng.

## 3. Một chuỗi disruption trong Kubernetes diễn ra thế nào?

~~~mermaid
flowchart TD
    A["Pod đang phục vụ traffic"] --> B{"Có sự kiện làm Pod<br/>mất khả năng phục vụ?"}
    B -- "Yêu cầu có chủ đích" --> C{"Có dùng<br/>Eviction API?"}
    C -- "Có" --> D["Kiểm tra PDB / điều kiện eviction"]
    D -- "Cho phép" --> E["Pod termination và thay thế<br/>theo controller"]
    D -- "Từ chối tạm thời" --> F["Giữ Pod; bên yêu cầu retry<br/>hoặc điều tra ngân sách"]
    C -- "Không" --> G["Controller/xóa Pod trực tiếp<br/>áp dụng quy tắc riêng"]
    B -- "Lỗi ngoài dự kiến" --> H["Node/Pod/container<br/>không còn Ready/Running"]
    H --> I["Kubelet/controller/scheduler<br/>cố gắng khôi phục"]
    E --> J["Readiness & EndpointSlice<br/>cập nhật tuyến phục vụ"]
    G --> J
    I --> J
    J --> K["Đo lỗi/latency và<br/>khả dụng người dùng"]
~~~

Trong sơ đồ này:

- **PodDisruptionBudget không tạo replica mới.** Deployment/ReplicaSet hoặc controller tương ứng quản lý trạng thái mong muốn, còn scheduler chọn node phù hợp.
- **Eviction API** là một con đường yêu cầu loại Pod theo cơ chế có xem xét PDB. Nếu bị từ chối do ngân sách, bên gọi thường cần retry sau; không tự suy rằng Pod hoặc node đã hỏng.
- **RollingUpdate** dùng chiến lược riêng của workload controller; PDB không phải bộ giới hạn trực tiếp của Deployment/StatefulSet rolling update.
- **Readiness** quyết định Pod được xem là sẵn sàng phục vụ; kube-proxy, EndpointSlice và dataplane cập nhật hướng lưu lượng, nhưng còn độ trễ lan truyền, kết nối đang mở và thời gian shutdown của ứng dụng.

Điểm cuối của cả hai nhánh là đo **kết quả**: request có còn thành công, độ trễ có vượt SLO và các chức năng quan trọng có bị gián đoạn không.

## 4. PodDisruptionBudget bảo vệ điều gì?

### 4.1. PDB là ngân sách gián đoạn, không phải công cụ phục hồi

**PodDisruptionBudget** là tài nguyên `policy/v1` mô tả số Pod của một nhóm workload cần được duy trì đủ khỏe khi xử lý **voluntary eviction** qua Eviction API.

Ví dụ: Deployment `checkout-api` có 3 Pod Ready. Muốn luôn duy trì ít nhất 2 Pod khi một công cụ drain node yêu cầu eviction, có thể dùng PDB:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: orders
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout-api
~~~

Các Pod được chọn phải cùng namespace với PDB và có label `app: checkout-api`. PDB này giả định các Pod thuộc workload có scale controller phù hợp (ví dụ Deployment) để Kubernetes tính số Pod dự kiến.

Khi cả 3 Pod Ready, ngân sách thông thường có thể cho phép **1 eviction** tại một thời điểm. Nếu chỉ còn 2 Pod khỏe, ngân sách có thể là **0**, và yêu cầu eviction mới bị chặn cho tới khi có thêm Pod Ready. Tuy nhiên đây chỉ là một lát cắt; các trường trạng thái và eviction đang chờ xử lý quyết định giá trị thực.

### 4.2. minAvailable và maxUnavailable

PDB hỗ trợ chọn **một trong hai**:

- `minAvailable`: số lượng hoặc tỷ lệ Pod phải còn **healthy**.
- `maxUnavailable`: số lượng hoặc tỷ lệ Pod được phép không healthy, dựa vào quy mô workload do controller quản lý.

Không khai báo đồng thời hai trường trong cùng một PDB.

Ví dụ `maxUnavailable`:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: orders
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
~~~

Với một workload 3 replica, `minAvailable: 2` và `maxUnavailable: 1` thường cho kết quả tương đương khi không có tình huống đặc biệt. Với tỷ lệ phần trăm, Kubernetes làm tròn theo quy tắc của trường: nên tính cụ thể với từng replica count, không tự suy rằng “30% của 3 Pod” là con số liên tục.

| Replicas dự kiến | PDB | Pod khỏe tối thiểu (thông thường) | Khi tất cả Ready, eviction được phép (thông thường) |
|---:|---|---:|---:|
| 3 | `minAvailable: 2` | 2 | 1 |
| 3 | `maxUnavailable: 1` | 2 | 1 |
| 5 | `minAvailable: 4` | 4 | 1 |
| 5 | `maxUnavailable: 20%` | 4 | 1 |
| 3 | `maxUnavailable: 30%` | 2 | 1 (phần trăm làm tròn lên) |

Cách tính giản lược khi một controller quy định số replica mong muốn:

~~~text
desiredHealthy ≈ replicas - allowedUnavailable
disruptionsAllowed ≈ max(0, currentHealthy - desiredHealthy - pendingEvictions)
~~~

Biểu thức giúp hình dung, **không thay cho logic trạng thái Kubernetes**; PDB controller còn xử lý thông tin từ scale controller, điều kiện Pod, những yêu cầu eviction đang được ghi nhận và việc làm tròn. Luôn đọc `status.disruptionsAllowed` thực tế trước thao tác.

### 4.3. Các trường trạng thái PDB

~~~bash
kubectl -n orders get pdb
kubectl -n orders describe pdb checkout-api
kubectl -n orders get pdb checkout-api -o yaml
~~~

Các trường cần hiểu:

| Trường | Ý nghĩa |
|---|---|
| `status.currentHealthy` | Số Pod được tính là khỏe ở thời điểm controller quan sát |
| `status.desiredHealthy` | Số Pod healthy tối thiểu theo budget |
| `status.expectedPods` | Số Pod dự kiến do scale controller xác định |
| `status.disruptionsAllowed` | Số eviction tự nguyện có thể được chấp nhận lúc này |
| `status.disruptedPods` | Các Pod được ghi nhận đang trong tiến trình disruption |
| `status.conditions` | Tín hiệu như điều kiện DisruptionAllowed và lý do hiện tại |
| `status.observedGeneration` | Thế hệ PDB đã được controller quan sát, hỗ trợ xác minh status có cập nhật theo spec hay chưa |

Trường `currentHealthy` phản ánh khả năng healthy theo cơ chế đánh giá của PDB, liên quan trạng thái Ready. Nó **không thay thế** kiểm tra SLI HTTP/gRPC, latency, kết nối database hay tính đúng của ứng dụng.

**Lưu ý selectors:** với `policy/v1`, một selector rỗng có thể chọn tất cả Pod trong namespace, khác hành vi của API `policy/v1beta1` cũ. Để tránh vô tình tác động workload khác, định nghĩa `matchLabels` rõ ràng và khớp chính xác tập Pod cần bảo vệ.

### 4.4. PDB không bảo vệ những trường hợp nào?

PDB **không**:

1. Ngăn hỏng node, lỗi mạng, OOMKilled hay container crash.
2. Tự tăng replica, tự sửa readiness hoặc tự phục hồi ứng dụng.
3. Chặn trực tiếp mọi lệnh `kubectl delete pod`; thao tác xóa trực tiếp có thể bỏ qua con đường kiểm tra PDB của Eviction API.
4. Giới hạn trực tiếp tiến trình thay thế Pod của Deployment/StatefulSet **rolling update**; các controller này có cơ chế riêng.
5. Cam kết không có downtime nếu ứng dụng chỉ có một replica, readiness sai, quá ít capacity hoặc toàn bộ replica tập trung trên một node.
6. Bảo đảm database, cache và dependency phục vụ được traffic khi Pod phía trước vẫn Ready.

Pod mất khả dụng do sự cố ngoài dự kiến vẫn có thể **làm giảm ngân sách eviction**, vì số Pod healthy đã giảm. Điều đó là chủ ý: khi cluster đang yếu, controller hạn chế thêm disruption tự nguyện.

### 4.5. Pod chưa healthy và chính sách unhealthyPodEvictionPolicy

Một Pod có thể bị lỗi readiness hoặc đang chờ khởi động, khiến thao tác drain khó tiến triển. Trường `unhealthyPodEvictionPolicy` trong PDB điều chỉnh cách Eviction API xử lý **Pod đang chạy nhưng chưa khỏe**:

- `IfHealthyBudget` là hành vi mặc định: chỉ cho phép eviction Pod unhealthy trong những điều kiện ngân sách sức khỏe cho phép.
- `AlwaysAllow` cho phép eviction Pod unhealthy đang chạy để tránh để một Pod bị lỗi chặn quá trình drain kéo dài.

Ví dụ nếu thực sự cần cho phép evict Pod unhealthy:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: orders
spec:
  minAvailable: 2
  unhealthyPodEvictionPolicy: AlwaysAllow
  selector:
    matchLabels:
      app: checkout-api
~~~

Hãy xác minh phiên bản Kubernetes hỗ trợ trường này và ý nghĩa trong cluster hiện tại. `AlwaysAllow` **không làm Pod khỏe hơn** và không biến PDB thành vô hiệu cho Pod đang khỏe; nó dành cho tình huống Pod chưa khỏe cần được giải phóng khỏi node. Cần theo dõi vì thiếu capacity hoặc lỗi cấu hình có thể khiến Pod thay thế tiếp tục chưa Ready.

## 5. Eviction API và drain node: một thao tác có chủ đích

### 5.1. Cordon, drain, uncordon là ba hành động khác nhau

- **Cordon:** đánh dấu node unschedulable để scheduler không đặt Pod mới thông thường lên node đó. **Không** tự di chuyển Pod đang chạy.
- **Drain:** chuẩn bị node cho bảo trì bằng cách cố gắng loại các Pod phù hợp, thường thông qua Eviction API, và chờ chúng được di dời/xóa theo điều kiện.
- **Uncordon:** cho phép scheduler đặt Pod lên node trở lại sau khi bảo trì xong.

Ví dụ lệnh:

~~~bash
kubectl cordon <TEN_NODE>
kubectl drain <TEN_NODE> --ignore-daemonsets --timeout=10m
kubectl uncordon <TEN_NODE>
~~~

Đây là **runbook minh họa**, không phải hướng dẫn chạy ngay trên mọi cluster. `drain` có thể tác động nhiều namespace và workload trên cùng node. Kiểm tra trước những Pod, PDB, storage và capacity liên quan; thực hiện trong cửa sổ bảo trì phù hợp. Không dùng lệnh này trên cluster thật nếu chưa được phê duyệt.

`--ignore-daemonsets` chấp nhận việc DaemonSet Pod không bị drain xóa theo cách Pod thông thường. Lệnh có thể cần tùy chọn khác cho Pod dùng `emptyDir`; `--delete-emptydir-data` chấp nhận mất dữ liệu ephemeral khi Pod bị xóa. Không thêm cờ này máy móc nếu workload dựa vào dữ liệu cục bộ.

### 5.2. Vì sao PDB khiến drain dừng?

Giả sử ba Pod `checkout-api` có PDB `minAvailable: 2`. Nếu một Pod đã mất Ready, chỉ còn hai Pod healthy. Khi drain node chứa một Pod healthy, eviction có thể bị từ chối tạm thời vì sẽ giảm healthy xuống dưới 2.

Bên gọi Eviction API có thể nhận lỗi từ chối do budget (ví dụ HTTP 429 trong một số trường hợp), `kubectl drain` thường retry và tiếp tục chờ. Hướng xử lý:

1. Kiểm tra PDB `disruptionsAllowed`, `currentHealthy`, `desiredHealthy`.
2. Kiểm tra Pod chưa Ready vì sao: image, readiness, capacity, network, storage hay bug.
3. Khôi phục sức khỏe/khả năng lên lịch của Pod trước; xác nhận tăng replica hoặc sửa lỗi ứng dụng có phù hợp.
4. Chỉ khi đánh giá rõ tác động mới cân nhắc thay đổi PDB có kiểm soát.

**Không xóa PDB để “cho drain chạy qua”** khi chưa có phương án chịu tải và khôi phục. Làm vậy có thể cho phép mất những replica khỏe cuối cùng.

### 5.3. Force delete và bypass PDB

Các thao tác xóa Pod trực tiếp, đặc biệt với các tùy chọn cưỡng bức hoặc sử dụng công cụ không đi qua Eviction API, có thể không chịu ràng buộc PDB. Trong các tình huống cần giải phóng node gấp, đó là quyết định rủi ro riêng và phải cân nhắc khả dụng thực tế.

Không nhầm cờ `--force` của `kubectl drain` với “bỏ qua mọi PDB”; ý nghĩa chính của cờ này liên quan cho phép drain tiếp tục khi có Pod không được controller quản lý hoặc các điều kiện nhất định theo phiên bản CLI. Muốn hiểu lệnh đang làm gì, đọc thông báo trả về và tài liệu phiên bản `kubectl` đang dùng.

## 6. RollingUpdate chủ động: có một bộ điều khiển khác

Khi thay đổi Pod template trong Deployment, Kubernetes tạo ReplicaSet mới và tiến hành thay Pod cũ theo `strategy.rollingUpdate`.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: registry.example.invalid/checkout-api:1.8.3
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
~~~

Với `replicas: 3`:

- `maxSurge: 1` cho phép Deployment tạm thời chạy thêm một Pod so với số replica mong muốn trong rollout.
- `maxUnavailable: 0` yêu cầu controller cố duy trì số Pod available theo ngưỡng của strategy trong quá trình rollout.
- Readiness probe phải phản ánh khả năng thực sự xử lý request, nếu không controller có thể coi Pod mới đã available quá sớm.
- Nếu Pod mới không Ready, rollout có thể chậm hoặc dừng; xem `progressDeadlineSeconds` và điều kiện `Progressing` của Deployment.

**Phân biệt với PDB:** các Pod unavailable/deleted do rolling update có thể được tính vào trạng thái ngân sách PDB, nhưng Deployment **không bị PDB điều khiển giới hạn tiến trình rollout**. Để kiểm soát rollout, cấu hình `maxSurge`, `maxUnavailable`, readiness/startup probes và ứng dụng graceful shutdown; để kiểm soát eviction khi drain, cấu hình PDB.

Điều này quan trọng khi một người vận hành thấy PDB `disruptionsAllowed: 0` và cho rằng Deployment “không thể xóa Pod nào”. Deployment vẫn có logic cập nhật riêng; ngược lại, một rollout đã bắt đầu có thể khiến node drain phải chờ vì PDB đang cạn budget.

### 6.1. Chỉ số rollout cần đọc

~~~bash
kubectl -n orders get deployment checkout-api
kubectl -n orders describe deployment checkout-api
kubectl -n orders rollout status deployment/checkout-api --timeout=180s
kubectl -n orders get replicasets -l app=checkout-api
kubectl -n orders get pods -l app=checkout-api -o wide
~~~

Cần đối chiếu `desired`, `updated`, `ready`, `available`, version/image trên từng Pod, Events và health endpoints. Một số Pod mới hiện `Running` nhưng `Ready=False` vẫn có thể làm rollout chưa đạt mục tiêu.

### 6.2. Graceful termination và kết nối đang mở

Khi Pod bị chấm dứt có chủ đích, Kubernetes đánh dấu đang xóa và kubelet gửi tín hiệu dừng cho container theo quy trình termination. Ứng dụng cần có khả năng ngừng nhận request mới, hoàn thành request đang xử lý trong giới hạn thời gian và đóng tài nguyên.

Ví dụ Pod template:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: checkout-api
      image: registry.example.invalid/checkout-api:1.8.3
      ports:
        - containerPort: 8080
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
        periodSeconds: 5
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
~~~

Ví dụ `preStop` có tác dụng minh họa một khoảng đệm; **không mặc định thêm sleep cho mọi ứng dụng**. Hook chạy trong thời gian grace period và cần được hỗ trợ bởi image. Phân phối endpoint changes tới proxy, client keep-alive và thời gian kết thúc request thực tế không đồng nhất. Cấu hình đúng phụ thuộc giao thức, ứng dụng và đường routing.

Khi node chết bất ngờ, **không có bảo đảm rằng Pod sẽ nhận SIGTERM hoặc hoàn tất preStop**. Đây là khác biệt căn bản giữa vận hành chấm dứt Pod có điều phối và failure đột ngột.

## 7. Một lỗi ngoài dự kiến diễn ra thế nào?

### 7.1. Node mất liên lạc

Ví dụ một node ngừng báo trạng thái do mất điện hoặc network partition.

~~~mermaid
flowchart LR
    N["Node mất liên lạc"] --> A["Node conditions / Lease<br/>không cập nhật"]
    A --> B["Control plane nhận diện<br/>NotReady/Unknown"]
    B --> C["Pods trên node có thể<br/>không phục vụ traffic"]
    C --> D["Endpoint / routing<br/>và node lifecycle xử lý"]
    D --> E["Controller tạo/duy trì<br/>replica khi phù hợp"]
    E --> F["Scheduler cần node khỏe<br/>và đủ tài nguyên"]
    F --> G["Pod mới Ready; kiểm tra SLI"]
~~~

Đường phục hồi có thể mất thời gian do cơ chế phát hiện node, tolerations mặc định cho trạng thái node `not-ready`/`unreachable`, eviction do node controller, quy trình detach/attach volume và khả năng tạo Pod thay thế. Với StatefulSet dùng PersistentVolume có tính độc quyền, nguy cơ split-brain và fencing rất quan trọng; không xóa force Pod cũ chỉ để “đẩy nhanh” mà chưa biết node có thật sự tắt.

PDB không ngăn node outage vì node đã lỗi trước khi có cơ hội đàm phán eviction. Pod không Ready trên node đó thường làm giảm `currentHealthy` và giảm lượng eviction tự nguyện được phép với những node còn lại.

### 7.2. Container crash hoặc OOMKilled

Triệu chứng:

~~~text
NAME                            READY   STATUS             RESTARTS
checkout-api-6bcf5c8d76-ab123  0/1     CrashLoopBackOff   8
~~~

Kiểm tra:

~~~bash
kubectl -n orders describe pod <TEN_POD>
kubectl -n orders logs <TEN_POD> -c checkout-api --previous --tail=100
kubectl -n orders get pods -l app=checkout-api -o wide
~~~

Nếu `Last State: Terminated` có `Reason: OOMKilled`, điều tra memory usage, container limits, memory pressure và thay đổi release. Nếu Pod restart nhưng vẫn sống trên cùng node, chưa có node outage; nhưng với người dùng, việc mất endpoint hoặc request lỗi vẫn là gián đoạn ngoài dự kiến.

Kubelet có thể restart container theo `restartPolicy`; controller có thể thay Pod khi Pod thất bại hoặc bị xóa. Khả năng người dùng chịu lỗi phụ thuộc còn replica Ready và cơ chế routing đủ nhanh hay không.

### 7.3. Pod còn Running nhưng dịch vụ đã lỗi

Pod `Running` chỉ cho biết các container ở trạng thái chạy/đã khởi động theo mô hình Pod; không chứng minh request thành công. Một dependency timeout, queue nghẽn hoặc database từ chối kết nối có thể làm service mất khả dụng dù Pod vẫn Running.

Cần xem:

- `readinessProbe` có đánh dấu Pod không sẵn sàng khi không thể xử lý request không.
- Số endpoint Ready thực tế của Service.
- Tỷ lệ HTTP 5xx/gRPC errors, p95/p99 latency và timeout từ phía client.
- Logs/traces phân biệt lỗi nội bộ với lỗi dependency.

Đây là lý do phân loại disruption phải dựa cả vào **vận hành cluster** và **SLI ứng dụng**.

## 8. Nhận diện trường hợp pha trộn: thao tác chủ đích, hậu quả ngoài dự kiến

Phân loại theo hai trục giúp mô tả chính xác hơn:

| Tác nhân khởi phát | Hậu quả | Cách ghi nhận hợp lý |
|---|---|---|
| Drain node trong maintenance window, Pod di chuyển và dịch vụ không lỗi | Đạt mục tiêu bảo trì | Disruption có chủ đích, không có sự cố người dùng đáng kể |
| Drain node, toàn bộ replica nằm cùng node, ứng dụng gián đoạn | Downtime do thiếu khả năng chịu lỗi | Thao tác có chủ đích gây tác động ngoài mong đợi |
| Deployment rolling update thành công, đủ Ready/SLI ổn định | Thay đổi có kiểm soát | Rollout chủ động, không có outage |
| Deployment rollout image mới gây CrashLoopBackOff | Mất availability sau deploy | Rollout chủ động, **lỗi ứng dụng ngoài mong đợi** |
| Node mất điện, replica ở zone khác còn khỏe | Không gián đoạn người dùng | Sự cố hạ tầng ngoài dự kiến đã được hệ thống chịu lỗi |
| Node mất điện khiến Pod duy nhất dừng | Mất dịch vụ | Sự cố ngoài dự kiến, thiếu dự phòng |

Không phân loại outage là “bảo trì có kế hoạch” chỉ vì nó xảy ra trong maintenance window. Ngược lại, không gọi mọi Pod termination là incident nếu hệ thống hoàn tất rollout với các SLI giữ trong ngưỡng.

### 8.1. Ví dụ chuỗi sự kiện khi deploy lỗi

~~~text
09:00  Deployment image v2.1 được rollout theo kế hoạch.
09:01  ReplicaSet mới tạo Pod; Pod mới CrashLoopBackOff.
09:02  Readiness thất bại, không có endpoint mới Ready.
09:03  Replica cũ vẫn phục vụ nếu strategy/capacity cho phép.
09:06  Tiến trình rollout vượt deadline; điều kiện Progressing=False.
09:08  Nhóm vận hành rollback theo runbook.
09:10  Tỷ lệ lỗi giảm, replica mong muốn quay lại Ready.
~~~

Từ chuỗi này có thể tách ba vấn đề: **thao tác chủ động** (rollout), **lỗi bất thường** (Pod mới crash) và **tác động người dùng** (có thể có hoặc không, tùy replica cũ và luồng traffic).

## 9. Đo khả dụng thật sự của hệ thống

Một số metric của Kubernetes giúp biết Pod/Deployment có đáp ứng cấu hình mong muốn:

| Tầng | Dữ liệu nên xem | Giới hạn |
|---|---|---|
| Deployment | Desired, Available, Updated, Unavailable replicas; rollout conditions | Không đo trực tiếp trải nghiệm người dùng |
| Pod | Ready, restart count, termination reason, Scheduling/Node conditions | Pod Ready không bảo đảm mọi endpoint nghiệp vụ thành công |
| PDB | `currentHealthy`, `desiredHealthy`, `disruptionsAllowed` | Chỉ là ngân sách eviction, không phải tỷ lệ request thành công |
| Service/EndpointSlice | Số endpoint sẵn sàng, port và điều kiện endpoint | Có endpoint chưa chắc đường kết nối client hoạt động |
| Ingress/API | Success rate, 5xx, latency, timeout, request volume | Có thể bị nhiễu do dependency phía sau |
| Business checks | Tỷ lệ hoàn tất giao dịch quan trọng | Bao phủ đường đi nghiệp vụ, nhưng cần thiết kế và đo chính xác |

Từ góc nhìn SRE, có thể định nghĩa SLI:

~~~text
availability = số request hợp lệ thành công / tổng số request hợp lệ
~~~

Ví dụ minh họa (không phải mục tiêu chung cho mọi sản phẩm): trong 10.000 request hợp lệ, có 9.990 request thành công thì success rate là 99,9%. Cần thống nhất thế nào là “hợp lệ” và “thành công”, có loại trừ lỗi client do request sai hay không, và kỳ đo dài bao lâu.

Chỉ số Kubernetes như `availableReplicas=3` là tín hiệu quan trọng nhưng **không thay được** SLI và SLO từ quan điểm người dùng. Một cluster có thể đủ ba Pod Ready nhưng tất cả đều trả lỗi do cùng backend hỏng.

## 10. Chọn biện pháp giảm gián đoạn theo rủi ro

### 10.1. Tăng khả năng chịu lỗi

- **Nhiều replica:** tối thiểu hơn một instance cho service cần độ sẵn sàng cao; replica count phải dựa vào nhu cầu tải và mức lỗi có thể chịu.
- **Phân bố failure domain:** dùng `topologySpreadConstraints`, anti-affinity hoặc cấu hình scheduler để tránh mọi replica tập trung trên một node/zone.
- **Đủ tài nguyên dự phòng:** scheduler cần node khỏe và capacity để tạo Pod thay thế; thêm replica mà không đủ tài nguyên không tự giải quyết outage.
- **Readiness và startup phù hợp:** ngăn gửi traffic vào Pod chưa phục vụ được; không thiết kế readiness phụ thuộc quá mức khiến tất cả Pod tự loại khỏi Service vì dependency tạm thời.
- **Graceful termination:** xử lý SIGTERM, draining request, thời gian kết thúc, kết nối keep-alive và consumer message.
- **Khả năng phục hồi dependency:** timeout, retry có giới hạn, circuit breaker hoặc phương án degraded mode khi phù hợp; tránh retry storm.

### 10.2. PDB, scheduling và rollout phối hợp ra sao?

Giả sử 3 Pod frontend đều chạy trên một node. PDB `minAvailable: 2` có thể ngăn drain node đó khi muốn evict nhiều Pod. Tuy nhiên nếu node mất điện, cả 3 replica có thể dừng cùng lúc, và PDB không cứu được.

Để giảm rủi ro này, kết hợp PDB với phân bố replica:

~~~yaml
spec:
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
~~~

Đoạn trên là **một phần Pod template**; nó giả định node có label `kubernetes.io/hostname` và cluster có đủ node phù hợp. Nếu không đủ topology/capacity, `DoNotSchedule` có thể làm Pod Pending. Cần lựa chọn chính sách phù hợp mục tiêu giữa yêu cầu phân bố và khả năng schedule.

Mô hình thiết kế:

~~~mermaid
flowchart LR
    A["Ứng dụng nhiều replica"] --> B["Scheduling phân bố failure domain"]
    A --> C["PDB kiểm soát eviction qua API"]
    A --> D["RollingUpdate kiểm soát thay Pod khi deploy"]
    A --> E["Readiness / graceful shutdown"]
    B --> F["Giảm rủi ro nhiều replica cùng mất"]
    C --> G["Giảm tác động bảo trì có chủ đích"]
    D --> H["Giảm tác động cập nhật"]
    E --> I["Giảm lỗi ở ranh giới chuyển traffic"]
    F --> J["SLI & khả dụng thực tế"]
    G --> J
    H --> J
    I --> J
~~~

## 11. Runbook A: trước, trong và sau bảo trì node

### A1. Xác định những Pod sẽ bị ảnh hưởng

~~~bash
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=<TEN_NODE>
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
~~~

Tùy cluster, cần phối hợp với người quản lý các namespace để biết workload nào là stateful, có local storage hoặc SLA quan trọng. Lệnh `get pdb -A` chỉ đọc; không kết luận budget của một node dựa trên PDB của một namespace duy nhất.

### A2. Xác nhận điều kiện an toàn trước khi drain

Kiểm tra ít nhất:

1. Các workload có replica Ready đủ theo SLO, PDB selector đúng và budget phù hợp.
2. Node khác có capacity để nhận Pod; taint/toleration, affinity, volume topology và quota không chặn scheduling.
3. Có Pod dùng `emptyDir`, local PV, DaemonSet, static Pod hoặc controller đặc biệt cần quy trình riêng.
4. Readiness, graceful termination, autoscaling và cân bằng traffic đã được kiểm chứng.
5. Có cửa sổ bảo trì, người chịu trách nhiệm quan sát SLI và điều kiện dừng/rollback.

### A3. Thực hiện có quan sát

~~~bash
kubectl cordon <TEN_NODE>
kubectl drain <TEN_NODE> --ignore-daemonsets --timeout=10m
kubectl get pods -A -o wide --field-selector spec.nodeName=<TEN_NODE>
~~~

Trong lúc drain, quan sát:

- PDB có `disruptionsAllowed` giảm không; có eviction bị từ chối hoặc chờ không.
- Controller có tạo đủ Pod thay thế, các Pod đó có được schedule và Ready không.
- Tỷ lệ lỗi, latency, endpoint và traffic của ứng dụng có thay đổi ngoài ngưỡng không.

Nếu drain bị chặn, **điều tra nguyên nhân trước**, không ép xóa Pod chỉ để hoàn tất thủ tục. Nếu SLI xấu đi, dừng thay đổi tiếp và thực hiện runbook khôi phục phù hợp.

### A4. Sau bảo trì

~~~bash
kubectl get node <TEN_NODE>
kubectl uncordon <TEN_NODE>
kubectl get nodes -o wide
kubectl get pdb -A
~~~

Chỉ `uncordon` khi node đã trở lại khỏe và được xác nhận sẵn sàng nhận workload. Đối chiếu các Pod Ready, tình trạng endpoint và SLI; ghi nhận thời điểm kết thúc maintenance.

## 12. Runbook B: xử lý gián đoạn ngoài dự kiến

### B1. Phân biệt mất node với lỗi container/ứng dụng

~~~bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.lastTimestamp
kubectl -n orders describe deployment checkout-api
kubectl -n orders get pods -l app=checkout-api -o wide
~~~

Nếu node `NotReady` hoặc `Unknown`, kiểm tra thêm node conditions, các Pod được đặt trên node đó, sự kiện liên quan và trạng thái các node khác. Nếu node khỏe nhưng container CrashLoopBackOff, tập trung vào ứng dụng, image, tài nguyên và dependency.

### B2. Đánh giá ảnh hưởng dịch vụ

- Bao nhiêu replica Ready và ở những failure domain nào?
- Service đang có bao nhiêu endpoint có thể phục vụ?
- SLI HTTP/gRPC, timeout và latency có vượt ngưỡng không?
- Pod thay thế đã được schedule chưa, hay thiếu CPU/RAM, bị taint/affinity/quota cản trở?
- Stateful workload có nguy cơ dùng volume trên node mất liên lạc hoặc cần quy trình fencing không?

### B3. Khôi phục nguyên nhân, không bỏ qua an toàn

Nếu lỗi do thiếu capacity, mở rộng capacity hoặc điều chỉnh workload theo quy trình có thể giúp replica trở lại. Nếu do bug sau release, rollback có thể phù hợp. Nếu node chỉ bị network partition và vẫn còn chạy, cần tránh tạo cùng lúc hai chủ sở hữu trên storage độc quyền hoặc xóa cưỡng bức Pod stateful khi chưa biết trạng thái node.

Sau khi khôi phục, xác nhận:

~~~bash
kubectl -n orders rollout status deployment/checkout-api --timeout=180s
kubectl -n orders get pods -l app=checkout-api -o wide
kubectl -n orders get pdb
~~~

Ngoài các lệnh trên, kiểm tra dashboard SLI và giao dịch thực tế. Nếu PDB vẫn `disruptionsAllowed: 0` sau sự cố, đó có thể là tín hiệu lượng replica khỏe chưa được khôi phục hoàn toàn; không nên tiếp tục bảo trì node khác.

## 13. Bài thực hành: rollout chủ động và quan sát PDB

Bài lab chỉ dùng trong một **namespace tách biệt**, với các image đã được cluster cho phép. Không yêu cầu drain node thật; thao tác drain là hành động trên phạm vi node và có thể gây ảnh hưởng workload khác.

### 13.1. Chuẩn bị Deployment ba replica và PDB

Lưu manifest sau vào file `lab-availability.yaml` trên máy thực hành:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-availability
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: availability-demo
  namespace: lab-availability
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: availability-demo
  template:
    metadata:
      labels:
        app: availability-demo
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: availability-demo
  namespace: lab-availability
spec:
  selector:
    app: availability-demo
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: availability-demo
  namespace: lab-availability
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: availability-demo
~~~

Triển khai:

~~~bash
kubectl apply -f lab-availability.yaml
kubectl -n lab-availability rollout status deployment/availability-demo --timeout=180s
kubectl -n lab-availability get pods -l app=availability-demo -o wide
kubectl -n lab-availability get service availability-demo
kubectl -n lab-availability get pdb availability-demo
~~~

Kỳ vọng khi cả ba Pod Ready và PDB controller đã cập nhật status: `currentHealthy=3`, `desiredHealthy=2` và `disruptionsAllowed=1`. Nếu cluster không có capacity cho ba replica, đừng cố diễn giải budget bằng kỳ vọng trên; xem Pod Pending và scheduler Events trước.

### 13.2. Quan sát ngân sách trước rollout

~~~bash
kubectl -n lab-availability describe pdb availability-demo
kubectl -n lab-availability get pdb availability-demo -o jsonpath='{.status.disruptionsAllowed}{"\n"}'
kubectl -n lab-availability get deployment availability-demo
kubectl -n lab-availability get pods -l app=availability-demo --show-labels
~~~

Ghi lại snapshot của `currentHealthy`, `desiredHealthy`, `expectedPods` và `disruptionsAllowed`. Vì trạng thái PDB có độ trễ đồng bộ, nếu ngay sau apply chưa đúng kỳ vọng hãy quan sát thêm điều kiện Pod Ready, generation/status và events.

### 13.3. Thực hiện rollout có chủ đích

Để tạo thay đổi Pod template mà không cần đổi image, dùng `rollout restart` **chỉ trong namespace lab**:

~~~bash
kubectl -n lab-availability rollout restart deployment/availability-demo
kubectl -n lab-availability rollout status deployment/availability-demo --timeout=180s
kubectl -n lab-availability get replicasets -l app=availability-demo
kubectl -n lab-availability get pods -l app=availability-demo -o wide
kubectl -n lab-availability get pdb availability-demo
~~~

Quan sát cách controller tạo Pod mới, chờ readiness, sau đó loại Pod cũ. Trong một số thời điểm, số Pod trên cluster có thể nhiều hơn 3 do `maxSurge: 1`. Lưu ý: **PDB không phải bộ giới hạn của Deployment rollout**, nên giá trị `disruptionsAllowed` tại một thời điểm không được dùng như lời giải thích duy nhất về tiến trình rollout.

### 13.4. Mô phỏng tình huống ngân sách bị siết (không dùng drain)

Trong lab, có thể tạm scale Deployment từ 3 xuống 2 replica để xem trạng thái ngân sách sau khi các Pod và PDB controller hội tụ:

~~~bash
kubectl -n lab-availability scale deployment/availability-demo --replicas=2
kubectl -n lab-availability rollout status deployment/availability-demo --timeout=180s
kubectl -n lab-availability get pdb availability-demo
kubectl -n lab-availability describe pdb availability-demo
~~~

Với `minAvailable: 2` và cả hai Pod Ready, budget thường có `disruptionsAllowed=0`. Lệnh scale này là **thay đổi có chủ đích của controller**, không phải phép thử Eviction API; nó có thể giảm số replica dù PDB sẽ không cho phép một eviction mới. Đây chính là khác biệt bạn cần nhận ra.

Phục hồi:

~~~bash
kubectl -n lab-availability scale deployment/availability-demo --replicas=3
kubectl -n lab-availability rollout status deployment/availability-demo --timeout=180s
kubectl -n lab-availability get pdb availability-demo
~~~

Nếu muốn kiểm tra Eviction API bằng drain, chỉ thực hiện trên **node được cấp riêng cho lab**, bảo đảm không có workload khác bị ảnh hưởng và có quy trình khôi phục node. Không sử dụng node chia sẻ hoặc node production chỉ để chứng minh PDB.

### 13.5. Dọn dẹp

Sau khi chắc chắn namespace được tạo riêng và không chứa tài nguyên cần giữ:

~~~bash
kubectl delete namespace lab-availability
~~~

### Kết quả mong đợi

- Bạn đọc được `currentHealthy`, `desiredHealthy` và `disruptionsAllowed` khi workload có 3 và 2 replica.
- Có thể giải thích vì sao `rollout restart` và `scale --replicas=2` vẫn làm controller thay đổi Pod dù PDB có thể báo budget thấp.
- Hiểu rõ `maxSurge`, `maxUnavailable` và readiness là cơ chế điều tiết rollout.
- Không nhầm thao tác tạo lỗi có chủ đích trong lab với outage ngoài dự kiến ở production.
- Biết phải dùng số liệu người dùng thực tế để xác nhận một rollout không gây suy giảm dịch vụ.

## 14. Những lỗi vận hành thường gặp

| Triệu chứng | Kết luận dễ sai | Phân tích đúng hơn |
|---|---|---|
| `kubectl drain` chờ vì PDB | “Kubernetes không cho phép bảo trì.” | PDB đang bảo vệ số Pod healthy; xem budget, Pod Ready và khả năng tạo Pod thay thế |
| PDB có `disruptionsAllowed: 0` nhưng rollout vẫn thay Pod | “PDB không hoạt động.” | Deployment rollout dùng strategy riêng, không bị PDB giới hạn trực tiếp |
| Node crash làm mất mọi replica dù có PDB | “PDB bảo đảm HA.” | PDB không ngăn lỗi node; cần phân bố replica và capacity dự phòng |
| Nhiều Pod `Running` nhưng người dùng gặp 5xx | “Không có disruption.” | Cần kiểm tra readiness, backend, metrics, traces và SLI |
| Rollout có kế hoạch nhưng gây downtime | “Đó chỉ là downtime dự kiến.” | Thao tác được lên kế hoạch, nhưng tác động ngoài ngưỡng là sự cố cần điều tra |
| Lệnh drain yêu cầu xử lý `emptyDir` | “Có thể bỏ qua dữ liệu tạm.” | Dữ liệu ephemeral có thể vẫn quan trọng; phải xác nhận khả năng mất dữ liệu |
| Pod Pending sau node outage | “Chỉ cần tăng replica.” | Có thể thiếu capacity, vướng PV topology, taint, affinity hoặc quota |
| Pod StatefulSet trên node mất mạng vẫn hiện “đã xóa” ở API | “Có thể gắn volume lại ngay.” | Node cũ có thể vẫn chạy; cần xác minh fencing/ownership và an toàn dữ liệu |
| Pod không Ready làm drain kẹt | “Xóa PDB để xử lý nhanh.” | Điều tra unhealthy Pod, ngân sách và `unhealthyPodEvictionPolicy`; tránh loại replica khỏe cuối cùng |
| Số replica `Available` bằng mong muốn | “Mọi giao dịch đều thành công.” | Deployment availability không thay thế được SLI request và kiểm thử nghiệp vụ |

## 15. Tình huống tự đánh giá

**Tình huống A — Cập nhật có kiểm soát:** Deployment 4 replica có `maxUnavailable: 1` và `maxSurge: 1`. Trong rollout, controller loại dần Pod cũ sau khi Pod mới đủ điều kiện. Không có request lỗi.

**Phân tích:** đây là thay đổi có chủ đích; sự kiện Pod termination không đồng nghĩa downtime. Cần kiểm chứng readiness và SLI, đồng thời hiểu việc dùng RollingUpdate khác với eviction do drain.

**Tình huống B — Một node đột ngột chết:** Ba Pod của cùng service cùng nằm trên node A. Node A mất nguồn; cả ba Pod không còn phục vụ.

**Phân tích:** gián đoạn ngoài dự kiến. PDB không phòng được mất node; biện pháp phòng ngừa là phân bố Pod theo failure domain, capacity dự phòng và readiness/routing chính xác. Khôi phục phải xét khả năng scheduler tạo Pod mới.

**Tình huống C — Drain bị chặn:** Workload ba replica có PDB `minAvailable: 2` nhưng chỉ hai Pod Ready, một Pod CrashLoopBackOff. Bảo trì node đang chờ eviction.

**Phân tích:** ngân sách có thể về 0. Cần khắc phục Pod lỗi hoặc khôi phục healthy capacity, xem PDB status và kế hoạch maintenance. Việc làm cho một Pod healthy trở lại có thể tạo khoảng trống eviction.

**Tình huống D — Rollout ảnh hưởng người dùng:** Release mới được lên lịch, nhưng Pod mới có readiness probe sai. Controller có thể cho rollout tiến triển theo các tín hiệu hiện có; traffic tăng lỗi.

**Phân tích:** hành động rollout là chủ động nhưng ảnh hưởng người dùng là ngoài mong đợi. Sửa probe theo hành vi ứng dụng, rollback nếu cần theo runbook, kiểm tra tỷ lệ lỗi và latency sau khôi phục.

**Tình huống E — PDB và scale:** PDB `minAvailable: 2`, Deployment đang có 3 Pod Ready. Người quản trị giảm `replicas` xuống 1 bằng thay đổi cấu hình.

**Phân tích:** PDB không phải lớp chặn chung cho scale-down của controller. Thay đổi số replica có thể làm service dưới mức khả dụng mong muốn dù PDB được định nghĩa. Cần kiểm soát scale trong pipeline và chính sách thay đổi.

**Tình huống F — Storage stateful:** Node chạy Pod database mất liên lạc, controller muốn chạy Pod thay thế ở node khác.

**Phân tích:** cần làm rõ trạng thái node và quyền sở hữu volume trước khi áp dụng cưỡng bức. Tăng tốc khôi phục bằng force delete thiếu kiểm soát có thể gây xung đột ghi hoặc hỏng dữ liệu.

## 16. Checklist trước khi kết luận một disruption

| Câu hỏi | Nguồn chứng cứ |
|---|---|
| Ai/điều gì khởi phát việc dừng Pod? | Lịch bảo trì, pipeline, audit/change log, Events |
| Có yêu cầu Eviction API hay thay đổi controller? | Lệnh/automation dùng, drain log, rollout history, audit events |
| PDB có áp dụng đúng Pod không? | PDB selector, namespace, current/desired healthy, disruptionsAllowed |
| Deployment đang thay Pod theo strategy nào? | `spec.strategy`, ReplicaSet, desired/updated/available |
| Node có khỏe không? | Node conditions, Events, status và network |
| Replica đã trải trên nhiều failure domain chưa? | `kubectl get pods -o wide`, labels node, topologySpreadConstraints |
| Có đủ capacity/scheduling để tạo Pod thay thế không? | FailedScheduling Events, quota, taint/affinity, volume binding |
| Pod bị dừng có graceful shutdown không? | preStop, terminationGracePeriodSeconds, logs, request draining |
| Có còn endpoint khỏe để phục vụ traffic không? | Service, EndpointSlice, readiness |
| Người dùng thật bị ảnh hưởng thế nào? | SLI error rate, latency, timeout, business success rate |
| Sau khắc phục đã ổn định chưa? | Rollout status, health, SLI qua cửa sổ quan sát đủ dài |

## 17. Ghi nhớ

1. **Voluntary disruption** bắt nguồn từ thao tác được chủ động khởi phát; **involuntary disruption** do lỗi ngoài dự kiến. Mức độ ảnh hưởng người dùng là trục đánh giá riêng.
2. **PDB kiểm soát eviction qua Eviction API** trong những giới hạn đã định; nó không sửa lỗi node, ứng dụng hoặc thay thế rollout strategy.
3. **RollingUpdate** dùng `maxSurge`, `maxUnavailable`, readiness và khả năng graceful termination để giới hạn tác động thay Pod khi triển khai.
4. **Node outage và container crash** có thể xảy ra không báo trước; nhiều replica, scheduling phân bố failure domain và capacity dự phòng là nền tảng chịu lỗi.
5. **Một maintenance operation có thể gây incident.** Nếu kết quả vượt ngưỡng ảnh hưởng đã chấp nhận, cần xử lý như một sự cố dù thay đổi ban đầu đã được lên lịch.
6. **Xác nhận bằng dữ liệu:** Pod Ready, PDB, EndpointSlice, Deployment conditions và SLI thực tế phải được đọc cùng nhau.
7. **Vận hành an toàn** đòi hỏi kiểm soát trước khi drain/rollout, lựa chọn hành động ít tác động nhất, khôi phục có kiểm chứng và sửa cấu hình tại nguồn được quản lý.

Tư duy đúng là: **xác định tác nhân → phân loại con đường gián đoạn → áp dụng cơ chế bảo vệ đúng → đo tác động người dùng → xác nhận phục hồi**. Khi không nhầm PDB với khả năng chịu lỗi của toàn hệ thống, bạn sẽ chọn được quy trình bảo trì và ứng phó sự cố Kubernetes phù hợp hơn.
