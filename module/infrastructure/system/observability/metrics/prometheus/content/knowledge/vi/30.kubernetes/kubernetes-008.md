# Phân biệt metric kubelet, cAdvisor và kube-state-metrics

Một Deployment <code>checkout</code> yêu cầu ba replicas. Dashboard cho thấy **có hai Pod Ready**, trong khi CPU của một container lên 0,9 core, còn kubelet của node liên tục báo lỗi khởi động container. Ba câu hỏi này không được trả lời từ cùng một nguồn metrics:

- **Kubernetes API objects** nói Deployment mong muốn bao nhiêu replicas, Pod ở pha nào, container Ready hay đang chờ.
- **Kubelet và container statistics** nói node đang xử lý vòng đời Pod, runtime và tài nguyên thực tế ra sao.
- **Prometheus** scrape những endpoint ấy, gắn nhãn, lưu chuỗi thời gian để truy vấn và cảnh báo.

Nếu nhầm <code>kube_pod_container_resource_requests</code> với <code>container_cpu_usage_seconds_total</code>, một dashboard có thể báo CPU “đang sử dụng” 500m trong khi đó thực ra là **CPU đã khai báo yêu cầu**. Nếu nhầm <code>kubelet_running_pods</code> với <code>kube_pod_status_phase{phase="Running"}</code>, bạn có thể hiểu sai khác biệt giữa quan sát tại node và trạng thái từ Kubernetes API.

Bài thuộc chương **Kubernetes** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nơi người học vận hành Prometheus từ scrape, service discovery, relabeling, nhãn, PromQL, recording/alerting rules đến TSDB, Grafana và cardinality. Trọng tâm là **nguồn gốc, ý nghĩa, độ trễ và cách kết hợp** ba nhóm metrics: **kubelet**, **cAdvisor/container**, **kube-state-metrics**.

> **Ranh giới phiên bản:** tên metric, labelsets, metric stability và nội dung từng endpoint thay đổi theo Kubernetes/kubelet, container runtime, kube-state-metrics, distro và chart. Ví dụ dựa trên các metric names được tài liệu chính thức công bố, nhưng phải kiểm tra version và effective scrape output của cụm bạn. Không suy tên metric chỉ từ một Grafana dashboard được tải sẵn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu **resource usage**, **node-agent operations**, **desired/observed Kubernetes object state**.
2. Nhận diện kubelet <code>/metrics</code>, <code>/metrics/cadvisor</code>, <code>/metrics/resource</code>, <code>/metrics/probes</code> và kube-state-metrics <code>/metrics</code>.
3. Hiểu mối quan hệ giữa cAdvisor nhúng trong kubelet, CRI runtime metrics và Metrics Server.
4. Chọn đúng metric cho CPU thực dùng, memory working set, restarts, Pod readiness, Deployment availability và HPA/requests.
5. Giải thích <code>container_cpu_usage_seconds_total</code> là **Counter core-seconds** cần <code>rate()</code>, còn <code>container_memory_working_set_bytes</code> là **Gauge bytes**.
6. Phân biệt kubelet operation counters/histograms với Pod trạng thái của API.
7. Hiểu <code>kube_pod_container_resource_requests</code> là cấu hình requests theo container, không phải CPU usage; biết khi nào cần scheduler effective Pod requests.
8. Viết PromQL không nhầm <code>job</code>, <code>instance</code>, <code>node</code>, <code>namespace</code>, <code>pod</code>, <code>container</code> và <code>uid</code>.
9. Kết hợp usage từ cAdvisor/resource endpoint với object state từ KSM bằng aggregation hoặc vector matching có kiểm soát.
10. Cấu hình scrape theo endpoint và ServiceMonitor, xác nhận TLS/RBAC/target discovery.
11. Không làm dữ liệu CPU/memory bị đếm đôi khi scrape cùng metric ở <code>/metrics/cadvisor</code> và <code>/metrics/resource</code>.
12. Chẩn đoán KSM thiếu metrics vì permissions/list-watch, API lag, opt-in flags hoặc allowlist.
13. Đánh giá metrics-server, <code>kubectl top</code>, scheduler requests và node-exporter là các nguồn bổ sung, **không đồng nhất** với KSM hay cAdvisor.
14. Thiết kế dashboard, SLI/alerts, lab chỉ đọc và runbook dựa trên đúng nguồn dữ liệu.

## 2. Bức tranh kiến trúc ba nhóm metrics

~~~mermaid
flowchart LR
    API["Kubernetes API Server<br/>Pod/Deployment/Node spec+status"] -->|list/watch| KSM["kube-state-metrics<br/>/metrics:8080"]
    API -->|Pod assignments/config| KL["kubelet trên từng Node"]
    CRI["Container runtime / CRI"] -->|Container stats, status| KL
    CAD["cAdvisor / node cgroups"] -->|Container/node stats theo mode| KL
    KL --> KM["kubelet /metrics<br/>runtime, pod workers, PLEG"]
    KL --> KC["kubelet /metrics/cadvisor<br/>CPU/memory/fs container"]
    KL --> KR["kubelet /metrics/resource<br/>CPU/memory resource"]
    KM --> PROM["Prometheus TSDB"]
    KC --> PROM
    KR --> PROM
    KSM --> PROM
    PROM --> G["Grafana / PromQL / alerts"]
~~~

Một số distro dùng managed agents/collectors, proxy/API-server forwarding hoặc hệ thống bảo mật riêng; sơ đồ biểu diễn **semantics của nguồn** chứ không áp đặt mọi cụm phải scrape trực tiếp <code>https://node:10250</code>.

## 3. So sánh nhanh: chọn nguồn theo câu hỏi

| Câu hỏi | Nguồn phù hợp | Ví dụ |
|---|---|---|
| Kubelet đồng bộ Pod mất bao lâu? | **kubelet <code>/metrics</code>** | <code>kubelet_pod_worker_duration_seconds</code> |
| Container runtime start/create thất bại? | **kubelet <code>/metrics</code>** | <code>kubelet_runtime_operations_errors_total</code> |
| Pod nào sử dụng 0,8 CPU core thực tế? | **container resource statistics** | <code>rate(container_cpu_usage_seconds_total[5m])</code> |
| Container đang dùng memory working set bao nhiêu? | **cAdvisor/resource metrics** | <code>container_memory_working_set_bytes</code> |
| Deployment mong muốn bao nhiêu replicas? | **kube-state-metrics** | <code>kube_deployment_spec_replicas</code> |
| Deployment có bao nhiêu replicas available? | **kube-state-metrics** | <code>kube_deployment_status_replicas_available</code> |
| Pod phase Pending/Running/Failed? | **kube-state-metrics** | <code>kube_pod_status_phase</code> |
| Container được khai báo CPU request 250m? | **kube-state-metrics** hoặc scheduler | <code>kube_pod_container_resource_requests{resource="cpu"}</code> |
| Container đã restart bao nhiêu lần theo object status? | **kube-state-metrics** | <code>kube_pod_container_status_restarts_total</code> |
| <code>kubectl top pods</code> lấy nguồn nào? | **Metrics Server / Metrics API** | <code>metrics.k8s.io</code>, không phải KSM |
| Host CPU/disk/file system chi tiết? | **node-exporter** hoặc host instrumentation | <code>node_cpu_seconds_total</code>, khác KSM |

**Nguyên tắc:** câu hỏi “*đang tiêu thụ tài nguyên bao nhiêu?*” thường cần cgroup/runtime statistics; “*Kubernetes mong muốn/đang báo object có trạng thái gì?*” cần KSM; “*node-agent xử lý Pod/container có lỗi không?*” cần kubelet component metrics.

## 4. Đừng xem kubelet, cAdvisor và KSM là ba phiên bản của cùng metric

Các nhóm dữ liệu nằm ở ba lớp khác nhau:

| Trục | kubelet <code>/metrics</code> | kubelet <code>/metrics/cadvisor</code> | kube-state-metrics <code>/metrics</code> |
|---|---|---|---|
| Chủ thể | **Tiến trình node agent** | Container/pod/node resource stats | **Kubernetes API objects** |
| Đơn vị | Node/process/operation/latency | Container/pod/cgroup/time/bytes | Pod/Deployment/Job/PVC/Node object |
| Cơ chế | Bộ đếm nội bộ kubelet | cAdvisor hoặc CRI tùy cấu hình/version | List/watch API objects |
| Mục đích | Debug kubelet, runtime, pod lifecycle | Theo dõi CPU/memory/network/storage usage | Desired/status/owner/phase/requests |
| Ví dụ | <code>kubelet_runtime_operations_total</code> | <code>container_cpu_usage_seconds_total</code> | <code>kube_deployment_spec_replicas</code> |
| Tập nhãn | <code>operation_type</code>, <code>node</code> và metrics-specific | <code>namespace</code>, <code>pod</code>, <code>container</code>, <code>id</code>... | <code>namespace</code>, <code>pod</code>, <code>uid</code>, <code>deployment</code>... |
| Điều không chứng minh | Pod thực tế Ready chưa | Deployment desired replicas bao nhiêu | Container đang dùng 0,9 core chưa |
| Khi mất nguồn | Kubelet endpoint/auth/process issue | kubelet stats/CRI/cgroup/permission | API list/watch/RBAC/KSM process issue |

Các tên <code>job</code> như <code>kubelet</code>, <code>cadvisor</code>, <code>kube-state-metrics</code> **không được Kubernetes bảo đảm**. Chúng do scrape configurations/charts/collectors đặt và có thể khác giữa clusters; đừng dùng <code>job</code> làm bằng chứng duy nhất của nguồn.

## 5. Kubelet là thành phần gì?

<code>kubelet</code> chạy trên mỗi Node Kubernetes, quản lý vòng đời Pod được giao, giao tiếp với container runtime qua CRI và báo status về control plane. Nó có nhiều endpoint metrics với các chức năng khác nhau:

| Path trên kubelet | Loại thông tin |
|---|---|
| <code>/metrics</code> | Kubelet **internal operations**: pod worker, runtime operations, PLEG, image pulls, running pods, volume stats... |
| <code>/metrics/cadvisor</code> | **Container/node resource metrics**, dùng cAdvisor hoặc CRI tùy mode/version |
| <code>/metrics/resource</code> | Nhóm metrics tài nguyên rút gọn cho node, pod, container: CPU/memory và trạng thái thu thập |
| <code>/metrics/probes</code> | Metrics về hoạt động probes/liveness/readiness/startup, tùy version |
| <code>/stats/summary</code> | **JSON Summary API**, không phải Prometheus exposition |

Port kubelet thường dùng HTTPS <code>10250</code>, có xác thực/phân quyền. Mọi endpoint không nhất thiết được expose trong mọi distro hoặc accessible từ môi trường notebook/sandbox. Port read-only 10255 đã không còn là giải pháp khuyến nghị; không mở lại unauthenticated read-only port chỉ để scrape.

## 6. Kubelet <code>/metrics</code>: đo node-agent operations

Ví dụ từ Kubernetes metrics reference (sự hiện diện/stability phụ thuộc version):

~~~promql
# Các operation mà kubelet gọi qua runtime, Counter.
kubelet_runtime_operations_total

# Lỗi runtime theo operation type, Counter.
kubelet_runtime_operations_errors_total

# Thời gian runtime operations, classic histogram family.
kubelet_runtime_operations_duration_seconds_bucket

# Số Pods đang có running pod sandbox theo kubelet.
kubelet_running_pods
~~~

### Tỷ lệ lỗi container runtime

~~~promql
sum by (instance, operation_type) (
  rate(kubelet_runtime_operations_errors_total[5m])
)
/
clamp_min(
  sum by (instance, operation_type) (
    rate(kubelet_runtime_operations_total[5m])
  ),
  1e-9
)
~~~

Biểu thức trên đưa ra **tỷ lệ errors/operations** của kubelet operations được metric ghi nhận; không đồng nghĩa “tỷ lệ request HTTP 5xx”. <code>clamp_min</code> tránh chia cho 0 nhưng có thể tạo tỷ lệ khó diễn giải khi số operation gần 0; trên dashboard/alert, nên thêm điều kiện volume tối thiểu.

### Pod-worker duration

~~~promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(kubelet_pod_worker_duration_seconds_bucket[5m])
  )
)
~~~

Chỉ dùng công thức classic <code>_bucket</code> khi metric family thực sự có buckets và nhãn như kỳ vọng; đổi tên/mode histogram ở phiên bản tương ứng có thể yêu cầu PromQL khác. Đây là **độ trễ vòng xử lý của kubelet**, không phải latency API phục vụ người dùng.

## 7. cAdvisor đo điều gì?

**cAdvisor** thu thống kê container/cgroup như CPU time, memory working set, I/O, filesystem và một số network metrics. Trong Kubernetes, người dùng thường gặp các metric family <code>container_...</code> qua **kubelet <code>/metrics/cadvisor</code>**, không nhất thiết triển khai cAdvisor như một exporter riêng.

Ví dụ:

~~~promql
# CPU time tích lũy (core-seconds), Counter.
container_cpu_usage_seconds_total

# Memory working set hiện hành (bytes), Gauge.
container_memory_working_set_bytes

# Filesystem usage, có thể thiếu tùy runtime/storage mode.
container_fs_usage_bytes
~~~

**Không giả định** mọi node có đầy đủ mọi <code>container_...</code> metric: container runtime, CRI implementations, cgroup version, kubelet flags và môi trường managed Kubernetes có thể thay đổi coverage và labels.

## 8. Tính CPU thực dùng từ Counter core-seconds

<code>container_cpu_usage_seconds_total</code> là tổng **số giây CPU đã tiêu thụ** tích lũy. Vì là Counter, phải tính tốc độ tăng theo thời gian:

~~~promql
sum by (namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      namespace="payments",
      pod!="",
      container!="",
      container!="POD"
    }[5m]
  )
)
~~~

Đơn vị của kết quả là **CPU cores tương đương**:

~~~text
Container tăng 30 CPU-seconds trong 60 seconds wall clock
=> rate ≈ 30/60 = 0,5 core

Container dùng 2 cores đủ tải trong 60 seconds
=> tăng ≈ 120 CPU-seconds
=> rate ≈ 2,0 cores
~~~

Một pod có thể chạy đa luồng, nên CPU rate **lớn hơn 1 core** là hợp lệ. Không phải tỷ lệ 0–100% cố định; nếu muốn % request/limit/allocatable phải lấy **mẫu số đúng loại**.

### Vì sao lọc <code>container!="POD"</code> và <code>container!=""</code>?

Một số dữ liệu cAdvisor/CRI có các chuỗi tương ứng sandbox/infra container (<code>container="POD"</code>) hoặc cgroup tổng (<code>container=""</code>). Cộng cả parent cgroup và child container có thể làm **double-count**. Nhưng **không ép filter này thành chân lý mọi runtime**: kiểm labels thực tế, nhất là với CRI provider và cluster đang chuyển version.

### Không chạy <code>rate()</code> trên memory working set

<code>container_memory_working_set_bytes</code> là Gauge; dùng giá trị hiện hành hoặc <code>max_over_time</code> để nhìn peak, không dùng <code>rate</code> như Counter requests.

## 9. Memory working set là gì?

~~~promql
# Tổng working set của các containers, theo Pod.
sum by (namespace, pod) (
  container_memory_working_set_bytes{
    namespace="payments",
    pod!="",
    container!="",
    container!="POD"
  }
)

# Giá trị cao nhất của working set theo container trong 30 phút:
max_over_time(
  container_memory_working_set_bytes{
    namespace="payments",
    container!="",
    container!="POD"
  }[30m]
)
~~~

Working set là số liệu cgroup/runtime phản ánh **bộ nhớ được xem là đang hoạt động/khó reclaim** theo semantics của nguồn; nó **không đồng nghĩa** heap của ứng dụng, RSS thuần, Node memory used hoặc giới hạn memory. Một số memory cache có thể ảnh hưởng phép đo; để phân tích OOM, kết hợp requests/limits, cgroup memory, container termination reason và node pressure.

Không so <code>container_memory_working_set_bytes</code> với <code>kube_node_status_capacity{resource="memory"}</code> mà bỏ qua đơn vị/loại nhãn và làm như đó là cùng loại chỉ số.

## 10. <code>/metrics/resource</code> khác <code>/metrics/cadvisor</code> thế nào?

Kubelet có endpoint <code>/metrics/resource</code> cung cấp các metrics tập trung vào CPU/memory ở mức Node, Pod, container, ví dụ theo metrics reference Kubernetes:

~~~text
node_cpu_usage_seconds_total
node_memory_working_set_bytes
pod_cpu_usage_seconds_total{namespace="payments",pod="checkout-..."}
pod_memory_working_set_bytes{namespace="payments",pod="checkout-..."}
container_cpu_usage_seconds_total{namespace="payments",pod="...",container="api"}
container_memory_working_set_bytes{namespace="payments",pod="...",container="api"}
resource_scrape_error
~~~

**Cần phân biệt hai điều:**

1. Cùng tên <code>container_cpu_usage_seconds_total</code> có thể xuất hiện trên cả <code>/metrics/cadvisor</code> và <code>/metrics/resource</code> tùy version.
2. Hai endpoint có **mục đích, tập metric, cadence/provider và labels không hoàn toàn giống nhau**; không cộng hai nguồn lại để được “CPU total”.

Khi scraper lấy cả hai jobs, filter theo nhãn nguồn <code>job</code>/<code>metrics_path</code> đã được chuẩn hóa hoặc recording rules authoritative để tránh double count. Nếu filter theo <code>job</code>, cần biết job names của triển khai thực; không mặc định chart nào cũng đặt <code>job="kubelet-resource"</code>.

## 11. Một thay đổi quan trọng: <code>/metrics/cadvisor</code> có thể lấy số liệu từ CRI

**Không diễn giải tên URL <code>cadvisor</code> là chứng cứ rằng toàn bộ dữ liệu vẫn do cAdvisor thu trực tiếp.** Trong các bản Kubernetes hỗ trợ **PodAndContainerStatsFromCRI**, kubelet có thể lấy pod/container resource statistics từ **Container Runtime Interface (CRI)**, thay vì từ cAdvisor, rồi vẫn export trên đường dẫn quen thuộc:

~~~text
Kubelet /metrics/cadvisor
   ├─ mode truyền thống: pod/container data từ cAdvisor
   └─ mode CRI:          pod/container data từ CRI runtime
                         node/machine stats vẫn từ cAdvisor
~~~

Theo tài liệu Kubernetes về CRI pod/container metrics:

- Cần runtime hỗ trợ (ví dụ containerd 2.2+ hoặc CRI-O 1.31+ theo hướng dẫn hiện hành) và bật feature gate tương ứng.
- Khi runtime không cung cấp các metrics kỳ vọng, kubelet có thể **fallback** về cAdvisor.
- Metric <code>kubelet_metrics_provider{provider="cri"}</code> hoặc <code>{provider="cadvisor"}</code> trên kubelet <code>/metrics</code> giúp xác định provider đang hoạt động, **nếu metric tồn tại ở phiên bản đó**.
- Vấn đề label compatibility có thể phát sinh. Tài liệu ghi rõ CRI-O chỉ bổ sung nhãn <code>namespace</code>, <code>pod</code>, <code>container</code> cho CRI metrics trên <code>/metrics/cadvisor</code> từ **CRI-O 1.36.3**; phiên bản cũ hơn có thể thiếu nhãn này.

~~~promql
# Đọc nguồn provider nếu kubelet có xuất metric.
kubelet_metrics_provider
~~~

**Hệ quả thực tế:** sau nâng cấp kubelet/runtime, query <code>sum by(namespace,pod)(rate(container_cpu_usage_seconds_total[5m]))</code> có thể mất một số series dù scrape vẫn <code>up=1</code>, chỉ vì labels thay đổi. Trước khi thay đổi PromQL hoặc xem đó là “Pod không dùng CPU”, xác nhận provider, runtime version và nhãn thực tế trên mỗi node.

## 12. <code>/stats/summary</code> không phải Prometheus endpoint

Một số hướng dẫn hoặc công cụ cũ dùng:

~~~bash
# READ-ONLY, yêu cầu quyền đọc node proxy.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/stats/summary"
~~~

Kết quả là **JSON Summary API** có node/pod/container stats, không phải Prometheus text exposition. Nó thường liên quan đến kubelet và cAdvisor/CRI provider nhưng khác:

~~~text
GET /metrics/cadvisor  → Prometheus exposition
GET /metrics/resource  → Prometheus exposition
GET /stats/summary     → Kubernetes kubelet JSON summary
~~~

Không đặt <code>metrics_path: /stats/summary</code> trong một Prometheus scrape job thông thường và kỳ vọng nó parse JSON thành các metrics <code>container_...</code>. Muốn dùng nguồn này cần collector/adapter phù hợp hoặc dùng chính Prometheus endpoints.

## 13. Metrics Server và <code>kubectl top</code> là một pipeline khác

<code>metrics-server</code> thu resource usage qua kubelet và xuất API <code>metrics.k8s.io</code>. Các lệnh:

~~~bash
kubectl top nodes
kubectl top pods -A
~~~

thường dựa vào Metrics Server (hoặc bộ cung cấp Metrics API tương thích), không trực tiếp truy vấn Prometheus/cAdvisor/KSM. Theo Kubernetes node metrics docs, từ **metrics-server 0.6.x** nó truy cập kubelet <code>/metrics/resource</code>, không còn dùng <code>/stats/summary</code> làm nguồn chính.

| Công cụ | Dữ liệu | Dành cho |
|---|---|---|
| Metrics Server / Metrics API | CPU/memory gần hiện tại, dữ liệu ngắn hạn | HPA dùng resource metrics và <code>kubectl top</code> |
| Prometheus scrape cAdvisor | Chuỗi thời gian container/node resource chi tiết | Dashboards, long-term analysis, alerting |
| Prometheus scrape kubelet <code>/metrics/resource</code> | Resource metrics chuẩn của kubelet | Theo dõi resource qua endpoint này, tùy distro |
| kube-state-metrics | Spec/status của API objects | Desired state, readiness, restarts, requests/limits |

HPA có thể dùng các loại CPU/memory resource metrics, custom metrics hoặc external metrics thông qua các adapters tương ứng; **không mặc định mọi HPA dùng Prometheus**. KSM cũng **không phải Metrics Server**, vì bản thân KSM không phải API <code>metrics.k8s.io</code>.

Nếu <code>kubectl top</code> hiển thị CPU nhưng Prometheus không có <code>container_cpu_usage_seconds_total</code>, đây là khác biệt giữa **hai pipelines**, không nhất thiết có mâu thuẫn về số liệu nguồn. Kiểm scrape permissions/path và time window trước.

## 14. kube-state-metrics (KSM) làm gì?

**kube-state-metrics** là thành phần add-on **list/watch Kubernetes API resources** rồi chuyển **spec/status/metadata của objects** thành các gauge/counter metrics. Ví dụ: Node allocatable, Pod phase, Deployment desired replicas, Job status, PVC capacity request.

~~~mermaid
flowchart LR
    APIS["Kubernetes API Server<br/>Deployment/Pod/Node/PVC objects"] -->|LIST + WATCH| INF["KSM informers/cache"]
    INF -->|Kubernetes object state| EXP["KSM /metrics"]
    EXP --> SCRAPE["Prometheus scrape"]
    SCRAPE --> TSDB["TSDB + PromQL"]
~~~

KSM không hỏi kubelet “container đang dùng bao nhiêu CPU core?” để tạo <code>kube_deployment_spec_replicas</code>. Nó đọc fields của **Kubernetes API object**. KSM xuất metric mô tả **object state hiện hành**, không cam kết tái hiện heuristic hiển thị <code>kubectl get</code> hay chi tiết event log.

Theo tài liệu KSM hiện hành:

- HTTP metrics endpoint mặc định thường là <code>:8080/metrics</code>.
- Telemetry của **chính KSM process** thường ở <code>:8081/metrics</code> (hoặc tên host/port đã cấu hình), có metrics về list/watch và HTTP handling.
- KSM cần ServiceAccount có quyền **get/list/watch các resources tương ứng**; dùng quyền tối thiểu.
- Một số metrics/resources là opt-in theo flags; không phải tất cả được bật mặc định.
- KSM không tự lưu lịch sử dài hạn: Prometheus phải scrape và giữ samples.

## 15. KSM: Deployment desired và available replicas

Hai gauge thường dùng:

~~~promql
# Số replicas được khai báo mong muốn trong Deployment.
kube_deployment_spec_replicas

# Số replicas currently available theo Deployment status.
kube_deployment_status_replicas_available
~~~

Ví dụ:

~~~text
kube_deployment_spec_replicas{
  namespace="payments",deployment="checkout"
} 3

kube_deployment_status_replicas_available{
  namespace="payments",deployment="checkout"
} 2
~~~

**Tình huống:** số desired là 3, available là 2; KSM phản ánh **mismatch theo object status**. Nó **không** cho biết cụ thể container nào đang dùng quá nhiều CPU. Muốn điều tra tiếp, xem readiness, waiting reasons, restarts ở KSM rồi kết hợp kubelet/CRI resource usage và app logs.

### PromQL tính thiếu replicas

~~~promql
clamp_min(
  kube_deployment_spec_replicas
    -
  kube_deployment_status_replicas_available,
  0
)
~~~

Hai metrics có thể mang cùng <code>namespace</code>/<code>deployment</code> nhưng khác nhãn trong một distro/version. Nếu phép trừ trả rỗng, xác minh labelsets và dùng matching rõ:

~~~promql
kube_deployment_spec_replicas
  - on (namespace, deployment)
kube_deployment_status_replicas_available
~~~

**Lưu ý:** cụm có nhiều KSM replicas bị scrape với các nhãn <code>job/instance</code> khác nhau có thể tạo dữ liệu trùng; phép toán sẽ khác nếu hai vế không match một–một. Trước khi dùng ở production, đảm bảo chỉ một logical KSM series cho mỗi Deployment hoặc aggregation/dedup thích hợp.

## 16. KSM: Pod phase là one-hot Gauge, không phải CPU metric

Một bộ metrics KSM:

~~~promql
kube_pod_status_phase{phase="Pending"}
kube_pod_status_phase{phase="Running"}
kube_pod_status_phase{phase="Succeeded"}
kube_pod_status_phase{phase="Failed"}
kube_pod_status_phase{phase="Unknown"}
~~~

Chúng thường xuất nhiều series theo nhãn <code>phase</code> với giá trị **1 hoặc 0** tùy status. Để đếm Pod thực sự đang ở trạng thái Pending:

~~~promql
sum by (namespace) (
  kube_pod_status_phase{phase="Pending"} == 1
)
~~~

Nếu query <code>count(kube_pod_status_phase{phase="Pending"})</code>, bạn có thể đếm **tất cả series Pending kể cả những Pod đang có giá trị 0**. Khi đếm trạng thái cần điều kiện so sánh <code>== 1</code> (không có <code>bool</code>) để lọc các series đang đúng pha.

**Phase Running ≠ container Ready.** Pod có thể ở phase Running nhưng một container chưa Ready; cần <code>kube_pod_status_ready</code>/<code>kube_pod_container_status_ready</code> và các flags phù hợp.

## 17. KSM: container restarts và CrashLoopBackOff

~~~promql
# Counter tổng restart events theo container trong API status.
kube_pod_container_status_restarts_total

# Mức tăng restart trong 15 phút theo Pod và container.
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total[15m])
)

# Container hiện đang Waiting vì CrashLoopBackOff, khi metric tồn tại.
kube_pod_container_status_waiting_reason{reason="CrashLoopBackOff"} == 1
~~~

<code>kube_pod_container_status_restarts_total</code> là Counter từ **KSM API object status**, không phải metric mô tả số lần <code>kubelet_runtime_operations_errors_total</code>. Một container restart có thể do exit code của app, liveness probe failure, OOMKilled, node disruption hoặc lý do khác; để tìm nguyên nhân cần kết hợp terminated reason, logs, events, probes và node stats.

**Bẫy vòng đời:** Pod recreation thường tạo <code>uid</code> mới; tăng restart theo cùng Pod name có thể không bao quát những lần thay Pod bằng một object khác. Khi muốn đếm số sự cố workload lâu dài, cần source event/alert thích hợp hoặc aggregation có quy tắc nhận diện Pod UID mới, không chỉ cộng Counter theo tên.

## 18. KSM: requests/limits là khai báo, không phải mức sử dụng

Một ví dụ thông tin trong Pod spec:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-example
  namespace: payments
spec:
  containers:
    - name: app
      image: example.invalid/checkout:demo
      resources:
        requests:
          cpu: "250m"
          memory: "256Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
~~~

KSM có thể xuất:

~~~promql
# CPU request theo container, resource cpu, unit core.
kube_pod_container_resource_requests{resource="cpu",unit="core"}

# Memory limit theo container, resource memory, unit byte.
kube_pod_container_resource_limits{resource="memory",unit="byte"}
~~~

Ví dụ <code>cpu: 250m</code> tương đương **0,25 core đã yêu cầu**, không chứng minh container đang dùng 0,25 core. <code>memory: 512Mi</code> tương đương **536.870.912 bytes giới hạn**, không phải số bytes hiện đang dùng.

**Lưu ý phiên bản mới:** tài liệu KSM Pod metrics khuyến nghị metric ở **kube-scheduler <code>/metrics/resources</code>** như <code>kube_pod_resource_request</code>/<code>kube_pod_resource_limit</code> cho **effective Pod-level requests/limits**, vì các quy tắc init containers, overhead và Pod-level resources có thể khiến tổng container requests từ KSM khác giá trị tài nguyên scheduler thực sự tính. Không dùng <code>sum(kube_pod_container_resource_requests)</code> như dự báo hoàn hảo cho scheduling của mọi Pods.

## 19. Phân biệt capacity, allocatable, requests và usage

Cho một Node:

~~~text
Node capacity CPU:        8 cores
Node allocatable CPU:     7,5 cores
Pods' declared requests:  5 cores
Actual CPU use now:       3,2 cores
~~~

| Chỉ số | Nghĩa |
|---|---|
| <code>kube_node_status_capacity{resource="cpu"}</code> | Tài nguyên tổng công bố trong Node status, thường từ **KSM** |
| <code>kube_node_status_allocatable{resource="cpu"}</code> | Tài nguyên Kubernetes dành cho scheduling (trừ reservations), thường từ **KSM** |
| <code>kube_pod_container_resource_requests{resource="cpu"}</code> | Container requests được khai báo, **KSM** |
| <code>kube_pod_resource_request</code> | Effective Pod resource request từ **scheduler metrics**, tùy version/config |
| <code>rate(container_cpu_usage_seconds_total[5m])</code> | CPU thực tế tiêu thụ từ **kubelet resource/cAdvisor statistics** |

Không thể suy ra “Node đang sử dụng 5 cores” chỉ từ tổng CPU requests 5 cores; cũng không suy Node còn 4,3 cores scheduling headroom chỉ bằng 7,5 - 3,2 vì scheduling dựa vào requests (và policies khác), không chỉ usage tức thời.

Một dashboard capacity planning tốt đặt **capacity, allocatable, effective requested và usage** trên các biểu đồ có nhãn/đơn vị rõ, thay vì hợp chúng thành một metric “CPU”.

## 20. KSM <code>kube_*_labels</code>, opt-in và rủi ro cardinality

KSM có thể biến Kubernetes labels/annotations được cho phép thành Prometheus labels:

~~~text
kube_pod_labels{
  namespace="payments",
  pod="checkout-...",
  label_app="checkout",
  label_team="payments"
} 1
~~~

Để xuất thêm các nhãn theo chính sách, dùng flags như:

~~~text
--metric-labels-allowlist=pods=[app,team],deployments=[team]
--metric-annotations-allowlist=pods=[example.com/owner]
~~~

Đây là **ví dụ tên flags/format**, phải kiểm tra Kubernetes label keys và version KSM triển khai. KSM không nhất thiết export mọi Kubernetes labels/annotations theo mặc định. **Không bật** <code>pods=[*]</code> hoặc annotations toàn cục vô điều kiện: Pod labels có thể chứa commit hash, UID, build ID, request ID hoặc giá trị biến động, gây series churn/cost và lộ metadata nhạy cảm.

KSM còn có <code>--metric-opt-in-list</code>, <code>--resources</code> và các cơ chế chọn metric/resource khác theo release; một metric không có có thể chỉ vì **không được bật**, khác hoàn toàn với việc object không tồn tại.

## 21. Self-metrics của KSM và lỗi list/watch

KSM nhận object state bằng Kubernetes informers, cần quyền API và đường kết nối ổn định. KSM có telemetry tự theo dõi như:

~~~promql
# Các thao tác LIST Kubernetes API của KSM (nhãn resource,result).
kube_state_metrics_list_total

# Các thao tác WATCH Kubernetes API của KSM.
kube_state_metrics_watch_total
~~~

Theo README KSM, một số version có:

~~~text
kube_state_metrics_list_total{resource="*v1.Node",result="error"}
kube_state_metrics_watch_total{resource="*v1.Pod",result="success"}
~~~

Nếu các counters với <code>result="error"</code> tăng, kiểm tra:

- ServiceAccount/ClusterRole quyền <code>list</code>/<code>watch</code> đúng resource/API group?
- API Server trả 403, 429, connection reset hay timeout?
- KSM có quá tải CPU/memory làm lag informer/cache?
- Có phiên bản Kubernetes resource mới nhưng KSM client-go không tương thích?
- KSM pod có mạng tới API server và cơ chế TLS hợp lệ?

**KSM <code>up=1</code> không đảm bảo list/watch API thành công.** Một exporter KSM có thể trả HTTP 200 trên <code>/metrics</code> dù cache không đầy đủ vì RBAC/network lỗi. Phải quan sát list/watch errors và đối chiếu với <code>kubectl get</code> khi có nghi ngờ.

KSM thường có **hai endpoints**: object-state metrics (thường port 8080) và process/self-telemetry (thường port 8081). Nếu scrape chỉ một endpoint, có thể thấy object state nhưng thiếu các metrics diagnostic tương ứng; xác minh ports/ServiceMonitor trước khi kết luận telemetry đã bị xóa.

## 22. RBAC cho KSM khác RBAC cho kubelet metrics

| Nguồn | Quyền thường cần | Lưu ý bảo mật |
|---|---|---|
| KSM | Kubernetes API <code>list</code>/<code>watch</code> trên resource được theo dõi | KSM nhìn thấy nhiều namespaces/objects, metrics có thể phơi bày metadata nhạy cảm |
| Prometheus → kubelet trực tiếp | Kubelet authn/authz và quyền tương ứng cho metrics | Không mở unauthenticated kubelet port |
| Prometheus → kubelet qua API Server node proxy | Kubernetes API <code>nodes/proxy</code> với <code>get</code> và các quyền discovery cần thiết | <code>nodes/proxy</code> là quyền nhạy cảm; cấp tối thiểu |
| Prometheus → KSM <code>/metrics</code> | Network/Service access; auth/tls nếu stack cấu hình | Không phải cứ đọc KSM là có quyền gọi API trực tiếp |
| Prometheus Service Discovery | K8s API <code>get/list/watch</code> theo role (nodes/pods/services/endpoints/EndpointSlices) | Discovery RBAC tách khỏi scrape RBAC |

Một lỗi 403 khi gọi kubelet <code>/metrics/cadvisor</code> **không tự chứng minh KSM thiếu quyền**; chúng là hai đường request khác nhau. Ngược lại, KSM không nhìn thấy Deployments do thiếu watch permissions dù kubelet container CPU metrics vẫn có thể scrape bình thường.

**Tránh** cấp quyền <code>cluster-admin</code> chỉ để thử một đường metrics. Với kubelet, <code>nodes/proxy</code> có bề mặt quyền rộng, cần review chính sách cluster; một số stack dùng authentication proxy, API Server proxy hoặc managed agents thay cho direct access.

## 23. Đọc kubelet endpoints qua Kubernetes API Server proxy (lab chỉ đọc)

Giả sử bạn **đã được cấp quyền** sử dụng <code>kubectl get --raw</code> trên Node proxy. Thay <code>NODE_NAME</code> bằng tên Node thật:

~~~bash
# READ-ONLY: internal kubelet metrics.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics"

# READ-ONLY: cAdvisor/CRI container resource metrics.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics/cadvisor"

# READ-ONLY: kubelet resource endpoint.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics/resource"

# READ-ONLY: probe telemetry.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics/probes"
~~~

Đầu ra dự kiến của bốn đường trên (nếu cluster/version cho phép) là **Prometheus exposition**, không phải Kubernetes object JSON. Nếu bị 401/403/404, hãy ghi **exact path, quyền, API Server proxy policy và version**, không sửa ClusterRole bừa hoặc chuyển sang kubelet unauthenticated port.

### Kiểm tra danh tính node

~~~bash
# READ-ONLY.
kubectl get nodes -o wide
kubectl get node NODE_NAME -o json
~~~

Thông tin Kubernetes API JSON mô tả Node object (status/capacity/conditions), **khác** metrics CPU time của cgroup. Bạn có thể so object status với resource metrics để điều tra nhưng không xem chúng là cùng sample.

## 24. Scrape kubelet: ví dụ Prometheus cấu hình qua API proxy

Đoạn cấu hình sau **minh họa một job kubelet internal metrics** qua API Server proxy. Trên thực tế, nhiều kube-prometheus-stack/Operator installations đã tạo ServiceMonitor phù hợp — **không thêm job trùng** trước khi kiểm inventory.

~~~yaml
scrape_configs:
  - job_name: "kubelet-internal-lab"
    scheme: https
    kubernetes_sd_configs:
      - role: node
    bearer_token_file: /var/run/secrets/kubernetes.io/serviceaccount/token
    tls_config:
      ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
    relabel_configs:
      - source_labels: [__meta_kubernetes_node_name]
        target_label: node
      - target_label: __address__
        replacement: kubernetes.default.svc:443
      - source_labels: [__meta_kubernetes_node_name]
        regex: (.+)
        target_label: __metrics_path__
        replacement: /api/v1/nodes/$1/proxy/metrics
~~~

Để scrape các endpoint khác, thiết kế **job riêng** với <code>__metrics_path__</code> tương ứng:

~~~text
/api/v1/nodes/$1/proxy/metrics/cadvisor
/api/v1/nodes/$1/proxy/metrics/resource
/api/v1/nodes/$1/proxy/metrics/probes
~~~

Điều kiện:

1. Prometheus ServiceAccount có Kubernetes discovery permissions cho Nodes và quyền proxy/metrics tương ứng theo chính sách cụm.
2. API Server DNS/CA/service token có thể truy cập được từ Prometheus pod.
3. Không tự bật insecure TLS skip verification.
4. Chỉ một logical scrape job cho cùng endpoint/nhóm metrics nếu không có HA redundancy chủ đích.
5. Scrape timeout và interval đủ cho số Nodes/resource stats, không gây overload API Server proxy.

**Tải và RBAC:** API Server proxy có thêm một hop; đối với cụm lớn, direct authorized kubelet scrape hoặc managed endpoint có thể tốt hơn. Không chốt lựa chọn hạ tầng chỉ từ YAML minh họa này.

## 25. ServiceMonitor cho KSM: phải match đúng Service labels và named port

Prometheus Operator/Kube Prometheus sử dụng <code>ServiceMonitor</code> để chọn **Service endpoints** được scrape. Ví dụ **manifest ý tưởng**:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: ksm-object-state
  namespace: monitoring
  labels:
    release: monitoring-stack
spec:
  namespaceSelector:
    matchNames:
      - monitoring
  selector:
    matchLabels:
      app.kubernetes.io/name: kube-state-metrics
  endpoints:
    - port: http
      path: /metrics
      interval: 30s
~~~

Những điều phải xác minh:

- Có Service KSM mang label <code>app.kubernetes.io/name=kube-state-metrics</code> ở namespace được chọn?
- Named port **trên Service** thực sự tên <code>http</code>? Nếu chart gọi <code>http-metrics</code>, manifest này không match.
- Prometheus CR có <code>serviceMonitorSelector</code> và <code>serviceMonitorNamespaceSelector</code> chấp nhận ServiceMonitor này không?
- Prometheus có scrape **cả endpoint KSM metrics 8080 và telemetry 8081** hay chỉ một?
- KSM Service có nhiều replicas với **cùng toàn bộ object metrics** không? Nếu có, phải tránh count double.

<code>ServiceMonitor</code> là CRD của Prometheus Operator, **không phải Kubernetes core API**; không áp nếu cluster chưa có CRD/Operator. Đừng bật annotation-based scraping song song nếu nó khiến endpoint KSM được scrape hai lần.

## 26. Vì sao không dùng ServiceMonitor ở trên để scrape kubelet?

KSM chạy như một Deployment/Service trong cluster, còn kubelet là **node-level component** có endpoint riêng trên mỗi Node. Operator/charts có thể tạo Service/Endpoints/EndpointSlice đại diện kubelet, ServiceMonitor chuyên cho kubelet và nhiều paths:

~~~text
Target group: kubelet /metrics
Target group: kubelet /metrics/cadvisor
Target group: kubelet /metrics/resource
~~~

Việc một KSM ServiceMonitor match được pod KSM **không có nghĩa** nó tự tìm được mọi kubelet Node endpoint. Nếu thiếu <code>container_cpu_usage_seconds_total</code> nhưng <code>kube_deployment_spec_replicas</code> vẫn có, hãy kiểm kubelet cadvisor/resource target discovery, không chỉ xem KSM.

Trong kube-prometheus-stack, nhiều giá trị chart liên quan <code>kubelet</code>, <code>cAdvisor</code>, <code>resource</code>, <code>kube-state-metrics</code> nhưng **tên/đường dẫn tùy phiên bản chart**. Xem rendered manifests và active targets; không copy cấu hình values từ phiên bản khác rồi kết luận behavior giống nhau.

## 27. Nhãn từ ba nguồn thường không trùng nhau

| Metric | Nhãn đại diện thường gặp | Ghi chú |
|---|---|---|
| <code>kubelet_runtime_operations_total</code> | <code>instance</code>, <code>operation_type</code> | <code>instance</code> thường là scrape target, không phải pod |
| <code>container_cpu_usage_seconds_total</code> | <code>namespace</code>, <code>pod</code>, <code>container</code>, <code>id</code>, <code>image</code>, <code>instance</code> | Nhãn tùy runtime/provider; parent cgroups cần lọc |
| <code>pod_cpu_usage_seconds_total</code> | <code>namespace</code>, <code>pod</code> | Endpoint <code>/metrics/resource</code>, không phải metric KSM |
| <code>kube_pod_container_status_ready</code> | <code>namespace</code>, <code>pod</code>, <code>container</code>, <code>uid</code> | API object, trạng thái Ready |
| <code>kube_pod_container_resource_requests</code> | <code>namespace</code>, <code>pod</code>, <code>container</code>, <code>resource</code>, <code>unit</code>, <code>node</code> | Khai báo requests, không usage |
| <code>kube_deployment_status_replicas_available</code> | <code>namespace</code>, <code>deployment</code> | Object Deployment, không có container |
| <code>kube_node_status_allocatable</code> | <code>node</code>, <code>resource</code>, <code>unit</code> | Node object; đơn vị phải kiểm |

**Đừng join bằng <code>instance</code> giữa kubelet/cAdvisor và KSM.** <code>instance</code> của cAdvisor có thể là Node IP:10250, còn của KSM là Pod IP:8080. Hai nhãn cùng tên nhưng **khác thực thể**.

Đối với join CPU usage với container requests, thường dùng <code>namespace,pod,container</code> sau khi loại duplicates; với Node status, dùng <code>node</code>; với Deployment status, dùng <code>namespace,deployment</code>. Trước khi join, đối chiếu labelsets thực tế và cardinality của RHS.

## 28. PromQL: CPU usage so với CPU request đúng đơn vị

Một cách tính **per container** theo nguồn usage đã chọn và request KSM:

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    job="kubelet-cadvisor",
    namespace!="",
    pod!="",
    container!="",
    container!="POD"
  }[5m])
)
/
on (namespace, pod, container)
sum by (namespace, pod, container) (
  kube_pod_container_resource_requests{
    job="kube-state-metrics",
    resource="cpu",
    unit="core"
  } > 0
)
~~~

**Cần thay job selectors** theo config thực tế. Sau phép chia, kết quả:

~~~text
Usage 0,75 cores / request 0,25 cores = 3,0
=> container đang dùng 300% CPU request
~~~

Đây không phải “300% CPU limit” và không chứng minh throttling: CPU requests là trọng số scheduling, không phải hard cap; muốn đo throttling cần counters chuyên biệt khi runtime xuất chúng (ví dụ <code>container_cpu_cfs_throttled_periods_total</code>, với caveat cgroup version).

Nếu KSM có hai replicas cùng xuất request series, <code>sum by</code> ở RHS sẽ **nhân đôi request** và báo usage/request thấp giả. Cần chọn một authoritative KSM metric series hoặc dedup đúng trước aggregation; không dùng <code>sum</code> để che series duplication.

## 29. Dùng Pod-level metrics thay vì cộng containers khi cần tổng Pod

Nếu kubelet <code>/metrics/resource</code> có:

~~~promql
rate(pod_cpu_usage_seconds_total{namespace="payments"}[5m])
pod_memory_working_set_bytes{namespace="payments"}
~~~

thì nó có thể thuận tiện hơn việc cộng tất cả container series trong pod. Nhưng:

- Không cộng **cả Pod-level và container-level** metrics vào cùng tổng CPU; đó là hai cách nhìn resource usage có quan hệ chồng lấp.
- Pod-level CPU usage và tổng CPU containers có thể khác do overhead/infra containers, sampling/provider và các cách thu thống kê.
- Cgroup hierarchy không được cộng parent + child một cách vô tư.
- Pod resource usage vẫn không phải **Pod requested resources** ở scheduler.

Một truy vấn mục đích “Pod nào dùng nhiều CPU nhất”:

~~~promql
topk(
  10,
  rate(pod_cpu_usage_seconds_total{
    namespace="payments",
    job="kubelet-resource"
  }[5m])
)
~~~

Nếu cluster không scrape <code>/metrics/resource</code> hoặc dùng job label khác, query sẽ rỗng; thay bằng cách tổng container CPU từ cadvisor đã chuẩn hóa, không ngầm kết luận tất cả Pods không dùng CPU.

## 30. KSM phase/ready có thể kết hợp với resource usage, nhưng cần join chặt

Ví dụ muốn **CPU usage của Pods đang Running** trong namespace:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    job="kubelet-cadvisor",
    namespace="payments",
    container!="",
    container!="POD"
  }[5m])
)
and on (namespace, pod)
(
  kube_pod_status_phase{
    job="kube-state-metrics",
    namespace="payments",
    phase="Running"
  } == 1
)
~~~

<code>and on</code> ở đây **lọc** series usage theo Pod state, không nhân giá trị usage với gauge state. Điều này hữu ích vì một Pod Running có thể chưa Ready; nếu cần Ready thì dùng metric readiness phù hợp và hiểu one-hot labels.

**Giới hạn:** nếu Pod vừa bị xóa, KSM có thể không còn object trong cache, trong khi container usage mẫu cũ còn trong Prometheus lookback; phép join có thể loại dòng, không có nghĩa container usage chưa từng tồn tại. Ngoài ra, một cluster có nhiều KSM instances chồng lấp có thể tạo RHS duplicates; với set operator <code>and</code> không tạo one-to-many error như arithmetic join nhưng vẫn cần nguồn authoritative.

## 31. Bộ ba nguồn nên được kiểm tra độc lập trên Prometheus

Trước khi viết query kết hợp, xác nhận từng dòng dữ liệu:

~~~promql
# 1. kubelet node-agent:
kubelet_runtime_operations_total

# 2. Container resource statistics (sau khi chọn một job authoritative):
container_cpu_usage_seconds_total{job="kubelet-cadvisor"}

# 3. KSM object-state:
kube_deployment_spec_replicas{job="kube-state-metrics"}
~~~

Nếu một dòng trống:

1. Kiểm Prometheus **Targets** và <code>/api/v1/targets?state=active</code>.
2. Xem <code>job</code>, <code>instance</code>, <code>metrics_path</code>, <code>health</code>, <code>lastError</code>, scrape interval.
3. Thử query **bỏ job filter tạm thời** trong môi trường đọc để biết job thực tế là gì.
4. Kiểm metric có bị <code>metric_relabel_configs</code> drop hay không.
5. Đối với KSM, kiểm API list/watch và version/opt-in; với kubelet, kiểm provider CRI/cAdvisor và endpoint permission.
6. Chỉ sau đó mới viết joins/recording rules hoặc kết luận dữ liệu không tồn tại.

<code>up{job=...}=1</code> là điều kiện cần của một lần scrape thành công, **không chứng minh các metric families cụ thể có mặt**.

## 32. Dashboard gợi ý: phân tầng theo đúng nguồn

| Panel | Metric/chỉ số | Nguồn |
|---|---|---|
| Kubelet runtime operation error rate | <code>rate(kubelet_runtime_operations_errors_total[5m])</code> | Kubelet |
| Kubelet pod sync duration p99 | <code>histogram_quantile(...kubelet_pod_worker_duration_seconds_bucket...)</code> | Kubelet |
| Containers CPU cores | <code>rate(container_cpu_usage_seconds_total[5m])</code> | cAdvisor/CRI |
| Containers memory working set | <code>container_memory_working_set_bytes</code> | cAdvisor/CRI |
| Node/pod CPU, khi sử dụng resource endpoint | <code>node_cpu_usage_seconds_total</code>/<code>pod_cpu_usage_seconds_total</code> | Kubelet resource |
| Deployment desired/available replicas | <code>kube_deployment_spec_replicas</code>/<code>kube_deployment_status_replicas_available</code> | KSM |
| Pod Pending/Failed count | <code>kube_pod_status_phase</code> lọc giá trị 1 | KSM |
| Container restarts | <code>increase(kube_pod_container_status_restarts_total[15m])</code> | KSM |
| Declared CPU/memory requests | <code>kube_pod_container_resource_requests</code> | KSM |
| Effective Pod resource requests | <code>kube_pod_resource_request</code> | Scheduler nếu version xuất |
| KSM list/watch errors | <code>kube_state_metrics_list_total</code>/<code>watch_total</code> | KSM telemetry |
| Scrape health | <code>up</code>, <code>scrape_duration_seconds</code> | Prometheus tự sinh |

Một dashboard tốt ghi rõ **“Used CPU (cores)”**, **“Requested CPU (cores)”**, **“Pod Ready”**, **“Kubelet errors/s”**, thay vì một panel mơ hồ “Kubernetes health”. Với global dashboards, thêm <code>cluster</code>/<code>region</code> có kiểm soát và không cộng HA replicas hai lần.

## 33. Alert example: Deployment thiếu available replicas

Đây là cảnh báo từ **KSM**, không dùng container CPU:

~~~yaml
groups:
  - name: kubernetes-object-state
    rules:
      - alert: KubernetesDeploymentReplicasUnavailable
        expr: |
          (
            kube_deployment_spec_replicas
              - on(namespace, deployment)
            kube_deployment_status_replicas_available
          ) > 0
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Deployment có ít available replicas hơn desired"
          description: "{{ $labels.namespace }}/{{ $labels.deployment }} chưa đạt replicas trong 10 phút"
~~~

**Điều kiện:** chỉ một logical KSM series cho mỗi <code>namespace,deployment</code> tại query layer. Nếu scrape hai KSM replicas với labelsets không giống, cần chọn/khử trùng dữ liệu trước; nếu vế RHS vắng mặt, phép trừ có thể trả vector rỗng, không fire.

Những trường hợp đặc biệt:

- Desired replicas bằng 0 có thể là trạng thái scale down hợp lệ; cảnh báo này không tự fire khi available cũng 0.
- Khi Kubernetes control plane hoặc KSM không có dữ liệu, cần **separate No data/scrape alert**, không coi đó là healthy.
- <code>for: 10m</code> yêu cầu điều kiện giữ đủ thời gian theo **rule evaluation**, khác scrape interval. Tùy độ nhạy SLO, điều chỉnh ngưỡng và thêm condition rollout.
- Việc Deployment unavailable không cho biết nguyên nhân; phân tích Pod/container readiness, restarts, kubelet errors và CPU/memory usage.

## 34. Alert example: Pod CPU cao không đồng nghĩa Pod NotReady

~~~yaml
groups:
  - name: kubernetes-container-usage
    rules:
      - alert: ContainerHighCPUCoreUsage
        expr: |
          sum by (namespace, pod, container) (
            rate(container_cpu_usage_seconds_total{
              job="kubelet-cadvisor",
              namespace!="",
              pod!="",
              container!="",
              container!="POD"
            }[5m])
          ) > 0.8
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Container dùng trên 0,8 CPU core trong thời gian dài"
~~~

**Đây là ngưỡng tuyệt đối 0,8 cores**, không phải “CPU >80% limit”. Một container với limit 4 cores có thể dùng 1 core bình thường; phải chỉnh alert theo workload capacity/request/limit và SLO. Với container request 0,25 core, usage 0,8 core là 320% request nhưng không tất yếu bị throttle.

Nếu muốn alert theo tỷ lệ usage/request, dùng biểu thức ở mục 28 và **không cho phép denominator bằng 0/thiếu request** làm kết luận sai. Đừng dùng CPU usage đơn độc để khẳng định Pod unhealthy: kubelet/requests/ready/latency là các trục khác nhau.

## 35. Case study A — KSM báo Deployment thiếu replicas, CPU không cao

Một buổi sáng:

~~~text
kube_deployment_spec_replicas{deployment="checkout"}             3
kube_deployment_status_replicas_available{deployment="checkout"} 2
container CPU checkout pods                                      ~0,2 cores/pod
kube_pod_container_status_waiting_reason{reason="CrashLoopBackOff"} 1
~~~

**Sai lầm thường gặp:** thấy CPU thấp và kết luận không có vấn đề về resources hoặc ứng dụng. Trên thực tế, một Pod đang CrashLoopBackOff **không đủ thời gian chạy để tiêu thụ CPU cao**.

Trình tự điều tra hợp lý:

1. Xác minh **KSM state** có desired=3, available=2 và Pod/container nào không Ready.
2. Dùng <code>kubectl describe pod</code> / <code>kubectl logs --previous</code> **chỉ khi có quyền** để xem nguyên nhân restart, probe, exit code, OOMKilled.
3. Xem <code>kube_pod_container_status_restarts_total</code> và waiting/terminated reasons phù hợp.
4. Xem kubelet <code>runtime_operations_errors_total</code> và image pulls/node events nếu nghi node/runtime.
5. Xem cAdvisor/CRI CPU/memory **của đúng container lúc còn chạy**, không suy từ CPU thấp trung bình.
6. Theo dõi Deployment available replicas trở lại đủ 3 và alert <code>for</code> reset theo mong muốn.

**Kết luận:** KSM mô tả **độ sẵn sàng theo control plane**; resource usage metrics hỗ trợ tìm nguyên nhân, không thay thế trạng thái object.

## 36. Case study B — Dashboard CPU tăng gấp đôi sau khi bật resource endpoint

Trước rollout, Prometheus scrape kubelet <code>/metrics/cadvisor</code> và query:

~~~promql
sum(rate(container_cpu_usage_seconds_total[5m]))
~~~

Sau rollout, nhóm bật thêm <code>/metrics/resource</code>. Cả hai endpoints có thể trả <code>container_cpu_usage_seconds_total</code> và các scrape jobs có nhãn khác:

~~~text
container_cpu_usage_seconds_total{job="kubelet-cadvisor",pod="checkout-1",...}
container_cpu_usage_seconds_total{job="kubelet-resource",pod="checkout-1",...}
~~~

Query không lọc nguồn **cộng cả hai series**, làm tổng CPU nhảy gấp đôi gần đúng mặc dù workload không đổi.

### Cách xử lý

1. Query <code>count by(job)(container_cpu_usage_seconds_total)</code> để kiểm có bao nhiêu nguồn xuất cùng metric.
2. Kiểm active targets <code>metrics_path</code> và config mới.
3. Chọn **một nguồn authoritative** cho dashboard/container CPU, ví dụ <code>job="kubelet-cadvisor"</code>, sau đó test consistency.
4. Không drop nhầm pod/container metrics cần cho HPA hoặc một use case khác; quyết định giữ endpoint nào dựa vào nhu cầu.
5. Nếu cần hai endpoints để debug, giữ labels phân biệt và tạo recorded metrics không double count.
6. Kiểm các panels/rules khác đang dùng <code>container_memory_working_set_bytes</code> có lỗi tương tự không.

**Kết luận:** cùng tên metric có thể được export từ nhiều endpoints; <code>sum</code> không tự hiểu đó là bản sao của cùng tài nguyên.

## 37. Case study C — KSM <code>up=1</code> nhưng thiếu metrics của Deployments

Sau khi áp một chính sách RBAC:

~~~text
up{job="kube-state-metrics"} = 1
kube_pod_status_phase          có dữ liệu
kube_deployment_spec_replicas  không có dữ liệu
KSM list/watch errors for Deployments tăng
~~~

Có thể Prometheus vẫn scrape KSM được, nhưng KSM **không đủ quyền list/watch deployments** hoặc resource bị loại khỏi <code>--resources</code>/<code>--metric-allowlist</code>.

Trình tự:

1. Xem KSM logs, telemetry list/watch, quyền ServiceAccount đúng API group.
2. Kiểm flags <code>--resources</code>, <code>--metric-allowlist</code>, <code>--metric-denylist</code>, và tương thích KSM/Kubernetes versions.
3. So <code>kubectl get deployments</code> (có quyền) với trạng thái trong Prometheus để xác minh object còn tồn tại.
4. Kiểm KSM metrics endpoint thật (port 8080/ServiceMonitor), khác telemetry port 8081.
5. Kiểm Prometheus metric relabeling không drop <code>kube_deployment_.*</code>.
6. Chỉ chỉnh RBAC/flags theo GitOps và least privilege; không cấp <code>cluster-admin</code> như một mẹo.

**Kết luận:** HTTP scrape <code>up=1</code> không bảo đảm **bộ informer/cache của KSM đầy đủ**.

## 38. Case study D — Sau nâng cấp CRI, một số Pod mất nhãn usage

Một cụm chuyển Kubelet từ cAdvisor làm nguồn pod/container stats sang CRI provider. Số scrape targets vẫn UP, metric <code>container_cpu_usage_seconds_total</code> vẫn hiện, nhưng query:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{namespace!=""}[5m])
)
~~~

bỗng thiếu Pods ở một nhóm Nodes.

### Phân tích

Kubernetes docs ghi nhận thay đổi **provider phía sau <code>/metrics/cadvisor</code>** và khác biệt labels giữa runtime versions; cụ thể, với CRI-O, <code>namespace/pod/container</code> labels của CRI metrics chỉ được bổ sung từ release 1.36.3. Nếu một phần Node chạy runtime cũ hơn, series có thể tồn tại nhưng **không có <code>namespace</code>/<code>pod</code>** như query mong đợi.

### Xác minh

~~~promql
# Nếu metric này có ở bản kubelet, phân theo provider.
kubelet_metrics_provider

# Thử bỏ nhãn namespace/pod để thấy tổng series có mặt.
count by (job, instance) (container_cpu_usage_seconds_total)

# So số series có namespace khác rỗng.
count by (job, instance) (
  container_cpu_usage_seconds_total{namespace!=""}
)
~~~

Sau đó kiểm kubelet version, container runtime version, feature gate, sample labels ở từng node và metrics provider thực tế. **Không tự thêm nhãn <code>namespace</code> bằng regex từ cgroup ID** mà chưa chứng minh nó đúng: có thể dẫn đến misattribution giữa Pods hoặc container reuse.

**Kết luận:** cùng metric name và URL không bảo đảm cùng data provider hoặc labels. Quan sát <code>kubelet_metrics_provider</code> và đối chiếu release là một phần của regression test khi nâng cấp Kubernetes.

## 39. Troubleshooting: triệu chứng và đúng nơi cần kiểm

| Triệu chứng | Kiểm nguồn nào trước? | Hướng điều tra |
|---|---|---|
| Deployment desired 3, available 2 | **KSM** | Spec/status, readiness, restarts, controller observed generation |
| CPU container rất cao | **cAdvisor/CRI/resource** | <code>rate(container_cpu_usage_seconds_total)</code>, memory/limits |
| Kubelet pod-worker p99 cao | **kubelet /metrics** | Pod worker histogram, PLEG/runtime operation latency |
| Node có nhiều lỗi tạo container | **kubelet /metrics** | Runtime operation errors, kubelet logs |
| Pod Pending nhưng CPU bằng 0 | **KSM + scheduler** | Scheduling/events/requests; chưa chạy là điều bình thường |
| KSM <code>up=1</code> nhưng không có Pod metrics | **KSM list/watch** | RBAC, resources/allowlists, list/watch errors |
| CAdvisor metric biến mất sau upgrade | **kubelet/CRI provider** | Feature gate, runtime version, metric family/labels |
| CPU metrics bị cộng đôi | **Prometheus scrape jobs** | /cadvisor và /resource cùng metric, duplicate jobs |
| <code>kubectl top</code> có CPU nhưng Prometheus No data | **Metrics Server vs Prometheus** | Hai pipelines khác, scrape target/permission |
| Pod Ready nhưng Deployment chưa available | **KSM** | Readiness/availability conditions, minReadySeconds, rollout |
| Pod Running nhưng app không phục vụ | **KSM + app telemetry** | Container Ready/liveness và HTTP SLI, không chỉ phase |
| Container OOMKilled nhưng current memory nhỏ | **KSM + historical cAdvisor** | Last terminated reason, memory peak, Pod recreation |
| Query join usage/request rỗng | **Labels của KSM và cAdvisor** | Namespace/pod/container/uid khác, nhiều RHS, missing resource |
| Query usage/request ra giá trị quá nhỏ | **KSM duplicate/units** | Sum nhầm replicas, cores vs millicores, requests vs limits |
| <code>container_fs_usage_bytes</code> không xuất | **Runtime/storage/kubelet** | Coverage, CRI/cgroup/container filesystem mode |
| <code>node_cpu_seconds_total</code> rỗng | **node-exporter**, không phải KSM | Node exporter ServiceMonitor và host agent |
| <code>kube_node_status_allocatable</code> rỗng | **KSM Node informer** | RBAC/--resources=nodes, KSM scrape |
| Metrics chỉ thiếu một namespace | **KSM flags + RBAC** | <code>--namespaces</code>, namespace selector, permissions |
| Metrics mất sau khi object bị xóa | **KSM object lifecycle** | KSM không expose object deleted; Prometheus staleness |
| Metric <code>kube_*_labels</code> thiếu nhãn team | **KSM labels allowlist** | Opt-in flag, label thật, cardinality policy |
| KSM process CPU/memory cao | **KSM telemetry** | API objects count, allowlists, list/watch, sharding, limits |
| Prometheus nhận KSM hai lần | **Prometheus discovery** | Duplicate ServiceMonitors/jobs/annotation scraping |
| KSM metric thay tên hoặc biến mất | **Version/stability stage** | KSM release docs STABLE/EXPERIMENTAL/DEPRECATED |
| Node stats trên <code>/metrics/resource</code> không có | **Kubelet endpoint** | Version, permissions, container runtime |
| HPA scale nhưng dashboard CPU khác <code>kubectl top</code> | **Metrics Server/Prometheus** | Cadence/aggregation/time windows, requests, multiple sources |

**Thứ tự chẩn đoán:** xác định câu hỏi nghiệp vụ → tên metric/nguồn → target scrape/lastError → raw samples/labels → phiên bản/feature flags → PromQL logic/joins → dashboard/rules. Đừng sửa nhiều nguồn cùng lúc.

## 40. Lab A — Khảo sát ba nguồn hoàn toàn chỉ đọc

**Điều kiện:** có Prometheus và Kubernetes cluster được phép quan sát. Không yêu cầu sửa RBAC, tạo ServiceMonitor hay bật API admin.

### Bước 1 — Kiểm Prometheus đang scrape gì

~~~bash
# READ-ONLY trên một Prometheus được cấp quyền.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Từ kết quả <code>activeTargets</code>, lập bảng:

| Target (từ API) | scrapeUrl / metrics_path | job | health | lastError | Nhóm nguồn |
|---|---|---|---|---|---|
| Node A | .../metrics | ... | ... | ... | kubelet |
| Node A | .../metrics/cadvisor | ... | ... | ... | cAdvisor/CRI |
| Node A | .../metrics/resource (nếu có) | ... | ... | ... | resource |
| KSM Service | .../metrics | ... | ... | ... | KSM objects |
| KSM telemetry (nếu có) | .../metrics | ... | ... | ... | KSM process |

**Không tự điền** những endpoint không tồn tại; ghi “không được cấu hình” hoặc “không đủ quyền quan sát”.

### Bước 2 — Query mỗi nguồn riêng

~~~bash
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=kubelet_runtime_operations_total'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=container_cpu_usage_seconds_total'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=kube_deployment_spec_replicas'
~~~

Với mỗi query, ghi labels, <code>job/instance</code>, sample values, endpoint source. Không chỉ đếm có/không: cùng <code>container_cpu_usage_seconds_total</code> có thể đến từ hai jobs.

### Bước 3 — Kết luận

**PASS lab A** khi chọn được ít nhất một metric đại diện cho từng nguồn đang có, giải thích được type/unit/labels và tách đúng “operation”, “resource usage”, “Kubernetes object state”.

## 41. Lab B — Đối chiếu object status với raw usage

**Mục tiêu:** phân biệt sự kiện “Pod không Ready” với “Pod sử dụng CPU cao”, không cần thay đổi cluster.

### Bước 1 — KSM object-state

~~~promql
kube_deployment_spec_replicas{namespace="payments",deployment="checkout"}
kube_deployment_status_replicas_available{namespace="payments",deployment="checkout"}
kube_pod_status_phase{namespace="payments",phase="Running"} == 1
kube_pod_container_status_ready{namespace="payments"} == 0
~~~

### Bước 2 — cAdvisor/CRI resource usage

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="payments",
    container!="",
    container!="POD"
  }[5m])
)

sum by (namespace, pod) (
  container_memory_working_set_bytes{
    namespace="payments",
    container!="",
    container!="POD"
  }
)
~~~

### Bước 3 — Phân tích đối chiếu

| Quan sát | Ý nghĩa khả dĩ |
|---|---|
| Pod Running, CPU thấp, container NotReady | App chưa khởi tạo hoặc readiness probe fail |
| Pod Pending, không có resource usage | Chưa được schedule/run; không kết luận scrape bị lỗi |
| Pod Running, CPU cao, Ready | Có tải, chưa chắc sự cố |
| Pod Running, CPU cao, NotReady | Cần probe/event/log và resource throttling để tìm nguyên nhân |
| Pod mất khỏi KSM nhưng usage còn sample cũ | Object deletion/staleness/lifecycle timing |

**PASS lab B** khi người học giải thích dữ liệu **độc lập nhưng bổ sung nhau**, không thay một nguồn bằng nguồn khác và không xem CPU thấp là bằng chứng Pod khỏe.

## 42. Lab C — Đối chiếu <code>kubectl top</code>, requests và usage

### Bước 1 — Kiểm ba lớp dữ liệu

~~~bash
# READ-ONLY: Metrics API thông qua kubectl, cần Metrics Server.
kubectl top pods -n payments

# READ-ONLY: Pod spec để kiểm declared requests/limits.
kubectl get pods -n payments -o json
~~~

Ở Prometheus:

~~~promql
# Usage cAdvisor/CRI - tính rate từ Counter:
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace="payments",
    container!="",
    container!="POD"
  }[5m])
)

# Request được khai báo (KSM):
kube_pod_container_resource_requests{
  namespace="payments",
  resource="cpu",
  unit="core"
}
~~~

### Bước 2 — Điền bảng thực nghiệm

| Pod | <code>kubectl top</code> CPU | Prometheus CPU rate [5m] | CPU request | Lý do chênh lệch |
|---|---|---|---|---|
| Pod A | ... mCPU | ... cores | ... cores | Window/endpoint/provider |
| Pod B | ... mCPU | ... cores | ... cores | ... |

Quy đổi đơn vị:

~~~text
250 mCPU = 250 millicores = 0,25 core
1 CPU core = 1000 mCPU
~~~

Hai nguồn số liệu usage có thể khác do **sampling window**, thời điểm query, provider, cgroup semantics, missing samples hoặc aggregation, không nhất thiết có lỗi. CPU request **không phải phép đo** tại cùng thời điểm nên không kỳ vọng nó bằng <code>kubectl top</code>.

**PASS lab C:** phân biệt được ba cột là Metrics API usage, Prometheus usage theo cửa sổ, Kubernetes declared request và không suy luận “Pod đang dùng đúng request” nếu số ngẫu nhiên bằng nhau.

## 43. Lab D — Phát hiện nguồn CPU bị nhân đôi

**Mục tiêu:** chứng minh một metric name có thể được thu từ hai endpoints. Không cần bật thêm scrape trên production: chỉ kiểm khi hệ thống **đã** có hai nguồn, hoặc dùng fixture sandbox.

~~~promql
# Liệt kê những scrape jobs đang xuất metric.
count by (job) (container_cpu_usage_seconds_total)

# Tách hiệu suất theo job.
sum by (job) (
  rate(container_cpu_usage_seconds_total{
    namespace="payments",
    container!="",
    container!="POD"
  }[5m])
)
~~~

Đối chiếu trong Targets API những jobs này có:

~~~text
.../metrics/cadvisor
.../metrics/resource
~~~

Nếu hai jobs có các series tương ứng, thử trong sandbox:

~~~promql
# Một nguồn đã chọn (job là giả định, thay theo runtime config).
sum(rate(container_cpu_usage_seconds_total{job="kubelet-cadvisor"}[5m]))

# Truy vấn dễ double count nếu có cả hai nguồn.
sum(rate(container_cpu_usage_seconds_total[5m]))
~~~

**Không dự đoán luôn chính xác hệ số 2**: sample differences, labels, resource coverage và runtime phiên bản có thể khác. Điều cần ghi nhận là có hai nguồn chồng lấp và một dashboard không lọc có thể cộng cả hai. Sau khi chọn authoritative source, cập nhật recording rules/Grafana trên staging rồi kiểm pre/post.

**PASS lab D:** xác định rõ jobs/metrics paths trùng nguồn, chọn policy authoritative và chứng minh query mới không đếm đôi.

## 44. Lab E — Kiểm tra provider CRI/cAdvisor theo Node

### Bước 1 — Chọn một Node đã được cho phép

~~~bash
kubectl get nodes -o wide

# READ-ONLY, nếu quyền node proxy được cấp.
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics"
kubectl get --raw "/api/v1/nodes/NODE_NAME/proxy/metrics/cadvisor"
~~~

### Bước 2 — Query provider và labels

~~~promql
# Version có support metric này mới trả kết quả.
kubelet_metrics_provider

# Đếm những container metrics có namespace label khác rỗng.
count by (instance) (
  container_cpu_usage_seconds_total{namespace!=""}
)

# Đếm tổng số container CPU series cho từng instance.
count by (instance) (
  container_cpu_usage_seconds_total
)
~~~

Nếu <code>kubelet_metrics_provider</code> không có, **không kết luận provider là cAdvisor**; kiểm version, flags và kubelet logs. Nếu provider là CRI, kiểm runtime version, label coverage và fallback semantics; đặc biệt khi CRI-O cũ không phát những nhãn dự kiến.

### Bước 3 — Tự đánh giá

Người học cần giải thích được tại sao URL <code>/metrics/cadvisor</code> vẫn giữ tên nhưng có thể thay provider của **pod/container statistics**, và vì sao một label filter có thể làm mất series mà không có scrape failure.

**PASS lab E:** có evidence provider/metric labels theo node, không đưa ra suy đoán từ URL hay tên job.

## 45. Lab F — Phân biệt lỗi KSM và kubelet bằng kịch bản

**Kịch bản:** Grafana mất <code>kube_deployment_status_replicas_available</code>, nhưng có <code>container_cpu_usage_seconds_total</code>; KSM target <code>up=1</code>.

### Cây quyết định

~~~mermaid
flowchart TD
    A["Deployment metric No data"] --> B{"KSM /metrics scrape UP?"}
    B -->|Không| C["Service/port/ServiceMonitor/network"]
    B -->|Có| D{"KSM list/watch error tăng?"}
    D -->|Có| E["RBAC/API availability/limits"]
    D -->|Không| F{"Resource/metric được bật?"}
    F -->|Không| G["--resources / --metric allowlist/opt-in"]
    F -->|Có| H["Metric relabel, KSM version, query labels"]
    C --> I["So lại raw endpoint"]
    E --> I
    G --> I
    H --> I
~~~

Thực hiện các GET chỉ đọc:

~~~bash
kubectl get deployments -n payments
kubectl get pods -n monitoring

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=kube_state_metrics_list_total'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=kube_deployment_spec_replicas'
~~~

Trong môi trường lab có quyền kiểm tiếp KSM container args/logs; nếu thiếu quyền, ghi blocker và phối hợp chủ cluster thay vì tự cấp <code>cluster-admin</code>.

**PASS lab F:** chẩn đoán riêng KSM list/watch, KSM metric filtering và Prometheus scrape path. Giải thích được tại sao cAdvisor metrics vẫn khỏe không chứng minh KSM informer khỏe.

## 46. Kiểm tra độ đầy đủ nguồn và staleness

Một metric có thể “mất” vì **nguồn dừng xuất**, target scrape fail, object bị xóa, relabel drop hoặc PromQL selector sai. Những tình huống khác nhau:

| Nguồn | Khi dữ liệu dừng cập nhật | Cần kiểm |
|---|---|---|
| kubelet <code>/metrics</code> | Process down, port TLS/RBAC lỗi hoặc metric lifecycle change | Target health + metric docs |
| cAdvisor/CRI | Kubelet scrape fail, provider/labels change, container restart/delete | <code>up</code>, provider, container identity |
| KSM | Object bị xóa khỏi API, informer lag/lỗi, metric disabled | KSM list/watch, KSM flags, object inventory |
| Metrics Server | Metrics API unavailable, kubelet collection lỗi | <code>kubectl top</code>, metrics-server logs |

Ví dụ:

~~~promql
# Age của sample đang hiện diện trong một vector:
time() - timestamp(kube_deployment_status_replicas_available)

# Scrape success cho một target job:
up{job="kube-state-metrics"}
~~~

**Bẫy:** hàm <code>timestamp()</code> chỉ trả timestamps cho những series **vẫn đang hiện diện**; nếu series đã stale/biến mất, query không trả một dòng với “tuổi vô hạn”. Do đó muốn phát hiện missing state phải có **expected object inventory hoặc alert absence** độc lập với chính series đang mất.

Trong trường hợp Pod bị xóa, KSM không còn expose object tương ứng, nhưng Prometheus có thể vẫn giữ lịch sử theo retention. Query instant và query_range trả phạm vi khác nhau; không suy rằng object bị xóa nghĩa là toàn bộ TSDB lịch sử của nó đã bị xóa.

## 47. Câu hỏi tự đánh giá có đáp án

**1. kubelet <code>/metrics</code> chủ yếu cho biết điều gì?**

**Đáp án:** hoạt động **nội bộ node-agent** như Pod workers, runtime operations, PLEG và các histogram/counters liên quan kubelet.

**2. <code>/metrics/cadvisor</code> chủ yếu chứa gì?**

**Đáp án:** container/node resource statistics như CPU time, working set, filesystem; provider có thể là cAdvisor hoặc CRI tùy mode/version.

**3. kube-state-metrics lấy data từ container runtime trực tiếp không?**

**Đáp án:** không. Nó list/watch **Kubernetes API objects** để tạo metrics từ spec/status/metadata.

**4. <code>kube_deployment_spec_replicas</code> phản ánh điều gì?**

**Đáp án:** số desired replicas của Deployment trong Kubernetes API, không phải CPU hoặc số request HTTP.

**5. <code>kube_deployment_status_replicas_available</code> bằng 2 trong khi spec=3 có nghĩa là gì?**

**Đáp án:** Kubernetes báo chỉ 2 replicas available theo trạng thái object; cần kiểm readiness/rollout và Pod/container status.

**6. Container dùng 0,8 CPU core thì metric nào thường phù hợp?**

**Đáp án:** <code>rate(container_cpu_usage_seconds_total[5m])</code> từ kubelet cAdvisor/CRI hoặc metric Pod/container CPU phù hợp ở resource endpoint.

**7. Vì sao <code>container_cpu_usage_seconds_total</code> cần <code>rate</code>?**

**Đáp án:** nó là Counter tích lũy **core-seconds**; <code>rate</code> chuyển thành số cores/giây thời gian thực.

**8. <code>rate(container_cpu_usage_seconds_total[5m]) = 1,7</code> có bất hợp lệ không?**

**Đáp án:** không. Container có thể dùng nhiều cores đồng thời; 1,7 cores là hợp lệ.

**9. <code>container_memory_working_set_bytes</code> là Counter hay Gauge?**

**Đáp án:** **Gauge bytes**, cho working set hiện hành; không dùng <code>rate()</code> để coi là memory usage.

**10. Working set bằng 300Mi có nghĩa Java heap bằng 300Mi không?**

**Đáp án:** không. Nó đo cgroup/container memory theo provider semantics, khác Java heap, RSS và hard limit.

**11. <code>kube_pod_container_resource_requests{resource="cpu"}</code> nói gì?**

**Đáp án:** CPU **được khai báo yêu cầu** trong Pod spec, không phải CPU usage đang đo.

**12. CPU request 250m bằng bao nhiêu cores?**

**Đáp án:** **0,25 core**.

**13. CPU usage 0,75 core và request 0,25 core: tỷ lệ usage/request?**

**Đáp án:** **3,0** (300% request), không tự chứng minh vượt CPU limit hoặc bị throttling.

**14. Effective Pod requests chính xác hơn có thể đến từ nguồn nào theo KSM docs mới?**

**Đáp án:** <code>kube_pod_resource_request</code> tại kube-scheduler <code>/metrics/resources</code> khi phiên bản hỗ trợ; nó tính đến Pod-level resources và scheduling semantics.

**15. <code>kube_pod_status_phase{phase="Pending"}</code> có các series giá trị 0 và 1. Đếm Pending bằng <code>count(...)</code> có đúng không?**

**Đáp án:** không nói chung; phải **lọc <code>== 1</code>**, rồi mới sum/count các series đang thực sự Pending.

**16. Pod phase Running đồng nghĩa mọi containers Ready?**

**Đáp án:** không. Phase và readiness là những fields/semantics khác nhau; dùng KSM readiness metrics.

**17. <code>kube_pod_container_status_restarts_total</code> thuộc nguồn nào?**

**Đáp án:** kube-state-metrics, từ Kubernetes object status; nó khác kubelet runtime operation errors.

**18. Container Restart Counter tăng có chắc do OOM không?**

**Đáp án:** không. Cần terminal reason, Pod events, logs, probes và memory history.

**19. KSM metric không có sau khi Pod bị xóa có nghĩa lịch sử Prometheus bị xóa ngay?**

**Đáp án:** không. Object không còn xuất ở KSM nhưng lịch sử có thể còn trong TSDB theo retention.

**20. KSM <code>up=1</code> có bảo đảm toàn bộ resources list/watch thành công?**

**Đáp án:** không. Kiểm <code>kube_state_metrics_list_total</code>, <code>watch_total</code>, logs và RBAC.

**21. Vì sao <code>kubectl top</code> không luôn giống Prometheus CPU rate 5m?**

**Đáp án:** Metrics API/Metrics Server là pipeline khác, có sampling window, cadence và source/provider/aggregation khác.

**22. Metrics Server 0.6.x trở đi thường lấy kubelet resource stats ở đâu?**

**Đáp án:** <code>/metrics/resource</code> thay vì <code>/stats/summary</code> làm nguồn chính, theo Kubernetes node metrics docs.

**23. <code>/stats/summary</code> trả gì?**

**Đáp án:** JSON kubelet summary, không phải Prometheus metrics exposition chuẩn cho một scrape job thông thường.

**24. Có thể scrape cả <code>/metrics/cadvisor</code> và <code>/metrics/resource</code> rồi sum <code>container_cpu_usage_seconds_total</code> không?**

**Đáp án:** không mặc định; metric có thể xuất ở cả hai endpoints nên cộng sẽ **double-count**.

**25. Có chắc URL <code>/metrics/cadvisor</code> luôn thu container stats bằng cAdvisor không?**

**Đáp án:** không; với <code>PodAndContainerStatsFromCRI</code>, runtime CRI có thể là provider cho pod/container stats trên cùng URL.

**26. Metric nào giúp thấy kubelet đang dùng CRI hay cAdvisor provider, khi phiên bản xuất nó?**

**Đáp án:** <code>kubelet_metrics_provider{provider="cri"}</code> hoặc <code>{provider="cadvisor"}</code>.

**27. Tại sao PromQL theo <code>namespace,pod</code> có thể mất metrics sau runtime upgrade dù scrape <code>up=1</code>?**

**Đáp án:** labelsets từ CRI provider có thể khác. Ví dụ phiên bản CRI-O cũ thiếu namespace/pod/container labels.

**28. Có nên join KSM và cAdvisor bằng <code>instance</code>?**

**Đáp án:** không; <code>instance</code> thường là scrape target của hai endpoints khác nhau. Dùng namespace/pod/container hoặc mapping nhãn phù hợp.

**29. <code>kube_node_status_allocatable</code> nói gì?**

**Đáp án:** resource allocatable theo Node object (KSM), không phải CPU/memory usage tức thời.

**30. <code>node_cpu_seconds_total</code> thường thuộc exporter nào?**

**Đáp án:** **node-exporter**, không phải KSM; phân biệt với <code>node_cpu_usage_seconds_total</code> của kubelet resource endpoint.

**31. Khi KSM chỉ xuất Pod state nhưng mất Deployment state, phải kiểm gì?**

**Đáp án:** KSM RBAC list/watch deployments, resources/allowlist flags, Kubernetes API và metric relabel; HTTP scrape UP chưa đủ.

**32. Các nhãn <code>label_team</code> trong <code>kube_pod_labels</code> có luôn được xuất mặc định không?**

**Đáp án:** không. Phụ thuộc <code>--metric-labels-allowlist</code> và chính sách KSM. Bật <code>pods=[*]</code> có thể tăng cardinality/cost.

**33. KSM object metrics thường ở port nào và self telemetry thường ở port nào?**

**Đáp án:** defaults phổ biến là object <code>8080/metrics</code> và telemetry <code>8081/metrics</code>; cần kiểm chart/version.

**34. Khi API Server Node proxy bị 403, nên mở unauthenticated kubelet port để lấy metric không?**

**Đáp án:** không. Phải sửa auth/RBAC theo least privilege và security policy cụm.

**35. <code>ServiceMonitor</code> với <code>port: http</code> có hoạt động nếu Service chỉ có named port <code>http-metrics</code>?**

**Đáp án:** không. <code>port</code> phải khớp **Service port name** của endpoint được chọn; kiểm rendered manifests.

**36. Một mục KSM có metric <code>kube_pod_status_phase</code> nhưng value 0 cho Pending, có phải Pod đang Pending không?**

**Đáp án:** không; series label phase Pending có giá trị 0 nghĩa Pod hiện **không** ở phase đó.

**37. Có thể coi KSM metric TYPE ổn định qua mọi release không?**

**Đáp án:** không. KSM docs có các mức STABLE/EXPERIMENTAL/DEPRECATED, phải xem tài liệu đúng version.

**38. Vì sao cần <code>rate</code> trước <code>sum</code> với container CPU Counter?**

**Đáp án:** <code>rate</code> xử lý reset/độ tăng theo từng container series; sum Counter snapshots trước có thể tạo sai số khi Pods/containers restart.

**39. Một Pod có CPU thấp, không Ready và CrashLoopBackOff; nguồn nào quan trọng đầu tiên?**

**Đáp án:** KSM status/last-termination/restarts, cùng Pod events/logs và kubelet runtime metrics; CPU thấp không chứng minh Pod khỏe.

**40. Ba trục cần có khi giám sát Kubernetes bằng Prometheus là gì?**

**Đáp án:** **kubelet operations**, **actual resource usage** (cAdvisor/CRI/resource), và **Kubernetes object desired/observed state** (KSM), cộng application metrics khi đánh giá SLO người dùng.

## 48. Checklist nghiệm thu hệ thống metrics Kubernetes

| Nhóm | Tiêu chí cần chứng minh |
|---|---|
| **Phạm vi** | Đã tách các câu hỏi node operations, actual usage và Kubernetes object state? |
| **Version** | Có Kubernetes, kubelet, runtime, KSM, metrics-server và chart versions? |
| **Kubelet metrics** | <code>/metrics</code> được scrape, có runtime/PLEG/pod-worker metrics cần dùng? |
| **Container stats** | <code>/metrics/cadvisor</code> có metrics CPU/memory đúng provider/labels? |
| **Resource endpoint** | Nếu dùng <code>/metrics/resource</code>, đã xác định overlap với /cadvisor? |
| **Provider** | Đã kiểm <code>kubelet_metrics_provider</code>/runtime version/CRI feature gate khi phù hợp? |
| **KSM** | Object metrics endpoint và telemetry endpoint được cấu hình/monitor đúng? |
| **RBAC kubelet** | Kubelet/API Server proxy endpoints có xác thực, CA và least privilege? |
| **RBAC KSM** | KSM list/watch các resource cần thiết, theo dõi errors/lag? |
| **ServiceMonitor** | Selectors, namespace, Service labels và named port đúng? |
| **Target health** | Prometheus Targets API, <code>up</code>, lastScrape/lastError được kiểm từng nguồn? |
| **Duplicate targets** | Không scrape trùng metric source bằng hai jobs hoặc ServiceMonitors ngoài ý muốn? |
| **CPU** | <code>rate(container_cpu_usage_seconds_total)</code> đưa ra CPU cores, không nhầm Counter raw? |
| **Memory** | <code>container_memory_working_set_bytes</code> được hiểu là Gauge working set, không phải request? |
| **Requests** | KSM container requests/limits khác actual usage, units core/byte được chuẩn hóa? |
| **Scheduler** | Khi cần effective Pod request, đã xét <code>kube_pod_resource_request</code>? |
| **Node state** | Capacity/allocatable KSM không bị gắn nhãn “node usage”? |
| **Pod status** | Phase/Ready/Waiting/Restart semantics và one-hot value ==1 được hiểu? |
| **Vector matching** | Joins theo namespace/pod/container/node có cardinality đúng, tránh <code>instance</code> sai? |
| **KSM duplication** | Không nhân đôi declared requests khi scrape hai KSM copies cùng object? |
| **Metrics Server** | <code>kubectl top</code> được giải thích là Metrics API pipeline riêng? |
| **Cardinality** | KSM labels/annotations allowlists, UID/Pod churn, histogram/parent cgroups được kiểm? |
| **Security** | Không mở Kubelet unauthenticated, không cấp cluster-admin vô cớ, không lộ nhãn nhạy cảm? |
| **Staleness** | Cảnh báo No data phân biệt với metric giá trị 0; object deletion được xử lý? |
| **Dashboards** | Panel ghi rõ unit, source và metric type, không dùng “CPU” chung chung? |
| **Alerts** | Deployment readiness, container usage và kubelet operation errors có rule scope khác nhau? |
| **Canary** | Đã test thêm/bớt endpoint, upgrade CRI provider và version KSM ở staging? |
| **Rollback** | Có owner, bản config trước, time window và tiêu chí dừng rollout? |

**PASS cuối** không phải tất cả Kubernetes Pods Running, mà là **mỗi nguồn metrics đúng loại, đúng nhãn, được scrape an toàn và PromQL không nhầm ý nghĩa hoặc đếm đôi**.

## 49. Tài liệu tham khảo chính thức

Khi triển khai, ưu tiên **tài liệu tương ứng với các phiên bản đang chạy**, đặc biệt vì metrics/KSM API ổn định theo từng mức:

- [Kubernetes — Observability](https://kubernetes.io/docs/concepts/cluster-administration/observability/): pipeline metrics, kubelet endpoints và add-ons.
- [Kubernetes — Metrics for System Components](https://kubernetes.io/docs/concepts/cluster-administration/system-metrics/): kubelet <code>/metrics</code>, <code>/metrics/cadvisor</code>, <code>/metrics/resource</code>, <code>/metrics/probes</code>, RBAC và lifecycle/stability.
- [Kubernetes — Metrics Reference](https://kubernetes.io/docs/reference/instrumentation/metrics/): tên/kiểu/stability của <code>kubelet_*</code>, <code>container_*</code>, <code>pod_*</code>, <code>node_*</code>, các đường endpoint liên quan.
- [Kubernetes — CRI Pod & Container Metrics](https://kubernetes.io/docs/reference/instrumentation/cri-pod-container-metrics/): <code>PodAndContainerStatsFromCRI</code>, <code>kubelet_metrics_provider</code>, fallback và nhãn CRI-O.
- [Kubernetes — Node metrics data](https://kubernetes.io/docs/reference/instrumentation/node-metrics/): Summary API, cAdvisor/CRI, <code>metrics-server</code> 0.6.x và <code>/metrics/resource</code>.
- [Kubernetes — Metrics for Object States](https://kubernetes.io/docs/concepts/cluster-administration/kube-state-metrics/): lý do tách KSM và các nhóm Kubernetes object state.
- [kube-state-metrics — README](https://github.com/kubernetes/kube-state-metrics/blob/main/README.md): list/watch API, KSM metrics/telemetry endpoints, Metrics Server khác KSM, sharding, security/permissions, tương thích release.
- [kube-state-metrics — Metric documentation](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/README.md): STABLE/EXPERIMENTAL/DEPRECATED và các metric families theo resource.
- [kube-state-metrics — Pod metrics](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/metrics/workload/pod-metrics.md): <code>kube_pod_status_phase</code>, restarts, ready, container requests/limits và khuyến nghị scheduler effective Pod requests.
- [kube-state-metrics — Deployment metrics](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/metrics/workload/deployment-metrics.md): desired, available, updated, observed generation metrics.
- [kube-state-metrics — CLI arguments](https://github.com/kubernetes/kube-state-metrics/blob/main/docs/developer/cli-arguments.md): resources/metric allowlists, opt-in, labels/annotations allowlists.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): Kubernetes discovery, target/metric relabeling, scrape paths, auth/TLS, rate windows.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>max_over_time</code>, histogram functions.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): <code>on</code>, <code>ignoring</code>, <code>group_left</code>, set operators <code>and</code> và aggregation.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): ServiceMonitor/PodMonitor selectors, ports, authentication và sample/relabel configuration.

**Tất cả hostname, namespace, metric values, sample outputs và URLs sandbox trong bài là dữ liệu minh họa.** Các lệnh lab dạng GET/query chỉ được phép thực hiện trên hệ thống mà bạn có quyền quan sát. Không có thao tác thay đổi Kubernetes RBAC, cấu hình KSM hoặc Prometheus runtime nào được thực thi trong quá trình viết bài.

## 50. Kết luận

Muốn hiểu đúng metrics Kubernetes, hãy nhìn vào **ai biết điều gì**. **Kubelet <code>/metrics</code>** đo hành vi của node-agent: runtime operations, pod workers, PLEG và thời gian xử lý. **cAdvisor/CRI qua kubelet <code>/metrics/cadvisor</code>** cho biết CPU time, memory working set, filesystem và các chỉ số container/node thực tế; **<code>/metrics/resource</code>** là một đường resource statistics khác với khả năng chồng lấp metrics. **kube-state-metrics** không đo CPU mà chuyển **Kubernetes API object spec/status** thành metrics như desired/available replicas, Pod phase, readiness, restarts và khai báo requests/limits.

Ba nguồn **bổ sung nhau, không thay thế nhau**. CPU usage không giải thích Deployment desired replicas; desired CPU request không phải CPU consumption; Pod Running không bảo đảm Ready; KSM <code>up=1</code> không chứng minh informer list/watch đầy đủ. <code>kubectl top</code> lại dùng Metrics API/Metrics Server, không phải KSM và không nhất thiết trùng cửa sổ Prometheus.

Trong PromQL, dùng <code>rate</code> cho Counter core-seconds, dùng Gauge cho memory working set, lọc one-hot state bằng <code>== 1</code>, và chỉ join những labelsets có ý nghĩa chung như <code>namespace,pod,container</code>. Tránh cộng trùng các container metrics xuất trên cả <code>/metrics/cadvisor</code> và <code>/metrics/resource</code>; bảo vệ endpoint kubelet bằng TLS/RBAC; kiểm KSM allowlists/telemetry; và xác minh provider **cAdvisor hay CRI** khi Kubernetes/runtime thay đổi.

Khi vận hành, mỗi dashboard/alert nên nêu rõ **nguồn dữ liệu, metric type, đơn vị, nhãn và phạm vi trạng thái**. Kiểm endpoint bằng GET, xác minh target health, metric labels và object inventory trước khi kết luận. Một hệ thống observability Kubernetes đáng tin là hệ thống phân biệt được **Kubernetes muốn gì, đang báo trạng thái gì và workload thực sự tiêu thụ gì**, rồi ghép các tín hiệu đó để tìm đúng nguyên nhân.
