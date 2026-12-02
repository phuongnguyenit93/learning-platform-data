# Node NotReady, mất heartbeat hoặc thiếu tài nguyên hệ thống

## Mục tiêu

Trong chương **Chẩn đoán hạ tầng**, sự cố Node là một nguồn ảnh hưởng lớn đến quá trình điều phối của Kubernetes. Khi một Node báo `NotReady`, Pod bị treo ở `Pending` hoặc workload bị evict, người vận hành cần xác định sự cố nằm ở **kubelet/heartbeat**, **container runtime/CNI**, **tài nguyên của Node** hay **đường kết nối giữa Node và control plane**.

Sau bài này, bạn có thể:

- Phân biệt `Ready=True`, `Ready=False` và `Ready=Unknown`, đồng thời tách biệt tình trạng `SchedulingDisabled`.
- Kiểm tra Node condition, Node Lease, Event và các taint liên quan đến NotReady hoặc resource pressure.
- Đối chiếu `Capacity`, `Allocatable`, `Allocated resources`, metrics và các Pod chạy trên Node.
- Khoanh vùng kubelet không gửi heartbeat, container runtime/CNI không sẵn sàng, Node bị thiếu memory, dung lượng đĩa hoặc PID.
- Đánh giá ảnh hưởng đến Pod/Deployment/Service, chọn biện pháp phục hồi an toàn và xác minh trạng thái mong muốn của workload.

Bài học gắn với phạm vi module Kubernetes: triển khai, giám sát, sửa lỗi Pod/Deployment, networking, scheduling và lưu trữ theo mô hình controller duy trì **trạng thái mong muốn**.

## 1. Node không chỉ có một tín hiệu “khỏe” hay “hỏng”

Một worker Node thực thi Pod qua kubelet, container runtime và các thành phần mạng/lưu trữ. API server tiếp nhận tình trạng Node, còn Node controller theo dõi heartbeat để phát hiện Node không còn phản hồi.

```mermaid
flowchart LR
    subgraph N["Worker Node"]
        K["kubelet"] --> R["container runtime"]
        R --> P["Pods"]
        C["CNI / Storage / OS"] --> K
    end
    K -->|"Node status và Lease heartbeat"| A["API server"]
    A --> NC["Node controller"]
    NC -->|"Node conditions / taints<br/>khi mất liên lạc"| A
    A --> S["Scheduler và các controller workload"]
```

Các loại tín hiệu quan trọng:

| Tín hiệu | Lưu ở đâu / xem bằng gì | Câu hỏi trả lời |
| --- | --- | --- |
| Node condition `Ready` | `Node.status.conditions[]` | Kubelet và các thành phần thiết yếu có báo Node sẵn sàng không? |
| Node Lease | Đối tượng `Lease` trong namespace `kube-node-lease` | Node có còn gia hạn heartbeat gần đây không? |
| `MemoryPressure`, `DiskPressure`, `PIDPressure` | `Node.status.conditions[]` | Kubelet có phát hiện áp lực tài nguyên tương ứng không? |
| `Capacity` / `Allocatable` | `Node.status` | Scheduler có bao nhiêu tài nguyên có thể tính đến trên Node? |
| `Allocated resources` | `kubectl describe node` | Tổng requests/limits của các Pod được gán vào Node là bao nhiêu? |
| Metrics CPU/RAM | `kubectl top node` nếu Metrics API hoạt động | Mức sử dụng tài nguyên đo được gần đây là bao nhiêu? |
| Event | `kubectl describe node`, `kubectl get events` | Điều gì đã được Kubernetes ghi nhận quanh thời điểm lỗi? |
| Taint và `spec.unschedulable` | `Node.spec` | Việc xếp lịch Pod mới có bị hạn chế không? |

**Không nên suy diễn từ một tín hiệu duy nhất.** Ví dụ, `kubectl top node` không trả về dữ liệu có thể do Metrics Server gặp lỗi; điều đó chưa chứng minh Node đã mất heartbeat. Ngược lại, Node có thể `Ready=True` nhưng không đủ CPU **requests** để scheduler đặt thêm Pod.

## 2. Phân biệt Node NotReady, Unknown và SchedulingDisabled

### 2.1. Node condition `Ready`

`kubectl get nodes` thường có cột STATUS như `Ready` hoặc `NotReady`. Để xem trạng thái chính xác, hãy đọc condition `Ready`:

| `Ready` condition | Diễn giải thường gặp | Hướng điều tra |
| --- | --- | --- |
| `True` | Node được báo là sẵn sàng theo kiểm tra của kubelet/control plane | Nếu Pod vẫn không schedule, kiểm tra requests, taints, affinity, quota |
| `False` | Node đã báo không sẵn sàng hoặc bị đánh dấu không sẵn sàng vì lỗi được quan sát | `reason`/`message`, kubelet, container runtime, CNI |
| `Unknown` | Control plane không nhận được thông tin đáng tin cậy từ Node trong cửa sổ giám sát | Lease, kết nối mạng, kubelet, máy chủ/VM, API connectivity |

`Ready=False` và `Ready=Unknown` có thể đều được trình bày thành `NotReady` ở giao diện tổng quan, nhưng **cách khoanh vùng không giống nhau**. `Unknown` thường gợi ý mất liên lạc/heartbeat; `False` thường có thêm thông điệp cụ thể về runtime, mạng hoặc hệ thống trên Node.

Đọc toàn bộ conditions:

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'
```

Có thể xem cả `lastHeartbeatTime` và `lastTransitionTime`:

```bash
kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.lastHeartbeatTime}{"\t"}{.lastTransitionTime}{"\n"}{end}'
```

`lastTransitionTime` là lần gần nhất **giá trị condition chuyển trạng thái**; nó có thể cũ dù hệ thống vẫn theo dõi Node bình thường. `lastHeartbeatTime` trong Node status cũng không phải đồng hồ heartbeat duy nhất, vì Lease có thể được cập nhật thường xuyên hơn. Không kết luận mất liên lạc chỉ vì một timestamp trong Node status không đổi.

### 2.2. SchedulingDisabled khác NotReady

Node có thể hiển thị `Ready,SchedulingDisabled` khi người vận hành đã cordon Node:

```bash
kubectl get node <node-name> \
  -o jsonpath='{.spec.unschedulable}{"\n"}'
```

`spec.unschedulable=true` ngăn scheduler thông thường đặt Pod mới lên Node. Nó **không đồng nghĩa** kubelet hỏng hoặc Node đang `Ready=False`. Một Node được cordon để bảo trì có thể vẫn phục vụ các Pod đang chạy.

Tương tự, Node `Ready=True` vẫn có thể không nhận Pod mới nếu có taint `NoSchedule` chưa được Pod toleration, hoặc thiếu tài nguyên phù hợp.

## 3. Heartbeat: Node status và Lease

Kubernetes dùng cơ chế heartbeat để theo dõi Node. Kubelet có thể cập nhật **Node status** và gia hạn **Lease**. Đối tượng Lease của Node thường có tên trùng tên Node trong namespace `kube-node-lease`.

```bash
# Kiểm tra Lease của một Node nếu có quyền đọc
kubectl get lease <node-name> -n kube-node-lease -o yaml

# Chỉ xem thời điểm gia hạn
kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'

# Đối chiếu với trạng thái Node
kubectl get node <node-name> -o wide
kubectl describe node <node-name>
```

Quyền `get leases.coordination.k8s.io` ở namespace `kube-node-lease` có thể không được cấp cho tài khoản vận hành thông thường. Khi bị `Forbidden`, hãy xin quyền đọc phù hợp hoặc dùng nguồn quan sát Node mà tổ chức cho phép; không tự nâng quyền.

### Diễn giải kết hợp

| Node Ready | Lease `renewTime` | Giả thuyết cần kiểm tra |
| --- | --- | --- |
| `Unknown` | Đã lâu không cập nhật | Kubelet/VM/Node ngừng hoạt động, Node mất mạng đến API server hoặc có lỗi xác thực/kết nối |
| `False` | Vẫn gia hạn gần đây | Kubelet còn liên lạc nhưng phát hiện lỗi ở runtime, CNI hoặc thành phần cần thiết |
| `True` | Gia hạn gần đây | Heartbeat có vẻ bình thường; nếu Pod Pending, kiểm tra scheduling và tài nguyên |
| Bất kỳ | Không xem được Lease | Có thể do RBAC, API/namespace/đối tượng hoặc telemetry; chưa đủ bằng chứng khẳng định heartbeat mất |

“Gần đây” phải được đánh giá theo cấu hình cluster và thời điểm hiện tại. Đừng lấy một ngưỡng cố định làm chuẩn cho mọi cụm. Kiểm tra đồng bộ đồng hồ và múi giờ khi so sánh `renewTime`, thời gian Event và log.

### Vì sao Node mất heartbeat?

- Kubelet dừng, treo hoặc không thể kết nối với API server.
- VM/máy chủ vật lý bị tắt, mất điện, lỗi hypervisor hoặc node bị mất khỏi nhóm máy.
- Network partition, DNS hoặc đường kết nối tới API server không hoạt động.
- Chứng chỉ, quyền xác thực hoặc cấu hình kubelet có vấn đề.
- Node bị quá tải CPU, thiếu memory/disk hoặc hệ thống I/O đình trệ khiến kubelet không hoạt động bình thường.
- Sự cố nền tảng cloud/managed Kubernetes làm Node bị thu hồi, thay thế hoặc mất connectivity.

Không nên mặc định **restart kubelet** là phương án đầu tiên; phải nhìn vào bằng chứng để phân biệt lỗi local kubelet và lỗi hạ tầng chung.

## 4. Resource pressure: thiếu tài nguyên khác với mất heartbeat

Node conditions thường có:

| Condition | `True` thường cho biết | Đối chiếu với |
| --- | --- | --- |
| `MemoryPressure` | Kubelet phát hiện áp lực bộ nhớ vượt ngưỡng liên quan eviction | Memory thực dùng, eviction events, OOM, requests/limits, áp lực hệ thống |
| `DiskPressure` | Áp lực dung lượng hoặc inode trên filesystem mà kubelet theo dõi | Dung lượng/inode, image/volume/log, image garbage collection, eviction |
| `PIDPressure` | Node gần hoặc vượt ngưỡng về số lượng PID | Số tiến trình, container, vòng lặp spawn tiến trình |
| `Ready` | Tình trạng sẵn sàng của Node, **không phải** tổng hợp đơn giản của ba pressure condition | Kubelet/runtime/CNI, heartbeat, Event |

**Không có Node condition chuẩn tên `CPUPressure`.** Thiếu CPU có thể khiến scheduling bị từ chối do không đủ **allocatable requests**, hoặc khiến ứng dụng/kubelet chậm vì quá tải. Những tình huống này không tự động tạo `Ready=False`.

### 4.1. Phân biệt Capacity, Allocatable và sử dụng thực tế

- `Capacity`: tổng khả năng tài nguyên Node báo cáo.
- `Allocatable`: phần tài nguyên scheduler có thể dùng cho Pod sau khi tính các phần dành riêng và ngưỡng liên quan.
- `Allocated resources`: tổng requests/limits của Pod đã được gán lên Node; là phép cộng **cấu hình yêu cầu/giới hạn**, không phải metrics tiêu thụ tức thời.
- `kubectl top node`: mức tiêu thụ CPU/RAM do Metrics API báo cáo khi có Metrics Server; không trực tiếp cho biết số requests còn trống.

```bash
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{.status.capacity.cpu}{" capacity CPU; "}{.status.allocatable.cpu}{" allocatable CPU\n"}{.status.capacity.memory}{" capacity memory; "}{.status.allocatable.memory}{" allocatable memory\n"}'

# Chỉ dùng được nếu Metrics API đã được thiết lập
kubectl top node <node-name>
kubectl top pods -A --containers
```

Ví dụ minh họa:

- Node có 4 vCPU Capacity, 3,5 vCPU Allocatable.
- Tổng CPU requests của các Pod đã gán là 3,4 vCPU.
- Dashboard cho thấy CPU thực sử dụng chỉ 1,1 vCPU.

Pod mới yêu cầu 500m CPU vẫn có thể gặp `FailedScheduling: Insufficient cpu` vì scheduler dựa vào **requests/allocatable** trong phép lọc tài nguyên, không dựa vào một thời điểm CPU sử dụng thấp.

Tương tự, Pod có thể sử dụng nhiều RAM hơn request; khi áp lực bộ nhớ tăng, kubelet có thể thực hiện eviction theo cấu hình và QoS/priority của workload.

### 4.2. DiskPressure không chỉ là filesystem “/”

Node có thể có filesystem khác nhau cho hệ điều hành, image/container runtime, log và các thư mục kubelet. `DiskPressure` có thể xuất phát từ áp lực trên filesystem chứa image, dữ liệu container, ephemeral storage hoặc cạn inode tùy bố trí Node và cấu hình runtime.

Nếu có quyền vào Node và môi trường dùng Linux/systemd, các phép kiểm tra tại Node có thể gồm:

```bash
df -h
df -i
sudo du -sh /var/lib/kubelet
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager
```

Đường dẫn lưu trữ container runtime và kubelet có thể khác theo bản phân phối; `du` trên thư mục lớn có thể tốn I/O. Không dọn trực tiếp các file đang được container runtime/kubelet quản lý hoặc xóa dữ liệu volume khi chưa xác minh hậu quả. Dùng quy trình dọn image/log và mở rộng dung lượng phù hợp của nền tảng.

### 4.3. Pressure có thể kéo theo taint và eviction

Kubernetes có thể gắn taint do tình trạng Node, chẳng hạn:

- `node.kubernetes.io/not-ready`
- `node.kubernetes.io/unreachable`
- `node.kubernetes.io/memory-pressure`
- `node.kubernetes.io/disk-pressure`
- `node.kubernetes.io/pid-pressure`

Taint có thể ảnh hưởng Pod mới qua `NoSchedule` hoặc Pod hiện tại qua `NoExecute` theo effect và toleration thực tế. Khi Node không liên lạc, Pod có thể được xử lý theo thời gian toleration/eviction của cluster; điều này không bảo đảm tiến trình bên Node đã dừng, đặc biệt trong trường hợp network partition. Vì thế cần thận trọng với workload giữ state/volume.

```bash
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{range .spec.taints[*]}{.key}{":"}{.effect}{" "}{.value}{"\n"}{end}'
```

Không gỡ taint pressure để che vấn đề đang tồn tại; điều đó có thể đưa thêm Pod lên Node không đủ tài nguyên.

## 5. Quy trình khoanh vùng Node NotReady

### Bước 1 — Xác nhận cluster và phạm vi ảnh hưởng

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A -o wide
```

Hỏi ngay: chỉ một Node lỗi, hay nhiều Node cùng NotReady? Các Node lỗi có thuộc cùng zone, nhóm máy, loại instance hoặc khoảng thời gian triển khai không? Nếu API server/cluster-info cũng không truy cập được, ưu tiên kiểm tra control plane/đường truy cập cluster; đừng gán nguyên nhân ngay cho một kubelet.

### Bước 2 — Đọc trạng thái Node, Event và taint

```bash
kubectl describe node <node-name>
kubectl get node <node-name> -o yaml

# Event liên quan Node; có thể cần quyền xem Event toàn cluster
kubectl get events -A \
  --field-selector involvedObject.kind=Node,involvedObject.name=<node-name> \
  --sort-by=.metadata.creationTimestamp
```

Ghi lại `Ready`, `reason`, `message`, `lastTransitionTime`, pressure conditions, taints, phiên bản kubelet, địa chỉ Node và Event gần thời điểm sự cố. Event có thể bị gộp hoặc hết thời gian lưu, nên không thấy Event không có nghĩa không có lỗi.

### Bước 3 — So sánh Lease với Node condition

```bash
kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'
```

Nếu Lease ngừng gia hạn và `Ready=Unknown`, ưu tiên nhánh **khả năng liên lạc/kubelet/VM**. Nếu Lease vẫn cập nhật nhưng `Ready=False`, đọc ngay `reason` và kiểm tra dịch vụ runtime/CNI tại Node. Kết luận phải dựa trên thời gian thực và nhiều nguồn, vì vẫn có độ trễ hội tụ của controller.

### Bước 4 — Xác định các Pod đang gắn trên Node

```bash
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide
```

Xem workload nào bị ảnh hưởng, Pod do Deployment/StatefulSet/DaemonSet/Job quản lý, và Pod có đang `Ready` không. Khi Node NotReady, Service có thể mất endpoint khả dụng khi Pod mất readiness; controller có thể tạo Pod thay thế nếu đủ năng lực và thỏa ràng buộc scheduling.

Nếu Pod của StatefulSet đang dùng volume hoặc workload cần single-writer, không tự cưỡng bức xóa Pod và khởi tạo bản sao ở Node khác trước khi xác minh máy cũ đã dừng và volume được tách/gắn an toàn.

### Bước 5 — Nếu Node truy cập được, kiểm tra kubelet và runtime

Chỉ thực hiện phần này khi có quyền quản trị Node; managed cluster có thể không cấp SSH hoặc dùng cơ chế log khác.

```bash
# Linux dùng systemd: kiểm tra dịch vụ, không tự restart
sudo systemctl status kubelet --no-pager
sudo journalctl -u kubelet --since "30 minutes ago" --no-pager

# Nếu runtime là containerd
sudo systemctl status containerd --no-pager

# Nếu CRI tooling được cài và cấu hình
sudo crictl info
```

Các mẫu lỗi cần tìm:

| Tín hiệu trong log/trạng thái | Hướng kiểm tra |
| --- | --- |
| `container runtime is down`, CRI không phản hồi | Dịch vụ container runtime, socket CRI, lỗi I/O/disk |
| `NetworkPluginNotReady` | CNI daemon/plugin, cấu hình mạng, IPAM, đường kết nối |
| TLS/certificate/xác thực lỗi | Chứng chỉ kubelet, đồng hồ hệ thống, kết nối API server, bootstrap/rotation |
| `eviction manager`, `image garbage collection` lỗi | Disk/memory thresholds, filesystem, image cache |
| `failed to update node status` hoặc Lease | Kết nối API server, DNS/TLS, credentials, network policy/firewall |
| Máy hoạt động chậm, OOM/system service chết | Memory, PID, CPU throttling hoặc I/O pressure |

Không phải cluster nào cũng dùng `containerd` hoặc `systemd`; với CRI-O, nền tảng cloud hay OS khác, dùng công cụ tương ứng. Đọc log có thể cần thời gian và quyền truy cập bổ sung.

### Bước 6 — Đối chiếu tài nguyên và lịch scheduling

```bash
kubectl describe node <node-name>
kubectl get pods -A --field-selector spec.nodeName=<node-name>

# Khi Metrics Server sẵn sàng:
kubectl top node <node-name>
```

Phân biệt:

1. **Node NotReady vì thành phần nền không hoạt động**: kubelet/runtime/CNI/VM/network.
2. **Node vẫn Ready nhưng Pod Pending vì không đủ allocatable**: xem Event `FailedScheduling` và requests/taints/affinity.
3. **Node gặp pressure/eviction**: xem condition, Event của Pod, OOM/eviction signals và disk/memory/PID.
4. **Workload chạy nhưng lỗi ứng dụng**: chuyển sang logs/health check/Service/EndpointSlice; không mặc định sửa Node.

### Bước 7 — Chọn biện pháp giảm ảnh hưởng an toàn

Tùy mức độ và quyền hạn, biện pháp có thể là xử lý lỗi mạng/VM, khôi phục kubelet/runtime, giải quyết DiskPressure hoặc bổ sung năng lực Node group. Với Node cần bảo trì nhưng vẫn truy cập được, có thể **cordon** để ngăn Pod mới; nếu cần di chuyển workload, cân nhắc **drain** sau khi đánh giá PodDisruptionBudget, dữ liệu cục bộ và tính sẵn sàng.

```bash
# Chỉ là ví dụ thao tác vận hành có thay đổi trạng thái
kubectl cordon <node-name>

# Chỉ dùng sau khi đã đánh giá PDB, DaemonSet và dữ liệu emptyDir
kubectl drain <node-name> \
  --ignore-daemonsets --delete-emptydir-data --timeout=10m

# Sau khi Node đã khỏe và xác minh được, cho phép scheduling lại
kubectl uncordon <node-name>
```

**Không chạy `drain` máy móc trên Node đã mất kết nối.** Eviction có thể bị chặn hoặc timeout; Pod đang chạy thực tế có thể chưa ngừng; PodDisruptionBudget và volume có thể khiến di chuyển workload không an toàn. `--delete-emptydir-data` cho phép mất dữ liệu trong `emptyDir`, vì vậy chỉ dùng khi hậu quả đã được đánh giá. Không mặc định dùng `--force` hoặc các tùy chọn bỏ qua cơ chế bảo vệ.

Nếu Node nằm trong managed Node group/Auto Scaling Group, xử lý thay Node qua quy trình của nhà cung cấp và cơ chế quản lý hạ tầng; tránh sửa tay rồi bị autoscaler/controller thay đổi lại.

### Bước 8 — Xác minh phục hồi thực tế

Sau khi khắc phục nguyên nhân:

```bash
kubectl get nodes -o wide
kubectl describe node <node-name>

kubectl get pods -A --field-selector spec.nodeName=<node-name> -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Đối chiếu condition `Ready=True`, Lease có gia hạn mới, pressure condition/taint liên quan đã được giải quyết, các Pod đích đạt `Ready` và workload controller có đủ replica. Nếu sự cố ban đầu ảnh hưởng người dùng, còn phải kiểm chứng Service/EndpointSlice/Ingress và chỉ số lỗi, độ trễ của ứng dụng. Node `Ready=True` **chưa đủ** để khẳng định dịch vụ đã phục hồi hoàn toàn.

## 6. Phân tích ba tình huống điển hình

### Tình huống A — Node `Ready=Unknown`, Lease ngừng cập nhật

Giả sử trước 10:05 Node `worker-b` đang khỏe. Lúc 10:10, `kubectl get nodes` báo `NotReady`. `Ready=Unknown` với reason liên quan việc kubelet không còn báo trạng thái, Lease `renewTime` cũng không thay đổi.

Quy trình:

1. Kiểm tra những Node khác và API server có bình thường không.
2. Xem Node controller Event, Node Lease, địa chỉ Node và tình trạng máy/VM theo công cụ có quyền.
3. Xác nhận đường mạng Node → API server, kubelet và dịch vụ nền nếu Node vẫn truy cập được.
4. Đánh giá Pod quan trọng đang chạy trên Node; với workload stateful, xác minh an toàn storage trước khi di chuyển.
5. Sau khi sửa, chờ trạng thái hội tụ, kiểm tra Lease, Ready và workload.

Chỉ với `NotReady` chưa thể kết luận “máy hỏng”. Lỗi có thể nằm ở đường mạng hoặc xác thực dù VM vẫn đang chạy.

### Tình huống B — Lease mới nhưng Node `Ready=False`

Node `worker-c` vẫn cập nhật Lease, nhưng condition `Ready=False`, reason/message cho thấy container runtime không sẵn sàng. Trong tình huống này, control plane còn nhận heartbeat; nhánh ưu tiên là **runtime và kubelet**.

Kiểm tra log kubelet/runtime, socket CRI, dung lượng filesystem và trạng thái các Pod hệ thống liên quan. Sau khi xử lý runtime, xác minh Node `Ready=True` và Pod có thể được tạo/chạy bình thường. Khởi động lại runtime mà chưa kiểm tra ảnh hưởng đến Pod đang chạy có thể gây gián đoạn thêm.

### Tình huống C — Node `Ready=True` nhưng Pod không schedule được

Node `worker-d` `Ready=True`, không có `DiskPressure`/`MemoryPressure`, nhưng Event Pod báo `0/3 nodes are available: Insufficient cpu`.

Ở đây không có bằng chứng Node mất heartbeat. Cần xem `Allocatable`, `Allocated resources`, requests của Pod và cấu hình node affinity/taints. Nếu scheduler không còn đủ requests, các hướng giải quyết có thể gồm điều chỉnh requests dựa trên số liệu thực tế, tăng năng lực Node hoặc thay đổi phân bố workload. Đừng sửa kubelet hoặc gỡ taint một cách tùy tiện.

## 7. Bài thực hành an toàn: chụp ảnh trạng thái Node và lập bảng chẩn đoán

Lab này **không cố tình làm Node NotReady, không tiêu thụ hết RAM/đĩa và không thay đổi Node**. Bạn có thể thực hiện trên cluster học tập hoặc môi trường được phép đọc thông tin Node. Với production, tuân thủ phạm vi RBAC và chính sách quan sát.

### 7.1. Thu thập trạng thái read-only

Chọn một Node từ `kubectl get nodes` và thay `<node-name>`:

```bash
kubectl config current-context
kubectl get nodes -o wide

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{"; "}{.reason}{"; "}{.lastTransitionTime}{"\n"}{end}'

kubectl get node <node-name> \
  -o jsonpath='{.spec.unschedulable}{"\n"}'

kubectl get lease <node-name> -n kube-node-lease \
  -o jsonpath='{.spec.renewTime}{"\n"}'

kubectl describe node <node-name>
```

Nếu không có quyền `get lease`, ghi rõ “không truy cập được” và tiếp tục với condition/Event. Đừng thay câu trả lời bằng suy đoán.

### 7.2. Kiểm tra Pod trên Node và Event

```bash
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

kubectl get events -A \
  --field-selector involvedObject.kind=Node,involvedObject.name=<node-name> \
  --sort-by=.metadata.creationTimestamp

# Tùy chọn: nếu Metrics API sẵn sàng
kubectl top node <node-name>
```

Đối chiếu Node `Ready`, pressure conditions, taints, Lease và tình trạng các Pod trên Node. Sau đó điền bảng quan sát:

| Dữ liệu | Ví dụ ghi nhận | Cách dùng |
| --- | --- | --- |
| Cluster / Node | `training-cluster / worker-1` | Tránh nhầm hạ tầng |
| Node Ready | `True` | Đánh giá tính sẵn sàng |
| Lease renewTime | Mốc UTC gần thời điểm kiểm tra | Đánh giá heartbeat |
| Memory/Disk/PIDPressure | `False / False / False` | Xác định pressure |
| Allocatable / allocated requests | `3.5 CPU / 3.1 CPU` | Đánh giá khả năng scheduling |
| Taints / unschedulable | `none / false` | Kiểm tra hạn chế đặt Pod |
| Pod/Events đáng chú ý | `0 Pending; no recent warning` | Đối chiếu workload |

Các giá trị trong bảng chỉ là ví dụ, **không phải kết quả thật của cluster**.

### 7.3. Tự phân loại ba mẫu dữ liệu giả lập

| Mẫu | Quan sát | Kết luận ưu tiên |
| --- | --- | --- |
| A | `Ready=Unknown`; Lease ngừng gia hạn; Pod mất readiness | Điều tra mất heartbeat/kết nối và VM/kubelet |
| B | `Ready=False`; Lease mới; `reason` báo runtime chưa sẵn sàng | Điều tra container runtime/CNI/kubelet |
| C | `Ready=True`; Lease mới; Event Pod `Insufficient memory` | Điều tra requests và allocatable/scheduling |

Viết một giả thuyết chính và một bằng chứng cần kiểm tra tiếp cho mỗi mẫu. Đây là bài luyện tư duy khoanh vùng; không cần thao tác làm hỏng Node để tái hiện.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`NotReady` chắc chắn là máy chủ đã tắt” | Có thể là kubelet, mạng, xác thực, runtime hoặc VM; cần Lease và bằng chứng hạ tầng. |
| “`Ready=False` và `Ready=Unknown` giống nhau” | `False` thường có lỗi quan sát được; `Unknown` thường liên quan không còn trạng thái tin cậy từ Node. |
| “`SchedulingDisabled` nghĩa là Node hỏng” | Thường do `spec.unschedulable=true` sau cordon; Node vẫn có thể Ready. |
| “`lastHeartbeatTime` trong Node status cũ nghĩa là mất heartbeat” | Lease có thể được gia hạn thường xuyên hơn; cần đọc cả hai và xét cấu hình cluster. |
| “CPU dùng thấp thì luôn schedule thêm Pod được” | Scheduler dựa vào requests, allocatable và ràng buộc scheduling. |
| “Không có `MemoryPressure=True` thì không thể OOM” | Container vẫn có thể OOM do limit riêng hoặc sự kiện cục bộ. |
| “`kubectl top node` lỗi nghĩa là Node NotReady” | Có thể Metrics API/Metrics Server không hoạt động hoặc thiếu quyền. |
| “Gỡ taint pressure là sửa xong lỗi” | Taint phản ánh điều kiện cần xử lý; gỡ thủ công có thể làm tình hình xấu hơn. |
| “Node Ready trở lại là ứng dụng đã khỏe” | Phải kiểm tra Pod Ready, replica, endpoint và request thực tế. |
| “Drain luôn an toàn cho Node NotReady” | Drain phụ thuộc PDB, Node connectivity, storage và mức độ gián đoạn cho phép. |

## 9. Tóm tắt quy trình vận hành

| Câu hỏi | Điểm kiểm tra |
| --- | --- |
| Cluster có truy cập được không? | `kubectl cluster-info`, `kubectl get nodes` |
| Node đang Ready, False hay Unknown? | `kubectl describe node <node>`, `.status.conditions` |
| Heartbeat còn được cập nhật không? | `kubectl get lease <node> -n kube-node-lease` |
| Có áp lực tài nguyên nào? | `MemoryPressure`, `DiskPressure`, `PIDPressure`, Event, metrics |
| Node còn nhận Pod mới không? | `.spec.unschedulable`, taints, requests, allocatable |
| Workload nào bị ảnh hưởng? | `kubectl get pods -A --field-selector spec.nodeName=<node>` |
| Lỗi tại kubelet, runtime hay CNI? | Kubelet/runtime/CNI logs theo quyền truy cập và nền tảng |
| Sau xử lý đã phục hồi chưa? | Ready/Lease/Pod/replica và đường truy cập dịch vụ thực tế |

Trình tự cần ghi nhớ: **xác nhận phạm vi → đọc Node condition → kiểm tra Lease → đối chiếu pressure/tài nguyên → xem Pod/Events → điều tra kubelet/runtime/network → khắc phục có kiểm soát → xác minh workload**. Dùng chuỗi bằng chứng này giúp tránh xử lý nhầm một vấn đề scheduling thông thường như thể Node đã mất heartbeat.

### Tài liệu Kubernetes chính thức

- [Nodes — Node status, conditions và heartbeats](https://kubernetes.io/docs/concepts/architecture/nodes/)
- [Node-pressure eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)
- [Reserve compute resources for system daemons](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/)
- [Safely drain a node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/)
- [Debugging Kubernetes nodes with crictl](https://kubernetes.io/docs/tasks/debug/debug-cluster/crictl/)
