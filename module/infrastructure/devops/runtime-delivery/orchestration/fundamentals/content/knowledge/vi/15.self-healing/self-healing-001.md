# Nhận diện lỗi tiến trình, lỗi workload và lỗi nút thực thi

Một ứng dụng trên Kubernetes có thể gặp sự cố ở nhiều lớp. Tiến trình bên trong container có thể thoát hoặc bị treo; Pod có thể không khởi chạy được vì image, cấu hình hay volume; một node có thể mất kết nối hoặc cạn tài nguyên. Những biểu hiện này khác nhau và cần cơ chế phục hồi khác nhau. Restart container không giống tạo Pod mới, còn tạo Pod mới cũng không có nghĩa một node hỏng đã được sửa.

Kubernetes hỗ trợ **self-healing** thông qua kubelet, các probe và controller liên tục đối chiếu trạng thái thực tế với trạng thái mong muốn. Kubelet có thể khởi động lại container; controller như ReplicaSet hoặc StatefulSet có thể tạo Pod thay thế; control plane có thể phát hiện node không còn khỏe và xử lý workload bị ảnh hưởng. Cơ chế này giúp hệ thống phục hồi khỏi một số lỗi phổ biến, nhưng kết quả còn phụ thuộc tài nguyên, mạng, lưu trữ, dependency và cấu hình của workload.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách cluster duy trì trạng thái mong muốn, tự phục hồi và chẩn đoán sự cố. Bài học này tập trung vào việc nhận diện lỗi tiến trình, lỗi workload và lỗi nút thực thi, sau đó xác định thành phần nào chịu trách nhiệm phục hồi và điều kiện nào có thể ngăn quá trình đó hoàn tất.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt lỗi tiến trình/container, lỗi Pod/workload và lỗi node.
- Giải thích vai trò của kubelet, restart policy, probe và workload controller trong self-healing.
- Mô tả cách Deployment/ReplicaSet, StatefulSet, Job và DaemonSet phản ứng khi Pod gặp sự cố.
- Giải thích quá trình phát hiện node mất kết nối và điều kiện để workload được tạo lại trên node khác.
- Phân biệt phục hồi tự động với các thao tác cần can thiệp vào hạ tầng hoặc dữ liệu.
- Dùng trạng thái, Events và log để xác định lớp lỗi và kiểm tra kết quả phục hồi.

## 1. Ba lớp lỗi cần phân biệt

Trước khi xử lý, hãy xác định thành phần nào đang lỗi. Một triệu chứng như ứng dụng không phản hồi có thể bắt nguồn từ tiến trình, Pod, node hoặc dependency bên ngoài.

| Lớp lỗi | Biểu hiện thường gặp | Cơ chế phục hồi liên quan |
|---|---|---|
| Tiến trình/container | Process thoát, deadlock, liveness thất bại, container restart | Kubelet và container runtime khởi chạy lại container theo restart policy |
| Pod/workload | Pod không tồn tại, Pod Failed, số replica thấp hơn mong muốn, Job thất bại | Controller tạo Pod thay thế hoặc thử lại công việc theo chính sách |
| Node | Node mất heartbeat, NotReady/Unknown, MemoryPressure hoặc DiskPressure | Node controller và kubelet xử lý trạng thái; workload controller có thể tạo Pod thay thế; hạ tầng có thể cần node repair/replace |

Các lớp có thể liên quan nối tiếp nhau. Ví dụ, một node mất kết nối khiến Pod trên node đó không còn được xác nhận khỏe; sau thời gian phát hiện và xử lý, Pod thuộc Deployment có thể được thay thế trên node khác. Vì vậy, chẩn đoán cần nhìn cả trạng thái workload lẫn trạng thái node.

## 2. Desired state và vòng lặp tự phục hồi

Kubernetes vận hành theo mô hình khai báo. Người vận hành mô tả trạng thái mong muốn, ví dụ một Deployment cần ba replica. Controller quan sát trạng thái thực tế và liên tục thực hiện hành động để giảm khác biệt giữa hai trạng thái.

Nếu một Pod bị xóa hoặc thất bại, ReplicaSet nhận thấy số Pod được quản lý thấp hơn số replica yêu cầu và tạo Pod mới. Nếu Pod mới chưa được phân công node, scheduler sẽ tìm node phù hợp. Kubelet trên node được chọn sau đó chuẩn bị môi trường và khởi chạy container.

```mermaid
flowchart TD
    A[Desired state: 3 replicas] --> B[Controller quan sat actual state]
    B --> C{So Pod du dieu kien?}
    C -->|Du| D[Tiep tuc theo doi]
    D --> B
    C -->|Thieu| E[Tao Pod thay the]
    E --> F[Scheduler chon node]
    F --> G[Kubelet va runtime khoi chay container]
    G --> H[Probe va status cap nhat]
    H --> B
```

Self-healing là quá trình lặp, không phải một lệnh sửa chữa chạy một lần. Nếu nguyên nhân gốc vẫn tồn tại, controller có thể tiếp tục tạo Pod mới nhưng Pod mới lại thất bại. Ví dụ, image tag không tồn tại, Secret bị thiếu hoặc volume không thể mount sẽ không được giải quyết chỉ bằng cách tạo thêm Pod.

## 3. Lỗi tiến trình: restart container trong cùng Pod

Khi tiến trình chính kết thúc, container runtime báo trạng thái container cho kubelet. Kubelet xử lý việc khởi chạy lại theo `restartPolicy` của Pod và trạng thái container.

Ba giá trị restart policy chính:

- `Always`: khởi động lại container khi container kết thúc, bất kể exit code. Đây là policy thường dùng cho Pod do Deployment, ReplicaSet và StatefulSet quản lý.
- `OnFailure`: khởi động lại container khi container kết thúc với mã khác `0`. Thường dùng với Job cần thử lại tác vụ lỗi.
- `Never`: không khởi động lại container trong cùng Pod sau khi kết thúc.

Restart policy áp dụng cho các container trong Pod; không phải một chính sách độc lập cho từng container ứng dụng. Khi container bị restart, Pod object vẫn có thể giữ nguyên UID và tên, còn restart count tăng lên. Vì vậy, container restart không đồng nghĩa Pod đã được tạo mới.

### CrashLoopBackOff

Nếu container khởi động rồi thoát liên tục, kubelet tiếp tục thử lại với khoảng lùi tăng dần (backoff). `CrashLoopBackOff` là trạng thái chờ của container thể hiện việc restart đang bị trì hoãn sau nhiều lần thất bại; nó không phải Pod phase riêng.

Nguyên nhân thường gặp gồm:

- Ứng dụng thoát do lỗi cấu hình hoặc thiếu biến môi trường.
- Command/arguments sai hoặc binary không tồn tại.
- Container bị OOMKilled do vượt memory limit hoặc node thiếu bộ nhớ.
- Liveness probe thất bại liên tục.
- Ứng dụng không thể truy cập dependency bắt buộc và tự thoát.

Khi restart loop xảy ra, cần đọc log của lần chạy trước, exit code, trạng thái `lastState` và Events. Tăng số lần restart hoặc xóa Pod mà không sửa nguyên nhân có thể chỉ làm mất bằng chứng chẩn đoán.

### Vai trò của liveness probe

Tiến trình có thể còn tồn tại nhưng bị deadlock hoặc không còn tiến triển. Liveness probe giúp kubelet phát hiện tình trạng mà restart được xem là cách phục hồi phù hợp. Khi probe thất bại liên tiếp đến ngưỡng, kubelet kết thúc container; runtime khởi chạy lại theo restart policy.

Liveness nên kiểm tra tình trạng nội bộ có thể khắc phục bằng restart. Nếu liveness phụ thuộc database hoặc API bên ngoài, một sự cố dependency có thể khiến toàn bộ replica restart cùng lúc và làm sự cố nặng hơn. Khả năng nhận lưu lượng nên được thể hiện bằng readiness probe; quá trình khởi động dài nên được bảo vệ bằng startup probe.

## 4. Lỗi Pod và workload: controller tạo bản sao thay thế

Khi Pod bị xóa, bị đánh dấu Failed hoặc không còn tồn tại, cách phục hồi phụ thuộc controller sở hữu workload.

### Deployment và ReplicaSet

Deployment quản lý ReplicaSet; ReplicaSet duy trì số lượng Pod theo khai báo. Nếu một Pod bị xóa hoặc thất bại, ReplicaSet có thể tạo Pod mới để bù số lượng. Pod thay thế có tên và UID mới, nhưng được tạo từ Pod template của ReplicaSet.

Ví dụ Deployment yêu cầu ba replica:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
```

Nếu một Pod trong nhóm bị xóa, ReplicaSet tạo Pod thay thế để tiến về ba replica. Pod mới vẫn phải qua scheduling, tải image, mount volume và khởi động ứng dụng; controller không bảo đảm Pod mới Ready ngay lập tức.

### StatefulSet

StatefulSet quản lý các Pod có danh tính ổn định theo ordinal, ví dụ `database-0`, `database-1`. Khi Pod bị xóa, StatefulSet có thể tạo lại Pod cùng ordinal và gắn lại claim tương ứng theo cấu hình. Cách này giữ danh tính và liên kết lưu trữ ổn định, nhưng không tự bảo đảm database đã phục hồi dữ liệu hoặc replication đúng.

Với StatefulSet, cần xem xét thứ tự khởi động/dừng, volume topology, attach/detach và cơ chế recovery riêng của ứng dụng có trạng thái. Không nên xóa hoặc tạo Pod database tùy tiện nếu chưa hiểu trạng thái quorum, replication và quy trình failover.

### Job và tác vụ chạy đến khi hoàn tất

Job quản lý các Pod thực hiện công việc hữu hạn. Nếu Pod thất bại, Job controller có thể tạo Pod thử lại theo `backoffLimit` và `restartPolicy` được cấu hình. Với tác vụ có side effect, chương trình cần idempotent hoặc có cơ chế ghi nhận tiến độ để lần chạy lại không tạo dữ liệu trùng hoặc làm hỏng trạng thái.

### DaemonSet

DaemonSet đảm bảo Pod được chạy trên các node phù hợp theo selector và affinity. Nếu Pod của DaemonSet bị xóa trên một node còn hoạt động, controller có thể tạo Pod thay thế trên node đó. Nếu node hỏng, DaemonSet không tự di chuyển Pod của node đó thành một bản sao ở node khác chỉ để tăng tổng số Pod; khi node mới tham gia và phù hợp, DaemonSet tạo Pod trên node mới.

## 5. Lỗi node: phát hiện, cô lập và tạo workload thay thế

Node có thể mất điện, mất mạng, kubelet dừng, runtime bị treo hoặc hệ điều hành không còn đáp ứng. Control plane cần phát hiện node không còn gửi heartbeat hoặc cập nhật trạng thái.

Quá trình tổng quát:

1. Kubelet gửi heartbeat và cập nhật trạng thái node theo cơ chế của cluster.
2. Nếu control plane không nhận được cập nhật trong khoảng thời gian quy định, node có thể chuyển sang `NotReady` hoặc `Unknown`.
3. Node controller cập nhật condition và áp dụng các taint tương ứng như `node.kubernetes.io/not-ready` hoặc `node.kubernetes.io/unreachable`.
4. Pod có toleration phù hợp có thể tiếp tục tồn tại trong thời gian được cấu hình; sau đó Pod có thể bị evict hoặc xóa theo cơ chế xử lý node.
5. Với workload có controller duy trì replica, controller có thể tạo Pod thay thế. Scheduler tìm node còn đủ điều kiện và tài nguyên để đặt Pod mới.
6. Kubelet trên node đích khởi chạy Pod; volume có thể cần detach khỏi node cũ rồi attach vào node mới tùy backend.

```mermaid
flowchart TD
    A[Node mat heartbeat] --> B[Control plane phat hien NotReady/Unknown]
    B --> C[Node controller cap nhat condition va taint]
    C --> D[Cho toleration/eviction policy xu ly Pod]
    D --> E[Workload controller tao Pod thay the]
    E --> F[Scheduler chon node con kha nang]
    F --> G[Kubelet chuan bi volume va khoi chay]
    G --> H[Probe xac nhan Ready]
```

Điểm quan trọng: Kubernetes không “chuyển” tiến trình đang chạy từ node cũ sang node mới. Nó xử lý Pod cũ theo trạng thái node và tạo Pod mới từ khai báo workload. Dữ liệu trong bộ nhớ của tiến trình cũ không tự được chuyển sang. Dữ liệu bền vững chỉ có thể được gắn lại nếu storage backend, access mode, topology và quy trình detach/attach cho phép.

Việc phục hồi node có độ trễ. Control plane cần thời gian phát hiện lỗi, chờ chính sách toleration/eviction, tạo Pod thay thế, tìm node phù hợp và chuẩn bị image/volume/network. Vì vậy, muốn phục hồi nhanh cần có đủ replica, headroom, phân bố qua nhiều node/zone và dependency có khả năng chịu lỗi.

## 6. Node pressure và eviction

Node không nhất thiết phải mất kết nối mới gây ảnh hưởng workload. Khi memory hoặc disk gần cạn, kubelet có thể phát hiện áp lực tài nguyên và thực hiện eviction để bảo vệ node.

Một số condition thường gặp:

- `MemoryPressure`: bộ nhớ khả dụng xuống dưới ngưỡng áp lực.
- `DiskPressure`: dung lượng filesystem, image filesystem hoặc inode gặp áp lực.
- `PIDPressure`: số tiến trình khả dụng trên node bị áp lực.

Kubelet có thể evict Pod dựa trên mức ưu tiên, mức sử dụng so với requests và các tiêu chí eviction. Pod bị evict do node pressure có thể được controller tạo lại ở node khác nếu có thể schedule. Nhưng nếu cluster thiếu capacity hoặc mọi node đều gặp cùng áp lực, Pod mới có thể tiếp tục Pending hoặc bị evict lần nữa.

Eviction là cơ chế bảo vệ node, không phải cách tăng dung lượng. Cần xử lý nguyên nhân như memory leak, log tăng không kiểm soát, ephemeral storage thiếu, request khai báo sai hoặc thiếu node capacity.

## 7. Tác động của storage và topology đến self-healing

Với workload stateless, Pod thay thế thường có thể chạy trên node bất kỳ thỏa điều kiện scheduling. Với workload dùng PersistentVolume, quá trình phục hồi phức tạp hơn:

- Volume có thể chỉ attach được vào một node tại một thời điểm theo access mode/backend.
- Volume có thể gắn với một zone, khiến Pod chỉ chạy được ở node cùng topology.
- Backend có thể cần thời gian detach khỏi node cũ trước khi attach vào node mới.
- Một số filesystem hoặc database cần recovery sau khi tiến trình dừng đột ngột.
- Nếu volume hoặc storage controller gặp sự cố, tạo Pod mới không khôi phục được dữ liệu.

Với database, self-healing của Kubernetes chủ yếu phục hồi tiến trình và Pod theo khai báo. Tính nhất quán dữ liệu, quorum, replication và failover phải được ứng dụng hoặc hệ thống database quản lý. StatefulSet không tự biến một database đơn lẻ thành hệ thống HA.

Topology spread constraints, pod anti-affinity và nhiều replica ở các zone khác nhau giúp giảm nguy cơ một lỗi node/zone làm mất toàn bộ bản sao. Tuy nhiên, ràng buộc phân bố quá chặt có thể khiến Pod thay thế không tìm được node phù hợp. Cần cân bằng tính sẵn sàng với khả năng scheduling thực tế.

## 8. PodDisruptionBudget và giới hạn của bảo vệ gián đoạn

PodDisruptionBudget (PDB) đặt giới hạn số Pod có thể bị gián đoạn đồng thời bởi một số thao tác chủ động sử dụng Eviction API, chẳng hạn `kubectl drain`. PDB giúp bảo vệ mức sẵn sàng khi bảo trì node.

PDB không ngăn được mọi lỗi ngoài ý muốn như node mất điện, kernel crash hoặc network partition. Nó cũng không thay thế chiến lược rollout của Deployment/StatefulSet; các workload controller dùng cấu hình update strategy riêng. Vì vậy, PDB hỗ trợ bảo trì có kiểm soát nhưng không phải bảo đảm rằng số replica luôn sẵn sàng khi xảy ra lỗi bất ngờ.

Ví dụ PDB giữ ít nhất hai Pod sẵn sàng:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: catalog-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: catalog
```

Nếu chỉ có hai Pod Ready, thao tác drain có thể bị chặn vì không thể làm gián đoạn thêm Pod nào mà vẫn giữ `minAvailable: 2`. Cần có headroom và kế hoạch thay thế Pod trước hoặc tăng replica để bảo trì tiến triển.

## 9. Điều kiện để self-healing thành công

Self-healing cần nhiều thành phần cùng hoạt động. Một controller có thể tạo Pod mới nhưng Pod chỉ chạy được khi các điều kiện bên dưới đáp ứng.

| Điều kiện | Nếu không đáp ứng | Ví dụ kiểm tra |
|---|---|---|
| Control plane/API server hoạt động | Controller không thể quan sát hoặc ghi trạng thái mới | API server health, Events, controller status |
| Node còn capacity | Pod thay thế ở Pending | `Insufficient cpu/memory`, node Allocatable và requests |
| Image truy cập được | Pod không khởi chạy do pull lỗi | Image tag/digest, registry, imagePullSecret |
| ConfigMap/Secret hợp lệ | Container không tạo được hoặc ứng dụng thoát | Pod Events, key và namespace |
| Network/CNI hoạt động | Pod sandbox hoặc kết nối dịch vụ lỗi | CNI logs, Pod IP, DNS và network policy |
| Storage sẵn sàng | Pod không mount được volume hoặc database không khởi động | PVC/PV, attach/mount Events và CSI logs |
| Probe phù hợp | Pod bị loại khỏi traffic hoặc restart nhầm | Startup/readiness/liveness events và endpoint semantics |
| Dependency có khả năng phục hồi | Pod mới chạy nhưng ứng dụng vẫn không phục vụ | Database, queue, DNS, API bên ngoài và circuit breaker |

Nếu node controller phát hiện lỗi nhưng không còn node đủ tài nguyên, Pod thay thế sẽ không thể chạy. Cluster Autoscaler có thể bổ sung node nếu được cấu hình và hạ tầng cho phép; cơ chế này là một lớp mở rộng riêng, không phải chức năng mặc định của mọi workload controller.

## 10. Ví dụ quan sát một Pod được tự phục hồi

Giả sử Deployment `catalog` cần ba replica. Kiểm tra trạng thái ban đầu:

```bash
kubectl get deployment catalog
kubectl get replicasets -l app=catalog
kubectl get pods -l app=catalog -o wide
```

Xóa một Pod để quan sát controller tạo Pod thay thế trong môi trường thực hành:

```bash
kubectl delete pod <pod-name>
kubectl get pods -l app=catalog -w
```

ReplicaSet sẽ phát hiện thiếu replica và tạo Pod mới. Pod mới có tên khác và UID mới. Quan sát tiến trình khởi chạy, node được chọn và trạng thái Ready.

Để xem controller và sự kiện:

```bash
kubectl describe deployment catalog
kubectl describe replicaset <replicaset-name>
kubectl describe pod <new-pod-name>
kubectl get events --sort-by=.lastTimestamp
```

Ví dụ này mô phỏng mất một Pod, không mô phỏng node failure. Trong môi trường production, không xóa Pod tùy tiện để thử phục hồi nếu chưa có kế hoạch kiểm soát tác động.

## 11. Quy trình chẩn đoán theo lớp lỗi

Khi workload không hoạt động, hãy tìm chặng cuối cùng đã thành công và lớp tiếp theo bị chặn.

1. **Kiểm tra workload controller:** Deployment/StatefulSet/Job có khai báo replica hoặc completion đúng không? Controller có tạo Pod thay thế không?
2. **Kiểm tra Pod:** Pod đang Pending, Running, Failed hay Terminating? Pod đã được gán node chưa? Condition Ready ra sao?
3. **Kiểm tra container:** restart count, `lastState`, exit code, OOMKilled, probe failures và log lần chạy trước.
4. **Kiểm tra node:** Ready condition, MemoryPressure, DiskPressure, PIDPressure, capacity và kubelet Events.
5. **Kiểm tra dependency:** registry, ConfigMap, Secret, PVC, CNI, DNS và dịch vụ bên ngoài.
6. **Kiểm tra khả năng placement:** node còn đủ requests, affinity/taints/topology có cho phép Pod thay thế chạy không?
7. **Xác nhận phục hồi:** Pod mới đã Ready chưa, EndpointSlice đã cập nhật chưa, ứng dụng có xử lý request thật không?

Các lệnh thường dùng:

```bash
kubectl get nodes
kubectl describe node <node-name>
kubectl get deployments,statefulsets,daemonsets,jobs -A
kubectl get pods -A -o wide
kubectl describe pod <pod-name>
kubectl logs <pod-name> -c <container-name>
kubectl logs <pod-name> -c <container-name> --previous
kubectl get events -A --sort-by=.lastTimestamp
```

Nếu Pod cũ ở node mất kết nối vẫn tồn tại trong API, không nên vội tạo một Pod độc lập trùng tên hoặc ép attach volume vào node mới. Hãy xác định trạng thái node, chính sách eviction, controller sở hữu Pod và trạng thái volume để tránh hai tiến trình cùng ghi dữ liệu hoặc thao tác ngoài vòng đời controller.

## 12. Những điều Kubernetes không tự phục hồi

Self-healing có phạm vi rõ ràng. Kubernetes có thể restart container hoặc tạo Pod thay thế, nhưng không tự động giải quyết mọi lỗi ứng dụng và hạ tầng.

- **Lỗi logic:** bug khiến mọi replica trả kết quả sai vẫn tồn tại sau khi restart.
- **Cấu hình sai:** image, Secret, command hoặc endpoint không hợp lệ sẽ tiếp tục làm Pod mới thất bại.
- **Mất dữ liệu:** xóa nhầm dữ liệu hoặc corruption cần backup/restore và quy trình phục hồi dữ liệu.
- **Dependency ngoài cluster:** database, DNS, API provider hoặc message broker hỏng cần cơ chế HA/repair riêng.
- **Node vật lý hỏng:** Kubernetes có thể đánh dấu node không khỏe và thay Pod, nhưng việc sửa hoặc thay máy thường do cloud/provider hoặc hệ thống quản lý hạ tầng thực hiện.
- **Thiếu capacity:** controller không thể tạo tài nguyên vật lý mới nếu không có autoscaler hoặc thao tác mở rộng hạ tầng.
- **Lỗi toàn cluster/region:** control plane hoặc storage/network dùng chung gặp sự cố có thể làm mọi replica cùng mất khả năng hoạt động.

Do đó, thiết kế HA cần kết hợp nhiều replica, phân bố failure domain, capacity headroom, storage backup, dependency redundancy, monitoring và quy trình ứng cứu.

## 13. Những lỗi vận hành thường gặp

**Nhầm restart container với tạo Pod mới.** Container có thể restart trong cùng Pod và giữ nguyên Pod UID. Hãy xem restart count và Pod metadata để phân biệt.

**Cho rằng scheduler di chuyển Pod khi node hỏng.** Scheduler chỉ phân công Pod chưa có node. Controller và cơ chế xử lý node tạo điều kiện để có Pod mới được schedule; tiến trình cũ không được migrate nguyên trạng.

**Chỉ tăng replica để xử lý lỗi.** Nếu mọi Pod cùng dùng một image sai, Secret thiếu hoặc dependency lỗi, tăng replica làm số lần thất bại tăng theo.

**Cho rằng PDB bảo vệ khỏi node crash.** PDB chủ yếu điều tiết voluntary disruption qua Eviction API; lỗi ngoài ý muốn vẫn có thể làm nhiều Pod mất cùng lúc.

**Cho rằng StatefulSet bảo đảm dữ liệu an toàn.** StatefulSet giữ danh tính và liên kết claim, nhưng tính nhất quán, replication và backup do ứng dụng/database và storage backend đảm nhiệm.

**Xóa Pod khi chưa kiểm tra volume.** Với workload stateful, thao tác không đúng có thể gây attach conflict hoặc rủi ro ghi đồng thời. Kiểm tra PV/PVC, node và trạng thái CSI trước khi can thiệp.

## 14. Nguyên tắc thiết kế self-healing

- **Khai báo trạng thái mong muốn rõ ràng:** dùng controller phù hợp như Deployment, StatefulSet, Job hoặc DaemonSet.
- **Phân biệt restart và replacement:** probe/restart policy xử lý container; workload controller duy trì Pod; node controller phát hiện node lỗi.
- **Thiết kế probe đúng mục tiêu:** startup bảo vệ khởi động, readiness điều khiển nhận traffic, liveness phát hiện lỗi cần restart.
- **Duy trì đủ replica và headroom:** cho phép Pod thay thế được schedule khi node hoặc workload gặp sự cố.
- **Phân bố qua failure domain:** tránh đặt mọi replica trên cùng node hoặc zone.
- **Bảo vệ dữ liệu stateful:** dùng storage phù hợp, backup, replication và quy trình recovery của ứng dụng.
- **Kiểm soát gián đoạn chủ động:** dùng PDB cho drain và chiến lược rollout phù hợp cho cập nhật.
- **Quan sát toàn chuỗi:** theo dõi node, Pod, container, probe, Events, storage, network và dependency.
- **Diễn tập phục hồi:** kiểm tra mất Pod, mất node, lỗi dependency và restore dữ liệu trong môi trường có kiểm soát.

Kubernetes tự phục hồi bằng cách giữ workload gần với trạng thái mong muốn: kubelet restart container, controller tạo Pod thay thế và control plane phản ứng khi node mất kết nối. Hiểu rõ lỗi nằm ở tiến trình, workload hay node giúp chọn đúng cơ chế kiểm tra và tránh kỳ vọng rằng một lần restart có thể sửa mọi nguyên nhân. Hệ thống chỉ phục hồi đáng tin cậy khi có đủ capacity, storage và dependency phù hợp, cùng quy trình quan sát và kiểm chứng sau phục hồi.
