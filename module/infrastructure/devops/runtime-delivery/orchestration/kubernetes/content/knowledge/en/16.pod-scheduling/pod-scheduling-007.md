# PriorityClass, preemption và giới hạn bảo đảm cho workload ưu tiên trong Kubernetes

## Mục tiêu học tập

Khi cluster Kubernetes thiếu node phù hợp hoặc thiếu CPU/memory đã được đặt trước bằng `requests`, nhiều Pod có thể cùng chờ được lập lịch. Một số workload như API trọng yếu, bộ điều phối sự kiện hay thành phần vận hành cluster cần được **xem xét sớm hơn** so với batch job có thể trì hoãn. Kubernetes cung cấp cơ chế **Pod priority** qua `PriorityClass` và khả năng **preemption**: scheduler có thể chọn một số Pod ưu tiên thấp hơn để nhường điều kiện chạy cho Pod ưu tiên cao hơn.

Tuy nhiên, **độ ưu tiên cao không đồng nghĩa được bảo đảm chạy ngay, không bị gián đoạn hoặc luôn có đủ tài nguyên**. Priority không thay thế capacity planning, CPU/memory requests, storage, PodDisruptionBudget, autoscaling hay cơ chế an toàn của ứng dụng.

Bài thuộc chương **Lập lịch Pod** của lộ trình điều phối Kubernetes, liên kết Pod, Deployment, Service, scheduling, RBAC, giám sát và autoscaling với vận hành workload theo **trạng thái mong muốn** và nguyên tắc **an toàn khi khắc phục sự cố**.

Sau bài học, bạn có thể:

1. Hiểu `PriorityClass` là gì, phạm vi toàn cluster, `value`, `globalDefault` và `preemptionPolicy`.
2. Phân biệt **ưu tiên xếp hàng/lựa chọn Pod cần schedule** với **preemption** của Pod đang chạy.
3. Giải thích khi nào scheduler cân nhắc preemption, cách chọn *victim* và vì sao preemption có thể không giải quyết được trạng thái `Pending`.
4. Hiểu `preemptionPolicy: Never`, vai trò của PodDisruptionBudget và giới hạn của các bảo đảm dành cho workload ưu tiên.
5. Phân biệt priority với QoS, `resources.requests`, node-pressure eviction, ResourceQuota và các cơ chế autoscaling.
6. Đọc `Pod.spec.priority`, `priorityClassName`, `preemptionPolicy`, `status.nominatedNodeName`, scheduler Events và node resources để xử lý sự cố.
7. Thực hành **không gây preemption** trên cluster lab và xây dựng chính sách cấp quyền PriorityClass an toàn.

## 1. Tổng quan luồng lập lịch và điểm tham gia của priority

Một Pod mới không có `spec.nodeName` sẽ được scheduler phù hợp xem xét. Scheduler đánh giá các node theo nhu cầu tài nguyên và các ràng buộc của Pod, sau đó chọn nơi chạy nếu có node phù hợp.

~~~mermaid
flowchart TD
    A["Pod mới được tạo<br/>priorityClassName"]
    B["Admission xác định<br/>priority và preemptionPolicy"]
    C["Scheduler đưa Pod vào hàng đợi<br/>ưu tiên Pod priority cao"]
    D{"Có node phù hợp<br/>với requests + ràng buộc?"}
    E["Bind Pod vào node<br/>kubelet khởi chạy container"]
    F{"Có thể preempt<br/>Pod priority thấp?"}
    G["Chọn victim phù hợp<br/>yêu cầu graceful termination"]
    H["Pod tiếp tục Pending<br/>chờ thay đổi điều kiện"]
    I["Đánh giá scheduling lại<br/>khi node có tài nguyên"]
    A --> B --> C --> D
    D -->|"Có"| E
    D -->|"Không"| F
    F -->|"Có và policy cho phép"| G --> I --> D
    F -->|"Không"| H
    H --> I
~~~

Đây là sơ đồ khái niệm cho **default scheduler**. Các scheduler profile, scheduler tùy chỉnh, plugin cấu hình và phiên bản Kubernetes có thể ảnh hưởng hành vi chi tiết. Preemption không phải hành động tự động xảy ra chỉ vì Pod priority cao: scheduler cần xác định việc loại Pod ưu tiên thấp có khả năng tạo node **đủ điều kiện** cho Pod đang chờ.

### Priority trả lời câu hỏi nào?

| Cơ chế | Câu hỏi được giải quyết | Điều không được bảo đảm |
|---|---|---|
| `PriorityClass.value` | Pod nào nên được xét trước khi có nhiều Pod cần lịch? | Pod được chạy tức thì hoặc chắc chắn có node. |
| Preemption | Có thể nhường chỗ từ Pod **ưu tiên thấp hơn** cho Pod đang Pending không? | Pod ưu tiên thấp dừng ngay, không vi phạm ứng dụng hoặc luôn tìm được victim. |
| CPU/memory `requests` | Scheduler cần dự kiến bao nhiêu tài nguyên trên node? | Tài nguyên phần cứng được dành riêng tuyệt đối trong mọi thời điểm. |
| QoS `Guaranteed/Burstable/BestEffort` | Pod khai báo CPU/memory requests/limits theo lớp nào? | Quyền schedule trước hoặc quyền preempt Pod khác. |
| PDB | Giới hạn một số disruption tự nguyện qua Eviction API | Chặn tuyệt đối preemption, lỗi node, OOM hoặc mọi loại rollout. |
| Node autoscaling | Có thể thêm capacity nếu hệ thống được cấu hình phù hợp không? | Scale luôn thành công, ngay tức thì hoặc vượt qua quota/topology không đáp ứng. |

**Không nhầm scheduling với runtime:** scheduler quyết định Pod được đặt trên node nào; kubelet/container runtime chạy container. Priority cao không làm image pull nhanh hơn, không sửa readiness probe lỗi và không làm một PVC tự attach được.

## 2. `PriorityClass`: khai báo chính sách ưu tiên

`PriorityClass` là một đối tượng API **phạm vi cluster**:

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: business-critical
value: 10000
globalDefault: false
preemptionPolicy: PreemptLowerPriority
description: "Priority for explicitly approved business-critical workloads"
~~~

Các trường:

| Trường | Chức năng | Lưu ý vận hành |
|---|---|---|
| `metadata.name` | Tên PriorityClass để Pod tham chiếu | Đối tượng **không thuộc namespace**; tên phải tránh xung đột toàn cluster. |
| `value` | Số nguyên priority; **cao hơn nghĩa ưu tiên hơn** | Giá trị có thể âm; giá trị người dùng thông thường tối đa 1 tỷ, dải cao hơn dành cho priority hệ thống. |
| `globalDefault` | Có làm class mặc định cho Pod không chỉ rõ `priorityClassName` không | Mặc định `false`; thay default ảnh hưởng diện rộng tới các Pod tạo sau. |
| `preemptionPolicy` | Policy cho phép Pod mang class này preempt Pod khác hay không | `PreemptLowerPriority` hoặc `Never`; mặc định là `PreemptLowerPriority` nếu không cấu hình. |
| `description` | Mô tả mục đích sử dụng | Nên ghi nhóm sở hữu, tiêu chí cấp quyền và cách sử dụng. |

**Không tự đặt những mức priority dành cho system-critical.** Kubernetes có các PriorityClass dựng sẵn như `system-cluster-critical` và `system-node-critical` với giá trị ưu tiên đặc biệt cho thành phần hệ thống. Việc đưa workload nghiệp vụ vào nhóm tương đương có thể gây tác động tới toàn bộ cluster và phải tuân theo quy trình quản trị.

### 2.1. `PriorityClass` có scope toàn cluster

Khác ConfigMap hoặc Deployment, tên PriorityClass được giải quyết ở phạm vi toàn cluster. Một PriorityClass có thể được các Pod ở nhiều namespace tham chiếu nếu policy cho phép.

~~~bash
# Chỉ đọc, cần quyền đọc tài nguyên cluster-scoped
kubectl get priorityclasses
kubectl get priorityclass business-critical -o yaml
kubectl auth can-i get priorityclasses.scheduling.k8s.io
~~~

Người có quyền **tạo PriorityClass** đang tác động lên không gian cấu hình toàn cluster. Nhưng **chỉ giới hạn quyền tạo class chưa đủ** để kiểm soát người sử dụng một class đã tồn tại: cần thiết kế quyền tạo Pod/Deployment, admission policy và quota theo PriorityClass khi thích hợp.

### 2.2. Pod chọn class bằng `priorityClassName`

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-important
  namespace: app-lab
spec:
  priorityClassName: business-critical
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "echo 'running'; sleep 600"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "300m"
          memory: "128Mi"
~~~

Đoạn YAML chỉ là ví dụ cấu trúc; nó cần namespace và PriorityClass đúng tên đã tồn tại. Khi API chấp nhận Pod, cơ chế admission gán giá trị priority tương ứng vào `spec.priority` và chính sách preemption phù hợp.

~~~bash
kubectl -n app-lab get pod api-important \
  -o jsonpath='{.spec.priorityClassName}{" "}{.spec.priority}{" "}{.spec.preemptionPolicy}{"\n"}'
~~~

Không tự sửa `spec.priority` để “đặt số cao hơn”: dùng PriorityClass và nguồn quản lý manifest. Với Pod do Deployment điều phối, sửa `spec.template.spec.priorityClassName` có thể tạo một rollout Pod mới, nên cần đánh giá `maxSurge`, `maxUnavailable`, readiness và tác động tới workload khác.

### 2.3. `globalDefault` và Pod không có PriorityClass

Khi Pod **không khai báo `priorityClassName`**:

- Nếu cluster có một PriorityClass đánh dấu `globalDefault: true`, Pod mới thường được gán priority từ default ấy.
- Nếu không có class mặc định, Pod thường có priority `0`.
- Nếu cluster bị cấu hình nhiều default class, cơ chế lựa chọn có quy tắc riêng và cần được quản trị để tránh mơ hồ; không nên chủ động tạo nhiều class mặc định.
- Thay class mặc định **không có nghĩa các Pod đã tồn tại đều thay priority ngay**; cần xem Pod được admission và tạo mới như thế nào.

Trong lab, luôn dùng `globalDefault: false` để không ảnh hưởng Pod ngoài bài học.

### 2.4. Priority khác với độ quan trọng do ứng dụng tự khai báo

Priority **không** là nhãn tùy ý như `labels.criticality=high`. Một label có thể hỗ trợ selector/monitoring, nhưng scheduler không tự dùng nó làm priority nếu chưa có plugin/policy tương ứng.

Ngược lại, giá trị `priorityClassName` chỉ có ý nghĩa khi class thực sự tồn tại và Pod được admission. Nếu class không tồn tại, việc tạo Pod có thể bị từ chối trước khi scheduling. Kiểm tra `kubectl describe` và thông báo API thay vì điều tra kubelet trong tình huống này.

## 3. Preemption diễn ra khi nào?

### 3.1. Scheduler cần chứng minh “nhường chỗ có ích”

Giả sử node có 2 CPU allocatable để schedule, đã được request gần hết. Một Pod mới yêu cầu `600m` CPU nhưng không có node thỏa mãn. Nếu Pod mới priority 10000, scheduler có thể xem liệu loại Pod priority thấp hơn khỏi một node có tạo đủ **requests-capacity** và các điều kiện khác để đặt Pod mới hay không.

~~~text
Node A: allocatable 2000m CPU
  Pod low-1: request 700m, priority 100
  Pod low-2: request 800m, priority 100
  Pod existing-high: request 300m, priority 10000
  Requests đã tính: 1800m, còn 200m

Pod mới:
  high-api: request 600m, priority 10000
  preemptionPolicy: PreemptLowerPriority

Nếu loại low-1 (700m) và mọi ràng buộc khác cho phép:
  request sau loại: 1100m
  còn 900m -> đủ 600m
  scheduler có thể chọn preemption ở Node A
~~~

Đây là **tình huống giả định**, chỉ xét CPU để minh họa. Trong thực tế, scheduler còn xem memory, Pod count, taints/tolerations, nodeSelector/affinity, topology spread, PVC/volume constraints, các plugin và tình trạng hệ thống. Không kết luận chắc chắn scheduler sẽ chọn chính xác `low-1` chỉ từ phép tính CPU.

### 3.2. Victim phải có priority thấp hơn

Preemption theo scheduler hướng tới **Pod ưu tiên thấp hơn Pod đang chờ**. Nó không mặc định loại Pod có priority bằng hoặc cao hơn chỉ vì Pod mới đang khẩn cấp.

Nếu một node chỉ chứa Pod có priority bằng hoặc cao hơn `high-api`, việc preempt những Pod ấy không phải lựa chọn thông thường của scheduler cho `high-api`. Nếu node không có tập victim phù hợp hoặc sau khi loại victim vẫn vi phạm ràng buộc, Pod mới tiếp tục Pending.

### 3.3. Các bước khái niệm khi preemption được chọn

1. Scheduler nhận thấy Pod chưa có node khả thi trong lượt lập lịch bình thường.
2. Nếu chính sách cho phép, scheduler đánh giá node ứng viên và giả định loại những Pod priority thấp hơn.
3. Scheduler cố chọn tập victim phù hợp, cân nhắc các ràng buộc và **PodDisruptionBudget theo best effort**.
4. Hệ thống yêu cầu xóa các Pod victim với cơ chế graceful termination theo điều kiện cấu hình.
5. Pod priority cao có thể ghi nhận node được đề cử qua `status.nominatedNodeName`, nhưng chưa chắc đã chạy ngay.
6. Khi tài nguyên/ràng buộc trở nên phù hợp, scheduler có thể tiếp tục bind Pod; ứng viên có thể thay đổi trước khi việc bind hoàn tất.

~~~mermaid
sequenceDiagram
    participant H as Pod priority cao
    participant S as Scheduler
    participant N as Node / kubelet
    participant L as Pod priority thấp
    H->>S: Chờ scheduling
    S->>S: Không có node feasible hiện tại
    S->>S: Mô phỏng loại Pod priority thấp
    alt Có phương án preemption phù hợp
        S->>L: Yêu cầu xóa victim
        L-->>N: Graceful termination
        Note over S,H: Có thể có nominatedNodeName, chưa phải binding
        N-->>S: Tài nguyên khả dụng sau khi victim dừng
        S->>N: Bind Pod priority cao khi node feasible
    else Không có phương án
        S-->>H: Pending, ghi FailedScheduling / lý do
    end
~~~

**Thời gian dừng victim có thể kéo dài** theo `terminationGracePeriodSeconds`, finalizers, storage và các yếu tố khác. Preemption không phải nút “đẩy Pod thấp ra khỏi node ngay lập tức”; không dùng `--force --grace-period=0` tùy tiện để tăng tốc.

### 3.4. `nominatedNodeName` là gợi ý, không phải bảo đảm

Lệnh quan sát:

~~~bash
kubectl -n app-lab get pod TEN_POD \
  -o jsonpath='{.status.nominatedNodeName}{"\n"}'
~~~

Trường có thể rỗng hoặc mang tên node được đề cử sau khi preemption bắt đầu. Nó **không đồng nghĩa** `spec.nodeName` đã được gán, Pod đã chuyển sang Running hay node được giữ chỗ độc quyền vĩnh viễn cho Pod này. Scheduler có thể cập nhật hoặc không dùng kết quả nomination cũ tùy diễn biến.

Trong chẩn đoán, xem cả `spec.nodeName`, Pod conditions, Events và trạng thái các Pod trên node tương ứng.

## 4. `preemptionPolicy`: được ưu tiên xếp hàng không nhất thiết được preempt

Kubernetes hỗ trợ hai giá trị chính:

| `preemptionPolicy` | Khi Pod này Pending | Khi một Pod priority cao hơn muốn preempt nó |
|---|---|---|
| `PreemptLowerPriority` (mặc định) | Scheduler **có thể** preempt Pod priority thấp hơn nếu thỏa điều kiện | Bản thân Pod vẫn **có thể là victim** của Pod priority cao hơn. |
| `Never` | Không chủ động yêu cầu preemption Pod khác; vẫn được xét theo priority trong hàng đợi | Bản thân Pod vẫn **có thể là victim** của Pod priority cao hơn. |

### 4.1. Ví dụ PriorityClass không preempt

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority-nonpreempting
value: 10000
globalDefault: false
preemptionPolicy: Never
description: "High queue priority, but must not preempt other Pods"
~~~

Một Pod dùng class này có thể được scheduler xem xét trước các Pod có priority thấp hơn khi có tài nguyên mới, nhưng nếu không có node đủ điều kiện, nó sẽ **chờ** thay vì đẩy Pod khác ra. Đây là lựa chọn hữu ích cho workload cần xử lý sớm khi có capacity nhưng không được phép gây gián đoạn workload đang phục vụ.

### 4.2. `Never` không có nghĩa “không thể bị đuổi”

Giả sử:

~~~text
Pod A: priority=10000, preemptionPolicy=Never
Pod B: priority=20000, preemptionPolicy=PreemptLowerPriority
~~~

Khi Pod B cần tài nguyên và scheduler có phương án phù hợp, Pod A **vẫn có thể** bị chọn làm victim vì priority 10000 thấp hơn 20000. Policy `Never` chỉ nói rằng **Pod A không tự preempt người khác**, không phải rằng người khác không được preempt Pod A.

Điều này khác với các nguyên nhân gián đoạn khác như node chết, OOM, liveness restart, eviction hoặc hành động quản trị. Không có một cờ `preemptionPolicy` nào giúp Pod miễn nhiễm tất cả những trường hợp ấy.

### 4.3. Khi nào nên chọn từng policy?

| Nhu cầu | Lựa chọn cần cân nhắc | Đánh đổi |
|---|---|---|
| Hệ thống xử lý request trọng yếu cần được phục vụ khi cluster thiếu capacity | Priority cao có preemption, sau khi được phê duyệt | Có thể gây gián đoạn Pod priority thấp; phải bảo vệ workload bị ảnh hưởng. |
| Batch job quan trọng nhưng không được phép đuổi API đang chạy | Priority cao vừa phải với `preemptionPolicy: Never` | Có thể Pending lâu; cần capacity/queue/deadline phù hợp. |
| Công việc thử nghiệm, có thể trì hoãn | Priority thấp, thường không preempt hoặc dùng chính sách tổ chức | Dễ phải chờ hoặc bị preempt, phải hỗ trợ retry/checkpoint. |
| Database có quorum và dữ liệu nhạy cảm | Priority theo chính sách riêng kết hợp quorum/PDB/capacity | Preemption không hiểu leader/quorum; không được xem là cơ chế HA. |
| Thành phần điều hành cluster thực sự critical | Priority hệ thống theo runbook cluster admin | Không dùng class hệ thống cho workload nghiệp vụ tùy tiện. |

**Độ ưu tiên cao không tạo ra quyền sở hữu tài nguyên của node.** Nếu mọi nhóm cùng gán workload của mình vào class cao nhất, hệ thống mất khả năng phân biệt ưu tiên thật và rủi ro preemption dây chuyền tăng.

## 5. Giới hạn của preemption: khi priority cao vẫn Pending

Preemption chỉ giúp trong **một số** tình huống thiếu capacity. Các hạn chế quan trọng:

### 5.1. Không có node nào thỏa điều kiện cứng

Nếu Pod yêu cầu:

~~~yaml
spec:
  nodeSelector:
    topology.kubernetes.io/zone: zone-does-not-exist
~~~

thì dù priority rất cao, preempt Pod khác cũng không tạo ra node thuộc zone không tồn tại. Tương tự đối với node affinity bắt buộc, taints mà Pod không tolerates, node architecture không phù hợp, hoặc storage topology không có nơi gắn volume.

**Kết luận:** sửa ràng buộc sai, cung cấp đúng node pool/zone hoặc điều chỉnh storage placement; không tăng priority như một giải pháp chung.

### 5.2. Không đủ tài nguyên ngay cả sau khi loại các Pod thấp hơn

Giả sử Pod mới request 16Gi memory nhưng node lớn nhất chỉ có 8Gi `allocatable`, việc preempt toàn bộ Pod trên node cũng không thể biến node đó thành đủ 16Gi. Cần node lớn hơn, thay đổi yêu cầu workload hoặc capacity mới.

Scheduler xem xét CPU/memory **requests** và những tài nguyên được quản lý khác, không phải chỉ `kubectl top` usage tức thời. Một node có ít memory usage hiện tại vẫn có thể không nhận Pod vì tổng memory requests đã chiếm phần allocatable còn lại.

### 5.3. Không tìm được tập Pod victim priority thấp

Preemption không lấy chỗ từ Pod priority **bằng hoặc cao hơn** incoming Pod theo cơ chế thông thường. Nếu các Pod đủ thấp để preempt không chiếm đủ tài nguyên hoặc việc loại chúng không giúp vượt qua filter constraints, kết quả có thể là:

~~~text
Warning  FailedScheduling  ...  preemption:
0/3 nodes are available: 3 No preemption victims found for incoming pod
~~~

Đây là **ví dụ thông điệp**; câu chữ thực tế thay đổi theo phiên bản scheduler và nguyên nhân. “Không có victim” không có nghĩa `priorityClassName` bị bỏ qua; nó có nghĩa không tìm được phương án preemption phù hợp ở thời điểm đó.

### 5.4. Ràng buộc giữa Pod và storage có thể chặn preemption

Pod có hard Pod affinity với Pod priority thấp hơn trên node ứng viên là trường hợp khó: nếu loại Pod priority thấp đó, điều kiện affinity của incoming Pod có thể **không còn thỏa**. Các yêu cầu PV node affinity/CSI topology cũng không biến mất khi loại Pod đang chạy.

Kubernetes preemption thông thường là **preemption trong phạm vi từng node ứng viên**, không tự giải bài toán “đuổi Pod trên nhiều node để thỏa một nhóm Pod cùng lúc”. Những ràng buộc gang scheduling hoặc quorum cần giải pháp khác khi thực sự cần.

### 5.5. Preemption không phải reservation capacity

Khi scheduler đề cử một node, victim có thể cần thời gian graceful termination. Trong thời gian đó:

- Pod ưu tiên cao chưa chắc được bind ngay.
- Một Pod khác priority cao hơn có thể được schedule trước tùy điều kiện thực tế.
- Node có thể gặp lỗi hoặc tình trạng tài nguyên thay đổi.
- Storage detach/mount có thể kéo dài sau khi Pod được thay.

Do đó, không dùng `nominatedNodeName` như cam kết “node đã được giữ độc quyền”. Với workload cần capacity chắc chắn theo SLO, phải xem **dự phòng node**, requests, autoscaler và kiến trúc HA.

### 5.6. Scheduler và kubelet không kiểm tra chức năng nghiệp vụ

Ngay cả khi preemption giúp bind Pod lên node, ứng dụng vẫn có thể `ImagePullBackOff`, `CrashLoopBackOff`, chưa Ready hoặc không kết nối được database. Priority không rút ngắn thời gian warm-up, không cấu hình probes và không khôi phục dữ liệu.

## 6. PodDisruptionBudget: bảo vệ best effort, không phải khóa tuyệt đối với preemption

PodDisruptionBudget (**PDB**) biểu thị số Pod hoặc mức độ sẵn sàng cần duy trì khi thực hiện **một số gián đoạn tự nguyện** thông qua Eviction API, chẳng hạn một quy trình `kubectl drain` tuân thủ PDB.

Ví dụ:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-pdb
  namespace: app-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout
~~~

Đối với một ứng dụng có ba replica và selector phù hợp, `minAvailable: 2` thể hiện mục tiêu giữ ít nhất hai Pod healthy theo cơ chế tính toán của PDB cho các hành động thuộc phạm vi bảo vệ.

**Điểm then chốt:** khi thực hiện scheduler preemption, Kubernetes cố tìm tập victim **ít vi phạm PDB nhất có thể** nhưng chỉ là **best effort**. Nếu không có phương án preemption vừa thỏa scheduling vừa giữ PDB, scheduler **vẫn có thể** chọn victim gây vi phạm PDB. Vì thế:

- PDB **không cam kết** chặn mọi scheduler preemption.
- PDB không ngăn node crash, container OOMKilled, lỗi phần cứng hoặc người quản trị xóa Pod trực tiếp bằng cơ chế không tuân thủ Eviction API.
- PDB không tự biết leader/quorum của database; số Pod Ready có thể không đại diện trạng thái dữ liệu nhất quán.
- Đặt PDB quá chặt có thể làm `drain` hoặc công việc bảo trì kẹt, ngay cả khi không có preemption.

### PDB và StatefulSet/ứng dụng có quorum

Một dịch vụ có ba thành viên cần quorum hai không nên mặc định rằng `minAvailable: 2` là tất cả những gì cần để an toàn. Còn phải kiểm tra:

1. Thành viên nào là leader, replica lag và tiến trình replication có khỏe không.
2. PVC và topology có cho phép thành viên thay node an toàn không.
3. Việc preempt hoặc restart nhiều Pod làm mất quorum ở giai đoạn nào.
4. Cơ chế fencing nếu node mất liên lạc, tránh hai tiến trình cùng nhận một danh tính.
5. Kế hoạch bảo trì/rollout tuần tự và dự phòng tài nguyên thực tế.

**Không dùng priority + PDB để thay thế điều phối failover ở tầng ứng dụng.**

## 7. Priority, QoS và node-pressure eviction là các cơ chế khác nhau

### 7.1. PriorityClass không quyết định QoS

Pod priority rất cao vẫn có thể là `BestEffort` nếu không khai báo CPU/memory requests/limits; Pod priority thấp có thể là `Guaranteed` khi mọi container có CPU và memory request bằng limit.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: high-priority-but-burstable
  namespace: app-lab
spec:
  priorityClassName: business-critical
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "400m"
          memory: "128Mi"
~~~

Pod này là **Burstable** theo quy tắc CPU/memory truyền thống, mặc dù priorityClass có thể có `value: 10000`. Không nâng QoS bằng cách tăng PriorityClass; QoS cần được phân tích qua requests/limits, sau cả các cơ chế defaulting/admission.

### 7.2. Scheduler preemption khác kubelet eviction

| Sự kiện | Thành phần chủ đạo | Vì sao xảy ra | Vai trò của priority |
|---|---|---|---|
| **Scheduler preemption** | Scheduler | Pod priority cao Pending, không có node feasible; loại Pod thấp hơn có thể tạo chỗ | Dùng priority để xác định Pod incoming/victim. |
| **Node-pressure eviction** | Kubelet trên node | Node thiếu memory, disk, PID hoặc tài nguyên theo ngưỡng | Có xét Pod priority cùng requests/usage và chính sách eviction. |
| **Container OOMKilled** | Kernel/cgroup qua runtime | Container/node thiếu memory theo giới hạn và điều kiện cụ thể | Không phải một lần scheduler preemption; QoS/oom score có thể tác động tùy loại OOM. |
| **Drain qua Eviction API** | Người vận hành/controller | Bảo trì node được chủ động thực hiện | PDB thường được áp dụng theo Eviction API; priority không tự quyết định toàn bộ tiến trình. |
| **Deployment rollout** | Deployment controller | Pod template thay đổi, Pod cũ được thay theo strategy | Priority của Pod mới có thể tác động scheduling, nhưng rollout vẫn tuân thủ controller, readiness và capacity. |

Node-pressure eviction không thể được giải thích chỉ bằng quy tắc “Pod priority thấp luôn bị evict trước”. Kubelet có thể xét Pod đang sử dụng tài nguyên gây áp lực vượt requests, mức priority và tương quan usage; QoS còn có tác động trong một số cơ chế. Một Pod priority cao vẫn có thể OOM hoặc bị evict nếu node thiếu tài nguyên nghiêm trọng.

### 7.3. Requests tạo điều kiện tính capacity, không tạo SLA

Scheduler dựa trên resource requests để tính khả năng đặt Pod. Ví dụ Pod priority cao yêu cầu `500m CPU` và `1Gi memory`; nếu node còn 100m CPU request-capacity, Pod không được bind chỉ vì priority cao. Preemption có thể giúp nếu có victim priority thấp, nhưng không tạo thêm CPU hoặc RAM vật lý.

Một Pod priority cao với CPU request thấp hơn nhu cầu thật có thể được schedule nhưng sau đó bị CPU contention; một Pod priority cao với memory request/limit không đủ vẫn có thể OOM. Cần sizing từ số liệu, không thay requests bằng “độ quan trọng”.

### 7.4. Priority cao không thay thế số replica và đa vùng

Khi node chết, các Pod trên node ấy không thể phục vụ dù priority của chúng lớn. Với workload quan trọng nên xem:

- Replica count và cách Service định tuyến tới **Pod Ready**.
- Anti-affinity hoặc topology spread để giảm rủi ro chung một failure domain.
- Pod startup/readiness/liveness probes phù hợp.
- PodDisruptionBudget cho các hoạt động bảo trì thuộc phạm vi bảo vệ.
- Node capacity dự phòng và autoscaler nếu tổ chức triển khai.
- Dữ liệu, quorum và backup/restore khi là workload stateful.

Không một cấu hình PriorityClass đơn lẻ nào thay thế các lớp bảo vệ trên.

## 8. Quản trị PriorityClass: tránh “mọi Pod đều critical”

### 8.1. Dùng dải giá trị priority có chủ đích

Một chính sách **minh họa** cho workload ứng dụng:

| Mức | `value` minh họa | Mục đích | Cách kiểm soát |
|---|---:|---|---|
| `batch-low` | 100 | Batch có thể chạy trễ, có checkpoint | Hỗ trợ retry và dừng an toàn. |
| `service-standard` | 1000 | API thông thường | Có requests, probes, replicas và capacity định kỳ. |
| `business-high-nonpreempting` | 5000 | Quan trọng nhưng không đuổi workload đang chạy | `preemptionPolicy: Never`. |
| `business-critical` | 10000 | Cực kỳ quan trọng, được duyệt khả năng preempt | `PreemptLowerPriority`, giới hạn quota và review. |

**Giá trị chỉ là ví dụ, không phải chuẩn Kubernetes bắt buộc.** Thứ tự thực tế cần căn cứ SLO, rủi ro gián đoạn và chính sách toàn cluster; không dùng hàng tỷ như class hệ thống để nâng workload nghiệp vụ.

### 8.2. Hạn chế quyền tạo và sử dụng priority cao

Vì PriorityClass là tài nguyên cluster-scoped, nên:

- Chỉ nhóm quản trị được phép tạo/sửa/xóa PriorityClass.
- Dùng admission policy để hạn chế namespace/service account nào được tham chiếu class priority cao.
- Ràng buộc quyền tạo/sửa Pod, Deployment, StatefulSet, Job và controller khác có thể tạo Pod priority cao.
- Audit việc thay `priorityClassName` ở Pod template.
- Kết hợp ResourceQuota theo PriorityClass khi cần hạn chế số Pod/requests của lớp quan trọng.

**RBAC giới hạn quyền tạo PriorityClass không đồng nghĩa đã chặn được quyền sử dụng một PriorityClass có sẵn.** Phải kiểm soát đường tạo Pod và policy admission.

### 8.3. Quota dành cho một PriorityClass

Kubernetes hỗ trợ quota dựa trên scope PriorityClass trong các cấu hình phù hợp. Ví dụ sau chỉ để minh họa cấu trúc, **không tự áp dụng lên namespace production**:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: high-priority-quota
  namespace: app-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "2"
    requests.memory: "4Gi"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values:
          - business-critical
~~~

Mục đích là giới hạn tổng Pod/requests thuộc class được chỉ định trong namespace theo semantics ResourceQuota, nhưng cần kiểm chứng cluster version, admission, quota interaction và quy trình của tổ chức. **Quota cũng không đặt sẵn node capacity**; quota chỉ giới hạn phần tài nguyên được namespace phép yêu cầu.

### 8.4. Không tự tăng globalDefault

Đặt một PriorityClass có `globalDefault: true` hoặc tăng value của default có thể ảnh hưởng tới **mọi Pod mới không khai báo priorityClassName** trên toàn cluster. Điều này làm hệ thống khó phân biệt workload critical và thường, nhất là khi nhiều đội không chủ động chọn class.

Nên để default được quản trị ổn định, class cao phải được chọn **tường minh** bởi workload đã được review. Không thay globalDefault để chữa một Pod Pending riêng lẻ.

## 9. Runbook khi Pod ưu tiên cao vẫn không chạy

### 9.1. Bắt đầu từ context, namespace và đối tượng thật

~~~bash
kubectl config current-context
kubectl -n app-lab get pods -o wide
kubectl -n app-lab describe pod TEN_POD
kubectl -n app-lab get pod TEN_POD -o yaml
kubectl -n app-lab get events --sort-by=.lastTimestamp
~~~

Thay `app-lab` và `TEN_POD` bằng namespace/tên Pod thực tế; các lệnh trên mang tính minh họa, **không** yêu cầu tạo namespace `app-lab`. Với Pod do Deployment/StatefulSet quản lý, cũng kiểm tra controller và rollout để tránh sửa trực tiếp Pod sẽ bị thay thế.

Quan sát các trường:

~~~yaml
spec:
  priorityClassName: business-critical
  priority: 10000
  preemptionPolicy: PreemptLowerPriority
status:
  conditions:
    - type: PodScheduled
      status: "False"
      reason: Unschedulable
~~~

Đây là **trích đoạn trạng thái giả định** để nhận diện, không phải một Pod manifest hoàn chỉnh. Lý do và message thực phải lấy từ API/Events. `PodScheduled=False` khác với Pod đã được gán node nhưng container chưa tạo do image/volume/probe.

### 9.2. Kiểm tra PriorityClass và giá trị được admission

~~~bash
kubectl get priorityclasses
kubectl -n app-lab get pod TEN_POD \
  -o jsonpath='{.spec.priorityClassName}{" "}{.spec.priority}{" "}{.spec.preemptionPolicy}{"\n"}'
~~~

Cần xác nhận:

1. Class name có tồn tại đúng cluster và được Pod tham chiếu.
2. `value` và `preemptionPolicy` phù hợp ý định.
3. Pod đã được admission, không bị policy/ResourceQuota từ chối.
4. Pod hiện có dùng giá trị nào; không đoán từ YAML nguồn nếu GitOps/admission có thể thay đổi.

Nếu có lỗi Forbidden khi đọc PriorityClass, đề nghị quản trị viên cung cấp thông tin class được phép sử dụng. Không tự xin quyền cluster-admin chỉ để xử lý Pod Pending.

### 9.3. Kiểm tra nguyên nhân `FailedScheduling` trước khi kết luận “preemption lỗi”

~~~bash
kubectl -n app-lab describe pod TEN_POD
kubectl get nodes -o wide
kubectl describe node TEN_NODE
~~~

Trong Events, phân biệt các nhóm thông báo:

| Dấu hiệu | Câu hỏi chẩn đoán | Cách xử lý đúng hướng |
|---|---|---|
| `Insufficient cpu` / `Insufficient memory` | Requests mới có vượt capacity còn lại hoặc mọi node không đủ allocatable không? | Kiểm tra requests, node pool, quota, autoscaling; preemption chỉ giúp nếu có victim thấp phù hợp. |
| `node(s) didn't match node selector/affinity` | Có node nào mang label/zone bắt buộc không? | Sửa placement hoặc cung cấp node đúng, không tăng priority vô ích. |
| `untolerated taint` | Pod có toleration cần thiết và được phép dùng node ấy không? | Xem taint, security/isolation và policy, không tự gỡ taint hệ thống. |
| `volume node affinity conflict` | PVC/PV có chỉ cho phép một zone/node khác không? | Kiểm tra PV topology, CSI và storage policy. |
| `Too many pods` | Đã đạt giới hạn Pod cho node chưa? | Capacity/scheduling và giới hạn node, không suy CPU đủ là đã đủ mọi resource. |
| `No preemption victims found` | Có Pod priority thấp có thể loại để giải quyết constraints không? | Đối chiếu priority, requests, policy, workload hiện có và topology. |
| `Preemption is not helpful for scheduling` | Dù loại Pod thấp, có node nào trở nên feasible không? | Tập trung vào nodeSelector, affinity, taints, storage hoặc requests quá lớn. |
| API từ chối vì `ResourceQuota` | Namespace/quota cho class đã hết chưa? | Dùng runbook quota/capacity; preemption không vượt quota. |

Thông báo có thể khác theo Kubernetes version và plugin scheduler. Chỉ coi bảng là **định hướng**, rồi xác nhận bằng Events/spec/metric thực.

### 9.4. Kiểm tra preemption đang diễn ra hay chỉ đang chờ

~~~bash
kubectl -n app-lab get pod TEN_POD \
  -o custom-columns='NAME:.metadata.name,PRIORITY:.spec.priority,POLICY:.spec.preemptionPolicy,NOMINATED:.status.nominatedNodeName,NODE:.spec.nodeName,PHASE:.status.phase'

kubectl -n app-lab describe pod TEN_POD
~~~

Nếu có `nominatedNodeName`, việc chọn victim có thể đang được xử lý; kiểm tra sự kiện trên Pod và node theo quyền được cấp. Đừng lập tức force-delete các Pod khác để làm node trống. Nếu chưa có nomination, vẫn có thể đang chờ tài nguyên hoặc scheduler chưa tìm được phương án.

### 9.5. Nếu Pod đã được schedule nhưng vẫn chưa Ready

Khi `spec.nodeName` đã có giá trị, vấn đề có thể **không còn thuộc scheduling**:

~~~bash
kubectl -n app-lab get pod TEN_POD -o wide
kubectl -n app-lab describe pod TEN_POD
kubectl -n app-lab logs TEN_POD -c TEN_CONTAINER --tail=100
kubectl -n app-lab get events --sort-by=.lastTimestamp
~~~

Phân biệt:

- `ImagePullBackOff`: registry, image tag/digest, imagePullSecrets hoặc node network.
- `ContainerCreating` / `FailedMount`: volume/CSI, container runtime hoặc network sandbox.
- `CrashLoopBackOff`: chương trình exit/restart lặp lại; đọc log và `lastState`.
- `Running` nhưng `Ready=False`: readiness/startup probe, application dependency hoặc readiness gates.
- `OOMKilled`: memory limit/usage, **không** chữa bằng tăng Pod priority.

**Priority chỉ tác động tới một phần quá trình điều phối Pod**. Không dùng preemption để xử lý bug ứng dụng.

## 10. Bài thực hành không gây preemption trên cluster lab

### Mục tiêu và hai cách thực hiện

Mục tiêu là **quan sát** PriorityClass, priority được gán cho Pod và `preemptionPolicy: Never`. Bài lab **không cố tình tạo thiếu tài nguyên hoặc đẩy Pod khác khỏi node**, nên phù hợp hơn với môi trường được quản lý.

Có hai lộ trình:

- **Lộ trình A (chỉ đọc):** nếu không có quyền tạo PriorityClass cluster-scoped, dùng các lệnh đọc/quan sát trong namespace được cấp. Không tạo Pod hoặc thay policy cluster.
- **Lộ trình B (ghi có kiểm soát):** chỉ trên **cluster test cô lập hoặc môi trường được admin cho phép rõ**, tạo hai PriorityClass `globalDefault: false` và `preemptionPolicy: Never`, sau đó tạo hai Pod nhỏ trong namespace lab.

**Không yêu cầu người học có quyền cluster-admin.** Nếu tổ chức không cho phép tạo PriorityClass, hoàn thành lộ trình A hoặc nhờ quản trị viên chuẩn bị class trong cluster lab.

### Bước 1 — Kiểm tra context và quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i get priorityclasses.scheduling.k8s.io
kubectl auth can-i create priorityclasses.scheduling.k8s.io
kubectl auth can-i create namespaces
~~~

Nếu cluster không phải test cluster đúng dự kiến, **dừng trước mọi lệnh ghi**. Quyền tạo PriorityClass là quyền cấp cluster; chỉ dùng khi đã được phê duyệt rõ.

### Bước 2A — Chỉ đọc class và Pod đã tồn tại

~~~bash
# Lệnh cần quyền đọc PriorityClass
kubectl get priorityclasses

# Với một namespace được cấp quyền đọc:
kubectl -n TEN_NAMESPACE get pods \
  -o custom-columns='NAME:.metadata.name,CLASS:.spec.priorityClassName,VALUE:.spec.priority,POLICY:.spec.preemptionPolicy,PHASE:.status.phase'

# Xem Events và nguyên nhân của một Pod được phép quan sát
kubectl -n TEN_NAMESPACE describe pod TEN_POD
~~~

Thay `TEN_NAMESPACE` và `TEN_POD` theo quyền thực tế. Nếu không có Pod Pending trong phạm vi đọc, bạn vẫn có thể so sánh các trường priority và chính sách class; **không cần cố tình tạo sự cố** để xem preemption.

### Bước 2B — Tạo hai PriorityClass thử nghiệm không preempt

Chỉ thực hiện trên cluster test với quyền đã được cấp. Trước tiên kiểm tra tên class để tránh ghi đè object của người khác:

~~~bash
kubectl get priorityclass training-007-low
kubectl get priorityclass training-007-high-nonpreempting
~~~

Hai lệnh có thể trả NotFound nếu chưa có class. Nếu đã tồn tại, **không overwrite**; chọn tên riêng khác và cập nhật toàn bộ reference trong manifest.

Lưu thành `priorityclasses.yaml`:

~~~yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: training-007-low
value: 100
globalDefault: false
preemptionPolicy: Never
description: "Disposable training class: low priority, no preemption"
---
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: training-007-high-nonpreempting
value: 10000
globalDefault: false
preemptionPolicy: Never
description: "Disposable training class: higher priority, no preemption"
~~~

Cả hai class đều **không có khả năng chủ động preempt**, bất kể Pod có đang Pending hay không. Đây là điểm khác với việc tạo class priority cao mặc định `PreemptLowerPriority` trên shared cluster.

~~~bash
kubectl apply --dry-run=server -f priorityclasses.yaml
kubectl apply -f priorityclasses.yaml
kubectl get priorityclasses
~~~

**Chú ý:** PriorityClass là tài nguyên **cluster-scoped**. Lệnh `-n` không cô lập tác động của việc tạo PriorityClass vào namespace. Mặc dù `globalDefault: false` và `Never` giảm rủi ro, việc tạo class vẫn cần quản trị tên và quyền.

### Bước 3B — Tạo namespace và hai Pod nhỏ

~~~bash
kubectl create namespace priority-lab-007
kubectl auth can-i create pods -n priority-lab-007
~~~

Lưu file `pods.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: low-demo
  namespace: priority-lab-007
  labels:
    app: priority-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  priorityClassName: training-007-low
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'low started'; sleep 900"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: high-demo
  namespace: priority-lab-007
  labels:
    app: priority-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  priorityClassName: training-007-high-nonpreempting
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'high started'; sleep 900"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

Hai Pod đều có CPU/memory request và limit giống nhau, vì vậy có cùng lớp QoS **Burstable**; chỉ khác `priorityClassName` và giá trị priority. Điều này minh họa **priority không phải QoS**.

~~~bash
kubectl apply --dry-run=server -f pods.yaml
kubectl apply -f pods.yaml
kubectl -n priority-lab-007 get pods -l app=priority-demo -o wide
kubectl -n priority-lab-007 wait --for=condition=Ready pod \
  -l app=priority-demo --timeout=180s
~~~

Chỉ tiếp tục nếu có đủ tài nguyên node và image pull bình thường. Khi `sleep 900` kết thúc, Pod với `restartPolicy: Never` có thể chuyển sang `Succeeded`; nếu quan sát quá muộn, readiness không còn là điểm kiểm tra tốt nhất.

### Bước 4B — So sánh priority, preemptionPolicy và QoS

~~~bash
kubectl -n priority-lab-007 get pods -l app=priority-demo \
  -o custom-columns='NAME:.metadata.name,CLASS:.spec.priorityClassName,VALUE:.spec.priority,POLICY:.spec.preemptionPolicy,QOS:.status.qosClass,NODE:.spec.nodeName'

kubectl -n priority-lab-007 describe pod low-demo
kubectl -n priority-lab-007 describe pod high-demo
~~~

Kết quả kỳ vọng (**chỉ minh họa**):

~~~text
NAME       CLASS                            VALUE  POLICY  QOS
low-demo   training-007-low                 100    Never   Burstable
high-demo  training-007-high-nonpreempting  10000  Never   Burstable
~~~

Node thực tế, thứ tự dòng và các trạng thái khác có thể khác. Vì cả hai class đều `Never`, bài lab **không tạo điều kiện cho hai Pod này chủ động đuổi Pod khác**. Sự khác biệt trong thứ tự scheduler xem xét cũng có thể không quan sát được khi cluster đủ capacity và hai Pod được schedule gần như đồng thời; đây không phải lỗi bài thực hành.

### Bước 5 — Đọc Events nếu Pod Pending

~~~bash
kubectl -n priority-lab-007 get pods -o wide
kubectl -n priority-lab-007 get events --sort-by=.lastTimestamp
kubectl -n priority-lab-007 describe pod high-demo
~~~

Nếu Pod có priority cao nhưng vẫn Pending, tìm nguyên nhân `FailedScheduling` rồi đối chiếu với tài nguyên node, taints và policy. **Không đổi preemptionPolicy sang `PreemptLowerPriority` để ép ra kết quả thực nghiệm**. Mục tiêu của lab là quan sát an toàn, không chứng minh scheduler có thể trục xuất một workload khác.

### Bước 6 — Dọn dẹp tách riêng namespace và PriorityClass

Xác minh lại context, các Pod và ownership:

~~~bash
kubectl config current-context
kubectl -n priority-lab-007 get pods
kubectl get priorityclass training-007-low
kubectl get priorityclass training-007-high-nonpreempting
~~~

Chỉ nếu namespace do bạn tạo và không chứa dữ liệu/workload khác:

~~~bash
kubectl delete namespace priority-lab-007
~~~

**Đối với PriorityClass cluster-scoped:** chỉ xóa nếu chúng **do bạn tạo riêng**, đã xác minh không còn Pod nào ở các namespace khác tham chiếu, và quản trị viên cho phép dọn. Trên cluster lab cô lập đã xác minh, có thể dùng:

~~~bash
kubectl delete priorityclass training-007-low
kubectl delete priorityclass training-007-high-nonpreempting
~~~

Nếu không thể xác minh việc class có được dùng ở namespace khác hay không, **không tự xóa**; báo quản trị viên để xử lý. Không dùng tên class trùng policy thật của tổ chức ngay từ đầu.

## 11. Tình huống thiết kế cho workload ưu tiên

### 11.1. API thanh toán và batch báo cáo cùng cluster

Giả sử cluster chạy:

- `payments-api`: 4 replicas, cần availability cao, PriorityClass value 10000.
- `daily-report`: batch retry được, có checkpoint, PriorityClass value 100.
- Mỗi node có một phần capacity dự phòng, autoscaler (nếu được cài đặt) có giới hạn node pool.

Khi API cần scale-out nhưng node đầy requests, scheduler có thể cân nhắc preempt Pod batch nếu policies cho phép và việc loại batch tạo chỗ. **Điều kiện an toàn**:

1. Batch phải chịu graceful termination, retry và không ghi trùng dữ liệu.
2. API vẫn cần resource requests đúng, image pull, readiness và warm-up.
3. Cluster có kế hoạch capacity để hạn chế preemption xảy ra quá thường xuyên.
4. HPA và node autoscaler được giám sát; priority không thay thế khả năng mở node mới.
5. PDB của batch/API được cân nhắc, nhưng PDB không chặn tuyệt đối preemption.

Nếu batch gửi email hoặc thanh toán mà không idempotent, bị preempt có thể tạo duplicate khi retry. Vì vậy **thiết kế Job/CronJob và PriorityClass phải được xét cùng nhau**, không tách rời.

### 11.2. Database ba thành viên có quorum

Giả sử cluster chỉ đủ tài nguyên cho hai thành viên nếu một Pod khác bị preempt, hoặc database có nguy cơ mất quorum khi bị preempt đồng thời. Priority cao **không giải quyết** replica lag, PV topology, leader fencing hay backup.

Ưu tiên với database cần:

- Dự phòng đủ capacity và phân bố topology có chủ đích.
- Requests/limits được đo, probes phản ánh leader/follower phù hợp.
- PDB, rollout và node drain được thiết kế theo quorum.
- CSI/storage và kế hoạch failover an toàn, tránh hai writer.
- Cảnh báo về pending scheduling, replication health, quorum và dữ liệu.

Không “bảo vệ database” chỉ bằng cách gán `system-node-critical` hoặc preempt mọi Pod khác.

### 11.3. HPA scale nhanh khi node đang đầy

HPA có thể tăng `spec.replicas` của Deployment, nhưng các Pod mới vẫn cần scheduler tìm node. Nếu chúng có priority cao và cho phép preempt:

1. API có thể nhận thêm Pod nhanh hơn **nếu** có victim thấp phù hợp.
2. Các batch/worker thấp có thể bị gián đoạn nhiều lần trong giai đoạn tăng tải.
3. Nếu mọi node đều thiếu capacity hoặc storage/topology không đáp ứng, API vẫn Pending.
4. Cluster Autoscaler/Karpenter hoặc hệ thống node provisioning khác **chỉ hoạt động khi đã được cài và cấu hình**, còn chịu giới hạn quota, node pool và thời gian khởi tạo.

Giải pháp bền vững thường là phối hợp **capacity buffer, HPA, requests sizing, PriorityClass có governance, workload checkpointing và SLO monitoring**.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Priority 10000 chắc chắn chạy trước mọi Pod khác ở mọi node.” | Priority ảnh hưởng hàng đợi và một số quyết định preemption; còn phải có node feasible, tài nguyên và điều kiện scheduling. |
| “`preemptionPolicy: Never` nghĩa là Pod này không bị preempt.” | Nó không chủ động preempt; Pod priority cao hơn vẫn có thể chọn nó làm victim. |
| “Pod có `nominatedNodeName` là đã được gán node.” | Nomination không phải binding; cần xem `spec.nodeName` và Pod conditions. |
| “PriorityClass là tài nguyên namespace, có thể tạo cùng tên ở các namespace.” | PriorityClass **cluster-scoped** và tên dùng chung toàn cluster. |
| “Đặt PriorityClass cao là đủ bảo vệ dữ liệu database.” | Không thay quorum, PVC, fencing, backup hoặc HA thiết kế ở ứng dụng. |
| “Preemption luôn loại được Pod priority thấp để tạo capacity.” | Phụ thuộc requests, constraints, node pool, PV topology và tập victim khả thi. |
| “Preemption tôn trọng PDB tuyệt đối.” | Scheduler cố giảm vi phạm PDB theo best effort, vẫn có thể vi phạm khi cần. |
| “PDB bảo vệ khỏi node crash, OOM và xóa Pod trực tiếp.” | PDB chủ yếu dùng cho các disruption thuộc phạm vi Eviction API; không chặn mọi sự cố. |
| “Priority cao đồng nghĩa QoS Guaranteed.” | QoS từ CPU/memory requests/limits, priority là một thuộc tính scheduling độc lập. |
| “BestEffort luôn bị kubelet evict trước, nên PriorityClass không quan trọng.” | Node-pressure eviction có chính sách riêng, xét priority cùng requests/usage, không dùng thứ tự tuyệt đối đơn giản. |
| “Một Pod Pending vì taint/zone chỉ cần tăng priority.” | Preemption không sửa nodeSelector, taint thiếu toleration hoặc storage topology sai. |
| “Pod priority cao được dành CPU/RAM vật lý cho toàn bộ vòng đời.” | Priority không đặt trước capacity; scheduler dùng requests và runtime có cơ chế chia sẻ/giới hạn. |
| “Tạo PriorityClass `globalDefault: true` chỉ ảnh hưởng namespace hiện tại.” | Global default có thể ảnh hưởng Pod mới toàn cluster không chỉ rõ class. |
| “Ai cũng có thể dùng class high vì đã giới hạn quyền tạo PriorityClass.” | Còn phải kiểm soát đường tạo Pod, admission và quota; quyền tạo class khác quyền sử dụng class. |
| “Preempt Pod thấp hơn không gây tác động nghiệp vụ.” | Pod victim có thể đang giữ transaction, connection hoặc state; cần retry, checkpoint và graceful shutdown. |

## 13. Checklist áp dụng vào workload thật

- [ ] Xác định đúng cluster, namespace, workload owner và nguồn quản lý manifest/GitOps.
- [ ] Mục tiêu business của priority có rõ ràng và được tổ chức chấp thuận không?
- [ ] PriorityClass có tên, `value`, `globalDefault` và `preemptionPolicy` đúng chính sách?
- [ ] Đã kiểm soát ai được tạo PriorityClass và **ai được dùng** class priority cao?
- [ ] Đã kiểm tra ResourceQuota, admission, PriorityClass scope và khả năng schedule?
- [ ] Pod có CPU/memory requests chính xác, limits hợp lý, không dựa vào priority thay capacity?
- [ ] Đã phân biệt PriorityClass với QoS, PDB, eviction và cơ chế autoscaling?
- [ ] Nếu cho phép preemption, victim workload có hỗ trợ retry, checkpoint, shutdown và khôi phục an toàn?
- [ ] Với ứng dụng stateful, đã xét leader/quorum, fencing, PVC topology, backup và kế hoạch failover?
- [ ] Có capacity buffer hoặc node autoscaling phù hợp để giảm tần suất preemption không?
- [ ] Các ràng buộc nodeSelector/affinity/taints/topology/CSI có đáp ứng trên node ứng viên?
- [ ] Đã kiểm tra `PodScheduled`, `nominatedNodeName`, scheduler Events và `spec.nodeName`?
- [ ] Đã xác minh image pull, startup/readiness, Service endpoints và SLO sau khi Pod được bind?
- [ ] Đã kiểm thử trên cluster lab an toàn và có kế hoạch rollback thay đổi Pod template không?
- [ ] Có alert cho Pending kéo dài, số lần preemption, victim churn và ảnh hưởng ứng dụng thấp priority?

## 14. Câu hỏi tự kiểm tra

1. `PriorityClass` là tài nguyên namespace hay cluster-scoped? Điều này ảnh hưởng cách quản lý tên và RBAC thế nào?
2. Một Pod priority 10000 nhưng `preemptionPolicy: Never`, còn Pod priority 100 có `PreemptLowerPriority`. Pod nào có thể chủ động preempt Pod còn lại khi không có node feasible?
3. Vì sao `preemptionPolicy: Never` không bảo đảm Pod sẽ không trở thành victim của một Pod khác?
4. Nếu incoming Pod cần 16Gi RAM nhưng node lớn nhất chỉ có 8Gi allocatable, tăng priority hoặc preempt tất cả Pod có giúp không?
5. Scheduler có thể preempt Pod priority bằng với incoming Pod không, theo hành vi thông thường?
6. `Pod.status.nominatedNodeName` và `Pod.spec.nodeName` khác nhau như thế nào?
7. Khi Pod Pending báo `node(s) didn't match node selector`, vì sao preemption có thể không hữu ích?
8. Scheduler preemption có tuân thủ PDB tuyệt đối không? Vì sao không nên dùng PDB thay cho cơ chế bảo vệ quorum?
9. Pod priority cao có thể là BestEffort không? Điều kiện CPU/memory nào khiến điều đó xảy ra?
10. Phân biệt scheduler preemption, kubelet node-pressure eviction và container OOMKilled theo tác nhân/kết quả.
11. Vì sao đặt `globalDefault: true` cho class priority cao có thể ảnh hưởng ngoài namespace của người tạo?
12. Nếu chỉ hạn chế quyền tạo PriorityClass mà mọi developer vẫn tạo Deployment dùng class critical, còn lỗ hổng quản trị nào?
13. Khi HPA tăng số replica nhưng node đầy và không tìm được victim priority thấp, cần cân nhắc những giải pháp nào?
14. Một Pod priority cao đã Running nhưng chưa Ready vì image pull hoặc readiness sai. Có nên tăng priority tiếp không?
15. Vì sao một Job batch bị preempt cần có retry và idempotency trước khi xem đó là hành vi an toàn?

**Ghi nhớ:** `PriorityClass` là cơ chế **ưu tiên lập lịch ở cấp cluster**. `preemptionPolicy: PreemptLowerPriority` cho phép scheduler cân nhắc nhường chỗ từ Pod priority thấp hơn; `Never` vẫn xếp Pod theo priority nhưng **không chủ động preempt**. Priority không làm tăng CPU/RAM, không bỏ qua node constraints, không bảo đảm PDB tuyệt đối, không thay QoS hay bảo vệ dữ liệu của ứng dụng. Hãy kết hợp **requests đúng, capacity dự phòng, admission/quota, graceful shutdown, readiness, PDB, HPA và runbook dữ liệu an toàn** để workload quan trọng có khả năng phục hồi thực sự.
