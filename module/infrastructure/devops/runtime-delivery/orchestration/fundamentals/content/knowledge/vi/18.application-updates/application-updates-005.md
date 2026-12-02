# Chuẩn bị tài nguyên dự phòng cho quá trình cập nhật

Một lần cập nhật Deployment có thể cần chạy đồng thời Pod phiên bản cũ và Pod phiên bản mới. Nếu cluster chỉ vừa đủ tài nguyên cho số replica hiện tại, Pod mới có thể ở trạng thái `Pending`, rollout kéo dài hoặc không tiến triển. Ngược lại, nếu cho phép quá nhiều Pod mới cùng khởi động, hệ thống có thể gây áp lực lên CPU, memory, registry, storage và các dịch vụ phụ thuộc.

Chuẩn bị tài nguyên dự phòng (capacity headroom) nghĩa là dành đủ năng lực để workload tạo Pod thay thế, warm-up và đạt Ready trong khi phiên bản cũ vẫn đang phục vụ. Việc tính toán phải xét cả tài nguyên Pod, quota namespace, node allocatable, failure domain, autoscaler và cách ứng dụng shutdown.

## 1. Vì sao cập nhật cần tài nguyên dự phòng?

Trong rolling update, Deployment thay Pod cũ bằng Pod mới theo từng đợt. Để giữ dịch vụ liên tục, controller có thể tạo thêm Pod mới trước khi xóa Pod cũ. Trong khoảng chuyển tiếp, hai phiên bản cùng tồn tại.

Ví dụ Deployment có 6 replica. Nếu chiến lược rollout cho phép thêm 2 Pod (`maxSurge: 2`), cluster có thể cần tài nguyên cho tối đa 8 Pod không tính các Pod cũ đang terminating nhưng vẫn còn tiêu thụ tài nguyên. Nếu mỗi Pod yêu cầu 500m CPU và 512Mi memory, phần surge cơ bản cần thêm 1 CPU và 1Gi memory. Thực tế có thể cần nhiều hơn do Pod terminating, init container, startup peak, DaemonSet và hệ thống node.

Tài nguyên dự phòng giúp:

- Tạo Pod phiên bản mới mà không phải dừng Pod cũ quá sớm.
- Giữ đủ số replica Ready trong quá trình rollout.
- Có chỗ cho Pod khởi động, nạp cấu hình, mở connection pool và warm-up.
- Tránh rollout bị kẹt do thiếu CPU, memory, ephemeral storage hoặc quota.
- Hạn chế việc autoscaler phải cấp node mới trong lúc triển khai.
- Có đủ năng lực khi cần rollback hoặc triển khai lại sau một lần cập nhật lỗi.

Headroom không chỉ là CPU và memory đang chưa sử dụng. Cần kiểm tra tài nguyên mà scheduler có thể cấp phát, quota còn lại và các ràng buộc khiến Pod chỉ có thể chạy trên một nhóm node hoặc zone nhất định.

## 2. Deployment dùng maxSurge và maxUnavailable như thế nào?

Với Deployment có `strategy.type: RollingUpdate`, hai trường quan trọng là:

- `maxSurge`: số Pod được phép vượt trên số replica mong muốn trong quá trình rollout.
- `maxUnavailable`: số Pod tối đa có thể không sẵn sàng so với số replica mong muốn trong quá trình rollout.

Hai giá trị có thể là số nguyên hoặc phần trăm. Khi dùng phần trăm, Kubernetes làm tròn `maxSurge` lên và `maxUnavailable` xuống. Nếu không khai báo, giá trị mặc định thường là 25% cho mỗi trường. Không thể đặt cả hai bằng 0.

Ví dụ Deployment có 8 replica:

| Cấu hình | Số Pod surge tối đa | Số Pod unavailable tối đa | Ý nghĩa |
| --- | ---: | ---: | --- |
| `maxSurge: 25%`, `maxUnavailable: 25%` | 2 | 2 | Có thể tạo thêm tối đa 2 Pod và cho phép tối đa 2 Pod không sẵn sàng theo rollout |
| `maxSurge: 1`, `maxUnavailable: 0` | 1 | 0 | Giữ số Pod sẵn sàng theo yêu cầu rollout, cần headroom cho ít nhất 1 Pod mới |
| `maxSurge: 0`, `maxUnavailable: 1` | 0 | 1 | Không tạo Pod vượt replica mong muốn; phải chấp nhận một Pod không sẵn sàng trong từng bước thay thế |
| `maxSurge: 50%`, `maxUnavailable: 0` | 4 | 0 | Cập nhật nhanh hơn nếu đủ capacity, nhưng cần headroom lớn hơn |

`maxSurge` càng cao thì rollout có thể tạo nhiều Pod mới cùng lúc, nhưng yêu cầu tài nguyên dự phòng cao hơn. `maxUnavailable` càng cao thì có thể thay Pod mà ít cần surge capacity hơn, nhưng số Pod phục vụ trong thời gian cập nhật giảm xuống.

### 2.1. Ví dụ cấu hình Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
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
          image: example/catalog-api:2.4.0
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
```

Với 8 replica và `maxSurge: 2`, kế hoạch ban đầu cần đủ quota và node capacity cho 10 Pod của Deployment trong lúc rollout. `maxUnavailable: 0` yêu cầu controller giữ số Pod khả dụng theo điều kiện rollout; nếu Pod mới không thể schedule hoặc không đạt Ready, tiến trình cập nhật có thể phải chờ.

Readiness probe phải phản ánh khả năng nhận traffic thật. Nếu probe trả thành công quá sớm, rollout có thể tiếp tục dù Pod mới chưa xử lý request đúng. Nếu probe quá chặt, Pod mới có thể không bao giờ Ready và rollout bị kẹt.

### 2.2. Pod terminating có thể làm nhu cầu tài nguyên vượt maxSurge

Pod cũ khi được yêu cầu kết thúc không giải phóng tài nguyên ngay lập tức. Nó có thể tiếp tục chạy trong `terminationGracePeriodSeconds`, thực hiện `preStop`, drain request hoặc chờ đóng kết nối. Deployment controller không tính Pod terminating giống như Pod đang hoạt động khi quyết định số surge, vì vậy số Pod thực tế và mức tiêu thụ tài nguyên có thể tạm thời vượt `replicas + maxSurge`.

Khi tính headroom, cần cộng thêm phần tài nguyên của Pod terminating có thể còn tồn tại đồng thời. Thời gian shutdown quá dài, hook `preStop` chậm hoặc request không drain được có thể làm nhiều thế hệ Pod cùng chiếm tài nguyên.

## 3. Tính headroom từ resource requests

Scheduler chủ yếu dùng resource requests để quyết định Pod có thể đặt lên node hay không. CPU/memory usage hiện thời có thể thấp, nhưng nếu requests đã chiếm hết `allocatable` thì Pod mới vẫn có thể `Pending`.

### 3.1. Tính nhu cầu surge cơ bản

Với workload có:

- \(R\): số replica mong muốn.
- \(S\): số Pod surge được phép.
- \(C_{pod}\): CPU request hiệu dụng của một Pod.
- \(M_{pod}\): memory request hiệu dụng của một Pod.

Nhu cầu tài nguyên surge cơ bản:

\[
CPU_{surge} = S \times C_{pod}
\]

\[
Memory_{surge} = S \times M_{pod}
\]

Ví dụ 8 replica, `maxSurge: 25%`:

- `maxSurge` được làm tròn lên: \(S = 2\).
- Mỗi Pod request 500m CPU và 512Mi memory.
- CPU surge cơ bản: \(2 \times 500m = 1\) CPU.
- Memory surge cơ bản: \(2 \times 512Mi = 1Gi\).

Đây là phần tài nguyên tăng thêm cho hai Pod surge. Nó chưa bao gồm Pod terminating còn chạy, hệ thống phụ trợ trên node hoặc tải startup cao hơn request.

### 3.2. Dùng Pod request hiệu dụng

Không nên chỉ cộng requests của container chính. Một Pod có thể gồm sidecar, init container, ephemeral-storage request, extended resource như GPU và Pod overhead.

Với Pod dùng các init container thông thường không chạy đồng thời với application containers, scheduler tính request hiệu dụng theo quy tắc của Kubernetes: tổng request của các container ứng dụng được so với request lớn nhất của init container, sau đó cộng Pod overhead nếu có. Pod dùng restartable init containers/sidecars có quy tắc tính phức tạp hơn vì chúng có thể chạy cùng application containers. Hãy dùng request hiệu dụng mà scheduler báo cáo hoặc tính theo đúng semantics của phiên bản cluster.

Ví dụ một Pod gồm:

| Container | CPU request | Memory request |
| --- | ---: | ---: |
| API | 500m | 512Mi |
| Logging sidecar | 100m | 128Mi |
| Init container thông thường | 800m | 256Mi |

Với init container thông thường, tổng request application containers là 600m CPU và 640Mi memory. Request init lớn nhất là 800m CPU và 256Mi memory. Request hiệu dụng trước Pod overhead sẽ lấy mức lớn hơn theo từng tài nguyên: 800m CPU và 640Mi memory. Nếu có restartable init container, cần tính theo quy tắc sidecar init container tương ứng.

### 3.3. Requests và limits có vai trò khác nhau

- **Requests** ảnh hưởng tới scheduling và cách Kubernetes phân bổ tài nguyên cho Pod.
- **Limits** giới hạn mức sử dụng runtime. CPU limit có thể gây throttling; memory limit có thể dẫn tới OOM kill.

Không dùng memory limit làm đại diện cho memory request khi tính khả năng schedule. Một Pod có request 512Mi và limit 2Gi vẫn được scheduler tính theo request 512Mi, nhưng khi chạy nó có thể tăng tới giới hạn 2Gi. Nếu tất cả Pod cùng tăng memory trong giai đoạn warm-up, node có thể chịu áp lực lớn hơn dự kiến.

Đặt requests đủ sát với nhu cầu vận hành thực tế, đồng thời đánh giá peak usage, startup peak và mức tăng khi cache được nạp. Nếu requests thấp hơn nhiều so với mức sử dụng bình thường, scheduler có thể đặt quá nhiều Pod lên một node, làm tăng rủi ro thiếu tài nguyên trong rollout.

## 4. Headroom phải tồn tại ở đúng node và failure domain

Tổng CPU/memory còn trống của toàn cluster không bảo đảm Pod mới schedule được. Scheduler phải tìm một node riêng lẻ thỏa mãn requests và mọi ràng buộc của Pod.

Các điều kiện có thể làm capacity không sử dụng được:

- Node không còn đủ CPU hoặc memory allocatable sau khi tính requests hiện có.
- Node có taint mà Pod không tolerate.
- `nodeSelector`, node affinity hoặc Pod affinity không khớp.
- Topology spread yêu cầu phân bố qua zone hoặc hostname nhưng zone đích không còn chỗ.
- PVC/PV có topology hoặc access mode giới hạn vị trí chạy.
- Node thiếu GPU, hugepages hoặc extended resource cần thiết.
- Pod bị giới hạn bởi namespace quota hoặc admission policy.
- Node group đã chạm giới hạn tối đa hoặc cloud quota.

### 4.1. Capacity phải tính theo allocatable

`capacity` là tổng tài nguyên node được báo cáo; `allocatable` là phần tài nguyên Kubernetes có thể cấp cho Pod sau khi dành phần cho hệ thống và kubelet. Khi lập kế hoạch, dùng allocatable và requests đã được schedule, không dùng tổng dung lượng phần cứng.

Một phép ước tính cho node:

\[
FreeAllocatable = Allocatable - Sum(ScheduledPodRequests)
\]

Nếu một node có 8 CPU allocatable và các Pod hiện tại đã request 7.5 CPU, còn 500m theo scheduler. Một Pod surge request 500m có thể vừa đủ về CPU nhưng vẫn không schedule nếu memory, ephemeral storage, taint hoặc topology không phù hợp.

### 4.2. Phân bố headroom qua zone

Nếu workload phải có Pod ở ba zone, headroom cần được phân bố ở cả ba zone theo chính sách topology. Dồn toàn bộ capacity dự phòng vào một zone không giúp rollout giữ phân bố nếu Pod mới bị ràng buộc ở zone khác.

Ví dụ topology spread:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: catalog-api
```

`DoNotSchedule` bảo đảm scheduler không phá ràng buộc spread nhưng có thể làm Pod Pending khi một zone không có capacity. Khi chọn chính sách, cần cân bằng giữa phân bố HA và khả năng rollout trong tình huống zone thiếu tài nguyên.

## 5. ResourceQuota và LimitRange có thể chặn surge

Ngay cả khi node còn capacity, namespace quota có thể không cho tạo Pod mới. `ResourceQuota` có thể giới hạn tổng `requests.cpu`, `requests.memory`, `limits.cpu`, `limits.memory` hoặc số lượng Pod trong namespace.

Ví dụ quota:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: production-compute
  namespace: production
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "100"
```

Nếu workload hiện tại đã sử dụng gần hết quota, Pod surge có thể bị từ chối khi tạo. Event có thể báo vượt quota dù node vẫn còn CPU và memory. Cần tính quota cho số Pod tối đa trong rollout và các workload khác trong namespace.

`LimitRange` có thể đặt default requests/limits cho container không khai báo. Giá trị default này ảnh hưởng tới request hiệu dụng của Pod và có thể khiến phép tính headroom khác với dự kiến. Hãy kiểm tra cả ResourceQuota lẫn LimitRange trước khi cập nhật.

## 6. Tính capacity cho một đợt rollout hoàn chỉnh

Một phép tính thực tế cần nhiều thành phần hơn số Pod surge.

### 6.1. Các thành phần cần dự phòng

| Thành phần | Cần tính gì? | Vì sao? |
| --- | --- | --- |
| Pod surge | `maxSurge × effective Pod requests` | Pod mới chạy song song với Pod cũ |
| Pod terminating | Requests của Pod cũ còn chạy trong grace period | Pod terminating vẫn có thể tiêu thụ CPU/memory |
| Startup peak | CPU/memory tăng khi nạp cache, JIT, model hoặc mở connection | Request có thể thấp hơn peak runtime |
| Sidecar/init | Request của tất cả container và Pod overhead | Pod không chỉ có container ứng dụng chính |
| DaemonSet | Log agent, CNI, security agent và node services | Chúng tiêu thụ allocatable trên từng node |
| Hệ thống node | Kubelet, runtime, OS và reserved resources | Không thể dùng toàn bộ capacity phần cứng cho ứng dụng |
| Storage/network | Ephemeral storage, volume attach, IP và bandwidth | Rollout có thể bị chặn dù CPU/memory đủ |
| Namespace quota | Request/limit/Pod quota còn trống | API server có thể từ chối Pod mới |
| HPA đồng thời | Replica có thể tăng trong khi rollout | Desired replicas có thể cao hơn con số ban đầu |

### 6.2. Ví dụ tính cho Deployment 8 replica

Giả sử:

- 8 replica hiện tại.
- `maxSurge: 25%` nên surge là 2 Pod.
- Mỗi Pod request 500m CPU và 512Mi memory.
- Hai Pod cũ có thể còn terminating cùng lúc trong 30 giây.
- Startup có thể dùng CPU cao hơn bình thường nhưng requests đã được đặt đủ cho scheduler.

Nhu cầu surge theo requests:

| Tài nguyên | Phép tính | Headroom cơ bản |
| --- | --- | ---: |
| CPU | 2 × 500m | 1 CPU |
| Memory | 2 × 512Mi | 1Gi |

Nếu hai Pod terminating vẫn còn hoạt động trong lúc hai Pod surge mới được tạo, nhu cầu tạm thời so với baseline 8 Pod có thể lên tới 4 Pod request bổ sung: 2 CPU và 2Gi memory. Đây là kịch bản minh họa để lập kế hoạch bảo thủ; số Pod terminating thực tế phụ thuộc thời gian shutdown và tốc độ rollout.

Sau đó cộng headroom cho DaemonSet, hệ thống node, các workload khác và sai số vận hành. Kiểm tra capacity theo từng node/zone, không chỉ tổng cluster.

### 6.3. Khi HPA hoạt động đồng thời

Nếu HPA quản lý Deployment, tải có thể tăng trong lúc rollout và HPA nâng số replica mong muốn. Khi đó, số Pod cần capacity không còn chỉ là replica ban đầu cộng surge.

Để lập kế hoạch bảo thủ, xét:

\[
PeakPods \approx HPA_{maxReplicas} + maxSurge + TerminatingPods
\]

Đây là mô hình dự phòng, không phải cam kết số Pod chính xác ở mọi thời điểm. HPA và Deployment controller cập nhật bất đồng bộ; terminating Pod có thể tồn tại ngoài con số surge được tính. Dùng `maxReplicas` giúp đánh giá trường hợp tải tăng đúng lúc rollout.

Nếu không đủ capacity cho kịch bản cực đại, cần quyết định rõ ưu tiên: giữ baseline cao hơn, giới hạn tốc độ scale, tạm dừng rollout khi tải cao hoặc mở rộng node pool trước khi cập nhật.

## 7. Cluster Autoscaler không thay thế kế hoạch headroom

Cluster Autoscaler (CA) có thể tăng node group khi phát hiện Pod không thể schedule và có node group phù hợp để đáp ứng Pod. Tuy nhiên, quá trình cấp node cần thời gian:

1. Pod surge được tạo.
2. Scheduler thử đặt Pod và ghi nhận `FailedScheduling`.
3. CA đánh giá node group có thể chứa Pod.
4. Cloud provider cấp máy ảo.
5. Node boot, đăng ký vào cluster và chạy DaemonSet cần thiết.
6. Scheduler đặt Pod lên node mới.
7. Container kéo image, khởi động và đạt Ready.

Trong khoảng chờ, Pod cũ phải tiếp tục gánh traffic. Nếu không còn capacity đủ, rollout có thể chậm hoặc dừng ở trạng thái `Progressing`.

CA không thể giải quyết mọi trường hợp:

- Namespace ResourceQuota đã hết.
- Pod có affinity, taint hoặc topology không phù hợp với node group.
- PVC buộc Pod ở zone không có node group có thể mở rộng.
- Node group đã đạt `maxSize`.
- Cloud account hết quota hoặc không cấp được instance type.
- Pod request lớn hơn khả năng của mọi node trong node group.

Với cập nhật quan trọng, nên pre-scale node pool hoặc duy trì warm capacity thay vì mặc định CA sẽ cấp node đủ nhanh. Đặc biệt cần dự phòng ở đúng zone và loại node mà workload yêu cầu.

## 8. Các chiến lược chuẩn bị capacity

### 8.1. Giữ node headroom thường trực

Giữ một phần allocatable chưa được đặt requests giúp Pod mới schedule ngay. Mức headroom có thể xác định từ:

- Kích thước rollout lớn nhất thường gặp.
- Số Pod surge và Pod terminating.
- Tốc độ tăng tải và HPA max replicas.
- Startup duration và thời gian cấp node.
- Sự cố node/zone mà hệ thống cần chịu được đồng thời.

Ưu điểm là rollout ít phụ thuộc cloud provisioning. Nhược điểm là phải trả chi phí cho capacity nhàn rỗi.

### 8.2. Pre-scale trước thời điểm cập nhật

Nếu không muốn duy trì headroom lớn liên tục, có thể tăng node group trước cửa sổ release. Chờ node Ready, DaemonSet ổn định và kiểm tra allocatable rồi mới bắt đầu rollout.

Pre-scale cần thực hiện đủ sớm để bao gồm thời gian cấp máy, boot, cài CNI, mount storage và đăng ký node. Không coi lệnh tăng desired node count là bằng chứng node đã sẵn sàng.

### 8.3. Điều chỉnh maxSurge và maxUnavailable

Nếu capacity hạn chế, giảm `maxSurge` để giảm số Pod chạy song song, nhưng có thể phải tăng `maxUnavailable` và chấp nhận giảm năng lực phục vụ trong rollout.

Nếu yêu cầu availability cao, có thể dùng `maxUnavailable: 0` và dành headroom cho surge. Khi không thể cung cấp headroom, hãy hoãn cập nhật hoặc bổ sung capacity trước; không đặt kỳ vọng rằng rollout vẫn giữ đủ replica mà không có tài nguyên thay thế.

### 8.4. Chia rollout thành các đợt nhỏ

Với hệ thống lớn, có thể cập nhật theo nhóm Deployment, namespace, zone hoặc canary. Cách này giảm peak resource demand và cho phép quan sát phiên bản mới trước khi mở rộng rollout.

Tuy nhiên, cập nhật theo zone cần bảo đảm zone còn lại đủ capacity và dữ liệu. Không triển khai đồng thời nhiều workload cùng tiêu thụ chung node headroom mà không có kế hoạch tổng thể.

### 8.5. Dùng placeholder Pod để giữ node capacity

Một số cluster dùng overprovisioning với Pod ưu tiên thấp để giữ node có capacity trống. Khi Pod workload ưu tiên cao được tạo, scheduler có thể preempt placeholder để nhường chỗ.

Đây là kỹ thuật vận hành nâng cao. Cần quản lý PriorityClass, quota, preemption và số lượng placeholder cẩn thận; không dùng preemption như cách bình thường để đẩy workload khác ra khỏi node trong mỗi lần rollout. Placeholder cũng tiêu thụ quota và có thể tạo eviction/disruption ngoài dự kiến.

## 9. Tương thích với autoscaling và chính sách disruption

### 9.1. PDB không cấp tài nguyên cho rollout

PodDisruptionBudget giới hạn một số voluntary evictions qua Eviction API. PDB không tạo CPU/memory headroom, không làm Pod mới schedule được và không phải cơ chế kiểm soát Deployment rolling update.

Deployment sử dụng `maxSurge` và `maxUnavailable` để điều khiển rollout. Drain node sử dụng Eviction API và có thể bị PDB chặn. Hai cơ chế có mục đích khác nhau nhưng cùng cần capacity dự phòng.

### 9.2. HPA có thể làm thay đổi kế hoạch rollout

Khi HPA tăng replica, số Pod mong muốn thay đổi. Surge được tính theo replica mong muốn hiện tại; vì vậy headroom cần dựa trên tình huống tải cao nhất có thể xảy ra trong release window.

Nếu HPA và rollout cùng hoạt động, theo dõi:

- `spec.replicas` và HPA desired/current replicas.
- Số Pod mới, cũ và terminating.
- Pod Ready và số endpoint thực tế.
- Resource requests đã schedule.
- Pod Pending và event scheduling.

Không tắt HPA tùy tiện trong release. Nếu cần cố định replica để rollout dễ dự đoán, hãy có quyết định vận hành rõ ràng, theo dõi tải và khôi phục cấu hình autoscaling sau release.

### 9.3. StatefulSet có semantics cập nhật riêng

Không áp dụng máy móc `maxSurge`/`maxUnavailable` của Deployment cho StatefulSet. StatefulSet có danh tính ordinal, volume claim riêng, thứ tự cập nhật và các điều kiện về readiness/replication. Cần tính tài nguyên theo update strategy, partition, số thành viên có thể chạy đồng thời và quy trình join/leave của ứng dụng.

Với database, thêm Pod không đồng nghĩa có thêm capacity ghi ngay lập tức. Pod mới có thể cần đồng bộ dữ liệu, bắt kịp log hoặc tham gia quorum. Capacity dự phòng phải tính cả tài nguyên cho recovery và replication catch-up.

## 10. Chuẩn bị cho rollback

Rollback có thể cần chạy lại phiên bản cũ trong khi Pod phiên bản mới vẫn còn tồn tại hoặc đang terminating. Nếu rollback được thực hiện ngay sau khi rollout mới thất bại, cluster có thể phải tạo thêm Pod từ ReplicaSet cũ.

Kế hoạch capacity nên tính:

- Image phiên bản cũ còn có thể kéo được từ registry.
- ConfigMap/Secret và các tài nguyên phụ thuộc của phiên bản cũ còn tồn tại.
- Node headroom cho Pod cũ được tạo lại.
- Khả năng tương thích giữa code cũ với schema và dữ liệu đã thay đổi.
- Pod mới lỗi đã drain/shutdown và giải phóng tài nguyên chưa.

Rollback Deployment chỉ thay Pod template/ReplicaSet. Nó không tự rollback database migration hoặc transaction đã commit. Nếu schema mới không tương thích ngược, cần quy trình migration/restore riêng trước khi đưa code cũ trở lại.

## 11. Quy trình lập kế hoạch capacity trước release

1. **Đọc cấu hình workload:** số replica, `maxSurge`, `maxUnavailable`, requests/limits, sidecar, init container và termination grace period.
2. **Tính số Pod đỉnh:** replica mong muốn cộng surge, terminating Pod và kịch bản HPA scale trong release window.
3. **Tính request hiệu dụng:** CPU, memory, ephemeral storage, GPU/extended resource và Pod overhead.
4. **Kiểm tra quota:** namespace ResourceQuota, LimitRange, Pod quota và quota liên quan tới storage/IP.
5. **Kiểm tra node allocatable:** tổng requests đã schedule, DaemonSet, hệ thống node và headroom theo từng node.
6. **Kiểm tra topology:** zone, hostname, affinity, taint/toleration, topology spread và volume constraints.
7. **Đánh giá autoscaler:** node group min/max, loại instance, cloud quota, thời gian provisioning và scale-down delay.
8. **Kiểm tra dependency:** database connections, cache warm-up, registry, storage và downstream capacity khi nhiều Pod mới khởi động.
9. **Chọn chiến lược rollout:** maxSurge/maxUnavailable hoặc update strategy tương ứng; chia đợt nếu cần.
10. **Chuẩn bị rollback:** giữ image/config/schema tương thích và đủ capacity để quay về phiên bản cũ.
11. **Theo dõi trong release:** Pod Pending, scheduling events, Ready count, resource pressure, error rate và latency.
12. **Xác nhận sau release:** số replica, endpoint, metrics, nghiệp vụ và capacity còn lại.

## 12. Chẩn đoán rollout bị kẹt do thiếu capacity

### 12.1. Pod mới ở trạng thái Pending

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <new-pod> -n <namespace>
kubectl get nodes
kubectl describe nodes
```

Tìm event như `Insufficient cpu`, `Insufficient memory`, `Insufficient ephemeral-storage`, taint không được tolerate hoặc không thỏa mãn affinity/topology. Nếu có PVC, kiểm tra trạng thái binding, attach và zone.

### 12.2. Kiểm tra rollout và ReplicaSet

```bash
kubectl rollout status deployment/<deployment-name> -n <namespace>
kubectl rollout history deployment/<deployment-name> -n <namespace>
kubectl get deployment,replicaset,pod -n <namespace>
kubectl describe deployment <deployment-name> -n <namespace>
```

Đối chiếu số replica desired, updated, ready và available. Nếu Pod mới không Ready, xem startup/readiness probe, log, image pull, config, Secret và dependency.

### 12.3. Kiểm tra quota và policy

```bash
kubectl get resourcequota,limitrange -n <namespace>
kubectl describe resourcequota -n <namespace>
kubectl describe limitrange -n <namespace>
```

Nếu Pod creation bị từ chối vì quota, tăng node count không giải quyết được. Cần đánh giá lại quota hoặc mức surge theo chính sách tài nguyên của namespace.

### 12.4. Kiểm tra autoscaler

Kiểm tra trạng thái Cluster Autoscaler, node group min/max, cloud quota và event của Pod. Nếu CA không thể tìm node group phù hợp, cần sửa node labels/taints/instance type hoặc Pod constraints; không chỉ tăng thời gian chờ rollout.

## 13. Các lỗi lập kế hoạch thường gặp

- **Chỉ tính số replica mong muốn:** quên Pod surge và Pod terminating vẫn tiêu thụ tài nguyên.
- **Dùng CPU/memory usage thay requests:** scheduler dựa trên requests khi xét khả năng đặt Pod.
- **Bỏ qua sidecar/init container:** request hiệu dụng lớn hơn container chính.
- **Chỉ nhìn tổng capacity cluster:** headroom nằm sai node, zone hoặc không thỏa mãn affinity.
- **Quên ResourceQuota:** Pod bị từ chối dù node còn tài nguyên.
- **Cho rằng Cluster Autoscaler phản ứng tức thì:** node cần thời gian cấp phát và bootstrap.
- **Đặt maxSurge quá cao:** rollout tạo nhiều Pod, gây startup storm và áp lực dependency.
- **Đặt maxUnavailable quá cao:** giảm năng lực phục vụ trong quá trình cập nhật.
- **Readiness quá sớm:** Pod được tính available dù chưa thực sự phục vụ được.
- **Shutdown kéo dài:** Pod cũ tiếp tục chiếm tài nguyên sau khi Pod mới đã tạo.
- **Không tính HPA:** replica tăng đồng thời với rollout làm peak demand vượt kế hoạch.
- **Nhầm PDB bảo vệ rollout:** PDB không phải cơ chế điều khiển Deployment rolling update.
- **Không giữ capacity rollback:** phiên bản cũ không thể khởi động lại nhanh khi cần.
- **Dùng cùng một release window cho nhiều workload nặng:** tổng surge demand vượt headroom chung.

## 14. Bài thực hành

### Bài 1: Tính surge cho Deployment

Tạo Deployment lab có 8 replica, mỗi Pod request 500m CPU và 512Mi memory. So sánh các cấu hình:

- `maxSurge: 2`, `maxUnavailable: 0`.
- `maxSurge: 25%`, `maxUnavailable: 25%`.
- `maxSurge: 0`, `maxUnavailable: 1`.

Tính số Pod tối đa trong rollout và phần CPU/memory surge cơ bản. Quan sát số Pod thực tế, kể cả Pod terminating.

### Bài 2: Quan sát ResourceQuota

Đặt ResourceQuota thấp hơn tổng request cần cho rollout. Cập nhật image và quan sát Pod creation bị từ chối. Sau đó điều chỉnh quota trong namespace lab và xác nhận rollout tiến triển.

Trả lời: Vì sao node capacity còn nhưng Pod vẫn không được tạo?

### Bài 3: Quan sát node headroom và Cluster Autoscaler

Tạo rollout khiến Pod mới không schedule được do thiếu CPU. Quan sát event FailedScheduling, phản ứng của CA và thời gian từ Pod Pending đến Node Ready. So sánh với trường hợp đã pre-scale node pool.

### Bài 4: Đánh giá topology spread

Triển khai ba replica qua nhiều zone và đặt topology spread constraint. Thử giảm capacity của một zone trong cluster lab, sau đó rollout phiên bản mới. Xác định Pod nào Pending và vì sao tổng capacity toàn cluster không giải quyết được ràng buộc zone.

### Bài 5: Kiểm thử rollback

Triển khai phiên bản mới có readiness không đạt trong môi trường lab. Theo dõi tài nguyên của ReplicaSet mới và cũ, sau đó rollback. Xác nhận image, config và schema có tương thích để phiên bản cũ phục vụ trở lại.

## 15. Checklist trước khi cập nhật

- [ ] Đã tính số Pod surge theo `maxSurge` và quy tắc làm tròn chưa?
- [ ] Đã tính Pod terminating có thể còn chạy trong grace period chưa?
- [ ] Đã tính request hiệu dụng của app containers, sidecar, init containers và Pod overhead chưa?
- [ ] CPU, memory, ephemeral storage và extended resources có đủ headroom không?
- [ ] Headroom tồn tại trên node/zone thỏa mãn affinity, taint và topology spread chưa?
- [ ] ResourceQuota và LimitRange cho phép tạo Pod surge chưa?
- [ ] DaemonSet và hệ thống node đã được trừ khỏi allocatable chưa?
- [ ] HPA có thể tăng replica trong release window không; đã tính `maxReplicas` chưa?
- [ ] Cluster Autoscaler có node group phù hợp, quota và thời gian cấp node đủ không?
- [ ] Image registry, storage, database và downstream có chịu được startup burst không?
- [ ] `maxUnavailable` có phù hợp với availability target không?
- [ ] Readiness và graceful shutdown đã được kiểm chứng chưa?
- [ ] Có capacity cho rollback và phiên bản cũ còn tương thích schema không?
- [ ] Có điều kiện dừng rollout khi Pod Pending, resource pressure hoặc SLO xấu đi không?
- [ ] Đã theo dõi số Pod Ready, endpoint, latency và error rate trong suốt release chưa?

Người học nắm vững chủ đề khi có thể tính được headroom cho Pod surge, giải thích vì sao quota hoặc topology có thể chặn rollout dù cluster còn tài nguyên tổng thể, và chọn được cách duy trì capacity trước, trong và sau cập nhật. Mục tiêu là giúp phiên bản mới có chỗ khởi động và đạt Ready trong khi phiên bản cũ tiếp tục phục vụ, đồng thời vẫn có năng lực để rollback khi cần.
