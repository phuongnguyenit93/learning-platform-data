# Metrics Server, kube-state-metrics và hệ thống lưu metric phục vụ các mục đích khác nhau

Trong Kubernetes, câu hỏi “Pod đang dùng bao nhiêu CPU?”, “Deployment có đủ replica chưa?” và “Mức sử dụng tài nguyên thay đổi thế nào trong 7 ngày?” nghe có vẻ đều là câu hỏi về *metric*, nhưng cần ba loại dữ liệu và cách xử lý khác nhau. **Metrics Server** cung cấp số đo sử dụng tài nguyên gần thời điểm hiện tại; **kube-state-metrics** chuyển trạng thái các đối tượng Kubernetes thành metric; còn **hệ thống thu thập và lưu chuỗi thời gian**, thường là Prometheus kết hợp các thành phần mở rộng, giữ lịch sử để truy vấn, trực quan hóa và cảnh báo.

Đây là phần quan trọng của **quan sát hệ thống (cluster observability)** trong hành trình vận hành Kubernetes: từ Pod, Deployment và Service đến scheduling, networking, lưu trữ, RBAC và autoscaling. Hiểu đúng nguồn metric giúp chọn công cụ chẩn đoán, xây dựng cảnh báo hữu ích và tránh đưa ra quyết định vận hành từ một loại dữ liệu vốn không trả lời được câu hỏi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **resource usage**, **object state** và **historical time series**.
2. Mô tả đường đi từ kubelet đến Metrics Server, `metrics.k8s.io`, `kubectl top` và Horizontal Pod Autoscaler (HPA).
3. Giải thích kube-state-metrics lấy trạng thái từ Kubernetes API và phát metric để Prometheus thu thập như thế nào.
4. Chọn nguồn metric phù hợp khi kiểm tra Deployment, tìm lỗi HPA, lập dashboard hoặc thiết kế cảnh báo.
5. Chẩn đoán các tình huống thiếu dữ liệu, sai nhãn, sai đơn vị, hoặc nhầm giữa trạng thái mong muốn và số đo thực tế.

## 2. Ba lớp dữ liệu, ba trách nhiệm

| Thành phần | Dữ liệu chính | Cách lấy dữ liệu | Lưu lịch sử lâu dài? | Trường hợp sử dụng tiêu biểu |
|---|---|---|---|---|
| **Metrics Server** | CPU và bộ nhớ đang sử dụng của Node/Pod/container | Thu resource metrics từ kubelet rồi cung cấp qua `metrics.k8s.io` | **Không**; chỉ giữ tập số liệu ngắn hạn để phục vụ API | `kubectl top`, HPA dựa trên CPU/bộ nhớ |
| **kube-state-metrics (KSM)** | Trạng thái và cấu hình đối tượng: số replica mong muốn/đang sẵn sàng, pha Pod, restart, requests/limits, trạng thái Job/PVC… | Đọc, watch các đối tượng qua Kubernetes API; xuất endpoint `/metrics` | **Không**; bản thân exporter chỉ trình bày trạng thái được quan sát | Theo dõi chênh lệch desired/actual, vòng đời workload, đối tượng gặp lỗi |
| **Prometheus hoặc hệ thống lưu metric tương đương** | Các mẫu số liệu theo **thời gian**, đến từ nhiều exporter/endpoint | Scrape/pull hoặc nhận dữ liệu qua collector/remote-write tùy kiến trúc | **Có**, theo retention và cấu hình lưu trữ | Dashboard lịch sử, PromQL, alert, phân tích xu hướng, capacity planning |

Không nên coi ba thành phần là những bản thay thế lẫn nhau:

- Metrics Server không phải cơ sở dữ liệu lịch sử để Grafana vẽ biểu đồ nhiều ngày.
- kube-state-metrics không đo CPU đang chạy thực tế; metric `requests.cpu` trong Pod spec chỉ là tài nguyên **yêu cầu**, không phải mức **đang sử dụng**.
- Prometheus không tự biết toàn bộ trạng thái và tài nguyên của cluster; cần cấu hình các nguồn thu thập phù hợp.

### Sơ đồ luồng dữ liệu

```mermaid
flowchart TB
    Kubelet["Kubelet trên Node<br/>resource metrics"]
    APIServer["Kubernetes API Server<br/>Pod, Deployment, Job, PVC..."]
    MS["Metrics Server"]
    MetricsAPI["API tổng hợp<br/>metrics.k8s.io"]
    Top["kubectl top"]
    HPA["HPA CPU / memory"]
    KSM["kube-state-metrics<br/>/metrics"]
    Cadvisor["Kubelet / cAdvisor<br/>container usage metrics"]
    Prom["Prometheus / metric collector<br/>lưu chuỗi thời gian"]
    Dashboard["Grafana / truy vấn PromQL"]
    Alert["Quy tắc cảnh báo<br/>Alertmanager"]
    LongTerm["Lưu trữ dài hạn / HA<br/>Mimir, Thanos, VictoriaMetrics..."]
    Adapter["Metrics adapter<br/>tùy chọn"]

    Kubelet --> MS --> MetricsAPI
    MetricsAPI --> Top
    MetricsAPI --> HPA
    APIServer --> KSM --> Prom
    Kubelet --> Cadvisor --> Prom
    Prom --> Dashboard
    Prom --> Alert
    Prom --> LongTerm
    Prom --> Adapter -->|"custom.metrics.k8s.io / external.metrics.k8s.io"| HPA
```

Sơ đồ thể hiện **hai đường thu thập độc lập**. Prometheus thường thu CPU/memory của container từ endpoint metric của kubelet/cAdvisor, chứ không phải dựa vào Metrics Server để có lịch sử mức sử dụng workload. HPA dùng CPU/memory chuẩn có thể làm việc qua Metrics Server mà không cần cài Prometheus.

## 3. Metrics Server: số đo tài nguyên cho API và autoscaling

### 3.1. Nó hoạt động thế nào?

1. Kubelet của mỗi Node cung cấp số đo sử dụng CPU và bộ nhớ của Node, Pod và container. Cách kubelet công bố các số đo này phụ thuộc phiên bản và cấu hình Kubernetes.
2. Metrics Server thu thập, chuẩn hóa các số đo resource từ kubelet trong những chu kỳ ngắn.
3. API Server đăng ký API tổng hợp `metrics.k8s.io` qua đối tượng `APIService`, chuyển yêu cầu đến Metrics Server.
4. Các client như `kubectl top` hoặc HPA lấy số liệu qua resource metrics API.

Các lệnh kiểm tra thường dùng:

```bash
# Liệt kê mức CPU/bộ nhớ của Node.
kubectl top nodes

# Xem Pod thuộc tất cả namespace; --containers để tách container.
kubectl top pods -A
kubectl top pods -n demo --containers

# Kiểm tra API tổng hợp và Metrics Server (nếu cài tại kube-system).
kubectl get apiservice v1beta1.metrics.k8s.io
kubectl -n kube-system get deployment metrics-server

# Đọc trực tiếp resource metrics API.
kubectl get --raw /apis/metrics.k8s.io/v1beta1/nodes
kubectl get --raw /apis/metrics.k8s.io/v1beta1/namespaces/demo/pods
```

Những lệnh có namespace `demo` chỉ hoạt động khi namespace đó tồn tại và quyền RBAC cho phép truy cập; vị trí triển khai Metrics Server có thể khác `kube-system` ở một số bản phân phối. Trong `kubectl top`, CPU thường được hiển thị bằng **millicore** (`m`), bộ nhớ bằng các đơn vị như **Mi**; đây là số liệu sử dụng tại thời điểm/lát cắt đo gần đây, không phải số resource đã khai báo trong manifest.

### 3.2. Vì sao Metrics Server phục vụ HPA?

Xét container có:

```yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Nếu đang sử dụng trung bình `150m` CPU, mức sử dụng theo **tỷ lệ request** là:

```text
CPU utilization = (CPU usage / CPU request) x 100%
                = (150m / 200m) x 100%
                = 75%
```

Giả sử HPA đặt mục tiêu `averageUtilization: 70`, giá trị 75% là tín hiệu có thể cần tăng replica. HPA còn xét số Pod hiện tại, dữ liệu bị thiếu, thời gian ổn định, dung sai và chính sách scale; vì thế không nên hiểu là vượt 70% sẽ tăng Pod ngay lập tức.

Ví dụ cấu hình HPA khi đã có Deployment tên `web` trong namespace `demo`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: web
  namespace: demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: web
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

HPA CPU theo tỷ lệ yêu cầu **container phải khai báo `requests.cpu`** phù hợp. Nếu request cần thiết bị thiếu, HPA có thể không tính được mức sử dụng CPU tương đối và báo metric không khả dụng. `limits.cpu` là giới hạn tối đa về thực thi CPU, **không phải mẫu số** của công thức HPA utilization.

Lệnh quan sát quyết định của controller:

```bash
kubectl get hpa -n demo
kubectl describe hpa web -n demo
kubectl get deployment web -n demo
```

Các event trong `describe hpa` giúp phân biệt thiếu metric, target chưa tồn tại và giới hạn replica. Khi sử dụng mục tiêu memory, cần nhớ memory có thể tăng vì cache hoặc hành vi giữ heap; quyết định autoscaling nên dựa vào tính chất ứng dụng, không mặc định mọi tăng trưởng memory đều cần thêm replica.

### 3.3. Những điều Metrics Server không trả lời

- “CPU trung bình tuần trước là bao nhiêu?” — cần hệ thống lưu chuỗi thời gian.
- “Deployment thiếu mấy replica so với mong muốn?” — đọc Kubernetes API hoặc metric từ kube-state-metrics.
- “Disk I/O, network throughput, độ trễ HTTP hoặc lỗi 5xx ra sao?” — cần exporter, kubelet/application metrics và công cụ thu thập tương ứng.
- “Pod không Ready vì probe nào?” — cần kết hợp status, event, log và kết quả probe; số CPU/memory một mình không giải thích được.

## 4. kube-state-metrics: biến trạng thái Kubernetes thành metric

### 4.1. Nguồn dữ liệu là Kubernetes API, không phải kubelet usage

kube-state-metrics là một exporter thường chạy trong cluster. Nó dùng quyền **list/watch** trên các tài nguyên được cấu hình để nhận thay đổi từ API Server, sau đó xuất các họ metric tại `/metrics` theo định dạng mà hệ thống như Prometheus có thể thu thập. Bản thân KSM không đo trực tiếp CPU tiêu thụ của một container và không là nguồn log hay trace.

Một số họ metric điển hình (tính sẵn có và nhãn cụ thể có thể thay đổi theo phiên bản/cấu hình):

| Metric | Phản ánh điều gì? | Cách diễn giải |
|---|---|---|
| `kube_deployment_spec_replicas` | Số replica được cấu hình trong Deployment | **Desired state** |
| `kube_deployment_status_replicas_available` | Số replica đang Available theo status | **Observed state** |
| `kube_pod_status_phase{phase="Pending"}` | Pod đang ở pha Pending hay không | Trạng thái, không phản ánh lượng CPU sử dụng |
| `kube_pod_container_status_restarts_total` | Số lần container đã restart | Dấu hiệu cần điều tra; tăng giá trị không tự nói rõ nguyên nhân |
| `kube_pod_container_resource_requests{resource="cpu"}` | CPU request được khai báo của container | Cấu hình tài nguyên, không phải CPU usage |
| `kube_persistentvolumeclaim_status_phase` | Pha trạng thái PVC | Quan sát vòng đời lưu trữ |

Để phát hiện Deployment thiếu replica, so sánh hai loại trạng thái:

```promql
kube_deployment_spec_replicas{namespace="demo", deployment="web"}
```

```promql
kube_deployment_status_replicas_available{namespace="demo", deployment="web"}
```

Ví dụ `spec_replicas = 5`, `available_replicas = 3`: có chênh lệch giữa trạng thái mong muốn và trạng thái thực tế. Cần kiểm tra tiếp Pod bị Pending, ImagePullBackOff, readiness probe, resource quota, scheduler hoặc rollout; **không** thể kết luận “thiếu CPU” chỉ từ hai metric trên.

Để thấy Pod Pending theo namespace:

```promql
sum by (namespace) (kube_pod_status_phase{phase="Pending"} == 1)
```

Để tìm Pod có container restart trong 15 phút gần đây:

```promql
sum by (namespace, pod) (
  increase(kube_pod_container_status_restarts_total[15m])
)
```

Đây là **PromQL chạy trên hệ thống đã scrape kube-state-metrics**, không phải cú pháp lệnh `kubectl`. Việc Pod bị xóa/tạo lại hoặc chuỗi thời gian thay đổi danh tính có thể ảnh hưởng cách đếm restart theo cửa sổ thời gian.

### 4.2. Vì sao vẫn cần một hệ thống thu thập?

KSM cung cấp **ảnh chụp trạng thái ở thời điểm bị scrape**; nó không tự trả lời “Deployment này bị thiếu replica bao lâu trong 24 giờ?” nếu không có hệ thống đã lưu các mẫu metric. Prometheus có thể scrape `/metrics` định kỳ, gắn timestamp và lưu các mẫu. Từ đó ta phân biệt:

- Một đợt thiếu replica ngắn trong rollout bình thường.
- Một đợt thiếu replica kéo dài và cần cảnh báo.
- Số lượng Pod Pending tăng dần vào thời điểm Node hết khả năng scheduling.

Trong các hệ thống dùng Prometheus Operator, **ServiceMonitor/PodMonitor** có thể khai báo cách discover và scrape KSM. Đây là Custom Resource thuộc Prometheus Operator, không phải tài nguyên tích hợp sẵn trong Kubernetes. Tên Service, port, nhãn selector và namespace phải khớp với bản triển khai thực tế.

## 5. Hệ thống lưu metric: từ mẫu số liệu đến biểu đồ và cảnh báo

### 5.1. Các thành phần thường gặp

1. **Nguồn metric:** kube-state-metrics, kubelet/cAdvisor, node-exporter, ingress controller và các ứng dụng tự xuất `/metrics`. Chúng trả lời những nhóm câu hỏi khác nhau.
2. **Discovery và thu thập:** Prometheus xác định target rồi scrape theo chu kỳ; một collector khác có thể nhận, xử lý hoặc chuyển tiếp metric.
3. **Time-series database (TSDB):** lưu các mẫu có tên metric, tập nhãn, giá trị và timestamp theo chính sách retention.
4. **Truy vấn và giao diện:** PromQL và dashboard (thường dùng Grafana) để xem hiện trạng và xu hướng.
5. **Cảnh báo:** quy tắc đánh giá chuỗi thời gian; có thể chuyển các alert sang Alertmanager để nhóm, định tuyến, khử trùng lặp và gửi thông báo.
6. **Lưu dài hạn/khả dụng cao khi cần:** Prometheus có lưu trữ cục bộ; các giải pháp như Thanos, Mimir hoặc VictoriaMetrics mở rộng khả năng truy vấn, lưu giữ hoặc vận hành đa replica theo kiến trúc riêng. Không phải mọi giải pháp đều dùng cùng một cơ chế chuyển dữ liệu; chẳng hạn có hệ thống dùng `remote_write`, có hệ thống dùng object storage/sidecar.

Chẳng hạn:

- **CPU usage của container:** có thể đến từ metric `container_cpu_usage_seconds_total` ở kubelet/cAdvisor. Đây là counter CPU-seconds, muốn xem mức sử dụng theo core cần tính `rate(...[5m])`.
- **Số replica sẵn sàng:** đến từ `kube_deployment_status_replicas_available` của KSM. Đây là trạng thái tại mỗi lần scrape.
- **Độ trễ API của ứng dụng:** đến từ instrumentation trong chính ứng dụng hoặc telemetry collector; hai thành phần Metrics Server và KSM đều không tự đo được.

Ví dụ truy vấn mức sử dụng CPU theo Pod (nếu Prometheus thực sự thu metric tương ứng từ kubelet/cAdvisor):

```promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="demo",
    container!="",
    container!="POD"
  }[5m])
)
```

Kết quả có đơn vị **CPU core**: `0.25` tương ứng xấp xỉ `250m`. Tên metric, nhãn và khả năng truy cập endpoint kubelet/cAdvisor phụ thuộc môi trường; xác nhận target và nhãn trước khi sao chép query. Metric này là **actual usage**, khác với `kube_pod_container_resource_requests` do KSM công bố.

### 5.2. Cảnh báo phải dựa trên ý nghĩa metric

Giả sử muốn cảnh báo khi Deployment liên tục thiếu replica:

```yaml
groups:
  - name: kubernetes-workloads
    rules:
      - alert: DeploymentReplicasUnavailable
        expr: |
          kube_deployment_spec_replicas
            > on(namespace, deployment)
          kube_deployment_status_replicas_available
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Deployment {{ $labels.namespace }}/{{ $labels.deployment }} thiếu replica"
```

Ví dụ này minh họa **Prometheus alerting rule**, không phải một tài nguyên Kubernetes tự chạy khi `kubectl apply`. Cần nạp rule vào Prometheus (trực tiếp hoặc qua cơ chế của operator), cấu hình thu thập KSM và kiểm tra dữ liệu thực tế. `for: 10m` tránh cảnh báo ngay đối với phần lớn dao động ngắn khi rollout, nhưng ngưỡng phù hợp còn tùy SLO của ứng dụng. Với Deployment có số replica mong muốn bằng 0, quy tắc `spec > available` không tự cảnh báo.

Một hệ thống quan sát đủ tin cậy còn phải có cảnh báo **nguồn thu thập mất dữ liệu** (ví dụ scrape target không còn `up`), nếu không dashboard trống có thể bị nhầm thành “hệ thống khỏe”.

### 5.3. Retention, cardinality và chi phí

Mỗi tổ hợp tên metric và tập nhãn xác định một chuỗi thời gian. Nếu gắn nhãn có số giá trị rất lớn hoặc thay đổi liên tục (request ID, user ID, URL động), số chuỗi tăng mạnh, làm tốn bộ nhớ, đĩa và thời gian truy vấn. Đặc biệt với KSM, cần thận trọng khi bật allowlist cho các label/annotation Kubernetes: thông tin metadata có thể chứa dữ liệu nội bộ, đồng thời làm tăng cardinality.

Thiết kế lưu trữ nên xét thời gian retention, khối lượng dữ liệu, tần suất scrape, phục hồi sau sự cố và quyền truy cập. Một Prometheus chỉ lưu trên ổ đĩa tạm của Pod có thể mất lịch sử khi volume bị xóa; dashboard và cảnh báo cần được đánh giá cùng yêu cầu lưu trữ, HA và backup.

## 6. Chọn đúng công cụ theo tình huống

| Câu hỏi vận hành | Nguồn thích hợp | Vì sao? |
|---|---|---|
Node/Pod đang tiêu thụ bao nhiêu CPU và RAM? | `kubectl top` qua Metrics Server | Cần số đo resource gần hiện tại |
HPA CPU tự động tăng/giảm replica được không? | Metrics Server + `metrics.k8s.io` + khai báo requests | HPA Resource metric cần usage và baseline request |
Deployment mong muốn 6 Pod nhưng chỉ có 4 Pod Available? | `kubectl get/describe deployment` hoặc KSM | Cần đối chiếu desired/observed state |
Pod Pending kéo dài bao lâu? | KSM + Prometheus | Cần trạng thái theo thời gian |
CPU container tăng liên tục suốt 3 ngày? | Metric kubelet/cAdvisor + hệ thống lưu time series | Cần actual usage lịch sử |
Tỷ lệ HTTP 5xx, p95 latency, business throughput? | Application/ingress metrics + Prometheus/collector | Cần số đo của request và nghiệp vụ |
HPA scale theo số message trong hàng đợi? | External metric provider/adapter phù hợp | HPA cần metric ngoài CPU/RAM chuẩn |
Vì sao Pod CrashLoopBackOff? | `kubectl describe`, event, log; phối hợp KSM và usage metric | State/restart là chỉ dấu; nguyên nhân nằm ở event, log, config hoặc runtime |

**Lưu ý về autoscaling ngoài CPU/memory:** HPA hỗ trợ thêm custom/external metrics qua các API như `custom.metrics.k8s.io` và `external.metrics.k8s.io` khi có adapter thích hợp. Cài Prometheus riêng lẻ **không tự** biến PromQL thành nguồn cho HPA; phải có thành phần cung cấp API metric tương ứng.

## 7. Thực hành chẩn đoán một workload

Giả sử cluster có namespace `demo`, Deployment `web`, HPA `web`, Metrics Server và một bộ Prometheus/KSM đã được cài đặt. Bối cảnh mẫu này nhằm tập trung vào **quan sát và suy luận**, không giả định mọi cluster đều cài các addon.

### Bước 1: Xác định ba nguồn sự thật

```bash
# Desired/observed state trực tiếp từ Kubernetes API.
kubectl get deployment web -n demo
kubectl describe deployment web -n demo
kubectl get pods -n demo -o wide

# Usage metric gần hiện tại.
kubectl top pods -n demo --containers

# Kết quả đánh giá autoscaling.
kubectl describe hpa web -n demo
```

Đặt các câu hỏi theo thứ tự: (1) Deployment muốn mấy replica? (2) hiện có mấy replica Available? (3) HPA đang đọc được metric nào và target bao nhiêu? (4) Pod đang dùng bao nhiêu CPU/memory so với requests? Nếu HPA hiển thị `<unknown>`, trước tiên xem event và đường resource metrics; chưa nên kết luận workload cần thêm Node.

### Bước 2: So sánh dữ liệu lịch sử

Trong giao diện Prometheus/Grafana đã được kết nối với kube-state-metrics, xem:

```promql
kube_deployment_spec_replicas{namespace="demo", deployment="web"}
```

```promql
kube_deployment_status_replicas_available{namespace="demo", deployment="web"}
```

Nếu hai đường lệch nhau 2–3 phút trong lúc rolling update rồi trở lại bằng nhau, có thể đó là biến động hợp lệ của rollout. Nếu lệch dai dẳng, tra tiếp:

```bash
kubectl get events -n demo --sort-by=.lastTimestamp
kubectl describe pod -n demo <ten-pod>
kubectl logs -n demo <ten-pod> -c <ten-container> --previous
```

Thay `<ten-pod>` và `<ten-container>` bằng tên thực tế; `--previous` chỉ có dữ liệu nếu container đã có một phiên trước đó. Ví dụ, event `FailedScheduling` hướng tới kiểm tra requests, taints/tolerations, quota hoặc sức chứa Node; event `FailedMount` hướng tới lớp lưu trữ. Metric chỉ giúp **định vị triệu chứng**, còn kết luận nguyên nhân phải dựa vào những bằng chứng này.

### Bước 3: Tạo giả thuyết và chọn phép đo

Nếu CPU tăng nhưng Deployment vẫn có đủ replica, hãy kiểm tra ứng dụng có đang chịu tải không, HPA có mục tiêu CPU thích hợp không, và CPU requests có hợp lý không. Nếu số replica Available giảm nhưng CPU rất thấp, ưu tiên readiness probe, image pull, PVC hoặc scheduling. Nếu tất cả chỉ số “biến mất” cùng lúc trên dashboard, kiểm tra Prometheus target, quyền scrape và đường lưu trữ trước khi suy diễn cluster không còn tải.

## 8. Các lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Kiểm tra trước tiên | Hướng xử lý |
|---|---|---|
Lệnh `kubectl top` báo `Metrics API not available` | `kubectl get apiservice v1beta1.metrics.k8s.io`; Pod/log Metrics Server | Kiểm tra APIService `Available`, addon có chạy, kết nối Metrics Server tới kubelet, DNS/network, chứng chỉ và RBAC |
Metrics Server đã Running nhưng vẫn không lấy được metric một số Node | Log Metrics Server, trạng thái Node, endpoint kubelet, TLS | Xác minh địa chỉ Node có thể truy cập và certificate hợp lệ; xử lý cấu hình kết nối thực tế |
HPA hiển thị `<unknown>` hoặc `FailedGetResourceMetric` | `kubectl describe hpa`, `kubectl top`, requests của container | Sửa nguồn resource metric hoặc requests bị thiếu; kiểm tra workload target |
Prometheus không có metric `kube_deployment_*` | Target KSM có `up` không, endpoint `/metrics`, ServiceMonitor/selector | Sửa scrape/discovery, kiểm tra namespace, service port, quyền và cấu hình exporter |
Dashboard thấy số CPU khác `kubectl top` | Nguồn metric, thời điểm, cửa sổ `rate`, đơn vị và cách gom nhãn | So sánh cùng Pod/container, cùng khoảng đo; phân biệt millicore, core, working set và requests |
Biểu đồ không có dữ liệu tuần trước dù `kubectl top` đang hoạt động | Prometheus scrape, thời gian retention, hệ thống lưu dài hạn | Không dùng Metrics Server làm nguồn lịch sử; kiểm tra pipeline thu thập/lưu trữ |
Metric KSM có chuỗi trùng lặp hoặc giá trị bị cộng đôi | Target cùng exporter bị scrape lặp, nhãn replica/instance, cách aggregate | Chỉnh discovery và phép tổng hợp để tránh nhân đôi dữ liệu |

**Về bảo mật:** Tránh dùng tùy chọn bỏ kiểm tra TLS của Metrics Server như giải pháp mặc định cho lỗi chứng chỉ kubelet. Nên tìm nguyên nhân về certificate, địa chỉ và trust chain. Hạn chế quyền truy cập các endpoint metric, cấu hình RBAC theo nhu cầu và không đưa metadata nhạy cảm vào metric label một cách tùy tiện.

## 9. Những hiểu lầm cần tránh

1. **“Đã cài Metrics Server thì có đủ metric cho Grafana.”** Sai: Metrics Server chủ yếu phục vụ resource metrics API ngắn hạn. Muốn biểu đồ lịch sử, cần scraper/TSDB và nguồn số đo phù hợp.
2. **“KSM cho biết Pod đang ăn 1 CPU.”** Sai: KSM biết `requests.cpu` hoặc `limits.cpu` từ spec; CPU đang dùng là số đo runtime từ kubelet/cAdvisor hoặc Metrics Server.
3. **“Giảm replica là do thiếu CPU.”** Không đủ căn cứ: cần đối chiếu Deployment status, Pod event/log, readiness, scheduler và metric usage.
4. **“Prometheus chạy rồi thì HPA sẽ scale theo mọi PromQL.”** Sai: HPA chỉ đọc các metrics API đã được cung cấp; custom/external metric cần adapter hoặc provider thích hợp.
5. **“`kubectl top` và Prometheus bắt buộc giống hệt nhau.”** Không nhất thiết: khác nguồn, cửa sổ lấy mẫu, metric definition, độ trễ cập nhật và cách tính đơn vị có thể tạo chênh lệch.
6. **“Không có series nghĩa là giá trị bằng 0.”** Sai: có thể target mất kết nối, exporter lỗi, Pod bị xóa hoặc query lọc nhãn sai. Thiết kế alert cần xét cả tình huống dữ liệu vắng mặt.

## 10. Tự kiểm tra

**Tình huống A.** `kubectl top pod` chạy bình thường, nhưng Grafana không thể hiển thị CPU của Pod trong tuần trước. Cần làm gì?  
**Gợi ý:** Xác nhận Prometheus thu actual usage từ nguồn phù hợp như kubelet/cAdvisor, kiểm tra retention và target; Metrics Server không cung cấp lịch sử đó.

**Tình huống B.** `kube_deployment_spec_replicas = 5` nhưng `kube_deployment_status_replicas_available = 3`, trong khi CPU usage thấp. Có nên tăng CPU limit ngay?  
**Gợi ý:** Chưa. Trước tiên kiểm tra trạng thái Pod, scheduler, readiness, event và log để biết vì sao replica không Available.

**Tình huống C.** HPA target CPU 70%, Pod khai báo request 200m và dùng 100m. Utilization gần đúng là bao nhiêu?  
**Đáp án:** `100m / 200m = 50%`, thấp hơn mục tiêu 70%. Đó chỉ là một tín hiệu trong quyết định scale; vẫn cần xem số replica và chính sách HPA.

**Tình huống D.** Doanh nghiệp muốn scale theo độ dài queue. Chỉ cần cài Prometheus và Metrics Server?  
**Đáp án:** Chưa đủ. Phải có nguồn đo queue và adapter/provider công bố custom hoặc external metric tương thích HPA.

## 11. Ghi nhớ khi vận hành

- **Metrics Server → resource usage gần hiện tại → `kubectl top` và HPA CPU/memory.**
- **kube-state-metrics → trạng thái đối tượng Kubernetes → phân tích desired/observed state.**
- **Prometheus/TSDB → thu và giữ metric từ nhiều nguồn → lịch sử, dashboard, cảnh báo và điều tra xu hướng.**
- **Metric không thay thế event, log và trace.** Khi khắc phục sự cố, cần nối metric với trạng thái Pod/Deployment, scheduling, cấu hình, networking và lưu trữ.

Khi chọn công cụ, hãy bắt đầu bằng câu hỏi cần trả lời và độ dài thời gian cần quan sát. Chọn đúng nguồn metric, kiểm tra đường đi của dữ liệu, rồi mới thiết kế dashboard hoặc quy tắc autoscaling. Đó là cách dùng mô hình **trạng thái mong muốn** của Kubernetes cùng các tín hiệu thực tế để vận hành cluster an toàn và có thể giải thích được.
