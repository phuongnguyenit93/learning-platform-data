# Lập kế hoạch bảo trì với dung lượng dự phòng và ảnh hưởng tới workload

Trong Kubernetes, bảo trì node không chỉ là khởi động lại máy hoặc nâng cấp hệ điều hành. Khi một node ngừng nhận Pod mới và các Pod đang chạy được chuyển đi, cluster phải **có đủ tài nguyên và điều kiện scheduling để chạy lại workload ở nơi khác**. Nếu thiếu dung lượng, các Pod thay thế có thể `Pending`; nếu không có đủ replica khỏe, người dùng có thể gặp timeout hoặc ngắt dịch vụ. Với workload lưu trạng thái, việc di chuyển còn phụ thuộc volume, thứ tự khởi động, quorum và cách ứng dụng bàn giao kết nối.

Bài học thuộc chương **Vận hành node** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Nội dung liên hệ Pod, Deployment, Service, scheduling, lưu trữ, RBAC và autoscaling với nguyên tắc **trạng thái mong muốn**: controller có thể tạo Pod thay thế, nhưng khả năng thực sự phục vụ còn phụ thuộc node khả dụng, ràng buộc vị trí và sức khỏe ứng dụng. Mục tiêu là chuẩn bị, tiến hành, giám sát và xác nhận bảo trì theo cách có thể kiểm soát rủi ro.

Sau bài này, người học có thể:

- Phân biệt các loại bảo trì node và tác động của `cordon`, `drain`, eviction, restart và thay thế node.
- Kiểm kê tài nguyên cùng ràng buộc của workload trước khi bảo trì; tính ngân sách **N-1** và dự phòng cho rollout, autoscaling hoặc sự cố đồng thời.
- Đọc đúng PodDisruptionBudget (PDB), trạng thái Pod, ReplicaSet, StatefulSet, DaemonSet, volume và sự kiện scheduler khi drain bị chặn.
- Thực hiện runbook bảo trì có điều kiện bắt đầu, thứ tự thao tác, chỉ số giám sát, tiêu chí dừng và cách khôi phục.
- Phân biệt kế hoạch bảo trì thông thường với xử lý node bị lỗi đột ngột, đồng thời kiểm chứng khả dụng từ phía ứng dụng sau thay đổi.

## 1. Bảo trì node ảnh hưởng đến những tầng nào?

Một node đang phục vụ có thể chạy đồng thời Pod ứng dụng, DaemonSet mạng/log, volume cục bộ, kubelet và container runtime. Mất node có thể ảnh hưởng tới cả **năng lực xử lý** lẫn **tính liên tục của phiên làm việc**.

```text
Kế hoạch bảo trì / nâng cấp / thay node
                    |
                    v
              Cordon node
           (ngừng xếp Pod mới)
                    |
                    v
               Drain node
          (yêu cầu evict Pod)
            /          |          \
           v           v           v
      PDB cho phép   Pod bị chặn   Pod gắn volume/
      eviction       do PDB/lỗi   ràng buộc vị trí
           |                        |
           v                        v
    Controller tạo Pod mới    Kiểm tra storage,
           |                 scheduling, quorum
           v
   Scheduler chọn node còn chỗ
           |
           v
     Pull image / mount / init
           |
           v
       Readiness đạt
           |
           v
  Service có endpoint khỏe trở lại
```

Trong đường đi này, **desired replicas** không bằng **ready replicas**. Kubernetes có thể đang cố gắng đạt trạng thái mong muốn nhưng bị giới hạn bởi tài nguyên, affinity, quota, khả năng gắn storage hoặc thời gian startup. Do đó không dùng `kubectl get nodes` hay `Pod Running` làm bằng chứng duy nhất rằng bảo trì không ảnh hưởng người dùng.

| Hoạt động | Ý nghĩa | Tác động chính |
| --- | --- | --- |
| `kubectl cordon` | Đặt node ở trạng thái không nhận scheduling thông thường | Pod hiện có tiếp tục chạy; workload mới cần node khác |
| `kubectl drain` | Cordon và yêu cầu loại các Pod có thể evict trên node | Pod ứng dụng được controller tạo lại ở vị trí khác nếu cấu hình/điều kiện cho phép; cần tôn trọng PDB |
| Restart kubelet | Khởi động lại agent trên node | Không đồng nghĩa tự động di chuyển Pod; có thể gián đoạn quan sát/điều khiển tùy tình trạng node |
| Reboot / nâng cấp OS | Node tạm ngừng thực thi workload | Pod chưa được di chuyển trước đó có thể ngắt dịch vụ; volume, networking cần khôi phục |
| Thay thế node | Loại node cũ và đưa node mới vào pool | Phải xác nhận node mới có labels, taints, CNI/CSI, cấu hình và allocatable phù hợp |
| `kubectl uncordon` | Cho node nhận scheduling lại | Không tự xác nhận ứng dụng đã phục hồi; chỉ thực hiện sau khi node đủ khỏe |

**Eviction không đồng nghĩa với xóa cưỡng bức Pod.** `kubectl drain` mặc định dùng Eviction API nếu cluster hỗ trợ, vì thế PDB có thể chặn các eviction tự nguyện. Một node chết bất ngờ có thể làm mất Pod mà PDB không ngăn được; PDB là công cụ kiểm soát gián đoạn **tự nguyện**, không phải bảo đảm chống mọi lỗi hạ tầng.

## 2. Kiểm kê trước bảo trì: phải biết node đang giữ những gì

Trước khi lập lịch, xác định **đúng cluster/context, node pool, zone, nhóm workload và các phụ thuộc**. Một node có thể chứa Pod từ nhiều namespace; chỉ nhìn namespace của ứng dụng đang quan tâm sẽ bỏ sót tác động tới DNS, ingress, monitoring, storage, batch job hoặc các nhóm khác.

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node worker-1
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
kubectl get pdb -A
kubectl get pvc -A
kubectl get pv
```

`worker-1` là tên node minh họa cần thay bằng tên node thật. `kubectl describe node` cho thấy `Conditions`, `Allocatable`, `Allocated resources`, taints và events. `Allocated resources` dựa trên requests/limits đã khai báo; `kubectl top node` phản ánh usage tại thời điểm đo và thường cần Metrics Server. **CPU đang rảnh không đồng nghĩa scheduler sẽ đặt thêm Pod** nếu tổng requests hoặc constraint đã kín.

Lập bảng kiểm kê cho mỗi workload quan trọng:

| Thuộc tính | Vì sao cần ghi lại |
| --- | --- |
| Owner: Deployment, StatefulSet, Job, DaemonSet hay Pod độc lập | Quyết định ai tạo lại Pod và liệu có thể di chuyển tự động không |
| Desired/ready/available replicas | Đánh giá số bản sao khỏe trước khi chủ động mất một Pod |
| CPU/memory/ephemeral-storage requests và limits | Xác định chỗ đặt Pod mới và áp lực lên node còn lại |
| Node selector, affinity, taints/tolerations | Ràng buộc node đích; cluster còn CPU vẫn có thể không đặt được Pod |
| `topologySpreadConstraints`, anti-affinity, zone | Ảnh hưởng độ sẵn sàng và khả năng thay thế trong cùng hoặc khác zone |
| PVC/PV, StorageClass, local volume | Xác định volume có thể detach/attach sang node khác và giới hạn topology |
| PDB, termination grace, `preStop`, readiness/startup probes | Quyết định drain có bị chặn, dừng request ra sao, Pod mới sẵn sàng khi nào |
| Tình trạng downstream, quorum, leader | Dịch vụ dù nhiều replica vẫn có thể cần một nút cụ thể hoặc quorum để nhận ghi |

Với StatefulSet, không chỉ đếm replica: cần biết thứ tự và cơ chế failover của database/message broker, bản sao dữ liệu và khả năng chịu mất một thành viên. Với DaemonSet, cần tính overhead ở **mỗi node đích**; drain thường không xóa DaemonSet Pod bằng Eviction API. Pod tĩnh (mirror Pod) và Pod không có controller cũng cần cách xử lý riêng.

## 3. Tính dung lượng dự phòng: từ tổng CPU đến khả năng đặt Pod thực sự

### 3.1. Năng lực usable sau khi trừ phần dành cho node

Không lập ngân sách dựa trên `Capacity` thô của máy. Scheduler dựa trên `Allocatable`; ngoài ra các Pod hệ thống/DaemonSet chiếm requests trên từng node. Phần có thể cấp cho workload thông thường nên được ước tính:

\[
C_{\mathrm{usable,node}} = C_{\mathrm{allocatable,node}} - R_{\mathrm{systemPods,node}}
\]

Tính riêng từng tài nguyên CPU, memory, ephemeral storage và các giới hạn đặc thù như số Pod/IP hay volume attach. Trong công thức, `R_systemPods` là requests của các Pod hệ thống/DaemonSet **đã chạy trên node**; không trừ lặp nếu số liệu công suất sử dụng đã bao gồm chúng.

Giả sử có **4 worker node** đồng nhất, mỗi node có `Allocatable` là **4 CPU và 16 GiB RAM**. Các Pod DaemonSet/hệ thống trên mỗi node đã đặt `requests` tổng cộng **0,5 CPU và 1 GiB RAM**. Khi đó phần có thể xếp thêm cho workload thông thường trên mỗi node còn **3,5 CPU và 15 GiB RAM**.

| Trạng thái | Node phục vụ | CPU usable | RAM usable |
| --- | ---: | ---: | ---: |
| Bình thường | 4 | 14 CPU | 60 GiB |
| Bảo trì một node, chưa thêm node | 3 | 10,5 CPU | 45 GiB |
| Thêm một node trước bảo trì, sau đó drain một node | 4 | 14 CPU | 60 GiB |

Giả sử tổng CPU requests của tất cả workload thông thường là **12 CPU**, tổng memory requests **36 GiB**. Bình thường 4 node đủ ngân sách tổng. Nhưng khi mất một node, 3 node chỉ có **10,5 CPU usable**, thiếu **1,5 CPU** dù bộ nhớ còn dư. Phải giảm nhu cầu hợp lý, thêm node có cấu hình phù hợp, hoặc đổi thứ tự/batch bảo trì **trước** khi drain.

Khi thêm một node trước, pool có 5 node; sau khi drain một node sẽ còn 4 node, về tổng vẫn chứa được 12 CPU requests và còn **2 CPU requests dự phòng**. Tuy nhiên đây là phép tính **điều kiện cần, chưa đủ**. Nếu một Pod cần 4 CPU trên một node chỉ còn tối đa 3,5 CPU cho workload, hoặc node đích khác zone với PVC, Pod vẫn có thể `Pending`. Tương tự, pod anti-affinity bắt buộc có thể chặn xếp nhiều replica trên cùng node dù còn tài nguyên.

### 3.2. Mục tiêu N-1, N-2 và headroom cho rollout

- **N-1:** sau khi một node mất khả năng phục vụ, các Pod quan trọng vẫn có đủ chỗ được lên lịch và đạt readiness. Đây là mục tiêu phổ biến cho bảo trì tuần tự một node.
- **N-2 hoặc mất một zone:** dùng khi yêu cầu phải chịu thêm lỗi độc lập trong lúc bảo trì. Với ví dụ 5 node có usable 3,5 CPU mỗi node, nếu mất hai node thì chỉ còn **10,5 CPU**, không đủ cho workload 12 CPU requests; N-1 đạt nhưng N-2 chưa đạt.
- **Surge/scale reserve:** dự trù Pod tăng thêm khi Deployment rolling update (`maxSurge`), HPA scale up, Job chạy theo lịch và Pod hệ thống trên node mới.
- **Độ trễ phục hồi:** node mới cần thời gian cấp máy, khởi động CNI/CSI, pull image, mount volume và đợi readiness. Năng lực “sẽ có sau vài phút” chưa chắc bảo vệ được SLO trong cửa sổ bảo trì.

Mỗi Pod cần đặt nguyên khối lên **một node hợp lệ**. Vì vậy phải làm thêm bài toán bin-packing theo requests, constraints, taints và topology; không chỉ so tổng requests với tổng allocatable. Đặt ngưỡng dự phòng bằng dữ liệu cao điểm, profile thực tế và kịch bản sự cố, thay vì chọn một tỷ lệ cố định cho mọi loại workload.

### 3.3. Quan hệ giữa quota, HPA và node autoscaler

Nếu HPA tạo thêm replica trong lúc drain, `ResourceQuota` phải cho phép Pod mới được tạo, sau đó scheduler phải tìm được node phù hợp. Tăng quota không tạo ra node; thêm node không tự tăng quota. Cluster Autoscaler hoặc bộ cấp node tương đương có thể mở rộng khi Pod không schedule được, nhưng còn phụ thuộc giới hạn node group, quota cloud, instance type, zone và thời gian cấp phát.

Để bảo trì theo lịch, thường an toàn hơn nếu **chủ động bổ sung năng lực và xác nhận node `Ready` trước khi drain** thay vì kỳ vọng autoscaler chỉ phản ứng sau khi Pod đã `Pending`. Không nên coi `maxReplicas` của HPA là số Pod sẽ luôn có thể chạy: phải dự trù đủ requests, quota và số node.

```bash
kubectl top nodes
kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods
kubectl -n shop get resourcequota
kubectl -n shop get hpa
kubectl -n shop get deployment
```

`kubectl top` giúp phát hiện usage đang tăng, còn `describe node`/`get resourcequota` xác định giới hạn admission và scheduler. Không dùng một ảnh chụp usage thấp để kết luận còn chỗ chạy toàn bộ Pod khi mất node.

## 4. PDB và những giới hạn của `drain`

**PodDisruptionBudget (PDB)** điều tiết số Pod có thể bị gián đoạn **tự nguyện** cùng lúc thông qua Eviction API. Có thể khai báo `minAvailable` hoặc `maxUnavailable` phù hợp với số replica và năng lực thực tế, nhưng tránh cấu hình khiến không có Pod nào được phép evict.

Ví dụ Deployment `orders` có 6 replica trải trên nhiều node và ứng dụng cần ít nhất 5 replica khỏe trong lúc bảo trì:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-pdb
  namespace: shop
spec:
  minAvailable: 5
  selector:
    matchLabels:
      app: orders
```

Nếu cả 6 replica khỏe, ngân sách gián đoạn tự nguyện thường cho phép **1 Pod** bị evict tại một thời điểm. Sau eviction, Deployment có thể tạo Pod thay thế; khi Pod mới đủ ready và PDB ghi nhận tình trạng khỏe, drain mới có thể tiến thêm nếu còn Pod của workload đó trên node. Nếu trước đó chỉ có 5 Pod khỏe thì `disruptionsAllowed` có thể bằng 0 và drain bị chặn. PDB **không tự tạo** dung lượng node và cũng không bảo đảm phiên ứng dụng không mất kết nối.

```bash
kubectl -n shop get pdb orders-pdb -o yaml
kubectl -n shop describe pdb orders-pdb
kubectl -n shop get deploy orders
kubectl -n shop get pods -l app=orders -o wide
```

Trong `status` PDB, đọc `currentHealthy`, `desiredHealthy`, `expectedPods`, `disruptionsAllowed`, `observedGeneration` và events. Chỉ sử dụng số `disruptionsAllowed` sau khi controller đã cập nhật theo phiên bản cấu hình hiện hành. Một PDB trùng selector với PDB khác hoặc selector quá rộng có thể khiến eviction lỗi hoặc ảnh hưởng Pod không chủ định; cần kiểm tra tập Pod được chọn.

| Tình huống | Hệ quả |
| --- | --- |
| Deployment 1 replica, PDB `minAvailable: 1` | Không có ngân sách cho eviction của replica duy nhất khi nó là Pod khỏe; drain có thể bị chặn cho tới khi tăng năng lực hoặc chấp nhận downtime có kế hoạch |
| 6 replica, PDB `minAvailable: 5`, đủ 6 healthy | Thường được evict tối đa 1 replica tại một thời điểm, tùy trạng thái PDB hiện hành |
| 6 replica, còn 5 healthy | `disruptionsAllowed` thường về 0; cần sửa nguyên nhân replica chưa khỏe trước khi drain |
| Pod mới không ready do thiếu resource | PDB có thể tiếp tục chặn các eviction tiếp theo dù Deployment đã tạo Pod |
| Node chết đột ngột | PDB không chặn việc mất Pod; cần HA topology và khôi phục bằng controller |

`unhealthyPodEvictionPolicy` của PDB, nếu được phiên bản cluster hỗ trợ, điều chỉnh hành vi evict Pod không khỏe. Ví dụ `AlwaysAllow` cho phép drain Pod đang không healthy theo chính sách hỗ trợ, tránh một Pod lỗi khiến bảo trì kẹt; thay đổi này cần xem tác động và chính sách của cluster. Không mặc định thêm chính sách đó nếu chưa hiểu nguyên nhân Pod không ready.

**Đừng sử dụng** các cờ phá vỡ cơ chế bảo vệ như `--disable-eviction`, `--force` hoặc `--grace-period=0` chỉ vì drain chờ lâu. Các cờ này có ý nghĩa kỹ thuật khác nhau và có thể làm mất khả dụng hoặc xóa Pod mà controller không tạo lại; cần quyết định thay đổi dựa trên bằng chứng và quy trình xử lý ngoại lệ.

## 5. Tác động tới từng loại workload

### 5.1. Deployment, ReplicaSet và Service

Với Deployment, controller duy trì số replica mong muốn và tạo Pod mới khi Pod cũ bị evict. Điều kiện tiên quyết để giữ khả dụng là đủ replica đã ready **trước khi** bắt đầu drain, Pod mới schedule được và ứng dụng xử lý đóng kết nối có kiểm soát.

Trình tự một request có thể diễn ra như sau: eviction làm Pod bắt đầu kết thúc; EndpointSlice cập nhật trạng thái endpoint; proxy/service mesh/load balancer cần ngừng gửi request mới hoặc drain kết nối theo cấu hình; Pod xử lý tín hiệu `SIGTERM`, hoàn tất các request đang chạy trong thời gian grace. Độ trễ đồng bộ endpoint và cache ở các lớp proxy nghĩa là không thể giả định ngừng lưu lượng tức thời.

**Readiness** chỉ nên xác nhận khả năng nhận request mới, còn **liveness** dùng để phát hiện tiến trình thực sự cần restart. Nếu liveness thất bại khi CPU cao, restart hàng loạt trong lúc drain có thể làm giảm năng lực mạnh hơn. Cân nhắc `terminationGracePeriodSeconds` và logic shutdown phù hợp với thời gian xử lý request dài nhất được chấp nhận. Với worker nền, cần ack/commit công việc đúng cách để tránh thất lạc hoặc xử lý trùng.

### 5.2. StatefulSet, PVC và dữ liệu

StatefulSet ổn định danh tính Pod và thường dùng PersistentVolumeClaim cho mỗi replica. Evict Pod StatefulSet **không có nghĩa dữ liệu biến mất**, nhưng Pod thay thế có thể chờ volume detach/attach hoặc không đặt được nếu PV gắn với node/zone cụ thể. Cần xác minh:

- StorageClass và CSI driver có hỗ trợ di chuyển/mount volume sang node dự kiến hay không; PV `nodeAffinity` và zone của volume.
- Access mode như `ReadWriteOnce` và khả năng detach khỏi node cũ trước khi attach ở node khác; việc chờ volume có thể kéo dài thời gian mất replica.
- Dữ liệu cục bộ trên `hostPath`, `local` PV hoặc ổ đĩa gắn vật lý. **Local PV gắn với node không tự động di chuyển dữ liệu** khi Pod chuyển node; cần kế hoạch migrate/replicate riêng.
- Quorum, replication lag, leader election, consistency và số thành viên tối thiểu để phục vụ ghi. Một hệ thống 3 thành viên thường chịu được mất một thành viên nếu quorum là 2, nhưng không thể mặc định mọi database có cùng quy tắc.
- Job/consumer có state tạm hoặc file chưa đẩy lên storage bền vững; kiểm tra khả năng retry, checkpoint và idempotency.

```bash
kubectl -n shop get statefulset
kubectl -n shop get pvc -o wide
kubectl get pv -o wide
kubectl get storageclass
kubectl -n shop get pods -o wide
```

`emptyDir` gắn với vòng đời Pod, có thể mất nội dung khi Pod bị xóa trong drain. `kubectl drain` có thể dừng khi phát hiện Pod dùng dữ liệu `emptyDir`; tùy phiên bản có cờ `--delete-emptydir-data` cho phép tiếp tục, nhưng **chỉ dùng sau khi đánh giá dữ liệu có thể bỏ**. Cờ này không giải quyết vấn đề di chuyển Local PV hay bản sao dữ liệu của StatefulSet.

### 5.3. DaemonSet, static Pod và workload không có controller

DaemonSet Pod được tạo theo từng node, thường phục vụ CNI, logging, monitoring, storage plugin. `kubectl drain` yêu cầu xử lý DaemonSet rõ ràng; tùy trường hợp dùng `--ignore-daemonsets` để bỏ qua chúng trong quá trình evict workload thông thường. DaemonSet Pod có thể vẫn tồn tại cho đến khi node thực sự dừng, không nên coi chúng đã được di chuyển như Deployment.

Pod độc lập không có controller phù hợp sẽ không được tự động tạo lại ở node khác. Cờ `--force` của drain có thể cho phép tiếp tục xóa Pod không được controller quản lý; phải đánh giá tác động trước. Pod tĩnh được kubelet quản lý thông qua manifest cục bộ, mirror Pod trong API không thể xử lý như Pod Deployment. Với node control-plane, cần kế hoạch riêng cho etcd quorum/API availability, không áp dụng máy móc quy trình worker node.

## 6. Scheduling: đủ tổng tài nguyên vẫn có thể `Pending`

Các ràng buộc scheduling ảnh hưởng việc chọn node đích:

| Ràng buộc | Ví dụ lỗi khi drain | Cách kiểm tra |
| --- | --- | --- |
| `nodeSelector`/required node affinity | Pod chỉ chạy trên node cũ có label đặc biệt | Pod spec, labels node còn lại |
| Taints và tolerations | Node còn trống nhưng Pod không tolerates taint | `kubectl describe node`, Pod tolerations |
| Pod anti-affinity bắt buộc | Mỗi node chỉ cho phép một replica có label nhất định | Pod `affinity`, vị trí các replica |
| `topologySpreadConstraints` | Chênh lệch số Pod giữa zone/node vượt `maxSkew` khi `DoNotSchedule` | Topology keys, zone labels, Pod placements |
| Storage topology | PVC chỉ attach trong zone hoặc trên node nhất định | PV nodeAffinity, CSI, VolumeAttachment/events |
| Resources còn theo từng node | Còn tổng 2 CPU trên cluster nhưng không node nào có 2 CPU nguyên khối | Pod requests, node allocatable/allocated |
| Giới hạn số Pod/IP trên node | CPU/RAM còn nhưng node đạt giới hạn pods hoặc mạng thiếu IP | Node allocatable.pods, CNI/IPAM events |

```bash
kubectl -n shop describe pod <pending-pod-name>
kubectl get nodes --show-labels
kubectl describe node <candidate-node>
kubectl -n shop get events --sort-by=.lastTimestamp
```

Trong `Pod Events`, đọc nguyên văn `FailedScheduling` (ví dụ `Insufficient cpu`, `node(s) didn't match Pod's node affinity/selector`, `untolerated taint`, `volume node affinity conflict`). Đừng xóa affinity hay taint ngay khi thấy `Pending`: chúng có thể bảo vệ ranh giới bảo mật, tính đúng đắn dữ liệu hoặc độ sẵn sàng theo zone.

## 7. Lập lịch bảo trì theo mức rủi ro

Một maintenance window cần ít nhất: **người phụ trách và liên hệ khi sự cố**, phạm vi node, thời điểm bắt đầu/kết thúc, SLO/tiêu chí dừng, nguồn dashboard/log, cách rollback, phụ thuộc đang có thay đổi khác và thời gian để workload hồi phục.

| Giai đoạn | Việc cần đạt | Điều kiện chuyển bước |
| --- | --- | --- |
| Chuẩn bị | Kiểm kê node/Pod/PDB/storage; tính N-1; dự phòng node/quota | Tất cả workload quan trọng có nơi chạy thay thế và PDB/quorum hợp lệ |
| Đặt baseline | Ghi desired/available, latency, error rate, backlog, CPU/RAM, downstream health | Không có incident sẵn, không có rollout xung đột, SLO đang đạt |
| Dồn khả năng phục vụ | Scale hoặc thêm node theo kế hoạch, xác nhận node mới Ready, CNI/CSI ổn | Headroom và distribution đủ, replicas mới đã ready |
| Cordon | Ngừng scheduling thông thường vào node cần bảo trì | Node đúng mục tiêu; workload hiện tại còn khỏe |
| Drain tuần tự | Evict Pod qua API; theo dõi PDB, scheduler và readiness | Từng nhóm Pod được thay và không vượt ngưỡng ảnh hưởng |
| Thực hiện thay đổi | Patch, reboot, nâng cấp hoặc thay node qua hệ thống hạ tầng | Kubelet, runtime, networking, storage hồi phục theo tiêu chí kỹ thuật |
| Khôi phục & xác minh | Node Ready, uncordon khi phù hợp, theo dõi ứng dụng end-to-end | SLO đạt, Pod ready, không có volume/network lỗi còn tồn tại |

Chọn **batch size** theo ngân sách gián đoạn nhỏ nhất trong các workload bị ảnh hưởng, đặc biệt với quorum và anti-affinity. Nếu một dịch vụ chỉ chịu được mất một replica, không drain đồng thời hai node có replica của dịch vụ đó. Với node control-plane hoặc node chứa storage quorum, có thể cần lịch và trình tự riêng được chính hệ thống đó hỗ trợ.

## 8. Runbook bảo trì worker node theo từng checkpoint

Runbook này mô tả luồng cho **một worker node được phép bảo trì**. Các lệnh có tên ví dụ như `worker-1`, `shop`, `orders`; phải thay theo cluster thật. Người vận hành cần RBAC phù hợp để đọc tài nguyên và thực hiện cordon/drain. Không dùng các lệnh thay đổi node trong môi trường thật nếu chưa xác minh phạm vi và maintenance window.

### Bước 1 — Preflight và xác nhận baseline

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node worker-1
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
kubectl get pdb -A
kubectl -n shop get deployment,statefulset,hpa -o wide
kubectl -n shop get pods -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl top nodes
```

Xác nhận node không duy nhất giữ thành phần quan trọng, PDB có ngân sách, Pod vẫn đủ ready sau eviction dự kiến, có chỗ scheduling theo requests/topology và không có PVC local đang phụ thuộc node. Kiểm tra dashboard latency/error, queue và downstream health trước khi thay đổi để so sánh sau này. Nếu node đang `NotReady` hoặc kubelet mất kết nối, runbook bình thường có thể không phù hợp vì Eviction API và quá trình dừng Pod có giới hạn khác; chuyển sang quy trình node failure.

### Bước 2 — Bổ sung năng lực nếu cần và cordon

Nếu thiếu N-1 capacity, bổ sung node từ nền tảng quản lý cluster hoặc giảm tải theo kế hoạch; đợi node mới `Ready`, DaemonSet cần thiết đang chạy và Pod có thể schedule trong zone phù hợp. Sau đó mới cordon:

```bash
kubectl cordon worker-1
kubectl get node worker-1
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
```

`cordon` không evict Pod hiện hữu và có thể đảo ngược bằng `uncordon` nếu chưa bắt đầu bảo trì. Node thường hiển thị `Ready,SchedulingDisabled` sau cordon thành công. Đọc đúng tên node vì thao tác lên nhầm máy có thể ảnh hưởng nhiều namespace cùng lúc.

### Bước 3 — Drain có kiểm soát

Sau khi có quyền tiến hành và xác nhận dữ liệu tạm có thể xử lý theo chính sách, bắt đầu drain:

```bash
kubectl drain worker-1 --ignore-daemonsets --timeout=15m
```

Lệnh trên **không** tự thêm `--delete-emptydir-data`, `--force`, `--disable-eviction` hoặc bỏ qua grace period. Nếu gặp Pod sử dụng `emptyDir`, Pod độc lập, PDB không cho eviction hay Pod không thay được, phải dừng xem nguyên nhân và phương án dữ liệu/availability trước khi chạy lại với ngoại lệ có phê duyệt. `--timeout=15m` đặt giới hạn chờ cho thao tác, **không bảo đảm** việc di chuyển hoàn tất trong 15 phút.

Trong lúc drain, theo dõi thêm từ một terminal quan sát:

```bash
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
kubectl -n shop get pods -o wide
kubectl -n shop get pdb -o wide
kubectl -n shop get deployment orders
kubectl -n shop get events --sort-by=.lastTimestamp
```

Một drain chờ lâu thường là dấu hiệu cần điều tra: PDB `disruptionsAllowed=0`, Pod mới đang `Pending`, Pod chưa ready vì pull image/volume/startup, quá trình `SIGTERM` chưa hoàn tất hoặc Pod không do controller quản lý. **Đừng coi thêm cờ force là hướng xử lý mặc định**. Đối chiếu từng lỗi với kiểm kê trước bảo trì.

### Bước 4 — Thực hiện bảo trì máy và xác nhận node phục hồi

Khi Pod cần di chuyển đã được xử lý theo kế hoạch, mới tiến hành thao tác với hệ điều hành, kubelet, runtime hoặc cloud node pool. Cách patch/reboot phụ thuộc nhà cung cấp hạ tầng, nên không có lệnh OS chung cho mọi cluster. Nếu node được **thay mới hoàn toàn**, kiểm tra node mới đã tham gia cluster với cấu hình, label, taint, network và storage cần thiết; node cũ không được `uncordon` nếu nó đã bị loại bỏ.

Nếu node cũ quay lại phục vụ:

```bash
kubectl get node worker-1 -o wide
kubectl describe node worker-1
kubectl get pods -A --field-selector spec.nodeName=worker-1 -o wide
```

Xem `Ready=True`, không có pressure bất thường, CNI/CSI/DaemonSet khỏe, allocatable như dự kiến, kubelet/runtime tương thích và error events không lặp lại. Khi node đáp ứng tiêu chí để nhận workload mới:

```bash
kubectl uncordon worker-1
kubectl get node worker-1
```

`uncordon` không tự tạo lại các Pod đã rời node và không bắt buộc Pod quay về node cũ. Scheduler sẽ tiếp tục đặt Pod theo nhu cầu mới và quy tắc hiện hành. Nếu rollback trước khi drain, thường chỉ cần `uncordon`; nếu Pod đã bị evict, rollback node không tự đảo chiều mọi trạng thái ứng dụng, phải theo dõi controller và dữ liệu.

### Bước 5 — Xác nhận khả dụng end-to-end

Kiểm tra số Pod ready/available, tình trạng HPA và node, endpoint Service, metric người dùng và tình trạng dữ liệu:

```bash
kubectl -n shop rollout status deployment/orders --timeout=5m
kubectl -n shop get deploy,pods,hpa -o wide
kubectl -n shop get endpointslice
kubectl get nodes -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
```

`rollout status` cho biết trạng thái Deployment theo controller, không thay thế request kiểm thử từ phía client. Cần kiểm tra truy cập ứng dụng thực, p95/p99 latency, error rate, throughput, queue lag, kết nối DB và khi có StatefulSet thì replication/quorum/leader. Để tránh đánh giá quá sớm, so với baseline qua khoảng quan sát đủ dài cho traffic và autoscaling ổn định.

## 9. Tình huống thực hành và hướng xử lý

### 9.1. N-1 thiếu CPU dù `kubectl top node` thấy rảnh

Cluster ví dụ có 4 node, tổng CPU usable 14; mọi workload request 12 CPU. Sau khi mất một node, CPU usable còn 10,5 nên scheduler không thể xếp hết workload. `kubectl top` có thể vẫn thấy CPU usage chỉ 5 CPU, nhưng scheduler không dựa vào usage tức thời để giảm requests đã cam kết cho Pod. Cách xử lý: bổ sung node đủ loại/zone trước, hoặc điều chỉnh requests dựa trên đo đạc và quản lý rủi ro, rồi kiểm tra lại ràng buộc Pod. Không dựa vào `top` để quyết định drain ngay.

### 9.2. Drain đứng tại `Cannot evict pod as it would violate the pod's disruption budget`

Deployment `orders` có 6 replica và PDB `minAvailable: 5`, nhưng một Pod đã không ready, dẫn đến chỉ 5 healthy và ngân sách gián đoạn bằng 0. Hãy xem:

```bash
kubectl -n shop describe pdb orders-pdb
kubectl -n shop get pods -l app=orders -o wide
kubectl -n shop describe pod <unready-pod-name>
```

Giải quyết nguyên nhân Pod chưa ready, thiếu tài nguyên hoặc cấu hình probe trước khi tiếp tục. Nếu cần chấp nhận gián đoạn, phải quyết định mức ảnh hưởng và phương án khôi phục riêng; không xóa PDB theo phản xạ. PDB có thể chặn drain **đúng như thiết kế** để bảo vệ ngân sách khả dụng đã khai báo.

### 9.3. Pod StatefulSet `Pending` do `volume node affinity conflict`

Pod của database trước đây dùng Local PV trên `worker-1`, nhưng sau drain scheduler không tìm được node khác có volume tương ứng. HPA và việc thêm node thông thường **không tự chuyển dữ liệu Local PV**. Dừng thay đổi, xem `PersistentVolume.spec.nodeAffinity`, PVC, cấu hình lưu trữ và phương án replication/restore của database. Với volume network gắn zone, bổ sung node trong zone hợp lệ hoặc thiết kế lại placement/replication theo sản phẩm. Không sửa tay `nodeAffinity` của PV để đánh lừa scheduler khi dữ liệu vẫn nằm ở node cũ.

### 9.4. Thêm node nhưng Pod vẫn Pending vì anti-affinity

Ứng dụng yêu cầu mỗi replica trên một `kubernetes.io/hostname` riêng, trong khi cluster chỉ còn ba node đáp ứng nhãn/taint và cần bốn replica. Node mới không có label/toleration/topology phù hợp nên Pod không được schedule. Cần chuẩn hóa node pool/labels, kiểm tra rule bắt buộc và mục tiêu phân tán, không tùy tiện bỏ hard anti-affinity làm suy giảm khả năng chịu lỗi đã thiết kế.

### 9.5. Drain hoàn tất nhưng p99 tăng mạnh

Người vận hành nhìn thấy các Pod thay thế đều `Running` nhưng cache chưa warm, request dài bị cắt khi shutdown hoặc database pool bị bão hòa bởi kết nối mới. Cần xem thời điểm readiness, application/ingress logs, termination grace, cache warm-up, metrics downstream và số Pod **Ready** chứ không chỉ phase `Running`. Nếu SLO vượt ngưỡng dừng, tạm hoãn node kế tiếp, khôi phục năng lực và xử lý lỗi ứng dụng trước khi tiếp tục.

## 10. Checklist quyết định và tiêu chí kết thúc

| Câu hỏi trước khi drain | Điều kiện nên đạt |
| --- | --- |
| Đúng cluster, node, zone và maintenance window? | Có owner xác nhận phạm vi và kênh giám sát/rollback |
| Các Pod trên node có controller thay thế? | Đã có kế hoạch cho Pod độc lập, static Pod và DaemonSet |
| Dung lượng N-1 đủ cho requests và constraints? | Đã tính theo CPU, RAM, pods/IP, volume và node/zone phù hợp |
| Các PDB có ngân sách? | `disruptionsAllowed` và số replica healthy đủ cho batch dự định |
| StatefulSet/DB/queue có chịu được mất thành viên? | Quorum, replication, volume mobility và failover đã được xác minh |
| Có Pod `emptyDir`, local PV hoặc hostPath quan trọng? | Dữ liệu cần giữ đã được chuyển/lưu và kịch bản phục hồi rõ ràng |
| Rollout/HPA/Job khác có tranh capacity? | Đã phối hợp lịch, quota và headroom cho surge |
| Các metric đang ổn định? | SLO đang đạt, không có incident cần ưu tiên xử lý |

Trong khi bảo trì, **dừng chuyển sang node tiếp theo** khi một trong các dấu hiệu sau xuất hiện: độ trễ/error vượt ngưỡng đã định; số replica ready dưới mức yêu cầu; PDB còn 0 và chưa xác định nguyên nhân; Pod thay thế `Pending` kéo dài; volume không attach được; quorum/replication không khỏe; node mới không ổn định; hoặc workload nền tảng như DNS, CNI/CSI, ingress bị ảnh hưởng. Thu thập sự kiện và metric tại thời điểm đó rồi khắc phục/rollback theo phạm vi đã thống nhất.

### Bài tập tự luyện

1. Có 5 worker node, mỗi node usable 3 CPU, workload đang request tổng 12 CPU. Kế hoạch drain tuần tự một node có đạt N-1 về tổng CPU hay chưa? Nếu đồng thời có Pod cần 3,5 CPU thì kết luận có thay đổi không?
2. Deployment 4 replica, PDB `minAvailable: 3`, một Pod đã không ready trước bảo trì. Drain node đang giữ một Pod khỏe sẽ có thể bị chặn vì sao?
3. Một StatefulSet có 3 thành viên, một thành viên nằm trên node cần thay. Bạn cần xác minh những gì về quorum, leader, replication và PVC trước khi drain?
4. Vì sao thêm một node mới có CPU/RAM dư vẫn không giải quyết `FailedScheduling` do taints, anti-affinity hoặc PV zone affinity?
5. Khi `kubectl drain` đứng ở Pod có `emptyDir`, cần phân biệt dữ liệu tạm có thể mất với dữ liệu bền vững như thế nào trước khi dùng bất kỳ cờ ngoại lệ nào?
6. Sau `uncordon`, workload không quay lại node cũ. Đây có nhất thiết là lỗi không? Cần dựa vào tín hiệu nào để khẳng định dịch vụ đã phục hồi?

**Kết quả mong đợi của một đợt bảo trì an toàn** là: có dự phòng đủ về tài nguyên và vị trí cho Pod thay thế, PDB và đặc tính dữ liệu được tôn trọng, mọi bước được quan sát theo trạng thái mong muốn lẫn số replica thực sự ready, và phép thử cuối chứng minh dịch vụ còn đáp ứng SLO. Bảo trì hoàn tất khi **workload phục vụ ổn định**, không chỉ khi node trở lại `Ready`.
