# Xác minh năng lực cụm còn đủ để tạo bản sao thay thế

## 1. Tự phục hồi chỉ thành công khi cụm có thể chạy bản sao mới

Kubernetes duy trì workload bằng các vòng điều khiển (control loops). Khi một Pod thuộc Deployment bị mất, ReplicaSet nhận thấy số Pod hiện có thấp hơn số replica mong muốn và tạo Pod thay thế. StatefulSet cũng duy trì số Pod theo ordinal và danh tính ổn định. Kubelet có thể khởi động lại container trong Pod khi chính sách restart cho phép.

Tuy nhiên, việc controller tạo được Pod object không có nghĩa Pod đó sẽ chạy được. Pod mới vẫn phải được scheduler gán vào một node, kubelet chuẩn bị container, mạng và volume, sau đó ứng dụng khởi động và đạt Ready. Nếu cụm không còn năng lực phù hợp, Pod thay thế sẽ nằm ở `Pending` với event `FailedScheduling`.

Vì vậy, đánh giá tự phục hồi cần trả lời hai câu hỏi riêng:

- **Controller có tạo và duy trì đủ bản sao mong muốn không?** Kiểm tra Deployment, ReplicaSet, StatefulSet và số Pod.
- **Cụm có thể đặt bản sao mới lên một node phù hợp không?** Kiểm tra tài nguyên có thể cấp phát, node khỏe, ràng buộc scheduling, storage, quota và khả năng mở rộng.

Một Pod thay thế chỉ thực sự khôi phục năng lực phục vụ khi được schedule, container chạy và Pod đạt Ready. Chỉ nhìn số replica trong manifest hoặc trạng thái Pod object là chưa đủ.

## 2. Vòng điều khiển tự phục hồi hoạt động như thế nào?

Với Deployment, luồng cơ bản diễn ra như sau:

1. Người vận hành khai báo số replica mong muốn, ví dụ `replicas: 3`.
2. Deployment controller tạo hoặc cập nhật ReplicaSet để duy trì số Pod theo Pod template.
3. Nếu một Pod bị xóa hoặc không còn tồn tại, ReplicaSet phát hiện số Pod thấp hơn mong muốn và tạo Pod mới.
4. Scheduler tìm node thỏa các điều kiện của Pod.
5. Kubelet trên node được chọn tạo sandbox, thiết lập mạng, mount volume, kéo image và khởi động container.
6. Readiness probe thành công thì Pod trở thành Ready và có thể nhận traffic qua Service.

Sơ đồ:

```mermaid
flowchart TD
    D[Deployment: desired replicas = 3] --> RS[ReplicaSet theo dõi số Pod]
    RS -->|Phát hiện thiếu một bản sao| NEW[Tạo Pod thay thế]
    NEW --> S[Scheduler lọc và chọn node]
    S -->|Có node phù hợp| K[Kubelet chuẩn bị Pod]
    S -->|Không có node phù hợp| P[Pod Pending / FailedScheduling]
    K --> C[Container khởi động]
    C --> R[Readiness thành công]
    R --> READY[Pod Ready, nhận traffic]
    P -->|Có thêm capacity hoặc sửa constraint| S
```

Controller duy trì trạng thái mong muốn, còn scheduler quyết định vị trí chạy. Hai thành phần giải quyết hai phần khác nhau của tự phục hồi.

Không phải mọi Pod đều tự được tạo lại:

- Pod do Deployment/ReplicaSet quản lý thường được thay thế để duy trì số replica.
- Pod do StatefulSet quản lý được tái tạo theo ordinal và danh tính tương ứng.
- Job/CronJob tạo Pod theo chính sách thực thi và số lần thử của Job.
- Pod tạo độc lập, không có controller quản lý, thường không tự được tái tạo sau khi bị xóa.

Cũng cần phân biệt **container restart** với **Pod replacement**. Khi container trong cùng Pod bị lỗi, kubelet có thể khởi động lại container theo `restartPolicy`; Pod UID và Pod IP thường vẫn giữ nguyên. Khi Pod bị xóa và controller tạo Pod mới, object có UID mới và có thể có Pod IP mới.

## 3. Năng lực cụm có nhiều lớp

Không nên đánh giá khả năng thay thế bằng tổng CPU và RAM của toàn cluster. Scheduler cần một node cụ thể đáp ứng đồng thời mọi yêu cầu của Pod.

Có thể chia năng lực thành các lớp:

| Lớp | Câu hỏi cần xác minh | Ví dụ dấu hiệu thiếu năng lực |
|---|---|---|
| Tài nguyên node | Node còn allocatable chưa được cấp phát đủ không? | `Insufficient cpu`, `Insufficient memory` |
| Số lượng Pod | Node còn slot để nhận Pod không? | `Too many pods` |
| Tài nguyên đặc biệt | Có GPU, huge pages hoặc extended resource phù hợp không? | `Insufficient nvidia.com/gpu` |
| Sức khỏe node | Node có Ready và đủ điều kiện nhận workload không? | `NotReady`, `DiskPressure`, `MemoryPressure`, taint |
| Scheduling constraints | Có node nào thỏa selector, affinity, taint và topology không? | `didn't match Pod's node affinity/selector`, `untolerated taint` |
| Storage | Volume có thể được gắn ở node/zone đó không? | Volume node affinity conflict, PVC chưa bind |
| Chính sách namespace | Quota và admission có cho phép tạo Pod/tài nguyên không? | `FailedCreate`, quota exceeded |
| Mở rộng cụm | Có node group phù hợp để bổ sung capacity không? | Autoscaler không tìm thấy node group khả thi |

Ví dụ: cluster còn 16 CPU theo tổng allocatable nhưng toàn bộ CPU trống nằm ở node thuộc zone khác, trong khi Pod bắt buộc chạy tại `zone-a`. Với Pod đó, năng lực khả dụng có thể bằng 0 dù tổng cluster vẫn còn CPU.

## 4. Requests và allocatable: scheduler tính chỗ trống như thế nào?

Scheduler dựa trên `requests` của Pod và `allocatable` của node. Nó không chỉ nhìn CPU hoặc memory usage hiện tại.

- `capacity` là tổng tài nguyên node công bố.
- `allocatable` là phần tài nguyên node có thể cấp cho Pod sau khi trừ phần dành cho hệ thống và kubelet.
- `requests` là mức tài nguyên Pod yêu cầu để scheduler đặt Pod.
- `limits` kiểm soát mức sử dụng runtime; không phải đại lượng scheduler dùng để xác định chỗ trống theo cách thay thế cho requests.

Ví dụ node có 8 CPU capacity, nhưng chỉ 7.5 CPU allocatable. Các Pod đang được cấp tổng cộng 6.5 CPU requests. Pod thay thế yêu cầu 2 CPU thì node không còn đủ chỗ theo scheduler, dù CPU usage thực tế lúc đó chỉ là 35%.

Đối với memory, việc thiếu requests cũng quan trọng. Một node có thể chưa sử dụng nhiều RAM tại thời điểm đo nhưng đã cấp phát gần hết allocatable cho các Pod hiện tại. Pod mới có thể bị loại vì `Insufficient memory`.

Ví dụ Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-worker
  namespace: production
spec:
  containers:
    - name: worker
      image: example/payments-worker:2.1.0
      resources:
        requests:
          cpu: "1500m"
          memory: "2Gi"
          ephemeral-storage: "1Gi"
        limits:
          cpu: "2"
          memory: "3Gi"
```

Scheduler cần một node còn đủ CPU, memory và ephemeral storage theo requests đã tính. Với Pod thực tế, Kubernetes còn xét quy tắc requests của init containers, restartable init sidecars và `PodOverhead` nếu có. Không nên tự cộng đơn giản requests của các application containers rồi bỏ qua những thành phần này.

Các lệnh kiểm tra:

```bash
# Xem tổng allocatable và tài nguyên đã được cấp phát trên node
kubectl describe node <node-name>

# Xem mức sử dụng hiện tại từ metrics
kubectl top nodes

# Xem requests và limits của Pod template
kubectl get deployment payments-worker -n production -o yaml

# Xem requests của các Pod đang được gán trên node
kubectl get pods -A \
  --field-selector spec.nodeName=<node-name> \
  -o wide
```

Trong `kubectl describe node`, phần `Allocated resources` cho biết requests/limits đã được cấp so với allocatable. `kubectl top` hữu ích để xem áp lực runtime, nhưng không thay thế phép tính scheduling. Usage thấp không có nghĩa scheduler còn chỗ.

### Tài nguyên dễ bị bỏ sót

- **Pod count:** node có giới hạn số Pod; hết slot có thể bị `Too many pods` dù CPU/RAM còn.
- **Ephemeral storage:** log, writable layer và `emptyDir` có thể chiếm dung lượng tạm.
- **Extended resources:** GPU, FPGA hoặc thiết bị do device plugin công bố.
- **Huge pages:** Pod yêu cầu đúng loại và dung lượng huge pages.
- **Pod overhead:** RuntimeClass có thể thêm overhead vào nhu cầu tài nguyên.
- **Init containers:** yêu cầu tài nguyên của init container ảnh hưởng phép tính Pod effective request.
- **DaemonSets:** Pod hệ thống chạy trên mỗi node cũng tiêu thụ tài nguyên và slot Pod; cần tính cả phần này trong capacity plan.

## 5. Node hỏng hoặc không sẵn sàng có thể làm giảm capacity nhiều hơn một Pod

Khi node mất kết nối hoặc chuyển sang `NotReady`, nhiều Pod trên node có thể đồng thời bị ảnh hưởng. Self-healing controller có thể tạo Pod thay thế, nhưng scheduler chỉ đặt chúng trên các node còn đủ điều kiện.

Các condition thường cần quan sát:

| Node condition | Ý nghĩa vận hành |
|---|---|
| `Ready=False` hoặc `Unknown` | Node không sẵn sàng hoặc control plane không xác nhận được trạng thái |
| `MemoryPressure=True` | Node chịu áp lực bộ nhớ |
| `DiskPressure=True` | Node chịu áp lực dung lượng/inode |
| `PIDPressure=True` | Node gần giới hạn tiến trình |
| `NetworkUnavailable=True` | Mạng node chưa sẵn sàng theo trạng thái được công bố |

Kubernetes có thể gắn taint tự động tương ứng, ví dụ `node.kubernetes.io/not-ready`, `node.kubernetes.io/unreachable`, `node.kubernetes.io/memory-pressure` hoặc `node.kubernetes.io/disk-pressure`. Pod không có toleration phù hợp có thể bị loại khỏi node đó hoặc bị evict theo effect và chính sách áp dụng.

Lệnh kiểm tra:

```bash
# Xem trạng thái tất cả node
kubectl get nodes -o wide

# Xem condition, taint và tài nguyên của node
kubectl describe node <node-name>

# Xem taints trên node
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints
```

Nếu một node hỏng, capacity hữu dụng của cluster giảm ít nhất bằng phần capacity mà node đó có thể cung cấp. Nếu nhiều node cùng một zone gặp sự cố, workload có ràng buộc zone có thể không còn nơi đặt dù cluster vẫn có node ở zone khác.

Không nên xóa taint sức khỏe hoặc thêm toleration rộng chỉ để Pod được schedule. Taint có thể đang ngăn workload chạy trên node mất sức khỏe.

## 6. Constraints có thể khiến node còn tài nguyên vẫn không dùng được

Pod phải thỏa mọi điều kiện bắt buộc để scheduler chọn node. Một node còn nhiều CPU/RAM vẫn có thể bị loại vì nhãn, taint, topology hoặc quan hệ với Pod khác.

### nodeSelector và node affinity

`nodeSelector` và `requiredDuringSchedulingIgnoredDuringExecution` là điều kiện bắt buộc. Nếu Pod yêu cầu `workload-pool=critical` nhưng không node nào mang nhãn này, Pod sẽ Pending.

```yaml
spec:
  nodeSelector:
    workload-pool: critical
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: kubernetes.io/arch
                operator: In
                values:
                  - amd64
```

`preferredDuringSchedulingIgnoredDuringExecution` chỉ là ưu tiên chấm điểm. Nếu không node nào thỏa ưu tiên mềm, scheduler vẫn có thể chọn node khác nếu mọi điều kiện bắt buộc đều đạt.

### Taints và tolerations

Taint `dedicated=database:NoSchedule` ngăn Pod không có toleration tương ứng được schedule trên node đó. Toleration cho phép Pod được xem xét trên node, nhưng không tự buộc scheduler chọn node đó.

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: database
      effect: NoSchedule
```

Nếu muốn Pod chạy trên pool database, thường cần kết hợp toleration với node label và nodeSelector/affinity. Chỉ thêm toleration không đảm bảo có CPU, memory hoặc volume phù hợp.

### Pod affinity, anti-affinity và topology spread

Các điều kiện này có thể giới hạn vị trí replica:

- `podAntiAffinity` bắt buộc có thể yêu cầu các replica tách hostname hoặc zone.
- `topologySpreadConstraints` với `whenUnsatisfiable: DoNotSchedule` có thể giữ Pod Pending nếu thêm replica sẽ làm phân bố vượt `maxSkew`.
- Thiếu topology label trên node hoặc thiếu domain khả dụng có thể khiến scheduler không thể tìm vị trí hợp lệ.

Ví dụ anti-affinity yêu cầu các Pod `api` ở hostname khác nhau:

```yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: api
          topologyKey: kubernetes.io/hostname
```

Nếu có bốn replica nhưng chỉ ba hostname đủ điều kiện, replica thứ tư có thể Pending. Đây là hệ quả của chính sách phân tán, không phải scheduler tự hỏng.

## 7. Storage có thể giới hạn nơi tạo bản sao thay thế

Pod replacement có thể tham chiếu PVC cũ. Với block storage theo zone, PV có node affinity và chỉ attach được vào một nhóm node nhất định. Nếu node/zone chứa volume gặp sự cố, Pod mới có thể không chạy được ở zone khác.

Các trường hợp cần xem:

- PVC chưa `Bound` hoặc đang chờ `WaitForFirstConsumer`.
- PV có `nodeAffinity` hạn chế topology.
- CSI driver không attach được volume vào node mới.
- Access mode hoặc backend không hỗ trợ việc gắn đồng thời như workload mong muốn.
- Volume đang attach ở node cũ chưa được detach an toàn.
- StatefulSet cần giữ ordinal và claim tương ứng, nên Pod mới vẫn phải dùng đúng volume của replica đó.

Lệnh kiểm tra:

```bash
# Xem PVC và trạng thái binding
kubectl get pvc -n production

# Xem chi tiết PVC
kubectl describe pvc <claim-name> -n production

# Xem PV và node affinity
kubectl get pv
kubectl describe pv <pv-name>

# Xem StorageClass và binding mode
kubectl get storageclass
```

`WaitForFirstConsumer` phối hợp scheduling với provisioning để chọn topology phù hợp khi volume được tạo mới. Cơ chế này không làm cho volume đã tồn tại ở zone này tự di chuyển sang zone khác. Cần có kế hoạch replication, backup/restore hoặc storage đa zone theo yêu cầu của ứng dụng.

## 8. Quota và admission có thể chặn việc tạo Pod trước cả scheduling

Namespace ResourceQuota có thể giới hạn tổng requests, limits, số Pod hoặc số PVC. LimitRange có thể áp đặt giá trị mặc định và giới hạn tài nguyên trên từng container/Pod.

Khi quota bị vượt, API server có thể từ chối việc tạo Pod với lỗi admission/quota. Trường hợp này khác với Pod đã được tạo nhưng scheduler không tìm được node.

Phân biệt:

| Tình huống | Dấu hiệu thường thấy | Thành phần cần kiểm tra |
|---|---|---|
| API không tạo được Pod | ReplicaSet có event `FailedCreate`, quota exceeded hoặc admission denied | ResourceQuota, LimitRange, admission webhook, quyền RBAC |
| Pod đã tạo nhưng chưa có node | Pod `Pending`, `PodScheduled=False`, event `FailedScheduling` | Scheduler, node capacity và constraints |
| Pod đã có node nhưng không khởi động | `ContainerCreating`, `ImagePullBackOff`, `FailedMount` | Kubelet, runtime, registry, CNI, CSI |
| Container chạy nhưng chưa phục vụ | Pod `Running` nhưng `Ready=False` | Startup/readiness probe và ứng dụng |

Kiểm tra quota:

```bash
# Xem quota trong namespace
kubectl get resourcequota -n production
kubectl describe resourcequota -n production

# Xem LimitRange
kubectl get limitrange -n production
kubectl describe limitrange -n production

# Xem ReplicaSet events nếu thiếu Pod object
kubectl describe rs <replicaset-name> -n production
```

Cần phân biệt capacity ở cấp node với quota ở cấp namespace. Cụm có thể còn tài nguyên vật lý nhưng namespace đã hết quota; ngược lại quota còn nhưng không có node nào đáp ứng điều kiện schedule.

## 9. Priority, preemption và Cluster Autoscaler

### Priority và preemption

Pod có `PriorityClass` cao hơn có thể được scheduler xem xét preemption: evict một số Pod priority thấp hơn trên node để giải phóng tài nguyên cho Pod ưu tiên.

Preemption có thể giúp khi nguyên nhân là thiếu tài nguyên có thể giải phóng, nhưng không giải quyết được mọi constraint:

- Node không có nhãn bắt buộc.
- Pod không toleration taint.
- Volume không tương thích với topology node.
- Pod anti-affinity hoặc topology spread vẫn không thể thỏa mãn.
- Không có victim phù hợp hoặc việc preempt không tạo đủ tài nguyên.

Preemption cũng có thể làm giảm khả năng phục vụ của workload bị evict. Cần dùng priority theo mục tiêu dịch vụ và đánh giá tác động, không đặt mọi workload ở priority cao nhất.

### Cluster Autoscaler

Cluster Autoscaler có thể bổ sung node khi phát hiện Pod Pending mà một node mới thuộc node group hiện có có thể giúp Pod schedule. Nó dựa trên mô phỏng điều kiện scheduling và giới hạn node group.

Autoscaler có thể không scale up nếu:

- Không có node group nào thỏa selector, affinity, taint, resource hoặc storage topology.
- Node group đã đạt `maxSize`.
- Cloud provider hết quota hoặc không còn capacity cho loại máy cần thiết.
- Pod bị chặn bởi quota/admission hoặc scheduling gate.
- Node mới cũng không giải quyết được anti-affinity/topology constraint.
- Cấu hình autoscaler không theo dõi node group phù hợp.

Khi xem autoscaler, cần đối chiếu event của Pod với log/sự kiện autoscaler. Tăng số node không tự giải quyết nhãn sai, PVC sai zone hoặc quota namespace đã cạn.

## 10. Năng lực dự phòng: thiết kế để chịu được mất node

Để tự phục hồi nhanh, capacity cần được thiết kế theo tình huống lỗi dự kiến, không chỉ theo tải bình thường.

Một số cách tiếp cận:

- **N+1:** duy trì đủ capacity để khi mất một node, các workload thiết yếu vẫn có thể được đặt lại.
- **Phân tán theo zone:** tránh đặt tất cả replica trên một zone; dùng topology spread hoặc anti-affinity theo yêu cầu sẵn sàng.
- **Headroom:** giữ phần CPU, memory, Pod slots và tài nguyên đặc biệt chưa cấp phát để tiếp nhận Pod thay thế hoặc spike.
- **Node pool chuyên dụng:** bảo đảm workload cần GPU, memory-optimized hoặc loại runtime đặc biệt có node phù hợp.
- **Autoscaling limits:** đặt min/max node group và cloud quota đủ cho kịch bản phục hồi.
- **Storage HA:** dữ liệu StatefulSet cần replication hoặc backend hỗ trợ khả năng phục hồi phù hợp; volume đơn zone có thể là điểm giới hạn.
- **Capacity theo namespace:** đặt quota có tính đến replica dự phòng, rollout surge và workload khẩn cấp.

Ví dụ cluster có ba node, mỗi node allocatable 4 CPU. Nếu workload chính yêu cầu tổng cộng 10 CPU requests, hệ thống có thể chạy bình thường trên cả ba node nhưng không còn khả năng đặt đủ replica khi mất một node. Năng lực dự phòng phải được tính sau khi trừ phần capacity của node có thể mất, DaemonSets và các workload nền tảng.

Với RollingUpdate, `maxSurge` có thể làm tăng số Pod tạm thời trong rollout. Capacity plan cần tính cả replica thay thế và Pod surge, nếu không rollout có thể bị chặn dù số replica cuối cùng vẫn đủ chỗ.

## 11. Quy trình xác minh khi Pod thay thế bị Pending

Khi một Pod bị mất và bản sao thay thế không Ready, thực hiện theo trình tự:

1. **Xác định controller quản lý.** Kiểm tra Deployment/ReplicaSet/StatefulSet, desired replicas và số Pod hiện có.
2. **Xác nhận Pod object mới có được tạo không.** Nếu không, kiểm tra ReplicaSet event, ResourceQuota, admission webhook và controller.
3. **Xác định Pod đã được schedule chưa.** Xem `spec.nodeName`, condition `PodScheduled` và event `FailedScheduling`.
4. **Đọc toàn bộ lý do scheduler.** Ghi lại nhóm lỗi tài nguyên, taint, affinity, topology, volume, port và Pod count.
5. **Đánh giá từng node khả dụng.** So sánh allocatable với requests đã cấp; xem node condition, taint, Pod slots và extended resources.
6. **Kiểm tra constraint của workload.** Đối chiếu nodeSelector, affinity, tolerations, topology spread, hostPort và schedulerName.
7. **Kiểm tra PVC/PV nếu Pod dùng storage.** Xem binding, node affinity, CSI attach/mount và zone.
8. **Kiểm tra quota và autoscaler.** Xác định namespace còn quota không và node group có thể mở rộng không.
9. **Chọn biện pháp theo nguyên nhân.** Có thể bổ sung capacity, sửa selector/label, điều chỉnh requests hoặc topology, khôi phục node group hoặc giải quyết storage.
10. **Xác minh tự phục hồi hoàn tất.** Pod được schedule, container chạy, readiness thành công và số replica Ready trở về mục tiêu.

Các lệnh tổng hợp:

```bash
# Xem trạng thái workload và số replica
kubectl get deployment,replicaset -n production
kubectl get statefulset -n production

# Xem Pod và node được gán
kubectl get pods -n production -o wide

# Đọc event chi tiết của Pod thay thế
kubectl describe pod <replacement-pod> -n production

# Xem events mới nhất
kubectl get events -n production --sort-by=.lastTimestamp

# Kiểm tra node và capacity
kubectl get nodes -o wide
kubectl describe node <node-name>

# Kiểm tra quota và storage
kubectl get resourcequota,limitrange -n production
kubectl get pvc -n production
kubectl get pv
```

Nếu Pod đã có `spec.nodeName`, scheduler đã hoàn thành bước chọn node. Khi đó chuyển sang kiểm tra kubelet, runtime, image pull, CNI, CSI, volume mount và probe. Không tiếp tục điều tra capacity như thể Pod chưa được schedule.

## 12. Tình huống thực hành: mất một node nhưng Pod thay thế không thể chạy

Một Deployment `orders-api` có ba replica trên ba node. Mỗi Pod yêu cầu 2 CPU và 2 GiB memory. Một node bị mất kết nối; ReplicaSet tạo Pod thay thế nhưng Pod mới ở Pending.

Event:

```text
Warning  FailedScheduling  default-scheduler
0/3 nodes are available:
1 node(s) had untolerated taint,
1 Insufficient cpu,
1 node(s) didn't match Pod's node affinity/selector.
preemption: 0/3 nodes are available:
No preemption victims found for incoming pod.
```

Phân tích:

- Node bị mất kết nối có taint `unreachable`; Pod không có toleration phù hợp hoặc không thể dùng node đó.
- Một node khác đã cấp gần hết CPU requests nên không còn đủ 2 CPU cho Pod thay thế.
- Node thứ ba không có label mà Pod yêu cầu trong nodeSelector.
- Preemption không tìm được Pod victim phù hợp để tạo ra node thỏa điều kiện còn lại.

Không thể kết luận rằng cluster còn hai node nên Pod chắc chắn phải chạy được. Mỗi node có ràng buộc riêng và Pod phải tìm được ít nhất một node thỏa tất cả điều kiện cùng lúc.

Hướng xử lý:

1. Xác nhận node unreachable là sự cố thật và kiểm tra tình trạng khôi phục node.
2. Xem `kubectl describe node` để xác định CPU allocatable/requests trên node còn lại.
3. Kiểm tra Pod selector và nhãn trên node thứ ba; xác minh label có bị thiếu do cấu hình node pool không.
4. Nếu node pool phù hợp thiếu capacity, mở rộng node group đúng loại và đúng zone.
5. Theo dõi autoscaler xem Pod có được nhận diện là có thể schedule trên node mới không.
6. Sau khi Pod được gán node, kiểm tra container startup, readiness và số replica Ready.

Nếu label là yêu cầu cách ly bắt buộc, không nên xóa selector chỉ để đưa Pod lên node bất kỳ. Cần khôi phục đúng node pool hoặc cung cấp node mới có nhãn và đặc tính phù hợp.

## 13. Các chỉ số cần theo dõi để biết cụm có thể tự phục hồi

Capacity readiness nên được quan sát liên tục, không chỉ khi sự cố xảy ra.

| Nhóm chỉ số | Ví dụ quan sát | Ý nghĩa |
|---|---|---|
| Desired vs Ready | `spec.replicas`, `status.readyReplicas`, `availableReplicas` | Workload có đủ bản sao phục vụ không |
| Pod scheduling | Số Pod Pending, tuổi Pod Pending, `FailedScheduling` events | Pod thay thế có tìm được node không |
| Node health | Node Ready, pressure conditions, taint | Capacity thực sự khả dụng |
| Allocatable headroom | Requests đã cấp / allocatable theo CPU, memory, ephemeral storage | Còn chỗ theo góc nhìn scheduler |
| Pod slots | Số Pod hiện tại so với giới hạn node | Còn khả năng tạo Pod không |
| Autoscaler | Unschedulable Pods, scale-up attempts, max node count, cloud errors | Có thể bổ sung capacity không |
| Storage | PVC Pending, volume attach/mount errors, topology | Workload stateful có thể chạy trên node mới không |
| Recovery time | Thời gian từ Pod mất đến Pod replacement Ready | Đo tốc độ tự phục hồi thực tế |

Nên đặt cảnh báo cho:

- Pod Pending lâu hơn ngưỡng dịch vụ cho phép.
- `availableReplicas` thấp hơn mục tiêu trong thời gian dài.
- Node Ready giảm hoặc pressure condition tăng.
- Capacity headroom xuống thấp theo zone hoặc node pool.
- Autoscaler không scale được hoặc node group chạm max.
- PVC/CSI attach lỗi khiến Pod thay thế không thể mount dữ liệu.

Không chỉ theo dõi tổng cluster. Dashboard cần phân tách theo zone, node pool và loại tài nguyên để phát hiện capacity lệch vùng.

## 14. Những nhầm lẫn cần tránh

- **Controller tạo Pod không đồng nghĩa Pod chạy được.** Scheduler vẫn cần node phù hợp.
- **Tổng CPU/RAM còn dư không đồng nghĩa có node phù hợp.** Capacity phải tồn tại ở node đáp ứng mọi constraints.
- **CPU usage thấp không chứng minh còn capacity scheduling.** Scheduler dựa trên requests và allocatable.
- **PodDisruptionBudget không dự trữ tài nguyên.** PDB giới hạn một số voluntary eviction qua Eviction API; nó không ngăn mất node đột ngột và không tạo thêm capacity.
- **Preemption không sửa mọi constraint.** Nó không tạo label, gỡ taint hoặc di chuyển volume sang zone khác.
- **Autoscaler không thể thêm node bất kỳ.** Node mới phải thuộc node group thỏa yêu cầu của Pod và còn quota/capacity.
- **Pod Pending không luôn do thiếu CPU/RAM.** Có thể do taint, affinity, topology, PVC, hostPort, Pod count hoặc quota.
- **Pod Scheduled không đồng nghĩa Ready.** Sau khi gán node vẫn có thể lỗi image, CNI, CSI, startup hoặc readiness.
- **Pod độc lập không tự được controller tạo lại.** Muốn có self-healing ở cấp workload, cần controller phù hợp như Deployment, StatefulSet hoặc Job.

## 15. Tự kiểm tra

1. Vì sao ReplicaSet có thể tạo Pod thay thế nhưng workload vẫn thiếu một replica Ready?
2. Scheduler dùng `requests` và `allocatable` như thế nào để xác định node còn chỗ?
3. Vì sao `kubectl top node` báo CPU usage thấp nhưng Pod vẫn có thể gặp `Insufficient cpu`?
4. Một node còn CPU và RAM nhưng có taint `NoSchedule` mà Pod không toleration. Node đó có được tính là capacity phù hợp không?
5. Vì sao tổng capacity của cluster không đủ để kết luận Pod có thể schedule?
6. `WaitForFirstConsumer` và PV node affinity có thể ảnh hưởng đến Pod replacement như thế nào?
7. ResourceQuota khác thiếu capacity node ở điểm nào?
8. Preemption có thể giải quyết những loại thiếu hụt nào và không giải quyết được những constraint nào?
9. Cluster Autoscaler có thể không scale up trong những trường hợp nào?
10. PDB có bảo vệ workload khi node chết đột ngột hoặc dự trữ chỗ cho Pod thay thế không?
11. Khi Pod đã có `spec.nodeName` nhưng chưa Ready, nên chuyển hướng chẩn đoán sang thành phần nào?
12. Vì sao cần tính `maxSurge` khi thiết kế headroom cho rollout và tự phục hồi?

**Gợi ý trả lời:**

1. ReplicaSet chỉ duy trì số Pod object mong muốn. Pod mới vẫn có thể Pending, không mount được volume, không kéo được image hoặc chưa qua readiness.
2. Scheduler so sánh effective requests của Pod với allocatable còn lại trên từng node sau khi tính requests đã cấp cho các Pod khác và các thành phần liên quan.
3. Usage là mức tiêu thụ tại thời điểm đo; scheduler dựa trên requests đã đặt chỗ. Node có thể usage thấp nhưng requests đã gần hết allocatable.
4. Không, nếu Pod không có toleration phù hợp thì node bị loại bởi Filter dù tài nguyên còn.
5. Tài nguyên phải tập trung trên cùng node thỏa nhãn, taint, topology, storage, port và các điều kiện bắt buộc; tổng số cộng dồn không thể kết hợp giữa nhiều node để đặt một Pod.
6. Pod dùng PVC có thể chỉ được schedule ở topology tương thích với PV. WaitForFirstConsumer giúp chọn topology lúc provision volume mới; nó không di chuyển volume đã tồn tại.
7. ResourceQuota giới hạn mức tài nguyên/object ở namespace và có thể chặn API tạo Pod; thiếu node capacity là scheduler không tìm được node sau khi Pod đã được tạo.
8. Preemption có thể giải phóng CPU/memory hoặc tài nguyên có thể thu hồi từ Pod priority thấp hơn. Nó không tạo nhãn, gỡ taint, sửa affinity, giải quyết storage topology hoặc cung cấp thiết bị không tồn tại.
9. Không có node group phù hợp, node group đạt max, cloud quota/capacity hết, Pod không thể schedule trên node mới hoặc bị chặn trước scheduler.
10. Không. PDB chủ yếu giới hạn voluntary eviction qua Eviction API; nó không ngăn node chết đột ngột và không reserve CPU/RAM.
11. Kiểm tra kubelet, container runtime, image pull, CNI, CSI, volume mount, startup/readiness probe và logs của ứng dụng.
12. `maxSurge` cho phép tạo thêm Pod tạm thời trong rollout. Nếu không có headroom cho số Pod surge, rollout có thể Pending hoặc không đạt tiến độ dù capacity cuối cùng đủ cho số replica mong muốn.
