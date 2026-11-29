# Requests và limits cho CPU, memory cùng ý nghĩa đối với lịch chạy

> **Chương:** Tài nguyên tính toán  
> **Bối cảnh:** Kubernetes điều phối Pod lên node dựa trên **trạng thái mong muốn** và các ràng buộc tài nguyên. Khi thiết kế Deployment, StatefulSet, Job hay một Pod đơn lẻ, người vận hành cần nêu rõ workload **cần bao nhiêu CPU/memory để scheduler có thể đặt Pod** và **được phép tiêu thụ đến mức nào khi chạy**. Hai giá trị `requests` và `limits` liên quan nhưng không giống nhau. Cấu hình sai có thể khiến Pod mãi `Pending`, container bị `OOMKilled`, CPU bị throttling, hoặc cluster bị overcommit dẫn đến hiệu năng không ổn định.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `resources.requests` với `resources.limits` cho **CPU** và **memory**, biết lớp nào trong Kubernetes sử dụng mỗi giá trị.
2. Đọc và viết đúng đơn vị `m`, `Mi`, `Gi`, phân biệt decimal/binary unit, tránh lỗi cấu hình sai ba bậc độ lớn.
3. Giải thích cách scheduler so sánh **Pod effective requests** với **node allocatable** và vì sao limits không phải tiêu chí placement thông thường.
4. Tính tổng requests cho Pod nhiều container, hiểu khác biệt với init container và overhead, biết trường hợp native sidecar cần cách tính riêng.
5. Phân biệt **CPU throttling**, **memory OOM kill**, **node memory pressure/eviction** và **FailedScheduling**.
6. Nhận diện các lớp **QoS Guaranteed, Burstable, BestEffort** và mối liên hệ với requests/limits, eviction và OOM.
7. Hiểu tác động của **LimitRange**, **ResourceQuota**, defaulting, HPA/VPA và rolling update tới requests/limits.
8. Triển khai ví dụ Deployment có tài nguyên rõ ràng, kiểm tra Pod đã được đặt node nào, đọc tài nguyên thực và phân tích Events.
9. Ước lượng capacity, chọn requests dựa trên workload metrics thay vì sao chép ngưỡng tùy tiện, và xây quy trình thay đổi an toàn.

---

## 1. Mô hình tư duy: ba câu hỏi tài nguyên khác nhau

Khi viết cấu hình tài nguyên, hãy tách ba câu hỏi:

1. **Placement:** Node nào có đủ phần tài nguyên **được dự trù** để chứa Pod mới?
2. **Runtime:** Khi container chạy, CPU/memory thực dùng bao nhiêu và hệ điều hành/container runtime áp dụng giới hạn nào?
3. **Availability:** Nếu ứng dụng bị thiếu tài nguyên, hành vi nào xảy ra và điều gì khiến Pod được xem là `Ready`?

Ba câu hỏi tương ứng với những tầng khác nhau:

```mermaid
flowchart TD
    M["Deployment/Job: Pod template có requests và limits"] --> API["Kubernetes API server"]
    API --> SCH["Scheduler"]
    SCH -->|"Placement dùng Pod effective requests + constraints"| NODE["Node đủ allocatable"]
    NODE --> K["Kubelet và container runtime"]
    K --> CG["Linux cgroups / cơ chế giới hạn tài nguyên"]
    CG --> APP["Tiến trình ứng dụng"]
    APP --> MET["Metrics, health probes, logs"]
    MET -. "Dữ liệu phục vụ điều chỉnh cấu hình" .-> M
```

Sơ đồ giản lược luồng logic. Các bước thực tế có admission/defaulting, scheduler plugins, quota và reconciliation bất đồng bộ.

### 1.1. `requests`: lượng tài nguyên được khai báo cho scheduling

Ví dụ:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
```

Ý nghĩa:

- Container khai báo **CPU request 0,25 core** và **memory request 128 MiB**.
- Scheduler xét Pod effective requests cùng số tài nguyên đã được cấp phát theo requests của các Pod khác khi chọn node.
- CPU request còn ảnh hưởng cách chia CPU tương đối khi có cạnh tranh.
- Memory request góp phần quyết định mức ưu tiên/đánh giá khi node bị áp lực bộ nhớ; **không phải** lệnh đặt sẵn một vùng RAM cố định dành riêng mà ứng dụng bắt buộc dùng hết.

Requests là **cơ sở phân bổ và kế hoạch capacity**, không phải phép đo mức sử dụng CPU/memory đang xảy ra.

### 1.2. `limits`: ngưỡng áp dụng khi container chạy

Ví dụ:

```yaml
resources:
  limits:
    cpu: "750m"
    memory: "384Mi"
```

Ý nghĩa:

- Khi dùng đến CPU limit, runtime/cgroup có thể **throttle** việc sử dụng CPU của container.
- Khi container vượt memory limit và hệ thống không thể giữ mức dùng trong giới hạn, tiến trình có thể bị **OOM kill**, khiến container bị kết thúc/restart theo chính sách.
- Limits được thực thi **ở runtime**, không phải lời hứa scheduler sẽ giữ lại toàn bộ 750m CPU và 384Mi memory cho Pod.
- Nếu không đặt CPU limit, container vẫn bị ràng buộc bởi CPU thực có trên node, requests/shares, policy và các giới hạn khác của nền tảng.

**Khác biệt cốt lõi:** Scheduler nhìn **requests** để quyết định có thể đặt Pod hay không; CPU/memory **limits** chi phối việc thực thi lúc runtime. Nó không lấy tổng limits làm phép kiểm tra placement thông thường.

### 1.3. `requests` không phải usage và `limits` không phải capacity node

Giả sử hai container:

| Container | CPU request | CPU limit | CPU usage hiện tại |
| --- | ---: | ---: | ---: |
| API A | `200m` | `700m` | `80m` |
| Worker B | `300m` | `1000m` | `500m` |

- Scheduler đã dự trù tổng **`500m` CPU requests** cho chúng theo phạm vi phù hợp.
- Tổng CPU limits là `1700m`, nhưng **không có nghĩa đang dùng 1,7 core**.
- Usage ví dụ đang là `580m`, có thể thay đổi liên tục.
- CPU quota/runtime có thể throttle nếu từng container muốn dùng CPU vượt hạn mức theo khoảng thời gian được thực thi.

Một workload có usage thấp không làm request của nó **tự giảm**. Muốn hạ request, cần thay desired state qua manifest, VPA/controller hoặc quy trình quản lý tương ứng.

---

## 2. Cú pháp Kubernetes và đơn vị CPU, memory

Kubernetes biểu diễn các đại lượng dưới dạng **resource quantity**. Cần biết đơn vị trước khi tuning.

### 2.1. CPU: core và millicore

| Giá trị YAML | Tương đương | Diễn giải |
| --- | --- | --- |
| `cpu: "1"` | 1 CPU core | Một đơn vị CPU theo mô hình tài nguyên Kubernetes |
| `cpu: "500m"` | 0,5 CPU | 500 millicore |
| `cpu: "250m"` | 0,25 CPU | 250 millicore |
| `cpu: "100m"` | 0,1 CPU | 100 millicore |
| `cpu: "2000m"` | 2 CPU | Hai core tương đương |

`m` trong CPU là **milli**, 1 core = 1000m.

Không nhầm `100m` CPU với 100 MB memory. CPU request không phải phép đo số thread của chương trình; một Java process có hàng chục thread vẫn có thể dùng trung bình dưới một core.

**Quan trọng:** Kubernetes không hỗ trợ độ chính xác CPU quantity nhỏ hơn `1m` ở các giá trị container resource thông thường. Chọn các mức phù hợp như `5m`, `50m`, `100m`, `500m`, `1`.

### 2.2. Memory: byte, Ki, Mi, Gi và M, G

| Giá trị YAML | Lượng xấp xỉ | Ý nghĩa |
| --- | ---: | --- |
| `memory: "64Mi"` | 67.108.864 byte | 64 mebibyte, cơ số 2 |
| `memory: "256Mi"` | 268.435.456 byte | 256 MiB |
| `memory: "1Gi"` | 1.073.741.824 byte | 1 gibibyte |
| `memory: "1G"` | 1.000.000.000 byte | 1 gigabyte, cơ số 10 |
| `memory: "500M"` | 500.000.000 byte | 500 megabyte, cơ số 10 |

`Mi` dùng cơ số **1024²**, `Gi` dùng **1024³**; `M` và `G` dùng cơ số 1000. Khi tính capacity, **không trộn lẫn** hai hệ đơn vị.

Đặc biệt: ký tự `m` viết thường trong quantity là **milli**, không phải megabyte. Cấu hình kiểu `memory: "400m"` không biểu thị 400 MB và có thể được parser diễn giải thành lượng cực nhỏ. Với memory, nên dùng `Mi` hoặc `Gi` để dễ đọc.

### 2.3. Vì sao nên đặt quantity trong dấu nháy?

Kubernetes YAML cho phép nhiều cách ghi, nhưng các resource quantities thường được khai báo dưới dạng chuỗi:

```yaml
resources:
  requests:
    cpu: "150m"
    memory: "96Mi"
  limits:
    cpu: "600m"
    memory: "256Mi"
```

Dấu nháy giúp trình đọc YAML, tooling và code review hiểu đây là resource quantity. Các giá trị đơn giản như `cpu: 1` cũng có thể hợp lệ, nhưng nên nhất quán quy ước trong dự án.

### 2.4. Những lỗi đơn vị dễ gây sự cố

**Lỗi 1:** `cpu: "500"` khi định dùng 500 millicore. `500` là **500 core**, không phải `500m`. Pod nhiều khả năng không schedule được trên cluster nhỏ.

**Lỗi 2:** `memory: "512M"` khi dự định cấp 512 MiB. Hai giá trị gần nhau nhưng không bằng nhau; cần capacity planning và heap setting đúng đơn vị.

**Lỗi 3:** Giả định `limits.memory: "512Mi"` nghĩa là JVM có thể đặt `-Xmx512m` an toàn. JVM còn cần metaspace, thread stacks, direct buffers, native memory, code cache và overhead; heap phải có headroom phù hợp.

**Lỗi 4:** Dùng CPU limit thấp hơn nhu cầu thực tế, rồi chữa độ trễ bằng tăng liveness failure threshold. Nếu bị throttling, nguyên nhân chính là CPU quota/sizing, không chỉ là probe.

---

## 3. Khai báo requests/limits trong Pod template

Tài nguyên container nằm tại:

```yaml
spec:
  containers:
    - name: app
      resources:
        requests:
          cpu: "200m"
          memory: "128Mi"
        limits:
          cpu: "800m"
          memory: "384Mi"
```

Đây là **mảnh Pod spec**, không phải manifest độc lập.

Trong Deployment, đường dẫn đầy đủ là:

```text
Deployment.spec.template.spec.containers[].resources.requests
Deployment.spec.template.spec.containers[].resources.limits
```

Trong Job:

```text
Job.spec.template.spec.containers[].resources
```

Trong StatefulSet:

```text
StatefulSet.spec.template.spec.containers[].resources
```

Các loại workload dùng cùng nguyên tắc cơ bản: controller tạo Pod theo template; scheduler đặt **Pod**, runtime quản lý **từng container**.

### 3.1. Khi có nhiều container

```yaml
containers:
  - name: api
    image: example.invalid/api:1.0
    resources:
      requests:
        cpu: "300m"
        memory: "256Mi"
      limits:
        cpu: "1"
        memory: "512Mi"
  - name: proxy
    image: example.invalid/proxy:1.0
    resources:
      requests:
        cpu: "100m"
        memory: "64Mi"
      limits:
        cpu: "400m"
        memory: "128Mi"
```

Các image `example.invalid` là **giả** và chỉ dùng để minh họa field. Khi vận hành thật, mỗi container có nguồn image đã phê duyệt.

Với hai app container thường cùng hoạt động, tổng requests đơn giản là:

```text
CPU request = 300m + 100m = 400m
Memory     = 256Mi + 64Mi = 320Mi
```

Scheduler không thể đặt `api` lên Node A và `proxy` lên Node B nếu hai container thuộc cùng một Pod. Cả hai chạy ở node mà scheduler chọn cho Pod.

### 3.2. Tránh suy luận về tổng limits

Tổng giới hạn `cpu: 1.4`, `memory: 640Mi` ở ví dụ trên **không tự trở thành một giới hạn Pod cấp API** trong mọi cluster. Từng container có cgroup giới hạn; scheduler xét Pod effective requests và các cơ chế policy/overhead liên quan.

Ở một số phiên bản Kubernetes mới có cơ chế **Pod-level resources** với điều kiện hỗ trợ tương ứng; không nên giả định cluster của bạn luôn bật tính năng này. Bài này tập trung vào cấu hình phổ biến tại `containers[].resources`.

---

## 4. Scheduler đặt Pod bằng cách nào?

### 4.1. Node `capacity` khác `allocatable`

Mỗi node có các trường tài nguyên:

```text
status.capacity
status.allocatable
```

- **Capacity:** năng lực tài nguyên node báo cáo ở mức tổng.
- **Allocatable:** phần tài nguyên có thể phân bổ cho Pod sau khi tính dự trữ và ràng buộc node theo cơ chế Kubernetes.

Ví dụ minh họa:

```text
Node worker-a
  Capacity:    4 CPU, 8Gi RAM
  Allocatable: 3800m CPU, 7Gi RAM
```

Scheduler thường xét **allocatable**, không dùng trọn vẹn 4 CPU và 8Gi làm ngân sách dành cho application Pods.

### 4.2. Scheduling xét đã cấp phát requests, không chỉ usage hiện tại

Giả sử node `worker-a` có:

```text
Allocatable CPU:    3800m
Allocatable memory: 7168Mi

Tổng requests Pod đã schedule:
  CPU:    3000m
  Memory: 6000Mi
```

Ngân sách chưa được phân bổ theo requests:

```text
CPU    = 3800m - 3000m = 800m
Memory = 7168Mi - 6000Mi = 1168Mi
```

Pod mới:

```yaml
requests:
  cpu: "700m"
  memory: "1024Mi"
```

có thể thỏa **hai chiều tài nguyên này** trên node trong ví dụ, nếu không vướng các ràng buộc khác.

Pod khác:

```yaml
requests:
  cpu: "900m"
  memory: "512Mi"
```

không thỏa CPU request trên node đó vì còn 800m; dù memory vẫn còn 1168Mi và **usage CPU thực tế hiện tại thấp**, scheduler không đơn giản bỏ qua request đã khai báo.

### 4.3. Một node đủ CPU nhưng thiếu memory vẫn không đặt được

Scheduler cần đáp ứng **tất cả** điều kiện liên quan. Nếu node còn 1200m CPU nhưng chỉ 256Mi memory requests chưa cấp, Pod yêu cầu `cpu: 100m`, `memory: 512Mi` vẫn có thể bị loại bởi bộ lọc resources.

Ngoài CPU/memory còn có:

- Số Pod tối đa được node hỗ trợ.
- `nodeSelector`, node affinity/anti-affinity, topology spread.
- Taints và tolerations.
- PVC/PV binding, volume topology và attach limits.
- Các loại tài nguyên mở rộng như GPU nếu workload yêu cầu.
- Chính sách admission, quota và PriorityClass/preemption trong các trường hợp phù hợp.

**Đủ resources là điều kiện cần, không phải điều kiện đủ để scheduler chọn một node.**

### 4.4. Công thức trực quan

Với node `n`, một Pod chỉ xét CPU/memory đủ điều kiện cơ bản khi:

\[
\begin{aligned}
R_{\text{CPU,đã cấp}}(n) + R_{\text{CPU,Pod mới}} &\le A_{\text{CPU}}(n)\\
R_{\text{Mem,đã cấp}}(n) + R_{\text{Mem,Pod mới}} &\le A_{\text{Mem}}(n)
\end{aligned}
\]

Trong đó:

- \(R\) là requests mà scheduler tính cho Pods.
- \(A\) là node allocatable.
- Điều kiện thực tế còn phải thỏa **các bộ lọc scheduling khác**.

Không được thay \(R\) bằng CPU usage tức thời hoặc bằng CPU limits khi làm phép tính scheduling theo mô hình phổ biến.

### 4.5. Scheduler không đợi memory bị dùng thật mới phản ứng

Giả sử node có 1Gi RAM allocatable chưa được cấp phát theo requests, nhưng các Pod hiện tại mới thực dùng 1Gi dù chúng đã khai báo requests khác. Scheduler không dựa duy nhất trên “free memory” do `free` hoặc `kubectl top` hiển thị để đánh giá placement.

Requests giúp lập kế hoạch tài nguyên trong một hệ thống có usage biến thiên. Nhưng nếu requests nhỏ hơn nhu cầu thực quá nhiều, node có thể **quá tải lúc runtime** mặc dù scheduler đã đặt Pod hợp lệ.

---

## 5. Pod effective requests: app, init container và overhead

Một lỗi khi sizing là cộng các container không đúng cách.

### 5.1. Trường hợp chỉ có app containers

Với các container ứng dụng chạy đồng thời:

| Container | CPU request | Memory request |
| --- | ---: | ---: |
| `api` | `300m` | `256Mi` |
| `proxy` | `100m` | `64Mi` |
| **Tổng app** | **`400m`** | **`320Mi`** |

Trong trường hợp đơn giản không có init, native sidecar hay overhead đặc biệt, Pod request cơ sở là tổng requests của các app containers.

### 5.2. Init container thông thường chạy tuần tự

Giả sử cùng Pod có init `prepare-data`:

```yaml
initContainers:
  - name: prepare-data
    image: busybox:1.36
    command: ["sh", "-c", "echo preparing; sleep 2"]
    resources:
      requests:
        cpu: "800m"
        memory: "512Mi"
```

Init này thường chạy và kết thúc **trước** app containers. Với mô hình đơn giản **chỉ có init container thông thường**:

```text
App requests tổng: CPU 400m, Memory 320Mi
Init requests:     CPU 800m, Memory 512Mi

Effective request cơ bản:
  CPU    = max(400m, 800m)   = 800m
  Memory = max(320Mi, 512Mi) = 512Mi
```

Vì cần node đủ cho **giai đoạn init**, một Pod có app chỉ cần 320Mi vẫn có thể `Pending` nếu init yêu cầu 512Mi nhưng node không đáp ứng.

Nếu có nhiều init container thông thường chạy tuần tự, phép tính cơ sở lấy **giá trị lớn nhất theo từng resource** trong các init, so với tổng app containers. Không cộng máy móc mọi init như thể chúng cùng chạy.

### 5.3. Native sidecar/restartable init container cần xét riêng

Kubernetes có cơ chế native sidecar qua một **restartable init container** (`initContainers[]` với `restartPolicy: Always`) trên các phiên bản hỗ trợ. Container này có thể **tiếp tục chạy khi app containers chạy**, nên không thể áp dụng phép tính “max một init tuần tự” cho mọi trường hợp.

Pod effective requests khi có restartable init container phải xét **tài nguyên tích lũy của các sidecar còn sống trong từng giai đoạn** và các app containers, theo thuật toán Kubernetes phù hợp với version.

**Không dùng quy tắc `max(sum(app), max(init))` như một công thức tuyệt đối cho mọi kiểu Pod.** Với cấu hình phức tạp, đọc resource request thực tế/Pod status và tài liệu tương ứng phiên bản cluster.

### 5.4. Pod overhead và RuntimeClass

Một Pod có thể có overhead được tính theo RuntimeClass và cơ chế `PodOverhead` nếu nền tảng hỗ trợ/cấu hình. Overhead đóng góp vào resource planning; nó không xuất hiện như một app container thông thường.

Với cluster có sandbox runtime hoặc môi trường cô lập đặc thù, phải tính đến overhead khi sizing. Không cho rằng tổng requests trong danh sách app containers luôn bằng đúng toàn bộ tài nguyên scheduler xét.

---

## 6. CPU request: ưu tiên tương đối khi có cạnh tranh

CPU là tài nguyên **compressible** theo nghĩa ứng dụng thường có thể bị giảm lượng CPU được cấp trong một khoảng thời gian thay vì lập tức bị kill.

### 6.1. Requests ảnh hưởng phân phối CPU

Khi nhiều container cạnh tranh CPU trên node, CPU requests ảnh hưởng cách hệ thống phân phối CPU tương đối qua cơ chế scheduling/shares/weight.

Ví dụ cùng một vùng tài nguyên đang tranh chấp:

```text
Container A CPU request = 200m
Container B CPU request = 600m
```

Trong điều kiện đơn giản, B có trọng số CPU cao hơn A. Nhưng **không có hợp đồng** rằng A luôn nhận chính xác 25% và B luôn nhận 75% CPU trên mọi node, vì còn:

- CPU limit của từng container.
- CPU đang rảnh và workload khác.
- Cgroup implementation và scheduler kernel.
- CPU manager policy, cpuset và hệ điều hành.
- Số lượng core, topology và workload scheduling.

CPU request không “đóng dấu” một core vật lý riêng cho Pod trong cấu hình thông thường.

### 6.2. Requests có bảo đảm hiệu năng không?

Nếu scheduler đặt Pod trên node đủ allocatable theo requests, node đã được planning để đáp ứng yêu cầu resource **theo mô hình capacity**. Nhưng latency thực còn phụ thuộc application concurrency, CPU contention, throttling, I/O, GC và network.

Nếu CPU usage thực luôn 800m trong khi request chỉ 100m, Pod có thể nhận CPU khi node rảnh; khi node đông, độ trễ có thể tăng rõ vì request thấp không phản ánh nhu cầu.

Hãy dùng **đo lường thực tế** để đặt request thay vì coi request là giá trị trang trí chỉ để scheduler cho qua.

---

## 7. CPU limit: throttling khác memory OOM

### 7.1. Điều gì xảy ra khi CPU vượt limit?

Giả sử:

```yaml
requests:
  cpu: "200m"
limits:
  cpu: "500m"
```

Khi app có thêm traffic và muốn dùng trung bình 1 core trong thời gian dài, CPU limit 500m có thể khiến hệ thống giới hạn thời gian chạy CPU của container trong chu kỳ quota. Container **không bị kill chỉ vì muốn sử dụng CPU cao hơn limit** theo cơ chế thông thường; nó bị **throttled**.

Biểu hiện:

- Latency P95/P99 tăng, đặc biệt khi tải cao.
- Throughput thấp hơn kỳ vọng.
- Queue nội bộ hoặc thread pool backlog tăng.
- JVM GC/compilation chậm, warm-up kéo dài.
- Startup/readiness/liveness có thể timeout dù code không lỗi.
- Metrics CPU throttling tăng nếu stack quan sát cung cấp dữ liệu.

### 7.2. CPU limit không phải một tốc độ bảo đảm tuyệt đối

Giới hạn như `500m` thường tương ứng khoảng 0,5 CPU trung bình trong cơ chế quota, nhưng **không đảm bảo process luôn có chính xác 0,5 core vật lý**. Số CPU thực dùng trong một khoảng ngắn và cách Linux scheduler phân phối còn phụ thuộc cgroup period, node load và runtime.

Một ứng dụng đa luồng có thể dùng nhiều core trong phần ngắn của quota rồi bị throttle, khiến tail latency xấu hơn dự đoán từ CPU usage trung bình. Nếu app latency-sensitive, cần đo throttling ở cấp cgroup thay vì chỉ nhìn mức CPU trung bình theo phút.

### 7.3. Khi nào có thể không đặt CPU limit?

Một số tổ chức chọn **đặt CPU request hợp lý nhưng không đặt CPU limit** cho workload nhạy latency, để ứng dụng có thể tận dụng CPU rảnh thay vì bị quota throttling.

Ví dụ:

```yaml
resources:
  requests:
    cpu: "300m"
    memory: "256Mi"
  limits:
    memory: "512Mi"
```

Không có `limits.cpu` trong ví dụ. **Không có nghĩa được độc quyền CPU vô hạn**: node vẫn hữu hạn, requests/shares và các policy khác còn áp dụng. Cách tiếp cận này cũng có thể bị cấm bởi LimitRange/ResourceQuota hoặc yêu cầu quản trị tài nguyên của tổ chức.

**Không xóa CPU limit chỉ vì thấy throttling** khi chưa xem quota, fairness, multitenancy, capacity, workloads lân cận và policy cluster.

### 7.4. Tương tác CPU request/limit với startup probe

Một Java service cần CPU nhiều khi startup nhưng ổn định ở mức thấp sau đó. Nếu CPU limit quá chặt:

- Lúc warm-up, container bị throttle.
- Khởi động lâu hơn.
- Startup probe có thể vượt ngân sách, kubelet restart.
- Các lần restart lại tiêu thụ CPU, dẫn đến một vòng thất bại kéo dài.

Giải pháp cần đo CPU throttling và thời gian startup. Có thể tăng CPU limit phù hợp, tối ưu startup hoặc điều chỉnh ngưỡng startup probe có dữ liệu; **không chỉ tăng failureThreshold để che vấn đề sizing**.

---

## 8. Memory request và limit: khác biệt quan trọng hơn CPU

### 8.1. Memory request không đặt sẵn một vùng RAM riêng cố định

Với:

```yaml
requests:
  memory: "128Mi"
```

Scheduler dùng 128Mi trong tính toán placement; node và kubelet có các cơ chế quản lý/eviction liên quan khi memory pressure.

Nhưng một container **không bị buộc chỉ dùng 128Mi**. Nếu không có memory limit thấp hơn, ứng dụng có thể dùng nhiều hơn request khi tài nguyên vật lý còn cho phép.

**Cảnh báo:** Vượt request không tự động khiến container bị OOM kill. Memory pressure và memory limit có cơ chế riêng.

### 8.2. Memory limit có thể dẫn tới OOMKilled

Với:

```yaml
limits:
  memory: "256Mi"
```

Nếu process yêu cầu memory vượt phạm vi được runtime/kernel cho phép, nó có thể bị chặn cấp phát hoặc bị OOM kill. Kubelet ghi nhận trạng thái container, thường có:

```text
Last State: Terminated
Reason:     OOMKilled
Exit Code:  137
```

Đây là **đầu ra thường gặp**, không phải cam kết mọi OOM đều có exit code 137 hoặc mọi exit 137 chắc chắn là OOM. Một tiến trình cũng có thể nhận SIGKILL vì nguyên nhân khác. Cần xem `reason`, Events, kernel/node metrics và logs.

Memory limit không hoạt động giống CPU throttle: kernel không thể đơn giản “cho process dùng RAM chậm lại” để ngăn mọi allocation. Với memory exhaustion, kết quả có thể là **kill/restart**, ảnh hưởng availability và dữ liệu trong memory.

### 8.3. Vì sao ứng dụng Java dễ vượt memory limit dù heap nhỏ?

Bộ nhớ container không chỉ là Java heap:

```text
Container memory usage
  ├── Java heap
  ├── Metaspace / compressed class space
  ├── Thread stacks
  ├── Direct buffers / off-heap
  ├── JIT code cache
  ├── Native libraries và runtime allocations
  ├── Một phần page cache / memory accounting
  └── Các thành phần khác tùy môi trường
```

Nếu limit là `512Mi` và đặt `-Xmx512m`, JVM còn cần memory native khác; nguy cơ OOMKilled là rõ. Thiết kế heap có headroom cho non-heap, chú ý phiên bản JVM và container awareness.

Với Node.js, Go, Python, Rust hoặc các runtime khác, vẫn phải tính memory peak, buffers, mmap/page cache và overhead phù hợp.

### 8.4. Memory request thấp khiến scheduler overcommit ra sao?

Giả sử node còn 4Gi allocatable và có 12 Pod, mỗi Pod request `256Mi`:

```text
12 × 256Mi = 3072Mi
```

Scheduler thấy tổng requests trong phạm vi hợp lý. Nhưng nếu mỗi Pod thực dùng gần `512Mi`:

```text
12 × 512Mi = 6144Mi
```

Tổng usage có thể vượt memory vật lý có sẵn; kubelet/kernel phải ứng phó với memory pressure, eviction hoặc OOM. Scheduler **không** quay lại “hủy placement” trước đó vì usage tăng.

Đây là ví dụ **overcommit do requests thấp hơn nhu cầu thực**, không phải lỗi của scheduler.

### 8.5. Memory limits không bảo đảm một ứng dụng không bao giờ OOM

Ngay cả khi limit đặt cao, ứng dụng có thể:

- Leak memory.
- Có peak đột biến chưa được đo trong load test.
- Nhiều process trong cùng container vượt limit.
- Bị ảnh hưởng bởi memory pressure toàn node hoặc cấu hình cgroup.
- Chạy cùng Pod/container phụ trợ tiêu thụ memory khác.
- Gặp OOM khi thay đổi batch size, traffic hoặc cache.

Cần đo memory working set, peak, allocation rate, GC và node pressure cùng trạng thái container. **Tăng limit mù quáng** có thể đẩy rủi ro từ một Pod sang cả node.

---

## 9. `OOMKilled`, `Evicted` và `FailedScheduling` khác nhau

Ba triệu chứng này thường bị trộn thành “thiếu RAM”, nhưng yêu cầu hành động khác nhau.

| Triệu chứng | Thời điểm | Tầng quyết định | Cần xem trước |
| --- | --- | --- | --- |
| `FailedScheduling: Insufficient memory` | Trước khi Pod được gán node | Scheduler | Requests, node allocatable, quota/affinity, Pod effective requests |
| Container `OOMKilled` | Trong lúc container chạy | Kernel/runtime cgroup, kubelet báo trạng thái | Memory limit, usage peak, application allocations |
| Pod `Evicted` do memory pressure | Trong lúc node bị áp lực tài nguyên | Kubelet eviction manager theo điều kiện node | Node memory pressure, usage vượt requests, Pod priority/QoS |
| `CrashLoopBackOff` sau OOM | Sau các lần container restart | Kubelet restart/backoff | `lastState.reason=OOMKilled`, logs và workload sizing |

### 9.1. `OOMKilled` không luôn làm Pod bị xóa

Với Deployment `restartPolicy: Always`, nếu container bị OOMKilled, kubelet thường có thể restart **container trong cùng Pod**. Lúc đó:

- Pod name/UID có thể giữ nguyên.
- `restartCount` tăng.
- `lastState.terminated.reason` có thể là `OOMKilled`.
- Readiness có thể mất trong lúc container restart.
- Lỗi lặp lại có thể hiển thị `CrashLoopBackOff`.

Nếu Pod bị evict hoặc node lỗi, Deployment/ReplicaSet có thể cần tạo **Pod mới** thay thế; tên/IP thường khác.

### 9.2. Eviction có khác OOM limit không?

**Memory limit OOM:** container vượt giới hạn cấp container và hệ thống thực thi ràng buộc memory.

**Node-pressure eviction:** node thiếu tài nguyên ở phạm vi node; kubelet có thể chọn Pod để evict theo điều kiện và chính sách, xét priority, usage so với requests và các yếu tố liên quan. QoS có mối liên hệ với eviction, nhưng **không phải thứ tự tuyệt đối chỉ dựa trên tên QoS**.

Không kết luận “Guaranteed không bao giờ bị evict” hoặc “BestEffort luôn bị evict trước trong mọi hoàn cảnh”: scheduler, PriorityClass, resource usage so với request, local-storage/disk pressure và các trường hợp đặc biệt đều ảnh hưởng.

### 9.3. Đọc bằng chứng

```bash
kubectl -n compute-lab get pods -o wide
kubectl -n compute-lab describe pod TEN_POD
kubectl -n compute-lab get pod TEN_POD -o yaml
kubectl describe node TEN_NODE
kubectl get events -A --sort-by=.lastTimestamp
```

Lệnh đọc Events ở tất cả namespace có thể cần quyền cluster-wide; nếu không có, chỉ đọc namespace được cấp phép:

```bash
kubectl -n compute-lab get events --sort-by=.lastTimestamp
```

---

## 10. Các lớp QoS: Guaranteed, Burstable và BestEffort

Kubernetes phân loại Pod theo **Quality of Service (QoS)** dựa trên cấu hình requests/limits của container.

### 10.1. Guaranteed

Đối với cấu hình container-level thông thường, Pod thuộc `Guaranteed` khi **mọi container liên quan** có CPU và memory requests, limits và các giá trị tương ứng **bằng nhau**, thỏa các điều kiện QoS.

Ví dụ một app container:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Cách này giúp yêu cầu và giới hạn nhất quán, giảm overcommit theo nghĩa requests/limits. Nhưng CPU limit bằng request có thể gây throttling, và **Guaranteed vẫn có thể bị tác động bởi sự cố node, lỗi app hoặc OOM**.

### 10.2. Burstable

Pod có một số requests/limits nhưng không đủ điều kiện Guaranteed thường là `Burstable`.

Ví dụ:

```yaml
resources:
  requests:
    cpu: "200m"
    memory: "128Mi"
  limits:
    cpu: "1"
    memory: "512Mi"
```

Đây là lựa chọn phổ biến: container được dự trù mức tải cơ sở và có chỗ tăng usage theo giới hạn. Tuy nhiên requests quá thấp dễ tăng nguy cơ runtime contention.

### 10.3. BestEffort

Pod không khai báo CPU/memory requests hoặc limits cho các container theo điều kiện phân loại có thể thuộc `BestEffort`.

Ví dụ:

```yaml
containers:
  - name: worker
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

Chỉ đúng **khi không có admission/LimitRange làm mặc định thêm requests/limits** và không có cấu hình khác thay đổi phân loại. BestEffort dễ bị ảnh hưởng khi node bị resource pressure; nó không phải lựa chọn mặc định an toàn cho workload quan trọng.

### 10.4. Không phải QoS do gõ nhãn thủ công

Bạn **không đặt** `status.qosClass` trực tiếp vào manifest để ép QoS. Kubelet/Kubernetes xác định QoS từ các yêu cầu tài nguyên và quy tắc tương ứng.

Kiểm tra:

```bash
kubectl -n compute-lab get pod TEN_POD \
  -o jsonpath='{.status.qosClass}{"\n"}'
```

Nếu có sidecar, init container, defaulting hoặc tính năng pod-level resource đặc thù, phải xem Pod spec đã được API lưu thật và khả năng cluster, không chỉ một container được viết trong file nguồn.

### 10.5. QoS có liên quan nhưng không thay thế PriorityClass

`PriorityClass` là một cơ chế riêng ảnh hưởng scheduling/preemption và có vai trò trong eviction. Không suy ra “Guaranteed luôn thắng mọi Burstable” nếu bỏ qua priority và thực tế resource usage so với requests.

Để vận hành an toàn:

- Đặt requests phản ánh tải thực tế.
- Đặt memory limit tránh phá vỡ node, nhưng có headroom.
- Đánh giá CPU limit theo latency/multitenancy.
- Dùng PriorityClass có chủ đích theo policy tổ chức.
- Quan sát node pressure và không dựa vào một nhãn QoS duy nhất.

---

## 11. Thiếu requests/limits: defaulting và policy của namespace

### 11.1. Nếu chỉ khai báo limit mà bỏ request?

Ví dụ:

```yaml
resources:
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Trong hành vi defaulting tiêu chuẩn của Kubernetes, khi có limit cho resource mà không có request tương ứng, request có thể được **mặc định bằng limit** nếu admission/policy khác chưa đặt giá trị yêu cầu. `LimitRange` có thể thêm requests/limits mặc định của namespace hoặc ràng buộc khác.

Hệ quả: bạn có thể tưởng “container không yêu cầu CPU” nhưng Pod live thực ra có `requests.cpu=500m`. Điều này ảnh hưởng scheduling và khả năng Pod Pending.

**Luôn kiểm tra object đã được API lưu**, không suy đoán chỉ từ YAML đang xem.

### 11.2. Nếu chỉ khai báo request mà bỏ limit?

Ví dụ:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
```

Nếu không có policy mặc định thêm limit:

- Scheduler xét requests.
- Container không có limit CPU/memory tương ứng ở cấp container.
- Khả năng sử dụng tài nguyên bị giới hạn bởi node, cgroup/policy chung và điều kiện runtime.
- ResourceQuota/LimitRange hoặc admission có thể **yêu cầu** phải đặt limits, dẫn tới từ chối manifest.

Đây không phải quy tắc “request luôn tự thành limit” trên mọi cluster.

### 11.3. `LimitRange`: policy tài nguyên trong namespace

Một ví dụ:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: compute-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "500m"
        memory: "256Mi"
      min:
        cpu: "25m"
        memory: "32Mi"
      max:
        cpu: "2"
        memory: "2Gi"
```

**Không tự apply ví dụ này nếu namespace lab là nơi dùng chung**, vì LimitRange ảnh hưởng việc tạo các Pod/container mới của nhiều workload trong namespace. Khi cấu hình thật, cần review với người quản trị platform.

LimitRange có thể:

- Đặt `default` và `defaultRequest`.
- Ràng buộc `min`, `max` hoặc tỉ lệ request/limit theo chính sách.
- Khiến Pod bị admission từ chối nếu không đáp ứng.
- Gây khác biệt giữa manifest ban đầu và Pod live sau admission.

Điều quan trọng: LimitRange **không tự sửa requests/limits của tất cả Pod đang chạy** chỉ vì policy vừa thay đổi.

### 11.4. `ResourceQuota`: giới hạn tổng ở namespace

Ví dụ:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: compute-budget
  namespace: compute-lab
spec:
  hard:
    requests.cpu: "4"
    requests.memory: "8Gi"
    limits.cpu: "8"
    limits.memory: "16Gi"
    pods: "20"
```

Đây là **một policy minh họa**, không phải thiết lập phải áp dụng cho lab. Quota kiểm soát tổng tài nguyên khai báo/đối tượng trong namespace theo cơ chế admission.

Khi quota hết:

- API có thể từ chối tạo Pod mới hoặc thay đổi làm vượt quota.
- Deployment/Job vẫn khai báo số replica mong muốn nhưng controller không thể tạo đủ Pod.
- Có thể thấy Events `FailedCreate`/thông báo quota.
- Đây là **lỗi admission/quota**, không phải `FailedScheduling` trên một Pod đã được tạo và đang chờ node.

### 11.5. Bảng phân biệt

| Cơ chế | Hoạt động ở lớp nào? | Tác động |
| --- | --- | --- |
| Requests | Pod spec, scheduler | Placement/capacity planning |
| Limits | Pod spec, runtime | CPU throttling, memory limit/OOM |
| LimitRange | Namespace admission policy | Default/giới hạn requests và limits cho object mới |
| ResourceQuota | Namespace admission policy | Giới hạn tổng requests/limits và các loại resource |
| Node allocatable | Node status/scheduler | Ngân sách node được xét khi đặt Pod |
| QoS | Thuộc tính Pod suy từ resources | Liên hệ với eviction và quản lý tài nguyên |
| PriorityClass | Scheduling và disruption policy | Ưu tiên khi tranh nguồn lực, không tự tăng capacity |

---

## 12. HPA, VPA và autoscaling phụ thuộc requests thế nào?

### 12.1. HPA dùng CPU utilization theo requests

Với HPA sử dụng metric CPU utilization, utilization thường được tính trên **mức CPU sử dụng so với CPU request** của Pod/container phù hợp.

Ví dụ minh họa:

```text
CPU request mỗi Pod = 200m
CPU usage thực       = 300m
CPU utilization      = 300m / 200m × 100% = 150%
```

Nếu HPA đặt target CPU utilization 60%, giá trị 150% có thể khiến HPA đề xuất tăng replicas theo công thức controller (còn tolerance, stabilization, min/max replicas, metrics availability và các chính sách khác).

**Đừng hiểu 150% utilization là CPU đã vượt limit.** Đây là tỉ lệ so với **request**, không phải limit.

### 12.2. HPA có thể gặp khó nếu thiếu CPU request

Nếu HPA cấu hình CPU utilization cho Pod nhưng một số container không có CPU request theo điều kiện tính metric, controller có thể không xác định được utilization cần thiết cho việc scale.

Ví dụ:

```text
Usage CPU = 200m
Request CPU = không có
```

Không thể suy ra tỷ lệ phần trăm usage/request có ý nghĩa. HPA có thể báo điều kiện liên quan thiếu requests/metrics. Khi đó cần đặt requests hoặc thay cách đo metrics phù hợp.

Đừng thay mọi request thành `1m` chỉ để HPA có mẫu số — HPA sẽ thấy utilization rất lớn và scheduler không được planning đúng mức tải.

### 12.3. HPA tăng replicas, scheduler vẫn phải đặt Pod

HPA điều chỉnh `.spec.replicas` của Deployment/StatefulSet phù hợp. Mỗi Pod mới lại phải được scheduler xét requests và các ràng buộc node.

```mermaid
flowchart LR
    MET["CPU metrics"] --> HPA["HPA: đề xuất replicas"]
    HPA --> DEP["Deployment desired replicas tăng"]
    DEP --> POD["ReplicaSet tạo Pod mới"]
    POD --> SCH["Scheduler xét requests/allocatable"]
    SCH -->|"Đủ node"| READY["Pod Running / Ready nếu app khỏe"]
    SCH -->|"Không đủ node"| PENDING["Pod Pending / FailedScheduling"]
```

Tăng desired replica không đảm bảo số **Ready replicas** tăng ngay; có thể cần cluster autoscaler/Karpenter hoặc thêm node nếu hạ tầng hỗ trợ.

### 12.4. VPA và quyền sở hữu trường

Vertical Pod Autoscaler (VPA), nếu được cài và cấu hình, có thể đề xuất hoặc điều chỉnh requests/limits theo resource policy và phiên bản VPA.

Cần phân biệt:

- **HPA:** thường thay số Pod replicas theo metrics.
- **VPA:** thường ảnh hưởng sizing resource requests/limits của Pod.
- **Cluster autoscaler/node provisioning:** điều chỉnh số node/capacity, không là HPA/VPA.

Không mặc định Kubernetes cluster có VPA được cài sẵn. Nếu HPA và VPA cùng điều khiển trên CPU/memory utilization hoặc cùng field, cần thiết kế tránh vòng phản hồi mâu thuẫn và tuân theo hướng dẫn của stack cụ thể.

---

## 13. Rolling update và requests/limits

Đổi `resources` trong **Pod template** của Deployment thường tạo revision mới, vì Pod template thay đổi.

### 13.1. Ví dụ thay requests

Trước:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
  limits:
    cpu: "300m"
    memory: "128Mi"
```

Sau:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
  limits:
    cpu: "600m"
    memory: "256Mi"
```

Các Pod đang chạy có thể được thay thế qua rolling update theo strategy; Pod mới cần scheduler xét **requests mới**. Không coi việc apply template là thao tác cập nhật cgroups của mọi container cũ ngay lập tức.

Một số phiên bản Kubernetes có hỗ trợ **in-place resize Pod resources** theo feature/API riêng; không giả định cluster của bạn luôn có tính năng đó. Quy trình phổ biến với Deployment vẫn là **đổi Pod template → rollout Pod mới**.

### 13.2. Khi `maxSurge` làm tài nguyên tăng tạm thời

Deployment 3 replicas, mỗi Pod request:

```text
CPU 500m
Memory 256Mi
```

Nếu rolling update cho phép thêm 1 Pod (`maxSurge: 1`), ở một giai đoạn cluster có thể cần chứa **bốn Pod**, với tổng requests app cơ bản:

```text
CPU    = 4 × 500m  = 2000m
Memory = 4 × 256Mi = 1024Mi
```

Và nếu Pod mới có requests lớn hơn Pod cũ, phép tính cần tách **hai nhóm phiên bản**. Nếu node không đủ capacity cho surge, rollout có thể chờ Pod mới Pending. Chỉ tăng deadline của Deployment không giúp tạo thêm CPU/RAM vật lý.

### 13.3. `maxUnavailable` không sửa memory pressure

Giữ replicas Ready trong rolling update là mục tiêu controller, nhưng ứng dụng còn có thể bị OOM hoặc throttling khi node quá tải. `maxUnavailable: 0` không phải bảo đảm tuyệt đối zero downtime.

Trước release:

1. Tính tổng requests của Pod cũ và Pod mới ở đỉnh surge.
2. Kiểm tra quota namespace và allocatable nodes.
3. Kiểm tra readiness/startup/liveness probes không quá nhạy khi CPU bị cạnh tranh.
4. Đo latency/error rate, CPU throttling, memory peak sau rollout.
5. Có phương án rollback Pod template và nguồn manifest nhất quán.

---

## 14. Thực hành: Deployment có requests/limits rõ ràng

Phần lab sử dụng NGINX để quan sát một workload đơn giản mà không tạo stress CPU/memory nguy hiểm. Sau đó thêm một Job CPU ngắn để thấy sự khác biệt giữa **request, limit và usage**.

> **An toàn:** Chỉ chạy trên cluster thử nghiệm và namespace riêng `compute-lab`. Kiểm tra context trước khi apply hoặc xóa. Không cố tình OOM trên node dùng chung; thí nghiệm gây memory pressure có thể làm các workload khác bị ảnh hưởng.

### 14.1. Chuẩn bị context và namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create deployments.apps -n compute-lab
kubectl auth can-i create services -n compute-lab
kubectl auth can-i get pods -n compute-lab
kubectl auth can-i create jobs.batch -n compute-lab
```

Nếu namespace chưa tồn tại, các lệnh `can-i` theo namespace vẫn chỉ kiểm tra authorization; chúng không tạo tài nguyên và không đảm bảo admission/quota thành công.

Tạo namespace riêng:

```bash
kubectl create namespace compute-lab
kubectl get namespace compute-lab
```

Nếu namespace đã tồn tại và không rõ quyền sở hữu, **không ghi đè hoặc xóa**. Dùng namespace lab khác được cấp quyền và thay đường dẫn namespace xuyên suốt bài.

### 14.2. Manifest `compute-demo.yaml`

Lưu thành file YAML trên máy thực hành:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: compute-web
  namespace: compute-lab
  labels:
    app: compute-web
spec:
  replicas: 2
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: compute-web
  template:
    metadata:
      labels:
        app: compute-web
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 15
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: compute-web
  namespace: compute-lab
spec:
  type: ClusterIP
  selector:
    app: compute-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Giải thích:**

- Hai Pod, mỗi Pod có một container `nginx`.
- Mỗi Pod request **100m CPU + 64Mi RAM** cho placement cơ bản.
- Giới hạn container là **500m CPU + 128Mi RAM**.
- Tổng app container requests tối thiểu của hai Pod là **200m CPU + 128Mi RAM**; chưa tính Pod overhead hoặc workload khác.
- Tổng limits của hai container là **1000m CPU + 256Mi RAM**, nhưng scheduler không dùng chúng làm dự trù placement cơ bản.
- Container có readiness HTTP giúp chứng minh server chạy, nhưng không phải benchmark/đánh giá hiệu năng.
- Service cung cấp đường HTTP nội bộ; không có LoadBalancer public.

**Chú ý image:** `nginx:stable-alpine` dùng cho học tập; tag có thể thay đổi. Production cần image kiểm thử/pin digest, securityContext phù hợp và policy artifact của tổ chức. Một số cluster có admission cấm user root/port đặc quyền, khi đó cần một image lab được phê duyệt, không tắt policy tùy tiện.

### 14.3. Kiểm tra và triển khai

```bash
kubectl apply --dry-run=client -f compute-demo.yaml
kubectl apply --dry-run=server -f compute-demo.yaml
kubectl apply -f compute-demo.yaml

kubectl -n compute-lab rollout status deployment/compute-web \
  --timeout=180s

kubectl -n compute-lab get deployments,pods,services -o wide
```

Đầu ra mong đợi khi cluster đủ tài nguyên là Deployment `READY 2/2`, hai Pod `Running`/`Ready`, một Service ClusterIP.

**Đừng suy ra Pod được schedule thành công chỉ vì API trả `deployment.apps/compute-web created`.** API chấp nhận object trước; scheduler và kubelet thực thi sau.

### 14.4. Đọc request và limit thực tế

```bash
kubectl -n compute-lab get deployment compute-web -o yaml

kubectl -n compute-lab get pods -l app=compute-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.name}{" cpuReq="}{.resources.requests.cpu}{" memReq="}{.resources.requests.memory}{" cpuLimit="}{.resources.limits.cpu}{" memLimit="}{.resources.limits.memory}{"\n"}{end}{end}'
```

Việc xem **Pod live** giúp phát hiện admission/defaulting/injection đã thêm container hoặc chỉnh requests/limits khác với file nguồn hay chưa.

Kiểm tra QoS:

```bash
kubectl -n compute-lab get pods -l app=compute-web \
  -o jsonpath='{range .items[*]}{.metadata.name}{" qos="}{.status.qosClass}{"\n"}{end}'
```

Với hai container NGINX theo YAML đã khai báo (không có sidecar thêm và admission đặc biệt), QoS của Pod thường là **`Burstable`**, vì requests thấp hơn limits.

### 14.5. Xem tài nguyên node

```bash
kubectl get nodes -o wide
kubectl describe node TEN_NODE
```

Trong `describe node`, tìm:

```text
Capacity:
Allocatable:
Allocated resources:
```

Bảng `Allocated resources` trong `kubectl describe node` thường tổng hợp requests/limits của Pod trên node; chính requests cho biết ngân sách cấp phát. **Số allocated limits có thể vượt 100%** trong môi trường overcommit mà không tự chứng minh node đang dùng ngần ấy CPU/memory thật.

Xem `TEN_NODE` dựa trên cột `NODE` của `kubectl get pods -o wide`, không đoán tên.

### 14.6. Xem usage qua Metrics API khi có

Nếu cluster có Metrics Server hoặc metrics API tương ứng:

```bash
kubectl top nodes

kubectl -n compute-lab top pods \
  --containers
```

Lệnh `kubectl top` là **quan sát usage gần thời điểm truy vấn**, không phải requests/limits. Nó có thể hiển thị CPU theo millicore và memory theo MiB, và cần Metrics API có sẵn. Nếu gặp lỗi như `Metrics API not available`, đó không mặc nhiên là lỗi Pod; tổ chức có thể dùng Prometheus/OpenTelemetry hoặc hệ thống khác.

Không dùng một mẫu usage duy nhất để quyết định request; cần dữ liệu qua chu kỳ tải, P95/P99 và mức đỉnh.

### 14.7. Test Service chỉ để xác minh ứng dụng

```bash
kubectl -n compute-lab port-forward service/compute-web 8080:80
```

Trong terminal khác:

```bash
curl -fsS http://127.0.0.1:8080/
```

Port-forward phục vụ debug; nó **không** chứng minh load balancing, node capacity hay CPU limit là đủ. Dừng port-forward bằng `Ctrl+C`.

---

## 15. Thực hành bổ sung: Job tiêu thụ CPU có giới hạn thời gian

Một cách nhìn trực quan khác biệt requests/limits là chạy một tiến trình tính toán đơn giản khoảng 15 giây. Bài này **không cố tạo OOM** và yêu cầu kiểm tra policy/capacity trước.

### 15.1. Manifest `cpu-work.yaml`

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: cpu-work
  namespace: compute-lab
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 90
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "CPU sample started"
              end=$(( $(date +%s) + 15 ))
              while [ "$(date +%s)" -lt "$end" ]; do
                : # Vòng lặp chủ động sử dụng CPU trong khoảng có giới hạn
              done
              echo "CPU sample completed"
          resources:
            requests:
              cpu: "100m"
              memory: "32Mi"
            limits:
              cpu: "250m"
              memory: "64Mi"
```

**Chú ý:** Shell có thể dùng CPU đáng kể; chỉ chạy trên cluster lab có quota và policy cho phép. Workload này có `activeDeadlineSeconds` để tránh một Job chạy quá lâu khi gặp bất thường, và vòng lặp có thời hạn để không tạo CPU load vô hạn.

### 15.2. Áp dụng và quan sát

```bash
kubectl apply -f cpu-work.yaml

kubectl -n compute-lab get jobs,pods -o wide

# Nếu có Metrics API, chạy trong khi Job đang chạy:
kubectl -n compute-lab top pods --containers

kubectl -n compute-lab wait \
  --for=condition=complete job/cpu-work --timeout=120s

kubectl -n compute-lab logs job/cpu-work -c worker
```

Thí nghiệm này **không phải benchmark CPU**: mức `kubectl top` hiển thị tùy thời điểm lấy mẫu, container runtime, lượng CPU node còn rảnh và cách shell thực thi. CPU limit có thể làm quá trình tính toán bị throttled, nhưng muốn chứng minh chính xác phải xem metric throttling tại cgroup/container.

### 15.3. Không dùng Job này để kết luận request là giới hạn usage

Worker request 100m, limit 250m. Nếu Metrics API hiển thị usage lớn hơn 100m nhưng dưới 250m, đó là hành vi hoàn toàn hợp lệ. **Request không cấm container dùng vượt mức request khi CPU rảnh.**

Nếu muốn thay requests/limits để học, nên tạo **Job mới có tên khác** hoặc xóa Job cũ trong lab sau khi xác nhận không còn cần log; phần lớn Job Pod template là immutable. Không cố `kubectl apply` sửa resource spec của Job đã Complete như cách rollout Deployment.

---

## 16. Thử tình huống không schedule được mà không gây tải thực

Một Pod khai báo request cao hơn allocatable của mọi node phù hợp sẽ thường ở trạng thái `Pending` với sự kiện `FailedScheduling`, **mà không cần container chạy để tiêu thụ CPU/RAM**.

### 16.1. Mô hình khái niệm

```yaml
resources:
  requests:
    cpu: "100"
    memory: "200Gi"
  limits:
    cpu: "100"
    memory: "200Gi"
```

Đây là **mảnh minh họa cố ý cực lớn**, không dành để áp dụng. Nếu cluster chỉ có nodes 4 CPU/8Gi, không node nào thỏa requests này. Tuy nhiên, chính sách namespace hoặc PriorityClass/preemption có thể gây phản ứng khác, nên **không tạo thử trên cluster shared**.

### 16.2. Phải đọc Events thay vì tăng requests tùy tiện

Nếu một Pod thực đang `Pending`:

```bash
kubectl -n compute-lab get pods -o wide
kubectl -n compute-lab describe pod TEN_POD
```

Một Event thường thấy:

```text
Warning FailedScheduling ... 0/N nodes are available:
Insufficient cpu, Insufficient memory, ...
```

Đó là mẫu **minh họa**, không phải log đã xảy ra. Các nguyên nhân khác có thể nằm ở taints, node affinity, PVC hoặc quota admission.

### 16.3. Hướng xử lý đúng

- Xác minh requests của **toàn Pod**, gồm init/sidecar/overhead.
- Đối chiếu node allocatable và allocated requests.
- Kiểm tra workload có bị đặt request vô lý do sai đơn vị không.
- Kiểm tra quota/LimitRange nếu API từ chối hoặc mutate.
- Cân nhắc tối ưu workload/giảm requests dựa trên đo lường, scale node hoặc đổi placement constraints.
- Nếu dùng autoscaler, xem controller có thể cấp thêm node phù hợp hay không.

**Không** hạ memory request xuống gần 0 chỉ để tránh Pending nếu ứng dụng thực tế cần nhiều RAM; làm vậy có thể chuyển lỗi scheduling thành memory pressure/OOM lúc runtime.

---

## 17. Chọn requests và limits từ đo lường thực tế

### 17.1. Bắt đầu từ workload profile

Các loại workload có nhu cầu khác nhau:

| Workload | CPU profile | Memory profile | Cần chú ý |
| --- | --- | --- | --- |
| HTTP API | Biến động theo RPS, burst khi traffic tăng | Baseline + cache/heap | Tail latency, HPA, CPU throttling |
| JVM startup nặng | CPU cao giai đoạn khởi động | Heap/non-heap tăng theo khởi tạo | Startup probe, surge capacity |
| Queue worker | CPU cao theo message batch | Buffers và batch size biến thiên | Retry, OOM, checkpoint |
| Data processing Job | Có thể dùng nhiều core liên tục | Peak theo dữ liệu/shard | ActiveDeadline, backoff, throughput |
| Reverse proxy | CPU theo số kết nối/TLS | Connection buffers | Request rate, throttling |
| Sidecar agent | CPU nhỏ nhưng nhân theo số Pod | Buffer/batch phụ thuộc log traffic | Tổng overhead khi scale |
| Database stateful | CPU và I/O/locking | Page cache và heap riêng | PVC, replication/quorum, memory pressure |

Không sao chép một bộ requests/limits chung cho mọi dịch vụ có cùng ngôn ngữ lập trình.

### 17.2. Quy trình sizing từng bước

1. **Đo baseline:** CPU usage khi idle và tải bình thường; memory working set/snapshot theo thời gian.
2. **Đo đỉnh:** tải cao, cold start, batch lớn, thời điểm GC hoặc cache fill.
3. **Ghi nhận SLO:** p95/p99 latency, throughput, error rate, thời gian hoàn thành Job.
4. **Chọn CPU request:** phản ánh nhu cầu nền/cạnh tranh hợp lý và khả năng HPA; thử dưới contention.
5. **Chọn memory request:** phù hợp nhu cầu runtime và capacity planning, tránh overcommit quá mạnh.
6. **Chọn CPU limit:** cân nhắc throttling vs chính sách công bằng; một số trường hợp có thể không đặt nếu platform cho phép.
7. **Chọn memory limit:** đủ headroom cho peak + native overhead nhưng tránh một container chiếm hết node.
8. **Test với số replica thực:** một Pod đơn lẻ không phản ánh tải khi 20 Pod cùng warm up.
9. **Quan sát production:** tính toán lại sau khi thay version, traffic pattern hoặc node class.
10. **Lưu nguồn:** commit thay đổi, review và rollout có kiểm soát.

### 17.3. Ví dụ sizing theo số liệu giả định

Giả sử API đo được trong nhiều ngày:

```text
CPU idle               40m
CPU P50               120m
CPU P95               290m
CPU peak ngắn         650m

Memory working set P50 170Mi
Memory P95             230Mi
Memory peak            290Mi
```

Một **giả thuyết để test** có thể là:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "800m"
    memory: "384Mi"
```

Giải thích:

- CPU request 250m ở gần tải P95 giả định, có thể giúp scheduler planning hợp lý; mức phù hợp tùy mục tiêu SLO/HPA.
- CPU limit 800m lớn hơn peak quan sát, nhưng vẫn cần đo throttling và burst đa luồng.
- Memory request 256Mi ở trên P95, memory limit 384Mi có headroom cho peak được đo.
- Chưa tính non-heap tăng sau release hoặc data size mới; không được coi đây là cấu hình production chắc chắn an toàn.

Không có công thức bắt buộc kiểu “request = P95, limit = P99 × 1,2” cho mọi workload. Những percentile chỉ là **dữ liệu đầu vào để thiết kế và kiểm thử**.

### 17.4. Tại sao đặt requests bằng mức usage tức thời dễ sai?

Nếu lấy ảnh chụp lúc 3 giờ sáng, CPU usage có thể 20m; nhưng traffic giờ cao điểm cần 600m. Request 20m làm scheduler packing quá dày và HPA utilization có thể bị phóng đại.

Với memory, GC/caches có thể khiến usage dao động. Một mẫu `kubectl top` không đủ để xác định working set, OOM peak và áp lực node. Nên dùng time series từ monitoring với cửa sổ đo đủ rộng.

---

## 18. Quy hoạch capacity cho nhiều replicas

### 18.1. Tổng requests theo replica count

Một Deployment có 8 Pod, mỗi Pod có:

```text
App request:
  CPU = 250m
  Memory = 256Mi

Sidecar request:
  CPU = 50m
  Memory = 64Mi
```

Tổng requests cơ bản mỗi Pod:

```text
CPU    = 250m + 50m = 300m
Memory = 256Mi + 64Mi = 320Mi
```

Tổng cho 8 Pod:

```text
CPU    = 8 × 300m  = 2400m = 2,4 CPU
Memory = 8 × 320Mi = 2560Mi
```

Các con số này chưa bao gồm init effective requests, Pod overhead, DaemonSets, system reserved resources hoặc workload khác. Với rolling update có surge hoặc HPA tăng replica, tổng requests cần tính lại.

### 18.2. Không nhìn limits để ước lượng scheduling

Giả sử mỗi Pod có CPU limit `1500m`, memory limit `1Gi`, với 8 Pod:

```text
Limits cộng đơn giản:
CPU    = 12 CPU
Memory = 8Gi
```

Điều này **không** nghĩa scheduler cần 12 CPU để đặt 8 Pod trong cấu hình request phía trên; nó dùng requests khi xét placement cơ bản. Nhưng **nếu nhiều Pod cùng tiến gần limits**, node có thể quá tải và performance giảm. Đây là lý do cần capacity planning hai tầng:

- **Scheduler capacity:** requests/allocatable.
- **Runtime risk:** usage/limits, burst đồng thời, overcommit và khả năng cách ly.

### 18.3. Điều kiện để tăng replicas thành capacity phục vụ

Khi scale từ 8 lên 12:

1. Deployment desired replicas đổi.
2. ReplicaSet tạo thêm Pod objects.
3. Scheduler tìm node dựa trên requests.
4. Kubelet tải image và khởi tạo container.
5. Startup/readiness probes hoàn tất.
6. Service/EndpointSlice cập nhật backend.
7. Ứng dụng mới thật sự phục vụ và không quá tải dependency.

Nếu node không đủ allocatable, Pod `Pending`. Nếu CPU limit quá thấp, Pod có thể Ready nhưng throughput không tăng như mong đợi. Nếu memory limit thiếu, replica mới có thể OOM trong thời gian warm-up.

---

## 19. Monitoring và cảnh báo tài nguyên

### 19.1. Các chỉ số ở tầng Kubernetes

| Chỉ số | Vì sao cần theo dõi? |
| --- | --- |
| Node allocatable và allocated requests | Capacity còn lại cho scheduler |
| Pod/Container CPU request & limit | Desired resource budget |
| CPU usage theo Pod/container | Nhu cầu thực và xu hướng |
| CPU throttled periods/time | Bằng chứng quota giới hạn CPU |
| Memory working set/usage/peak | Headroom và áp lực RAM |
| OOMKilled/restart count | Sự cố memory/process |
| Node memory pressure, eviction | Overcommit/runtime node risk |
| Pod Pending/FailedScheduling | Không đặt được workload |
| Deployment ready/available replicas | Availability sau rollout/scale |
| HPA desired/current replicas và conditions | Autoscaling có đáp ứng không |
| Quota used/hard | Namespace sắp hết ngân sách |
| Application latency/error rate/throughput | Tác động nghiệp vụ của resource sizing |

Các metric cụ thể phụ thuộc stack quan sát như cAdvisor, kubelet, Metrics Server, kube-state-metrics hoặc Prometheus; không mặc định mỗi cluster cung cấp đầy đủ.

### 19.2. Bộ lệnh định kỳ

```bash
kubectl get nodes -o wide
kubectl describe node TEN_NODE

kubectl -n compute-lab get deploy,pods -o wide
kubectl -n compute-lab describe deploy compute-web

kubectl -n compute-lab get resourcequota
kubectl -n compute-lab get limitrange

# Khi Metrics API tồn tại:
kubectl top nodes
kubectl -n compute-lab top pods --containers
```

Đọc Events:

```bash
kubectl -n compute-lab get events --sort-by=.lastTimestamp
```

Để điều tra một container:

```bash
kubectl -n compute-lab describe pod TEN_POD
kubectl -n compute-lab logs TEN_POD -c nginx --tail=100
kubectl -n compute-lab logs TEN_POD -c nginx --previous --tail=100
```

`--previous` chỉ trả log khi container từng restart và runtime còn log tương ứng; không có phiên trước là điều bình thường.

### 19.3. Alerts có ý nghĩa

Ví dụ những điều kiện cần cân nhắc:

- Pod `Pending` vì Insufficient cpu/memory kéo dài hơn thời gian khởi tạo chấp nhận.
- Deployment `availableReplicas` thấp hơn mục tiêu liên tục.
- Nhiều container `OOMKilled` trong một khoảng thời gian.
- CPU throttling liên quan rõ với latency/error tăng.
- Node memory pressure hoặc eviction tăng.
- Namespace quota requests.cpu/requests.memory gần ngưỡng.
- HPA muốn scale nhưng Pod mới không schedule được.

Tránh alert chỉ từ “CPU usage > request” như một lỗi tuyệt đối: việc dùng vượt request **có thể bình thường** trên node còn CPU rảnh. Cần liên hệ performance, contention và mục tiêu SLO.

---

## 20. Troubleshooting theo triệu chứng

| Triệu chứng | Cần phân biệt trước | Hướng điều tra |
| --- | --- | --- |
| `Pending` + `Insufficient cpu` | Request CPU vượt headroom allocatable | Node allocated requests, init/sidecar, sai đơn vị `m` |
| `Pending` + `Insufficient memory` | Request RAM vượt headroom allocatable | Node resources, init lớn, memory request quá cao |
| API từ chối Pod vì quota | ResourceQuota admission | Namespace quota `used`/`hard`, requests/limits đã default |
| API từ chối vì LimitRange | Namespace policy | Min/max/default và tỉ lệ request/limit |
| Container Running nhưng latency cao | CPU throttling, I/O, app contention | CPU usage/throttled metrics, limits, thread pools |
| Container `OOMKilled` | Memory limit, heap/non-heap, peak usage | `lastState.reason`, memory metrics, heap flags |
| Pod `Evicted` | Node memory/disk pressure, priority | Pod/Node Events, usage so với request |
| Pod Ready nhưng lỗi HTTP 500 | Ứng dụng/dependency, không nhất thiết resources | Logs/traces, business metrics |
| HPA utilization rất cao | CPU request đặt thấp, metrics hoặc tải thật | Requests, current usage, target, HPA conditions |
| HPA không tính CPU utilization | Thiếu requests/metrics | Container resource requests, Metrics API, HPA status |
| Scale tăng nhưng Ready replicas đứng yên | Scheduling/quota/image/startup | Events, node allocatable, rollout, probes |
| Sidecar khiến Pod Pending | Tổng requests của nhiều container | Tính effective Pod requests |
| Startup lặp `CrashLoopBackOff` | OOM, liveness quá sớm, CPU throttle | Logs, Events, startupProbe, memory peak |
| Node có CPU usage thấp nhưng Pod không được đặt | Scheduler dùng requests đã cấp, không chỉ usage | `describe node`, effective requests |
| Requests thấp nhưng Pod bị evict nhiều | Overcommit runtime memory | Usage so với requests, priority, node pressure |
| `kubectl top` không hoạt động | Metrics API unavailable/RBAC | Kiểm tra provider metrics, không kết luận Pod lỗi |
| Đổi resources trong Deployment nhưng Pod cũ còn thông số cũ | Rolling update chưa hoàn thành | ReplicaSet revision, Pod UID, rollout status |
| Memory limit cao hơn node allocatable nhưng Pod schedule được | Requests thấp hơn limit; placement không dùng limits | Rủi ro runtime, node memory/eviction |

### 20.1. Quy trình kiểm tra lỗi `Pending`

```mermaid
flowchart TD
    A["Pod Pending?"] --> B{"Có Event FailedScheduling?"}
    B -->|Có| C["Đọc reason: CPU/memory, affinity, taints, volume"]
    C --> D{"Insufficient CPU/memory?"}
    D -->|Có| E["So effective requests với allocatable và allocated"]
    D -->|Không| F["Kiểm tra scheduling constraints/CSI"]
    E --> G{"Sai quantity hoặc requests quá lớn?"}
    G -->|Có| H["Sửa manifest có cơ sở / rollout"]
    G -->|Không| I["Tăng node capacity hoặc thay phân bố"]
    B -->|Không| J["Kiểm tra admission/quota, scheduler status và Events"]
```

Đây là trình tự suy luận, không phải một lệnh Kubernetes có thể chạy tự động trong mọi cluster.

### 20.2. Quy trình kiểm tra `OOMKilled`

1. Lấy tên Pod và container bị kết thúc.
2. `kubectl describe pod` tìm `Last State`, `Reason`, exit code và restart count.
3. So `limits.memory` với peak usage, JVM heap/native hoặc cấu trúc dữ liệu app.
4. Xem node memory pressure và OOM/eviction khác.
5. Xác định có memory leak, tải cao, batch size, config cache hay release mới không.
6. Tối ưu hoặc tăng memory limit/request theo số liệu; đừng tăng limit mù quáng vượt capacity node.
7. Rollout có kiểm soát và theo dõi OOM, readiness, latency, SLO.

### 20.3. Quy trình kiểm tra CPU throttling

1. Đo CPU usage, CPU limit và throttling time/periods.
2. So thời điểm throttle với latency/throughput/timeout.
3. Phân tích số threads, concurrency, GC và CPU hotspots.
4. Kiểm tra CPU request có phản ánh tải thực và node có bị tranh CPU không.
5. Tăng limit có kiểm soát hoặc cân nhắc bỏ limit theo policy, tránh tạo noisy neighbor.
6. Load test trước/sau, kiểm tra HPA và node capacity.

**CPU usage 300m trên container limit 500m không loại trừ throttling**: metric trung bình có thể che các burst ngắn nhiều luồng. Tương tự, CPU usage thấp không chứng minh ứng dụng không bị block bởi I/O hoặc lock.

---

## 21. Quy trình thay đổi tài nguyên an toàn

### 21.1. Trước khi thay

| Kiểm tra | Câu hỏi |
| --- | --- |
| Kubeconfig/context | Có đúng cluster và namespace? |
| Chủ sở hữu cấu hình | GitOps, Helm, Kustomize, operator hay thao tác thủ công? |
| Baseline usage | CPU P50/P95/peak, memory working set/peak, throttling, OOM? |
| Pod composition | Có sidecar/init/native sidecar hoặc Pod overhead không? |
| Namespace policies | LimitRange/ResourceQuota có default/ràng buộc? |
| Node allocatable | Có headroom sau khi tăng requests? |
| Rollout surge | Có đủ tài nguyên cho Pod mới và Pod cũ cùng tồn tại? |
| HPA/VPA | Có controller khác đang điều khiển replicas/resources? |
| Application SLO | Tác động mục tiêu latency, error rate, throughput? |
| Recovery | Rollback manifest và cách xác minh app khỏe? |

### 21.2. Trong khi thay

1. Chỉnh resource requests/limits trong **nguồn manifest được quản lý**, không chỉ sửa live object ngẫu nhiên.
2. Kiểm tra diff và các ràng buộc API/admission.
3. Apply ở môi trường staging/lab với tải đại diện.
4. Theo dõi Pod mới schedule được và `Ready`.
5. So metrics CPU, throttling, memory, OOM, latency trước/sau.
6. Kiểm tra HPA/ResourceQuota/Node allocations không tạo hệ quả ngoài ý muốn.
7. Rollout sản xuất theo policy review và thời điểm an toàn.
8. Ghi nhận kết quả và cập nhật capacity model.

### 21.3. Khi cần rollback

Nếu tăng requests khiến Pod mới `Pending`, revert Pod template về cấu hình phù hợp có thể khôi phục khả năng schedule, **nhưng không được tự ý hạ thấp request dưới nhu cầu thật** nếu điều đó gây runtime memory pressure.

Nếu tăng memory limit khiến node overcommit, phải đánh giá tổng workload, quota và runtime usage trước khi quay lại. `kubectl rollout undo` có thể hoàn nguyên Pod template Deployment theo revision còn lưu, nhưng không tự khôi phục node health, dữ liệu hoặc các thay đổi khác ngoài Deployment.

### 21.4. Dọn dẹp lab

Xác minh đúng namespace chỉ phục vụ bài thử:

```bash
kubectl config current-context
kubectl -n compute-lab get deployments,jobs,pods,services
kubectl -n compute-lab get persistentvolumeclaims
```

Xóa riêng tài nguyên có tên đã biết nếu muốn giữ namespace:

```bash
kubectl -n compute-lab delete deployment compute-web
kubectl -n compute-lab delete service compute-web
kubectl -n compute-lab delete job cpu-work
```

Nếu namespace hoàn toàn do bạn sở hữu, không có dữ liệu hay workload khác:

```bash
kubectl delete namespace compute-lab
```

**Không chạy `delete namespace` trên môi trường chia sẻ hoặc production.** `kubectl get all` không liệt kê mọi loại resource namespaced và việc xóa namespace có thể làm mất tài nguyên ngoài phạm vi bài thử.

---

## 22. Những ngộ nhận thường gặp

**“Scheduler xét tổng CPU/memory limits để đặt Pod.”**  
Không theo mô hình scheduling thông thường. Nó xét **effective requests** và các điều kiện khác; limits chủ yếu áp dụng lúc runtime.

**“Đặt request 100m thì container không thể dùng hơn 100m CPU.”**  
Sai. Request không phải giới hạn usage; CPU limit hoặc capacity/runtime constraints mới giới hạn khả năng dùng.

**“Đặt CPU limit 500m khiến container bị OOMKilled khi dùng 700m CPU.”**  
Sai. CPU có thể bị **throttled**, không bị OOM vì vượt CPU quota.

**“Memory limit cũng chỉ làm ứng dụng chậm đi giống CPU limit.”**  
Sai. Memory limit có thể dẫn tới **OOM kill**, restart và gián đoạn.

**“Node usage thấp thì Pod request lớn phải được schedule.”**  
Sai. Scheduler dùng requests đã phân bổ và node allocatable, không chỉ usage tức thời.

**“Đặt memory request 128Mi là Kubernetes đã giữ nguyên một vùng 128Mi RAM vật lý cho container.”**  
Không nên hiểu vậy. Request là dự trù scheduling/eviction semantics, không phải cơ chế preallocation cố định trong mọi node/runtime.

**“Nếu chỉ đặt limits thì requests luôn bằng 0.”**  
Sai. Defaulting/admission có thể đặt request tương ứng bằng limit hoặc theo LimitRange. Phải kiểm tra Pod live.

**“Guaranteed nghĩa là tuyệt đối không bị evict hoặc OOM.”**  
Sai. Nó là lớp QoS, không chống mọi lỗi memory, node hoặc ứng dụng.

**“HPA target CPU 80% là 80% CPU limit.”**  
Sai với CPU utilization metric thông thường. Utilization được tính theo **request**.

**“Pod có hai app container được đặt trên hai node khác nhau để giảm tải.”**  
Sai. Scheduler đặt **cả Pod** trên một node; resource planning tính theo effective Pod requests.

**“Init container luôn được cộng với app container để tính requests.”**  
Không với init thông thường chạy tuần tự; áp dụng quy tắc hiệu dụng. Native sidecar lại có tính đồng thời riêng.

**“Tăng `backoffLimit` của Job hoặc `failureThreshold` của liveness sẽ sửa OOM.”**  
Không. Cần sizing/bộ nhớ hoặc sửa ứng dụng.

**“CPU usage thấp hơn limit nghĩa là hoàn toàn không có throttling.”**  
Sai. Burst ngắn và mẫu trung bình có thể che thời gian throttling.

**“Scale replicas tăng tức là cluster có thêm CPU cho ứng dụng.”**  
Chưa chắc. Pod mới phải schedule/Ready và backend phải chịu được tải; node capacity vẫn hữu hạn.

**“Chỉnh request là thay đổi metadata không ảnh hưởng rollout.”**  
Sai với Pod template Deployment phổ biến: đổi resources có thể tạo revision mới và Pod replacement.

---

## 23. Câu hỏi tự đánh giá

**1.** `cpu: "500m"` và `cpu: "500"` khác nhau thế nào?

**Đáp án:** `500m` là 0,5 CPU; `500` là 500 CPU. Sai đơn vị có thể làm Pod không schedule được.

**2.** `memory: "1Gi"` có bằng `memory: "1G"` không?

**Đáp án:** Không. `1Gi` = 1.073.741.824 byte, `1G` = 1.000.000.000 byte.

**3.** CPU request 200m, CPU limit 1 core, usage hiện tại 600m. Có vi phạm request không?

**Đáp án:** Không. Request phục vụ scheduling/relative weight; usage có thể lớn hơn request khi có CPU khả dụng và chưa vượt các giới hạn.

**4.** Một node còn 400m CPU theo requests, Pod mới yêu cầu 500m nhưng CPU usage của node gần 0. Scheduler có nhất thiết đặt Pod đó không?

**Đáp án:** Không. Scheduler thường vẫn coi node không đủ CPU request cho Pod, dù usage thấp.

**5.** Memory request 128Mi, limit 512Mi; process dùng 300Mi. Có nhất thiết bị OOMKilled không?

**Đáp án:** Không vì vượt **request** không phải vượt **limit**; còn phụ thuộc node pressure và các điều kiện runtime.

**6.** Memory limit 256Mi, container peak hơn mức đó và bị kill. Trường trạng thái nào giúp nhận biết?

**Đáp án:** `containerStatuses[].lastState.terminated.reason`, thường `OOMKilled`, cùng Events/logs và metrics.

**7.** Vì sao CPU bị throttled thường gây latency thay vì kill container?

**Đáp án:** CPU có thể bị giới hạn thời gian chạy; memory vượt ngưỡng lại có thể dẫn tới OOM kill.

**8.** Hai app container có requests `200m/128Mi` và `100m/64Mi`. Effective app requests bao nhiêu?

**Đáp án:** 300m CPU và 192Mi memory trước khi xét init, overhead và tính năng khác.

**9.** Một init container thông thường request 1Gi memory, app containers tổng 256Mi. Pod effective request memory cơ bản là bao nhiêu?

**Đáp án:** 1Gi, vì phải có node đủ cho giai đoạn init.

**10.** `podManagementPolicy` hoặc native sidecar có thể làm phức tạp cách tính requests không?

**Đáp án:** Native sidecar là restartable init còn chạy cùng app, nên cần tính theo giai đoạn; `podManagementPolicy` của StatefulSet chủ yếu điều khiển tạo/xóa Pod, không thay công thức tài nguyên của từng Pod.

**11.** Làm sao biết QoS của Pod?

**Đáp án:** Đọc `.status.qosClass`, ví dụ `kubectl get pod NAME -o jsonpath='{.status.qosClass}'`.

**12.** Requests CPU=limits CPU và requests memory=limits memory cho mọi container phù hợp thường thuộc QoS nào?

**Đáp án:** `Guaranteed`, nếu thỏa đầy đủ các điều kiện QoS.

**13.** Vì sao HPA dùng CPU utilization cần request?

**Đáp án:** Cần mẫu số để tính CPU usage/request. Nếu thiếu requests/metrics có thể không tính được utilization.

**14.** Vì sao LimitRange có thể khiến Pod live có requests dù YAML nguồn không ghi?

**Đáp án:** Admission/defaulting có thể chèn default requests/limits khi tạo object.

**15.** ResourceQuota từ chối tạo Pod có phải là `FailedScheduling` không?

**Đáp án:** Không. Quota là quyết định admission trước hoặc trong tạo object; FailedScheduling là khi scheduler không đặt được Pod object đã tồn tại.

**16.** Nếu tăng requests từ 100m lên 500m trong Deployment, điều gì cần kiểm tra trước rollout?

**Đáp án:** Node allocatable/allocated requests, quota, số replicas, `maxSurge`, và tài nguyên của Pod mới/cũ cùng tồn tại.

**17.** Tại sao request quá thấp có thể làm node memory pressure dù scheduler vẫn đặt đủ Pod?

**Đáp án:** Tổng usage thực có thể vượt requests rất nhiều, tạo overcommit khi workload cùng tăng memory.

**18.** Khi `kubectl top` báo lỗi Metrics API unavailable, có thể kết luận Pod không được cấp CPU không?

**Đáp án:** Không. Đây là vấn đề metrics availability/RBAC; xem Pod status/Events và hệ thống đo khác.

**19.** Một Java app có `limits.memory: 512Mi`, `-Xmx512m`. Có chắc an toàn không?

**Đáp án:** Không. Ngoài heap còn có native, metaspace, stack, direct memory và các overhead khác.

**20.** Nên chọn requests/limits theo tiêu chí nào?

**Đáp án:** Số liệu usage theo thời gian và tải đỉnh, QoS/SLO, node capacity, workload concurrency, policy multitenancy và kiểm thử rollout thực tế.

---

## 24. Tóm tắt và tài liệu đọc thêm

| Khái niệm | Tóm tắt |
| --- | --- |
| **CPU request** | Mức CPU dùng cho placement và trọng số chia sẻ khi có cạnh tranh |
| **Memory request** | Mức bộ nhớ được dự trù khi scheduling, liên quan cơ chế eviction |
| **CPU limit** | Runtime có thể throttle khi container vượt quota CPU |
| **Memory limit** | Runtime/kernel có thể gây OOM kill khi vượt giới hạn |
| **Node allocatable** | Ngân sách tài nguyên node dành cho Pods sau các khoản dự trữ |
| **Pod effective requests** | Yêu cầu tổng hợp từ containers/init/overhead theo quy tắc Kubernetes |
| **QoS** | Guaranteed, Burstable, BestEffort dựa trên resources |
| **LimitRange** | Default/min/max/ratio của requests/limits trong namespace |
| **ResourceQuota** | Giới hạn tổng resource khai báo trong namespace |
| **HPA** | Thay replicas theo metrics; CPU utilization dựa trên requests |
| **VPA** | Có thể đề xuất/điều chỉnh sizing khi được cài và cấu hình |
| **OOMKilled** | Container bị kill vì vấn đề memory theo điều kiện runtime |
| **Evicted** | Pod bị đuổi khỏi node theo resource pressure/chính sách |
| **FailedScheduling** | Scheduler không tìm được node thỏa requests và constraints |

### Quy trình ghi nhớ

```text
1. Đo usage, peak, latency/SLO của ứng dụng
2. Chọn requests CPU/memory phản ánh tải và khả năng placement
3. Chọn limits theo memory headroom, CPU throttling và policy
4. Kiểm tra init/sidecars, QoS, LimitRange và ResourceQuota
5. Tính tổng requests khi scale và rolling update có surge
6. Kiểm tra node allocatable/allocated requests
7. Triển khai theo manifest nguồn; quan sát Pending, OOM, throttling
8. Xác minh readiness, HPA, business SLO và hiệu chỉnh bằng metrics
```

**Kết luận:** Kubernetes dùng **requests để hoạch định nơi Pod có thể chạy** và dùng **limits để kiểm soát hành vi tiêu thụ tài nguyên khi container thực thi**. CPU thiếu thường thể hiện qua cạnh tranh và throttling; memory vượt ngưỡng có thể gây OOM, còn node overcommit có thể dẫn tới eviction. Requests/limits là **hợp đồng tài nguyên được khai báo**, không phải dữ liệu usage. Kết hợp chúng với node allocatable, QoS, LimitRange/ResourceQuota, HPA và một quy trình sizing dựa trên quan sát sẽ giúp workload được schedule hợp lý, vận hành ổn định và giảm rủi ro khi rollout hay autoscale.

### Tài liệu tham khảo

- [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — Requests, limits, CPU/memory và Pod resource semantics.
- [Resource Units in Kubernetes](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#resource-units-in-kubernetes) — CPU units và memory quantity.
- [Node Allocatable Resources](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/) — Dự trữ tài nguyên cho hệ thống.
- [Assign Memory Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/) — Memory requests/limits và OOM.
- [Assign CPU Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/) — CPU requests/limits và throttling.
- [Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/) — Guaranteed, Burstable và BestEffort.
- [Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — Default, min/max và request/limit policy.
- [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — Giới hạn ngân sách namespace.
- [Pod Scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) — Scheduler selection và placement.
- [Node-pressure Eviction](https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/) — Eviction theo áp lực tài nguyên node.
- [Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — HPA utilization và requests.
- [Vertical Pod Autoscaling](https://kubernetes.io/docs/concepts/workloads/autoscaling/vertical-pod-autoscale/) — Khái niệm VPA và resource sizing.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rolling update và Pod template.
- [kubectl top](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_top/) — Usage metrics qua Kubernetes metrics API.
