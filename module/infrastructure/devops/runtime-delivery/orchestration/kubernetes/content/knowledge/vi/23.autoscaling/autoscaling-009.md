# Xung đột tín hiệu khi phối hợp HPA với VPA

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc **trạng thái mong muốn** và **vận hành an toàn**.

Trong chương **Tự động mở rộng**, một câu hỏi quan trọng là: **Có thể dùng Horizontal Pod Autoscaler (HPA) và Vertical Pod Autoscaler (VPA) cho cùng workload không?**

Câu trả lời không đơn thuần là “có” hay “không”. Cả hai có thể tồn tại, nhưng nếu HPA dựa vào **CPU utilization tính theo CPU request**, còn VPA đồng thời tự động thay đổi **CPU request**, hai controller có thể tác động vào **cùng một phép đo theo hai hướng khác nhau**. Hệ thống có thể dao động số Pod, thay đổi kích thước Pod bất ngờ hoặc tạo áp lực scheduler/cluster mà không cải thiện độ trễ thực tế.

Sau bài học, bạn có thể:

1. Mô tả khác biệt giữa **scale out/in** của HPA và **scale up/down per Pod** của VPA.
2. Giải thích công thức quyết định replica của HPA và vì sao CPU request nằm ở **mẫu số** của CPU utilization.
3. Phân tích xung đột điều khiển khi VPA thay CPU request trong khi HPA dùng CPU `averageUtilization`.
4. Phân biệt **xung đột trực tiếp về metric** với **tác động gián tiếp** qua scheduler, Cluster Autoscaler, quota, PodDisruptionBudget và giới hạn CPU/memory.
5. Lựa chọn mô hình ít xung đột: **VPA Off + HPA CPU**, **VPA memory-only + HPA CPU**, hoặc **HPA dùng metric không phụ thuộc request + VPA có kiểm soát**.
6. Nêu giới hạn và rủi ro của các `updateMode` VPA: `Off`, `Initial`, `Recreate`, `Auto` và cơ chế cập nhật tại chỗ khi platform hỗ trợ.
7. Đọc `kubectl describe hpa`, `kubectl top pods`, requests/limits của Pod và khuyến nghị VPA để chẩn đoán nguyên nhân thay vì chỉ tăng `maxReplicas`.
8. Thực hành triển khai một HPA CPU và một VPA **chỉ khuyến nghị** trong namespace lab riêng; mô phỏng số liệu và kiểm tra thay đổi theo thời gian mà không để cả hai tự điều chỉnh CPU request cùng lúc.

> **Phạm vi an toàn:** HPA là tính năng tích hợp sẵn trong Kubernetes; VPA thường cần **CRD và các thành phần VPA cài riêng**. Không giả định cluster có sẵn VPA, Metrics Server hoặc adapter metric nâng cao. Bài lab **không tự cài controller/CRD**, không tự bật VPA thay CPU request của workload đang được HPA CPU điều khiển, không phá Pod production để “thấy autoscaling”. Các manifest chỉ áp trên namespace và quota lab được cấp phép.

## 1. Ba câu hỏi mà ba loại autoscaler trả lời

Một workload thường có ba loại “kích thước”:

1. **Mỗi Pod cần bao nhiêu tài nguyên?** — CPU/memory requests và limits.
2. **Cần bao nhiêu Pod?** — số replica.
3. **Cluster cần bao nhiêu node/capacity?** — năng lực chạy các Pod đã được tạo.

Các cơ chế phổ biến tương ứng:

| Thành phần | Quyết định chính | Đầu vào điển hình | Đối tượng bị thay đổi |
| --- | --- | --- | --- |
| **HPA** | Số replica của workload | CPU/memory utilization, resource value, custom/external metrics | `scale` subresource, ví dụ Deployment replicas |
| **VPA** | CPU/memory request/limit **trên mỗi container/Pod** | Thống kê sử dụng tài nguyên lịch sử, chính sách min/max, workload characteristics | Pod resources tại admission/update, tùy VPA mode/controller |
| **Cluster Autoscaler / node provisioning** | Số/lớp node khả dụng | Pod Pending do tài nguyên, yêu cầu scheduler, giới hạn node group | Node groups / nodes |

HPA và VPA không phải “hai phiên bản của cùng một nút tăng tài nguyên”. Chúng điều chỉnh **hai biến khác nhau** và quan sát metric với **độ trễ khác nhau**.

### 1.1. Sơ đồ vòng điều khiển

```mermaid
flowchart LR
    U["Lưu lượng và workload"]
    P["Pod(s)\nCPU usage, memory usage"]
    M["Metrics Server / metrics adapters"]
    H["HPA controller\nchỉnh replicas"]
    V["VPA recommender\nđề xuất requests"]
    A["VPA admission/updater\nkhi mode cho phép"]
    D["Deployment/ReplicaSet"]
    S["Scheduler + quota\nnode capacity"]
    C["Node autoscaler\nkhi Pod unschedulable"]
    U --> P
    P --> M
    M --> H
    P --> V
    V --> A
    A -->|"có thể tạo Pod mới/chỉnh resources"| P
    H -->|"scale"| D --> P
    P --> S
    S --> C
    C -. "thêm/bớt node theo điều kiện" .-> S
```

**Mấu chốt:** VPA có thể làm thay đổi CPU requests là biến được dùng trong tỷ lệ CPU utilization của HPA. Khi VPA tạo thay đổi resources hoặc Pod thay thế, HPA lại quan sát một quần thể Pod mới. Hai controller có thể trở thành hai vòng điều khiển **liên kết**, thay vì hai tối ưu hóa độc lập.

### 1.2. Ví dụ ứng dụng xử lý đơn hàng

Một worker xử lý thông điệp từ queue:

- HPA thấy queue tăng dài, tăng từ 3 lên 8 replica.
- VPA thấy mỗi worker dùng CPU sát request, đề xuất CPU request cao hơn.
- Scheduler cần đủ node cho 8 Pod mới với requests cao hơn.
- Node autoscaler có thể phải tăng capacity.

Nếu HPA dùng **queue length**, việc VPA sửa CPU request không trực tiếp đổi công thức queue metric, dù capacity/scheduling vẫn bị ảnh hưởng. Nếu HPA dùng **CPU utilization**, VPA tăng CPU request có thể làm **tỷ lệ utilization giảm ngay cả khi CPU usage chưa đổi**. Đó là kiểu xung đột trọng tâm của bài này.

## 2. HPA đo CPU như thế nào?

HPA thường khai báo:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-hpa
  namespace: demo
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
```

Đoạn này là **minh họa**, không áp nguyên vào cluster nếu chưa có namespace/Deployment. Ý nghĩa của `averageUtilization: 60` là mục tiêu CPU utilization trung bình khoảng **60% so với CPU requests**, không phải “60% của toàn bộ CPU node” hoặc “60% CPU limit”.

### 2.1. CPU utilization có mẫu số là CPU request

Ví dụ cho một Pod:

```text
CPU request của container: 500m = 0,5 CPU
CPU usage thực đo:         400m = 0,4 CPU

CPU utilization = 400m / 500m × 100% = 80%
```

Nếu CPU request tăng lên 800m, **giữ nguyên CPU usage 400m** trong tình huống giả định:

```text
CPU utilization = 400m / 800m × 100% = 50%
```

Không có dòng code ứng dụng nào vừa chạy nhanh hơn; chỉ **mẫu số của metric đã đổi**.

### 2.2. Công thức replica của HPA

Trong trường hợp cơ bản:

```text
desiredReplicas = ceil(
  currentReplicas × currentMetricValue / desiredMetricValue
)
```

Với CPU utilization mục tiêu 60%:

```text
currentReplicas       = 4
current CPU utilization= 80%
target utilization    = 60%

desiredReplicas = ceil(4 × 80 / 60) = ceil(5,333...) = 6
```

HPA sau đó còn chịu `minReplicas`, `maxReplicas`, tolerance, readiness/missing metrics logic, stabilization và scaling policies. Công thức trên diễn giải **cơ chế chính**, không phải lời hứa số replica luôn đổi tức thì.

### 2.3. Resource metrics khác nhau

| Mẫu HPA metric | Mục tiêu | Có phụ thuộc resource request không? |
| --- | --- | --- |
| CPU `type: Utilization` | Trung bình tỷ lệ CPU usage / CPU request | **Có — trực tiếp** |
| Memory `type: Utilization` | Trung bình tỷ lệ memory usage / memory request | **Có — trực tiếp** |
| CPU `type: AverageValue` | CPU usage tuyệt đối trung bình mỗi Pod, ví dụ `300m` | **Không dùng CPU request làm mẫu số** |
| Memory `type: AverageValue` | Memory usage tuyệt đối trung bình mỗi Pod, ví dụ `256Mi` | **Không dùng memory request làm mẫu số** |
| Custom metric | Theo phép đo/adapter và `Value`/`AverageValue` | Tùy thiết kế metric; không mặc nhiên phụ thuộc request |
| External metric | Ví dụ queue length, backlog, traffic metric | Không trực tiếp phụ thuộc CPU request, nhưng có thể chịu ảnh hưởng gián tiếp |

**Nhầm lẫn hay gặp:** `averageUtilization: 60` không có cùng nghĩa với `averageValue: "600m"`. Một bên là **tỷ lệ trên requests**, bên kia là **giá trị CPU tuyệt đối**.

### 2.4. Khi container không có CPU request

Với HPA dùng CPU `Utilization`, thiếu CPU request ở container liên quan có thể khiến HPA **không tính được utilization hợp lệ**, vì không có mẫu số. HPA có thể hiển thị metric là unknown và các condition/event về missing request hoặc metric không dùng được.

```yaml
# Container request CPU cần có khi dùng CPU utilization-based HPA.
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
```

Việc Pod có CPU limit hoặc node còn dư CPU **không thay thế** CPU request cho phép đo này. Với Pod nhiều container, cần đánh giá cách HPA lấy resource usage/request tổng và các metric type tương ứng.

### 2.5. CPU limit có thể làm méo tín hiệu

Nếu CPU limit quá thấp, container có thể bị **CPU throttling**. Khi backlog/latency tăng, CPU usage được báo có thể bị giới hạn bởi quota. HPA CPU utilization không nhất thiết thấy đúng nhu cầu CPU **chưa được phục vụ**.

Ví dụ:

```text
Request: 100m
Limit:   150m
Nhu cầu ứng dụng khi tải cao: 500m
CPU usage thực đạt: ~150m do throttling
```

HPA có thể quan sát usage thấp hơn demand thật; lúc đó phải xem **throttling, latency, queue depth và saturation**, không chỉ sửa CPU target hoặc tăng replica một cách mù quáng. VPA thay request/limit cũng có thể thay đổi pattern này.

## 3. VPA điều chỉnh tài nguyên theo mỗi Pod như thế nào?

Vertical Pod Autoscaler thường gồm các thành phần:

- **Recommender:** quan sát lịch sử sử dụng tài nguyên và tạo khuyến nghị requests.
- **Updater:** quyết định những Pod nào cần cập nhật khi mode cho phép; tùy implementation có thể yêu cầu Pod được tạo lại.
- **Admission controller:** áp khuyến nghị tài nguyên khi Pod mới được tạo, theo policy/mode hỗ trợ.

VPA thường sử dụng nhóm API `autoscaling.k8s.io` thông qua **CRD**; không mặc định có sẵn trên mọi Kubernetes cluster.

### 3.1. Manifest VPA tối thiểu

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: api-vpa
  namespace: demo
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  updatePolicy:
    updateMode: "Off"
```

Với `updateMode: "Off"`, VPA **khuyến nghị nhưng không tự thay đổi resources của Pod**. Đây là mode đặc biệt hữu ích khi HPA CPU đang chạy và bạn muốn nghiên cứu kích thước Pod mà không tạo feedback loop tự động.

### 3.2. Khuyến nghị VPA cần được đọc đúng

Một VPA có thể cung cấp status dạng:

```yaml
# DỮ LIỆU MINH HỌA, không phải object đầy đủ.
status:
  recommendation:
    containerRecommendations:
      - containerName: web
        target:
          cpu: "450m"
          memory: "180Mi"
        lowerBound:
          cpu: "200m"
          memory: "96Mi"
        upperBound:
          cpu: "900m"
          memory: "512Mi"
        uncappedTarget:
          cpu: "450m"
          memory: "180Mi"
```

Ý nghĩa:

- `target`: khuyến nghị tài nguyên mục tiêu theo mô hình/giới hạn được áp dụng.
- `lowerBound`, `upperBound`: vùng khuyến nghị/độ tin cậy theo thuật toán, **không phải hard SLO**.
- `uncappedTarget`: khuyến nghị trước khi chịu một số giới hạn policy; có thể cao hơn `target` khi có `maxAllowed`.

Các trường hiện diện, cách tính và ý nghĩa chính xác có thể thay đổi theo phiên bản VPA; **đừng suy ra cấp phát ngay** chỉ vì status có `target`. Cần kiểm tra **Pod.spec.containers[].resources** sau admission/update để biết requests đang thực tế có gì.

### 3.3. Các chế độ cập nhật VPA

| `updateMode` | Tác động điển hình | Lưu ý |
| --- | --- | --- |
| `Off` | Chỉ cung cấp recommendation | Phù hợp làm quan sát/an toàn trước khi chấp nhận thay đổi |
| `Initial` | Áp tài nguyên khi **Pod được tạo**, không chủ động chỉnh Pod đang chạy | Vẫn có thể đổi requests trong rollout, reschedule hoặc HPA scale-out |
| `Recreate` | Có thể yêu cầu **evict/tạo lại Pod** để áp requests/limits | Gây gián đoạn, chờ PDB và scheduler |
| `Auto` | Chế độ cập nhật tự động theo behavior của bản VPA | Ở nhiều phiên bản lịch sử tương tự Recreate; **không suy ra luôn in-place** |
| `InPlaceOrRecreate` | Ưu tiên in-place resize khi platform/phiên bản hỗ trợ, có thể fallback recreate | Phụ thuộc Kubernetes/VPA feature support và constraints, phải kiểm thử |

**Không hardcode một mô tả updateMode cho mọi version.** VPA là hệ controller/CRD cài riêng, cập nhật tại chỗ của Pod resources và các mode mới phụ thuộc phiên bản Kubernetes, feature gates và CSI/runtime support. Đọc **CRD/schema và tài liệu của bản VPA thật** trước khi bật mode cập nhật.

### 3.4. VPA sửa requests không đồng nghĩa Pod lập tức có nhiều CPU

CPU request là cơ sở scheduler reservation và ảnh hưởng đến CPU shares; **CPU limit**, quota, capacity node và application parallelism quyết định những điều khác. Tăng request có thể:

- Giảm utilization ratio của HPA ngay khi usage giữ nguyên.
- Làm Pod **khó schedule** hơn trên node còn ít allocatable CPU.
- Làm namespace vượt **ResourceQuota** nếu tăng requests quá lớn.
- Thay đổi QoS class nếu requests/limits thay đổi theo quan hệ tương ứng.
- Tăng chi phí hoặc kích hoạt node autoscaler khi nhiều Pod trở thành Pending.
- Không giảm latency nếu bottleneck thật là database, network hoặc I/O.

Với memory, VPA có thể đổi request và/hoặc limit tùy `controlledValues`/policy. Thay memory request/limit không đảm bảo hết OOM nếu ứng dụng có memory leak hoặc dữ liệu tăng vô hạn.

## 4. Xung đột trực tiếp: CPU request vừa là “đầu ra” VPA vừa là “mẫu số” HPA

Giả sử Deployment có 4 Pod và HPA CPU utilization mục tiêu `60%`.

### 4.1. Trước khi VPA can thiệp

```text
Số Pod                 = 4
CPU request mỗi Pod    = 500m
CPU usage mỗi Pod      = 400m
CPU utilization        = 400 / 500 = 80%
HPA target             = 60%

HPA đề xuất = ceil(4 × 80 / 60) = 6 Pod
```

### 4.2. VPA nâng request nhưng tải chưa đổi

Giả sử VPA tăng request mỗi Pod lên `800m` vì lịch sử sử dụng cao. Trong phép so sánh này, **giữ số Pod và CPU usage không đổi** để cô lập tác động của mẫu số:

```text
Số Pod                 = 4
CPU request mỗi Pod    = 800m
CPU usage mỗi Pod      = 400m (giả định không đổi)
CPU utilization        = 400 / 800 = 50%
HPA target             = 60%

HPA đề xuất = ceil(4 × 50 / 60) = 4 Pod
```

Hai quyết định khác nhau (**6** và **4** Pod) xuất hiện dù **CPU usage không đổi**. Thay đổi này đến từ phép đo đã đổi mẫu số, chứ không chứng minh demand biến mất.

### 4.3. VPA hạ request lại có thể đẩy HPA scale-out

Giả sử VPA hạ CPU request còn `250m` trong khi mức dùng giả định vẫn là `400m`:

```text
CPU utilization = 400 / 250 = 160%
HPA đề xuất = ceil(4 × 160 / 60) = 11 Pod
```

Nếu HPA `maxReplicas: 10`, kết quả sẽ bị giới hạn ở **10**. Trong hệ thống thật, HPA còn có tolerance, stabilization, readiness/missing metric adjustments và CPU usage có thể thay đổi theo replica. Nhưng **hướng tác động** rất rõ: giảm request làm utilization tăng và có thể kéo HPA mở rộng.

### 4.4. Bảng “what-if” với cùng mức CPU usage

> **Giả định để minh họa:** Bốn Pod, mỗi Pod sử dụng CPU 400m, HPA target 60%. Không coi nhu cầu CPU trên mỗi Pod là cố định khi số replica thay đổi trong production.

| CPU request mỗi Pod | CPU usage mỗi Pod | Utilization | HPA đề xuất trước khi giới hạn min/max |
| ---: | ---: | ---: | ---: |
| `250m` | `400m` | 160% | 11 |
| `400m` | `400m` | 100% | 7 |
| `500m` | `400m` | 80% | 6 |
| `800m` | `400m` | 50% | 4 |
| `1000m` | `400m` | 40% | 3 |

Tất cả số replica đều xuất phát từ cùng lượng CPU giả định. VPA càng tăng request, HPA CPU utilization càng có khuynh hướng đề xuất ít replica hơn — **ngay cả khi lưu lượng chưa giảm**.

### 4.5. Vòng feedback có thể hình thành như thế nào?

```mermaid
flowchart TD
    A["Tải tăng / CPU usage cao"]
    B["HPA thấy CPU utilization cao\nscale out"]
    C["Tải chia sang nhiều Pod\nusage per Pod có thể giảm"]
    D["VPA quan sát lịch sử,\nđề xuất request mới"]
    E["VPA tăng hoặc giảm CPU requests"]
    F["Tỷ lệ usage/request của HPA thay đổi"]
    G["HPA scale in hoặc out theo tỷ lệ mới"]
    A --> B --> C --> D --> E --> F --> G
    G -. "làm thay đổi số Pod,\nload distribution, metric" .-> C
```

VPA có thể cân đối requests để phù hợp lịch sử tải, còn HPA cố đạt một **tỷ lệ** utilization. Nếu cả hai cùng cố tối ưu biến liên quan, sẽ có nhiều độ trễ:

1. Độ trễ đo CPU usage/metrics scrape.
2. Chu kỳ reconcile của HPA.
3. Window/statistics của VPA recommender.
4. Thời gian admission, resize hoặc evict/tạo Pod.
5. Thời gian scheduler/CSI/network cho Pod Ready.
6. Thời gian load balancer phân phối tải, cache/connection reuse ổn định.

Những delay này có thể làm controller phản ứng với **trạng thái cũ** khi trạng thái mới chưa ổn định, gây **oscillation/churn**. Không phải hai controller luôn oscillate; vấn đề là cấu hình thiếu tách biệt có thể tạo **vòng điều khiển khó dự đoán**.

### 4.6. Một kết quả HPA scale-down có thể là ảo giác

Giả sử VPA tăng CPU request từ 250m lên 500m. CPU usage ổn định 200m:

```text
Trước: 200/250 = 80% utilization
Sau:   200/500 = 40% utilization
```

HPA muốn scale-down vì utilization thấp hơn target. Nhưng người dùng có thể vẫn đang nhận 1000 requests/second và latency vẫn như cũ. Scale-down quá mạnh có thể làm **CPU thực mỗi Pod tăng trở lại**, khiến HPA scale-out sau đó.

**Nguyên tắc:** CPU utilization là một tín hiệu tốt khi requests được điều chỉnh có chủ đích, nhưng là tín hiệu nguy hiểm để phối hợp với một controller khác **liên tục thay requests** mà không có cơ chế tránh xung đột.

## 5. Những dạng xung đột và tác động gián tiếp cần phân biệt

### 5.1. HPA CPU utilization + VPA CPU tự động: trực tiếp nhất

```text
HPA input: CPU usage / CPU request
VPA output: CPU request
```

Đây là cặp có vòng feedback **trực tiếp**. Tránh để VPA tự động chỉnh CPU request cùng lúc với HPA dùng CPU utilization cho **cùng workload**, trừ khi platform đã thiết kế, kiểm thử và quan sát rõ điều kiện đặc thù.

### 5.2. HPA memory utilization + VPA memory tự động: tương tự

Nếu HPA dựa vào:

```yaml
metrics:
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 70
```

thì VPA thay memory request sẽ đổi mẫu số của memory utilization. Đây cũng là xung đột trực tiếp.

Khác CPU, **memory không giảm nhanh khi giảm tải** đối với nhiều runtime (cache, heap, GC). Memory-based HPA có thể scale kém nhạy hoặc giữ replica cao nếu ứng dụng giữ vùng nhớ đã cấp phát. Khi phối hợp với VPA, cần hiểu metric working set/usage của runtime, `OOMKilled`, memory limits và GC.

### 5.3. HPA CPU utilization + VPA chỉ chỉnh memory: không cùng mẫu số CPU

Nếu VPA **chỉ** thay memory requests, CPU request được giữ cố định, nên nó **không trực tiếp đổi mẫu số của CPU HPA**. Đây là một kiểu phối hợp thường ít xung đột hơn.

Tuy nhiên:

- Pod tăng memory request có thể không schedule được trên node hiện tại.
- Kích thước memory limit thay đổi có thể ảnh hưởng GC/app behavior và gián tiếp đổi CPU usage.
- VPA có thể tạo Pod mới hoặc gây disruption tùy updateMode.
- HPA scale-out thêm Pods làm tổng memory reservations tăng.
- ResourceQuota và node capacity vẫn là giới hạn.

**“Không xung đột trực tiếp” không đồng nghĩa “không cần kiểm thử”.**

### 5.4. HPA CPU AverageValue + VPA CPU: tránh mẫu số nhưng vẫn liên kết

HPA có thể đặt mục tiêu CPU usage tuyệt đối:

```yaml
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: AverageValue
        averageValue: "300m"
```

Khác `Utilization`, giá trị `300m` ở đây không chia cho CPU request. Vì vậy VPA tăng CPU request **không trực tiếp** làm HPA metric từ 80% thành 50%.

Nhưng VPA chỉnh CPU request/limit có thể đổi **CPU usage khả dụng**, CPU throttling, placement, số Pod Ready, tốc độ xử lý và metric. Điều này tạo **liên kết gián tiếp**, không phải cách “miễn nhiễm xung đột” tuyệt đối.

### 5.5. HPA queue/custom/external metric + VPA: tách tín hiệu tốt hơn

Với worker xử lý hàng đợi:

```text
HPA input: backlog / queue length / incoming work rate
VPA output: CPU/memory requests dựa trên lịch sử
```

Metric backlog không trực tiếp lấy CPU request làm mẫu số. Đây là mô hình có thể phù hợp nếu:

- Adapter metrics/KEDA hoặc hệ thống đo custom/external metrics đã được cấp phép và giám sát.
- Metric đại diện đúng lượng công việc, không bị stale.
- Requests/limits không khiến Pod Pending quá lâu hoặc bị throttling.
- HPA behavior, maxReplicas và node capacity được giới hạn.
- VPA mode có kế hoạch bảo vệ availability (PDB, rollout, downtime budget).

**Còn tác động gián tiếp:** VPA tăng kích thước mỗi Pod → scheduler cần capacity → số Pod Ready có thể thấp hơn mong muốn → queue vẫn cao → HPA tiếp tục đòi nhiều replica. Cần theo dõi `desiredReplicas`, `readyReplicas` và Pod Pending, không chỉ giá trị queue.

## 6. VPA `updateMode` quyết định rủi ro disruption

### 6.1. `Off` — quan sát để làm baseline

```yaml
spec:
  updatePolicy:
    updateMode: "Off"
```

VPA tiếp tục tính recommendation nhưng không tự chỉnh Pod resources. Bạn có thể:

1. Đọc khuyến nghị theo giờ/ngày/chu kỳ traffic.
2. Đối chiếu HPA current/desired replicas.
3. Quan sát CPU usage, throttling, memory working set, OOM, latency.
4. Lập kế hoạch sửa requests/limits trong GitOps.
5. Test ở staging trước khi rollout.

Đây là lựa chọn **an toàn và dễ giải thích nhất** khi đang có HPA CPU utilization trong production.

### 6.2. `Initial` — tưởng an toàn nhưng vẫn có coupling theo lần tạo Pod

VPA `Initial` thường áp resources khi Pod **được tạo mới**. Pod đang chạy không bị VPA updater chủ động evict chỉ để thay size. Tuy nhiên HPA vẫn có thể scale-out:

```text
Trước scale-out: Pod cũ request 200m
VPA cập nhật khuyến nghị lên 500m
HPA scale-out: Pod mới có thể nhận request 500m
```

Trong thời gian chuyển tiếp, các Pod thuộc **cùng Deployment** có thể có requests khác nhau. HPA tính resource utilization dựa trên metric/request của các Pod phù hợp, nên quần thể không đồng nhất có thể làm việc giải thích kết quả khó hơn.

Khi Deployment rollout hoặc Pod lỗi, số Pod dùng requests mới tăng dần, khiến HPA behavior tiếp tục thay đổi. `Initial` **giảm churn do VPA updater**, chứ không loại bỏ hoàn toàn xung đột tín hiệu nếu VPA chỉnh CPU request.

### 6.3. `Recreate` — có thể gây eviction và mất capacity tạm thời

Với chế độ updater được phép evict:

- Pod có thể bị terminate và controller tạo Pod mới nhận resources từ VPA.
- Nếu Pod mới lớn hơn, scheduler có thể không tìm được node đủ capacity.
- Nếu PDB ngăn eviction, update có thể chậm hoặc không diễn ra.
- Nếu readiness/startup chậm, số Pod Ready giảm trong quá trình đổi size.
- HPA có thể thấy CPU metrics thiếu/thay đổi và phản ứng thêm.

Đối với stateful workload, quá trình evict còn phụ thuộc volume attach/detach, leader election, quorum và session draining. **Không bật Recreate chỉ vì muốn requests “đúng khuyến nghị nhanh hơn”.**

### 6.4. `Auto` và in-place resize cần kiểm tra phiên bản thật

Một số VPA version định nghĩa `Auto` tương tự cơ chế tái tạo Pod; các phiên bản/bản phân phối có thể hỗ trợ tùy chọn cập nhật tại chỗ theo Kubernetes `InPlacePodVerticalScaling` và các điều kiện khác.

Trước khi dùng:

```bash
kubectl api-resources --api-group=autoscaling.k8s.io
kubectl get verticalpodautoscalers -A
```

Lệnh có thể báo resource không tồn tại nếu VPA chưa được cài. Nếu có, hãy hỏi platform về **VPA version, update modes được CRD chấp nhận, admission/updater health và in-place resize behavior**.

Không dùng `kubectl edit` đổi hàng loạt VPA sang `Auto` và giả định không có Pod restart.

### 6.5. PDB không phải lá chắn cho mọi disruption

`PodDisruptionBudget` có thể giới hạn một số **voluntary disruptions** như eviction qua API, theo các điều kiện áp dụng. Nhưng:

- PDB không ngăn node failure, OOM kill hoặc mọi kiểu Pod replacement.
- PDB quá chặt có thể khiến VPA updater không thể áp khuyến nghị.
- HPA minReplicas quá thấp và VPA eviction đồng thời có thể ảnh hưởng availability.
- Dù Pod đã được tạo lại, thời gian Ready và giao dịch đang xử lý vẫn cần ứng dụng quản lý.

Thiết kế phải phối hợp PDB, Deployment strategy, `terminationGracePeriodSeconds`, `preStop`/drain nếu cần, retries và HPA behavior.

## 7. HPA và VPA liên kết với Scheduler, ResourceQuota và Cluster Autoscaler

### 7.1. HPA scale-out khi VPA nâng requests

Giả sử:

```text
HPA mong muốn: 10 Pod
CPU request trước VPA: 200m/Pod   → tổng request 2 CPU
CPU request sau VPA:   800m/Pod   → tổng request 8 CPU
```

Kubernetes phải tìm capacity cho tổng requests. Nếu node pool chỉ có đủ chỗ cho 3 CPU requests:

- Một số Pod có thể `Pending` với `FailedScheduling`.
- HPA `desiredReplicas=10` nhưng `readyReplicas` thấp hơn.
- Node autoscaler có thể tạo thêm node **nếu được cài, node group/quota/topology hỗ trợ**.
- Nếu maxNodes, cloud quota, zone/taints/affinity hay PV topology hạn chế, scale-out **không thể thành công** chỉ bằng việc tăng HPA replicas.

### 7.2. VPA có thể khiến bin packing xấu đi

Một workload trước đó đặt 5 Pods/node có thể chỉ đặt 2 Pods/node sau khi memory request tăng. Dù traffic không đổi, số node và chi phí tăng.

Vì vậy khi đánh giá VPA recommendations cần xem:

- `allocatable` CPU/memory trên node và actual requested totals.
- Pod packing, fragmentation và topology constraints.
- Quota theo namespace và `LimitRange` defaults/min/max.
- Overcommit policy, CPU limit throttling, memory OOM risk.
- Pod priority/preemption nếu cluster dùng.

**Không xem tăng request là “miễn phí” chỉ vì CPU usage đo được không tăng.** Request là tín hiệu quan trọng với scheduler.

### 7.3. Scale-in và node scale-down có độ trễ riêng

HPA giảm replicas không nhất thiết làm node giảm ngay:

1. Pod có termination grace.
2. Workload khác đang dùng node.
3. PDB/eviction restrictions có thể ngăn drain.
4. PV topology, local storage và node affinity cản việc di chuyển.
5. Node autoscaler có stabilization/cooldown riêng.

Nếu HPA và VPA điều chỉnh quá thường xuyên, có thể tạo **chi phí node churn và disruption**, thay vì tiết kiệm tài nguyên.

### 7.4. Khi CPU request và limit cùng bị cập nhật

Một số policy VPA cho phép kiểm soát:

```yaml
# Trích đoạn minh họa; cần kiểm tra schema VPA của cluster.
resourcePolicy:
  containerPolicies:
    - containerName: web
      controlledResources:
        - cpu
        - memory
      controlledValues: RequestsOnly
```

`RequestsOnly` cho thấy ý định chỉ cập nhật requests, còn `RequestsAndLimits` có thể tác động cả giới hạn tùy semantics của VPA hiện hành. Chọn policy nào phải xét:

- Không để request vượt limit hiện có gây Pod không hợp lệ.
- Không làm memory limit thấp hơn nhu cầu thật gây OOM.
- Không làm CPU limit tăng vô hạn nếu tổ chức dùng quota/throttling controls.
- Đảm bảo namespace `ResourceQuota`, `LimitRange` và admission policy nhất quán.

Ví dụ trên **chưa là manifest VPA đầy đủ** và không được tự apply vào workload thật khi chưa kiểm chứng tài nguyên/container name/version.

## 8. Các cách phối hợp HPA và VPA có kiểm soát

### 8.1. Cách A — HPA CPU hoạt động, VPA chỉ gợi ý

**Phù hợp khi:** ứng dụng đã dùng HPA CPU utilization và đội vận hành muốn tối ưu CPU/memory requests mà không làm HPA tự điều chỉnh theo mẫu số liên tục.

```text
HPA: CPU Utilization → điều chỉnh số Pod
VPA: Off             → quan sát/khuyến nghị CPU và memory
GitOps review        → cập nhật requests theo một rollout có kiểm thử
```

Ưu điểm:

- Không có VPA updater âm thầm đổi CPU requests.
- Dễ biết thay đổi requests nào gây đổi HPA behavior.
- Có thể kiểm tra hiệu năng và quota trước production.

Đánh đổi:

- Requests cần được cập nhật thủ công/qua pipeline.
- Không tự thích ứng với thay đổi profile tài nguyên nhanh như VPA auto.

**Đây là mặc định khởi đầu được khuyến nghị trong bài học.**

### 8.2. Cách B — HPA CPU, VPA chỉ chỉnh memory

**Phù hợp khi:** CPU request được giữ ổn định để HPA CPU utilization dùng, nhưng memory needs thay đổi theo workload và VPA đã được triển khai an toàn.

```yaml
# CHỈ MINH HỌA resourcePolicy; kết hợp với VPA đầy đủ và mode đã phê duyệt.
resourcePolicy:
  containerPolicies:
    - containerName: web
      controlledResources:
        - memory
      controlledValues: RequestsOnly
```

Điểm then chốt: `controlledResources: ["memory"]` làm VPA **không điều khiển CPU request** của container ấy; HPA CPU utilization không chịu tác động mẫu số **trực tiếp** từ VPA.

Tuy nhiên cần:

1. Kiểm tra memory request/limit hợp lệ và profile OOM.
2. Test VPA updateMode: Pod có bị evict/recreate không.
3. Xem tác động scheduling và capacity khi memory request tăng.
4. Kiểm tra HPA CPU usage vẫn phản ánh demand thật khi memory pressure/GC thay đổi.
5. Quan sát cả HPA metrics và VPA recommendation qua vài chu kỳ traffic.

### 8.3. Cách C — HPA custom/external metric, VPA chỉnh resources

**Phù hợp khi:** số replica cần theo queue depth, request rate, p95 latency-aware business metric hoặc lượng công việc, còn VPA quản lý tài nguyên per Pod.

Ưu điểm là metric HPA **không trực tiếp phụ thuộc CPU/memory requests**, nếu thiết kế đúng. Đánh đổi:

- Cần metrics adapter/KEDA hoặc hệ thống tương ứng.
- Phải kiểm tra metric freshness, cardinality, permissions và failure behavior.
- Một queue metric có thể tăng vì backend dependency chậm chứ không phải thiếu CPU.
- VPA tăng resource request có thể khiến replicas mới không schedule.
- Replica tăng có thể gây áp lực database/queue partitions/downstream API.

**Không mặc định mọi custom metric đều tốt.** Một metric sai cũng tạo vòng điều khiển phản tác dụng, chỉ là vòng đó không xuất phát trực tiếp từ mẫu số CPU request.

### 8.4. Cách D — HPA CPU AverageValue, VPA CPU với hạn mức

Có thể loại bỏ **tác động mẫu số trực tiếp** bằng metric CPU `AverageValue`. Nhưng VPA vẫn có thể đổi CPU limits, Pod placement và usage, nên:

- Cần giới hạn `minAllowed/maxAllowed` hợp lý.
- Cần giám sát throttling và latency.
- Cần maxReplicas/cost bounds và node capacity.
- Cần thử các kịch bản scale-out/in và Pod replacement.

Đây không phải lựa chọn ưu tiên khi có thể dùng VPA Off hoặc tách CPU/memory rõ hơn. Không thay metric HPA trên production chỉ để “né xung đột” mà chưa khảo sát hành vi workload.

### 8.5. Ma trận quyết định

| Cấu hình | Xung đột request–utilization trực tiếp | Rủi ro chính | Khuyến nghị |
| --- | --- | --- | --- |
| HPA CPU `Utilization` + VPA `Off` | Không có cập nhật request tự động | Requests phải review thủ công | **Dễ vận hành, nên khởi đầu** |
| HPA CPU `Utilization` + VPA memory-only | Không trực tiếp qua CPU request | Memory/scheduler/recreation gián tiếp | Có thể dùng sau kiểm thử |
| HPA CPU `Utilization` + VPA CPU `Auto/Recreate` | **Có** | Feedback loop, eviction, Pending Pods | **Tránh mặc định** |
| HPA memory `Utilization` + VPA memory tự động | **Có** | Memory ratio và Pod churn | **Tránh mặc định** |
| HPA CPU `AverageValue` + VPA CPU | Không trực tiếp qua CPU request | Throttling, node capacity, disruption | Có thể xem xét có điều kiện |
| HPA queue/external + VPA CPU/memory | Không trực tiếp qua request denominator | Metric quality, scheduling, scaling costs | Phù hợp với workload và platform |
| Chỉ HPA | Không có VPA controller can thiệp | Per-Pod sizing có thể sai | Hữu ích cho stateless CPU-bound |
| Chỉ VPA | Không có HPA replica feedback | Không mở rộng replica theo traffic | Hữu ích cho workload ít cần scale-out |

## 9. Thời gian, ổn định hóa và tránh ra quyết định từ một snapshot

### 9.1. HPA không scale theo từng CPU spike tức thời

HPA có thể áp:

- Chu kỳ thu thập metrics.
- Tolerance quanh target để tránh chỉnh liên tục.
- Điều chỉnh với CPU usage khi Pod mới chưa Ready hoặc metric thiếu.
- `behavior.scaleUp` / `behavior.scaleDown` policies và stabilization windows.
- Giới hạn `minReplicas`/`maxReplicas`.

Ví dụ minh họa:

```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    policies:
      - type: Pods
        value: 2
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Pods
        value: 1
        periodSeconds: 60
```

Đây là **trích đoạn `HPA.spec.behavior`**, không phải một cấu hình “chuẩn tối ưu” cho mọi ứng dụng. Nó có thể giảm tốc độ scaling nhưng **không giải quyết căn nguyên** khi HPA CPU request denominator vẫn bị VPA điều chỉnh tự động.

### 9.2. VPA recommendation có lịch sử và độ trễ

Một khuyến nghị tài nguyên:

- Có thể phản ánh các ngày tải cao/thấp trước.
- Có thể không ổn định khi workload mới, Pod ít hoặc metrics thiếu.
- Có thể bị policy minAllowed/maxAllowed chặn.
- Có thể thay đổi sau khi HPA tăng/giảm replicas vì mỗi Pod nhận lưu lượng khác.
- Có thể bị nhiễu bởi startup spikes, CPU throttling, OOM events hoặc memory caches.

Đừng nhận một giá trị `target.cpu: 700m` đầu tiên sau vài phút làm chân lý. Đọc cả **trend** và điều kiện vận hành.

### 9.3. “Rung” replica không phải luôn do HPA sai

Triệu chứng:

```text
09:00 HPA: 4 -> 7 Pod
09:10 VPA: CPU request 300m -> 700m
09:15 HPA: 7 -> 4 Pod
09:30 CPU utilization tăng trở lại
09:32 HPA: 4 -> 7 Pod
```

Chuỗi trên là **ví dụ giả định**, không phải behavior bắt buộc. Trước khi kết luận:

1. Ghi timeline `HPA desired/current replicas`.
2. Ghi CPU usage và **CPU requests thực của từng Pod**, không chỉ Deployment template.
3. Đọc VPA recommendations, update mode, Pod creation timestamps.
4. Kiểm tra HPA metrics/status/conditions, missing metrics, node capacity.
5. Xem traffic rate/queue/latency để xác định demand thật.
6. Kiểm tra rollout, ConfigMap/Secret changes, readiness, throttling.

Nếu utilization giảm cùng lúc requests tăng nhưng request rate không đổi, đó là bằng chứng đáng nghi **request denominator** đã ảnh hưởng quyết định HPA.

## 10. Lab — HPA CPU cùng VPA `Off` trong namespace riêng

Mục tiêu lab:

- Thấy HPA dùng CPU utilization cần CPU request.
- Thấy VPA ở `Off` tạo recommendation (khi đã cài) **nhưng không tự thay requests**.
- Đọc khác biệt giữa `Pod.spec.resources.requests` và `VPA.status.recommendation`.
- Dùng bảng số liệu để suy luận vì sao **không** bật VPA CPU `Auto/Recreate` trên cùng CPU HPA mà chưa kiểm thử.

**Lab không cần tạo tải mạnh hoặc đạt maxReplicas.** Một HPA đứng yên khi workload nhàn rỗi vẫn là kết quả có ý nghĩa; thực hành chính là **hiểu đo đạc và quan hệ giữa controller**.

### 10.1. Preflight và quyền

Đảm bảo:

1. Cluster lab được phép tạo namespace, Deployment, Service, HPA.
2. API `autoscaling/v2` hoạt động.
3. Có **Metrics Server** hoặc nguồn resource metrics cung cấp CPU usage cho HPA; xác minh bằng `kubectl top`.
4. VPA CRD và recommender/updater/admission được platform cài nếu muốn phần VPA. Nếu không, vẫn làm phần HPA và bài tập tính tay, **không tự cài VPA**.
5. Image `busybox:1.36` có thể được tải từ registry được phê duyệt và phù hợp node.
6. Có đủ capacity/quota cho tối đa **4 Pods lab**, mỗi Pod request CPU 100m, memory 32Mi.
7. Namespace tên `autoscale-hpa-vpa-lab` chưa có owner khác; không dùng namespace production.

Kiểm tra context và metrics:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl api-resources --api-group=autoscaling
kubectl top nodes
kubectl top pods -A
```

`kubectl top` có thể bị từ chối do RBAC hoặc thiếu Metrics Server. Nếu resource CPU metrics chưa sẵn sàng, đừng kết luận HPA/VPA logic sai; giải quyết theo quy trình platform hoặc chỉ làm phần manifest/what-if.

Kiểm tra VPA API **nếu muốn tạo VPA**:

```bash
kubectl api-resources --api-group=autoscaling.k8s.io
```

Nếu không thấy `verticalpodautoscalers`, dừng **riêng bước tạo VPA**; không cài CRD/controller hay cấp cluster-admin cho bài lab.

Kiểm tra namespace trước khi tạo:

```bash
kubectl get namespace autoscale-hpa-vpa-lab
```

Chỉ khi namespace chưa có và bạn được phép:

```bash
kubectl create namespace autoscale-hpa-vpa-lab
```

Nếu tên đã có người dùng, chọn một namespace riêng khác và sửa **tất cả** tên namespace dưới đây trước khi áp.

### 10.2. Tạo Deployment và Service minh họa

Tạo file `autoscaling-demo-app.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hpa-vpa-demo
  namespace: autoscale-hpa-vpa-lab
  labels:
    app: hpa-vpa-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: hpa-vpa-demo
  template:
    metadata:
      labels:
        app: hpa-vpa-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /tmp/www
              printf 'autoscaling-hpa-vpa-demo\n' > /tmp/www/index.html
              exec httpd -f -p 8080 -h /tmp/www
          ports:
            - containerPort: 8080
              name: http
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "100m"
              memory: "32Mi"
            limits:
              cpu: "300m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: hpa-vpa-demo
  namespace: autoscale-hpa-vpa-lab
spec:
  type: ClusterIP
  selector:
    app: hpa-vpa-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

Đặc điểm thiết kế:

- Hai Pod ban đầu, cùng CPU request **100m**, memory request **32Mi**.
- Mỗi Pod có CPU limit **300m** để giới hạn tài nguyên lab.
- Server trả một chuỗi đơn giản, không nhận dữ liệu khách hàng.
- Không có Secret, PVC, hostNetwork, privileged Pod hay quyền Kubernetes API.
- Service **ClusterIP**, không mở Ingress/LoadBalancer công khai.

**Lưu ý:** BusyBox `httpd` gần như không tốn CPU khi không có request. HPA có thể không tự scale up trong lab; đó là hành vi bình thường. Không áp dụng một vòng lặp CPU vô hạn trên cluster dùng chung để “ép” kết quả.

Kiểm tra:

```bash
kubectl apply --dry-run=server -f autoscaling-demo-app.yaml
kubectl apply -f autoscaling-demo-app.yaml

kubectl rollout status deployment/hpa-vpa-demo \
  -n autoscale-hpa-vpa-lab --timeout=180s

kubectl get deployment,replicaset,pods,service \
  -n autoscale-hpa-vpa-lab -o wide
```

Nếu image pull, resource quota, security admission hoặc scheduler fail, xử lý trước khi gắn HPA/VPA. Không sửa HPA target để che lỗi Pod Pending.

### 10.3. Tạo HPA CPU utilization

Tạo file `autoscaling-demo-hpa.yaml`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: hpa-vpa-demo
  namespace: autoscale-hpa-vpa-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-vpa-demo
  minReplicas: 2
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

Mục đích:

- Mục tiêu **60% CPU request**, không phải CPU limit.
- Tối thiểu 2 replica, tối đa 4 replica để hạn chế blast radius/cost.
- Giữ `scaleDown.stabilizationWindowSeconds: 300` như một minh họa ổn định hóa; đây **không** phải cách khắc phục feedback loop gốc.

Áp:

```bash
kubectl apply --dry-run=server -f autoscaling-demo-hpa.yaml
kubectl apply -f autoscaling-demo-hpa.yaml

kubectl get hpa -n autoscale-hpa-vpa-lab
kubectl describe hpa hpa-vpa-demo -n autoscale-hpa-vpa-lab
kubectl top pods -n autoscale-hpa-vpa-lab
```

HPA có thể hiển thị CPU `<unknown>` hoặc `0%/60%` trong giai đoạn đầu khi metric chưa đủ, Pod mới chưa Ready hoặc nguồn metric cập nhật chậm. Không kết luận lỗi chỉ từ một lần đọc ngay sau apply.

### 10.4. Kiểm tra requests **thực trên Pod**

```bash
kubectl get deployment hpa-vpa-demo \
  -n autoscale-hpa-vpa-lab -o yaml

kubectl get pods -n autoscale-hpa-vpa-lab \
  -l app=hpa-vpa-demo -o yaml
```

Đọc với từng Pod:

```text
spec.containers[].name
spec.containers[].resources.requests.cpu
spec.containers[].resources.requests.memory
spec.containers[].resources.limits.cpu
spec.containers[].resources.limits.memory
```

**Quan trọng:** với VPA ở mode khác `Off`, Pod được tạo tại thời điểm khác nhau có thể có requests khác nhau. Xem riêng Pod spec thay vì chỉ đọc Deployment template; admission-time mutation có thể khiến Pod resources khác template.

### 10.5. Tạo VPA **Off** chỉ khi CRD/controller đã có

Nếu preflight đã xác minh VPA API/controller hoạt động, tạo file `autoscaling-demo-vpa-off.yaml`:

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: hpa-vpa-recommendation
  namespace: autoscale-hpa-vpa-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-vpa-demo
  updatePolicy:
    updateMode: "Off"
```

Áp:

```bash
kubectl apply --dry-run=server -f autoscaling-demo-vpa-off.yaml
kubectl apply -f autoscaling-demo-vpa-off.yaml

kubectl get verticalpodautoscalers -n autoscale-hpa-vpa-lab
kubectl describe verticalpodautoscaler hpa-vpa-recommendation \
  -n autoscale-hpa-vpa-lab

kubectl get verticalpodautoscaler hpa-vpa-recommendation \
  -n autoscale-hpa-vpa-lab -o yaml
```

**Kỳ vọng:** `updateMode: "Off"` nên VPA không tự chỉnh requests/limits của Pod. Recommendation có thể **chưa xuất hiện ngay** nếu cần thêm dữ liệu/histogram, workload mới hoặc recommender chưa sẵn sàng.

Nếu VPA CRD hiện diện nhưng không có recommendation, cần kiểm tra controller health/metrics và logs **theo quyền platform**, không tự đổi sang `Auto` để ép khuyến nghị.

### 10.6. Theo dõi theo thời gian

Các lệnh dùng theo chu kỳ khi cần:

```bash
kubectl get hpa hpa-vpa-demo -n autoscale-hpa-vpa-lab
kubectl describe hpa hpa-vpa-demo -n autoscale-hpa-vpa-lab

kubectl get deployment hpa-vpa-demo \
  -n autoscale-hpa-vpa-lab -o wide

kubectl top pods -n autoscale-hpa-vpa-lab

kubectl get events -n autoscale-hpa-vpa-lab \
  --sort-by=.metadata.creationTimestamp
```

Nếu VPA có:

```bash
kubectl get verticalpodautoscaler hpa-vpa-recommendation \
  -n autoscale-hpa-vpa-lab -o yaml
```

Ghi nhận:

| Mốc quan sát | Số Pod Ready | HPA current/desired | CPU usage | CPU request | VPA target CPU |
| --- | --- | --- | --- | --- | --- |
| Lần 1 | Đọc thực tế | Đọc thực tế | `kubectl top` | Pod spec | VPA status nếu có |
| Lần 2 | Đọc thực tế | Đọc thực tế | `kubectl top` | Pod spec | VPA status nếu có |
| Lần 3 | Đọc thực tế | Đọc thực tế | `kubectl top` | Pod spec | VPA status nếu có |

Không tự điền số “80%” khi app nhàn rỗi; metric thực có thể rất thấp và HPA giữ nguyên 2 replicas. Kết quả lab quan trọng là **nhìn đúng nguồn dữ liệu**.

### 10.7. Thử HTTP nội bộ mà không mở public

Nếu nền tảng cho phép port-forward:

```bash
# Giữ terminal này mở trong khi test.
kubectl port-forward -n autoscale-hpa-vpa-lab \
  service/hpa-vpa-demo 18080:8080
```

Ở terminal khác:

```bash
curl -i http://127.0.0.1:18080/
```

Kỳ vọng body `autoscaling-hpa-vpa-demo`. Một vài request HTTP như vậy **không bảo đảm CPU đủ cao để HPA scale-out**. Mục tiêu là xác nhận Service/app hoạt động; không dùng port-forward làm load test hiệu năng production.

### 10.8. Thực hành tính tay thay vì bật VPA Auto

Dùng các giả định **không thay đổi Deployment thật**:

```text
HPA:
  currentReplicas = 2
  averageUtilization target = 60%
  minReplicas = 2
  maxReplicas = 4

Trường hợp A:
  usage / Pod = 80m
  request / Pod = 100m
  utilization = 80%
  desired = ceil(2 × 80 / 60) = 3

Trường hợp B (VPA hypothetically tăng request lên 200m):
  usage / Pod = 80m (giữ nguyên để so sánh)
  utilization = 40%
  desired raw = ceil(2 × 40 / 60) = 2

Trường hợp C (VPA hypothetically hạ request còn 50m):
  usage / Pod = 80m
  utilization = 160%
  desired raw = ceil(2 × 160 / 60) = 6
  HPA bị maxReplicas=4 giới hạn còn 4
```

Trong lab thật, quyết định không nhất thiết bằng số tính tay vì có tolerance/stabilization, missing metrics và CPU usage thay đổi. Nhưng ví dụ chứng minh **CPU request là một đầu vào có thể thay đổi kết quả HPA khi dùng Utilization**.

### 10.9. Nếu muốn thử VPA memory-only

Đây là **thiết kế có điều kiện**, không phải bước bắt buộc của lab. Chỉ dùng khi platform đã:

- Hỗ trợ `resourcePolicy.containerPolicies[].controlledResources` đúng schema.
- Xác nhận cách updateMode áp memory requests/limits và ảnh hưởng restart.
- Có capacity, PDB/availability budget, limit policies rõ.
- Kiểm thử staging trước khi dùng trên workload thật.

Ví dụ:

```yaml
# MINH HỌA: không apply đồng thời với lab VPA Off khi chưa chuyển đổi có kiểm soát.
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: hpa-vpa-memory-only
  namespace: autoscale-hpa-vpa-lab
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-vpa-demo
  updatePolicy:
    updateMode: "Off"
  resourcePolicy:
    containerPolicies:
      - containerName: web
        controlledResources:
          - memory
        controlledValues: RequestsOnly
```

Ví dụ **vẫn dùng `Off`**, chỉ giới hạn khuyến nghị vào memory. Muốn tự động cập nhật memory cần đổi mode theo **quy trình platform và kiểm tra schema**, và trước hết phải **loại bỏ VPA khác cùng điều khiển target** để tránh ownership conflict. Không tạo hai VPA tự động cùng target.

### 10.10. Dọn tài nguyên lab an toàn

Nếu đã tạo VPA Off:

```bash
kubectl delete -f autoscaling-demo-vpa-off.yaml
```

Sau đó dọn HPA **trước**, rồi Deployment/Service:

```bash
kubectl delete -f autoscaling-demo-hpa.yaml
kubectl delete -f autoscaling-demo-app.yaml
```

Chỉ nếu namespace do bạn tạo riêng và không có resource khác:

```bash
kubectl delete namespace autoscale-hpa-vpa-lab
```

Không xóa Metrics Server, VPA CRDs/controller hoặc node autoscaler toàn cluster. Nếu đang có HPA/VPA ngoài bài lab trong namespace cùng tên, **không xóa namespace** và chỉ dọn chính những resources do bạn tạo.

## 11. Troubleshooting: phân biệt “HPA không scale” với “VPA thay requests”

### 11.1. Quy trình kiểm tra ngắn

```bash
kubectl config current-context
kubectl get hpa -n NAMESPACE -o wide
kubectl describe hpa HPA_NAME -n NAMESPACE

kubectl get deployment DEPLOYMENT_NAME -n NAMESPACE -o yaml
kubectl get pods -n NAMESPACE -o wide
kubectl top pods -n NAMESPACE

kubectl get events -n NAMESPACE \
  --sort-by=.metadata.creationTimestamp
```

Nếu VPA được cài và bạn có quyền:

```bash
kubectl get verticalpodautoscalers -n NAMESPACE
kubectl describe verticalpodautoscaler VPA_NAME -n NAMESPACE
kubectl get verticalpodautoscaler VPA_NAME -n NAMESPACE -o yaml
```

**Không phải cluster nào cũng có VPA API**. Nếu `kubectl get verticalpodautoscalers` báo unknown resource, trước hết xác minh platform có cài VPA; không cho rằng VPA không hoạt động chỉ từ tên resource tự đoán.

### 11.2. Các dấu hiệu phổ biến

| Triệu chứng | Khả năng | Hướng kiểm tra |
| --- | --- | --- |
| HPA `unknown` CPU metrics | Metrics Server lỗi/thiếu, Pod chưa Ready, thiếu CPU request | `kubectl top`, HPA conditions/Events, Pod requests |
| CPU usage tương đương nhưng HPA muốn ít replica hơn sau rollout | CPU requests của Pod mới cao hơn | So CPU usage/request trước-sau và VPA admission |
| Replicas dao động dù traffic ổn định | VPA CPU changes, HPA stabilization, Pod readiness, demand per Pod | Timeline requests + HPA metrics + traffic |
| HPA `desiredReplicas > readyReplicas` | Pods Pending, startup lâu, image, quota, VPA requests quá cao | `describe pods`, scheduler Events, resource quota |
| VPA khuyến nghị cao nhưng Pod requests không đổi | `updateMode: Off` hoặc policy/PDB/Updater constraints | Đây có thể là **hành vi đúng**, đọc mode |
| VPA mới tạo chưa có recommendation | Thiếu lịch sử usage hoặc recommender chưa xử lý | Metric availability, VPA status, controller health |
| VPA evict làm mất Pod Ready | Mode updater, PDB, Deployment strategy, startup time | Events/Pod age/availability metrics |
| Pod Pending sau VPA update | Requests vượt node allocatable/quota hoặc affinity/topology | Pod Events, requests, node capacity, autoscaler |
| CPU latency cao nhưng HPA không tăng | CPU throttling, metric sai, bottleneck I/O/DB | Throttling/latency/queue, HPA target |
| Scale out nhiều nhưng DB/backend quá tải | Horizontal scale vượt capacity downstream | Rate limiting, concurrency/backpressure, downstream SLO |
| HPA và VPA cùng sửa không thấy trong Deployment template | VPA admission mutate Pod lúc create | So Deployment template với Pod resource specs |
| VPA update bị chặn | PDB, minReplicas, updater availability, quota | VPA mode, Events/PDB, platform docs |
| HPA scaling liên tục dù VPA Off | Demand thực biến động hoặc HPA metric không phù hợp | HPA conditions/traffic, không đổ lỗi VPA |

### 11.3. HPA conditions cần đọc

Trong HPA status thường có các condition như:

- `AbleToScale`: controller có khả năng lấy scale target và tính toán theo trạng thái không?
- `ScalingActive`: có metric dùng được để quyết định scale không?
- `ScalingLimited`: replicas mong muốn có bị chặn bởi min/max hoặc scaling policy không?

Tên reason/message cụ thể phụ thuộc trạng thái và phiên bản. Ví dụ `ScalingLimited=True` có thể do đã chạm `maxReplicas`, **không nhất thiết do metrics-server lỗi**.

### 11.4. Đọc Pod resources chứ không chỉ Deployment template

Ví dụ Pod cũ và mới có thể khác:

```text
Pod web-abc   CPU request = 200m
Pod web-def   CPU request = 400m
Pod web-ghi   CPU request = 500m
```

Khi VPA `Initial` hoặc admission áp requests tại Pod creation, Deployment template có thể chưa đổi. HPA tính metric dựa trên requests **thực ở Pod**. Vì vậy:

1. Xác định Pod nào đang được Deployment chọn.
2. Đọc requests/limits của từng container.
3. So với VPA recommendation và Pod creation time.
4. So usage cùng giai đoạn và traffic.

Không lấy requests trên một Pod đại diện cho toàn bộ workload nếu đang rollout/reschedule.

### 11.5. VPA không chủ động chỉnh CPU nhưng HPA vẫn dao động

Nếu VPA `Off`, nó không có updater tự thay CPU requests. Khi HPA replica vẫn dao động, cần tìm:

- Traffic burstiness, request rate theo giờ.
- CPU initialization spikes, garbage collection và container readiness.
- Tolerance/stabilization behavior.
- Metrics delay hoặc missing datapoints.
- HPA dùng nhiều metrics; scale-out thường lấy đề xuất lớn nhất giữa các metric hợp lệ và scale-down có xử lý lỗi metrics thận trọng.
- App dependency latency hoặc throttling.

**Không kết luận mọi HPA flapping là xung đột HPA–VPA** chỉ vì có VPA object tồn tại.

### 11.6. Xung đột có thể bị che bởi `maxReplicas`

Ví dụ HPA muốn 11 replicas nhưng bị `maxReplicas: 4` chặn. Nhìn số replica luôn 4 có thể tưởng hệ thống ổn định; thật ra:

- CPU utilization cao.
- VPA request có thể quá thấp.
- CPU throttling/latency tăng.
- HPA không còn dư khả năng scale.

Đọc `ScalingLimited`, utilization, backlog và SLO. Không tăng `maxReplicas` vô hạn vì sẽ chuyển áp lực lên node/DB/downstream.

## 12. Runbook khi phát hiện tín hiệu HPA–VPA xung đột

### Bước 1 — Xác nhận có đúng một mục tiêu scale

Ghi lại Deployment/StatefulSet, HPA `scaleTargetRef`, VPA `targetRef`, namespace, names và versions. Không chỉnh nhầm hai workload khác nhau chỉ vì tên giống.

### Bước 2 — Xác định cả hai đang điều khiển gì

| Câu hỏi | Cần đọc |
| --- | --- |
| HPA dùng CPU/memory Utilization hay AverageValue? | `HPA.spec.metrics` |
| HPA còn metrics khác không? | `HPA.spec.metrics[]` và status |
| VPA ở mode nào? | `VPA.spec.updatePolicy.updateMode` |
| VPA có thể chỉnh CPU không? | `VPA.resourcePolicy.containerPolicies[].controlledResources` |
| VPA đang chỉ recommend hay update Pod? | VPA status, Pod resource history, Events |
| Có hai VPA cùng target không? | Danh sách VPA trong namespace |
| Có KEDA/Operator/controller khác điều khiển replicas không? | HPA owner refs và platform inventory |

### Bước 3 — Thu thập timeline chung

Tối thiểu:

- HPA replicas desired/current/ready.
- CPU/memory usage **và requests thực** trên từng Pod.
- VPA recommendation target/lower/upper cùng thời gian.
- Pod creation/termination/eviction Events.
- Deployment rollout/image/config changes.
- Traffic rate, queue/backlog, latency/error rate.
- Cluster node capacity, Pending Pods, Quota/PDB.

Nếu chỉ có HPA replicas và CPU utilization %, bạn có thể bỏ qua nguyên nhân VPA đã thay **mẫu số**.

### Bước 4 — Chọn biện pháp ổn định hóa ưu tiên tính liên tục

Các hướng tùy tình huống, cần phê duyệt:

1. **Giữ HPA CPU, chuyển VPA sang `Off`** để dừng thay requests tự động, sau khi đánh giá policy/Pod hiện tại.
2. Nếu muốn VPA tiếp tục cập nhật, **giới hạn VPA chỉ memory** khi HPA dùng CPU Utilization, đồng thời đánh giá scheduling/memory limit.
3. Nếu nghiệp vụ phù hợp, chuyển HPA sang queue/custom/external metric đã xác minh, rồi test trước khi cho VPA chỉnh CPU.
4. Cân chỉnh HPA `behavior` để giảm churn nhưng không dùng như biện pháp duy nhất.
5. Tạm thời giới hạn rollout/evictions theo runbook, đảm bảo đủ Pod Ready và capacity.

**Không đồng thời tắt cả HPA và VPA trên production theo phản xạ** nếu workload cần autoscaling để chịu tải; trước hết xác định hậu quả về capacity, SLO và kế hoạch rollback.

### Bước 5 — Kiểm chứng sau thay đổi

Quan sát đủ chu kỳ tải:

- Requests/limits không còn thay đổi ngoài dự định.
- HPA CPU utilization có tương quan với traffic/latency.
- Số Pod Ready theo kịp desired replicas.
- Không còn eviction/update churn bất thường.
- ResourceQuota/Cluster Autoscaler/node capacity nằm trong ngân sách.
- Error rate và business SLO không xấu đi.

Giữ bằng chứng trước/sau để tránh kết luận thành công chỉ vì một biểu đồ replica “phẳng” trong vài phút.

## 13. Bài tập thiết kế theo bốn tình huống

### 13.1. API stateless chịu tải CPU burst

**Bối cảnh:** một REST API CPU-bound, request rate thay đổi; hiện HPA CPU `60%`, requests CPU do đội dev set.

**Đề xuất:** giữ HPA CPU, tạo VPA `Off` để quan sát CPU/memory recommendations; cải thiện CPU requests qua canary/rollout có giám sát.

**Vì sao:** tránh feedback loop trực tiếp; CPU-based HPA có tín hiệu thích hợp nếu request tương đối ổn định và không bị CPU throttling nghiêm trọng.

**Điều cần test:** rps/latency, scale-up time, CPU throttling, utilization sau thay requests, rollout/pod readiness.

### 13.2. Worker lấy job từ queue

**Bối cảnh:** worker xử lý background tasks, CPU usage thấp khi không có job nhưng queue có thể tăng rất nhanh.

**Đề xuất:** xem HPA theo queue length/external metric (hoặc giải pháp scale theo queue đã được platform phê duyệt); VPA điều chỉnh resources có kiểm soát.

**Vì sao:** backlog phản ánh nhu cầu còn chờ tốt hơn CPU utilization trong một số workload I/O-bound hoặc chịu giới hạn concurrency.

**Rủi ro:** scale quá nhiều worker làm DB/third-party API throttled; queue metric stale; mỗi Pod lớn hơn không schedule được.

### 13.3. Ứng dụng JVM giữ memory cao

**Bối cảnh:** CPU tăng theo traffic nhưng JVM heap/cache giữ memory cao lâu sau peak. Đang có HPA memory Utilization và VPA memory auto.

**Nguy cơ:** VPA tăng memory requests làm HPA memory utilization giảm; HPA scale-in; memory per Pod lại tăng theo load/cache, tạo oscillation. Memory usage chưa chắc giảm theo rps.

**Đề xuất:** review metric HPA (CPU/throughput/queue), xác định heap và working set, VPA memory policy cùng limits rõ, test OOM/GC và capacity.

### 13.4. Database StatefulSet nhiều replica

**Bối cảnh:** PostgreSQL/Redis cluster với PVC RWO riêng, leader/quorum, PDB và storage topology.

**Nguy cơ:** VPA Recreate evict Pod đồng thời làm gián đoạn quorum hoặc attach/detach lâu; HPA scale replica không đồng nghĩa database tự thêm replica dữ liệu nhất quán.

**Đề xuất:** dùng operator/database-native scaling và tài liệu VPA compatibility phù hợp; có maintenance windows, backup/PITR, leader failover và kiểm tra storage/topology. Không áp cùng công thức HPA Deployment stateless cho StatefulSet dữ liệu quan trọng.

## 14. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
| --- | --- |
| “HPA và VPA tối ưu hai biến độc lập nên luôn chạy chung được.” | Requests do VPA điều chỉnh có thể là mẫu số metric HPA. |
| “CPU utilization 80% nghĩa Pod dùng 80% CPU node.” | HPA CPU Utilization tính theo **CPU request**. |
| “VPA tăng CPU request nghĩa ứng dụng đã dùng CPU nhiều hơn.” | Usage có thể không đổi, chỉ denominator đổi. |
| “HPA scale-in sau VPA tăng request chứng minh traffic giảm.” | Có thể là ảo giác utilization giảm. |
| “HPA CPU AverageValue hoàn toàn không chịu VPA.” | Tránh mẫu số trực tiếp, nhưng vẫn ảnh hưởng usage/limits/scheduling. |
| “VPA chỉ chỉnh memory thì không có tác động lên HPA CPU.” | Không trực tiếp, nhưng memory/GC/scheduler/eviction có thể tác động gián tiếp. |
| “VPA Initial không bao giờ tương tác HPA.” | HPA scale-out tạo Pod mới có thể dùng requests VPA mới. |
| “VPA Off không làm gì.” | VPA Off vẫn có thể cung cấp recommendation hữu ích. |
| “VPA Auto chắc chắn thay resources in-place.” | Behavior theo phiên bản/mode; có thể phải Recreate/evict. |
| “Có VPA resource tức Kubernetes cài sẵn mọi thành phần.” | VPA là CRD/controller cài riêng, cần recommender/updater/admission tương ứng. |
| “Pod requests cao hơn thì scheduler sẽ chạy nhanh hơn.” | Requests chủ yếu liên quan reservation/scheduling; latency tùy ứng dụng/limits/CPU thực. |
| “HPA desiredReplicas=10 nghĩa có 10 Pod Ready.” | Scheduler/quota/CSI/image/readiness có thể khiến Pod Pending. |
| “PDB ngăn mọi Pod restart.” | PDB chỉ áp với một số voluntary disruptions; không chặn node failure/OOM. |
| “HPA stabilization chữa nguyên nhân VPA xung đột.” | Chỉ giảm churn, không xóa dependency metric/request. |
| “Cứ tăng maxReplicas sẽ hết latency.” | Có thể thiếu node, tắc database, quota hoặc downstream. |
| “Ba Pod đủ tải thì database cũng chịu gấp ba request.” | Phải xét bottleneck và khả năng của downstream. |
| “HPA unknown metrics nghĩa application không có CPU.” | Có thể thiếu metrics-server, requests hoặc Pod chưa Ready. |
| “Deployment template chứa requests thực của mọi Pod.” | VPA admission có thể mutate resources Pod lúc tạo. |
| “Cứ tạo hai VPA cho cùng Deployment để chia CPU/memory.” | Ownership/update conflict có thể xảy ra; cần thiết kế một chính sách rõ. |
| “Pod mới lớn hơn thì node autoscaler chắc chắn thêm node.” | Còn giới hạn node group, quota, topology, thời gian scale. |

## 15. Checklist trước khi phối hợp HPA và VPA

### 15.1. Metrics và mục tiêu

- [ ] Xác định **HPA đang dùng metric nào**: CPU/memory Utilization, AverageValue, custom hay external.
- [ ] Nếu dùng Utilization, biết rõ **resource request nào nằm ở mẫu số**.
- [ ] Đã xác nhận CPU/memory requests có đầy đủ, hợp lệ cho các container.
- [ ] VPA `controlledResources` có đụng tài nguyên HPA Utilization đang dùng không?
- [ ] Biết VPA đang `Off`, `Initial`, `Recreate`, `Auto` hay mode khác theo version.
- [ ] Không nhầm VPA recommendation với requests thực tế trên Pod.
- [ ] Có dashboard về raw CPU usage, requests/limits, CPU throttling, memory, OOM và latency.
- [ ] Có metric nghiệp vụ (rps, queue, p95 latency, error rate), không chỉ % CPU.
- [ ] Biết missing metrics, Pod initialization và HPA tolerance/stabilization ảnh hưởng phép tính.

### 15.2. Năng lực và availability

- [ ] HPA `minReplicas/maxReplicas` phù hợp capacity và ngân sách.
- [ ] Đã kiểm tra scheduler, node allocatable, ResourceQuota, LimitRange và topology.
- [ ] Có dự phòng node phù hợp hoặc node autoscaler có giới hạn/lead time rõ.
- [ ] Nếu VPA có eviction/update, đã kiểm tra PDB, readiness và graceful termination.
- [ ] Đã xác định tác động lên StatefulSet/PVC/quorum nếu workload stateful.
- [ ] Không để VPA updateCPU auto làm HPA CPU Utilization thay mẫu số ngoài kiểm soát.
- [ ] Nếu dùng VPA memory-only, kiểm tra memory limits, GC, OOM, Pod churn và scheduling.
- [ ] Nếu HPA dùng external metric, đã kiểm tra adapter, freshness, metric semantics và fallback.
- [ ] Cân nhắc capacity/bottleneck của DB/queue/downstream khi scale replicas.

### 15.3. Quy trình triển khai và khắc phục

- [ ] Đã xác nhận kubeconfig context, namespace, workload owner.
- [ ] Biết VPA CRD/controller có sẵn hay không; không tự cài cluster-wide thành phần trên production.
- [ ] Chạy VPA `Off` để lấy baseline trước khi bật cập nhật tự động.
- [ ] Đã có canary/staging test cho thay đổi requests/limits hoặc HPA metrics.
- [ ] Đã đo timeline replica/requests/usage/traffic trước và sau thay đổi.
- [ ] Có giám sát Pending Pods, eviction, rollout churn và Cluster Autoscaler activity.
- [ ] Giới hạn blast radius bằng maxReplicas, minAllowed/maxAllowed và quota hợp lý.
- [ ] Không chỉ dựa `kubectl apply` thành công để tuyên bố autoscaling hoạt động.
- [ ] Có kế hoạch rollback bảo vệ availability, cập nhật GitOps/Helm/Operator source of truth.
- [ ] Người trực incident biết phân biệt **request denominator** với **demand thật**.

## 16. Câu hỏi tự kiểm tra

1. HPA và VPA điều chỉnh biến nào của workload?
2. Vì sao CPU `averageUtilization` phụ thuộc CPU request?
3. Pod dùng 400m CPU, request 500m: utilization là bao nhiêu?
4. Nếu giữ usage 400m nhưng request tăng 800m, utilization thành bao nhiêu?
5. Với 4 Pod, metric 80%, target 60%, công thức cơ bản HPA đề xuất mấy Pod?
6. Với 4 Pod, metric 50%, target 60%, công thức đề xuất mấy Pod?
7. Vì sao kết quả ở câu 5 và 6 khác nhau có thể không phản ánh traffic đổi?
8. HPA `AverageValue: 300m` khác `averageUtilization: 60` thế nào?
9. VPA `Off` có đưa recommendation không?
10. VPA `Initial` có thể thay CPU request khi HPA scale-out tạo Pod mới không?
11. Vì sao VPA `Recreate` có thể làm HPA thấy missing metrics hoặc ít Pod Ready hơn?
12. VPA `Auto` có mặc định bảo đảm cập nhật in-place trên mọi cluster không?
13. Có thể đặt HPA memory Utilization và VPA memory auto mà không có vòng denominator không?
14. VPA memory-only kết hợp HPA CPU có thể ảnh hưởng scheduling thế nào?
15. HPA custom queue metric có trực tiếp chia cho CPU request không?
16. Vì sao metric queue vẫn cần test khi dùng với VPA?
17. Nếu VPA tăng CPU request từ 200m lên 800m cho 10 Pod, tổng CPU requested đổi từ bao nhiêu tới bao nhiêu?
18. HPA desiredReplicas=10 nhưng chỉ 4 Pod Ready có những nguyên nhân nào?
19. Vì sao CPU throttling có thể làm CPU HPA đánh giá chưa đúng demand thật?
20. Khi HPA CPU hiển thị `unknown`, cần xem metric source và field nào?
21. Vì sao Deployment template có thể khác Pod CPU request thật?
22. `ScalingLimited=True` có thể có ý nghĩa gì?
23. PDB có thể làm chậm VPA update không? Có ngăn mọi lỗi Pod không?
24. Khi VPA Off nhưng HPA vẫn flapping, có nên quy hết nguyên nhân cho VPA không?
25. Vì sao sửa HPA stabilization window chưa xử lý tận gốc xung đột CPU denominator?
26. Khi một workload dùng cả HPA CPU và VPA CPU Auto, ba tín hiệu tối thiểu nào nên thu thập theo timeline?
27. Với app JVM, tại sao memory-based HPA có thể khó diễn giải?
28. VPA CPU recommendation nên được áp thẳng lên mọi Pod production không cần test?
29. Khi CPU request cao hơn, Kubernetes có tự bảo đảm latency thấp hơn không?
30. Tại sao tăng maxReplicas có thể đẩy lỗi sang database/downstream?
31. Vì sao VPA không phải resource có sẵn trên mọi cluster Kubernetes?
32. Bài lab tạo VPA `Off` đã chứng minh điều gì và **chưa** chứng minh điều gì?
33. Nếu muốn tách tín hiệu, ba chiến lược phối hợp ít xung đột thường gặp là gì?
34. Vì sao một Pod Pending sau VPA update có thể kích hoạt Cluster Autoscaler nhưng vẫn không được chạy?
35. Trước khi chuyển VPA từ Off sang Recreate/Auto, cần kiểm tra điều gì về availability, mode và quyền?

**Gợi ý trả lời:** (1) HPA chỉnh replicas, VPA chỉnh requests/limits mỗi Pod theo mode; (2) CPU usage chia CPU request; (3) 80%; (4) 50%; (5) 6; (6) 4; (7) mẫu số đổi; (8) CPU usage tuyệt đối so với tỷ lệ request; (9) có nếu recommender có dữ liệu; (10) có thể; (11) eviction/recreation; (12) không; (13) không, vẫn có xung đột trực tiếp; (14) tăng memory request có thể làm Pod Pending/đòi node mới; (15) không trực tiếp; (16) metric quality, backlog và scheduling; (17) từ 2 CPU lên 8 CPU; (18) resource quota, node capacity, scheduler, image, readiness; (19) usage bị limit thấp hơn CPU demand; (20) Metrics Server, readiness, CPU requests, HPA conditions; (21) admission-time VPA mutation; (22) chạm min/max hoặc scaling policy; (23) có thể, nhưng PDB không ngăn failure/OOM; (24) không; (25) chỉ ổn định phản ứng, metric/request vẫn liên kết; (26) CPU usage, CPU request từng Pod, HPA replicas/metrics và VPA recommendations; (27) heap/cache không giảm ngay khi tải thấp; (28) không, cần review, staging và SLO; (29) không; (30) mở rộng concurrency khiến downstream bão hòa; (31) VPA CRDs/controllers cài riêng; (32) quan sát recommendation không thay Pod, chưa chứng minh Auto an toàn; (33) VPA Off+HPA CPU, VPA memory-only+HPA CPU, HPA external/custom+VPA có kiểm soát; (34) còn quota/topology/maxNodes/driver limits; (35) schema/version, PDB, rollout, capacity, quota, rollback và traffic/SLO.

## Tổng kết

**HPA và VPA không mặc nhiên độc lập.** Khi HPA dùng **CPU utilization = CPU usage / CPU request**, VPA lại điều chỉnh **CPU request**, metric HPA có thể thay đổi **chỉ vì mẫu số đổi**, ngay cả khi CPU usage và lưu lượng không đổi trong phép so sánh. Vòng phản hồi này, cộng với độ trễ của metrics, Pod creation, scheduler và load distribution, có thể dẫn đến scale-out/scale-in khó dự đoán.

Để phối hợp an toàn, ưu tiên **tách tín hiệu và quyền điều khiển**: cho VPA chạy `Off` để khuyến nghị trong khi HPA CPU hoạt động; hoặc cho VPA chỉ quản lý **memory** khi HPA dựa vào CPU; hoặc dùng một **custom/external metric** phản ánh nhu cầu nghiệp vụ cho HPA và quản lý VPA có điều kiện. Những lựa chọn tránh xung đột mẫu số trực tiếp vẫn phải kiểm chứng scheduling, quota, Pod churn, CPU throttling, PDB và capacity của hệ thống phụ thuộc.

Khi khắc phục sự cố, hãy đọc cùng lúc **HPA metrics/conditions/replicas → CPU/memory usage và requests thực của từng Pod → VPA recommendation/updateMode → Pod Events/scheduler/node autoscaler → latency/queue/error rate**. Đừng chỉ thấy phần trăm CPU giảm rồi kết luận ứng dụng đã hết tải. Chỉ khi cách scale-out và scale-up cùng phục vụ **SLO nghiệp vụ, tính ổn định và chi phí trong giới hạn được phê duyệt**, việc kết hợp HPA với VPA mới mang lại giá trị vận hành thực sự.
