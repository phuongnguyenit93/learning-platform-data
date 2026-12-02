# Theo dõi tài nguyên yêu cầu, sử dụng thực tế và mức giới hạn

Khi vận hành workload trên Kubernetes, ba con số thường bị nhầm lẫn là **requests**, **usage** và **limits**. Requests mô tả nhu cầu tài nguyên mà scheduler dùng để tìm node phù hợp và là cơ sở cho một số phép tính autoscaling. Usage là lượng CPU, memory hoặc tài nguyên khác mà workload đang tiêu thụ tại thời điểm được đo. Limits đặt trần runtime cho những tài nguyên có cơ chế giới hạn tương ứng. Ba con số trả lời ba câu hỏi khác nhau; xem riêng một con số thường dẫn đến kết luận sai về hiệu năng hoặc capacity.

Một Pod có thể dùng CPU cao hơn request nhưng vẫn chạy bình thường nếu node còn CPU và container chưa chạm limit. Một container có thể dùng memory cao hơn request nhưng thấp hơn limit. Ngược lại, node có thể còn CPU theo số liệu tổng nhưng container vẫn bị throttling vì chạm CPU limit. Pod có thể Running nhưng bị OOMKilled sau một đợt memory spike. Vì vậy, cần đọc tài nguyên ở cả cấp container, Pod và node, đồng thời đối chiếu với requests, limits, QoS, HPA và trạng thái scheduling.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách theo dõi tài nguyên yêu cầu, sử dụng thực tế và mức giới hạn để giải thích Pod Pending, CPU throttling, memory pressure, OOM, autoscaling và khả năng tiếp nhận workload mới của cluster.

## 1. Ba đại lượng cần theo dõi cùng nhau

| Đại lượng | Ý nghĩa | Kubernetes sử dụng vào việc gì? | Câu hỏi vận hành |
|---|---|---|---|
| **Request** | Nhu cầu tài nguyên khai báo cho container hoặc Pod. | Scheduler tính khả năng đặt Pod; CPU request còn là mẫu số cho CPU utilization của HPA. | Pod cần bao nhiêu tài nguyên để được lập lịch và hoạt động ổn định? |
| **Usage** | Mức tài nguyên thực tế được đo trong một khoảng thời gian. | Metrics API và hệ thống monitoring cung cấp số liệu quan sát; HPA dùng resource metrics khi được cấu hình. | Workload đang tiêu thụ bao nhiêu và xu hướng thay đổi ra sao? |
| **Limit** | Mức tối đa runtime áp dụng cho tài nguyên có hỗ trợ giới hạn. | CPU có thể bị throttling; memory có thể bị OOMKill khi vượt giới hạn. | Container có đang chạm trần và bị giới hạn hay không? |

~~~mermaid
flowchart TD
    A["Pod khai báo requests và limits"] --> B["Scheduler"]
    B --> C["So request với Node Allocatable"]
    C --> D["Pod được đặt lên node"]
    D --> E["Container chạy"]
    E --> F["Metrics ghi nhận usage"]
    F --> G["Đối chiếu usage với request"]
    F --> H["Đối chiếu usage với limit"]
    G --> I["Capacity / HPA / VPA"]
    H --> J["Throttling / OOM / điều tra"]
~~~

Requests và limits được khai báo trong Pod spec, thường ở từng container. Usage được thu thập từ node và runtime, sau đó được đưa lên Metrics API hoặc hệ thống monitoring. Scheduler không đợi workload chạy rồi mới quyết định có đủ tài nguyên hay không; nó dùng requests và các điều kiện scheduling tại thời điểm đặt Pod.

### 1.1. Request không phải mức sử dụng thực tế

Nếu container khai báo CPU request 500m nhưng thường dùng 150m, scheduler vẫn tính 500m khi đánh giá node capacity. Khoảng chênh lệch giữa request và usage có thể là headroom để workload burst, nhưng cũng có thể cho thấy request khai báo quá cao.

Nếu request thấp hơn nhu cầu thực, nhiều Pod có thể được xếp lên cùng node. Khi tải tăng, các container cạnh tranh CPU hoặc memory và dịch vụ có thể bị ảnh hưởng. Request cần dựa trên số đo đại diện, không chỉ dựa trên mức usage lúc nhàn rỗi.

### 1.2. Usage có thể cao hơn request

CPU request không phải trần sử dụng. Container có thể dùng CPU vượt request nếu node còn CPU và container chưa chạm limit. Request chủ yếu ảnh hưởng quyết định scheduling và trọng số tương đối khi CPU contention xảy ra.

Memory usage cũng có thể vượt memory request. Request được scheduler dùng để tính khả năng đặt Pod; nó không ngăn tiến trình cấp phát thêm memory. Khi memory vượt limit, container có thể bị OOMKill. Khi node thiếu memory, kubelet có thể evict Pod theo chính sách và mức độ ưu tiên.

### 1.3. Limit là trần runtime, không phải capacity được dành riêng

CPU limit giới hạn thời gian CPU mà container được phép dùng trong một chu kỳ quota. Nếu workload muốn dùng nhiều hơn, nó có thể bị throttling dù node còn CPU chưa dùng hết.

Memory limit đặt giới hạn memory của container. Vượt giới hạn có thể làm tiến trình bị kernel OOM killer kết thúc. Memory limit không phải cơ chế tự co giãn hoặc tự giảm heap; ứng dụng phải được thiết kế để hoạt động trong giới hạn đó.

Không nên hiểu rằng đặt limit 2 CPU nghĩa là container luôn có sẵn 2 CPU. Limit chỉ là trần; request và mức cạnh tranh trên node ảnh hưởng đến khả năng nhận CPU thực tế.

## 2. CPU: request, usage và limit

CPU thường được biểu diễn theo core hoặc millicore. Một CPU tương ứng một core hoặc vCPU theo cách node công bố tài nguyên; 1000m tương đương một CPU, 500m tương đương nửa CPU.

Ví dụ:

~~~yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "2"
~~~

Container yêu cầu 0.5 CPU để scheduler tính toán và được phép sử dụng tối đa 2 CPU theo quota. Khi node rảnh, container có thể burst vượt request. Khi node contention, request góp phần xác định trọng số phân phối CPU tương đối. Khi chạm limit, container bị throttling cho đến chu kỳ quota tiếp theo.

### 2.1. Đọc CPU usage theo request

Giả sử một container có CPU request 500m:

| CPU usage | Request | Usage/request | Diễn giải |
|---:|---:|---:|---|
| 100m | 500m | 20% | Còn nhiều headroom so với request. |
| 250m | 500m | 50% | Dùng một nửa request. |
| 500m | 500m | 100% | Đang dùng đúng mức request. |
| 800m | 500m | 160% | Dùng vượt request; có thể hợp lệ nếu còn CPU và chưa chạm limit. |
| 2 CPU | 500m | 400% | Đã đạt limit 2 CPU; cần xem throttling và latency. |

Tỷ lệ usage/request hữu ích để so sánh workload với ngân sách đã khai báo. Nhưng tỷ lệ cao hơn 100% không tự động là lỗi. Cần xem limit, throttling, node contention và SLO.

### 2.2. CPU throttling

Khi container chạm CPU limit, kernel có thể giới hạn thời gian chạy CPU thông qua cơ chế quota. Container có thể có CPU usage thấp hơn tổng năng lực node nhưng vẫn bị throttling vì đã dùng hết quota của chính nó trong chu kỳ hiện tại.

Dấu hiệu thường gặp:

- CPU usage chạm gần limit trong nhiều khoảng đo.
- Tỷ lệ throttled periods hoặc throttled time tăng.
- P95/P99 latency tăng khi traffic tăng.
- CPU request thấp hơn nhu cầu tải thực tế.
- Container có nhiều worker thread nhưng throughput không tăng tương ứng.

Không kết luận throttling chỉ từ một lần xem CPU usage. Hãy đối chiếu metric throttling, CPU limit, node contention và latency. Nếu node đã bão hòa, nới limit có thể khiến workload khác bị cạnh tranh nhiều hơn. Nếu node còn capacity nhưng limit quá thấp, tăng limit có kiểm soát có thể cải thiện hiệu năng.

### 2.3. Không có CPU limit có nghĩa gì?

Nếu chỉ khai báo CPU request mà không đặt CPU limit, container không có trần CPU theo limit của riêng nó. Nó có thể sử dụng CPU rảnh trên node, nhưng vẫn bị ảnh hưởng khi node contention xảy ra. Đây là lựa chọn có thể phù hợp với một số dịch vụ latency-sensitive, nhưng cần theo dõi và giới hạn tổng requests, tránh noisy neighbor.

Không có CPU limit không đồng nghĩa container có thể sử dụng CPU vô hạn. Nó vẫn bị giới hạn bởi năng lực node, cgroup cha, quota cấp cao hơn và các chính sách hạ tầng khác.

## 3. Memory: request, working set và limit

Memory thường được biểu diễn bằng byte, Ki, Mi hoặc Gi. Khác CPU, memory đã cấp phát không thể chia sẻ theo lát thời gian giống CPU. Một tiến trình có thể giữ heap, cache, buffer hoặc page cache trong thời gian dài.

Ví dụ:

~~~yaml
resources:
  requests:
    memory: 512Mi
  limits:
    memory: 1Gi
~~~

Scheduler tính 512Mi cho container. Container có thể dùng vượt 512Mi khi chạy, nhưng nếu memory vượt 1Gi thì tiến trình có thể bị OOMKill. Nếu node thiếu memory trước khi container chạm limit, kubelet có thể đánh dấu MemoryPressure và evict Pod.

### 3.1. Usage metric nào đang được hiển thị?

Các công cụ có thể hiển thị memory working set, RSS, usage tổng hoặc các metric runtime khác. Không phải mọi số đo đều giống nhau.

- **Working set:** ước lượng phần memory đang được sử dụng và không dễ reclaim; thường được Metrics Server và kubectl top sử dụng.
- **RSS:** lượng resident memory của tiến trình trong RAM, thường hữu ích khi phân tích process.
- **Heap:** vùng bộ nhớ do runtime hoặc ứng dụng quản lý; không bao gồm toàn bộ memory ngoài heap.
- **Cache/buffers:** memory có thể được kernel hoặc ứng dụng dùng để tăng hiệu năng, một phần có thể reclaim tùy loại.

Khi so sánh usage với memory limit, hãy xác định dashboard đang dùng metric nào và cách runtime tính nó. Không so sánh working set ở một dashboard với heap usage ở dashboard khác rồi kết luận có leak.

### 3.2. OOMKilled và memory pressure khác nhau

**OOMKilled trong container** thường xuất hiện khi container vượt memory limit hoặc chịu ảnh hưởng của OOM handling. Trạng thái container có thể cho biết reason là OOMKilled và exit code thường là 137. Exit code 137 riêng lẻ chỉ cho biết tiến trình nhận SIGKILL, không đủ để kết luận OOM; cần đối chiếu reason, events và trạng thái runtime.

**Node MemoryPressure** xảy ra khi node thiếu memory khả dụng. Kubelet có thể evict Pod để bảo vệ node. Pod bị evict có thể được controller tạo lại trên node khác nếu còn capacity. Đây là hành vi khác với một container bị OOMKill bên trong Pod.

Một container có thể OOMKilled trong khi node vẫn còn memory. Ngược lại, node có thể MemoryPressure dù một container chưa chạm memory limit.

### 3.3. Memory request ảnh hưởng eviction

Khi node thiếu memory, kubelet xem xét nhiều yếu tố như Pod có vượt request hay không, PriorityClass và mức độ sử dụng so với request. QoS class là một phần quan trọng trong cách đánh giá thứ tự eviction, nhưng không nên suy ra rằng Pod Guaranteed không bao giờ bị evict. Node failure, system-level OOM hoặc các tình huống khác vẫn có thể ảnh hưởng Pod.

Cách bảo vệ memory:

- Đo peak working set dưới tải đại diện.
- Đặt request đủ gần nhu cầu thực tế để scheduler không overpack node.
- Đặt limit phù hợp với giới hạn node và khả năng phục hồi của ứng dụng.
- Giới hạn concurrency và kích thước batch.
- Theo dõi OOMKilled, restart count, GC pause và node MemoryPressure.
- Phân biệt cache có thể reclaim với memory leak hoặc heap tăng không kiểm soát.

## 4. Ephemeral storage và tài nguyên khác

CPU và memory không phải tài nguyên duy nhất cần quan sát. Container còn dùng filesystem tạm, log, volume, thiết bị và tài nguyên mở rộng.

### 4.1. Ephemeral storage

Ephemeral storage trên node có thể bao gồm writable container layer, container logs và dữ liệu trong emptyDir trên filesystem của node. Workload ghi file tạm hoặc log quá nhiều có thể làm đầy disk và ảnh hưởng các Pod khác.

Có thể khai báo request và limit:

~~~yaml
resources:
  requests:
    ephemeral-storage: "2Gi"
  limits:
    ephemeral-storage: "5Gi"
~~~

Request giúp scheduler tính nhu cầu ephemeral storage theo khả năng node công bố; limit cho phép kubelet theo dõi và xử lý mức sử dụng vượt ngưỡng theo cấu hình. Cần kiểm tra filesystem thực tế, vì cách node lưu image, logs và emptyDir phụ thuộc cấu hình kubelet và runtime.

Dấu hiệu cần theo dõi:

- Node DiskPressure.
- Container writable layer tăng nhanh.
- Log volume lớn bất thường.
- emptyDir chiếm nhiều dung lượng.
- Pod bị eviction do ephemeral-storage vượt ngưỡng hoặc node thiếu disk.
- Image filesystem hoặc container runtime storage gần đầy.

Không nên giả định PVC được tính như ephemeral storage. PVC dùng storage backend riêng và được quản lý theo quota/storage policy khác.

### 4.2. Extended resources và thiết bị

GPU, FPGA hoặc thiết bị chuyên dụng có thể được công bố dưới dạng extended resources. Pod yêu cầu tài nguyên này trong requests/limits theo resource name do device plugin đăng ký.

~~~yaml
resources:
  limits:
    nvidia.com/gpu: 1
~~~

Với extended resource, scheduler cần node có đủ tài nguyên phù hợp và device plugin hoạt động. Những tài nguyên này thường không được overcommit như CPU. Theo dõi usage cần metric từ device plugin hoặc hệ thống monitoring của nhà cung cấp; kubectl top không mặc định hiển thị mức sử dụng GPU.

## 5. Từ Node Capacity đến Node Allocatable

Mỗi node công bố Capacity và Allocatable:

- **Capacity:** tổng tài nguyên mà node báo cáo.
- **Allocatable:** lượng tài nguyên Kubernetes dành cho Pod sau khi tính phần dự trữ cho hệ thống và các ngưỡng liên quan theo cấu hình node.

Scheduler thường so sánh Pod requests với phần allocatable còn lại, không đơn giản lấy Capacity trừ usage hiện tại.

~~~mermaid
flowchart TD
    A["Node Capacity"] --> B["Trừ system-reserved / kube-reserved"]
    B --> C["Tính eviction reservation và cấu hình node"]
    C --> D["Node Allocatable cho Pod"]
    D --> E["Scheduler cộng requests đã đặt"]
    E --> F{"Còn đủ request cho Pod mới?"}
    F -->|"Có"| G["Pod có thể đủ điều kiện về tài nguyên"]
    F -->|"Không"| H["Pod có thể Pending"]
~~~

Tên và cách cấu hình reservation phụ thuộc môi trường. Node Allocatable là số liệu cần dùng khi đánh giá scheduling capacity. Usage thực tế là một góc nhìn khác và cần được xem cùng requests.

### 5.1. Allocated resources không phải usage

Lệnh kubectl describe node hiển thị phần Allocated resources với tổng requests và limits của Pod trên node, thường kèm tỷ lệ phần trăm so với allocatable. Đây là tổng khai báo được scheduler tính, không phải mức CPU/memory thực tế đang tiêu thụ.

Để xem usage thực tế theo node, dùng kubectl top nodes. Để xem Pod đang chạy ở node nào và requests/limits, dùng kubectl get pods -o wide và xem Pod spec hoặc describe Pod.

| Câu hỏi | Nguồn dữ liệu nên xem |
|---|---|
| Node có bao nhiêu CPU/memory dành cho Pod? | Node Allocatable |
| Requests đã được đặt lên node là bao nhiêu? | kubectl describe node → Allocated resources |
| Node đang sử dụng CPU/memory bao nhiêu? | kubectl top nodes hoặc monitoring time series |
| Pod đang tiêu thụ bao nhiêu? | kubectl top pods |
| Container nào trong Pod tiêu thụ nhiều? | kubectl top pods --containers |
| Container có đang bị throttling hoặc OOM không? | Metrics runtime, container status và events |

## 6. Quan sát ở cấp container, Pod và node

Mỗi cấp trả lời một câu hỏi khác nhau:

- **Container:** xác định container nào đang dùng CPU/memory, bị throttling hoặc OOM.
- **Pod:** xem tổng usage và trạng thái workload được schedule.
- **Node:** đánh giá contention, allocatable, pressure và capacity.
- **Namespace:** xem tổng requests/limits, quota và số lượng workload.
- **Cluster:** đánh giá headroom, phân bố workload và khả năng chịu lỗi node/zone.

Một Pod có thể có nhiều container, ví dụ application và sidecar proxy. Pod-level usage là tổng hợp; nếu chỉ xem Pod, có thể không biết sidecar đang tiêu thụ CPU hay memory. Dùng chế độ hiển thị theo container khi điều tra.

### 6.1. Các lệnh kubectl cơ bản

~~~bash
# Usage theo node
kubectl top nodes

# Usage theo Pod trong namespace
kubectl top pods -n production

# Usage từng container trong Pod
kubectl top pods -n production --containers

# Usage của tất cả namespace
kubectl top pods -A

# Xem requests/limits và trạng thái container
kubectl describe pod <pod-name> -n production

# Xem node capacity, allocatable và allocated resources
kubectl describe node <node-name>

# Xem Pod, node placement và trạng thái
kubectl get pods -n production -o wide

# Xem Pod có restart hoặc bị OOMKilled
kubectl get pods -n production
kubectl get pod <pod-name> -n production -o yaml

# Xem sự kiện scheduling, pressure và eviction
kubectl get events -A --sort-by=.lastTimestamp
~~~

Metrics Server cần được cài đặt và hoạt động để kubectl top truy vấn Resource Metrics API. Nếu lệnh báo không có Metrics API hoặc metrics chưa sẵn sàng, kiểm tra Metrics Server và khả năng kết nối tới kubelet.

### 6.2. kubectl top không phải hệ thống lưu lịch sử

kubectl top cung cấp số đo hiện tại hoặc trung bình trên cửa sổ thu thập ngắn mà Metrics API cung cấp. Nó không thay thế hệ thống time-series monitoring. Một lần xem có thể bỏ lỡ spike xảy ra trước đó, CPU throttling kéo dài hoặc memory tăng dần theo giờ.

Để phân tích xu hướng, cần lưu metric theo thời gian, ví dụ bằng Prometheus và dashboard. Cần có retention đủ dài để so sánh giờ cao điểm, trước/sau rollout và các chu kỳ batch.

## 7. Metrics pipeline và nguồn dữ liệu

Resource metrics trong Kubernetes thường được thu thập từ kubelet và cung cấp qua Metrics API. Metrics Server là thành phần phổ biến triển khai API này cho CPU/memory usage ngắn hạn.

Một hệ thống monitoring như Prometheus có thể scrape metric từ kubelet, cAdvisor, ứng dụng, exporter và kube-state-metrics để lưu time series. Mỗi nguồn trả lời một câu hỏi:

| Nguồn | Loại dữ liệu | Dùng để |
|---|---|---|
| Metrics Server | CPU/memory usage gần hiện tại | kubectl top và HPA resource metrics |
| kubelet/cAdvisor | Metric container và node tùy cấu hình | CPU, memory, filesystem, network và runtime behavior |
| kube-state-metrics | Trạng thái object Kubernetes | Requests/limits khai báo, replica, Pod condition, quota |
| Prometheus | Time series được scrape và lưu | Trend, alert, percentile và correlation |
| Application exporter | Metric ứng dụng | RPS, concurrency, queue, latency và business signal |
| Cloud/node monitoring | Hạ tầng và thiết bị | CPU host, disk I/O, network, GPU và storage backend |

Metrics Server không tự cung cấp mọi metric ứng dụng. HPA muốn dùng custom hoặc external metrics cần API và adapter tương ứng. Prometheus cũng không tự biến mọi metric thành HPA input nếu chưa có adapter hoặc integration.

### 7.1. Metric usage và metric khai báo phải được ghép đúng

Một dashboard có thể hiển thị CPU usage từ container runtime nhưng requests/limits từ kube-state-metrics. Cần ghép đúng label namespace, pod, container và resource. Nếu Pod bị recreate, tên Pod thay đổi; dashboard phải xử lý label và thời điểm để không ghép usage của Pod cũ với request của Pod mới.

Khi tính tỷ lệ usage/request, cần tránh:

- Chia cho request bằng 0 hoặc không có request.
- Cộng sidecar không đúng mục tiêu phân tích.
- Gộp nhiều namespace hoặc workload khác nhau.
- So sánh metric có đơn vị khác nhau.
- Dùng average dài che giấu spike ngắn.
- Ghép dữ liệu có timestamp lệch nhau.

### 7.2. Ví dụ PromQL minh họa

Các metric name và label phụ thuộc phiên bản exporter, cgroup và cấu hình monitoring. Ví dụ dưới đây giả định Prometheus có container CPU usage và kube-state-metrics resource request:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{container!="",container!="POD"}[5m])
)
/
sum by (namespace, pod) (
  kube_pod_container_resource_requests{resource="cpu",unit="core"}
)
~~~

Biểu thức này ước lượng CPU usage theo core chia cho tổng CPU request theo Pod. Cần lọc container, namespace và workload phù hợp; xử lý Pod không có request để tránh giá trị không xác định.

Để theo dõi memory working set so với limit, có thể dùng metric container_memory_working_set_bytes và kube_pod_container_resource_limits với resource memory. Cần xác minh đơn vị của metric trước khi chia và tổng hợp ở cùng cấp container hoặc Pod.

CPU throttling có thể được theo dõi qua metric cgroup/exporter tương ứng. Tên metric khác nhau giữa cgroup v1, cgroup v2 và phiên bản exporter; không nên sao chép query từ môi trường khác mà chưa kiểm tra metric có tồn tại.

## 8. QoS class và cách Kubernetes xử lý khi node thiếu tài nguyên

Kubernetes gán Pod vào một trong ba QoS class dựa trên requests và limits CPU/memory của các container:

| QoS class | Điều kiện khái quát | Đặc điểm |
|---|---|---|
| Guaranteed | Mọi container có CPU và memory request/limit, và request bằng limit cho từng resource tương ứng. | Có mức bảo đảm khai báo rõ; thường được ưu tiên hơn trong một số tình huống eviction. |
| Burstable | Không phải Guaranteed hoặc BestEffort; có ít nhất một request hoặc limit. | Phù hợp workload có baseline và nhu cầu burst. |
| BestEffort | Không container nào khai báo CPU hoặc memory request/limit. | Không có request/limit CPU/memory; dễ chịu ảnh hưởng khi node thiếu tài nguyên. |

QoS class không thay thế PriorityClass. QoS dựa trên cấu hình tài nguyên của Pod; PriorityClass điều khiển mức ưu tiên scheduling và preemption. Cả hai có thể ảnh hưởng hành vi khi cluster chịu áp lực nhưng giải quyết mục tiêu khác nhau.

### 8.1. Guaranteed không có nghĩa là không thể bị evict

Guaranteed Pod có cấu hình requests/limits rõ ràng và có thể được bảo vệ tốt hơn so với Pod khác trong một số tình huống node pressure. Tuy nhiên, nó vẫn có thể bị ảnh hưởng bởi node failure, system-level OOM, giới hạn capacity, eviction do ngưỡng hệ thống hoặc thao tác quản trị.

Đặt mọi workload vào Guaranteed bằng cách request bằng limit có thể làm giảm khả năng overcommit CPU và tăng tổng request scheduler phải tính. Điều đó có thể giảm mật độ Pod và làm nhiều Pod Pending. Hãy chọn QoS theo đặc tính workload và mục tiêu vận hành.

### 8.2. Burstable cần request phản ánh baseline

Burstable thường phù hợp với dịch vụ có mức sử dụng bình thường ổn định nhưng đôi lúc cần burst. Request cần đủ để scheduler không xếp quá nhiều Pod lên node; limit cần đủ rộng để ứng dụng chịu được peak hợp lệ.

Nếu request quá thấp, Pod có thể bị đặt trên node quá đông và bị cạnh tranh. Nếu limit quá thấp, CPU throttling hoặc OOM có thể xuất hiện trước khi node thực sự hết tài nguyên.

## 9. HPA sử dụng request và usage như thế nào?

Với CPU resource metric và target Utilization, HPA so sánh CPU usage trung bình của Pod với CPU request. Ví dụ request 500m, usage trung bình 350m tương đương 70% utilization. Nếu target là 60%, HPA có thể đề xuất tăng replica.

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
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
~~~

HPA cần resource metrics API hoạt động và CPU request phù hợp để tính utilization. Nếu container thiếu CPU request, HPA có thể không tính được utilization cho Pod đó. Với nhiều metric, HPA tính khuyến nghị theo từng metric và thường chọn khuyến nghị replica lớn nhất trong các metric hợp lệ.

HPA điều chỉnh số Pod, không trực tiếp tăng CPU request hoặc node capacity. Nếu Pod mới Pending vì thiếu node, cần cơ chế node autoscaling hoặc capacity bổ sung. Nếu bottleneck nằm ở database, tăng replica API có thể làm database chịu tải lớn hơn.

## 10. VPA và điều chỉnh requests/limits

Vertical Pod Autoscaler (VPA) phân tích usage theo thời gian và có thể đưa ra khuyến nghị CPU/memory request/limit hoặc cập nhật tài nguyên theo chế độ cấu hình. VPA hữu ích khi sizing từng Pod chưa phù hợp, nhưng cần hiểu cách cập nhật có thể làm Pod restart hoặc được thay thế tùy chế độ và phiên bản.

Các chế độ thường gặp gồm:

- Off: chỉ đưa ra recommendation, không tự cập nhật Pod.
- Initial: áp dụng recommendation khi Pod được tạo.
- Recreate: cập nhật bằng cách thay Pod khi cần.
- InPlaceOrRecreate: dùng cập nhật in-place nếu cluster hỗ trợ, nếu không thì có thể thay Pod; cần kiểm tra phiên bản và tính năng.

Không nên để HPA CPU utilization và VPA cùng thay đổi CPU request theo cách thiếu phối hợp. Vì CPU request là mẫu số của HPA utilization, tăng request có thể làm tỷ lệ utilization giảm dù usage không đổi; giảm request có thể làm tỷ lệ tăng. Cần chọn metric và chế độ VPA tương thích.

VPA recommendation không thay thế load testing hoặc capacity planning. Nếu usage cao do memory leak hoặc request burst bất thường, recommendation có thể tăng request mà không giải quyết nguyên nhân.

## 11. Đọc các mẫu hình usage/request/limit

Các tỷ lệ và trạng thái thường gặp:

| Mẫu hình | Khả năng diễn giải | Việc cần kiểm tra |
|---|---|---|
| Usage thấp hơn nhiều so với request trong thời gian dài | Request có thể quá cao hoặc workload có headroom lớn. | Peak traffic, startup, batch window, node failure và HPA behavior. |
| CPU usage cao hơn request nhưng dưới limit | Workload đang burst; có thể bình thường nếu không throttling và SLO tốt. | Node contention, throttling, latency và request sizing. |
| CPU usage chạm limit, throttling tăng | CPU limit có thể quá thấp hoặc workload đã bão hòa. | Limit, node CPU, throughput và latency. |
| Memory usage gần limit | Có nguy cơ OOM khi có spike hoặc tăng tải. | Working set, heap, cache, GC, concurrency và memory leak. |
| Memory usage vượt request nhưng dưới limit | Request có thể thấp hơn nhu cầu thực tế. | Node memory headroom và eviction risk. |
| Node usage cao nhưng allocated requests thấp | Workload có thể burst vượt request hoặc hệ thống node dùng nhiều tài nguyên. | kubectl top, system reserved, DaemonSet và metric host. |
| Allocated requests cao nhưng usage thấp | Scheduler có thể xem node đã gần đầy dù workload ít dùng. | Request sizing và thời điểm workload peak. |
| Pod Pending dù node usage thấp | Có thể thiếu allocatable theo requests hoặc vướng taint/affinity/topology. | Events, Node Allocatable và scheduler constraints. |
| Pod OOMKilled nhưng node còn memory | Container có thể vượt memory limit riêng. | Container limit, peak memory và lastState. |

Không điều chỉnh request hoặc limit chỉ dựa trên một ảnh chụp metric. Cần xem trend, peak và hành vi sau khi thay đổi.

## 12. Capacity planning ở cấp node và cluster

Capacity planning cần kết hợp requests, usage, limits, allocatable và headroom. Nếu chỉ cộng usage hiện tại, có thể đánh giá thấp nhu cầu khi traffic burst hoặc node failure. Nếu chỉ cộng requests, có thể đánh giá quá bi quan khi request bị khai báo quá cao.

Một quy trình:

1. Lấy tổng Node Allocatable CPU/memory của node pool.
2. Xác định requests của DaemonSet và platform Pod đang chạy trên node; cộng chúng vào tổng Pod requests.
3. So sánh tổng requests của mọi Pod với Allocatable; không trừ lặp phần kube/system-reserved đã được tính khi xác định Allocatable.
4. Xem usage theo giờ, ngày và peak.
5. Tính headroom cho HPA maxReplicas, rollout maxSurge và workload nền.
6. Mô phỏng mất node hoặc zone.
7. Kiểm tra Pod có thể được schedule lại theo topology, taint, affinity và storage constraints.
8. Đặt cảnh báo khi requests hoặc usage tiến gần ngưỡng.

Ví dụ cluster có ba node, mỗi node 8 CPU allocatable, tổng 24 CPU. Nếu tổng requests đang đặt là 18 CPU, phần còn lại theo scheduler accounting là 6 CPU. Tuy nhiên, điều này không có nghĩa usage thực tế còn đúng 6 CPU; workload có thể đang dùng 10 CPU hoặc 22 CPU tùy burst. Cần xem cả usage metrics và requests.

### 12.1. Headroom và failure domain

Nếu cluster cần chịu mất một node, capacity còn lại sau khi mất node phải đủ cho workload quan trọng được reschedule. Tính toán cần tính đến DaemonSet, Pod anti-affinity, topology spread, PVC zone affinity, GPU và quota namespace.

Một cluster có tổng CPU còn nhiều vẫn có thể không schedule được Pod nếu phần CPU trống nằm ở node không phù hợp với affinity hoặc Pod cần GPU chỉ có ở node khác.

### 12.2. Limits không thể thay thế headroom

Tổng limits có thể lớn hơn allocatable vì CPU overcommit hoặc memory overcommit được chấp nhận trong một số mô hình. Tuy nhiên, nếu nhiều container cùng đạt limit, node vẫn có thể quá tải. Headroom phải dựa trên profile usage và kịch bản peak, không chỉ dựa trên tổng limit.

Với memory, overcommit có rủi ro cao hơn CPU vì thiếu memory có thể dẫn đến OOM hoặc eviction. Cần cẩn trọng khi tổng memory requests và memory limits vượt quá khả năng node.

## 13. ResourceQuota và LimitRange trong quan sát tài nguyên

ResourceQuota giới hạn tổng requests/limits, storage và số object trong namespace. LimitRange đặt default request/limit và giới hạn min/max cho container, Pod hoặc PVC.

Hai cơ chế này không cho biết usage thực tế. Để đánh giá namespace, cần kết hợp:

- ResourceQuota status hard/used để biết ngân sách admission.
- LimitRange để hiểu default và giới hạn áp dụng cho workload mới.
- Metrics để xem usage thực tế.
- Node Allocatable và scheduler events để biết capacity đặt Pod.
- HPA/VPA để hiểu controller đang điều chỉnh workload thế nào.

Ví dụ kiểm tra:

~~~bash
kubectl get resourcequota -n production
kubectl describe resourcequota -n production
kubectl get limitrange -n production
kubectl describe limitrange -n production
~~~

Namespace còn quota không đồng nghĩa node còn capacity. Namespace hết quota cũng có thể xảy ra trong khi cluster vẫn còn tài nguyên vật lý. Phân biệt admission budget và scheduling capacity giúp xác định đúng nơi cần xử lý.

## 14. Chẩn đoán tình huống thường gặp

### 14.1. Pod Pending dù node còn CPU usage thấp

Nguyên nhân có thể là:

- Tổng requests đã chiếm phần lớn Node Allocatable.
- Pod cần node có label, zone hoặc GPU cụ thể.
- Node có taint mà Pod không tolerate.
- Pod anti-affinity hoặc topology spread không có domain hợp lệ.
- PVC bị ràng buộc zone hoặc storage chưa provision.
- ResourceQuota hoặc LimitRange ngăn object được tạo hoặc cập nhật.

Kiểm tra:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl describe node <node-name>
kubectl get nodes -o wide
kubectl get events -n production --sort-by=.lastTimestamp
~~~

Đọc FailedScheduling event để biết thiếu requests hay vướng policy. kubectl top node chỉ hiển thị usage; nó không thay thế Node Allocatable hoặc allocated requests.

### 14.2. CPU usage thấp nhưng latency cao

Có thể workload đang chờ database, storage, network hoặc connection pool. CPU thấp không chứng minh còn năng lực xử lý hữu ích.

Kiểm tra:

- Request concurrency và queue.
- Database pool wait, query latency và lock wait.
- Network retransmit, DNS và upstream latency.
- Thread pool, event loop hoặc worker saturation.
- CPU throttling nếu container có quota thấp.
- Pod readiness và endpoint distribution.

Thêm replica chỉ có ích nếu request có thể được phân phối và dependency còn capacity.

### 14.3. CPU usage cao và throttling tăng

Đối chiếu CPU limit với usage, node CPU contention và request latency. Nếu container chạm limit nhưng node còn capacity, có thể thử nới limit sau khi đánh giá ảnh hưởng các workload khác. Nếu node bão hòa, cần tăng capacity hoặc giảm tải/concurrency.

### 14.4. Container OOMKilled

Kiểm tra:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl get pod <pod-name> -n production -o json
kubectl logs <pod-name> -n production -c <container-name> --previous
~~~

Đọc lastState, reason, exitCode, restartCount và event. Đối chiếu memory working set trước thời điểm restart, memory limit, heap/GC và kích thước input. Nếu Pod đã bị thay thế, log previous có thể không còn; cần dùng log aggregation và monitoring lịch sử.

### 14.5. Node MemoryPressure hoặc DiskPressure

Kiểm tra node condition, eviction events, container usage và filesystem. Nếu nhiều Pod bị ảnh hưởng cùng lúc, tìm workload dùng memory/ephemeral storage bất thường hoặc node có dung lượng thấp. Đừng chỉ tăng limit của Pod; điều đó có thể làm pressure nặng hơn.

## 15. Ví dụ đọc tài nguyên của một API

Giả sử Deployment có ba replica. Mỗi container request 500m CPU và 512Mi memory; limit 1 CPU và 1Gi memory. Metrics cho thấy:

| Replica | CPU usage | CPU/request | CPU throttling | Memory working set | Memory/limit |
|---|---:|---:|---:|---:|---:|
| api-1 | 300m | 60% | 0.5% | 620Mi | 61% |
| api-2 | 700m | 140% | 12% | 850Mi | 83% |
| api-3 | 450m | 90% | 1% | 700Mi | 68% |

Diễn giải:

- api-1 còn headroom CPU và memory.
- api-2 dùng CPU vượt request và throttling cao; cần xem traffic có lệch về replica này hoặc limit 1 CPU có quá thấp không.
- api-3 dùng CPU gần request nhưng chưa có dấu hiệu throttling đáng kể.
- Memory các Pod đều vượt request 512Mi nhưng còn dưới limit 1Gi; request có thể cần được điều chỉnh nếu đây là mức ổn định dưới tải.

Không nên tăng replica ngay chỉ vì api-2 cao. Trước hết xác minh load balancing, request distribution và CPU throttling. Nếu cả ba replica cùng cao và latency tăng, HPA hoặc scale-out có thể phù hợp. Nếu chỉ một replica cao, cần xem connection reuse, sticky session hoặc phân phối traffic.

## 16. Checklist theo dõi và tối ưu tài nguyên

- [ ] Thu thập requests/limits cho từng container, Pod và namespace.
- [ ] Theo dõi CPU/memory usage theo thời gian và theo container.
- [ ] Theo dõi CPU throttling, OOMKilled, restart count và eviction.
- [ ] Theo dõi ephemeral storage, DiskPressure và filesystem usage.
- [ ] So sánh requests với usage ở giờ bình thường và giờ peak.
- [ ] So sánh usage với limits để nhận diện workload chạm trần.
- [ ] Đọc Node Allocatable và allocated requests riêng với node usage.
- [ ] Kiểm tra Pod Pending qua scheduler events và topology constraints.
- [ ] Kiểm tra Metrics Server, Prometheus và adapter có dữ liệu mới.
- [ ] Xem HPA target CPU có dựa trên request hợp lý không.
- [ ] Phối hợp VPA và HPA để tránh thay đổi request gây sai lệch utilization.
- [ ] Tính headroom cho HPA maxReplicas, rollout maxSurge và node failure.
- [ ] Kiểm tra ResourceQuota/LimitRange và phân biệt quota với capacity.
- [ ] Đặt cảnh báo trước khi memory, storage hoặc quota chạm giới hạn.
- [ ] Xác minh hiệu quả sau khi thay đổi request/limit bằng tải thử.

## 17. Những hiểu lầm thường gặp

- **Request là mức usage bắt buộc:** request là nhu cầu khai báo cho scheduling và accounting, không phải mức sử dụng thực tế.
- **Request là hard limit:** container có thể dùng CPU/memory vượt request theo cơ chế runtime và giới hạn khác.
- **Limit là tài nguyên được dành sẵn:** limit là trần runtime, không bảo đảm container luôn nhận được lượng CPU đó.
- **CPU usage thấp nghĩa là không có bottleneck:** ứng dụng có thể đang chờ I/O, database hoặc connection.
- **CPU usage bằng request là lỗi:** usage bằng request chỉ cho biết đã dùng hết mức request, không nhất thiết chạm limit.
- **Memory usage vượt request sẽ bị kill:** container chỉ bị OOM theo limit hoặc ảnh hưởng của node/system OOM; request không phải memory cap.
- **kubectl top cho biết lịch sử:** kubectl top là số đo gần hiện tại, cần time-series monitoring để xem trend.
- **Allocated resources là usage:** allocated resources trong describe node phản ánh requests/limits khai báo, không phải CPU/memory đang tiêu thụ.
- **Node còn CPU usage thấp nghĩa Pod chắc chắn schedule được:** scheduler xét requests, allocatable và các ràng buộc khác.
- **Guaranteed Pod không thể bị evict:** QoS ảnh hưởng quyết định eviction nhưng không bảo vệ khỏi mọi sự cố node.
- **Tổng limits thấp hơn capacity là đủ:** cần xem requests, usage peak, overcommit, node failure và workload hệ thống.
- **HPA tự tạo thêm node:** HPA thay đổi replica; node autoscaling là cơ chế riêng.

## 18. Câu hỏi tự kiểm tra

1. Requests, usage và limits trả lời ba câu hỏi vận hành khác nhau nào?
2. Vì sao container có thể dùng CPU vượt request mà không bị lỗi?
3. CPU limit gây throttling theo cơ chế nào?
4. Vì sao CPU usage thấp vẫn có thể đi cùng latency cao?
5. Memory working set khác heap và RSS như thế nào?
6. Phân biệt container OOMKilled với node MemoryPressure và eviction.
7. Node Capacity và Node Allocatable khác nhau ở điểm nào?
8. Vì sao Allocated resources trong kubectl describe node không phải usage thực tế?
9. Metrics Server và Prometheus phục vụ hai nhu cầu quan sát khác nhau ra sao?
10. HPA CPU utilization dùng request như thế nào để tính tỷ lệ?
11. Khi nào cần theo dõi ephemeral storage và DiskPressure?
12. Vì sao quota còn nhưng Pod vẫn Pending?
13. QoS Guaranteed, Burstable và BestEffort được xác định theo điều kiện nào?
14. Làm thế nào chọn request/limit dựa trên peak usage mà vẫn giữ headroom cho node failure?

Theo dõi tài nguyên hiệu quả đòi hỏi đọc requests, usage và limits cùng nhau. Requests giúp scheduler và HPA hiểu nhu cầu khai báo; usage cho biết workload đang tiêu thụ thực tế; limits xác định trần runtime và các rủi ro throttling hoặc OOM. Khi kết hợp số đo container, Pod, node, QoS, quota và capacity theo thời gian, đội vận hành có thể phân biệt thiếu tài nguyên với cấu hình request/limit sai, dự báo khả năng scale và giữ cluster ổn định khi tải thay đổi.

