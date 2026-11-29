# Overcommit, tài nguyên dành cho hệ thống và mức độ rủi ro

Một node Kubernetes có 8 vCPU và 32 GiB RAM. Bạn triển khai nhiều Pod, mỗi container khai báo `cpu request: 100m` nhưng có thể cần tới `cpu limit: 1` lúc traffic tăng. Scheduler chấp nhận tất cả Pod vì tổng **requests** còn nằm trong giới hạn, song node không thể cung cấp mức CPU limit của mọi container cùng lúc. Nếu các container cũng có **memory limit cao hơn memory request**, nhiều đợt tăng memory đồng thời có thể tạo `MemoryPressure`, eviction hoặc `OOMKilled`. Trong khi đó, kubelet, container runtime, hệ điều hành và các node agent vẫn phải có tài nguyên để giữ cluster hoạt động.

Đó là **overcommit**: mức tài nguyên workload *có thể sử dụng hoặc đòi hỏi khi peak* lớn hơn năng lực vật lý hoặc ngân sách cấp cho Pods. Nó giúp dùng phần capacity đang nhàn rỗi nhưng tạo rủi ro khi các workload cùng tăng tải.

Bài học thuộc chương **Tài nguyên tính toán** của module Kubernetes: từ Pod/Deployment và scheduler đến DaemonSet, autoscaling, giám sát và khắc phục sự cố workload theo trạng thái mong muốn. Sau bài học, bạn có thể:

- Phân biệt `Node.status.capacity`, `Node.status.allocatable`, requests, limits và usage thực tế.
- Giải thích `kubeReserved`, `systemReserved`, `evictionHard` và chi phí tài nguyên của hệ thống node.
- Tính, diễn giải đúng tỷ lệ CPU/memory overcommit và dự trù headroom.
- Phân biệt CPU throttling/contension, memory OOM, node-pressure eviction và scheduler `FailedScheduling`.
- Hiểu QoS `Guaranteed`, `Burstable`, `BestEffort` cùng tác động của priority/preemption.
- Kết hợp requests của DaemonSet, init containers, Pod overhead, ephemeral storage, quotas và autoscaling.
- Thực hành quan sát cluster và thử một Pod không thể schedule **mà không cố tạo tải làm cạn tài nguyên**.

> **Tư duy cốt lõi:** scheduler chủ yếu kiểm tra **requests** khi quyết định đặt Pod; còn khả năng vận hành ổn định tùy vào **limits, usage đồng thời, Linux/kernel, kubelet, tài nguyên hệ thống và đặc tính ứng dụng**. Đặt Pod thành công không có nghĩa tất cả container có thể đồng thời dùng hết limits.

## 1. Bốn lớp tài nguyên phải tách riêng

~~~mermaid
flowchart TD
    HW["Node capacity"] --> RES["Dự trữ hệ thống và ngưỡng eviction"]
    RES --> ALLOC["Node Allocatable"]
    ALLOC --> REQ["Scheduler kiểm tra Pod requests"]
    REQ --> BIND["Pod được bind với node"]
    BIND --> RUN["Kubelet và runtime chạy container"]
    RUN --> USAGE["CPU/memory usage thực tế"]
    RUN --> LIMIT["CPU quota / memory limit nếu có"]
    USAGE --> RISK["CPU contention / OOM / node eviction"]
~~~

| Khái niệm | Trường hoặc nguồn | Ý nghĩa | Không được hiểu là |
| --- | --- | --- | --- |
| Capacity | `Node.status.capacity` | Năng lực tài nguyên node báo với Kubernetes | Toàn bộ phần có thể cấp cho Pod |
| Allocatable | `Node.status.allocatable` | Ngân sách Pod scheduling sau các khoản dự trữ có liên quan | Bộ nhớ trống realtime |
| Request | `containers[].resources.requests` | Đầu vào scheduling và một số cơ chế phân bổ tài nguyên | Giới hạn tối đa CPU/memory process dùng |
| Limit | `containers[].resources.limits` | Giới hạn usage được hệ thống thực thi theo từng resource | Tổng tài nguyên đã bảo đảm có đủ trên node |
| Usage | Metrics node/container | Tài nguyên đang dùng theo thời gian | Nhu cầu đỉnh trong mọi giờ/tuần |
| System reservation | Kubelet/node configuration | Phần dành cho kubelet, runtime, OS, daemons | Một cơ chế tự động cách ly cứng mọi system process |

### 1.1. CPU và memory không giống nhau

`cpu: 1` là một CPU unit, thường tương đương một logical core/vCPU theo cách Kubernetes báo; `cpu: 500m` là nửa CPU, `100m` là 0,1 CPU. CPU có thể chia theo thời gian: khi nhiều container cùng cần chạy, các process phải chia lượt xử lý và có thể bị throttling.

Memory dùng `Mi` và `Gi` (hệ nhị phân); `1Gi = 1024Mi`. Ký hiệu `M`/`G` là đơn vị thập phân và không hoàn toàn tương đương `Mi`/`Gi`. Đặc biệt **`memory: 400m` không phải 400 MiB**: hậu tố `m` là milli-unit, một lỗi cấu hình dễ gây hậu quả.

Memory phải có khả năng chứa working set tại cùng thời điểm; khi nhiều tiến trình giữ dữ liệu đồng thời vượt khả năng vật lý, node phải reclaim, swap nếu được hỗ trợ, hoặc tiến tới OOM/eviction. Vì vậy không thể bê mức overcommit CPU sang memory mà không đánh giá peak.

## 2. Requests và limits chi phối scheduling, execution thế nào?

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: web-resource-demo
spec:
  containers:
    - name: web
      image: docker.io/library/nginx:stable-alpine
      resources:
        requests:
          cpu: "200m"
          memory: "128Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
~~~

Trong manifest này:

1. Scheduler thường tính **200m CPU và 128Mi memory** vào ngân sách request của node.
2. Container có thể dùng CPU vượt request khi tài nguyên rảnh, nhưng `cpu limit: 1` thường được enforce bằng CPU quota/cgroup.
3. Memory có thể vượt 128Mi request; chạm vượt ngưỡng limit 512Mi có thể gây container OOM kill.
4. Nếu có 10 Pod giống nhau, tổng requests bằng **2 CPU và 1.25Gi memory**, trong khi tổng limits bằng **10 CPU và 5Gi**. Scheduler **không cần xác nhận có 10 CPU/5Gi còn rảnh** mới đặt chúng.

### 2.1. Request không phải RAM “khóa riêng” cho process

Request là đơn vị dự trù lúc lập lịch và là tín hiệu quan trọng cho cgroup/eviction, nhưng **không đồng nghĩa mỗi Pod đã nhận một phần RAM vật lý được cách ly tuyệt đối**. Node vẫn có thể thiếu memory nếu các Pod đồng thời dùng vượt requests hoặc hệ thống node dùng quá khả năng dự trữ.

### 2.2. Limit không phải tài nguyên đã được đặt chỗ

~~~text
Node Allocatable CPU:   4 CPU
Tổng Pod CPU requests:  3 CPU
Tổng Pod CPU limits:   12 CPU

Pod có thể được scheduler nhận theo requests.
Nhưng khi mọi Pod cùng cần 12 CPU, node không biến thành máy 12 CPU.
~~~

Đối với memory cũng vậy: tổng memory limits lớn hơn allocatable **không tạo lỗi tức thời** nếu usage thấp, nhưng tạo nguy cơ khi peak đồng thời.

### 2.3. Bẫy request mặc định

Nếu bạn khai báo `limits.cpu` hoặc `limits.memory` mà bỏ `requests` tương ứng, Kubernetes có thể mặc định **request bằng limit** khi không có cơ chế admission đã chèn request khác. Namespace `LimitRange` cũng có thể đặt `defaultRequest` và `default`.

Do đó, không kết luận một container chỉ ghi `limits.cpu: 2` có CPU request bằng 0. Đọc PodSpec sau admission:

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.resources.requests.cpu}{"\t"}{.resources.limits.cpu}{"\t"}{.resources.requests.memory}{"\t"}{.resources.limits.memory}{"\n"}{end}'
~~~

## 3. Node Capacity, Node Allocatable và khoản tài nguyên dự trữ

Node cần CPU, RAM và storage cho kubelet, runtime, các daemon hệ điều hành, CNI/CSI, log collection và hoạt động bình thường khi image pull hoặc workload churn. Kubernetes phân biệt **capacity** với **allocatable** để hạn chế tình trạng scheduler dùng toàn bộ tài nguyên vật lý cho Pod.

| Khoản | Dùng để làm gì? | Điểm dễ nhầm |
| --- | --- | --- |
| **kubeReserved** | Dự trù cho các thành phần Kubernetes cấp node như kubelet và container runtime | Cần sizing theo loại node, số Pod và tải node agents |
| **systemReserved** | Dự trù cho OS/system daemons chạy ngoài Pod | Thiếu dự trữ có thể khiến kubelet/node thiếu khả năng phản ứng |
| **evictionHard** | Ngưỡng để kubelet bắt đầu xử lý pressure và evict khi phù hợp | Ngưỡng memory hard có thể ảnh hưởng cách tính allocatable |
| **DaemonSet Pods** | CNI, logging, metrics, CSI node agents chạy dưới dạng Pods | Requests của chúng nằm trong ngân sách Pod Allocatable qua scheduler |
| **Pod overhead** | Chi phí sandbox/runtime được khai báo qua RuntimeClass trong những trường hợp hỗ trợ | Có thể tăng effective request của Pod |

### 3.1. Công thức minh họa

\[
\text{Node Allocatable} \approx \text{Capacity}
 - \text{kubeReserved} - \text{systemReserved}
 - \text{eviction reservation (nếu áp dụng)}
\]

Ví dụ một node giả định:

| Tài nguyên | CPU | Memory |
| --- | ---: | ---: |
| Capacity | 8 CPU | 32Gi |
| kubeReserved | 500m | 1Gi |
| systemReserved | 500m | 1Gi |
| Hard eviction reserve cho ví dụ | — | 512Mi |
| **Allocatable gần đúng** | **7 CPU** | **29.5Gi** |

Memory: `32Gi − 1Gi − 1Gi − 0.5Gi = 29.5Gi`. Đây là phép tính để hiểu cơ chế; **`Node.status.allocatable` thực tế mới là số mà scheduler đọc**, có thể khác do cấu hình/phiên bản/nhà cung cấp.

### 3.2. Một phần KubeletConfiguration, không phải manifest apply

~~~yaml
# CHỈ MINH HỌA, KHÔNG áp dụng trực tiếp lên node đang dùng.
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
kubeReserved:
  cpu: "500m"
  memory: "1Gi"
  ephemeral-storage: "1Gi"
systemReserved:
  cpu: "500m"
  memory: "1Gi"
  ephemeral-storage: "1Gi"
evictionHard:
  memory.available: "512Mi"
  nodefs.available: "10%"
  imagefs.available: "15%"
~~~

Thay `evictionHard` có thể tương tác với các giá trị mặc định và cách merge của kubelet ở từng phiên bản. Không copy đoạn rút gọn lên production hoặc tự sửa cấu hình kubelet nếu platform managed không cho phép. **Reservation không tự cô lập mọi process host**: khả năng enforce còn phụ thuộc `enforceNodeAllocatable` và cấu hình cgroup dành cho kube/system daemons.

### 3.3. Đọc Capacity/Allocatable từ cluster

~~~bash
kubectl get nodes \
  -o custom-columns='NODE:.metadata.name,CPU_CAP:.status.capacity.cpu,CPU_ALLOC:.status.allocatable.cpu,MEM_CAP:.status.capacity.memory,MEM_ALLOC:.status.allocatable.memory'

kubectl describe node <NODE_NAME>
~~~

`kubectl describe node` có các phần **Capacity**, **Allocatable** và **Allocated resources**. Phần Allocated resources hiển thị requests/limits theo Pod đang được tính trên node, **không phải CPU/memory usage realtime**.

Nếu bạn thấy `Allocated resources` ghi CPU requests là 70% allocatable, không được suy 30% còn lại là CPU luôn rảnh; workload có thể dùng CPU cao hơn requests. Với memory, khoảng allocatable trừ requests cũng không phải free RAM.

### 3.4. Đừng đếm kép DaemonSet

Các Pod của log agent hoặc CNI đã có requests và được scheduler tính vào ngân sách Pod. Nếu bạn tự trừ requests của DaemonSet khỏi allocatable khi lập bảng **và** tiếp tục trừ chúng lần nữa từ `Allocated resources`, kết quả headroom sẽ sai. Chỉ tạo thêm buffer độc lập khi bạn chủ ý dự phòng usage có thể vượt request, ghi rõ cách tính.

## 4. Tính CPU/memory overcommit theo đúng mẫu số

Từ “overcommit ratio” có thể chỉ nhiều tỷ lệ. Luôn nêu rõ bạn đang so sánh **tổng requests**, **tổng limits** hay **usage** với **allocatable**.

\[
\text{CPU request ratio} =
\frac{\sum \text{Pod CPU requests}}{\text{Node CPU Allocatable}}
\]

\[
\text{CPU limit ratio} =
\frac{\sum \text{Pod CPU limits}}{\text{Node CPU Allocatable}}
\]

\[
\text{Memory request ratio} =
\frac{\sum \text{Pod memory requests}}{\text{Node memory Allocatable}}
\]

\[
\text{Memory limit ratio} =
\frac{\sum \text{Pod memory limits}}{\text{Node memory Allocatable}}
\]

**Quan trọng:** tỷ lệ tổng limits **không thể xem là trần hữu hạn** nếu có container không đặt limit. Đừng âm thầm coi limit vắng mặt là 0. Effective Pod requests phải xét init containers, restartable sidecars và Pod overhead khi có.

### 4.1. Ví dụ tính tay

Giả định node có `7 CPU` và `29.5Gi` allocatable:

| Chỉ số | CPU | Memory |
| --- | ---: | ---: |
| Allocatable | 7 CPU | 29.5Gi |
| Tổng requests | 6 CPU | 25Gi |
| Tổng limits | 12 CPU | 40Gi |
| Requests / Allocatable | 85.7% | 84.7% |
| Limits / Allocatable | 171.4% | 135.6% |

Điều này cho biết:

- Các requests có thể nằm trong ngân sách scheduler, nếu affinity, taints, topology, port, PV và quota cũng thỏa.
- CPU limits 12 CPU không có nghĩa node cung cấp được 12 CPU cùng lúc; nhiều process tranh chấp CPU sẽ chờ hoặc bị throttling.
- Memory limits 40Gi vượt ngân sách 29.5Gi; nếu nhiều container cùng sử dụng memory cao, rủi ro OOM/eviction lớn. Tuy nhiên, **không thể kết luận node chắc chắn OOM** chỉ vì limits vượt allocatable; phải đo usage.
- Một container có thể bị OOMKilled do **limit của chính nó** ngay cả khi node chưa hết memory.

### 4.2. Không có ngưỡng overcommit phổ quát

Mức overcommit an toàn phụ thuộc workload và SLO:

- CPU peak của các Pod có trùng thời gian không?
- Memory working set có ổn định hay tăng mạnh theo batch/GC/cache?
- Node autoscaler có kịp bổ sung tài nguyên khi traffic tăng?
- Load có thể dồn lên các node còn lại khi một node hỏng?
- Workload có bắt buộc chạy một vùng/node hoặc cùng PV không?
- Một agent hệ thống bị thiếu tài nguyên có làm node NotReady?

Không dùng câu “CPU overcommit 2:1 luôn an toàn” hoặc “memory 1.2:1 luôn nguy hiểm” làm policy chung. Cần quan sát P95/P99, peak đồng thời, profile ứng dụng và khả năng hồi phục.

## 5. CPU overcommit: cạnh tranh CPU và CPU throttling

### 5.1. Request ảnh hưởng khả năng phân chia CPU

Linux cgroups và scheduler có thể dùng CPU request để phân bổ tỷ trọng CPU khi nhiều container cùng cạnh tranh. Khi CPU rảnh, một Pod request `250m` vẫn có thể dùng nhiều hơn request nếu không bị limit chặn.

~~~yaml
resources:
  requests:
    cpu: "250m"
  limits:
    cpu: "2"
~~~

Request `250m` hỗ trợ placement và tương quan chia CPU, **không cam kết latency của từng request**. Khi node căng CPU, các Pod phải cạnh tranh và ứng dụng có thể chậm.

### 5.2. Limit có thể gây throttling dù node còn CPU

CPU limit thường được enforce bằng cgroup quota. Nếu container dùng hết quota trong kỳ, nó bị **throttled**; điều đó có thể xảy ra dù tổng CPU toàn node chưa đạt 100%.

Hậu quả thường thấy:

- HTTP P99 latency tăng, timeout từ upstream.
- Background jobs giữ khóa lâu hơn.
- Readiness/liveness probe bị chậm.
- App bị coi là unhealthy trong khi vấn đề nằm ở quota.

Với workload nhạy latency, quyết định dùng/đổi CPU limit phải dựa trên metrics throttling, node contention và SLO. **Không mặc định bỏ limits trong production** nếu tổ chức cần chống runaway CPU hoặc multi-tenancy fairness.

| Tín hiệu | Cách hiểu | Hướng kiểm tra |
| --- | --- | --- |
| Node CPU luôn gần 100% | Contention do nhiều workload cùng cần CPU | Usage theo node, requests, placement, scaling |
| Container chậm khi node CPU chưa đầy | Có thể throttled tại CPU limit | Cgroup throttling metrics, limits, threads |
| Pod Pending nhưng `kubectl top` cho thấy CPU thấp | Thiếu request headroom theo scheduler | `FailedScheduling`, Allocatable và requested |
| Pod chậm nhưng không thiếu CPU | Có thể nghẽn I/O, locks, GC, downstream | Traces, disk/network metrics, latency |

## 6. Memory overcommit: OOM và node-pressure eviction

### 6.1. Request thấp, limit cao

~~~yaml
resources:
  requests:
    memory: "256Mi"
  limits:
    memory: "2Gi"
~~~

Nếu 12 Pod như vậy được đặt trên node có 8Gi allocatable:

~~~text
Memory requests: 12 × 256Mi = 3Gi
Memory limits:   12 × 2Gi   = 24Gi
Allocatable:                   8Gi
~~~

Scheduler có thể nhận theo requests, nhưng node không thể đáp ứng 24Gi working set đồng thời. Rủi ro sẽ cao khi các Pod cùng chạy batch, warm cache, tái kết nối hoặc retry đồng loạt.

### 6.2. Container OOMKilled do chạm limit

Khi container sử dụng vượt memory limit theo cgroup/kernel enforcement, kernel có thể kill process. Kubernetes ghi `OOMKilled` trong `containerStatuses[].state.terminated` hoặc `lastState.terminated`; kubelet có thể restart container theo `restartPolicy`.

Điểm quan trọng: **OOMKilled của container không luôn có nghĩa toàn node đã MemoryPressure**. Một container limit 512Mi có thể OOM tại 512Mi dù node còn nhiều RAM. Tăng **request** đơn độc không chữa lỗi nếu limit vẫn thấp và ứng dụng thường dùng vượt limit.

### 6.3. Node-pressure eviction là cơ chế khác

Kubelet theo dõi ngưỡng áp lực node (memory/disk/inodes...). Khi ngưỡng bị vi phạm, kubelet có thể reclaim một số tài nguyên rồi evict Pod theo chính sách. Pod bị evict thường có phase `Failed` và reason `Evicted`; controller cấp trên có thể tạo Pod thay thế.

~~~mermaid
flowchart TD
    MEM["Usage memory toàn node tăng"] --> THRESH{"Chạm ngưỡng eviction?"}
    THRESH -->|"Có"| RECLAIM["Kubelet có thể thu hồi tài nguyên"]
    RECLAIM --> EVICT["Evict Pod nếu pressure chưa giảm"]
    THRESH -->|"Không, nhưng container vượt limit"| OOM["Kernel có thể OOM kill container"]
    EVICT --> REPLACE["Controller tạo Pod mới nếu cần"]
    OOM --> RESTART["Kubelet restart container nếu policy yêu cầu"]
~~~

Sơ đồ khái quát: container có thể OOM **bất kể node đã chạm eviction threshold hay chưa**; trong các đợt memory spike quá nhanh, kernel OOM có thể đến trước khi kubelet kịp evict. Eviction là quyết định cấp Pod của kubelet, còn OOM kill là cơ chế kernel ở cấp process/container.

### 6.4. Memory-backed emptyDir

`emptyDir` với `medium: Memory` dùng RAM/tmpfs để chứa file tạm:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: 128Mi
~~~

Dung lượng tmpfs có thể được tính vào memory usage của container/Pod. Một ứng dụng ghi nhiều file tạm có thể OOM dù heap nhìn không lớn. `sizeLimit` giới hạn dung lượng volume, **không thay memory limit** của container. Khi chẩn đoán memory phải xét heap/RSS, page cache, tmpfs, shared memory và các tiến trình phụ.

## 7. QoS: Guaranteed, Burstable, BestEffort

Kubernetes xác định QoS từ CPU/memory requests và limits của Pod theo quy tắc tương ứng.

| QoS | Cấu hình thông thường | Điều cần nhớ |
| --- | --- | --- |
| **Guaranteed** | Mỗi container có CPU và memory request **bằng limit**, khai báo đầy đủ | Có vị thế phù hợp hơn khi một số pressure xảy ra, nhưng vẫn có thể OOM nếu vượt limit |
| **Burstable** | Có requests/limits CPU hoặc memory, nhưng không đạt điều kiện Guaranteed | Có thể dùng vượt request đến limit; rủi ro phụ thuộc usage và node pressure |
| **BestEffort** | Không có CPU/memory requests và limits theo quy tắc phân loại | Ít bảo đảm tài nguyên hơn khi cạnh tranh; dễ bị ảnh hưởng khi pressure |

### 7.1. Ví dụ

~~~yaml
# Guaranteed
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 100m
    memory: 64Mi
~~~

~~~yaml
# Burstable
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
~~~

~~~yaml
# BestEffort, khi namespace không có default từ admission:
containers:
  - name: demo
    image: docker.io/library/busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
~~~

`LimitRange` có thể bổ sung requests/limits lúc admission, khiến Pod ban đầu không khai báo tài nguyên **không còn BestEffort**. Luôn xem `status.qosClass` và PodSpec được API lưu.

### 7.2. QoS không phải tuyệt đối

Pod Guaranteed **vẫn có thể OOMKilled** do limit của chính nó; không tránh được node failure, disk errors hoặc lỗi ứng dụng. Khi node-pressure eviction, kubelet còn xem **Pod priority**, mức usage thực so với requests và loại pressure; không thể áp dụng máy móc quy tắc “BestEffort luôn evict trước, Guaranteed không bao giờ evict”.

~~~bash
kubectl -n <NAMESPACE> get pod <POD_NAME> \
  -o jsonpath='{.status.qosClass}{"\n"}'
~~~

## 8. Effective Pod request, DaemonSet và các chi phí dễ bỏ sót

### 8.1. App containers, init containers, sidecar

Pod có nhiều container. Effective request cho nhiều resource thường xét **tổng requests của app containers**, **mức request lớn nhất của init containers chạy tuần tự**, và các quy tắc riêng với **restartable init sidecars**. Pod overhead từ RuntimeClass cũng có thể được cộng vào request hiệu dụng.

Ví dụ **không có restartable init sidecar**:

~~~text
App container A memory request:  256Mi
App container B memory request:  128Mi
Tổng app memory requests:       384Mi
Init container memory request:  512Mi
Effective memory request:       max(384Mi, 512Mi) = 512Mi
~~~

Không cộng `512Mi + 384Mi` nếu init chạy xong trước khi app containers chạy, nhưng khi có restartable init sidecars hoặc Pod overhead, công thức phải theo semantics thực tế. Đừng chỉ cộng `containers[].resources.requests` từ một JSONPath rồi kết luận footprint chính xác cho mọi Pod.

### 8.2. DaemonSet dùng ngân sách tài nguyên của mỗi node

Khi thêm node, các Pod DaemonSet phù hợp như CNI, metrics, logging, CSI thường cũng chạy ở node mới. Ví dụ:

~~~text
Allocatable CPU của node:         2000m
CNI DaemonSet requests:            100m
Logging DaemonSet requests:        150m
Metrics DaemonSet requests:        100m
----------------------------------------
Requests còn cho các Pod khác:    1650m
~~~

Đây là phép tính request headroom, **không phải CPU usage hiện tại**. Nếu các agent có bursts cao hơn request, cần xem thêm metrics và buffer vận hành.

### 8.3. Pod overhead và RuntimeClass

Một số RuntimeClass/sandbox có overhead cho hypervisor hoặc cô lập runtime. Kubernetes có thể ghi nhận `Pod.spec.overhead` theo cấu hình RuntimeClass và tính nó vào requests liên quan. Bỏ qua overhead làm đánh giá thấp footprint khi số Pod lớn hoặc runtime sandbox tốn memory.

### 8.4. Ephemeral storage và DiskPressure

Ngoài CPU/memory, Pod ghi logs, writable layer hoặc `emptyDir` trên local disk:

~~~yaml
resources:
  requests:
    ephemeral-storage: "256Mi"
  limits:
    ephemeral-storage: "1Gi"
~~~

Local ephemeral storage có quota và cơ chế eviction riêng. Nó **không giống PVC/PV** của ứng dụng stateful. Image garbage collection, log rotation, inode exhaustion và DiskPressure có thể làm Pod bị evict dù CPU/memory vẫn đủ.

GPU, extended resources và HugePages có các quy tắc scheduling riêng; không áp dụng cơ chế CPU/memory overcommit đơn giản cho mọi resource.

## 9. Lập ma trận rủi ro overcommit

| Tình huống | Rủi ro nổi bật | Chỉ số cần theo dõi |
| --- | --- | --- |
| Tổng CPU limits vượt allocatable nhưng peak hiếm khi đồng thời | CPU contention và latency khi nhiều Pod cùng bận | CPU usage, throttling, P99 latency |
| CPU requests gần 100% allocatable | Không còn chỗ cho rollout, HPA tăng Pod hoặc failover | Allocated requests, `FailedScheduling` |
| Memory limits vượt allocatable, peak đồng thời | OOM, MemoryPressure, eviction | Working set, OOM events, node conditions |
| App BestEffort cạnh tranh với service quan trọng | Workload thứ yếu dễ bị loại bỏ hoặc gây retry storm | QoS, priority, eviction, restart |
| Kube/system reservation thiếu | Kubelet/runtime thiếu tài nguyên, node NotReady | Host daemon RSS/CPU, node health |
| Nhiều DaemonSets, requests thấp hơn usage lớn | Chi phí agent tăng theo node, ảnh hưởng app | DaemonSet resource metrics, node saturation |
| Image/log/emptyDir tăng không kiểm soát | DiskPressure, image GC, eviction | Filesystem và ephemeral-storage metrics |
| Mất một node làm dồn Pod sang node còn lại | Scheduling thiếu capacity hoặc memory peak tăng | N-1 capacity, topology, Pod Pending |

Hai workload đều có memory limit/request ratio `4:1` có thể khác hẳn về an toàn:

**API với cache có giới hạn:** request `256Mi`, limit `1Gi`, peak rải rác giữa replicas; nếu đo đủ dữ liệu có thể kiểm soát được.  
**ETL chạy đồng loạt 02:00:** request `256Mi`, limit `1Gi`, mọi Pod cùng dùng gần `950Mi`; tổng peak có tương quan cao và dễ gây memory pressure.

Vì vậy tỷ lệ overcommit chỉ là **đầu vào để phân tích**; không có ngưỡng an toàn chung cho mọi node pool và mọi ứng dụng.

## 10. HPA, VPA, Cluster Autoscaler và PriorityClass

### 10.1. HPA cần hiểu request là mẫu số

HPA theo CPU utilization thường so sánh usage với **CPU request** của các Pod/container được xét. Request quá thấp có thể làm phần trăm utilization rất cao; những Pod thiếu request trong trường hợp tương ứng có thể khiến metric utilization không đủ dữ liệu.

HPA tăng `Deployment.spec.replicas` dẫn đến tăng tổng requests. Nếu node pool đã gần hết allocatable hoặc quota không đủ, Pod mới có thể `Pending` dù HPA đã yêu cầu scale.

### 10.2. Node autoscaling có độ trễ

Cluster Autoscaler/node provisioner có thể tạo node mới cho Pod chưa schedule, nhưng phải qua provisioning, networking, CNI/CSI, DaemonSets và node readiness. Quota cloud, subnet IP, instance availability, topology hoặc chi phí có thể cản trở. Memory spike nhanh có thể xảy ra **trước khi node mới sẵn sàng**, nên workload quan trọng cần headroom đã chuẩn bị.

### 10.3. VPA và rightsizing

Vertical Pod Autoscaler hoặc hệ thống khuyến nghị dựa trên usage lịch sử có thể giúp điều chỉnh requests/limits. Nhưng khả năng áp dụng in-place hay phải thay Pod phụ thuộc phiên bản, feature gate và cấu hình. Không dùng average memory đơn thuần: phải xét working set peak, GC, batch, cache và memory leak.

### 10.4. Priority và preemption không tạo thêm tài nguyên

PriorityClass cho scheduler biết độ ưu tiên. Pod ưu tiên cao có thể preempt Pod thấp hơn khi policy cho phép; kubelet cũng dùng priority trong một số quyết định eviction. Nhưng priority **không làm tăng CPU/RAM vật lý** và không sửa lỗi OOM của ứng dụng. Preemption có thể tạo gián đoạn và retry ở workload khác, vì thế phải dùng theo chính sách cluster.

### 10.5. PDB không thay thế dự phòng node

PodDisruptionBudget hỗ trợ giới hạn một số **voluntary eviction** theo Eviction API. Nó không chặn node failure, kernel OOM hoặc mọi dạng kubelet node-pressure eviction. High availability vẫn cần đủ replica Ready, topology phù hợp, capacity N-1 và thử nghiệm failover.

## 11. ResourceQuota, LimitRange và guardrails

| Cơ chế | Phạm vi | Tác dụng |
| --- | --- | --- |
| **ResourceQuota** | Namespace | Giới hạn tổng resource requests/limits và số lượng objects theo cấu hình |
| **LimitRange** | Namespace/admission | Đặt default, min/max, tỷ lệ limit/request cho Pod/Container/PVC tùy loại |
| **Node Allocatable** | Node | Ngân sách Pod scheduling trên node |
| **Admission policy** | Theo cấu hình cluster | Ràng buộc security, nguồn image, resources hoặc chính sách tổ chức |

### 11.1. ResourceQuota ví dụ

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: training-quota
  namespace: resource-risk-lab
spec:
  hard:
    pods: "10"
    requests.cpu: "1500m"
    requests.memory: "1Gi"
    limits.cpu: "3"
    limits.memory: "2Gi"
~~~

ResourceQuota **không giữ trước 1.5 CPU/1Gi RAM trên một node**. Nó giới hạn những tài nguyên được tạo trong namespace. Khi có quota requests/limits, Pod mới thiếu resource fields có thể bị từ chối trừ khi admission điền defaults phù hợp.

### 11.2. LimitRange ví dụ

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-resources
  namespace: resource-risk-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      default:
        cpu: 500m
        memory: 128Mi
      min:
        cpu: 10m
        memory: 16Mi
      max:
        cpu: "2"
        memory: 1Gi
~~~

LimitRange áp dụng ở admission cho các đối tượng mới; nó **không tự sửa Pod đang chạy**. Sau khi Pod được tạo, kiểm tra requests/limits thực tế, vì giá trị có thể khác manifest gốc.

Quotas giúp hạn chế chia sẻ tài nguyên quá rộng giữa namespaces, nhưng **không phải bộ điều khiển memory usage realtime**. Nhiều namespace vẫn chia sẻ một node; phải kết hợp quota với placement, node capacity và giám sát.

## 12. Bài lab an toàn: quan sát QoS, requests và scheduling

Lab chỉ tạo vài container nhỏ và một Pod có requests quá lớn **để scheduler không đặt nó**, chứ không dùng công cụ stress CPU/RAM. Cần cluster thử nghiệm, `kubectl` có quyền tạo namespace/Pod/Deployment và node kéo được image BusyBox/Nginx hoặc mirror tương ứng.

### 12.1. Preflight và Node Allocatable

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns='NODE:.metadata.name,CPU:.status.allocatable.cpu,MEM:.status.allocatable.memory'
kubectl describe node <NODE_NAME>
~~~

Tìm `Capacity`, `Allocatable` và `Allocated resources`. Ghi rõ requests/limits của workload và DaemonSet trên node.

Nếu có Metrics Server hoặc metrics API:

~~~bash
kubectl top nodes
kubectl top pods -A
~~~

`kubectl top` có thể không hoạt động nếu metrics pipeline không được cài. Đây không phải bằng chứng node không dùng CPU/memory. Một ảnh chụp usage cũng không thay thế lịch sử peak/P99.

### 12.2. Tạo namespace và manifest

~~~bash
kubectl create namespace resource-risk-lab
~~~

Lưu `resource-risk-demo.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-burstable
  namespace: resource-risk-lab
  labels:
    app: resource-risk-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: resource-risk-web
  template:
    metadata:
      labels:
        app: resource-risk-web
    spec:
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Pod
metadata:
  name: qos-guaranteed
  namespace: resource-risk-lab
  labels:
    app: qos-demo
spec:
  containers:
    - name: demo
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
        limits:
          cpu: 100m
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: qos-besteffort
  namespace: resource-risk-lab
  labels:
    app: qos-demo
spec:
  containers:
    - name: demo
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
~~~

Chạy:

~~~bash
kubectl apply -f resource-risk-demo.yaml
kubectl -n resource-risk-lab rollout status deployment/web-burstable --timeout=180s
kubectl -n resource-risk-lab get pods -o wide
~~~

Kỳ vọng nếu không có admission policy thêm defaults hoặc chặn BestEffort:

| Tài nguyên | Request/container | Limit/container | QoS |
| --- | --- | --- | --- |
| `web-burstable`, 2 Pod | 100m, 64Mi | 500m, 128Mi | Burstable |
| `qos-guaranteed` | 100m, 64Mi | 100m, 64Mi | Guaranteed |
| `qos-besteffort` | Không có | Không có | BestEffort |

Nếu API/admission từ chối tạo BestEffort hoặc Pod bị default tài nguyên, **không cố lách policy**: ghi nhận thực tế và xem LimitRange/ResourceQuota/admission của cluster.

### 12.3. Đọc QoS và resources được lưu

~~~bash
kubectl -n resource-risk-lab get pods \
  -o custom-columns='NAME:.metadata.name,QOS:.status.qosClass,NODE:.spec.nodeName,CPU_REQ:.spec.containers[*].resources.requests.cpu,CPU_LIMIT:.spec.containers[*].resources.limits.cpu,MEM_REQ:.spec.containers[*].resources.requests.memory,MEM_LIMIT:.spec.containers[*].resources.limits.memory'

kubectl -n resource-risk-lab get pod qos-guaranteed -o yaml
kubectl -n resource-risk-lab get pod qos-besteffort -o yaml
~~~

So sánh PodSpec thật với manifest gốc. QoS phụ thuộc resource spec đã được admission chấp nhận, không chỉ dựa trên ý định của người soạn YAML.

### 12.4. Chứng minh requests quyết định scheduling mà không gây tải

Lưu `unplaceable-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: unplaceable-demo
  namespace: resource-risk-lab
spec:
  containers:
    - name: placeholder
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: "100000"
          memory: "1Ti"
~~~

~~~bash
kubectl apply -f unplaceable-demo.yaml
kubectl -n resource-risk-lab get pod unplaceable-demo -o wide
kubectl -n resource-risk-lab describe pod unplaceable-demo
~~~

Kỳ vọng `unplaceable-demo` ở `Pending` với Event `FailedScheduling` vì không node nào có thể đáp ứng requests khổng lồ. **Khi Pod chưa schedule, process không được chạy và không tạo stress CPU/RAM trên node**. Nếu có quota/admission, object có thể bị từ chối ngay khi tạo; điều đó là **admission rejection**, không phải `FailedScheduling`.

~~~bash
kubectl -n resource-risk-lab delete pod unplaceable-demo
~~~

### 12.5. Tính requests từ các Pod lab

Giả sử admission không sửa resources:

~~~text
2 web-burstable × 100m CPU = 200m
1 qos-guaranteed × 100m      = 100m
1 qos-besteffort             = 0m request
-------------------------------------
Tổng CPU requests             = 300m

2 web-burstable × 64Mi       = 128Mi
1 qos-guaranteed × 64Mi      =  64Mi
1 qos-besteffort             = 0Mi request
-------------------------------------
Tổng memory requests          = 192Mi
~~~

Giới hạn CPU **có khai báo** là `2 × 500m + 100m = 1100m`; memory limits đã khai báo là `2 × 128Mi + 64Mi = 320Mi`. Nhưng `qos-besteffort` **không có limits**, nên không thể coi tổng CPU/memory limit thật của toàn namespace chỉ bằng các tổng này. **Không có request/limit không có nghĩa usage bằng 0.**

### 12.6. Thử policy (tùy chọn)

**Chỉ sau khi đã quan sát QoS BestEffort**, bạn có thể lưu ResourceQuota và LimitRange ở mục 11 lần lượt thành `training-quota.yaml` và `training-limit-range.yaml`, sau đó:

~~~bash
kubectl apply -f training-limit-range.yaml
kubectl apply -f training-quota.yaml
kubectl -n resource-risk-lab describe resourcequota training-quota
kubectl -n resource-risk-lab describe limitrange default-container-resources
~~~

Policy được áp dụng qua admission cho **Pod mới**, không tự thay đổi mọi Pod đã chạy. Quota trong namespace lab có thể giới hạn các Pod/rollout mới; không sử dụng chính sách ví dụ trong namespace production.

### 12.7. Dọn lab

~~~bash
kubectl delete namespace resource-risk-lab
~~~

Chỉ thực hiện nếu namespace được tạo riêng cho lab và không có dữ liệu cần giữ; lệnh xóa toàn bộ resources namespaced bên trong.

## 13. Troubleshooting: xác định đúng loại thiếu tài nguyên

~~~bash
kubectl get nodes -o wide
kubectl describe node <NODE_NAME>
kubectl get pods -A --field-selector spec.nodeName=<NODE_NAME> -o wide
kubectl get events -A --sort-by=.lastTimestamp
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get pod <POD_NAME> -o yaml
~~~

| Triệu chứng | Kiểm tra trước | Khắc phục theo bằng chứng |
| --- | --- | --- |
| `FailedScheduling: Insufficient cpu` | Requests vs allocatable, node constraints | Rightsize requests, thêm node/capacity, sửa placement |
| `FailedScheduling: Insufficient memory` | Memory requests, init requests, Pod overhead | Rightsizing/capacity, không nhầm với container OOM |
| CPU latency tăng | Usage, CPU throttling, P99, dependency latency | Chỉnh CPU requests/limits và capacity đúng bottleneck |
| `OOMKilled` | Memory limit, `lastState`, usage peak | Sửa leak/cache/GC, điều chỉnh limit và request nếu cần |
| Pod `Evicted` | Node pressure, kubelet events, priority, QoS | Giảm tải node và xem eviction thresholds |
| `MemoryPressure=True` | Working set, system reservations, agent memory | Thêm headroom, giảm workload và sizing node |
| `DiskPressure=True` | Image cache, logs, ephemeral usage, inode | Kiểm soát storage/logs và gc theo runbook |
| QoS ngoài dự kiến | PodSpec sau admission, LimitRange | Sửa defaults và template, không suy từ YAML ban đầu |
| HPA scale nhưng Pod Pending | HPA requests, node capacity, quota, topology | Bổ sung capacity hoặc điều chỉnh scale/placement |
| RollingUpdate kẹt | Surge capacity, resource requests, terminating Pod | Dự trù headroom cho Pod cũ/mới và shutdown |
| Node NotReady khi traffic tăng | Kubelet/runtime/OS resources, CNI, system OOM | Kiểm tra node services và reservations |

**Ba trường hợp phải phân biệt:**

1. **Pending/FailedScheduling:** scheduler không tìm được node có request budget hoặc thỏa scheduling constraints; giảm **limit** mà giữ request không nhất thiết giúp.
2. **OOMKilled:** container đã chạy rồi vượt memory limit/khả năng memory của nó; tăng **request** mà giữ limit quá thấp chưa chữa lỗi.
3. **Evicted:** kubelet loại Pod vì node pressure; cần xem cả node, system usage, QoS/priority, loại pressure và nguyên nhân gây tăng tải.

~~~bash
# Số liệu hiện tại nếu có metrics API
kubectl top nodes
kubectl top pods -A --containers

# Log instance trước sau restart nếu còn
kubectl -n <NAMESPACE> logs <POD_NAME> -c <CONTAINER_NAME> --previous
~~~

Log `--previous` có thể không tồn tại khi Pod đã bị xóa/evicted hoặc runtime không giữ dữ liệu. Dùng metrics và log tập trung để phân tích lịch sử.

## 14. Runbook lập kế hoạch capacity an toàn

### Bước 1 — Phân loại workload

Tách dịch vụ SLO cao, batch/ETL có thể trì hoãn, DaemonSet node agents, workload cần GPU/volume topology, và ứng dụng memory-intensive. Không chạy tất cả workload nhạy cảm trên cùng node pool chỉ vì tổng requests chưa vượt allocatable.

### Bước 2 — Đo requests, limits và usage theo thời gian

Thu thập requests/allocatable theo node, CPU usage và throttling, memory working set, OOM/eviction, disk/inode pressure, system daemon resources, batch windows và trạng thái rollout. Đặt trọng tâm vào **peak đồng thời và P95/P99**, không chỉ average hoặc một lần `kubectl top`.

### Bước 3 — Lập capacity N-1 và headroom

Ví dụ node pool ba node, mỗi node allocatable `4 CPU, 12Gi`. Tổng allocatable là `12 CPU, 36Gi` trước khi tính requests của các DaemonSet Pods. Nếu mất một node, chỉ còn **8 CPU và 24Gi** trên hai node.

Tổng requests của workload cần hồi phục phải phù hợp ngân sách còn lại **và** đáp ứng affinity, topology, ports, volumes, Pod anti-affinity. Nếu không, controller có thể giữ desired replicas nhưng các Pod thay thế vẫn Pending.

Một buffer như 10–30% đôi khi được dùng để khởi đầu đánh giá, **không phải ngưỡng an toàn mặc định của Kubernetes**. Chọn headroom từ SLO, node failure model, tốc độ node provisioning và thực nghiệm tải.

### Bước 4 — Rightsize requests/limits

- CPU request: dựa trên nhu cầu đảm bảo tương đối khi contention và capacity scheduling.
- CPU limit: cân bằng bảo vệ tenant với rủi ro throttling.
- Memory request: dựa trên working set/peak hợp lý, không chỉ memory average.
- Memory limit: đủ headroom cho GC/cache/scratch nhưng hạn chế runaway memory.
- Ephemeral storage: tính logs, writable layer, emptyDir và image churn.

### Bước 5 — Áp policy và quan sát

Sử dụng LimitRange/ResourceQuota, node pools phù hợp, affinity/taints, PriorityClass, autoscaling, kubelet reservations, metrics và alerting. Kiểm tra chi phí resource của Pod Terminating, DaemonSet và RuntimeClass overhead.

### Bước 6 — Diễn tập sự cố trên cluster thử nghiệm

Thử theo quy trình có kiểm soát các tình huống: rollout có surge, HPA tăng replicas, drain một node theo Eviction API, batch peak, network/storage degradation. Đặt phạm vi và cơ chế rollback. **Không cố tạo OOM, DiskPressure hoặc evict Pod bằng stress trên cluster production hoặc node dùng chung.**

### Bước 7 — Xác nhận chất lượng phục vụ

Một sự điều chỉnh tài nguyên chỉ được coi là hiệu quả nếu Pod hội tụ, error rate/latency cải thiện, OOM/eviction giảm và chi phí nằm trong mục tiêu. Theo dõi định kỳ khi traffic, số replica hoặc instance type thay đổi.

## 15. Câu hỏi tự kiểm tra

**1. Node allocatable 4 CPU, tổng requests 3 CPU, limits 12 CPU. Scheduler có thể chấp nhận không?**  
Có thể nếu những điều kiện khác thỏa. Scheduler thường tính requests; 12 CPU limits không biến node thành 12 CPU vật lý.

**2. Tổng memory limits lớn hơn allocatable có gây OOM ngay không?**  
Không. Limits không phải usage thực; rủi ro xuất hiện khi memory demand đồng thời vượt khả năng hoặc container vượt limit riêng.

**3. Capacity 8 CPU, kubeReserved 500m và systemReserved 500m, bỏ qua khoản khác. Allocatable gần đúng?**  
`8 − 0.5 − 0.5 = 7 CPU`. Đọc `Node.status.allocatable` cho số thực tế.

**4. Một DaemonSet mới có request 200m trên mỗi node ảnh hưởng gì?**  
Nó chiếm 200m ngân sách Pod allocatable trên từng node phù hợp, giảm request headroom của workload khác.

**5. CPU limit thấp có thể gây latency dù node còn CPU rảnh?**  
Có. Cgroup quota có thể throttling container riêng ngay khi node chưa dùng hết CPU.

**6. Memory request 256Mi, limit 1Gi, usage 900Mi có phải sai API?**  
Không. Container có thể dùng vượt request khi memory sẵn có, nhưng tạo rủi ro overcommit khi nhiều Pod cùng tăng usage.

**7. Guaranteed có thể OOMKilled không?**  
Có. Guaranteed không miễn trừ memory limit của chính container.

**8. FailedScheduling do Insufficient memory khác OOMKilled thế nào?**  
Trường hợp đầu xảy ra khi scheduler chưa đặt Pod theo requests; trường hợp sau xảy ra sau khi container chạy.

**9. Vì sao `kubectl top nodes` chưa đủ để kết luận overcommit an toàn?**  
Nó chỉ phản ánh usage tức thời, không có peak lịch sử, throttling, tương quan workload, capacity N-1 hoặc unscheduled Pods.

**10. Chỉ khai báo CPU limit mà bỏ CPU request có chắc request bằng 0?**  
Không. Kubernetes/admission có thể default request bằng limit hoặc từ LimitRange; kiểm tra PodSpec thực.

**11. HPA có thể tạo thêm Pod Pending không?**  
Có. HPA tăng desired replicas nhưng node có thể thiếu allocatable, quota hoặc chưa được autoscaler mở rộng kịp.

**12. ResourceQuota requests.memory 10Gi có giữ riêng 10Gi RAM trên một node không?**  
Không. Nó giới hạn tổng requests ở namespace, không giữ RAM vật lý trên node cụ thể.

**13. Trong node pressure, mọi Pod BestEffort chắc chắn bị evict trước mọi Pod Burstable?**  
Không thể khẳng định tuyệt đối. Priority, usage vượt requests và loại pressure cũng ảnh hưởng.

**14. Vì sao memory-backed emptyDir có thể làm container OOM khi heap không tăng?**  
Dữ liệu tmpfs tiêu thụ memory và có thể bị tính vào cgroup memory của Pod/container.

**15. Tại sao mất một node có thể gây lỗi dù cluster request ratio trước đó dưới 100%?**  
Capacity còn lại giảm, topology có thể hạn chế re-placement và ứng dụng có thể tăng usage trên node còn sống.

## 16. Bảng ghi nhớ và tài liệu tham khảo

| Nhu cầu | Cách đọc hoặc trường |
| --- | --- |
| Node Capacity | `Node.status.capacity` |
| Node Allocatable | `Node.status.allocatable` |
| Resource request/limit | `spec.containers[].resources.requests/limits` |
| Effective Pod request | App/Init/Sidecar semantics và Pod overhead |
| Dự trữ hệ thống | `kubeReserved` và `systemReserved` |
| Kubelet pressure thresholds | `evictionHard`, các điều kiện node |
| Requests/limits đang cấp cho node | `kubectl describe node` → Allocated resources |
| Usage hiện tại | `kubectl top nodes/pods` nếu metrics API có |
| CPU throttling | Cgroup throttling metrics, latency P99 |
| Container OOM | `containerStatuses[].lastState.terminated.reason=OOMKilled` |
| Node-pressure eviction | Pod reason `Evicted`, node conditions và Events |
| QoS class | `Pod.status.qosClass` |
| Defaults và quota | `LimitRange`, `ResourceQuota` |
| Autoscaling | HPA/VPA và node autoscaler/provisioner |
| Dự trù node failover | Capacity N-1, surge, DaemonSet và topology |

Tài liệu Kubernetes chính thức để đối chiếu với phiên bản cluster:

- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests và limits.
- [Reserve Compute Resources for System Daemons](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/) — Node Allocatable và system reservations.
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — eviction thresholds, ranking và node pressure.
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — Guaranteed, Burstable, BestEffort.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace-level resource budgets.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — defaults và per-container constraints.
- [Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/) — RuntimeClass overhead.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — CPU utilization và HPA.
- [Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — placement constraints.

**Kết luận:** Overcommit là đánh đổi **hiệu suất sử dụng tài nguyên** với **rủi ro khi tải tăng đồng thời**. Requests hỗ trợ scheduler đặt Pod theo Node Allocatable; limits kiểm soát một phần resource usage khi chạy; kubeReserved/systemReserved và eviction thresholds bảo vệ hệ thống node. CPU overcommit thường gây contention/throttling, trong khi memory overcommit có thể dẫn đến OOM hoặc eviction. Muốn Kubernetes hội tụ an toàn trong rollout, autoscaling và failover, hãy tính cả chi phí hệ thống, DaemonSet, Pod overhead, đo usage/peak, giữ headroom và kiểm chứng bằng SLO thực tế.
