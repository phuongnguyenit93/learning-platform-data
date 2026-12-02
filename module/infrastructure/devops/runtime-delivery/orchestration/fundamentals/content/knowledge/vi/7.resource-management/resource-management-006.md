# Quản lý tài nguyên chuyên dụng như GPU hoặc thiết bị tăng tốc

Một workload cần GPU, FPGA hoặc thiết bị tăng tốc chuyên dụng phải được lập lịch trên node có đúng phần cứng và còn tài nguyên thiết bị phù hợp. CPU và bộ nhớ là tài nguyên phổ biến mà Kubernetes quản lý trực tiếp; nhiều thiết bị chuyên dụng được đưa vào cluster thông qua **extended resources** và **device plugin** của nhà cung cấp.

Khi cấu hình đúng, Pod có thể yêu cầu một số lượng thiết bị bằng khai báo tài nguyên. Scheduler chỉ chọn node có đủ tài nguyên được công bố; kubelet phối hợp với device plugin để cấp thiết bị cho container. Cơ chế này giúp workload khai báo nhu cầu phần cứng rõ ràng và cho phép controller quản lý vòng đời Pod như các workload khác.

## 1. Vì sao GPU và thiết bị tăng tốc cần cơ chế riêng?

GPU, FPGA, thiết bị xử lý video, SmartNIC hoặc accelerator khác không hoạt động giống CPU và bộ nhớ thông thường. Chúng thường cần driver, runtime, thư viện và cách cấp phát thiết bị riêng. Một container muốn dùng GPU cần được cấp quyền truy cập đúng thiết bị ở node, đồng thời phần mềm trong image phải tương thích với driver và runtime của host.

Các câu hỏi vận hành chính gồm:

- Node nào có thiết bị đúng loại và đúng phiên bản?
- Thiết bị còn trống bao nhiêu đơn vị để scheduler có thể đặt Pod?
- Một Pod nhận toàn bộ thiết bị hay được chia sẻ với Pod khác?
- Driver, runtime và device plugin có sẵn sàng trên node không?
- Thiết bị có yêu cầu CPU, bộ nhớ hoặc NUMA locality đặc biệt không?
- Khi Pod kết thúc, thiết bị có được thu hồi và cấp lại an toàn không?

Kubernetes không tự cài driver GPU hoặc tự biến một thiết bị vật lý thành tài nguyên có thể lập lịch. Nhà cung cấp phần cứng hoặc nền tảng cluster cần cung cấp các thành phần tích hợp tương ứng.

## 2. Extended resources

**Extended resource** là tài nguyên do quản trị viên hoặc thành phần tích hợp của nhà cung cấp công bố để Kubernetes có thể lập lịch. Tên tài nguyên thường có dạng `vendor-domain/resource-name`, ví dụ `nvidia.com/gpu` hoặc `example.com/fpga`.

Khác với CPU và bộ nhớ, extended resources thường được đếm theo số nguyên. Một node có thể công bố bốn GPU; scheduler có thể đặt các Pod yêu cầu tổng cộng tối đa bốn GPU trên node đó, tùy theo tài nguyên đã được cấp và điều kiện scheduling khác.

| Đặc điểm | CPU / bộ nhớ | Extended resource như GPU |
| --- | --- | --- |
| Cách biểu diễn | CPU có thể dùng millicore; bộ nhớ dùng byte hoặc đơn vị như Mi/Gi | Thường là số nguyên thiết bị hoặc đơn vị thiết bị do plugin công bố |
| Overcommit | Có thể cấu hình request và limit khác nhau; CPU có thể bị throttling, bộ nhớ có thể bị OOM | Scheduler không overcommit extended resource theo cách thông thường |
| Nguồn thông tin | Kubelet tổng hợp tài nguyên node và cấu hình | Device plugin đăng ký và báo thiết bị cho kubelet |
| Cấp phát cho container | Cgroup và cơ chế tài nguyên của runtime | Device plugin phối hợp cấp device cụ thể cho container |
| Khả năng chia sẻ | CPU và bộ nhớ thường được nhiều container dùng chung theo quota | Phụ thuộc thiết bị và cơ chế chia sẻ do plugin/nhà cung cấp hỗ trợ |

Kubernetes sử dụng tài nguyên được node công bố trong `Capacity` và `Allocatable` để đánh giá khả năng đặt Pod. `Capacity` thể hiện tổng lượng tài nguyên được nhận diện; `Allocatable` là lượng có thể phân bổ cho workload sau khi tính các phần dành cho hệ thống và cấu hình liên quan.

Với extended resources, chỉ định số lượng trong `limits` sẽ được dùng làm request tương ứng nếu không khai báo request riêng. Nếu khai báo cả request và limit, hai giá trị phải bằng nhau. Không thể yêu cầu phân số GPU bằng cú pháp extended resource thông thường; muốn chia sẻ hoặc phân vùng GPU cần cấu hình cơ chế chuyên biệt của nhà cung cấp.

## 3. Device plugin làm cầu nối giữa thiết bị và kubelet

Kubernetes định nghĩa Device Plugin API để nhà cung cấp tích hợp phần cứng chuyên dụng mà không phải sửa mã nguồn Kubernetes. Device plugin thường chạy như một DaemonSet trên các node cần thiết bị.

Luồng hoạt động tổng quát:

1. Device plugin phát hiện thiết bị vật lý hoặc thiết bị logic trên node, ví dụ GPU, FPGA hoặc accelerator.
2. Plugin đăng ký với kubelet và công bố tên extended resource cùng danh sách thiết bị có thể cấp phát.
3. Kubelet cập nhật thông tin tài nguyên của Node để control plane và scheduler biết node có bao nhiêu thiết bị.
4. Khi scheduler đặt Pod có yêu cầu thiết bị lên node, kubelet gọi plugin để cấp thiết bị cụ thể cho container.
5. Plugin có thể trả về thông tin cần thiết để container truy cập thiết bị, chẳng hạn device node, mount, biến môi trường hoặc cấu hình runtime theo cơ chế của plugin.
6. Khi container kết thúc, kubelet và plugin xử lý việc thu hồi thiết bị theo giao thức tích hợp.

```mermaid
sequenceDiagram
    participant P as Device plugin
    participant K as Kubelet
    participant N as Node API
    participant S as Scheduler
    participant C as Container runtime
    P->>K: Đăng ký device plugin
    P->>K: Báo danh sách thiết bị và trạng thái
    K->>N: Cập nhật Capacity / Allocatable
    S->>N: Đọc tài nguyên node
    S->>N: Gán Pod yêu cầu GPU vào node
    K->>P: Allocate thiết bị cho container
    P-->>K: Thông tin truy cập thiết bị
    K->>C: Tạo container với cấu hình thiết bị
    C-->>K: Container chạy
```

Device plugin không nhất thiết cài driver hoặc thư viện ứng dụng. Một triển khai GPU thường cần nhiều thành phần phối hợp: driver trên host, container runtime tích hợp, device plugin, image có thư viện người dùng tương thích và công cụ quản lý thiết bị của nhà cung cấp.

Nếu plugin dừng hoặc không đăng ký thành công, node có thể không công bố tài nguyên thiết bị cho scheduler. Nếu driver hoặc runtime lỗi, Pod có thể đã được lập lịch nhưng container vẫn không sử dụng được GPU.

## 4. Khai báo GPU trong Pod

Khi device plugin đã đăng ký và node công bố tài nguyên GPU, Pod có thể yêu cầu số GPU trong `resources.limits`.

Ví dụ một Job chạy tác vụ xử lý ảnh bằng một GPU:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: image-inference
spec:
  backoffLimit: 2
  template:
    metadata:
      labels:
        app: image-inference
    spec:
      restartPolicy: Never
      containers:
        - name: inference
          image: example.com/ml/image-inference:1.0
          args: ["--model", "/models/model.bin"]
          resources:
            limits:
              nvidia.com/gpu: 1
```

`nvidia.com/gpu` là tên tài nguyên thường được NVIDIA device plugin công bố; tên này không phải tài nguyên GPU mặc định của mọi cluster. Nếu dùng nhà cung cấp khác, hãy dùng đúng resource name do plugin của họ đăng ký. Image trong ví dụ cần chứa thư viện tương thích với driver và runtime của node.

Khi scheduler xử lý Pod, nó chỉ chọn node có đủ một đơn vị `nvidia.com/gpu` trong allocatable và đáp ứng các điều kiện khác. Kubelet trên node sau đó phối hợp với device plugin để cấp GPU cụ thể cho container.

### Chọn đúng node GPU

Extended resource thường đã giới hạn Pod vào node có thiết bị. Tuy nhiên, cluster có thể có nhiều loại GPU hoặc node được cấu hình khác nhau. Khi đó có thể dùng node label, node affinity và taint/toleration để chọn đúng nhóm máy.

Ví dụ node được quản trị viên gắn nhãn `accelerator.example.com/model: gpu-x` và taint để dành riêng cho workload GPU:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-worker
spec:
  restartPolicy: Never
  nodeSelector:
    accelerator.example.com/model: gpu-x
  tolerations:
    - key: accelerator
      operator: Equal
      value: "true"
      effect: NoSchedule
  containers:
    - name: worker
      image: example.com/ml/trainer:1.0
      resources:
        limits:
          nvidia.com/gpu: 1
```

`nodeSelector` yêu cầu Pod chỉ chạy trên node mang nhãn đã chọn. Toleration cho phép Pod được đặt lên node có taint tương ứng; toleration không tự chọn node. Pod vẫn phải yêu cầu GPU và thỏa các điều kiện scheduling khác. Nhãn và taint ở ví dụ là do quản trị viên quy ước, không được tự động tạo ra chỉ bằng manifest Pod.

Nếu cluster có nhiều loại accelerator, nên dùng nhãn mô tả model, kiến trúc, dung lượng bộ nhớ hoặc khả năng tương thích theo quy ước rõ ràng. Không nên dựa duy nhất vào tên node hoặc giả định mọi GPU trong cluster đều tương đương.

## 5. Tài nguyên GPU và cách chia sẻ thiết bị

Theo cách triển khai phổ biến, một yêu cầu `nvidia.com/gpu: 1` cấp một GPU cho container. Việc nhiều Pod có thể dùng chung một GPU phụ thuộc cấu hình plugin và khả năng phần cứng; Kubernetes không tự chia bộ nhớ GPU hay bảo đảm cách ly giữa các tiến trình chỉ vì hai Pod cùng được đặt trên một node.

Một số cách sử dụng phổ biến:

| Cách cấp phát | Cách hoạt động | Ưu điểm và giới hạn |
| --- | --- | --- |
| GPU nguyên chiếc (exclusive device) | Một workload được cấp một hoặc nhiều GPU vật lý | Dễ dự đoán hiệu năng và cách ly hơn; mức sử dụng có thể thấp nếu workload nhỏ |
| MIG (Multi-Instance GPU) | Phần cứng hỗ trợ chia một GPU tương thích thành các instance có tài nguyên riêng | Có thể cấp phát các instance tách biệt; phụ thuộc model GPU, driver và cấu hình plugin |
| Time-slicing | Plugin cho nhiều workload luân phiên sử dụng cùng GPU | Tăng mức sử dụng thiết bị; không tương đương cách ly phần cứng hoặc bảo đảm dung lượng bộ nhớ GPU riêng |
| Cơ chế chia sẻ/MPS của nhà cung cấp | Runtime hoặc plugin điều phối nhiều tiến trình dùng GPU | Hành vi, giới hạn và mức cách ly phụ thuộc triển khai cụ thể |

### MIG

MIG là tính năng phần cứng trên một số dòng GPU tương thích, cho phép chia GPU thành các instance với phần tài nguyên compute và bộ nhớ được phân vùng theo cấu hình hỗ trợ. Device plugin có thể công bố từng instance như một loại extended resource riêng, ví dụ các tên tài nguyên có tiền tố `nvidia.com/mig-...` tùy cấu hình.

Scheduler nhìn các instance được công bố như các đơn vị tài nguyên có thể cấp phát. Người vận hành cần cấu hình MIG trên node, cài driver/plugin tương thích và xác minh resource name thực tế trước khi viết manifest. Không phải mọi model GPU đều hỗ trợ MIG.

### Time-slicing

Time-slicing cho phép nhiều workload chia sẻ thời gian sử dụng GPU. Một số device plugin có thể công bố nhiều đơn vị logic cho một GPU vật lý để scheduler đặt nhiều Pod. Tuy nhiên, các đơn vị logic này không nhất thiết có bộ nhớ GPU riêng hoặc khả năng cách ly lỗi như một MIG instance. Một workload tiêu thụ toàn bộ bộ nhớ hoặc làm GPU quá tải có thể ảnh hưởng workload khác.

Không nên xem số lượng tài nguyên logic do time-slicing công bố là số GPU vật lý độc lập. Hãy kiểm tra cách plugin tính số lượng, giới hạn concurrency, chính sách giám sát và mức cách ly thực tế.

## 6. Topology, NUMA và hiệu năng

Trong một số node, GPU, NIC và CPU được kết nối qua các socket hoặc NUMA node khác nhau. Nếu container sử dụng CPU ở một NUMA node nhưng GPU hoặc NIC ở NUMA node khác, dữ liệu có thể phải đi qua liên kết nội bộ, làm tăng độ trễ hoặc giảm băng thông.

Kubernetes có các cơ chế hỗ trợ căn chỉnh tài nguyên ở cấp node:

- **CPU Manager:** có thể cấp CPU core độc quyền cho container theo chính sách cấu hình, thường hữu ích với workload cần hiệu năng ổn định.
- **Topology Manager:** thu thập gợi ý topology từ CPU Manager, Device Manager và các thành phần liên quan để cố gắng căn chỉnh tài nguyên theo NUMA locality.
- **Device plugin topology hints:** plugin có thể báo thiết bị gắn với NUMA node nào để kubelet đưa thông tin vào quyết định căn chỉnh.
- **Node affinity và topology spread:** chọn nhóm node hoặc phân bố workload qua các miền phù hợp, ví dụ node có loại GPU hoặc vùng mạng mong muốn.

Topology Manager là cơ chế ở cấp kubelet trên từng node; nó không thay thế scheduler và không tự di chuyển workload giữa node. Hiệu quả căn chỉnh phụ thuộc chính sách Topology Manager, cấu hình CPU Manager, plugin và phần cứng. Với workload nhạy hiệu năng, cần kiểm tra NUMA topology thực tế và benchmark thay vì giả định rằng yêu cầu GPU tự động bảo đảm CPU/GPU locality tối ưu.

## 7. Kết hợp GPU với CPU, bộ nhớ và storage

Một Pod dùng GPU vẫn tiêu thụ CPU và bộ nhớ hệ thống. Nếu chỉ yêu cầu GPU mà không khai báo CPU/memory requests, scheduler có thể đặt Pod lên node còn GPU nhưng thiếu tài nguyên CPU hoặc bộ nhớ phù hợp cho tác vụ.

Ví dụ cấu hình rõ cả tài nguyên hệ thống lẫn GPU:

```yaml
resources:
  requests:
    cpu: "4"
    memory: 16Gi
  limits:
    cpu: "8"
    memory: 24Gi
    nvidia.com/gpu: 1
```

Đây là phần `resources` minh họa trong container. Khi khai báo extended resource, nếu chỉ đặt limit GPU thì Kubernetes dùng cùng giá trị làm request; nếu khai báo cả hai thì request và limit GPU phải bằng nhau. CPU và memory có thể có request và limit khác nhau theo chính sách tài nguyên của workload.

Các workload ML thường cần thêm dữ liệu mô hình và tập dữ liệu. PVC, object storage hoặc cache cục bộ có thể ảnh hưởng thời gian khởi động và hiệu năng. Nếu volume gắn với zone cụ thể, scheduler phải đồng thời thỏa ràng buộc storage và yêu cầu GPU; một node có GPU trống chưa chắc là node hợp lệ cho Pod.

## 8. Vận hành và bảo mật thiết bị chuyên dụng

Thiết bị tăng tốc thường cần quyền truy cập vào device node và driver trên host. Vì vậy, cần quản lý chuỗi cung cấp phần mềm và quyền truy cập chặt chẽ.

- Dùng driver và device plugin từ nguồn đáng tin cậy, ghim phiên bản tương thích với kernel, runtime và phiên bản Kubernetes của cluster.
- Chỉ cài plugin trên node có phần cứng tương ứng; thường dùng node selector, affinity hoặc cấu hình DaemonSet phù hợp.
- Giới hạn workload vào nhóm node GPU bằng label và taint nếu cluster có mục tiêu phân vùng tài nguyên.
- Không cấp `privileged`, mount toàn bộ `/dev` hoặc truy cập host filesystem cho ứng dụng nếu không có lý do kỹ thuật rõ ràng.
- Dùng ServiceAccount và RBAC theo nguyên tắc quyền tối thiểu. Pod ứng dụng thông thường không cần quyền quản trị Node hoặc device plugin.
- Giám sát nhiệt độ, mức sử dụng, bộ nhớ thiết bị, lỗi phần cứng và tình trạng driver bằng công cụ phù hợp của nhà cung cấp.
- Kiểm soát image và thư viện CUDA/ROCm hoặc runtime tương ứng để tránh xung đột với driver trên node.

Device plugin có thể cần quyền cao để truy cập thiết bị và socket của kubelet. Đây là thành phần hạ tầng nên cần được triển khai, cập nhật và kiểm soát như một phần đáng tin cậy của node; không nên sao chép quyền đó sang mọi Pod sử dụng GPU.

## 9. Resource quota và phân bổ thiết bị giữa namespace

Khi nhiều nhóm cùng dùng một cluster GPU, quản trị viên cần giới hạn lượng thiết bị mỗi namespace được phép yêu cầu. Kubernetes ResourceQuota có thể áp dụng quota cho extended resources bằng trường request tương ứng.

Ví dụ giới hạn namespace được yêu cầu tối đa bốn GPU:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: gpu-quota
  namespace: ml-team
spec:
  hard:
    requests.nvidia.com/gpu: "4"
```

Tên resource phải khớp chính xác với tên được device plugin công bố. Quota giới hạn tổng yêu cầu trong namespace; nó không tạo thêm GPU, không bảo đảm thiết bị luôn rảnh và không tự chia công bằng giữa các Pod. Scheduler vẫn phải tìm node có thiết bị khả dụng và đáp ứng mọi constraint.

Với cluster dùng nhiều loại GPU hoặc MIG, nên thiết lập quota riêng theo từng resource name và theo dõi mức sử dụng thực tế. Có thể kết hợp PriorityClass để xác định thứ tự ưu tiên khi thiếu tài nguyên, nhưng preemption có thể gây gián đoạn workload thấp ưu tiên và cần được thiết kế cẩn thận.

## 10. Dynamic Resource Allocation

Device plugin phù hợp với nhiều loại thiết bị có thể được công bố như số lượng tài nguyên trên node. Với thiết bị cần lựa chọn phức tạp hơn — chẳng hạn cần thuộc tính cụ thể, cấu hình động hoặc nhóm thiết bị — Kubernetes có cơ chế **Dynamic Resource Allocation (DRA)** trong các phiên bản hỗ trợ.

DRA bổ sung mô hình khai báo yêu cầu thiết bị và cấp phát thông qua các resource claim cùng driver. Tùy phiên bản Kubernetes, feature gate, API được bật và khả năng của driver, người vận hành có thể sử dụng các đối tượng như `DeviceClass`, `ResourceClaim` hoặc `ResourceClaimTemplate` để mô tả nhu cầu thiết bị.

DRA không phải cấu hình thay thế phổ quát cho device plugin trong mọi cluster. Trước khi áp dụng, cần xác minh phiên bản control plane/kubelet, trạng thái API, driver và tài liệu của nhà cung cấp. Với bài toán GPU cơ bản, extended resource qua device plugin vẫn là cách tiếp cận phổ biến và dễ hiểu.

## 11. Chẩn đoán khi Pod không nhận được GPU

Khi Pod không được lập lịch hoặc container không thấy thiết bị, hãy tách lỗi thành ba lớp: thiết bị chưa được công bố, scheduler không thể đặt Pod, hoặc container được tạo nhưng runtime/driver không cấp quyền truy cập đúng.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Node không hiển thị `nvidia.com/gpu` | Driver hoặc device plugin chưa cài, plugin không đăng ký với kubelet | `kubectl describe node <node>`; kiểm tra Pod và log device plugin |
| Pod ở `Pending` với `Insufficient nvidia.com/gpu` | Không còn GPU allocatable, Pod yêu cầu nhiều GPU hơn khả năng node hoặc quota không đủ | Kiểm tra `Allocatable`, Pod requests, ResourceQuota và các Pod đang giữ thiết bị |
| Pod `Pending` dù node còn GPU | Node selector, affinity, taint/toleration, CPU/memory hoặc volume constraint không phù hợp | `kubectl describe pod <pod>` và đọc toàn bộ sự kiện `FailedScheduling` |
| Pod chạy nhưng không thấy GPU | Runtime, device plugin allocation, device node hoặc thư viện trong image sai | Kiểm tra log container, cấu hình runtime và công cụ như `nvidia-smi` nếu image có |
| Ứng dụng báo lỗi CUDA/ROCm hoặc driver mismatch | Phiên bản thư viện trong image không tương thích driver host | Đối chiếu phiên bản driver, runtime và framework theo ma trận tương thích của nhà cung cấp |
| GPU báo unhealthy hoặc plugin restart | Lỗi phần cứng, driver, plugin hoặc kubelet | Kiểm tra log plugin, log node, sự kiện và công cụ quản lý phần cứng |
| Hiệu năng thấp khi nhiều Pod dùng chung GPU | Time-slicing, tranh chấp bộ nhớ hoặc compute, locality không tối ưu | Kiểm tra cấu hình sharing, mức sử dụng GPU, NUMA và benchmark từng workload |

Các lệnh khởi đầu:

```bash
# Xem tài nguyên được node công bố
kubectl describe node <node-name>

# Xem Pod và sự kiện lập lịch
kubectl get pods -A -o wide
kubectl describe pod <pod-name>
kubectl get events -A --sort-by=.metadata.creationTimestamp

# Tìm Pod device plugin theo nhãn triển khai của cluster
kubectl get pods -A -o wide
kubectl logs -n <plugin-namespace> <device-plugin-pod>

# Kiểm tra quota namespace
kubectl describe resourcequota -n <namespace>
```

Tên namespace, Pod và label của device plugin phụ thuộc cách cài đặt. `kubectl describe node` cho biết tài nguyên được công bố cho scheduler; kiểm tra bên trong container mới xác nhận runtime và thư viện ứng dụng thực sự nhìn thấy thiết bị.

## 12. Những nhầm lẫn thường gặp

- **Kubernetes tự phát hiện mọi GPU:** không đúng. Cần driver và device plugin hoặc cơ chế tích hợp thiết bị phù hợp để công bố tài nguyên.
- **Có GPU trên node nghĩa là Pod có thể dùng GPU:** không đúng nếu plugin chưa đăng ký, resource name không khớp, node bị taint hoặc driver/runtime lỗi.
- **`nvidia.com/gpu` là tài nguyên mặc định của Kubernetes:** không đúng. Đây là tên do plugin của nhà cung cấp công bố.
- **Có thể yêu cầu `0.5` GPU bằng extended resource thông thường:** không đúng. Extended resource dùng số lượng nguyên; chia sẻ hoặc phân vùng cần cơ chế như MIG hoặc time-slicing do plugin hỗ trợ.
- **Time-slicing tương đương MIG:** không đúng. Time-slicing luân phiên sử dụng thiết bị và không tự tạo phân vùng bộ nhớ/phần cứng riêng như MIG.
- **Scheduler tự chọn GPU tốt nhất theo bộ nhớ trống hoặc nhiệt độ:** không mặc định. Scheduler lập lịch dựa trên tài nguyên và constraint được công bố; lựa chọn chuyên sâu cần tích hợp hoặc driver hỗ trợ.
- **Pod được cấp GPU thì CPU và bộ nhớ hệ thống không còn quan trọng:** không đúng. Workload vẫn cần requests/limits CPU, memory, storage và network phù hợp.
- **Tăng quota sẽ tạo thêm GPU:** không đúng. Quota chỉ giới hạn quyền yêu cầu trong namespace, còn năng lực phụ thuộc phần cứng và node allocatable.

## Tự kiểm tra

**Tình huống 1:** Một node có bốn GPU vật lý nhưng `kubectl describe node` không hiển thị `nvidia.com/gpu`. Bạn sẽ kiểm tra những thành phần nào trước khi sửa manifest Pod?

**Tình huống 2:** Một Job yêu cầu `nvidia.com/gpu: 1` nhưng ở trạng thái `Pending` với `Insufficient nvidia.com/gpu`. Những nguyên nhân nào có thể giải thích tình trạng này?

**Tình huống 3:** Nhóm ML muốn chia một GPU cho nhiều Pod. Hãy giải thích khác biệt giữa MIG và time-slicing, và vì sao không thể chỉ khai báo `0.5` GPU.

**Tình huống 4:** Pod đã chạy trên node GPU nhưng ứng dụng báo không tìm thấy CUDA device. Vì sao đây có thể là lỗi runtime hoặc image thay vì lỗi scheduler?

Gợi ý trả lời:

1. Kiểm tra driver trên node, trạng thái device plugin, log plugin và việc plugin đăng ký với kubelet. Khi plugin công bố tài nguyên thành công, node mới hiển thị extended resource.
2. Có thể GPU đã được Pod khác cấp, allocatable thấp hơn yêu cầu, Pod bị giới hạn bởi quota, node không thỏa affinity/taint hoặc tài nguyên CPU/memory/volume không phù hợp.
3. MIG chia phần cứng tương thích thành các instance có tài nguyên được phân vùng; time-slicing cho nhiều workload luân phiên dùng GPU và không bảo đảm cách ly phần cứng/bộ nhớ tương đương. Extended resource thông thường đếm đơn vị nguyên; muốn chia sẻ cần cấu hình plugin/driver chuyên biệt.
4. Scheduler chỉ xác định node có tài nguyên và đặt Pod. Việc container thực sự truy cập GPU còn phụ thuộc device plugin allocation, runtime, device node, driver host và thư viện tương thích trong image.

Khi quản lý GPU hoặc thiết bị tăng tốc, hãy xác minh toàn bộ chuỗi từ phần cứng, driver và device plugin đến resource name, scheduling và runtime trong container. Manifest chỉ mô tả nhu cầu; khả năng sử dụng thiết bị phụ thuộc việc node công bố đúng tài nguyên và cấp phát thiết bị thành công.
