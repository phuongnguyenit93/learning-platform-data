# Hiệu năng giảm do giới hạn CPU, thiếu bộ nhớ hoặc tranh chấp tài nguyên

Một ứng dụng Kubernetes có thể chậm dần khi tải tăng dù Pod vẫn Running và không có container nào restart. CPU có thể bị throttling vì container chạm quota; memory có thể tiến sát limit rồi bị OOM kill; nhiều Pod có thể tranh chấp CPU, disk I/O, network hoặc connection pool dùng chung. Nếu chỉ nhìn trạng thái Pod hoặc một lần chạy kubectl top, người vận hành dễ bỏ sót nguyên nhân.

Requests và limits quyết định cách Kubernetes đặt Pod, phân bổ tài nguyên và giới hạn mức tiêu thụ của container. Tuy nhiên, scheduler chủ yếu đặt Pod dựa trên requests, còn usage thực tế biến động theo tải. Một node có thể đã hết capacity theo requests dù CPU usage hiện tại thấp; ngược lại, nhiều container có thể cùng sử dụng CPU vượt tổng requests và cạnh tranh khi node bận.

Để xử lý sự cố, cần liên kết latency và error rate của ứng dụng với CPU usage/throttling, memory working set, OOM events, node pressure, queue và dependency. Sau đó xác định bottleneck nằm ở container, node hay dịch vụ dùng chung, rồi thay đổi requests/limits, cấu hình autoscaling hoặc ứng dụng theo bằng chứng.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes điều phối workload qua trạng thái mong muốn, scheduling, tự phục hồi, autoscaling và quan sát hệ thống. Bài học này tập trung vào hiệu năng giảm do giới hạn CPU, thiếu bộ nhớ hoặc tranh chấp tài nguyên, từ đó xây dựng quy trình chẩn đoán và khôi phục có kiểm soát.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt CPU saturation, CPU throttling, memory pressure và OOM kill.
- Giải thích vai trò của requests, limits, allocatable và scheduler.
- Nhận diện QoS class và ảnh hưởng đến eviction khi node thiếu tài nguyên.
- Phát hiện tranh chấp tài nguyên giữa container, Pod, node và dependency.
- Dùng metrics, Events, kubectl describe và kubectl top để khoanh vùng.
- Đọc CPU throttling, memory working set và node pressure metrics.
- Đánh giá HPA, quota và giới hạn capacity khi xử lý sự cố.
- Chọn biện pháp khắc phục mà không gây quá tải dây chuyền hoặc che giấu bottleneck.

## 1. Nhận diện các dạng suy giảm hiệu năng

Hiệu năng giảm là triệu chứng, không phải nguyên nhân. Cùng một biểu hiện như p95 latency tăng có thể xuất phát từ nhiều lớp:

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| CPU usage chạm limit, latency tăng | CPU quota throttling | CPU throttled periods/time, CPU limit, p95/p99 |
| CPU usage cao trên node, nhiều Pod chậm | Node CPU contention | Node CPU utilization, run queue, Pod distribution |
| Container memory tiến sát limit rồi restart | Container OOM kill | Last state, OOMKilled, memory working set/limit |
| Pod bị Evicted | Kubelet eviction do node pressure | Node MemoryPressure/DiskPressure, Events, eviction signals |
| CPU thấp nhưng request vẫn chậm | Lock, I/O wait, connection pool hoặc dependency | Traces, thread pool, database wait, queue depth |
| Pod Pending dù node còn vẻ như rảnh | Requests không còn vừa allocatable hoặc ràng buộc scheduling | FailedScheduling, node allocated requests, quota |
| Một số Pod chậm hơn Pod khác | Noisy neighbor hoặc phân bố node không đều | Node placement, per-Pod metrics, disk/network contention |
| HPA tăng replica nhưng latency không giảm | Bottleneck ở dependency hoặc shared resource | Database, cache, broker, egress và queue metrics |

Trước khi thay đổi cấu hình, xác định phạm vi: một container, một Pod, một node, một namespace hay toàn cluster. Nếu nhiều workload không liên quan cùng suy giảm trong một khoảng thời gian, hãy ưu tiên kiểm tra node hoặc dependency dùng chung.

## 2. Hiểu requests, limits và allocatable

Kubernetes dùng requests và limits cho các mục tiêu khác nhau.

### CPU request

CPU request là lượng CPU scheduler dùng khi quyết định Pod có thể được đặt lên node nào. Nó cũng là một yếu tố trong phân bổ CPU tương đối khi nhiều container cạnh tranh CPU. Request không phải mức trần; container có thể dùng nhiều CPU hơn request nếu node còn CPU khả dụng và không bị giới hạn bởi limit.

CPU được biểu diễn theo core hoặc millicore:

- 1 tương đương một CPU core.
- 500m tương đương nửa core.
- 100m tương đương một phần mười core.

### CPU limit

CPU limit đặt mức sử dụng tối đa theo cơ chế quota của cgroup. Khi container muốn chạy nhiều hơn quota trong một chu kỳ, kernel có thể throttle tiến trình cho đến chu kỳ tiếp theo. Throttling làm tăng thời gian chờ CPU và có thể làm latency tăng, kể cả khi container không restart.

CPU là tài nguyên có thể chia sẻ theo thời gian. Vì vậy, container vượt request nhưng vẫn dưới limit là điều có thể xảy ra. Khi tổng nhu cầu của các container vượt CPU node, chúng cạnh tranh và latency có thể tăng.

### Memory request

Memory request được scheduler dùng để tính khả năng đặt Pod. Nó cũng tham gia xác định QoS class và thứ tự ưu tiên khi kubelet phải eviction Pod do node pressure. Memory request không phải một giới hạn cứng cho mức sử dụng.

### Memory limit

Memory limit đặt giới hạn cgroup cho container. Khi container vượt giới hạn, kernel có thể OOM kill một hoặc nhiều process trong cgroup. Kubernetes thường ghi nhận container termination reason là OOMKilled; nếu restart policy cho phép, kubelet có thể khởi động lại container.

Khác CPU, memory không được điều tiết theo thời gian theo cùng cách. Một container không thể tiếp tục dùng memory vượt limit vô hạn; nó có thể bị OOM kill.

### Node capacity và allocatable

- **Capacity:** tổng tài nguyên node báo cáo.
- **Allocatable:** phần tài nguyên có thể cấp cho Pod sau khi dành phần cho hệ điều hành, kubelet và thành phần hệ thống.
- **Requests đã được đặt:** tổng requests của Pod scheduler đã đặt trên node.
- **Usage thực tế:** tài nguyên container đang sử dụng tại thời điểm đo.

Scheduler chủ yếu dùng requests và allocatable, không chỉ nhìn usage tức thời. Vì vậy, node có thể có CPU usage thấp nhưng không nhận thêm Pod vì tổng CPU requests đã chiếm hết allocatable. Ngược lại, nếu requests được đặt quá thấp so với usage thực tế, node có thể bị overcommit và xảy ra contention khi tải tăng.

## 3. CPU throttling và CPU saturation

Hai hiện tượng này có liên quan nhưng khác nhau.

**CPU throttling** xảy ra khi container chạm quota CPU limit. Cgroup tạm ngăn container chạy thêm CPU trong phần còn lại của chu kỳ quota. Throttling có thể xuất hiện ngay cả khi node còn CPU nhàn rỗi, vì giới hạn áp dụng cho container.

**CPU saturation** xảy ra khi tổng nhu cầu CPU trên node hoặc trong hệ thống vượt lượng CPU có thể phục vụ. Nhiều process phải chờ CPU; latency tăng và throughput có thể không tăng tương ứng. Container có thể bị cạnh tranh dù không chạm limit riêng.

### Dấu hiệu CPU throttling

- CPU usage thường xuyên chạm gần CPU limit.
- Tỷ lệ CPU periods bị throttled tăng trong thời gian latency tăng.
- p95/p99 tăng nhưng không nhất thiết có container restart.
- Tăng CPU limit trong môi trường thử nghiệm làm latency cải thiện, trong khi node vẫn còn headroom.
- Một số endpoint tính toán nặng bị ảnh hưởng rõ hơn endpoint I/O-bound.

### Dấu hiệu CPU saturation ở node

- Node CPU utilization cao trong thời gian dài.
- Nhiều Pod trên cùng node cùng tăng latency.
- Run queue hoặc CPU pressure của hệ điều hành tăng.
- CPU usage tổng node gần giới hạn khả dụng.
- Thêm Pod vào node không làm tăng throughput; phân bố workload sang node khác có thể cải thiện.

Kubernetes Node condition tiêu chuẩn có Ready, MemoryPressure, DiskPressure và PIDPressure; không có condition CPUPressure tiêu chuẩn. CPU saturation cần được quan sát qua metrics của node và container, không nên tìm một Node condition mang tên CPUPressure.

### CPU request và limit nên được chọn thế nào?

Request nên phản ánh nhu cầu CPU ổn định và được kiểm chứng qua tải đại diện. Limit là chính sách giới hạn mức tiêu thụ tối đa, không nên chọn tùy ý quá sát request nếu ứng dụng cần burst CPU.

Với dịch vụ nhạy latency, CPU limit quá thấp có thể tạo throttling không mong muốn. Một số môi trường chọn không đặt CPU limit cho workload phù hợp, đồng thời kiểm soát capacity bằng requests, quota, node sizing và autoscaling. Đây là quyết định vận hành cần dựa trên khả năng bảo vệ node và mức độ tin cậy giữa workload; không phải lựa chọn mặc định cho mọi namespace.

Không bỏ CPU limit trên toàn cluster khi chưa đánh giá tổng capacity. Nếu workload không được giới hạn và node thiếu CPU, noisy neighbor có thể ảnh hưởng các dịch vụ khác.

## 4. Thiếu memory, OOM kill và node MemoryPressure

Memory issue thường biểu hiện theo một trong hai cách:

1. Container vượt memory limit và bị OOM kill.
2. Node thiếu memory tổng thể; kubelet có thể eviction Pod để bảo vệ node trước khi node mất ổn định.

### Container OOM kill

Các nguyên nhân thường gặp:

- Memory limit thấp hơn working set cần thiết ở tải thực tế.
- Memory leak hoặc cache không có giới hạn.
- Concurrency tăng làm nhiều request giữ buffer/object cùng lúc.
- JVM heap được cấu hình gần bằng limit nhưng còn native memory, thread stack, direct buffer và runtime overhead.
- Sidecar hoặc agent trong cùng Pod dùng memory đáng kể.
- Payload hoặc dataset trong production lớn hơn dữ liệu test.

Khi container bị OOM kill, kiểm tra lastState.terminated.reason, exit code, timestamp, Pod Events và memory time series. Exit code 137 thường biểu thị SIGKILL nhưng không tự chứng minh đó là OOM; có thể có thao tác kill hoặc force termination khác.

### Node MemoryPressure và eviction

Node MemoryPressure xuất hiện khi memory khả dụng của node xuống dưới eviction threshold mà kubelet theo dõi. Kubelet có thể eviction Pod dựa trên mức ưu tiên và mức sử dụng so với requests. Pod bị eviction có thể được controller tạo lại trên node khác nếu còn capacity.

Dấu hiệu:

- Node condition MemoryPressure=True.
- Events có reason liên quan eviction.
- Pod phase/reason hiển thị Failed hoặc Evicted.
- Nhiều Pod trên cùng node bị ảnh hưởng trong một khoảng thời gian.
- System daemon, kubelet hoặc runtime cũng có thể chịu áp lực.

Container OOM kill và kubelet eviction không phải cùng một cơ chế. OOM kill thường thể hiện container termination OOMKilled; eviction là hành động kubelet loại Pod khỏi node do áp lực tài nguyên. Cần đọc reason và Events để phân biệt.

### Working set, RSS và page cache

Memory usage có nhiều cách đo. Working set thường được dùng để ước lượng phần memory container đang tích cực sử dụng; RSS thể hiện resident pages; page cache có thể được reclaim tùy tình huống. Không nên so sánh một metric working set với một giới hạn hoặc số liệu khác mà không hiểu cách collector tính.

Theo dõi memory theo thời gian để tìm:

- Mức nền sau startup.
- Mức tăng theo số request/concurrency.
- Peak trong batch hoặc GC.
- Xu hướng tăng dần khi tải ổn định.
- Mức giảm sau khi traffic giảm.

Nếu memory không trở về mức nền sau khi tải giảm, điều tra leak, cache retention, object lifecycle và connection/buffer chưa được giải phóng.

## 5. QoS class và eviction

Kubernetes gán QoS class cho Pod dựa trên requests và limits của container theo quy tắc QoS tiêu chuẩn:

| QoS class | Điều kiện khái quát | Hành vi khi node thiếu tài nguyên |
|---|---|---|
| Guaranteed | Mỗi container có CPU và memory request/limit, mỗi cặp request bằng limit và khác 0 | Thường được bảo vệ lâu hơn trong thứ tự eviction |
| Burstable | Không đạt Guaranteed nhưng có ít nhất một request hoặc limit | Mức ưu tiên phụ thuộc usage so với request và Pod priority |
| BestEffort | Không container nào khai báo CPU hoặc memory request/limit | Thường là nhóm dễ bị eviction đầu tiên |

QoS không phải bảo đảm tuyệt đối rằng Pod Guaranteed sẽ không bao giờ bị kết thúc. Node-level OOM, system-critical process, priority và điều kiện thực tế vẫn có thể ảnh hưởng. Pod priority và QoS là hai khái niệm riêng; cần xem cả hai khi phân tích eviction.

Khi kubelet xếp thứ tự eviction do resource pressure, nó còn xét Pod có đang dùng vượt requests hay không, Pod Priority và mức sử dụng tương đối so với requests. Vì vậy, không nên dự đoán kết quả chỉ từ nhãn QoS; hãy kiểm tra requests, usage, priority và Events tại thời điểm eviction.

Pod có nhiều container, gồm sidecar và init container, nên cần kiểm tra cấu hình tài nguyên của toàn Pod. Một sidecar thiếu request/limit có thể làm Pod không đạt QoS class dự kiến.

Lệnh xem QoS và node:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{.status.qosClass}{"\n"}'
kubectl describe node <node-name>
kubectl get nodes
~~~

## 6. Tranh chấp tài nguyên ngoài CPU và memory

Một Pod có thể chậm dù CPU và memory còn thấp vì nó đang chờ tài nguyên khác.

### Disk và storage I/O

Các workload có thể tranh chấp:

- IOPS hoặc throughput của disk.
- Latency của network-attached storage.
- I/O queue depth và filesystem metadata operations.
- Ephemeral storage của node.
- Image pull và log write cùng lúc.

Storage I/O chậm có thể làm database query, file read/write hoặc startup kéo dài. Nếu volume backend dùng chung nhiều workload, tăng replica có thể làm I/O contention nặng hơn.

Theo dõi volume latency/IOPS/throughput ở backend, filesystem usage, inode, disk await/queue và CSI operation errors. Kubernetes kubectl top không cung cấp đầy đủ các chỉ số I/O này.

### Network và conntrack

Network contention có thể xuất hiện dưới dạng packet drop, retransmission, bandwidth cap, conntrack exhaustion hoặc egress bottleneck. Pod có thể dùng CPU thấp nhưng chờ network lâu.

Theo dõi node NIC throughput, packet errors/drops, retransmission, CNI metrics, connection count và NAT/SNAT capacity. Kiểm tra xem chỉ một node, một zone hay mọi Pod đều bị ảnh hưởng.

### Connection pool, thread pool và queue

Ứng dụng có thể tự giới hạn concurrency:

- Database connection pool hết connection.
- Thread pool hoặc event loop queue bị nghẽn.
- Worker concurrency thấp hơn arrival rate.
- Lock contention làm nhiều request chờ nhau.
- Message consumer xử lý chậm hơn tốc độ enqueue.

Trong các trường hợp này, tăng CPU limit hoặc replica có thể không giúp. Cần theo dõi active/idle connections, pool wait time, queue depth, oldest message age, lock wait và trace span của dependency.

### Noisy neighbor

Noisy neighbor là workload dùng chung hạ tầng gây ảnh hưởng đến workload khác. Ví dụ batch job CPU-intensive chạy trên cùng node với API latency-sensitive; hoặc một tenant tạo nhiều disk I/O làm database Pod chậm.

Biện pháp giảm ảnh hưởng gồm:

- Requests hợp lý để scheduler phân bổ capacity.
- Limits phù hợp với chính sách isolation.
- Node pool riêng cho workload có profile tài nguyên khác biệt.
- Taints/tolerations, affinity và topology spread khi cần phân tách.
- ResourceQuota và LimitRange để kiểm soát namespace.
- Điều chỉnh lịch chạy batch, concurrency và priority.
- Quan sát per-node và per-tenant để xác định nguồn contention.

## 7. Ví dụ cấu hình requests và limits

Ví dụ Deployment cho API có CPU burst vừa phải và memory được giới hạn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 1Gi
~~~

Trong ví dụ:

- Scheduler tính mỗi Pod cần ít nhất 500m CPU và 512Mi memory theo requests.
- Container có thể dùng CPU vượt 500m nếu node còn capacity, tối đa theo limit 2 CPU.
- Container có thể dùng memory vượt request 512Mi, nhưng khi chạm limit 1Gi có thể bị OOM kill.
- Nếu ba Pod cùng được đặt trên node nhỏ, cần tính cả requests của workload khác và allocatable.

Các giá trị chỉ để minh họa. Hãy lấy số liệu từ baseline và tải peak trước khi đặt requests/limits production. Cũng cần khai báo tài nguyên cho sidecar và init container theo đúng vai trò của chúng.

### ResourceQuota và LimitRange

ResourceQuota có thể giới hạn tổng requests/limits trong namespace. LimitRange có thể đặt default request/limit hoặc min/max cho container. Một Pod bị admission từ chối do quota/limit range sẽ không phải CPU throttling hay OOM; kiểm tra API error và Events.

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: shop-compute
  namespace: shop
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "50"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: shop
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
~~~

Default trong LimitRange giúp tránh container không khai báo tài nguyên, nhưng default không nhất thiết phù hợp với mọi workload. Cần phân loại ứng dụng và kiểm tra quota còn lại trước khi rollout hoặc scale.

## 8. Quan sát CPU, memory và node bằng kubectl

Bắt đầu bằng trạng thái workload và usage gần thời điểm hiện tại:

~~~bash
kubectl get pods -n shop -o wide
kubectl top pods -n shop --containers
kubectl top nodes
kubectl describe pod <pod-name> -n shop
kubectl describe node <node-name>
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

kubectl top cần Metrics Server và thường cung cấp usage gần thời điểm hiện tại, không phải lịch sử đầy đủ hoặc peak chính xác. Dùng Prometheus-compatible monitoring hoặc hệ thống telemetry tương đương để phân tích xu hướng và tương quan theo thời gian.

Kiểm tra requests/limits của Pod:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .spec.containers[*]}{.name}{" requests="}{.resources.requests}{" limits="}{.resources.limits}{"\n"}{end}'
~~~

Kiểm tra quota và LimitRange:

~~~bash
kubectl describe resourcequota -n shop
kubectl describe limitrange -n shop
~~~

Kiểm tra trạng thái container và OOM:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" finished="}{.lastState.terminated.finishedAt}{"\n"}{end}'
~~~

Kiểm tra node condition:

~~~bash
kubectl get node <node-name> \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{"\n"}{end}'
~~~

## 9. Metrics và PromQL để tìm bottleneck

Metric cụ thể phụ thuộc kubelet/cAdvisor, runtime, exporter và phiên bản. Các ví dụ sau dùng tên metric thường gặp trong môi trường Prometheus có scrape cAdvisor; cần kiểm tra endpoint thực tế trước khi dùng trong alert production.

### CPU usage theo container

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{
    namespace="shop",
    container!="",
    container!="POD"
  }[5m])
)
~~~

Kết quả có đơn vị gần tương đương số CPU core đang dùng. So sánh với CPU request và limit để xem container có đang tiến sát quota hay không.

### Tỷ lệ CPU periods bị throttled

~~~promql
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="shop",
    container!="",
    container!="POD"
  }[5m])
)
/
clamp_min(
  sum by (namespace, pod, container) (
    rate(container_cpu_cfs_periods_total{
      namespace="shop",
      container!="",
      container!="POD"
    }[5m])
  ),
  1
)
~~~

Đây là tỷ lệ chu kỳ CPU có throttling, không phải tỷ lệ CPU time bị mất. Đọc cùng CPU usage, CPU limit, latency và node saturation. Một tỷ lệ throttled cao trong thời gian ngắn không nhất thiết là sự cố nếu SLO vẫn đạt.

### Memory working set so với limit

~~~promql
container_memory_working_set_bytes{
  namespace="shop",
  container!="",
  container!="POD"
}
/
container_spec_memory_limit_bytes{
  namespace="shop",
  container!="",
  container!="POD"
}
~~~

Truy vấn này cần xử lý các series không có memory limit hoặc limit bằng 0 trước khi dùng trong dashboard/alert. Working set là một cách đo usage; hãy đối chiếu với OOM events, RSS, cache và memory pressure của node.

### Memory khả dụng trên node

~~~promql
1 -
(
  node_memory_MemAvailable_bytes
  /
  node_memory_MemTotal_bytes
)
~~~

Đây là ước lượng phần memory không còn available theo số liệu kernel, không phải trực tiếp Node condition MemoryPressure. Đối chiếu với kubelet eviction signals, node condition và container working set.

### Node CPU utilization

~~~promql
1 -
avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
~~~

Truy vấn giả định node exporter scrape các CPU mode và cần xác minh label instance phù hợp môi trường. Dùng để quan sát xu hướng CPU node, kết hợp run queue, per-core utilization và CPU throttling.

Không gộp percentile hoặc rate theo cách làm mất nhãn quan trọng. Dashboard nên cho phép lọc theo cluster, node, namespace, Pod và container; khi alert, đính kèm workload owner và runbook.

## 10. HPA và autoscaling có giải quyết được sự cố không?

HPA thay đổi số replica dựa trên metric. Với CPU utilization, HPA tính utilization so với CPU request. Nếu container không có CPU request phù hợp, CPU utilization có thể không xác định và HPA không tính được metric như mong đợi.

HPA hữu ích khi workload stateless có thể scale ngang và bottleneck nằm ở chính workload. Nhưng HPA không tự giải quyết:

- Database đã hết connection hoặc CPU.
- Shared cache/backend bị saturation.
- CPU limit quá thấp trên từng Pod.
- Node không còn capacity và node autoscaler chưa kịp cấp node.
- Workload không thể xử lý song song do lock hoặc state cục bộ.
- Queue consumer bị giới hạn bởi một partition hoặc downstream rate limit.

Khi HPA tăng replica, tổng request đến dependency có thể tăng theo. Nếu database là bottleneck, scale-out API có thể làm database quá tải hơn. Hãy theo dõi cả application và dependency.

### Ví dụ HPA CPU utilization

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

Mục tiêu 65% là ví dụ. Cần thử tải để tìm điểm scale phù hợp và quan sát thời gian từ lúc metric vượt target đến khi Pod mới Ready. Nếu workload bị giới hạn CPU và latency tăng trước khi HPA kịp scale, có thể cần headroom, metric khác hoặc tối ưu startup.

## 11. Quy trình chẩn đoán theo lớp

Khi hiệu năng suy giảm, đi theo thứ tự để xác định bottleneck:

1. **Xác định ảnh hưởng:** endpoint/queue nào chậm, p95/p99 và error rate thay đổi từ lúc nào?
2. **So sánh phạm vi:** một Pod, một node, một namespace hay toàn cluster?
3. **Kiểm tra CPU container:** usage so với request/limit, throttled periods và CPU time.
4. **Kiểm tra CPU node:** utilization, run queue, per-core imbalance và workload cùng node.
5. **Kiểm tra memory:** working set/limit, OOMKilled, restart và node MemoryPressure.
6. **Kiểm tra scheduling:** Pending Pod, allocatable, requests đã đặt, quota và placement constraints.
7. **Kiểm tra tài nguyên khác:** disk I/O, network drop, ephemeral storage, connection pool và queue.
8. **Liên kết traces/logs:** tìm span chậm, lock wait, query latency và dependency timeout.
9. **Thay đổi có mục tiêu:** điều chỉnh limit/request, tối ưu app, scale hoặc chuyển workload theo bằng chứng.
10. **Xác minh:** SLI trở lại bình thường, không tăng OOM/throttling hoặc làm dependency khác suy giảm.

~~~mermaid
flowchart TD
    A[Latency / throughput degradation] --> B[Scope: Pod, node, namespace or cluster]
    B --> C{CPU issue?}
    C -->|Throttling| D[Check container CPU limit and throttled periods]
    C -->|Node saturation| E[Check node CPU and noisy neighbors]
    C -->|No| F{Memory issue?}
    F -->|Container OOM| G[Check working set, limit and OOM reason]
    F -->|Node pressure| H[Check MemoryPressure and eviction events]
    F -->|No| I[Check I/O, network, pools and dependencies]
    D --> J[Apply targeted mitigation]
    E --> J
    G --> J
    H --> J
    I --> J
    J --> K[Verify SLI, resource headroom and dependency health]
~~~

### Ma trận triệu chứng

| Triệu chứng | Nghi vấn đầu tiên | Kiểm tra tiếp theo |
|---|---|---|
| CPU usage sát limit và throttling tăng | CPU limit thấp | Container CPU usage/limit, p95/p99, thử limit khác trong test |
| Nhiều Pod cùng node chậm | Node saturation/noisy neighbor | Node CPU, Pod placement, run queue và per-Pod usage |
| Container restart với OOMKilled | Memory limit không đủ hoặc leak | Working set peak, memory limit, heap/native memory |
| Pod bị Evicted | Node pressure | Node conditions, eviction Events và usage so với requests |
| Pod Pending do Insufficient cpu | Requests vượt allocatable còn lại | Node allocated requests, quota và node autoscaler |
| CPU thấp nhưng latency cao | I/O hoặc dependency wait | Trace, DB connection pool, disk/network latency |
| HPA tăng Pod nhưng latency tiếp tục tăng | Shared dependency saturation | DB/cache/broker capacity và request fan-out |
| Một namespace không tạo thêm Pod | ResourceQuota/LimitRange | Quota usage, admission message và Events |

## 12. Biện pháp khắc phục

### Khi CPU throttling

- Xác nhận throttling trùng thời gian với latency degradation.
- Tối ưu code path CPU-intensive, serialization, compression hoặc thuật toán.
- Điều chỉnh CPU request để scheduler đặt workload trên node đủ capacity.
- Tăng CPU limit nếu node có headroom và chính sách isolation cho phép.
- Cân nhắc bỏ CPU limit cho workload latency-sensitive chỉ khi có capacity control, quota và guardrail phù hợp.
- Tăng replica nếu ứng dụng scale ngang tốt và dependency còn capacity.
- Dùng node pool phù hợp nếu workload có nhu cầu CPU cao, ổn định.

### Khi OOMKilled hoặc memory pressure

- Kiểm tra peak working set và thành phần memory ngoài heap/cache.
- Tăng memory limit nếu ứng dụng thực sự cần và node còn capacity.
- Tăng memory request để scheduler tính đúng nhu cầu và giảm overcommit.
- Giới hạn cache, buffer, concurrency và batch size.
- Tìm memory leak hoặc object không được giải phóng.
- Phân tách sidecar/agent có footprint lớn nếu phù hợp.
- Nếu node MemoryPressure, bổ sung node capacity hoặc di chuyển workload theo kế hoạch; không chỉ tăng limit đồng loạt.

### Khi tranh chấp tài nguyên

- Xác định Pod hoặc dependency tạo tải nền.
- Dùng node affinity, taints/tolerations hoặc node pool riêng cho workload cần isolation.
- Điều chỉnh lịch batch và concurrency.
- Giới hạn queue, connection pool và retry để tránh khuếch đại tải.
- Kiểm tra storage/network backend có dùng chung capacity hay không.
- Dùng ResourceQuota/LimitRange để tránh một namespace tiêu thụ quá mức.

### Khi thiếu capacity cluster

- Kiểm tra node autoscaler, cloud quota, node group max và subnet IP.
- Tăng node pool hoặc đổi instance type nếu cần.
- Kiểm tra Pod requests có khai báo sát nhu cầu thực tế không.
- Kiểm tra affinity, taint, topology spread và PVC zone constraints.
- Duy trì headroom cho rollout, node maintenance và burst traffic.

Không áp dụng cùng một thay đổi cho mọi workload. Tăng limit có thể giúp một container nhưng làm node thiếu memory/CPU cho workload khác. Tăng replica có thể giảm CPU mỗi Pod nhưng làm shared database hoặc network quá tải.

## 13. Xác minh sau khi khắc phục

Sau thay đổi, kiểm tra cả ứng dụng và hạ tầng:

- p50/p95/p99 latency và error rate trở lại SLO.
- Throughput tăng hoặc giữ ổn định theo offered load.
- CPU throttling giảm; CPU usage không gây node saturation.
- Memory working set có headroom; không phát sinh OOM mới.
- Node không có MemoryPressure hoặc eviction bất thường.
- Pod mới schedule được; không có FailedScheduling kéo dài.
- HPA không dao động liên tục và dependency không bị quá tải.
- Queue depth/age giảm, connection pool có đủ headroom.
- Các workload khác trên cùng node/cluster không bị ảnh hưởng.

Giữ khoảng quan sát đủ dài để bao phủ peak traffic hoặc batch cycle liên quan. Một lần kubectl top sau thay đổi không đủ để kết luận sự cố đã được giải quyết.

## 14. Những lỗi thường gặp khi xử lý

**Tăng CPU limit mà không xem node capacity.** Container có thể giảm throttling nhưng node và workload khác có thể bị contention nặng hơn.

**Tăng memory limit mà không tăng requests.** Scheduler vẫn có thể đặt quá nhiều Pod dựa trên request thấp, dẫn đến node overcommit và MemoryPressure.

**Coi CPU request là giới hạn cứng.** Container có thể dùng hơn request khi còn CPU; limit mới là mức trần quota.

**Coi memory request là lượng memory tối đa.** Container có thể dùng hơn request đến khi gặp limit hoặc node pressure.

**Dùng kubectl top như dữ liệu lịch sử.** Đây là số liệu gần hiện tại; cần time series để tìm peak và tương quan với latency.

**Kết luận exit 137 luôn là OOM.** Cần xác minh OOMKilled, Events và node logs.

**Tăng HPA replica để sửa mọi bottleneck.** HPA không tự mở rộng database, storage hay external API; scale-out có thể làm dependency quá tải.

**Bỏ CPU limit trên mọi workload.** Cần đánh giá trust boundary, noisy neighbor và capacity trước khi thay chính sách.

**Chỉ nhìn Pod Running.** Pod có thể Running nhưng CPU throttled, memory gần limit hoặc request bị chậm vì dependency.

## 15. Checklist xử lý sự cố

1. Ghi nhận thời điểm bắt đầu và SLI bị ảnh hưởng.
2. Xác định phạm vi Pod/node/namespace/cluster.
3. So sánh CPU usage với request/limit và kiểm tra throttling.
4. Kiểm tra node CPU saturation và workload cùng node.
5. So sánh memory working set với limit và tìm OOMKilled.
6. Kiểm tra Node MemoryPressure, eviction Events và allocatable.
7. Xem requests đã đặt, quota, LimitRange và Pod Pending.
8. Kiểm tra disk I/O, network, connection pool, queue và dependency.
9. Chọn một biện pháp có mục tiêu, đánh giá side effect trước khi rollout.
10. Theo dõi SLI, headroom và các workload dùng chung sau khắc phục.

## 16. Nguyên tắc vận hành

- **Đo trước khi chỉnh:** liên kết latency/error với CPU, memory, node và dependency metrics.
- **Hiểu rõ requests và limits:** requests phục vụ scheduling/QoS; limits đặt giới hạn tiêu thụ.
- **Phân biệt throttling và saturation:** container có thể bị quota dù node còn CPU, hoặc bị contention do node bận.
- **Theo dõi memory theo thời gian:** working set, peak, OOM và node pressure cho biết các dạng lỗi khác nhau.
- **Đặt requests sát nhu cầu:** tránh overcommit quá mức và tránh giữ capacity ảo.
- **Chọn limit theo chính sách:** bảo vệ workload khác nhưng không tạo throttling hoặc OOM không cần thiết.
- **Dùng QoS và quota có chủ đích:** kiểm soát eviction risk và giới hạn mức tiêu thụ theo namespace.
- **Quan sát dependency:** database, cache, storage, network và queue có thể là bottleneck thật.
- **Scale theo bottleneck:** chỉ tăng Pod/node khi ứng dụng và dependency có thể tận dụng capacity mới.
- **Xác minh toàn hệ thống:** SLO, headroom và sức khỏe workload dùng chung phải ổn định sau thay đổi.

Hiệu năng giảm do CPU limit, thiếu memory hoặc tranh chấp tài nguyên cần được phân tích ở cả cấp container, node và dependency. CPU request quyết định cách scheduler tính capacity, CPU limit có thể gây throttling, còn memory limit có thể dẫn đến OOM kill. Khi kết hợp resource metrics với latency, Events, QoS và trạng thái node, người vận hành có thể xác định đúng bottleneck, chọn mức requests/limits phù hợp và khôi phục dịch vụ mà không chuyển áp lực sang workload khác.
