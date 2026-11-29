# Node-pressure eviction, ngưỡng tài nguyên và thứ tự loại bỏ Pod

## Mục tiêu

Trong chương **Vận hành node**, Kubernetes phải duy trì tài nguyên tối thiểu cho hệ điều hành, kubelet, container runtime và các Pod quan trọng. Khi bộ nhớ, dung lượng đĩa, inode hoặc số PID khả dụng xuống quá thấp, kubelet có thể **thu hồi tài nguyên** và **chấm dứt một số Pod** để Node tiếp tục hoạt động. Cơ chế này gọi là **node-pressure eviction**.

Sau bài này, bạn có thể:

- Phân biệt node-pressure eviction với `OOMKilled`, lỗi scheduling và eviction tự nguyện khi `kubectl drain`.
- Đọc tín hiệu `memory.available`, `nodefs.available`, `imagefs.available`, `pid.available` và các Node condition tương ứng.
- Giải thích ngưỡng **soft**, **hard**, thời gian grace, hành động dọn dẹp trước eviction và độ trễ cập nhật Node condition.
- Hiểu **cách kubelet xếp hạng Pod để eviction**, vai trò của requests, Priority và QoS, tránh suy luận theo một thứ tự QoS cứng.
- Khoanh vùng Pod bị `Evicted` từ Event, Node condition, `describe`, requests/limits, local ephemeral storage và kubelet log.
- Đề xuất điều chỉnh cấu hình workload và vận hành Node theo nguyên tắc trạng thái mong muốn, hạn chế gián đoạn và bảo vệ dữ liệu.

Đây là một phần của phạm vi Kubernetes rộng hơn: scheduling, storage, autoscaling, giám sát và xử lý sự cố workload trên cluster an toàn.

## 1. Vì sao Kubernetes cần node-pressure eviction?

Scheduler quyết định có đặt Pod mới lên Node hay không dựa trên `requests`, `allocatable` và các ràng buộc scheduling. Sau khi Pod chạy, **mức sử dụng thực tế** có thể thay đổi: ứng dụng tiêu thụ nhiều bộ nhớ hơn request, image và log lấp đầy disk, hoặc tiến trình tạo quá nhiều PID. Hệ điều hành và container runtime cũng sử dụng tài nguyên ngoài phần requests của các Pod.

```mermaid
flowchart TD
    A["Node: memory / filesystem / PID"] --> B["kubelet theo dõi tín hiệu khả dụng"]
    B --> C{"Đã vượt ngưỡng eviction?"}
    C -- "Chưa" --> D["Tiếp tục giám sát"]
    C -- "Rồi" --> E["Thử thu hồi tài nguyên ở mức Node<br/>theo tín hiệu và filesystem"]
    E --> F{"Áp lực được giải quyết?"}
    F -- "Có" --> D
    F -- "Chưa" --> G["Chọn Pod theo quy tắc xếp hạng"]
    G --> H["Chấm dứt Pod, cập nhật trạng thái"]
    H --> I["Controller có thể tạo Pod thay thế<br/>nếu đủ điều kiện"]
```

Node-pressure eviction là biện pháp bảo vệ Node trước áp lực tài nguyên. Nó **không bảo đảm không có gián đoạn**: một ứng dụng có một replica hoặc không đủ capacity thay thế có thể mất khả dụng. Kubelet có thể phải evict Pod ưu tiên cao khi tài nguyên quá thiếu và không còn lựa chọn khác.

### Bốn khái niệm cần phân biệt

| Khái niệm | Cơ chế | Hệ quả cần nhớ |
| --- | --- | --- |
| **Scheduling dựa trên requests** | Scheduler so khớp requests với tài nguyên allocatable trên Node | Có thể `Pending` với `Insufficient memory` dù CPU/RAM đang dùng tức thời thấp; chưa phải eviction |
| **Node-pressure eviction** | Kubelet phát hiện ngưỡng tài nguyên Node bị vượt, cố thu hồi rồi chấm dứt Pod khi cần | Pod thường có `status.reason=Evicted` và phase `Failed`; controller có thể tạo Pod mới |
| **Container OOMKilled** | Cgroup/container vượt giới hạn memory, hoặc cơ chế OOM ở kernel can thiệp | Container có thể `lastState.terminated.reason=OOMKilled` và restart trong **cùng Pod**, tùy restart policy |
| **Eviction tự nguyện qua Eviction API** | Thường do `kubectl drain`, có xét PodDisruptionBudget (PDB) | Khác với node-pressure eviction; không dùng PDB để bảo đảm chống hỏng Node |

Một container có thể `OOMKilled` ngay cả khi Node không báo `MemoryPressure=True` vì container vượt **memory limit riêng**. Ngược lại, kubelet có thể evict Pod do Node thiếu memory dù container chưa vượt limit của chính nó.

## 2. Các tín hiệu eviction và Node condition

Kubelet theo dõi các **eviction signal** thể hiện phần tài nguyên còn khả dụng. Tên signal có thể thay đổi theo hỗ trợ của phiên bản Kubernetes, loại runtime và bố trí filesystem.

| Eviction signal | Diễn giải | Node condition thường liên quan |
| --- | --- | --- |
| `memory.available` | Bộ nhớ Node mà kubelet tính là còn khả dụng theo nguồn thống kê của nó | `MemoryPressure` |
| `nodefs.available` | Dung lượng trống của filesystem chính mà kubelet nhận diện là `nodefs` | `DiskPressure` |
| `nodefs.inodesFree` | Số inode trống trên `nodefs` | `DiskPressure` |
| `imagefs.available` | Dung lượng trống ở filesystem chứa image, khi Node có `imagefs` riêng | `DiskPressure` |
| `imagefs.inodesFree` | Số inode trống ở `imagefs` (nếu hỗ trợ) | `DiskPressure` |
| `pid.available` | Số PID còn khả dụng theo thống kê của kubelet | `PIDPressure` |
| Các signal `containerfs.*` trên cấu hình hỗ trợ | Theo dõi filesystem chứa writable layers, khi runtime và phiên bản cluster hỗ trợ tách riêng | `DiskPressure` |

**CPU cao không có Node condition chuẩn tên `CPUPressure` và không có eviction signal `cpu.available` tương đương.** CPU sử dụng cao có thể gây chậm, throttling hoặc làm kubelet phản hồi kém; thiếu CPU request khả dụng gây lỗi scheduling, nhưng không tự tạo node-pressure eviction dựa trên CPU signal.

### Tại sao `memory.available` không đồng nhất với cột “free”?

Kubelet ước lượng phần bộ nhớ thực sự có thể cấp phát/thu hồi theo thống kê của runtime và kernel, thường từ dữ liệu cgroup và working set. Nó không chỉ lấy số `MemFree` của hệ điều hành. Vì thế số hiển thị trên `free -m`, dashboard và `kubectl top node` có thể khác nhau.

- Metrics Server cung cấp dữ liệu dùng cho `kubectl top` khi khả dụng, có thể lấy mẫu trễ và không thể thay thế việc đọc eviction signal nội bộ của kubelet.
- Memory cache có thể được kernel thu hồi nên không phải mọi byte sử dụng đều là áp lực không thể giải phóng.
- Bộ nhớ của tiến trình hệ thống, kubelet, runtime và Pod đều ảnh hưởng Node, trong khi `requests` chỉ là lượng tài nguyên khai báo để scheduler quyết định vị trí đặt Pod.

Khi điều tra eviction, nên đối chiếu nhiều nguồn; không kết luận từ một giá trị % CPU/RAM trên dashboard.

### DiskPressure có thể do byte **hoặc inode**

Node có thể còn dung lượng theo GB nhưng hết inode vì quá nhiều file nhỏ. Cũng có thể `nodefs` đầy do log/`emptyDir`, hoặc `imagefs` đầy vì image và writable layers, tùy bố trí filesystem.

Nguồn sử dụng disk/ephemeral storage gồm container logs, writable layers, `emptyDir` và các dữ liệu cục bộ được kubelet/runtime quản lý. Một Pod vượt **ephemeral-storage limit riêng** cũng có thể bị evict ngay cả khi toàn Node chưa vượt ngưỡng DiskPressure; cần phân biệt hai cơ chế bằng thông báo `reason/message`.

## 3. Ngưỡng soft và hard hoạt động ra sao?

Eviction threshold so sánh signal còn khả dụng với giá trị giới hạn. Khi signal giảm **xuống dưới** threshold, kubelet xét các bước thu hồi tài nguyên.

### 3.1. Hard eviction threshold

**Hard threshold** là ngưỡng cần phản ứng tức thời khi đạt điều kiện, không phải chờ đủ thời gian soft grace. Kubelet sẽ cố thu hồi nguồn lực ở mức Node, rồi có thể chọn Pod eviction nếu vẫn không giải quyết được. Hard eviction thường không chờ thời gian chấm dứt ứng dụng bình thường, vì mục tiêu là tránh Node mất khả năng hoạt động.

Ví dụ ngưỡng minh họa:

```yaml
evictionHard:
  memory.available: "500Mi"
  nodefs.available: "10%"
  nodefs.inodesFree: "5%"
  imagefs.available: "15%"
```

Trong ví dụ này, `memory.available` dưới 500 MiB là một điều kiện hard pressure; `nodefs.available` thấp hơn 10% dung lượng filesystem mà kubelet theo dõi cũng là hard pressure.

Đây là **trích đoạn cấu hình minh họa của kubelet**, không phải manifest Pod/Deployment để áp dụng bằng `kubectl apply`. Các ngưỡng hiện hành có thể khác giữa các cluster. Việc thay cấu hình kubelet là công việc quản trị Node và có thể làm thay đổi hành vi eviction của cả Node.

### 3.2. Soft eviction threshold

**Soft threshold** cần được vi phạm liên tục đủ thời gian grace mới đủ điều kiện tạo eviction. Nếu tài nguyên phục hồi trước khi hết khoảng grace, kubelet có thể tránh chấm dứt Pod. Cấu hình minh họa:

```yaml
evictionSoft:
  memory.available: "1Gi"
  nodefs.available: "15%"
evictionSoftGracePeriod:
  memory.available: "1m30s"
  nodefs.available: "2m"
evictionMaxPodGracePeriod: 30
```

Ý nghĩa:

- Nếu memory khả dụng xuống dưới 1 GiB **liên tục ít nhất 1 phút 30 giây**, soft threshold đủ điều kiện phản ứng.
- Nếu `nodefs.available` dưới 15% liên tục 2 phút, soft threshold về disk đủ điều kiện.
- `evictionMaxPodGracePeriod` giới hạn grace khi kubelet chấm dứt Pod do **soft eviction**, không phải thời gian chờ trước khi soft threshold kích hoạt.

Nếu dùng hard và soft cùng lúc, hard threshold vẫn có thể xảy ra trước thời điểm hết soft grace.

**Lưu ý khi cấu hình:** Một số phiên bản/cấu hình kubelet có cơ chế quản lý việc hợp nhất các ngưỡng hard mặc định. Sao chép một `evictionHard` không đầy đủ có thể vô tình ảnh hưởng những ngưỡng còn lại. Chỉ thay đổi sau khi kiểm tra tài liệu phiên bản, cấu hình kubelet hiện hành và cơ chế quản lý Node của nền tảng.

### 3.3. Minimum reclaim và trạng thái pressure

Kubelet có thể dùng `evictionMinimumReclaim` để thu hồi **nhiều hơn mức vừa đủ vượt lại ngưỡng**, giảm vòng lặp evict liên tục khi tài nguyên dao động quanh threshold. Ví dụ minh họa:

```yaml
evictionMinimumReclaim:
  memory.available: "200Mi"
  nodefs.available: "1Gi"
```

Tương tự, cơ chế chống dao động condition, chẳng hạn `evictionPressureTransitionPeriod`, có thể giữ Node condition ở trạng thái pressure trong một khoảng thời gian trước khi chuyển về bình thường. Vì vậy **pressure condition có thể chưa hết ngay** sau khi số liệu tức thời cải thiện.

Không nên lấy số phút trong ví dụ làm tham số chuẩn cho mọi cluster. Giá trị phù hợp phụ thuộc RAM, disk layout, số Pod, tốc độ tăng log, ứng dụng và chính sách quản trị Node.

## 4. Kubelet làm gì trước khi evict Pod?

Kubelet có thể thử **node-level resource reclaim** trước khi chấm dứt Pod, tùy signal và bố trí filesystem:

1. Nhận diện signal vượt ngưỡng và kiểm tra khoảng grace nếu là soft threshold.
2. Thử dọn nguồn tài nguyên phù hợp, ví dụ container/image không còn cần thiết; hiệu quả tùy cấu hình garbage collection và filesystem.
3. Đo lại mức pressure.
4. Nếu vẫn quá ngưỡng, đánh giá các Pod đang chạy để chọn ứng viên eviction.
5. Chấm dứt Pod được chọn, ghi nhận trạng thái/Event và tiếp tục đánh giá xem Node đã phục hồi chưa.

```mermaid
flowchart TB
    S["Eviction signal vượt ngưỡng"] --> H{"Ngưỡng hard?"}
    H -- "Không" --> G{"Soft grace đã đủ?"}
    G -- "Chưa" --> W["Tiếp tục quan sát"]
    G -- "Rồi" --> R["Thử node-level reclaim"]
    H -- "Có" --> R
    R --> E{"Tài nguyên đã đủ?"}
    E -- "Có" --> O["Tiếp tục vận hành"]
    E -- "Chưa" --> P["Xếp hạng Pod ứng viên"]
    P --> K["Evict Pod theo thứ tự phù hợp"]
    K --> V["Cập nhật Pod/Event;<br/>controller xử lý replica"]
```

Với lỗi disk, cơ chế reclaim có thể khác đáng kể giữa Node dùng chung một filesystem và Node có `imagefs` riêng hoặc `containerfs`. Không giả định image garbage collection sẽ giải quyết mọi tình huống DiskPressure: filesystem đầy vì `emptyDir` hay log ứng dụng có thể cần xử lý nguồn tăng trưởng thực tế.

Một số điều kiện làm eviction không giải quyết được ngay: Pod quan trọng hoặc static Pod cần duy trì, runtime không thể dọn dữ liệu, filesystem bị lỗi I/O, Pod không dừng, hoặc resource usage quá lớn ngoài phần có thể thu hồi. Khi đó Node có thể tiếp tục Pressure/NotReady.

## 5. Kubelet quyết định evict Pod nào trước?

Đây là điểm dễ bị hiểu sai nhất. **QoS ảnh hưởng khả năng bị eviction, nhưng không có quy tắc tuyệt đối “BestEffort trước, Burstable sau, Guaranteed cuối” độc lập với các yếu tố khác.**

Khi xếp hạng Pod ứng viên vì node pressure, kubelet xét các yếu tố chính:

1. **Pod đang dùng vượt requests tương ứng với tài nguyên bị pressure hay chưa?** Pod dùng vượt request thường bị xếp trước nhóm chưa vượt request.
2. **Pod Priority**: trong nhóm xét tương ứng, Pod có Priority thấp hơn thường bị evict trước.
3. **Mức sử dụng tài nguyên so với requests**: giúp phân biệt ứng viên khi các yếu tố trước bằng nhau; quy tắc cụ thể phụ thuộc signal (memory, filesystem, PID) và khả năng đo sử dụng.

Kubelet không đơn giản sắp xếp theo một nhãn QoS duy nhất. Với disk pressure, nó còn xét cách filesystem phân chia và thành phần sử dụng local ephemeral storage. Với PID pressure, dữ liệu requests không có cùng ngữ nghĩa như memory. Thứ tự cụ thể vì vậy phải được kiểm chứng trên phiên bản/cấu hình thực tế.

### 5.1. QoS có ý nghĩa gì?

| QoS | Điều kiện điển hình | Tác động trong thực tế |
| --- | --- | --- |
| `BestEffort` | Không khai báo CPU/memory requests hoặc limits cho các container | Requests CPU/memory coi như 0; sử dụng tài nguyên thực thường vượt request, dễ rơi vào nhóm ứng viên eviction |
| `Burstable` | Có requests/limits CPU/memory nhưng không thỏa điều kiện Guaranteed | Pod dùng vượt request có thể bị xếp trước Pod không vượt request, tùy Priority và tài nguyên bị pressure |
| `Guaranteed` | Mỗi container có CPU và memory request/limit phù hợp, bằng nhau cho từng tài nguyên | Thường ít rủi ro memory-pressure eviction hơn, nhưng **không miễn nhiễm** trước pressure hoặc lỗi Node |

Một Pod `Guaranteed` vẫn có thể bị evict khi Node không còn lựa chọn an toàn hoặc tài nguyên ngoài phần requests (ví dụ disk/PID) bị thiếu. `priorityClassName` và Priority của Pod cũng có vai trò; Priority cao **không phải bảo hiểm tuyệt đối**.

Kiểm tra QoS và Priority của Pod:

```bash
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{.status.qosClass}{" QoS; priority="}{.spec.priority}{"\n"}'

kubectl get pod <pod-name> -n <namespace> -o yaml
```

### 5.2. Ví dụ xếp hạng về memory: cần nhìn đủ ba yếu tố

Giả sử Node đang thiếu memory, và dữ liệu giả định như sau:

| Pod | Memory request | Đang dùng | Usage vượt request? | Priority |
| --- | ---: | ---: | --- | ---: |
| `batch-a` | 200 MiB | 700 MiB | Có, vượt 500 MiB | 0 |
| `api-b` | 500 MiB | 650 MiB | Có, vượt 150 MiB | 1000 |
| `critical-c` | 1 GiB | 850 MiB | Không | 500 |
| `worker-d` | 300 MiB | 250 MiB | Không | 0 |

Trong điều kiện memory pressure và các tín hiệu khác không can thiệp:

- `batch-a` và `api-b` đang vượt memory requests, nên được đánh giá trong nhóm có khả năng bị evict trước nhóm chưa vượt requests.
- Trong nhóm cùng vượt requests, Priority thấp của `batch-a` khiến nó thường bị chọn trước `api-b`, dù cả hai có mức vượt requests khác nhau.
- `critical-c` chưa vượt request; dù Priority 500 thấp hơn Priority 1000 của `api-b`, không thể chỉ so hai giá trị Priority mà kết luận `critical-c` sẽ bị evict trước.
- Nếu đã evict các Pod vượt requests mà Node vẫn nguy cấp, kubelet có thể tiếp tục evict Pod chưa vượt requests; **không có Pod bất khả xâm phạm**.

Đây là mô hình giúp suy luận **các tiêu chí xếp hạng**, không phải cam kết kết quả bit-for-bit của mọi phiên bản kubelet. Hành vi còn phụ thuộc phần memory dùng thực tế tại thời điểm eviction, hệ thống Node, signal bị vượt và cách đo tài nguyên.

### 5.3. Requests không phải khóa chặn mức dùng

`requests.memory` là lượng đặt trước để scheduler tính capacity và để các thuật toán liên quan đánh giá; nó không tự giới hạn tiến trình ở mức request. `limits.memory` giới hạn container ở runtime/cgroup, có thể dẫn tới `OOMKilled` khi vượt.

Ví dụ:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-example
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "100m"
          memory: "256Mi"
        limits:
          cpu: "500m"
          memory: "768Mi"
```

Pod này có thể dùng memory cao hơn 256 MiB trong giới hạn 768 MiB nếu Node còn tài nguyên. Khi Node thiếu memory, mức dùng vượt request là một yếu tố ảnh hưởng eviction. Khi container vượt memory limit 768 MiB, có thể xảy ra `OOMKilled` ngay cả khi Node chưa MemoryPressure.

**Chú ý:** Khi Pod có nhiều container, Kubernetes tính requests/limits và QoS theo quy tắc của Pod, bao gồm cách tính init container và các tính năng sidecar tương ứng; không luôn lấy số của một container để kết luận QoS cả Pod.

## 6. Node-pressure eviction tác động thế nào đến controller và dịch vụ?

Một Pod bị evict do Node pressure thường chuyển sang phase `Failed` với `status.reason=Evicted` và có thông điệp liên quan tài nguyên thiếu. Pod đó không “restart lại” như một container vừa crash trong Pod cũ. Controller như Deployment/ReplicaSet có thể tạo **Pod mới** để giữ số replica mong muốn.

```mermaid
flowchart LR
    N["Node bị pressure"] --> E["Kubelet evict Pod A"]
    E --> S["Pod A: Failed / Evicted"]
    S --> D["ReplicaSet/Deployment<br/>nhận thấy thiếu replica"]
    D --> P["Tạo Pod B"]
    P --> Q{"Scheduler tìm được Node<br/>đủ tài nguyên và policy?"}
    Q -- "Có" --> R["Pod B khởi động, Ready"]
    Q -- "Không" --> W["Pod B Pending;<br/>cần xử lý capacity/constraint"]
```

Eviction không bảo đảm replacement thành công:

- Scheduler có thể không tìm được Node đủ `allocatable`, vì các Node khác cũng bị pressure hoặc có taint.
- Pod có ràng buộc node/zone/affinity hoặc PVC zonal; Pod mới không thể đặt tùy ý.
- Pod khởi động lại có thể phải pull image, mount volume và chờ readiness; trong thời gian đó số backend phục vụ giảm.
- HPA có thể mở rộng replica theo metrics nhưng không giải quyết tức thời thiếu tài nguyên ở Node group. Cluster autoscaler (nếu có) cũng cần thời gian cấp Node.

`MemoryPressure`, `DiskPressure` hoặc `PIDPressure` có thể dẫn đến taint có effect `NoSchedule` để tránh nhận thêm Pod không phù hợp, tùy cơ chế Kubernetes. **Taint scheduling khác với eviction**: một Pod mới bị từ chối đặt lịch không đồng nghĩa một Pod đang chạy đã bị evict.

### PodDisruptionBudget có ngăn node-pressure eviction không?

**Không.** PDB áp dụng chủ yếu cho **gián đoạn tự nguyện** qua Eviction API, chẳng hạn khi `kubectl drain`. Node-pressure eviction là phản ứng bảo vệ Node với tài nguyên cạn kiệt; kubelet có thể evict Pod bất chấp `minAvailable` hoặc `maxUnavailable` của PDB.

PDB vẫn hữu ích trong bảo trì chủ động, nhưng khả dụng trước node pressure cần thêm replica, phân tán Node, requests/limits hợp lý, capacity dự phòng, giám sát và storage phù hợp.

## 7. Phân biệt nguyên nhân theo triệu chứng

| Quan sát | Cần kiểm tra trước | Kết luận cần tránh |
| --- | --- | --- |
| Pod `Failed`, `Reason: Evicted`, message nói thiếu memory | Node `MemoryPressure`, Pod requests/usage, Event, kubelet log | Không tự coi là bug memory leak của chính Pod bị evict |
| Container `Last State: OOMKilled`, `Restart Count` tăng | Memory limit, ứng dụng, container logs, cgroup | Không tự coi là node-pressure eviction |
| Pod `Pending`, `FailedScheduling: Insufficient memory` | Node allocatable, requests, taints, affinity | Không tự coi Pod đã bị eviction |
| Node `DiskPressure=True` | `nodefs/imagefs`, inode, log, images, `emptyDir` | Không chỉ nhìn dung lượng `/` rồi kết luận disk còn đủ |
| Pod báo vượt `ephemeral-storage` limit riêng | `resources.limits.ephemeral-storage`, logs, writable layer, `emptyDir` | Không mặc định toàn Node DiskPressure |
| `kubectl top node` không trả dữ liệu | Metrics API, quyền, Metrics Server | Không kết luận Node mất heartbeat |
| Pod `Evicted` vẫn còn trong `kubectl get pods` | Phase/Reason và owner controller | Không giả định Pod còn chạy và tiêu thụ tài nguyên như trước |

Kubelet cũng có thể gặp **system OOM**: kernel OOM killer chấm dứt tiến trình khi áp lực tăng quá nhanh hoặc không được eviction manager xử lý kịp. Đây là tình huống khác với quyết định xếp hạng Pod có kiểm soát của kubelet. Cần xem kernel/kubelet logs theo quyền truy cập để phân biệt.

## 8. Quy trình chẩn đoán thực tế

Giả sử Deployment `billing-worker` mất replica trong namespace `payments` và Pod cũ có `Reason: Evicted`. Các tên chỉ dùng minh họa; thay bằng tên cluster của bạn.

### Bước 1 — Xác nhận cluster, namespace, Pod và thời điểm

```bash
kubectl config current-context
kubectl get nodes -o wide

kubectl get deployment billing-worker -n payments
kubectl get pods -n payments -o wide
kubectl get events -n payments --sort-by=.metadata.creationTimestamp
```

Đọc Event và timestamp để xác định Node bị ảnh hưởng. Event có thể được gộp hoặc hết hạn lưu; kết quả trống không chứng minh chưa từng có eviction.

### Bước 2 — Xem Pod bị evict và controller quản lý

```bash
kubectl describe pod <evicted-pod> -n payments

kubectl get pod <evicted-pod> -n payments \
  -o jsonpath='{.status.phase}{" / "}{.status.reason}{" / "}{.status.message}{"\n"}'

kubectl get pod <evicted-pod> -n payments \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl get pod <evicted-pod> -n payments \
  -o jsonpath='{range .metadata.ownerReferences[*]}{.kind}{"/"}{.name}{"\n"}{end}'
```

Pod do Deployment tạo thường có owner trực tiếp là ReplicaSet, sau đó ReplicaSet có owner Deployment. Việc sửa tài nguyên nên bắt đầu từ **controller template và cấu hình nguồn**, không phải sửa Pod terminal đã bị evict.

Để liệt kê reason nhiều Pod một cách chỉ đọc:

```bash
kubectl get pods -n payments \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.phase}{"\t"}{.status.reason}{"\n"}{end}'
```

Không dùng `--field-selector status.reason=Evicted` như giả định tất cả API server hỗ trợ field selector đó; nếu cần lọc tự động, hãy lọc JSON trả về bằng công cụ thích hợp.

### Bước 3 — Đọc Node condition, Event và taint

```bash
kubectl describe node <node-name>

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"\t"}{.status}{"\t"}{.reason}{"\t"}{.message}{"\n"}{end}'

kubectl get node <node-name> \
  -o jsonpath='{range .spec.taints[*]}{.key}{":"}{.effect}{"\t"}{.value}{"\n"}{end}'
```

Quan sát `MemoryPressure`, `DiskPressure`, `PIDPressure`, thời gian transition, Allocatable và phần **Allocated resources** của `describe node`.

Một Node có thể trở về `MemoryPressure=False` sau khi evict và thu hồi đủ tài nguyên. Để xác định nguyên nhân sự cố trước đó, phải đối chiếu Pod message, Event, metrics lịch sử và kubelet log. Đừng bác bỏ eviction vì condition hiện tại đã `False`.

### Bước 4 — So sánh requests với sử dụng

```bash
kubectl get pod <replacement-pod> -n payments -o yaml
kubectl describe node <node-name>

# Chỉ có số liệu khi Metrics API khả dụng
kubectl top node <node-name>
kubectl top pods -A --containers
```

Nếu Pod cũ đã terminal, metrics tức thời có thể không còn. Các dashboard có lưu lịch sử sẽ hữu ích hơn để biết thời điểm trước eviction. Với memory, đừng lấy `kubectl top` thay cho eviction signal nội bộ.

Kiểm tra tài nguyên local ephemeral storage trong Pod:

```bash
kubectl get pod <replacement-pod> -n payments \
  -o jsonpath='{range .spec.containers[*]}{.name}{" requests="}{.resources.requests.ephemeral-storage}{" limits="}{.resources.limits.ephemeral-storage}{"\n"}{end}'
```

Đối chiếu thêm `emptyDir`, log, writable layers, PVC và cách runtime bố trí filesystem nếu vấn đề liên quan DiskPressure.

### Bước 5 — Kiểm tra kubelet/runtime log nếu có quyền Node

Các lệnh dưới chỉ phù hợp trên Linux dùng systemd và khi bạn được cấp quyền truy cập Node:

```bash
sudo journalctl -u kubelet --since "60 minutes ago" --no-pager
sudo systemctl status kubelet --no-pager

# Chỉ đọc filesystem và inode
df -h
df -i
```

Tìm thông báo về eviction thresholds, `eviction manager`, memory/disk pressure, image garbage collection, volume/log growth hoặc lỗi runtime. Trên managed Kubernetes, log kubelet/node có thể được gửi đến nền tảng giám sát riêng; không giả định luôn SSH được Node hoặc có `journalctl`.

Nếu phải kiểm tra thư mục tiêu thụ disk, dùng công cụ có quyền và theo chính sách hạ tầng. Không xóa trực tiếp file trong `/var/lib/kubelet`, container runtime, volume hoặc log đang mở mà không hiểu hệ quả.

### Bước 6 — Kiểm tra mức ảnh hưởng và phục hồi

```bash
kubectl get deployment billing-worker -n payments
kubectl describe deployment billing-worker -n payments
kubectl get pods -n payments -o wide

kubectl rollout status deployment/billing-worker \
  -n payments --timeout=90s
```

Xem Pod replacement được đặt trên Node nào, có `Ready=True` không, có tiếp tục `Evicted` không và Deployment đạt đủ `availableReplicas` chưa. Nếu ứng dụng phục vụ request, kiểm tra Service/EndpointSlice và tỷ lệ lỗi hoặc latency của người dùng. Node `Pressure=False` không đồng nghĩa workload đã trở lại khỏe hoàn toàn.

## 9. Ví dụ quyết định: MemoryPressure hay DiskPressure?

### Tình huống A — MemoryPressure và nhiều Pod vượt memory request

Node có 8 GiB RAM, một phần dành cho hệ thống. Ba Pod đang chạy; một Pod batch có memory request 128 MiB nhưng dùng gần 2 GiB, Pod API request 1 GiB nhưng dùng 1,2 GiB, Pod quan trọng khác đang dùng dưới request. Node `MemoryPressure=True`, kubelet ghi nhận `Evicted` trên Pod batch.

Hướng phân tích:

1. Kiểm tra message `Evicted` và sự tương ứng với Node `MemoryPressure` vào thời điểm đó.
2. Xem Pod Priority và usage/request; Pod batch vượt request đáng kể có thể là ứng viên được xếp sớm, nhưng không dựa duy nhất vào lượng vượt.
3. Tìm nguyên nhân dùng RAM tăng: batch concurrency, cache, data cardinality, memory leak hoặc cấu hình request thấp.
4. Đặt requests phù hợp mức chạy bình thường, giới hạn memory và capacity dự phòng hợp lý; cân nhắc tách batch khỏi workload nhạy latency.
5. Xác minh Pod thay thế không lặp eviction.

**Không mặc định “tăng limit memory” sẽ xử lý NodePressure.** Nếu Node không đủ RAM thực, tăng limit có thể cho phép Pod dùng nhiều hơn và làm pressure nặng thêm.

### Tình huống B — DiskPressure khi app ghi log vô hạn

Node có log ứng dụng tạo hàng chục GB, `nodefs.available` giảm nhanh và xuất hiện `DiskPressure=True`. Kubelet dọn các đối tượng có thể thu hồi, nhưng dung lượng vẫn thiếu và Pod bị evict.

Hướng phân tích:

1. Xác định chính xác filesystem đang pressure: `nodefs`, `imagefs` hoặc `containerfs` nếu có.
2. Đối chiếu byte và inode; xác định log, image hoặc `emptyDir` tăng bất thường.
3. Kiểm tra log rotation của kubelet/runtime, limit ephemeral storage và chính sách ghi log của ứng dụng.
4. Xử lý nguồn tăng trưởng, dung lượng Node và giám sát cảnh báo trước khi đạt threshold.
5. Không xóa tùy tiện log/volume của workload đang chạy; việc xóa file mở có thể không giải phóng dung lượng ngay và làm mất bằng chứng.

### Tình huống C — Container `OOMKilled` nhưng không có NodePressure

Pod API request 512 MiB, limit 768 MiB; container dùng vượt limit và bị `OOMKilled` rồi restart. Node vẫn `MemoryPressure=False`, không có Pod `Evicted`.

Lúc này ưu tiên xem app memory profile, limit, traffic và log container trước, không điều chỉnh eviction threshold của kubelet. Hai cơ chế cùng liên quan memory nhưng điểm điều khiển và giải pháp khác nhau.

## 10. Bài thực hành an toàn: điều tra giả lập, không gây pressure

Bài lab này chỉ dùng lệnh **đọc**, phù hợp với cluster học tập hoặc môi trường đã cấp quyền quan sát. Không thực hiện stress memory/disk, không tắt kubelet, không thay threshold và không làm hỏng Node.

### 10.1. Thu thập thông tin Node và các Pod

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node <node-name>

kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> -o wide

kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{"; "}{.reason}{"\n"}{end}'
```

Nếu có quyền xem metrics:

```bash
kubectl top node <node-name>
kubectl top pods -A --containers
```

Lưu ý: metrics không bao phủ tất cả nguồn dùng tài nguyên của Node và không đồng nghĩa eviction signal mà kubelet đo.

### 10.2. Quan sát Pod terminal và Event

```bash
kubectl get pods -A \
  -o jsonpath='{range .items[*]}{.metadata.namespace}{"/"}{.metadata.name}{"\t"}{.status.phase}{"\t"}{.status.reason}{"\n"}{end}'

kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Nếu không có Pod `Evicted`, dùng tình huống giả lập ở phần dưới. Event có thể bị dọn khi hết thời gian lưu, không phải nguồn lịch sử dài hạn.

### 10.3. Bài tập suy luận thứ tự eviction

Giả định Node vừa chạm **memory hard threshold** và đã thử reclaim nhưng chưa đủ. Có các Pod:

| Pod | Priority | Request memory | Usage memory | Vượt request? |
| --- | ---: | ---: | ---: | --- |
| `batch-low` | 0 | 100 MiB | 800 MiB | Có |
| `api-medium` | 500 | 500 MiB | 650 MiB | Có |
| `report-low` | 0 | 400 MiB | 350 MiB | Không |
| `critical-high` | 100000 | 1 GiB | 900 MiB | Không |

Hãy trả lời:

1. Pod nào thuộc nhóm usage **vượt** memory request?
2. Trong nhóm đó, Priority nào thấp hơn?
3. Vì sao không thể chọn `report-low` chỉ vì Priority bằng 0 với `batch-low`?
4. Kubelet có phải luôn chấm dứt tất cả các Pod trong bảng không?
5. Nếu Pod `critical-high` đã ở dưới request nhưng Node vẫn nguy cấp sau khi evict các Pod khác, có thể khẳng định nó không bao giờ bị evict không?

**Hướng đối chiếu:** `batch-low` và `api-medium` vượt request; trong hai Pod này `batch-low` có Priority thấp hơn. `report-low` chưa vượt request nên không được xếp trong cùng nhóm dựa chỉ trên Priority. Kubelet dừng việc evict khi đã giải tỏa đủ pressure; Pod Priority cao/không vượt requests không được bảo đảm miễn nhiễm nếu tình trạng Node xấu hơn. Đây là bài tập về quy tắc chọn, không phải mô phỏng từng dòng thuật toán của một bản kubelet cụ thể.

### 10.4. Lập bảng bằng chứng từ hệ thống thật

| Mục cần ghi | Giá trị quan sát | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Cluster, Node, thời gian UTC | Điền từ context/Node/Event | Có cùng thời gian và đúng cluster? |
| Node conditions | Memory/Disk/PIDPressure | Điều kiện nào chuyển trạng thái, khi nào? |
| Eviction signal nghi ngờ | memory/nodefs/imagefs/pid | Có bằng chứng từ kubelet/metrics? |
| Pod/namespace | Pod bị Evicted hoặc bị ảnh hưởng | Pod thuộc controller nào? |
| Requests/limits, Priority, QoS | Điền từ Pod spec/status | Usage vượt request? |
| Node Allocatable / Allocated resources | Điền từ describe node | Có quá tải do requests hoặc actual usage? |
| Event/Pod reason/message | Trích đoạn đã che dữ liệu nhạy cảm | Eviction hay OOMKilled? |
| Tình trạng Pod thay thế | Pending/Ready và Node mới | Đã phục hồi mức khả dụng mong muốn? |

Không chia sẻ Secret/token, dữ liệu khách hàng hoặc toàn bộ log chứa thông tin nhạy cảm trong báo cáo sự cố.

## 11. Hướng phòng ngừa và khắc phục an toàn

| Nhóm biện pháp | Hành động có căn cứ | Đánh đổi cần chú ý |
| --- | --- | --- |
| **Requests/limits** | Đặt memory request theo nhu cầu thực tế, limit có kiểm chứng; thêm ephemeral-storage requests/limits khi phù hợp | Request quá cao làm Pod Pending, quá thấp làm Node overcommit |
| **PriorityClass** | Dành Priority cao cho workload thực sự quan trọng theo chính sách | Priority cao không chống hoàn toàn eviction; lạm dụng làm giảm công bằng |
| **Phân tán workload** | Trải replica qua Node/zone, dùng topology spread phù hợp | Constraint cứng có thể chặn scheduling khi thiếu Node |
| **Capacity dự phòng** | Duy trì headroom CPU/RAM/disk/PID và khả năng mở rộng Node | Chi phí, thời gian autoscaler cấp máy không bằng 0 |
| **Disk & logs** | Log rotation, giới hạn log, giám sát disk/inodes, kiểm soát `emptyDir` và image cache | Xử lý sai có thể mất log/bằng chứng hoặc dữ liệu tạm |
| **Ứng dụng** | Sửa memory leak, kiểm soát concurrency/cache, shutdown/retry/readiness hợp lý | Cần đo và kiểm thử theo tải thật |
| **Kubelet thresholds** | Rà soát soft/hard/grace/min reclaim theo tài liệu phiên bản và baseline hệ thống | Chỉnh ngưỡng thiếu đánh giá có thể tăng gián đoạn hoặc gây lỗi Node |
| **Giám sát và cảnh báo** | Cảnh báo trước ngưỡng Disk/Memory/PID pressure, theo dõi Pod Evicted và replica Ready | Tránh alert chỉ dựa một mẫu metrics nhiễu |

Đừng xử lý NodePressure bằng cách **xóa các Pod ngẫu nhiên, gỡ mọi taint, đặt limit vô hạn hoặc tắt eviction**. Cần xác định nguồn thiếu tài nguyên, bảo vệ capacity cho thành phần hệ thống và giữ đủ replica của dịch vụ quan trọng.

Nếu phải thao tác bảo trì Node, sử dụng quy trình `cordon`/`drain` được cấp quyền và kiểm tra PDB, local data, storage trước khi thực hiện. Đây là luồng **bảo trì tự nguyện**, không thay thế cơ chế node-pressure eviction.

## 12. Ghi nhớ nhanh

| Câu hỏi | Nguồn/lệnh ưu tiên |
| --- | --- |
| Node có áp lực gì? | `kubectl describe node <node>`; `.status.conditions` |
| Pod có thật sự bị eviction? | `kubectl describe pod <pod> -n <ns>`; `.status.reason=Evicted` |
| Container bị OOMKilled? | `Last State`, `.status.containerStatuses[]` và restart count |
| Pod có vượt requests? | Pod resources + metrics lịch sử, đối chiếu Node |
| Có thiếu disk/inode ở filesystem nào? | Kubelet logs, disk metrics, `df -h`/`df -i` khi có quyền Node |
| Ngưỡng soft/hard đang dùng? | Kubelet config theo quyền và nền tảng, không mặc định từ ví dụ |
| Pod nào được ưu tiên giữ? | Usage vượt requests, Priority, mức dùng tương ứng signal; QoS chỉ là một phần |
| Pod thay thế đã sẵn sàng? | Workload controller, Pod Ready, EndpointSlice, metrics ứng dụng |
| Eviction có tôn trọng PDB? | Node-pressure eviction không được PDB bảo vệ như eviction tự nguyện |

Quy trình cốt lõi là **phát hiện signal → đối chiếu ngưỡng → hiểu cơ chế reclaim/evict → đọc lý do trên Pod → phân tích requests, Priority và tài nguyên thực → sửa nguyên nhân → xác minh controller/ứng dụng hội tụ**. Cách tiếp cận này giúp phân biệt eviction với OOMKilled và lỗi scheduling, đồng thời hạn chế những thay đổi làm tăng rủi ro cho Node và dữ liệu.

### Tài liệu Kubernetes chính thức

- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/)
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/)
- [Pod Priority and Preemption](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/)
- [Pod Disruptions and PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Reserve Compute Resources for System Daemons](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/)
- [Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage)
