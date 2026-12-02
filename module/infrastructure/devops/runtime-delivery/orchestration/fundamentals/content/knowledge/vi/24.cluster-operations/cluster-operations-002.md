# Ngăn nhận workload mới trước khi bảo trì một nút

## 1. Vì sao cần ngăn scheduling trước khi bảo trì?

Một Kubernetes cluster thường có nhiều node cùng chạy workload. Khi cần vá hệ điều hành, nâng cấp kernel, thay phần cứng, kiểm tra mạng hoặc khởi động lại một node, cần bảo đảm scheduler không tiếp tục đặt Pod mới lên node đó trong lúc chuẩn bị bảo trì.

Nếu không ngăn scheduling trước, Pod mới có thể được gán vào node ngay sau khi người vận hành bắt đầu di chuyển workload. Điều này làm tăng số Pod phải xử lý, kéo dài thời gian bảo trì và có thể khiến ứng dụng mất capacity đột ngột.

Kubernetes cung cấp thao tác **cordon** để đánh dấu node không còn nhận Pod mới qua scheduler thông thường. Lệnh `kubectl cordon` đặt trường `spec.unschedulable` của Node thành `true`. Các Pod đang chạy vẫn tiếp tục hoạt động; cordon không tự dừng, xóa hoặc di chuyển chúng.

Nếu cần đưa workload ra khỏi node, dùng **drain** sau khi cordon. Drain yêu cầu các Pod phù hợp rời node một cách có kiểm soát, thường thông qua Eviction API để tôn trọng PodDisruptionBudget (PDB).

Quy trình bảo trì thường gồm:

1. Kiểm tra capacity và workload đang nằm trên node.
2. Cordon node để ngăn Pod mới được scheduler đặt vào.
3. Drain workload theo chính sách gián đoạn và dữ liệu.
4. Xác nhận node đã sẵn sàng cho thao tác bảo trì.
5. Vá, reboot hoặc thay phần cứng.
6. Xác minh node và workload sau bảo trì.
7. Uncordon để cho phép scheduler dùng node trở lại.

## 2. Cordon làm gì và không làm gì?

Cordon là thao tác thay đổi khả năng nhận Pod mới của một node:

```bash
kubectl cordon worker-03
```

Kết quả thường hiển thị node đã được đánh dấu `SchedulingDisabled`. Có thể kiểm tra:

```bash
kubectl get nodes
kubectl describe node worker-03
```

Trong API, trường quan trọng là:

```yaml
spec:
  unschedulable: true
```

Scheduler mặc định sẽ không chọn node này cho Pod mới. Tuy nhiên:

- Pod đã chạy trên node tiếp tục chạy.
- Cordon không gọi Eviction API và không xóa Pod.
- Cordon không dừng kubelet, container runtime hoặc process trên node.
- Cordon không bảo đảm node đã sạch workload.
- Cordon không tự tạo thêm capacity trên node khác.
- Cordon không thay thế drain nếu cần di chuyển workload.

Điều này quan trọng: sau khi cordon, workload hiện hữu vẫn có thể tiếp tục phục vụ traffic trong khi người vận hành kiểm tra và chuẩn bị drain.

### Những Pod vẫn có thể xuất hiện trên node đã cordon

Cordon tác động tới quyết định của scheduler. Một số trường hợp đặc biệt cần được hiểu:

- **DaemonSet Pod:** controller DaemonSet thường cần chạy Pod trên node để cung cấp logging, networking, storage hoặc monitoring. DaemonSet Pod có toleration cho node unschedulable nên vẫn có thể được tạo trên node đã cordon.
- **Pod đặt `spec.nodeName`:** khi manifest chỉ định trực tiếp nodeName, Pod được bind tới node mà không qua quyết định scheduling thông thường. Không dùng nodeName để triển khai workload ứng dụng trong thời gian node đang bảo trì.
- **Custom scheduler:** scheduler tùy chỉnh cần có logic tôn trọng trạng thái unschedulable. Không giả định mọi scheduler đều có hành vi giống scheduler mặc định.
- **Pod có toleration phù hợp:** một Pod có thể được cấu hình để chấp nhận node unschedulable trong một số luồng scheduling. Kiểm tra toleration và controller trước khi kết luận node không thể nhận bất kỳ Pod nào.

Vì vậy, `SchedulingDisabled` là tín hiệu quan trọng nhưng không phải bằng chứng duy nhất rằng không còn Pod mới xuất hiện. Hãy tiếp tục quan sát Pod theo node trong suốt quy trình.

## 3. Phân biệt cordon, drain và taint

Ba khái niệm thường được nhắc cùng nhau nhưng có mục đích khác nhau:

| Cơ chế | Tác động | Dùng khi nào |
|---|---|---|
| `cordon` | Đánh dấu node unschedulable để scheduler thông thường không đặt Pod mới vào | Chuẩn bị node cho bảo trì |
| `drain` | Evict/xóa các Pod phù hợp khỏi node theo quy trình graceful | Di chuyển workload ra khỏi node |
| `taint` | Gắn điều kiện lên node; Pod cần toleration tương ứng mới được schedule hoặc tiếp tục ở đó tùy effect | Phân loại node, cô lập workload hoặc kiểm soát placement |

Cordon dùng trường `spec.unschedulable`; taint dùng `spec.taints`. Chúng không phải cùng một thao tác.

Ví dụ taint node:

```bash
kubectl taint nodes worker-03 maintenance=true:NoSchedule
```

Taint `NoSchedule` ngăn Pod không có toleration tương ứng được schedule lên node. Pod đang chạy thường không bị đẩy ra chỉ vì taint này được thêm.

Các effect khác có hành vi khác:

- `NoSchedule`: không schedule Pod mới nếu Pod không toleration taint.
- `PreferNoSchedule`: scheduler cố tránh node nhưng không bảo đảm tuyệt đối.
- `NoExecute`: Pod không toleration có thể bị evict khỏi node; Pod có toleration với `tolerationSeconds` có thể ở lại trong thời gian quy định.

Để bảo trì một node, `cordon` là cách trực tiếp và dễ nhận biết để ngăn scheduling thông thường. Không thêm `NoExecute` tùy tiện vì có thể gây eviction ngoài kế hoạch.

## 4. Kiểm tra trước khi cordon

Trước khi cô lập node, xác định workload nào đang chạy trên đó và liệu cluster có đủ capacity để tiếp nhận chúng ở các node còn lại.

### 4.1. Xem node và tình trạng tài nguyên

```bash
kubectl get nodes -o wide
kubectl describe node worker-03
kubectl top nodes
```

Kiểm tra:

- Node có `Ready` hay không.
- CPU/memory allocatable và requests đã được đặt.
- Taints, labels, topology zone và node pool.
- Disk pressure, memory pressure, PID pressure và các condition khác.
- Node có đang trong quá trình nâng cấp hoặc bị automation khác quản lý không.

`kubectl top` hiển thị usage hiện tại; scheduler chủ yếu xét requests, allocatable, affinity, taints, topology và các ràng buộc khác. Một node khác có CPU usage thấp vẫn có thể không đủ capacity theo requests hoặc không phù hợp với Pod.

### 4.2. Liệt kê Pod trên node

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
```

Với từng Pod, xác định:

- Thuộc Deployment, ReplicaSet, StatefulSet, DaemonSet, Job hay controller nào.
- Có phải Pod độc lập do người dùng tạo trực tiếp không.
- Có dùng `emptyDir`, local PV hoặc dữ liệu cục bộ trên node không.
- Có yêu cầu node affinity, nodeSelector hoặc topology spread khiến Pod không thể chạy ở node khác không.
- Có dùng hostPath, hostNetwork, hostPID hoặc device của node không.
- Có phải thành viên quorum của database, etcd hoặc hệ thống stateful không.

Pod không có controller quản lý có thể không được tạo lại sau khi bị drain. Không xóa Pod độc lập nếu chưa xác định cách khôi phục.

### 4.3. Kiểm tra PDB và replica

```bash
kubectl get pdb -A
kubectl describe pdb <pdb-name> -n <namespace>
kubectl get deployments,statefulsets -A
```

Đối chiếu:

- `minAvailable` hoặc `maxUnavailable` của PDB.
- `disruptionsAllowed` hiện tại.
- Số replica mong muốn và số replica Ready.
- Readiness probe có phản ánh đúng khả năng phục vụ không.
- Anti-affinity và topology spread có phân bố replica qua node/zone không.
- Các Pod còn lại có đủ capacity để tiếp nhận traffic và tải sau khi drain không.

Nếu `disruptionsAllowed` bằng 0, drain có thể phải chờ hoặc thất bại khi eviction bị PDB chặn. Không bypass PDB ngay chỉ để hoàn thành cửa sổ bảo trì.

### 4.4. Kiểm tra dữ liệu và storage

Các loại storage có tác động khác nhau:

| Loại dữ liệu/volume | Điều cần xác minh trước drain |
|---|---|
| `emptyDir` | Dữ liệu sẽ mất khi Pod bị xóa; chỉ tiếp tục nếu dữ liệu là tạm thời hoặc đã được xử lý |
| PVC dùng network storage | CSI attach/detach, access mode, thời gian attach và khả năng mount trên node khác |
| Local PersistentVolume | PV thường gắn với node/topology cụ thể; Pod thay thế có thể không schedule được trên node khác |
| `hostPath` | Dữ liệu nằm trên filesystem node; drain không tự di chuyển dữ liệu |
| Ephemeral volume | Kiểm tra lifecycle và nơi lưu dữ liệu trước khi xóa Pod |

Không coi drain là thao tác backup. Dữ liệu cần bền vững phải được lưu trên storage có lifecycle và khả năng phục hồi phù hợp.

## 5. PodDisruptionBudget bảo vệ availability ra sao?

PodDisruptionBudget (PDB) đặt giới hạn số Pod có thể bị gián đoạn bởi các voluntary disruption thông qua Eviction API. `kubectl drain` mặc định dùng cơ chế eviction khi API hỗ trợ, vì vậy PDB có thể làm drain chờ cho tới khi đủ ngân sách gián đoạn.

Ví dụ PDB yêu cầu ít nhất hai Pod luôn khả dụng:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Nếu Deployment có ba Pod healthy và selector của PDB chọn đúng cả ba Pod, về lý thuyết chỉ một Pod có thể bị voluntary disruption tại một thời điểm. Sau khi Pod thay thế Ready, ngân sách có thể được khôi phục để tiếp tục drain Pod kế tiếp.

Có thể dùng `maxUnavailable` thay cho `minAvailable`:

```yaml
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: orders-api
```

Không cấu hình đồng thời cả `minAvailable` và `maxUnavailable` trong cùng PDB.

PDB không bảo đảm ứng dụng không gián đoạn trong mọi tình huống:

- PDB chủ yếu kiểm soát voluntary eviction qua Eviction API.
- Node crash, mất điện hoặc lỗi mạng không bị PDB ngăn chặn.
- Xóa Pod trực tiếp thay vì eviction có thể không tôn trọng PDB.
- `kubectl drain --disable-eviction` dùng delete thay cho eviction và bỏ qua PDB; chỉ cân nhắc trong tình huống khẩn cấp đã được phê duyệt.
- PDB không tạo thêm replica, không bảo đảm replica ở các failure domain khác nhau và không sửa readiness probe sai.
- PDB không thay thế quorum hoặc giao thức failover của database.

Đối với workload stateful, kiểm tra cả PDB, quorum, replication lag, leader placement và khả năng phục hồi của storage.

## 6. Drain đưa workload ra khỏi node

Lệnh drain thường dùng:

```bash
kubectl drain worker-03 --ignore-daemonsets
```

Drain tự động cordon node nếu node chưa được cordon. Sau đó, kubectl yêu cầu các Pod phù hợp rời node. Khi eviction được chấp nhận, controller như Deployment hoặc StatefulSet sẽ tạo Pod thay thế theo desired state và scheduler tìm node phù hợp.

### Các cờ thường gặp

| Cờ | Tác dụng | Lưu ý |
|---|---|---|
| `--ignore-daemonsets` | Cho phép drain tiếp tục dù node có Pod do DaemonSet quản lý; các Pod DaemonSet vẫn ở node | Không xóa DaemonSet Pod |
| `--delete-emptydir-data` | Cho phép xóa Pod dùng `emptyDir` | Dữ liệu trong `emptyDir` sẽ mất |
| `--force` | Cho phép xử lý Pod không được controller quản lý | Có thể làm mất Pod độc lập; không phải nút bypass PDB |
| `--grace-period` | Điều chỉnh thời gian graceful termination cho Pod bị drain | Chọn theo ứng dụng và lifecycle hook |
| `--timeout` | Giới hạn tổng thời gian chờ drain | Khi timeout, cần kiểm tra Pod/PDB còn vướng |

Ví dụ drain có chủ đích chấp nhận dữ liệu tạm trong `emptyDir`:

```bash
kubectl drain worker-03 --ignore-daemonsets --delete-emptydir-data --timeout=15m
```

Không thêm `--force` hoặc `--disable-eviction` theo thói quen. Trước tiên hãy xác định Pod nào ngăn drain và vì sao.

### Pod do DaemonSet quản lý

DaemonSet Pod được giữ trên node trong quá trình drain và kubectl yêu cầu `--ignore-daemonsets` để tiếp tục. Đây thường là agent node-level như CNI, CSI, log collector hoặc monitoring agent.

Nếu node sắp reboot, các DaemonSet Pod cũng sẽ dừng theo node. Khi node quay lại, DaemonSet controller có thể tạo/khôi phục Pod phù hợp. Xác nhận các agent thiết yếu hoạt động lại trước khi mở node cho workload thông thường.

### Pod dùng emptyDir

Drain không xóa Pod dùng `emptyDir` trừ khi người vận hành cho phép bằng `--delete-emptydir-data`. Cờ này có nghĩa dữ liệu tạm trong volume sẽ mất khi Pod bị xóa. Kiểm tra ứng dụng có dùng `emptyDir` để lưu dữ liệu cần phục hồi hay không.

### Pod không có controller

Pod được tạo trực tiếp, không thuộc Deployment/StatefulSet/Job hoặc controller khác, có thể không được tạo lại sau drain. `--force` cho phép xử lý một số Pod kiểu này nhưng không tạo controller thay thế. Chỉ dùng sau khi xác nhận Pod có thể được tái tạo hoặc không còn cần thiết.

### Static Pod và mirror Pod

Static Pod được kubelet quản lý từ manifest trên node. API server có thể hiển thị mirror Pod đại diện, nhưng drain không thể điều khiển vòng đời static Pod như Pod thông thường. Các static Pod có thể tiếp tục chạy cho tới khi node/kubelet dừng hoặc manifest bị thay đổi. Với node control plane, cần làm theo quy trình bảo trì riêng của control plane và etcd.

## 7. Capacity và ràng buộc scheduling sau khi drain

Cordon và drain chỉ thay đổi placement; chúng không bảo đảm Pod thay thế có thể chạy ở node khác.

Các nguyên nhân Pod thay thế bị Pending:

- Node còn lại không đủ CPU/memory requests hoặc Pod slots.
- Node affinity/nodeSelector yêu cầu đúng node đang cordon.
- Taint trên node khác không được Pod toleration.
- Pod anti-affinity không tìm được node đáp ứng.
- Topology spread yêu cầu phân bố mà cluster hiện không thể đáp ứng.
- PVC hoặc local PV bị ràng buộc với zone/node.
- Pod dùng hostPort hoặc tài nguyên thiết bị đã bị chiếm.
- Admission policy từ chối Pod mới.
- Quota namespace đã hết.

Trước khi drain, mô phỏng khả năng tiếp nhận theo requests và placement constraints. Có thể xem sự kiện scheduler sau khi một Pod được tạo:

```bash
kubectl get pods -n production -o wide
kubectl describe pod <replacement-pod> -n production
```

Thông báo `Insufficient cpu`, `Insufficient memory`, `node(s) had untolerated taint` hoặc `didn't match Pod's node affinity` cho biết nguyên nhân cần xử lý.

Nếu cluster không đủ capacity, có thể cần scale node pool trước, giảm tải, điều chỉnh replica hoặc thực hiện bảo trì vào cửa sổ phù hợp. Không drain đồng thời nhiều node nếu điều đó làm mất capacity hoặc vượt PDB của các ứng dụng.

## 8. Quy trình bảo trì một node có kiểm soát

### Bước 1: Xác định phạm vi và điều kiện dừng

- Chọn đúng node và xác nhận node pool/zone.
- Xác định loại bảo trì, thời gian dự kiến và khả năng rollback.
- Kiểm tra node có phải control-plane/etcd member hoặc node chạy workload stateful quan trọng không.
- Thông báo các team sở hữu workload theo quy trình vận hành.
- Xác định tiêu chí dừng: PDB không cho eviction, workload mất quorum, capacity không đủ hoặc storage chưa an toàn.

### Bước 2: Kiểm tra cluster trước khi cordon

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
kubectl get pdb -A
kubectl top nodes
```

Đảm bảo các workload quan trọng có đủ replica healthy, node còn lại có capacity và storage có thể attach ở nơi khác. Nếu có Pod đơn lẻ hoặc local state, giải quyết trước.

### Bước 3: Cordon node

```bash
kubectl cordon worker-03
kubectl get nodes
```

Xác nhận node hiển thị `SchedulingDisabled`. Quan sát Pod được tạo mới và xác minh scheduler không đặt workload thông thường lên node đó. Nếu vẫn có Pod mới, kiểm tra DaemonSet, `nodeName`, toleration hoặc custom scheduler.

### Bước 4: Drain node

```bash
kubectl drain worker-03 --ignore-daemonsets --timeout=15m
```

Chỉ thêm `--delete-emptydir-data` nếu chấp nhận mất dữ liệu tạm. Chỉ thêm `--force` sau khi kiểm tra Pod unmanaged. Mặc định ưu tiên eviction để PDB bảo vệ voluntary disruption.

Nếu drain bị chặn:

1. Đọc chính xác Pod và PDB liên quan.
2. Kiểm tra `disruptionsAllowed`, replica healthy và readiness.
3. Kiểm tra capacity, affinity, storage và controller.
4. Chờ Pod thay thế Ready hoặc khôi phục replica nếu cần.
5. Điều chỉnh kế hoạch/capacity rồi thử lại theo runbook.

Không xóa PDB hoặc dùng `--disable-eviction` chỉ để lệnh drain kết thúc nhanh.

### Bước 5: Xác minh node trước bảo trì

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
kubectl describe node worker-03
```

Xác nhận không còn workload thông thường cần di chuyển. Pod DaemonSet và mirror Pod có thể vẫn hiển thị; phân biệt chúng với Pod ứng dụng. Kiểm tra controller đã tạo replica thay thế và ứng dụng vẫn healthy.

### Bước 6: Thực hiện bảo trì

Thực hiện thao tác vá OS, cập nhật kernel, reboot hoặc thay phần cứng theo quy trình của nền tảng. Giữ node cordoned trong suốt thời gian bảo trì. Với managed Kubernetes, dùng quy trình node pool/maintenance của nhà cung cấp nếu được yêu cầu.

### Bước 7: Xác minh sau bảo trì

```bash
kubectl get node worker-03
kubectl describe node worker-03
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
```

Kiểm tra Node `Ready`, kubelet/container runtime hoạt động, CNI/CSI/DaemonSet agent healthy, condition không báo DiskPressure/MemoryPressure/PIDPressure và node có đúng version/configuration mong muốn.

### Bước 8: Uncordon khi node đã sẵn sàng

```bash
kubectl uncordon worker-03
kubectl get nodes
```

Uncordon đặt node về trạng thái có thể được scheduler sử dụng. Nó không tự chuyển Pod từ node khác quay về node vừa bảo trì. Pod mới sẽ được schedule lên node đó khi có nhu cầu và các ràng buộc phù hợp.

Sau uncordon, quan sát workload mới, node resource, event và lỗi runtime. Nếu phát hiện vấn đề, cordon lại và tiếp tục điều tra.

## 9. Khi nào không nên drain ngay?

Một số tình huống cần dừng và đánh giá thêm:

- **PDB không cho phép disruption:** `disruptionsAllowed` bằng 0 hoặc PDB không có healthy Pod.
- **Ứng dụng chỉ có một replica:** drain có thể làm dịch vụ ngừng trong thời gian Pod được tạo lại.
- **Database cần quorum:** mất thêm một voter có thể làm mất khả năng commit.
- **Local PV:** Pod thay thế có thể không thể chạy ở node khác vì volume gắn với node.
- **Node không Ready/unreachable:** không thể xem việc xóa Pod object là bằng chứng process cũ đã dừng.
- **Pod unmanaged:** không có controller tạo lại sau eviction.
- **DaemonSet hoặc static Pod thiết yếu:** cần quy trình riêng cho node agent/control plane.
- **Cluster thiếu capacity:** workload thay thế sẽ Pending hoặc gây pressure cho các node còn lại.

Đặc biệt với node unreachable, control plane có thể không xác nhận được process cũ đã dừng. Nếu workload có ghi dữ liệu, cần cơ chế fencing của storage/database và quy trình xử lý node mất kết nối. Không force-delete Pod stateful rồi khởi động writer mới khi chưa xác minh quyền ghi cũ đã được thu hồi.

## 10. Nhiều node cần bảo trì: thực hiện tuần tự

Khi phải bảo trì nhiều node, không cordon/drain tất cả cùng lúc nếu ứng dụng không có đủ replica hoặc cluster không còn capacity.

Một chiến lược thường dùng:

1. Bảo trì một node trong mỗi failure domain theo giới hạn đã kiểm chứng.
2. Chờ workload thay thế Ready và replication/quorum ổn định.
3. Kiểm tra PDB, capacity và latency sau mỗi node.
4. Chỉ tiếp tục node tiếp theo khi cluster trở về trạng thái an toàn.
5. Dừng rollout bảo trì nếu lỗi tăng, Pod Pending hoặc quorum/replication suy giảm.

PDB có thể bảo vệ số Pod khả dụng nhưng không tự đảm bảo phân bố zone. Topology spread và anti-affinity giúp bố trí replica, nhưng phải kiểm tra thực tế trước khi bắt đầu.

Với cluster autoscaler hoặc managed node pool, cần biết automation có thể tự thay node, scale down hoặc tạo node mới trong thời gian bảo trì hay không. Tránh để hai hệ thống điều khiển cùng thực hiện thay đổi placement mà không có phối hợp.

## 11. Phân biệt cordon với thao tác shutdown node

Cordon chỉ cập nhật trạng thái scheduling của Kubernetes API. Nó không:

- Tắt máy hoặc reboot node.
- Dừng kubelet/container runtime.
- Cắt traffic đang kết nối.
- Di chuyển Pod hiện hữu.
- Kiểm tra dữ liệu đã được backup.
- Fencing node bị mất kết nối khỏi storage.

Drain là thao tác eviction workload có kiểm soát; shutdown/reboot là hành động ở tầng hệ điều hành hoặc hạ tầng. Cần hoàn tất và xác minh drain trước khi thực hiện shutdown nếu workload có thể được di chuyển bình thường.

Nếu node đã tắt đột ngột, cordon có thể vẫn hữu ích để ngăn scheduler đưa Pod mới vào node khi nó quay lại, nhưng không giải quyết việc process cũ hoặc volume ownership trong lúc node bị cô lập.

## 12. Tình huống thực hành: bảo trì worker đang chạy API và worker queue

Node `worker-03` đang chạy hai Pod API thuộc Deployment ba replica và một Pod consumer thuộc Deployment hai replica. Cả hai workload có PDB; API yêu cầu tối thiểu hai Pod healthy, consumer yêu cầu tối thiểu một Pod healthy.

Trước bảo trì:

- Xác nhận API có ba Pod Ready và consumer có hai Pod Ready.
- Kiểm tra PDB `disruptionsAllowed` và xác nhận có thể evict từng Pod trên node.
- Kiểm tra node khác có đủ requests capacity.
- Xác nhận consumer có thể xử lý message redelivery và side effect idempotent.
- Kiểm tra không có local PV hoặc dữ liệu cần giữ trên node.

Thực hiện:

1. Chạy `kubectl cordon worker-03`.
2. Xác nhận node `SchedulingDisabled`.
3. Chạy `kubectl drain worker-03 --ignore-daemonsets --timeout=15m`.
4. Theo dõi Pod thay thế trên node khác và xác nhận chúng Ready.
5. Nếu consumer bị PDB chặn, chờ replica khác Ready hoặc điều chỉnh concurrency theo runbook; không bypass PDB tùy tiện.
6. Xác nhận chỉ còn DaemonSet/mirror Pod cần thiết trên node.
7. Bảo trì và reboot node.
8. Chờ Node Ready và các DaemonSet agent hoạt động lại.
9. Chạy `kubectl uncordon worker-03`.
10. Theo dõi API error rate, queue lag và Pod placement sau khi node trở lại.

Kết quả mong đợi: node được bảo trì trong khi các replica ứng dụng tiếp tục phục vụ trên node khác. Nếu capacity không đủ hoặc PDB không cho phép, phải thay đổi kế hoạch trước khi tiếp tục.

## 13. Checklist vận hành

Trước khi cordon:

- Đã xác nhận đúng node và mục đích bảo trì.
- Đã kiểm tra Node Ready, resource pressure và node pool.
- Đã liệt kê Pod, owner/controller, DaemonSet và static Pod.
- Đã kiểm tra PDB, replica Ready, quorum và topology.
- Đã kiểm tra requests/capacity của node còn lại.
- Đã đánh giá `emptyDir`, local PV, hostPath và volume attach.
- Đã xác định workload unmanaged hoặc Pod gắn trực tiếp `nodeName`.
- Đã thông báo owner và xác định điều kiện dừng.

Trước khi shutdown:

- Node đã được cordon.
- Drain hoàn tất theo kế hoạch.
- Pod thay thế đã được tạo và healthy.
- Không còn workload cần di chuyển.
- Storage và dữ liệu đã được xử lý.
- PDB và quorum vẫn ở trạng thái an toàn.

Sau bảo trì:

- Node `Ready`, kubelet và runtime hoạt động.
- CNI/CSI/DaemonSet agent healthy.
- Không có pressure condition hoặc lỗi hệ thống.
- Uncordon đúng thời điểm.
- Workload, service traffic và queue processing hoạt động bình thường.
- Metrics/event không báo lỗi mới.

## 14. Tự kiểm tra

1. `kubectl cordon` thay đổi trường nào của Node?
2. Vì sao Pod đang chạy không bị dừng khi node được cordon?
3. Cordon khác drain như thế nào?
4. Vì sao DaemonSet Pod có thể vẫn xuất hiện trên node đã cordon?
5. Pod khai báo `spec.nodeName` ảnh hưởng thế nào tới cordon?
6. Taint `NoSchedule` khác `NoExecute` như thế nào?
7. Vì sao drain mặc định dùng Eviction API và liên quan gì tới PDB?
8. `disruptionsAllowed = 0` cho biết điều gì?
9. Khi nào cần `--delete-emptydir-data` và dữ liệu nào sẽ mất?
10. `--force` khác `--disable-eviction` như thế nào?
11. Vì sao local PV hoặc node affinity có thể làm Pod thay thế Pending?
12. Vì sao không nên drain nhiều node cùng lúc?
13. Uncordon có tự đưa Pod từ node khác quay lại node vừa bảo trì không?
14. Khi node unreachable, vì sao force-delete Pod stateful có thể nguy hiểm?
15. Những điều kiện nào cần xác minh trước khi reboot node?

**Gợi ý trả lời:**

1. `kubectl cordon` đặt `spec.unschedulable: true`.
2. Cordon chỉ ngăn scheduler đặt Pod mới theo scheduling thông thường; nó không evict hoặc dừng Pod hiện có.
3. Cordon đánh dấu node không nhận Pod mới; drain cordon và evict workload phù hợp ra khỏi node.
4. DaemonSet cần triển khai agent trên từng node và Pod của nó có toleration cho node unschedulable.
5. `nodeName` bind Pod trực tiếp vào node, bỏ qua quyết định chọn node của scheduler thông thường.
6. `NoSchedule` chặn Pod mới không toleration; `NoExecute` còn có thể evict Pod hiện hữu không toleration.
7. Eviction API kiểm tra PDB trước khi cho voluntary disruption; nhờ vậy drain có thể chờ khi ngân sách gián đoạn chưa cho phép.
8. Hiện không có disruption bổ sung được PDB cho phép tại thời điểm đó; cần chờ replica healthy hoặc xử lý kế hoạch/capacity.
9. Khi Pod dùng emptyDir và cần cho phép drain xóa Pod đó. Dữ liệu trong emptyDir sẽ mất.
10. `--force` cho phép xử lý Pod không có controller quản lý; `--disable-eviction` bỏ qua Eviction API/PDB bằng cách dùng delete.
11. Local PV hoặc affinity có thể chỉ cho phép Pod chạy trên node/zone cụ thể; node khác không đáp ứng nên scheduler để Pod Pending.
12. Vì có thể đồng thời mất quá nhiều replica, vượt PDB hoặc làm cluster thiếu capacity.
13. Không. Uncordon chỉ cho phép scheduling mới; Pod hiện hữu ở node khác vẫn ở đó cho tới khi có quyết định scheduling khác.
14. Process cũ có thể vẫn chạy và giữ quyền ghi dù node mất liên lạc; xóa object rồi tạo writer mới có thể gây split-brain hoặc hỏng dữ liệu.
15. Cordon/drain đã hoàn tất, workload thay thế healthy, PDB/quorum an toàn, storage đã được xử lý và node không còn workload cần di chuyển.
