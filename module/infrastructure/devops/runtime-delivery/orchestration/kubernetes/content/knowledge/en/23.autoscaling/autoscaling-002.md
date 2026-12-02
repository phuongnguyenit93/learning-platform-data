# HorizontalPodAutoscaler cùng điều kiện workload có thể mở rộng

Một dịch vụ bán hàng trên Kubernetes nhận lượng request tăng mạnh khi bắt đầu chiến dịch. Deployment đang có hai Pod, mỗi Pod dùng khoảng 90% CPU so với CPU **request** đã cấu hình. Nhóm vận hành muốn Kubernetes tự tăng replicas thay vì chỉnh `kubectl scale` thủ công. Tài nguyên **HorizontalPodAutoscaler (HPA)** có thể theo dõi số liệu và điều chỉnh `scale` của workload, nhưng chỉ khi **có pipeline metrics hoạt động**, ứng dụng **chịu được việc chạy nhiều replica**, và **scheduler/cluster có khả năng chạy thêm Pod**.

HPA là cơ chế **mở rộng theo chiều ngang**: tăng/giảm số **replicas**, không tự tăng CPU hay RAM cho một container đang chạy. HPA **không đảm bảo** rằng ứng dụng được thiết kế cho một Pod sẽ trở nên an toàn khi chạy năm Pod: session state, khóa ghi, cơ sở dữ liệu, thứ tự xử lý queue, startup chậm và kết nối đang mở vẫn là những vấn đề của kiến trúc ứng dụng.

Bài thuộc chương **Tự động mở rộng** của module Kubernetes `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Mục tiêu chung của module là nắm điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát, khắc phục sự cố theo **trạng thái mong muốn** và **vận hành an toàn**. Trong bài này, chúng ta tập trung trực tiếp vào **HorizontalPodAutoscaler cùng những điều kiện để workload thật sự mở rộng hiệu quả**.

**Sau khi học, bạn có thể:**

- Phân biệt HPA với Vertical Pod Autoscaler (VPA), node autoscaler và cơ chế scale-to-zero.
- Giải thích dữ liệu từ metrics-server/Resource Metrics API, custom metrics adapter và external metrics adapter được HPA sử dụng ra sao.
- Viết `autoscaling/v2` HPA cho Deployment và đọc `scaleTargetRef`, `minReplicas`, `maxReplicas`, `metrics`, `behavior`.
- Tính replica đề xuất theo tỷ lệ số đo thực tế/giá trị mục tiêu, rồi hiểu tác động của tolerance, missing metrics và Pods chưa Ready.
- Phân biệt **CPU utilization theo requests** với CPU limit và lượng CPU thực sự đang dùng.
- Xác định các điều kiện để ứng dụng có thể scale: stateless hoặc state ngoài Pod, idempotent, concurrency-safe, readiness đúng, graceful termination và năng lực dependency.
- Giải thích vì sao HPA đề xuất năm replicas nhưng Deployment vẫn có thể chỉ có hai Pods Running.
- Thiết kế stabilization windows, scale-up/scale-down policies và phối hợp HPA với rollout, PDB, topology scheduling, cluster node autoscaling và GitOps.
- Thực hành lab trong namespace riêng: tạo Deployment/Service, tạo HPA, phát tải vừa phải, quan sát số replicas và cleanup.
- Chẩn đoán các condition `AbleToScale`, `ScalingActive`, `ScalingLimited`, lỗi `FailedGetResourceMetric` và xung đột với người/automation khác điều khiển `replicas`.

> **Câu ghi nhớ:** **HPA chỉ có thể quyết định số Pod mong muốn từ metric**. Nó không tự tạo node, không tự sửa resource requests, không khắc phục database nghẽn, không sao chép dữ liệu/session hay bảo đảm mỗi Pod mới đã sẵn sàng nhận traffic.

## 1. HPA nằm ở đâu trong Kubernetes?

~~~mermaid
flowchart LR
    LOAD["Traffic / queue / CPU demand"] --> APP["Pod workload"]
    APP --> METRICS["Resource metrics / custom / external metrics"]
    METRICS --> HPA["HPA controller trong kube-controller-manager"]
    HPA --> SCALE["Scale subresource của Deployment/StatefulSet"]
    SCALE --> WORK["Workload controller tạo/xóa Pod"]
    WORK --> SCHED["Scheduler tìm node phù hợp"]
    SCHED --> READY["Pod khởi động, Ready, vào Service endpoints"]
    READY -.->|"Metric tiếp tục được đo"| METRICS
~~~

HPA hoạt động như **vòng điều khiển trạng thái mong muốn**:

1. Đọc `spec.scaleTargetRef` để biết workload/controller nào cần điều chỉnh.
2. Đọc số replicas hiện tại và các metrics tương ứng.
3. So sánh metrics thực tế với targets, tính số replicas đề xuất.
4. Áp dụng min/max, tolerance và chính sách tăng/giảm.
5. Ghi số replicas mong muốn thông qua **`scale` subresource** của workload.
6. Controller của Deployment/StatefulSet tạo hoặc xóa Pods để tiệm cận trạng thái mong muốn.
7. Scheduler/kubelet/Service đưa các Pods mới vào phục vụ khi được đặt node và Ready.
8. HPA tiếp tục quan sát số liệu theo chu kỳ; không phải một lần xử lý là xong.

`Service` không bị HPA “scale”; Service vẫn là điểm truy cập ổn định, còn EndpointSlice thay đổi khi số Pods Ready thay đổi. **HPA không tự đảm bảo traffic phân bố đều**; keep-alive, session affinity, topology policy, Gateway và trạng thái readiness có thể khiến traffic lệch.

### 1.1. Bốn cơ chế thường bị nhầm

| Cơ chế | Thay đổi gì? | Nguồn quyết định | Điều không tự làm |
| --- | --- | --- | --- |
| **HPA** | Số replicas của workload hỗ trợ `scale` | CPU/memory/custom/external metrics và HPA policy | Tăng node capacity hoặc resource requests cho từng Pod |
| **VPA** | Đề xuất/cập nhật requests/limits theo cấu hình và cơ chế VPA | Lịch sử/hành vi sử dụng tài nguyên | Đảm bảo tăng số replicas, thường có cơ chế update/recreate Pods |
| **Node autoscaler** (Cluster Autoscaler hoặc provisioner tương đương) | Số/loại nodes | Pod unschedulable và chính sách node pools | Quyết định trực tiếp HPA target hoặc tăng replicas ứng dụng |
| **Event-driven scaler** (ví dụ KEDA, nếu cài) | Quy mô workload dựa trên event/metric, có thể tạo/quản lý HPA | Queue, stream, external triggers | Thay thế mọi yêu cầu concurrency, idempotency và data consistency |

HPA v2 sử dụng **resource**, **container resource**, **pods**, **object** và **external metrics** khi adapter/backend hỗ trợ. Đây là các cách **đo nhu cầu** khác nhau, không phải các loại storage hay kiến trúc Pod.

### 1.2. Workload nào có thể là scale target?

HPA tham chiếu một workload API object có **`scale` subresource**, thường gặp nhất:

- **Deployment:** phù hợp nhiều dịch vụ stateless HTTP/gRPC, workers có thể nhân bản an toàn.
- **StatefulSet:** có thể scale qua HPA về mặt API, nhưng từng replica có identity/PVC và yêu cầu an toàn dữ liệu; phải đánh giá kỹ trước.
- **Custom resource hỗ trợ `scale`:** tùy CRD/controller có khai báo và thực thi đúng quy ước.

HPA **không phải cách thông thường để tăng Pods của DaemonSet**: DaemonSet quản lý số Pod theo nodes đủ điều kiện. Job/CronJob dùng `parallelism`/`completions` hoặc số jobs từ schedule/queue theo semantics riêng; đừng coi HPA là giải pháp mặc định cho mọi loại controller.

## 2. HPA autoscaling/v2: các trường quan trọng

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-hpa
  namespace: hpa-conditions-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 1
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
~~~

| Trường | Ý nghĩa | Sai lầm phổ biến |
| --- | --- | --- |
| `scaleTargetRef.apiVersion/kind/name` | Định danh workload cùng namespace có scale subresource | Nhắm nhầm Deployment hoặc resource không hỗ trợ scale |
| `minReplicas` | Ranh giới tối thiểu HPA cho số replicas | Nghĩ HPA mặc định hỗ trợ 0 replica |
| `maxReplicas` | Giới hạn tối đa HPA có thể yêu cầu | Nghĩ mọi Pod đề xuất đều có node chạy ngay |
| `metrics[]` | Một hoặc nhiều nguồn metric và target | Không có metrics adapter hoặc metric không tồn tại |
| `type: Resource` | CPU/memory resource metric tính trên các Pods | Nhầm CPU utilization với `limits.cpu` |
| `target.type: Utilization` | Tỷ lệ % mức tiêu thụ trên **requests** | Bỏ `resources.requests.cpu` rồi kỳ vọng CPU HPA đúng |
| `behavior` | Stabilization và rate policies cho scale-up/scale-down | Kỳ vọng HPA phản ứng tức thời, không dao động |

`minReplicas` và `maxReplicas` **giới hạn quyết định của HPA**, không phải số lượng node hay một bảo đảm availability. Với `maxReplicas: 5`, HPA không cố đặt `spec.replicas=12` dù metric cao hơn nhiều; nhưng năm Pod vẫn có thể Pending nếu cluster thiếu tài nguyên.

### 2.1. HPA là resource khác Deployment

Một Deployment cùng namespace:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: hpa-conditions-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.k8s.io/hpa-example
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
~~~

Đây là **image ví dụ** được dùng trong tài liệu HPA; khi triển khai thực tế cần kiểm tra image/registry, chính sách phê duyệt và tốt nhất pin digest qua release pipeline. Resource requests/limits trong ví dụ dùng cho lab, không là cấu hình production chung. HPA sẽ ghi `replicas` qua Scale API của `web`.

### 2.2. Dùng autoscaling/v2 thay vì chỉ học field đời cũ

`autoscaling/v2` hỗ trợ nhiều nguồn metric và `behavior`. Các bài cũ có thể dùng `autoscaling/v1` với field `targetCPUUtilizationPercentage` trực tiếp dưới HPA spec. Khi viết manifest mới, ưu tiên `autoscaling/v2` trên cluster có API version phù hợp và mô tả rõ:

~~~yaml
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 60
~~~

Không đặt `targetCPUUtilizationPercentage` vào `autoscaling/v2.spec` như thể là field tương đương.

## 3. Metrics pipeline: từ số đo Pod tới HPA

### 3.1. Resource metrics và metrics-server

CPU/memory HPA thông dụng dùng **Resource Metrics API** `metrics.k8s.io`. Một thành phần như **metrics-server** gom số liệu từ kubelets và cung cấp API metrics qua aggregation layer, để HPA controller đọc được.

~~~mermaid
flowchart LR
    K["Kubelet / container resource stats"] --> MS["metrics-server"]
    MS --> API["metrics.k8s.io API"]
    API --> H["HPA controller"]
    C["Custom metrics adapter"] --> CA["custom.metrics.k8s.io"]
    E["External metrics adapter"] --> EA["external.metrics.k8s.io"]
    CA --> H
    EA --> H
~~~

**metrics-server thường không phải bộ giám sát dài hạn** và không tự cung cấp Prometheus application metrics. `kubectl top pods` cũng truy cập Resource Metrics API; nó hữu ích cho quan sát nhanh nhưng không thay monitoring/tracing.

Preflight read-only:

~~~bash
kubectl get apiservices | grep metrics.k8s.io
kubectl top nodes
kubectl top pods -A
~~~

Trên PowerShell, thay `grep` bằng `Select-String`, hoặc dùng `kubectl get --raw /apis/metrics.k8s.io/v1beta1/pods` nếu có quyền. Một số RBAC chỉ cho phép xem metric trong namespace, không thể `top pods -A`. `kubectl top` chưa có số liệu cũng có thể vì vừa tạo Pod, API chưa hội tụ hoặc metrics-server/certificate/network lỗi.

### 3.2. Custom metrics và external metrics

**Custom metrics** có thể là requests/second của Pod hoặc số liệu gắn với object Kubernetes, cung cấp qua **custom.metrics.k8s.io** bởi adapter. **External metrics** như độ dài queue/tốc độ nhận event đến từ hệ thống bên ngoài, qua **external.metrics.k8s.io** hoặc một operator tương ứng.

| Nguồn metric | API thường dùng | Ví dụ metric | Điều kiện cần |
| --- | --- | --- | --- |
| `Resource` | `metrics.k8s.io` | CPU/memory của Pods | metrics-server/Resource Metrics API |
| `ContainerResource` | `metrics.k8s.io` | CPU/memory của container app cụ thể | HPA/cluster hỗ trợ type và container có requests phù hợp |
| `Pods` | `custom.metrics.k8s.io` | HTTP requests/sec per Pod | Custom metrics adapter |
| `Object` | `custom.metrics.k8s.io` | Metric gắn với Service/Ingress hoặc object khác | Adapter và object selector/mapping phù hợp |
| `External` | `external.metrics.k8s.io` | Queue backlog/stream lag | External adapter và quyền truy cập nguồn metric |

Không có nghĩa `kubectl top` hiện CPU thì HPA có thể tự đọc `http_requests_total` từ Prometheus. Application metric cần adapter/collector, quyền API và cấu hình mapping tương ứng.

### 3.3. Đo cái gì mới phản ánh đúng khả năng phục vụ?

CPU là tín hiệu hợp lý khi throughput của workload gần tỷ lệ với CPU. Nhưng:

- API chủ yếu **đợi database/network** có thể CPU thấp dù p95 latency rất cao.
- Worker đọc **message queue** có backlog tăng nhưng CPU dao động theo I/O.
- Cache hoặc JVM có memory usage cao nhưng không đồng nghĩa thêm Pod sẽ giải quyết leak hoặc pressure.
- Stateful leader xử lý toàn bộ write, follower rảnh: CPU trung bình các Pod thấp có thể che leader bottleneck.
- Một Pod giữ nhiều HTTP/2 connections qua sticky load balancer: CPU trung bình tăng không phản ánh trực tiếp khả năng phân phối các sessions hiện hữu.

Vì vậy chọn metric phải liên hệ **request throughput, queue latency/lag, concurrency, p95/p99 latency và bottleneck chính**. Đặt HPA target trước khi đo capacity một Pod dễ dẫn đến scale nhiều mà SLO không cải thiện.

## 4. Công thức đề xuất số replicas

HPA dựa trên tỷ lệ giữa giá trị metric hiện tại và mục tiêu:

\[
\text{desiredReplicas}
=\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}
{\text{desiredMetricValue}}
\right\rceil
\]

Đây là công thức cốt lõi cho metric phù hợp, **trước** các điều chỉnh theo missing data, Pod readiness, tolerance, stabilization/rate policies và min/max. Đừng lấy công thức tính tay rồi kỳ vọng `status.desiredReplicas` luôn bằng kết quả vào cùng giây quan sát.

### 4.1. Ví dụ CPU

Giả sử Deployment có 3 Pods và:

~~~text
Mỗi Pod request.cpu = 200m
CPU trung bình thực tế = 150m mỗi Pod
=> Utilization trung bình = 150m / 200m = 75%

HPA target averageUtilization = 50%
Replicas hiện tại = 3
Raw desired = ceil(3 × 75/50) = ceil(4.5) = 5
~~~

HPA có thể đề xuất **5 Pods** sau khi áp dụng các quy tắc khác. Nó không tự thêm `CPU request` cho Pod cũ; chỉ yêu cầu workload tăng số Pods.

### 4.2. CPU utilization dựa trên request, không phải limit

~~~yaml
resources:
  requests:
    cpu: 200m
  limits:
    cpu: 500m
~~~

Nếu container dùng **100 millicores (100m)**, utilization so với request là:

~~~text
100m / 200m × 100% = 50%
~~~

Nó **không phải** 100m/500m=20% theo limit. Nếu container dùng 300m với request 200m, utilization có thể đạt **150%**; CPU usage vượt request không nhất thiết bị chặn miễn cluster scheduling/CPU limit/quota cho phép. `limits.cpu` ảnh hưởng CPU throttling, không phải mẫu số mặc định của utilization target.

### 4.3. Requests cần có cho containers liên quan

Nếu metric HPA là resource CPU utilization của Pod, các container liên quan cần có `resources.requests.cpu` thích hợp. Với các Pods/container thiếu CPU request, HPA có thể không tính được CPU utilization và báo metric error. Sidecars do injector thêm vào thường là điểm bị bỏ sót.

Một lựa chọn trên phiên bản hỗ trợ là **ContainerResource metric** để nhắm CPU của **container ứng dụng cụ thể** thay vì tổng hợp ở cấp Pod. Đó không tự giải quyết vấn đề metrics pipeline hay đảm bảo sidecar capacity đã được sizing.

### 4.4. Tolerance hạn chế dao động nhỏ

Giả sử target=50%, metric hiện tại=52%:

~~~text
ratio = 52/50 = 1.04
~~~

Với tolerance khoảng **10%** thường gặp của controller, sai lệch 4% này có thể không gây scale. Các cluster có thể có cờ controller/feature riêng điều chỉnh tolerance; không mã hóa giả định “mọi cluster 10%” vào SLO. Tolerance khác stabilization window: tolerance bỏ qua sai lệch nhỏ, stabilization lọc quyết định scale theo thời gian.

### 4.5. Mỗi metric có một đề xuất riêng

Nếu HPA có CPU target và memory target:

~~~text
Replicas hiện tại: 3
CPU gợi ý:            5
Memory gợi ý:         4
HPA chọn đề xuất cao nhất: 5
~~~

HPA thường chọn **số replicas đề xuất lớn nhất** từ các metrics có thể tính được, rồi áp các giới hạn/policies. Không phải lấy trung bình (5+4)/2. Nếu một metric lỗi và các metric còn lại chỉ đề xuất **scale down**, HPA có thể **không downscale** vì thông tin thiếu; nhưng một metric khác đề xuất scale up vẫn có thể cho phép tăng. Đây là tính bảo thủ có chủ đích, không nhất thiết là bug.

## 5. Missing metrics, Pod readiness và CPU startup

### 5.1. Metric freshness không đồng bộ với trạng thái Pod

Metrics-server thu thập theo chu kỳ; HPA chạy vòng reconcile riêng và Pod mới vừa khởi động cần thời gian xuất hiện trong metrics pipeline. Một Pod `Ready=True` chưa chắc đã có CPU sample. Ngược lại, sample vừa đọc có thể phản ánh workload trước khi rollout/scaling.

Không nên triển khai HPA với yêu cầu “CPU tăng lúc 10:00:00, chính xác 10:00:01 tạo Pod mới”. Controller HPA có sync period cấu hình được (mặc định thường khoảng **15 giây**), metrics-server có scrape cadence và scheduling/boot/readiness lại cần thời gian.

### 5.2. Missing metrics được xử lý thận trọng

Để tránh scale quá mức hoặc scale xuống sai, HPA có thể điều chỉnh cách tính khi thiếu một phần metrics:

- Khi **scale down**, có thể giả định Pods thiếu metrics đang tiêu thụ ở mức tương đối cao để giảm mức giảm replicas.
- Khi **scale up**, có thể giả định Pods thiếu metrics tiêu thụ ít để tránh scale tăng quá mạnh.
- Với CPU, Pods chưa Ready hoặc vừa chuyển Ready có thể được xem xét đặc biệt trong giai đoạn startup.

Đây là tóm tắt hành vi tổng quát của thuật toán. `status.currentMetrics` và giá trị dùng trong tính toán nội bộ **không nhất thiết phản ánh các giả định điều chỉnh**. Phải đọc controller docs/flags nếu cần suy luận chính xác.

### 5.3. Readiness probe quyết định khi nào Pod tham gia phục vụ

Một Pod có thể đã `Running` và tiêu thụ CPU để tải cache/JIT/compile nhưng chưa thể trả request. Readiness probe giúp Service không đưa traffic vào Pod trước khi sẵn sàng, đồng thời trạng thái readiness có ý nghĩa trong cách HPA xử lý một số CPU metrics giai đoạn khởi động.

~~~yaml
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
startupProbe:
  httpGet:
    path: /started
    port: http
  periodSeconds: 5
  failureThreshold: 24
~~~

Đây là **đoạn minh họa**, chỉ dùng khi app có hai endpoints này và named port `http`. Startup probe chỉ giúp giai đoạn startup không bị liveness/readiness probe khác xử lý quá sớm; **nó không tự chứng minh app đã sẵn sàng phục vụ dữ liệu thật**. Readiness cần kiểm thử đúng dependency cần thiết và phản ánh khả năng nhận request mới.

### 5.4. CPU initialization period và initial readiness delay

HPA controller có các tham số dành cho CPU metrics giai đoạn Pod khởi tạo, thường thấy như `--horizontal-pod-autoscaler-cpu-initialization-period` (mặc định thường khoảng **5 phút**) và `--horizontal-pod-autoscaler-initial-readiness-delay` (mặc định thường khoảng **30 giây**). Chúng giúp xử lý CPU spike lúc khởi động và readiness còn chưa ổn định.

Chúng **không phải** thời gian “đợi 5 phút mới được autoscale tất cả Pods” và không thay application readiness. Giá trị thực chịu quản trị cluster; trong managed Kubernetes bạn có thể không được chỉnh những flags này.

### 5.5. Pod Ready và endpoint availability khác HPA desired replicas

~~~text
HPA desiredReplicas: 6
Deployment spec.replicas: 6
Deployment status.replicas: 4
Deployment readyReplicas: 2
Service Ready endpoints: 2
~~~

Có thể có delay tạo Pod/scheduling/image pull/CSI mount/readiness hoặc hệ thống controller chưa hội tụ. **Người dùng chỉ thực sự hưởng capacity tăng khi Pod mới Ready và traffic được đưa tới đúng endpoints**. Vì thế monitor cả desired, current, ready, pending và traffic/latency chứ không chỉ `kubectl get hpa`.

## 6. Điều kiện 1 — Workload có thể nhân bản mà không làm sai dữ liệu

**HPA có thể tăng số Pod của bất kỳ workload phù hợp Scale API, nhưng không kiểm chứng được ứng dụng có scale-safe hay không.** Một workload scale tốt khi thêm replica tạo thêm năng lực xử lý độc lập mà không phá business invariants.

### 6.1. Stateless hoặc state được quản lý ngoài Pod

Một HTTP API lưu session trong RAM riêng của Pod A có thể gặp sự cố khi request tiếp theo đi vào Pod B. HPA tăng replicas làm xác suất chuyển Pod tăng nếu load balancer không sticky. Sử dụng **shared session store**, stateless signed tokens được xác minh đúng, hoặc kiến trúc session replication có kiểm soát.

~~~text
MÔ HÌNH RỦI RO
Client → Service → Pod A: tạo session trong RAM
Client → Service → Pod B: không có session → lỗi 401/session lost

MÔ HÌNH SCALE-SAFE HƠN
Client → Service → Pod A hoặc Pod B
                 ↘ shared session store/database
~~~

`Service.spec.sessionAffinity: ClientIP` chỉ là trợ giúp routing theo source IP, có thể bị ảnh hưởng bởi NAT/proxy, Pod chết, scale down hoặc controller reload; **không thay lưu session bền vững**.

### 6.2. Không phụ thuộc filesystem cục bộ để lưu dữ liệu chia sẻ

Nếu Pod ghi báo cáo vào `/tmp` hoặc `emptyDir` và giả định Pod khác đọc được, thêm replicas không làm dữ liệu đồng bộ. Volume PVC với RWO có thể giới hạn mount cùng node; một PVC RWX cho nhiều Pods dùng chung **không tự đảm bảo concurrent writes an toàn**.

Lựa chọn phụ thuộc workload:

- Dữ liệu dùng chung: database/object storage/shared state store có schema, transactions và backup.
- Mỗi replica cần dữ liệu riêng: StatefulSet/volumeClaimTemplates, replication protocol và consistent routing.
- Tệp tạm: có thể đặt ephemeral khi kết quả có thể tái tạo hoặc không cần chia sẻ.
- Tệp có nhiều writers: phải có locking/transactions/append semantics phù hợp, không chỉ mount RWX.

### 6.3. Idempotency cho workers và retries

Queue consumers thường tăng throughput khi thêm Pod, nhưng một message có thể bị xử lý lại khi Pod crash, ack timeout hoặc scale down. Worker cần:

1. **Idempotent processing** hoặc idempotency key để thao tác lặp không ghi trùng.
2. Acknowledgement/commit sau khi side effect thành công.
3. Retry/backoff và dead-letter queue cho messages độc hại.
4. Cách chuyển partition/lease ownership khi replica tăng/giảm.
5. Graceful SIGTERM để ngừng nhận job mới, hoàn tất/nhả những job dang dở.
6. Cơ chế tránh xử lý đồng thời sai đối với dữ liệu có ordering requirements.

Ví dụ nếu mỗi đơn hàng bị trừ tiền hai lần khi một Job retry, thêm Pod chỉ làm sự cố đến nhanh hơn. **Queue backlog giảm** không đồng nghĩa dữ liệu đúng nếu consumers thiếu idempotency.

### 6.4. Không nhân bản singleton và leader một cách mù quáng

Ứng dụng chạy cron nội bộ, thực hiện schema migration hoặc giữ leader trong RAM có thể thực hiện cùng thao tác khi HPA tăng số Pod. Cần tách scheduler singleton khỏi HTTP servers, dùng leader election có fencing/lease, lock hoặc Job/CronJob đúng semantics; không chờ HPA nhận biết logic business.

StatefulSet có thứ tự ordinal và persistent identity/PVC riêng; vẫn có thể autoscale trong trường hợp **protocol/application hỗ trợ thêm/bớt thành viên**. Ví dụ database cluster thường cần orchestration join/leave, quorum, sharding/replication, không chỉ `replicas++`.

### 6.5. Một replica mới phải thật sự mang lại capacity

Tăng Pod chỉ cải thiện throughput nếu các Pod xử lý công việc tương đối độc lập và **dependency chưa là nút thắt**.

~~~text
Client requests
       |
   2 → 8 API Pods
       |
  Database max_connections = 100
  Database CPU ≈ 100%
       |
  Thêm API Pods → nhiều connections, contention và timeouts hơn
~~~

HPA có thể “đổ thêm dầu vào lửa” khi mọi Pod bị chặn bởi database. Cần connection pooling, rate limiting, caching, queue backpressure, query tuning và capacity planning của downstream. Đừng dùng CPU HPA để chữa một downstream saturation không phụ thuộc CPU frontend.

## 7. Điều kiện 2 — Pod có resource requests và hệ thống đo lường đáng tin cậy

### 7.1. Resource requests là dữ liệu cho cả Scheduler và HPA

~~~yaml
resources:
  requests:
    cpu: 200m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
~~~

- **Scheduler** dùng requests để tìm nodes có đủ allocatable còn lại theo khai báo.
- **HPA CPU utilization** lấy CPU usage so với `requests.cpu`.
- **HPA memory utilization** tính memory usage so với `requests.memory` nếu bạn chọn memory Utilization.
- **Limits** có thể khiến CPU throttling hoặc OOM kill, nhưng không phải target denominator.

Nếu requests quá **thấp** so với usage thông thường, HPA thấy utilization cao và có thể scale quá nhanh; scheduler có thể pack nhiều Pods lên node gây cạnh tranh tài nguyên. Nếu requests quá **cao**, scheduler không đặt đủ Pods, utilization thấp hơn dù application có thể vẫn thiếu năng lực kinh tế/throughput.

### 7.2. CPU metric cần đối chiếu request latency

Một container có CPU request 200m, CPU usage 150m, utilization 75%. Bạn có thể giảm CPU usage bằng cache hoặc offload I/O mà không đổi request throughput; HPA lúc đó giảm số replicas nếu chỉ dùng CPU. Hãy xác minh **mối tương quan metric ↔ SLO** trong tải thực.

CPU throttling do limit thấp có thể giữ CPU observed ở mức giới hạn, khiến throughput không tăng như dự đoán. Không tăng `limits.cpu` một cách tùy tiện trên shared cluster mà không xem resource quotas/cost/node capacity.

### 7.3. Memory metric cần đặc biệt thận trọng

Memory có thể tăng bởi page cache, JVM heap preallocation hoặc app giữ cache khi tải đã giảm. HPA trên memory utilization có thể **scale up mà không giải quyết memory leak**, rồi scale down chậm hoặc không downscale. Memory scaling thích hợp khi metric phản ánh số sessions/in-memory work per Pod và có mô hình capacity đã kiểm chứng.

HPA **không làm memory của Pod hiện tại tăng lên**. Nếu mỗi process cần heap lớn hơn, bạn cần VPA/reconfigure requests/limits và rollout phù hợp, không chỉ thêm Pod.

### 7.4. Sidecar, init container và container resource metrics

Service mesh, telemetry agent hoặc security proxy có thể dùng đáng kể CPU trong Pod. Với Resource CPU, HPA xem metrics Pod-level và requests liên quan, nên sidecar có thể làm metric thay đổi dù app business load không đổi.

Trên các phiên bản hỗ trợ `ContainerResource`, có thể đo riêng container:

~~~yaml
metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: app
      target:
        type: Utilization
        averageUtilization: 60
~~~

Đoạn này chỉ minh họa field cho HPA `autoscaling/v2`; Pod phải có container tên `app`, CPU request phù hợp và cluster phải hỗ trợ metric type. Không mặc định metric container app bỏ qua nhu cầu CPU của sidecar khi quyết định **node capacity**.

### 7.5. Metrics pipeline cũng có failure domain

metrics-server không sẵn, kubelet metrics inaccessible, API aggregation lỗi, TLS credentials lỗi hoặc adapter trả metric trễ có thể làm HPA không tính được. HPA status/events phải được theo dõi như một thành phần của application SLO, nhất là hệ thống chỉ dựa vào autoscaling để đáp ứng peak.

Một `lastScaleTime` cũ không tự chứng minh HPA hỏng: nếu metric đang trong tolerance hoặc stabilization, không scale là bình thường. Kết hợp `currentMetrics`, conditions và hoạt động thực tế của Deployment.

## 8. Điều kiện 3 — Readiness, graceful shutdown và thời gian khởi động

### 8.1. Scale up là một chuỗi không tức thời

~~~text
Metric tăng
  → Metrics pipeline có sample mới
  → HPA controller reconcile
  → HPA update Deployment scale
  → ReplicaSet tạo Pod mới
  → Scheduler tìm node, có thể phải chờ node autoscaler
  → Pull image, mount volumes, init/startup
  → Readiness=True
  → EndpointSlice/Service/Gateway cập nhật
  → Request mới thực sự vào Pod mới
~~~

**Thời gian hữu ích của autoscaling** là tổng các độ trễ này. Với app khởi động 90 giây, HPA không thể ngăn mọi latency spike ở 5 giây đầu của flash sale chỉ bằng CPU target. Cần buffer capacity, pre-warm, scheduled scaling hoặc queue-based smoothing khi phù hợp.

### 8.2. Readiness đúng để tránh scale làm tăng lỗi

Một app vừa start đã `Running` nhưng cần tải model/cache trước khi phục vụ. Readiness probe trả `200` quá sớm khiến Service đưa request vào Pod chưa sẵn; HPA tăng thêm Pods làm tỷ lệ lỗi tăng.

Thiết kế:

- Startup probe dành cho quá trình boot dài.
- Readiness phản ánh khả năng nhận traffic, không chỉ process alive.
- Liveness độc lập, tránh restart storm khi downstream tạm lỗi.
- Graceful SIGTERM để ngừng nhận request/job mới rồi drain in-flight work.
- Thời gian `terminationGracePeriodSeconds` phù hợp request timeout và message processing.

`Deployment.spec.minReadySeconds` giúp xác định khi nào Pod được tính **Available** đối với rollout; nó **không tự trì hoãn Service endpoint traffic** sau khi Pod Ready. Nếu cần không nhận traffic, readiness phải phát tín hiệu chính xác.

### 8.3. Scale down nguy hiểm với kết nối đang mở

HPA có thể giảm `spec.replicas`, Deployment controller chọn Pod để terminate theo semantics riêng. Kết nối HTTP keep-alive, WebSocket/gRPC streams hoặc jobs đang xử lý có thể bị cắt nếu app không graceful.

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: app
      image: example.invalid/app:placeholder
      # App phải tự xử lý SIGTERM/draining; dòng ví dụ không tự làm.
~~~

**Không apply mẫu trích đoạn có image giả.** Trước khi downscale production, kiểm chứng Pod termination hooks, idle/in-flight timeout, Service endpoint propagation, LB drain và worker ack/lease semantics.

### 8.4. PodDisruptionBudget không chặn mọi kiểu downscale

`PodDisruptionBudget` điều tiết một số voluntary evictions qua **Eviction API**, chẳng hạn quá trình drain node. **PDB không phải hàng rào bảo đảm HPA hoặc Deployment controller không thể giảm replicas**, và không bảo vệ tuyệt đối khi node crash.

Với availability, cần phối hợp minReplicas, Deployment update strategy, PDB cho node maintenance, topology spread, application drain và thử nghiệm failover. Đừng dùng PDB như một `minReplicas` thứ hai cho HPA.

## 9. Điều kiện 4 — Cluster có chỗ chạy thêm Pod

### 9.1. HPA quyết định replicas, Scheduler quyết định placement

Giả sử HPA muốn tăng từ 3 lên 8 Pods nhưng cluster chỉ còn CPU đủ cho một Pod. HPA có thể cập nhật desired=8, trong khi nhiều Pods nằm `Pending`:

~~~text
HPA desiredReplicas: 8
Deployment spec.replicas: 8
Pods Ready: 4
Pods Pending: 4
Pod events: FailedScheduling / Insufficient cpu
~~~

Đây không nhất thiết là lỗi HPA. Scheduler chưa tìm được node có CPU/memory, taints/tolerations, node affinity, topology spread hoặc volume topology tương thích.

### 9.2. Node autoscaling phụ thuộc cơ chế và hạ tầng

Nếu có Cluster Autoscaler hoặc node provisioner tương đương, Pods Pending do thiếu capacity có thể kích hoạt mở rộng node pool. Tuy vậy:

- Node group đã đạt max size hoặc quota cloud.
- Không có instance type khớp Pod requests/affinity.
- Taints/tolerations và topology policy ngăn scheduling.
- Node mới boot chậm hoặc image/CSI/CNI daemon chưa sẵn.
- Node pool scale-out bị chặn bởi cloud permissions/instance availability.

HPA **không tự cài** node autoscaler. Kể cả khi có, phải tính tổng thời gian từ metric đến Pod Ready và chi phí nodes nhàn rỗi.

### 9.3. ResourceQuota, LimitRange và affinity constraints

Namespace có `ResourceQuota` giới hạn `pods`, `requests.cpu` hoặc `limits.cpu`; ReplicaSet có thể bị từ chối tạo Pod mới dù HPA tăng replicas. `LimitRange` có thể đặt default requests/limits hoặc yêu cầu cấu hình hợp lệ.

~~~bash
kubectl -n <NAMESPACE> get resourcequotas,limitranges
kubectl -n <NAMESPACE> describe resourcequota
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Không tự tăng quota production chỉ để HPA đạt maxReplicas; phải đánh giá ngân sách, mức độ ưu tiên các tenant khác và cluster capacity.

### 9.4. Topology spread và maxSurge khi rollout

Một Deployment có `replicas=5`, `maxSurge=1` có thể có **sáu Pod** trong rollout ngay cả khi HPA `maxReplicas=5`, vì surge Pods được tạo theo chiến lược Deployment. HPA maxReplicas giới hạn desired scale của workload chứ **không trực tiếp áp trần mọi Pod tồn tại tạm thời do rollout**.

Nếu scheduler không tìm được placement cho surge Pod, rollout có thể bị chậm. Tính capacity dự phòng cho vừa autoscaling vừa cập nhật image, rồi theo dõi `readyReplicas` thay vì chỉ desiredReplicas.

## 10. HPA behavior: scale nhanh nhưng không dao động liên tục

Một HPA nhạy quá mức có thể tăng/giảm replicas liên tục khi CPU dao động, gây kéo image, restart connections, làm cache bị cold và tăng chi phí. `spec.behavior` cho phép giới hạn tốc độ thay đổi và stabilization theo hướng.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 2
  maxReplicas: 10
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
      selectPolicy: Max
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
        - type: Pods
          value: 1
          periodSeconds: 60
~~~

**Ý nghĩa định hướng, không phải cam kết thời điểm chính xác:**

- Scale up không có stabilization delay trong ví dụ, nhưng vẫn chịu metrics/sync/tolerance/capacity.
- `scaleUp.selectPolicy: Max` chọn policy cho mức thay đổi lớn hơn trong các policy được khai báo, phù hợp muốn mở nhanh trong giới hạn.
- `scaleDown.stabilizationWindowSeconds: 300` cân nhắc các đề xuất trong cửa sổ khoảng năm phút, giúp tránh giảm đột ngột sau spike ngắn.
- `scaleDown.selectPolicy: Min` chọn mức giảm thận trọng hơn giữa các policy đã cấu hình.
- `periodSeconds` xác định khung thời gian rate policy, **không phải interval HPA chắc chắn gọi API đúng mỗi 60 giây**.

### 10.1. Stabilization window là gì?

Giả sử metric CPU giảm đột ngột từ mức cần 8 Pods xuống mức chỉ cần 2 Pods, nhưng request có thể tăng lại một phút sau. Không có stabilization, HPA giảm nhanh rồi lại tăng, tạo **flapping**. Downscale stabilization giữ lại những đề xuất cao hơn trong cửa sổ quan sát trước đó theo quy tắc controller.

Việc tăng cửa sổ giảm rủi ro gián đoạn nhưng giữ Pod nhàn rỗi lâu hơn, tăng chi phí. Với traffic có spike ngắn, nên dùng dữ liệu load test và chi phí SLO để chọn, không áp một cấu hình cố định cho mọi service.

### 10.2. Không nhầm policy với min/max

`minReplicas` và `maxReplicas` là ranh giới số replicas; `behavior` giới hạn **tốc độ** thay đổi. Nếu metric đề xuất 30 Pods, maxReplicas=10 thì HPA không scale lên 30 dù scaleUp policy cho phép tăng nhanh.

### 10.3. Cấu hình mặc định và version

Các default scaleUp/scaleDown behavior của HPA có thể được Kubernetes controller xác định khi không khai báo `behavior`. Ví dụ downscale stabilization mặc định thường khoảng **300 giây**. Khi thiết kế SLO và nâng cấp cluster, kiểm tra tài liệu của phiên bản/kube-controller-manager thực tế thay vì dựa vào defaults nhớ từ một bản phát hành cũ.

## 11. Phối hợp HPA với GitOps, kubectl scale và VPA

### 11.1. Tránh hai controllers cùng ghi `spec.replicas`

HPA ghi workload `replicas` qua `scale` API. Nếu GitOps hoặc một script liên tục re-apply Deployment manifest có `spec.replicas: 2`, trong khi HPA đang điều khiển 2→6, hai bên có thể **tranh chấp desired state**:

~~~text
GitOps apply replicas=2
       ↓
HPA scale replicas=6
       ↓
GitOps reconcile về replicas=2
       ↓
HPA lại scale lên...
~~~

Trong môi trường HPA sở hữu số replicas, cần cấu hình GitOps **không liên tục ép `replicas`** ngoài ý định, theo phương thức quản lý field ownership/ignore differences phù hợp với công cụ. Không xóa HPA chỉ vì một lần `kubectl scale` “không giữ được” giá trị mới.

### 11.2. `kubectl scale` là thay đổi tạm nếu HPA đang active

~~~bash
kubectl -n <NAMESPACE> scale deployment/<NAME> --replicas=5
~~~

Nếu HPA vẫn quản lý deployment, nó có thể ghi đè giá trị này ở lần reconcile tiếp. Muốn thay đổi capacity policy lâu dài, phải thay HPA min/max/metric/behavior theo quy trình; đừng dựa vào một lần scale thủ công không có ownership rõ.

### 11.3. HPA và VPA cần cùng một chiến lược

VPA có thể điều chỉnh `requests.cpu`/memory requests trong khi HPA CPU utilization dùng **requests làm mẫu số**. Nếu hai controllers cùng dùng CPU/memory cho các quyết định khác nhau, có thể tạo interaction khó dự đoán. Một mô hình thường cân nhắc là HPA theo **custom/external metric** (ví dụ RPS/queue) trong khi VPA chỉ quản lý resource requests theo policy có kiểm soát; nhưng vẫn cần đánh giá compatibility và rollout behavior theo version.

Không ngầm giả định cài HPA thì VPA đã có; VPA thường là addon riêng. Nếu app runtime có giới hạn memory cố định, VPA cập nhật requests nhưng không đặt giới hạn phù hợp có thể không giải quyết OOM.

### 11.4. KEDA và operator quản lý HPA

Với event-driven autoscaling operator như KEDA, operator có thể **tạo và sở hữu HPA**. Nếu bạn sửa HPA đó bằng tay hoặc tạo HPA khác nhắm cùng Deployment, dễ xảy ra controller ownership conflicts. Hãy sửa **nguồn cấu hình operator** theo quy trình thay vì tranh quyền trên HPA sinh tự động.

### 11.5. Scale-to-zero không phải mặc định HPA CPU

HPA truyền thống thường dùng `minReplicas ≥ 1` khi tự lấy resource CPU/memory metrics. HPA không có sẵn một cơ chế phổ quát để đánh thức ứng dụng từ 0 replica chỉ dựa trên CPU của Pods **đang không tồn tại**. Một số feature/extension hỗ trợ min=0 với external/object metrics và điều kiện riêng, nhưng không nên quảng bá như một tính năng bảo đảm của mọi HPA trong mọi cluster.

Khi thực sự cần scale-to-zero, đánh giá event-driven autoscaler/queue activation, HTTP proxy activation, startup latency và khả năng cold-start. Hệ thống cần có **tín hiệu nhu cầu độc lập với Pods đã bị scale về 0**.

## 12. Custom/External metrics: mở rộng theo việc cần xử lý

### 12.1. Khi nào CPU không phải tín hiệu tốt?

Một queue worker có thể tốn ít CPU trong lúc đợi database. Nếu backlog tăng 100→10.000 messages, HPA CPU target có thể không scale vì average CPU thấp. Phù hợp hơn có thể là **queue depth, consumer lag hoặc số tasks mỗi Pod có thể xử lý trong một khoảng SLO**.

Ví dụ target 20 messages mỗi Pod:

~~~text
Backlog hiện tại: 180 messages
Target: 20 messages / Pod
Số Pods cần xấp xỉ: ceil(180 / 20) = 9
~~~

Đó là mô hình capacity sơ bộ; thực tế còn arrival rate, processing rate per worker, retry rate, concurrency, partition count và downstream limits. Một message cần xử lý 100 ms khác một message cần hai giờ; **chỉ queue depth không đủ** để thiết kế SLO nếu thời gian xử lý biến động lớn.

### 12.2. Ví dụ External metric

~~~yaml
# Trích HPA autoscaling/v2 spec, chỉ áp dụng nếu adapter có metric đúng tên.
metrics:
  - type: External
    external:
      metric:
        name: example_queue_depth
        selector:
          matchLabels:
            queue: orders
      target:
        type: AverageValue
        averageValue: "20"
~~~

**Không apply ví dụ này trên cluster chưa có adapter** vì `example_queue_depth` là tên minh họa, không phải metric có sẵn. `AverageValue` có ý nghĩa phân bổ tổng giá trị metric trên số Pods khi tính đề xuất; `Value` có semantics khác. Cần biết metric có scope nào, adapter có quyền đọc không và thông tin mới đến đâu.

### 12.3. Metric bị trễ có thể gây scale lệch nhịp

Custom/external metrics có thể trễ do exporter scrape, aggregation windows, adapter cache hoặc backend metrics service. Nếu HPA dùng số liệu từ ba phút trước nhưng traffic có spike trong vài giây, scale thường không bắt kịp. Ngược lại khi backlog vừa được xử lý, metric trễ có thể giữ replicas quá lâu. Hãy đo data freshness và bổ sung early-warning/scheduled capacity nếu ứng dụng có peak dự đoán được.

### 12.4. Không dùng traffic generator vô hạn trong production

Khi load test, tải phải có **ramp-up, giới hạn request rate/time, rollback và quan sát downstream**. HPA có thể scale nhiều Pods, làm tăng kết nối DB, egress cost hoặc cloud node count. Không tấn công endpoint production/Internet để “xem HPA hoạt động” và không đưa thông tin đăng nhập thật vào script tải.

## 13. Lab: từ một Deployment tới HPA với CPU metric

Lab sử dụng namespace riêng **`hpa-conditions-lab`**; một Deployment web dùng image demo của Kubernetes, một Service ClusterIP, một HPA giới hạn **1–4 Pods**, và một Pod load generator có thời gian chạy **hữu hạn**. Không mở NodePort/LoadBalancer, không chỉnh flags control plane hay cài metrics-server/cluster autoscaler thay mặt platform.

**Yêu cầu an toàn:** chỉ chạy trên cluster thử nghiệm được phép dùng và có CPU/Pod quota đủ cho tối đa bốn web Pods cùng load generator. Dù HPA giới hạn bốn replicas, node autoscaler nếu đang hoạt động có thể thêm nodes và phát sinh chi phí; đo budget/capacity trước. Không chạy workload tạo tải vào namespace production.

### 13.1. Preflight: context, metrics API và quyền

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get --raw /apis/metrics.k8s.io/v1beta1/nodes
kubectl top nodes
~~~

Kết quả mong đợi: cluster truy vấn được `metrics.k8s.io`, có nodes Ready và còn resources. Nếu nhận:

~~~text
error: Metrics API not available
~~~

hoặc `kubectl top` không trả số liệu sau khi chờ hội tụ, **không áp HPA với kỳ vọng hoạt động bằng CPU metric**. Hãy kiểm tra với platform owner về metrics-server/aggregation API và quyền truy cập; không tự cài/addon bằng quyền cluster-admin trên cluster dùng chung.

Một số cluster có RBAC chặn xem node metrics dù namespace-scoped Pod metrics hoạt động; khi đó dùng lệnh `kubectl top pods -n <NAMESPACE>` sau khi tạo Pod và nhờ owner xác nhận pipeline.

### 13.2. Tạo namespace riêng

~~~bash
kubectl create namespace hpa-conditions-lab
kubectl -n hpa-conditions-lab get resourcequotas,limitranges
~~~

Nếu namespace đã tồn tại hoặc có tài nguyên của người khác, **không xóa hoặc ghi đè**. Chọn namespace thử nghiệm được phép theo quy trình tổ chức và sửa namespace trong các manifest mẫu.

### 13.3. Tạo Deployment và Service

Lưu file `web-workload.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: hpa-conditions-lab
  labels:
    app: web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.k8s.io/hpa-example
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          terminationMessagePolicy: FallbackToLogsOnError
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: hpa-conditions-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

Đây là image demo dành cho học tập, không là app production hoặc image đã được kiểm tra theo supply-chain policy của tổ chức. Nếu registry bị chặn, yêu cầu image mirror được phê duyệt và **có hành vi CPU đáp ứng request** trước khi kết luận HPA lỗi.

~~~bash
kubectl apply -f web-workload.yaml
kubectl -n hpa-conditions-lab rollout status deployment/web --timeout=180s
kubectl -n hpa-conditions-lab get deployment,service,pods -o wide
kubectl -n hpa-conditions-lab top pods
~~~

Nếu `kubectl top pods` chưa có số liệu ngay sau Pod Ready, đợi vài chu kỳ metrics collection. Kiểm tra Events và metrics API trước khi triển khai generator; không coi việc image pull thành công là bảo đảm metric pipeline đã sẵn sàng.

### 13.4. Áp HPA autoscaling/v2

Lưu `web-hpa.yaml`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web-hpa
  namespace: hpa-conditions-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 1
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 120
~~~

Trong ví dụ, `maxReplicas:4` giới hạn số replicas HPA đề xuất; `scaleUp` giới hạn tốc độ tăng theo chính sách một số Pod trong mỗi cửa sổ và `scaleDown` giữ lại đề xuất cao trong khoảng 120 giây để dễ quan sát. Đây là **chính sách lab**, không phải giá trị nên áp mặc định production.

~~~bash
kubectl apply -f web-hpa.yaml
kubectl -n hpa-conditions-lab get hpa
kubectl -n hpa-conditions-lab describe hpa web-hpa
kubectl -n hpa-conditions-lab get hpa web-hpa -o yaml
~~~

Khi metrics chưa đến, `TARGETS` có thể hiện `<unknown>/50%`. Không có nghĩa YAML HPA sai; xem `conditions`/Events để biết còn chờ sample, thiếu CPU requests hay metrics API không sẵn.

### 13.5. Load generator có giới hạn thời gian

Lưu `loadgen.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: loadgen
  namespace: hpa-conditions-lab
  labels:
    app: loadgen
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: loadgen
      image: docker.io/library/busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Gửi HTTP requests tới Service web; dừng sau 180 giây."
          timeout 180 sh -c '
            while :; do
              wget -T 3 -qO- http://web:80/ >/dev/null || true
              sleep 0.1
            done
          '
          echo "Load generator đã kết thúc."
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
~~~

**Giới hạn tải:** một Pod, requests tuần tự và ngủ 0,1 giây giữa mỗi request, chấm dứt bởi `timeout 180` và `restartPolicy: Never`. Tuy nhiên tổng request rate phụ thuộc network latency/response time; môi trường rất nhỏ có thể vẫn chịu tải đáng kể. Nếu lab thuộc hệ thống có giới hạn nghiêm ngặt, giảm thời gian/tốc độ và được owner phê duyệt trước.

~~~bash
kubectl apply -f loadgen.yaml
kubectl -n hpa-conditions-lab get pod loadgen -o wide
kubectl -n hpa-conditions-lab logs pod/loadgen
~~~

Pod có thể chuyển `Succeeded` sau thời hạn. Vì `restartPolicy: Never`, nó không chạy lại vô hạn. Nếu chính sách image/PodSecurity/NetworkPolicy chặn Pod, kiểm tra Events; **không nới NetworkPolicy hoặc tăng quyền cluster** chỉ để tạo tải.

### 13.6. Quan sát HPA, Deployment và Pods trong khi tải

Trong terminal khác (hoặc chạy từng lệnh nhiều lần):

~~~bash
kubectl -n hpa-conditions-lab get hpa web-hpa -w
~~~

Quan sát ở terminal khác:

~~~bash
kubectl -n hpa-conditions-lab get deployment web -o wide
kubectl -n hpa-conditions-lab get pods -o wide
kubectl -n hpa-conditions-lab top pods
kubectl -n hpa-conditions-lab describe hpa web-hpa
kubectl -n hpa-conditions-lab get endpointslices \
  -l kubernetes.io/service-name=web -o wide
~~~

**Kỳ vọng có điều kiện:** nếu load tạo CPU utilization vượt ngưỡng và metrics pipeline hoạt động, HPA có thể đề xuất tăng replicas tới tối đa bốn theo rate policy. Nhưng **không bảo đảm phải scale đủ bốn**: hardware, request latency, load generator, throttling, metrics freshness và behavior có thể khiến CPU không vượt target đủ lâu.

Theo dõi đồng thời:

~~~text
HPA:          TARGETS, MINPODS, MAXPODS, REPLICAS
Deployment:   spec.replicas, status.replicas, readyReplicas
Pods:         Running / Pending / ContainerCreating, Ready condition
Endpoints:    Service có bao nhiêu backend Ready
Metrics:      CPU current usage/requests của từng Pod
~~~

Nếu HPA tăng replicas nhưng Pods Pending, hãy điều tra scheduling/quota. Nếu HPA tăng và Pods Ready nhưng không thấy cải thiện throughput, xem load generator, metric tương quan với request và khả năng load balancing/backends.

### 13.7. Khi generator dừng, HPA có thể giảm replicas chậm

~~~bash
kubectl -n hpa-conditions-lab get pod loadgen -o wide
kubectl -n hpa-conditions-lab logs pod/loadgen --tail=20
kubectl -n hpa-conditions-lab describe hpa web-hpa
kubectl -n hpa-conditions-lab get deployment web -o wide
~~~

Sau khi hết tải, CPU giảm nhưng HPA **không nhất thiết downscale lập tức**: còn metrics collection delay, tolerance và `scaleDown.stabilizationWindowSeconds:120`. Hãy quan sát một khoảng phù hợp; không xóa Pod ứng dụng bằng tay chỉ vì replica count chưa giảm sau vài giây.

Nếu generator chưa kết thúc và cần dừng sớm:

~~~bash
kubectl -n hpa-conditions-lab delete pod loadgen --ignore-not-found=true
~~~

### 13.8. Cleanup và tránh để lại workload đốt CPU

Trước cleanup, xác nhận tên namespace và không có dữ liệu quan trọng:

~~~bash
kubectl -n hpa-conditions-lab get pods,deployments,services,hpa
kubectl -n hpa-conditions-lab delete pod loadgen --ignore-not-found=true
~~~

Nếu bạn muốn giữ Deployment để tiếp tục học nhưng ngừng autoscaling, có thể xóa HPA lab và điều chỉnh replicas theo quy trình:

~~~bash
# Chỉ trong namespace lab, khi cần dừng HPA nhưng giữ Deployment:
kubectl -n hpa-conditions-lab delete hpa web-hpa
kubectl -n hpa-conditions-lab scale deployment/web --replicas=1
~~~

Để dọn sạch lab, chỉ khi **namespace do bạn tạo riêng và không có tài nguyên của người khác**:

~~~bash
kubectl delete namespace hpa-conditions-lab
~~~

Việc xóa namespace xóa toàn bộ tài nguyên namespaced bên trong, không dùng với namespace dùng chung. HPA demo không tạo PVC hoặc LoadBalancer, nhưng nếu node autoscaler đã bổ sung nodes vì tải, việc thu hồi node và chi phí cloud phụ thuộc cluster policy; giám sát provider theo quyền phù hợp.

## 14. Đọc status và conditions HPA đúng cách

### 14.1. Lệnh quan sát trước khi sửa

~~~bash
kubectl -n <NAMESPACE> get hpa
kubectl -n <NAMESPACE> describe hpa <HPA_NAME>
kubectl -n <NAMESPACE> get hpa <HPA_NAME> -o yaml
kubectl -n <NAMESPACE> get deployment <TARGET_NAME> -o yaml
kubectl -n <NAMESPACE> get pods -o wide --show-labels
kubectl -n <NAMESPACE> top pods
kubectl -n <NAMESPACE> get events --sort-by=.lastTimestamp
~~~

Đọc HPA spec và status riêng:

| Trường | Diễn giải |
| --- | --- |
| `spec.scaleTargetRef` | Workload HPA đang nhắm |
| `spec.minReplicas/maxReplicas` | Ranh giới điều khiển |
| `spec.metrics` | Nguồn metric và target |
| `spec.behavior` | Stabilization/rate policies |
| `status.currentReplicas` | Số replicas hiện tại HPA quan sát |
| `status.desiredReplicas` | Số HPA mong muốn sau quyết định hiện tại |
| `status.currentMetrics` | Metrics controller báo lại; không nhất thiết bằng adjusted values nội bộ |
| `status.lastScaleTime` | Lần scale gần nhất được ghi nhận, không phải nhịp reconcile |
| `status.conditions[]` | AbleToScale, ScalingActive, ScalingLimited và reason/message |

### 14.2. AbleToScale

`AbleToScale` mô tả khả năng HPA tiếp cận, đọc/ghi scale subresource và thực hiện scale decision theo logic controller. `False`/reason tương ứng có thể xuất hiện khi scale target không tìm thấy, quyền controller API lỗi hoặc điều kiện scale chưa được phép. `True` không bảo đảm có node cho Pods mới.

### 14.3. ScalingActive

`ScalingActive` cho biết HPA có thể tính toán metric/desired replicas cho mục tiêu hay không. `False` thường gợi ý metric pipeline/configuration chưa sẵn, ví dụ `FailedGetResourceMetric`, adapter trả lỗi hoặc không có CPU requests. Kiểm tra **message** để biết nguyên nhân cụ thể.

### 14.4. ScalingLimited

`ScalingLimited=True` thường cho biết đề xuất bị giới hạn bởi min/max hoặc policy normalization; ví dụ CPU rất cao nhưng `maxReplicas=4`. Đây có thể là hành vi đúng của guardrail, không phải controller lỗi. Đo SLO và capacity để quyết định có nên thay maxReplicas, sửa bottleneck hay thiết kế sẵn buffer capacity.

### 14.5. Conditions có thể chưa phản ánh trạng thái mới nhất

Kubernetes controllers reconcile bất đồng bộ. Khi vừa apply HPA, đổi Deployment image hoặc metric adapter, `status` và Events có thể chưa cập nhật. Dùng quan sát theo thời gian thay vì suy luận từ một snapshot, nhưng đặt timeout/alerting rõ khi HPA không hội tụ.

## 15. Troubleshooting theo đường metric → HPA → Pods

### 15.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| `kubectl top` báo Metrics API unavailable | metrics-server/aggregation/kubelet metrics lỗi, RBAC | APIService, metrics-server owner, kubelet/network/TLS |
| HPA hiển thị `<unknown>/50%` | Chưa có metrics samples, thiếu CPU requests, adapter lỗi | `describe hpa`, `top pods`, PodSpec |
| `FailedGetResourceMetric` | CPU/memory metrics thiếu hoặc requests không đủ | Containers/sidecars requests, Resource Metrics API |
| `FailedComputeMetricsReplicas` | HPA không tính được metric cần thiết | HPA conditions/reasons, adapter responses |
| HPA `AbleToScale=False` | Scale target sai, quyền hoặc scale subresource không có | `scaleTargetRef`, target existence, API controller logs |
| HPA `ScalingActive=False` | Không có metric hợp lệ hoặc nguồn metric lỗi | HPA status/currentMetrics, metrics API |
| HPA `ScalingLimited=True` | Vấp `minReplicas`/`maxReplicas` hoặc rate policies | HPA spec và `behavior` |
| CPU cao nhưng HPA không tăng | Tolerance, CPU startup, thiếu samples, maxReplicas, target sai | Requests vs usage, conditions, readiness, limits |
| CPU thấp nhưng HPA không giảm ngay | Downscale stabilization, missing metrics, minReplicas | `behavior.scaleDown`, target, events |
| HPA muốn 8 Pods nhưng chỉ có 3 Ready | Pod Pending, image pull/CSI, quotas, startup/readiness | Deployment status, Pod events, scheduler |
| Pod Pending với `Insufficient cpu` | Node capacity không đủ so với requests | Node allocatable, HPA desired, node autoscaler |
| Pod tạo không được do quota | ResourceQuota/LimitRange hoặc policy admission | ReplicaSet events, quota usage |
| Scale nhanh nhưng p95 vẫn xấu | DB/queue/lock/network bottleneck hoặc app không scale-safe | Downstream saturation, tracing, per-Pod throughput |
| HPA luôn dao động 2↔5 | Metric noisy, target/requests sai, behavior chưa phù hợp | Metric history, tolerance, stabilization |
| Traffic không đều sau khi scale | Keep-alive, sessionAffinity, sticky ingress/Gateway, topology | Per-Pod connections/requests, EndpointSlice |
| HPA tăng replica trong rollout nhưng Pending | maxSurge/capacity/scheduling constraints | Deployment strategy, Pod events, cluster resources |
| GitOps và HPA liên tục đổi replicas | Cả hai ghi `spec.replicas` | Deployment managed fields, GitOps diff/ignore |
| HPA thay đổi sau khi `kubectl scale` | HPA đang là controller của desired replicas | HPA target và events |
| CPU utilization quá cao dù usage thấp | `requests.cpu` quá nhỏ | `kubectl top` vs PodSpec requests |
| CPU usage chạm limit và throttling | CPU limits/quotas hạn chế throughput | Cgroup metrics, throttling counters, app latency |
| Metrics của sidecar chi phối | HPA Resource Pod-level thay vì app-specific | Per-container requests/usage, ContainerResource metric |
| HPA on queue không hoạt động | External metric adapter không có metric/credentials | External Metrics API, adapter/queue permission |
| HPA scale nhưng Job xử lý trùng | Worker không idempotent/lease/ack sai | Application logs, queue semantics, transactions |

### 15.2. Quy trình khoanh vùng từng lớp

~~~text
1. Metric có tồn tại, cập nhật và có đơn vị đúng không?
  ↓
2. HPA target/metric type/scaleTargetRef có đúng không?
  ↓
3. CPU requests của mọi container liên quan có phù hợp?
  ↓
4. HPA status: ScalingActive / AbleToScale / ScalingLimited?
  ↓
5. HPA desired replicas đã thay đổi chưa?
  ↓
6. Workload controller tạo Pods đủ số lượng chưa?
  ↓
7. Scheduler / quotas / affinity / node autoscaler có cho Pods chạy?
  ↓
8. Pod startup/readiness và Service endpoints đã cập nhật?
  ↓
9. Traffic đã tới Pods mới? Throughput/latency có cải thiện?
  ↓
10. Downstream/storage/session/idempotency có giới hạn?
~~~

Nếu lỗi ở bước 1–4, tập trung metrics/HPA. Nếu HPA đã đổi desired nhưng Pods Pending, tập trung scheduling/capacity. Nếu Pods đều Ready mà throughput không cải thiện, tập trung **ứng dụng và dependencies**, không lặp đi lặp lại thay CPU target theo cảm tính.

### 15.3. Debug từ requests thay vì limits

~~~bash
kubectl -n <NAMESPACE> get deployment <DEPLOYMENT> \
  -o jsonpath='{.spec.template.spec.containers[*].name}{"\n"}{.spec.template.spec.containers[*].resources.requests.cpu}{"\n"}'
kubectl -n <NAMESPACE> top pods
kubectl -n <NAMESPACE> describe hpa <HPA_NAME>
~~~

Lệnh JSONPath ở trên in một số giá trị theo thứ tự danh sách containers, hữu ích để nhìn nhanh nhưng không luôn ghép rõ từng container với request. Với Pod nhiều containers, đọc `kubectl get deployment -o yaml` để đối chiếu tên container, requests và sidecar injection. Không suy từ việc có `limits.cpu` rằng đã có request CPU hợp lệ cho HPA.

### 15.4. Không dùng xóa metrics-server/controller để reset

Nếu HPA báo lỗi metric, **không tự restart kube-controller-manager, xóa APIService hoặc chỉnh kube-system** trên cluster dùng chung. Đọc events, hỏi platform owner về metrics-server/adapter và xác minh lỗi từ kubelet/TLS/network theo runbook được phê duyệt.

## 16. Case study 1 — HPA tăng replicas nhưng latency vẫn xấu

**Bối cảnh:** một dịch vụ checkout có hai Pods, CPU utilization khoảng 90% so với requests, HPA target 60%, maxReplicas=10. Trong giờ cao điểm HPA tăng đến tám Pods và tất cả đều Ready; tuy nhiên p95 latency tăng từ 200 ms lên 3 giây.

Các quan sát:

~~~text
HPA ScalingActive=True
HPA desiredReplicas=8
Deployment readyReplicas=8
Service Ready endpoints=8
CPU utilization giảm từ 90% xuống 45%

Database:
  CPU gần 100%
  Connection pool thường full
  Query latency tăng, lock wait time tăng

HTTP:
  5xx/timeouts vẫn tăng dù HPA đã scale
~~~

### Phân tích

HPA đã làm đúng việc: tăng số API Pods và giảm CPU load trung bình của mỗi Pod. Nhưng **khả năng phục vụ end-to-end bị giới hạn bởi database**. Tăng API Pods còn có thể tạo thêm connection attempts và làm DB nghẽn hơn.

Hướng xử lý phù hợp:

1. Dùng tracing và DB metrics để xác định bottleneck thật, không chỉ nhìn HPA CPU.
2. Giới hạn connection pool tổng, thêm backpressure/rate limiting và tối ưu các query gây lock.
3. Cân nhắc cache, async queue và read replicas nếu workload/data consistency cho phép.
4. Chọn metrics HPA phù hợp với năng lực phục vụ của tầng này: concurrency/RPS hoặc queue backlog sau khi có guardrails, không mặc định “CPU càng nhiều Pod càng tốt”.
5. Giữ `maxReplicas` theo capacity của downstream; đặt alert khi ScalingLimited=True và SLO xấu.

**Kết luận case:** HPA thành công không đồng nghĩa mục tiêu kinh doanh/SLO được đáp ứng. Scale-safety phải được đo **qua toàn hệ thống**.

## 17. Case study 2 — Queue worker tăng replicas và xử lý trùng đơn hàng

**Bối cảnh:** worker đọc message từ queue. Ban đầu một Pod, mọi message được xử lý tuần tự. Nhóm kỹ sư thêm HPA theo external metric `queue_depth` và scale lên mười Pods khi queue backlog tăng.

Một lần worker A đã ghi thanh toán nhưng crash trước khi ACK. Queue phát lại message cho worker B, và ứng dụng thực hiện thanh toán lần nữa.

### Phân tích

HPA không tạo duplicate message; **cơ chế at-least-once delivery và side effect thiếu idempotency** tạo lỗi. Khi scale lên nhiều consumers, số tình huống xảy ra đồng thời cũng tăng và dễ làm lộ race condition.

Các biện pháp:

- Dùng idempotency key theo order/payment ID tại data store hỗ trợ uniqueness/transaction.
- Thiết kế ACK sau commit, retry có backoff và DLQ cho bản tin lỗi.
- Với dữ liệu yêu cầu ordering, cân nhắc partition key, consumer group, lease/fencing.
- Graceful SIGTERM: tạm dừng nhận message mới, xử lý/ACK hoặc nhả lease theo deadline.
- Scale dựa trên backlog + processing lag + **năng lực thực** của một worker, không chỉ queue depth.

**Kết luận case:** trước khi bật HPA, ứng dụng worker phải được thiết kế để có thể chạy nhiều instances mà vẫn đúng nghiệp vụ.

## 18. Case study 3 — CPU metric thấp nhưng Pod chưa đủ năng lực nhận tải

**Bối cảnh:** mỗi Pod API cần 70 giây để tải model và warm cache. HPA đã tăng `spec.replicas` từ 2 lên 6, nhưng trong 70 giây đầu chỉ có hai Pod Ready. Người dùng gặp 503/latency spike.

~~~text
0s:   Traffic tăng, 2 Pods Ready
20s:  HPA muốn 6 replicas
30s:  Scheduler tạo 4 Pods mới, đang startup
60s:  4 Pods mới vẫn Ready=False
95s:  Pods mới Ready=True, Service endpoints tăng
~~~

**Điểm sai trong cách hiểu:** nhìn `HPA desiredReplicas=6` và cho rằng đã có sáu Pods phục vụ từ thời điểm 20 giây.

Hướng xử lý:

1. Đo thời gian từ HPA metric trigger đến Pod Ready, không chỉ thời gian HPA update Scale.
2. Làm startup nhanh hơn: image nhỏ, cache/model preload có chủ đích, hạn chế init dài.
3. Tách startup/liveness/readiness đúng nghĩa, tránh đưa Pod chưa sẵn vào endpoint.
4. Duy trì `minReplicas`/buffer capacity đủ cho peak ngắn, hoặc scheduled pre-scaling cho chiến dịch có lịch.
5. Thêm rate limiting/queue để tránh thác request khi capacity chưa kịp tăng.
6. Đặt alert khi khoảng cách **desiredReplicas – readyReplicas** kéo dài vượt ngưỡng.

**Kết luận case:** một workload có thể “HPA chạy” nhưng **không scale đủ nhanh về capacity hữu ích**. Tối ưu vòng đời Pod và dự báo peak là một phần của thiết kế autoscaling.

## 19. Runbook thiết kế HPA cho production

### Bước 1 — Xác nhận ứng dụng scale-safe

Đánh giá nơi lưu session, persistent state, file I/O, locks, singleton jobs, idempotency, distributed transactions, data schema compatibility và graceful shutdown. Với StatefulSet hoặc workers xử lý state, phải có runbook join/leave/quorum hoặc queue consumer ownership trước khi tăng replicas.

### Bước 2 — Đo capacity và xác định metric

Load test một Pod dưới tải đại diện: RPS, concurrency, CPU/memory, p95/p99 latency, error rate, DB/queue capacity và I/O bottlenecks. Chọn metric gần nhất với năng lực xử lý: CPU nếu app CPU-bound, queue lag/backlog nếu worker, custom metric nếu app có tín hiệu tải tốt hơn.

### Bước 3 — Kiểm tra Resource Metrics API/adapter

Đo coverage/freshness, quyền API và behavior khi missing metric. Nếu có custom/external metrics, xác minh adapter metrics names, selectors, units và metric aggregation windows. Đừng chờ production peak mới phát hiện Metrics API unavailable.

### Bước 4 — Chọn requests/limits đúng

Đặt CPU/memory requests theo sử dụng thực tế và scheduling capacity. Đảm bảo mọi container liên quan có requests. Kiểm tra LimitRange, quota, CPU throttling, memory OOM và sidecar resource overhead.

### Bước 5 — Xác định min/max và buffer capacity

`minReplicas` nên đủ cho availability và spike ngắn trong startup delay; `maxReplicas` phải tính node pool capacity, downstream limits và cloud cost. Lập bảng “số replicas × resource request per Pod” để biết cluster/node autoscaler cần bao nhiêu capacity.

### Bước 6 — Thiết kế stabilization và rate policy

Cân bằng chi phí với độ mượt của response. Mở nhanh khi traffic tăng chỉ có ích nếu dependency và node capacity theo kịp. Giảm nhanh có thể ngắt WebSocket/long-running jobs; cần đo draining time và tăng scaleDown stabilization nếu phù hợp.

### Bước 7 — Phối hợp controller ownership

Chỉ một nguồn chính điều khiển `replicas` (HPA hoặc operator sinh HPA). GitOps/Helm/ArgoCD/Flux phải được cấu hình để không liên tục ghi đè field này. Với VPA, thống nhất metric và resource ownership tránh vòng phản hồi bất ổn.

### Bước 8 — Diễn tập rollout, node pressure và metric failure

Thử khi Metrics API bị chậm, một Pod fail readiness, image pull chậm, node pool đạt max, quota chạm trần, queue backlog tăng đột ngột và backend database nghẽn. Kiểm tra các sai lệch HPA desired vs Deployment ready và khả năng rollback ứng dụng.

### Bước 9 — Đo SLO sau khi thêm replicas

Theo dõi per-Pod request rate, latency, error rate, traffic skew, session loss, startup delay, HPA conditions, node provisioning latency và downstream saturation. HPA không có ý nghĩa nếu `readyReplicas` tăng mà SLO vẫn xấu.

### Bước 10 — Có phương án rollback và stop-the-bleeding

Khi scaling gây sự cố, cần runbook có chủ sở hữu cho việc giảm/hạn maxReplicas, throttle ingress, tạm dừng nguồn event, rollback image, bảo vệ DB và giữ đủ capacity phục vụ. **Không dựa vào `kubectl scale` lâu dài khi HPA đang ghi scale**; thay HPA/operator/GitOps source theo quy trình. Không tắt tự động hóa một cách mù quáng trên production nếu chưa hiểu hậu quả với traffic.

### 19.1. Các chỉ số cần dashboard

| Nhóm | Metric/tín hiệu | Câu hỏi trả lời |
| --- | --- | --- |
| Autoscaler | current/desired replicas, min/max | HPA có yêu cầu tăng/giảm không? |
| Autoscaler | conditions AbleToScale/ScalingActive/ScalingLimited | Metric và Scale API hoạt động không, giới hạn nào chặn? |
| Workload | spec/status replicas, ready/available replicas | Số Pods thực sự phục vụ là bao nhiêu? |
| Workload | Pending/ContainerCreating/NotReady count | Capacity hữu ích đang bị chặn ở đâu? |
| Metrics | CPU usage/requests per container, metric freshness | HPA target có đáng tin cậy không? |
| Traffic | RPS, concurrency, p95/p99 latency, 4xx/5xx, retries | Việc scale có cải thiện trải nghiệm không? |
| Dependencies | DB saturation/connections, queue age, cache misses | Nút thắt có nằm ngoài replicas không? |
| Scheduling | FailedScheduling, quota, node/pool capacity | Pod mới có chỗ chạy không? |
| Lifecycle | startup-to-Ready, termination/drain duration | Scale phản ứng đủ nhanh và giảm an toàn không? |
| Distribution | requests/connections per Pod, endpoint count | Load có được chia hợp lý không? |
| Chi phí | Pod CPU/memory requests, node hours, overprovisioning | Cấu hình scale có hiệu quả kinh tế không? |

## 20. Câu hỏi tự kiểm tra

**1. HPA tự thay CPU limit của Pod khi CPU tăng đúng không?**  
Không. HPA thay **số replicas** của workload hỗ trợ Scale API. VPA/resource configuration mới xử lý requests/limits theo cơ chế khác.

**2. HPA cần Resource Metrics API nào cho CPU thông thường?**  
`metrics.k8s.io`, thường được metrics-server phục vụ; `kubectl top` cũng dùng API này.

**3. CPU utilization 75% và target 50% với ba replicas; raw desired là bao nhiêu?**  
`ceil(3×75/50)=5` trước tolerance, missing metrics, rate/stabilization và min/max.

**4. CPU usage 100m, request 200m, limit 500m. Utilization theo HPA là bao nhiêu?**  
`100m/200m=50%`, không phải 20%.

**5. Vì sao thiếu `requests.cpu` trên sidecar có thể làm HPA CPU báo lỗi?**  
Vì không đủ thông tin để tính utilization tổng hợp theo requests cho các containers liên quan.

**6. Metrics-server đã cài có nghĩa HPA dùng ngay HTTP requests/sec không?**  
Không. HTTP metrics thường cần custom metrics adapter/collector; metrics-server cung cấp CPU/memory resource metrics.

**7. HPA có nhiều metrics, CPU đề xuất 6 và memory đề xuất 4. Sẽ lấy trung bình 5?**  
Không. HPA thông thường lấy **đề xuất lớn nhất**, sau đó áp các giới hạn/behavior.

**8. Một metric lỗi còn metric khác đề xuất scale down, HPA có bắt buộc downscale không?**  
Không. Controller có thể chặn giảm khi thiếu metric để tránh downscale sai.

**9. HPA desired=8 nhưng Pods Ready=3: HPA chắc chắn hỏng?**  
Không. Có thể thiếu nodes, quota, Pending Pods, image pull, readiness hoặc controller propagation delay.

**10. Tại sao CPU thấp nhưng app HTTP timeout khi database nghẽn?**  
Workload bị giới hạn bởi I/O/downstream, không phải CPU; tăng API replicas có thể không giúp và còn làm tăng DB connections.

**11. Session chỉ lưu RAM trong một Pod có scale-safe không?**  
Thường không nếu requests có thể vào Pods khác. Cần shared/replicated session state hoặc thiết kế stateless; ClientIP affinity không phải bảo đảm dữ liệu bền.

**12. Queue worker có thể scale chỉ vì backlog tăng mà không cần idempotency?**  
Không an toàn. Messages có thể được xử lý lại; cần idempotency, ACK/lease và graceful shutdown phù hợp.

**13. `behavior.scaleDown.stabilizationWindowSeconds` giúp gì?**  
Giữ quyết định giảm replicas thận trọng theo lịch sử đề xuất, giảm flapping sau spike ngắn.

**14. HPA `maxReplicas:4` có nghĩa cluster không bao giờ có hơn bốn Pod của Deployment trong rollout?**  
Không. Deployment `maxSurge` có thể tạo thêm Pod tạm trong rolling update.

**15. `minReadySeconds:30` có giữ Pod mới ngoài Service 30 giây sau khi Ready không?**  
Không. Nó ảnh hưởng Deployment Available/rollout; Service endpoint readiness dựa vào Pod Ready và semantics liên quan.

**16. HPA tăng từ 2 lên 8 nhưng node CPU không đủ; thành phần nào quyết định placement?**  
Scheduler, kết hợp node autoscaler nếu có. HPA không tự tạo node hoặc vượt quota.

**17. Có nên dùng `kubectl scale deployment/web --replicas=8` làm giải pháp bền khi HPA active?**  
Không. HPA có thể ghi đè ở vòng reconcile. Điều chỉnh nguồn cấu hình HPA/GitOps/operator theo owner.

**18. HPA CPU có scale-to-zero chuẩn trên mọi cluster không?**  
Không. CPU của Pods đã scale về 0 không cung cấp tín hiệu kích hoạt; scale-to-zero thường cần cơ chế event/external activation hỗ trợ.

**19. Vì sao HPA có thể không scale ngay khi CPU vừa tăng?**  
Metrics collection/aggregation, HPA sync period, tolerance, startup/readiness adjustments và behavior rate policies đều có độ trễ.

**20. Khi `ScalingLimited=True`, nên tăng maxReplicas ngay không?**  
Không mặc định. Phải xem nguyên nhân bị giới hạn, scheduling/downstream capacity, SLO và chi phí trước khi nới guardrail.

**21. HPA có làm database transaction an toàn hơn khi tăng replicas không?**  
Không. Data consistency và transaction/idempotency thuộc thiết kế ứng dụng/backend.

**22. Một Pod CPU cao nhưng mọi request đã được trả về trong SLO, có cần scale ngay không?**  
Không nhất thiết. Target cần phản ánh capacity headroom, saturation và mục tiêu reliability/cost; không coi một mẫu CPU cao đơn lẻ là bằng chứng cần scale.

## 21. Checklist và tài liệu tham khảo

| Cần xác minh | Trường/lệnh hoặc nguyên tắc |
| --- | --- |
| HPA API version | `apiVersion: autoscaling/v2` |
| Workload target | `spec.scaleTargetRef`, hỗ trợ Scale API |
| Min/max guardrails | `spec.minReplicas` / `maxReplicas` |
| CPU target | `metrics[].resource.target.averageUtilization` |
| CPU denominator | `containers[].resources.requests.cpu` |
| Resource metrics API | `metrics.k8s.io`/metrics-server |
| Custom metric | `custom.metrics.k8s.io` + adapter |
| External metric | `external.metrics.k8s.io` + adapter |
| Per-container CPU metric | HPA `ContainerResource` khi cluster hỗ trợ |
| Scale calculation | `ceil(currentReplicas × current/target)` trước normalization |
| HPA decisions | `behavior.scaleUp/scaleDown`, stabilization, rate policies |
| HPA conditions | `AbleToScale`, `ScalingActive`, `ScalingLimited` |
| HPA observation | `kubectl get/describe hpa` |
| Usage metrics | `kubectl top pods`, per-container nếu cần |
| Pod capacity | Scheduler, quotas, taints/affinity, node autoscaler |
| Service availability | Readiness, EndpointSlice, per-Pod traffic |
| Scale-safe session | Shared session store hoặc stateless design |
| Safe queue workers | Idempotency, ACK/lease, graceful SIGTERM |
| Stateful scaling | Quorum, replication, volumeClaimTemplates, join/leave |
| Rollout behavior | maxSurge/maxUnavailable, minReadySeconds, startup |
| Downscale safety | Grace period, in-flight drain, session/queue state |
| GitOps ownership | Không ghi đè `spec.replicas` ngoài ý định |
| Production validation | Latency/error SLO, throughput, downstream saturation |
| Lab cleanup | Namespace riêng; Pod loadgen chạy hữu hạn, xóa đúng scope |

Tài liệu tham khảo chính thức (đối chiếu phiên bản cluster, metrics adapters và controller flags thực tế):

- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — thuật toán, CPU/memory/custom metrics, HPA conditions, behavior và scale policies.
- [Horizontal Pod Autoscaling Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) — ví dụ PHP/Apache, metrics-server và load generator.
- [Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/) — Resource Metrics API và metrics-server.
- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests, limits, CPU utilization và scheduling.
- [Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — replicas, rolling updates, `maxSurge` và readiness.
- [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) — readiness, startup/termination, graceful shutdown.
- [Autoscaling Workloads](https://kubernetes.io/docs/concepts/workloads/autoscaling/) — các mô hình autoscaling workload.
- [StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — stable identity/storage và lưu ý scale stateful.
- [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — PDB, voluntary disruptions và eviction.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — giới hạn Pods/CPU/memory trong namespace.
- [Kubernetes Metrics Server](https://github.com/kubernetes-sigs/metrics-server) — yêu cầu và khả năng của Resource Metrics API service.
- [Kubernetes Autoscaler](https://github.com/kubernetes/autoscaler) — node autoscaling và Vertical Pod Autoscaler components.

**Kết luận:** HorizontalPodAutoscaler là một vòng điều khiển **điều chỉnh số replicas** từ metrics theo trạng thái mong muốn, chứ không phải công cụ chữa mọi loại nghẽn của hệ thống. Để HPA mang lại **capacity thực sự**, cần đồng thời có **metrics chính xác, CPU/memory requests hợp lý, workload nhân bản an toàn, readiness và graceful shutdown chuẩn, scheduler/node capacity đủ, downstream không nghẽn và một nguồn sở hữu `replicas` rõ ràng**. Hãy kiểm tra cả `HPA desiredReplicas`, `Deployment readyReplicas`, EndpointSlice và SLO ứng dụng. Mở rộng thành công là **request được phục vụ tốt và dữ liệu vẫn đúng**, không chỉ là số Pod tăng trên màn hình.



