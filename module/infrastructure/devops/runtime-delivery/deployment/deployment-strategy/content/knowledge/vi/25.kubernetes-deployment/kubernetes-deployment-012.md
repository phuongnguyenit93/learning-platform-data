# Phối hợp HPA, scheduler và dung lượng cụm trong quá trình rollout

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, rollout an toàn trên Kubernetes phụ thuộc đồng thời vào số Pod cần chạy, khả năng đặt Pod lên node và dung lượng thực tế của cluster. Horizontal Pod Autoscaler (HPA) có thể tăng hoặc giảm số replica theo tải; Deployment controller tạo Pod surge và thay Pod cũ theo rollout strategy; scheduler quyết định Pod mới có node phù hợp hay không; Cluster Autoscaler hoặc cơ chế cấp node tương đương có thể bổ sung capacity khi cluster thiếu tài nguyên.

Nếu chỉ cấu hình HPA và Rolling Update riêng rẽ mà không tính tổng tài nguyên, HPA có thể tạo thêm Pod trong khi rollout cũng cần Pod surge. Các Pod mới chuyển sang Pending vì không đủ CPU, memory, quota hoặc topology phù hợp. Ngược lại, nếu giảm replica quá nhanh trong lúc rollout, service có thể mất capacity hoặc bị dồn tải vào một số Pod còn lại. Vì vậy cần lập capacity budget cho tải đỉnh và rollout, hiểu rõ vai trò từng controller, phối hợp ngưỡng scale và rollout batch, rồi theo dõi trạng thái scheduling/availability trong suốt quá trình phát hành.

Bài học này giúp người học tính dung lượng cần thiết khi HPA scale đồng thời với rollout, hiểu scheduler dựa trên resource requests và các ràng buộc node, sử dụng Cluster Autoscaler đúng kỳ vọng, thiết kế HPA behavior và Deployment strategy, xử lý Pod Pending/Unschedulable, tránh scale-down gây thiếu capacity và áp dụng vào Recreate, Rolling Update, Blue-Green hoặc Canary.

## 1. Bốn thành phần và trách nhiệm của chúng

| Thành phần | Trách nhiệm | Không tự giải quyết được |
|---|---|---|
| HPA | Điều chỉnh số replica mong muốn của workload dựa trên CPU, memory, custom hoặc external metrics | Không tạo node, không bảo đảm Pod schedule được, không điều khiển trực tiếp traffic weight |
| Deployment controller | Tạo/quản lý ReplicaSet và thay Pod theo Recreate hoặc RollingUpdate; áp dụng `maxSurge` và `maxUnavailable` | Không tự bổ sung CPU/memory cho cluster, không đánh giá chất lượng nghiệp vụ |
| kube-scheduler | Chọn node phù hợp cho Pod chưa được gán node dựa trên requests và constraints | Không tự sửa resource request, affinity, quota hoặc cấu hình Pod không thể thỏa mãn |
| Cluster Autoscaler / node provisioner | Thêm node khi có Pod unschedulable phù hợp với node group/provisioning policy; có thể scale down node nhàn rỗi | Không giải quyết mọi constraint không thể thỏa mãn, không cấp capacity tức thì và không thay HPA |

Các thành phần hoạt động độc lập nhưng tác động lên cùng một workload. HPA thay đổi số replica mong muốn; Deployment biến số replica đó thành Pod; scheduler tìm chỗ đặt Pod; node autoscaler phản ứng khi Pod không thể schedule vì thiếu capacity có thể mở rộng.

```mermaid
flowchart TD
    A[Metrics: CPU / memory / custom] --> B[HPA tính desired replicas]
    B --> C[Deployment controller]
    C --> D[ReplicaSet tạo hoặc xóa Pod]
    D --> E{kube-scheduler tìm node?}
    E -->|Có node phù hợp| F[Pod được bind và khởi động]
    E -->|Không có node phù hợp| G[Pod Pending / Unschedulable]
    G --> H[Cluster Autoscaler / node provisioner]
    H --> I[Node mới được cấp và Ready]
    I --> E
    F --> J[Startup / Readiness / Available]
    J --> K[Deployment tiếp tục rollout]
```

## 2. HPA thay đổi replica như thế nào?

HPA theo dõi metric và cập nhật số replica mong muốn của target thông qua scale subresource. Với một metric dạng utilization, công thức trực quan thường dùng là:

\[
desiredReplicas=\left\lceil currentReplicas\times\frac{currentMetric}{targetMetric}\right\rceil
\]

Ví dụ Deployment hiện có 4 Pod, CPU utilization trung bình là 90% và target là 60%:

\[
\left\lceil4\times\frac{90}{60}\right\rceil=6
\]

HPA có thể đề xuất 6 replicas, trong giới hạn `minReplicas` và `maxReplicas`, sau khi áp dụng các quy tắc làm mượt và giới hạn tốc độ scale. Đây là mô hình tính toán để hiểu hành vi; kết quả thực tế còn phụ thuộc metric availability, Pod chưa Ready, metric thiếu, tolerance và `behavior`.

### 2.1. HPA và CPU utilization

CPU utilization của HPA được tính tương quan với CPU request của container, không phải phần trăm CPU limit hoặc tổng CPU của node. Nếu container request 500m CPU và sử dụng trung bình 300m, utilization là 60%.

Điều này làm cho `resources.requests.cpu` ảnh hưởng đồng thời đến hai hệ thống:

- Scheduler dùng request để quyết định Pod có thể đặt lên node không.
- HPA dùng request làm mẫu số để tính CPU utilization target.

Nếu request quá thấp, Pod có thể bị đặt quá dày trên node và utilization phần trăm tăng nhanh, khiến HPA scale mạnh trong lúc cluster đã thiếu capacity. Nếu request quá cao, scheduler khó tìm node phù hợp và CPU utilization phần trăm có thể thấp hơn thực tế tương đối, làm HPA scale ít hơn mong đợi.

Với resource utilization metric, các container cần có request phù hợp để HPA tính utilization. Nếu thiếu request ở container liên quan, metric có thể không tính được như mong muốn. Hãy khai báo request cho application container và sidecar; nếu cần chỉ theo dõi một container, cân nhắc metric theo container trong API HPA phù hợp với phiên bản cluster.

### 2.2. HPA với nhiều metric

HPA có thể dùng nhiều metric, ví dụ CPU và queue depth. Controller tính replica đề xuất từ từng metric và thường chọn giá trị lớn nhất trong các đề xuất hợp lệ để đáp ứng metric cần nhiều replica nhất.

Ví dụ:

- CPU đề xuất 8 replicas.
- Queue depth đề xuất 12 replicas.
- HPA chọn mục tiêu 12 replicas, sau khi áp dụng min/max và behavior.

Custom/external metrics cần adapter và API tương ứng hoạt động. Nếu metric không truy xuất được, HPA có thể không tính được scale theo metric đó; không nên giả định metric lỗi sẽ được xem như bằng 0.

Nếu HPA dùng nhiều metric và một metric bị lỗi, controller vẫn có thể scale up khi một metric hợp lệ khác yêu cầu tăng replica; nhưng lỗi metric có thể ngăn quyết định scale down vì controller không đủ dữ liệu để chắc chắn giảm capacity an toàn. Nếu tất cả metric cần thiết đều không lấy được, HPA không thể đưa ra quyết định scale đáng tin cậy. Theo dõi condition `ScalingActive` và Events của HPA để phân biệt metric không có dữ liệu với tải thực sự thấp.

### 2.3. HPA không biết toàn bộ release capacity budget

HPA tập trung vào số replica cần thiết theo metric. Deployment controller đồng thời có thể cần thêm Pod surge để thay thế Pod cũ. Vì vậy, `maxReplicas` của HPA không phải tổng số Pod tối đa trong mọi thời điểm của rollout.

Ví dụ HPA muốn 20 replicas và Deployment cho phép `maxSurge: 25%`. Trong rollout, Deployment có thể cần thêm tối đa khoảng 5 Pod surge ngoài số replicas mong muốn. Capacity planning phải xét cả phần surge, không chỉ `maxReplicas: 20`.

## 3. Deployment Rolling Update và HPA cùng hoạt động

Deployment `spec.replicas` thể hiện số replica mong muốn. HPA có thể cập nhật con số này khi tải thay đổi. Deployment controller sau đó phân bổ replica giữa ReplicaSet cũ và mới, đồng thời tuân theo `maxSurge` và `maxUnavailable`.

Trong thời gian rollout:

- HPA scale out có thể làm số replica mục tiêu tăng.
- Deployment có thể tạo Pod mới cho revision mới và giữ Pod cũ trong giới hạn rollout.
- `maxSurge` cho phép tổng Pod vượt số replica mục tiêu trong quá trình thay thế.
- `maxUnavailable` giới hạn số replica không Available theo strategy.
- HPA scale down có thể giảm replica mục tiêu khi metric giảm; Deployment phải điều chỉnh ReplicaSet tương ứng.

Điều này tạo ra các tình huống cần dự phòng:

1. Tải tăng đúng lúc rollout: HPA muốn thêm replica phục vụ tải và Deployment cần surge để thay phiên bản.
2. Pod mới Pending: HPA có thể đã tăng desired replicas nhưng scheduler không tìm được node.
3. Pod mới khởi động chậm: Pod surge chiếm request capacity nhưng chưa Available; rollout chờ readiness.
4. Tải giảm trong rollout: HPA có thể scale down; nếu scale quá nhanh, số Pod khỏe còn lại có thể thấp hơn mức vận hành mong muốn.
5. Metric trộn hai version: HPA có thể nhìn utilization tổng hợp của Pod cũ và mới, trong khi bản mới có mức sử dụng CPU khác đáng kể.

### 3.1. HPA và mixed-version metrics

Deployment selector thường chọn cả Pod thuộc ReplicaSet cũ và mới trong cùng workload. Metric HPA ở cấp Deployment có thể phản ánh cả hai nhóm. Nếu phiên bản mới tốn CPU gấp đôi, metric tổng hợp có thể tăng và HPA scale workload; nếu chỉ một nhóm canary có vấn đề nhưng chiếm tỷ lệ nhỏ, metric trung bình có thể che khuất bất thường.

HPA phục vụ capacity scaling; phân tích rollout cần metric tách theo version, chẳng hạn request count, CPU, latency và error rate theo label `version`. Không dùng HPA metric tổng hợp thay cho release analysis.

### 3.2. HPA và GitOps

Nếu GitOps liên tục reconcile `spec.replicas` cố định trong manifest trong khi HPA cũng quản lý scale, hai controller có thể ghi đè qua lại. Hãy xác định rõ HPA là owner của replica count và cấu hình GitOps bỏ qua hoặc không áp đặt field replicas theo cơ chế của công cụ đang dùng.

Giữ source of truth cho min/max và metric trong manifest HPA; tránh commit số replica runtime mỗi lần HPA thay đổi. Khi review Git diff, phân biệt thay đổi cấu hình autoscaling với observed replica count.

## 4. Scheduler đặt Pod dựa trên requests và ràng buộc

Scheduler không chỉ nhìn tổng CPU/memory đang sử dụng trên node. Khi đánh giá Pod mới, nó kiểm tra node có đủ tài nguyên allocatable cho requests và có thỏa các ràng buộc hay không.

Các yếu tố quan trọng:

- **CPU/memory requests:** tài nguyên được dùng để lập lịch và tính khả năng chứa Pod.
- **Node allocatable:** phần tài nguyên node có thể cấp cho workload sau khi trừ hệ thống/kubelet reservation.
- **ResourceQuota/LimitRange:** giới hạn số Pod hoặc tổng requests/limits trong namespace.
- **Node selector/required node affinity:** Pod chỉ chạy trên nhóm node phù hợp.
- **Taints/tolerations:** node có taint chỉ nhận Pod có toleration phù hợp.
- **Topology spread/anti-affinity:** phân tán Pod theo zone/node hoặc tránh đặt cùng nhóm trên một node.
- **PersistentVolume:** yêu cầu topology, access mode và khả năng attach của storage.
- **Host port/extended resources:** port, GPU hoặc tài nguyên đặc biệt có thể giới hạn node phù hợp.
- **Pod count limit:** node có thể hết số Pod tối đa dù CPU/memory còn.

Sau bước lọc node phù hợp, scheduler xếp hạng các node theo scoring plugins và chọn node tốt nhất theo cấu hình. Nếu không có node nào qua được filter, Pod ở Pending/Unschedulable.

### 4.1. Requests và limits khác nhau

| Thuộc tính | Vai trò chính | Ảnh hưởng đến rollout |
|---|---|---|
| CPU request | Đặt chỗ CPU logic cho scheduler; là mẫu số utilization của HPA CPU | Request quá cao có thể làm Pod Pending; quá thấp có thể overpack node và làm HPA phản ứng khác dự kiến |
| Memory request | Đặt chỗ memory logic cho scheduler; là mẫu số utilization của HPA memory | Request thấp hơn nhu cầu thực làm tăng rủi ro node pressure/OOM; request cao làm giảm số Pod có thể đặt |
| CPU limit | Giới hạn CPU runtime; có thể gây throttling | Limit quá thấp làm startup/readiness chậm và tăng latency dù scheduler vẫn schedule được |
| Memory limit | Giới hạn memory runtime; vượt giới hạn có thể bị OOMKilled | Pod crash/restart làm rollout không ổn định |

Scheduler lập lịch theo requests chứ không bảo đảm runtime không vượt limit. Vì vậy capacity plan cần dùng requests để tính khả năng schedule, đồng thời kiểm tra actual usage và limits để tránh contention/throttling/OOM.

## 5. Tính capacity envelope cho HPA và rollout

Không nên chỉ tính tài nguyên theo replica count bình thường. Hãy dự trù trường hợp HPA scale đến mức tối đa trong lúc Deployment cần surge.

### 5.1. Ước lượng số Pod đỉnh

Với HPA `maxReplicas = H` và `maxSurge = S`:

- Nếu `maxSurge` là số nguyên, surge tối đa là số Pod được cấu hình.
- Nếu `maxSurge` là phần trăm, Kubernetes làm tròn lên theo số replicas mục tiêu.
- Capacity envelope sơ bộ cho một Deployment là:

\[
N_{peak}\approx H+S
\]

Đây là công thức dự trù bảo thủ ở mức workload; cần kiểm tra trạng thái controller và các giới hạn khác. HPA có thể tăng desired replicas giữa rollout, nên dùng `maxReplicas` cho kế hoạch peak thay vì chỉ dùng replica count tại lúc bắt đầu.

### 5.2. Ước lượng CPU và memory request

Nếu mọi Pod có cùng request:

\[
CPU_{peak}=N_{peak}\times CPU_{request\ per\ Pod}
\]

\[
Memory_{peak}=N_{peak}\times Memory_{request\ per\ Pod}
\]

Nếu Pod cũ và mới có request khác nhau, tính riêng theo số Pod từng revision. Khi chưa biết phân bổ chính xác, có thể dùng request lớn hơn cho toàn bộ peak để có biên an toàn.

Ví dụ:

- HPA min 4, max 20 replicas.
- Deployment `maxSurge: 25%`, tức khoảng 5 Pod surge khi mục tiêu là 20.
- Pod mới request 700m CPU và 768Mi memory.
- Capacity envelope xấp xỉ 25 Pod.

Khi đó:

\[
CPU_{peak}=25\times0.7=17.5\ CPU
\]

\[
Memory_{peak}=25\times768Mi=19200Mi\approx18.75Gi
\]

Đây mới là request của workload checkout-api. Cần cộng sidecar nếu chưa nằm trong tổng request Pod, các workload khác, DaemonSet, system reservation và headroom vận hành. Cũng phải kiểm tra phân bố theo node/zone; tổng cluster còn 20 CPU không bảo đảm một Pod request 700m có node phù hợp.

### 5.3. Tính capacity theo từng node và zone

Tổng tài nguyên cluster là điều kiện cần nhưng chưa đủ. Scheduler phải tìm được node thỏa mọi constraint. Ví dụ, zone A còn 4 CPU nhưng Pod yêu cầu PVC chỉ attach ở zone B; cluster vẫn có thể không schedule được Pod.

Hãy kiểm tra:

- Allocatable CPU/memory còn lại trên từng node.
- Requests đã đặt chỗ của Pod hiện tại và DaemonSet.
- Node pool có đúng instance type, zone, GPU hoặc storage topology không.
- Topology spread và anti-affinity có làm giới hạn vị trí không.
- Namespace quota và node pod-count limit.
- Capacity cần thiết khi nhiều service rollout đồng thời.

Không dùng tổng `kubectl top nodes` làm phép tính duy nhất. `kubectl top` phản ánh usage hiện tại, trong khi scheduler chủ yếu quyết định theo requests và constraints.

## 6. Cluster Autoscaler và độ trễ cấp node

Cluster Autoscaler thường phát hiện Pod unschedulable và đánh giá liệu thêm node trong một node group có thể làm Pod schedule được hay không. Nếu có, nó yêu cầu cloud provider tăng node; sau đó node cần được tạo, boot, đăng ký vào cluster và trở thành Ready trước khi Pod được schedule.

Quá trình này có độ trễ:

1. Pod được tạo và scheduler xác định không có node phù hợp.
2. Cluster Autoscaler quan sát Pod unschedulable.
3. Autoscaler chọn node group có thể đáp ứng Pod constraints.
4. Cloud provider cấp VM/node.
5. Node bootstrap, cài agent/CNI và đăng ký vào cluster.
6. Node trở thành Ready; scheduler thử lại Pod.
7. Pod kéo image, chạy init container và khởi động ứng dụng.

Trong khoảng chờ, Pod vẫn Pending và rollout có thể không tiến triển. Vì vậy, không được giả định autoscaler tạo node ngay khi HPA tăng replicas.

### 6.1. Khi autoscaler không thể giúp

Node autoscaler có thể không scale nếu:

- Tất cả node group đã đạt maximum size.
- Cloud quota hoặc capacity provider không cấp được instance.
- Không có node type phù hợp với CPU/memory/GPU hoặc extended resource của Pod.
- Pod bị chặn bởi PVC zone, affinity, taint/toleration hoặc host port không thể thỏa mãn.
- Namespace quota hoặc giới hạn Pod vẫn chặn workload dù node mới có thể được tạo.
- Pod yêu cầu tài nguyên lớn hơn mọi node type có thể cấp.

Đọc Events của Pod và log autoscaler để phân biệt “thiếu node” với “không có node nào thỏa constraint”. Tăng max node count không sửa được affinity hoặc PVC sai.

### 6.2. Scale-down node trong lúc rollout

Autoscaler cũng có thể loại node ít sử dụng. Tuy nhiên, việc drain node bị ảnh hưởng bởi PodDisruptionBudget, local storage, system Pod, workload không thể eviction và các điều kiện khác. Node scale-down có thể bị trì hoãn.

PDB bảo vệ một số voluntary disruption thông qua eviction API; nó không phải công cụ thay thế `maxUnavailable` của Deployment và không tự bảo đảm request đang chạy hoàn tất. Deployment strategy điều khiển thay Pod của chính rollout; PDB thường quan trọng với thao tác eviction như node drain.

## 7. Thiết kế HPA behavior để tránh dao động khi rollout

HPA có `behavior` để điều khiển tốc độ scale up/down và cửa sổ ổn định. Điều này hữu ích khi tải biến động hoặc trong lúc rollout.

- Scale up quá chậm có thể không bổ sung capacity kịp khi tải tăng.
- Scale up quá nhanh có thể tạo nhiều Pod Pending và gây áp lực lên cluster/dependency.
- Scale down quá nhanh trong lúc rollout có thể giảm capacity hoặc làm batch thay thế khó ổn định.
- Scale down có stabilization window giúp tránh phản ứng quá nhanh với một đợt tải giảm ngắn.

Ví dụ HPA dùng CPU utilization 65%, scale up tối đa 4 Pod hoặc 100% số replica mỗi 60 giây (chọn chính sách cho phép nhiều hơn), và scale down chờ 5 phút để làm mượt:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 4
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
```

Đây là ví dụ, không phải profile phù hợp mọi workload. `selectPolicy: Max` cho scale up chọn mức cho phép lớn hơn giữa các policy; scale down `Min` giới hạn giảm theo policy chặt hơn. Cần thử với traffic thực tế và giới hạn capacity của cluster.

### 7.1. Scale-down stabilization và rollout

Khi tải giảm ngay sau peak, HPA có thể đề xuất ít replica hơn. Scale-down stabilization giữ lại đề xuất cao hơn trong một khoảng thời gian để tránh scale xuống quá nhanh. Điều này có thể giúp giữ capacity trong khi rollout vẫn đang thay Pod.

Tuy nhiên, stabilization không thay thế capacity plan. Nếu minReplicas quá thấp, service vẫn có thể thiếu capacity khi traffic tăng đột ngột; nếu maxReplicas quá cao so với cluster, HPA tạo nhiều Pod Pending mà không tăng throughput.

### 7.2. Scale theo queue hoặc request concurrency

Với worker, CPU không phải lúc nào cũng phản ánh backlog. Một consumer có thể chờ I/O, CPU thấp nhưng queue depth tăng. Dùng external/custom metric như queue length, oldest message age hoặc in-flight requests có thể phù hợp hơn.

Khi scale worker theo queue:

- Chọn metric có quan hệ với throughput và thời gian xử lý.
- Đặt maxReplicas theo capacity broker, database và downstream.
- Đặt scale-down stabilization để tránh xóa worker khi backlog dao động.
- Bảo đảm worker có graceful shutdown/drain để không mất message đang xử lý.
- Tính Pod surge khi rollout worker cùng lúc HPA scale out.

## 8. Phối hợp `maxSurge`, `maxUnavailable` và HPA

`maxSurge` và `maxUnavailable` quyết định cách Deployment thay Pod trong Rolling Update. Chúng không phải giới hạn autoscaling tổng thể.

| Cấu hình | Hành vi | Tác động capacity |
|---|---|---|
| `maxSurge: 25%`, `maxUnavailable: 0` | Tạo Pod mới trước khi giảm Pod cũ | Cần thêm headroom; ưu tiên giữ số Pod Available |
| `maxSurge: 0`, `maxUnavailable: 25%` | Phải giảm một phần Pod cũ trước khi tạo Pod mới | Ít cần surge capacity hơn nhưng giảm capacity tạm thời |
| Surge lớn | Thay nhanh hơn nếu cluster đủ tài nguyên | Có thể tạo nhiều Pod Pending hoặc gây pressure |
| Surge nhỏ | Giảm peak resource cần thiết | Rollout chậm hơn, đặc biệt khi startup lâu |
| Unavailable lớn | Cho phép giảm nhiều Pod cũ trước | Tăng nguy cơ thiếu capacity khi HPA chưa scale kịp |

Với HPA, hãy dùng `maxReplicas` để tính peak. Ví dụ HPA có max 20, Deployment surge 25%, cần lập kế hoạch cho khoảng 25 Pod. Nếu `maxUnavailable: 0`, phải có capacity để thêm Pod mới trước khi scale down Pod cũ.

### 8.1. Không tăng surge chỉ để “rollout nhanh”

Surge cao có thể tăng tốc rollout nhưng tạo áp lực đồng thời lên CPU, memory, image registry, database connection và startup dependency. Nếu tất cả Pod mới mở connection pool cùng lúc, database có thể quá tải dù node đủ tài nguyên.

Đánh giá cả:

- Node capacity và pod density.
- Image pull bandwidth/cache.
- Database/broker connection limits.
- Rate limit của external API.
- Startup time và readiness.
- PodDisruptionBudget và topology resilience.

## 9. PodDisruptionBudget, rollout và node drain

PodDisruptionBudget (PDB) quy định mức disruption tối thiểu/tối đa cho phép trong các voluntary eviction được kiểm soát qua eviction API. PDB hữu ích khi Cluster Autoscaler hoặc người vận hành drain node, nhưng không thay thế Deployment rollout strategy.

PDB không giới hạn trực tiếp việc Deployment controller xóa Pod cũ trong chính Rolling Update; phần đó do `maxUnavailable` của Deployment kiểm soát. PDB chủ yếu bảo vệ các thao tác eviction tự nguyện như drain node. Vì vậy không dùng PDB thay cho `maxUnavailable`, và cũng không giả định PDB sẽ ngăn mọi Pod bị thay trong rollout.

Ví dụ:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: checkout-api
```

Với 4 Pod, `minAvailable: 3` cho phép tối đa một Pod bị voluntary disruption cùng lúc nếu các điều kiện khác phù hợp. Khi HPA scale xuống còn 3 Pod, PDB này có thể làm node drain bị chặn vì không còn Pod dư để eviction.

Không đặt PDB quá chặt mà không xem xét HPA minReplicas và khả năng drain node. PDB không tạo capacity; nếu mọi Pod đã nằm sát giới hạn, Cluster Autoscaler có thể không scale down node được.

## 10. Ví dụ manifest Deployment phối hợp HPA

Deployment nên khai báo requests phù hợp, Rolling Update có surge có tính toán và probe phản ánh readiness thực tế. HPA quản lý số replicas theo policy riêng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  # HPA quản lý replica count; tránh để GitOps liên tục ghi đè scale.
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: checkout-api
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2.4.1
          resources:
            requests:
              cpu: 700m
              memory: 768Mi
            limits:
              cpu: "2"
              memory: 1Gi
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Manifest này minh họa phối hợp requests, topology spread, surge và health check. HPA ở phần trước tham chiếu cùng Deployment. Trong môi trường GitOps, cấu hình để controller không liên tục ghi đè `spec.replicas` do HPA điều chỉnh; cách cấu hình cụ thể tùy GitOps tool.

## 11. Chiến lược xử lý khi Pod Pending trong rollout

Khi Pod mới Pending, đọc Events trước khi chỉnh HPA hoặc tăng deadline.

```bash
kubectl get hpa checkout-api
kubectl describe hpa checkout-api
kubectl get deployment checkout-api -o wide
kubectl describe deployment checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl describe pod <pending-pod-name>
kubectl get events --sort-by=.lastTimestamp
kubectl top nodes
kubectl top pods -l app=checkout-api
```

`kubectl top` cho biết usage hiện tại, còn scheduler quyết định theo requests và constraints. Kết hợp cả hai để xác định thiếu capacity thật hay request/constraint không hợp lý.

| Dấu hiệu/Event | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `Insufficient cpu` | Node không còn allocatable CPU theo requests | Kiểm tra request, node capacity, surge và node autoscaler |
| `Insufficient memory` | Không đủ allocatable memory hoặc request quá lớn | Kiểm tra memory request, node type và memory pressure |
| `Too many pods` | Node đạt pod-count limit | Tăng node phù hợp hoặc giảm mật độ Pod theo thiết kế |
| `node(s) didn't match Pod's node affinity/selector` | Selector/affinity không khớp node | Sửa constraint hoặc bổ sung node pool phù hợp |
| `untolerated taint` | Pod thiếu toleration cần thiết | Xác minh taint/toleration; không xóa taint tùy tiện |
| PVC topology/volume conflict | Volume không thể attach ở node/zone được chọn | Kiểm tra StorageClass, PV topology và zone placement |
| ResourceQuota exceeded | Namespace chạm quota | Điều chỉnh quota theo policy hoặc giảm resource envelope |
| Node autoscaler max size reached | Node group đã đạt giới hạn | Mở rộng node group/quota hoặc giảm peak demand |

### 11.1. Quy trình chẩn đoán

1. Xác nhận HPA desired replicas, current replicas và metric status.
2. Kiểm tra Deployment desired/updated/available replicas và `maxSurge`.
3. Xem Pod Events để biết scheduler filter nào thất bại.
4. So sánh request của Pod với allocatable từng node phù hợp.
5. Kiểm tra node autoscaler có nhận Pod unschedulable và lý do có thể scale hay không.
6. Kiểm tra quota, topology, PVC, taint/affinity và giới hạn cloud.
7. Chọn giải pháp: thêm capacity, sửa request/constraint, giảm surge hoặc điều chỉnh rollout window.
8. Chỉ tiếp tục rollout khi Pod mới schedule, Ready và capacity còn đủ cho tải.

Không tăng `maxReplicas` khi Pod Pending vì thiếu node; thao tác đó có thể tạo thêm Pod Pending. Không giảm request chỉ để vượt scheduler nếu chưa xác minh ứng dụng vẫn có đủ CPU/memory khi chạy thật.

## 12. Điều phối rollout theo tải và capacity

Trước rollout, xác định workload đang ở tải bình thường hay gần HPA max. Nếu traffic đang cao, HPA có thể scale out trong lúc rollout cần surge. Có thể chọn một trong các cách:

- **Rollout ngoài peak:** giảm khả năng HPA scale đồng thời và để node autoscaler có thời gian bổ sung capacity.
- **Pre-scale có kiểm soát:** tăng node pool/capacity trước khi rollout, sau đó xác minh node Ready và đủ allocatable.
- **Giới hạn batch:** giảm surge hoặc dùng progressive delivery theo cohort để giới hạn số Pod mới cùng khởi động.
- **Tạm giữ scale-down:** dùng HPA behavior/stabilization phù hợp để tránh giảm replica ngay khi metric dao động ngắn.
- **Giới hạn downstream:** bảo vệ database, broker và API ngoài khỏi connection storm do nhiều Pod mới khởi động cùng lúc.

Không nên tắt HPA tùy tiện trong rollout. Nếu cần cố định capacity cho một thao tác đặc biệt, phải có owner, thời gian, giá trị replica, guardrail và bước bật lại rõ ràng; nếu không, hệ thống có thể mất autoscaling sau khi release.

## 13. Ảnh hưởng theo Recreate, Rolling Update, Blue-Green và Canary

HPA và capacity planning cần điều chỉnh theo cách mỗi chiến lược tạo workload mới:

| Chiến lược | Nhu cầu capacity | Cách phối hợp HPA/scheduler |
|---|---|---|
| Recreate | Thường không cần chạy đồng thời toàn bộ old/new Pod, nhưng cần capacity để khởi động lại và giữ thời gian downtime trong SLO | HPA có thể tiếp tục điều chỉnh desired replicas; kiểm soát scale trong lúc workload cũ về 0 và workload mới khởi động |
| Rolling Update | Cần capacity cho replicas mục tiêu cộng Pod surge; old/new version có thể cùng tồn tại | Dùng HPA maxReplicas và `maxSurge` để tính peak; readiness và scheduler capacity quyết định tốc độ batch |
| Blue-Green | Có thể cần chạy gần hai bộ workload đầy đủ cùng lúc, cộng autoscaling headroom cho môi trường active | Tính capacity cho cả Blue và Green; tránh để hai HPA cùng scale vượt quota/node budget; kiểm tra route/capacity trước cutover |
| Canary | Cần capacity cho stable và candidate cùng lúc; candidate replicas có thể tăng theo traffic hoặc metric riêng | Có thể dùng HPA riêng cho canary hoặc scale theo workload; tính candidate surge và theo dõi metric theo version/cohort |

Với Blue-Green, nếu cả Blue và Green đều có HPA max 20, cluster có thể cần capacity cho gần 40 Pod cộng surge và các workload khác. Với Canary, không nên suy ra số Pod canary chỉ từ traffic percentage; request rate, session affinity và mức tài nguyên mỗi version có thể khác nhau.

### 13.1. HPA riêng cho stable và canary

Nếu stable và canary là hai Deployment riêng, có thể có HPA riêng để scale từng nhóm. Tuy nhiên, cần đặt maxReplicas sao cho tổng capacity không vượt ngân sách cluster và downstream.

Ví dụ:

- Stable HPA: min 6, max 24.
- Canary HPA: min 1, max 4.
- Rollout canary cho phép thêm 1 Pod surge.
- Capacity planning phải dự trù stable 24 + canary 4 + surge 1, không phải chỉ 5% của số Pod stable.

Nếu dùng một Deployment chung cho stable/candidate trong Rolling Update, HPA quản lý replica count chung và không phân biệt traffic weight. Routing/controller progressive delivery chịu trách nhiệm phân phối request.

## 14. Ví dụ thực hành: HPA scale-out trong lúc Rolling Update

Giả sử `checkout-api` có:

- HPA min 4, max 20, CPU target 65%.
- Deployment Rolling Update `maxSurge: 25%`, `maxUnavailable: 0`.
- Pod request 700m CPU và 768Mi memory.
- Tải tăng khiến HPA đề xuất 16 replicas trong khi rollout bắt đầu.
- Node pool hiện chỉ đủ request capacity cho 18 Pod checkout-api.

**Bước 1 — Tính peak.** Ở mức 16 replicas, surge 25% tương ứng 4 Pod. Workload có thể cần khoảng 20 Pod trong giai đoạn rollout. Capacity hiện tại chỉ đủ 18 Pod, nên có nguy cơ ít nhất một Pod Pending.

**Bước 2 — Quan sát HPA và Deployment.** `kubectl get hpa` cho thấy desired replicas 16; Deployment có 16 desired nhưng ReplicaSet đang có Pod cũ và mới. `kubectl describe pod` cho biết Pod surge Pending do `Insufficient cpu`.

**Bước 3 — Kiểm tra autoscaler.** Node autoscaler nhận Pod unschedulable nhưng node group đang gần max size. Nhóm kiểm tra cloud quota và node type phù hợp, không chỉ tăng HPA maxReplicas.

**Bước 4 — Chọn biện pháp.** Có thể mở rộng node pool, chọn node type phù hợp hoặc giảm surge theo mức availability cho phép. Vì `maxUnavailable: 0`, giảm surge có thể làm rollout chậm hơn nhưng vẫn giữ Pod cũ phục vụ.

**Bước 5 — Theo dõi tiến triển.** Khi node mới Ready, scheduler bind Pod Pending; Pod kéo image, startup và readiness đạt. Deployment tiếp tục thay Pod cũ. HPA vẫn có thể điều chỉnh replica nếu tải thay đổi.

**Bước 6 — Xác minh.** Kiểm tra available replicas, CPU/memory pressure, request latency, 5xx, database connections và observed traffic theo version. Chỉ tiếp tục batch tiếp theo khi capacity và health ổn định.

## 15. Các anti-pattern cần tránh

- **Chỉ tính HPA maxReplicas:** quên cộng surge, sidecar, DaemonSet và system reservation.
- **Dùng `kubectl top` làm capacity planner duy nhất:** usage thấp không đồng nghĩa requests còn chỗ trên node.
- **Đặt CPU request quá thấp:** scheduler overpack node và HPA utilization tăng bất thường.
- **Đặt request quá cao:** Pod Pending dù node có usage thấp.
- **Tăng HPA max để chữa Pod Pending:** tạo thêm Pod nhưng không tạo node phù hợp.
- **Tăng maxSurge mà không kiểm tra downstream:** tạo connection storm hoặc image pull burst.
- **Scale down quá nhanh:** giảm capacity trong khi rollout chưa ổn định.
- **PDB quá chặt:** ngăn node drain dù HPA minReplicas không tạo đủ Pod dư.
- **HPA và GitOps cùng quản lý replicas:** tạo drift/reconcile loop.
- **Dùng metric HPA tổng hợp để đánh giá Canary:** lỗi của candidate có thể bị stable che khuất.
- **Cho rằng Cluster Autoscaler tức thời:** Pod có thể Pending trong lúc node provisioning và bootstrap.

## 16. Checklist phối hợp HPA, scheduler và dung lượng cụm

### Trước rollout

- [ ] Xác định HPA min/max, metrics, target và behavior scale-up/scale-down.
- [ ] Xác định Deployment replicas, `maxSurge`, `maxUnavailable` và startup/readiness duration.
- [ ] Tính peak Pod count từ HPA max cộng surge.
- [ ] Tính CPU/memory requests theo từng version; cộng sidecar và overhead.
- [ ] Kiểm tra allocatable theo node/zone, quota, pod-count limit, affinity, taint và PVC topology.
- [ ] Xác minh node autoscaler max size, cloud quota, node type và thời gian provisioning.
- [ ] Đặt PDB phù hợp với HPA minReplicas và nhu cầu node drain.
- [ ] Xác định GitOps không ghi đè replica count do HPA quản lý.

### Trong rollout

- [ ] Theo dõi HPA current/desired replicas và metric status.
- [ ] Theo dõi Deployment desired/updated/ready/available replicas.
- [ ] Theo dõi Pod Pending, scheduler Events và node autoscaler logs.
- [ ] Kiểm tra CPU/memory pressure, throttling, OOM và connection pool.
- [ ] Điều chỉnh surge/batch theo capacity còn lại và SLO availability.
- [ ] Tránh scale-down làm giảm capacity dưới nhu cầu tải.
- [ ] Theo dõi error rate, latency và business metric theo version/region.

### Sau rollout

- [ ] Xác minh tất cả Pod mới Available và traffic thực tế đã chuyển đúng.
- [ ] Kiểm tra HPA không chạm maxReplicas kéo dài hoặc liên tục dao động.
- [ ] Kiểm tra node autoscaler không scale down làm mất headroom cần thiết.
- [ ] Thu hồi capacity tạm thời theo kế hoạch và quan sát service sau scale-down.
- [ ] Cập nhật capacity baseline và rollout budget cho lần phát hành tiếp theo.

Phối hợp HPA, scheduler và dung lượng cụm là bài toán capacity xuyên suốt rollout. Hãy dùng HPA để điều chỉnh số replica theo tải, Deployment để kiểm soát thay thế phiên bản, scheduler để xác nhận Pod có thể đặt lên node và node autoscaler để bổ sung capacity khi có thể. Tính peak từ `maxReplicas` cộng surge, kiểm tra requests theo từng node/zone và tính đến độ trễ cấp node; nhờ đó rollout không bị bất ngờ bởi Pod Pending hoặc scale-down làm thiếu capacity.
