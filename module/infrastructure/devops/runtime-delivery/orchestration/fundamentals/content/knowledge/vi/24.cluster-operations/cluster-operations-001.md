# Thêm, rút và thay thế nút mà vẫn duy trì ứng dụng

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, node là nơi Kubernetes đặt Pod và cung cấp CPU, memory, storage, network cùng container runtime. Khi cluster cần tăng capacity, bảo trì hệ điều hành, nâng cấp kubelet hoặc thay máy lỗi, người vận hành phải thêm, rút hoặc thay node mà vẫn giữ đủ Pod sẵn sàng phục vụ.

Thao tác node không chỉ là tăng hoặc giảm số máy trong node pool. Cần kiểm tra capacity ở failure domain còn lại, phân bố replica, PodDisruptionBudget (PDB), storage topology, workload stateful, DaemonSet và thời gian graceful shutdown. Quy trình phổ biến là bổ sung node mới, xác nhận node đã sẵn sàng, cordon node cũ, drain Pod theo chính sách disruption, xác minh ứng dụng rồi mới deprovision node.

## 1. Vai trò của node trong cluster

Một Kubernetes Node là máy vật lý hoặc máy ảo tham gia cluster. Trên node thường có:

- kubelet: đăng ký node, nhận Pod được gán và quản lý vòng đời container.
- Container runtime: tải image, tạo sandbox và chạy container.
- CNI plugin: cấu hình network cho Pod.
- CSI components: kết nối storage khi workload cần volume.
- Kube-proxy hoặc thành phần dataplane tương đương: thực thi đường đi Service tùy cấu hình cluster.
- DaemonSet hệ thống: log agent, metrics agent, network agent, storage agent và node security agent.

Node báo trạng thái qua các condition như Ready, MemoryPressure, DiskPressure, PIDPressure và NetworkUnavailable. Node Ready chỉ cho biết kubelet và các điều kiện cơ bản đang đáp ứng; không chứng minh mọi workload trên node có đủ capacity hoặc dependency đều khỏe.

## 2. Phân biệt thêm node, cordon, drain và deprovision

| Thao tác | Tác dụng | Ảnh hưởng workload |
|---|---|---|
| Add/provision | Tạo máy mới và cho node tham gia cluster | Tăng capacity sau khi node Ready và được scheduler sử dụng |
| Cordon | Đánh dấu node unschedulable | Pod hiện tại tiếp tục chạy; Pod mới không được schedule vào node |
| Drain | Evict các Pod phù hợp khỏi node qua API | Controller tạo Pod thay thế trên node khác nếu có capacity |
| Deprovision | Tắt/xóa máy trong hạ tầng hoặc giảm node pool | Node mất khỏi cluster; workload phải được di chuyển hoặc phục hồi |
| Delete Node object | Xóa đối tượng Node khỏi Kubernetes API | Không tự xóa VM/máy vật lý ở cloud provider |

Cordon không di chuyển Pod. Drain thực hiện cordon và eviction; cần kiểm tra PodDisruptionBudget và trạng thái workload. Xóa Node object cũng không thay thế bước deprovision máy ở hạ tầng.

## 3. Lập kế hoạch trước khi thay node

Trước khi bảo trì hoặc thay máy, xác định:

- Node cần thay, node pool, zone/rack và workload đang chạy trên đó.
- Capacity hiện có và capacity còn lại sau khi mất node.
- Replica Ready/Available, topology spread và anti-affinity.
- PDB của từng workload bị ảnh hưởng.
- PVC, PV, local storage, volume attachment và topology của StorageClass.
- DaemonSet, static Pod và workload có hostPath/host namespace.
- Thời gian startup, image pull, readiness và graceful termination.
- Quota, autoscaler limits, IP Pod và giới hạn tài nguyên của cloud provider.
- Backup/replication và quorum đối với database hoặc workload stateful.
- Mục tiêu SLO, cửa sổ bảo trì và cách rollback.

Không bắt đầu drain chỉ vì node đã cũ hoặc có cảnh báo. Trước tiên cần chứng minh cluster còn đủ capacity để đặt lại workload và các dependency có thể tiếp tục phục vụ.

## 4. Tính capacity sau khi rút một node

Scheduler đặt Pod dựa trên requests và các ràng buộc scheduling. Nếu một node có 8 CPU allocatable và 32 GiB memory allocatable, các Pod trên node có thể đang dùng ít hơn nhưng tổng requests đã chiếm phần lớn capacity.

Ví dụ, cluster có ba node với capacity allocatable tương đương:

| Node | CPU allocatable | CPU requests đã đặt | Memory allocatable | Memory requests đã đặt |
|---|---:|---:|---:|---:|
| node-a | 8 CPU | 6 CPU | 32 GiB | 24 GiB |
| node-b | 8 CPU | 5 CPU | 32 GiB | 20 GiB |
| node-c | 8 CPU | 5 CPU | 32 GiB | 20 GiB |

Nếu rút node-a, node-b và node-c chỉ còn tổng 16 CPU allocatable và 64 GiB memory allocatable. Workload trên node-a cần thêm 6 CPU requests và 24 GiB memory requests; tổng requests sau khi chuyển sẽ là 16 CPU và 64 GiB, chưa tính DaemonSet, Pod overhead, system reservation và headroom. Trên thực tế, không thể coi cluster đã đủ capacity chỉ vì phép cộng vừa bằng allocatable.

Cần dành headroom cho:

- DaemonSet và system Pod trên mỗi node.
- Pod surge trong rolling update hoặc Pod thay thế sau eviction.
- CPU/memory biến động và workload tăng tải.
- Node failure tiếp theo trong cùng failure domain.
- Pod IP, volume attach, ephemeral storage và quota.
- Scheduler constraints khiến capacity rảnh không nằm đúng node/zone cần thiết.

## 5. Thêm node vào cluster

Với managed Kubernetes, cách phổ biến là tăng desired size của managed node group hoặc node pool. Với cluster tự quản lý, cần provision máy, cài runtime/kubelet, cấp bootstrap credential và đăng ký node theo quy trình của cluster.

Quy trình tổng quát:

1. Chọn node pool, instance type, zone và capacity phù hợp workload.
2. Tăng số node hoặc tạo máy mới bằng công cụ quản lý hạ tầng.
3. Chờ node đăng ký và condition Ready.
4. Kiểm tra kubelet/container runtime version và node allocatable.
5. Xác nhận CNI, CSI, kube-proxy/dataplane và DaemonSet hệ thống đã chạy.
6. Kiểm tra label, taint, topology zone/hostname và extended resources.
7. Thử schedule một workload kiểm soát trước khi rút node cũ.

Lệnh kiểm tra:

~~~~bash
# Xem node và trạng thái
kubectl get nodes -o wide

# Xem condition, taint, label và allocatable
kubectl describe node <new-node>

# Xem Pod hệ thống trên node mới
kubectl get pods -A -o wide --field-selector spec.nodeName=<new-node>

# Xem capacity và usage hiện tại nếu Metrics Server hoạt động
kubectl top node <new-node>
~~~~

Node mới ở trạng thái Ready nhưng có taint NoSchedule hoặc thiếu label mà workload yêu cầu thì vẫn có thể không nhận Pod. Hãy xác nhận scheduler có thể đặt đúng workload trước khi bắt đầu drain node cũ.

## 6. Kiểm tra node mới có thực sự dùng được

Không chỉ kiểm tra Ready=True. Cần xác nhận:

- CNI đã cấp Pod IP và Pod có thể giao tiếp.
- DNS hoạt động từ Pod trên node.
- CSI có thể attach/mount volume mà workload cần.
- Image registry truy cập được và image pull thành công.
- Node có đúng zone, instance type, architecture và accelerator.
- Taint/toleration, node affinity và topology spread phù hợp.
- DaemonSet bắt buộc đã Ready.
- Resource allocatable đủ cho Pod requests và system overhead.

Có thể chạy một Pod kiểm tra có nodeSelector vào node mới, thực hiện DNS lookup, kết nối service nội bộ và mount một PVC thử nghiệm. Xóa workload kiểm tra sau khi xác minh.

## 7. Labels và taints khi quản lý node pool

Labels mô tả thuộc tính node để scheduler chọn vị trí, ví dụ:

- node.kubernetes.io/instance-type: loại instance.
- topology.kubernetes.io/zone: zone.
- kubernetes.io/hostname: hostname.
- Label riêng cho node pool, GPU, workload class hoặc mức độ tin cậy.

Taint ngăn Pod không có toleration phù hợp được schedule vào node. Một số effect thường gặp:

- NoSchedule: không schedule Pod mới nếu không tolerate.
- PreferNoSchedule: scheduler cố tránh node nếu có lựa chọn khác.
- NoExecute: có thể evict Pod hiện có không tolerate taint.

Ví dụ node pool dành cho workload batch:

~~~~bash
kubectl label node <node-name> workload-class=batch
kubectl taint node <node-name> workload-class=batch:NoSchedule
~~~~

Pod batch cần nodeSelector/affinity và toleration tương ứng. Taint/toleration là công cụ scheduling; chúng không thay thế RBAC, admission policy hoặc network isolation. Không thêm toleration rộng vào mọi Pod vì điều đó làm mất tác dụng phân tách node pool.

## 8. Cordon node trước khi drain

Lệnh kubectl cordon đánh dấu node unschedulable để scheduler không đặt Pod mới vào node đó:

~~~~bash
kubectl cordon <old-node>
kubectl get node <old-node>
~~~~

Node vẫn ở trạng thái Ready nếu kubelet khỏe, nhưng cột SchedulingDisabled cho biết node đã bị cordon. Pod đang chạy không bị dừng và không tự di chuyển.

Cordon tạo khoảng thời gian quan sát trước khi eviction. Kiểm tra xem workload có tạo Pod mới trên node đó do controller khác hoặc thao tác thủ công hay không; Pod có toleration đặc biệt vẫn có thể có hành vi scheduling khác tùy cấu hình cluster.

## 9. Drain node qua Eviction API

Drain yêu cầu Kubernetes evict các Pod phù hợp khỏi node. Eviction API có thể tôn trọng PodDisruptionBudget để hạn chế số Pod bị gián đoạn tự nguyện.

~~~~bash
kubectl drain <old-node> \
  --ignore-daemonsets \
  --timeout=10m
~~~~

Cờ --ignore-daemonsets cần thiết vì drain không tự xóa Pod do DaemonSet quản lý; DaemonSet controller chịu trách nhiệm duy trì Pod trên node còn phù hợp. Drain có thể dừng hoặc bị chặn nếu có PDB không cho phép eviction, Pod không được controller quản lý hoặc điều kiện khác chưa đáp ứng.

Không thêm cờ --delete-emptydir-data một cách máy móc. Cờ này xác nhận cho phép xóa Pod có dữ liệu trong emptyDir; dữ liệu local tạm sẽ mất khi Pod bị xóa. Chỉ dùng khi đã xác nhận dữ liệu có thể tạo lại hoặc không cần giữ.

Không dùng cờ --force để vượt qua cảnh báo Pod không được controller quản lý nếu chưa hiểu rõ hậu quả. Pod không có controller có thể không được tạo lại sau khi eviction.

## 10. PodDisruptionBudget bảo vệ số Pod khả dụng

PDB đặt giới hạn cho voluntary disruption qua Eviction API, ví dụ drain node:

~~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: checkout-api
~~~~

Với ba replica Ready, minAvailable bằng 2 cho phép tối đa một Pod bị voluntary disruption tại một thời điểm nếu các điều kiện khác đáp ứng. Nếu workload chỉ còn hai Pod Ready, drain có thể bị chặn cho tới khi có thêm Pod Ready hoặc policy được thay đổi sau khi đánh giá rủi ro.

Có thể dùng maxUnavailable thay cho minAvailable. Chọn một trong hai trường theo cách diễn đạt mục tiêu; không khai báo cả hai cùng lúc. PDB không điều khiển rolling update của Deployment; rollout dùng maxSurge và maxUnavailable trong Deployment strategy.

PDB không bảo vệ khỏi node crash hoặc mọi lỗi involuntary. Nếu node đột ngột mất, số Pod có thể giảm dưới PDB. PDB cũng không bảo đảm Pod mới được schedule thành công; cluster vẫn cần capacity.

## 11. Vì sao drain có thể bị chặn?

Nguyên nhân thường gặp:

- PDB không cho phép thêm disruption vì số Pod Ready đã ở mức tối thiểu.
- Node còn Pod không được quản lý bởi Deployment, ReplicaSet, StatefulSet hoặc Job.
- Pod sử dụng local storage/emptyDir và drain cần xác nhận mất dữ liệu.
- Pod có finalizer hoặc đang shutdown lâu.
- Node khác không đủ CPU/memory hoặc không thỏa affinity/toleration.
- PVC không thể attach vào node đích hoặc volume bị giới hạn topology.
- Quota namespace không đủ để tạo Pod thay thế.
- Pod mới không Ready vì image, probe, secret hoặc dependency lỗi.

Không giải quyết bằng cách bỏ qua mọi kiểm tra. Hãy xác định loại Pod và lý do eviction bị chặn, rồi chọn biện pháp phù hợp: bổ sung capacity, scale replica, xử lý PDB, chuyển dữ liệu, hoặc lên kế hoạch downtime cho workload không thể di chuyển an toàn.

## 12. Phân bố replica để node failure không làm mất dịch vụ

Nếu tất cả replica nằm trên cùng một node, drain hoặc mất node có thể làm dịch vụ mất toàn bộ capacity. Cần phân tán Pod qua hostname và zone theo mục tiêu availability.

Ví dụ topology spread:

~~~~yaml
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: checkout-api
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
~~~~

Constraint theo hostname cố gắng phân bố Pod đều giữa các node; constraint theo zone khuyến khích phân bố giữa các zone. DoNotSchedule bảo vệ phân bố cứng nhưng có thể làm Pod Pending khi thiếu node phù hợp. ScheduleAnyway ưu tiên cân bằng nhưng vẫn cho phép schedule khi không đạt skew.

Topology spread chỉ điều khiển placement. Nó không tạo node, không bảo đảm capacity ở zone khác và không thay thế PDB hoặc load test sau khi mất node.

## 13. Thay node theo quy trình add-before-remove

Khi thay node cũ bằng node mới, cách an toàn thường là add-before-remove:

1. Bổ sung node mới vào đúng node pool/failure domain.
2. Xác minh node Ready, CNI/CSI và DaemonSet hoạt động.
3. Kiểm tra capacity và thử schedule workload.
4. Cordon node cũ để ngừng nhận Pod mới.
5. Drain node cũ, theo dõi PDB và Pod replacement.
6. Xác nhận Pod mới Ready/Available và Service có endpoint phù hợp.
7. Kiểm tra metric, latency, error rate và dependency.
8. Deprovision máy cũ qua node group/cloud provider hoặc hệ thống hạ tầng.
9. Xác nhận Node object được xóa tự động hoặc xóa theo quy trình của nền tảng.
10. Theo dõi cluster sau thay đổi và cập nhật inventory.

Nếu deprovision trước khi drain, workload có thể mất đột ngột và volume có thể cần recovery. Nếu chỉ xóa Node object mà không deprovision VM, chi phí và máy cũ có thể vẫn tồn tại ngoài cluster.

## 14. Drain và workload do DaemonSet quản lý

DaemonSet thường chạy một Pod trên mỗi node phù hợp, ví dụ CNI agent, log collector hoặc node monitoring agent. Drain cần cờ --ignore-daemonsets vì các Pod này được quản lý theo node và sẽ không được di chuyển theo cách Deployment Pod được di chuyển.

Khi node bị xóa, DaemonSet controller sẽ duy trì Pod trên các node còn phù hợp. Trước khi deprovision node, xác nhận các DaemonSet quan trọng đã chạy trên node mới. Nếu CNI hoặc CSI DaemonSet chưa Ready, Pod ứng dụng có thể không tạo network hoặc mount volume đúng cách.

Static Pod được kubelet quản lý từ manifest trên node và thường có mirror Pod trong API. Chúng không được di chuyển bằng Deployment controller. Node control plane tự quản lý cần quy trình riêng để bảo trì static Pod và control plane component.

## 15. Workload stateful và PersistentVolume

Workload stateful cần kế hoạch riêng vì Pod có thể gắn với PVC/PV, identity và dữ liệu trên node.

- PVC/PV có thể bị giới hạn theo zone hoặc topology.
- Volume kiểu ReadWriteOnce thường chỉ được mount read-write trên một node tại một thời điểm theo semantics của driver.
- Sau khi Pod cũ kết thúc, CSI cần detach volume khỏi node cũ rồi attach vào node mới.
- Nếu node cũ mất kết nối, volume có thể vẫn được coi là attached; force detach sai thời điểm có thể gây corruption.
- Local PersistentVolume gắn dữ liệu với node cụ thể và không tự di chuyển sang node khác.
- Database cần duy trì replication, quorum và thứ tự thay member.

Trước khi drain stateful workload:

1. Kiểm tra backup, snapshot và replication lag.
2. Xác nhận node đích nằm trong topology mà volume hỗ trợ.
3. Kiểm tra trạng thái member/quorum của database.
4. Dừng hoặc chuyển leader theo hướng dẫn của operator/database.
5. Evict từng Pod theo thứ tự được hỗ trợ.
6. Chờ detach/attach và Pod Ready.
7. Xác nhận dữ liệu, replication và quorum trước khi tiếp tục member tiếp theo.

Không force delete Pod hoặc detach volume chỉ để drain hoàn tất nhanh hơn. Nếu node bị hỏng cứng, làm theo quy trình recovery của CSI driver và nhà cung cấp storage.

## 16. StatefulSet và quorum

StatefulSet duy trì ordinal và identity ổn định. Khi Pod bị evict, controller có thể tạo lại Pod cùng ordinal trên node khác nếu storage và scheduling cho phép. Với database có quorum, thay một member có thể ảnh hưởng khả năng đọc/ghi hoặc bầu leader.

Ví dụ nhóm database có ba voter thường cần hai phiếu để đạt majority. Nếu drain hai member cùng lúc, hệ thống có thể mất quorum. PDB có thể giảm nguy cơ voluntary eviction nhưng cần cấu hình đúng selector và không thay thế hiểu biết về quorum.

Thực hiện bảo trì từng member, chờ replication ổn định rồi mới tiếp tục. Tuân thủ hướng dẫn operator và database về rolling restart, membership change, failover và recovery.

## 17. emptyDir, hostPath và local data

emptyDir sống theo vòng đời Pod. Khi drain evict Pod và Pod được tạo lại ở node khác, dữ liệu emptyDir của Pod cũ không được chuyển sang Pod mới.

hostPath trỏ tới filesystem của node. Nếu Pod được tạo lại trên node khác, đường dẫn đó có thể không tồn tại hoặc chứa dữ liệu khác. Local PV có node affinity và không thể được coi như storage dùng chung.

Trước khi drain, kiểm tra volume:

~~~~bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get pvc -n <namespace>
kubectl get pv
~~~~

Nếu dữ liệu local cần giữ, phải sao lưu hoặc di chuyển theo quy trình ứng dụng trước khi eviction. Cờ delete-emptydir-data là xác nhận chấp nhận mất dữ liệu tạm, không phải tùy chọn khôi phục dữ liệu.

## 18. Node autoscaler và scale-down

Cluster Autoscaler hoặc node autoscaling của nhà cung cấp có thể thêm node khi Pod Pending do thiếu capacity và có node group phù hợp. Khi node ít được sử dụng, autoscaler có thể đề xuất scale-down bằng cách cordon/drain node và di chuyển Pod.

Scale-down có thể bị chặn bởi:

- PDB không cho phép eviction.
- Pod có local storage hoặc annotation ngăn disruption theo chính sách autoscaler.
- Pod không được controller quản lý.
- Node affinity hoặc taint khiến Pod không thể chuyển sang node khác.
- Không có node group phù hợp hoặc capacity còn lại không đủ.
- Volume topology và attachment không cho phép di chuyển.

Autoscaler không thay thế kế hoạch bảo trì. Nếu cần giữ capacity ngay lập tức khi một node lỗi, phải có headroom hoặc node dự phòng; node mới được provision có độ trễ.

## 19. Bảo trì và nâng cấp phiên bản node

Nâng cấp OS, kernel, kubelet hoặc container runtime thường được thực hiện theo node pool và từng đợt:

1. Kiểm tra Kubernetes version skew policy và tương thích runtime/CNI/CSI.
2. Tạo hoặc nâng node pool mới theo chiến lược của nền tảng.
3. Xác minh node mới Ready và system DaemonSet tương thích.
4. Cordon/drain node cũ theo từng node hoặc batch nhỏ.
5. Quan sát workload, PDB, storage và error rate.
6. Mở rộng đợt tiếp theo khi hệ thống ổn định.
7. Xóa node cũ và cập nhật inventory.

Managed Kubernetes có thể cung cấp surge capacity hoặc rolling node upgrade. Tham số maxUnavailable/maxSurge và hành vi drain khác nhau theo nhà cung cấp; đọc đúng tài liệu của node pool đang dùng. Không giả định nâng cấp control plane và node pool là một thao tác đồng thời.

## 20. Graceful shutdown và thời gian drain

Khi Pod bị eviction, Kubernetes yêu cầu Pod kết thúc và áp dụng terminationGracePeriodSeconds. Ứng dụng có thể nhận SIGTERM, chạy preStop hook, ngừng nhận traffic mới và hoàn tất request đang xử lý.

Để giảm lỗi trong lúc thay node:

- Readiness phải chuyển false khi ứng dụng bắt đầu drain.
- Proxy/load balancer cần thời gian cập nhật endpoint.
- HTTP server cần ngừng nhận request mới và hoàn tất request đang chạy.
- Worker cần ngừng lấy job mới, hoàn tất hoặc nhả lease.
- Consumer cần ack message sau khi xử lý thành công và để message chưa hoàn tất được retry.
- Ứng dụng phải thoát trước khi hết grace period hoặc có quy trình recovery khi bị kill.

Thời gian drain của node phụ thuộc Pod chậm nhất, PDB, eviction, volume và scheduling. Đặt timeout vận hành đủ dài và theo dõi tiến độ thay vì kết thúc máy theo một mốc cứng không xét trạng thái Pod.

## 21. Quy trình thay node có kiểm soát

~~~~mermaid
flowchart TD
    A[Đánh giá SLO, PDB, storage và capacity] --> B[Thêm node mới]
    B --> C{Node Ready và system agents khỏe?}
    C -->|Không| D[Điều tra node mới, giữ node cũ]
    D --> B
    C -->|Có| E[Kiểm tra placement và capacity]
    E --> F[Cordon node cũ]
    F --> G[Drain qua Eviction API]
    G --> H{Pod đã di chuyển và Ready?}
    H -->|Không| I[Điều tra PDB, scheduling, volume]
    I --> G
    H -->|Có| J[Kiểm tra SLO và endpoint]
    J --> K[Deprovision node cũ]
    K --> L[Theo dõi cluster sau thay thế]
~~~~

Nếu bước kiểm tra node mới thất bại, giữ node cũ và dừng quy trình. Nếu drain bị chặn, không xóa máy để ép tiến độ; hãy xử lý nguyên nhân và đánh giá lại ảnh hưởng availability.

## 22. Các lệnh vận hành thường dùng

~~~~bash
# Xem node và trạng thái scheduling
kubectl get nodes
kubectl describe node <node-name>

# Ngăn scheduler đặt Pod mới lên node
kubectl cordon <node-name>

# Di chuyển Pod qua Eviction API
kubectl drain <node-name> --ignore-daemonsets --timeout=10m

# Xem PDB và số disruption còn cho phép
kubectl get pdb -A
kubectl describe pdb <pdb-name> -n <namespace>

# Xem Pod đang nằm trên node nào
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# Xem PVC/PV và topology
kubectl get pvc -A
kubectl get pv
kubectl describe pvc <pvc-name> -n <namespace>

# Xem workload và endpoint sau khi drain
kubectl get deployments,statefulsets -A
kubectl get endpointslices -A

# Cho phép node nhận Pod mới nếu hủy kế hoạch bảo trì
kubectl uncordon <node-name>
~~~~

kubectl uncordon chỉ cho phép scheduler đặt Pod mới trở lại; nó không tự khôi phục Pod đã bị drain. Controller workload phải tạo Pod thay thế theo desired state.

## 23. Tình huống: drain bị PDB chặn

Một API có ba replica và PDB minAvailable bằng 2. Một Pod đang NotReady do dependency lỗi, nên chỉ còn hai Pod Available. Khi drain node chứa một trong hai Pod này, Eviction API có thể từ chối vì sẽ làm số Pod khả dụng thấp hơn hai.

Cách xử lý:

1. Kiểm tra kubectl describe pdb và số disruptionsAllowed.
2. Xác định vì sao replica không Ready.
3. Khôi phục Pod hoặc tăng replica nếu cluster còn capacity.
4. Chờ Pod mới Ready/Available.
5. Thực hiện lại drain khi PDB cho phép.

Chỉ thay đổi PDB sau khi đánh giá SLO và có phê duyệt phù hợp. Giảm minAvailable để drain nhanh có thể làm dịch vụ mất khả năng chịu lỗi trong thời gian bảo trì.

## 24. Tình huống: Pod Pending sau khi drain

Node cũ đã cordon và drain; Pod thay thế được tạo nhưng Pending. Các nguyên nhân thường gặp:

- Node còn lại không đủ CPU/memory requests.
- Pod có nodeSelector/affinity chỉ khớp node cũ.
- Toleration hoặc taint không phù hợp.
- Topology spread yêu cầu zone/hostname hiện không còn capacity.
- PVC chỉ khả dụng ở zone khác hoặc CSI chưa detach volume cũ.
- Namespace ResourceQuota đã hết.
- Pod IP hoặc giới hạn số Pod trên node đã đạt ngưỡng.

Dùng kubectl describe pod để xem FailedScheduling events, sau đó kiểm tra node allocatable, label, taint, quota và PVC. Nếu workload không thể schedule, giữ node cũ nếu còn khả năng và khôi phục capacity trước khi deprovision.

## 25. Tình huống: node cũ mất kết nối đột ngột

Khi node NotReady hoặc unreachable, Pod có thể ở Unknown/Terminating và controller có thể tạo Pod thay thế theo cơ chế node failure detection. Đây là disruption không tự nguyện; PDB không thể ngăn mất node và không bảo đảm tránh downtime.

Với workload stateful, Pod thay thế có thể không khởi động vì volume vẫn được attach vào node cũ. Không force detach khi chưa xác định node cũ đã dừng ghi dữ liệu; cần theo quy trình recovery của cloud provider/CSI để tránh hai node cùng ghi một volume.

Sau khi node phục hồi hoặc được xác nhận đã mất, kiểm tra:

- Node condition và lease/heartbeat.
- Pod cũ, Pod mới và UID.
- Volume attachment và CSI events.
- Database replication/quorum.
- EndpointSlice và request error rate.
- Node group/cloud instance để thay máy và xóa tài nguyên cũ.

## 26. Checklist trước, trong và sau bảo trì

**Trước khi bảo trì**

- Xác định đúng node, node pool và failure domain.
- Kiểm tra capacity và headroom sau khi rút node.
- Kiểm tra PDB, replicas Ready/Available và topology spread.
- Kiểm tra DaemonSet, static Pod, local storage, PVC/PV và volume attachment.
- Xác nhận backup, replication và quorum cho workload stateful.
- Bổ sung node thay thế và kiểm tra CNI/CSI/DaemonSet.
- Thông báo cửa sổ bảo trì và chuẩn bị rollback.

**Trong khi bảo trì**

- Cordon node cũ.
- Drain theo từng node hoặc batch nhỏ.
- Theo dõi PDB, eviction, Pod Pending và termination.
- Kiểm tra Pod mới Ready/Available và Service endpoints.
- Theo dõi latency, error rate, saturation và business SLI.
- Dừng quy trình nếu capacity hoặc SLO suy giảm ngoài ngưỡng.

**Sau khi bảo trì**

- Deprovision máy cũ qua hệ thống hạ tầng phù hợp.
- Xác nhận Node object và cloud instance đã được xử lý.
- Kiểm tra node count, allocatable, DaemonSet và autoscaler.
- Xác minh PVC/PV, database quorum và dữ liệu.
- Kiểm tra workload distribution và endpoint.
- Cập nhật inventory, maintenance record và runbook.
- Theo dõi cluster qua một khoảng thời gian ổn định.

## 27. Những điểm cần nắm vững

- Thêm node chỉ tăng capacity khi node đã Ready, có CNI/CSI/DaemonSet và thỏa scheduling constraints.
- Cordon ngừng nhận Pod mới; drain evict Pod qua API; deprovision xóa máy ở hạ tầng.
- Drain cần cờ ignore-daemonsets; dữ liệu emptyDir có thể mất nếu chấp nhận xóa Pod.
- PDB giới hạn voluntary disruption nhưng không bảo vệ khỏi node crash và không thay thế capacity planning.
- Replica cần phân bố qua node/zone bằng topology spread hoặc anti-affinity để giảm ảnh hưởng failure domain.
- StatefulSet, PVC, local PV và database quorum cần quy trình bảo trì riêng; không force detach volume tùy tiện.
- Autoscaler có thể thêm/rút node nhưng chịu quota, thời gian provision, PDB và scheduling constraints.
- Node replacement an toàn thường theo add-before-remove: thêm node mới, xác minh, cordon/drain node cũ, kiểm tra ứng dụng rồi mới deprovision.
- Pod Running/Ready, EndpointSlice, latency và business SLI cần được kiểm tra sau mỗi đợt drain.
- Xóa Node object không tự xóa máy cloud; cần hoàn tất deprovision và cập nhật inventory.

Khi thêm, rút và thay thế node theo từng bước có kiểm soát, cluster duy trì đủ capacity và failure tolerance trong lúc bảo trì, còn workload có thời gian phục hồi và storage được xử lý theo đúng vòng đời.
