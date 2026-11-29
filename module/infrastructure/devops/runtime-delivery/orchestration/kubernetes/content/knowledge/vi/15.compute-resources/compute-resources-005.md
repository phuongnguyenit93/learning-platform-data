# Các lớp chất lượng dịch vụ Guaranteed, Burstable và BestEffort trong Kubernetes

## Mục tiêu học tập

Trong Kubernetes, container cần CPU và bộ nhớ (memory) để hoạt động. Khi nhiều Pod cùng chạy trên một node, scheduler phải đánh giá yêu cầu tài nguyên, còn kubelet và hệ điều hành phải xử lý việc tranh chấp CPU, thiếu bộ nhớ hoặc node bị áp lực tài nguyên. Kubernetes gán cho mỗi Pod một **QoS class (Quality of Service)**: `Guaranteed`, `Burstable` hoặc `BestEffort`. Lớp này phản ánh **cách khai báo CPU/memory requests và limits**, không phải nhãn đánh giá chất lượng ứng dụng.

Đây là bài thuộc chương **Tài nguyên tính toán** của lộ trình vận hành Kubernetes. Kiến thức về QoS kết nối việc triển khai Pod, Deployment, Service, scheduling, giám sát, autoscaling và khắc phục sự cố workload với nguyên tắc **trạng thái mong muốn và vận hành an toàn**.

Sau bài học, bạn có thể:

1. Giải thích quan hệ giữa `resources.requests`, `resources.limits` và QoS của **toàn Pod**.
2. Phân biệt chính xác điều kiện xếp loại `Guaranteed`, `Burstable` và `BestEffort`, kể cả Pod có nhiều container hoặc init container.
3. Hiểu QoS ảnh hưởng đến xử lý tranh chấp tài nguyên, node-pressure eviction và điểm OOM, nhưng **không phải cam kết tuyệt đối** về hiệu năng hay tính sẵn sàng.
4. Đọc `status.qosClass`, Pod/Node conditions, Events và metrics để xác minh trạng thái thực tế.
5. Phân tích trade-off khi chọn requests/limits, tránh CPU throttling, memory OOM, thiếu tài nguyên scheduling và lãng phí capacity.
6. Thực hành tạo ba Pod thử nghiệm tương ứng ba lớp QoS, quan sát mà không cố tình gây thiếu bộ nhớ trên cluster.

## 1. Bức tranh tổng thể: requests, limits, QoS và node

Một Pod có nhiều tầng liên quan đến tài nguyên:

~~~mermaid
flowchart LR
    A["Manifest Pod / Deployment<br/>CPU & memory requests/limits"]
    B["Admission<br/>validation, LimitRange, quota"]
    C["Scheduler<br/>đánh giá requests và node"]
    D["Kubelet + runtime<br/>thiết lập cgroups và chạy container"]
    E["Cạnh tranh tài nguyên<br/>CPU throttling, OOM, node pressure"]
    Q["Pod QoS class<br/>Guaranteed / Burstable / BestEffort"]
    A --> B --> C --> D --> E
    B --> Q
    Q -.->|"tham gia một số chính sách xử lý áp lực"| E
~~~

**Requests** và **limits** phục vụ hai mục đích khác nhau:

| Trường | Ý nghĩa chính | Điều không nên suy diễn |
|---|---|---|
| `resources.requests.cpu` | Nhu cầu CPU để scheduler tính khả năng đặt Pod; cũng ảnh hưởng trọng số phân chia CPU dưới cạnh tranh | Không có nghĩa Pod luôn được cấp một core CPU riêng, không bị chia sẻ. |
| `resources.limits.cpu` | Mức CPU được thực thi giới hạn theo cơ chế runtime/cgroup thông thường | Không bảo đảm ứng dụng không gặp latency; giới hạn có thể gây CPU throttling. |
| `resources.requests.memory` | Nhu cầu memory được scheduler tính khi bố trí Pod; góp phần vào cơ chế đánh giá khi node thiếu bộ nhớ | Không phải hard cap memory và không phải lượng RAM được giữ riêng tuyệt đối. |
| `resources.limits.memory` | Giới hạn memory của container theo cgroup | Không đảm bảo container không bị OOM; sử dụng vượt giới hạn có thể dẫn đến OOMKilled. |

Ký hiệu phổ biến:

- CPU `1000m` = 1 CPU, `250m` = 0,25 CPU, `100m` = 0,1 CPU.
- Memory `64Mi` = 64 mebibyte (64 × 2²⁰ byte), `1Gi` = 1024Mi.
- CPU dùng đại lượng **CPU time**, không phải clock speed; capacity và workload trên từng node có thể khác nhau.
- Memory tính theo byte, có khác biệt giữa hậu tố thập phân `M`/`G` và nhị phân `Mi`/`Gi`.

Scheduler chủ yếu dùng **requests** và các điều kiện ràng buộc khác (affinity, taints, topology, volumes...) để quyết định node. Sau khi chạy, CPU/memory thực tế và việc bị giới hạn chịu ảnh hưởng của runtime, cgroups, kernel, QoS và các workload khác.

### QoS do ai gán?

Kubernetes xác định QoS của Pod từ cấu hình CPU/memory liên quan, sau khi xét cấu hình thực tế được API server chấp nhận. Bạn thường đọc được nó tại:

~~~bash
kubectl -n qos-lab get pod qos-guaranteed \
  -o jsonpath='{.status.qosClass}'
~~~

Lệnh sẽ trả về `Guaranteed`, `Burstable` hoặc `BestEffort` khi trạng thái Pod đã được kubelet ghi nhận. Đây là **thuộc tính của Pod**, không phải một trường bạn đặt trực tiếp kiểu `spec.qosClass: Guaranteed`.

## 2. Ba lớp QoS: điều kiện nhận diện

### 2.1. Bảng so sánh nhanh

| Lớp QoS | Điều kiện cốt lõi trong mô hình resources cấp container | Đặc điểm vận hành |
|---|---|---|
| **Guaranteed** | **Mỗi container** (kể cả init container thường) có request và limit cho **cả CPU lẫn memory**, và request **bằng** limit của từng loại tài nguyên | Khai báo tài nguyên ổn định, có lợi thế về xử lý áp lực tài nguyên theo các chính sách liên quan; đổi lại đặt chỗ scheduling cao. |
| **Burstable** | Không đạt Guaranteed nhưng có **ít nhất một** CPU/memory request hoặc limit trong Pod | Cho phép request thấp hơn limit để tận dụng dư địa node; có thể bị ảnh hưởng khi dùng vượt request. |
| **BestEffort** | Không có CPU/memory request và limit cho **bất kỳ container nào** trong Pod | Không dành CPU/memory theo requests; thường chịu nhiều rủi ro hơn khi node bị áp lực. |

**Phạm vi áp dụng:** đây là quy tắc phổ biến khi khai báo CPU/memory **ở cấp container**. Các phiên bản/tính năng mới hỗ trợ tài nguyên ở **cấp Pod** có thể mở rộng cách xác định QoS; khi dùng `spec.resources` ở cấp Pod hoặc các feature gate đặc biệt, cần đối chiếu tài liệu của đúng phiên bản cluster và quan sát `status.qosClass`. Ví dụ trong bài dùng mô hình khai báo truyền thống ở cấp container.

**Đừng nhầm:** QoS không phải ba loại Service hay ba cấp SLA được Kubernetes tự kiểm thử; nó chỉ là phân loại kỹ thuật từ resource spec.

### 2.2. `Guaranteed`: CPU và memory request phải bằng limit

Một Pod có **một container** đạt Guaranteed khi:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-guaranteed
  namespace: qos-lab
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'Guaranteed sample started'; sleep 1800"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

Cả hai cặp đều trùng:

~~~text
CPU:    request = 100m   limit = 100m
Memory: request = 64Mi  limit = 64Mi
QoS:    Guaranteed
~~~

Điều kiện phải đúng cho **tất cả container liên quan trong Pod**, không chỉ container ứng dụng chính. Nếu thêm container phụ hoặc init container không có CPU/memory request/limit tương ứng, Pod có thể mất lớp Guaranteed.

Guaranteed có thể phù hợp cho workload quan trọng, cần tài nguyên khai báo rõ ràng và dự đoán trước capacity. Nhưng:

- Request cao có thể khiến Pod **Pending** khi cluster không có node đáp ứng.
- CPU limit bằng request có thể gây **throttling** khi ứng dụng có nhu cầu burst CPU.
- Memory limit vẫn có thể gây **OOMKilled** nếu tiến trình vượt giới hạn.
- Lớp Guaranteed **không miễn nhiễm** với node failure, eviction trong mọi điều kiện, lỗi ứng dụng hoặc mất quorum.

### 2.3. `Burstable`: khai báo tài nguyên nhưng không đủ điều kiện Guaranteed

Ví dụ Pod cho phép tăng mức sử dụng trong khoảng request → limit:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-burstable
  namespace: qos-lab
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'Burstable sample started'; sleep 1800"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
~~~

Vì `50m < 250m` và `32Mi < 128Mi`, Pod không phải Guaranteed. Nó có request nên không thể là BestEffort; kết quả là **Burstable**.

Burstable còn bao gồm các trường hợp như:

- Có CPU request nhưng không đặt CPU limit.
- Có memory request và memory limit nhưng hai giá trị khác nhau.
- Chỉ khai báo request của một loại tài nguyên, ví dụ memory mà không có CPU request.
- Pod có nhiều container, trong đó một container thiếu request/limit khiến cả Pod không đủ điều kiện Guaranteed.

Đây thường là lựa chọn thực tế cho ứng dụng có mức sử dụng tài nguyên dao động: đặt request đủ sát nhu cầu bền vững/ổn định và limit đủ tránh ảnh hưởng xấu tới node. Tuy nhiên, không phải mọi workload đều nên có memory limit thấp: cần đo peak memory và hành vi OOM.

### 2.4. `BestEffort`: không khai báo CPU/memory requests hoặc limits

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-besteffort
  namespace: qos-lab
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo 'BestEffort sample started'; sleep 1800"]
~~~

Vì Pod này **không có `resources.requests` hay `resources.limits` cho CPU và memory**, nó thuộc BestEffort nếu admission không thêm các giá trị resource.

BestEffort không đồng nghĩa container luôn bị giới hạn mức CPU/memory bằng 0. Khi node còn tài nguyên, nó vẫn có thể sử dụng CPU/RAM đáng kể. Vấn đề là scheduler không dành capacity theo request CPU/memory của Pod; khi node bị áp lực, Pod BestEffort thường có nguy cơ cao hơn.

**Cảnh báo:** một `LimitRange` có default request/limit trong namespace có thể **tự thêm** resources khi tạo Pod, khiến mẫu khai báo không có resources ban đầu trở thành `Burstable` hoặc `Guaranteed`. Vì vậy luôn xem **Pod live** và `status.qosClass`, không chỉ nhìn manifest trước admission.

## 3. Quy tắc phân loại Pod: các tình huống dễ nhầm

### 3.1. Tổng quát hóa bằng cây quyết định

~~~mermaid
flowchart TD
    A["Pod sau admission<br/>xét CPU/memory"]
    B{"Mỗi container có cả<br/>CPU và memory request=limit?"}
    G["Guaranteed"]
    C{"Có ít nhất một CPU/memory<br/>request hoặc limit?"}
    U["Burstable"]
    E["BestEffort"]
    A --> B
    B -->|"Có"| G
    B -->|"Không"| C
    C -->|"Có"| U
    C -->|"Không"| E
~~~

Đây là cây quyết định cho các Pod dùng resources cấp container truyền thống. Nhánh đầu đòi hỏi các cặp CPU/memory **có giá trị hợp lệ, không phải chỉ hai trường đều thiếu**. Trong cluster có Pod-level resource declarations được hỗ trợ, cần đọc quy tắc phiên bản tương ứng.

### 3.2. Các cấu hình thường gặp

| Khai báo trên một Pod một container | QoS dự kiến | Lý do |
|---|---|---|
| CPU request=limit=200m; memory request=limit=128Mi | Guaranteed | Đủ cả CPU/memory, hai cặp bằng nhau. |
| CPU request=100m, limit=500m; memory request=limit=128Mi | Burstable | CPU request khác limit. |
| CPU request=100m; memory request=128Mi; không có limits | Burstable | Có requests nhưng không đủ limit để Guaranteed. |
| Chỉ memory limit 256Mi, không có CPU resource | Burstable | Không thể Guaranteed vì thiếu cặp CPU. |
| Không có CPU/memory requests/limits | BestEffort | Không có thông số tài nguyên được tính cho hai loại. |
| Chỉ đặt CPU limit 500m và memory limit 256Mi, bỏ requests | **Có thể Guaranteed sau API defaulting** | Khi limit được đặt mà request tương ứng không có và không bị cơ chế khác đặt trước, request thường được mặc định bằng limit. Kiểm tra manifest live. |
| App đầy đủ CPU/memory request=limit, init container không có resources | Burstable | Xét **cả init container**, không chỉ app. |

Các kết quả giả định **không có mutating admission khác thay spec**, ngoại trừ dòng minh họa defaulting. Cần xác minh `kubectl get pod -o yaml` nếu namespace có LimitRange, webhook hoặc chính sách cấp resource khác.

### 3.3. Khi chỉ đặt limits mà không đặt requests

Kubernetes có cơ chế defaulting: nếu bạn đặt limit CPU hoặc memory mà không đặt request tương ứng, request **có thể được điền bằng limit** khi không có giá trị request đã được cung cấp bởi cơ chế khác. Ví dụ:

~~~yaml
resources:
  limits:
    cpu: "200m"
    memory: "128Mi"
~~~

Sau khi API server/admission xử lý, bạn có thể thấy:

~~~yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "200m"
    memory: "128Mi"
~~~

Khi đó Pod một container đạt Guaranteed. Đừng coi việc **không khai báo `requests` trong file gốc** là bằng chứng Pod sẽ không được đặt trước tài nguyên. Nếu đã có LimitRange cấp request thấp hơn limit, kết quả có thể khác.

**Thực hành tốt:** khai báo **tường minh** request và limit theo quyết định sizing, không dựa vào hiệu ứng defaulting để “vô tình” nhận QoS.

### 3.4. Pod có nhiều container và init container

Ví dụ:

~~~yaml
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "echo prepared"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "50m"
          memory: "32Mi"
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
    - name: side-helper
      image: busybox:1.36
      command: ["sh", "-c", "sleep 1800"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "20m"
          memory: "16Mi"
~~~

Vì cả init và hai app container đều có CPU/memory request=limit, Pod này thuộc **Guaranteed**. Nếu bỏ `limits.memory` của `side-helper`, Pod sẽ **không còn Guaranteed**, dù app chính khai báo đúng.

**Phân biệt hai phép tính:**

- **QoS classification:** xét điều kiện đủ đối với từng container liên quan.
- **Effective Pod resource request cho scheduling:** với init container thông thường chạy tuần tự, CPU/memory cần xét mức lớn hơn giữa tổng các app container đồng thời và request lớn nhất trong những init container tuần tự, có thể cộng Pod overhead.

Với restartable init container/sidecar `restartPolicy: Always`, phép tính scheduling phức tạp hơn vì sidecar có thể chạy đồng thời với các container phía sau. Không suy từ “init chạy tuần tự” rằng mọi tài nguyên sidecar đều được bỏ qua khi app đã khởi động.

### 3.5. Các tài nguyên không trực tiếp quyết định ba lớp CPU/memory QoS

Một Pod có thể đặt:

~~~yaml
resources:
  requests:
    ephemeral-storage: "100Mi"
  limits:
    ephemeral-storage: "500Mi"
~~~

Các trường về **ephemeral storage** rất quan trọng cho scheduling/eviction/giới hạn lưu trữ, nhưng trong quy tắc phân loại QoS CPU/memory cấp container nêu ở bài này, chỉ đặt chúng **không làm Pod thành Burstable**. Với CPU/memory vẫn không khai báo trên mọi container, Pod vẫn được xem là **BestEffort** theo CPU/memory QoS.

Tương tự, extended resources, GPU và hugepages có các cơ chế yêu cầu/giới hạn riêng; không đánh đồng chúng với điều kiện CPU/memory Guaranteed.

## 4. QoS có tác động gì khi node bị áp lực tài nguyên?

### 4.1. CPU không đủ: sharing và throttling

CPU là tài nguyên có thể chia sẻ theo thời gian. Khi một node có nhiều container cần CPU:

- **CPU request** ảnh hưởng việc scheduler chọn node và trọng số phân bổ CPU khi có cạnh tranh.
- **CPU limit** tạo giới hạn mức CPU sử dụng theo cơ chế cgroup/runtime thông thường; nếu chương trình muốn dùng vượt limit, nó có thể bị **throttled**, ngay cả khi node còn CPU rảnh.
- QoS **Guaranteed không có nghĩa ứng dụng luôn chạy nhanh hơn Burstable**. Nếu bạn đặt `requests.cpu=limits.cpu=100m`, một ứng dụng cần burst 500m có thể bị kìm bởi limit 100m.
- Pod BestEffort có thể tận dụng CPU rảnh, nhưng thường chịu bất lợi khi CPU bị tranh chấp mạnh vì không có CPU request để tham gia bảo đảm trọng số.

Ví dụ: API cần CPU trung bình 100m, burst 600m trong 2 giây. Đặt `request=limit=100m` đạt Guaranteed nhưng có thể khiến latency tăng vì throttling. Một cấu hình Burstable `request=100m, limit=800m` có thể phù hợp hơn nếu workload cần burst và node còn capacity, sau khi đo thực tế.

### 4.2. Memory không đủ: limit, OOM và node pressure

Memory khác CPU: không thể chia sẻ bằng cách chia thêm thời gian khi tiến trình đã chiếm bộ nhớ. Khi workload vượt memory limit, kernel/cgroup có thể kích hoạt **OOM kill**; kubelet có thể restart container tùy restart policy. Khi **node** thiếu bộ nhớ, kubelet có thể **evict Pod** để giải phóng tài nguyên.

| Sự kiện | Dấu hiệu thường thấy | Điều cần hiểu |
|---|---|---|
| **Container OOMKilled** vì memory limit/cgroup | `lastState.terminated.reason: OOMKilled`, restart count tăng | Có thể xảy ra với **mọi QoS class** có limit phù hợp, kể cả Guaranteed. |
| **Node-pressure eviction** | Pod phase Failed, reason `Evicted`; Events về memory/disk/PID pressure | Kubelet chủ động loại Pod theo chính sách eviction của node; không nhất thiết container đã vượt limit riêng. |
| **Node `MemoryPressure`** | Condition Node và Events báo pressure | Node cần giải phóng tài nguyên; cần kiểm tra sử dụng tổng, requests, kube/system-reserved và eviction thresholds. |
| **App tự thoát vì thiếu memory** | Exit code ứng dụng/`CrashLoopBackOff` | Không phải mọi container crash đều là OOM hay eviction. |

QoS ảnh hưởng đến các cơ chế bảo vệ/trừng phạt tương đối khi tranh chấp bộ nhớ, nhưng **không phải lá chắn tuyệt đối**.

### 4.3. Tại sao không nên nói “BestEffort luôn bị evict trước”?

Khi kubelet xử lý **node-pressure eviction**, cách lựa chọn có xét các yếu tố như:

1. Pod có đang sử dụng tài nguyên gây áp lực **vượt quá requests** tương ứng không?
2. **Pod priority** so với các Pod khác.
3. Mức sử dụng tài nguyên vượt requests so với các Pod còn lại.

Trong các tình huống phổ biến, BestEffort dễ bị xem là sử dụng vượt request vì request CPU/memory bằng 0; Burstable dùng vượt request cũng dễ bị ảnh hưởng; Guaranteed nếu đang trong request thường được bảo vệ hơn. Nhưng **thứ tự tuyệt đối BestEffort → Burstable → Guaranteed cho mọi hoàn cảnh là sai**: Pod priority, mức sử dụng, loại tài nguyên gây áp lực và trạng thái hệ thống còn tham gia lựa chọn.

Ví dụ, Pod BestEffort có priority cao và một Pod Burstable priority thấp đang dùng vượt memory request có thể không bị xử lý theo thứ tự “BestEffort trước” mà bạn tưởng. Hãy quan sát **sự kiện eviction thật**, không chỉ nhìn `qosClass`.

### 4.4. Kernel OOM score và kubelet eviction là hai cơ chế khác nhau

Đối với OOM ở cấp node, kubelet/runtime có thể thiết lập `oom_score_adj` cho container theo lớp QoS và memory request, khiến kernel có xu hướng chọn process khác nhau khi buộc phải kill. Theo mô hình truyền thống:

- Guaranteed có `oom_score_adj` rất thấp, giúp giảm khả năng bị chọn bởi kernel OOM killer.
- BestEffort thường có `oom_score_adj` cao.
- Burstable được điều chỉnh theo memory request tương đối với capacity và các giới hạn của cơ chế.

Đó **không** phải bảo đảm rằng Guaranteed không thể OOM, bởi **container memory limit OOM** và **kernel node OOM** là các tình huống khác nhau. Chính sách kernel/cgroup, Pod priority và phiên bản Kubernetes/runtime cũng ảnh hưởng hành vi cụ thể; không nên hard-code một thứ tự sống sót vào runbook.

### 4.5. Pod PriorityClass không phải QoS

| Thuộc tính | QoS | PriorityClass |
|---|---|---|
| Phản ánh | CPU/memory request/limit | Mức ưu tiên được khai báo/cấp cho Pod |
| Xem ở đâu | `status.qosClass` | `spec.priorityClassName` / `spec.priority` |
| Tác động nổi bật | Một số cơ chế xử lý contention/OOM/eviction | Thứ tự ưu tiên scheduling, preemption và eviction theo chính sách |
| Có thể thay thế nhau? | **Không** | **Không** |

Pod có `Guaranteed` nhưng priority thấp vẫn có thể bị ảnh hưởng khi cluster thiếu capacity. Pod `BestEffort` priority cao cũng không biến thành Guaranteed. Đừng tự đặt `priorityClassName: system-node-critical` hoặc những lớp dành cho hệ thống để “bảo vệ” workload; chỉ quản trị viên mới nên thiết kế và cấp quyền dùng PriorityClass tương ứng.

## 5. QoS không đảm bảo hiệu năng hay khả năng schedule

### 5.1. Pod Pending vì requests cao

Giả sử mỗi node chỉ còn 200m CPU allocatable chưa được requests khác sử dụng. Pod Guaranteed yêu cầu `500m` sẽ có thể `Pending` với `FailedScheduling`, dù tổng CPU thực tế các Pod khác đang dùng thấp. Scheduler bảo vệ quyết định **đặt chỗ theo requests**, chứ không tự giảm request chỉ vì hiện tại node rảnh.

Đọc nguyên nhân trước khi thay đổi:

~~~bash
kubectl -n qos-lab describe pod qos-guaranteed
kubectl -n qos-lab get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

QoS không giải quyết taints/tolerations, node affinity, volume topology, quota hay lỗi image pull. Tăng limit không giúp Pod có đủ request để schedule.

### 5.2. Pod Running nhưng latency cao

Nếu ứng dụng chạy chậm:

- Kiểm tra CPU throttling, CPU limit và mức sử dụng so với request/limit.
- Kiểm tra memory working set, GC, memory limit và OOM; không chỉ xem trung bình memory.
- Kiểm tra thread pool, I/O, mạng, DNS, storage và dependency ngoài.
- Kiểm tra contention trên node, noise từ container khác và cấu hình scheduling.
- Kiểm tra readiness/liveness: CPU bị throttled có thể khiến health probe timeout, tạo restart ngoài ý muốn.

**Không nâng mọi Pod lên Guaranteed như giải pháp chung.** Nếu request=limit không dựa vào số liệu, bạn có thể đổi từ latency do contention sang latency do throttling hoặc làm cluster không còn chỗ đặt Pod.

### 5.3. ResourceQuota và LimitRange cũng ảnh hưởng bài toán

Namespace có thể áp dụng:

- **LimitRange:** tối thiểu/tối đa cho requests/limits, default request/limit và tỉ lệ limit/request trong một số cấu hình.
- **ResourceQuota:** giới hạn tổng requests/limits, số Pod và các loại tài nguyên khác trong namespace.
- **Admission policy/webhook:** mặc định hoặc sửa field tài nguyên, có thể từ chối spec không phù hợp.

Các chính sách đó có thể khiến Pod dự kiến BestEffort nhận resources mặc định, hoặc khiến Pod không được tạo. Do đó, kết luận QoS từ **Pod live sau admission**, không chỉ từ YAML nguồn.

~~~bash
kubectl -n qos-lab get limitrange
kubectl -n qos-lab get resourcequota
kubectl -n qos-lab get pod qos-besteffort -o yaml
~~~

Nếu namespace không có LimitRange/ResourceQuota, lệnh liệt kê có thể trả “No resources found”; đó không phải lỗi. Khi namespace có admission policy khác, có thể cần phối hợp quản trị viên để biết nguồn mặc định resources.

## 6. Thực hành: tạo và quan sát ba lớp QoS trên cluster lab

**Mục tiêu:** tạo đúng ba Pod trong namespace riêng, không chạy tác vụ nặng, xác minh QoS mà kubelet gán và so sánh resource spec. Bài lab **không gây OOM, không tạo CPU stress, không chủ động evict Pod và không sửa cấu hình node**.

**Điều kiện:** cluster thử nghiệm (kind, minikube hoặc cluster lab được quản trị cho phép), kubeconfig đúng, quyền tạo namespace và Pod; node có đủ ít nhất vài trăm millicore CPU và memory cho ví dụ. Nếu quota/LimitRange bắt buộc cấu hình tài nguyên cho mọi Pod, ví dụ BestEffort có thể bị từ chối hoặc được mặc định lại; đây là tín hiệu chính sách cluster cần ghi nhận, không phải lý do tắt policy ở production.

### Bước 1 — Xác nhận cluster và phạm vi quyền

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Chỉ khi context trỏ đúng cluster lab và bạn được cấp quyền:

~~~bash
kubectl create namespace qos-lab
kubectl auth can-i create pods -n qos-lab
kubectl -n qos-lab get limitrange,resourcequota
~~~

Nếu không có quyền tạo namespace, dùng namespace lab được cấp và sửa **mọi đường dẫn namespace** trong YAML/lệnh trước khi chạy. Không tự nâng quyền RBAC hoặc xóa LimitRange/ResourceQuota chỉ để có đủ ba kết quả QoS.

### Bước 2 — Khai báo ba Pod

Lưu file `qos-pods.yaml` trên máy lab:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: qos-guaranteed
  namespace: qos-lab
  labels:
    app: qos-demo
    example: guaranteed
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - "echo 'Guaranteed worker started'; sleep 1800"
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: qos-burstable
  namespace: qos-lab
  labels:
    app: qos-demo
    example: burstable
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - "echo 'Burstable worker started'; sleep 1800"
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: qos-besteffort
  namespace: qos-lab
  labels:
    app: qos-demo
    example: besteffort
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - "echo 'BestEffort worker started'; sleep 1800"
~~~

**Chú ý:** image tag `busybox:1.36` là ví dụ cho học tập; trong production, cần chọn image/version hoặc digest đã được kiểm soát. `sleep 1800` chỉ giữ Pod chạy để quan sát khoảng 30 phút; sau đó tiến trình kết thúc và Pod có thể được khởi động lại do mặc định Pod `restartPolicy: Always`. Nếu lab kéo dài, có thể thấy restart sau thời gian này; không xem đó là tác động của QoS.

Nếu muốn Pod kết thúc mà **không** khởi động lại sau thời gian chờ, có thể dùng `restartPolicy: Never` trong bản lab của cả ba Pod. `restartPolicy` không quyết định QoS; trong thực hành bên dưới nên quan sát sớm khi Pod đang chạy.

### Bước 3 — Xem trước và áp dụng

~~~bash
kubectl apply --dry-run=server -f qos-pods.yaml
kubectl diff -f qos-pods.yaml
kubectl apply -f qos-pods.yaml
kubectl -n qos-lab get pods -l app=qos-demo -o wide
~~~

`kubectl diff` có thể trả exit code `1` khi có khác biệt, đó không nhất thiết là lỗi. `apply` thành công chỉ cho biết API chấp nhận manifest; Pod vẫn có thể Pending vì scheduler hoặc image pulling.

Chờ Pod Ready nếu cluster đủ tài nguyên:

~~~bash
kubectl -n qos-lab wait --for=condition=Ready pod \
  -l app=qos-demo --timeout=180s
~~~

Nếu timeout, xem `kubectl describe pod` và Events trước khi thay requests/limits. Với môi trường có chính sách mặc định resource, Pod BestEffort ban đầu có thể không thuộc lớp mong đợi hoặc không được tạo.

### Bước 4 — Quan sát QoS trực tiếp

~~~bash
kubectl -n qos-lab get pods -l app=qos-demo \
  -o custom-columns='NAME:.metadata.name,QOS:.status.qosClass,PHASE:.status.phase,NODE:.spec.nodeName'

kubectl -n qos-lab get pod qos-guaranteed \
  -o jsonpath='{.status.qosClass}'

kubectl -n qos-lab get pod qos-burstable \
  -o jsonpath='{.status.qosClass}'

kubectl -n qos-lab get pod qos-besteffort \
  -o jsonpath='{.status.qosClass}'
~~~

Kết quả **dự kiến** khi không có admission mutation tác động resource:

~~~text
NAME             QOS         PHASE     NODE
qos-besteffort   BestEffort  Running   <lab-node>
qos-burstable    Burstable   Running   <lab-node>
qos-guaranteed   Guaranteed  Running   <lab-node>
~~~

Đây là đầu ra minh họa, không phải kết quả thật của cluster. Thứ tự dòng, node và trạng thái có thể khác. Phần `<lab-node>` là placeholder trong ví dụ, không phải tên node cụ thể.

Nếu `qos-besteffort` hiện `Burstable` hoặc `Guaranteed`, mở spec live và kiểm tra chính sách:

~~~bash
kubectl -n qos-lab get pod qos-besteffort -o yaml
kubectl -n qos-lab get limitrange -o yaml
kubectl -n qos-lab get resourcequota -o yaml
~~~

Hãy tìm `spec.containers[*].resources`. Đừng kết luận `kubectl` tính sai QoS trước khi xác định có default requests/limits hay mutating webhook nào hoạt động.

### Bước 5 — So sánh Pod resources và khả năng schedule

~~~bash
kubectl -n qos-lab describe pod qos-guaranteed
kubectl -n qos-lab describe pod qos-burstable
kubectl -n qos-lab describe pod qos-besteffort
kubectl -n qos-lab get events --sort-by=.lastTimestamp
~~~

Trong phần `Containers` của `describe pod`, kiểm tra `Requests`, `Limits` và `QoS Class`. Sau đó quan sát một node được Pod sử dụng:

~~~bash
kubectl get nodes -o wide
kubectl describe node TEN_NODE
~~~

Thay `TEN_NODE` bằng node đã nhìn thấy tại cột `NODE`. Trong `describe node`, xem `Allocated resources`, `Allocatable` và `Conditions`. Cần quyền RBAC đọc node để chạy; nếu bị Forbidden, bạn vẫn có thể hoàn thành phần quan sát trong namespace.

**Không dùng `kubectl describe node` để kết luận memory thực tế bằng memory requests.** Đó là những con số khác nhau: requests phục vụ kế hoạch scheduling, còn memory usage là dữ liệu vận hành tại một thời điểm.

### Bước 6 — Quan sát usage, không tự tạo node pressure

Nếu cluster có Metrics Server và tài khoản có quyền phù hợp:

~~~bash
kubectl -n qos-lab top pods
kubectl top nodes
~~~

Các lệnh có thể báo metrics API chưa sẵn sàng; điều đó không có nghĩa QoS không hoạt động. Chúng hiển thị usage theo phép đo gần đây, **không phải toàn bộ history** và không trực tiếp kết luận Pod có bị CPU throttling hay không.

Ghi lại một bảng so sánh:

| Pod | CPU request | CPU limit | Memory request | Memory limit | QoS expected |
|---|---:|---:|---:|---:|---|
| `qos-guaranteed` | 100m | 100m | 64Mi | 64Mi | Guaranteed |
| `qos-burstable` | 50m | 250m | 32Mi | 128Mi | Burstable |
| `qos-besteffort` | Không khai báo | Không khai báo | Không khai báo | Không khai báo | BestEffort* |

*Nếu LimitRange hoặc admission khác cấp default requests/limits, kết quả thực tế có thể khác.

### Bước 7 — Dọn dẹp đúng namespace

Kiểm tra context và tài nguyên trước khi xóa:

~~~bash
kubectl config current-context
kubectl -n qos-lab get pods -l app=qos-demo
~~~

Chỉ khi namespace `qos-lab` do bạn tạo riêng cho bài này và **không chứa workload/dữ liệu người khác**:

~~~bash
kubectl delete namespace qos-lab
~~~

Không dùng các lệnh gây CPU stress, tạo memory leak, sửa kubelet eviction thresholds hay tạo Pod `BestEffort` trên production để “thử bị evict”. Lab đã đủ để xác minh cách phân lớp mà không ảnh hưởng node chung.

## 7. Chọn requests/limits và QoS từ số liệu thực tế

### 7.1. Đặt câu hỏi đúng trước khi chọn lớp

Thay vì bắt đầu bằng “ứng dụng này phải Guaranteed”, hãy trả lời:

1. Mức CPU sử dụng **ổn định** và peak/burst trong các khung tải bình thường là bao nhiêu?
2. Memory working set, heap, cache và mức sử dụng cao nhất trong điều kiện được kiểm thử là bao nhiêu?
3. Độ nhạy latency với CPU throttling và memory pressure như thế nào?
4. Có bao nhiêu replicas, mỗi node còn bao nhiêu `allocatable` và đã được request bao nhiêu?
5. Ứng dụng có cần autoscaling theo CPU utilization, memory hoặc custom metrics không?
6. Có quota, LimitRange, PriorityClass, topology hoặc ràng buộc storage nào?
7. Khi Pod bị restart/evict, ứng dụng có dữ liệu stateful, leader/quorum hoặc phiên làm việc cần giữ không?

**Requests là quyết định về capacity**, không phải giá trị chép lại từ limit. **Limits là quyết định bảo vệ/cô lập và cân bằng hiệu năng**, không phải mặc định luôn nên lớn hoặc nhỏ.

### 7.2. Một cách sizing có kiểm soát

Cho một API stateless, giả sử metric trong kỳ quan sát điển hình:

~~~text
CPU thường dùng:       120m
CPU burst ngắn:        500m
Memory working set:    110Mi
Memory cao khi tải:    180Mi
~~~

Một cấu hình **khởi điểm để thử trên staging** có thể là:

~~~yaml
resources:
  requests:
    cpu: "150m"
    memory: "160Mi"
  limits:
    cpu: "750m"
    memory: "256Mi"
~~~

Kết quả QoS: **Burstable**. Request CPU có chỗ dự phòng trên mức trung bình; limit CPU đủ cho burst; memory request/limit có khoảng dự phòng cần kiểm chứng bằng load test, không phải đảm bảo mọi spike đều an toàn.

**Đây không phải công thức áp dụng cho mọi workload.** Nếu ứng dụng JVM warm-up cần peak memory 400Mi, memory limit 256Mi sẽ gây OOM dù metric trung bình 110Mi. Nếu ứng dụng latency-critical và cần tránh throttling, có thể cân nhắc CPU limit phù hợp hơn hoặc chính sách khác sau khi đo và đánh giá capacity.

### 7.3. Khi nào Guaranteed là lựa chọn hợp lý?

Các tình huống **có thể cân nhắc**:

- Tác vụ quan trọng cần request/limit được kiểm soát sát nhu cầu và cluster có capacity đã dự trù.
- Ứng dụng có tải tương đối ổn định, đã đo peak và cần kiểm soát rủi ro khi node memory pressure.
- Hệ thống có quy trình quản lý QoS, PriorityClass và phân bổ node phù hợp với mục tiêu availability.

Không nên coi Guaranteed là default bắt buộc cho mọi workload. Nếu đặt `CPU request=limit` quá thấp, CPU burst bị throttled; nếu quá cao, scheduler có thể không bố trí đủ replicas, dẫn đến mất khả năng mở rộng hoặc tăng chi phí hạ tầng.

### 7.4. Khi nào Burstable là lựa chọn hợp lý?

Thường phù hợp với:

- API/worker stateless có CPU usage biến động và cần burst ngắn.
- Dịch vụ có memory peak lớn hơn steady state nhưng được đo và có limit đủ an toàn.
- Cluster muốn tận dụng capacity không dùng hết, đồng thời vẫn cung cấp requests tối thiểu cho scheduler.

**Không phải Burstable nào cũng có nghĩa có CPU limit.** Một cấu hình có CPU request, **không đặt CPU limit**, cùng memory request/limit vẫn là Burstable. Trong một số môi trường, bỏ CPU limit giúp tránh throttling không cần thiết, nhưng phải có cơ chế giám sát và kiểm soát fair sharing/capacity phù hợp.

### 7.5. Khi nào BestEffort có thể chấp nhận?

Có thể dùng trong môi trường lab, tác vụ thử ngắn hạn hoặc workload **không quan trọng và có thể mất bất kỳ lúc nào**, khi cluster policy cho phép. Với dịch vụ production có SLO, BestEffort thường không phải lựa chọn tốt do:

- Không đặt trước CPU/memory cho scheduling.
- Dễ bị ảnh hưởng khi node chịu contention hoặc memory pressure.
- Khó dự đoán thời gian thực hiện và độ trễ.
- Khi có autoscaling dựa trên CPU utilization tính theo request, thiếu CPU request làm hệ thống không có mẫu số hợp lệ cho container tương ứng.

Đừng đánh đồng BestEffort với “miễn phí tài nguyên”: container vẫn có thể dùng nhiều CPU/RAM khi node rảnh và ảnh hưởng workload khác nếu không có chính sách capacity thích hợp.

## 8. QoS liên quan gì đến HPA, VPA và thay đổi Deployment?

### 8.1. HPA cần hiểu requests khi dùng CPU utilization

Horizontal Pod Autoscaler có thể dùng mục tiêu như `averageUtilization: 70` cho CPU. Trong cách tính dựa trên utilization, mức sử dụng CPU được so với **CPU request** của Pod/container phù hợp.

Ví dụ cùng usage 200m:

| CPU request | Usage | CPU utilization xấp xỉ |
|---:|---:|---:|
| 100m | 200m | 200% |
| 250m | 200m | 80% |
| 500m | 200m | 40% |

Thay `resources.requests.cpu` có thể thay tín hiệu scale-out dù usage thực tế không đổi. Vì vậy chỉnh resource requests không chỉ ảnh hưởng QoS/scheduling mà còn ảnh hưởng hành vi HPA.

HPA **không chọn replica dựa riêng vào QoS class**. Với Pod thiếu CPU request, metric CPU utilization có thể không được tính đúng hoặc HPA không thể sử dụng loại metric ấy cho những Pod cần thiết; cần xem HPA conditions/Events và metric API. Nếu dùng custom metrics hoặc CPU averageValue thay vì utilization, cách tính sẽ khác.

### 8.2. VPA và quá trình thay đổi resources

Vertical Pod Autoscaler (VPA) là một **thành phần bổ sung** nếu cluster cài đặt. Nó có thể đề xuất hoặc điều chỉnh resource requests/limits theo cấu hình và khả năng phiên bản cluster. Một thay đổi resource có thể kéo theo việc thay Pod hoặc cơ chế cập nhật tài nguyên tại chỗ nếu hỗ trợ.

Đừng giả định VPA mặc định luôn có trong Kubernetes hoặc mọi thay đổi có thể áp dụng mà không gián đoạn. Cần hiểu ai đang quản lý resources (manifest GitOps, VPA, admission, Helm) và tránh những actor ghi đè lẫn nhau.

### 8.3. Cập nhật Pod template và QoS

Đối với Deployment/StatefulSet thông thường, khi sửa `spec.template.spec.containers[*].resources` trong manifest:

- Thay Pod template có thể kích hoạt rollout đến các Pod mới.
- Pod mới được tạo với resource spec đã được admission xử lý; kubelet gán QoS theo cấu hình thực tế.
- Pod cũ có thể tiếp tục tồn tại trong lúc rollout; có thể có **hai nhóm Pod QoS khác nhau** trong cùng một Deployment tại thời điểm chuyển tiếp.
- Nếu rollout bị kẹt do resources mới không schedule được, cần quan sát ReplicaSet/Pod, Events, quorum (nếu stateful) và chiến lược rollout thay vì chỉ nhìn status thành công của `kubectl apply`.

Trong các cluster hỗ trợ **in-place Pod resource resize** hoặc resource settings cấp Pod, cần xem hành vi cụ thể của phiên bản/tính năng; bài học dùng mô hình rollout thay Pod phổ biến và không giả định mọi tài nguyên đều phải cập nhật bằng xóa Pod thủ công.

### 8.4. Tránh “tối ưu QoS” phá vỡ availability

Một số thay đổi tưởng như tốt có thể gây vấn đề:

| Thay đổi | Mục tiêu | Rủi ro nếu không đo/kiểm chứng |
|---|---|---|
| Tăng requests lên bằng limits để đạt Guaranteed | Nâng bảo vệ dưới contention | Không schedule đủ Pod, tăng chi phí đặt chỗ, HPA utilization thay đổi. |
| Giảm CPU limit thấp sát CPU request | Kiểm soát sử dụng CPU | Tăng throttling, latency và timeout health probe. |
| Giảm memory limit để tránh memory overcommit | Giới hạn RAM/chi phí | OOMKilled ở peak; restart vòng lặp làm giảm availability. |
| Bỏ CPU limit, giữ CPU request | Cho phép burst | Pod thành Burstable nếu không đạt Guaranteed; cần theo dõi sự cạnh tranh CPU. |
| Bỏ mọi requests và limits | Giảm yêu cầu scheduling | BestEffort dễ bị ảnh hưởng, metrics HPA utilization và capacity planning khó ổn định. |
| Áp LimitRange mặc định cho namespace | Chuẩn hóa tài nguyên | QoS và requests thực tế khác manifest gốc; quota có thể chặn tạo Pod. |

## 9. Runbook xử lý sự cố liên quan QoS

### 9.1. Pod không được schedule

Triệu chứng: Pod `Pending`, Events chứa `FailedScheduling` hoặc `Insufficient cpu/memory`.

~~~bash
kubectl -n qos-lab get pods -o wide
kubectl -n qos-lab describe pod qos-guaranteed
kubectl -n qos-lab get events --sort-by=.lastTimestamp
kubectl get nodes -o wide
~~~

Hướng kiểm tra:

1. So sánh CPU/memory **requests** với node `Allocatable` và tài nguyên đã được request.
2. Kiểm tra node affinity, taints/tolerations, topology, PVC và quota trước khi quy hết cho requests.
3. Nếu resource requests quá cao so với nhu cầu đo được, xem xét sizing lại ở **nguồn manifest**.
4. Nếu workload thật sự cần nhiều tài nguyên, cần capacity mới, autoscaling node hoặc lựa chọn node pool phù hợp; không đơn thuần xóa resources để Pod được schedule bằng mọi giá.
5. Nếu dùng Deployment, theo dõi rollout status, Pod Ready/Available và đảm bảo không làm gián đoạn các replicas khỏe.

### 9.2. Container thường xuyên bị OOMKilled

~~~bash
kubectl -n qos-lab get pod TEN_POD -o yaml
kubectl -n qos-lab describe pod TEN_POD
kubectl -n qos-lab logs TEN_POD -c TEN_CONTAINER --previous
~~~

Kiểm tra `status.containerStatuses[*].lastState.terminated.reason`, `exitCode`, memory limit và usage/working set. Có thể tăng memory limit sau khi xác định nhu cầu peak thực, sửa memory leak, điều chỉnh heap hoặc giảm batch size.

**Không chỉ tăng QoS lên Guaranteed rồi chờ hết OOM.** Một Pod Guaranteed có memory request=limit=128Mi vẫn có thể OOM nếu ứng dụng cần 256Mi.

### 9.3. Pod bị evict do node pressure

~~~bash
kubectl -n qos-lab get pods -o wide
kubectl -n qos-lab describe pod TEN_POD
kubectl get nodes
kubectl describe node TEN_NODE
~~~

Tìm `Evicted`, Node condition `MemoryPressure`/`DiskPressure`/`PIDPressure`, sự kiện kubelet và các Pod dùng tài nguyên trên node. Dưới `DiskPressure`, ephemeral storage usage/garbage collection có thể quan trọng hơn CPU/memory QoS. Không xem QoS như giải pháp duy nhất cho toàn bộ pressure.

Thay vì chỉ restart Pod, xử lý **nguyên nhân node pressure**: sizing requests/limits, dọn tài nguyên không còn dùng theo quy trình, giảm log/storage tạm, capacity planning hoặc giới hạn workload. Nếu node có lỗi hạ tầng, cần xử lý node.

### 9.4. CPU throttling và probe timeout

Khi ứng dụng chậm bất thường nhưng không có OOM:

1. Xem CPU usage hiện tại qua metrics có sẵn và so sánh với CPU request/limit.
2. Nếu có Prometheus/cAdvisor hoặc hệ thống quan sát cgroups, xem số liệu CPU throttling theo phiên bản/runtime; `kubectl top` đơn thuần thường **không hiển thị đầy đủ** throttling.
3. Kiểm tra readiness/liveness/startup probe và log thời gian phản hồi.
4. Đánh giá có đang giới hạn CPU quá thấp, bị contention hoặc có vấn đề từ dependency không.
5. Kiểm thử thay đổi trên staging, đo latency, error rate, số restart và HPA behavior trước khi rollout production.

Không tăng `timeoutSeconds` của probe vô hạn để che một workload không đủ CPU. Probe cần chịu được spike hợp lệ nhưng không nên vô hiệu khả năng phát hiện lỗi.

### 9.5. Pod có QoS khác với YAML dự kiến

~~~bash
kubectl -n qos-lab get pod TEN_POD -o yaml
kubectl -n qos-lab describe pod TEN_POD
kubectl -n qos-lab get limitrange,resourcequota
~~~

So sánh resources **từng container**, gồm init container, với manifest. Kiểm tra LimitRange/defaulting, admission webhook, server-side apply/field ownership, Pod-level resources nếu có, và có ai đang quản lý resource spec qua VPA/operator hay không.

Nếu Pod là thành viên Deployment, cần xem **Pod template live** và revision thực tế: đôi khi manifest nguồn đã sửa nhưng Pod cũ chưa được thay vì rollout chưa hoàn thành.

## 10. Checklist vận hành an toàn khi quản lý QoS

- [ ] Xác định đúng workload, context, namespace, owner và nguồn manifest/GitOps trước khi sửa.
- [ ] Đọc cả `requests` và `limits` CPU/memory; không suy QoS chỉ từ một container.
- [ ] Xác minh `status.qosClass` trên Pod live; kiểm tra defaulting của LimitRange và admission.
- [ ] Phân biệt QoS với PriorityClass, PDB, scheduling, node affinity và Service readiness.
- [ ] Đặt CPU request theo nhu cầu cần bố trí, CPU limit theo hành vi burst/throttling đã được đo.
- [ ] Đặt memory request/limit dựa trên working set, peak và bộ nhớ runtime/heap, không chỉ mức trung bình.
- [ ] Kiểm tra init container/sidecar và resource effective khi scheduling.
- [ ] Theo dõi `OOMKilled`, `Evicted`, `MemoryPressure` và các nguyên nhân crash khác nhau.
- [ ] Không giả định Pod Guaranteed không thể OOM, evict, crash hay mất node.
- [ ] Không cho rằng BestEffort luôn bị evict trước mà bỏ qua priority và mức usage so với request.
- [ ] Khi thay resources của Deployment/StatefulSet, lập kế hoạch rollout, Ready/Available và rollback.
- [ ] Đánh giá tác động lên HPA khi thay CPU request và tương tác với VPA/other controllers.
- [ ] Có số liệu từ cluster về usage, throttling, restart và latency sau khi triển khai.
- [ ] Không gây memory pressure/CPU stress có chủ đích trên cluster dùng chung để thử nghiệm.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Guaranteed nghĩa là Kubernetes bảo đảm ứng dụng luôn nhanh và không thể OOM.” | Nó là lớp QoS do CPU/memory requests/limits quyết định; vẫn có throttling, OOM và node failure. |
| “Pod có request=limit CPU là Guaranteed.” | **Còn cần cả memory request=limit**, và điều kiện phải đúng cho mọi container liên quan. |
| “Đặt CPU/memory limit mà không đặt request luôn là BestEffort.” | API defaulting có thể điền request bằng limit; phải xem Pod live. |
| “Burstable chỉ có khi đặt cả request và limit khác nhau.” | Chỉ cần có CPU/memory request hoặc limit nhưng không đủ điều kiện Guaranteed. |
| “BestEffort không sử dụng được CPU/RAM.” | Nó vẫn dùng tài nguyên khi khả dụng nhưng không có request làm cơ sở đặt chỗ. |
| “QoS được đặt riêng cho từng container.” | QoS class được gán **cho toàn Pod** dựa trên các container liên quan. |
| “Init container chạy ngắn nên không ảnh hưởng QoS/scheduling.” | Resources init container vẫn tham gia tính toán; sidecar restartable có quy tắc tài nguyên riêng. |
| “BestEffort luôn là Pod đầu tiên bị evict.” | Eviction còn xét usage trên request, priority, loại pressure và trạng thái node. |
| “`OOMKilled` và `Evicted` là cùng một lỗi.” | OOM kill liên quan memory/cgroup/kernel; eviction do kubelet xử lý node pressure theo policy. |
| “Guaranteed có nghĩa CPU không bị throttled.” | CPU limit vẫn có thể throttle kể cả khi request=limit. |
| “Tăng requests không ảnh hưởng HPA.” | HPA CPU utilization dùng requests làm mẫu số trong mode utilization. |
| “`kubectl top` đủ kết luận không có CPU throttling.” | Cần chỉ số cgroup/monitoring phù hợp; top chủ yếu cho usage hiện thời. |
| “Bỏ limits luôn tốt vì tránh OOM.” | Không có memory limit có thể tăng rủi ro node pressure; phải đánh giá workload và policy. |
| “Có `Available=True` thì mọi replica đã áp QoS mới.” | Trong rollout, Pod cũ và mới có thể tồn tại đồng thời với resource spec/QoS khác nhau. |

## 12. Câu hỏi tự kiểm tra

1. Pod một container có CPU request=limit=200m nhưng memory request=64Mi, limit=128Mi. QoS là gì? Vì sao?
2. Pod có hai app container: container A có đủ CPU/memory request=limit, container B không khai báo resources. Có còn Guaranteed không?
3. Tại sao Pod có hai limits CPU/memory nhưng không khai báo requests **có thể** được phân vào Guaranteed sau admission?
4. Một Pod chỉ khai báo `ephemeral-storage` request/limit nhưng không khai báo CPU/memory. QoS CPU/memory truyền thống của nó là gì?
5. CPU request khác CPU limit ảnh hưởng scheduling và throttling như thế nào? Tại sao request không phải hard cap?
6. Vì sao Pod Guaranteed có memory limit 128Mi vẫn có thể bị OOMKilled khi app cần 256Mi?
7. Phân biệt trường hợp Pod bị `Evicted` do Node `MemoryPressure` với container restart vì `OOMKilled`.
8. Tại sao không thể khẳng định Pod BestEffort **luôn** bị evict trước mọi Pod Burstable hoặc Guaranteed?
9. Một Deployment thay resource requests của Pod template và đang rollout. Vì sao có thể thấy cả Pod `Guaranteed` và `Burstable` cùng lúc?
10. Một namespace có LimitRange mặc định CPU/memory requests/limits. Vì sao Pod không có `resources` trong manifest có thể không còn BestEffort?
11. Khi một API sử dụng 200m CPU nhưng CPU request tăng từ 100m lên 500m, mức CPU utilization theo HPA thay đổi như thế nào?
12. Đặt CPU request=limit 100m giúp đạt Guaranteed nhưng có thể khiến p99 latency cao vì sao?
13. Pod Pending với `Insufficient memory`, trong khi `kubectl top nodes` cho thấy RAM đang dùng chưa cao. Tại sao hai quan sát này không mâu thuẫn?
14. Khi nghi ngờ CPU throttling, `kubectl top` chưa đủ: bạn cần loại metrics và dữ liệu nào?
15. Với workload stateful cần quorum, vì sao đổi requests/limits và rollout để “nâng QoS” cần có kế hoạch an toàn hơn việc sửa một Pod thử nghiệm?

**Ghi nhớ:** `Guaranteed`, `Burstable` và `BestEffort` là **phân loại QoS của Pod** dựa trên khai báo CPU/memory requests/limits (và các cơ chế tài nguyên được phiên bản cluster hỗ trợ), không phải một SLA tự động. `Guaranteed` yêu cầu các cặp CPU/memory request=limit trên tất cả container liên quan; `Burstable` có request/limit nhưng chưa đủ điều kiện Guaranteed; `BestEffort` không khai báo CPU/memory requests/limits. Hãy xác minh `status.qosClass`, đo tài nguyên thực tế, phân biệt throttling/OOM/eviction và lựa chọn cấu hình phục vụ cả **capacity, hiệu năng và khả năng phục hồi**.
