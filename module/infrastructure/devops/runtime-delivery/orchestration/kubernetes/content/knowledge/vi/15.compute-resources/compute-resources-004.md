# Phân biệt lượng tài nguyên yêu cầu, được sử dụng và khả năng node còn cấp phát

Một node Kubernetes có **8 CPU và 16 GiB RAM**. Dashboard quan sát cho thấy CPU thực tế mới sử dụng khoảng **30%**, nhưng một Pod mới với yêu cầu **2 CPU** vẫn ở trạng thái **Pending** và scheduler báo **Insufficient cpu**. Đây không nhất thiết là lỗi scheduler: **số tài nguyên mà Pod yêu cầu để được xếp lịch không đồng nghĩa với mức tài nguyên mà các tiến trình đang tiêu thụ tại thời điểm đo**.

Trong Kubernetes, phải tách ít nhất bốn khái niệm: **Capacity** (khả năng tổng của node), **Allocatable** (phần có thể phân bổ cho Pod), **Requests** (phần workload đã khai báo để scheduler tính toán) và **Usage** (mức dùng thực tế đo bởi metrics). Thêm một khái niệm thứ năm là **Limits**, giới hạn runtime của container khi được cấu hình. Nhầm các số này làm việc sizing, troubleshooting, autoscaling và lập kế hoạch capacity sai lệch.

Bài học thuộc chương **Tài nguyên tính toán** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Chủ đề kết nối cơ chế scheduling Kubernetes với Pod, Deployment, Service, DaemonSet, lưu trữ, networking, RBAC, autoscaling và vận hành theo **trạng thái mong muốn** (*desired state*).

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **requests**, **limits**, **usage**, **node capacity**, **node allocatable**, tổng requests đã cam kết và ngân sách requests còn lại.
- Đọc đơn vị CPU **m** (*millicore*) và bộ nhớ **Mi/Gi**, không nhầm giá trị số thập phân với nhị phân.
- Hiểu vì sao scheduler xét **requests của Pod** và nhiều điều kiện khác, chứ không dùng **kubectl top** làm tiêu chí quyết định placement.
- Tính sơ bộ một node còn nhận được Pod với requests cụ thể hay không; phát hiện hiện tượng **fragmentation** giữa các node.
- Phân biệt CPU throttling, memory OOMKilled, node memory pressure/eviction và Pod Pending.
- Đọc **kubectl describe node**, **kubectl get node -o yaml**, **kubectl top node/pod**, Pod spec và Events mà không nhầm các loại số.
- Nhận diện tác động của init containers, sidecars, pod overhead, DaemonSet, LimitRange, ResourceQuota và QoS.
- Giải thích khác biệt giữa HPA, VPA, cluster autoscaler và việc thay requests/limits của workload.
- Thực hành Deployment có requests/limits nhỏ, quan sát node placement và sử dụng thực tế; đưa ra quyết định sizing an toàn.

## 2. Năm khái niệm cần tách bạch

| Khái niệm | Nằm ở đâu? | Trả lời câu hỏi gì? | Có phải usage thực tế? |
| --- | --- | --- | --- |
| **Node Capacity** | Node.status.capacity | Node báo có tổng tài nguyên bao nhiêu? | Không |
| **Node Allocatable** | Node.status.allocatable | Tối đa bao nhiêu tài nguyên node dành cho các Pod theo cơ chế phân bổ? | Không |
| **Requests** | Pod/container resources.requests | Pod cần được scheduler dành bao nhiêu ngân sách tài nguyên để chấp nhận placement? | Không |
| **Limits** | Pod/container resources.limits | Runtime áp đặt trần/điều kiện giới hạn sử dụng nào? | Không |
| **Usage** | Metrics từ kubelet/metrics-server/monitoring | CPU/memory đang dùng bao nhiêu trong khoảng đo? | **Có**, nhưng cách đo và độ trễ có giới hạn |

**Requests là một cam kết scheduling, không phải lượng tài nguyên được cấp cứng sẵn trong RAM hoặc CPU.** Một container request **500m CPU** có thể gần như không sử dụng CPU khi nhàn rỗi, nhưng scheduler vẫn tính 500m trong ngân sách placement. Ngược lại, nếu không có CPU limit và node rảnh, nó có thể dùng **nhiều hơn 500m**.

**Limits không thay requests.** Một Pod yêu cầu 100m CPU và giới hạn 500m CPU được scheduler tính chủ yếu dựa trên **request 100m**, không tự phải dành đủ 500m để chấp nhận nó. Runtime thực thi giới hạn khi container chạy, với cơ chế CPU và memory khác nhau.

**Usage không quyết định có được scheduling hay không.** Scheduler cần một quyết định dựa trên tài nguyên khai báo, khả năng node và các ràng buộc của Pod, thay vì tin rằng usage trong một mẫu đo ngắn sẽ giữ nguyên.

## 3. CPU và memory sử dụng đơn vị nào?

### 3.1. CPU: core và millicore

Kubernetes biểu diễn CPU theo số core logic và đơn vị **m**:

| Giá trị | Ý nghĩa |
| --- | --- |
| **1** | Một CPU/core logic tương đương |
| **1000m** | Bằng 1 CPU |
| **500m** | Bằng 0,5 CPU |
| **250m** | Bằng 0,25 CPU |
| **50m** | Bằng 0,05 CPU |
| **2** | Bằng 2000m CPU |

**CPU request không đồng nghĩa pin vào một CPU vật lý**. Mặc định CPU của các container được chia sẻ theo cơ chế scheduling Linux/runtime. Một số cấu hình chuyên biệt như CPU Manager static policy và Guaranteed Pod với số CPU nguyên có thể cấp CPU độc quyền theo điều kiện cụ thể; không suy ra điều đó từ một giá trị request thông thường.

### 3.2. Memory: Mi/Gi và ký hiệu chữ hoa

| Giá trị | Xấp xỉ | Lưu ý |
| --- | --- | --- |
| **128Mi** | 128 × 2^20 bytes | Đơn vị nhị phân |
| **1Gi** | 1024 MiB | Không giống 1000 MB |
| **1G** | 10^9 bytes | Đơn vị thập phân |
| **512M** | 512 × 10^6 bytes | Không giống 512Mi |
| **400m** | 0,4 byte theo quantity notation | **Không** có nghĩa 400 MB |

**Cảnh báo:** chữ **m** trong CPU thường biểu diễn millicore; với memory quantity, **m** vẫn là tiền tố milli trong đơn vị byte, không phải megabyte. Dùng **Mi/Gi** cho memory để tránh sai lệch nghiêm trọng.

### 3.3. Requests và limits trong một container

~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi
~~~

Ý nghĩa:

- Scheduler ghi nhận request **0,25 CPU + 256Mi** khi xét Pod cho node.
- CPU limit **500m** có thể khiến container bị giới hạn thời gian CPU nếu muốn dùng quá mức đó trong các chu kỳ kiểm soát.
- Memory limit **512Mi** có thể dẫn đến **OOM kill** khi bộ nhớ tính vào giới hạn vượt ngưỡng theo runtime/cgroup.
- Nếu ứng dụng chỉ đang dùng **40m CPU và 100Mi**, requests vẫn là 250m/256Mi trong tính toán scheduling.

Không gọi memory request là một vùng RAM đã được cấp phát và khóa cứng cho container. Request có ảnh hưởng đến placement, phân bổ tài nguyên và một số quyết định dưới áp lực, nhưng lượng RAM thực tế thay đổi theo quá trình chạy.

## 4. Capacity khác Allocatable

Một node có thể quảng bá:

~~~yaml
status:
  capacity:
    cpu: "8"
    memory: 16Gi
    pods: "110"
  allocatable:
    cpu: "7500m"
    memory: 14Gi
    pods: "110"
~~~

Đây là **ví dụ minh họa**, không phải kết quả cố định của mọi node 8 CPU/16Gi.

- **Capacity** phản ánh tài nguyên mà kubelet/node quảng bá ở cấp node.
- **Allocatable** phản ánh phần dành cho workload Pod sau khi tính những ngân sách giữ lại của node hoặc các cơ chế dành tài nguyên.
- Khoảng chênh giữa Capacity và Allocatable có thể đến từ **kubeReserved**, **systemReserved**, ngân sách eviction và thiết lập của kubelet/node.
- **Allocatable không có nghĩa node đang rảnh đúng từng ấy.** Nó là trần tổng budget scheduling dành cho Pod, trước khi trừ requests của Pod đã được xếp lịch.
- **pods** cũng là một loại tài nguyên capacity/allocatable: node có giới hạn số Pod, không chỉ CPU/memory.

Không giả định chênh lệch Capacity - Allocatable là số đo CPU/memory mà OS **đang dùng**. Đây là những khái niệm khác nhau.

### 4.1. Đọc trực tiếp trên node

~~~bash
kubectl get nodes
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CAP_CPU:.status.capacity.cpu,ALLOC_CPU:.status.allocatable.cpu,CAP_MEM:.status.capacity.memory,ALLOC_MEM:.status.allocatable.memory,ALLOC_PODS:.status.allocatable.pods
kubectl describe node <node-name>
~~~

Trong **kubectl describe node**, phần **Capacity**, **Allocatable** và **Allocated resources** trả lời các câu hỏi khác nhau. Không lấy số **Allocated resources** làm usage runtime; đó chủ yếu là tổng requests/limits của các Pod theo thông tin Kubernetes.

Nếu tài khoản chỉ có RBAC trong namespace, việc đọc Node cluster-scoped có thể bị từ chối. Dùng quyền thích hợp hoặc yêu cầu người vận hành cung cấp kết quả; không cấp cluster-admin chỉ vì muốn đo tài nguyên.

## 5. Ngân sách requests còn lại để scheduler cân nhắc

Ở mức khái niệm, với một loại tài nguyên có thể cấp phát theo requests:

\[
\text{Requested headroom} \approx \text{Node Allocatable} - \sum\text{effective Pod Requests đã đặt trên node}
\]

Dấu **≈** nhắc rằng đây là cách đọc budget sơ bộ, không phải thuật toán scheduling đầy đủ: scheduler còn xét node affinity, taints, volume, Pod overhead, Pod count, topology, thời điểm scheduler đã assume/reserve một Pod và các plugin liên quan.

**Ví dụ node:**

| Hạng mục | CPU | Memory |
| --- | ---: | ---: |
| Capacity | 8000m | 16Gi |
| Allocatable | 7500m | 14Gi |
| Requests của các agent/node workload | 700m | 1Gi |
| Requests của ứng dụng nhóm A | 4500m | 7Gi |
| Requests của ứng dụng nhóm B | 1200m | 2Gi |
| **Tổng requests đã cam kết** | **6400m** | **10Gi** |
| **Requested headroom sơ bộ** | **1100m** | **4Gi** |

Tính toán:

~~~text
CPU headroom = 7500m - (700m + 4500m + 1200m) = 1100m
Memory headroom = 14Gi - (1Gi + 7Gi + 2Gi) = 4Gi
~~~

Một Pod request **900m CPU và 3Gi memory** có thể vượt qua phần **kiểm tra tài nguyên CPU/memory** trên node này, **nếu** những điều kiện scheduling khác đều phù hợp. Một Pod request **1200m CPU và 2Gi memory** không vừa ngân sách CPU 1100m, dù node có thể đang rất nhàn rỗi về CPU usage.

### 5.1. Vì sao hệ thống có thể sử dụng ít mà vẫn báo Insufficient cpu?

Giả sử metrics gần thời điểm đó cho thấy:

~~~text
CPU usage đo được: 2700m
Memory usage đo được: khoảng 8.5Gi
Tổng CPU requests: 6400m
Tổng memory requests: 10Gi
Allocatable CPU: 7500m
Allocatable memory: 14Gi
~~~

CPU thực dùng **2700m** không kéo tổng requests đã được scheduler tính từ **6400m** xuống 2700m. Một request 1200m vẫn có thể không được chấp nhận vì requested headroom chỉ **1100m**.

Ngược lại, nếu requests chỉ chiếm 2500m nhưng usage memory tăng cao gần sức chứa thực, scheduler có thể vẫn thấy ngân sách requests đủ để đặt Pod mới. Pod đó có thể gặp **memory pressure/eviction** nếu workload thực tế vượt những gì requests phản ánh.

**Không dùng một con số usage thay trực tiếp cho request headroom và ngược lại.**

## 6. Node usage là dữ liệu quan sát, không phải ngân sách đã cam kết

**kubectl top** thường lấy resource metrics thông qua metrics-server (khi được cài và hoạt động), nguồn cuối liên quan metrics của kubelet. Dữ liệu có thời điểm lấy mẫu, độ trễ và semantics đo riêng.

~~~bash
kubectl top nodes
kubectl top pods -A
kubectl -n staging top pods --containers
~~~

Thông tin thường thấy:

| Đầu ra | Nội dung chính | Không phải |
| --- | --- | --- |
| **kubectl top node** | CPU/memory usage được đo tại thời điểm/cửa sổ nhất định | Tổng requests đã cam kết |
| **kubectl top pod** | CPU/memory usage của các container trong Pod | Request/limit khai báo |
| **kubectl describe node** phần Allocated resources | Tổng requests/limits tính theo Pod spec | Memory working set hoặc CPU usage live |
| **kubectl get pod -o yaml** | resources.requests/limits và status | Đồ thị usage lịch sử |
| Hệ thống Prometheus/Grafana | Các time series đo theo metric cụ thể | Tự động tương đương scheduling headroom |

**CPU usage** là tốc độ sử dụng CPU được tổng hợp trên một cửa sổ thời gian. **Memory usage** thường là một chỉ số loại working set hay metric được pipeline cung cấp, không nhất thiết tương đương total RSS hoặc lượng RAM có thể reclaim ngay lập tức. Một số dashboard bao gồm hoặc loại trừ các lớp cache/system memory khác nhau.

Vì vậy, khi so hai số, luôn kiểm tra **nguồn, định nghĩa metric, timestamp, cửa sổ lấy mẫu và đơn vị**.

### 6.1. Tại sao kubectl top có thể không hoạt động?

Nếu cluster không triển khai metrics-server hoặc metrics API gặp lỗi, kubectl top có thể báo không lấy được metrics. Điều này **không có nghĩa scheduler không thể xếp lịch**; scheduler vẫn có resource requests và Node Allocatable từ API.

Ví dụ:

~~~bash
kubectl top pods -n staging
~~~

Nếu lệnh thất bại, tiếp tục dùng **kubectl get/describe** và observability stack được tổ chức cấp, thay vì cài thêm thành phần cluster-wide trong bài lab.

### 6.2. Không dùng usage snapshot để quyết định requests một cách máy móc

Nếu ứng dụng sử dụng 80m CPU lúc nhàn rỗi, không nên lập tức đặt request 80m. Cần xem:

- p50/p95/p99 usage trong chu kỳ đại diện.
- Spike khi traffic tăng và thời gian startup/warmup.
- Latency/SLO khi có CPU contention.
- Memory working set, heap/off-heap và mức peak thật.
- Số replica, HPA, kiến trúc và ảnh hưởng của rolling update.
- Ảnh hưởng của node overcommit và những Pod cạnh tranh khác.

Requests là **cam kết để vận hành ổn định trong trường hợp node bận**, không chỉ là ảnh chụp một thời điểm.

## 7. Scheduler không xét một con số “free CPU” duy nhất

Quy trình khái quát của scheduler:

~~~mermaid
flowchart TD
    A["Pod Pending / chưa được gán node"] --> B["Đọc effective resource requests của Pod"]
    B --> C["Lọc node theo Allocatable - requests đã cam kết"]
    C --> D{"Còn node phù hợp?"}
    D -->|Không| E["Pending / Unschedulable; xem Events"]
    D -->|Có| F["Kiểm tra taints, affinity, volume, topology, port, Pod count..."]
    F --> G{"Có node qua tất cả bộ lọc?"}
    G -->|Không| E
    G -->|Có| H["Score / chọn node"]
    H --> I["Reserve/Bind Pod và kubelet chạy container"]
    I --> J["Đo usage thực tế; kiểm tra pressure/limits"]
~~~

Đây là sơ đồ học tập, không phải bản sao thứ tự từng scheduler plugin trong mọi phiên bản. Điểm quan trọng là scheduler phải xét **ràng buộc khai báo cùng trạng thái scheduling**, không dựa duy nhất vào CPU/memory usage đo được.

### 7.1. Fragmentation: tổng còn đủ nhưng không node nào đủ

Giả sử hai node cùng allocatable **4 CPU và 8Gi**:

| Node | CPU headroom theo requests | Memory headroom theo requests |
| --- | ---: | ---: |
| worker-a | 1 CPU | 6Gi |
| worker-b | 3 CPU | 1Gi |
| **Tổng trên hai node** | **4 CPU** | **7Gi** |

Pod mới yêu cầu **2 CPU và 2Gi**. Tổng headroom toàn cluster đủ, nhưng:

- worker-a không đủ **2 CPU**.
- worker-b không đủ **2Gi memory**.

Không có node đơn lẻ thỏa **cả hai** tài nguyên, nên Pod Pending với **Insufficient cpu/memory** dù cộng toàn cụm vẫn “thừa”.

Đây là **fragmentation**. Không giải quyết bằng cách trừ tổng requests toàn cluster rồi tuyên bố Pod chắc chắn chạy được.

### 7.2. Những ràng buộc khác vẫn có thể chặn Pod

Pod có thể Pending dù requested headroom trên một node đủ vì:

- Node có **taint NoSchedule** mà Pod không tolerates.
- **nodeSelector/required nodeAffinity** không khớp.
- Volume/PVC chỉ attach được ở topology khác.
- **Pod count** trên node đã đạt giới hạn.
- HostPort bị chiếm hoặc tài nguyên thiết bị mở rộng (GPU) không đủ.
- **Topology spread**, pod affinity/anti-affinity hoặc policy khác không cho placement.

Khi chẩn đoán, đọc **Events của Pod** thay vì chỉ nhìn biểu đồ CPU.

## 8. Effective Pod requests không phải lúc nào cũng là tổng mọi container

Với Pod có các **container ứng dụng thông thường**, scheduler tính tổng requests tương ứng:

~~~yaml
spec:
  containers:
    - name: api
      resources:
        requests:
          cpu: 200m
          memory: 256Mi
    - name: proxy
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
~~~

Trong ví dụ đơn giản:

~~~text
Pod CPU request = 200m + 100m = 300m
Pod memory request = 256Mi + 128Mi = 384Mi
~~~

### 8.1. Init container thông thường

Với init containers chạy tuần tự và kết thúc trước khi app container chạy, cách tính Pod effective request cơ bản sử dụng **giá trị lớn hơn giữa tổng request các app containers và request lớn nhất trong các init containers** cho từng resource (cộng Pod overhead nếu có).

Ví dụ:

~~~yaml
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo preparing"]
      resources:
        requests:
          cpu: 700m
          memory: 64Mi
  containers:
    - name: api
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 200m
          memory: 256Mi
    - name: proxy
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
~~~

Trong mô hình **init container tuần tự thông thường** này:

~~~text
CPU effective request = max(700m, 200m + 100m) = 700m
Memory effective request = max(64Mi, 256Mi + 128Mi) = 384Mi
~~~

**Không áp dụng công thức đơn giản này cho mọi Pod hiện đại** mà không xét chi tiết. Các **restartable init containers/sidecars** có thể chạy cùng app containers nên công thức tính effective resources khác; Kubernetes cũng có các cơ chế **Pod-level resources** và **Pod overhead** tùy phiên bản/tính năng. Khi có những thành phần đó, phải đọc tài liệu tương ứng với cluster và quan sát Pod spec đã được admission mặc định hóa.

### 8.2. Pod overhead và RuntimeClass

Nếu Pod dùng **RuntimeClass** có overhead, scheduler có thể tính thêm **Pod overhead** ngoài requests của các container. Một Pod dùng sandbox runtime khác có thể có overhead đáng kể so với container thông thường.

~~~text
Effective Pod request
  = component requests theo semantics Pod
  + Pod overhead (nếu có)
~~~

Node.status.allocatable là ngân sách **cho Pods**, nhưng scheduler cần tính đúng lượng request của toàn Pod, không chỉ lấy container chính rồi bỏ qua init container và sandbox overhead.

## 9. Requests và limits ảnh hưởng runtime khác nhau

### 9.1. CPU request và CPU limit

- **CPU request** giúp scheduler biết budget CPU của Pod và ảnh hưởng cơ chế chia CPU khi nhiều container cạnh tranh.
- **CPU limit** thường được thực thi bằng cơ chế quota/throttling của CPU cgroup trên Linux (khi được cấu hình và hỗ trợ).
- Khi node rảnh, container **không có CPU limit** có thể dùng nhiều CPU hơn request.
- Khi có CPU limit thấp, container có thể bị **throttle** ngay cả khi node tổng thể còn CPU rảnh.
- CPU throttle có thể làm tăng latency, thời gian startup và timeout của liveness/readiness nếu ứng dụng bị thiếu CPU.

Ví dụ một container:

~~~yaml
resources:
  requests:
    cpu: 100m
  limits:
    cpu: 200m
~~~

Nếu workload muốn dùng 800m CPU trong lúc xử lý request, CPU limit **200m** có thể khiến nó bị throttle. **CPU usage quan sát 200m** không chứng minh ứng dụng chỉ cần 200m; có thể nó đang bị giới hạn và không nhận được phần tài nguyên mong muốn.

### 9.2. Memory request và memory limit

- **Memory request** phục vụ quyết định scheduling và ảnh hưởng một số cơ chế bảo vệ/eviction.
- **Memory limit** là ràng buộc cgroup/runtime; quá ngưỡng có thể khiến process bị **OOMKilled**.
- Memory thường không bị “throttle” giống CPU như một chính sách mặc định chung; một quá trình dùng vượt ngưỡng có thể bị giết.
- **OOMKilled** cần xác minh bằng **lastState.terminated.reason**, Events và memory metrics, không suy luận chỉ từ exit code.
- Một Pod có memory usage vượt request nhưng dưới limit vẫn có thể đang chạy; tuy nhiên rủi ro khi node có **memory pressure** tăng lên.

Ví dụ:

~~~yaml
resources:
  requests:
    memory: 128Mi
  limits:
    memory: 256Mi
~~~

Nếu ứng dụng thường dùng 220Mi, nhưng request chỉ 128Mi, scheduler có thể đặt nhiều Pod hơn mức sử dụng thực tế cho phép. Khi các Pod đều tăng memory đồng thời, node có thể pressure/evict, dù từng container chưa vượt limit riêng.

### 9.3. Tổng limits có thể lớn hơn Allocatable

Scheduler thường xét **requests**, không đặt điều kiện rằng tổng tất cả **CPU/memory limits** phải nhỏ hơn Node Allocatable. Vì thế một node có thể có tổng limits vượt allocatable, gọi chung là **overcommit**.

Overcommit CPU thường được quản lý qua chia sẻ và throttling; overcommit memory có rủi ro cao hơn vì RAM hữu hạn và có thể dẫn đến OOM/eviction.

**Không tăng limits vô hạn để giải quyết Pending vì Insufficient cpu**. Nếu Pod Pending vì requests lớn, limits khác requests sẽ không giải quyết mâu thuẫn placement.

## 10. QoS classes và node pressure

Kubernetes phân loại Pod thành các nhóm QoS truyền thống:

| QoS | Đặc điểm thường gặp | Ý nghĩa khái quát |
| --- | --- | --- |
| **Guaranteed** | Mọi container có CPU/memory request và limit tương ứng bằng nhau theo điều kiện API/QoS | Được ưu tiên bảo vệ hơn trong một số cơ chế khi node pressure |
| **Burstable** | Có request/limit nhưng không thỏa toàn bộ điều kiện Guaranteed | Mức bảo vệ phụ thuộc requests, usage, priority và cơ chế eviction |
| **BestEffort** | Không có CPU/memory request/limit theo phân loại áp dụng | Dễ chịu ảnh hưởng khi node pressure |

**QoS không phải bảo đảm một Pod không bao giờ bị evict.** Pod priority, mức sử dụng thực tế so với requests, node pressure, kiểu resource và thứ tự eviction đều quan trọng. Trường hợp node bị thiếu tài nguyên nghiêm trọng có thể ảnh hưởng cả những Pod có requests phù hợp.

Ví dụ:

~~~yaml
resources:
  requests:
    cpu: 200m
    memory: 256Mi
  limits:
    cpu: 200m
    memory: 256Mi
~~~

Đây là mẫu requests=limits của một container và có thể góp phần làm Pod **Guaranteed** nếu **mọi container** và các điều kiện phân loại khác đều phù hợp. Đừng suy QoS của cả Pod từ một container đơn lẻ.

### 10.1. Khi nào kubelet evict Pod?

Kubelet giám sát các tín hiệu pressure như memory, ephemeral-storage và PID. Khi vượt ngưỡng và không thể giải phóng tài nguyên đủ mức, kubelet có thể evict Pod theo quy tắc. Điều này khác với:

- **OOMKilled của container:** bị kill do giới hạn memory hoặc điều kiện OOM liên quan.
- **Pending/Unschedulable:** scheduler chưa đặt Pod vì requests/constraints.
- **CPU throttling:** container vẫn chạy nhưng bị hạn chế CPU time.
- **Deployment rollout:** controller chủ động thay Pod khi Pod template đổi.

Một Pod bị evict có thể được ReplicaSet/Deployment/Job tạo thay thế, nhưng điều đó không bảo đảm node còn đủ capacity để đặt Pod mới.

## 11. ResourceQuota và LimitRange không phải Node Allocatable

**ResourceQuota** và **LimitRange** là chính sách quản lý tài nguyên **ở cấp namespace**, khác ngân sách tài nguyên trên từng node.

### 11.1. ResourceQuota

Ví dụ namespace có quota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: workload-budget
  namespace: staging
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
~~~

Quota giới hạn tổng requests/limits được khai báo trong namespace. Một Pod có thể bị API **từ chối tạo** vì quota dù node vẫn còn tài nguyên; ngược lại, namespace còn quota không có nghĩa scheduler tìm được node vừa requests.

~~~bash
kubectl -n staging get resourcequota
kubectl -n staging describe resourcequota workload-budget
~~~

### 11.2. LimitRange

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: staging
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      min:
        memory: 32Mi
      max:
        memory: 2Gi
~~~

LimitRange có thể điền **defaults** hoặc enforce min/max cho container theo policy. Vì vậy một manifest không khai báo resources có thể nhận requests/limits sau admission và **Pod thực tế khác với YAML nguồn**.

Ngoài ra, với một số trường hợp chỉ khai báo CPU/memory limit mà thiếu request, cơ chế defaulting của Kubernetes có thể dùng **limit làm request** nếu không có default request khác. Đừng suy rằng **không khai báo request = scheduler không tính request**; đọc Pod live sau admission.

~~~bash
kubectl -n staging get limitrange
kubectl -n staging describe limitrange container-defaults
kubectl -n staging get pod <pod-name> -o yaml
~~~

## 12. DaemonSet, hệ thống node và overhead thực tế

Agent logging, metrics, CNI hoặc CSI thường chạy theo **DaemonSet** trên các node phù hợp. Các Pod đó cũng tiêu thụ resource requests/limits trong ngân sách node. Một node có 8 CPU không chỉ dành cho ứng dụng của bạn.

~~~text
Node Allocatable
  ├─ Agent logging DaemonSet requests
  ├─ Metrics/CNI/CSI DaemonSet requests
  ├─ Workloads namespace A requests
  ├─ Workloads namespace B requests
  └─ Requested headroom
~~~

Chênh lệch **Capacity - Allocatable** đã phản ánh các cơ chế dự trữ tài nguyên node tương ứng, nhưng **không có nghĩa mọi DaemonSet requests được khấu trừ sẵn trong chênh lệch đó**. DaemonSet Pod là Pod workload và requests của chúng phải được tính trong tổng requests đã phân bổ trên node.

Khi cluster autoscaler thêm node, mỗi node mới có thể cần thêm một số DaemonSet Pods. Capacity hữu dụng cho workload mới vì vậy có thể nhỏ hơn allocatable thuần túy nếu chưa trừ requests của agent cần chạy trên node.

Tương tự, khi đổi image hoặc resource requests của DaemonSet, lượng requested headroom trên **nhiều node** có thể thay đổi, ảnh hưởng scheduler của các ứng dụng khác.

## 13. CPU/memory và những resource khác

Mặc dù bài tập trung tài nguyên tính toán, quyết định placement còn có:

| Resource | Ví dụ | Lưu ý |
| --- | --- | --- |
| **ephemeral-storage** | 2Gi | Dành cho sử dụng storage tạm ở node, có thể bị eviction |
| **pods** | Node allocatable pods=110 | Giới hạn số Pod trên node |
| **hugepages-2Mi** | 64Mi | Không phải memory thông thường; cần cấu hình đúng |
| **nvidia.com/gpu** | 1 | Tài nguyên thiết bị mở rộng, không thể thay bằng CPU |
| **Pod overhead** | CPU/memory sandbox | Tùy RuntimeClass, cần tính vào effective resource budget |

**ephemeral-storage** khác PVC/PV persistent storage. Một node có nhiều RAM không có nghĩa đủ disk tạm; khi ứng dụng ghi nhiều logs/emptyDir trên node, nó có thể gặp storage pressure hoặc eviction.

GPU và extended resources có quy tắc request/limit đặc thù (ví dụ nhiều extended resources dùng request tương ứng limit). Không áp dụng công thức CPU/memory một cách thiếu kiểm tra cho mọi loại tài nguyên.

## 14. HPA, VPA và cluster autoscaler nhìn tài nguyên theo cách khác nhau

| Thành phần | Điều chỉnh chính | Dữ liệu/tín hiệu quan trọng | Giới hạn |
| --- | --- | --- | --- |
| **HPA** | Desired replica count của workload hỗ trợ scale | Metrics như CPU utilization, memory/custom/external metrics | Không trực tiếp tạo node hay chỉnh limit mọi Pod |
| **VPA** | Khuyến nghị hoặc điều chỉnh requests/limits của container theo policy | Usage lịch sử, tín hiệu sizing | Hành vi áp dụng qua recreation hoặc resize phụ thuộc controller/tính năng |
| **Cluster Autoscaler** | Số node/node group khi có yêu cầu capacity/scheduling | Pod không schedule được, requests, khả năng node group | Không sửa bug/image/taints chỉ bằng thêm node |
| **Scheduler** | Gán Pod vào node | Requests, allocatable và constraints | Không quyết định dựa trên CPU usage snapshot |

### 14.1. HPA CPU utilization dùng requests làm mẫu số

Một HPA dựa vào tỷ lệ CPU utilization thường hiểu theo dạng:

\[
\text{CPU utilization} \approx \frac{\text{CPU usage}}{\text{CPU request}}\times100\%
\]

Ví dụ một container dùng trung bình **80m CPU**, request **100m**; utilization tương ứng khoảng **80%**, không phải 80m/500m nếu limit của nó là 500m. Với nhiều Pod/containers, controller có quy tắc tổng hợp/điều chỉnh riêng; ví dụ một container chỉ dùng để minh họa mẫu số.

Nếu không có CPU requests thích hợp trên các Pod/containers liên quan, HPA theo CPU utilization có thể không tính được metric hoặc không scale như dự kiến. Tăng requests làm **tỷ lệ utilization đo theo requests giảm** khi usage giữ nguyên, nhưng cũng khiến scheduler khó xếp lịch hơn. Vì vậy sizing requests ảnh hưởng cả **placement và autoscaling**.

### 14.2. VPA và thay đổi resource

VPA có thể đề xuất requests/limits theo usage lịch sử và chính sách; cách áp dụng thay đổi phụ thuộc khả năng cluster, cơ chế eviction/recreation hoặc in-place resize. Không coi đổi requests trong Pod template Deployment là auto-resize tất cả Pod đang chạy; thay Pod template thông thường gây rollout.

Cần xem tương tác giữa VPA và HPA nếu hai controller cùng điều chỉnh dựa trên CPU/memory; phối hợp chính sách thay vì để vòng điều khiển mâu thuẫn.

### 14.3. Cluster Autoscaler không đơn thuần đọc kubectl top

Cluster Autoscaler thường mở rộng node pool khi các Pod phù hợp không thể schedule do thiếu khả năng node và việc thêm node có thể giúp chúng chạy. Một cluster có **CPU usage 90%** nhưng mọi Pod đã schedule có thể không tự được scale up chỉ vì một biểu đồ top cao.

Ngược lại, một Pod Pending do requests 4 CPU có thể thúc đẩy quyết định mở rộng node dù usage của các node hiện tại thấp, nếu node group có kích thước phù hợp và chính sách autoscaler cho phép.

## 15. Lab: Deployment requests/limits và đọc node headroom

Lab dùng Deployment nhỏ với **hai Pod BusyBox**. Mục tiêu là quan sát resource requests đã khai báo, node placement và usage thực tế, không tạo tải CPU/memory lớn. **Chỉ chạy trong cluster thử nghiệm hoặc namespace lab được cấp.**

### Bước 1 — Kiểm tra context và quyền

~~~bash
kubectl config current-context
kubectl auth can-i create namespaces
kubectl create namespace compute-lab
kubectl auth can-i create deployments -n compute-lab
kubectl auth can-i get pods -n compute-lab
kubectl auth can-i get nodes
~~~

Nếu namespace đã tồn tại, xác nhận đó là phạm vi lab riêng. Nếu không có quyền tạo Namespace, dùng namespace thử nghiệm đã cấp và đổi **metadata.namespace** cùng các lệnh **-n** tương ứng.

Quyền **get nodes** có thể bị giới hạn vì Node là tài nguyên cluster-scoped; nếu không có quyền, vẫn có thể học phần Pod resources và dùng thông tin node do người quản trị cung cấp.

### Bước 2 — Lưu manifest compute-demo.yaml

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: compute-demo
  namespace: compute-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: compute-demo
  template:
    metadata:
      labels:
        app.kubernetes.io/name: compute-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 3600"]
          resources:
            requests:
              cpu: 50m
              memory: 24Mi
            limits:
              cpu: 200m
              memory: 96Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
~~~

**Dự kiến từ manifest**:

- Một Pod có request **50m CPU + 24Mi memory**.
- Một Pod có limit **200m CPU + 96Mi memory**.
- Hai Pod có tổng request **100m CPU + 48Mi memory** nếu không phát sinh overhead/containers khác.
- Hai Pod có tổng limit container tương ứng **400m CPU + 192Mi memory**.
- **Usage thực tế** của tiến trình sleep thường thấp hơn CPU request; memory usage không nhất thiết bằng request, và phải đo mới biết.

Đây là cấu hình minh họa nhỏ; cluster có LimitRange/ResourceQuota hoặc Admission policy có thể thêm ràng buộc. Không suy rằng manifest chắc chắn được chấp nhận trên mọi cluster.

### Bước 3 — Dry-run, apply và quan sát Pod

~~~bash
kubectl apply --dry-run=server -f compute-demo.yaml
kubectl apply -f compute-demo.yaml
kubectl -n compute-lab rollout status deployment/compute-demo --timeout=180s
kubectl -n compute-lab get pods \
  -l 'app.kubernetes.io/name=compute-demo' -o wide
~~~

**--dry-run=server** kiểm tra schema/admission mà không tạo Pod chạy thật. Khi rollout hoàn tất, Pod có thể nằm trên cùng node hoặc hai node khác nhau. **Deployment không mặc định đảm bảo mỗi node một Pod**; không diễn giải việc hai Pod cùng node là lỗi.

Đọc resources từ Pod live để kiểm tra ảnh hưởng defaulting:

~~~bash
kubectl -n compute-lab get pods \
  -l 'app.kubernetes.io/name=compute-demo' -o yaml
kubectl -n compute-lab describe deployment compute-demo
~~~

Tìm **spec.containers[*].resources.requests** và **limits** trong từng Pod.

### Bước 4 — Xác định node mà Pod đã được đặt

~~~bash
kubectl -n compute-lab get pods \
  -l 'app.kubernetes.io/name=compute-demo' \
  -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase
~~~

Nếu hai Pod cùng node, node đó nhận request của cả hai Pod. Nếu mỗi Pod ở một node, mỗi node nhận phần request của một Pod. Không cộng request cả Deployment rồi trừ vào **từng node**; phải phân bổ theo node thực tế.

### Bước 5 — Đọc capacity, allocatable và allocated requests

Nếu có quyền đọc Node:

~~~bash
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CPU:.status.capacity.cpu,ALLOC_CPU:.status.allocatable.cpu,MEM:.status.capacity.memory,ALLOC_MEM:.status.allocatable.memory
kubectl describe node <node-name>
~~~

Trong **kubectl describe node <node-name>**, tìm mục **Allocated resources**. Nó thường hiển thị tổng **Requests** và **Limits** từ những Pod đang được tính trên node, đồng thời có phần trăm tương ứng. Đây **không phải CPU/memory usage live**.

Lập bảng nhỏ từ kết quả thật:

| Trường cần ghi | Ý nghĩa |
| --- | --- |
| CPU Allocatable | Budget CPU node cho Pod |
| Memory Allocatable | Budget memory node cho Pod |
| Allocated CPU requests | Tổng request CPU Pod đã đặt |
| Allocated memory requests | Tổng request memory Pod đã đặt |
| CPU requested headroom | Allocatable CPU trừ allocated CPU requests |
| Memory requested headroom | Allocatable memory trừ allocated memory requests |

Các con số có thể thay đổi ngay trong lúc đọc vì hệ thống khác đang scheduling/terminating Pod; cách tính là **ảnh chụp gần đúng của trạng thái hiện tại**, không phải lock chặn tất cả thay đổi đồng thời.

### Bước 6 — So với usage đo được

Nếu cluster có metrics-server:

~~~bash
kubectl top nodes
kubectl -n compute-lab top pods --containers
~~~

So các mức:

- **Requests** theo YAML/Pod spec.
- **Limits** theo YAML/Pod spec.
- **Usage** từ kubectl top.
- **Allocatable** và tổng allocated requests từ Node.

Không ngạc nhiên nếu CPU usage của sleeper gần **0m** trong khi request vẫn **50m mỗi Pod**. Scheduler vẫn tính request. Khi xem memory, giải thích phần usage theo phương pháp đo, không suy ra chính xác RAM trống từ một giá trị top.

Nếu metrics API không có, ghi nhận là **usage chưa được xác minh**; không tự dùng **Allocated resources** làm usage.

### Bước 7 — Minh họa Insufficient resources bằng suy luận, không gây áp lực thật

**Không tạo Pod yêu cầu hàng chục GiB chỉ để làm cluster Pending** trong bài lab. Thay vào đó, dùng thông tin Node Allocatable/Allocated thực tế hoặc ví dụ lý thuyết ở phần 5–7 để phân tích một Pod ứng viên:

~~~yaml
resources:
  requests:
    cpu: "2"
    memory: 4Gi
~~~

Đoạn này **chỉ để tính toán trên giấy**, không phải manifest Pod phải apply. Với mỗi node, hỏi:

~~~text
CPU headroom theo requests >= 2000m ?
Memory headroom theo requests >= 4Gi ?
Taints/affinity/volume/pod count có phù hợp ?
~~~

Nếu một trong những điều kiện cần không thỏa, Pod không thể được scheduler chấp nhận trên node đó. Server dry-run **không chạy scheduler** và không chứng minh Pod sẽ thực sự được đặt trên node nào.

### Bước 8 — Dọn lab

~~~bash
kubectl -n compute-lab delete deployment compute-demo --ignore-not-found
~~~

Chỉ xóa namespace **compute-lab** nếu do bạn tạo riêng và đã xác minh không có tài nguyên người khác.

## 16. Quy trình chẩn đoán: “node còn trống mà Pod vẫn Pending”

### 16.1. Đầu tiên, đọc Events của Pod

~~~bash
kubectl -n production get pods -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

Một Event có thể báo:

~~~text
0/3 nodes are available: 2 Insufficient cpu, 1 Insufficient memory.
~~~

Đây là thông báo minh họa. Scheduler đã xét request Pod và node resources; cần đọc cụ thể Pod đó muốn gì và từng node có gì.

### 16.2. Đọc request/limit thật của Pod

~~~bash
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production get deployment <deployment-name> -o yaml
~~~

Xem:

- Mọi container, init container và sidecar.
- Resources requests/limits sau admission.
- Pod overhead/RuntimeClass nếu có.
- Pod-level requests nếu cluster dùng tính năng tương ứng.
- Namespace LimitRange, ResourceQuota.
- NodeSelector/affinity, tolerations và PVC topology.

Không chỉ nhìn resource của container tên **app** rồi bỏ qua một init container request 4 CPU.

### 16.3. Đọc node allocatable và allocated resources

~~~bash
kubectl get nodes -o wide
kubectl describe node <node-name>
~~~

Nếu Pod request CPU 2 core nhưng mọi node phù hợp chỉ có requested headroom 1 core, cách giải quyết có thể là:

- Right-size requests dựa trên dữ liệu đo và SLO, **nếu request thực sự dư quá nhiều**.
- Scale out node pool với capacity phù hợp.
- Điều chỉnh placement/anti-affinity nếu nó làm tập node ứng viên quá hẹp.
- Giảm workload hoặc dọn Pod không còn cần thiết **theo quy trình**.
- Tách một công việc quá lớn thành những phần nhỏ khi kiến trúc cho phép.

**Không sửa request xuống mức cực thấp chỉ để Pod schedule rồi bị OOM/evict.** Mục tiêu là cân bằng giữa tỷ lệ sử dụng và tính ổn định.

### 16.4. So cùng lúc usage và SLO

~~~bash
kubectl top nodes
kubectl -n production top pods --containers
~~~

Nếu metrics sẵn có, so usage lịch sử với requests/limits. Một CPU limit quá thấp gây throttling có thể cần tăng limit hoặc thay profile tài nguyên; một memory request thấp hơn nhiều mức dùng ổn định có thể khiến node overcommit memory và evict khi tải cao.

Đừng lấy snapshot một phút làm cơ sở tối ưu tài nguyên cho cả mùa cao điểm.

## 17. Bảng triệu chứng và cách phân biệt

| Triệu chứng | Không nên kết luận vội | Kiểm tra đúng |
| --- | --- | --- |
| Node CPU usage thấp nhưng Pod Pending | Scheduler sai | CPU requests đã cam kết, effective Pod request, constraints |
| Tổng cluster requests còn dư nhưng Pod Pending | Chỉ cần cộng tổng capacity | Headroom trên **từng node**, fragmentation |
| CPU usage sát limit, latency cao | Request quá thấp là nguyên nhân duy nhất | CPU throttling, CPU limit, load, SLO |
| Memory usage vượt request | Chắc chắn sẽ OOM ngay | Memory limit, node pressure, QoS, headroom |
| Container OOMKilled | Scheduler dùng sai CPU request | Memory limit, heap/working set, Events |
| Pod Evicted vì memory pressure | Đồng nghĩa container vượt memory limit | Node pressure, requests/usage, eviction reason |
| Namespace còn quota nhưng Pod Pending | Node chắc chắn đủ | Node allocatable/requests và scheduling constraints |
| Node rảnh nhưng API từ chối Pod | Chỉ do scheduler | ResourceQuota, LimitRange, admission, RBAC |
| Pod Running nhưng HPA CPU không scale | CPU usage chắc quá thấp | CPU requests/metrics, HPA conditions và target |
| Cluster autoscaler không thêm node khi top 90% | Autoscaler hỏng | Có unschedulable Pod phù hợp, node group và chính sách không |
| Deployment scale thêm làm Pod Pending | Deployment rollout lỗi image | Replica requests, node budget, quota, affinity |
| DaemonSet rollout làm nhiều Pod Pending | Chỉ Deployment gây tải | Node agent overhead, requests/limits, maxUnavailable |
| kubectl top không có dữ liệu | Node không tiêu thụ CPU | Metrics API/metrics-server và monitoring pipeline |
| Node Allocatable thấp hơn Capacity | OS hiện đang sử dụng đúng phần chênh | Kubelet reservations/eviction budget |
| CPU limit lớn hơn request | Scheduler dành đúng bằng limit | Scheduler xét requests (và các ràng buộc khác) |

## 18. Quy tắc sizing requests/limits an toàn

### 18.1. Sizing CPU

1. Đo CPU usage theo traffic đại diện và các giai đoạn startup.
2. Xem CPU throttling và latency khi có giới hạn.
3. Đặt request phản ánh mức tài nguyên cần để duy trì SLO trong tranh chấp.
4. Cân nhắc CPU limit theo chính sách tenant/noisy neighbor; không đặt quá thấp chỉ vì usage trung bình nhỏ.
5. Kiểm tra tỷ lệ **usage/request** khi thiết kế HPA; mục tiêu utilization phụ thuộc request.

### 18.2. Sizing memory

1. Đo working set và peak theo thời gian, không chỉ snapshot lúc nhàn rỗi.
2. Hiểu heap, off-heap, cache, runtime overhead, native library và worker concurrency.
3. Đặt request đủ phản ánh memory cần để tránh placement quá dày.
4. Đặt limit với biên phù hợp, kiểm chứng không OOM ở spike và GC/warmup.
5. Quan sát node pressure, eviction và ảnh hưởng khi nhiều Pod đồng thời tăng memory.

### 18.3. Đánh giá trước khi tăng replicas

Giả sử một Deployment có mỗi Pod request **500m CPU + 512Mi memory**, đang chạy 4 Pod và muốn tăng lên 8 Pod. Riêng 4 Pod mới làm tổng requests tăng thêm:

~~~text
CPU: 4 x 500m = 2000m (2 CPU)
Memory: 4 x 512Mi = 2048Mi (2Gi)
~~~

Nhưng scheduler phải **đặt từng Pod** vào những node phù hợp. Tổng requested headroom cluster bằng 2 CPU + 2Gi chưa đủ chứng minh scale sẽ thành công nếu tài nguyên phân mảnh hoặc các node ứng viên bị giới hạn affinity/taints.

Nếu Deployment dùng **RollingUpdate maxSurge**, khi nâng image và scale đồng thời có thể tồn tại Pod bổ sung tạm thời; nên tính capacity cho **trạng thái chuyển tiếp** chứ không chỉ steady state.

### 18.4. Không tối ưu bằng cách xóa requests hết mức

Requests quá cao dẫn đến underutilization và Pod Pending; requests quá thấp làm scheduler overpack node, tăng rủi ro resource contention/eviction. Một chiến lược tốt là tối ưu theo **SLO, usage lịch sử, spike, độ tin cậy và chi phí**, không đặt requests bằng zero hoặc bằng mức thấp nhất từng thấy.

## 19. Checklist trước khi đưa workload lên cluster

1. **Đơn vị CPU/memory** đúng chưa? Có nhầm **m** với **Mi** không?
2. Có khai báo **requests và limits** cho mọi container phù hợp chưa?
3. Có init containers, restartable sidecars, Pod overhead hoặc Pod-level resources ảnh hưởng effective request không?
4. Node **Capacity và Allocatable** chênh vì những cơ chế dự trữ nào?
5. Đã tính requests của **DaemonSet/system agents** vào node budget chưa?
6. Đã xem requested headroom **từng node**, không chỉ tổng cluster, chưa?
7. Pod có nodeSelector/affinity/taints/volume/topology làm tập node bị thu hẹp không?
8. Namespace có ResourceQuota và LimitRange mặc định hóa resource requests/limits không?
9. Có dữ liệu usage theo traffic đại diện, peak, throttling và OOM history không?
10. CPU limits có làm latency/throughput xấu dù node còn CPU rảnh không?
11. Memory requests có thấp hơn nhiều mức dùng ổn định không, làm tăng rủi ro node pressure?
12. HPA có CPU requests và metrics chính xác để tính utilization không?
13. Cluster autoscaler/node groups có cung cấp được loại node mà Pod cần không?
14. Khi rolling update, maxSurge có cần capacity bổ sung không?
15. Nếu metrics-server không có, có nguồn metrics khác hay chỉ dữ liệu khai báo?
16. Đã thử **server dry-run**, kiểm tra context/namespace và Pod Events trước khi thay đổi production chưa?
17. Có dashboard/alert cho **Pending/Unschedulable, throttling, OOMKilled, eviction** không?
18. Đã cập nhật nguồn desired state qua GitOps/Helm thay vì chỉ sửa tay trên cluster chưa?

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Node CPU usage 30% nghĩa 70% còn để scheduler cấp phát” | Placement tính requests đã cam kết và constraints |
| “Capacity bằng Allocatable” | Node có các ngân sách giữ lại/giới hạn khác |
| “Allocated resources trong describe node là CPU usage” | Đó chủ yếu là requests/limits tính từ Pod specs |
| “Request 500m nghĩa container luôn chiếm 0,5 core” | Request là cơ sở scheduling/chia CPU, không phải usage cố định |
| “Limit 500m làm scheduler dành 500m” | CPU scheduling chủ yếu dùng request, limit có vai trò runtime |
| “Tổng CPU limits phải nhỏ hơn Allocatable” | Kubernetes có thể cho tổng limits vượt allocatable |
| “Memory usage trên request nghĩa OOM ngay” | OOM thường liên quan limit và điều kiện memory; pressure là tình huống khác |
| “OOMKilled đồng nghĩa Pod bị scheduler từ chối” | OOM là vấn đề runtime, Pending là scheduling |
| “CPU throttling giống memory OOM” | CPU quota giới hạn CPU time, memory limit có thể kill process |
| “Tổng cluster còn đủ CPU/memory thì Pod sẽ chạy” | Từng node cần đủ cả hai và thỏa ràng buộc khác |
| “kubectl top là nguồn duy nhất scheduler đọc” | Scheduler dùng khai báo và trạng thái scheduling; top là metrics quan sát |
| “Chỉ tính container chính là đủ” | Init, sidecars, Pod overhead có thể làm effective request tăng |
| “Quota namespace còn đủ nghĩa node đủ” | ResourceQuota khác Node Allocatable |
| “Không khai báo request nghĩa request luôn bằng 0” | Admission/defaulting có thể điền request |
| “HPA CPU utilization là usage/limit” | Thường dựa trên usage/request |
| “Tăng replicas luôn tăng số Pod chạy” | Pod mới có thể Pending do requests/constraints |
| “CPU usage thấp nghĩa request đã được sizing sai” | Cần xét peak, SLO và cạnh tranh tài nguyên |
| “Pod Ready nghĩa node không bị pressure” | Readiness của ứng dụng khác node resource pressure |

## 21. Câu hỏi tự kiểm tra

1. Phân biệt **Capacity**, **Allocatable**, **Requests**, **Limits** và **Usage** của Kubernetes.
2. Vì sao một Pod request **1200m CPU** có thể Pending dù node chỉ đang dùng **2700m** trên **7500m Allocatable**?
3. Node có Allocatable **14Gi**, tổng requests **10Gi**. Requested headroom lý thuyết là bao nhiêu? Điều đó có đảm bảo Pod mới chạy được không?
4. Vì sao tổng tài nguyên trống của hai node không đủ chứng minh một Pod lớn được schedule?
5. **500m CPU** bằng bao nhiêu CPU? **1Gi** bằng bao nhiêu Mi? Vì sao memory **400m** dễ gây nhầm?
6. CPU **request** và **limit** khác nhau thế nào dưới áp lực CPU?
7. Một container memory request 128Mi, limit 256Mi, usage 220Mi. Điều gì đúng, điều gì chưa thể kết luận?
8. **OOMKilled** khác **Evicted** và **Pending: Insufficient memory** như thế nào?
9. Với hai app containers request 200m/256Mi và 100m/128Mi, Pod effective request cơ bản là bao nhiêu?
10. Nếu thêm init container tuần tự request **700m CPU + 64Mi memory**, kết quả effective request đơn giản thay đổi ra sao?
11. Tại sao cần xét sidecar và Pod overhead khi tính effective requests?
12. Vì sao DaemonSet logging/metrics làm giảm requested headroom trên node nhưng không tự được trừ trọn trong Capacity - Allocatable?
13. **ResourceQuota** và **LimitRange** khác Node Allocatable ở điểm nào?
14. HPA có CPU usage 80m và request 100m. Utilization xấp xỉ bao nhiêu? Nếu limit là 500m, mẫu số có đổi không?
15. Khi **kubectl top nodes** báo usage thấp nhưng Pod Pending, bạn sẽ kiểm tra những lệnh nào theo thứ tự?
16. Tại sao phải xem CPU throttling khi CPU usage đo được nằm đúng ở mức limit?
17. Vì sao cluster autoscaler có thể mở rộng node khi usage thấp, hoặc không mở rộng dù usage cao?
18. Một Deployment muốn thêm 4 Pod mỗi Pod request 500m + 512Mi. Ngân sách requests tăng thêm bao nhiêu, và cần kiểm tra gì trước khi scale?
19. Server dry-run có xác minh một Pod chắc chắn schedule lên node phù hợp không? Vì sao?
20. Requests nên dựa vào usage trung bình lúc nhàn rỗi hay dữ liệu lịch sử/SLO? Giải thích.

**Ghi nhớ:** **Capacity** là tổng tài nguyên node, **Allocatable** là ngân sách dành cho Pod, **Requests** là lượng scheduler tính vào ngân sách, **Limits** là giới hạn runtime và **Usage** là số đo thực tế. Để giải thích một Pod Pending, hãy bắt đầu từ **effective Pod requests + Node Allocatable - requests đã cam kết + các ràng buộc scheduling**. Để giải thích ứng dụng chậm, OOM hoặc bị evict, cần thêm **metrics usage, throttling, memory pressure, Pod conditions và Events**. Không dùng một số đo thay thế cho toàn bộ các khái niệm khác.
