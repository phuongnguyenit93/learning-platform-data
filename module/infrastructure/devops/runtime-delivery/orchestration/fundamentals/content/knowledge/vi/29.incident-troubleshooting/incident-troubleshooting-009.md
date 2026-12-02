# Tự mở rộng không hiệu quả do thiếu chỉ số hoặc thiếu năng lực nút

Autoscaling trên Kubernetes thường cần phối hợp nhiều bộ điều khiển. Horizontal Pod Autoscaler (HPA) điều chỉnh số replica dựa trên metric; scheduler tìm node để đặt Pod; Cluster Autoscaler hoặc node provisioning controller bổ sung node khi Pod không thể được lập lịch do thiếu capacity. Nếu metric không có hoặc không đáng tin cậy, HPA không thể tính số replica phù hợp. Nếu HPA đã tăng replica nhưng node pool không thể mở rộng hoặc các Pod không phù hợp với node hiện có, Pod sẽ Pending và năng lực phục vụ không tăng.

Hai tình huống này thường bị gộp thành “autoscaling không chạy”. Cần tách rõ **HPA không có dữ liệu để quyết định**, **HPA bị giới hạn bởi cấu hình**, và **Pod đã được tạo nhưng cluster không có nơi chạy**. Tăng maxReplicas không sửa được Metrics API hỏng; cài Metrics Server không tạo thêm CPU/memory cho node; thêm node cũng không giúp nếu Pod bị ràng buộc vào zone, taint hoặc loại thiết bị mà node pool không cung cấp.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách lần theo chuỗi metric → HPA → replica → scheduler → node autoscaler, đọc trạng thái và events ở từng lớp, xác định thiếu metric hay thiếu capacity, rồi khôi phục autoscaling mà vẫn giữ giới hạn tài nguyên và tính ổn định của workload.

## 1. Autoscaling có nhiều tầng

Một workload có thể dùng HPA để tăng Pod và dùng Cluster Autoscaler để tăng node. Hai bộ điều khiển giải quyết hai vấn đề khác nhau:

- **HPA:** thay đổi desired replicas của workload như Deployment hoặc StatefulSet thông qua scale subresource.
- **Scheduler:** đặt Pod chưa có node vào node đáp ứng requests, taints, affinity, topology và các ràng buộc khác.
- **Cluster Autoscaler (CA):** phát hiện Pod không thể schedule vì thiếu tài nguyên phù hợp và yêu cầu tăng node trong node group có thể đáp ứng.
- **Node provisioning controller:** một số nền tảng dùng giải pháp như Karpenter hoặc cơ chế cloud-native để tạo node theo yêu cầu; hành vi phụ thuộc cấu hình và nhà cung cấp.

~~~mermaid
flowchart TD
    A["Traffic / workload demand tăng"] --> B["Metrics pipeline"]
    B --> C["HPA đọc metrics"]
    C --> D["Tính desired replicas"]
    D --> E["Deployment / StatefulSet tạo Pod"]
    E --> F["Scheduler tìm node"]
    F --> G{"Pod schedule được?"}
    G -->|"Có"| H["Pod start và Ready"]
    G -->|"Không"| I["Pod Pending / Unschedulable"]
    I --> J["Cluster Autoscaler / node provisioner"]
    J --> K{"Có node pool phù hợp và còn quota?"}
    K -->|"Có"| L["Tạo node mới"]
    L --> F
    K -->|"Không"| M["Pod tiếp tục Pending"]
~~~

HPA không trực tiếp cấp CPU/memory cho Pod và cũng không tạo node. Cluster Autoscaler không thay đổi số replica của Deployment chỉ vì CPU usage cao; nó thường phản ứng khi scheduler không thể đặt Pod. Vì vậy, chẩn đoán phải kiểm tra từng tầng.

## 2. Nhận diện triệu chứng trước khi thay đổi cấu hình

| Triệu chứng | Lớp có thể gặp lỗi | Bằng chứng cần xem |
|---|---|---|
| HPA hiển thị CPU/Memory là unknown | Resource Metrics API hoặc Metrics Server | HPA conditions/events, kubectl top, APIService. |
| HPA hiển thị FailedGetResourceMetric | Metric không đọc được hoặc request cần thiết bị thiếu | HPA describe, Metrics API, container requests. |
| HPA không tăng replica dù metric cao | Target/maxReplicas/behavior hoặc metric tính sai | HPA spec/status, current/desired replicas, events. |
| HPA tăng replica nhưng Pod Pending | Scheduler không tìm được node phù hợp | Pod events, Node Allocatable, requests và constraints. |
| Pod Pending nhưng CA không thêm node | Node group không phù hợp, max size/quota hoặc CA lỗi | CA logs/status, node pool limits, FailedScheduling. |
| Node mới xuất hiện nhưng Pod vẫn Pending | Node mới không thỏa điều kiện Pod hoặc chưa Ready | Node labels/taints/conditions, scheduler events, CNI/CSI. |
| Scale lên chậm rồi scale xuống nhanh | Metrics delay, startup/readiness hoặc scaling behavior | Metric timestamps, HPA behavior, Pod startup và stabilization. |

Không nên kết luận “HPA hỏng” chỉ từ việc số Pod chưa tăng. HPA có thể đã cập nhật desired replicas nhưng scheduler chưa đặt được Pod; ngược lại, HPA có thể không tính được desired replicas vì metric không có.

## 3. HPA đọc metric từ đâu?

HPA controller chạy trong control plane và truy vấn các API metric theo loại target đã cấu hình. Nguồn phổ biến:

| Loại metric | API thường dùng | Ví dụ |
|---|---|---|
| Resource metrics | metrics.k8s.io | CPU và memory usage của Pod/container. |
| Custom metrics | custom.metrics.k8s.io | Request rate, queue depth gắn với Pod hoặc object Kubernetes. |
| External metrics | external.metrics.k8s.io | Queue depth hoặc metric từ hệ thống bên ngoài cluster. |

Metrics Server thường cung cấp Resource Metrics API cho CPU/memory usage ngắn hạn và phục vụ kubectl top. Nó không tự cung cấp mọi metric ứng dụng. Custom/external metrics thường cần adapter, ví dụ Prometheus Adapter hoặc integration do nền tảng cung cấp.

### 3.1. Resource metrics và Metrics Server

Với HPA dùng CPU hoặc memory resource metric, cluster cần có Metrics API hoạt động. Kiểm tra:

~~~bash
kubectl top nodes
kubectl top pods -n production

kubectl get apiservice v1beta1.metrics.k8s.io
kubectl get deployment metrics-server -n kube-system
kubectl get pods -n kube-system -l k8s-app=metrics-server
kubectl logs deployment/metrics-server -n kube-system
~~~

Nếu kubectl top báo không tìm thấy Metrics API hoặc không có metrics, HPA dùng resource metrics cũng có thể không tính được utilization. Kiểm tra APIService có Available=True, Metrics Server Pod Ready, Service/endpoints, RBAC và khả năng kết nối từ Metrics Server tới kubelet.

Tên label và namespace của Metrics Server có thể khác nếu được cài bằng Helm hoặc managed distribution. Dùng kubectl get apiservice và kubectl get pods -A để tìm đúng deployment trong môi trường thực tế.

### 3.2. Metrics Server không phải hệ thống lưu lịch sử

Metrics Server phục vụ resource metrics gần hiện tại; nó không thay thế Prometheus hoặc hệ thống time-series. Một lần chạy kubectl top không cho biết CPU peak từ mười phút trước, queue depth hoặc request latency lịch sử.

Nếu cần phân tích trend, lưu metric theo thời gian và so sánh với HPA decisions. Với custom/external metrics, xác minh adapter đang trả dữ liệu mới, đúng đơn vị, đúng label và đúng phạm vi namespace.

### 3.3. Custom metrics và external metrics

HPA dùng custom metric thông qua Custom Metrics API và external metric thông qua External Metrics API. Adapter cần ánh xạ metric nguồn sang tên và label mà HPA yêu cầu.

Kiểm tra API discovery:

~~~bash
kubectl get apiservice
kubectl get --raw /apis/custom.metrics.k8s.io/v1beta1
kubectl get --raw /apis/external.metrics.k8s.io/v1beta1
~~~

Nếu API group không được đăng ký hoặc APIService không Available, HPA không thể truy vấn metric tương ứng. Nếu API có sẵn nhưng trả rỗng, kiểm tra adapter logs, query/configuration, label mapping, namespace và metric source.

Ví dụ queue depth trong hệ thống message broker có thể được expose thành external metric. HPA chỉ scale theo metric đó nếu adapter trả đúng metric name, selector và value theo định dạng API. Chỉ cài Prometheus chưa đủ; cần adapter hoặc cơ chế tích hợp mà HPA có thể truy vấn.

## 4. Đọc trạng thái HPA và events

Bắt đầu bằng:

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
kubectl get hpa catalog-api -n production -o yaml
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Các thông tin quan trọng:

- **TARGETS:** giá trị metric hiện tại so với target. Giá trị unknown thường cho biết HPA không đọc được hoặc không tính được metric.
- **MINPODS / MAXPODS:** giới hạn replica thấp nhất và cao nhất.
- **REPLICAS:** số replica hiện tại mà HPA quan sát.
- **DESIRED REPLICAS:** số replica HPA đang yêu cầu.
- **CURRENT METRICS:** metric và giá trị HPA dùng trong lần tính gần nhất.
- **CONDITIONS:** điều kiện cho biết HPA có thể scale, có metric và có bị giới hạn hay không.

Ba condition thường cần đọc:

| Condition | Ý nghĩa khái quát | Cần kiểm tra |
|---|---|---|
| AbleToScale | HPA có thể cập nhật scale target và điều khiển scale hay không. | Scale subresource, quyền, controller và thời điểm scale gần nhất. |
| ScalingActive | HPA có metric hợp lệ và có thể tính số replica hay không. | Metrics API, adapter, requests và metric selector. |
| ScalingLimited | Desired replicas bị giới hạn bởi min/max hoặc scaling policy. | minReplicas, maxReplicas và behavior. |

Reason/message cụ thể trong conditions và events thường chỉ ra lỗi như FailedGetResourceMetric, FailedGetPodsMetric, FailedGetExternalMetric, FailedComputeMetricsReplicas hoặc giới hạn replica. Tên reason có thể thay đổi theo loại metric và phiên bản; đọc message thực tế thay vì chỉ dựa vào một chuỗi cố định.

### 4.1. Phân biệt metric thiếu với metric thấp

- **unknown:** HPA không có giá trị hợp lệ để hiển thị hoặc tính.
- **20% / 60%:** HPA đọc được usage và usage thấp hơn target; không cần scale lên theo metric đó.
- **120% / 60%:** metric cao hơn target; HPA có thể đề xuất scale lên, trừ khi bị giới hạn hoặc điều kiện khác ngăn.
- **120% / 60% nhưng replicas đã bằng maxReplicas:** kiểm tra ScalingLimited và maxReplicas.

Không tăng maxReplicas khi metric đang unknown. Trước tiên khôi phục nguồn metric và xác minh HPA đọc được dữ liệu.

## 5. CPU utilization cần CPU request

Khi HPA dùng averageUtilization cho CPU, utilization được tính tương đối với CPU request của các container liên quan. Nếu container không có CPU request, HPA không thể tính utilization cho metric đó một cách đáng tin cậy và có thể báo metric unavailable.

Ví dụ Deployment khai báo request:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 2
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
          image: registry.example.com/catalog-api:2.4.1
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Nếu request CPU là 250m và usage trung bình là 200m, CPU utilization xấp xỉ 80%. Nếu target là 60%, HPA có thể đề xuất tăng replica. CPU request không phải CPU limit; container có thể dùng CPU vượt request nếu node có capacity và chưa chạm limit.

### 5.1. Request quá cao hoặc quá thấp đều gây vấn đề

Nếu request quá cao so với usage, utilization có thể thấp và HPA không scale dù request rate hoặc latency đã tăng. Nếu request quá thấp, utilization có thể tăng nhanh, HPA scale sớm, đồng thời scheduler tính nhu cầu thấp hơn thực tế và có thể overpack node.

Chọn request dựa trên tải đại diện và kiểm thử. Đối chiếu CPU/memory usage, latency, throughput, throttling và mức cạnh tranh trên node.

### 5.2. Sidecar có thể làm sai lệch góc nhìn

Pod có thể chứa application container và sidecar như proxy hoặc log agent. Metric CPU ở cấp Pod thường tổng hợp các container; sidecar dùng CPU có thể ảnh hưởng utilization của Pod. Nếu muốn scale theo một container cụ thể, Kubernetes hỗ trợ ContainerResource metric trong autoscaling/v2 ở các phiên bản phù hợp.

Ví dụ cấu hình theo container:

~~~yaml
metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: api
      target:
        type: Utilization
        averageUtilization: 65
~~~

Cần kiểm tra version cluster/client và metric support trước khi dùng. Nếu đổi tên container, HPA target cũng phải được cập nhật. Nếu không, HPA có thể không lấy được metric cho container được chỉ định.

## 6. HPA tính số replica và các giới hạn điều khiển

Với một metric đơn giản, HPA ước lượng số replica mới theo tỷ lệ giữa metric hiện tại và target, sau đó làm tròn lên. Có thể hình dung:

\[
desiredReplicas = \left\lceil currentReplicas \times \frac{currentMetric}{targetMetric} \right\rceil
\]

Đây là mô hình khái quát; HPA còn xét tolerance, metric thiếu, nhiều metric, readiness, stabilization và scaling policies. Khi nhiều metric được cấu hình, HPA thường tính khuyến nghị cho từng metric và chọn số replica lớn nhất trong các khuyến nghị hợp lệ.

Ví dụ hai replica đang có CPU utilization trung bình 120%, target 60%:

\[
\left\lceil 2 \times \frac{120}{60} \right\rceil = 4
\]

HPA có thể yêu cầu bốn replica. Điều đó chưa bảo đảm bốn Pod sẽ Running hoặc Ready; scheduler và node capacity vẫn phải đáp ứng.

### 6.1. minReplicas và maxReplicas

HPA giới hạn số replica trong khoảng cấu hình. Nếu metric đòi hỏi nhiều hơn maxReplicas, HPA dừng ở giới hạn và có thể báo ScalingLimited=True.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

Không tăng maxReplicas chỉ để xóa cảnh báo. Trước khi tăng, kiểm tra database, downstream services, quota namespace, capacity node và giới hạn chi phí. Nếu dependency chỉ chịu được 10 kết nối đồng thời, tăng API lên 20 replica có thể làm sự cố nặng hơn.

### 6.2. Scaling behavior và stabilization

HPA có behavior để điều chỉnh tốc độ scale up/down, gồm stabilization window và scaling policies. Scale down thường được làm chậm để tránh dao động; scale up có thể giới hạn số replica tăng trong mỗi khoảng thời gian.

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    policies:
      - type: Percent
        value: 100
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Percent
        value: 50
        periodSeconds: 60
~~~

Các giá trị trên chỉ minh họa. Cần chọn theo thời gian khởi động, tải và SLO. Nếu scale up quá chậm, workload có thể không kịp đáp ứng spike; nếu scale down quá nhanh, Pod có thể bị xóa khi traffic vẫn cao. Tolerance và chu kỳ reconcile cũng ảnh hưởng thời điểm HPA phản ứng.

### 6.3. Metric nhiều nguồn và metric bị thiếu

Khi HPA dùng nhiều metric, một metric lỗi có thể khiến kết quả tính replica bị hạn chế. Bộ điều khiển có cách xử lý thận trọng với metric thiếu để tránh scale down khi chưa đủ dữ liệu; một metric hợp lệ vẫn có thể dẫn đến scale up nếu khuyến nghị tăng. Hãy đọc condition và event thay vì giả định mọi metric đều được dùng.

Không trộn metric có đơn vị hoặc ý nghĩa khác nhau mà không xác định target rõ. Ví dụ request rate tổng, request rate mỗi Pod và queue depth là ba đại lượng khác nhau.

## 7. Custom metric phải có ý nghĩa vận hành

CPU không phải lúc nào cũng phản ánh tải. Một worker có thể chờ queue trong khi CPU thấp; API có thể bị giới hạn bởi connection pool hoặc database. Custom/external metric có thể phản ánh request rate, queue depth, concurrency hoặc latency tùy ứng dụng.

Một HPA theo custom metric dạng Pods có thể có cấu trúc:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: queue-worker
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: queue-worker
  minReplicas: 1
  maxReplicas: 15
  metrics:
    - type: Pods
      pods:
        metric:
          name: messages_in_flight
        target:
          type: AverageValue
          averageValue: "20"
~~~

Ví dụ giả định adapter công bố metric messages_in_flight cho từng Pod. Tên metric và cách tính phụ thuộc adapter. Nếu metric thực tế là tổng queue depth ngoài cluster, cần dùng loại External/Object phù hợp thay vì giả định nó là metric per-Pod.

### 7.1. Kiểm tra metric mapping và freshness

Với custom metric, xác minh:

- Metric source có dữ liệu và timestamp mới.
- Adapter có scrape/query đúng Prometheus hoặc hệ thống nguồn.
- Metric name và resource mapping khớp HPA selector.
- Namespace và labels trong query không lọc nhầm.
- Unit và aggregation đúng target.
- Adapter có quyền đọc resource cần thiết.
- APIService và TLS/RBAC hoạt động.

Metric cũ có thể làm HPA phản ứng sai dù API trả về giá trị. Nên có cảnh báo cho scrape failures, query errors và metric freshness.

### 7.2. Queue metric cần được thiết kế theo số worker

Nếu queue depth tăng, HPA có thể scale worker. Nhưng metric cần liên hệ với năng lực xử lý: số message đang chờ, tốc độ đến, tốc độ xử lý mỗi worker và thời hạn xử lý. Scale theo queue depth mà không tính concurrency, giới hạn broker hoặc downstream database có thể tạo nhiều worker hơn nhưng throughput không tăng.

KEDA có thể hỗ trợ event-driven autoscaling và expose metric cho HPA trong các hệ thống được cấu hình. Nó không loại bỏ yêu cầu capacity node, quota và kiểm tra downstream.

## 8. HPA đã tăng replica nhưng Pod Pending

Đây là dấu hiệu HPA có thể đang hoạt động đúng, nhưng cluster không thể chạy thêm Pod. Kiểm tra:

~~~bash
kubectl get deployment catalog-api -n production
kubectl get pods -n production -o wide
kubectl get pods -n production --field-selector=status.phase=Pending
kubectl describe pod <pending-pod> -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Các message FailedScheduling thường nêu nguyên nhân:

- Insufficient cpu hoặc Insufficient memory.
- Too many pods trên node.
- Node không có label phù hợp với nodeSelector/affinity.
- Pod không tolerate taint của node.
- Pod anti-affinity hoặc topology spread không tìm được vị trí hợp lệ.
- PVC chưa bind hoặc volume bị ràng buộc zone.
- GPU/extended resource không có trên node pool.
- Pod yêu cầu ephemeral storage vượt capacity còn lại.

Scheduler xét requests và Node Allocatable, không chỉ CPU/memory usage hiện tại. Node có CPU usage thấp nhưng tổng requests đã gần allocatable vẫn có thể từ chối Pod mới.

### 8.1. Requests quyết định khả năng đặt Pod

Tổng requests của các Pod đã schedule là cơ sở quan trọng để scheduler đánh giá capacity. Nếu request quá cao, cluster có thể báo Insufficient resource dù usage thấp. Nếu request quá thấp, scheduler có thể xếp quá nhiều workload và node bị contention sau khi tải tăng.

Xem Node Allocatable và allocated resources:

~~~bash
kubectl describe node <node-name>
kubectl top nodes
kubectl get pods -A -o wide
~~~

Trong kubectl describe node, Capacity và Allocatable mô tả tài nguyên node công bố; Allocated resources phản ánh requests/limits khai báo của Pod. kubectl top nodes hiển thị usage gần hiện tại. Không dùng một số liệu thay cho số liệu kia.

### 8.2. Ràng buộc placement có thể làm mất capacity hữu dụng

Cluster có thể còn CPU tổng nhưng không có node phù hợp với Pod. Ví dụ Pod yêu cầu zone=zone-a và GPU, trong khi GPU pool chỉ ở zone-b. Hoặc Pod anti-affinity buộc mỗi replica nằm trên node riêng nhưng node pool chỉ còn một node.

Đọc nodeSelector, nodeAffinity, podAffinity, podAntiAffinity, topologySpreadConstraints, tolerations, PVC/PV topology và extended resources trong Pod spec. Chỉ thêm node vào đúng pool/zone mới giải quyết được ràng buộc.

## 9. Cluster Autoscaler không thêm node

Cluster Autoscaler thường quan sát Pod không schedule được và mô phỏng xem thêm node từ node group nào có thể giúp Pod chạy. Nếu không node group nào đáp ứng constraints, CA không thể mở rộng hữu ích.

Các nguyên nhân phổ biến:

- Node group đã đạt maxSize hoặc giới hạn provider.
- Cloud quota, IP subnet hoặc instance capacity không đủ.
- Node group không có instance type/tài nguyên Pod yêu cầu.
- Pod affinity, nodeSelector hoặc taint không khớp bất kỳ node group nào.
- GPU/extended resource không được cấu hình trong template node.
- PVC zone-bound nhưng node group không ở zone phù hợp.
- Cluster Autoscaler không hoạt động, thiếu quyền cloud hoặc lỗi discovery node group.
- Pod không được xem là unschedulable theo tiêu chí của autoscaler.
- Node mới khởi tạo nhưng bootstrap, CNI hoặc kubelet không Ready.

### 9.1. Kiểm tra node pool limits

Xem trạng thái node và Pod:

~~~bash
kubectl get nodes -o wide
kubectl get pods -A --field-selector=status.phase=Pending
kubectl describe pod <pending-pod> -n production
kubectl get events -A --sort-by=.lastTimestamp
~~~

Sau đó kiểm tra cấu hình node group trong cloud/provider hoặc CRD provisioning controller. Xác minh min/max size, desired size, quota, instance family, zone, subnet IP và quyền tạo VM.

Tên resource và cách đọc log phụ thuộc giải pháp CA/Karpenter/managed service. Không mặc định mọi cluster đều có Deployment tên cluster-autoscaler.

### 9.2. Đọc logs và trạng thái node autoscaler

Với Cluster Autoscaler self-managed, tìm Pod và đọc logs trong namespace cài đặt:

~~~bash
kubectl get pods -A | findstr autoscaler
kubectl logs -n kube-system deployment/cluster-autoscaler --since=30m
~~~

Lệnh findstr dành cho PowerShell/Windows; trên Linux/macOS có thể dùng grep. Nếu CA chạy dưới dạng managed control-plane component, cần xem log/metrics qua dịch vụ quản trị cloud.

Tìm thông báo node group max size, cloud provider error, no expansion options, pod didn't trigger scale-up hoặc lỗi quyền. Thông điệp cụ thể thay đổi theo phiên bản.

### 9.3. CA phản ứng với Pod unschedulable, không phải mọi tín hiệu tải cao

CPU node cao nhưng không có Pod Pending không nhất thiết khiến CA thêm node. HPA có thể cần tạo thêm Pod trước; scheduler phải đánh dấu Pod mới không thể schedule thì CA mới có cơ sở mở rộng.

Nếu workload chạy được trên node hiện tại nhưng latency cao do database hoặc network, thêm node không tự giải quyết bottleneck. Cần xem application metrics và dependency.

## 10. Node mới có nhưng Pod vẫn không chạy

Một node được tạo chưa chắc đã sẵn sàng nhận workload. Kiểm tra:

~~~bash
kubectl get nodes
kubectl describe node <new-node>
kubectl get pods -n kube-system -o wide
kubectl get events -A --sort-by=.lastTimestamp
~~~

Xem condition Ready, MemoryPressure, DiskPressure, PIDPressure, taints, labels, allocatable và Pod hệ thống. Node có thể chưa Ready vì kubelet, container runtime, CNI, bootstrap hoặc chứng chỉ.

Node pool mới cũng có thể thiếu DaemonSet thiết yếu, device plugin GPU, CSI node plugin hoặc label/taint mà workload cần. Nếu Pod vẫn Pending, đọc lại FailedScheduling sau khi node xuất hiện; lý do mới có thể khác trước.

### 10.1. Max Pods và địa chỉ IP CNI

Node có giới hạn số Pod tùy kubelet, CNI và cấu hình provider. Node có CPU/memory còn nhưng đạt giới hạn Pod hoặc subnet hết IP vẫn không nhận thêm Pod.

Kiểm tra pods trong Allocatable, CNI/IPAM metrics, subnet IP capacity và events. Thêm node có thể giải quyết nếu node pool còn khả năng cấp địa chỉ; nếu subnet cạn, cần mở rộng mạng hoặc giải phóng IP.

### 10.2. DaemonSet và system workload tiêu thụ capacity

Khi node mới gia nhập, DaemonSet như CNI, log agent, monitoring agent và security agent được schedule. Chúng sử dụng requests và có thể chiếm phần capacity trước khi workload ứng dụng chạy.

Capacity planning phải tính cả system Pod, DaemonSet, kube/system reserved và Pod overhead. Không lấy tổng vCPU VM làm lượng CPU có thể cấp cho ứng dụng.

## 11. HPA, VPA và node autoscaling không thay thế nhau

| Cơ chế | Thay đổi gì? | Tín hiệu thường dùng | Giới hạn |
|---|---|---|---|
| HPA | Số Pod replica. | CPU/memory, custom hoặc external metrics. | Cần metric và capacity để chạy Pod mới. |
| VPA | CPU/memory requests (và có thể limits theo policy). | Usage lịch sử và recommendation. | Có thể làm Pod restart/recreate tùy mode; không tự thêm replica. |
| Cluster Autoscaler | Số node trong node group. | Pod unschedulable và node utilization cho scale down. | Phụ thuộc node group, quota, zone, instance và constraints. |
| KEDA | Event-driven replica scaling, thường thông qua HPA. | Queue/event/custom metrics. | Vẫn cần adapter/scaler và capacity node. |

Không để HPA và VPA cùng điều chỉnh CPU request theo cách thiếu phối hợp nếu HPA dùng CPU utilization. Vì request là mẫu số, thay request có thể làm tỷ lệ utilization thay đổi dù CPU usage không đổi. Có thể dùng VPA ở chế độ recommendation hoặc chọn metric HPA khác, tùy mục tiêu.

Node autoscaler không thay đổi request/limit của Pod. VPA không làm tăng số node. HPA không bảo đảm Pod có nơi chạy.

## 12. Độ trễ của autoscaling

Autoscaling là chuỗi bất đồng bộ. Thời gian từ lúc tải tăng đến khi năng lực phục vụ tăng có thể gồm:

1. Ứng dụng phát sinh metric.
2. Exporter/adapter scrape và công bố metric.
3. HPA controller đọc metric trong chu kỳ reconcile.
4. HPA cập nhật desired replicas.
5. Controller tạo Pod.
6. Scheduler tìm node hoặc đánh dấu Pod unschedulable.
7. Cluster Autoscaler yêu cầu cấp node.
8. Cloud/provider tạo VM và bootstrap node.
9. CNI/CSI/DaemonSet sẵn sàng.
10. Image được pull, container khởi động và readiness thành công.

Nếu cần phản ứng trong vài giây nhưng node provisioning mất vài phút, cần giữ baseline capacity hoặc dùng node pool luôn có headroom. Không thể dựa hoàn toàn vào scale-from-zero cho mọi workload latency-sensitive.

### 12.1. Startup time ảnh hưởng khả năng scale

Image lớn, init container chậm, migration, cache warm-up và readiness dependency có thể làm Pod mới mất nhiều thời gian mới phục vụ. HPA có thể tăng desired replicas nhanh nhưng throughput chỉ tăng sau khi Pod Ready.

Đo thời gian từ Pod creation đến Ready, image pull duration và thời gian warm-up. Tối ưu image, startup, probes và dependency; giữ headroom cho burst nếu SLO yêu cầu.

### 12.2. Scale down cũng cần được bảo vệ

Khi metric giảm, HPA có thể giảm replicas theo stabilization window và policies. Pod termination cần graceful shutdown và ứng dụng cần xử lý request/message đang chạy. PDB chủ yếu bảo vệ voluntary eviction qua Eviction API; không nên xem PDB là cơ chế chặn Deployment/ReplicaSet xóa Pod khi HPA giảm desired replicas. Nếu scale down quá nhanh, workload có thể mất capacity hoặc làm gián đoạn xử lý batch.

## 13. Runbook chẩn đoán theo thứ tự

### Bước 1: Xác định autoscaling đang dừng ở tầng nào

~~~bash
kubectl get hpa -n production
kubectl describe hpa catalog-api -n production
kubectl get deployment catalog-api -n production
kubectl get pods -n production -o wide
~~~

So sánh current/desired replicas của HPA và Deployment. Nếu HPA desired không tăng, tập trung metrics/target/behavior. Nếu Deployment desired đã tăng nhưng Pod Pending, tập trung scheduler và node capacity.

### Bước 2: Kiểm tra metric API

~~~bash
kubectl top nodes
kubectl top pods -n production
kubectl get apiservice
kubectl get apiservice v1beta1.metrics.k8s.io
~~~

Với custom/external metrics, kiểm tra APIService và adapter logs. Xác minh metric có giá trị mới và query trả đúng namespace/Pod selector.

### Bước 3: Kiểm tra requests và HPA target

~~~bash
kubectl get deployment catalog-api -n production -o yaml
kubectl get hpa catalog-api -n production -o yaml
~~~

Xác nhận container được HPA đo có request tương ứng khi dùng Utilization. Kiểm tra target type, target value, min/max replicas và container metric name.

### Bước 4: Kiểm tra HPA conditions và events

Đọc AbleToScale, ScalingActive, ScalingLimited, currentMetrics và reason/message. Xác định HPA không đọc được metric, không cập nhật scale target hay đã chạm giới hạn.

### Bước 5: Nếu desired replicas tăng, kiểm tra Pod Pending

~~~bash
kubectl get pods -n production --field-selector=status.phase=Pending
kubectl describe pod <pending-pod> -n production
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Đọc FailedScheduling, requests, taints, affinity, topology, PVC, GPU, max Pods và quota.

### Bước 6: Kiểm tra node capacity và autoscaler

~~~bash
kubectl get nodes
kubectl describe node <node-name>
kubectl top nodes
~~~

So sánh Allocatable với Allocated resources và usage. Kiểm tra node pool min/max, cloud quota, IP capacity, zone và autoscaler logs/status.

### Bước 7: Sửa đúng tầng và giữ an toàn

- Metrics API lỗi: khôi phục Metrics Server hoặc adapter, kiểm tra APIService/RBAC/kubelet.
- Request thiếu/sai: cập nhật workload template và rollout có kiểm soát.
- HPA max quá thấp: đánh giá dependency/capacity rồi điều chỉnh maxReplicas.
- Scale policy quá chậm: điều chỉnh behavior theo SLO và startup time.
- Node group hết capacity: mở rộng quota/node pool hoặc thêm loại node phù hợp.
- Placement constraints sai: sửa selector/affinity/toleration/topology theo yêu cầu thực tế.
- Cloud quota/IP hết: xử lý quota/subnet; tăng maxSize đơn thuần không đủ.
- Node mới chưa Ready: khôi phục bootstrap, CNI/CSI và system DaemonSet.

### Bước 8: Xác minh toàn bộ chuỗi

Sau khi sửa, xác nhận metric mới xuất hiện, HPA tính desired replicas, Deployment tạo Pod, scheduler đặt Pod, node autoscaler bổ sung node nếu cần, Pod chuyển Ready và throughput/error rate phục hồi. Theo dõi scale down sau khi tải giảm để chắc chắn hệ thống không dao động.

## 14. Tình huống thực tế: HPA báo unknown

Một API có HPA target CPU 60%, nhưng cột TARGETS hiển thị unknown/60%. Deployment có hai replica và traffic đang tăng.

Quy trình:

1. kubectl describe hpa để đọc ScalingActive và event.
2. Chạy kubectl top pods để xác định Metrics API có trả resource metrics không.
3. Kiểm tra APIService v1beta1.metrics.k8s.io.
4. Kiểm tra Metrics Server Pod, logs, RBAC và kết nối kubelet.
5. Xác minh các container được đo có CPU requests.
6. Sau khi Metrics API hoạt động, chờ chu kỳ metric/reconcile và kiểm tra HPA target.
7. Theo dõi desired replicas và Pod readiness.

Nếu kubectl top hoạt động nhưng HPA vẫn không tính được CPU utilization, kiểm tra request CPU của từng container, target metric type, Pod selector và HPA events. Không cài lại Metrics Server một cách máy móc khi nguồn metric đã hoạt động.

## 15. Tình huống thực tế: HPA tăng Pod nhưng tất cả Pending

Một Deployment tăng từ 3 lên 10 replica khi CPU vượt target. Bảy Pod mới ở Pending; events báo Insufficient cpu. Node pool đã đạt max size.

Điều này cho thấy HPA đã thực hiện phần scale replica. Năng lực node là điểm nghẽn.

Các bước:

1. Kiểm tra requests CPU/memory của Pod và Allocatable trên node.
2. Xác minh Pod Pending thực sự có thể chạy trên node pool hiện tại.
3. Kiểm tra Cluster Autoscaler logs và node group max size.
4. Kiểm tra cloud quota, instance availability và subnet IP.
5. Mở rộng node group hoặc bổ sung pool phù hợp sau khi đánh giá chi phí và dependency.
6. Chờ node Ready, kiểm tra CNI/DaemonSet rồi xác nhận Pod được schedule.
7. Đo throughput và latency sau khi replica Ready.

Nếu Pod yêu cầu GPU hoặc zone cụ thể, node pool tăng thêm phải đáp ứng đúng loại tài nguyên/zone đó. Thêm node CPU thông thường không giúp Pod GPU schedule được.

## 16. Capacity planning cho autoscaling

Cần tính năng lực cho cả mức replica tối thiểu và tình huống scale tối đa:

- Tổng requests của workload ở minReplicas.
- Tổng requests ở maxReplicas.
- Rollout maxSurge và Pod terminating còn giữ tài nguyên.
- DaemonSet/system workload và Pod overhead.
- Headroom cho node failure hoặc zone failure.
- Node pool min/max và khả năng mở rộng cloud quota.
- Per-node fit: Pod lớn nhất có thể đặt lên một node phù hợp hay không.
- GPU, storage, IP và volume attach constraints.
- Tốc độ cấp node so với tốc độ tăng tải.
- Tải phát sinh thêm trên database, cache, broker và downstream.

Ví dụ một API có maxReplicas 20, mỗi Pod request 500m CPU và 1Gi memory. Chỉ riêng workload ở mức tối đa đã cần khoảng 10 CPU và 20Gi memory theo requests, chưa tính system Pod, DaemonSet, rollout surge và headroom. Nếu node pool chỉ còn 6 CPU allocatable chưa được request, HPA có thể tạo thêm Pod nhưng cluster không thể chạy đủ 20 replica.

Không chỉ cộng tổng capacity. Kiểm tra per-node fit, topology spread, anti-affinity, zone, taint và thiết bị. Tổng capacity đủ không đồng nghĩa mọi Pod đều có vị trí phù hợp.

## 17. Observability và cảnh báo

Nên theo dõi các tín hiệu sau:

| Tín hiệu | Điều cần phát hiện |
|---|---|
| HPA ScalingActive=False | Metric/API không sẵn sàng hoặc không tính được. |
| HPA TARGETS unknown | Metric thiếu, stale hoặc request cần thiết không có. |
| HPA ScalingLimited=True | Replica bị chặn bởi min/max hoặc behavior policy. |
| HPA desired > current | Controller chưa tạo đủ Pod hoặc target chưa reconcile. |
| Pod Pending age/count | Scheduler không tìm được node hoặc volume chưa sẵn sàng. |
| FailedScheduling reasons | Thiếu CPU/memory, taint, affinity, PVC, max Pods. |
| Cluster Autoscaler no expansion option | Không có node group phù hợp. |
| Node group đạt max size | Cần capacity/quota hoặc thay đổi pool. |
| Node Ready chậm | Bootstrap, CNI, CSI hoặc kubelet có vấn đề. |
| Metric freshness/query errors | Metrics pipeline hoặc adapter không đáng tin cậy. |
| Request latency/queue depth | Autoscaling có cải thiện năng lực thực tế không. |

Alert không nên chỉ dựa vào CPU. Có thể kết hợp latency, request rate, queue depth, error rate và số Pod Pending. Đặt ngưỡng theo SLO và workload; tránh cảnh báo liên tục do metric dao động ngắn.

## 18. Những hiểu lầm thường gặp

- **HPA tự tạo node:** HPA chỉ thay đổi số Pod; node autoscaling là tầng riêng.
- **Metrics Server cung cấp mọi metric ứng dụng:** Metrics Server chủ yếu phục vụ CPU/memory resource metrics gần hiện tại.
- **kubectl top hoạt động nghĩa mọi HPA metric đều hoạt động:** custom/external metrics có API adapter riêng.
- **CPU usage vượt request luôn là lỗi:** request là cơ sở utilization/scheduling, không phải hard limit.
- **Không có CPU request nhưng HPA CPU utilization vẫn tính bình thường:** utilization cần request làm mẫu số.
- **Tăng maxReplicas giải quyết Pod Pending:** scheduler vẫn cần capacity và placement phù hợp.
- **Node usage thấp nghĩa còn capacity để schedule:** scheduler tính requests và Allocatable, không chỉ usage.
- **Cluster Autoscaler thêm node khi CPU node cao:** CA thường mở rộng khi có Pod unschedulable phù hợp với node group.
- **Tăng node pool maxSize luôn giải quyết được scale:** cloud quota, subnet IP, zone và instance capacity vẫn có thể chặn.
- **Thêm bất kỳ node nào cũng giúp Pod Pending:** node phải đáp ứng taint, affinity, GPU, storage và topology.
- **HPA scale lên là throughput tăng ngay:** Pod còn phải được schedule, pull image, start và Ready.
- **VPA thay thế HPA:** VPA điều chỉnh resource sizing; HPA điều chỉnh replica.
- **Scale nhanh luôn tốt:** tăng replica có thể quá tải database, broker hoặc dependency.
- **kubectl top là dữ liệu lịch sử:** cần time-series monitoring để phân tích xu hướng và spike.

## 19. Checklist xử lý sự cố

### Khi HPA không scale

- [ ] Kiểm tra HPA target, minReplicas, maxReplicas và behavior.
- [ ] Đọc conditions AbleToScale, ScalingActive, ScalingLimited.
- [ ] Kiểm tra events và message lỗi metric.
- [ ] Xác minh Metrics API/adapter Available.
- [ ] Kiểm tra kubectl top với resource metrics.
- [ ] Xác minh CPU/memory requests nếu dùng Utilization.
- [ ] Kiểm tra metric name, selector, namespace, unit và freshness.
- [ ] Xác nhận HPA target đúng Deployment/StatefulSet.

### Khi HPA đã tăng replica nhưng Pod Pending

- [ ] Xác nhận desired replicas đã tăng.
- [ ] Đọc FailedScheduling events.
- [ ] So sánh requests với Node Allocatable và allocated resources.
- [ ] Kiểm tra taints/tolerations, node affinity và topology spread.
- [ ] Kiểm tra PVC/PV, GPU, ephemeral storage, max Pods và quota.
- [ ] Kiểm tra Cluster Autoscaler/node provisioner có nhận diện Pod không.
- [ ] Kiểm tra node pool max size, cloud quota, instance và IP capacity.
- [ ] Xác nhận node mới Ready và system DaemonSet hoạt động.

### Sau khi khôi phục

- [ ] Metric mới và HPA TARGETS hiển thị giá trị hợp lệ.
- [ ] HPA desired/current replicas hội tụ.
- [ ] Pod mới được schedule và Ready.
- [ ] Throughput tăng, latency/error rate nằm trong SLO.
- [ ] Downstream services không bị quá tải.
- [ ] Scale-down behavior không làm gián đoạn workload.
- [ ] Alert và runbook phản ánh nguyên nhân vừa xử lý.

## 20. Câu hỏi tự kiểm tra

1. HPA, scheduler và Cluster Autoscaler giải quyết ba nhiệm vụ nào?
2. Vì sao HPA có thể hiển thị unknown dù Deployment vẫn đang chạy?
3. Metrics Server cung cấp loại metric nào và không cung cấp loại nào?
4. Custom Metrics API và External Metrics API khác nhau ra sao?
5. Vì sao CPU utilization target cần CPU request?
6. Request quá cao hoặc quá thấp ảnh hưởng autoscaling và scheduling như thế nào?
7. Ba condition AbleToScale, ScalingActive và ScalingLimited cho biết điều gì?
8. Vì sao HPA đã tăng desired replicas nhưng Pod vẫn Pending?
9. Cluster Autoscaler cần điều kiện nào để thêm node?
10. Vì sao tổng CPU cluster còn trống vẫn không bảo đảm Pod schedule được?
11. Node mới chưa Ready có thể thiếu những thành phần nào?
12. HPA, VPA, KEDA và Cluster Autoscaler khác nhau ở mục tiêu nào?
13. Những độ trễ nào nằm giữa metric tăng và Pod Ready?
14. Cần theo dõi tín hiệu nào để biết autoscaling thực sự cải thiện SLO?

Autoscaling chỉ hiệu quả khi metric đáng tin cậy, HPA tính được desired replicas, scheduler tìm được vị trí phù hợp và node autoscaler có thể bổ sung capacity khi cần. Khi HPA không scale, hãy kiểm tra Metrics API, adapter, requests, target và conditions. Khi HPA đã tăng replica nhưng Pod Pending, hãy kiểm tra FailedScheduling, Node Allocatable, placement constraints, node pool limits và cloud quota. Theo dõi đến khi Pod Ready và SLO phục hồi mới xác nhận sự cố đã được giải quyết.

