# Chẩn đoán workload chờ vì không có nút đáp ứng điều kiện

## 1. Hiểu đúng trạng thái Pending và lỗi lập lịch

Một Pod ở trạng thái `Pending` chưa chắc scheduler đã thất bại. `Pending` là Pod phase bao quát khoảng thời gian từ khi API chấp nhận Pod cho tới khi Pod được chuẩn bị để chạy. Trong khoảng này, Pod có thể đang chờ scheduler chọn node, hoặc đã được gán node nhưng kubelet còn chuẩn bị sandbox, mạng, volume hay image.

Bài này tập trung vào trường hợp scheduler không tìm được node đáp ứng các điều kiện của Pod. Trong Kubernetes, scheduler thường thể hiện tình trạng này bằng condition `PodScheduled=False`, reason `Unschedulable` và event có reason `FailedScheduling`.

Cần phân biệt ba tình huống:

- **Chưa được schedule:** `spec.nodeName` còn rỗng, `PodScheduled` chưa thành công; scheduler chưa tìm được node phù hợp hoặc chưa xử lý được Pod.
- **Đã được schedule nhưng chưa khởi động:** `spec.nodeName` đã có giá trị, nhưng kubelet đang chuẩn bị môi trường, kéo image, mount volume hoặc tạo container.
- **Yêu cầu tạo Pod bị từ chối:** API server trả lỗi do quota, admission policy, schema hoặc quyền truy cập. Trường hợp này không tạo ra một Pod Pending để scheduler xử lý.

Ví dụ:

```text
Warning  FailedScheduling  default-scheduler
0/4 nodes are available:
1 Insufficient cpu,
1 node(s) had untolerated taint,
2 node(s) didn't match Pod's node affinity/selector.
```

Thông báo cho biết scheduler đã đánh giá bốn node nhưng không tìm được node nào vượt qua toàn bộ điều kiện lọc. Muốn biết Pod bị chặn bởi điều kiện nào, cần đọc event đầy đủ, cấu hình Pod và trạng thái từng node.

## 2. Scheduler tìm node phù hợp như thế nào?

Scheduler không chọn node chỉ dựa trên CPU đang sử dụng thấp nhất. Quy trình mặc định có hai phần chính:

1. **Filter:** loại các node không đáp ứng điều kiện bắt buộc của Pod.
2. **Score:** chấm điểm các node còn lại theo những chính sách ưu tiên, sau đó chọn node có điểm phù hợp nhất.

Nếu tất cả node đều bị loại ở bước Filter, bước Score không thể làm cho một node không phù hợp trở thành phù hợp. Các điều kiện lọc có thể đến từ requests, nhãn node, taint, volume, cổng host, quan hệ giữa Pod hoặc topology.

Các scheduler plugin thường tham gia những nhóm kiểm tra như:

| Nhóm kiểm tra | Ví dụ điều kiện |
|---|---|
| Node eligibility | Node đang `Ready`, không bị cordon hoặc đánh dấu unschedulable |
| Tài nguyên | CPU, memory, ephemeral storage, số Pod, GPU và extended resources |
| Node selection | `nodeSelector`, required node affinity |
| Taints và tolerations | Node có taint mà Pod không toleration |
| Pod relationships | Pod affinity và anti-affinity |
| Topology | Topology spread constraints theo zone, rack hoặc hostname |
| Volume | PVC/PV binding, node affinity của PV, topology và khả năng provision |
| Cổng và thiết bị | `hostPort`, thiết bị hoặc tài nguyên đặc biệt không còn khả dụng |

Tên plugin và thứ tự xử lý cụ thể có thể khác theo phiên bản Kubernetes, scheduler profile và cấu hình của cluster. Khi event không giải thích đủ, quản trị viên cần xem log scheduler và cấu hình plugin đang bật.

## 3. Kiểm tra tài nguyên: node có đủ chỗ cho Pod không?

### Scheduler dùng requests để tính khả năng cấp phát

Scheduler dựa vào tài nguyên được yêu cầu (`requests`) của các Pod đã được gán trên node và phần `allocatable` của node. Nó không quyết định placement bằng cách nhìn riêng mức CPU hoặc memory đang dùng tại thời điểm chạy.

Ví dụ, một node có `allocatable` là 8 CPU và 16 GiB bộ nhớ. Các Pod đã được gán trên node đang yêu cầu tổng cộng 7 CPU và 12 GiB. Một Pod mới yêu cầu 2 CPU và 2 GiB không thể được xếp vào node đó vì CPU còn có thể cấp phát theo requests chỉ còn 1 CPU, dù `kubectl top node` có thể cho thấy CPU usage thực tế đang thấp.

Đối với CPU:

- `1` tương đương một CPU core.
- `500m` tương đương nửa core.
- `250m` tương đương một phần tư core.

Đối với bộ nhớ, nên dùng đơn vị rõ ràng như `Mi` hoặc `Gi`. Ví dụ `512Mi` là 512 mebibyte; `1Gi` là 1 gibibyte.

Ví dụ Pod yêu cầu tài nguyên:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  containers:
    - name: worker
      image: example/report-worker:1.3.0
      resources:
        requests:
          cpu: "2"
          memory: "4Gi"
          ephemeral-storage: "2Gi"
        limits:
          cpu: "3"
          memory: "6Gi"
```

Nếu không node nào có đủ tài nguyên khả dụng theo requests, scheduler có thể phát event `Insufficient cpu`, `Insufficient memory` hoặc `Insufficient ephemeral-storage`.

### Những tài nguyên dễ bị bỏ sót

- **Số lượng Pod:** node có giới hạn số Pod tối đa. Node có thể còn CPU và memory nhưng không nhận thêm Pod.
- **Ephemeral storage:** container writable layer, log và `emptyDir` có thể tiêu thụ dung lượng lưu trữ tạm.
- **Extended resources:** GPU hoặc thiết bị do device plugin công bố, ví dụ `nvidia.com/gpu`.
- **Huge pages:** workload yêu cầu huge pages phải được đặt trên node có đúng lượng tài nguyên đó.
- **Pod overhead:** RuntimeClass có thể khai báo overhead được tính vào nhu cầu tài nguyên của Pod.
- **Init containers:** scheduler tính nhu cầu Pod theo quy tắc tài nguyên của container khởi tạo và container chạy thường; không nên chỉ cộng requests của application containers rồi kết luận node đủ chỗ.

`limits` chủ yếu kiểm soát mức sử dụng khi container chạy. Nếu một container chỉ khai báo limit mà không khai báo request riêng, Kubernetes có thể mặc định request bằng limit theo quy tắc admission; vì vậy hãy kiểm tra Pod đã được API lưu thực tế để biết requests cuối cùng.

### Cách xác minh

```bash
# Xem tài nguyên allocatable và requests đã cấp trên node
kubectl describe node <node-name>

# Xem usage hiện tại để đối chiếu, không dùng thay cho requests
kubectl top nodes

# Xem requests/limits của Pod
kubectl get pod <pod-name> -n production -o yaml

# Xem các Pod đang được gán lên một node
kubectl get pods -A --field-selector spec.nodeName=<node-name> -o wide
```

Trong phần `Allocated resources` của `kubectl describe node`, so sánh requests đã cấp với allocatable. Usage hiện tại từ metrics hữu ích để tìm áp lực runtime, nhưng một node usage thấp vẫn có thể không đủ chỗ theo requests.

## 4. Kiểm tra nodeSelector và node affinity

Pod có thể chỉ được phép chạy trên một nhóm node nhất định. Nếu nhãn trên node không khớp, scheduler loại node đó dù tài nguyên còn dư.

### nodeSelector

`nodeSelector` yêu cầu node có đủ các nhãn key/value đã khai báo. Tất cả cặp nhãn phải khớp.

Ví dụ:

```yaml
spec:
  nodeSelector:
    workload-tier: batch
    kubernetes.io/arch: amd64
```

Pod trên chỉ được xếp vào node có cả `workload-tier=batch` và `kubernetes.io/arch=amd64`.

### Node affinity

Node affinity cho phép biểu đạt điều kiện phong phú hơn:

- `requiredDuringSchedulingIgnoredDuringExecution`: điều kiện bắt buộc khi lập lịch. Nếu không có node thỏa mãn, Pod không được schedule.
- `preferredDuringSchedulingIgnoredDuringExecution`: sở thích để scheduler cộng điểm. Nếu không node nào thỏa sở thích, Pod vẫn có thể được đặt lên node khác nếu vượt qua mọi điều kiện bắt buộc.

Ví dụ:

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: node-pool
                operator: In
                values:
                  - compute
                  - memory
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 80
          preference:
            matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
```

Ở đây, Pod bắt buộc phải ở node thuộc pool `compute` hoặc `memory`. Trong các node đủ điều kiện, scheduler ưu tiên zone `zone-a`; nếu zone đó không có node khả dụng, các zone khác vẫn có thể được chọn.

### Cách chẩn đoán nhãn

```bash
# Xem nhãn trên tất cả node
kubectl get nodes --show-labels

# Lọc node theo nhãn dự kiến
kubectl get nodes -l workload-tier=batch

# Xem chi tiết nhãn và điều kiện của một node
kubectl describe node <node-name>

# Xem nodeSelector và affinity thực tế của Pod
kubectl get pod <pod-name> -n production -o yaml
```

Đối chiếu key, value, operator, chính tả và nhãn trên node. Một nhãn đã đổi tên hoặc bị xóa trong quá trình bảo trì có thể làm nhiều Pod cùng Pending.

## 5. Kiểm tra taints và tolerations

Taint cho phép node từ chối các Pod không có toleration tương ứng. Toleration cho phép Pod được xem xét trên node có taint; nó không tự bảo đảm Pod sẽ được đặt lên node đó.

Ba effect thường gặp:

| Effect | Ý nghĩa |
|---|---|
| `NoSchedule` | Không schedule Pod mới nếu Pod không toleration taint. |
| `PreferNoSchedule` | Cố gắng tránh node đó khi có lựa chọn khác; đây là ưu tiên mềm. |
| `NoExecute` | Pod không toleration không được schedule lên node; Pod đang chạy mà không toleration cũng có thể bị evict. |

Ví dụ node dành riêng cho workload GPU:

```bash
# Gắn taint để chỉ Pod phù hợp được xem xét trên node
kubectl taint nodes gpu-node-01 dedicated=gpu:NoSchedule

# Xem taints trên các node
kubectl get nodes -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints
```

Pod muốn chạy trên node này cần toleration tương ứng:

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: gpu
      effect: NoSchedule
```

Toleration không bắt Pod chạy trên node GPU. Nếu cần ưu tiên hoặc bắt buộc node GPU, hãy kết hợp thêm node label với `nodeSelector` hoặc node affinity.

Node cũng có thể nhận taint tự động khi gặp tình trạng như `NotReady`, `Unreachable`, `MemoryPressure`, `DiskPressure` hoặc `PIDPressure`. Nếu một nhóm node cùng bị loại, kiểm tra condition và taint để xác định đây là chính sách vận hành hay tình trạng hạ tầng.

```bash
# Xem condition, taints và tài nguyên của node
kubectl describe node <node-name>

# Xem tất cả node và trạng thái Ready
kubectl get nodes
```

Không nên thêm toleration rộng cho mọi taint chỉ để Pod được schedule. Làm như vậy có thể đặt workload lên node đang mất sức khỏe hoặc vi phạm ranh giới cách ly đã thiết kế.

## 6. Kiểm tra Pod affinity, anti-affinity và topology spread

Một Pod có thể yêu cầu được đặt gần hoặc xa các Pod khác:

- **Pod affinity:** yêu cầu hoặc ưu tiên đặt Pod cùng topology với Pod có nhãn phù hợp, ví dụ cùng zone với cache.
- **Pod anti-affinity:** yêu cầu hoặc ưu tiên tránh đặt Pod cùng topology với Pod có nhãn phù hợp, ví dụ tránh hai replica cùng hostname.
- **Topology spread constraints:** phân bố các Pod giữa zone, hostname hoặc topology domain theo mức chênh lệch cho phép.

Các ràng buộc này hữu ích cho độ trễ và tính sẵn sàng, nhưng có thể khiến Pod Pending khi cluster thiếu node hoặc thiếu topology domain phù hợp.

Ví dụ anti-affinity bắt buộc mỗi replica `api` ở một hostname khác nhau:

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

Nếu Deployment yêu cầu năm replica nhưng cluster chỉ có ba hostname đủ điều kiện, các replica bổ sung có thể không được schedule. Đây có thể là hành vi đúng theo yêu cầu chống tập trung, không phải lỗi scheduler.

Ví dụ topology spread:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: checkout
```

Với `DoNotSchedule`, scheduler không đặt Pod nếu việc thêm Pod làm phân bố vượt mức lệch cho phép theo các topology domain phù hợp. Nếu mục tiêu là ưu tiên phân bố nhưng vẫn cho phép chạy khi mất cân bằng, cân nhắc `ScheduleAnyway` sau khi đánh giá tác động.

Khi gặp lỗi nhóm này, kiểm tra:

1. Selector có khớp đúng label của các Pod liên quan không?
2. Node có đầy đủ topology label như `kubernetes.io/hostname` hoặc `topology.kubernetes.io/zone` không?
3. Có đủ hostname/zone khả dụng không?
4. `required` hay `preferred`, `DoNotSchedule` hay `ScheduleAnyway` có đúng với mức bắt buộc của yêu cầu không?
5. Các Pod hiện tại có tập trung vào một domain khiến Pod mới không thể thỏa điều kiện không?

## 7. Kiểm tra volume và topology của storage

Volume có thể giới hạn node mà Pod được phép chạy. Một PersistentVolume có thể mang node affinity hoặc được provision trong một zone cụ thể. Nếu Pod chỉ cho phép chạy ở zone khác, scheduler không thể thỏa mãn đồng thời cả hai ràng buộc.

Một số tình huống thường gặp:

- PVC chưa bound và storage class không thể provision volume.
- PV đã bound nhưng node affinity của PV không khớp node mà Pod được phép chạy.
- Storage backend hoặc CSI driver không có khả năng cung cấp volume tại zone cần thiết.
- Pod yêu cầu volume có topology hoặc access mode không tương thích với cách sử dụng dự kiến.
- Volume binding đang chờ scheduler chọn node để provision đúng topology.

Với StorageClass dùng `volumeBindingMode: WaitForFirstConsumer`, PVC có thể ở Pending cho tới khi có Pod tiêu thụ và scheduler xác định được node phù hợp. Đây là cơ chế trì hoãn có chủ đích để volume được tạo ở topology tương thích, không nhất thiết là sự cố.

Lệnh kiểm tra:

```bash
# Xem PVC và trạng thái binding
kubectl get pvc -n production

# Xem chi tiết lý do PVC chưa bound
kubectl describe pvc <claim-name> -n production

# Xem PV và node affinity
kubectl get pv
kubectl describe pv <pv-name>

# Xem StorageClass và binding mode
kubectl get storageclass
kubectl describe storageclass <class-name>

# Xem Pod events để tìm lỗi volume binding
kubectl describe pod <pod-name> -n production
```

Nếu event nêu `volume node affinity conflict` hoặc `unbound immediate PersistentVolumeClaims`, hãy kiểm tra cả PVC, PV, StorageClass, CSI controller và topology node. Không xóa PVC/PV để thử lại nếu chưa xác định chính sách lưu giữ dữ liệu và hậu quả đối với dữ liệu đang có.

## 8. Kiểm tra cổng, thiết bị và các điều kiện ít gặp hơn

Ngoài tài nguyên CPU và memory, một số điều kiện khác cũng có thể loại node:

- **hostPort:** nếu Pod yêu cầu một cổng trên địa chỉ của node nhưng cổng đó đã được Pod khác sử dụng, node có thể bị loại.
- **GPU hoặc thiết bị:** node cần có extended resource tương ứng và device plugin hoạt động.
- **RuntimeClass:** runtime handler cần tồn tại và overhead khai báo có thể làm tăng yêu cầu tài nguyên.
- **Node unschedulable:** node đã bị cordon hoặc `spec.unschedulable` được đặt thành true.
- **Scheduler name:** Pod khai báo `spec.schedulerName` có thể đang chờ một scheduler tùy chỉnh; nếu scheduler đó không chạy hoặc không theo dõi Pod, default scheduler sẽ không xử lý thay.
- **Scheduling gates:** Pod có `spec.schedulingGates` chưa được gỡ sẽ chưa đủ điều kiện để scheduler lập lịch.
- **NodeName:** nếu `spec.nodeName` được đặt trực tiếp, Pod bỏ qua scheduler; kubelet trên node được chỉ định sẽ cố gắng chạy Pod. Đây không phải tình huống scheduler không tìm được node.

Lệnh kiểm tra:

```bash
# Xem các trường điều khiển việc schedule của Pod
kubectl get pod <pod-name> -n production -o jsonpath='{.spec.nodeName}{"\n"}{.spec.schedulerName}{"\n"}{.spec.schedulingGates[*].name}{"\n"}'

# Xem node có bị cordon hay không
kubectl get nodes

# Xem Pod đang dùng hostPort hoặc extended resources
kubectl get pod <pod-name> -n production -o yaml
```

Nếu Pod dùng scheduler tùy chỉnh, cần kiểm tra scheduler đó có đang chạy, có đúng profile/plugin và có theo dõi đúng `schedulerName` hay không. Nếu Pod bị scheduling gate giữ lại, cần xác định controller hoặc quy trình nào có trách nhiệm gỡ gate; không xóa gate tùy tiện khi chưa hoàn tất bước chuẩn bị mà gate bảo vệ.

## 9. Preemption và autoscaling có giải quyết được không?

### Preemption

Pod có PriorityClass cao hơn có thể khiến scheduler xem xét preemption: chọn node và evict một số Pod có priority thấp hơn để giải phóng tài nguyên cho Pod ưu tiên cao. Preemption có thể hữu ích khi nguyên nhân chính là thiếu tài nguyên có thể giải phóng.

Preemption không giải quyết được mọi trường hợp:

- Node không có nhãn bắt buộc hoặc không thỏa node affinity.
- Node có taint mà Pod không toleration.
- Topology hoặc Pod anti-affinity không thể thỏa mãn sau khi evict.
- Volume không tương thích với node hoặc zone.
- Thiết bị đặc biệt không có trên bất kỳ node phù hợp nào.
- Không có victim phù hợp hoặc Pod không được phép preempt.

Vì vậy, thấy `preemption is not helpful` không có nghĩa scheduler bị lỗi. Nó có nghĩa việc loại Pod khác không làm xuất hiện node hợp lệ theo các ràng buộc còn lại.

### Cluster autoscaler

Cluster Autoscaler có thể yêu cầu thêm node khi Pod Pending do thiếu tài nguyên và có node group phù hợp có thể đáp ứng yêu cầu. Nó không tự giải quyết được các ràng buộc bất khả thi, ví dụ:

- Pod yêu cầu label mà không node group nào cung cấp.
- Taint của node mới không được Pod toleration.
- Pod cần volume ở zone mà node group không thể mở rộng.
- Node group đã chạm giới hạn tối đa.
- Cloud provider hết quota hoặc không còn capacity cho loại máy cần thiết.
- Pod affinity/anti-affinity hoặc topology spread vẫn không thể thỏa mãn trên node mới.

Khi Pod Pending kéo dài, kiểm tra cả event của Pod và log/sự kiện autoscaler. Nếu autoscaler không scale up, cần biết lý do: không có node group phù hợp, đã chạm max size, cloud API từ chối hay Pod không thể schedule ngay cả trên node mới.

Không nên mặc định tăng số node hoặc giảm requests trước khi hiểu điều kiện lọc. Thay đổi đó có thể tăng chi phí mà không giải quyết được nguyên nhân.

## 10. Quy trình chẩn đoán có thứ tự

Có thể dùng quy trình sau cho một Pod đang chờ vì scheduler không tìm được node:

1. **Xác nhận Pod thực sự chưa được schedule.** Kiểm tra `spec.nodeName`, condition `PodScheduled`, phase và event. Nếu nodeName đã có giá trị, chuyển sang kiểm tra kubelet, image, volume và sandbox.
2. **Đọc thông báo FailedScheduling.** Ghi lại tất cả nhóm lý do như Insufficient CPU, untolerated taint, node affinity mismatch, volume conflict hoặc Too many pods.
3. **Kiểm tra tài nguyên từng node.** So sánh allocatable với requests đã cấp, bao gồm CPU, memory, ephemeral storage, pod count và extended resources.
4. **Kiểm tra nhãn và taint.** Đối chiếu `nodeSelector`, required node affinity và tolerations với labels/taints thật trên node.
5. **Kiểm tra topology và quan hệ Pod.** Xem Pod affinity/anti-affinity, topology spread, số domain khả dụng và nhãn topology.
6. **Kiểm tra storage.** Xem PVC, PV, StorageClass, node affinity và event từ CSI.
7. **Kiểm tra scheduler và cơ chế mở rộng.** Xác nhận `schedulerName`, scheduling gates, scheduler logs, PriorityClass, preemption và autoscaler.
8. **Chọn cách sửa nhỏ nhất theo yêu cầu workload.** Điều chỉnh requests, bổ sung node capacity, sửa label, toleration hoặc storage topology chỉ khi chúng phù hợp với mục tiêu placement và chính sách vận hành.
9. **Quan sát lại.** Theo dõi Pod được gán node, môi trường được chuẩn bị, container khởi chạy và Pod đạt Ready. Lập lịch thành công chưa đồng nghĩa workload đã phục vụ.

Các lệnh tổng hợp:

```bash
# 1. Xem Pod và node đã được gán chưa
kubectl get pod <pod-name> -n production -o wide

# 2. Xem lý do scheduler từ chối các node
kubectl describe pod <pod-name> -n production

# 3. Xem các node, nhãn và trạng thái
kubectl get nodes --show-labels

# 4. Xem requests/allocatable trên node
kubectl describe node <node-name>

# 5. Xem PVC, PV và StorageClass
kubectl get pvc -n production
kubectl get pv
kubectl get storageclass

# 6. Xem event mới nhất trong namespace
kubectl get events -n production --sort-by=.lastTimestamp
```

Để quan sát scheduler ở cấp cluster, quản trị viên có thể kiểm tra log của kube-scheduler và các chỉ số scheduling được hệ thống giám sát thu thập. Trong cluster managed, control plane có thể không cho truy cập trực tiếp log scheduler; khi đó dùng event, metric do nhà cung cấp cung cấp và trạng thái autoscaler.

## 11. Tình huống thực hành: Pod yêu cầu GPU nhưng không tìm được node

Một nhóm triển khai Pod xử lý video với cấu hình:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: video-encoder
spec:
  nodeSelector:
    accelerator: nvidia
  containers:
    - name: encoder
      image: example/video-encoder:2.0.0
      resources:
        requests:
          cpu: "4"
          memory: "8Gi"
          nvidia.com/gpu: "1"
        limits:
          cpu: "4"
          memory: "8Gi"
          nvidia.com/gpu: "1"
```

Pod ở Pending và event báo:

```text
0/5 nodes are available:
2 node(s) didn't match Pod's node selector,
2 Insufficient nvidia.com/gpu,
1 node(s) had untolerated taint.
```

Cách phân tích:

- Hai node không có nhãn `accelerator=nvidia`, nên bị loại ngay cả khi còn CPU và memory.
- Hai node có thể có nhãn phù hợp nhưng không còn GPU khả dụng theo extended resource request.
- Node còn lại có taint mà Pod không toleration; cần xác định taint có chủ đích hay do node đang có vấn đề.

Không nên chỉ thêm toleration để Pod chạy trên node cuối cùng. Trước hết cần kiểm tra node đó có GPU thật, device plugin có công bố `nvidia.com/gpu`, taint có đại diện cho tình trạng cần tránh và node có đủ CPU/memory hay không.

Hướng xử lý có thể là:

1. Xác minh nhãn GPU và device plugin trên các node GPU.
2. Kiểm tra số GPU allocatable và GPU đã được cấp cho Pod khác.
3. Xác định taint trên node thứ năm; nếu là taint dành riêng cho workload khác hoặc phản ánh node lỗi, giữ nguyên chính sách.
4. Nếu thiếu GPU capacity, mở rộng node pool GPU phù hợp và kiểm tra giới hạn/quota của cloud provider.
5. Theo dõi event để xác nhận Pod đã được schedule, sau đó kiểm tra container và readiness.

Tình huống cho thấy một Pod có thể bị loại vì nhiều điều kiện độc lập. Sửa một điều kiện chưa chắc đủ nếu các điều kiện khác vẫn chưa được đáp ứng.

## 12. Nguyên tắc xử lý an toàn

- Sửa theo bằng chứng từ event, Pod spec và node state; không suy luận từ phase Pending một mình.
- Phân biệt điều kiện bắt buộc (`required`, `NoSchedule`, `DoNotSchedule`) với ưu tiên mềm (`preferred`, `PreferNoSchedule`, `ScheduleAnyway`).
- Giữ nguyên taint, affinity và topology khi chúng bảo vệ phân vùng workload, dữ liệu hoặc yêu cầu sẵn sàng.
- Không xóa PVC/PV, giảm replica hoặc evict Pod đang phục vụ chỉ để tạo chỗ trống nếu chưa đánh giá tác động.
- Khi mở rộng node, kiểm tra khả năng đáp ứng thực tế của node group, zone, quota, GPU và storage.
- Sau khi sửa, xác minh cả placement, container startup và readiness; một Pod được gán node vẫn có thể thất bại ở giai đoạn sau.

## 13. Tự kiểm tra

1. Pod ở phase Pending nhưng `spec.nodeName` đã có giá trị. Bạn nên điều tra scheduler hay kubelet và các bước chuẩn bị trên node trước?
2. Vì sao `kubectl top node` cho thấy CPU thấp nhưng scheduler vẫn báo `Insufficient cpu`?
3. `nodeSelector` khác `preferredDuringSchedulingIgnoredDuringExecution` như thế nào?
4. Toleration có bảo đảm Pod được đặt lên node có taint không? Cần thêm điều kiện gì nếu muốn chọn node đó?
5. PVC ở Pending có luôn là lỗi không? `WaitForFirstConsumer` ảnh hưởng tới trình tự binding như thế nào?
6. Vì sao preemption có thể không giúp được Pod bị chặn bởi node affinity hoặc taint?
7. Cluster Autoscaler có thể không scale up dù Pod Pending trong những trường hợp nào?
8. Nếu event có cả `Insufficient nvidia.com/gpu` và `untolerated taint`, vì sao chỉ thêm toleration có thể chưa giải quyết được vấn đề?

**Gợi ý trả lời:**

1. Khi `spec.nodeName` đã có giá trị, Pod đã được gán node. Hãy kiểm tra kubelet, container runtime, Pod sandbox, CNI, volume, image pull và cấu hình container.
2. Scheduler so sánh requests với allocatable còn lại sau khi tính requests của Pod đã được gán. `kubectl top` hiển thị mức sử dụng hiện tại; mức usage thấp không làm giảm requests đã được cấp.
3. `nodeSelector` là điều kiện bắt buộc theo cặp nhãn. `preferredDuringSchedulingIgnoredDuringExecution` chỉ cộng điểm ưu tiên; scheduler vẫn có thể chọn node khác nếu node đó thỏa mọi điều kiện bắt buộc.
4. Toleration chỉ cho phép Pod được xem xét trên node có taint. Muốn chọn node đó, cần thêm nhãn node và `nodeSelector` hoặc node affinity phù hợp, đồng thời thỏa các ràng buộc tài nguyên và topology khác.
5. PVC ở Pending có thể là trạng thái chờ có chủ đích. Với `WaitForFirstConsumer`, việc bind/provision volume được trì hoãn để scheduler chọn node và topology tương thích với Pod.
6. Preemption có thể giải phóng tài nguyên bằng cách evict Pod có priority thấp hơn. Nó không tạo nhãn bắt buộc, gỡ taint, thay đổi node affinity hoặc làm volume/zone không tương thích trở nên phù hợp.
7. Autoscaler có thể không scale khi không có node group đáp ứng các ràng buộc, node group đã đạt max size, cloud provider hết quota/capacity, hoặc Pod vẫn không thể schedule trên node mới.
8. Toleration chỉ giải quyết điều kiện taint. Nếu node không còn GPU khả dụng, Pod vẫn không được schedule; cần kiểm tra extended resource và device plugin hoặc bổ sung node GPU phù hợp.
