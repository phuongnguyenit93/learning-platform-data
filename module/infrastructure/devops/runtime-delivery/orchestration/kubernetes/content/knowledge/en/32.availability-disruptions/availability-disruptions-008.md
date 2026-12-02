# Chống quá tải bằng quản lý tài nguyên, hạn mức và mở rộng phù hợp

Một dịch vụ Kubernetes có thể **vẫn còn Pod ở trạng thái `Running` nhưng không đáp ứng được người dùng**: request chờ lâu, tỷ lệ lỗi tăng, CPU bị throttling, container bị OOMKilled, hoặc replica mới không thể tạo vì vướng quota hay thiếu node. Chống quá tải vì thế cần kết hợp **phân bổ tài nguyên**, **giới hạn tiêu thụ và kiểm soát lưu lượng**, **mở rộng theo tín hiệu phù hợp**, cùng **dự phòng cho gián đoạn**.

Bài thuộc chương **Khả dụng và gián đoạn** của học phần **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trong phạm vi điều phối Kubernetes từ Pod, Deployment, Service đến scheduling và autoscaling, ta tập trung vào cách duy trì trạng thái mong muốn của workload khi tải biến động, triển khai/cập nhật an toàn, giám sát để phát hiện quá tải và xử lý có bằng chứng. Những ví dụ dưới đây dùng namespace `shop` và Deployment `orders`; tên, image, giá trị tài nguyên đều phải điều chỉnh theo phép đo của hệ thống thật.

Sau bài này, người học có thể:

- Giải thích vai trò của CPU/memory `requests`, `limits`, `LimitRange`, `ResourceQuota` và cách chúng ảnh hưởng tới scheduler, admission và kubelet.
- Thiết kế HPA dựa trên metric phù hợp, tính được số replica mục tiêu, dự trù quota/node và thời gian khởi động.
- Phân biệt tăng replica Pod với tăng năng lực node; nhận diện khi autoscaling không giải quyết được cổ chai ở cơ sở dữ liệu hoặc dịch vụ phụ thuộc.
- Dùng trạng thái và metric để xác định CPU throttling, OOM, `Pending`, `FailedCreate`, HPA thiếu metric hay giới hạn replica.
- Giữ khả dụng trong tăng tải, rolling update, node drain và xử lý tình huống khẩn cấp mà không làm mất kiểm soát tài nguyên.

## 1. Hiểu đúng các dạng quá tải

```text
Lưu lượng đến / công việc trong hàng đợi tăng
                |
                v
      Giới hạn tiếp nhận và xử lý
                |
       +--------+---------+
       |                  |
  Năng lực ứng dụng    Năng lực cluster
  CPU, memory, I/O     CPU, RAM, node,
  kết nối, DB, queue   IP, quota, storage
       |                  |
       +--------+---------+
                v
   Độ trễ, lỗi, timeout, backlog
```

| Dấu hiệu | Diễn giải có thể xảy ra | Bằng chứng cần bổ sung |
| --- | --- | --- |
| CPU duy trì cao, p95 latency tăng | Ứng dụng thiếu CPU, bị throttling, chạy GC hoặc xử lý quá nặng | CPU usage, CPU throttling, profile, request latency |
| `OOMKilled`, restart tăng | Container vượt giới hạn memory; cũng có thể có rò rỉ hoặc peak bộ nhớ | `lastState.terminated.reason`, memory working set, limit, log trước restart |
| Pod `Pending` với `Insufficient cpu/memory` | Scheduler chưa tìm được node đủ tài nguyên theo `requests` | Pod events, node allocatable/requested, affinity, taints |
| ReplicaSet có `FailedCreate: exceeded quota` | Admission chặn tạo Pod vì vượt quota namespace | ReplicaSet events, `ResourceQuota used/hard` |
| HPA giữ nguyên số replica khi latency tăng | Metric không phản ánh cổ chai, thiếu metric hoặc bị ràng buộc cấu hình | HPA metrics/conditions, CPU, backlog, lỗi upstream |
| Node `MemoryPressure`, Pod bị `Evicted` | Áp lực tài nguyên ở node; eviction không đồng nghĩa với OOM do container limit | Node conditions, Pod reason, mức sử dụng thực tế |
| Tăng replica nhưng lỗi DB vẫn tăng | Bottleneck nằm ở downstream; nhiều replica có thể tạo thêm kết nối/truy vấn | Pool, DB connections, query latency, queue length |

**Không suy nguyên nhân từ một metric đơn lẻ.** Ví dụ CPU Pod đo được thấp có thể do tiến trình đang chờ database; CPU throttling có thể kìm lượng CPU quan sát được; `Running` chỉ phản ánh trạng thái Pod, không bảo đảm Service đang đạt SLO.

## 2. `requests`, `limits` và khả năng lên lịch

Trong `resources` của từng container:

| Cấu hình | Vai trò chính | Khi thiếu hoặc đặt sai |
| --- | --- | --- |
| `requests.cpu` | Scheduler dùng để xét khả năng đặt Pod; là cơ sở chia sẻ CPU khi tranh chấp; HPA CPU utilization dùng làm mẫu số | Đặt thấp dễ dồn nhiều Pod lên node; thiếu có thể khiến HPA không tính được CPU utilization |
| `limits.cpu` | Giới hạn mức CPU container có thể dùng thông qua cơ chế quota của runtime | Quá thấp gây CPU throttling, tăng latency dù node còn CPU |
| `requests.memory` | Scheduler tính nhu cầu memory; ảnh hưởng QoS/eviction | Quá thấp khiến node bị đặt dày và tăng nguy cơ áp lực bộ nhớ |
| `limits.memory` | Giới hạn bộ nhớ của container qua cgroup | Vượt giới hạn có thể bị OOMKilled, không tự tăng bằng HPA ngay lập tức |
| `ephemeral-storage` request/limit | Quản lý phần lưu trữ tạm thuộc Pod/container khi môi trường hỗ trợ | Logs, `emptyDir`, file tạm có thể làm node thiếu disk và gây eviction |

CPU là tài nguyên **có thể chia sẻ theo thời gian**: quá ít CPU khiến công việc chậm lại; CPU limit có thể tạo throttling. Memory thường không thể ép giảm tức thì mà không ảnh hưởng tiến trình: khi vượt memory cgroup limit, container có thể bị kill. `requests` là **đầu vào cho scheduling và phân chia tài nguyên**, không phải cam kết rằng ứng dụng luôn nhanh hoặc node không bao giờ gặp áp lực.

Ví dụ cấu hình của một container:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: '1'
    memory: 512Mi
```

`250m` nghĩa là 0,25 CPU, `1` tương đương một CPU; `Mi` là mebibyte. Nếu Deployment có 3 replica, tổng **CPU requests** là `3 × 0,25 = 0,75` CPU và **memory requests** là `3 × 256 Mi = 768 Mi`, chưa tính sidecar/init container theo quy tắc tính effective requests/limits của Pod. Scheduler xét Pod theo nhu cầu hiệu lực và tài nguyên `allocatable` trên node; tổng capacity vật lý không đồng nghĩa tổng allocatable vì còn tài nguyên dành cho hệ thống.

### 2.1. QoS và áp lực tài nguyên

Kubernetes thường xếp Pod vào ba nhóm QoS theo CPU/memory của các container:

| QoS | Điều kiện điển hình | Hệ quả cần nhớ |
| --- | --- | --- |
| `Guaranteed` | Mỗi container có request CPU = limit CPU và request memory = limit memory | Có mức bảo vệ cao hơn trước một số tình huống eviction do áp lực node, nhưng vẫn có thể OOM nếu vượt memory limit |
| `Burstable` | Có ít nhất một request/limit CPU hoặc memory, nhưng không đạt điều kiện `Guaranteed` | Có thể tận dụng tài nguyên trống, mức bảo vệ khi eviction phụ thuộc mức dùng/request và priority |
| `BestEffort` | Không khai báo request/limit CPU và memory cho các container | Dễ bị ảnh hưởng khi node thiếu tài nguyên |

QoS không phải thứ tự eviction tuyệt đối trong mọi hoàn cảnh: kubelet còn xét usage vượt requests, Pod priority và loại áp lực. Không dùng QoS như sự thay thế cho capacity planning, readiness hay giám sát.

### 2.2. Chọn giá trị theo dữ liệu

Đo usage theo giờ bình thường, giờ cao điểm, rolling update và tải bất thường. Chọn CPU request phản ánh nhu cầu đủ để scheduler bố trí hợp lý; đo throttling để đánh giá CPU limit. Chọn memory request theo working set và mức ổn định cần thiết, memory limit có dư địa cho peak hợp lệ nhưng vẫn chặn sử dụng mất kiểm soát. Với dịch vụ nhạy latency, CPU limit quá sát mức sử dụng có thể gây nghẽn; việc bỏ CPU limit cũng cần được cân nhắc cùng chính sách chia sẻ và quota của cluster, không áp dụng đại trà.

Phân biệt **usage**, **saturation** và **user impact**: CPU 80% không chắc đã xấu; p99 latency vượt SLO, queue dài hoặc lỗi tăng cho biết ứng dụng có thể không xử lý kịp. Khi dùng autoscaling, phải xem tín hiệu có đi trước lỗi đủ sớm không.

## 3. Giới hạn tài nguyên namespace bằng `LimitRange` và `ResourceQuota`

Hai cơ chế có trách nhiệm khác nhau:

- **`LimitRange`** áp dụng mặc định và ràng buộc min/max, đôi khi tỷ lệ request/limit cho container hoặc đối tượng được hỗ trợ. Nó giúp tránh Pod mới không khai báo tài nguyên hoặc khai báo lệch chính sách.
- **`ResourceQuota`** đặt mức tổng tối đa theo namespace như CPU/memory requests, CPU/memory limits, số Pod hoặc số đối tượng. Admission kiểm tra khi tạo/cập nhật tài nguyên liên quan; **quota không tự giết Pod đang chạy** chỉ vì bạn giảm ngưỡng xuống dưới mức đã sử dụng.

Ví dụ namespace `shop` đã tồn tại:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: shop-container-policy
  namespace: shop
spec:
  limits:
    - type: Container
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: '2'
        memory: 2Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: '1'
        memory: 512Mi
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shop-budget
  namespace: shop
spec:
  hard:
    requests.cpu: '6'
    requests.memory: 12Gi
    limits.cpu: '24'
    limits.memory: 24Gi
    pods: '40'
```

`LimitRange` thường thêm giá trị mặc định khi tạo Pod, không hồi tố sửa Pod đã có. Default không có nghĩa là phù hợp mọi ứng dụng: sidecar, worker nền hoặc Job có thể cần resource profile riêng. Nếu namespace có quota cho CPU/memory thì yêu cầu Pod khai báo các resource tương ứng có thể được đáp ứng qua default của `LimitRange`; nếu cả hai cấu hình không khớp, Pod vẫn bị admission từ chối.

Giới hạn `requests.cpu: 6` là **ngân sách tổng** cho namespace chứ không phải mức CPU tối đa một Pod được chạy. Ví dụ những workload khác đã dùng 2 CPU requests, phần còn lại dành cho Deployment `orders` chỉ còn 4 CPU requests. Nếu mỗi replica của `orders` yêu cầu `250m`, tối đa `4 / 0,25 = 16` replica mới phù hợp ngân sách requests, dù HPA được cấu hình `maxReplicas: 20`. Các quota khác (memory, limits, pods) và Pod tăng thêm khi rollout có thể đưa ngưỡng thực tế xuống thấp hơn.

Kiểm tra chính sách và mức sử dụng:

```bash
kubectl -n shop get limitrange,resourcequota
kubectl -n shop describe limitrange shop-container-policy
kubectl -n shop describe resourcequota shop-budget
kubectl -n shop get events --sort-by=.lastTimestamp
```

Trong `describe resourcequota`, so `Used` với `Hard` cho **từng loại tài nguyên**. Lỗi `exceeded quota` xuất hiện ở sự kiện ReplicaSet hoặc controller tạo Pod: khi admission từ chối tạo Pod, có thể **không tồn tại Pod mới** để xem bằng `kubectl describe pod`. Cần kiểm tra ReplicaSet và event của namespace. Không tăng quota tùy ý nếu cluster không còn năng lực node hoặc cần bảo vệ các nhóm khác.

## 4. Cấu hình Deployment có khả năng chịu tải và cập nhật an toàn

Ví dụ một Deployment dùng CPU/memory requests/limits cụ thể, ba replica và probe phù hợp với endpoint của ứng dụng. `registry.example.com/orders:v1` là image minh họa, cần thay bằng image thật; `/ready` và `/live` cũng phải được ứng dụng triển khai tương ứng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders
          image: registry.example.com/orders:v1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: '1'
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

- `readinessProbe` cho biết Pod đã sẵn sàng **nhận request mới** qua Service chưa. Một Pod được tạo thêm nhưng vẫn chưa ready chưa tăng năng lực phục vụ thực tế.
- `startupProbe` giúp ứng dụng khởi động chậm có thời gian trước khi liveness/readiness bắt đầu đánh giá theo cơ chế startup probe.
- `livenessProbe` chỉ nên phát hiện tình trạng ứng dụng kẹt/hỏng không tự phục hồi. Nếu liveness thất bại chỉ vì tải cao, restart liên tục có thể làm thiếu năng lực nghiêm trọng hơn.
- `maxSurge: 1` cho phép có thêm tối đa một Pod trong rollout, còn `maxUnavailable: 0` nhằm giữ số replica khả dụng trong lúc thay thế. Phải dự trù **quota và node cho Pod surge**, nếu không rollout có thể đứng chờ.
- `terminationGracePeriodSeconds` tạo khoảng thời gian để kết thúc request; ứng dụng cần chủ động ngừng nhận việc và xử lý tín hiệu `SIGTERM` đúng cách. Cần xem hành vi drain của proxy và endpoint trong hệ thống cụ thể, không giả định traffic ngừng tức thời.

Mục tiêu availability còn phụ thuộc các replica có trải trên nhiều node/zone hay không. Với hệ thống nhiều node, có thể cân nhắc `topologySpreadConstraints` hoặc Pod anti-affinity và đặt `PodDisruptionBudget` phù hợp. Quy tắc phân tán quá chặt có thể khiến Pod `Pending` khi cluster nhỏ hoặc mất một zone; cần kiểm thử với topology thật.

Ví dụ PDB cho ba replica:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-pdb
  namespace: shop
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders
```

PDB hạn chế **eviction tự nguyện thông qua Eviction API**, ví dụ khi `kubectl drain`. Nó không bảo đảm chặn Pod chết do lỗi node, OOM hoặc mọi hình thức xóa Pod; cũng **không phải cơ chế giới hạn cách Deployment thực hiện rolling update**, vì rolling update dùng chính chiến lược Deployment. Trong trường hợp replica còn quá ít, một PDB quá chặt còn có thể làm việc bảo trì node bị kẹt.

## 5. HPA: mở rộng theo nhu cầu của Pod

**Horizontal Pod Autoscaler (HPA)** thay đổi số replica của workload hỗ trợ scale subresource dựa trên metrics. HPA thường dùng CPU/memory do Metrics Server cung cấp; với custom/external metrics cần thêm adapter và hệ quan sát thích hợp. HPA không tự làm node có thêm CPU/RAM và không nhận biết độ trễ người dùng nếu bạn chỉ cấu hình CPU metric.

Với chỉ số sử dụng CPU theo tỷ lệ requests, mô hình đơn giản là:

\[
N_{\mathrm{new}} = \left\lceil N_{\mathrm{current}} \times \frac{U_{\mathrm{current}}}{U_{\mathrm{target}}} \right\rceil
\]

Ví dụ có 3 replica, CPU utilization trung bình là 140% so với `requests.cpu`, target 70% thì tính lý tưởng `ceil(3 × 140 / 70) = 6` replica. Đây là phép tính **minh họa**: HPA thực tế còn xét tolerance, Pod chưa ready, thiếu metrics, giới hạn `minReplicas/maxReplicas` và chính sách scale up/down. `140%` không có nghĩa dùng quá giới hạn CPU; nó là tỷ lệ so với **request** 250m (trung bình khoảng 350m nếu sử dụng thực là 140%).

Ví dụ HPA cho Deployment trên:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-hpa
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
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
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
```

Phần `behavior` là ví dụ về kiểm soát tốc độ thay đổi replica: cho phép scale up phản ứng tương đối nhanh, scale down có cửa sổ ổn định để giảm dao động khi traffic xuống. Giá trị thật cần thử theo thời gian khởi động Pod, biến động traffic và chi phí. Nếu HPA quản lý `orders`, không nên liên tục chạy `kubectl scale deployment/orders ...` hoặc để một bộ điều khiển khác cùng tranh quyền điều chỉnh replica; cần có một nguồn quản lý scale rõ ràng.

### 5.1. Những điều kiện để HPA hoạt động

1. Có metrics pipeline hoạt động và metric đúng đối tượng; kiểm tra `kubectl top` và HPA status. `kubectl top` là ảnh chụp tức thời, không thay thế biểu đồ theo thời gian.
2. Với CPU utilization, các container được tính phải có `requests.cpu` phù hợp; thiếu requests có thể khiến HPA không xác định được tỷ lệ.
3. Metric cần phản ánh giới hạn thực. CPU phù hợp hơn cho tác vụ thực sự CPU-bound; worker đọc queue nên thường quan sát backlog hoặc tốc độ xử lý; API phụ thuộc DB cần đo pool, saturation, latency và lỗi downstream.
4. `maxReplicas` phải đủ và quota/node phải có chỗ cho scale cũng như surge; giá trị max cao chỉ là **trần mong muốn**, không bảo đảm Pod được tạo hoặc ready.
5. HPA, scheduler, image pull, startup probe và readiness đều có độ trễ. Tăng đột biến trong vài giây có thể xảy ra trước khi replica mới phục vụ.

Kiểm tra trạng thái:

```bash
kubectl -n shop get hpa orders-hpa
kubectl -n shop describe hpa orders-hpa
kubectl -n shop top pod --containers
kubectl top nodes
kubectl -n shop get deploy orders
kubectl -n shop get pods -l app=orders -o wide
```

Trong `describe hpa`, đọc `Metrics`, `Targets`, `Conditions`, `Events`, số replica hiện tại và replica mục tiêu. Nếu metric hiển thị `<unknown>`, kiểm tra Metrics Server/adapter, resource requests và RBAC của pipeline metrics. Nếu HPA mong muốn nhiều replica hơn nhưng Deployment không đạt, kiểm tra ReplicaSet admission, Pod `Pending`, số node và readiness thay vì chỉ tiếp tục tăng `maxReplicas`.

### 5.2. Không chọn metric sai với cổ chai

Giả sử DB đã đạt giới hạn kết nối, API timeout nhưng CPU từng Pod chỉ 30% requests. HPA CPU với target 70% có thể không scale up, dù người dùng đang gặp lỗi. Ngay cả khi buộc tăng Pod, số kết nối/truy vấn tới DB có thể tăng và làm DB tệ hơn. Cách xử lý đúng có thể là tối ưu truy vấn, giới hạn concurrency, giảm queue inflow, tăng năng lực downstream hoặc scale theo metric tương ứng sau khi đã kiểm chứng tác động.

Ngược lại, nếu ứng dụng bị CPU throttling vì `limits.cpu` quá thấp, số CPU quan sát được cũng có thể không phản ánh đầy đủ nhu cầu. Điều chỉnh requests/limits theo đo đạc trước hoặc đồng thời với chiến lược HPA; không dùng autoscaler để che giấu cấu hình tài nguyên sai.

## 6. VPA, mở rộng node và các tầng giới hạn độc lập

| Cơ chế | Điều chỉnh | Giúp giải quyết | Không tự giải quyết |
| --- | --- | --- | --- |
| HPA | Số replica Pod | Tăng năng lực ngang nếu workload có thể nhân bản | Thiếu node, quota, DB quá tải, request quá lớn cho một Pod |
| VPA (cần cài thành phần tương ứng) | Khuyến nghị hoặc cập nhật requests/limits | Right-size tài nguyên của container | Spike tức thời; việc cập nhật có thể gây gián đoạn tùy chế độ/cách triển khai |
| Cluster Autoscaler hoặc node provisioner tương đương | Số lượng/kích cỡ node theo khả năng nền tảng | Bổ sung chỗ cho Pod không lên lịch được | Tăng replica ứng dụng, quota namespace, cấu hình Pod không phù hợp |
| Rate limit, queue, backpressure | Lượng công việc được nhận hoặc xử lý đồng thời | Giảm overload trước khi hệ thống kiệt tài nguyên | Tự tạo thêm capacity dài hạn |

VPA là thành phần bổ sung, không mặc định có sẵn trong mọi cluster. Nếu VPA tự cập nhật CPU/memory requests trong khi HPA dựa vào **CPU utilization theo requests** của cùng workload, hai vòng điều khiển có thể tác động lẫn nhau. Có thể dùng VPA ở chế độ chỉ đề xuất để đo/điều chỉnh thủ công, hoặc thiết kế HPA với metric khác và đánh giá kỹ cách phối hợp trước khi tự động hóa.

Node autoscaling phản ứng chủ yếu khi Pod mới **không thể được scheduler đặt lên node hiện có** theo các ràng buộc. Nó phụ thuộc giới hạn node pool, loại instance, quota cloud, thời gian cấp máy, IP/pod density, affinity, topology và taints/tolerations. Nếu Pod yêu cầu 16 CPU trên một node pool chỉ có node allocatable 8 CPU, thêm nhiều node cùng loại **không giúp Pod đó đặt được**; phải chỉnh workload hoặc bổ sung loại node phù hợp.

Ví dụ chuỗi khi traffic tăng:

```text
CPU/queue tăng -> HPA tăng desired replicas
                 |
                 v
         ReplicaSet tạo Pod
              /       \
       Admission OK   Quota vượt -> FailedCreate
            |
            v
       Scheduler đặt Pod
          /        \
    Có tài nguyên   Không đủ -> Pending
        |                      |
        v                      v
   Pod khởi động      Node autoscaler (nếu có)
        |                      |
        +-----------+----------+
                    v
          Ready -> nhận lưu lượng
```

Muốn chịu được đỉnh tải nhanh, cần **headroom ở Pod và node**, hoặc cơ chế bảo vệ trước khi scale kịp. HPA không phải bộ chặn tải tức thời; việc tạo Pod còn có thể kéo theo image pull, mount volume, khởi tạo kết nối và warm-up cache.

## 7. Chống quá tải ở tầng ứng dụng và điểm vào

Mở rộng năng lực có giới hạn; ứng dụng phải có cách **từ chối hoặc trì hoãn công việc một cách kiểm soát** khi vượt năng lực an toàn.

| Kỹ thuật | Cách ứng dụng | Lưu ý vận hành |
| --- | --- | --- |
| Rate limiting | Giới hạn request theo tenant, token, IP hoặc route tại API gateway/ingress/app | Xác định đối tượng và công bằng; có thể dùng `429` và `Retry-After` phù hợp |
| Concurrency limit/bulkhead | Giới hạn số request đồng thời hoặc kết nối DB cho mỗi instance/nhóm chức năng | Tránh một endpoint chậm chiếm toàn bộ worker pool |
| Queue và backpressure | Producer đưa việc vào queue có giới hạn; consumer xử lý theo năng lực, có thể scale theo backlog | Theo dõi queue age, tốc độ vào/ra, dead-letter; queue không được phình vô hạn |
| Timeout và circuit breaker | Cắt request mắc kẹt ở dependency, tránh chiếm thread/kết nối quá lâu | Timeout phải phù hợp end-to-end deadline, có kiểm soát phục hồi |
| Retry có giới hạn | Exponential backoff với jitter cho lỗi tạm thời | Chỉ retry thao tác an toàn/idempotent khi cần; tránh khuếch đại lưu lượng lúc downstream lỗi |
| Load shedding | Từ chối công việc ưu tiên thấp khi bão hòa, giữ lõi quan trọng | Dùng status/metric rõ ràng; tránh trả `200` cho yêu cầu chưa được xử lý |

Tại thời điểm overload, thứ tự hành động thường hữu ích là: giảm tải dư thừa/đắt đỏ → giữ request quan trọng → xử lý bottleneck → bổ sung năng lực khi đã chắc rằng nó cải thiện throughput. Việc tăng số Pod API trong khi downstream không thể xử lý thêm có thể làm tăng số timeout, kết nối bị treo và retry storm.

**Readiness và liveness cần phản ánh đúng mục đích.** Không biến liveness thành ngưỡng CPU vì sẽ tạo restart storm. Readiness có thể chuyển trạng thái khi Pod thực sự không còn khả năng phục vụ, nhưng nếu mọi Pod cùng đánh fail vì một dependency dùng chung thì toàn bộ endpoint của Service có thể biến mất. Thiết kế graceful degradation và giới hạn concurrency thường đáng tin cậy hơn việc chỉ dựa vào probe.

## 8. Runbook chẩn đoán bốn tình huống phổ biến

Trước tiên cố định **cluster context, namespace, thời điểm, workload và phiên bản image** đang gặp lỗi. So sánh với lúc bình thường và thời điểm rollout/scale. Các lệnh sau chỉ quan sát:

```bash
kubectl config current-context
kubectl -n shop get deploy,rs,hpa,pods -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
kubectl -n shop describe resourcequota shop-budget
kubectl -n shop describe hpa orders-hpa
kubectl -n shop top pod --containers
kubectl top nodes
```

### 8.1. CPU throttling, latency tăng dù Pod vẫn Running

Xem `container_cpu_usage_seconds_total` theo thời gian, cùng chỉ số throttling của runtime/Prometheus (ví dụ `container_cpu_cfs_throttled_periods_total` và `container_cpu_cfs_periods_total` khi môi trường cung cấp). Đối chiếu p95/p99 latency, CPU request và CPU limit. Nếu tỷ lệ throttling cao cùng latency xấu, thử tối ưu xử lý, điều chỉnh CPU limit/request có kiểm soát, hoặc scale theo metric thực sự phản ánh nhu cầu. Đừng coi một con số throttling không có ngữ cảnh là bằng chứng duy nhất.

### 8.2. Container OOMKilled hoặc Pod bị Evicted

```bash
kubectl -n shop describe pod <pod-name>
kubectl -n shop get pod <pod-name> -o yaml
kubectl -n shop logs <pod-name> -c orders --previous
kubectl describe node <node-name>
```

Đọc `lastState.terminated.reason`, exit code, `Events`, `memory limits`, memory time series và node conditions. `OOMKilled` thường liên quan giới hạn cgroup của container, còn `Evicted` thường là kubelet thu hồi Pod vì áp lực tài nguyên node (hoặc lý do eviction khác). `--previous` có thể không còn log nếu container trước không tồn tại hoặc dữ liệu đã bị dọn. Điều chỉnh memory limit mà không tìm memory leak, cache không giới hạn hoặc traffic pattern có thể chỉ trì hoãn sự cố.

### 8.3. HPA muốn 20 replica nhưng chỉ có 16 Pod được tạo

```bash
kubectl -n shop describe hpa orders-hpa
kubectl -n shop get rs -l app=orders
kubectl -n shop describe rs <replicaset-name>
kubectl -n shop describe resourcequota shop-budget
```

Nếu events cho thấy `FailedCreate` vì quota CPU requests, kiểm tra budget còn lại và tổng requests của replica dự kiến. Với ví dụ ở mục 3, 2 CPU requests đã dùng bởi workload khác, quota tổng 6 CPU và mỗi Pod `orders` yêu cầu 250m thì chỉ còn ngân sách requests cho 16 replica `orders`. Muốn HPA đạt 20, phải dự trù thêm ít nhất **1 CPU requests** trong phần ngân sách hiện dùng, cộng thêm headroom cho rolling update và các quota khác. Chỉ tăng `maxReplicas` sẽ không thay đổi admission quota.

Nếu sự kiện thay vào đó cho thấy Pod đã tạo nhưng `Pending: Insufficient cpu`, đường xử lý là node capacity/scheduling, không phải tăng quota. Hai lỗi này xuất hiện ở **hai giai đoạn khác nhau**.

### 8.4. Pod Pending, autoscaler không thêm được node

```bash
kubectl -n shop get pods -l app=orders -o wide
kubectl -n shop describe pod <pending-pod-name>
kubectl get nodes -o wide
kubectl describe node <node-name>
```

Đọc sự kiện `FailedScheduling`, so Pod requests với allocatable từng node, taints/tolerations, affinity, topology spread, volume zone và số Pod tối đa mỗi node. Sau đó xem status/logs của **node autoscaler cụ thể mà cluster đã cài** và các giới hạn node pool/cloud. Không mặc định thiếu CPU là nguyên nhân nếu Pod bị ràng buộc zone, thiếu IP, volume hoặc yêu cầu cấu hình mà node pool không đáp ứng.

## 9. Tính trước năng lực và thời gian phản ứng

Một cách ước lượng sơ bộ cho dịch vụ có tải tương đối đồng đều:

\[
N_{\mathrm{serve}} = \left\lceil \frac{RPS_{\mathrm{peak}}}{RPS_{\mathrm{safePerPod}} \times f_{\mathrm{target}}} \right\rceil
\]

Ví dụ load test cho thấy một Pod có thể xử lý **250 request/giây** mà vẫn đạt ngưỡng latency/error SLO trong điều kiện phù hợp. Với đỉnh **1.200 request/giây** và chỉ muốn khai thác **70%** mức đó để giữ headroom, số Pod phục vụ ước tính là `ceil(1200 / (250 × 0,70)) = 7`. Nếu yêu cầu vẫn xử lý được tải khi mất một Pod, cần xem xét **ít nhất 8 Pod** trong giả định công suất mỗi Pod như trên, rồi kiểm thử thực tế khi mất node/zone và khi downstream thay đổi. Đây là phép tính hướng dẫn, không phải bảo đảm throughput.

Với 8 Pod của ví dụ, tổng yêu cầu tối thiểu theo requests là **2 CPU và 2 GiB memory** cho container `orders` (chưa tính sidecar, DaemonSet, hệ thống, surge). Nhưng scheduler có thể cần thêm node tùy phân bố requests và topology. Nếu đặt `minReplicas: 3`, khi đỉnh đến đột ngột từ 3 replica, phải tính **thời gian phát hiện metric + HPA reconcile + scheduling + provisioning node + image pull + startup/readiness**; có thể đã vượt SLO trước khi đạt 8 replica. Đối với traffic có lịch và spike nhanh, cân nhắc tăng mức nền hoặc pre-scale có kế hoạch.

Kiểm tra thêm giới hạn **các tầng dùng chung**: database, cache, message broker, external API rate limit, storage IOPS, network và số kết nối tối đa. Capacity của một request không cố định: kích thước payload, cache hit/miss, tỷ lệ đọc/ghi và mix endpoint có thể thay đổi đáng kể.

### 9.1. Ngân sách tài nguyên khi rollout và khôi phục

Nếu HPA đang giữ 8 replica và Deployment cho phép `maxSurge: 1`, một đợt cập nhật có thể cần khả năng tạo **9 Pod** trong thời gian chuyển tiếp. Với mỗi Pod request 250m/256Mi, phần request của riêng workload ở thời điểm surge là **2,25 CPU và 2304 MiB (2,25 GiB)**. Ngoài quota còn cần node trống để Pod mới ready trước khi Pod cũ bị rút. Với PDB và yêu cầu phân tán giữa nhiều node/zone, tính cả trường hợp một node bị drain hoặc mất đột ngột; trạng thái 8 replica mong muốn có thể chỉ còn 7 available tạm thời.

## 10. Kiểm thử và vận hành an toàn

Một kế hoạch xác nhận thay đổi nên gắn với **SLO người dùng**, thay vì chỉ xem HPA scale lên thành công:

1. **Đặt tiêu chí:** xác định p95/p99 latency, error rate, throughput, mức backlog, giới hạn DB, CPU throttling, memory usage và thời gian khôi phục chấp nhận được.
2. **Đo baseline:** ghi lại requests/limits, quota, số Pod ready, node allocatable, metrics lúc tải thường và lúc cao điểm.
3. **Load test có kiểm soát:** thử ramp-up, spike, soak test và trạng thái mất một replica/node trên môi trường được phép thử; quan sát cả lúc scale lên và xuống.
4. **Xác minh vòng điều khiển:** xem HPA target/conditions, desired vs ready replicas, ReplicaSet events, Pending pods, node autoscaling và thời gian từ load spike tới Pod ready.
5. **Xác minh bảo vệ:** kích hoạt rate limit/queue/concurrency có kiểm soát, kiểm tra phản hồi khi quá tải và việc client retry không làm tăng đỉnh tải.
6. **Triển khai an toàn:** ghi thay đổi vào nguồn cấu hình được quản lý (ví dụ GitOps), rollout tăng dần/canary khi có thể, theo dõi SLO, giữ phương án rollback và tránh thay đồng thời quá nhiều tham số.

Thay đổi quota, LimitRange hoặc HPA trên production có thể ảnh hưởng các workload khác trong namespace. Trước khi giảm requests/limits hoặc siết quota, tính cả Pod phụ trợ, Job định kỳ, rollout surge và headroom cho sự cố. Không vô hiệu hóa health checks, xóa PDB, nâng limit vô hạn hay mở rộng node pool bừa bãi chỉ để giải quyết thông báo lỗi tức thời.

### Câu hỏi tự luyện tập

1. Một Deployment có 6 replica, mỗi Pod request 300m CPU và limit 600m. HPA CPU target 60%, utilization trung bình 90%. Số replica lý tưởng theo công thức HPA là bao nhiêu? Yếu tố nào khiến số thực tế khác kết quả đó?
2. Quota namespace còn trống 1 CPU requests. Mỗi Pod mới request 250m CPU, nhưng Deployment cần thay 5 Pod với `maxSurge: 2`. Việc rollout có thể gặp giới hạn nào và cần kiểm tra ở đâu?
3. Khi tăng từ 4 lên 12 replica nhưng latency DB tăng mạnh, vì sao việc tiếp tục tăng `maxReplicas` có thể gây hại? Bạn sẽ đo và bảo vệ cổ chai bằng những cơ chế nào?
4. Tại sao `OOMKilled` và `Evicted` cần hai hướng chẩn đoán khác nhau, dù cả hai đều dẫn tới Pod/Container không phục vụ?
5. PDB `minAvailable: 2` của Deployment 3 replica có giúp bảo vệ khi node drain không? Nó có chặn mọi kiểu gián đoạn và mọi rolling update không?

**Tiêu chí hoàn thành:** workload có mức requests/limits dựa trên đo đạc, quota và node có headroom cho scale/rollout, HPA dùng metric đúng cổ chai, lớp tiếp nhận có backpressure/rate limit, và kịch bản thử tải chứng minh được SLO khi traffic thay đổi hoặc một phần năng lực bị gián đoạn. Chống quá tải trong Kubernetes là phối hợp admission, scheduling, autoscaling và cơ chế tự bảo vệ của ứng dụng; không thể gói gọn vào một giá trị `maxReplicas`.
