# Đọc sự kiện FailedScheduling và xử lý ràng buộc mâu thuẫn

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Ở chương **Lập lịch Pod**, bài này giải quyết một tình huống vận hành phổ biến: Pod liên tục ở trạng thái `Pending`, sự kiện `FailedScheduling` lặp lại và nhiều ràng buộc hợp lệ khi xét riêng lại **không có node nào thỏa mãn đồng thời**.

Sau bài học, bạn có thể:

1. Nhận diện Pod đang chờ **scheduler** hay đã được gán node nhưng gặp lỗi ở **kubelet/runtime**.
2. Đọc `PodScheduled=False`, `Unschedulable` và `FailedScheduling`; diễn giải đúng các thông báo tổng hợp kiểu `0/N nodes are available`.
3. Phân biệt ràng buộc **bắt buộc** với **ưu tiên** trong `nodeSelector`, node affinity, Pod affinity/anti-affinity, taints/tolerations và topology spread.
4. Kiểm tra CPU/memory requests, extended resources, PVC/PV topology, `hostPort`, taints và trạng thái node trước khi chọn cách sửa.
5. Hiểu vì sao preemption hoặc mở rộng số node **không luôn giải quyết** xung đột ràng buộc.
6. Thực hành tạo một Deployment có hai điều kiện node **mâu thuẫn chắc chắn**, đọc Events, sửa Pod template và quan sát scheduler lập lịch lại.
7. Xây dựng quy trình xử lý sự cố có kiểm soát mà không tự ý gỡ chính sách bảo mật hoặc làm gián đoạn workload đang chạy.

> **Phạm vi và an toàn:** Các bước thay đổi tài nguyên chỉ thực hiện trong namespace **lab** được cho phép. Không xóa/taint/đổi nhãn node production, không sửa quyền cluster, không force-delete Pod hệ thống và không tự đặt `spec.nodeName` để “vượt” scheduler. Thông báo Events có thể khác theo phiên bản Kubernetes và cấu hình scheduler; hãy dựa trên dữ liệu thực tế của cụm.

## 1. Pod Pending không phải lúc nào cũng do scheduler

Khi bạn tạo Deployment, Job hoặc một Pod riêng lẻ, API server nhận object, admission kiểm tra chính sách, controller tạo Pod khi cần, rồi scheduler tìm node phù hợp. Sau khi Pod đã được bind vào node, **kubelet** tiếp tục chuẩn bị image, network, storage và container.

```mermaid
flowchart TD
    A["Manifest / controller tạo Pod"] --> B["API server và admission"]
    B --> C{"Pod đã được gán node?"}
    C -->|"Chưa"| D["Scheduler: Filter, Score, Bind"]
    D -->|"Không có node phù hợp"| E["Pod Pending; PodScheduled=False\nEvents: FailedScheduling"]
    D -->|"Có node phù hợp"| F["Pod.spec.nodeName có giá trị"]
    C -->|"Đã có"| F
    F --> G["Kubelet: image, volume, CNI, runtime"]
    G -->|"Thành công"| H["Container chạy; kiểm tra readiness"]
    G -->|"Thất bại"| I["Pending / ContainerCreating\nhoặc trạng thái lỗi container"]
```

Đừng nhìn riêng cột `STATUS` của `kubectl get pods` rồi kết luận “scheduler lỗi”. Kiểm tra ít nhất:

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

Các tín hiệu quan trọng:

| Tín hiệu | Có thể suy ra gì? | Hướng tiếp theo |
| --- | --- | --- |
| `spec.nodeName` trống, `PodScheduled=False`, reason `Unschedulable` | Scheduler chưa tìm được node phù hợp | Đọc `FailedScheduling` và toàn bộ ràng buộc |
| `spec.nodeName` đã có, Pod `ContainerCreating` | Bước scheduling có thể đã hoàn thành; kubelet đang chuẩn bị container | Xem image pull, CSI/PVC, CNI, sandbox, runtime |
| Pod `Running` nhưng `Ready=False` | Pod đã được schedule; vấn đề là readiness hoặc ứng dụng | Kiểm tra probe, endpoints, logs và dependencies |
| Deployment không tạo được Pod, chỉ thấy `FailedCreate` | Có thể lỗi admission, quota, policy hoặc cấu hình controller | Đọc Events của Deployment/ReplicaSet/Job, chưa nên đổ lỗi scheduler |
| Pod có `schedulingGates` chưa được gỡ | Pod chưa đủ điều kiện đưa vào quy trình scheduling | Kiểm tra SchedulingGated/gates, không nhầm với FailedScheduling |

**Điểm mấu chốt:** `FailedScheduling` là dấu hiệu **không thể chọn node ở thời điểm scheduler đánh giá**. Nó không mô tả tất cả trường hợp Pod không chạy.

### 1.1. Cách đọc PodScheduled condition

Trong Pod YAML, có thể thấy:

```yaml
status:
  conditions:
    - type: PodScheduled
      status: "False"
      reason: Unschedulable
      message: '0/3 nodes are available: ...'
```

Đây là **trích đoạn status minh họa**, không phải manifest để tạo Pod. Khi scheduler tìm được node và bind thành công, `PodScheduled` thường chuyển sang `True`.

Nếu `PodScheduled=False`, đừng dùng `kubectl logs` làm bước đầu tiên khi container còn chưa được khởi chạy: sẽ không có application log để giải thích một xung đột `nodeAffinity` hoặc `taint`.

## 2. Một vòng scheduling thực sự kiểm tra những gì?

Ở mức khái niệm, scheduler lấy những Pod cần lập lịch và xử lý qua các bước plugin như **PreFilter, Filter, Score, Reserve, Permit, PreBind, Bind** theo profile được cấu hình. Không phải mọi plugin đều bật ở mọi cluster; thứ tự và thông báo phụ thuộc scheduler.

- **Filter:** loại các node không thỏa điều kiện bắt buộc. Ví dụ thiếu CPU request, không có GPU, không khớp node affinity, có taint chưa được tolerate hoặc volume không phù hợp.
- **Score:** xếp hạng những node **đã qua Filter** theo ưu tiên/cân bằng tài nguyên/affinity mềm và plugin tương ứng.
- **Bind:** gán Pod vào node được chọn, để kubelet có thể tiếp tục chạy container.

Nếu **không có node nào qua Filter**, scheduler không thể “score để lấy node gần đúng”. Đây chính là tình huống thường tạo `FailedScheduling`.

```mermaid
flowchart LR
    P["Pod có hard constraints"] --> N1["Node A"]
    P --> N2["Node B"]
    P --> N3["Node C"]
    N1 -->|"Không đủ CPU"| X1["Loại"]
    N2 -->|"Không khớp nodeSelector"| X2["Loại"]
    N3 -->|"Có taint NoSchedule chưa tolerate"| X3["Loại"]
    X1 --> F["Tập node hợp lệ = rỗng\nFailedScheduling"]
    X2 --> F
    X3 --> F
```

Một Pod có thể bị nhiều ràng buộc chặn trên **cùng node**. Do đó cần đọc các nguyên nhân và đối chiếu ràng buộc, không chỉ cộng máy móc số đếm trong một câu Event.

### 2.1. Hard constraint và soft preference

| Cơ chế | Loại ràng buộc | Không đạt thì sao? |
| --- | --- | --- |
| `nodeSelector` | **Bắt buộc** | Node bị loại |
| `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution` | **Bắt buộc** | Node bị loại |
| `nodeAffinity.preferredDuringSchedulingIgnoredDuringExecution` | **Ưu tiên** | Node vẫn có thể được chọn nếu thỏa hard constraints khác |
| `podAffinity.requiredDuringSchedulingIgnoredDuringExecution` | **Bắt buộc** | Node không có quan hệ Pod/nhóm topology cần thiết bị loại |
| `podAntiAffinity.requiredDuringSchedulingIgnoredDuringExecution` | **Bắt buộc** | Node xung đột với Pod đã có bị loại |
| `preferredDuringSchedulingIgnoredDuringExecution` của Pod affinity/anti-affinity | **Ưu tiên** | Ảnh hưởng điểm số, không tự khiến mọi node bị loại |
| Taint `NoSchedule` không được tolerate | **Chặn đặt Pod mới** | Node bị loại |
| Taint `PreferNoSchedule` | **Ưu tiên tránh** | Không nhất thiết chặn Pod |
| `topologySpreadConstraints.whenUnsatisfiable: DoNotSchedule` | **Bắt buộc** | Node làm vi phạm giới hạn skew có thể bị loại |
| `topologySpreadConstraints.whenUnsatisfiable: ScheduleAnyway` | **Ưu tiên** | Scheduler cố cân bằng nhưng vẫn có thể schedule |
| CPU/memory/extended resource requests | **Bắt buộc** khi Filter | Node thiếu tài nguyên được tính là không phù hợp |
| PV node affinity/volume binding | **Bắt buộc** theo ngữ nghĩa volume | Node không thể gắn/cấp volume bị loại |

**Quy tắc chẩn đoán:** Nếu chỉ có sở thích mềm không được đáp ứng, scheduler vẫn có thể chọn node khác. Nếu tất cả node đều bị loại, hãy tìm các **điều kiện bắt buộc** và xem giao của chúng có rỗng hay không.

## 3. Giải mã sự kiện FailedScheduling

Một ví dụ thông báo:

```text
Warning  FailedScheduling  default-scheduler
0/4 nodes are available: 1 Insufficient cpu,
2 node(s) didn't match Pod's node affinity/selector,
1 node(s) had untolerated taint {dedicated: infrastructure}.
preemption: 0/4 nodes are available:
4 Preemption is not helpful for scheduling.
```

Đây là **ví dụ mô phỏng**, không phải nội dung cố định mà mọi phiên bản scheduler luôn xuất ra. Một Event thật có thể gộp câu, diễn đạt khác, hiển thị nhiều lượt đánh giá và có preemption message khác.

### 3.1. Đọc từng phần

- **`Warning`**: Event type cảnh báo.
- **`FailedScheduling`**: reason do scheduler báo khi chưa chọn được node cho Pod.
- **`default-scheduler`**: thành phần phát sự kiện trong ví dụ; cluster có thể dùng scheduler profile hoặc scheduler tùy chỉnh.
- **`0/4 nodes are available`**: ở lượt đánh giá đó, **không node nào** trong số bốn node được xét là ứng viên phù hợp.
- **`Insufficient cpu`**: tài nguyên CPU khả dụng theo **requests/Allocatable** không đủ, **không đơn giản là CPU usage đang 100%**.
- **`didn't match Pod's node affinity/selector`**: node không thỏa selector hoặc node affinity bắt buộc.
- **`had untolerated taint`**: node có taint khiến Pod không đủ điều kiện đặt lên.
- **`preemption`**: scheduler đã đánh giá thêm khả năng giải phóng chỗ bằng preemption (khi liên quan), nhưng không tìm ra phương án hữu ích trong trường hợp minh họa.

### 3.2. Đừng cộng số đếm như một phép kiểm toán node tuyệt đối

Các lý do trong thông báo được tổng hợp theo kết quả plugin. Tùy cách scheduler báo lỗi, **một node có thể không qua nhiều bước kiểm tra**; số trong từng nhóm không nhất thiết tạo thành một phân hoạch duy nhất của tập node.

Ví dụ `Insufficient cpu` và `node affinity mismatch` có thể đồng thời đúng với cùng node, nhưng Event không cho biết đầy đủ mọi bước Filter và mọi thông tin topology. Hãy lấy **Pod spec + Node labels/taints/allocatable + các workload đang chạy** để xác nhận.

### 3.3. Events là tín hiệu theo thời điểm

`FailedScheduling` có thể xuất hiện nhiều lần với những message khác nhau:

- Autoscaler vừa thêm node nhưng device plugin chưa đăng ký GPU.
- Một Pod khác hoàn thành, CPU requests được giải phóng.
- Node vừa bị cordon hoặc có thêm taint.
- Một PVC mới được provision và bind.
- Có người cập nhật Pod template thông qua controller.

Đừng diễn giải dòng Event cũ như trạng thái vĩnh viễn. Event có thể bị gộp, có TTL và không phải kho audit. So `LAST SEEN`, `COUNT`, `metadata.creationTimestamp` và trạng thái Pod/Node mới nhất.

### 3.4. Lệnh thu thập thông tin trọng tâm

```bash
kubectl get pod POD_NAME -n NAMESPACE -o wide
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp

# Đọc Pod spec và condition để xem schedulerName, affinity, requests, volumes
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

Chỉ với quyền truy cập phù hợp, bạn cũng có thể đọc:

```bash
kubectl get nodes -o wide
kubectl get nodes --show-labels
kubectl describe node NODE_NAME
```

**Lưu ý dữ liệu:** `get pod -o yaml` có thể chứa biến môi trường, đường dẫn internal và thông tin cấu hình nhạy cảm; hãy rà soát/redact trước khi chia sẻ lên ticket hoặc chat.

## 4. Xung đột giữa nodeSelector và node affinity

Đây là nhóm lỗi rất thường gặp khi nhiều công cụ cùng áp chính sách placement.

### 4.1. nodeSelector là điều kiện bắt buộc

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
```

Pod chỉ phù hợp với node mang label `kubernetes.io/os=linux`. Nếu node có nhãn khác hoặc thiếu label, scheduler loại node đó.

### 4.2. required node affinity cũng bắt buộc

```yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                  - zone-a
                  - zone-b
```

Pod chỉ phù hợp với node có label zone nằm trong tập đã khai báo, **và vẫn phải thỏa nodeSelector** nếu có.

### 4.3. AND/OR: điểm dễ đọc sai

Quy tắc kết hợp:

1. **`nodeSelector` AND required node affinity**: cả hai phải thỏa.
2. Nhiều **`nodeSelectorTerms`** trong required node affinity có quan hệ **OR**: chỉ cần một term thỏa.
3. Nhiều **`matchExpressions` bên trong cùng một term** có quan hệ **AND**.
4. Với `operator: In`, nhiều giá trị trong `values` có quan hệ **OR** cho **một key**.
5. Preferred node affinity có thể tăng điểm số nhưng **không sửa được** một required condition mâu thuẫn.

```text
nodeSelector
  AND
(nodeSelectorTerm_1 OR nodeSelectorTerm_2 OR ...)

nodeSelectorTerm_1 =
  expression_A AND expression_B AND ...

expression_A với operator In =
  key có giá trị thuộc {value_1, value_2, ...}
```

Một điều kiện vừa yêu cầu `kubernetes.io/os=linux` bằng nodeSelector, vừa yêu cầu `kubernetes.io/os=windows` bằng required node affinity là **mâu thuẫn logic**, vì một node không thể có hai giá trị khác nhau cho cùng một label key.

### 4.4. “IgnoredDuringExecution” không có nghĩa điều kiện tùy chọn

`requiredDuringSchedulingIgnoredDuringExecution` có nghĩa điều kiện **bắt buộc tại thời điểm scheduling**; nếu label node đổi **sau khi Pod đã được lập lịch**, scheduler không tự đuổi Pod chỉ vì node affinity này không còn thỏa.

Không dùng việc đổi label sau scheduling để “sửa” các Pod đã chạy sai placement. Cần kiểm tra controller, taints/eviction, sức khỏe workload và quy trình thay Pod nếu muốn chuyển placement.

### 4.5. Cách sửa xung đột

- Xác định **mục tiêu thật**: chỉ Linux node, hay một GPU node pool, hay đúng một zone?
- Kiểm tra nhãn **hiện có** bằng `kubectl get nodes --show-labels`.
- Đảm bảo tất cả hard constraints có **ít nhất một node** cùng thỏa.
- Dùng preferred affinity nếu ý định chỉ là “ưu tiên” thay vì “bắt buộc”.
- Nếu hai policy đến từ Helm chart và admission/Operator khác nhau, sửa **nguồn khai báo trạng thái mong muốn**, không chỉ chỉnh trực tiếp Pod đã tạo.

**Không nên tự gắn label giả lên node** hoặc nới `nodeSelector` đến mức workload được đặt lên node không đáp ứng yêu cầu OS, bảo mật hoặc phần cứng.

## 5. Taints và tolerations: cho phép, không bắt buộc phải đặt

Node có thể có **taint** để hạn chế những Pod không phù hợp. Pod có **toleration** khớp với taint thì được phép đi qua điều kiện đó theo effect tương ứng.

Ví dụ node có taint:

```text
dedicated=infra:NoSchedule
```

Pod không có toleration phù hợp có thể bị scheduler loại khỏi node đó:

```text
1 node(s) had untolerated taint {dedicated: infra}
```

Toleration mẫu:

```yaml
spec:
  tolerations:
    - key: dedicated
      operator: Equal
      value: infra
      effect: NoSchedule
```

Đây chỉ là **đoạn Pod spec**. Nó không phải yêu cầu “hãy schedule Pod lên node infra”: nó chỉ loại bỏ **một rào cản**. Nếu node thiếu CPU hoặc không khớp node affinity, Pod vẫn `Pending`.

### 5.1. Phân biệt ba effect

| Effect | Hành vi cơ bản | Khi đọc FailedScheduling |
| --- | --- | --- |
| `NoSchedule` | Chặn Pod mới không có toleration phù hợp | Có thể là nguyên nhân node bị loại |
| `PreferNoSchedule` | Ưu tiên tránh đặt Pod nhưng không chặn tuyệt đối | Không nên xem như hard constraint |
| `NoExecute` | Ngăn Pod không tolerate tiếp tục ở node, có thể evict Pod đang chạy | Ảnh hưởng cả placement và vòng đời Pod |

Các taint như `node.kubernetes.io/not-ready`, `node.kubernetes.io/unreachable`, node pressure hoặc dedicated pool cần đọc theo ngữ cảnh. Không xóa taint hệ thống để làm Pod lab chạy nhanh.

### 5.2. `Exists` không tương đương `Equal`

```yaml
tolerations:
  - key: dedicated
    operator: Exists
    effect: NoSchedule
```

Toleration này có thể chấp nhận nhiều giá trị của cùng key/effect theo ngữ nghĩa Exists. Nó có phạm vi rộng hơn một toleration `Equal` với value cụ thể. **Không thêm `operator: Exists` không có key/effect cụ thể để “tolerate tất cả”** nếu workload không đáng được chạy lên các node nhạy cảm.

### 5.3. Cordon không giống taint

Node được `kubectl cordon` thường có `spec.unschedulable: true`. Scheduler không đặt Pod mới theo cách thông thường lên node đã cordon, ngay cả khi Pod có toleration cho những taint khác. Kiểm tra:

```bash
kubectl get nodes
kubectl describe node NODE_NAME
```

Thao tác `uncordon` node cần thẩm quyền và runbook bảo trì, không phải một bước sửa tùy tiện khi Pod Pending.

## 6. CPU/memory requests, GPU và tài nguyên đã đặt trước

### 6.1. Scheduler dùng requests, không dùng `kubectl top` để cộng chỗ

Giả sử một node:

```text
Allocatable CPU:             2000m
Requests đã được tính:       1800m
Pod mới cần:                  300m
CPU usage hiện đo được:        100m
```

Pod mới **không vừa** theo phép tính requests vì 1800m + 300m = 2100m, vượt `2000m` allocatable, dù usage hiện tại rất thấp.

`Insufficient cpu` vì thế không có nghĩa node đã sử dụng 100% CPU thực tế. Nó cho biết tổng yêu cầu lịch biểu không phù hợp tại thời điểm đó.

Các lệnh liên quan:

```bash
kubectl describe node NODE_NAME
kubectl top node NODE_NAME
kubectl get pods -A -o wide
```

`kubectl top` chỉ hoạt động nếu có Metrics Server/metrics pipeline; không có metrics không làm scheduler tự động mất khả năng đặt Pod. Phần `Allocated resources` của `describe node` cho biết requests/limits đang được tính, nhưng không phải biểu đồ usage.

### 6.2. Nhiều container làm tổng Pod request lớn hơn dự đoán

Ví dụ:

| Thành phần | CPU request | Memory request |
| --- | ---: | ---: |
| Container chính | 300m | 256Mi |
| Sidecar thông thường | 100m | 64Mi |
| **Tổng app containers** | **400m** | **320Mi** |

Nếu chỉ nhìn `resources` của container chính, bạn có thể đánh giá thiếu nhu cầu của Pod. Với **init containers thông thường**, effective request còn chịu quy tắc tính giai đoạn init; với **native sidecar** (`initContainers` có `restartPolicy: Always`), cần tính các giai đoạn chạy **chồng lấn**. Pod overhead hoặc resource cấp ở Pod-level trên phiên bản/tính năng phù hợp cũng có thể ảnh hưởng.

Không cộng bừa mọi init container như thể chúng chạy cùng lúc; hãy đọc Pod spec và quy tắc tài nguyên của cluster.

### 6.3. Limits và admission default có thể làm requests đổi

Trong một số tình huống, nếu container có **limit** mà không có **request** cho cùng loại tài nguyên và admission không cấp default khác, request có thể được mặc định bằng limit. `LimitRange` cũng có thể bổ sung request/limit.

Nếu manifest chỉ có:

```yaml
resources:
  limits:
    cpu: "2"
    memory: "4Gi"
```

Pod thực tế có thể request 2 CPU và 4 GiB, khiến scheduler không tìm được node. Kiểm tra **Pod đã được API chấp nhận**, không chỉ manifest trên máy.

### 6.4. GPU và extended resources

Pod khai báo:

```yaml
resources:
  limits:
    nvidia.com/gpu: "1"
```

thường yêu cầu scheduler tìm node có ít nhất một đơn vị GPU allocatable theo resource name ấy. Nếu không có GPU node, resource name sai hoặc mọi GPU đã được dành cho Pod khác, sự kiện có thể là `Insufficient nvidia.com/gpu`.

GPU utilization thấp **không chứng minh còn GPU để schedule**, bởi resource requests khác mức usage; thêm CPU node không GPU cũng không giúp. Không dùng `nvidia.com/gpu: "500m"` để tự yêu cầu nửa GPU: extended resources truyền thống sử dụng số lượng nguyên theo cơ chế đã được công bố.

### 6.5. Quota khác scheduler

`ResourceQuota` kiểm soát ngân sách namespace. Nếu Pod bị **từ chối tạo** do vượt quota, bạn có thể thấy `FailedCreate` ở ReplicaSet/Job chứ **không có Pod để scheduler đánh giá**. Nếu Pod đã được tạo nhưng `FailedScheduling` vì không đủ allocatable, đó là lớp scheduler.

Đọc:

```bash
kubectl get resourcequota,limitrange -n NAMESPACE
kubectl describe resourcequota -n NAMESPACE
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Phân biệt lớp thất bại để tránh “sửa” node bằng cách gỡ ResourceQuota, hoặc “sửa” quota khi thực tế thiếu GPU phù hợp.

## 7. Pod affinity và anti-affinity: phụ thuộc vào Pod khác

Khác node affinity xét **nhãn của node**, Pod affinity/anti-affinity xét **Pod khác** trong một miền topology (node, zone, vùng tùy định nghĩa).

### 7.1. Required Pod affinity có thể tạo phụ thuộc khó thỏa

Ví dụ một worker chỉ được phép chạy gần Pod có nhãn `app=cache` trên **cùng node**:

```yaml
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: cache
          topologyKey: kubernetes.io/hostname
```

Nếu không có Pod cache nào phù hợp trên những node scheduler xét, điều kiện có thể chặn placement. Khi có `namespaceSelector` hoặc `namespaces`, phạm vi tìm Pod cũng thay đổi; nếu không đặt, ngữ nghĩa mặc định theo namespace phải được hiểu đúng.

**Đừng nhầm với Service:** có Service tên `cache` không có nghĩa tồn tại Pod mang `app=cache` hoặc khớp Pod affinity.

### 7.2. Required Pod anti-affinity và tài nguyên node

Ví dụ không muốn hai Pod cùng label `app=api` chạy trên cùng node:

```yaml
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        - labelSelector:
            matchLabels:
              app: api
          topologyKey: kubernetes.io/hostname
```

Nếu cluster chỉ có **hai node phù hợp** nhưng Deployment yêu cầu **ba replica**, replica thứ ba có thể `Pending`. Vấn đề ở đây không nhất thiết là CPU/memory.

Nếu mục tiêu là **ưu tiên phân tán** nhưng vẫn chấp nhận đặt chung khi capacity thiếu, cân nhắc `preferredDuringSchedulingIgnoredDuringExecution` sau khi đánh giá rủi ro availability. Nếu ứng dụng yêu cầu HA thật sự trên nhiều failure domain, không hạ ràng buộc cứng chỉ để làm cột READY xanh.

### 7.3. Tự affinity và quy tắc đặc biệt

Một số trường hợp “Pod đầu tiên trong nhóm yêu cầu phải chạy gần Pod cùng nhóm” được scheduler xử lý bằng quy tắc riêng để tránh deadlock khi không có Pod nào trước đó. **Không lấy ngoại lệ này làm lý do bỏ kiểm tra Pod label, namespace và topology key.**

Khi affinity phức tạp, hãy xác định cụ thể **Pod tham chiếu nào có tồn tại**, ở namespace nào, trên node nào và có label phù hợp ở thời điểm đánh giá hay không.

## 8. Topology spread: phân tán đều cũng có thể khiến Pod kẹt

`topologySpreadConstraints` giúp điều phối Pod theo failure domains như **zone** hoặc **node**. Ví dụ:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: topology.kubernetes.io/zone
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: sample-api
```

Khi `whenUnsatisfiable: DoNotSchedule`, một node làm phân bố Pod vi phạm ngưỡng skew sẽ **không được chọn**. Nếu chỉ có một zone phù hợp hoặc một zone thiếu tài nguyên/nhãn, các Pod tiếp theo có thể không schedule được như dự đoán.

### 8.1. `ScheduleAnyway` khác `DoNotSchedule`

| Giá trị | Ý nghĩa | Khi nào cân nhắc? |
| --- | --- | --- |
| `DoNotSchedule` | Ràng buộc **bắt buộc** theo skew và tập domain đủ điều kiện | HA yêu cầu mức phân tán nghiêm ngặt |
| `ScheduleAnyway` | Scheduler **ưu tiên** node giúp giảm skew nhưng vẫn có thể schedule | Giữ khả dụng khi topology/capacity không cân bằng |

Các yếu tố như `minDomains`, `nodeAffinityPolicy`, `nodeTaintsPolicy` và nhãn topology thực tế có thể thay đổi cách tính domain/skew, tùy API và phiên bản. Đừng sửa `maxSkew` bừa nếu chưa hiểu domain nào đang được tính.

### 8.2. Nhãn topology phải tồn tại và được quản trị đúng

Nếu bạn đặt `topologyKey: topology.kubernetes.io/zone` mà những node được chọn **không có nhãn zone đúng**, scheduler không thể tính phân bố như bạn tưởng. Kiểm tra:

```bash
kubectl get nodes \
  -L topology.kubernetes.io/zone,kubernetes.io/hostname
```

Không tự gắn một nhãn zone giả lên node production: topology sai có thể khiến workload tưởng đã được phân tán, trong khi thực tế nằm cùng một failure domain.

## 9. PVC, PV và storage topology là ràng buộc scheduling

Một Pod cần volume cũng phải nằm trên node có thể dùng volume ấy.

### 9.1. PVC chưa Bound không luôn có nghĩa scheduler sai

Với StorageClass có `volumeBindingMode: Immediate`, PVC có thể được provision/bind trước khi scheduler chọn node. Với `WaitForFirstConsumer`, binding/provision có thể **đợi đến lúc biết Pod cần node nào** để chọn volume phù hợp topology.

Các Event có thể liên quan:

```text
pod has unbound immediate PersistentVolumeClaims
node(s) had volume node affinity conflict
```

Câu chữ cụ thể thay đổi theo phiên bản/plugin và trạng thái volume. Đừng nhầm PVC đang `Pending` do `WaitForFirstConsumer` là hỏng storage ngay lập tức; hãy đọc StorageClass/PVC Events và Pod scheduling cùng nhau.

### 9.2. PV node affinity conflict

Ví dụ PV có dữ liệu gắn với zone A, nhưng Pod yêu cầu `nodeSelector` zone B. Scheduler không thể chọn một node vừa thỏa placement zone B vừa gắn volume chỉ dùng được ở zone A.

```mermaid
flowchart TD
    P["Pod yêu cầu node zone-b"]
    V["PV chỉ khả dụng ở zone-a"]
    N["Có node nào thỏa cả hai?"]
    P --> N
    V --> N
    N --> E["Không: volume node affinity conflict\nhoặc Pending theo điều kiện storage"]
```

**Không xóa PVC/PV để chữa nhanh:** đó có thể là volume chứa dữ liệu thật. Hướng xử lý có thể là sửa placement phù hợp PV, migrate/snapshot/restore dữ liệu hoặc thay thiết kế storage theo runbook.

### 9.3. Các yếu tố storage khác

- CSI driver/StorageClass không hỗ trợ zone/node mong muốn.
- PVC access mode và chính sách attach/detach không phù hợp.
- Một volume không được sử dụng đồng thời theo cách ứng dụng giả định.
- Local PV có node affinity ràng buộc rất chặt.
- Pod còn thiếu storage credentials hoặc provisioner có lỗi; đó có thể là lỗi sau scheduling thay vì `FailedScheduling` thuần túy.

Kiểm tra bằng thao tác chỉ đọc:

```bash
kubectl get pvc -n NAMESPACE
kubectl describe pvc PVC_NAME -n NAMESPACE
kubectl get pv
kubectl get storageclass
kubectl describe pod POD_NAME -n NAMESPACE
```

## 10. Các ràng buộc khác dễ bị bỏ sót

### 10.1. HostPort và cổng đã chiếm

Khi Pod khai báo `hostPort`, scheduler cần tránh xung đột cổng host tương ứng trên cùng node theo các quy tắc liên quan. Ví dụ hai Pod muốn cùng `hostPort: 8080` và cùng protocol có thể không đặt được cùng node.

```yaml
ports:
  - containerPort: 8080
    hostPort: 8080
    protocol: TCP
```

**`containerPort` không tự tạo xung đột scheduling giống `hostPort`.** Phần lớn ứng dụng cần giao tiếp qua Service/Pod IP thì không cần `hostPort`. Nếu bắt buộc dùng hostPort, thiết kế phân bố node và số replica phù hợp.

### 10.2. Giới hạn số Pod trên node

Node còn CPU/RAM nhưng đã đạt giới hạn Pod được cấu hình (`allocatable.pods`) có thể không nhận thêm Pod. Một số môi trường bị giới hạn bởi CNI IP capacity, Pod density policy hoặc cấu hình kubelet.

```bash
kubectl get node NODE_NAME \
  -o jsonpath='{.status.allocatable.pods}{"\n"}'
kubectl describe node NODE_NAME
```

Đừng tự tăng `maxPods` trên production nếu CNI/IPAM và capacity node không hỗ trợ.

### 10.3. schedulerName và scheduling gates

Pod có thể khai báo:

```yaml
spec:
  schedulerName: custom-scheduler
```

Nếu scheduler tên đó không tồn tại hoặc không xử lý Pod, Pod có thể không được gán node, **không nhất thiết có `FailedScheduling` từ `default-scheduler`**. Tương tự, `schedulingGates` chờ được gỡ thì scheduler mới xét Pod.

Kiểm tra:

```bash
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.spec.schedulerName}{"\n"}'
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.spec.schedulingGates}{"\n"}'
```

### 10.4. Node readiness, network và disk pressure

Node có thể ở trạng thái `NotReady`, có taints do `MemoryPressure`/`DiskPressure` hoặc vừa được đưa vào bảo trì. Đừng chỉ xem label GPU/zone: hãy đọc `kubectl describe node`, Node conditions, taints và trạng thái cordon.

Một Pod đã được bind nhưng CNI không tạo Pod sandbox sẽ có hướng điều tra khác so với `FailedScheduling` do node bị taint; phân biệt giai đoạn trước khi sửa.

## 11. Preemption: vì sao “không hữu ích”?

Khi Pod có priority cao cần đặt lên node đã chứa những Pod priority thấp, scheduler có thể đánh giá **preemption** để giải phóng tài nguyên, tùy chính sách, cấu hình và tình trạng cluster.

Preemption có thể **giúp** khi:

- Node thỏa các ràng buộc node/zone/volume/taint của Pod mới.
- Vấn đề còn lại là thiếu tài nguyên có thể được giải phóng bằng cách loại một số Pod priority thấp hơn.
- Có nạn nhân phù hợp và scheduler có phương án thực hiện.

Preemption thường **không giúp** khi:

- Không node nào khớp `nodeSelector`/required node affinity.
- Node cần thiết có taint không được tolerate.
- Không node nào có volume/topology đáp ứng yêu cầu.
- Node không có GPU thiết yếu dù đã dừng Pod khác.
- Các Pod đang chạy không thể giải quyết những constraint cứng còn lại.

```text
preemption: 0/3 nodes are available:
3 Preemption is not helpful for scheduling.
```

Điều này **không** có nghĩa scheduler bị lỗi. Nó thường nói rằng ở tình huống đang xét, việc đẩy Pod khác ra khỏi node không tạo được ứng viên phù hợp. Các câu thông báo và việc có tìm được nạn nhân hay không phụ thuộc điều kiện thực tế.

### 11.1. Priority và PDB không phải giấy phép làm gián đoạn vô hạn

Preemption có thể ảnh hưởng workload khác. Scheduler cố xem xét `PodDisruptionBudget` trong lựa chọn nạn nhân theo cơ chế của nó, nhưng PDB **không phải rào cản tuyệt đối** ngăn preemption trong mọi tình huống.

**Không sửa PriorityClass/preemptionPolicy hoặc ép xóa Pod khác** chỉ để xử lý một Deployment lab có affinity sai. Trước tiên tìm xem liệu một node hợp lệ có tồn tại về mặt logic không.

### 11.2. Autoscaler cũng không giải được mọi xung đột

Cluster autoscaler có thể giúp khi chưa đủ node/capacity **và** tồn tại node pool có thể tạo node thỏa điều kiện. Nhưng nó không thể:

- Tạo node đồng thời có label `kubernetes.io/os=linux` **và** `kubernetes.io/os=windows`.
- Đảm bảo có GPU model mà cloud/account không còn quota/capacity.
- Chuyển PV local ở node A sang zone B một cách tự động.
- Vượt qua taint/nodeSelector mâu thuẫn vốn có trong Pod spec.

Vì vậy, “bật autoscaling và chờ” không phải kế hoạch sửa mọi `FailedScheduling`.

## 12. Quy trình chẩn đoán theo thứ tự: từ tín hiệu đến nguyên nhân

### Bước 1 — Xác định Pod chưa schedule hay chưa được tạo

```bash
kubectl get deployment,replicaset,pods -n NAMESPACE -o wide
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Nếu không có Pod, xem controller `FailedCreate`, admission, `ResourceQuota` và `LimitRange`. Nếu Pod tồn tại, đi tiếp.

### Bước 2 — Đọc scheduler condition và Events

```bash
kubectl describe pod POD_NAME -n NAMESPACE
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl get pod POD_NAME -n NAMESPACE \
  -o jsonpath='{.status.conditions}{"\n"}'
```

Ghi lại thời gian Event gần nhất, số node được xét và từng lý do loại node. Nếu đã có `nodeName`, chuyển sang kiểm tra kubelet/runtime/CSI/CNI và không mặc định tiếp tục chỉnh node affinity.

### Bước 3 — Đọc toàn bộ hard constraints của Pod

```bash
kubectl get pod POD_NAME -n NAMESPACE -o yaml
```

Xác định rõ:

- `nodeSelector`, required node affinity và preferred node affinity.
- Pod affinity/anti-affinity, labelSelector, namespace scope và topologyKey.
- `topologySpreadConstraints`, `maxSkew` và `whenUnsatisfiable`.
- Tolerations so với taints trên các node.
- `resources.requests` của **tất cả containers**, init/native sidecar và tài nguyên thiết bị.
- Volumes, PVC/PV topology, `hostPort` và `schedulerName`/scheduling gates.

Nếu Pod do Deployment/StatefulSet/Job quản lý, tìm **Pod template ở controller** để biết nguồn sinh constraint. Sửa Pod riêng lẻ có thể bị giới hạn bởi tính bất biến hoặc bị controller tạo lại theo template cũ.

### Bước 4 — Đối chiếu từng node có thể dùng

```bash
kubectl get nodes --show-labels
kubectl get nodes \
  -L kubernetes.io/os,topology.kubernetes.io/zone
kubectl describe node NODE_NAME
```

Đặt các điều kiện thành một bảng:

| Node | OS/nodeSelector | Required affinity | Taint tolerated | CPU/memory còn đủ theo requests | Volume/topology | Kết quả |
| --- | --- | --- | --- | --- | --- | --- |
| `worker-a` | Đạt | Không | Đạt | Đạt | Đạt | Loại |
| `worker-b` | Đạt | Đạt | **Không** | Đạt | Đạt | Loại |
| `worker-c` | Đạt | Đạt | Đạt | **Không** | Đạt | Loại |

Đây là **bảng tư duy**, không phải tự động xuất ra từ scheduler. Nếu mọi hàng đều “Loại”, bạn có một chứng cứ cụ thể về việc tập node khả dụng rỗng.

### Bước 5 — Chọn sửa tại **nguyên nhân gốc**

- **Sai ràng buộc logic:** sửa selector/affinity trong source manifest sau khi xác nhận placement mục tiêu.
- **Thiếu tài nguyên:** chỉnh requests dựa trên sizing thực tế, tăng capacity, giảm replica có kế hoạch hoặc dùng autoscaling phù hợp.
- **Taint bảo vệ pool:** chỉ thêm toleration khi workload thực sự được phép chạy ở pool ấy.
- **Storage topology:** sửa placement theo PV hoặc thiết kế migration/restore, không xóa claim tùy tiện.
- **Anti-affinity/topology spread:** cân bằng HA với số domain/node thực tế; không xóa constraint chỉ để hết Pending nếu phá yêu cầu availability.
- **GPU:** xác minh plugin, resource name, node pool, quota và thời gian provision.

### Bước 6 — Xác minh bằng Pod/Events mới, không chỉ “patch thành công”

Sau khi đổi **Pod template** của controller, kiểm tra Pod mới:

```bash
kubectl get pods -n NAMESPACE -o wide
kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
kubectl rollout status deployment/DEPLOYMENT_NAME \
  -n NAMESPACE --timeout=180s
```

Lệnh patch/`kubectl apply` được API chấp nhận **không đồng nghĩa** Pod đã schedule, container đã Ready hoặc ứng dụng đã qua smoke test.

## 13. Lab: tạo hai ràng buộc mâu thuẫn rồi sửa an toàn

Lab này tạo một Deployment BusyBox không đặc quyền host. Hai điều kiện cùng kiểm tra **key `kubernetes.io/os`** nhưng yêu cầu hai giá trị khác nhau: `linux` và `windows`. Vì một node không thể thỏa cả hai, Pod sẽ không schedule được **do xung đột logic**, không cần chiếm tài nguyên của node.

### 13.1. Điều kiện thực hành

- Cluster lab có ít nhất **một node Linux được phép schedule Pod** sau khi sửa ràng buộc, đủ 20m CPU/32Mi memory và pull được `busybox:1.36`.
- Có quyền tạo/xóa namespace, Deployment, Pod và xem Node/Events trong phạm vi được cấp.
- Không cần GPU, PVC, hostPort, `privileged` hay quyền quản trị node.
- Nếu cluster chỉ có Windows node hoặc mọi Linux node đều cordoned/tainted và không phù hợp, phần **sửa xung đột** sẽ chưa đủ để Deployment Ready; cần điều tra tiếp theo các bước trước.

Xác minh context và node:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes \
  -l kubernetes.io/os=linux -o wide
kubectl auth can-i create deployments.apps -n default
```

Tạo namespace chỉ khi bạn có quyền và tên chưa được dùng bởi người khác:

```bash
kubectl create namespace scheduling-lab
```

Nếu `scheduling-lab` đã tồn tại trong cluster dùng chung, hãy chọn namespace lab riêng khác và **sửa thống nhất** tất cả manifest/lệnh; đừng xóa namespace của nhóm khác.

### 13.2. Manifest có mâu thuẫn

Tạo file `scheduling-conflict.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: scheduling-demo
  namespace: scheduling-lab
  labels:
    app: scheduling-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: scheduling-demo
  template:
    metadata:
      labels:
        app: scheduling-demo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 10
      nodeSelector:
        kubernetes.io/os: linux
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
              - matchExpressions:
                  - key: kubernetes.io/os
                    operator: In
                    values:
                      - windows
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c", "sleep 3600"]
          resources:
            requests:
              cpu: "20m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

**Tại sao chắc chắn không có node phù hợp?**

```text
Điều kiện 1 (nodeSelector):          os == linux
Điều kiện 2 (required nodeAffinity): os in {windows}

Giao hai điều kiện:                  rỗng
```

Đây là **xung đột logic trong cùng Pod template**, không phải ví dụ “thiếu CPU”. Với mọi node và bất kể số lượng CPU, cùng một key label `kubernetes.io/os` không thể có đồng thời hai giá trị.

### 13.3. Áp dụng và xác nhận FailedScheduling

```bash
kubectl apply --dry-run=server -f scheduling-conflict.yaml
kubectl apply -f scheduling-conflict.yaml

kubectl get deployment scheduling-demo -n scheduling-lab
kubectl get pods -n scheduling-lab \
  -l app=scheduling-demo -o wide
```

**Server dry-run có thể PASS** vì YAML có schema hợp lệ; API server không bắt buộc phải chứng minh có node thỏa mọi ràng buộc tại admission. Khi Pod đã được tạo, scheduler sẽ phát hiện không có node phù hợp.

Lấy tên Pod thực tế:

```bash
kubectl get pods -n scheduling-lab -l app=scheduling-demo

# Thay POD_NAME bằng tên trả về ở lệnh trên.
kubectl describe pod POD_NAME -n scheduling-lab
kubectl get events -n scheduling-lab \
  --sort-by=.metadata.creationTimestamp
```

Bạn có thể thấy `FailedScheduling` liên quan `node affinity/selector`. Câu chữ và các lý do khác tùy cluster: ví dụ nhiều node còn có taint, Pod capacity hoặc hạn chế riêng. **Đừng đợi `rollout status` thành công ở bước này**: Pod được cố ý thiết kế để không thể schedule.

Đọc lại hai điều kiện từ Deployment:

```bash
kubectl get deployment scheduling-demo -n scheduling-lab \
  -o jsonpath='{.spec.template.spec.nodeSelector}{"\n"}'

kubectl get deployment scheduling-demo -n scheduling-lab \
  -o jsonpath='{.spec.template.spec.affinity.nodeAffinity}{"\n"}'
```

Điều bạn cần rút ra không phải là “Kubernetes tự sửa giúp”, mà là **không có phép chọn node nào cứu được hard constraints mâu thuẫn**.

### 13.4. Sửa đúng một trường ở Pod template

Để minh họa, ta thay required affinity từ `windows` sang `linux`, cho nó nhất quán với `nodeSelector`. Lệnh JSON Patch sau chỉ tác động đến **Deployment lab**, không sửa node:

```bash
kubectl patch deployment scheduling-demo -n scheduling-lab \
  --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/affinity/nodeAffinity/requiredDuringSchedulingIgnoredDuringExecution/nodeSelectorTerms/0/matchExpressions/0/values/0","value":"linux"}]'
```

Patch đổi `spec.template` của Deployment, vì thế Deployment controller tạo một **Pod template revision mới**. Pod Pending cũ được thay theo quy trình Deployment; không cần tự sửa field scheduling trên một Pod đã tạo.

Kiểm tra:

```bash
kubectl rollout status deployment/scheduling-demo \
  -n scheduling-lab --timeout=180s

kubectl get deployment,replicaset,pods \
  -n scheduling-lab -o wide
kubectl get events -n scheduling-lab \
  --sort-by=.metadata.creationTimestamp
```

Nếu có Linux worker đủ điều kiện, Deployment mới có thể trở thành Ready. Trường hợp vẫn `Pending`, **đọc Events mới**: lúc này có thể là CPU requests, node taints, image pull hoặc vấn đề khác. Không kết luận JSON Patch thất bại chỉ vì mọi node đều chưa thể nhận Pod.

### 13.5. Kiểm tra Pod đã schedule và ứng dụng chạy

```bash
kubectl get pods -n scheduling-lab \
  -l app=scheduling-demo -o wide
```

Chọn một Pod mới, xem `NODE` trong output và:

```bash
kubectl get pod POD_NAME -n scheduling-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl describe pod POD_NAME -n scheduling-lab
kubectl logs POD_NAME -n scheduling-lab -c worker --tail=20
```

Vì container chỉ `sleep`, **log có thể trống hoàn toàn** và điều đó không phải lỗi. Tín hiệu chính của bài này là Pod có `spec.nodeName`, `PodScheduled=True`, container Running và Deployment Ready.

### 13.6. Source of truth: tránh tái tạo lỗi

File `scheduling-conflict.yaml` ban đầu vẫn ghi `windows`. Nếu bạn chạy lại:

```bash
# KHÔNG chạy lại khi chưa sửa file: sẽ áp lại template mâu thuẫn.
kubectl apply -f scheduling-conflict.yaml
```

Deployment có thể tiếp tục rollout vào trạng thái xấu. Vì vậy sau lab phải **sửa file nguồn** cho `values: [linux]` hoặc giữ file này chỉ như một ví dụ lỗi có chủ đích, không đưa vào pipeline triển khai thật.

Trong production, nguyên tắc này áp dụng với Helm, Kustomize, GitOps và Operator: một hotfix `kubectl patch` trực tiếp có thể bị công cụ quản lý desired state **ghi đè** nếu nguồn chưa được đồng bộ.

### 13.7. Dọn tài nguyên

```bash
kubectl delete deployment scheduling-demo -n scheduling-lab

# Chỉ xóa namespace nếu chính bạn đã tạo riêng và không có dữ liệu khác.
kubectl delete namespace scheduling-lab
```

Không xóa namespace dùng chung. Lệnh xóa namespace sẽ xóa mọi tài nguyên namespaced bên trong, không chỉ Deployment minh họa. Không dùng `kubectl delete pods --all -A` hoặc xóa Pod hệ thống để “dọn” scheduling lab.

## 14. Các tình huống phức hợp thường gặp ngoài lab

### 14.1. Node có đủ RAM nhưng Pod bị taint chặn

**Bối cảnh:** Pod request 256Mi, node có nhiều RAM, nhưng Event báo `untolerated taint`.

**Giải thích:** Resource Fit chỉ là **một** bước. Nếu node thuộc pool chuyên dụng, thiếu toleration vẫn bị loại.

**Hướng xử lý:** Kiểm tra mục đích của taint. Nếu workload được phép dùng pool đó, thêm toleration **đúng key/value/effect** và mọi node selector cần thiết. Nếu không được phép, tăng capacity ở pool phù hợp thay vì bỏ taint của node.

### 14.2. Có ba node nhưng required Pod anti-affinity chỉ cho hai replica

**Bối cảnh:** Deployment cần 3 replica; chỉ 2 node đủ resource và có label topology mong muốn; required anti-affinity không cho hai replica cùng node.

**Giải thích:** Tập node có tài nguyên không đủ số **failure domain** thỏa ràng buộc.

**Hướng xử lý:** Bổ sung node/domain, sửa thiết kế HA hoặc chuyển sang preferred anti-affinity **chỉ khi** nghiệp vụ chấp nhận hạ mức phân tán.

### 14.3. PVC chỉ ở zone A, Pod chỉ được chọn node zone B

**Bối cảnh:** Pod dùng PVC đã bind với PV có node affinity chỉ cho zone A; `nodeSelector` bắt buộc zone B.

**Giải thích:** Scheduler không thể thỏa hai yêu cầu độc lập.

**Hướng xử lý:** Chọn node ở zone A nếu ứng dụng cho phép, hoặc dùng quy trình di chuyển/backup/restore volume. Không xóa PVC chứa dữ liệu để “được provision lại” khi chưa có kế hoạch phục hồi.

### 14.4. GPU request và node affinity khác model

**Bối cảnh:** Pod cần 1 `nvidia.com/gpu`, đồng thời required node affinity chỉ chọn node có GPU model X. Cluster còn GPU allocatable, nhưng chỉ trên node model Y.

**Giải thích:** Scheduler phải thỏa **tài nguyên và nhãn node cùng lúc**. Dư GPU ở node sai model không có ý nghĩa với Pod này.

**Hướng xử lý:** Xác nhận model thực sự cần, driver/SDK, GPU pool/quota và khả năng bổ sung node đúng loại. Không xóa model affinity nếu ứng dụng không tương thích.

### 14.5. CPU usage rất thấp nhưng `Insufficient cpu`

**Bối cảnh:** Metrics cho thấy CPU idle, nhưng tổng requests trên node gần Allocatable.

**Giải thích:** Scheduler tính **requests**, không “mượn” chỗ dựa trên usage tức thời.

**Hướng xử lý:** Right-size requests theo metrics dài hạn và peak có dự phòng, xem LimitRange default, mở rộng node pool hoặc điều chỉnh phân bố workload. Không đặt tất cả requests về 1m để đánh lừa scheduler.

### 14.6. Taint và topology spread cùng gây kẹt

**Bối cảnh:** Một zone có nhiều Pod, zone còn lại có node bị taint. `DoNotSchedule` yêu cầu cân bằng nhưng Pod mới không được vào zone còn lại.

**Giải thích:** Hard topology spread, eligibility do taints và resource fit tạo một **giao rỗng**. Tăng CPU ở zone đã quá nhiều Pod có thể không giúp.

**Hướng xử lý:** Tính lại eligible domains, ràng buộc `maxSkew`, taints, node label và năng lực đúng zone. Chọn thay đổi hợp lệ theo SLO và isolation.

### 14.7. Node mới xuất hiện nhưng Pending vẫn không hết

**Bối cảnh:** Autoscaler thêm một node, Event thay đổi từ `Insufficient cpu` sang `didn't match node selector`.

**Giải thích:** Node mới giải quyết tài nguyên nhưng **không thỏa placement**.

**Hướng xử lý:** Kiểm tra label, zone, taint và node template của pool autoscaler. Không tiếp tục scale-out vô hạn khi cấu hình node pool mới không đáp ứng hard constraints.

## 15. Những phương án “sửa nhanh” cần tránh

| Cách sửa vội | Vì sao nguy hiểm | Lựa chọn phù hợp hơn |
| --- | --- | --- |
| Bỏ toàn bộ `nodeSelector`/required affinity | Pod có thể chạy sai OS, hardware hoặc security zone | Sửa xung đột cụ thể theo mục tiêu placement |
| Thêm toleration `Exists` quá rộng | Mở quyền chạy lên node hạ tầng/nhạy cảm | Chỉ tolerate taint được phê duyệt |
| `kubectl uncordon` node đang bảo trì | Phá quy trình bảo trì, gây lỗi thêm | Trao đổi chủ node, chọn pool khác hoặc đợi maintenance |
| Xóa PVC/PV đang dùng | Nguy cơ mất dữ liệu | Xác minh topology và migration/backup |
| Đặt `spec.nodeName` bằng tay | Bỏ qua đường scheduler, không giải quyết mọi điều kiện runtime | Sửa Pod template và constraints để scheduler chọn hợp lệ |
| Hạ CPU/memory requests cực thấp | Scheduler overpack, OOM/latency/eviction có thể tăng | Right-size dựa trên workload thực |
| Tăng priority/preempt workload khác | Có thể gây gián đoạn dịch vụ khác nhưng vẫn không sửa affinity | Sửa hard constraints hoặc capacity đúng loại |
| Force-delete Pod/DaemonSet hệ thống | Làm mất chức năng CNI/CSI/logging | Điều tra Events và xử lý theo runbook |
| Chỉ kiểm tra `kubectl top` | Usage khác requests/allocatable | Đọc Pod resources và `Allocated resources` của node |
| Thấy Pod Running là đóng incident | Scheduling chỉ là bước đầu; app có thể không Ready | Kiểm tra readiness, logs, endpoints và SLO |
| Hotfix trực tiếp trên cluster rồi quên Git | GitOps/Helm có thể áp lại template lỗi | Đồng bộ manifest, review và theo dõi rollout |

## 16. Checklist xử lý FailedScheduling trong production

- [ ] Xác nhận đúng kubeconfig context, namespace, owner/controller của Pod và thời điểm sự cố.
- [ ] Phân biệt **không có Pod**, **Pod chưa có node**, **Pod đã bind nhưng container chưa chạy**.
- [ ] Ghi lại `PodScheduled`, `Unschedulable`, `FailedScheduling` và Events gần nhất, không chỉ dòng đầu.
- [ ] Kiểm tra cả `schedulerName` và `schedulingGates` nếu không thấy Event từ default-scheduler.
- [ ] Đối chiếu `nodeSelector` và required node affinity theo **AND/OR logic**.
- [ ] Phân biệt preferred affinity với hard constraints, không nới yêu cầu HA/security vô căn cứ.
- [ ] Đối chiếu Pod affinity/anti-affinity, selector/namespace và topology domains thực tế.
- [ ] Đối chiếu taints/tolerations, `NoSchedule`, `NoExecute`, trạng thái cordon và Node conditions.
- [ ] So tổng effective CPU/memory/extended resource requests của Pod với Node Allocatable, không chỉ metrics usage.
- [ ] Xem `LimitRange`, `ResourceQuota` và các default từ admission; tránh nhầm `FailedCreate` với `FailedScheduling`.
- [ ] Kiểm tra PVC/PV/StorageClass, volume node affinity và thời điểm volume binding.
- [ ] Kiểm tra `hostPort`, giới hạn Pod density, OS/arch, GPU resource name và node pool topology.
- [ ] Đánh giá liệu preemption/autoscaler có thực sự tạo **node phù hợp**, hay constraint logic vẫn bất khả thi.
- [ ] Chọn một sửa đổi nhỏ, có lý do và có thể rollback; không thay ngẫu nhiên nhiều ràng buộc cùng lúc.
- [ ] Sửa trong **controller Pod template và source of truth**; không dựa vào patch Pod bị controller tạo lại.
- [ ] Giám sát Pod/Events **mới**, rollout status, readiness và health/SLO của ứng dụng sau thay đổi.
- [ ] Lưu quyết định, nguyên nhân, ảnh hưởng và hướng phòng ngừa cho lần triển khai tiếp theo.

## 17. Câu hỏi tự kiểm tra

1. Vì sao Pod `Pending` và Pod `ContainerCreating` không nhất thiết có cùng nguyên nhân?
2. `FailedScheduling` với `0/5 nodes are available` có chứng minh cả năm node đều hỏng không?
3. Scheduler dùng CPU usage hiện tại hay CPU requests để quyết định tài nguyên phù hợp?
4. `nodeSelector` và required node affinity kết hợp theo phép AND hay OR?
5. Nhiều `nodeSelectorTerms` trong required node affinity có quan hệ gì?
6. Nếu nodeSelector yêu cầu `kubernetes.io/os=linux` và required affinity yêu cầu `kubernetes.io/os=windows`, thêm một node GPU có giúp không?
7. `preferredDuringSchedulingIgnoredDuringExecution` có đủ sức tự làm mọi node bị loại không?
8. Toleration cho `dedicated=infra:NoSchedule` có bắt scheduler phải chọn node infra không?
9. `NoSchedule`, `PreferNoSchedule` và `NoExecute` khác nhau ở đâu?
10. Vì sao required Pod anti-affinity có thể làm replica thứ ba Pending trên cluster chỉ có hai node?
11. `topologySpreadConstraints` với `DoNotSchedule` khác `ScheduleAnyway` về ảnh hưởng đến Filter thế nào?
12. PV node affinity conflict có nên xử lý bằng cách xóa PVC ngay không?
13. Vì sao `Insufficient nvidia.com/gpu` có thể xuất hiện khi GPU utilization đang thấp?
14. `preemption: Preemption is not helpful` gợi ý điều gì, và vì sao không nên tăng priority bừa?
15. Nếu không có Pod nào được tạo do quota, thành phần nào có thể đã từ chối trước scheduler?
16. Vì sao sửa `spec.template` của Deployment thường tốt hơn cố sửa trực tiếp Pod Pending?
17. Sau `kubectl patch` thành công và Pod được schedule, còn phải kiểm tra điều gì?
18. Vì sao một hotfix trực tiếp vào Deployment có thể “mất tác dụng” khi GitOps/Helm reconcile?

**Gợi ý trả lời:** (1) Pending chưa bind có thể do scheduler; ContainerCreating thường đã được gán node và đang chờ kubelet; (2) không, có thể là ràng buộc Pod không thỏa; (3) requests/Allocatable; (4) AND; (5) OR giữa các term, AND trong một term; (6) không, hai giá trị cùng key mâu thuẫn; (7) không; (8) không, chỉ cho phép không bị taint đó chặn; (9) chặn Pod mới, ưu tiên tránh, hoặc tác động cả Pod đang chạy; (10) required anti-affinity cấm colocate; (11) hard constraint so với ưu tiên; (12) không, cần kế hoạch storage an toàn; (13) GPU đã được dành theo requests hoặc không đúng loại; (14) preemption không tìm ra phương án hữu ích, thường hard constraints còn xung đột; (15) admission/ResourceQuota; (16) controller tạo Pod theo template và nhiều field Pod không sửa tự do; (17) container Ready, traffic/health/SLO; (18) source of truth vẫn chứa trạng thái cũ.

## Tổng kết

**`FailedScheduling` là tín hiệu scheduler không tìm thấy node thỏa tất cả điều kiện bắt buộc tại thời điểm đánh giá.** Đọc đúng `PodScheduled=False`, `spec.nodeName` và Events sẽ giúp bạn xác định nên điều tra scheduler, admission hay kubelet/runtime, thay vì chỉnh resource requests theo cảm tính.

Các constraint như `nodeSelector`, required affinity, taints/tolerations, topology spread `DoNotSchedule`, tài nguyên allocatable và volume topology phải được xét **đồng thời**. Một node có CPU rảnh vẫn có thể bị loại do taint; một node có GPU chưa chắc phù hợp với model; một PVC ở zone A không thể gắn tùy tiện lên Pod bắt buộc zone B. **Giao rỗng của các điều kiện cứng** không thể chữa bằng preemption hoặc thêm node sai loại.

Quy trình xử lý an toàn là **đọc Events → kiểm tra Pod spec → lập bảng node/constraints → sửa nguyên nhân gốc trong Pod template → giám sát Pod mới → xác nhận readiness và sức khỏe ứng dụng → đồng bộ source of truth**. Nhờ vậy bạn vừa khắc phục được Pod Pending, vừa giữ nguyên những ranh giới về bảo mật, HA, dữ liệu và topology vốn được thiết kế có chủ đích.
