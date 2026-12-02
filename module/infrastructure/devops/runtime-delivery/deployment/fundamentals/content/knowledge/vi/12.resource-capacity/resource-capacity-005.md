# Lập lịch tài nguyên và nguyên nhân bản sao mới chưa được chạy

Khi triển khai hoặc tăng số replica, việc tạo một Pod hay instance trong cấu hình chưa có nghĩa nó sẽ chạy ngay. Nền tảng phải tìm được node phù hợp, bảo đảm tài nguyên và các ràng buộc được đáp ứng, sau đó mới khởi tạo container. Nếu cluster thiếu CPU, memory, GPU hoặc storage; node bị giới hạn bởi affinity, taint hay topology; hoặc volume chưa thể gắn, bản sao mới có thể ở trạng thái chờ.

Trong Kubernetes, **scheduler** chọn node cho Pod chưa được gán node. Scheduler đánh giá yêu cầu tài nguyên và các điều kiện placement, lọc những node không phù hợp rồi xếp hạng các node còn lại. Sau khi Pod được gán node, kubelet trên node mới tiếp tục kéo image, mount volume, thiết lập network và khởi chạy container. Vì vậy, cần phân biệt lỗi **không thể lập lịch** với lỗi **đã được lập lịch nhưng không thể khởi động**.

## 1. Vòng đời từ Pod mới tới container đang chạy

Một Pod mới thường đi qua các bước chính:

1. **Tạo Pod:** API server xác thực request và các admission policy; Pod được lưu trong cluster nếu được chấp nhận.
2. **Lập lịch:** scheduler tìm node đáp ứng resource requests, selector, affinity, taints/tolerations, storage và các ràng buộc khác.
3. **Gán node:** Pod được bind vào một node; trường `spec.nodeName` được thiết lập.
4. **Chuẩn bị trên node:** kubelet xử lý Pod, container runtime pull image, volume được mount và network được cấu hình.
5. **Khởi chạy container:** init container chạy trước (nếu có), sau đó container ứng dụng được tạo và bắt đầu.
6. **Kiểm tra sức khỏe:** startup/readiness/liveness probe điều khiển trạng thái khởi động, nhận traffic và restart theo cấu hình.

```mermaid
flowchart TD
    A[Tao Pod] --> B[Admission va validation]
    B --> C[Scheduler loc node phu hop]
    C --> D{Tim duoc node?}
    D -->|Khong| E[Pod Pending / FailedScheduling]
    D -->|Co| F[Gan Pod vao node]
    F --> G[Kubelet, image, volume va network]
    G --> H[Khoi chay container]
    H --> I[Startup va readiness checks]
    I --> J[Pod san sang phuc vu]
```

`Pending` là trạng thái rộng: Pod có thể đang chờ scheduler hoặc đang chờ các bước chuẩn bị sau khi đã được gán node. Xem `PodScheduled` condition, `nodeName` và Events để biết Pod đang dừng ở giai đoạn nào.

## 2. Requests, limits và tài nguyên node

Kubernetes phân biệt **resource request** và **resource limit**:

- **Request** là lượng tài nguyên mà workload yêu cầu để được lập lịch. Scheduler dùng request để tính xem node còn đủ phần tài nguyên có thể phân bổ hay không.
- **Limit** là mức tối đa mà container được phép sử dụng đối với tài nguyên có hỗ trợ giới hạn. Limit không đồng nghĩa với phần tài nguyên được scheduler dành riêng.

Với CPU, request được dùng để tính placement; CPU limit có thể khiến container bị throttling khi sử dụng tới giới hạn. Với memory, container vượt memory limit có thể bị OOM-killed. Nếu memory request thấp hơn đáng kể so với mức sử dụng thực tế, scheduler có thể xếp quá nhiều workload lên một node, làm tăng nguy cơ node pressure và eviction.

Ví dụ cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:2.1.0
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
```

Trong ví dụ, mỗi Pod yêu cầu 0,5 CPU và 512 MiB memory để lập lịch. Ba replica yêu cầu tổng cộng 1,5 CPU và 1,5 GiB memory, chưa tính Pod overhead, init container hoặc workload khác trên cluster. Limit của mỗi container không phải lượng tài nguyên scheduler tự động dành trước.

Node có `capacity` và `allocatable`. `capacity` là tổng tài nguyên node báo cáo; `allocatable` là phần có thể phân bổ cho Pod sau khi dành chỗ cho hệ thống và các thành phần quản lý node. Scheduler xét request đã được phân bổ so với allocatable, cùng các ràng buộc khác. Vì vậy, nhìn CPU hoặc memory đang dùng thấp trong một dashboard không đủ để kết luận node còn khả năng nhận Pod mới.

## 3. Scheduler lọc và xếp hạng node như thế nào?

Quá trình lập lịch có thể hiểu qua hai bước:

**Filtering** loại node không đáp ứng điều kiện bắt buộc. Ví dụ, node thiếu CPU request, không có GPU cần thiết, không khớp `nodeSelector`, không có toleration cho taint, không đáp ứng ràng buộc volume hoặc đã đạt giới hạn số Pod.

**Scoring** xếp hạng các node còn lại theo các tiêu chí và plugin được cấu hình. Scheduler có thể cân nhắc mức phân bổ tài nguyên, topology, affinity hoặc chính sách cân bằng. Node có điểm cao nhất được chọn trong số các node khả thi.

Điều này có nghĩa cluster có tổng cộng 20 CPU còn trống vẫn có thể không lập lịch được Pod yêu cầu 8 CPU nếu không node riêng lẻ nào còn đủ 8 CPU allocatable chưa được request. Tài nguyên bị phân mảnh giữa nhiều node cũng có thể khiến tổng capacity có vẻ còn nhiều nhưng không có placement phù hợp.

## 4. Các ràng buộc placement thường khiến Pod không có node phù hợp

Ngoài tài nguyên, Pod còn có thể yêu cầu node đáp ứng các điều kiện placement:

- **Node selector:** chỉ cho phép Pod chạy trên node có label cụ thể, chẳng hạn `kubernetes.io/arch: arm64`.
- **Node affinity:** biểu diễn điều kiện bắt buộc hoặc ưu tiên về label node. `requiredDuringSchedulingIgnoredDuringExecution` là điều kiện bắt buộc khi lập lịch; `preferred...` chỉ là ưu tiên.
- **Taints và tolerations:** taint ngăn Pod không có toleration phù hợp được đặt lên node. Toleration cho phép Pod chấp nhận taint, nhưng không tự bảo đảm Pod sẽ được chọn vào node đó.
- **Pod affinity/anti-affinity:** yêu cầu Pod ở gần hoặc tránh các Pod khác theo label và topology.
- **Topology spread constraints:** giới hạn mức chênh lệch phân bố Pod giữa zone, region hoặc node theo topology key.
- **Host port:** hai Pod không thể cùng bind một host port trên cùng node theo cách xung đột.
- **Node condition và trạng thái schedulable:** node `NotReady`, cordoned hoặc có taint không phù hợp có thể bị loại khỏi placement.
- **Giới hạn Pod trên node:** node có thể hết số Pod tối đa dù CPU và memory còn trống.

Ví dụ, một Pod yêu cầu `zone: zone-a` nhưng node duy nhất ở zone đó đã hết memory request capacity. Các node ở zone-b còn nhiều tài nguyên cũng không phù hợp vì vi phạm điều kiện bắt buộc. Xóa affinity có thể làm Pod chạy được nhưng cũng có thể phá vỡ yêu cầu về độ trễ, residency hoặc khả năng chịu lỗi; cần xác nhận mục đích của ràng buộc trước khi nới lỏng.

## 5. Storage và volume binding có thể chặn lập lịch

Pod sử dụng PersistentVolumeClaim (PVC) có thể cần volume phù hợp trước khi scheduler chọn node. Các yếu tố ảnh hưởng gồm:

- PVC chưa được bind với PersistentVolume.
- StorageClass yêu cầu provisioner nhưng provisioner không hoạt động hoặc không thể tạo volume.
- Volume chỉ có thể gắn ở một zone hoặc node group cụ thể.
- Node đã có volume attach limit hoặc volume không hỗ trợ kiểu truy cập được yêu cầu.
- Một volume đang được gắn theo chế độ không cho phép mount đồng thời ở nhiều node.
- Dung lượng, topology hoặc quyền truy cập storage không đáp ứng yêu cầu.

Với volume có topology, scheduler và storage controller cần phối hợp để đặt Pod tại node có thể truy cập volume. Nếu Pod không thể chạy do PVC, chỉ tăng CPU hoặc memory của cluster không giải quyết được nguyên nhân.

Trước khi thay đổi storage, hãy kiểm tra trạng thái PVC/PV, StorageClass, event của Pod và node/zone nơi volume có thể được gắn. Không xóa PVC hoặc PV để thử khắc phục nếu chưa xác định chính sách reclaim và khả năng mất dữ liệu.

## 6. Tài nguyên đặc biệt: GPU, ephemeral storage và Pod overhead

Không phải workload nào cũng chỉ yêu cầu CPU và memory. Một số Pod cần tài nguyên hoặc điều kiện chuyên biệt:

- **GPU/accelerator:** Pod phải yêu cầu extended resource phù hợp và node phải có thiết bị, driver và device plugin được cấu hình. Node có GPU nhưng resource chưa được quảng bá cho Kubernetes vẫn không đáp ứng request.
- **Ephemeral storage:** container image, writable layer, log và `emptyDir` có thể tiêu thụ dung lượng đĩa cục bộ. Request/limit cho ephemeral storage giúp scheduler và kubelet quản lý một phần nhu cầu này.
- **HugePages:** workload yêu cầu lượng bộ nhớ trang lớn phải khớp loại và dung lượng HugePages mà node quảng bá.
- **Pod overhead:** runtime class hoặc cấu hình sandbox có thể cộng overhead vào nhu cầu tài nguyên của Pod.
- **Init containers:** init container có thể có request khác container ứng dụng; scheduler phải tính nhu cầu tối đa theo từng tài nguyên giữa giai đoạn init và giai đoạn chạy thường, cộng overhead nếu có. Vì vậy, Pod có thể không fit dù tổng request của các container ứng dụng trông có vẻ nhỏ.

Ví dụ, một Pod xử lý ML yêu cầu `nvidia.com/gpu: 1`. Nếu node pool không có GPU hoặc device plugin không quảng bá resource, Pod sẽ không được xếp lên node chỉ vì CPU và memory còn đủ.

## 7. Priority, preemption và khả năng lấy chỗ cho Pod quan trọng

Pod có thể khai báo `PriorityClass` để thể hiện mức độ ưu tiên tương đối. Khi không có node phù hợp do thiếu tài nguyên, scheduler có thể cân nhắc **preemption**: kết thúc một số Pod có ưu tiên thấp hơn để tạo chỗ cho Pod có ưu tiên cao hơn, nếu việc đó tạo ra một node khả thi.

Preemption không phải cách tăng capacity miễn phí:

- Pod bị preempt có thể cần được tạo lại và gây gián đoạn workload khác.
- Preemption không giải quyết được node selector, taint, topology hoặc storage constraint không thể đáp ứng.
- Pod ưu tiên cao vẫn có thể Pending nếu không có node nào phù hợp sau khi xét preemption.
- PDB có thể được scheduler cân nhắc khi chọn victim, nhưng không phải bảo đảm tuyệt đối rằng không Pod nào bị gián đoạn trong mọi trường hợp.

Chỉ dùng priority cho workload thực sự cần ưu tiên. Nếu đặt mọi Pod cùng mức cao, cơ chế này không còn giúp phân biệt nhu cầu và có thể làm các workload nền bị preempt liên tục.

## 8. Phân biệt Pod chưa được lập lịch với container không khởi động

Pod phase `Pending` không nói đủ nguyên nhân. Hãy xem Pod đã được gán node chưa:

| Dấu hiệu | Giai đoạn có thể đang gặp vấn đề | Hướng điều tra |
|---|---|---|
| `PodScheduled=False`, reason `Unschedulable` | Scheduler không tìm được node phù hợp | Xem `FailedScheduling` event, request và placement constraints |
| `nodeName` đã có, `ContainerCreating` | Pod đã được lập lịch nhưng đang chuẩn bị | Kiểm tra image pull, volume mount, CNI/network và kubelet events |
| `ImagePullBackOff` hoặc `ErrImagePull` | Không tải được image | Kiểm tra image name/tag/digest, registry, network và imagePullSecret |
| `CreateContainerConfigError` | Cấu hình container không hợp lệ hoặc thiếu tham chiếu | Kiểm tra ConfigMap, Secret, command, volume và biến cấu hình |
| Init container chưa hoàn tất | Điều kiện khởi tạo chưa đạt | Xem log và trạng thái init container |
| `CrashLoopBackOff` | Container đã chạy nhưng liên tục thoát và được restart | Xem log trước đó, exit code, probe, cấu hình và resource limit |
| `OOMKilled` | Container vượt giới hạn memory hoặc node chịu áp lực bộ nhớ | Đối chiếu memory usage, limit, request và log ứng dụng |

Nếu Pod đã có node nhưng image pull thất bại, thêm node không nhất thiết giải quyết được vấn đề. Nếu Pod chưa có node do `Insufficient cpu`, sửa imagePullSecret cũng không làm scheduler tìm được chỗ.

## 9. Đọc Events và trạng thái để tìm nguyên nhân

Khi một replica mới không chạy, hãy bắt đầu từ đúng Pod và xem sự kiện gần nhất. Một số lệnh đọc trạng thái thường dùng:

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
kubectl describe nodes
kubectl get pvc -n <namespace>
kubectl get resourcequota -n <namespace>
```

`kubectl describe pod` thường hiển thị `Events` ở cuối, ví dụ `FailedScheduling` với lý do `Insufficient cpu`, `Insufficient memory`, node selector không khớp hoặc taint không được tolerate. Với Pod đã được gán node, event có thể chỉ ra lỗi mount volume, pull image hoặc tạo sandbox.

Để xem yêu cầu và giới hạn tài nguyên của workload, kiểm tra manifest Deployment/StatefulSet/Job và cấu hình container. `kubectl top nodes` hoặc `kubectl top pods` cung cấp mức sử dụng hiện tại khi Metrics Server có sẵn; các số liệu này hữu ích cho capacity planning nhưng không thay thế việc xem requests đã được scheduler phân bổ.

## 10. ResourceQuota và LimitRange ở cấp namespace

Namespace có thể đặt `ResourceQuota` để giới hạn tổng request, limit, số Pod, PVC hoặc tài nguyên khác. Khi vượt quota, API server thường từ chối tạo hoặc cập nhật đối tượng liên quan. Trường hợp này khác với Pod đã tồn tại nhưng scheduler không tìm được node.

`LimitRange` có thể áp dụng default request/limit, giới hạn tối thiểu/tối đa hoặc tỷ lệ giữa request và limit cho container/Pod. Cấu hình không hợp lệ có thể bị từ chối khi admission; default không phù hợp cũng có thể làm request hiệu lực cao hơn dự kiến và khó lập lịch.

Khi replica không xuất hiện, hãy kiểm tra cả trạng thái Deployment và event tạo Pod. Nếu Deployment báo `FailedCreate` hoặc event có `exceeded quota`, xử lý quota hoặc LimitRange với owner namespace. Tăng node capacity không sửa được một request đã bị admission từ chối.

## 11. Autoscaling không đồng nghĩa với capacity có ngay lập tức

Khi Pod Pending do thiếu tài nguyên, cluster autoscaler có thể yêu cầu thêm node nếu node group được cấu hình và Pod có thể phù hợp với loại node mới. Tuy nhiên, việc mở rộng có độ trễ: cloud provider cấp VM, node khởi động, bootstrap, đăng ký vào cluster, tải image và hoàn tất volume/network setup.

Autoscaler cũng không thể luôn giải quyết mọi Pod Pending:

- Không có node group nào cung cấp loại tài nguyên cần thiết, chẳng hạn GPU hoặc architecture phù hợp.
- Pod có selector/affinity yêu cầu một label hoặc zone không có trong node group.
- Taint/toleration hoặc topology constraints khiến node mới vẫn không phù hợp.
- Giới hạn tối đa của node group hoặc quota cloud đã đạt.
- Pod không thể lập lịch do PVC, host port hoặc ràng buộc khác không được xử lý bằng cách thêm node.
- Request quá lớn so với loại node lớn nhất có thể cấp.

HPA tăng replica dựa trên metric của workload, còn cluster autoscaler điều chỉnh số node để đáp ứng Pod chưa lập lịch trong phạm vi cấu hình. Nếu HPA tăng replica trong khi node pool không thể mở rộng đủ nhanh, số Pod Pending có thể tăng tạm thời. Cần theo dõi cả hai lớp và đặt ngưỡng scale phù hợp với thời gian khởi tạo workload.

## 12. Ví dụ: replica mới Pending vì thiếu CPU

Giả sử `orders-api` đang chạy 4 replica. Mỗi Pod request `750m` CPU và 512 MiB memory. HPA tăng desired replicas lên 8 khi lưu lượng tăng, nhưng các node hiện tại không còn đủ CPU request capacity để nhận thêm 4 Pod.

Events của Pod mới cho biết `0/5 nodes are available: 3 Insufficient cpu, 2 node(s) didn't match Pod's node affinity`. Có hai vấn đề khác nhau:

- Ba node không còn đủ CPU request capacity.
- Hai node còn lại bị loại vì affinity không khớp.

Nhóm vận hành nên kiểm tra request của workload, allocatable và requests đã phân bổ trên từng node, đồng thời xác nhận affinity có thực sự cần thiết. Nếu affinity phản ánh yêu cầu vùng hoặc loại phần cứng, không nên xóa chỉ để Pod chạy. Nếu node group phù hợp có thể scale, kiểm tra autoscaler và quota cloud. Sau khi node mới sẵn sàng, theo dõi Pod được gán node, container khởi chạy và readiness đạt.

Ví dụ này cũng cho thấy tổng CPU còn trống của cluster không đủ để kết luận Pod có thể lập lịch. Mỗi node phải thỏa điều kiện tài nguyên và placement riêng.

## 13. Cách xử lý theo nguyên nhân

| Nguyên nhân | Hành động phù hợp |
|---|---|
| `Insufficient cpu` hoặc `Insufficient memory` | Xác minh request, giảm lãng phí, tối ưu workload hoặc tăng node capacity phù hợp |
| Request quá cao so với mức dùng thực tế | Đo tải đại diện và điều chỉnh request; không giảm dưới mức cần thiết để né scheduler |
| Node selector/affinity quá chặt | Xác nhận yêu cầu placement; sửa label hoặc nới điều kiện nếu kiến trúc cho phép |
| Taint không có toleration | Xác minh workload có được phép chạy trên node đó; chỉ thêm toleration khi phù hợp |
| Topology spread/anti-affinity không thỏa | Kiểm tra số node/zone và cách phân bố; điều chỉnh constraint có chủ đích |
| PVC chưa bind hoặc volume không attach được | Kiểm tra StorageClass, PV/PVC, provisioner, topology và attach limit |
| GPU/extended resource không khả dụng | Kiểm tra node pool, device plugin, driver và resource name/quantity |
| ResourceQuota vượt ngưỡng | Điều chỉnh quota hoặc request với namespace owner; kiểm tra LimitRange defaults |
| ImagePullBackOff | Sửa image reference, quyền registry, imagePullSecret hoặc đường mạng |
| ContainerCreating do volume/CNI | Kiểm tra kubelet events, CSI, CNI và node condition |
| CrashLoopBackOff/OOMKilled | Điều tra log, exit code, probe và memory limit; sửa nguyên nhân runtime |
| Autoscaler không thêm node | Kiểm tra node group, max size, quota cloud, node template và điều kiện scale-up |

Không nên giải quyết mọi tình huống bằng cách tăng replica hoặc tăng node. Trước hết cần biết Pod bị chặn ở admission, scheduling, node preparation hay runtime; sau đó mới chọn thay đổi đúng lớp.

## 14. Checklist capacity và scheduling trước rollout

Trước khi tăng replica hoặc phát hành workload mới, hãy xác nhận:

- [ ] Đã xác định CPU/memory requests và limits dựa trên số đo hoặc benchmark đại diện.
- [ ] Đã tính tổng request của replica mới, init container và Pod overhead.
- [ ] Node allocatable còn đủ tài nguyên trên ít nhất một node phù hợp, không chỉ nhìn tổng capacity cluster.
- [ ] Đã kiểm tra node selector, affinity/anti-affinity, taint/toleration và topology spread.
- [ ] Đã kiểm tra giới hạn Pod, host port, GPU và extended resources nếu có.
- [ ] PVC, StorageClass và volume topology đáp ứng yêu cầu placement.
- [ ] ResourceQuota và LimitRange cho phép workload được tạo với request dự kiến.
- [ ] Node pool/autoscaler có loại node phù hợp và còn quota để mở rộng.
- [ ] Image, registry credential, ConfigMap và Secret sẵn sàng cho bước khởi chạy.
- [ ] Có theo dõi PodScheduled, FailedScheduling, container state và readiness sau rollout.
- [ ] Đã tính thời gian scale-up, node bootstrap, image pull và warm-up vào kế hoạch phát hành.
- [ ] Có capacity headroom để rollout không làm các replica hiện tại quá tải.

## 15. Những sai lầm thường gặp

- **Nhìn CPU usage thấp rồi kết luận node còn chỗ:** scheduler xét request đã phân bổ so với allocatable, không chỉ mức dùng tức thời.
- **Cộng tài nguyên trống toàn cluster:** Pod cần một node cụ thể đáp ứng tất cả điều kiện, không thể ghép phần CPU nhỏ từ nhiều node.
- **Coi request và limit là một:** request ảnh hưởng placement; limit kiểm soát mức sử dụng runtime theo loại tài nguyên.
- **Giảm request quá thấp để Pod được lập lịch:** có thể tạo overcommit, throttling, OOM và eviction sau khi chạy.
- **Xóa affinity hoặc toleration một cách tùy tiện:** có thể đặt workload sai zone, sai phần cứng hoặc node có vai trò đặc biệt.
- **Tăng node để sửa lỗi image pull hoặc PVC:** mở rộng capacity không giải quyết lỗi ở bước khởi chạy hoặc storage.
- **Nhầm ResourceQuota với scheduler:** quota có thể chặn tạo Pod trước khi Pod được lập lịch.
- **Cho rằng autoscaler phản hồi tức thời:** node cần thời gian cấp phát, bootstrap và tham gia cluster.
- **Không xem Events:** bỏ qua thông báo nguyên nhân trực tiếp như `FailedScheduling`, `FailedMount` hoặc `ImagePullBackOff`.
- **Chỉ nhìn trạng thái Deployment:** desired replicas có thể lớn hơn số Pod tạo được hoặc số Pod sẵn sàng.

Khi replica mới chưa chạy, hãy lần theo vòng đời từ admission, scheduling, node preparation đến container runtime. Đối chiếu resource requests với allocatable của từng node và kiểm tra mọi ràng buộc placement, storage, quota cùng trạng thái node. Chẩn đoán đúng giai đoạn giúp khôi phục capacity mà không nới lỏng các yêu cầu vận hành quan trọng hoặc tạo ra rủi ro mới sau khi Pod đã chạy.
