# Resource metrics API và vai trò Metrics Server như thành phần bổ trợ

> **Chương: Tự động mở rộng.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Trọng tâm bài này là **Resource Metrics API** (`metrics.k8s.io`) và **Metrics Server**: dữ liệu CPU/RAM tới từ đâu, vì sao Metrics Server là **thành phần bổ trợ cần triển khai hoặc được nền tảng cung cấp**, và làm thế nào dữ liệu đó đi vào quyết định của **Horizontal Pod Autoscaler (HPA)**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích đúng vai trò của Metrics Server, kubelet, Kubernetes API aggregation và API group `metrics.k8s.io`.
2. Phân biệt **Metric API cung cấp dữ liệu** với **HPA controller ra quyết định thay đổi replica** và scheduler đặt Pod lên node.
3. Đọc dữ liệu từ `kubectl top nodes/pods` và endpoint API `metrics.k8s.io/v1beta1`; phân biệt CPU dùng đơn vị core/millicore và memory dùng byte/MiB.
4. Hiểu CPU **utilization theo `requests.cpu`** và công thức HPA khi chọn `averageUtilization`; không nhầm CPU request, limit và usage.
5. Phân biệt **Resource metrics** với **Custom Metrics API**, **External Metrics API**, Prometheus và hệ thống quan sát dài hạn.
6. Nhận diện vì sao thiếu Metrics Server hoặc APIService lỗi khiến `kubectl top` thất bại và HPA resource metrics không tính được mức sử dụng.
7. Triển khai trên **cluster lab đã có Metrics Server** một Deployment/Service và HPA `autoscaling/v2` sử dụng CPU resource metric; kiểm tra và dọn đúng tài nguyên.
8. Chẩn đoán đường dữ liệu từ kubelet đến Metrics Server, APIService đến API server, RBAC đến client, rồi HPA events/conditions; tránh giải pháp thiếu an toàn như tắt kiểm tra TLS.

## 1. Bài toán autoscaling cần một nguồn số liệu

Ví dụ Deployment `api-web` có ba replica. Khi lưu lượng tăng, mỗi Pod sử dụng nhiều CPU hơn và hệ thống muốn tăng replica để chia tải. HPA cần **số đo CPU thực tế của các Pod**, cùng thông tin CPU request, để so với một ngưỡng mục tiêu.

Có ba câu hỏi tách biệt:

- **Ai cung cấp số đo CPU/RAM của Pod?** → kubelet ghi nhận usage; Metrics Server thu thập và công bố **Resource Metrics API**.
- **Ai quyết định scale lên/xuống?** → **Horizontal Pod Autoscaler controller** chạy trong control plane (thường thuộc `kube-controller-manager`), tính toán số replica mong muốn dựa trên metrics và chính sách HPA.
- **Ai tạo/chạy Pod mới, rồi đặt chúng lên node?** → HPA thay đổi `scale` của Deployment hoặc workload hỗ trợ; Deployment/ReplicaSet tạo Pod, scheduler chọn node; **Cluster Autoscaler/node provisioner**, nếu có, mới xử lý nhu cầu thêm node.

**Điểm quan trọng:** Metrics Server **không phải HPA**, không phải một controller thay đổi `replicas`, không phải scheduler và cũng không tự thêm node. Nó cung cấp dữ liệu sử dụng tài nguyên cho những thành phần cần sử dụng dữ liệu đó.

```mermaid
flowchart LR
    K["Kubelet trên từng node<br/>CPU/memory stats"] -->|"scrape qua API bảo mật"| MS["Metrics Server<br/>add-on trong cluster"]
    MS -->|"metrics.k8s.io API<br/>qua API aggregation"| API["Kubernetes API server"]
    API --> TOP["kubectl top"]
    API --> HPA["HPA controller"]
    HPA -->|"điều chỉnh Scale subresource"| DEP["Deployment / StatefulSet<br/>desired replicas"]
    DEP --> RS["Controller tạo/xóa Pod"]
    RS --> SCH["Scheduler đặt Pod lên node"]
```

Sơ đồ là **luồng điều khiển và dữ liệu quan sát**, không phải luồng HTTP request của ứng dụng. HPA dựa vào dữ liệu gần thời gian thực nhưng các bước đo → lấy metrics → điều chỉnh replica → tạo Pod → Pod Ready đều **bất đồng bộ**.

### 1.1 Vì sao không tự lấy CPU từ đối tượng Pod?

Đối tượng Pod thường có:

- `spec.containers[].resources.requests/limits`: **khai báo ngân sách**, không phải CPU/RAM đang dùng.
- `status.phase`, `containerStatuses` và readiness: trạng thái vòng đời, không phải tốc độ CPU đang tiêu thụ.
- `metadata.labels` và ownerReferences: danh tính workload.
- Node placement: Pod đang ở node nào.

Một Pod có `limits.cpu: 500m` không nghĩa là nó **đang sử dụng 500m**. Resource Metrics API bổ sung **observed usage** để `kubectl top` và HPA biết workload thực tế đang tiêu thụ tài nguyên đến mức nào.

## 2. Resource Metrics API là gì?

Resource Metrics API thường có API group:

```text
metrics.k8s.io
```

Trong nhiều Kubernetes cluster hiện nay, version được phục vụ là:

```text
metrics.k8s.io/v1beta1
```

Tài nguyên được công bố phổ biến:

- **`NodeMetrics`**: usage CPU/RAM của từng node.
- **`PodMetrics`**: usage CPU/RAM của từng container trong Pod, kèm thông tin Pod/timestamp/window.

Đây là API **tách biệt** với `v1/Pod`, `v1/Node` và `autoscaling/v2/HorizontalPodAutoscaler`. Version `v1beta1` ở đây là version của **resource metrics endpoint**, **không** có nghĩa manifest HPA cũng phải dùng `v1beta1`.

### 2.1 Hai kiểu dữ liệu mẫu

**PodMetrics** (chỉ minh họa, không phải dữ liệu thật của cluster):

```yaml
apiVersion: metrics.k8s.io/v1beta1
kind: PodMetrics
metadata:
  name: api-web-abc123
  namespace: metrics-hpa-lab
timestamp: "2026-11-29T02:00:00Z"
window: 15s
containers:
  - name: web
    usage:
      cpu: 125m
      memory: 82Mi
```

**NodeMetrics** (chỉ minh họa):

```yaml
apiVersion: metrics.k8s.io/v1beta1
kind: NodeMetrics
metadata:
  name: worker-a
timestamp: "2026-11-29T02:00:00Z"
window: 15s
usage:
  cpu: 1250m
  memory: 6144Mi
```

Giải thích:

| Field | Ý nghĩa | Điều không nên suy ra |
|---|---|---|
| `timestamp` | Mốc thời gian của quan sát sử dụng tài nguyên. | Dữ liệu được cập nhật tức thời đến từng mili giây. |
| `window` | Khoảng thời gian dùng để diễn giải tốc độ sử dụng CPU. | Một mẫu duy nhất đủ để kết luận xu hướng lâu dài. |
| `usage.cpu` | CPU usage dưới dạng lượng CPU (core/millicore), thường là **tốc độ tiêu thụ trung bình** trong cửa sổ đo. | Phần trăm CPU limit hoặc CPU request đã dùng. |
| `usage.memory` | Chỉ số sử dụng bộ nhớ, thường là **working set** theo metrics pipeline. | Tổng byte của mọi file, RSS thuần, heap ứng dụng hoặc memory limit. |
| `containers[]` | CPU/RAM từng container trong một Pod. | Chỉ có container ứng dụng; sidecar có thể nằm trong tổng metric. |

**Đừng sao chép timestamp/giá trị trong ví dụ để suy luận về cluster thực**. Kích thước cửa sổ, độ mới, dữ liệu cgroup và cách pipeline xử lý memory phụ thuộc môi trường và phiên bản.

### 2.2 CPU: core, millicore và phần trăm

Các cách ghi tương đương:

- `1000m` CPU ≈ **1 CPU core**.
- `250m` CPU ≈ **0,25 CPU core**.
- `50m` CPU ≈ **0,05 CPU core**.

**CPU usage** (ví dụ `150m`) là quan sát hoạt động. **CPU request** (ví dụ `200m`) là tham số dành cho scheduling và, trong HPA CPU utilization, là **mẫu số**. **CPU limit** (ví dụ `500m`) là ranh giới thực thi/chế độ throttling nếu được cấu hình; không phải mẫu số của HPA `averageUtilization`.

Ví dụ:

```text
Pod được cấu hình:
  requests.cpu = 200m
  limits.cpu   = 500m

Quan sát Metrics Server:
  usage.cpu    = 150m

HPA CPU utilization so với request:
  150m / 200m × 100% = 75%

Không phải:
  150m / 500m × 100% = 30%
```

Nếu chọn HPA target CPU utilization 60%, quan sát 75% gợi ý cần tăng replica, tùy số Pod được tính, tolerance, missing metrics và quy tắc ổn định.

### 2.3 Memory: không nên coi như CPU

Memory không phải một “tốc độ tiêu thụ” tương đương CPU. Metrics thường phản ánh **working set memory** tại mốc quan sát, không thể suy ra trực tiếp:

- có bao nhiêu bộ nhớ có thể được reclaim;
- heap Java đang giữ bao nhiêu object;
- ứng dụng sắp OOM hay không;
- container có đủ RAM để chịu lưu lượng đột biến không.

HPA cũng có thể scale theo memory usage, nhưng **tăng replica không nhất thiết giảm lượng memory mỗi Pod** nếu ứng dụng giữ cache/heap cố định hoặc gặp memory leak. CPU là tín hiệu dễ dùng để bắt đầu học HPA, còn memory cần workload-specific profiling.

### 2.4 Những metric không nằm trong Resource Metrics API chuẩn

Resource Metrics API phục vụ **CPU và memory** để autoscaling cơ bản. Nó **không** mặc nhiên cung cấp:

- RPS/QPS, độ dài queue, HTTP latency, error rate;
- số kết nối đang mở, Kafka consumer lag, DB pool wait time;
- sử dụng disk I/O, filesystem dung lượng, network throughput;
- lịch sử metrics nhiều ngày, histogram, distributed tracing;
- business metric như đơn hàng mỗi giây;
- thời gian lưu log, alert và báo cáo SLO.

Với những nhu cầu đó, dùng hệ thống monitoring/telemetry và adapter cho custom/external metrics nếu muốn HPA scale theo dữ liệu khác.

## 3. Metrics Server hoạt động như thế nào?

**Metrics Server** là một thành phần bổ trợ (*cluster add-on*) được triển khai thêm hoặc được managed Kubernetes provider cung cấp. Nó triển khai Resource Metrics API cho cluster, thu CPU/RAM từ kubelet rồi phục vụ qua lớp **Kubernetes API aggregation**.

### 3.1 Chuỗi dữ liệu thực

```mermaid
sequenceDiagram
    participant L as Kubelet trên node
    participant M as Metrics Server
    participant A as API server + aggregator
    participant U as kubectl top
    participant H as HPA controller
    M->>L: HTTPS lấy resource metrics
    L-->>M: Số liệu CPU/memory Pod, container, node
    U->>A: GET metrics.k8s.io/v1beta1
    A->>M: Proxy request tới APIService backend
    M-->>A: NodeMetrics/PodMetrics
    A-->>U: Hiển thị bảng CPU/RAM
    H->>A: Đọc resource metrics Pod
    A->>M: API aggregation request
    M-->>A: Metrics mới nhất có sẵn
    H->>H: Tính desired replicas
    H->>A: Cập nhật Scale subresource
```

**Không có bước nào trong sơ đồ đòi Metrics Server tự gọi Deployment API để tăng replicas**. Nó chủ yếu là **bộ thu thập và phục vụ số liệu ngắn hạn**, còn HPA controller giữ logic autoscaling.

### 3.2 Kubelet là nguồn dữ liệu quan trọng

Kubelet trên từng node có thông tin sử dụng tài nguyên của container/Pod thông qua cơ chế stats của runtime/kernel. Metrics Server thường truy vấn endpoint resource metrics của kubelet, ví dụ `/metrics/resource` trên những phiên bản phù hợp; các triển khai/phiên bản cũ có thể dùng đường nguồn khác như Summary API.

Các giả định cần kiểm tra:

1. Metrics Server có thể **kết nối mạng tới kubelet** trên node, thường qua HTTPS port 10250 tùy cấu hình.
2. Metrics Server có quyền xác thực/ủy quyền phù hợp để đọc resource metrics của kubelet.
3. Kubelet có **serving certificate** phù hợp với danh tính node/địa chỉ mà Metrics Server dùng.
4. Metrics Server xác định **node address** đúng (InternalIP/Hostname hoặc loại khác được cấu hình và được node hỗ trợ).
5. Hạ tầng network (CNI, firewall, routing, policy node) cho phép đường từ Metrics Server tới kubelet.
6. Kubelet/runtime thực sự có metric CPU/RAM của các workload cần đo.

Nếu chỉ một số node không cung cấp metrics, HPA có thể thiếu dữ liệu cho các Pod chạy trên những node đó; đừng kết luận vì `Metrics Server Deployment Running` là **mọi node có metrics**.

### 3.3 API aggregation và APIService

Resource Metrics API thường được đăng ký với API server thông qua một **APIService**:

```text
v1beta1.metrics.k8s.io
```

API server nhận request tại đường:

```text
/apis/metrics.k8s.io/v1beta1/...
```

Lớp aggregation chuyển request tới Metrics Server backend tương ứng. Những thành phần thực tế gồm:

- APIService khai báo group/version và backend Service;
- Service/endpoints của Metrics Server theo chart/managed provider;
- Metrics Server Pod hoặc hệ thống controller tương đương;
- TLS giữa API aggregation và extension API server, tùy cấu hình;
- authentication/authorization phù hợp của Kubernetes API.

**APIService tồn tại chưa đủ**: nó có thể `Available=False` vì Service không có endpoint Ready, network không truy cập được, TLS/CA bundle sai hoặc Metrics Server không phản hồi.

```bash
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl describe apiservice v1beta1.metrics.k8s.io
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
```

Các lệnh chỉ đọc trên cần quyền tương ứng. Nếu APIService mang tên khác hoặc có version khác, hãy đọc API discovery trước và đối chiếu với cách provider triển khai.

### 3.4 Metrics Server không nằm sẵn ở mọi Kubernetes cluster

- Có cluster đã tích hợp sẵn Metrics Server như add-on.
- Có cluster muốn dùng HPA CPU/RAM phải **cài Metrics Server** bằng phương pháp do nền tảng phê duyệt.
- Một số cloud provider cung cấp metrics pipeline/extension API riêng; cần xác minh endpoint thực tế.
- Không phải vì khai báo `kind: HorizontalPodAutoscaler` mà Metrics Server tự được cài.
- Không phải vì có `kubectl` hoặc `kube-controller-manager` mà Resource Metrics API chắc chắn hoạt động.

**Không tự cài bằng một URL YAML tìm trên Internet vào production** khi chưa kiểm tra phiên bản Kubernetes, requirements, TLS, Pod Security, quota, network và quyền quản trị cluster.

## 4. Metrics Server khác Prometheus, adapter và monitoring thế nào?

Đây là chỗ nhiều nhóm vận hành nhầm lẫn.

| Thành phần / API | Dữ liệu chính | Dùng để làm gì | Không nên coi là |
|---|---|---|---|
| **Metrics Server** | CPU/RAM Pod và node, dữ liệu gần hiện tại. | `kubectl top`, HPA CPU/RAM, một số consumer autoscaling liên quan. | Hệ thống lưu trữ lịch sử dài hạn hoặc alerting đầy đủ. |
| **Resource Metrics API** `metrics.k8s.io` | `NodeMetrics`, `PodMetrics` CPU/RAM. | Giao diện chuẩn để đọc usage resource. | API của HPA hoặc nguồn mọi metric nghiệp vụ. |
| **HPA controller** | Đọc resource/custom/external metrics theo cấu hình. | Tính desired replica và cập nhật scale target. | Bộ thu thập metrics hoặc node autoscaler. |
| **Prometheus / OpenTelemetry metrics backend** | Time series CPU/RAM, ứng dụng, hạ tầng, histogram tùy pipeline. | Dashboard, alert, SLO, phân tích xu hướng, capacity planning. | Tự động cung cấp API `metrics.k8s.io` chỉ vì được cài. |
| **Custom Metrics API** `custom.metrics.k8s.io` | Metrics theo Kubernetes object hoặc Pods do adapter cung cấp. | HPA theo request rate/metric custom gắn object, nếu adapter hỗ trợ. | Thay cho default Resource Metrics API. |
| **External Metrics API** `external.metrics.k8s.io` | Metrics ngoài Kubernetes object, ví dụ queue backlog do adapter expose. | HPA theo tín hiệu external được adapter cung cấp. | Được Metrics Server tự triển khai theo mặc định. |
| **Metrics adapter / event-driven scaler** | Chuyển dữ liệu từ Prometheus, queue, cloud monitoring hoặc provider. | Cấp custom/external metric cho HPA hoặc tạo/điều khiển autoscaling theo hệ thống. | Core component bắt buộc trong mọi cluster. |

### 4.1 Nếu có Prometheus thì không cần Metrics Server?

**Không thể kết luận vậy.** Prometheus thu thập metrics không có nghĩa HPA đọc được từ `metrics.k8s.io`. Để HPA dùng Resource metrics thông thường, cluster cần **Resource Metrics API được cung cấp và có dữ liệu**. Có thể nhà cung cấp dùng một implementation khác Metrics Server để phục vụ API đó, nhưng một Prometheus server đơn thuần không mặc định cung cấp Resource Metrics API.

Ngược lại, việc Metrics Server đang chạy **không thể thay** Prometheus/telemetry cho:

- biểu đồ CPU 30 ngày;
- alert khi latency p95 tăng;
- phân tích memory leak, OOM lịch sử;
- latency phân tầng, error budget và SLO;
- queue depth hoặc business metric.

### 4.2 KEDA hoặc adapter có thay Metrics Server không?

Những hệ thống event-driven (ví dụ KEDA khi được cài) thường làm việc với **external/custom metrics** hoặc cơ chế scale riêng, trong khi HPA CPU/RAM cần nguồn Resource Metrics API tương ứng.

Không nên cài một scaler khác để “sửa” lỗi `kubectl top` nếu chỉ thiếu Metrics Server; hãy xác định API nào mà controller hoặc lệnh đang gọi. Nhiều cluster phối hợp **Metrics Server + Prometheus + adapter** mà không trùng chức năng.

## 5. HPA lấy CPU utilization như thế nào?

Đối với HPA `autoscaling/v2` sử dụng `type: Resource`, `name: cpu` và `target.type: Utilization`:

- HPA thu CPU usage hiện tại từ Resource Metrics API.
- Nó đọc **CPU requests** của các container trong Pod để tính utilization.
- Controller so utilization hiện tại với giá trị mục tiêu.
- Số replica đề xuất dựa trên tỷ lệ nhu cầu, sau đó chịu min/max, tolerance, stabilization, rate policies, Pod readiness/missing metrics và những quy tắc khác.

### 5.1 Công thức cơ bản

```text
desiredReplicas = ceil(
  currentReplicas * currentMetricValue / desiredMetricValue
)
```

Đây là **công thức mục tiêu cơ bản**, không đại diện toàn bộ chi tiết thuật toán HPA. Với CPU utilization, `currentMetricValue` và `desiredMetricValue` là các tỷ lệ phần trăm tương ứng.

Giả sử:

- HPA có **3 replica**.
- Mỗi Pod có tổng CPU request **200m**.
- CPU usage trung bình của mỗi Pod hiện là **150m**.
- HPA đặt `averageUtilization: 60`.

Khi tất cả Pod có cùng CPU request và metrics hợp lệ:

```text
current utilization = 150m / 200m × 100% = 75%
desired utilization = 60%

desiredReplicas = ceil(3 × 75 / 60)
                = ceil(3.75)
                = 4
```

Do đó HPA có thể đề xuất **4 replicas**, rồi còn xem giới hạn `minReplicas/maxReplicas`, tolerance, quy tắc scale up/down và tín hiệu khác. Không bảo đảm thay đổi ngay khi một sample CPU tăng.

### 5.2 Thiếu CPU requests sẽ xảy ra gì?

Với CPU `averageUtilization`, CPU requests của các container cần được xác định để tính tỷ lệ sử dụng. Nếu một container không có request và cơ chế admission không áp default phù hợp, HPA có thể **không tính được tỷ lệ CPU utilization** cho Pod/metric đó.

Ví dụ **chưa đủ** để HPA CPU utilization hoạt động ổn định:

```yaml
containers:
  - name: web
    image: nginx:1.27
    # Không có resources.requests.cpu
```

Ví dụ có request/limit:

```yaml
containers:
  - name: web
    image: nginx:1.27
    resources:
      requests:
        cpu: 200m
        memory: 128Mi
      limits:
        cpu: 500m
        memory: 256Mi
```

**Request không phải mức CPU thực tế.** Đặt request quá thấp có thể khiến CPU utilization báo 200% ngay cả khi usage tuyệt đối còn nhỏ, dẫn đến scale ngoài dự kiến. Đặt request quá cao có thể khiến scheduler khó đặt Pod mới và HPA chậm phản ứng. Sizing request cần dữ liệu đo và tiêu chí ứng dụng.

### 5.3 HPA đọc metric của Pod có nhiều container thế nào?

Resource metric ở mức Pod có thể tổng hợp usage của các container, và CPU utilization liên quan tới **requests của các container phù hợp**. Nếu sidecar chiếm CPU đáng kể, tổng Pod metric có thể tăng dù web app ít tải.

Với Kubernetes/HPA phiên bản hỗ trợ, có thể cân nhắc **ContainerResource** metric để nhắm một container cụ thể; nhưng tính năng và schema phải được kiểm tra theo cluster. Không tự suy rằng mọi HPA CPU đều bỏ qua proxy sidecar.

**Tại sao quan trọng:** sau khi thêm sidecar service mesh, CPU Pod tăng có thể kích hoạt HPA sớm hơn, trong khi RPS ứng dụng không đổi. Phải chọn metric hợp với bottleneck và đánh giá request của sidecar.

### 5.4 HPA không scale chỉ dựa trên một điểm đo

Kubernetes HPA còn có cơ chế:

- **Tolerance:** bỏ qua những chênh lệch nhỏ với mục tiêu theo cấu hình controller/version.
- **Scale-down stabilization:** giảm replica có thể được trì hoãn để tránh dao động khi metrics vừa giảm.
- **Rate limits/behavior:** giới hạn tốc độ tăng/giảm replica theo `behavior.scaleUp/scaleDown`.
- **Thiếu metric/Pod chưa Ready:** controller có cách tính bảo thủ để tránh scale không an toàn, đặc biệt với CPU startup và metric mới.
- **Nhiều metrics:** tính số replica đề xuất từ từng metric rồi chọn giá trị phù hợp (thường tối đa); lỗi khi fetch một metric có thể ngăn scale-down dù metric khác hợp lệ.
- **Không có node capacity:** HPA vẫn có thể tăng desired replicas nhưng Pod mới **Pending** do thiếu CPU/RAM hoặc ràng buộc scheduling.

**Vì vậy, `kubectl top` báo CPU cao không bảo đảm HPA sẽ tăng replica ở lần đọc kế tiếp.** Cần xem HPA spec/status/conditions/events và trạng thái Pod/Deployment.

## 6. Manifest HPA sử dụng Resource Metrics API

Dưới đây là một ví dụ HPA `autoscaling/v2`, scale Deployment `web` theo CPU:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-cpu-hpa
  namespace: metrics-hpa-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
```

Giải thích:

| Field | Vai trò |
|---|---|
| `scaleTargetRef` | Workload có `scale` subresource mà HPA quản lý; ở đây là Deployment `web`. |
| `minReplicas` | Mức replica tối thiểu. |
| `maxReplicas` | Mức tối đa; giới hạn HPA tự tăng, không phải capacity tuyệt đối của cluster. |
| `metrics[].type: Resource` | Dùng Resource metrics (CPU/memory). |
| `resource.name: cpu` | Chọn metric CPU từ resource metrics pipeline. |
| `target.averageUtilization: 60` | Mục tiêu CPU usage bằng 60% CPU **requests**, không phải 60% CPU limits. |
| `behavior.scaleUp` | Giới hạn tốc độ tăng replica theo chính sách khai báo. |
| `behavior.scaleDown` | Ổn định và giới hạn tốc độ giảm replica để tránh dao động. |

**Không chỉnh tay `Deployment.spec.replicas` liên tục khi HPA đang quản lý cùng workload.** Hai nguồn mong muốn có thể giành quyền điều chỉnh scale; thay đổi phải theo đúng mô hình GitOps/Helm và chính sách HPA. Khi cần disable HPA, làm theo runbook có rollback và mục tiêu replica rõ ràng.

### 6.1 Có thể thêm memory metric không?

Có, ví dụ trích đoạn thứ hai trong `spec.metrics`:

```yaml
- type: Resource
  resource:
    name: memory
    target:
      type: Utilization
      averageUtilization: 75
```

Nhưng việc chọn target memory cần hiểu mẫu số `requests.memory`, working set và đặc tính workload. Memory leak có thể khiến HPA tăng replica nhưng **không làm hết leak**. Đừng đặt CPU+memory tùy tiện chỉ để “scale chính xác hơn”; HPA sẽ xét nhiều tín hiệu và có thể scale theo metric đề xuất replicas lớn hơn.

### 6.2 Pod mới và số đo còn thiếu

Khi Deployment scale lên:

1. ReplicaSet tạo Pod mới, Pod có thể `Pending`/`ContainerCreating`.
2. Scheduler đặt Pod vào node.
3. Kubelet bắt đầu ghi nhận CPU/memory cho container.
4. Metrics Server thu số liệu sau chu kỳ thu thập.
5. HPA nhận metrics qua Resource Metrics API ở vòng sau.
6. Readiness/startup và các quy tắc tính metric có thể làm một số Pod tạm thời chưa được tính như Pod ổn định.

Do vậy khi vừa khởi động workload hoặc vừa scale, `kubectl top pod` có thể tạm thời báo “metrics not available”, trong khi Pod status đã Running. Điều đó **không tự chứng minh Metrics Server bị lỗi hoàn toàn**.

## 7. Lab: kiểm tra pipeline Resource Metrics và HPA CPU

> **Giới hạn an toàn:** thực hành trong namespace lab riêng `metrics-hpa-lab`. Phần đọc API có thể làm trên cluster được cấp quyền; phần tạo Deployment/HPA cần xác nhận context và quyền. Bài **không tự cài Metrics Server**. Nếu cluster chưa có Resource Metrics API, kết thúc ở phần diagnostic và yêu cầu đội platform cài/khôi phục add-on theo quy trình. Không chạy load test gây tốn chi phí hoặc áp lực node sản xuất.

### 7.1 Bước 1 — Kiểm tra Resource Metrics API sẵn sàng

Lệnh chỉ đọc:

```bash
kubectl config current-context
kubectl version
kubectl api-resources --api-group=metrics.k8s.io
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl describe apiservice v1beta1.metrics.k8s.io

kubectl top nodes
kubectl top pods -A
```

Các lệnh `-A` cần quyền toàn cluster; nếu không được cấp, chỉ xem namespace thuộc quyền:

```bash
kubectl top pods -n default
kubectl auth can-i list pods.metrics.k8s.io -n default
```

**Kỳ vọng khi pipeline khỏe:** Resource Metrics API được phục vụ, APIService có điều kiện `Available=True` theo điều kiện bình thường và `kubectl top` trả CPU/RAM cho phần lớn node/Pod đủ thời gian quan sát. `kubectl top` trống với Pod mới tạo không tự là lỗi nghiêm trọng.

**Nếu `kubectl top` lỗi:** kiểm tra lỗi là `403 Forbidden` (RBAC), `404 NotFound` (API không tồn tại), `ServiceUnavailable` (APIService/backend), timeout hay thiếu metrics của riêng Pod. Không dùng một lệnh `kubectl top` thất bại để khẳng định hạ tầng CPU đã hỏng.

### 7.2 Bước 2 — Xem Resource Metrics API thô

Nếu APIService phục vụ version `v1beta1` và bạn có quyền:

```bash
# Liệt kê resource kinds được publish:
kubectl get --raw "/apis/metrics.k8s.io/v1beta1"

# NodeMetrics của tất cả node; cần quyền phù hợp:
kubectl get --raw "/apis/metrics.k8s.io/v1beta1/nodes"

# PodMetrics trong namespace được phép, khi đã có Pod:
kubectl get --raw "/apis/metrics.k8s.io/v1beta1/namespaces/metrics-hpa-lab/pods"
```

Endpoint PodMetrics namespace lab **sẽ chưa có dữ liệu hữu ích** trước khi lab tạo Pod. Response JSON có thể là danh sách rỗng hoặc lỗi nếu namespace chưa tồn tại; đừng coi đó là bằng chứng cluster không có Metrics Server.

Khi xem response, tập trung:

- `kind: PodMetricsList` hoặc `NodeMetricsList`;
- `items[].timestamp` và `window`;
- `containers[].usage.cpu/memory` hoặc `usage` của NodeMetrics;
- tên Pod/node và namespace;
- tuổi dữ liệu, Pod còn tồn tại và đang Running/Ready.

Không xuất toàn bộ JSON của cluster vào ticket công khai nếu metadata/namespace là thông tin nội bộ nhạy cảm.

### 7.3 Bước 3 — Tạo namespace riêng (khi được phép)

```bash
kubectl get namespace metrics-hpa-lab
kubectl get resourcequota,limitrange -n metrics-hpa-lab

# LỆNH GHI, chỉ khi namespace lab chưa tồn tại và bạn được phép:
kubectl create namespace metrics-hpa-lab
```

Nếu namespace chưa tồn tại, lệnh đọc `get resourcequota,limitrange` sẽ báo NotFound; chạy lại sau khi tạo namespace. Không chạy lệnh create trên cluster đang làm production nếu chưa có sự chấp thuận.

### 7.4 Bước 4 — Deployment và Service có CPU request rõ ràng

Lưu tệp `metrics-hpa-web.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: metrics-hpa-lab
  labels:
    app.kubernetes.io/name: metrics-hpa-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: metrics-hpa-web
  template:
    metadata:
      labels:
        app: metrics-hpa-web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 200m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: metrics-hpa-lab
spec:
  type: ClusterIP
  selector:
    app: metrics-hpa-web
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

Nginx là ví dụ web đơn giản, **không bảo đảm tự sinh tải CPU đủ để kích hoạt scale-up**. Bài học này chủ yếu kiểm tra **pipeline metrics và HPA resource metric**, không yêu cầu cố tình làm nóng CPU. Production cần image có pin digest/được duyệt, runAsNonRoot/Pod Security/registry policy phù hợp; nếu cluster lab restricted không chạy được Nginx mặc định, thay image web hợp lệ và điều chỉnh cổng/probe. Không hạ security policy để chạy demo.

**Giải thích requests/limits:** mỗi Pod request CPU 200m và memory 128Mi; scheduler xét request để đặt Pod. HPA tính CPU utilization theo CPU request. CPU limit 500m là ranh giới runtime, không dùng làm mẫu số.

### 7.5 Bước 5 — Dry-run và triển khai web

```bash
kubectl apply --dry-run=server -f metrics-hpa-web.yaml
kubectl diff -f metrics-hpa-web.yaml

# LỆNH GHI chỉ trong lab:
kubectl apply -f metrics-hpa-web.yaml
kubectl rollout status deployment/web -n metrics-hpa-lab --timeout=180s

# Quan sát:
kubectl get deployment,replicasets,pods,svc -n metrics-hpa-lab -o wide
kubectl get pods -n metrics-hpa-lab -l app=metrics-hpa-web \
  -o wide --show-labels
```

Chờ Pod Running và Ready, sau đó đọc Metrics Server khi đã có chu kỳ quan sát:

```bash
kubectl top pods -n metrics-hpa-lab
kubectl top pod -n metrics-hpa-lab --containers
kubectl get --raw "/apis/metrics.k8s.io/v1beta1/namespaces/metrics-hpa-lab/pods"
```

**Kỳ vọng:** có PodMetrics cho các Pod web và `kubectl top` thể hiện CPU/RAM. Nếu ngay sau khi deploy chưa có metrics, kiểm tra lại sau một vài chu kỳ thu thập; không dùng một mẫu trống ngay lúc Pod khởi động làm bằng chứng chắc chắn pipeline lỗi.

### 7.6 Bước 6 — Tạo HPA CPU

Lưu manifest HPA ở phần 6 thành `metrics-hpa-cpu.yaml`, giữ nguyên `namespace: metrics-hpa-lab` và `scaleTargetRef.name: web`, rồi:

```bash
kubectl apply --dry-run=server -f metrics-hpa-cpu.yaml
kubectl diff -f metrics-hpa-cpu.yaml

# LỆNH GHI trên cluster lab:
kubectl apply -f metrics-hpa-cpu.yaml

# Quan sát HPA:
kubectl get hpa -n metrics-hpa-lab
kubectl describe hpa web-cpu-hpa -n metrics-hpa-lab
kubectl get hpa web-cpu-hpa -n metrics-hpa-lab -o yaml
kubectl get deployment web -n metrics-hpa-lab \
  -o jsonpath='{.spec.replicas}{"\n"}'
```

Ở môi trường web ít tải, HPA có thể luôn giữ **2 replica tối thiểu**. Đây là kết quả **hợp lý** nếu CPU utilization thấp. Không cố tình làm quá tải cluster sản xuất hoặc kết luận HPA “không hoạt động” chỉ vì `CURRENT/TARGET` dưới ngưỡng.

Nếu Metrics Server chưa có dữ liệu/Pod mới tạo, HPA có thể tạm thời hiển thị `<unknown>/60%` hoặc condition báo không lấy được resource metric. Cần xem `describe hpa` và Resource Metrics API thay vì thay target tùy ý.

### 7.7 Bước 7 — Đối chiếu requests, observed usage và HPA target

Đọc spec CPU request:

```bash
kubectl get deployment web -n metrics-hpa-lab \
  -o jsonpath='{.spec.template.spec.containers[0].resources.requests.cpu}{"\n"}'

kubectl top pods -n metrics-hpa-lab
kubectl get hpa web-cpu-hpa -n metrics-hpa-lab -o yaml
```

Thực hiện phép tính bằng tay cho một Pod với dữ liệu CPU thu được (ví dụ nếu `kubectl top` báo `120m` và request `200m` thì utilization khoảng **60%**). Với nhiều Pod có CPU request giống nhau, lấy tổng CPU usage chia tổng CPU requests của các Pod có metric hợp lệ để ước tính phần trăm sử dụng.

**Đừng kỳ vọng phép tính từ một lần `kubectl top` khớp tuyệt đối với HPA status:** thời điểm đo, cửa sổ metric, Pod chưa Ready, metric thiếu, thuật toán bảo thủ và HPA sync timing có thể khác nhau.

### 7.8 Bước 8 — Cleanup an toàn

Xác nhận bạn chỉ sở hữu tài nguyên lab:

```bash
# LỆNH GHI: xóa HPA trước để ngừng điều khiển replica.
kubectl delete hpa web-cpu-hpa -n metrics-hpa-lab --ignore-not-found

# Xóa workload lab; không xóa Metrics Server hoặc APIService.
kubectl delete deployment web -n metrics-hpa-lab --ignore-not-found
kubectl delete service web -n metrics-hpa-lab --ignore-not-found
```

Không xóa namespace dùng chung, APIService, kubelet hoặc Deployment Metrics Server. Nếu HPA/Deployment được GitOps quản lý, thay đổi manifest nguồn theo quy trình để tránh controller tự tạo lại.

## 8. Chẩn đoán `kubectl top` không hoạt động

Phương pháp tốt nhất là **đi theo đường dữ liệu** thay vì restart toàn bộ control plane.

### 8.1 Trường hợp 1 — Resource Metrics API chưa tồn tại

Triệu chứng:

```text
error: Metrics API not available
the server could not find the requested resource
no matches for resource ... in metrics.k8s.io
```

Kiểm tra:

```bash
kubectl api-resources --api-group=metrics.k8s.io
kubectl get apiservice v1beta1.metrics.k8s.io
```

Nếu API group/APIService chưa có, cluster có thể **chưa triển khai** Metrics Server hoặc provider tương đương. Đây là **phần thiếu của môi trường**, không phải lỗi của Deployment ứng dụng.

**Hành động:** liên hệ/triển khai add-on theo quy trình platform đã phê duyệt, tương thích Kubernetes version, CNI, RBAC và security policy. Không thay HPA resource metric thành một ngưỡng “đoán” để che dữ liệu bị thiếu.

### 8.2 Trường hợp 2 — APIService tồn tại nhưng `Available=False`

Triệu chứng:

```text
apiservice/v1beta1.metrics.k8s.io   Available=False
kubectl top ... ServiceUnavailable
```

Kiểm tra:

```bash
kubectl describe apiservice v1beta1.metrics.k8s.io
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
```

Cần đọc `status.conditions[].reason/message`. Các hướng có thể:

- Backend Service của APIService không tồn tại hoặc không có endpoint Ready.
- Metrics Server Pod không Ready/crashloop hoặc chưa được schedule.
- API server không kết nối được tới endpoint của Metrics Server vì routing/NetworkPolicy/firewall.
- TLS aggregation, certificate/CA bundle, auth settings không phù hợp.
- Backend quá tải/time out hoặc tương thích API version lỗi.

**Không sửa `APIService.spec.caBundle` hoặc đặt `insecureSkipTLSVerify: true` như mẹo production** để “bật Available=True” mà bỏ xác thực máy chủ. Xác định nguyên nhân và cấu hình chứng chỉ/tin cậy đúng.

### 8.3 Trường hợp 3 — APIService khả dụng nhưng thiếu metric từ kubelet

Các tình huống:

- `kubectl top nodes` thiếu một số node.
- Pod trên một node không có metric.
- Metrics Server logs báo kubelet timeout, connection refused, x509 hoặc auth error.
- Node Ready nhưng kubelet metric endpoint không truy cập được từ Metrics Server.

Đọc trạng thái node/Pod và log của add-on theo quyền:

```bash
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get apiservice v1beta1.metrics.k8s.io -o yaml
```

Nếu biết **namespace/tên Metrics Server thực** và được quyền, có thể xem:

```bash
# Chỉ là ví dụ khi add-on có Deployment tên metrics-server tại kube-system.
kubectl get deployment metrics-server -n kube-system
kubectl get pods -n kube-system -l k8s-app=metrics-server -o wide
kubectl logs deployment/metrics-server -n kube-system --tail=100
```

Không phải mọi cluster dùng tên/nhãn/namespace này. Với managed provider, Metrics Server có thể được ẩn hoặc điều hành ngoài phạm vi RBAC của bạn.

**Cần phân biệt:**

| Log/error | Nghi vấn chính |
|---|---|
| `x509: certificate signed by unknown authority` | Metrics Server chưa tin cậy kubelet serving certificate/CA. |
| `x509: certificate is valid for ..., not ...` | Kubelet serving certificate SAN không khớp địa chỉ Metrics Server chọn. |
| `context deadline exceeded` / timeout | Route/firewall/network hoặc kubelet chậm/không đáp ứng. |
| `connection refused` | Cổng kubelet/endpoint không lắng nghe hoặc network reset. |
| `401 Unauthorized` | Xác thực tới kubelet sai hoặc token không hợp lệ. |
| `403 Forbidden` | Kubelet authz/RBAC không cho phép lấy metrics. |
| Metrics thiếu cho Pod mới | Chưa có sample đủ mới, Pod vừa khởi động hoặc node stats chưa cập nhật. |

### 8.4 Trường hợp 4 — `kubectl top` bị 403 nhưng HPA vẫn có metric

Điều này **có thể xảy ra**: người dùng `kubectl` không có quyền `get/list` NodeMetrics/PodMetrics, trong khi HPA controller có quyền tương ứng.

Kiểm tra quyền của tài khoản hiện tại:

```bash
kubectl auth can-i list pods.metrics.k8s.io -n metrics-hpa-lab
kubectl auth can-i get nodes.metrics.k8s.io
kubectl auth can-i list nodes.metrics.k8s.io
```

**Không** xin `cluster-admin` chỉ để chạy `kubectl top`. Theo nguyên tắc least privilege, có thể được cấp quyền đọc metric trong namespace phù hợp, nếu chính sách tổ chức cho phép.

### 8.5 Trường hợp 5 — `kubectl top` có số liệu nhưng HPA `<unknown>`

Kiểm tra:

1. HPA `scaleTargetRef` có đúng Deployment không?
2. `spec.metrics[].resource.name` là `cpu` hay `memory`?
3. `target.type: Utilization` có CPU/memory requests hợp lệ ở các container không?
4. HPA selector có trỏ tới tập Pod đang được Deployment quản lý không?
5. Pod mới tạo/chưa Ready, init container/sidecar, hoặc metrics bị thiếu?
6. Có quyền API/admission nào chặn HPA controller lấy metrics/scale target?
7. `kubectl describe hpa` báo `FailedGetResourceMetric`, `FailedComputeMetricsReplicas` hay condition khác?

`kubectl top pods` hiển thị vài Pod không chứng minh **mọi Pod HPA cần** đều có metrics; và `PodMetrics` tồn tại không chứng minh CPU request hợp lệ để tính utilization.

## 9. HPA conditions và Events: đọc nguyên nhân thay vì đoán

Các trường thường quan trọng ở HPA:

- `status.currentMetrics`: metric hiện được controller tính toán theo vòng reconcile gần đây.
- `status.currentReplicas`: replica hiện tại theo controller quan sát.
- `status.desiredReplicas`: số replica HPA mong muốn theo lần tính cuối.
- `status.conditions`: điều kiện như `AbleToScale`, `ScalingActive`, `ScalingLimited`.
- `spec.behavior`, `minReplicas/maxReplicas`: giới hạn/ổn định.
- Events: lý do khi metrics không lấy được hoặc không tính được.

Lệnh đọc:

```bash
kubectl describe hpa web-cpu-hpa -n metrics-hpa-lab
kubectl get hpa web-cpu-hpa -n metrics-hpa-lab -o yaml
kubectl get deployment web -n metrics-hpa-lab -o yaml
kubectl get events -n metrics-hpa-lab \
  --sort-by=.metadata.creationTimestamp
```

### 9.1 Điều kiện HPA nên hiểu đúng

| Điều kiện / triệu chứng | Diễn giải ban đầu | Bước kiểm tra tiếp |
|---|---|---|
| `ScalingActive=True` | HPA có thể tính scale theo metric hợp lệ trong bối cảnh đó. | `currentMetrics` và giới hạn min/max. |
| `ScalingActive=False` | Không thể tính scale đang yêu cầu (metric unavailable/invalid...). | Reason/message và Resource Metrics API. |
| `AbleToScale=False` | HPA không lấy/cập nhật được scale của target hoặc giới hạn khác. | scaleTargetRef, quyền và target controller. |
| `ScalingLimited=True` | Mức scale bị giới hạn bởi min/max hoặc behavior. | Mức mong muốn, giới hạn HPA và policies. |
| `<unknown>/60%` | Chưa có giá trị CPU utilization HPA hiển thị cho thời điểm đó. | Requests, metrics và Pod readiness. |
| Desired > current nhưng Pod Pending | HPA tăng số replica mong muốn nhưng thiếu node/volume/quota/scheduling. | Deployment/ReplicaSet/Pod events, scheduler và node autoscaling. |
| Current CPU cao nhưng replica đứng yên | Tolerance, stabilization, scaling policies, maxReplicas hoặc metric missing. | HPA conditions, behavior và thời điểm metric. |
| Current CPU thấp nhưng không scale down | MinReplicas, stabilization window, metric fetch lỗi hoặc Pod not ready. | HPA rules/events và workload readiness. |

Không coi mọi `ScalingActive=False` là “Metrics Server chưa cài”. Có thể chỉ một Pod thiếu requests.cpu hoặc scale target sai.

### 9.2 Resource request mới là mẫu số utilization

Bảng ví dụ khi **hai Pod có cùng cấu hình request**:

| CPU usage / Pod | CPU request / Pod | HPA CPU utilization | So với target 60% |
|---:|---:|---:|---|
| 20m | 200m | 10% | Thấp hơn mục tiêu. |
| 100m | 200m | 50% | Dưới mục tiêu. |
| 120m | 200m | 60% | Bằng mục tiêu. |
| 160m | 200m | 80% | Trên mục tiêu. |
| 240m | 200m | 120% | Vượt request, không nhất thiết vượt limit 500m. |

**Utilization có thể vượt 100%**, vì CPU usage có thể vượt request; điều đó không tự đồng nghĩa container bị OOM hay vi phạm giới hạn CPU. CPU limit, nếu có, giới hạn tốc độ CPU qua throttling theo cơ chế runtime/kernel.

### 9.3 Vì sao HPA tăng số Pod không chữa được mọi lỗi?

Nếu HPA scale từ 2 lên 5 nhưng tất cả Pod mới Pending vì thiếu CPU hoặc node, thông lượng không tăng. Nếu ứng dụng bị nghẽn database hay external API có rate limit, thêm Pod có thể tăng cạnh tranh thay vì cải thiện latency.

Một chiến lược tốt cần đồng thời:

- tín hiệu scale phù hợp bottleneck;
- CPU/memory requests và readiness probes đúng;
- đủ node capacity và storage/network;
- min/max và behavior tránh dao động;
- SLO/alert/monitoring độc lập để xác minh hiệu quả.

Metrics Server là **một nguồn đầu vào**, không phải hệ thống tự tối ưu ứng dụng.

## 10. Bảo mật, tính khả dụng và yêu cầu vận hành Metrics Server

### 10.1 Không “sửa TLS” bằng cách bỏ xác thực

Một lỗi thường gặp khi triển khai Metrics Server trên cluster tự quản là x509 xác thực kubelet. Một số hướng dẫn lab đưa flag:

```text
--kubelet-insecure-tls
```

Flag này bỏ qua việc xác minh serving certificate của kubelet. **Không coi đó là giải pháp production**. Nó tăng rủi ro kết nối tới endpoint giả mạo/man-in-the-middle hoặc tin nhầm server và che lỗi vận hành certificate.

Hướng an toàn hơn:

1. Xác định loại node address Metrics Server dùng để nối kubelet.
2. Cấu hình kubelet serving certificate hợp lệ (SAN chứa địa chỉ/tên phù hợp, CA tin cậy).
3. Kiểm tra CSR approval/rotation/CA distribution theo hạ tầng.
4. Xác nhận RBAC/authn/authz và đường mạng tới kubelet.
5. Thử lại APIService/Resource Metrics API sau khi cấu hình đã được sửa.
6. Ghi lại cấu hình TLS theo quy trình GitOps/cluster bootstrap.

Không tắt TLS verification của APIService bằng `insecureSkipTLSVerify` một cách mặc định. Hai đoạn TLS **API server ↔ Metrics Server** và **Metrics Server ↔ kubelet** là các kết nối khác nhau; lỗi chứng chỉ có thể ở một hoặc cả hai đường.

### 10.2 Network và quyền truy cập

Đường liên quan:

- Kubernetes API aggregation ↔ Metrics Server serving endpoint;
- Metrics Server ↔ kubelet của từng node;
- HPA controller ↔ API server để đọc metrics và cập nhật scale;
- người dùng `kubectl top` ↔ API server với quyền đọc resource metrics.

Có thể gặp lỗi do NetworkPolicy, firewall node, cloud security group, service routing, kubelet listener hoặc aggregated API registration. **Không mở toàn bộ port/0.0.0.0/0** để thử.

Metrics endpoint có thể tiết lộ tên workload, namespace và quy mô sử dụng tài nguyên. RBAC cho người đọc nên phù hợp phạm vi trách nhiệm.

### 10.3 Tần suất và độ mới của số liệu

Metrics Server định kỳ lấy mẫu để cung cấp **dữ liệu gần hiện tại**, không phải mỗi HTTP request ứng dụng đều tạo một sample. Thời gian giữa các mẫu có thể cấu hình (thường khoảng hàng chục giây); HPA cũng có chu kỳ reconcile riêng.

Hệ quả:

- CPU spike vài trăm mili giây có thể không được phản ánh đầy đủ.
- Metrics của Pod mới có thể chưa có.
- Kết quả `kubectl top` đọc ở hai thời điểm gần nhau có thể khác.
- Scale-up và Pod Ready có độ trễ.
- Khi metrics stale/không có, HPA có thể không scale theo kỳ vọng.

**Không viết SLO yêu cầu HPA scale trong đúng một giây** chỉ vì Metrics Server đã có. HPA không phải circuit breaker trước spike tức thời; cần capacity buffer, queue/backpressure, request limiting và cấu hình workload phù hợp.

### 10.4 Tính sẵn sàng của add-on

Nếu Metrics Server gián đoạn:

- Pod ứng dụng **không bị dừng chỉ vì Metrics Server mất**.
- HPA CPU/memory có thể không tính được mức sử dụng mới; số replica đã tồn tại thường vẫn tiếp tục chạy.
- `kubectl top` báo lỗi hoặc dữ liệu thiếu.
- Khi API phục hồi, HPA có thể tính lại sau các chu kỳ phù hợp.

Đội platform cần vận hành add-on theo hướng dẫn phiên bản/provider, có replica/HA nếu phù hợp, monitoring/alert cho APIService availability, error rates, scrape latency và dependency kubelet. Một số thiết kế HA cần cấu hình API aggregation routing/Service tương ứng; **không đơn giản tăng replica rồi khẳng định tự có HA**.

## 11. So sánh HPA, VPA và node autoscaling

| Tính năng | Thay đổi gì? | Dữ liệu/điều kiện | Metrics Server là gì trong quan hệ này? |
|---|---|---|---|
| **HPA** | **Số replica** của Deployment/StatefulSet hoặc scale target hỗ trợ. | CPU/RAM Resource metrics hoặc custom/external metric. | Nguồn phổ biến cho CPU/RAM HPA. |
| **VPA** | **Requests/limits** hoặc đề xuất tài nguyên của container/Pod tùy chế độ và phiên bản. | Lịch sử usage, recommender/updater và policy VPA. | VPA có pipeline metrics riêng tùy cách cài, không được đồng nhất hoàn toàn với HPA. |
| **Cluster Autoscaler / node provisioner** | **Số lượng/cấu hình node**. | Pod Pending, capacity/node pools, cloud provider và constraints. | Không dựa trực tiếp vào `kubectl top` như HPA CPU; nhu cầu scheduling là tín hiệu quan trọng. |

Ví dụ HPA tăng desired replicas từ 3 lên 5, nhưng hai Pod mới Pending vì node không đủ CPU requests. Khi có node autoscaler được cài đúng, nó có thể thêm node nếu node group phù hợp; điều đó phụ thuộc quota, topology, taints, chi phí và nhiều điều kiện, **không tự được Metrics Server thực hiện**.

**HPA/VPA có thể xung đột** nếu cùng tối ưu CPU/memory theo cấu hình không phù hợp: VPA thay requests, làm mẫu số CPU utilization của HPA đổi. Cần thiết kế rõ mục tiêu và phiên bản/tích hợp, không bật tất cả một cách máy móc.

## 12. Ma trận chẩn đoán toàn đường dữ liệu

| Triệu chứng | Tầng nghi vấn | Lệnh / kiểm tra ưu tiên |
|---|---|---|
| `kubectl top` báo `Metrics API not available` | Resource Metrics API/APIService chưa có hoặc không phục vụ. | `kubectl api-resources --api-group=metrics.k8s.io`, `get apiservice`. |
| APIService `Available=False` | Aggregation/backend Service/TLS/network. | `describe apiservice`, add-on Pod/Service/endpoints. |
| Metrics Server Running nhưng log x509 kubelet | Serving cert/CA/SAN hoặc node address preference. | Đọc logs, node addresses/cert theo quyền, không bypass TLS. |
| Một số node không có metric | Kubelet hoặc đường Metrics Server→node. | So node IP/status, scrape errors, firewall/10250. |
| `kubectl top pods -A` bị Forbidden | RBAC người dùng, không nhất thiết metrics hỏng. | `kubectl auth can-i ...` trên namespace liên quan. |
| Pod mới chạy nhưng không có PodMetrics | Chưa có mẫu/đang startup/Pod chưa được thu thập. | Đọc timestamp, readiness, kiểm tra lại sau vài chu kỳ. |
| HPA `<unknown>/60%` nhưng top vài Pod được | CPU request thiếu, thiếu metric cho Pod mục tiêu hoặc HPA target/selector sai. | `describe hpa`, Pod resource requests, PodMetrics. |
| HPA báo `FailedGetResourceMetric` | API thiếu dữ liệu/metrics stale/RBAC/pod mới. | HPA events, APIService, PodMetrics tương ứng. |
| HPA CPU usage cao nhưng replicas không tăng | tolerance, maxReplicas, behavior, thiếu metrics hoặc sync. | HPA spec/status/conditions, min/max/behavior. |
| HPA desired tăng nhưng không đủ Pod Ready | Scheduler/node capacity, image, quota, storage, readiness. | Deployment/ReplicaSet/Pod events, node requests. |
| Metrics memory cao nhưng CPU thấp | Cache/heap/working set, leak, memory pressure. | App profiling, cgroup metrics, không dùng CPU HPA chữa memory. |
| Prometheus hoạt động nhưng `kubectl top` lỗi | Prometheus không tự cung cấp `metrics.k8s.io`. | APIService/Metric Server riêng. |
| Custom metric HPA không hoạt động, `kubectl top` bình thường | Custom/external metrics adapter/API riêng. | `custom.metrics.k8s.io` / `external.metrics.k8s.io` và adapter. |
| Metrics Server restart lặp | Image/version, RBAC, resource requests/limits, kubelet TLS, admission. | Add-on Deployment events/logs, compatibility matrix. |
| Memory metrics khác số trên app dashboard | Working set vs heap/RSS/cgroup, sampling khác nhau. | So định nghĩa metric và timestamp/window. |

### 12.1 Runbook chỉ đọc từng bước

```bash
# 1. Đúng cluster và API group?
kubectl config current-context
kubectl api-resources --api-group=metrics.k8s.io

# 2. Aggregated API có hoạt động?
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl describe apiservice v1beta1.metrics.k8s.io

# 3. Dữ liệu node/Pod có hiện?
kubectl top nodes
kubectl top pods -n metrics-hpa-lab

# 4. Raw PodMetrics và timestamp/window?
kubectl get --raw \
  "/apis/metrics.k8s.io/v1beta1/namespaces/metrics-hpa-lab/pods"

# 5. HPA có đọc và dùng metrics?
kubectl describe hpa web-cpu-hpa -n metrics-hpa-lab
kubectl get hpa web-cpu-hpa -n metrics-hpa-lab -o yaml

# 6. Workload có request CPU và Pod Ready?
kubectl get deploy web -n metrics-hpa-lab -o yaml
kubectl get pods -n metrics-hpa-lab -o wide
kubectl get events -n metrics-hpa-lab \
  --sort-by=.metadata.creationTimestamp
```

Các lệnh có namespace `metrics-hpa-lab` là mẫu lab; trên môi trường thật hãy thay bằng **namespace được phép đọc**. Nếu APIService chưa cài, đừng chạy thêm lệnh raw API để “ép xuất metrics”; sửa thiếu điều kiện tiên quyết trước.

### 12.2 Sơ đồ chẩn đoán

```mermaid
flowchart TD
    A["kubectl top / HPA không có CPU metrics"] --> B{"metrics.k8s.io API có được phục vụ?"}
    B -->|"Không"| C["Kiểm tra add-on Metrics Server / provider"]
    B -->|"Có"| D{"APIService Available?"}
    D -->|"Không"| E["Backend Service/Pod, aggregation TLS, network"]
    D -->|"Có"| F{"Raw PodMetrics có sample mới?"}
    F -->|"Không"| G["Kubelet scrape, TLS, node address, startup"]
    F -->|"Có"| H{"Chỉ kubectl bị lỗi?"}
    H -->|"Có, 403"| I["Kiểm tra RBAC người dùng"]
    H -->|"Không, HPA vẫn unknown"| J["Kiểm tra requests, scaleTargetRef, HPA conditions"]
    J --> K{"HPA desired tăng nhưng Pod không Ready?"}
    K -->|"Có"| L["Scheduler, node capacity, readiness và app"]
    K -->|"Không"| M["Kiểm tra target, behavior, stabilization"]
```

### 12.3 Phân biệt ba kiểu “không có số liệu”

1. **Không có API:** API discovery không thấy `metrics.k8s.io`, APIService thiếu hoặc không được phục vụ.
2. **Có API nhưng không có sample:** Metrics Server/backend chạy nhưng kubelet/POD chưa có dữ liệu hợp lệ/tươi.
3. **Có metric nhưng không tính được HPA utilization:** CPU/memory requests không hợp lệ, HPA scale target sai, Pod readiness, missing metrics hoặc HPA logic.

Mỗi tình huống cần hướng xử lý khác nhau. Tạo một CPU request bằng cách sửa manifest Deployment có thể chữa trường hợp (3), **không** chữa kubelet x509 ở trường hợp (2).

## 13. Những bẫy vận hành và cách tránh

### 13.1 “Chỉ cần có Metrics Server là autoscaling tự động chạy”

**Sai.** Phải tạo HPA, chọn target metric, đặt min/max, bảo đảm Scale subresource và requests hợp lệ. Khi có HPA, add-on chỉ cung cấp metric. Nếu HPA scale nhưng không có node, Pod vẫn Pending.

### 13.2 “CPU đạt 100% nghĩa là đã dùng hết CPU limit”

Không đúng với HPA `averageUtilization`. Mẫu số là **request**. Ví dụ usage 200m trên request 100m là 200% utilization dù limit có thể là 500m.

### 13.3 “Metrics Server là Prometheus nhẹ nên đủ cho alert/SLO”

Không. Metrics Server phục vụ **số đo gần hiện tại** cho autoscaling và `kubectl top`, không phải time-series database. Cần monitoring pipeline phù hợp cho lịch sử, alert, capacity và điều tra sự cố.

### 13.4 “Mọi lỗi top đều là do Metrics Server chết”

Không. Có thể user thiếu RBAC, một namespace không có Pod đủ thời gian đo, APIService không Available, kubelet cert sai hoặc Pod vừa được tạo. Đọc lỗi cụ thể.

### 13.5 “Tắt kubelet TLS verification sẽ giải quyết được production”

Giải pháp tắt xác minh TLS che vấn đề certificate/identity và có rủi ro bảo mật. Sửa kubelet serving certificate, CA trust, node address configuration và network đúng cách.

### 13.6 “HPA luôn tăng ngay khi CPU nhảy lên”

Không. HPA cần mẫu metrics đủ mới, chu kỳ reconcile, tolerance và behavior. Tạo Pod, scheduling, image pull và readiness tiếp tục mất thời gian. Đo **end-to-end time to capacity**, không chỉ HPA desiredReplica.

### 13.7 “Tăng HPA maxReplicas tự tạo được nhiều node”

Không. MaxReplicas chỉ là trần desired replicas; node autoscaling/provisioning, quotas và scheduling constraints là cơ chế riêng.

### 13.8 “Hai lần kubectl top phải ra đúng cùng số”

Không. CPU là tốc độ theo cửa sổ; memory usage và thời điểm cập nhật khác nhau. Metrics dashboard/kubelet/Prometheus có thể có các phép đo không đồng nghĩa. So sánh **cùng định nghĩa và timestamp**.

## 14. Hướng dẫn triển khai production có kiểm soát

### 14.1 Trước khi phụ thuộc HPA Resource metrics

- Xác nhận Resource Metrics API hoạt động ở tất cả node/pool mà workload chạy.
- Xác nhận Metrics Server được **đội platform sở hữu và duy trì**, có version compatible, TLS/RBAC đúng và observability.
- Chọn resource metrics dựa trên **bottleneck thật**; CPU utilization phù hợp khi CPU là yếu tố ảnh hưởng thông lượng.
- Xác định CPU/memory requests bằng load test và dữ liệu hoạt động thực.
- Thiết kế `minReplicas` đủ headroom để chịu spike trong lúc HPA phản ứng.
- Chọn `maxReplicas` theo capacity node, dependency, quotas và chi phí.
- Cấu hình `behavior` để tránh scale flap, nhưng không khóa scale-up quá chậm so với SLO.
- Thử HPA trên staging/canary với load được giới hạn, tránh làm quá tải external dependency.
- Theo dõi cả **metric availability, desired/current/ready replicas, Pod Pending, 5xx, latency và saturation**.
- Kiểm tra fallback/rollback khi Metrics Server không khả dụng; không kỳ vọng HPA giữ ổn định dưới mọi lỗi sensor.

### 14.2 SLO và chi phí

Nếu workload cần trả lời tải đột biến trong vài giây, chỉ dùng HPA CPU theo chu kỳ thường chưa đủ. Cần capacity buffer, queue, admission controls, caching, pre-scaling theo lịch hoặc external metric thích hợp, tùy kiến trúc.

HPA maxReplicas quá lớn có thể gây tăng chi phí hoặc quá tải database; quá nhỏ có thể gây latency cao. Metrics Server không đánh giá ngân sách hay dependency của bạn — ứng dụng/platform phải đặt giới hạn và quan sát phù hợp.

### 14.3 GitOps: ba trạng thái mong muốn khác nhau

Trong triển khai có Helm/Argo CD/Flux:

- **Git** giữ HPA và Deployment resource requests/limits.
- **HPA** quản lý `scale` của workload trong cluster theo metrics.
- **Deployment controller** duy trì số replica thực so với desired hiện tại.

Đừng để GitOps liên tục ép `spec.replicas` của Deployment về số cố định ngược với HPA. Cần cấu hình quản lý trường replica theo khuyến nghị của GitOps/controller đang dùng và thảo luận quyền sở hữu desired state.

Khi Metrics Server hoặc APIService lỗi, **không sửa metrics từ user-facing manifest giả**. Chữa đúng đường dữ liệu và giữ lịch sử thay đổi.

## 15. Bài tập tình huống

### Tình huống A — HPA Unknown sau khi tạo Deployment

Một Deployment có 2 Pod Running mới tạo, Resource Metrics API đang phục vụ. `kubectl get hpa` hiển thị `<unknown>/60%` trong một khoảng thời gian ngắn.

**Câu hỏi:** Có nên tăng ngay `maxReplicas` hoặc cài lại Metrics Server không?

**Gợi ý:** Chưa. Kiểm tra CPU requests, Pod tuổi/Readiness, `kubectl top pods` sau chu kỳ thu thập, HPA conditions và APIService. Pod mới có thể chưa có sample hợp lệ.

### Tình huống B — CPU request 100m, usage 250m, limit 500m

HPA target `averageUtilization: 70`. Một Pod đang dùng 250m CPU.

**Câu hỏi:** Current utilization là bao nhiêu, và tại sao không lấy mẫu số 500m?

**Gợi ý:** 250/100×100% = **250%**; HPA CPU utilization so với **request**, limit là rào chắn runtime khác.

### Tình huống C — Có Prometheus nhưng không có Resource Metrics API

Cluster có dashboard CPU/RAM trong Prometheus, nhưng `kubectl top nodes` báo metrics API unavailable. HPA CPU không tính được.

**Câu hỏi:** Vì sao dữ liệu trên Prometheus chưa đủ?

**Gợi ý:** Phải có một provider phục vụ `metrics.k8s.io`; Prometheus server không mặc định triển khai API aggregation Resource Metrics. Kiểm tra Metrics Server/add-on.

### Tình huống D — APIService Available=False dù Metrics Server Pod Running

Metrics Server Deployment Running, APIService báo backend unavailable. Một người đề xuất `insecureSkipTLSVerify: true`.

**Câu hỏi:** Tại sao đây là giải pháp rủi ro và điều tra thế nào?

**Gợi ý:** Có thể lỗi Service endpoints/routing/TLS giữa aggregator và extension API server. Đọc APIService reason/message, endpoint, logs và certificate chain; không bỏ xác minh TLS để che triệu chứng.

### Tình huống E — Một node thiếu metrics

Các Pod ở Node A có PodMetrics; các Pod ở Node B không có, kubelet Node B vẫn Ready.

**Câu hỏi:** Những thành phần nào cần kiểm tra?

**Gợi ý:** Metrics Server→kubelet Node B trên địa chỉ/port được chọn, serving cert SAN/CA, authz, firewall, kubelet stats và thời điểm metric. Node Ready không bảo đảm metric endpoint truy cập được.

### Tình huống F — HPA có desired 8 nhưng chỉ 3 Pod Running

HPA CPU đã đề xuất scale lên, Deployment replica desired tăng. Năm Pod mới Pending với `Insufficient cpu`.

**Câu hỏi:** Metrics Server có phải thành phần cần thay để giải quyết không?

**Gợi ý:** Không. HPA đã hoạt động ở mức desired. Cần scheduler/node capacity, node autoscaler/quota/requests và ứng dụng readiness.

### Tình huống G — HPA scale liên tục sau khi thêm sidecar

Trước khi thêm sidecar, Pod CPU metric phản ánh chủ yếu ứng dụng; sau khi thêm sidecar proxy, utilization vượt target thường xuyên dù RPS giữ nguyên.

**Câu hỏi:** Cần đánh giá gì trước khi tăng maxReplicas?

**Gợi ý:** Tổng CPU usage và requests từng container, ContainerResource metric nếu cluster hỗ trợ, hiệu quả CPU của sidecar, bottleneck thật và metric autoscaling phù hợp.

### Tình huống H — HPA scale-down dù workload vẫn chậm

CPU usage thấp, HPA giảm replica nhưng p95 latency vẫn cao vì DB pool chờ đợi.

**Câu hỏi:** Tại sao dùng CPU metric không phản ánh sự cố?

**Gợi ý:** Bottleneck không phải CPU. Xem DB pool/queue depth, request latency, custom/external metrics adapter và workload profiling; Metrics Server không tự cung cấp app-level metrics.

### Tình huống I — Quyền user bị 403 nhưng controller vẫn scale

Lệnh `kubectl top pods -n team-a` của dev trả `Forbidden`, trong khi HPA team-a hiển thị CPU và tự đổi replicas.

**Câu hỏi:** Có mâu thuẫn không?

**Gợi ý:** Không. RBAC của user khác HPA/controller; cấp quyền đọc `pods.metrics.k8s.io` tối thiểu theo namespace nếu cần và được phép.

### Tình huống J — Metrics Server hỏng trong lúc traffic cao

HPA không cập nhật desired replicas do không còn metrics, nhưng Pods đang có vẫn phục vụ được.

**Câu hỏi:** Chiến lược chống outage nào cần có ngoài việc restart add-on?

**Gợi ý:** MinReplicas/headroom, alerts APIService, manual break-glass scaling có kiểm soát, dashboard độc lập, node capacity và rollback; không dùng Metrics Server làm circuit breaker duy nhất.

## 16. Câu hỏi tự kiểm tra

1. Metrics Server có phải core component của mọi Kubernetes cluster không?
2. Kubelet, Metrics Server, API aggregation và HPA controller đảm nhiệm những phần nào?
3. Resource Metrics API dùng API group và version nào phổ biến?
4. Hai loại tài nguyên phổ biến được cung cấp bởi `metrics.k8s.io` là gì?
5. `kubectl top nodes` và `kubectl top pods` lấy dữ liệu từ đâu?
6. CPU `250m` nghĩa là bao nhiêu core?
7. Trong HPA CPU `averageUtilization`, request hay limit làm mẫu số?
8. Khi CPU usage=150m và CPU request=200m, utilization là bao nhiêu?
9. CPU utilization có thể vượt 100% không? Tại sao?
10. Vì sao Pod có CPU limit nhưng không có CPU request có thể làm HPA utilization khó tính?
11. Metrics Server có tự thay `Deployment.spec.replicas` không?
12. Thành phần nào điều chỉnh scale target của Deployment?
13. Thành phần nào đặt Pod mới lên node?
14. Node autoscaling có giống HPA không?
15. Vì sao `kubectl top` không phải dashboard lịch sử/SLO?
16. Custom Metrics API và External Metrics API có được Metrics Server mặc định cung cấp không?
17. Prometheus được cài có bảo đảm `metrics.k8s.io` hoạt động không?
18. `APIService.status.conditions[].Available=False` gợi ý điều gì?
19. Khi thiếu PodMetrics của một Pod mới, cần kiểm tra những gì?
20. Hai kết nối TLS khác nhau trong metrics pipeline là gì?
21. Vì sao không dùng `--kubelet-insecure-tls` làm fix production?
22. Khi `kubectl top` bị 403, có thể HPA vẫn hoạt động không?
23. HPA `ScalingActive=False` có luôn đồng nghĩa Metrics Server chưa cài không?
24. Vì sao CPU request quá thấp có thể dẫn tới scale bất thường?
25. HPA tăng desired replicas có bảo đảm số Pod Ready tăng ngay không?
26. Với 3 replica, CPU utilization 75% và target 60%, công thức cơ bản cho desired replicas là bao nhiêu?
27. Sidecar proxy ảnh hưởng đến HPA Resource metric thế nào?
28. Vì sao memory working set không bằng heap ứng dụng?
29. Khi `kubectl top` có số liệu mà HPA vẫn unknown, kiểm tra gì?
30. Có nên xóa APIService/Metrics Server khi dọn lab HPA không?
31. Vì sao Metrics Server failure không đồng nghĩa toàn bộ app Pod dừng chạy?
32. Khác biệt giữa Resource metrics, custom metrics và external metrics là gì?
33. Khi nào CPU không phải metric autoscaling tốt nhất?
34. Vì sao thiếu node capacity không thể khắc phục chỉ bằng cách tăng maxReplicas?
35. Những tín hiệu nào cần giám sát khi chạy HPA production?

**Đáp án ngắn:** (1) Không, là add-on/provider được cài thêm. (2) Kubelet đo, Metrics Server thu/phục vụ, API aggregation expose API, HPA tính và thay scale. (3) `metrics.k8s.io/v1beta1` phổ biến. (4) NodeMetrics, PodMetrics. (5) Resource Metrics API. (6) 0,25 core. (7) CPU request. (8) 75%. (9) Có vì usage vượt request. (10) Thiếu mẫu số. (11) Không. (12) HPA controller. (13) Scheduler. (14) Không; HPA thay Pod replica, node autoscaler thêm/bớt node. (15) Dữ liệu gần hiện tại, không lưu lịch sử dài hạn. (16) Không mặc định. (17) Không. (18) Aggregated API backend/TLS/routing có vấn đề. (19) Thời gian khởi động, kubelet metrics, API availability, Pod readiness. (20) Aggregator→Metrics Server và Metrics Server→kubelet. (21) Bỏ xác minh certificate/identity. (22) Có, khác RBAC. (23) Không, còn requests/scale target/metric lỗi. (24) Utilization theo request bị thổi cao. (25) Không, còn scheduler/image/readiness. (26) `ceil(3×75/60)=4`. (27) Tăng Pod CPU usage và requests, thay utilization. (28) Là metric memory có accounting/cache khác heap. (29) Requests, HPA conditions/target, sample/Pod readiness. (30) Không. (31) App Pods độc lập với nguồn metric cho autoscaling. (32) CPU/RAM container/node; metric gắn Kubernetes object; metric hệ thống ngoài. (33) Khi bottleneck do queue/DB/IO/latency khác CPU. (34) Node capacity là tầng riêng. (35) API availability, HPA desired/current/ready, Pending, latency/error, resource usage, chi phí và SLO.

## Tài liệu tham khảo chính thức

- [Kubernetes: Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/) — đường CPU/RAM metrics từ kubelet đến Resource Metrics API.
- [Kubernetes: Metrics for Kubernetes System Components](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/) — bối cảnh metrics và quan sát thành phần cluster.
- [Kubernetes: Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — công thức, resource metrics, missing metrics, behavior và HPA controller.
- [Kubernetes: Horizontal Pod Autoscaler Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) — thực hành HPA và yêu cầu CPU requests.
- [Kubernetes: Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests/limits, cgroup accounting và metric semantics.
- [Kubernetes: API Aggregation Layer](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/) — APIService và đường mở rộng API.
- [Kubernetes Metrics Server](https://github.com/kubernetes-sigs/metrics-server) — add-on, kiến trúc, yêu cầu version, kubelet TLS và triển khai.
- [Kubernetes: Custom Metrics API](https://github.com/kubernetes/metrics) — mô hình metrics API, custom/external metrics và phần mở rộng.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — phân quyền khi đọc API resources/metrics.
- [Kubernetes: Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — node placement, CPU/memory requests và nguyên nhân Pod Pending.

## Kết luận

**Resource Metrics API (`metrics.k8s.io`) là giao diện cung cấp CPU/RAM quan sát được; Metrics Server là add-on phổ biến thu số liệu từ kubelet và phục vụ API này qua Kubernetes API aggregation.** Metrics Server **không tự autoscale**: HPA controller mới tính số replica mong muốn từ resource/custom/external metrics và cập nhật scale target, còn Deployment/ReplicaSet/scheduler chịu trách nhiệm tạo và đặt Pod. Với CPU utilization, **mẫu số là CPU request, không phải CPU limit**; `kubectl top` cung cấp số liệu gần hiện tại chứ không thay Prometheus/monitoring lịch sử. Khi HPA hiển thị `<unknown>` hoặc `kubectl top` lỗi, cần kiểm tra theo thứ tự **API group/APIService → Metrics Server backend → kubelet/TLS/network → RBAC/PodMetrics → requests và HPA conditions → scheduler/node capacity**, không cài lại hay bỏ TLS verification bừa bãi. Chỉ khi hiểu rõ đường dữ liệu và giới hạn của add-on, autoscaling mới có cơ sở đáng tin cậy, an toàn và bám sát trạng thái mong muốn.
