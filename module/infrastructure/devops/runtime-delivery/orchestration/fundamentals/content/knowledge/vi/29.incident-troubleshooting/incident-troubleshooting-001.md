# Workload không được lập lịch do thiếu tài nguyên hoặc ràng buộc không phù hợp

## 1. Nhận diện đúng sự cố scheduling

Khi một workload được tạo trong Kubernetes, Pod có thể ở trạng thái Pending trước khi container được chạy. Một nguyên nhân phổ biến là scheduler không tìm được node phù hợp với yêu cầu tài nguyên hoặc các ràng buộc placement của Pod.

Pod Pending không đồng nghĩa chắc chắn với lỗi scheduler. Pending là trạng thái rộng, có thể xuất hiện khi:

- Pod chưa được scheduler gán node.
- Pod đã được gán node nhưng kubelet chưa tải image hoặc chưa tạo được container.
- Pod đang chờ PersistentVolume được bind hoặc volume được attach/mount.
- Pod có scheduling gate chưa được gỡ nên scheduler chưa xử lý.

Nếu admission từ chối yêu cầu tạo Pod, object Pod thường không được lưu. Khi đó, hãy kiểm tra Event FailedCreate của Deployment/ReplicaSet hoặc controller tạo Pod, cùng thông báo từ API server; đây không phải một Pod Pending.

Vì vậy, bước đầu tiên là xác định Pod đã có node hay chưa và đọc Events. Nếu trường nodeName còn trống và Event có lý do FailedScheduling, cần tập trung vào scheduler. Nếu nodeName đã có nhưng container chưa chạy, cần điều tra kubelet, image, volume hoặc runtime.

Trong module điều phối container, scheduler là thành phần chọn node cho Pod dựa trên tài nguyên và các ràng buộc. Deployment, StatefulSet và Job có thể tiếp tục tạo Pod, nhưng chúng không tự quyết định Pod chạy trên node nào.

## 2. Pod đi qua những bước nào trước khi được chạy?

Khi một Pod mới được tạo:

1. API server xác thực và lưu Pod object sau khi admission hoàn tất.
2. Pod chưa được gán node được đưa vào hàng đợi scheduling.
3. Scheduler chọn một Pod trong queue để xử lý.
4. Scheduler lọc các node không đáp ứng yêu cầu.
5. Scheduler chấm điểm các node còn lại và chọn node phù hợp.
6. Scheduler thực hiện các bước reserve/permit/bind theo cấu hình plugin.
7. Pod được bind vào node; kubelet trên node nhận Pod.
8. Kubelet chuẩn bị volume, image, network và khởi động container.

~~~mermaid
flowchart TD
    A[Pod được tạo] --> B[Scheduling queue]
    B --> C[PreFilter]
    C --> D[Filter nodes]
    D --> E{Có node phù hợp?}
    E -- Không --> F[FailedScheduling event]
    F --> B
    E -- Có --> G[Score nodes]
    G --> H[Reserve / Permit / Bind]
    H --> I[Pod được gán node]
    I --> J[Kubelet chuẩn bị volume, image, network]
    J --> K[Container được khởi động]
~~~

Kubernetes Scheduler Framework có nhiều extension point như QueueSort, PreFilter, Filter, PostFilter, PreScore, Score, Reserve, Permit, PreBind, Bind và PostBind. Plugin được bật trong từng scheduler profile sẽ thực hiện các bước tương ứng. Không phải cluster nào cũng dùng cùng một bộ plugin hoặc cùng cấu hình.

### 2.1. Filter và Score khác nhau

- **Filter:** loại node không thể chạy Pod, ví dụ không đủ CPU, thiếu GPU, không khớp nodeSelector hoặc không thỏa taint/toleration.
- **Score:** xếp hạng các node còn lại theo chính sách như cân bằng tải, affinity, topology hoặc mức độ phù hợp của tài nguyên.

Nếu tất cả node bị loại ở bước Filter, Pod không được bind. Nếu nhiều node hợp lệ, Score giúp chọn node phù hợp nhất theo plugin và trọng số đang cấu hình. Node có điểm cao nhất không nhất thiết là node có CPU utilization thấp nhất.

### 2.2. Scheduler không nhìn CPU usage như cách nhìn của người vận hành

Scheduler chủ yếu dùng resource requests để xác định một node còn đủ tài nguyên cho Pod hay không. CPU usage hiện tại thấp không có nghĩa node còn đủ CPU theo accounting của scheduler. Ngược lại, node có CPU usage cao nhưng tổng requests thấp vẫn có thể được xem là còn chỗ để schedule.

Đây là điểm quan trọng khi chẩn đoán: cần xem requests đã được phân bổ, allocatable và các ràng buộc; không chỉ xem biểu đồ CPU/RAM usage.

## 3. Đọc trạng thái Pod và Events trước khi thay đổi cấu hình

Bắt đầu bằng các lệnh:

~~~bash
# Xem Pod và node đã được gán hay chưa
kubectl get pods -n production -o wide

# Xem toàn bộ chi tiết, conditions và Events của Pod
kubectl describe pod <pod-name> -n production

# Xem các Event mới nhất trong namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Xem YAML của Pod, đặc biệt spec.nodeName và spec scheduling
kubectl get pod <pod-name> -n production -o yaml
~~~

Trong output của kubectl describe pod, chú ý:

- **Node:** nếu là <none>, Pod chưa được bind vào node.
- **Events:** tìm FailedScheduling, lý do và số node bị loại.
- **Requests/Limits:** kiểm tra CPU, memory, ephemeral-storage và extended resources.
- **Node-Selectors/Affinity:** xem điều kiện placement bắt buộc.
- **Tolerations:** xem Pod có chấp nhận taint của node hay không.
- **Volumes:** xem PVC, StorageClass và thông tin volume.
- **Scheduler Name:** xác định scheduler nào chịu trách nhiệm.

Một Event điển hình:

~~~text
Warning  FailedScheduling  default-scheduler
0/6 nodes are available:
2 Insufficient cpu,
1 Insufficient memory,
2 node(s) didn't match Pod's node affinity/selector,
1 node(s) had untolerated taint.
~~~

Thông báo này cho biết có nhiều nhóm nguyên nhân đồng thời. Không nên chỉ sửa một điều kiện rồi kết luận đã xử lý xong; scheduler cần tìm được ít nhất một node thỏa tất cả điều kiện bắt buộc.

## 4. Kiểm tra CPU, memory và Node Allocatable

### 4.1. Capacity và Allocatable

Mỗi node có:

- **Capacity:** tổng tài nguyên node báo cáo.
- **Allocatable:** phần tài nguyên Kubernetes có thể phân phối cho Pod sau khi dành phần cho hệ điều hành, kubelet và các thành phần hệ thống.
- **Allocated requests:** tổng requests của các Pod đã được scheduler đặt trên node.

Tài nguyên có thể schedule thường được tính theo allocatable trừ phần requests đã phân bổ, với các quy tắc accounting tương ứng của từng loại tài nguyên.

~~~bash
# Xem Capacity, Allocatable và Allocated resources
kubectl describe node <node-name>

# Xem trạng thái và nhãn của node
kubectl get nodes --show-labels

# Xem usage hiện tại nếu Metrics Server đang hoạt động
kubectl top nodes
kubectl top pods -n production
~~~

Phần Allocated resources trong kubectl describe node hữu ích hơn kubectl top khi điều tra FailedScheduling. kubectl top thể hiện usage gần thời điểm đo; scheduler cần đối chiếu requests với allocatable.

### 4.2. Requests quyết định khả năng đặt Pod

Giả sử một node có 8 vCPU Capacity và 7.500m CPU Allocatable. Các Pod đang chiếm 6.500m requests. Pod mới yêu cầu 1.500m CPU thì không thể được đặt trên node đó, dù CPU usage thực tế chỉ 20%.

Ví dụ:

| Thông số | CPU |
| --- | ---: |
| Node Capacity | 8.000m |
| Node Allocatable | 7.500m |
| Tổng requests đã đặt | 6.500m |
| Phần còn lại theo requests | 1.000m |
| Pod mới yêu cầu | 1.500m |
| Kết quả | Không đủ CPU để schedule |

Nếu Pod yêu cầu 800m CPU, node có thể đủ CPU theo requests, nhưng vẫn phải kiểm tra memory, storage, taints, affinity, volume topology và các điều kiện khác.

### 4.3. Scheduler tính requests của Pod như thế nào?

Với Pod thông thường có các container ứng dụng chạy đồng thời, scheduler xét tổng requests của các container đó. Với init container kiểu chạy tuần tự truyền thống, mức request cần tính còn phụ thuộc container có request lớn nhất so với tổng request của các container ứng dụng. Pod overhead nếu được cấu hình cũng được tính vào yêu cầu tài nguyên.

Không nên cộng requests một cách tùy tiện chỉ từ một container. Hãy xem toàn bộ Pod spec, initContainers, overhead và các tính năng sidecar/init container của phiên bản Kubernetes đang dùng.

### 4.4. Requests và limits có vai trò khác nhau

| Trường | Vai trò chính | Ảnh hưởng tới scheduling |
| --- | --- | --- |
| CPU request | Phần CPU được dùng để tính khả năng đặt Pod và làm cơ sở chia CPU tương đối | Có |
| Memory request | Phần memory được dùng để tính khả năng đặt Pod | Có |
| CPU limit | Giới hạn CPU tối đa; có thể dẫn tới throttling | Không trực tiếp, trừ khi request được default từ limit |
| Memory limit | Giới hạn memory; vượt giới hạn có thể bị OOM kill | Không trực tiếp, trừ khi request được default từ limit |
| Ephemeral-storage request | Dung lượng lưu trữ tạm cần tính khi đặt Pod | Có |
| Extended resource request | Yêu cầu tài nguyên đặc biệt như GPU | Có |

Nếu không khai báo request, scheduler có thể xem request là 0 đối với tài nguyên đó, trừ khi admission/defaulting đặt giá trị khác. Nếu một limit được khai báo mà request không có, Kubernetes có thể đặt request bằng limit. LimitRange cũng có thể cung cấp default request và limit trong namespace.

## 5. Kiểm tra thiếu tài nguyên theo từng loại

### 5.1. CPU

Các biểu hiện:

- Event có Insufficient cpu.
- Pod requests CPU lớn hơn phần allocatable còn lại trên mọi node phù hợp.
- Node pool không có đủ node có cấu hình CPU phù hợp.

Hướng xử lý:

1. Đối chiếu request với usage thực tế và mục tiêu latency.
2. Kiểm tra request có bị đặt quá cao do default LimitRange hay không.
3. Xem có thể tăng node pool hoặc thêm node size phù hợp không.
4. Xem workload batch/không quan trọng có thể chuyển sang node pool khác không.
5. Không giảm request chỉ để Pod schedule nếu điều đó làm mất khả năng bảo đảm hiệu năng.

### 5.2. Memory

Memory là tài nguyên khó overcommit an toàn hơn CPU. Pod request quá lớn có thể không schedule dù memory usage trung bình thấp. Giảm request thiếu căn cứ có thể làm node chịu áp lực memory và gây eviction hoặc OOM.

Kiểm tra:

- Request và limit của từng container.
- Working set và đỉnh sử dụng trong giờ cao điểm.
- OOMKilled và restart history.
- Node memory pressure.
- DaemonSet và workload hệ thống đang chiếm allocatable.

### 5.3. Ephemeral storage

Container writable layer, log và emptyDir có thể sử dụng ephemeral storage của node. Nếu Pod khai báo ephemeral-storage request, scheduler cần tính tài nguyên này. Disk pressure cũng có thể khiến node bị taint và không nhận Pod mới.

Kiểm tra request/limit ephemeral-storage, kích thước log, emptyDir, image filesystem và node condition DiskPressure. Tăng CPU/RAM không giải quyết được lỗi thiếu ephemeral storage.

### 5.4. Extended resources và GPU

GPU, FPGA hoặc tài nguyên do device plugin công bố thường được biểu diễn thành extended resource, ví dụ nvidia.com/gpu. Scheduler chỉ có thể đặt Pod trên node quảng bá đủ tài nguyên và thỏa các ràng buộc khác.

~~~yaml
resources:
  limits:
    nvidia.com/gpu: 1
~~~

Với extended resources, request thường được biểu diễn qua limit nếu chỉ khai báo limit. Các tài nguyên này không thể được overcommit theo cách CPU thông thường. Cần kiểm tra device plugin, node labels, allocatable và số thiết bị còn khả dụng.

### 5.5. Số lượng Pod tối đa trên node

Node có giới hạn số Pod có thể chạy, phụ thuộc cấu hình kubelet và hạ tầng mạng. Nếu vượt giới hạn, scheduler có thể báo Too many pods dù CPU và memory vẫn còn.

Kiểm tra allocatable pods, số Pod hiện có, giới hạn IP/ENI của cloud CNI và cấu hình maxPods của node pool.

## 6. NodeSelector và Node Affinity

### 6.1. NodeSelector

nodeSelector yêu cầu node có tất cả label được chỉ định. Nếu không node nào có đủ label, Pod không được schedule.

~~~yaml
spec:
  nodeSelector:
    workload-tier: high-memory
    kubernetes.io/os: linux
~~~

Kiểm tra label:

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -l workload-tier=high-memory
~~~

Label có thể bị thiếu, sai chính tả hoặc chỉ tồn tại trên node pool đã scale về 0. Hãy xác minh label thực tế thay vì đoán từ tên node.

### 6.2. Node affinity

Node affinity biểu diễn điều kiện placement linh hoạt hơn:

- requiredDuringSchedulingIgnoredDuringExecution: điều kiện bắt buộc khi schedule; nếu label node đổi sau khi Pod đã chạy, riêng điều kiện này không tự evict Pod.
- preferredDuringSchedulingIgnoredDuringExecution: ưu tiên nhưng không bắt buộc.

Ví dụ:

~~~yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: workload-tier
              operator: In
              values:
                - high-memory
                - compute
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
~~~

Các nodeSelectorTerms được kết hợp theo OR; các biểu thức trong cùng một term được kết hợp theo AND. Nếu dùng required affinity với nhiều điều kiện, cần kiểm tra node có thỏa toàn bộ tổ hợp hay không.

### 6.3. Sửa lỗi affinity an toàn

Khi Pod không schedule:

1. Xem nodeSelector và required node affinity.
2. Lấy danh sách node thực tế và label.
3. Kiểm tra node pool có node đang hoạt động hay không.
4. Xác nhận điều kiện đó thực sự cần cho workload.
5. Nếu không cần, nới lỏng hoặc chuyển một số điều kiện thành preferred.
6. Nếu cần, bổ sung node pool/label đúng chuẩn.

Không gỡ điều kiện bắt buộc về phần cứng, vùng dữ liệu hoặc mức độ bảo mật chỉ để làm Pod chạy được trên một node bất kỳ.

## 7. Taints và Tolerations

Taint được gắn lên node để đẩy Pod không phù hợp ra khỏi node. Pod cần có toleration tương ứng mới có thể được schedule lên node có taint đó.

Các effect:

- **NoSchedule:** không schedule Pod mới nếu không tolerate taint.
- **PreferNoSchedule:** cố gắng tránh node đó, nhưng có thể schedule nếu cần.
- **NoExecute:** có thể ngăn Pod mới và evict Pod đang chạy nếu Pod không tolerate taint. Toleration có thể đặt tolerationSeconds để Pod chỉ ở lại trong một khoảng thời gian xác định.

Ví dụ node dành riêng cho workload batch:

~~~bash
kubectl taint nodes worker-batch-01 dedicated=batch:NoSchedule
~~~

Pod cần toleration:

~~~yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: batch
    effect: NoSchedule
~~~

Toleration chỉ cho phép Pod chấp nhận taint; nó không tự chọn node đó. Nếu muốn Pod chỉ chạy trên node batch, kết hợp toleration với nodeSelector hoặc node affinity.

### 7.1. Các taint trạng thái node thường gặp

Kubernetes có thể thêm taint theo node condition hoặc trạng thái quản trị node:

- node.kubernetes.io/not-ready
- node.kubernetes.io/unreachable
- node.kubernetes.io/memory-pressure
- node.kubernetes.io/disk-pressure
- node.kubernetes.io/pid-pressure
- node.kubernetes.io/unschedulable

DaemonSet có thể có toleration mặc định cho một số taint để tiếp tục chạy trên node. Không nên sao chép các toleration hệ thống sang workload ứng dụng nếu không có lý do rõ ràng.

### 7.2. Chẩn đoán taint

~~~bash
kubectl describe node <node-name>
kubectl get nodes -o json
kubectl get pods -n production -o yaml
~~~

Trong node description, kiểm tra Taints và Conditions. Trong Pod spec, kiểm tra tolerations. Đối chiếu chính xác key, value, operator và effect.

Không xóa taint NotReady, Unreachable hoặc DiskPressure để ép workload schedule. Hãy xử lý node condition trước; taint có thể được controller tự thêm lại.

## 8. Pod Affinity, Anti-affinity và Topology Spread

### 8.1. Pod affinity

Pod affinity cho phép Pod ưu tiên hoặc bắt buộc đặt gần các Pod khác theo label và topology domain. Ví dụ, một worker có thể cần chạy cùng zone với cache để giảm latency.

### 8.2. Pod anti-affinity

Pod anti-affinity yêu cầu Pod tránh đặt cùng topology domain với Pod có label nhất định. Điều này hữu ích để phân tán replica, nhưng cấu hình required quá chặt có thể khiến replica mới không schedule khi số node hoặc zone không đủ.

Ví dụ required anti-affinity theo hostname:

~~~yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: orders-api
        topologyKey: kubernetes.io/hostname
~~~

Với cấu hình này, hai Pod cùng app không được đặt trên cùng node. Nếu Deployment yêu cầu 5 replica nhưng chỉ có 3 node phù hợp, một số Pod có thể Pending.

### 8.3. Topology spread constraints

Topology spread constraints giúp phân bố Pod theo zone, hostname hoặc topology domain khác:

~~~yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: orders-api
~~~

maxSkew giới hạn chênh lệch số Pod giữa các topology domain được xét. Với DoNotSchedule, Pod sẽ không được đặt nếu việc thêm Pod làm vi phạm constraint. Với ScheduleAnyway, scheduler ưu tiên giảm skew nhưng vẫn có thể schedule khi không đạt phân bố lý tưởng.

Khi dùng DoNotSchedule, cần xác minh:

- Các node có label topology cần thiết.
- Có đủ zone/domain khả dụng.
- Pod hiện tại có được phân bố theo cùng selector hay không.
- Node pool có capacity ở các domain mà constraint cần dùng.
- Constraint có tương thích với anti-affinity và node affinity không.

Topology spread giúp tăng khả năng chịu lỗi theo vùng, nhưng điều kiện quá chặt có thể ngăn mở rộng workload.

## 9. Priority và preemption

Pod có PriorityClass cao hơn có thể được scheduler ưu tiên. Nếu không có node đủ chỗ, scheduler có thể xem xét preemption: evict Pod có priority thấp hơn để nhường tài nguyên cho Pod ưu tiên cao.

Preemption không tạo thêm tài nguyên; nó chuyển tài nguyên từ workload này sang workload khác. Vì vậy:

- Chỉ dùng PriorityClass cho workload có mức độ quan trọng thực sự khác nhau.
- Kiểm tra Pod thấp priority bị ảnh hưởng và khả năng phục hồi.
- Xem xét PodDisruptionBudget (PDB); scheduler cố gắng chọn tập victim ít vi phạm PDB hơn, nhưng PDB không phải bảo đảm tuyệt đối rằng preemption sẽ không làm gián đoạn workload.
- Không đặt mọi Pod thành priority cao, vì khi đó chính sách ưu tiên mất ý nghĩa.

Nếu Pod Pending do affinity, taint hoặc volume topology không phù hợp, preemption có thể không giúp được. Việc giải phóng CPU không làm node trở nên hợp lệ nếu node không thỏa ràng buộc bắt buộc.

## 10. Storage và volume topology

Pod có thể không schedule vì PVC chưa bind hoặc volume chỉ có thể dùng ở một topology domain nhất định.

Kiểm tra:

~~~bash
kubectl get pvc -n production
kubectl describe pvc <pvc-name> -n production
kubectl get storageclass
kubectl describe storageclass <storage-class-name>
kubectl get pv
~~~

Các nguyên nhân thường gặp:

- PVC chưa có PersistentVolume phù hợp.
- StorageClass dùng volumeBindingMode Immediate và volume được tạo ở zone không phù hợp với Pod.
- PersistentVolume có node affinity không khớp node.
- CSI driver hoặc storage backend chưa cung cấp volume.
- Node đã đạt giới hạn attach volume.
- Pod yêu cầu access mode hoặc kích thước không được storage class đáp ứng.

### 10.1. WaitForFirstConsumer

Với storage có topology theo zone, StorageClass dùng WaitForFirstConsumer có thể trì hoãn việc bind/provision volume cho tới khi scheduler xác định node phù hợp. Điều này giúp volume được tạo ở topology tương thích với Pod.

~~~yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-ssd
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
parameters:
  type: fast-ssd
~~~

Provisioner và parameters là ví dụ; phải thay theo CSI driver thực tế. Không nên sửa StorageClass production tùy tiện vì thay đổi có thể ảnh hưởng cách cấp phát volume mới và không nhất thiết thay đổi volume đã tồn tại.

### 10.2. StatefulSet và volume đã gắn với zone

Pod của StatefulSet có thể gắn với PVC riêng. Nếu volume hiện hữu nằm ở zone-a, Pod thường phải chạy ở node có thể truy cập volume đó. Nếu node pool chỉ còn ở zone-b, Pod có thể không schedule dù CPU và memory vẫn đủ.

Khi điều tra, kiểm tra PV node affinity, zone của volume, topology của node pool và khả năng attach của CSI. Không xóa PVC hoặc PV để thử lại nếu chưa có kế hoạch bảo vệ dữ liệu.

## 11. ResourceQuota và LimitRange

### 11.1. ResourceQuota

ResourceQuota giới hạn tổng tài nguyên hoặc số lượng object được phép trong namespace. Nếu namespace đã dùng hết quota, API server có thể từ chối tạo Pod ngay ở admission. Trong trường hợp này, Pod có thể không tồn tại; ReplicaSet hoặc controller sẽ ghi Event FailedCreate.

~~~bash
kubectl get resourcequota -n production
kubectl describe resourcequota -n production
kubectl get events -n production --sort-by=.metadata.creationTimestamp
~~~

Đọc phần Used và Hard để biết quota nào đã hết: requests.cpu, requests.memory, limits.cpu, limits.memory, pods hoặc extended resource quota.

### 11.2. LimitRange

LimitRange có thể đặt default request/limit hoặc giới hạn request/limit tối thiểu và tối đa cho container/Pod. Một default request lớn có thể làm Pod không schedule dù manifest không khai báo request rõ ràng.

~~~bash
kubectl get limitrange -n production
kubectl describe limitrange -n production
~~~

Đối chiếu Pod spec sau admission với LimitRange. Đừng chỉ xem file manifest trong repository vì defaulting có thể bổ sung giá trị trong object được lưu.

### 11.3. Phân biệt quota admission với scheduler

| Dấu hiệu | Tầng xảy ra | Hướng kiểm tra |
| --- | --- | --- |
| FailedCreate và quota exceeded | Admission/API server | ResourceQuota, LimitRange, controller Events |
| Pod tồn tại, node là <none>, FailedScheduling | Scheduler | Requests, node, taints, affinity, volume |
| Pod có node nhưng ContainerCreating kéo dài | Kubelet/volume/runtime | Events, image, CSI, CNI và node |
| Pod có node nhưng ImagePullBackOff | Kubelet/container image | Registry, image name, pull secret |

## 12. Node cordon, drain và trạng thái node

Node đã bị cordon sẽ không nhận Pod mới qua scheduler. Trạng thái này thường được dùng trước khi bảo trì hoặc nâng cấp node.

~~~bash
# Xem trạng thái node
kubectl get nodes

# Đánh dấu node không nhận Pod mới
kubectl cordon <node-name>

# Sau bảo trì, cho phép scheduler đặt Pod mới
kubectl uncordon <node-name>
~~~

Nếu node bị cordon ngoài dự kiến, Pod mới có thể không schedule dù tài nguyên node còn đủ. Kiểm tra spec.unschedulable và event. Không uncordon node đang lỗi chỉ để giảm số Pod Pending.

Drain là thao tác evict Pod theo quy trình bảo trì. Nó có thể bị PDB, local storage hoặc workload đặc biệt ngăn cản. Drain không phải cách khắc phục chung cho thiếu tài nguyên và cần thực hiện theo quy trình vận hành node.

## 13. Cluster Autoscaler và giới hạn scale-up

Cluster Autoscaler hoặc cơ chế node autoscaling tương đương có thể bổ sung node khi có Pod unschedulable và một node mới trong node group có thể làm Pod đó schedule được.

Autoscaler không thể giải quyết mọi Pod Pending:

- Node group không có loại máy đủ CPU/memory/GPU.
- Pod yêu cầu label hoặc taint mà node group mới không cung cấp.
- Pod anti-affinity/topology spread không thể thỏa với topology hiện có.
- PVC bị khóa vào zone khác.
- Node pool đã chạm max size hoặc quota cloud.
- Pod không thể schedule vì selector sai hoặc yêu cầu tài nguyên không hợp lệ.

Khi autoscaler không scale được, kiểm tra log/event của autoscaler, max size, cloud quota, node group labels/taints, zone và loại instance. Tăng max node count không giúp nếu node mới vẫn không thỏa ràng buộc.

### 13.1. HPA và Cluster Autoscaler có vai trò khác nhau

- **HPA** điều chỉnh số replica của workload dựa trên metric.
- **Cluster Autoscaler** điều chỉnh số node để có chỗ chạy Pod.

HPA có thể tạo thêm Pod, nhưng nếu không có node phù hợp, các Pod mới vẫn Pending. Cluster Autoscaler có thể thêm node nếu có node group tương thích và còn quota. Cả hai cần resource requests chính xác để quyết định scale hiệu quả.

## 14. SchedulerName và các trường hợp đặc biệt

Pod có trường schedulerName để chỉ định scheduler xử lý. Nếu Pod dùng một scheduler tùy chỉnh nhưng scheduler đó không chạy hoặc không theo dõi Pod, Pod có thể ở Pending mà default-scheduler không xử lý.

~~~bash
kubectl get pod <pod-name> -n production -o jsonpath='{.spec.schedulerName}'
kubectl get events -n production --sort-by=.metadata.creationTimestamp
~~~

Kiểm tra deployment, log và leader election của scheduler tùy chỉnh. Không thay schedulerName sang default một cách tự động nếu scheduler tùy chỉnh áp dụng chính sách placement hoặc kiểm soát tài nguyên riêng.

Trường spec.nodeName gán Pod trực tiếp vào một node và bỏ qua bước chọn node thông thường của scheduler. Đây không phải cách khắc phục FailedScheduling: nó có thể đưa Pod lên node không đủ tài nguyên hoặc không phù hợp, gây áp lực lên kubelet và node.

## 15. Quy trình chẩn đoán theo từng bước

Thực hiện theo thứ tự để thu hẹp nguyên nhân:

1. **Xác nhận Pod chưa được bind:** kiểm tra cột NODE và spec.nodeName.
2. **Đọc Event FailedScheduling:** ghi lại đầy đủ lý do và số node bị loại theo từng nhóm.
3. **Kiểm tra resource requests:** CPU, memory, ephemeral-storage, GPU và các extended resources.
4. **Kiểm tra node allocatable:** so sánh requests đã phân bổ với allocatable trên node phù hợp.
5. **Kiểm tra trạng thái node:** Ready, cordoned, taints, MemoryPressure, DiskPressure và PIDPressure.
6. **Kiểm tra placement rules:** nodeSelector, required node affinity, pod affinity/anti-affinity và topology spread.
7. **Kiểm tra storage:** PVC, PV, StorageClass, binding mode, zone và CSI attach limit.
8. **Kiểm tra quota/defaulting:** ResourceQuota, LimitRange và Event FailedCreate.
9. **Kiểm tra scheduler:** schedulerName, scheduler health, plugin và log nếu cần.
10. **Kiểm tra autoscaler:** node group phù hợp, max size, cloud quota và lỗi scale-up.
11. **Chọn thay đổi nhỏ nhất:** chỉnh request, bổ sung capacity hoặc sửa constraint sau khi xác định nguyên nhân.
12. **Theo dõi sau xử lý:** Pod được bind, container Ready, replica đủ và dịch vụ đáp ứng SLI.

### 15.1. Bảng ánh xạ Event sang nguyên nhân

| Event/reason thường gặp | Nguyên nhân cần kiểm tra | Hành động đầu tiên |
| --- | --- | --- |
| Insufficient cpu | CPU requests vượt phần còn lại | Xem allocated requests và request của Pod |
| Insufficient memory | Memory requests vượt phần còn lại | Kiểm tra requests, allocatable và node pool |
| Insufficient ephemeral-storage | Không đủ storage tạm theo requests | Kiểm tra node storage và ephemeral request |
| Too many pods | Node đạt giới hạn số Pod | Kiểm tra allocatable pods và CNI/IP capacity |
| node(s) didn't match Pod's node affinity/selector | Label hoặc required affinity không khớp | So sánh Pod rules với node labels |
| node(s) had untolerated taint | Pod thiếu toleration phù hợp | Kiểm tra node taints và workload placement policy |
| node(s) were unschedulable | Node cordoned hoặc không được schedule | Kiểm tra spec.unschedulable và bảo trì node |
| didn't match pod anti-affinity rules | Không có topology domain hợp lệ | Xem required anti-affinity và số node/domain |
| didn't satisfy topology spread constraints | Không thể thỏa maxSkew với domain hiện có | Kiểm tra topology labels, skew và policy |
| had volume node affinity conflict | PV chỉ khả dụng ở topology khác | Kiểm tra PV node affinity và zone |
| unbound immediate PersistentVolumeClaims | PVC chưa bind hoặc chưa có PV | Kiểm tra PVC, StorageClass và provisioner |
| node(s) exceed max volume count | Node chạm giới hạn attach volume | Kiểm tra CSI driver và số volume gắn trên node |
| Insufficient nvidia.com/gpu | Không đủ GPU allocatable | Kiểm tra device plugin và node GPU |

Thông báo chính xác có thể khác theo phiên bản Kubernetes, scheduler plugin và provider. Hãy dùng Event thực tế làm bằng chứng thay vì chỉ dựa trên bảng tham khảo.

## 16. Ví dụ thực hành: Deployment Pending do constraint quá chặt

Giả sử Deployment có 4 replica, yêu cầu chạy trên node có label workload-tier=compute và dùng required anti-affinity để mỗi replica nằm trên một hostname riêng. Cluster hiện chỉ có 2 node mang label đó.

Manifest rút gọn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      nodeSelector:
        workload-tier: compute
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: report-worker
              topologyKey: kubernetes.io/hostname
      containers:
        - name: worker
          image: registry.example.com/report-worker:2.1.0
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Hai replica đầu có thể được đặt lên hai node compute. Hai replica còn lại không thể được đặt vì required anti-affinity cấm dùng lại hostname và không có node compute thứ ba, thứ tư.

Các cách xử lý:

- Bổ sung node compute phù hợp nếu yêu cầu tách replica trên từng node là bắt buộc.
- Nếu workload chấp nhận chạy nhiều replica trên một node, chuyển anti-affinity thành preferred.
- Dùng topology spread theo zone hoặc hostname để phân bố mềm hơn, nếu mục tiêu là cân bằng chứ không phải cấm tuyệt đối.
- Xác minh node pool có autoscaler và giới hạn scale đủ lớn.

Không nên xóa anti-affinity trước khi hiểu lý do ban đầu, vì nó có thể được đặt để bảo vệ tính sẵn sàng khi mất node.

## 17. Các cách khắc phục thường dùng và rủi ro

| Biện pháp | Khi phù hợp | Rủi ro cần cân nhắc |
| --- | --- | --- |
| Điều chỉnh CPU/memory requests | Request không phản ánh usage và headroom thực tế | Thiếu tài nguyên khi tải tăng, throttling hoặc OOM |
| Thêm node hoặc tăng node size | Capacity thực sự không đủ | Chi phí, quota cloud và thời gian provision |
| Nới lỏng node affinity | Constraint không còn cần thiết | Workload có thể chạy sai phần cứng/vùng |
| Chuyển required thành preferred anti-affinity | Chấp nhận placement kém lý tưởng khi thiếu node | Replica có thể cùng node và tăng blast radius |
| Thêm toleration | Workload được phép chạy trên node chuyên dụng | Pod có thể vào node dành cho workload khác |
| Điều chỉnh topology spread | Domain không đủ hoặc skew policy quá chặt | Giảm mức phân tán failure domain |
| Sửa StorageClass/PV topology | Volume binding không phù hợp | Ảnh hưởng cấp phát volume và dữ liệu |
| Tăng ResourceQuota | Namespace bị giới hạn thấp hơn nhu cầu được duyệt | Tăng tranh chấp tài nguyên toàn cluster |
| Tăng max node group | Autoscaler bị giới hạn quy mô | Không hiệu quả nếu node mới vẫn không thỏa constraint |
| Dùng priority/preemption | Workload quan trọng cần ưu tiên | Workload thấp priority bị gián đoạn |

Mọi thay đổi nên được thực hiện theo quy trình quản lý cấu hình của môi trường. Với cluster dùng GitOps, cập nhật desired state trong Git để tránh thay đổi live bị controller hoàn tác.

## 18. Những lỗi chẩn đoán thường gặp

| Nhầm lẫn | Vì sao sai | Cách kiểm tra đúng |
| --- | --- | --- |
| Pod Pending luôn là scheduler lỗi | Pending có thể do image, volume hoặc kubelet sau khi bind | Kiểm tra NODE và Events |
| CPU usage thấp nghĩa là node còn chỗ | Scheduler xét requests và allocatable | Xem Allocated resources trong node description |
| Toleration khiến Pod chọn node có taint | Toleration chỉ bỏ qua rào cản taint | Kết hợp nodeSelector/affinity nếu cần chọn node |
| Tăng replica sẽ tự giải quyết thiếu capacity | Pod mới có thể tiếp tục Pending | Kiểm tra node pool và autoscaler |
| Thêm node bất kỳ sẽ giải quyết scheduling | Node mới có thể không có label, zone hoặc GPU phù hợp | Kiểm tra node group template |
| Hạ request luôn là cách nhanh nhất | Có thể gây OOM, throttling hoặc eviction | Đối chiếu usage đỉnh và mục tiêu hiệu năng |
| Xóa taint node lỗi để Pod chạy | Không sửa nguyên nhân NotReady/Pressure | Khôi phục node condition |
| Tắt anti-affinity luôn an toàn | Có thể dồn replica vào cùng node | Xác định yêu cầu availability trước khi sửa |
| PVC Pending là thiếu CPU | Storage binding có quy tắc riêng | Kiểm tra PVC/PV/StorageClass/CSI |
| Pod không tồn tại là scheduler không xếp được | Admission có thể đã từ chối tạo Pod | Kiểm tra FailedCreate và quota |

## 19. Checklist sau khi khắc phục

- [ ] Pod có nodeName và được bind vào node phù hợp.
- [ ] Node Ready và không còn taint bất thường chưa được xử lý.
- [ ] Resource requests phù hợp với capacity và workload profile.
- [ ] Affinity, anti-affinity, topology spread và tolerations đúng mục đích.
- [ ] PVC đã bind, volume attach/mount thành công và topology tương thích.
- [ ] ResourceQuota còn đủ và LimitRange không tạo default ngoài dự kiến.
- [ ] Node autoscaler đã scale thành công nếu cần thêm capacity.
- [ ] Container khởi động và readiness probe thành công.
- [ ] Deployment/StatefulSet có đủ Available replicas.
- [ ] Service có EndpointSlice phù hợp.
- [ ] Error ratio, latency và các SLI của dịch vụ đã trở lại mục tiêu.
- [ ] Cấu hình đã được cập nhật vào Git nếu cluster dùng GitOps.

## 20. Câu hỏi tự kiểm tra

1. Vì sao Pod Pending không luôn có nghĩa scheduler chưa tìm được node?
2. Scheduler dùng requests và allocatable như thế nào để xác định node còn chỗ?
3. CPU request khác CPU limit ra sao trong scheduling?
4. Vì sao node có CPU usage thấp vẫn có thể báo Insufficient cpu?
5. nodeSelector khác preferred node affinity ở điểm nào?
6. Toleration có tự chọn node mang taint không?
7. Required pod anti-affinity có thể làm Deployment thiếu replica như thế nào?
8. topologySpreadConstraints với DoNotSchedule ảnh hưởng ra sao khi thiếu zone?
9. WaitForFirstConsumer giúp xử lý volume topology thế nào?
10. ResourceQuota có thể khiến Pod không được tạo ra hay chỉ khiến Pod Pending?
11. HPA và Cluster Autoscaler giải quyết hai phần nào của bài toán capacity?
12. Khi nào preemption có thể giúp và vì sao nó không giải quyết được affinity conflict?

## 21. Kết luận

Workload không được lập lịch thường xuất phát từ một trong hai nhóm: node không còn đủ tài nguyên theo requests/allocatable, hoặc không node nào thỏa toàn bộ placement constraints. Storage topology, quota, taint, node condition, extended resources và autoscaler cũng có thể tham gia vào cùng một sự cố.

Hãy bắt đầu bằng việc xác nhận Pod đã được bind hay chưa, đọc FailedScheduling Events, rồi kiểm tra lần lượt tài nguyên, node, affinity/toleration, topology, storage và quota. Chỉ thay đổi điều kiện đã xác định là nguyên nhân; sau khi Pod được bind, tiếp tục xác minh kubelet, readiness, replica và SLI để chắc chắn dịch vụ đã phục hồi.
