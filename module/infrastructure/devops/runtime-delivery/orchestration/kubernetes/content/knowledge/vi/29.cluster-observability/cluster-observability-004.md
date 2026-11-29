# Phân biệt metric tài nguyên, metric trạng thái đối tượng và metric ứng dụng

## 1. Vì sao phải phân biệt ba nhóm metric?

Trong Kubernetes, một workload có thể đang chạy, tiêu thụ ít CPU nhưng vẫn trả lỗi cho người dùng. Ngược lại, CPU có thể tăng cao trong khi ứng dụng vẫn đáp ứng tốt và tất cả bản sao đều sẵn sàng. Vì vậy, quan sát cluster không thể chỉ dựa vào một biểu đồ CPU hay trạng thái `Running` của Pod.

Ba nhóm metric trả lời ba câu hỏi khác nhau:

1. **Metric tài nguyên (resource metrics):** Hệ thống **đang sử dụng bao nhiêu** CPU, bộ nhớ và tài nguyên khác?
2. **Metric trạng thái đối tượng (object-state metrics):** Các đối tượng Kubernetes **đã đạt trạng thái mong muốn chưa**, chẳng hạn Deployment muốn bốn replica nhưng có bao nhiêu replica khả dụng?
3. **Metric ứng dụng (application metrics):** Dịch vụ **đang phục vụ yêu cầu nghiệp vụ tốt đến đâu**, như tỷ lệ lỗi, độ trễ và lưu lượng?

Đây là ba góc nhìn bổ sung cho nhau. Chúng gắn trực tiếp với nguyên tắc *desired state*: Kubernetes liên tục điều hòa tài nguyên để tiến đến cấu hình mong muốn, nhưng việc một Deployment đã đủ replica không đồng nghĩa giao dịch của người dùng thành công.

**Mục tiêu học tập:** Sau bài này, bạn có thể chọn đúng nhóm metric cho một câu hỏi vận hành, xác định nguồn thu thập phù hợp, viết truy vấn PromQL cơ bản, phân biệt tín hiệu phục vụ autoscaling với tín hiệu sức khỏe ứng dụng và phối hợp ba nhóm để xử lý sự cố.

## 2. Metric trong hệ thống quan sát Kubernetes đến từ đâu?

Metric thường là một **chuỗi thời gian** gồm tên metric, giá trị số, thời điểm đo và tập nhãn (*labels*) phân biệt đối tượng. Ví dụ:

```text
container_memory_working_set_bytes{namespace="demo",pod="checkout-abc",container="app"} 157286400
http_requests_total{service="checkout",method="GET",route="/orders",status_code="200"} 8351
```

Metric đầu biểu diễn lượng bộ nhớ làm việc tại một thời điểm, tính bằng byte; metric sau đếm tổng số HTTP request kể từ khi tiến trình bắt đầu hoặc bộ đếm được đặt lại. Muốn biết tốc độ request/giây, phải tính thay đổi của counter theo thời gian.

Một luồng thu thập phổ biến:

```mermaid
flowchart TD
    K["Kubelet trên node<br/>CPU, memory container"] --> MS["Metrics Server<br/>Resource Metrics API"]
    MS --> TOP["kubectl top / HPA dùng resource metrics"]
    K --> PROM["Prometheus"]
    API["Kubernetes API Server<br/>Deployment, Pod, Node..."] --> KSM["kube-state-metrics"]
    KSM --> PROM
    APP["Ứng dụng<br/>/metrics, instrumented code"] --> PROM
    EXP["node-exporter / nguồn hạ tầng khác"] --> PROM
    PROM --> G["Dashboard, truy vấn PromQL, alert"]
```

Sơ đồ này thể hiện các đường dữ liệu **có thể triển khai**, không có nghĩa một cluster mặc định đã cài đủ mọi thành phần:

- **Kubelet/cAdvisor** cung cấp số liệu sử dụng tài nguyên của container; **Metrics Server** tổng hợp số liệu thích hợp cho `kubectl top` và API `metrics.k8s.io`. Metrics Server không phải kho lưu lịch sử metric dài hạn.
- **Prometheus** có thể scrape metric tài nguyên từ kubelet/cAdvisor và các exporter, lưu chuỗi thời gian rồi phục vụ dashboard, truy vấn và cảnh báo.
- **kube-state-metrics (KSM)** đọc trạng thái đối tượng từ Kubernetes API và chuyển chúng thành metric. Nó không đo trực tiếp CPU thực dùng của container.
- **Ứng dụng hoặc thư viện instrument** phát metric nghiệp vụ, thường tại endpoint HTTP `/metrics`; Prometheus hoặc hệ thu thập tương thích cần được cấu hình để scrape endpoint đó.

Kubernetes API, Metrics API và Prometheus là các giao diện khác nhau. Ví dụ, lệnh `kubectl get deploy` truy vấn Kubernetes API để xem trạng thái Deployment; `kubectl top pod` truy vấn Resource Metrics API; còn PromQL truy vấn cơ sở dữ liệu metric như Prometheus.

## 3. Metric tài nguyên: tải thực tế đang diễn ra

### 3.1. Ý nghĩa và ví dụ

Metric tài nguyên đo mức sử dụng hay áp lực tài nguyên thực tế, thường ở cấp container, Pod hoặc node.

| Tín hiệu | Ví dụ | Đơn vị/kiểu | Có thể trả lời |
| --- | --- | --- | --- |
| CPU container | `container_cpu_usage_seconds_total` | Counter: tổng giây CPU tích lũy | Container đang dùng bao nhiêu core CPU? |
| Bộ nhớ container | `container_memory_working_set_bytes` | Gauge: byte | Bộ nhớ làm việc hiện tại là bao nhiêu? |
| CPU node | `node_cpu_seconds_total` từ node-exporter | Counter: giây CPU theo mode | Node có bị áp lực CPU không? |
| Bộ nhớ node | Metric từ node-exporter, ví dụ `node_memory_MemAvailable_bytes` | Gauge: byte | Node còn bao nhiêu bộ nhớ ước tính khả dụng? |
| Tải CPU/bộ nhớ ngắn hạn | Dữ liệu từ `kubectl top` | CPU: millicore; memory: thường MiB | Pod/container nào đang sử dụng nhiều tài nguyên? |

**CPU được biểu diễn khác bộ nhớ.** Một CPU core tương đương `1000m`; container dùng `250m` có nghĩa đang dùng khoảng 0,25 CPU core trong khoảng lấy mẫu. `container_cpu_usage_seconds_total` là **counter** nên dùng `rate(...[5m])` để đổi thành core sử dụng trung bình. Với bộ nhớ, `container_memory_working_set_bytes` là **gauge**, có thể xem trực tiếp tại thời điểm đo.

Ví dụ PromQL cho namespace `demo`, các Pod thuộc Deployment `checkout`:

```promql
# CPU core trung bình trong 5 phút, theo Pod
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="demo",
    pod=~"checkout-.*",
    container!="",
    container!="POD"
  }[5m])
)
```

```promql
# Working set bộ nhớ (byte), theo Pod
sum by (pod) (
  container_memory_working_set_bytes{
    namespace="demo",
    pod=~"checkout-.*",
    container!="",
    container!="POD"
  }
)
```

Tên metric và nhãn thực tế phụ thuộc phiên bản kubelet, cấu hình scrape và hệ giám sát; kiểm tra metric có tồn tại trước khi đưa truy vấn vào dashboard. Hai truy vấn trên không tự động cho biết request/limit hay mức sử dụng tài nguyên của toàn node.

### 3.2. Phân biệt *usage* với *request*, *limit* và *capacity*

Đây là điểm rất dễ nhầm:

| Khái niệm | Ý nghĩa | Bản chất |
| --- | --- | --- |
| **Usage** | CPU/bộ nhớ container đang dùng thật | Quan sát vận hành; metric tài nguyên |
| **Request** | Lượng CPU/bộ nhớ mà Pod khai báo cần để scheduler đặt lên node | Cấu hình đối tượng; có thể xuất thành object-state metric |
| **Limit** | Giới hạn tài nguyên được thiết lập cho container | Cấu hình; không phải mức tiêu thụ |
| **Capacity/allocatable** | Năng lực tổng và phần có thể phân bổ của node | Thuộc tính/trạng thái node; không phải usage |

Ví dụ container có `requests.cpu: 200m`, `limits.cpu: 500m` và thực dùng `140m`. Nó đang sử dụng `0.14` core, tương đương **70% CPU request**, **28% CPU limit**; tuyệt đối không được gọi đó là "70% CPU node". CPU limit có thể dẫn đến throttling khi tiến trình cố dùng vượt hạn mức, còn vượt memory limit có thể dẫn đến OOM kill.

Metric về khai báo `requests` hay `limits` do kube-state-metrics hoặc kube-scheduler xuất ra vẫn mô tả **thông tin cấu hình đối tượng**, dù tên có chứa từ "resource". Không nên coi chúng là mức sử dụng thực tế.

### 3.3. Quan sát nhanh bằng kubectl

```bash
kubectl top nodes
kubectl -n demo top pods
kubectl -n demo top pod -l app=checkout --containers
```

Các lệnh `kubectl top` cần Metrics Server và API `metrics.k8s.io` hoạt động. Nếu nhận lỗi "Metrics API not available", hãy kiểm tra đường thu thập metric trước; lỗi này tự nó **không chứng minh** ứng dụng đang lỗi. Kết quả `top` là ảnh chụp tải gần hiện tại, không có lịch sử đủ dài để suy luận xu hướng, p95 hay sự cố vừa kết thúc.

## 4. Metric trạng thái đối tượng: Kubernetes đã hội tụ chưa?

### 4.1. Đối tượng và trạng thái mong muốn

Đây là metric phản ánh *spec*, *status*, điều kiện và vòng đời của các đối tượng Kubernetes: Deployment, StatefulSet, DaemonSet, Pod, Node, Job, PVC, HPA...

Ví dụ Deployment `checkout` có `spec.replicas = 4` nhưng chỉ có hai Pod sẵn sàng:

- `kube_deployment_spec_replicas{namespace="demo",deployment="checkout"} = 4`: số replica mong muốn.
- `kube_deployment_status_replicas_available{namespace="demo",deployment="checkout"} = 2`: số replica hiện có thể phục vụ theo trạng thái Deployment.
- Chênh lệch bằng `2` cho biết workload **chưa đạt số replica khả dụng đã yêu cầu**. Nguyên nhân có thể là không schedule được Pod, pull image lỗi, crash, readiness probe không qua, hoặc rollout đang diễn ra.

Các metric trên thường đến từ **kube-state-metrics**:

| Metric | Phản ánh | Cách diễn giải |
| --- | --- | --- |
| `kube_deployment_spec_replicas` | Số replica khai báo | Desired state |
| `kube_deployment_status_replicas_available` | Replica khả dụng | Actual/observed state |
| `kube_pod_status_phase` | Phase của Pod theo nhãn `phase` | Gauge bằng 0 hoặc 1 cho mỗi phase; `Running` không chứng minh app sẵn sàng |
| `kube_pod_container_status_restarts_total` | Số lần restart container được Kubernetes báo cáo | Có thể chỉ ra crash loop; cần đặt trong ngữ cảnh vòng đời Pod |
| `kube_node_status_condition` | Điều kiện của node như `Ready` | Phản ánh trạng thái được API báo cáo |
| `kube_persistentvolumeclaim_status_phase` | Phase PVC | Giúp nhận biết PVC đang `Pending` hay `Bound` |
| `kube_horizontalpodautoscaler_status_desired_replicas` | Số replica HPA đề xuất | Trạng thái điều khiển, không phải lưu lượng hay latency ứng dụng |

Độ chính xác và bộ metric có thể khác nhau theo phiên bản KSM và cấu hình bật/tắt các metric. Một số metric liên quan object-state có nhiều nhãn định danh để truy về đúng namespace và đối tượng.

### 4.2. Truy vấn đối chiếu desired/observed state

```promql
# Số replica còn thiếu để đạt số replica khả dụng mong muốn
kube_deployment_spec_replicas{
  namespace="demo", deployment="checkout"
}
-
on (namespace, deployment)
kube_deployment_status_replicas_available{
  namespace="demo", deployment="checkout"
}
```

```promql
# Số lần container restart tăng trong 15 phút vừa qua,
# cộng theo Pod (không thay thế việc xem events/logs)
sum by (namespace, pod) (
  increase(kube_pod_container_status_restarts_total{
    namespace="demo", pod=~"checkout-.*"
  }[15m])
)
```

Counter restart có thể bị đặt lại khi Pod/container được tạo mới, và chuỗi thời gian cũ có thể biến mất sau khi Pod bị xóa; vì thế không suy tổng số restart xuyên suốt nhiều đời Pod chỉ bằng truy vấn này. Đối với sự cố, cần đối chiếu thêm event, exit code, thông điệp termination và log.

Truy vấn trực tiếp trạng thái:

```bash
kubectl -n demo get deploy checkout
kubectl -n demo describe deploy checkout
kubectl -n demo get pods -l app=checkout -o wide
kubectl -n demo describe pod <ten-pod>
kubectl -n demo get events --sort-by=.lastTimestamp
```

`kubectl get/describe` đọc trạng thái đối tượng và event hiện có, **không phải** truy vấn KSM. Chúng hữu ích để xác nhận dashboard đang phản ánh điều gì và tìm nguyên nhân ngay khi số replica khả dụng thấp hơn mong muốn.

### 4.3. Giới hạn của object-state metric

- `Pod Running` chỉ nói container đã được tạo/chạy trong Pod theo định nghĩa phase; readiness probe chưa chắc thành công.
- `Deployment available = desired` cho biết số replica khả dụng đã đạt mục tiêu, **không đo** tỷ lệ request thành công hay độ trễ của API.
- `PVC Bound` xác nhận volume claim đã được bind, không cho biết query database có chậm hay ứng dụng có ghi dữ liệu thành công.
- KSM quan sát trạng thái qua API Server; dữ liệu có thể có độ trễ so với các thay đổi tức thời. Nó không thay thế event/log khi cần giải thích nguyên nhân chuyển trạng thái.

## 5. Metric ứng dụng: chất lượng dịch vụ người dùng nhận được

### 5.1. Những tín hiệu cần instrument

Ứng dụng phải tự phát ra metric (hoặc dựa vào middleware, runtime, service mesh, OpenTelemetry/Prometheus instrumentation tương ứng). Kubernetes không thể tự suy ra giao dịch đặt hàng thành công từ CPU và số replica.

Nhóm thường dùng là **RED** (*Rate, Errors, Duration*):

| Câu hỏi | Metric minh họa | Diễn giải |
| --- | --- | --- |
| Có bao nhiêu request? | `http_requests_total` | Counter; dùng `rate()` để tính request/giây |
| Bao nhiêu request lỗi? | `http_requests_total{status_code=~"5.."}` | Tính tỷ lệ 5xx trên tổng request; bổ sung lỗi nghiệp vụ nếu cần |
| Request mất bao lâu? | `http_request_duration_seconds_bucket` | Histogram; tính phân vị p95/p99 với `histogram_quantile()` |
| Hàng đợi có bị dồn? | `checkout_queue_depth` | Gauge do ứng dụng định nghĩa |
| Có bao nhiêu đơn hàng hoàn tất? | `checkout_orders_completed_total` | Counter nghiệp vụ |

Tên `http_requests_total`, `status_code`, `service` và các metric `checkout_*` là **ví dụ**: thư viện instrument có thể chọn tên và nhãn khác (như `http_server_requests_seconds_count` hay `code`). Cần kiểm tra endpoint `/metrics` thực tế trước khi sao chép PromQL.

### 5.2. Tính RPS, tỷ lệ lỗi và p95

Giả sử ứng dụng đã công bố counter `http_requests_total` với nhãn `service`, `status_code`, và histogram `http_request_duration_seconds` có nhãn `service`.

```promql
# Số request/giây toàn dịch vụ trong 5 phút
sum(rate(http_requests_total{service="checkout"}[5m]))
```

```promql
# Tỷ lệ HTTP 5xx trong 5 phút (0.05 = 5%)
sum(rate(http_requests_total{
  service="checkout", status_code=~"5.."
}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
```

```promql
# p95 độ trễ HTTP trong 5 phút, đơn vị giây
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
```

**Vì sao truy vấn khác nhau?**

- **Counter** chỉ tăng trong một vòng đời tiến trình và có thể reset khi restart. `rate()` tính tốc độ thay đổi, có xử lý reset trong chuỗi thời gian được quan sát.
- **Gauge** diễn tả giá trị tại thời điểm đo như số job đang đợi; thường xem trực tiếp, hoặc dùng `avg_over_time`/`max_over_time` cho câu hỏi tương ứng.
- **Histogram** biểu diễn số quan sát rơi vào các bucket. `histogram_quantile` cần chuỗi `_bucket` và phải giữ nhãn `le` khi tổng hợp. Không lấy "p95 toàn hệ thống" bằng cách lấy trung bình p95 của từng Pod.

Tỷ lệ 5xx ở trên không tính lỗi 4xx, timeout ở client hay lỗi nghiệp vụ có mã HTTP 200; phải bổ sung tín hiệu phù hợp với SLI/SLO của dịch vụ. Khi mẫu request ít hoặc bằng không, tỷ lệ lỗi có thể dao động mạnh hoặc không xác định; dashboard/alert nên thêm điều kiện lưu lượng tối thiểu.

### 5.3. Chọn nhãn và điểm đo

Nhãn hợp lý: `service`, `namespace`, `method`, `route` dạng khuôn mẫu (ví dụ `/orders/:id`), `status_code` hoặc lớp mã `2xx/5xx`. Tránh đưa `user_id`, `request_id`, email, URL chứa ID duy nhất hay giá trị bí mật làm nhãn: lượng chuỗi thời gian sẽ tăng rất nhanh và có thể lộ dữ liệu nhạy cảm.

Đặt điểm đo sát ranh giới phục vụ request (HTTP middleware, RPC handler, consumer xử lý message) và ở bước nghiệp vụ quan trọng. Nên kết hợp metric với **log** và **trace**: metric cho biết *lúc nào, mức độ nào*, còn log/trace giúp tìm *request nào và vì sao*.

## 6. Bảng so sánh nhanh ba nhóm metric

| Tiêu chí | Tài nguyên | Trạng thái đối tượng | Ứng dụng |
| --- | --- | --- | --- |
| Câu hỏi chính | "Đang tiêu tốn gì, bao nhiêu?" | "Kubernetes đã đưa đối tượng về desired state chưa?" | "Dịch vụ có đáp ứng kỳ vọng người dùng không?" |
| Đối tượng quan sát | Container, Pod, node, hạ tầng | Pod, Deployment, HPA, Node, PVC, Job... | HTTP/RPC, queue, nghiệp vụ |
| Nguồn điển hình | Kubelet/cAdvisor, Metrics Server, node-exporter | Kubernetes API, kube-state-metrics | Code ứng dụng, middleware, SDK, exporter chuyên biệt |
| Ví dụ | CPU core, working-set memory | Desired/available replicas, Pod phase, restart | RPS, 5xx ratio, p95 latency, số giao dịch thất bại |
| Giá trị trong xử lý sự cố | Phát hiện quá tải, thiếu tài nguyên, throttling | Xác định scheduling, rollout, readiness, điều hòa trạng thái | Định lượng tác động đến người dùng |
| Không tự kết luận được | Người dùng có bị lỗi không | Ứng dụng có thực hiện đúng nghiệp vụ không | Nguyên nhân có phải CPU, memory hay scheduling không |

**Cần phân loại theo ý nghĩa, không chỉ theo tên metric hay nguồn lưu trữ.** Prometheus có thể chứa cả ba nhóm. "CPU request" đọc từ đối tượng Pod là trạng thái/cấu hình dù chứa chữ CPU, còn CPU *usage* đo từ kubelet là tài nguyên.

## 7. Tình huống vận hành: cùng một cluster, ba kết luận khác nhau

Giả sử Deployment `checkout` trong namespace `demo` mong muốn bốn replica.

| Bằng chứng | Tình huống A | Tình huống B | Tình huống C |
| --- | --- | --- | --- |
| CPU trung bình / container | Cao và tăng | Thấp | Bình thường |
| Replica available / desired | 4 / 4 | 2 / 4 | 4 / 4 |
| Tỷ lệ 5xx | Thấp | Tăng | Tăng |
| p95 latency | Ổn định | Tăng | Tăng |
| Hướng điều tra | Resource pressure, CPU throttling, tải dự kiến | Pod Events, scheduling, readiness, image/CrashLoopBackOff | Lỗi code, database, upstream, kết nối hay logic nghiệp vụ |

### Tình huống A: CPU cao, nhưng dịch vụ vẫn khỏe

CPU tăng không nhất thiết là sự cố. Nếu số replica sẵn sàng đủ, tỷ lệ lỗi thấp và latency vẫn nằm trong SLO, đó có thể là ứng dụng đang tận dụng tài nguyên hiệu quả. Kiểm tra CPU throttling, HPA trend và headroom trước khi thay đổi request/limit hay tăng replica.

### Tình huống B: CPU thấp, nhưng Deployment chỉ đạt 2/4

Đừng kết luận cần scale xuống vì CPU thấp. Hai Pod có thể đang `Pending` do thiếu tài nguyên hoặc ràng buộc scheduling, đang `ImagePullBackOff`, `CrashLoopBackOff`, hoặc readiness thất bại. Đọc `describe`/events/log trước để xác nhận nguyên nhân.

### Tình huống C: Deployment đủ replica nhưng 5xx tăng

Kubernetes có thể coi workload là khả dụng trong khi database mất kết nối, downstream timeout hoặc logic xử lý thất bại. Mức ưu tiên lúc này là metric ứng dụng theo route/dependency, log lỗi và trace; tăng replica vô điều kiện có thể làm downstream quá tải hơn.

## 8. Thực hành điều tra một Deployment theo ba lớp

Giả định namespace `demo` đã tồn tại, Deployment `checkout` có nhãn Pod `app=checkout`, cluster có Metrics Server, và hệ Prometheus/KSM/ứng dụng đã được cài nếu muốn thực hiện các bước PromQL. Các bước dưới đây chủ yếu đọc dữ liệu, phù hợp khi xử lý sự cố production.

**Bước 1 — Kiểm tra desired/observed state và nguyên nhân Pod chưa sẵn sàng.**

```bash
kubectl -n demo get deployment checkout -o wide
kubectl -n demo rollout status deployment/checkout
kubectl -n demo get pods -l app=checkout -o wide
kubectl -n demo describe deployment checkout
kubectl -n demo get events --sort-by=.lastTimestamp
```

Đối chiếu `DESIRED`/`AVAILABLE` trong trạng thái Deployment và xem Pod nào `Pending`, `Running` nhưng `0/1 Ready` hay restart. Nếu có Pod bất thường:

```bash
kubectl -n demo describe pod <ten-pod>
kubectl -n demo logs <ten-pod> --all-containers=true --tail=100
# Khi container vừa restart, có thể cần xem log của lần chạy trước:
kubectl -n demo logs <ten-pod> -c <ten-container> --previous --tail=100
```

`--previous` chỉ có log khi container trước đó còn được runtime lưu; tên container có thể xem trong mô tả Pod. Kiểm tra readiness/liveness probes, Events, exit reason và các ràng buộc scheduling trước khi thay đổi Deployment.

**Bước 2 — Kiểm tra usage và giới hạn của các container.**

```bash
kubectl -n demo top pods -l app=checkout --containers
kubectl -n demo get deployment checkout -o yaml
```

Đọc `resources.requests`/`resources.limits` trong YAML rồi so với usage. Nếu thiếu Metrics Server, có thể xem metric tài nguyên trong hệ monitoring đang triển khai; đừng sửa workload chỉ để làm biến mất lỗi `kubectl top`. Với nghi vấn OOM, đối chiếu reason `OOMKilled`, memory limit và lịch sử sử dụng/đỉnh bộ nhớ; một mẫu working-set thấp ở hiện tại không loại trừ đỉnh bộ nhớ trước khi container bị kill.

**Bước 3 — Đánh giá tác động người dùng.**

Trên Prometheus/Grafana, xem RPS, 5xx ratio và p95 theo `service=checkout`; nếu có, phân tách theo route, phiên bản rollout và upstream. Kiểm tra xem tỷ lệ lỗi có tăng đúng lúc rollout, lúc Pod bị thay thế, hay khi resource usage vượt ngưỡng. Không có metric ứng dụng là một **khoảng trống observability** cần instrument thêm; không nên suy rằng ứng dụng khỏe chỉ vì dashboard hệ thống xanh.

**Bước 4 — Đặt hành động theo lớp nguyên nhân.**

- Nếu **thiếu replica khả dụng**, ưu tiên sửa image, probe, tài nguyên request, PVC, taint/toleration hoặc lỗi scheduling theo bằng chứng.
- Nếu **tài nguyên chạm giới hạn**, xác nhận throttling/OOM, phân biệt tăng tải hợp lệ và rò rỉ tài nguyên rồi mới cân nhắc scaling, right-sizing hoặc tối ưu ứng dụng.
- Nếu **SLI ứng dụng xấu** trong khi Kubernetes và usage bình thường, kiểm tra dependency, đường mạng, database, cấu hình và bản phát hành.

Sau thay đổi, kiểm tra lại **cả ba lớp** để xác nhận trạng thái đã hồi phục và lỗi người dùng thực sự giảm.

## 9. Liên hệ HPA và autoscaling

HPA là một controller cố gắng điều chỉnh replica để metric mục tiêu đạt ngưỡng. Đối với CPU/memory kiểu `Resource`, HPA lấy số liệu qua Resource Metrics API, thường do Metrics Server cung cấp; nó cần thông tin `requests` phù hợp khi dùng CPU `Utilization`.

Ví dụ một phần cấu hình HPA:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout
  namespace: demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout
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

Giả sử container khai báo CPU request `200m` và sử dụng `140m`, CPU utilization của container đó là `70%` so với **request**. HPA đánh giá utilization trung bình phù hợp trên các Pod được tính đến và điều chỉnh số replica; `70` ở đây không phải 70% CPU node.

Để autoscale dựa trên RPS, độ dài queue hay một metric ứng dụng khác, cần định nghĩa metric phù hợp và cung cấp **Custom Metrics API/External Metrics API** thông qua adapter tương ứng. Prometheus tự thu thập `http_requests_total` **không tự động** khiến HPA dùng được metric này. Một metric mang ý nghĩa scaling tốt cũng không phải lúc nào đủ để xác nhận SLO; theo dõi lỗi và latency sau khi scale.

Khi HPA tăng desired replicas nhưng Deployment không đạt available replicas, hãy kiểm tra đồng thời metric HPA/object-state và scheduling, quota, node capacity hoặc Pod startup. Đây là ví dụ điển hình của việc phải kết hợp **tài nguyên + trạng thái đối tượng + ứng dụng**.

## 10. Cấu hình thu thập metric ứng dụng: một ví dụ

Giả sử container `checkout` đã instrument HTTP metric và lắng nghe `/metrics` tại cổng 9090. Nếu cluster dùng **Prometheus Operator** và đã cài CRD `ServiceMonitor`, có thể khai báo Service và ServiceMonitor như sau:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-metrics
  namespace: demo
  labels:
    app: checkout
spec:
  selector:
    app: checkout
  ports:
    - name: metrics
      port: 9090
      targetPort: 9090
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: demo
  labels:
    release: kube-prometheus-stack
spec:
  selector:
    matchLabels:
      app: checkout
  namespaceSelector:
    matchNames:
      - demo
  endpoints:
    - port: metrics
      path: /metrics
      interval: 30s
```

Đây là **mẫu minh họa**, không phải manifest áp dụng nguyên xi cho mọi cluster. Service chỉ chọn Pod có nhãn `app=checkout`; port và path phải khớp ứng dụng. Prometheus Operator phải được cấu hình chọn ServiceMonitor trong namespace `demo` với bộ nhãn thích hợp (ví dụ nhãn `release` ở trên), đồng thời có quyền truy cập endpoint. Nếu không dùng Prometheus Operator, phải khai báo scrape target theo cơ chế của hệ thu thập tương ứng.

Sau khi kết nối nguồn dữ liệu, xác nhận target ở trạng thái `UP`, kiểm tra metric `http_requests_total` có sample mới, rồi mới dựng dashboard/alert. `up == 1` chỉ xác nhận scrape target phản hồi theo cấu hình, **không bảo đảm** giao dịch ứng dụng thành công.

## 11. Thiết kế dashboard và cảnh báo có ý nghĩa

Một dashboard cho dịch vụ `checkout` nên cho phép trả lời theo thứ tự:

1. **Người dùng có bị ảnh hưởng?** RPS, tỷ lệ lỗi, p95/p99 latency, giao dịch lỗi.
2. **Kubernetes có giữ được desired state?** Desired/available replicas, rollout, restart, Pod readiness, HPA, PVC/Node conditions khi liên quan.
3. **Nút thắt ở đâu?** CPU, working-set memory, throttling, OOM, disk/network hoặc metric dependency.

Ví dụ điều kiện PromQL phát hiện replica thiếu:

```promql
(
  kube_deployment_spec_replicas{
    namespace="demo", deployment="checkout"
  }
  -
  on(namespace, deployment)
  kube_deployment_status_replicas_available{
    namespace="demo", deployment="checkout"
  }
) > 0
```

Điều kiện này nên có khoảng duy trì `for` phù hợp để tránh báo động khi rollout lành mạnh làm replica chưa đủ trong chốc lát. Cảnh báo lỗi ứng dụng nên dùng tỷ lệ lỗi trong một cửa sổ thời gian đủ đại diện, kết hợp điều kiện traffic và ngưỡng SLO. Ngưỡng CPU riêng lẻ là tín hiệu điều tra hữu ích nhưng không thay thế được cảnh báo về trải nghiệm người dùng.

**Các bẫy thường gặp:**

| Bẫy | Hậu quả | Cách tránh |
| --- | --- | --- |
| Xem `CPU 80%` mà không biết mẫu số | Nhầm utilization theo request với CPU node | Ghi rõ core, request, limit và công thức |
| Xem `Pod Running` là dịch vụ khỏe | Bỏ sót readiness và lỗi nghiệp vụ | Kết hợp available replica, success rate và latency |
| Dùng counter như gauge | Biểu đồ cứ tăng dù lưu lượng giảm | Dùng `rate()`/`increase()` theo câu hỏi |
| Lấy trung bình p95 của từng Pod | Phân vị tổng thể không chính xác | Gộp histogram bucket rồi tính `histogram_quantile` |
| Dùng nhãn `request_id`/`user_id` | Cardinality bùng nổ, tốn tài nguyên | Dùng nhãn hữu hạn và route dạng khuôn mẫu |
| Cho rằng cài Metrics Server là có dashboard lịch sử | Không có lưu trữ chuỗi thời gian lâu dài | Dùng hệ monitoring có retention phù hợp |
| Bật metric `/metrics` nhưng không cấu hình scrape | Không có dữ liệu trong Prometheus | Kiểm tra discovery, quyền, target health và nhãn |
| Chỉ nhìn snapshot khi container vừa restart | Bỏ sót đỉnh memory hoặc sự cố đã qua | Đối chiếu lịch sử metric, event, log và restart |

## 12. Ghi nhớ khi vận hành

Đặt đúng câu hỏi để chọn đúng metric:

- **"Pod này đang dùng bao nhiêu CPU, memory?"** → Metric **tài nguyên**, xem `kubectl top` hoặc kubelet/cAdvisor qua Prometheus.
- **"Deployment muốn bốn replica, vì sao chỉ hai replica khả dụng?"** → Metric **trạng thái đối tượng**, kết hợp `kubectl describe`, events và log.
- **"Người dùng gọi API có chậm hoặc lỗi không?"** → Metric **ứng dụng**, theo dõi RPS, 5xx, p95/p99 và tín hiệu nghiệp vụ.

Trong triển khai, cập nhật, giám sát và khắc phục sự cố workload, ba nhóm metric tạo thành bức tranh nhất quán: **tài nguyên** cho biết chi phí và áp lực thực tế, **trạng thái đối tượng** cho biết Kubernetes đang điều hòa đến đâu, còn **ứng dụng** cho biết kết quả mà người dùng nhận được. Quyết định scale, rollback hay sửa cấu hình an toàn cần dựa trên mối liên hệ của cả ba, cùng logs, traces và events khi cần tìm nguyên nhân.
