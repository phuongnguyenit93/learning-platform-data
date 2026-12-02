# OOMKilled, CPU throttling và chẩn đoán giới hạn tài nguyên

> **Chương:** Chẩn đoán workload
>
> **Bối cảnh:** Workload Kubernetes được duy trì theo trạng thái mong muốn, nhưng Pod có thể liên tục khởi động lại, xử lý chậm hoặc không đạt số replica sẵn sàng do cấu hình tài nguyên. Bài học nối thông tin từ Pod, Deployment, Service, scheduling, autoscaling và quan sát hệ thống để xác định nguyên nhân, giảm tác động tới dịch vụ và thay đổi an toàn.

## 1. Mục tiêu và bức tranh triệu chứng

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa **OOMKilled**, **CPU throttling**, **Pod Evicted** và **CrashLoopBackOff**.
2. Phân biệt vai trò của **CPU/memory requests** trong scheduling với **CPU/memory limits** lúc chạy.
3. Kết hợp trạng thái Pod, sự kiện Kubernetes, log trước lần restart, số liệu cgroup và metrics để chẩn đoán sự cố.
4. Chọn cách xử lý có căn cứ: sửa ứng dụng, thay đổi request/limit, điều chỉnh autoscaling, cải thiện probe hoặc khắc phục thiếu tài nguyên node.
5. Xác nhận workload phục hồi và lưu thay đổi theo quy trình triển khai an toàn.

Ví dụ xuyên suốt là Deployment **checkout-api** ở namespace **shop**. Hệ thống có thể có ba biểu hiện:

- Một Pod tái khởi động với **last terminated reason = OOMKilled**; số replica Ready giảm và có lúc Service trả 503.
- Không thấy container chết, nhưng thời gian đáp ứng p99 tăng sau khi đặt **CPU limit thấp**; bộ đếm **CFS throttling** tăng.
- Pod mới ở trạng thái **Pending** sau rollout hoặc HPA scale-up, dù container hiện tại chưa quá tải: scheduler không tìm được node đủ tài nguyên theo **requests** hoặc ràng buộc scheduling.

Ba hiện tượng có thể cùng tồn tại nhưng cần xử lý khác nhau. Đừng chỉ nhìn số Pod Running hoặc chỉ tăng limits để kết luận đã khắc phục.

### Bảng nhận diện nhanh

| Hiện tượng | Biểu hiện thường gặp | Cơ chế / tín hiệu cần kiểm tra |
| --- | --- | --- |
| **OOMKilled** | Container bị kết thúc, thường hiển thị exit code **137** và reason **OOMKilled** trong lần kết thúc gần nhất | Kernel OOM kill vì áp lực bộ nhớ/cgroup; đối chiếu memory limit, node pressure, event, memory usage |
| **CPU throttling** | Container vẫn Running nhưng xử lý chậm, latency tăng, queue dài, đôi khi probe timeout | Cgroup CPU quota giới hạn thời gian CPU có thể sử dụng trong chu kỳ; xem CPU usage, throttled periods, p95/p99 |
| **Evicted** | Pod ở trạng thái Failed với reason **Evicted**, có thông báo thiếu tài nguyên node | Kubelet chủ động thu hồi Pod do node pressure, có thể liên quan memory/disk/PID |
| **CrashLoopBackOff** | Kubernetes kéo dài khoảng nghỉ giữa các lần restart | **Trạng thái chờ thử khởi động lại**, không phải nguyên nhân gốc; xem last termination reason và log |
| **Pending / FailedScheduling** | Pod chưa được gán node, hoặc không thể khởi tạo đủ tài nguyên | Scheduler xét CPU/memory requests, taint/toleration, affinity, topology, quota, PVC |
| **Liveness probe failed** | Pod bị restart theo chính sách probe, có thể exit code 137 khi bị SIGKILL sau grace period | Xem events và probe timeout; **137 không tự chứng minh OOMKilled** |

**Điểm quan trọng:** exit code 137 nghĩa là quá trình bị kết thúc bởi **SIGKILL** (128 + 9). OOM kill là một nguyên nhân có thể tạo mã này; tiến trình cũng có thể bị SIGKILL do các tình huống khác. Cần đọc **reason** và bằng chứng từ kernel/kubelet khi có.

## 2. Requests, limits và điều gì thực sự được đảm bảo?

Kubernetes cho phép khai báo **resources.requests** và **resources.limits** trong từng container. Chúng phục vụ hai giai đoạn khác nhau.

| Thuộc tính | CPU | Memory |
| --- | --- | --- |
| **Request** | Scheduler dùng để tính khả năng bố trí Pod lên node; ảnh hưởng mức chia CPU khi tranh chấp | Scheduler dùng để xét đủ khả năng đặt Pod; góp phần vào QoS/eviction |
| **Limit** | Runtime dùng quota CFS/cgroup để khống chế mức CPU; vượt nhu cầu sẽ bị **throttling** | Cgroup đặt ngưỡng bộ nhớ được tính cho container; vượt ngưỡng không thể thu hồi đủ có thể dẫn tới **OOM kill** |
| **Dấu hiệu khi thiếu** | Latency, queue, CPU throttling hoặc contention | Restart/OOMKilled hoặc node memory pressure và eviction |
| **Có tự khởi động lại khi vượt?** | Không, CPU limit tự nó không kill container | Có thể, nếu kernel OOM killer chọn tiến trình trong cgroup |

Ví dụ phần resources của container:

~~~yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
~~~

- **250m CPU** là 0,25 CPU logic làm request scheduling; **500m** là mức CPU quota tương đương 0,5 CPU để thực thi.
- **256Mi memory request** dùng trong tính toán scheduling. Khi container thực thi, memory thực dùng có thể vượt request; việc vượt request **không tự gây OOMKilled**.
- **512Mi memory limit** là giới hạn liên quan tới lượng bộ nhớ được cgroup tính phí cho container, không phải chỉ giới hạn heap hoặc RSS của một tiến trình duy nhất.
- Nếu có sidecar, init container hoặc nhiều Pod trên node, cần đánh giá ngân sách tài nguyên của **toàn workload/node**, chứ không nhìn một container độc lập.

**Scheduler dựa vào requests**, nên Pod có thể Pending dù node còn memory nhàn rỗi ở thời điểm nhìn qua dashboard: tổng requests của các Pod đã được bố trí và các ràng buộc scheduling có thể không cho phép đặt thêm. Ngược lại, scheduler có thể đặt nhiều Pod có tổng **limits** cao hơn tài nguyên node; khi chúng đồng thời dùng nhiều memory, node có thể chịu memory pressure.

### QoS class ảnh hưởng gì?

- **Guaranteed:** trong tất cả container, CPU và memory đều có cả request và limit và hai giá trị tương ứng bằng nhau.
- **Burstable:** có cấu hình request/limit CPU hoặc memory nhưng không đáp ứng điều kiện Guaranteed.
- **BestEffort:** không có request/limit CPU và memory.

QoS ảnh hưởng ưu tiên khi node thiếu tài nguyên và cơ chế điều chỉnh OOM score, nhưng **Guaranteed không miễn trừ OOM tại memory limit của chính container**. Kubelet eviction có thêm các yếu tố như Pod priority, mức sử dụng vượt request và tình trạng tài nguyên; không nên quy tất cả quyết định eviction về QoS.

### Liên hệ với HPA và autoscaling

Nếu HPA tính CPU utilization theo phần trăm request, công thức ở mức container/Pod về ý nghĩa là:

~~~text
CPU utilization (%) ≈ CPU usage / CPU request × 100
~~~

Ví dụ ứng dụng dùng trung bình **200m**, request **250m** thì utilization gần **80%**. Một request khai báo quá thấp có thể làm chỉ số utilization tăng và kích hoạt HPA không đúng với kế hoạch capacity; request quá cao lại hạn chế khả năng scheduling. CPU limit quá thấp có thể làm request không được phục vụ đủ nhanh **ngay cả khi HPA đang scale**. HPA không tự chữa memory leak, cấu hình heap sai hoặc lỗi dependency.

## 3. OOMKilled: cơ chế, tín hiệu và cách phân biệt

**OOM (Out Of Memory)** xảy ra khi quá trình cấp phát memory không thể đáp ứng theo chính sách kernel/cgroup. Trên Linux, giới hạn memory container thường được áp dụng bằng memory cgroup. Khi cgroup chạm giới hạn và kernel không thể thu hồi bộ nhớ đủ để đáp ứng, tiến trình có thể bị OOM killer kết thúc. Kubernetes ghi nhận lần kết thúc đó ở **containerStatuses.lastState.terminated**, thường với reason **OOMKilled**.

~~~mermaid
flowchart TD
    A["Workload phân bổ bộ nhớ"] --> B{"Bộ nhớ cgroup tiến gần / vượt limit?"}
    B -->|Có| C["Kernel cố thu hồi bộ nhớ"]
    C --> D{"Thu hồi đủ?"}
    D -->|Không| E["OOM kill tiến trình"]
    E --> F["Container kết thúc / kubelet ghi nhận reason"]
    F --> G["Restart theo restartPolicy và Pod controller"]
    B -->|Không| H{"Node có memory pressure?"}
    H -->|Có| I["Kubelet có thể Evict Pod; node-level OOM cũng có thể xảy ra"]
    H -->|Không| J["Tiếp tục theo dõi xu hướng và ứng dụng"]
~~~

Có hai nhánh cần tách khi điều tra:

1. **Container/cgroup OOM:** bộ nhớ được tính cho container tiến gần limit, phát sinh OOM tại giới hạn đó. Có thể do tải tăng, memory leak, cache, cấu hình JVM heap/ngoài heap hoặc số kết nối/worker tăng.
2. **Node memory pressure / node-level OOM:** node thiếu memory tổng thể. Kubelet có thể **Evict Pod** theo ngưỡng eviction; nếu tình hình nghiêm trọng, kernel có thể kill tiến trình. Cần kiểm tra tình trạng node và sự kiện, không mặc định nguyên nhân luôn là limit container.

**Phân biệt OOMKilled với Evicted:** OOMKilled thường là nguyên nhân chấm dứt **container** trong Pod, sau đó có thể restart. Evicted là một trạng thái thất bại của **Pod** do kubelet thu hồi tài nguyên. Một Pod Evicted thường được controller thay bằng Pod mới; nó không phải đơn thuần là container restart tại chỗ.

### Những con số memory dễ bị hiểu nhầm

- **Working set** (ví dụ metric container_memory_working_set_bytes) hữu ích để theo dõi xu hướng sử dụng memory khó thu hồi, nhưng **không phải một bản sao chính xác của bộ đếm quyết định OOM**. Working set và lượng memory được cgroup tính phí có thể khác nhau.
- **RSS** phản ánh bộ nhớ resident của tiến trình nhưng có thể không đủ để giải thích toàn bộ memory được tính vào cgroup.
- **Page cache, shared memory, mmap, thread stack, native allocations** có thể ảnh hưởng tới memory được tính, tùy cgroup và cơ chế kernel.
- Với JVM, **heap không phải toàn bộ memory container**: còn metaspace, direct buffers, thread stacks, JIT/code cache, GC/native overhead. Đặt heap tối đa sát 100% memory limit là rủi ro.

Ví dụ: container có limit **512Mi**, JVM heap tối đa **450Mi**. Khi traffic tăng, direct buffers, threads và native allocations làm tổng memory tính vào cgroup vượt ngưỡng. Container có thể OOMKilled dù dashboard heap Java còn chưa đạt 450Mi. Cách xử lý là phân tích **heap và non-heap/native** cùng nhau trước khi chọn cấu hình mới.

### Chẩn đoán OOM theo bằng chứng

Dùng các lệnh chỉ đọc sau; thay **POD_NAME** bằng tên Pod thực tế:

~~~bash
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop describe pod POD_NAME
kubectl -n shop logs POD_NAME -c checkout-api --previous --tail=200 --timestamps
kubectl -n shop top pod --containers
kubectl -n shop top node
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

**Đọc kết quả theo thứ tự:**

1. Trong **describe pod**, xem **Last State → Terminated → Reason: OOMKilled**, exit code và số lần restart của đúng container. Nếu Pod có sidecar, cần phân biệt container nào chết.
2. Xem **resources.requests/limits** của container đó; so sánh time series memory trước restart, không chỉ snapshot sau restart.
3. Đọc **logs --previous** để tìm lỗi ứng dụng, GC, stack trace và mốc thời gian. Log phiên bản trước chỉ có khi kubelet/runtime còn giữ dữ liệu và có một lần container trước đó; không đảm bảo luôn truy xuất được.
4. Kiểm tra **Node Conditions** (MemoryPressure), kubelet events, eviction và tình trạng nhiều Pod trên cùng node.
5. Đối chiếu thời điểm OOM với rollout, tăng lưu lượng, tăng concurrency, thay đổi heap, cache hoặc dependency. Một lần OOM không đủ kết luận là memory leak.

Nếu cần kiểm tra sâu trên node/container Linux sử dụng **cgroup v2**, trong môi trường được cấp quyền có thể đọc các file sau tại cgroup tương ứng:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

**memory.current** là memory hiện được tính cho cgroup, **memory.max** là giới hạn hoặc chữ **max** nếu không đặt giới hạn tại cgroup đó. **memory.events** có bộ đếm về các sự kiện như oom và oom_kill. Các đường dẫn này phụ thuộc cgroup namespace, runtime, phiên bản kernel và cgroup v1/v2; nếu không có file thì không suy luận rằng không xảy ra OOM. Trong sản xuất, việc vào node hoặc exec container cần quyền phù hợp và nên ưu tiên hệ thống metrics/log tập trung.

## 4. CPU throttling: tại sao container không chết mà vẫn chậm?

Trên Linux, CPU limit của Kubernetes thường được thực thi qua **CFS bandwidth control** của cgroup. Trong một chu kỳ quota, nếu workload đã dùng hết phần CPU cho phép, các tác vụ của cgroup phải chờ đến khi quota được cấp lại. Kết quả là container có thể **Running**, không tăng restart, nhưng thời gian đáp ứng request tăng.

Ví dụ giới hạn **cpu: 250m**: về nguyên tắc quota tương đương **25ms CPU time trong mỗi chu kỳ 100ms** nếu chu kỳ được cấu hình 100ms. Đây là minh họa cách quota hoạt động; cgroup thực tế có thể có chu kỳ khác, nhiều thread chạy đồng thời và thời điểm cạn quota sớm hơn. Bộ đếm **throttled periods** không đo trực tiếp phần trăm latency hoặc lượng CPU bị mất.

### CPU utilization khác CPU throttling

| Tín hiệu | Đo điều gì | Cách diễn giải |
| --- | --- | --- |
| **container_cpu_usage_seconds_total** | Tổng CPU time đã được sử dụng, dạng counter | Lấy rate để có mức CPU sử dụng theo core; 0,5 tương đương nửa CPU trong cửa sổ đo |
| **container_cpu_cfs_periods_total** | Số chu kỳ CFS quota được quan sát | Mẫu số cho tỷ lệ chu kỳ có throttling |
| **container_cpu_cfs_throttled_periods_total** | Số chu kỳ có ít nhất một lần bị throttle | Tỷ lệ lớn báo hiệu quota ảnh hưởng tới khả năng chạy, nhưng **không** phải % CPU bị mất |
| **container_cpu_cfs_throttled_seconds_total** | Thời gian throttling được ghi nhận theo cơ chế kế toán CPU | Giúp đối chiếu mức độ nghẽn; không đồng nhất máy móc với độ trễ request |
| **p95/p99 latency, queue depth, saturation** | Ảnh hưởng quan sát được tại dịch vụ | Xác nhận throttling có đang gây hại cho người dùng hay chỉ là burst ngắn |

CPU usage trung bình thấp **không loại trừ throttling**: workload có thể bùng nổ nhiều luồng trong thời gian ngắn, hết quota sớm rồi đợi phần còn lại của chu kỳ. Ngược lại, số chu kỳ throttle tăng chưa chắc đã là nguyên nhân chính của p99 tăng nếu dịch vụ đồng thời chờ database hoặc I/O.

### Khi nào nghi ngờ CPU throttling?

- p95/p99 latency tăng nhưng không thấy OOMKilled.
- CPU usage tiến sát limit; throttled periods tăng cùng thời điểm tăng load.
- Service có nhiều request đồng thời, nhiều worker/thread hoặc xử lý CPU-intensive.
- Probe timeout khi CPU limit quá chặt; kubelet có thể restart vì liveness failure, gây hiểu nhầm thành lỗi memory.
- Sau thay đổi limit, request hoặc version, throughput không tăng tương ứng dù HPA vẫn scale.

Nếu cgroup v2 được expose, có thể đối chiếu:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
~~~

**cpu.max** thường có dạng **quota period**, ví dụ **25000 100000** tương đương 0,25 CPU, hoặc **max 100000** khi không đặt quota ở cgroup đó. **cpu.stat** có thể chứa **nr_periods**, **nr_throttled**, **throttled_usec**. Các file/field thực tế thay đổi theo kernel, runtime và phiên bản cgroup. Với cgroup v1, vị trí và tên file khác.

## 5. Quy trình chẩn đoán theo mức ảnh hưởng dịch vụ

Trước khi thay đổi resources, hãy nối thông tin Kubernetes với trải nghiệm người dùng. Ví dụ, nếu checkout-api có OOMKilled nhưng Deployment vẫn đủ replica Ready, phải xác nhận tỷ lệ lỗi và độ trễ của Service có thực sự xấu đi không. Nếu nhiều Pod đều chậm do CPU throttling, ảnh hưởng có thể lớn hơn một lần restart riêng lẻ.

~~~mermaid
flowchart TD
    A["Người dùng lỗi / chậm, hoặc alert workload"] --> B["Đo SLI: 5xx, latency, request rate, số replica Ready"]
    B --> C{"Container restart hay Pod bị loại?"}
    C -->|Có| D["Đọc Last State, events, previous logs"]
    D --> E{"OOMKilled / Evicted / probe failure?"}
    E -->|OOMKilled| F["Memory cgroup, limit, heap/native, load, node pressure"]
    E -->|Evicted| G["Node MemoryPressure, requests, priority, eviction events"]
    E -->|Probe / khác| H["Timeout, exit reason, dependency, liveness config"]
    C -->|Không| I{"CPU throttling và latency cùng tăng?"}
    I -->|Có| J["CPU quota, usage, concurrency, latency, dependency"]
    I -->|Không| K["Networking, DNS, Service endpoints, storage, scheduling"]
    F --> L["Khắc phục nguyên nhân với phương án an toàn"]
    G --> L
    H --> L
    J --> L
    K --> L
    L --> M["Xác minh SLI, Pod Ready và rollout ổn định"]
~~~

### Lệnh kiểm tra từ workload tới node

~~~bash
# Phạm vi dịch vụ và trạng thái thực tế
kubectl -n shop get deployment checkout-api
kubectl -n shop rollout status deployment/checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop get hpa
kubectl -n shop get service checkout-api

# Điều tra một Pod, thay POD_NAME bằng tên thực
kubectl -n shop describe pod POD_NAME
kubectl -n shop logs POD_NAME -c checkout-api --previous --tail=200
kubectl -n shop get events --sort-by=.lastTimestamp

# Metrics snapshot; cần metrics-server hoặc nguồn metrics tương đương
kubectl -n shop top pod --containers
kubectl top node

# Khi Pod Pending hoặc Service không có backend khỏe
kubectl -n shop describe deployment checkout-api
kubectl -n shop get endpointslice -l kubernetes.io/service-name=checkout-api
~~~

Các lệnh trên là **đọc dữ liệu**. **kubectl top** cung cấp snapshot, không thay thế time series đúng thời điểm trước OOM hoặc lúc CPU throttling. Nếu không có metric hoặc event, ghi nhận lỗ hổng quan sát; không mặc định container khỏe. Pod chưa Ready có thể bị loại khỏi endpoint phục vụ lưu lượng; phải kiểm tra Service và EndpointSlice nếu sự cố xuất hiện ở lớp truy cập.

### Bảng điều tra thực tế

| Bằng chứng | Giả thuyết cần kiểm tra | Kiểm tra thêm trước khi xử lý |
| --- | --- | --- |
| Last State = OOMKilled, memory cao sát limit | Memory footprint vượt limit hoặc tăng bất thường | Working set/time series, heap vs non-heap, memory.events, thay đổi concurrency |
| Evicted, node MemoryPressure | Tổng nhu cầu bộ nhớ trên node vượt khả năng đáp ứng | Node events/conditions, Pod trên node, requests, priority và eviction policy |
| CPU throttled periods tăng, p99 tăng, container không restart | CPU quota không đủ cho burst | CPU usage theo core, CPU limit, latency theo route, queue và tải từ dependency |
| CPU usage cao nhưng hầu như không throttle | Ứng dụng thật sự dùng nhiều CPU hoặc tranh chấp node | Node utilization, CPU request, profiling, HPA và scheduling |
| Pod Pending với FailedScheduling | Request quá lớn hoặc node/ràng buộc không thỏa | Scheduler events, taints, affinity, quota, PVC, allocatable và requests |
| CrashLoopBackOff, last reason = Error | Lỗi khởi động, config, dependency hoặc liveness | Previous logs, entrypoint, probes, ConfigMap/Secret (theo quyền) |
| 5xx từ Gateway, Pod không ghi nhận request | Backend không sẵn sàng hoặc lỗi networking | Service selector, EndpointSlice, readiness, DNS, Ingress/Gateway |
| Restart sau liveness failure trong lúc CPU cao | Probe quá chặt hoặc container không xử lý kịp | Probe timeout/threshold, startup time, CPU throttling, app threads |

## 6. PromQL để xác minh nguyên nhân

Giả định có **Prometheus**, **kube-state-metrics** và **kubelet/cAdvisor metrics**. Các metric/tên nhãn thay đổi theo phiên bản Kubernetes, exporter và cách scrape; kiểm tra series thật trước khi copy query. Ví dụ dùng namespace **shop**, container **checkout-api**, đồng thời giữ nhãn **namespace, pod, container** để phân biệt nhiều replica.

### 6.1. Container restart trong 15 phút

~~~promql
sum by (namespace, pod, container) (
  increase(kube_pod_container_status_restarts_total{
    namespace="shop",container="checkout-api"
  }[15m])
)
~~~

Chỉ số này cho biết số lần restart gần đây, **không tự nói nguyên nhân**. Cần đọc last termination reason và events. Có thể lọc Pod vừa restart và có last reason OOMKilled:

~~~promql
(
  increase(kube_pod_container_status_restarts_total{
    namespace="shop",container="checkout-api"
  }[15m]) > 0
)
and on (namespace,pod,container)
(
  kube_pod_container_status_last_terminated_reason{
    namespace="shop",container="checkout-api",reason="OOMKilled"
  } == 1
)
~~~

Đây là truy vấn **gợi ý điều tra**, không phải bộ đếm OOM chính xác theo thời gian: **last terminated reason** chỉ phản ánh lần kết thúc gần nhất được ghi nhận và có thể thay đổi sau một lần restart khác. Muốn thống kê sự kiện OOM tin cậy, bổ sung Kubernetes events được lưu dài hạn, log kubelet hoặc metric sự kiện OOM từ runtime/cAdvisor nếu có.

### 6.2. Working set so với memory limit

~~~promql
max by (namespace, pod, container) (
  container_memory_working_set_bytes{
    namespace="shop",container="checkout-api",image!=""
  }
)
/
on (namespace, pod, container)
max by (namespace, pod, container) (
  kube_pod_container_resource_limits{
    namespace="shop",container="checkout-api",
    resource="memory",unit="byte"
  }
)
~~~

Kết quả khoảng **0,9** nghĩa là working set đang xấp xỉ **90% memory limit**. Đây là **tín hiệu nguy cơ**, không phải xác suất OOM hoặc điều kiện chính xác để kernel kill. Nếu memory limit không tồn tại, mẫu số có thể vắng; nên hiển thị **No data / No limit** riêng. Một số môi trường không expose **kube_pod_container_resource_limits**, khi đó phải dùng metric hoặc inventory cấu hình tương đương.

### 6.3. CPU usage theo số core

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace="shop",container="checkout-api",image!=""
  }[5m])
)
~~~

Giá trị **0,4** là khoảng **0,4 core CPU** được sử dụng trung bình trong cửa sổ 5 phút, không phải 40% của CPU limit trừ khi limit đúng 1 core.

### 6.4. Tỷ lệ chu kỳ CFS có throttling

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="shop",container="checkout-api",image!=""
  }[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{
    namespace="shop",container="checkout-api",image!=""
  }[5m])
)
~~~

Ví dụ giá trị **0,3** nghĩa là khoảng **30% các kỳ CFS quan sát được có xảy ra throttling**; không có nghĩa container bị giảm 30% hiệu năng hay mất 30% CPU time. Phải so sánh đồng thời với p95/p99 latency, throughput, queue depth và các thay đổi CPU limit. Nếu metric CFS không được expose bởi runtime hoặc không áp dụng CPU quota tại cgroup đó, cần kiểm tra cơ chế thu thập trước khi kết luận.

### 6.5. Tỷ lệ replica khả dụng

~~~promql
kube_deployment_status_replicas_available{
  namespace="shop",deployment="checkout-api"
}
/
kube_deployment_spec_replicas{
  namespace="shop",deployment="checkout-api"
}
~~~

Khi mong muốn bằng **0 replica**, phép chia cần xử lý riêng. Replica available giảm trong lúc OOM/crash liên tục là tín hiệu tác động tới tính sẵn sàng, nhưng phải đối chiếu **HTTP error rate, latency và Service endpoints** mới đo được ảnh hưởng tới người dùng.

### Cảnh báo theo tác động, không theo một metric đơn lẻ

Cân nhắc cấu hình dashboard và thông báo như sau:

| Mục đích | Tín hiệu ưu tiên | Cách cảnh báo |
| --- | --- | --- |
| Phát hiện dịch vụ suy giảm | 5xx/latency/synthetic probe theo SLI/SLO, replica available | **Page** nếu ảnh hưởng người dùng và vượt ngưỡng tác động |
| Phát hiện memory failure lặp lại | OOMKilled + restart tăng + replica chưa hồi phục | **Page/ticket** tùy mức tác động; kèm pod/container, limit, runbook |
| Tìm nguy cơ CPU bottleneck | Throttled periods + latency tăng + CPU usage/limit | **Ticket hoặc page có điều kiện**, tránh page chỉ vì throttle cao |
| Phát hiện node pressure | Node MemoryPressure, eviction, Pending | Phân loại theo phạm vi ảnh hưởng; thông báo đúng đội platform/workload |
| Mất quan sát | Scrape thất bại, thiếu series và probe không có dữ liệu | Cảnh báo mất telemetry riêng; không diễn giải No data là khỏe |

Không alert đơn giản chỉ vì working set vượt 80% hoặc CPU throttling xuất hiện. Các ngưỡng này rất phụ thuộc ứng dụng, nhịp tải và đặc tính bộ nhớ/CPU. Dashboard phải hiển thị thời điểm rollout, phiên bản image và HPA để liên hệ nguyên nhân với thay đổi.

## 7. Từ kết quả chẩn đoán đến cấu hình tài nguyên phù hợp

Khi cần sửa request/limit, đánh giá đồng thời **tính ổn định, chi phí, scheduling, autoscaling, độ trễ** và khả năng chịu lỗi. Việc tăng tài nguyên bừa bãi có thể chuyển sự cố từ container sang node hoặc làm Pod mới không schedule được.

### Đối với memory

1. **Làm rõ nguyên nhân:** memory tăng theo số request đang xử lý hay tăng liên tục dù tải không đổi? Đo memory qua thời gian, heap, GC, native, cache, thread và connection pool.
2. **Ước lượng nhu cầu đỉnh hợp lệ:** dựa trên tải mục tiêu, concurrency, spike theo giờ và thời gian giữ cache. Dự phòng cho runtime overhead, tránh đặt limit đúng bằng giá trị heap/app cache.
3. **Chọn request có ý nghĩa scheduling:** phản ánh memory tối thiểu hoặc mức cần thiết dưới tải bình thường với mục tiêu reliability. Request quá thấp tạo overcommit khó kiểm soát; request quá cao làm Pending.
4. **Chọn limit hợp lý hoặc cơ chế cô lập tương đương:** bảo vệ node khỏi mức sử dụng bất thường trong khi không cắt mất workload hợp lệ. Sự lựa chọn phụ thuộc quy định platform, ResourceQuota/LimitRange và QoS.
5. **Xử lý root cause:** leak phải được sửa bằng code và profiling. Tăng limit chỉ có thể giảm triệu chứng tạm thời nếu consumption tiếp tục không giới hạn.

Với ứng dụng Java, nên kiểm tra JVM nhận biết giới hạn container, tham số **-Xmx**, **-XX:MaxRAMPercentage**, memory native/direct, thread stacks và heap dump policy. Không tùy tiện bật heap dump đầy đủ trên node thiếu disk hoặc đưa dữ liệu nhạy cảm ra ngoài. Nếu dùng sidecar/agent, cần tính overhead của chính container đó.

### Đối với CPU

1. Đo CPU utilization, throttling, p99 và throughput **cùng cửa sổ thời gian**.
2. Xác định CPU bottleneck thực sự hay ứng dụng chờ database/network/storage. Profiling hữu ích nếu CPU cao liên tục.
3. Đặt **request** đủ cho lịch tải và scheduling. Nếu HPA dựa trên CPU utilization, sau khi đổi request phải rà lại HPA target và hành vi scale.
4. Đặt **limit** sao cho không bóp các burst quan trọng; một số nền tảng chọn **không áp CPU limit** với workload nhạy latency và kiểm soát qua requests, quota và node capacity. Lựa chọn này phải tuân theo chính sách chia sẻ tài nguyên của cluster.
5. Giảm concurrency hoặc làm việc CPU-efficient nếu ứng dụng gây bão hòa thật sự. Tăng replica có thể hiệu quả với tải song song, nhưng sẽ không sửa được dependency nghẽn hoặc một request đơn lẻ quá tốn CPU.

### Một ví dụ Deployment được điều chỉnh theo tải

Giả sử sau khi đo và kiểm thử, checkout-api cần tối thiểu **500m CPU, 512Mi memory** để vận hành ổn định, và cần giới hạn memory đủ cho peak hợp lệ. Một cấu hình minh họa:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: registry.example.org/checkout-api:v2
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              memory: "768Mi"
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
~~~

Ví dụ **không khai báo CPU limit** để minh họa một lựa chọn khi latency nhạy với CFS quota, nhưng điều đó **không mặc nhiên phù hợp mọi cluster**. **registry.example.org** và endpoint **/ready** là placeholder; phải dùng image, probes và chính sách tài nguyên thật. Nếu namespace có LimitRange, Kubernetes có thể áp dụng default limit hoặc từ chối cấu hình không phù hợp. RollingUpdate với **maxSurge: 1** cần có capacity cho Pod bổ sung; nếu node không đủ requests, rollout có thể bị kẹt Pending.

Trong triển khai thực tế, dùng manifest/Helm/GitOps theo quy trình kiểm soát thay đổi, review tác động HPA và ResourceQuota, theo dõi rollout và sẵn sàng rollback nếu SLI xấu đi.

## 8. Lab tái hiện OOMKilled và CPU throttling trong staging

**Mục tiêu:** nhận diện bằng trạng thái Pod, log, events, cgroup/metrics rồi liên hệ tới cấu hình resources. Dùng **cluster thực hành** hoặc namespace staging được cấp quyền, không tạo tải thử trên production. Bảo đảm node còn tài nguyên, có giới hạn phù hợp và metrics quan sát được.

### Lab A — Container bị OOMKilled

Tạo namespace **k8s-resource-lab** và manifest Pod minh họa sau. Chương trình Python cố tình cấp phát thêm các khối 8Mi và chạm từng trang bộ nhớ để việc cấp phát được tính vào cgroup.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-demo
  namespace: k8s-resource-lab
spec:
  restartPolicy: Always
  containers:
    - name: memory-hog
      image: python:3.12-alpine
      command: ["python", "-c"]
      args:
        - |
          import time
          blocks = []
          while True:
              block = bytearray(8 * 1024 * 1024)
              for offset in range(0, len(block), 4096):
                  block[offset] = 1
              blocks.append(block)
              time.sleep(0.25)
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "64Mi"
~~~

Lưu thành file **memory-demo.yml** tại máy thực hành, sau đó thực hiện:

~~~bash
kubectl create namespace k8s-resource-lab
kubectl apply -f memory-demo.yml
kubectl -n k8s-resource-lab get pod memory-demo -w
~~~

Dừng lệnh theo dõi bằng Ctrl+C khi đã thấy các lần restart. Để xem bằng chứng:

~~~bash
kubectl -n k8s-resource-lab describe pod memory-demo
kubectl -n k8s-resource-lab logs memory-demo -c memory-hog --previous --tail=50
kubectl -n k8s-resource-lab get events --sort-by=.lastTimestamp
~~~

**Kỳ vọng:** memory tăng đến mức vượt khả năng cấp phát theo limit; container bị OOMKilled rồi được kubelet restart theo chính sách; nếu lặp lại, trạng thái có thể là CrashLoopBackOff. **Không bắt buộc mọi lần chạy đều xuất hiện cùng thời điểm** do runtime/kernel quyết định thời điểm reclaim/kill. Previous logs có thể ít hoặc không có dòng log vì chương trình không in ra và bị kill đột ngột.

Câu hỏi thảo luận: với Pod này, request là **32Mi**, limit là **64Mi**; container có bị kill ngay khi vượt 32Mi không? Tại sao việc chỉ tăng request lên 64Mi không trực tiếp loại bỏ OOM khi limit vẫn 64Mi?

### Lab B — CPU quota gây throttling

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: cpu-demo
  namespace: k8s-resource-lab
spec:
  containers:
    - name: cpu-hog
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["while :; do :; done"]
      resources:
        requests:
          cpu: "50m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

Lưu thành **cpu-demo.yml**, áp dụng và quan sát:

~~~bash
kubectl apply -f cpu-demo.yml
kubectl -n k8s-resource-lab get pod cpu-demo
kubectl -n k8s-resource-lab top pod cpu-demo --containers
kubectl -n k8s-resource-lab describe pod cpu-demo
~~~

Nếu Prometheus thu thập cAdvisor metrics, lọc thêm **namespace=k8s-resource-lab, pod=cpu-demo, container=cpu-hog** trong hai counter **container_cpu_cfs_periods_total** và **container_cpu_cfs_throttled_periods_total**. Kỳ vọng chương trình sử dụng CPU liên tục và bị cgroup khống chế gần **100m**, có các kỳ CFS bị throttle. Pod vẫn có thể ở trạng thái **Running** với restart count bằng 0, minh họa CPU throttling không đồng nghĩa container crash.

Thử so sánh trên staging với một bản cấu hình CPU limit cao hơn và quan sát **usage + throttling + thời gian hoàn tất công việc**. Không dựa riêng vào tỷ lệ throttled periods để quyết định sizing.

**Dọn môi trường thử nghiệm sau khi ghi nhận kết quả:**

~~~bash
kubectl -n k8s-resource-lab delete pod memory-demo cpu-demo
kubectl delete namespace k8s-resource-lab
~~~

Việc xóa namespace chỉ phù hợp khi namespace này được tạo riêng cho lab và không chứa tài nguyên khác cần giữ.

## 9. Case study: một thay đổi tạo ra hai triệu chứng

Ứng dụng checkout-api vừa triển khai phiên bản mới. Mức request tăng 30%, p99 latency tăng từ 250ms lên 1,8s, một Pod liên tục OOMKilled. Deployment có ba replica nhưng số Ready đôi lúc còn hai. Kiểm tra cấu hình cho thấy mỗi container có **memory limit 512Mi** và **CPU limit 300m**.

Quy trình phân tích hợp lý:

1. **Tác động:** biểu đồ lỗi ở Service, độ trễ p99 và các mốc rollout xác nhận có ảnh hưởng tới người dùng sau lần triển khai.
2. **Memory:** describe Pod ghi reason OOMKilled, memory tăng gần limit trước restart. Metric JVM cho thấy heap dao động hợp lý nhưng direct memory và số thread tăng đáng kể. Điều này gợi ý giới hạn memory đã không đủ cho **tổng footprint**, đồng thời ứng dụng có nguy cơ giữ buffer quá lâu.
3. **CPU:** container khác không restart nhưng throttled periods tăng trùng lúc p99 xấu đi; CPU usage tiệm cận 300m. Profiling cho thấy phiên bản mới xử lý nhiều JSON và mã hóa hơn mỗi request.
4. **Scheduling/HPA:** request CPU chỉ 100m, HPA sớm tăng replica. Các Pod bổ sung có lúc Pending vì node không còn đủ yêu cầu scheduling cho toàn bộ Pod.
5. **Khắc phục:** ưu tiên giảm tác động khách hàng bằng phương án rollback/mitigation theo runbook; sau đó sửa vòng đời buffer, tối ưu xử lý CPU, sizing lại request/limit và kiểm thử dưới tải tương tự production.
6. **Xác minh:** đảm bảo replica Ready ổn định, OOM dừng, throttling không còn gây tăng p99, số Pod Pending giảm và 5xx/latency trở lại mức SLO.

**Bài học:** tăng memory limit không sửa CPU throttling; tăng CPU limit không sửa memory leak; tăng replica mà không tính requests/node capacity có thể biến sự cố latency thành sự cố scheduling.

## 10. Những sai lầm thường gặp và checklist vận hành

| Sai lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Xem exit code 137 là bằng chứng duy nhất của OOM | 137 chỉ cho biết SIGKILL | Kiểm tra last reason, kubelet/node events và time series |
| Nhầm CrashLoopBackOff với root cause | Đây là cách kubelet backoff restart | Tìm OOMKilled, Error, probe failure hoặc lỗi cấu hình |
| Tăng memory request để sửa container OOM tại limit không đổi | Request phục vụ scheduling; limit kiểm soát memory khi chạy | Phân tích footprint, sửa leak, sizing limit phù hợp |
| Dựa vào một ảnh chụp kubectl top sau restart | Memory đã giảm khi container chạy lại | Dùng metric lịch sử ngay trước thời điểm OOM |
| Coi mọi CPU throttling là sự cố nghiêm trọng | Burst ngắn không nhất thiết làm tăng latency | Liên hệ throttling với SLI, p99, queue và throughput |
| Coi CPU usage thấp đồng nghĩa không throttle | Burst ngắn có thể bị chặn dù trung bình thấp | Xem CFS periods, thời gian đo và cấu hình quota |
| Đặt requests quá thấp để tạo nhiều Pod | Node dễ overcommit, HPA metric biến dạng | Sizing requests dựa trên tải, khả năng node và mục tiêu SLO |
| Tăng cả requests/limits mà không xem capacity | Rollout hoặc HPA có thể tạo Pod Pending | Kiểm tra allocatable, quota, affinity và maxSurge |
| Coi OOMKilled và Evicted là cùng một trạng thái | Cơ chế và phạm vi xử lý khác nhau | Đọc container last state và Pod/node conditions |
| Khắc phục trực tiếp ở production không kiểm tra | Có thể gây thêm downtime hoặc phá trạng thái GitOps | Kiểm thử staging, rollout theo quy trình, theo dõi SLI và chuẩn bị rollback |

**Checklist trước khi đóng incident:**

- **Tác động:** HTTP error rate, latency, throughput và synthetic probe đã trở về ngưỡng chấp nhận chưa?
- **Kubernetes state:** desired/available replicas, Pending, restart, readiness, EndpointSlice và HPA đã ổn định chưa?
- **Bằng chứng nguyên nhân:** có time series memory/CPU, last termination reason, events, log/traces và mốc thay đổi hỗ trợ kết luận chưa?
- **Cấu hình:** requests/limits đã phù hợp tải, namespace quota, QoS, node allocatable và autoscaling chưa?
- **Vận hành:** thay đổi đã được ghi lại trong manifest/GitOps, có người phụ trách, dashboard/alert và runbook cập nhật chưa?

Đích đến của chẩn đoán workload là **khôi phục chất lượng dịch vụ có thể đo được**, đồng thời giữ cluster theo trạng thái mong muốn và thay đổi có kiểm soát. **OOMKilled**, **CPU throttling** và **Pending/Evicted** đều là tín hiệu quan trọng, nhưng phải được giải thích bằng cơ chế tài nguyên, quan sát qua thời gian và tác động thực tới người sử dụng.
