# Extended resource, GPU và tổng quan cấp phát tài nguyên chuyên biệt

## Mục tiêu học tập

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Tài nguyên tính toán**, CPU và memory chưa đủ để mô tả mọi nhu cầu. Một tác vụ học máy có thể cần **GPU**, một dịch vụ xử lý ảnh có thể cần **accelerator**, một ứng dụng mạng cần thiết bị **SR-IOV** hoặc workload chuyên dụng cần FPGA. Đây là lý do Kubernetes có cơ chế **extended resources** và các mô hình cấp phát thiết bị chuyên biệt.

Sau bài học, bạn có thể:

1. Phân biệt `cpu`/`memory` thông thường với **extended resource** theo tên riêng, ví dụ `nvidia.com/gpu`.
2. Giải thích đường đi từ thiết bị vật lý qua **device plugin**, `Node.status.capacity`/`allocatable`, scheduler, kubelet và container runtime.
3. Viết Pod/Job yêu cầu GPU theo **số nguyên**, hiểu quan hệ `requests` và `limits` cùng những lỗi cấu hình thường gặp.
4. Phân biệt GPU nguyên chiếc, các giải pháp chia sẻ GPU, thiết bị phân vùng (ví dụ MIG) và khả năng cô lập thực sự.
5. Hiểu khái niệm **Dynamic Resource Allocation (DRA)**, các đối tượng như `DeviceClass`/`ResourceClaim`/`ResourceSlice` ở mức tổng quan mà không nhầm chúng với cú pháp extended resource truyền thống.
6. Quan sát tài nguyên được quảng bá trên node, xác minh Pod đã được schedule và khắc phục sự cố `Pending`, không thấy GPU hoặc không sử dụng được GPU sau khi container chạy.

> **Lưu ý phiên bản:** Device Plugin và extended resources là cơ chế phổ biến. DRA và một số khả năng cấp phát/chia sẻ thiết bị thay đổi theo **phiên bản Kubernetes, feature gates, driver và nhà cung cấp**. Các ví dụ DRA ở bài này mang tính kiến trúc, không tự nhận là manifest chạy được trên mọi cluster. Với GPU, chỉ thực hành tạo Job trên **cluster lab đã có node, driver, runtime và plugin tương thích**.

## 1. Vì sao CPU và memory không mô tả đủ thiết bị chuyên biệt?

Kubernetes biết các tài nguyên truyền thống như CPU (ví dụ `500m`), memory (ví dụ `1Gi`) và ephemeral storage. Scheduler dùng requests để tính tài nguyên, kubelet/runtime áp dụng những giới hạn thích hợp khi container chạy.

GPU không giống một lượng CPU có thể chia theo millicore mặc định:

- Một node có thể có **0, 1, 2, 4 hoặc nhiều GPU** với loại, bộ nhớ, khả năng tính toán và driver khác nhau.
- Một tiến trình có thể cần đúng model/kiến trúc GPU, lượng VRAM, giao thức accelerator hoặc interconnect nhất định.
- Đặt Pod lên node có GPU **chưa đủ** để tiến trình nhìn thấy GPU trong container: cần bước cấp thiết bị, thư viện, runtime và quyền truy cập phù hợp.
- Một GPU có nhiều lõi tính toán, VRAM và các giới hạn riêng. **Một đơn vị `nvidia.com/gpu: 1` không có nghĩa một CPU core hoặc 1 GiB GPU memory.**

Những thiết bị chuyên biệt khác gồm GPU của các vendor khác, FPGA, NIC hỗ trợ SR-IOV, thiết bị xử lý AI chuyên dụng, accelerator video và một số loại phần cứng đòi hỏi cơ chế chia sẻ/cấp phát riêng.

### 1.1. Ba câu hỏi cần trả lời

| Câu hỏi | Cơ chế liên quan | Ví dụ |
| --- | --- | --- |
| **Node nào có đủ thiết bị?** | Node `capacity`/`allocatable`, scheduler, node selectors/affinity | Node còn `nvidia.com/gpu: 2` allocatable |
| **Thiết bị nào được cấp cho container?** | Kubelet, device plugin, cơ chế cấp phát của runtime; hoặc DRA nếu dùng | GPU ID, device nodes, mount, CDI, biến môi trường theo plugin |
| **Ứng dụng có dùng thiết bị đúng và an toàn?** | Driver, CUDA/ROCm/SDK, permissions, telemetry, isolation | `nvidia-smi`, GPU utilization, VRAM, log ứng dụng |

Chỉ kiểm tra `kubectl get pods` mà không trả lời đủ ba câu trên có thể khiến bạn kết luận sai rằng một Job đã được GPU cấp phát đầy đủ chỉ vì Pod ở trạng thái `Running`.

## 2. Extended resource là gì?

**Extended resources** là những tài nguyên được Kubernetes quảng bá theo một **tên tài nguyên tùy biến**, thường có dạng `tên-miền/tên-tài-nguyên`. Chẳng hạn:

```text
nvidia.com/gpu
example.com/fpga
vendor.example.net/accelerator
```

Các tên trong `example.com` chỉ là **minh họa**, không có nghĩa cluster thật hỗ trợ những loại thiết bị đó. Tên thực tế phải khớp **chính xác** tên do cluster/quản trị viên hoặc device plugin công bố.

Extended resources có những đặc điểm quan trọng:

1. Chúng **được quảng bá trên Node**, thường bởi **Device Plugin** của nhà cung cấp, hoặc qua cơ chế quản trị tài nguyên phù hợp.
2. Chúng dùng số lượng **nguyên, không âm**: Pod thường xin `1` hoặc `2` đơn vị; không được tự đặt `500m` để yêu cầu “nửa GPU”.
3. **Không được overcommit** theo mô hình request/limit tiêu chuẩn của extended resource. Lượng đã dành cho Pod không nên vượt lượng `allocatable` trên node.
4. Khi khai báo trong container, bạn thường đặt **chỉ `limits`** cho extended resource và để Kubernetes dùng cùng giá trị cho `requests`. Nếu khai báo cả hai, **phải bằng nhau**.
5. Không được giả định mọi tên resource được công bố đều là một **card vật lý nguyên chiếc**; plugin/vendor có thể quảng bá các đơn vị ảo hoặc lát cắt thiết bị với tên và quy tắc riêng.

### 2.1. Extended resource khác với CPU/memory thế nào?

| Thuộc tính | CPU, memory | Extended resource, ví dụ GPU |
| --- | --- | --- |
| Tên | `cpu`, `memory` | Tên tùy biến, ví dụ `nvidia.com/gpu` |
| Đơn vị | CPU cores/millicores; memory bytes/Mi/Gi | Số đếm nguyên của loại tài nguyên đã quảng bá |
| Request và limit | Có thể khác nhau theo chính sách | Phải bằng nhau nếu cùng khai báo |
| Overcommit | CPU/memory có thể có tổng limits cao hơn requests/khả năng; vẫn có rủi ro runtime | Không overcommit theo semantics yêu cầu extended resource |
| Giới hạn runtime | CPU throttling; memory cgroup/OOM | Phụ thuộc thiết bị/plugin/runtime, không tương đương cgroup CPU |
| Khả năng hiện diện | Hầu hết node đều có CPU/RAM | Chỉ một số node, và chỉ khi cơ chế công bố hoạt động |
| Điều kiện đủ để chạy ứng dụng | Image, CPU/memory, dependency phù hợp | Thêm driver, plugin, runtime, thư viện, topology và phiên bản tương thích |

Đừng nhầm extended resources với `hugepages-2Mi` hoặc `ephemeral-storage`. Hugepages là một loại tài nguyên chuyên biệt có cú pháp và quy tắc riêng; không phải cứ tài nguyên “không phải CPU” thì được yêu cầu như GPU.

### 2.2. Cấu hình GPU truyền thống trong container

Đoạn Pod spec phổ biến:

```yaml
spec:
  containers:
    - name: training
      image: your-approved-gpu-image:version
      resources:
        requests:
          cpu: "1"
          memory: "2Gi"
        limits:
          cpu: "2"
          memory: "4Gi"
          nvidia.com/gpu: "1"
```

Tên image ở đây **là chỗ cần thay**, không phải image dùng được ngay. Với GPU resource, việc chỉ khai báo `limits.nvidia.com/gpu: "1"` là cách thông dụng: Kubernetes dùng cùng số lượng để lập lịch. CPU và memory vẫn có `requests` nhỏ hơn `limits` vì chúng tuân quy tắc khác.

Một số cluster/vận hành có admission yêu cầu explicit requests cho extended resources, nhưng nếu đặt cả:

```yaml
resources:
  requests:
    nvidia.com/gpu: "1"
  limits:
    nvidia.com/gpu: "1"
```

thì **hai giá trị phải bằng nhau**. Đây là **đoạn cấu hình** minh họa, không phải Pod manifest hoàn chỉnh.

## 3. Device Plugin: cầu nối giữa phần cứng và Kubernetes

Kubernetes không tự biết mọi GPU, FPGA hay NIC accelerator trên node. Mô hình **Device Plugin** cho phép vendor/nhà vận hành bổ sung khả năng thông báo thiết bị và hỗ trợ container được cấp thiết bị.

Luồng điển hình:

```mermaid
flowchart TB
    HW["GPU / FPGA / accelerator trên node"]
    DRIVER["Driver, firmware và runtime tích hợp"]
    PLUGIN["Device Plugin trên node\nliệt kê thiết bị, health, Allocate"]
    KUBELET["Kubelet\nDevice Manager"]
    NODE["Node.status.capacity / allocatable\nnvidia.com/gpu: N"]
    SCHED["Scheduler\nkiểm tra requests và node đủ điều kiện"]
    POD["Pod yêu cầu limits.nvidia.com/gpu: 1"]
    CRI["CRI / container runtime\nCDI hoặc cơ chế device injection theo plugin"]
    APP["Container sử dụng GPU qua driver/SDK"]
    HW --> DRIVER --> PLUGIN
    PLUGIN <-->|"giao diện đăng ký và quản lý thiết bị"| KUBELET
    KUBELET --> NODE --> SCHED
    POD --> SCHED
    SCHED -->|"đặt Pod lên node"| KUBELET
    KUBELET -->|"phối hợp cấp phát"| PLUGIN
    PLUGIN --> CRI
    KUBELET --> CRI --> APP
```

Sơ đồ khái quát đường xử lý; hình thức gắn thiết bị thật tùy device plugin và phiên bản runtime. Không phải mọi plugin đều dùng cùng một cách injection, cùng metadata hay cùng cách báo lỗi.

### 3.1. Thiết bị xuất hiện trong Node status như thế nào?

Kubelet nhận thông tin từ plugin về loại và số thiết bị có thể cấp. Ví dụ trên một GPU node:

```yaml
status:
  capacity:
    cpu: "16"
    memory: 64Gi
    nvidia.com/gpu: "4"
  allocatable:
    cpu: "15500m"
    memory: 60Gi
    nvidia.com/gpu: "4"
```

Đây là **mô phỏng một phần Node.status**, không phải manifest Node có thể apply nguyên văn. `capacity` là năng lực được quảng bá, `allocatable` là phần Kubernetes dùng để xét việc lập lịch, có thể thấp hơn do reserved/thiết bị không khỏe hoặc cơ chế quản trị.

**Một Pod có thể không được lập lịch** khi tổng requests GPU trên node đã dùng hết allocatable, kể cả lúc hệ thống monitor báo **GPU utilization = 0%**. Số GPU đã dành và mức sử dụng thời điểm hiện tại là hai loại số liệu khác nhau.

### 3.2. Vì sao plugin thường chạy dưới dạng DaemonSet?

Một số nhà cung cấp triển khai device plugin bằng **DaemonSet** để có một Pod quản lý khả năng GPU trên mỗi node tương ứng. Plugin thường cần truy cập host socket/kubelet và thiết bị ở cấp node. Một số giải pháp dùng operator để cài driver, runtime, toolkit, plugin và telemetry theo quy trình.

**Khác biệt an ninh quan trọng:**

- **Device plugin** có thể cần quyền node/host đặc biệt để công bố thiết bị; quyền đó phải được kiểm soát chặt.
- **Workload ứng dụng GPU** không mặc nhiên cần `privileged: true`, `hostPath` hoặc quyền cluster-admin chỉ để yêu cầu `nvidia.com/gpu: 1`.
- Đừng thêm host mounts, mở rộng Linux capabilities hoặc cho ServiceAccount quyền Kubernetes API tùy tiện để “sửa” lỗi không nhìn thấy GPU.

Nếu plugin bị lỗi hoặc chưa đăng ký, scheduler có thể không thấy số GPU allocatable mong đợi. Nhưng một Pod `Running` không đảm bảo driver/application library đã tương thích: đó là bước kiểm chứng riêng.

### 3.3. Device health không phải uptime của ứng dụng

Plugin có thể thông báo thiết bị không khỏe để Kubernetes không cấp nó cho workload mới. Tuy nhiên, việc GPU hết VRAM, CUDA runtime lỗi, ECC error hoặc model không được hỗ trợ có thể chỉ xuất hiện ở **log/telemetry của ứng dụng và vendor driver**.

Vì vậy, cần giám sát riêng:

- Số thiết bị nhận diện và số `allocatable` của node.
- Trạng thái plugin/operator và driver tương thích.
- Pod scheduling, image pull, container restart count, events.
- Mức sử dụng GPU, VRAM, temperature, memory errors/health theo exporter phù hợp.
- Thời gian thực thi và chất lượng xử lý của batch/inference service.

Không dùng `kubectl get node` làm bài kiểm thử thay thế cho một lệnh hoặc workload thực sự gọi GPU.

## 4. Scheduler cấp GPU thế nào?

Khi scheduler thấy Pod có yêu cầu `nvidia.com/gpu: "1"`, nó cần tìm node thỏa **đồng thời**:

1. Tên tài nguyên `nvidia.com/gpu` có tồn tại và **allocatable còn đủ**.
2. Tổng nhu cầu **CPU, memory và các tài nguyên khác** của Pod còn phù hợp.
3. Node selector/affinity, taints/tolerations, Pod affinity/anti-affinity và topology có thể được đáp ứng.
4. Admission và chính sách quota/priority cho phép Pod được tạo, sau đó scheduler chọn node.
5. Nếu dùng mô hình DRA hoặc thiết bị topology-aware đặc biệt, còn các điều kiện claim/driver tương ứng.

### 4.1. Resource request không phải yêu cầu sử dụng tức thì

Giả sử node có `nvidia.com/gpu: 2` allocatable, và hai Pod đang `Running`, mỗi Pod yêu cầu 1 GPU. Pod thứ ba yêu cầu thêm 1 GPU thường không được schedule lên node đó, **kể cả khi cả hai GPU đang idle**.

Đây là tính chất **không overcommit** theo đơn vị tài nguyên được quảng bá, giúp ngăn hai workload cùng được tính là sở hữu một đơn vị thiết bị mà scheduler không quản lý được. Tất nhiên, plugin có thể có chính sách chia sẻ chủ động, được giải thích ở mục 6.

### 4.2. Cùng một tên GPU không nói lên model

Một cluster hỗn hợp có node với GPU A và GPU B. Cả hai có thể quảng bá `nvidia.com/gpu` nhưng hiệu năng/VRAM, compute capability hoặc driver support khác nhau.

Để chọn loại node cần thiết, thường kết hợp:

- **Node labels** được một thành phần quản trị đáng tin cậy thiết lập.
- `nodeSelector` hoặc `nodeAffinity` trong Pod.
- **Taints/tolerations** để hạn chế workload không cần GPU chiếm tài nguyên node chuyên dụng.
- Node pool, topology, driver version, runtime class và quy trình của nhà cung cấp.

Ví dụ minh họa một label **do vận hành tự quản**, không phải nhãn Kubernetes mặc định:

```yaml
spec:
  nodeSelector:
    accelerator.example.com/class: gpu-large-memory
  containers:
    - name: inference
      image: your-approved-gpu-image:version
      resources:
        limits:
          nvidia.com/gpu: "1"
```

Nếu cluster **chưa gắn label đúng**, Pod sẽ `Pending` dù node có GPU. Không đặt label giả lên node production chỉ để Pod được schedule; hãy thống nhất taxonomy node và kiểm soát ai được sửa label.

### 4.3. Vì sao CPU/memory vẫn quan trọng cho GPU Job?

Một tác vụ GPU có thể cần:

- CPU cho data loader, giải nén, tiền xử lý, batching và kết nối mạng.
- RAM để chứa dataset, page cache, model weights trước khi đưa vào VRAM.
- Ephemeral storage hoặc PVC để tải dữ liệu và checkpoint.
- Một hoặc nhiều GPU theo yêu cầu thuật toán.

Pod chỉ xin 1 GPU nhưng requests CPU/memory quá thấp có thể khiến data loader nghẽn hoặc Pod bị OOM; GPU utilization lúc đó thấp không phải do thiếu GPU mà do **bottleneck CPU/RAM/I/O**.

## 5. Quy tắc khai báo GPU trong resources

### 5.1. Cấu hình thường dùng: số nguyên ở limits

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "1Gi"
  limits:
    cpu: "2"
    memory: "2Gi"
    nvidia.com/gpu: "1"
```

Theo cơ chế extended resource:

- GPU request hiệu dụng là 1.
- Scheduler không “giữ 2 CPU” chỉ vì CPU limit là 2; CPU request là 500m.
- CPU/memory có limit riêng để quản lý contention/runtime, không thay thế quy tắc GPU.
- Một đơn vị GPU không chỉ định dung lượng VRAM. Nó được định nghĩa theo thiết bị/plugin.

### 5.2. Ba lỗi khai báo rất phổ biến

| Cấu hình sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `nvidia.com/gpu: "500m"` | GPU extended resource không dùng millicore; yêu cầu số nguyên | Dùng `"1"` hoặc một giải pháp chia sẻ do platform hỗ trợ |
| `requests.nvidia.com/gpu: "1"` mà không đặt limit tương ứng | Extended resource không được yêu cầu chỉ bằng `requests` theo đường truyền thống | Đặt `limits.nvidia.com/gpu: "1"` |
| `requests.nvidia.com/gpu: "2"` nhưng `limits.nvidia.com/gpu: "1"` | Nếu khai báo cả hai phải bằng nhau | Sửa để cùng số nguyên |
| Đặt `gpu: "1"` thay vì tên tài nguyên đã quảng bá | Key không trùng tài nguyên của cluster | Dùng tên thực, ví dụ `nvidia.com/gpu` nếu plugin quảng bá |
| Chọn `amd.com/gpu` trên node chỉ có `nvidia.com/gpu` | Resource name mang định danh plugin/vendor, không thể thay thế tùy ý | Đối chiếu `kubectl describe node` và tài liệu platform |
| Chỉ đặt `nodeSelector` GPU node, không yêu cầu GPU resource | Scheduler có thể đặt nhiều workload như Pod thường; device allocation không xảy ra | Thêm resource limit đúng tên |
| Xin GPU nhưng image không có thư viện/SDK cần thiết | Scheduler cấp node/thiết bị không tự cài library trong image | Dùng image/driver/runtime tương thích |
| Thêm `privileged: true` khi GPU không nhìn thấy | Mở rộng quyền không giải quyết căn nguyên và có thể nguy hiểm | Kiểm tra plugin, runtime injection, driver, events |

Đừng thử dùng `cpu: "1"` thay thế `nvidia.com/gpu: "1"`. CPU, memory và extended resource GPU là các **tài nguyên khác nhau** trong `Pod.spec.containers[].resources`.

### 5.3. Mỗi container có resource requirements riêng

Một Pod có nhiều container, ví dụ ứng dụng học máy và sidecar log collector:

```yaml
containers:
  - name: trainer
    image: your-approved-gpu-image:version
    resources:
      requests:
        cpu: "2"
        memory: "4Gi"
      limits:
        nvidia.com/gpu: "1"
        memory: "8Gi"
  - name: log-forwarder
    image: busybox:1.36
    command: ["/bin/sh", "-c", "sleep 3600"]
    resources:
      requests:
        cpu: "50m"
        memory: "64Mi"
```

Sidecar **không tự được GPU** chỉ vì nằm trong cùng Pod với trainer. Nếu nó cũng yêu cầu GPU resource thì scheduler sẽ tính yêu cầu GPU đó theo quy tắc container/Pod; cách chia sẻ thiết bị giữa container phải dựa vào plugin/runtime đã cấu hình, không nên giả định hai container có thể cùng sử dụng một GPU allocation như nhau.

Ngược lại, CPU/memory requests của cả hai container thường chạy đồng thời được tính vào nhu cầu Pod. Kết hợp GPU với CPU/memory, storage và topology khi sizing là bắt buộc.

## 6. GPU sharing, phân vùng và vì sao `0.5 GPU` không phải cú pháp chung

Không phải mọi workload đều cần chiếm toàn bộ GPU. Một số giải pháp của vendor/platform có thể **chia sẻ** hoặc **phân vùng** thiết bị để tăng utilization. Nhưng ba mô hình dưới đây rất khác nhau:

| Mô hình | Ý tưởng | Scheduler nhìn thấy gì? | Ranh giới cần hiểu |
| --- | --- | --- | --- |
| GPU nguyên chiếc | Một đơn vị tài nguyên tương ứng GPU vật lý theo quy định plugin | Ví dụ `nvidia.com/gpu: 1` | Quyền sử dụng và cô lập phụ thuộc driver/runtime |
| **Time-slicing/sharing** do plugin quản lý | Nhiều workload luân phiên chia GPU | Có thể được quảng bá thành nhiều đơn vị logic hoặc resource name đặc biệt | **Không tự bảo đảm VRAM tách biệt hay hiệu năng độc lập** |
| **MIG/partitioning** trên phần cứng hỗ trợ | Chia GPU thành các instance với profile thiết bị | Plugin có thể quảng bá resource name/profile riêng như `nvidia.com/mig-...` | Cấp phát phụ thuộc loại card, cấu hình partition và driver |
| DRA thiết bị có thuộc tính | Chọn/cấp phát theo ResourceClaim, DeviceClass và thông tin thiết bị | Scheduler cùng driver xử lý claim/attributes theo API có hỗ trợ | Mức cô lập do thiết bị/driver, không tự xuất hiện chỉ nhờ DRA |

Các ví dụ về tên MIG mang tính minh họa; **hãy đọc tên thực tế ở Node allocatable** của cluster. Cách chia và định danh profile không thống nhất giữa mọi vendor/phiên bản.

### 6.1. Điều gì xảy ra với `nvidia.com/gpu: 0.5`?

Một extended resource thường yêu cầu số nguyên. Thử khai báo `0.5` hoặc `500m` cho GPU **không tạo quyền dùng nửa card**. Nếu platform cần fractional GPU, người quản trị phải triển khai **cơ chế sharing/partition** mà plugin hay driver hỗ trợ, rồi công bố các đơn vị cấp phát theo quy tắc rõ ràng.

### 6.2. “Chia sẻ GPU” không đồng nghĩa “cô lập an toàn”

Với time-slicing:

- Nhiều workload có thể tranh compute hoặc VRAM.
- Một ứng dụng tiêu tốn bộ nhớ GPU có thể làm ứng dụng khác thất bại.
- Các chỉ số utilization, fairness và performance guarantee phụ thuộc công cụ/driver.
- Một scheduler thấy “còn đơn vị logic” không đảm bảo một latency SLO cụ thể.

Với MIG hoặc cơ chế partition vật lý/hardware-supported, ranh giới tài nguyên có thể mạnh hơn theo thiết kế phần cứng, nhưng vẫn phải xem **giới hạn cụ thể của GPU profile và threat model**. Dù chọn cách nào, không quảng cáo “GPU riêng 100%” nếu thực tế đang time-share.

### 6.3. Khi chọn cơ chế nào?

- **Training lớn, yêu cầu nhất quán hiệu năng:** cân nhắc GPU nguyên chiếc hoặc một profile thiết bị đủ tài nguyên.
- **Inference nhỏ/độ trễ chấp nhận được:** sharing hoặc MIG có thể cải thiện utilization nếu được benchmark.
- **Multi-tenant có yêu cầu cô lập:** cần đánh giá chính sách GPU/VRAM, sandbox, bảo mật host, driver và dữ liệu trước khi cho phép chia sẻ.
- **Workload cần cặp GPU cùng topology/NVLink:** phải xét placement/topology, không chỉ số lượng GPU.

Không có một giá trị `limits.nvidia.com/gpu` tự động mô tả cả model, VRAM, MIG profile, bandwidth và độ tin cậy.

## 7. NUMA, topology, node labels và resource locality

Thiết bị chuyên biệt còn phụ thuộc **vị trí vật lý** trong node:

- CPU socket/NUMA domain liên quan vị trí bộ nhớ.
- GPU liên kết PCIe/NVLink và locality của CPU/RAM có thể ảnh hưởng throughput.
- NIC/FPGA và PCI device có topology cụ thể.
- Các ứng dụng phân tán có thể cần nhiều Pod/GPU trên node hoặc zone phù hợp.

Kubernetes có những cơ chế như **Topology Manager**, **CPU Manager**, các chính sách của device plugin và plugin/operator cấp thiết bị để phối hợp topology khi cluster đã được cấu hình tương ứng.

**Tuy nhiên:** chỉ nhìn `nodeSelector` và `nvidia.com/gpu: 2` không chứng minh hai GPU được cấp có interconnect đúng yêu cầu. Với workload nhạy cảm topology, hãy kiểm tra cấu hình node pool, driver/plugin, NUMA và kết quả runtime thực tế.

Ví dụ một Pod muốn chạy trên node đã được vận hành gắn nhãn:

```yaml
spec:
  nodeSelector:
    accelerator.example.com/zone: high-bandwidth
  containers:
    - name: model
      image: your-approved-gpu-image:version
      resources:
        limits:
          nvidia.com/gpu: "2"
```

Đoạn này **không đủ** để mô tả affinity trong nội bộ GPU; label là bước lựa chọn node, không phải bản cam kết topology của hai thiết bị sau allocation.

### 7.1. Taints/tolerations không cấp thiết bị

GPU node pool có thể được taint, ví dụ:

```text
accelerator.example.com/dedicated=gpu:NoSchedule
```

Pod muốn chạy lên node mang taint phù hợp có thể cần toleration, nhưng **toleration chỉ cho phép vượt rào cản lịch biểu**, không ép scheduler chọn node và không cấp GPU. Tài nguyên `nvidia.com/gpu` vẫn phải được khai báo và có allocatable thực tế.

Nên kết hợp **node affinity/selector** với **tolerations** khi cần, và bảo vệ quyền gắn nhãn/taint node để workload không tự vượt chính sách phân vùng.

## 8. Dynamic Resource Allocation (DRA): tổng quan kiến trúc

**Dynamic Resource Allocation (DRA)** là một hướng tiếp cận để mô tả nhu cầu thiết bị **theo thuộc tính và khả năng cấp phát**, thay vì chỉ đếm một extended resource integer.

Nhu cầu thực tế có thể là:

- Cần GPU thuộc loại cụ thể, dung lượng VRAM tối thiểu hoặc khả năng nhất định.
- Cần nhiều thiết bị với ràng buộc tổ hợp/topology.
- Cần thiết bị được cấp theo claim có vòng đời và quy tắc quản trị rõ.
- Cần driver báo khả năng phân phối thiết bị cho scheduler theo mô hình phong phú hơn “tên tài nguyên → số đếm”.

**DRA không thay thế ngay lập tức mọi Device Plugin.** Hai cơ chế có thể cùng tồn tại; việc dùng DRA phụ thuộc API/feature support, DRA driver và chính sách cluster.

### 8.1. Các đối tượng/khái niệm chính

| Thành phần | Vai trò ở mức khái niệm | Không nên nhầm |
| --- | --- | --- |
| **DeviceClass** | Mô tả lớp/điều kiện chọn thiết bị mà workload có thể yêu cầu | Không phải một Pod hoặc một GPU vật lý |
| **ResourceSlice** | Công bố thông tin thiết bị và khả năng sẵn có theo mô hình DRA | Không phải `Node.status.allocatable` của extended resource thông thường |
| **ResourceClaim** | Đại diện một yêu cầu/cấp phát thiết bị cho workload | Không phải PVC dù cùng dùng từ “claim” |
| **ResourceClaimTemplate** | Mẫu tạo claim động cho workload khi cần | Không phải `volumeClaimTemplates` của StatefulSet |
| **DRA driver** | Thành phần cung cấp thông tin và thực hiện phối hợp cấp thiết bị | Không phải Kubernetes scheduler tự cài driver GPU |
| **Pod resourceClaims / container resources.claims** | Cách Pod tham chiếu claim mà container cần sử dụng trên phiên bản hỗ trợ | Không phải `resources.limits.nvidia.com/gpu` theo dạng integer |

Đường đi khái niệm:

```mermaid
flowchart LR
    Driver["DRA driver\nquảng bá thiết bị và thuộc tính"]
    Slice["ResourceSlice\nkhả năng thiết bị"]
    Class["DeviceClass\ncách chọn thiết bị"]
    Claim["ResourceClaim\nnhu cầu và allocation"]
    Pod["Pod references claim\ncontainers cần thiết bị"]
    Sch["Scheduler\nkiểm tra thiết bị + node"]
    Run["Kubelet / DRA driver / runtime\nchuẩn bị thiết bị"]
    Driver --> Slice --> Sch
    Class --> Claim --> Sch
    Pod --> Claim
    Sch --> Run
    Driver --> Run
```

Sơ đồ không biểu diễn mọi vòng đời/API; đó là bản đồ để phân biệt **claim-based allocation** với **count-based extended resource**.

### 8.2. DRA khác mô hình `nvidia.com/gpu: 1` thế nào?

Với **extended resource truyền thống**, container khai báo số đếm và scheduler đối chiếu allocatable trên node; plugin/runtime giải quyết cấp thiết bị thực tế.

Với **DRA**, workload có thể biểu diễn một **yêu cầu thiết bị có lớp/thuộc tính**, được scheduler và driver giải quyết qua ResourceClaim. Cách cấp phát và lifecycle claim có thể giàu thông tin hơn một số nguyên GPU.

Không kết luận DRA luôn tốt hơn hoặc luôn có sẵn:

- Có cluster hỗ trợ extended resources nhưng **chưa cài DRA driver**.
- Các API field, feature gate, behavior và supported versions có thể khác theo phiên bản.
- DRA không tự làm mất yêu cầu driver/SDK, device security, quota hay resource isolation.
- Một cluster có DRA vẫn cần quản lý CPU/memory, taints, topology và dữ liệu.

### 8.3. Không sao chép manifest DRA chưa kiểm tra phiên bản

Trước khi triển khai DRA trong môi trường thực:

1. Xác minh **phiên bản API server và kubelet**, mức hỗ trợ của DRA và feature gates nếu phiên bản yêu cầu.
2. Kiểm tra các API resources như `deviceclasses`, `resourceclaims`, `resourceclaimtemplates` và `resourceslices` có sẵn hay không.
3. Xác định DRA driver đã được cài, quyền/tokens/node integration và cách driver quảng bá thiết bị.
4. Đọc hướng dẫn đúng **phiên bản cluster + vendor driver**; API và schema của ResourceClaim không nên lấy từ một ví dụ phiên bản khác.
5. Test isolation, scheduling, controller recovery, node drain, Job cleanup và security trong lab.

Ở bài này, thực hành chạy được tập trung vào **extended resources/device plugins phổ biến**; DRA được giải thích như một cơ chế để nghiên cứu/áp dụng khi nền tảng đã hỗ trợ, không đưa ra một manifest “universal” dễ gây lỗi trên cluster không tương thích.

## 9. Admission, ResourceQuota và fairness trên GPU

GPU là tài nguyên hữu hạn và đắt. Nếu mọi team có quyền tự tạo Pod GPU không giới hạn, cluster dễ hết khả năng cấp phát, gây chậm backlog hoặc tăng chi phí node pool.

### 9.1. ResourceQuota cho extended resources

Trong namespace `gpu-lab`, một chính sách mẫu có thể giới hạn tổng GPU requests:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: gpu-budget
  namespace: gpu-lab
spec:
  hard:
    requests.nvidia.com/gpu: "2"
    requests.cpu: "4"
    requests.memory: "16Gi"
    pods: "8"
```

Quota này nói rằng namespace **không được yêu cầu vượt quá tổng 2 đơn vị `nvidia.com/gpu`** theo những tài nguyên được admission tính. Nó **không tạo ra 2 GPU vật lý riêng** hoặc bảo đảm có ngay 2 GPU còn rảnh trong cluster.

Với DRA, quota và chính sách công bằng có thể dùng các cơ chế/quy tắc khác theo API/driver và phiên bản. **Không tự áp công thức `requests.nvidia.com/gpu` của extended resource cho tất cả DRA claims.**

### 9.2. Priority, preemption và giới hạn kỳ vọng

Kubernetes có `PriorityClass`, preemption, scheduler queue và cơ chế quota. Tuy nhiên:

- Pod có priority cao **không tự đảm bảo** GPU xuất hiện khi node chưa có loại thiết bị phù hợp.
- Preemption không vượt qua node affinity/topology hay tự nâng cấp driver.
- Việc thu hồi GPU của một Job đang ghi checkpoint phải được xử lý ở tầng ứng dụng.
- GPU sharing/fairness ở cấp thiết bị không hoàn toàn được quyết định bởi priority của Pod.

Các workload training nên dùng checkpoint, retry, `backoffLimit` phù hợp và hiểu lịch bảo trì/preemption của nền tảng.

### 9.3. GPU cluster autoscaling

Node autoscaler có thể cân nhắc tạo thêm node phù hợp khi nhóm node GPU được cấu hình đúng và có capacity/quota từ cloud/hạ tầng. Nhưng:

- Việc mở rộng node có thể chậm vì VM/host provisioning, driver init và device plugin registration.
- Hạn mức GPU của cloud, stock phần cứng hoặc quota tài khoản có thể chặn scale-out.
- Autoscaler không thể làm một Pod yêu cầu 4 GPU chạy trên node có tối đa 2 GPU nếu Pod cần **4 GPU trên cùng node**.
- Scale GPU node pool cần tính chi phí, workload SLA, topology, zone và lịch xóa/scale down node.

Đừng nhầm “cluster autoscaler đang hoạt động” với “mọi GPU Pod Pending sẽ được giải quyết”.

## 10. Lab A: kiểm tra GPU resource trên node mà không tạo workload

Phần đầu là **thao tác chỉ đọc** và có thể thực hiện trên cluster có GPU hoặc không có GPU (với quyền xem node phù hợp).

### 10.1. Xác nhận context và tài nguyên node

```bash
kubectl config current-context
kubectl get nodes -o wide

# Liệt kê Capacity và Allocatable ở từng node
kubectl describe nodes
```

Trong output `kubectl describe nodes`, tìm phần:

```text
Capacity:
  cpu:                    16
  memory:                 ...
  nvidia.com/gpu:         4
Allocatable:
  cpu:                    15500m
  memory:                 ...
  nvidia.com/gpu:         4
```

Đây là **ví dụ cách đọc**, không phải kết quả bắt buộc. Nếu không thấy `nvidia.com/gpu`, có nhiều khả năng:

- Cluster thực sự không có GPU.
- Device plugin chưa cài, chưa đăng ký hoặc lỗi.
- Node có GPU vendor khác và công bố resource name khác.
- Driver/firmware/runtime chưa sẵn sàng hoặc device health không đạt.
- Bạn đang xem một node không thuộc GPU pool.

Không tự kết luận “không có GPU phần cứng” chỉ từ một câu lệnh thiếu resource name.

### 10.2. Đọc cụ thể giá trị allocatable từ Node JSONPath

Khi đã biết tên node thực tế:

```bash
kubectl get node NODE_NAME \
  -o jsonpath='{.status.capacity.nvidia\.com/gpu}{"\n"}'

kubectl get node NODE_NAME \
  -o jsonpath='{.status.allocatable.nvidia\.com/gpu}{"\n"}'
```

Chữ `\.` trong JSONPath giúp truy cập key chứa dấu chấm như `nvidia.com/gpu`. Nếu kết quả rỗng, node có thể không công bố resource name đó; kiểm tra `kubectl describe node NODE_NAME` để xem tên resource thật.

**Không đọc trộm thông tin không liên quan:** Với cluster dùng chung, chỉ truy vấn metadata node/Pod bạn có quyền xem; không cần đọc Secret hoặc log của người khác để xác minh số GPU.

### 10.3. Đếm Pod có GPU allocation trên node

```bash
kubectl get pods --all-namespaces -o wide
kubectl describe node NODE_NAME
```

Phần `Allocated resources` trong `describe node` có thể cho biết tài nguyên requests/limits đã được tính trên node. So sánh với `Allocatable` để biết GPU **còn khả năng dành cho một Pod mới** hay không.

Lưu ý `Allocated resources` không phải GPU utilization hay VRAM usage. Một workload có thể giữ 1 GPU request dù đang idle.

### 10.4. Kiểm tra hạ tầng plugin theo quyền cho phép

Trên một cluster có GPU device plugin do platform cài, plugin có thể hiện thành DaemonSet hoặc một loại controller/node service khác. Nếu có quyền xem:

```bash
kubectl get daemonsets -A
kubectl get pods -A -o wide
```

Không cần đoán tên DaemonSet của vendor. Chỉ khi xác định đúng deployment/plugin do platform quản lý, dùng `kubectl describe`/`logs` với quyền hợp lệ và tránh làm lộ token/credentials. **Không restart hoặc xóa DaemonSet plugin trên production để “refresh GPU”**.

## 11. Lab B: Job kiểm tra GPU có điều kiện

**Chỉ làm phần này khi Lab A đã chứng minh cluster có GPU resource phù hợp, admin đã xác nhận được phép dùng một đơn vị GPU, node có driver/runtime/plugin hoạt động và có quota/capacity.**

Nếu node không có `nvidia.com/gpu` hoặc GPU quota thuộc team khác, **bỏ qua Lab B**; có thể học phần YAML và lệnh kiểm tra mà không tạo Pod chạy `Pending` vô ích.

### 11.1. Chuẩn bị namespace lab riêng

```bash
kubectl config current-context
kubectl auth can-i create jobs.batch -n default

# Chỉ tạo nếu tên này chưa được sử dụng bởi người khác.
kubectl create namespace gpu-lab
```

Nếu namespace `gpu-lab` đã thuộc một nhóm khác, chọn tên riêng rồi thay nhất quán trong YAML/lệnh. Nếu cluster dùng quota bắt buộc, cần được cấp `ResourceQuota` phù hợp và quyền dùng GPU; không tự gỡ quota/taints để thử.

### 11.2. Viết manifest Job

Tạo file `gpu-smoke.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: gpu-smoke
  namespace: gpu-lab
  labels:
    lesson: gpu-resource
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 600
  template:
    metadata:
      labels:
        lesson: gpu-resource
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: gpu-check
          image: nvidia/cuda:12.4.1-base-ubuntu22.04
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "Checking GPU visibility inside container..."
              nvidia-smi
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
              nvidia.com/gpu: "1"
```

**Ràng buộc của ví dụ:**

- Image CUDA/tag là **ví dụ tham khảo**, cần xác nhận phiên bản có trên registry, còn được hỗ trợ, được tổ chức cho phép và phù hợp với **driver node** trước khi chạy. Nếu image không tồn tại hoặc không tương thích, thay bằng image GPU được platform cung cấp/kiểm thử. Không dựa vào tag ví dụ để xác nhận khả năng hỗ trợ năm/cluster cụ thể.
- `nvidia-smi` chỉ thích hợp khi hệ thống cung cấp công cụ và GPU NVIDIA; với vendor khác phải dùng SDK/công cụ chẩn đoán tương ứng và **đúng resource name**.
- `backoffLimit: 0` tránh retry lặp liên tục khi lab lỗi.
- `ttlSecondsAfterFinished` chỉ dọn Job sau khi kết thúc khi TTL controller hỗ trợ; không dùng để giới hạn thời gian Job bắt đầu. Có thể loại bỏ TTL nếu cần giữ dữ liệu chẩn đoán lâu hơn.
- Không đặt `privileged`, mount host path hay cấp quyền Kubernetes API cho container chỉ vì muốn kiểm tra GPU.
- GPU được yêu cầu qua `limits.nvidia.com/gpu: "1"`; CPU/memory có request và limit riêng.

Trên cluster có taint GPU node, cần thêm **tolerations đã được admin phê duyệt**; nếu cần chọn GPU model, thêm node affinity/selector theo label được platform quản lý. Không sao chép nhãn/toleration của môi trường khác mà chưa xác minh.

### 11.3. Thử validation rồi mới tạo

```bash
kubectl apply --dry-run=server -f gpu-smoke.yaml
```

**Server dry-run không chứng minh GPU node còn chỗ hay driver chạy tốt.** Nó chỉ kiểm tra những khía cạnh mà API server/admission có thể xử lý tại thời điểm đó.

Nếu hợp lệ và đã được phép tạo GPU Job:

```bash
kubectl apply -f gpu-smoke.yaml
kubectl get job,pods -n gpu-lab -o wide
kubectl describe job gpu-smoke -n gpu-lab
```

Chờ một cách có giới hạn:

```bash
kubectl wait --for=condition=Complete job/gpu-smoke \
  -n gpu-lab --timeout=180s
```

Nếu lệnh chờ thất bại, **không liên tục xóa/tạo Job mới** khi chưa đọc nguyên nhân. Xem:

```bash
kubectl get pods -n gpu-lab -l lesson=gpu-resource -o wide
kubectl describe job gpu-smoke -n gpu-lab
kubectl get events -n gpu-lab \
  --sort-by=.metadata.creationTimestamp
```

Khi Job hoàn tất và chưa bị TTL xóa, đọc log:

```bash
kubectl logs -n gpu-lab job/gpu-smoke
```

Lệnh `nvidia-smi` báo GPU có mặt trong container là một phép thử hữu ích, **nhưng chưa chứng minh** mô hình ML đã chạy tối ưu, GPU memory đủ cho batch lớn, hoặc multi-tenant isolation an toàn.

### 11.4. Dọn lab và tránh tính phí GPU

```bash
kubectl delete job gpu-smoke -n gpu-lab

# Chỉ xóa namespace nếu bạn tạo riêng và không chứa dữ liệu cần giữ.
kubectl delete namespace gpu-lab
```

Việc xóa namespace có thể xóa toàn bộ tài nguyên namespaced bên trong; không xóa namespace do nhóm khác tạo. Kiểm tra Job/Pod đã kết thúc trước khi rời lab để tránh tiếp tục chiếm tài nguyên GPU đắt tiền.

## 12. Troubleshooting: từ Pending đến lỗi driver trong container

### 12.1. Pod Pending: chưa có thiết bị phù hợp

Các dấu hiệu cần xem:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get nodes -o wide
kubectl describe node NODE_NAME
```

Những trường hợp phổ biến:

| Triệu chứng/Event | Khả năng | Hướng xử lý |
| --- | --- | --- |
| `Insufficient nvidia.com/gpu` | Không còn GPU allocatable đủ cho requests | Xem requests Pod khác, GPU node pool, quota/hardware capacity |
| `Insufficient cpu` hoặc `Insufficient memory` | Node có GPU nhưng không đủ tài nguyên bổ sung | Sizing CPU/RAM, scheduling, capacity; không xóa GPU request |
| Không node nào khớp `nodeSelector` | Label model/architecture sai hoặc node pool không có | Đối chiếu Node labels, chỉ dùng taxonomy của platform |
| Taint không có toleration | GPU node pool bị hạn chế | Xin toleration được phê duyệt, không bỏ taint production |
| `FailedScheduling` do affinity/topology | Ràng buộc cùng node/zone/Pod khác quá chặt | Kiểm tra affinity, topology và khả năng workload cho phép |
| Resource quota exceeded | Admission từ chối tạo Pod; Job có thể có Events lỗi tạo Pod | Xem ResourceQuota used/hard và quyền quota |
| Pod có GPU request nhưng node `allocatable` không thấy GPU | Plugin/driver hoặc resource name không đúng | Kiểm tra Device Plugin trên node, driver health, vendor name |
| GPU Pod không được tạo trên cluster không GPU | Không có thiết bị tương ứng | Không dùng CPU-only node để thử GPU job; dùng cluster lab có accelerator |

**Phân biệt hai tầng:** Nếu Job controller chưa tạo được Pod vì quota/admission, bạn có thể chưa thấy Pod `Pending`. Nếu Pod đã tồn tại và `FailedScheduling`, trọng tâm là scheduler/node. Đọc Events để không sửa sai lớp.

### 12.2. Pod được schedule nhưng không khởi tạo container

Có thể thấy `ContainerCreating` kéo dài, `FailedCreatePodSandBox` hoặc lỗi container runtime. Các nguyên nhân gồm:

- Kubelet không thực hiện được bước cấp thiết bị từ plugin.
- NVIDIA/AMD driver và container runtime/CRI integration không tương thích.
- CDI/device nodes hoặc mount môi trường không được chuẩn bị đúng.
- Image pull, network/registry, filesystem hoặc admission security policy lỗi.
- Device Plugin đã báo thiết bị không khỏe hoặc node thay đổi trạng thái.

Không chữa bằng cách tự bật `privileged: true` hoặc thêm `hostPath` ngẫu nhiên. Dùng `describe pod`, logs plugin/runtime/kubelet **theo quyền và runbook được cấp**, bảo đảm không làm lộ dữ liệu của workload khác.

### 12.3. Container chạy nhưng không nhìn thấy GPU

Trường hợp Pod `Running` nhưng `nvidia-smi` lỗi không nhất thiết do scheduler:

1. Xác nhận Pod/Job **đã request** đúng extended resource theo tên và số lượng.
2. Xác nhận device plugin công bố GPU và Node allocatable phù hợp.
3. Kiểm tra log container (driver library/SDK, CUDA runtime compatibility, image contents).
4. Kiểm tra runtime integration, CDI/driver mounts theo tài liệu nhà cung cấp.
5. Kiểm tra quyền thiết bị/security policy và loại image tương thích.
6. So model GPU và runtime requirements của ứng dụng.

Không coi trường `limits.nvidia.com/gpu: 1` là cam kết ứng dụng có thể thực thi mọi CUDA kernel. Allocation đúng là **điều kiện cần**, không phải điều kiện đủ cho compatibility và hiệu năng.

### 12.4. Có GPU nhưng tác vụ chậm

Những nguyên nhân không nằm trực tiếp ở scheduler:

- CPU data loader không đủ; requests/limits CPU thấp hoặc throttling.
- Memory RAM hoặc VRAM thiếu, sinh OOM trong container hoặc lỗi out-of-memory của GPU framework.
- Dataset ở storage xa, throughput/latency mạng hoặc disk không đáp ứng.
- Nhiều GPU nhưng interconnect/NUMA locality không phù hợp.
- Sharing/time-slicing làm contention hoặc không có performance isolation.
- Model quá nhỏ hoặc batch size không đủ để tận dụng accelerator.

Đo GPU utilization, VRAM, memory bandwidth, data pipeline, CPU throttle và application throughput đồng thời. **Node `Allocatable: nvidia.com/gpu: 4` không thể giải thích vì sao một mô hình chỉ sử dụng 20% GPU**.

### 12.5. Device plugin khởi động lại có làm mất Pod không?

Không nên suy ra một mệnh đề tuyệt đối từ việc plugin restart. Device plugin hoạt động cùng kubelet/node và có thể đăng ký lại danh sách thiết bị; tác động đến Pod đang chạy hoặc allocation mới tùy runtime, driver và failure mode. Điều cần làm là:

- Theo dõi Pod status, Node capacity/allocatable và plugin health.
- Kiểm tra có sự thay đổi resource name/count hay thiết bị bị đánh dấu unhealthy không.
- Xác nhận ứng dụng đang chạy còn truy cập GPU được hay không.
- Thực hiện bảo trì/rollout plugin theo runbook của platform thay vì tự xóa hàng loạt Pod GPU.

## 13. Extended resource không tự bảo đảm cách ly bảo mật

GPU workload thường xử lý dữ liệu nhạy cảm, checkpoint lớn hoặc model độc quyền. Những điểm cần coi là ranh giới an toàn riêng:

### 13.1. Quyền Kubernetes và quyền trên node

- Kubernetes RBAC quy định ai được tạo Job/Pod, đọc logs, exec và thay đổi node/plugin.
- Namespace và ResourceQuota giúp quản lý tenant, **không tự tạo ranh giới kernel hoặc GPU hoàn chỉnh**.
- Device plugin/driver có thể cần quyền cấp node; phải kiểm soát DaemonSet, image, host mounts và admission.
- Pod ứng dụng không cần cluster-admin chỉ để xin GPU; tránh automount ServiceAccount token khi không gọi Kubernetes API.
- Node label điều khiển placement cần được bảo vệ khỏi actor không tin cậy tự thay đổi.

### 13.2. Chia sẻ accelerator và dữ liệu nhiều tenant

Với GPU sharing, cần đánh giá **cô lập VRAM, memory clearing, context switching, driver vulnerabilities, side-channel risk và giới hạn runtime** theo hướng dẫn nhà cung cấp. Việc hai Pod không share CPU namespace hoặc filesystem không đồng nghĩa không có rủi ro tài nguyên accelerator được dùng chung.

Đối với tenant đối kháng hoặc dữ liệu có yêu cầu mạnh, cân nhắc **node pool riêng, GPU dedicated hoặc cluster riêng** dựa trên threat model và đặc tính hardware/driver; không gắn nhãn “MIG” hoặc “DRA” rồi mặc định có bảo đảm bảo mật tương đương VM độc lập.

### 13.3. Chi phí và dữ liệu tạm

- GPU node thường có chi phí cao; đặt deadline hoặc Job completion/TTL theo runbook để không giữ workload vô hạn.
- `ttlSecondsAfterFinished` dọn Job **sau khi hoàn tất**, không chấm dứt một Job đang chạy quá lâu. Muốn giới hạn thời gian chạy, xem `activeDeadlineSeconds` của Job.
- Model/dataset/checkpoint có thể nằm trên PVC/object storage. Xóa Pod không đảm bảo dữ liệu đã được xóa hoặc khôi phục đúng.
- Tránh ghi secret/token vào logs khi dùng runtime diagnostics hoặc GPU profiler.

## 14. Bảng chọn cơ chế cho từng nhu cầu

| Nhu cầu | Phương án cân nhắc | Phải kiểm tra thêm |
| --- | --- | --- |
| Một Job cần một GPU theo resource name cố định | Extended resource qua Device Plugin | Node allocatable, driver/runtime, image tương thích |
| Workload cần GPU có model cụ thể | Extended resource + node labels/affinity phù hợp | Taxonomy label và capability thực tế |
| Nhiều inference nhỏ cùng một GPU | Sharing/time-slicing của vendor, hoặc profile phù hợp | VRAM contention, fairness, SLO và isolation |
| Thiết bị hỗ trợ phân vùng như MIG | Profile/resource name do plugin công bố | Hỗ trợ hardware, cấu hình profile, capacity |
| Cần chọn thiết bị theo thuộc tính/claim và phiên bản hỗ trợ | DRA với driver tương ứng | API, feature support, DeviceClass/ResourceClaim schema |
| Workload cần GPU + local dataset + network nhanh | GPU allocation kết hợp storage/network topology | PVC/CSI, zone, NUMA, bandwidth và capacity |
| Nhiều nhóm dùng chung GPU cluster | ResourceQuota, RBAC, node pools, admission, monitoring | Chi phí, fairness, threat model, scheduler latency |
| Tác vụ GPU nhiều giờ có thể bị gián đoạn | Job/queue, checkpoint, retry, node autoscaling | Data durability, idempotency, preemption và quota |

**Không có một chiến lược duy nhất giải quyết cả placement, device allocation, ứng dụng, hiệu năng và bảo mật.** Mỗi lớp có đối tượng kiểm chứng riêng.

## 15. Checklist trước khi đưa GPU workload lên production

- [ ] Xác nhận API server/kubelet và driver hỗ trợ cơ chế chọn: extended resources/Device Plugin hoặc DRA.
- [ ] Kiểm tra tên tài nguyên **đúng từng ký tự** theo `Node.status.allocatable`; không giả định mọi vendor đều dùng `nvidia.com/gpu`.
- [ ] Dùng extended resource với **số nguyên**; nếu khai báo requests và limits cho resource này thì chúng bằng nhau.
- [ ] Cân nhắc CPU/memory requests/limits và dữ liệu storage, không chỉ số GPU.
- [ ] Xác nhận image/SDK/driver/runtime tương thích và đã qua kiểm tra bảo mật.
- [ ] Xác định GPU model, VRAM, NUMA/interconnect và node selector/affinity phù hợp.
- [ ] Nếu dùng node taints, chỉ cấp toleration được phê duyệt; không sửa taints/labels production tùy tiện.
- [ ] Nếu có GPU sharing/MIG, kiểm tra semantics allocation, giới hạn VRAM, cô lập và performance dưới tải.
- [ ] Xác định ResourceQuota GPU theo namespace, khả năng autoscale và cloud/hardware quotas.
- [ ] Kiểm thử server dry-run, Pod scheduling, GPU visibility trong container và một phép tính thực bằng framework.
- [ ] Có telemetry về GPU utilization, VRAM, errors, Pod Pending, CPU/memory và throughput ứng dụng.
- [ ] Không cấp `privileged`/`hostPath`/cluster-admin cho Pod ứng dụng nếu không cần.
- [ ] Có runbook khi device plugin/driver lỗi hoặc node bị drain; không force-delete hàng loạt Pod GPU.
- [ ] Có checkpoint/backup cho training dài, timeout và cleanup Job để kiểm soát chi phí.
- [ ] Nguồn trạng thái mong muốn GitOps/Helm/Operator và quyền thay đổi plugin/node đã được thống nhất.

## 16. Câu hỏi tự kiểm tra

1. Tại sao `nvidia.com/gpu: "1"` không có nghĩa ứng dụng được cấp một CPU core hoặc 1 GiB VRAM?
2. Extended resource khác CPU/memory về đơn vị và overcommit ra sao?
3. Khi nào cần `Device Plugin` và kubelet tham gia ở bước nào?
4. `Node.status.capacity` và `Node.status.allocatable` khác nhau thế nào?
5. Nếu Pod xin một GPU và hiện tại GPU utilization của node là 0%, scheduler có chắc đặt Pod lên node đó được không?
6. Có thể đặt `nvidia.com/gpu: "500m"` để yêu cầu nửa GPU không?
7. Nếu khai báo cả requests và limits GPU, chúng phải có quan hệ gì?
8. Vì sao dùng nodeSelector GPU node mà không khai báo `nvidia.com/gpu` không phải cách cấp GPU đúng?
9. Hai container cùng Pod có tự nhìn thấy cùng một GPU chỉ vì chúng cùng node không?
10. Khi nào GPU time-slicing hoặc MIG cần đánh giá bảo mật/VRAM riêng?
11. DRA dùng những đối tượng nào để mô tả device class, availability và claim?
12. ResourceQuota `requests.nvidia.com/gpu: "2"` có tạo riêng hai GPU vật lý trong namespace không?
13. Phân biệt Pod `Pending` do `Insufficient nvidia.com/gpu` với Pod `Running` nhưng `nvidia-smi` không sử dụng được GPU.
14. Khi GPU node autoscaler đang bật, vì sao Pod xin 4 GPU vẫn có thể Pending mãi?
15. Vì sao công việc training phải có checkpoint và kế hoạch cleanup độc lập với GPU resource request?

**Gợi ý:** (1) resource name đại diện một đơn vị thiết bị theo plugin; (2) GPU count nguyên, không overcommit theo mô hình resource thông thường; (3) plugin công bố thiết bị/cấp phát, kubelet phối hợp với runtime; (4) năng lực so với phần khả dụng để schedule; (5) không, requests khác usage; (6) không; (7) bằng nhau; (8) selector chọn node, không tạo allocation; (9) không tự động, tùy yêu cầu container và plugin; (10) khi có sharing/phân vùng, cần xét contention/isolation; (11) DeviceClass/ResourceSlice/ResourceClaim và driver; (12) không; (13) scheduler/placement so với runtime/driver/image; (14) node pool có thể thiếu loại GPU, capacity hoặc quota; (15) Pod/Job có thể bị xóa hoặc node lỗi và GPU allocation không bảo vệ dữ liệu.

## Tổng kết

**Extended resources** cho phép Kubernetes nhận biết và lên lịch các tài nguyên chuyên biệt như GPU qua **tên tài nguyên và số lượng nguyên**. Device Plugin giúp kubelet quảng bá capacity/allocatable và phối hợp cấp thiết bị vào container; scheduler dùng GPU requests cùng CPU/memory, node constraints và quota để chọn node. Nhưng **Pod đã được schedule không đồng nghĩa runtime/driver/SDK chắc chắn hoạt động**, và GPU còn allocatable không đồng nghĩa hiệu năng đã được bảo đảm.

Chia sẻ GPU, MIG và các cơ chế phân vùng có khả năng tăng hiệu quả nhưng mang theo những đánh đổi về **hiệu năng, VRAM và cô lập nhiều tenant**. **DRA** mở rộng mô hình lên phân bổ theo claim và thuộc tính thiết bị khi platform hỗ trợ, chứ không thay thế việc kiểm tra driver, security, topology và application health.

Với workload GPU, hãy kiểm chứng theo chuỗi **resource name → Node allocatable → scheduler Events → device allocation → GPU visibility trong container → benchmark/telemetry thực tế**. Dùng quyền tối thiểu, quota, checkpoint, rollback và cleanup có kiểm soát để vận hành accelerator phù hợp mục tiêu trạng thái mong muốn và an toàn của Kubernetes.
