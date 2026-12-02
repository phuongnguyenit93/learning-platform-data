# Pod Pending do thiếu tài nguyên, affinity hoặc PVC chưa sẵn sàng

Một Deployment có thể khai báo đúng số replica mong muốn nhưng một số Pod cứ ở trạng thái **Pending**, khiến Service thiếu endpoint sẵn sàng, rollout bị chậm hoặc HPA tăng replica mà năng lực phục vụ không tăng. Trong Kubernetes, **Pod Pending** không phải tên của một nguyên nhân lỗi: đó là dấu hiệu cho biết Pod đã được API Server chấp nhận nhưng chưa hoàn thành giai đoạn chuẩn bị để chạy container. Ba nhóm nguyên nhân rất thường gặp là **không tìm được Node đủ tài nguyên**, **ràng buộc vị trí chạy không khớp** (node selector/affinity, anti-affinity, taint) và **PersistentVolumeClaim (PVC) chưa thể sử dụng**.

Bài thuộc chương **Chẩn đoán workload**, gắn với kỹ năng điều phối Kubernetes từ Pod, Deployment, Service đến scheduling, lưu trữ, autoscaling và vận hành an toàn. Mục tiêu là đọc đúng tín hiệu từ scheduler, xác định ràng buộc gây chặn và lựa chọn cách sửa có kiểm soát theo nguyên tắc *trạng thái mong muốn*.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Pod **chưa được scheduling** với Pod **đã được gán Node nhưng chưa chạy container**.
2. Tìm nguyên nhân qua `PodScheduled`, `.spec.nodeName`, `Events`, `kubectl describe pod` và thông tin Node/PVC.
3. Giải thích vì sao scheduler xét **resource requests và Node allocatable**, không dùng CPU/RAM đang sử dụng hiển thị bởi `kubectl top` làm tiêu chí chính.
4. Phân tích các ràng buộc `nodeSelector`, node/pod affinity, anti-affinity, topology spread, taints và tolerations.
5. Phân biệt PVC Pending do chờ provision/binding với PVC `WaitForFirstConsumer` đang chờ lựa chọn Node hợp lệ.
6. Chọn cách khắc phục có thể xác minh và tránh thao tác làm mất dữ liệu lưu trữ hoặc phá vỡ chính sách workload.

## 2. Pending xảy ra ở đâu trong vòng đời Pod?

Luồng đơn giản hóa:

```mermaid
flowchart TD
    A["API Server nhận Pod"] --> B{"Đã có spec.nodeName?"}
    B -->|"Chưa"| C["Scheduler lọc các Node<br/>theo requests, affinity, taint, volume..."]
    C --> D{"Có Node hợp lệ?"}
    D -->|"Không"| E["PodScheduled=False<br/>Pending / FailedScheduling"]
    E -->|"Điều kiện cluster hoặc Pod thay đổi"| C
    D -->|"Có"| F["Scheduler gán Pod vào Node"]
    B -->|"Có"| G["Kubelet chuẩn bị Pod"]
    F --> G
    G --> H{"Volume, image và runtime sẵn sàng?"}
    H -->|"Chưa"| I["Có thể vẫn Pending<br/>ContainerCreating / FailedMount / Pull error"]
    H -->|"Có"| J["Container bắt đầu chạy<br/>Pod chuyển Running khi phù hợp"]
```

**Điểm quan trọng:** `STATUS` trong kết quả `kubectl get pods` là chuỗi hiển thị tóm tắt lý do hoặc trạng thái container; nó không phải lúc nào cũng trùng hoàn toàn với trường `status.phase`. Một Pod có `status.phase: Pending` có thể **chưa được scheduler chọn Node**, hoặc **đã được gán Node** nhưng kubelet vẫn đang kéo image, gắn volume hay tạo container.

Để phân loại:

| Dấu hiệu | Diễn giải | Nơi điều tra tiếp |
|---|---|---|
Không có `.spec.nodeName`; `PodScheduled=False`, lý do `Unschedulable` | Scheduler chưa tìm được Node đáp ứng toàn bộ điều kiện | `FailedScheduling`, resource requests, affinity, taint, PVC |
Đã có `.spec.nodeName`; `PodScheduled=True`; container đang `ContainerCreating` | Scheduling đã hoàn tất; kubelet đang chuẩn bị | `FailedMount`, `FailedAttachVolume`, image pull, CNI, runtime |
`PodScheduled=False`, lý do `SchedulingGated` | Pod có `spec.schedulingGates`, chưa được đưa vào hàng đợi scheduling | Ai tạo/tháo scheduling gate; không tự kết luận thiếu CPU |
ReplicaSet/Deployment báo `FailedCreate` nhưng **không có Pod** | API admission có thể từ chối tạo Pod (quota, policy…) | `kubectl describe rs`, namespace ResourceQuota/LimitRange, admission |

Không sửa CPU request hoặc PVC ngay khi mới nhìn thấy chữ `Pending`. Trước tiên, xác định Pod đang kẹt **trước hay sau** bước gán Node.

## 3. Quy trình kiểm tra nhanh từ bằng chứng

Giả sử workload tên `web` ở namespace `demo`. Thay `<pod-name>` bằng tên Pod thực tế:

```bash
# Xem Pod, Node đã gán (nếu có) và tình trạng các container.
kubectl get pods -n demo -o wide
kubectl get pod <pod-name> -n demo -o yaml

# Nguồn đầu tiên nên đọc: mục Conditions và Events ở cuối.
kubectl describe pod <pod-name> -n demo

# Events theo thời gian; các sự kiện cũ có thể đã hết thời gian lưu.
kubectl get events -n demo --sort-by=.lastTimestamp

# Xem cả phía controller nếu Pod thuộc Deployment.
kubectl describe deployment web -n demo
kubectl get rs -n demo
```

Trong bản YAML/describe, tập trung vào:

- `spec.nodeName`: rỗng thường nghĩa là chưa được gán Node.
- `status.conditions` với `type: PodScheduled`: `status`, `reason`, `message`.
- Event `Warning  FailedScheduling` do scheduler phát: mô tả vì sao các Node bị loại.
- Các trường `spec.containers[].resources.requests`, `spec.initContainers`, `spec.nodeSelector`, `spec.affinity`, `spec.tolerations` và `spec.volumes`.
- Nếu có PVC, tên claim trong `spec.volumes[].persistentVolumeClaim.claimName`.

Ví dụ sự kiện có thể trông như:

```text
Warning  FailedScheduling  default-scheduler
0/4 nodes are available:
2 Insufficient cpu,
1 node(s) didn't match Pod's node affinity/selector,
1 node(s) had volume node affinity conflict.
```

Nó **không** nói cả bốn Node đều thiếu CPU. Hai Node thiếu CPU, một Node không thỏa affinity, một Node xung đột topology của volume. Scheduler cần tìm **ít nhất một Node thỏa tất cả điều kiện cùng lúc**. Việc giải quyết một lỗi riêng lẻ chưa chắc làm Pod được schedule nếu các ràng buộc khác vẫn loại toàn bộ Node.

Lưu ý: Số lượng và cách diễn đạt trong Events phụ thuộc phiên bản Kubernetes, scheduler plugins và cấu hình cluster. Nếu không thấy Event cũ, xem lại Pod conditions và Event mới; tránh suy đoán dựa trên một thông báo đã quá hạn.

## 4. Nhóm nguyên nhân 1 — thiếu tài nguyên dành cho Pod

### 4.1. Scheduler so khớp requests với allocatable

Kubernetes scheduler đánh giá yêu cầu tài nguyên của Pod so với **tài nguyên có thể phân bổ (allocatable)** trên từng Node sau khi tính phần đã được yêu cầu bởi các Pod khác. `capacity` của Node không đồng nghĩa toàn bộ tài nguyên đó đều có thể giao cho workload vì hệ điều hành, kubelet và các dịch vụ hệ thống còn cần phần dự trữ.

Ví dụ một Node:

| Đại lượng CPU | Giá trị |
|---|---:|
Node allocatable | `2000m` |
Tổng CPU requests của Pod đã được gán | `1650m` |
Phần có thể nhận thêm theo phép tính đơn giản | `350m` |
CPU request của Pod mới | `500m` |

Pod mới **không phù hợp với Node này** vì `500m > 350m` dù lúc đó Node chỉ thực sự sử dụng `250m` CPU. `kubectl top nodes` đo lượng đang dùng, còn quyết định scheduling dựa vào **requests**, các điều kiện Node và những plugin của scheduler. CPU/memory *limits* chi phối thực thi tại runtime; chúng không thay thế resource *requests* trong việc xét đặt Pod.

```bash
# Sức chứa, cờ SchedulingDisabled, nhãn và tình trạng Node.
kubectl get nodes -o wide
kubectl describe node <node-name>

# Tìm Allocatable và phần Allocated resources trên Node.
kubectl get node <node-name> -o yaml
kubectl describe node <node-name>

# Chỉ để đối chiếu mức sử dụng thực; không phải bảng requests của scheduler.
kubectl top nodes

# Xem tài nguyên được khai báo của workload.
kubectl get deployment web -n demo -o yaml
kubectl get pod <pod-name> -n demo -o yaml
```

Trong `kubectl describe node`, mục `Allocated resources` cho thấy requests/limits đang được khai báo trên những Pod mà Node quản lý. Có thể cần xem cả các Node khác vì scheduler chọn Node **theo từng Node**, không cộng dồn “CPU còn trống” của toàn cluster để đặt một Pod lên nhiều Node.

### 4.2. Những chi tiết dễ bị bỏ sót

- **Mỗi container đều có request:** scheduler tính tổng requests của các container thông thường trong Pod; cả sidecar, agent và container phụ đều ảnh hưởng.
- **Init container có thể làm request hiệu dụng cao hơn:** với init container thông thường, scheduler xét request lớn nhất trong các init container theo từng tài nguyên so với tổng request của các app container, cộng phần overhead nếu áp dụng. Sidecar dạng restartable init container có quy tắc tính riêng; không được luôn giả định chỉ cần cộng mọi request.
- **Không chỉ có CPU/RAM:** `ephemeral-storage`, số Pod tối đa cho mỗi Node, GPU/extended resources và Pod overhead cũng có thể chặn scheduling.
- **Node condition và taint:** Node `NotReady`, `DiskPressure`, `MemoryPressure`, `PIDPressure` hoặc bị `cordon` có thể không nhận Pod mới, dù thông số CPU đủ.
- **Quota có vai trò khác:** `ResourceQuota` thường từ chối yêu cầu tạo Pod khi vượt quota, dẫn tới lỗi tại controller và có thể **không tạo ra Pod Pending**; không gộp mọi trường hợp quota với `FailedScheduling`.

Ví dụ manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          resources:
            requests:
              cpu: "750m"
              memory: "512Mi"
            limits:
              cpu: "1500m"
              memory: "1Gi"
```

Đây là cấu hình minh họa để đọc quan hệ giữa requests và limits; **không tự ý giảm request** chỉ để Pod thoát Pending. Nếu request bị giảm quá thấp so với tải thực tế, nhiều Pod có thể được đặt chung lên Node rồi tranh chấp tài nguyên và mất ổn định.

### 4.3. Lựa chọn khắc phục

1. **Định cỡ lại requests** bằng số đo thực tế theo tải đỉnh hợp lý, nhu cầu bộ nhớ, cấu hình JVM/runtime và dự phòng; đánh giá tác động của việc thay đổi.
2. **Tăng sức chứa Node/pool** hoặc sửa cấu hình autoscaler của Node nếu hạ tầng có hỗ trợ. Cluster autoscaler chỉ mở rộng được khi có nhóm Node phù hợp với selector, taints, volume topology và giới hạn của hệ thống.
3. **Giảm mức cạnh tranh** bằng cách điều chỉnh replica/rollout strategy hoặc chuyển các workload khác khỏi pool nếu chính sách cho phép.
4. **Điều tra tài nguyên đặc thù**: nếu Event là `Too many pods`, `Insufficient ephemeral-storage` hoặc `Insufficient nvidia.com/gpu`, thêm CPU không giải quyết được nút thắt.

HPA có thể tăng số **Pod mong muốn**, nhưng không tự tạo ra Node đủ điều kiện. Một HPA tăng replicas trong khi cả cluster đã hết chỗ đặt Pod sẽ tạo thêm Pod Pending; cần đánh giá cả capacity ở lớp Node.

## 5. Nhóm nguyên nhân 2 — selector, affinity, anti-affinity và taints

### 5.1. Ràng buộc cứng và ưu tiên mềm

Kubernetes có nhiều cách chỉ định nơi Pod có thể chạy:

| Cơ chế | Ý nghĩa | Có thể làm Pod Pending? |
|---|---|---|
 `nodeSelector` | Bắt buộc Node mang các nhãn với giá trị khớp | Có |
 `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` | Điều kiện bắt buộc khi scheduling | Có |
 `nodeAffinity.preferredDuringSchedulingIgnoredDuringExecution` | Ưu tiên Node phù hợp; có thể chọn Node khác | Thường không tự chặn scheduling |
 `podAffinity.requiredDuringSchedulingIgnoredDuringExecution` | Bắt buộc đặt gần các Pod mang nhãn cụ thể trong topology | Có |
 `podAntiAffinity.requiredDuringSchedulingIgnoredDuringExecution` | Bắt buộc tránh cùng topology với các Pod cụ thể | Có |
 `topologySpreadConstraints` với `whenUnsatisfiable: DoNotSchedule` | Bắt buộc duy trì phân tán theo giới hạn `maxSkew` | Có |
 Taint `NoSchedule`/`NoExecute` nếu Pod không có toleration tương ứng | Node từ chối đặt Pod mới (hoặc có thể đẩy Pod hiện có với `NoExecute`) | Có |

`nodeSelector` **và** required node affinity đều phải thỏa nếu cùng được khai báo. Trong required node affinity, các `nodeSelectorTerms` là quan hệ **OR**; các biểu thức `matchExpressions` trong cùng một term là quan hệ **AND**. `IgnoredDuringExecution` nghĩa là thay đổi nhãn Node sau khi Pod đã được gán thường không khiến Pod tự bị đuổi vì điều kiện affinity đó.

Ví dụ Pod chỉ được chạy trên các Node có zone thích hợp:

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
```

Đây là **đoạn spec minh họa**, không phải manifest Pod hoàn chỉnh. Nếu không có Node hợp lệ mang nhãn zone này, Pod sẽ bị chặn. Với workload không thực sự cần zone bắt buộc, có thể xem xét đổi sang `preferredDuringSchedulingIgnoredDuringExecution`; nếu dữ liệu hoặc yêu cầu vận hành phụ thuộc zone đó, phải cung cấp Node đúng zone thay vì nới ràng buộc một cách tùy tiện.

### 5.2. Cách kiểm tra

```bash
kubectl get nodes --show-labels
kubectl get nodes -L topology.kubernetes.io/zone
kubectl describe node <node-name>

# Đọc nodeSelector, affinity, topologySpreadConstraints và tolerations.
kubectl get pod <pod-name> -n demo -o yaml
kubectl describe pod <pod-name> -n demo
```

So sánh nhãn trên Node với yêu cầu của Pod; nhớ kiểm tra cả Node có `Ready=True`, không bị `cordon` và còn đủ resources. Một Node có nhãn đúng nhưng có taint mà Pod không tolerate cũng vẫn không thể đặt Pod lên đó.

Ví dụ anti-affinity bắt buộc tránh đặt hai Pod `app: web` trên cùng hostname:

```yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: web
          topologyKey: kubernetes.io/hostname
```

Nếu chỉ có hai Node đủ điều kiện nhưng Deployment yêu cầu ba replica, replica thứ ba có thể Pending vì ràng buộc anti-affinity. Có thể mở rộng số Node phù hợp hoặc chuyển sang ưu tiên mềm nếu mức sẵn sàng và yêu cầu phân tán cho phép; không nên bỏ anti-affinity khi nó được thiết kế để chịu lỗi Node.

### 5.3. Taint không giống node selector

Taint là đặc tính của **Node**; toleration là điều kiện ở **Pod** cho phép scheduler bỏ qua một số taint. Toleration **không bảo đảm** Pod sẽ được đặt trên Node; mọi điều kiện tài nguyên, affinity và volume vẫn phải thỏa.

Ví dụ:

```text
Node taint:
dedicated=database:NoSchedule

Pod toleration tương ứng:
```

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: database
      effect: NoSchedule
```

Nếu một Pod ứng dụng thông thường không được phép chạy trên pool dành riêng cho database, **không** thêm toleration chỉ để “chữa Pending”. Hãy kiểm tra ý nghĩa phân vùng workload, nhãn pool và chính sách đội vận hành.

### 5.4. Topology spread và dung lượng từng vùng

Một Deployment có thể dùng `topologySpreadConstraints` để phân tán replica theo zone/hostname. Khi đặt `DoNotSchedule`, scheduler sẽ từ chối Node nếu việc đặt Pod làm vi phạm độ lệch `maxSkew` theo định nghĩa của topology spread. Nếu một zone không còn Node phù hợp hoặc bị thiếu nhãn topology, Pod có thể Pending dù các Node ở zone khác vẫn có tài nguyên. Khi điều tra, cần kiểm tra số domain hợp lệ, `topologyKey`, `labelSelector`, `minDomains` nếu có và chính sách `nodeAffinityPolicy`/`nodeTaintsPolicy` nếu được cấu hình.

**Nguyên tắc:** Sửa đúng điều kiện gây chặn; nới ràng buộc cứng chỉ sau khi hiểu mục đích về độ sẵn sàng, phân tán lỗi, dữ liệu và tuân thủ của workload.

## 6. Nhóm nguyên nhân 3 — PVC chưa được cấp phát hoặc không phù hợp Node

### 6.1. Từ PVC đến PV và StorageClass

Khi Pod tham chiếu PVC, Kubernetes cần bảo đảm volume phù hợp với yêu cầu lưu trữ và vị trí triển khai. Các đối tượng có vai trò khác nhau:

- **PersistentVolumeClaim (PVC):** yêu cầu volume của workload, gồm dung lượng, access modes và StorageClass.
- **PersistentVolume (PV):** tài nguyên volume đã tồn tại hoặc được cấp phát động.
- **StorageClass:** mô tả cơ chế provision, tham số và thời điểm binding như `Immediate` hoặc `WaitForFirstConsumer`.
- **CSI driver / provisioner:** tích hợp với hệ thống lưu trữ để tạo, gắn hoặc mount volume tùy loại.

Lệnh kiểm tra:

```bash
kubectl get pvc -n demo
kubectl describe pvc <claim-name> -n demo
kubectl get pv
kubectl get storageclass
kubectl get storageclass <storage-class-name> -o yaml

# Xác minh Pod thật sự trỏ đến PVC nào.
kubectl get pod <pod-name> -n demo -o yaml
kubectl describe pod <pod-name> -n demo
```

Với PVC `Pending`, xem kỹ mục **Events** trong `kubectl describe pvc`. Các vấn đề thường gặp là StorageClass không tồn tại, provisioner/CSI controller lỗi, không đủ quota/dung lượng, access mode hoặc selector không có PV phù hợp, hoặc có ràng buộc vị trí không thể thỏa.

Ví dụ PVC minh họa:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: demo
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-ssd
  resources:
    requests:
      storage: 10Gi
```

Nếu cluster **không có** StorageClass `fast-ssd` hoặc provisioner tương ứng không hoạt động, PVC có thể không được cấp phát. Không thể đoán tên class từ ví dụ; luôn xem `kubectl get storageclass` trong cluster thật.

### 6.2. `Immediate` khác `WaitForFirstConsumer`

| Binding mode | Thời điểm chọn hoặc cấp phát volume | Hệ quả khi điều tra |
|---|---|---|
 `Immediate` | Quá trình binding/provisioning diễn ra khi PVC được tạo, không đợi Pod được chọn Node | PVC chưa bind có thể làm scheduling bị chặn với thông báo `pod has unbound immediate PersistentVolumeClaims` |
 `WaitForFirstConsumer` | Volume binding/provisioning được phối hợp với việc scheduler chọn Node cho Pod sử dụng PVC | PVC vẫn `Pending` một thời gian có thể **bình thường**; phải xem Pod, Node topology và Events đồng thời |

`WaitForFirstConsumer` đặc biệt hữu ích với volume có ràng buộc topology, ví dụ cloud disk phải được cấp phát trong zone của Node dự định chạy Pod. Quy trình scheduling và binding có liên hệ hai chiều: một Node hợp lệ về CPU/affinity nhưng không phù hợp topology của volume vẫn có thể bị loại.

```mermaid
flowchart TD
    A["Pod tham chiếu PVC"] --> B{"StorageClass có mode nào?"}
    B -->|"Immediate"| C["Provision/bind PVC trước"]
    C --> D{"PVC đã Bound?"}
    D -->|"Chưa"| E["Đọc Events của PVC<br/>StorageClass, quota, CSI, PV matching"]
    D -->|"Rồi"| F["Scheduler xét Node và volume constraints"]
    B -->|"WaitForFirstConsumer"| G["Scheduler xét Node, topology,<br/>affinity và nhu cầu PVC"]
    G --> H{"Có Node + volume khả thi?"}
    H -->|"Không"| I["Đọc cả Pod FailedScheduling<br/>lẫn PVC Events"]
    H -->|"Có"| J["Chọn Node và phối hợp provision/bind"]
    J --> F
```

Với `WaitForFirstConsumer`, **đừng** kết luận PVC hỏng chỉ vì trạng thái vẫn `Pending` khi chưa có Pod dùng nó. Ngược lại, nếu Pod Pending rất lâu, scheduler báo `volume node affinity conflict` hoặc provisioner báo lỗi, cần xử lý ràng buộc cụ thể. Tránh đặt trực tiếp `spec.nodeName` để “ép” Pod lên Node khi dùng cơ chế này vì có thể bỏ qua logic volume binding của scheduler; dùng cơ chế scheduling bình thường với `nodeSelector`/affinity phù hợp nếu thực sự cần cố định vị trí.

### 6.3. Nhận diện lỗi lưu trữ sau scheduling

Nếu `.spec.nodeName` đã có và `PodScheduled=True`, nhưng Event báo `FailedMount` hoặc `FailedAttachVolume`, vấn đề nằm ở **giai đoạn kubelet/CSI chuẩn bị volume sau khi đã gán Node**. Lúc đó hãy xem khả năng gắn volume, driver, node plugin, giới hạn attach, trạng thái PV/PVC và thông tin lỗi của CSI; đây không còn là trường hợp scheduler chưa tìm được Node.

Về access mode: `ReadWriteOnce` (RWO) thường cho phép volume được mount read-write bởi **một Node**, không nhất thiết chỉ một Pod nếu các Pod cùng Node. `ReadWriteOncePod` mới hướng tới giới hạn một Pod sử dụng volume theo điều kiện CSI/Kubernetes hỗ trợ. Không chỉnh access mode tùy tiện để khắc phục `Pending`; trước hết phải hiểu đặc tính backend storage.

**Cảnh báo an toàn dữ liệu:** Không xóa PVC/PV, đổi reclaim policy hoặc thay StorageClass một cách tùy tiện để “làm sạch” lỗi. Tùy reclaim policy và hệ thống lưu trữ, thao tác xóa có thể mất dữ liệu. Những thuộc tính của PVC đã tạo có thể bị giới hạn khả năng sửa; phương án di chuyển sang PVC mới cần kế hoạch sao lưu/khôi phục và kiểm chứng.

## 7. Bảng quyết định theo Event thực tế

| Event/triệu chứng | Nguyên nhân khả dĩ | Điều tra ngay | Hướng xử lý |
|---|---|---|---|
 `Insufficient cpu`, `Insufficient memory` | Requests không lọt vào allocatable còn lại của Node phù hợp | `describe pod`, `describe node`, resources của container/init container | Right-size requests có số liệu, bổ sung capacity/pool phù hợp |
 `Too many pods` | Đạt giới hạn Pod/Node (có thể liên quan cấu hình mạng/CNI) | Số Pod đã gán, Node allocatable `pods` | Tăng Node/giới hạn theo thiết kế, không chỉ tăng CPU |
 `didn't match Pod's node affinity/selector` | Label sai, selector/required affinity quá chặt | Node labels và Pod spec | Sửa label/selectors theo chính sách hoặc bổ sung Node phù hợp |
 `had untolerated taint` | Pool Node bị taint, Pod không tolerate | `describe node`, `spec.tolerations` | Chọn pool đúng hoặc toleration được cho phép |
 `didn't match pod anti-affinity rules` | Ràng buộc không đặt cùng topology với Pod khác | Selector podAffinity/podAntiAffinity, số Node phù hợp | Tăng topology/capacity hoặc xem xét hạ mức bắt buộc |
 `didn't match pod topology spread constraints` | Không thể thỏa độ lệch topology | Label zone/hostname, `maxSkew`, domain khả dụng | Sửa nhãn, mở capacity ở domain thiếu hoặc điều chỉnh chính sách |
 `pod has unbound immediate PersistentVolumeClaims` | PVC kiểu Immediate chưa `Bound` | `describe pvc`, StorageClass, PV/CSI Events | Khôi phục provision/binding, kiểm tra class, quota, access modes |
 `volume node affinity conflict` | PV/volume chỉ dùng được ở vùng Node khác | PV nodeAffinity, Pod affinity, Node topology | Đặt Pod đúng vùng hoặc thiết kế di chuyển/cấp phát volume |
 `FailedMount`/`FailedAttachVolume` với Node đã gán | Kubelet/CSI không hoàn tất mount/attach | Pod Events, CSI driver, volume attachments | Điều tra giai đoạn sau scheduling |
 Không tạo được Pod; ReplicaSet `FailedCreate` | Admission, policy, quota, LimitRange hoặc cấu hình sai | `describe rs`, Events controller, quota | Sửa yêu cầu tạo Pod; đây không phải Pod Pending do scheduler |

Các thông điệp trên là **mẫu thường gặp**, không phải danh sách đầy đủ và không bảo đảm giữ nguyên câu chữ ở mọi bản Kubernetes.

## 8. Ba tình huống chẩn đoán mẫu

### Tình huống A — CPU sử dụng thấp nhưng scheduler vẫn từ chối

**Hiện tượng:** `kubectl top nodes` chỉ thấy CPU sử dụng 20%, song Pod mới báo `0/3 nodes are available: 3 Insufficient cpu`.

**Phân tích:** Có thể mỗi Node đã được các Pod khác **đặt trước CPU requests** gần hết mức allocatable. Usage 20% không phản ánh phần tài nguyên scheduler được phép tiếp tục cam kết. Kiểm tra `kubectl describe node` và `resources.requests` của Pod mới, kể cả sidecar/init container. Cần quyết định giữa việc tăng capacity và right-size requests có dữ liệu; **không** tự tăng `limits.cpu` để hy vọng scheduling thành công.

**Xác minh:** Sau thay đổi, Pod có `PodScheduled=True`, `.spec.nodeName` hợp lệ, container chạy, readiness đạt và Deployment tăng `availableReplicas`.

### Tình huống B — Ràng buộc Node và anti-affinity cùng làm hẹp vị trí

**Hiện tượng:** Deployment cần ba replica, `nodeSelector` chỉ chọn hai Node của pool `frontend`; đồng thời có required pod anti-affinity theo `kubernetes.io/hostname`. Hai Pod Running, Pod thứ ba Pending.

**Phân tích:** Nếu các Pod có cùng label mà anti-affinity đang lọc, mỗi hostname phù hợp chỉ được chứa một Pod. Hai Node chỉ có thể đáp ứng tối đa hai replica theo ràng buộc này, dù còn nhiều CPU. Chọn **thêm Node hợp lệ** khi cần giữ khả năng chịu lỗi, hoặc cân nhắc affinity mềm khi chính sách cho phép.

**Xác minh:** `kubectl get pods -o wide` cho thấy các Pod được phân bố lên Node hợp lệ; Event `FailedScheduling` không lặp lại với ràng buộc cũ.

### Tình huống C — PVC Pending với `WaitForFirstConsumer`

**Hiện tượng:** Pod ở namespace `demo` và PVC `app-data` đều Pending. StorageClass có `volumeBindingMode: WaitForFirstConsumer`.

**Phân tích:** Chưa thể kết luận CSI lỗi. Kiểm tra Pod Events trước: có phải chỉ các Node thuộc `zone-a` đáp ứng node affinity, trong khi pool zone này không còn tài nguyên? Volume sẽ không thể được cấp phát/bind theo Node hợp lệ cho đến khi scheduler tìm được chỗ phù hợp. Nếu Pod/Node đáp ứng được mà PVC vẫn không bind, kiểm tra Events của PVC và provisioner/CSI.

**Xác minh:** PVC chuyển `Bound` khi provision/binding hoàn tất; Pod được gán Node tương thích topology, mount thành công, rồi container và readiness đạt. Không xóa PVC đang chứa dữ liệu để thử lại.

## 9. Thực hành có kiểm soát trong cluster thử nghiệm

Bài lab sau cố ý tạo một Pod không thể schedule do yêu cầu nhãn Node không có. Chỉ chạy trong **cluster hoặc namespace thử nghiệm** mà bạn có quyền quản lý. Trước khi chạy, xác nhận không Node nào có nhãn `training.example.com/scheduler-lab=unmatched-value`.

```bash
kubectl get nodes --show-labels
kubectl create namespace pending-lab
```

Tạo file `pending-affinity.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: affinity-blocked
  namespace: pending-lab
  labels:
    app: pending-demo
spec:
  nodeSelector:
    training.example.com/scheduler-lab: unmatched-value
  containers:
    - name: pause
      image: registry.k8s.io/pause:3.10
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
```

Thực hiện:

```bash
kubectl apply -f pending-affinity.yaml
kubectl get pod affinity-blocked -n pending-lab -o wide
kubectl describe pod affinity-blocked -n pending-lab
kubectl get events -n pending-lab --sort-by=.lastTimestamp
```

Kỳ vọng: Pod chưa có Node, `PodScheduled=False`, Event đề cập Node không đáp ứng selector/affinity. Kiểm tra điều kiện Pod để xác minh đúng nguyên nhân. Để quan sát cách khôi phục, xóa **riêng Pod thử nghiệm** rồi sửa file bằng cách bỏ khối `nodeSelector`; tạo lại Pod và kiểm tra Node, PodScheduled, trạng thái container. Thay `nodeSelector` trực tiếp trên một Pod đã tạo có thể bị API từ chối vì nhiều trường trong `spec` là bất biến; với Deployment thực tế, thay đổi tương ứng phải nằm trong `spec.template` để controller tạo Pod mới.

```bash
# Chạy sau khi đã hoàn thành quan sát hoặc khôi phục.
kubectl delete pod affinity-blocked -n pending-lab --ignore-not-found
kubectl delete namespace pending-lab
```

Chỉ xóa namespace `pending-lab` nếu đó là namespace mới tạo cho lab này và không chứa tài nguyên của người khác. Nếu namespace đã tồn tại trước khi bắt đầu, chỉ xóa tài nguyên của bài lab.

## 10. Runbook vận hành khi Pod Pending làm giảm khả năng phục vụ

Khi sự cố xảy ra trong môi trường đang phục vụ người dùng, hãy ưu tiên khôi phục năng lực của Service một cách có kiểm soát:

1. **Xác nhận ảnh hưởng:** Deployment đang thiếu bao nhiêu `availableReplicas` so với `spec.replicas`? Service còn endpoint sẵn sàng không? Độ trễ, lỗi request và traffic có tăng không? Một Pod Pending trong quá trình rollout có thể không gây gián đoạn nếu replica cũ vẫn sẵn sàng.
2. **Đọc bằng chứng scheduler:** Ghi nhận `PodScheduled`, `nodeName`, `FailedScheduling` và thời điểm bắt đầu. Dùng lý do thật thay vì phỏng đoán từ utilization.
3. **Khoanh nhóm vấn đề:** Requests/allocatable; labels, affinity, taints, topology; hay PVC binding/provisioning. Nếu đã có Node, chuyển sang chẩn đoán kubelet/CSI/image.
4. **Đánh giá tác động của thay đổi:** Nếu cần thêm Node, kiểm tra Node pool đúng nhãn/taint/zone; nếu chỉnh request, đánh giá tải thực tế; nếu sửa affinity, đánh giá độ sẵn sàng; nếu đụng PVC, ưu tiên bảo toàn dữ liệu.
5. **Thay đổi qua cấu hình nguồn:** Với Pod do Deployment/StatefulSet quản lý, sửa manifest/Helm/GitOps hoặc Pod template của controller theo quy trình, không chỉ sửa một Pod sắp bị tái tạo. Với PVC và StatefulSet, cân nhắc tính bất biến, dữ liệu, chiến lược migrate và cách rollback.
6. **Xác minh nhiều tầng:** Pod được schedule, container chạy, readiness đạt, replica Available tăng và Service thật sự phục vụ request thành công. Tiếp tục theo dõi Event, số Pod Pending, trạng thái PVC, Node pool và HPA.

Lệnh kiểm tra sau sửa (thay tên workload nếu khác):

```bash
kubectl get pods -n demo -o wide
kubectl get pvc -n demo
kubectl get deployment web -n demo
kubectl rollout status deployment/web -n demo
kubectl get events -n demo --sort-by=.lastTimestamp
```

Nếu rollout không hoàn tất, `kubectl rollout status` có thể tiếp tục chờ; đọc lại `describe pod`, `describe deployment` và Events để tìm lý do. Khi cần xử lý khẩn cấp, lựa chọn rollback cũng cần xét tính tương thích schema/dữ liệu và chính sách thay đổi của hệ thống.

### Đưa tín hiệu vào observability

Các thông tin cần theo dõi trong dashboard/cảnh báo Kubernetes gồm: số Pod Pending theo namespace/workload, `availableReplicas` so với `spec.replicas`, Node conditions, mức requests/allocatable, PVC phase và sự kiện scheduler. **kube-state-metrics** giúp xuất trạng thái đối tượng; **Prometheus/TSDB** có thể giữ lịch sử; **Metrics Server** giúp xem usage gần thời điểm hiện tại. Tuy nhiên, metric trạng thái **không thay thế** Event `FailedScheduling` khi cần xác định nguyên nhân chính xác.

Tránh tạo cảnh báo mức khẩn cấp chỉ vì một Pod Pending trong vài giây lúc rollout. Liên kết cảnh báo với khả năng phục vụ thực tế, thời gian kéo dài và số replica Available hoặc tỷ lệ lỗi của Service. Một Node thiếu tài nguyên cũng có thể là cảnh báo cần lên kế hoạch capacity trước khi ảnh hưởng người dùng.

## 11. Những hiểu lầm phổ biến

| Hiểu lầm | Điều đúng cần nhớ |
|---|---|
 “CPU usage còn thấp nên không thể thiếu CPU.” | Scheduler xét requests và allocatable theo từng Node; usage hiện tại không quyết định trực tiếp. |
 “Pod Pending chắc chắn chưa có Node.” | Một Pod đã được gán Node vẫn có thể đang Pending trong lúc kubelet chuẩn bị volume/image/runtime. |
 “Chỉ cần giảm CPU limit.” | Limit không giải quyết được request đang vượt khả năng phân bổ. |
 “Toleration sẽ ép Pod vào Node có taint.” | Toleration chỉ cho phép qua rào cản taint tương ứng; affinity, resources và storage vẫn có hiệu lực. |
 “Affinity ưu tiên mềm cũng chặn Pod.” | `preferredDuringScheduling...` thường chỉ ảnh hưởng thứ tự chọn Node; điều kiện `required...` mới là ràng buộc cứng. |
 “PVC Pending luôn có nghĩa driver lưu trữ lỗi.” | Với `WaitForFirstConsumer`, việc PVC chờ Pod/Node có thể là quy trình bình thường. |
 “Xóa PVC rồi tạo lại là cách sửa nhanh.” | Có thể làm mất dữ liệu hoặc khiến PV bị xóa tùy reclaim policy; phải xác minh nguyên nhân và phương án bảo toàn dữ liệu. |
 “HPA tăng replicas thì cluster tự có đủ chỗ.” | HPA tăng số Pod mong muốn; Node autoscaling (nếu có) là cơ chế riêng và vẫn chịu giới hạn affinity, taint, volume. |

## 12. Câu hỏi tự kiểm tra

**1.** Một Node có `allocatable.cpu = 2` core, các Pod đã gán đang yêu cầu `1700m`, Pod mới yêu cầu `400m`. CPU usage hiện tại chỉ `200m`. Pod mới có phù hợp về CPU với Node này không?  
**Đáp án:** Không theo phép tính đơn giản về requests: còn `300m`, thấp hơn `400m`. Cần xem các Node khác và những điều kiện scheduling còn lại.

**2.** `PodScheduled=True`, `nodeName=worker-2`, Event có `FailedMount`. Có nên thay node affinity đầu tiên không?  
**Đáp án:** Không. Pod đã được gán Node; điều tra volume attachment/mount, CSI và Pod/PVC/PV Events.

**3.** Deployment muốn 4 replica, có hard anti-affinity một Pod mỗi hostname nhưng chỉ có 3 hostname thỏa các điều kiện khác. Vì sao replica thứ tư Pending?  
**Đáp án:** Số Node hợp lệ không đủ để đáp ứng ràng buộc cứng. Cần thêm Node phù hợp hoặc cân nhắc chính sách anti-affinity với mức chịu lỗi mong muốn.

**4.** PVC dùng `WaitForFirstConsumer` vẫn Pending khi chưa có Pod sử dụng. Kết luận CSI lỗi có đúng không?  
**Đáp án:** Không. Binding/provisioning có thể chờ Pod và Node được chọn. Khi có Pod mà vẫn kẹt, phải xem cả Pod Events và PVC Events.

**5.** Một Event ghi `Insufficient memory` trên một số Node và `volume node affinity conflict` trên các Node khác. Tăng thêm RAM cho một Node bất kỳ có chắc sửa được không?  
**Đáp án:** Chưa chắc. Node được tăng RAM cũng phải tương thích với volume topology và tất cả ràng buộc còn lại.

## 13. Ghi nhớ

- Bắt đầu bằng **`PodScheduled` + `nodeName` + `FailedScheduling`**, rồi mới chọn nhánh điều tra.
- **Requests/allocatable quyết định khả năng scheduling tài nguyên**; `kubectl top` cho biết usage để đối chiếu và định cỡ.
- **Selector, affinity, anti-affinity, topology spread và taints cùng được xét**; chỉ cần một ràng buộc cứng không thỏa là Node không hợp lệ.
- **PVC gắn với scheduler thông qua StorageClass, binding mode và volume topology**. `Immediate` và `WaitForFirstConsumer` cần cách chẩn đoán khác nhau.
- Mỗi thay đổi phải giữ được ý nghĩa của workload về **tính sẵn sàng, dữ liệu và an toàn vận hành**; sau đó xác minh từ trạng thái Pod đến khả năng phục vụ thực tế của Service.
