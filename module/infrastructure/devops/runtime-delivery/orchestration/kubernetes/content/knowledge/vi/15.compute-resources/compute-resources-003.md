# CPU throttling, giới hạn bộ nhớ và nguyên nhân OOMKilled

## 1. Vấn đề: Pod vẫn chạy nhưng chậm, hoặc liên tục bị kết thúc

Bạn triển khai một API bằng Deployment với đủ số replica, Service vẫn có endpoint Ready, nhưng thời gian phản hồi đột ngột tăng cao. Đôi khi `kubectl top` chỉ cho thấy CPU quanh mức giới hạn đã khai báo; ở tình huống khác, Pod vừa khởi động đã restart, `kubectl describe pod` ghi `Last State: Terminated` với `Reason: OOMKilled`. Hai hiện tượng này đều liên quan tài nguyên tính toán nhưng **khác cơ chế và cần cách xử lý khác nhau**:

- **CPU throttling:** kernel giới hạn thời gian CPU mà container được dùng khi nó chạm quota của CPU limit. Tiến trình có thể vẫn Running, không bị restart, nhưng request/worker phải chờ.
- **OOMKilled:** tiến trình bị kernel kết thúc khi bộ nhớ bị giới hạn hoặc do tình trạng thiếu bộ nhớ nghiêm trọng, thường khiến container dừng và có thể được kubelet restart theo chính sách.
- **Evicted:** kubelet có thể loại một Pod vì node thiếu tài nguyên; đây không phải cùng sự kiện với container bị OOM kill bởi memory cgroup.

Mục đích bài này là **phân biệt chính xác tín hiệu, nguyên nhân và cách xử lý**, thay vì chỉ tăng limits một cách cảm tính.

Bài thuộc chương **Tài nguyên tính toán** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Kiến thức về CPU, RAM, scheduling, Pod lifecycle, probes, Deployment, HPA và khả năng quan sát giúp triển khai, cập nhật và khắc phục sự cố workload Kubernetes theo **trạng thái mong muốn** và **vận hành an toàn**.

Sau bài học, bạn có thể:

1. Phân biệt `requests` và `limits` của CPU/bộ nhớ; đọc đúng đơn vị `m`, `Mi`, `Gi`.
2. Giải thích cơ chế CPU quota và nhận diện throttling qua metrics hoặc cgroup.
3. Giải thích giới hạn bộ nhớ được kernel thực thi như thế nào, tại sao container có thể nhận `OOMKilled` và vì sao exit code `137` chưa đủ kết luận.
4. Phân biệt cgroup OOM, node memory pressure, kubelet eviction và lỗi OutOfMemoryError ở cấp ứng dụng.
5. Dùng `kubectl`, metrics, Events và container status để điều tra; chọn hướng sửa phù hợp với Java API, sidecar và autoscaling.
6. Thực hành trên cluster lab với một Pod bị giới hạn CPU và một Pod **cố tình OOM trong giới hạn 64 MiB**, không gây tải không kiểm soát cho cụm.

## 2. Requests và limits có vai trò khác nhau

Kubernetes khai báo tài nguyên trong `resources.requests` và `resources.limits` **trên từng container**. Scheduler tính khả năng đặt Pod dựa trên requests và những quy tắc cộng gộp tài nguyên của Pod; kubelet/container runtime thiết lập giới hạn tài nguyên khi khởi chạy container.

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
  limits:
    cpu: "1000m"
    memory: "768Mi"
```

Đây là **đoạn container spec**, không phải manifest độc lập.

| Tài nguyên | `request` | `limit` |
| --- | --- | --- |
| **CPU** | Dùng để scheduling; tạo trọng số/chia sẻ CPU khi có tranh chấp | Thường được kernel thực thi bằng **CPU quota**; đạt quota có thể bị throttling |
| **Bộ nhớ** | Dùng để scheduling và tham gia cơ chế đánh giá Pod khi node thiếu RAM | Giới hạn cứng được runtime/cgroup áp dụng theo môi trường; vượt có thể gây **OOM kill** |
| **Khi node còn dư tài nguyên** | Container có thể dùng CPU vượt request nếu được phép | CPU vẫn có thể bị throttling vì limit; memory vẫn chịu limit |
| **Khi thiếu tài nguyên** | CPU request ảnh hưởng mức chia sẻ; memory request có liên quan ưu tiên eviction | CPU bị giới hạn theo quota; memory vượt giới hạn có thể bị kill |

**Quan trọng:** `memory request` **không phải một vùng RAM riêng được kernel giữ sẵn cho container**, và `cpu request` **không khóa cứng CPU chỉ cho một container**. Chúng giúp scheduler lập kế hoạch dựa trên trạng thái mong muốn; việc thực thi phụ thuộc node, cgroup, QoS và loại tài nguyên.

### 2.1. Đơn vị CPU và bộ nhớ

| Giá trị | Diễn giải |
| --- | --- |
| `cpu: "100m"` | 0,1 CPU (100 millicores) |
| `cpu: "500m"` | 0,5 CPU |
| `cpu: "1"` hoặc `"1000m"` | 1 CPU |
| `memory: "128Mi"` | 128 mebibyte, 128 × 1.048.576 byte |
| `memory: "1Gi"` | 1 gibibyte, 1.073.741.824 byte |
| `memory: "1G"` | 1 gigabyte thập phân, 1.000.000.000 byte |
| `memory: "400m"` | **400 millibyte** theo suffix thập phân, không phải 400 MiB |

Khi cấu hình memory, dùng `Mi` hoặc `Gi` có chủ đích để tránh nhầm suffix `m` của CPU với memory. Trong YAML, đặt giá trị trong dấu nháy thường giúp người đọc nhận diện rõ một lượng tài nguyên.

### 2.2. Scheduler xét Pod chứ không chỉ một container

Pod có nhiều app container/sidecar thường có tổng requests từ các container chạy cùng nhau. Init container thông thường có cách tính riêng khi xác định mức cần thiết cho Pod, vì các init container chạy trước app container; các trường hợp native sidecar và Pod overhead cũng ảnh hưởng phép tính thực tế. Vì thế, **đừng tính requests của Pod nhiều container bằng cách chỉ đọc container chính**.

Ví dụ một Pod có hai container chạy đồng thời:

```text
web:      request 250m CPU, 256Mi RAM
sidecar:  request 100m CPU, 128Mi RAM
------------------------------------
Tổng thông thường: 350m CPU, 384Mi RAM
```

Nếu `replicas: 8`, riêng những container này đòi ngân sách scheduling khoảng **2,8 CPU** và **3 GiB RAM**, chưa tính overhead hoặc init container. Thêm Pod không làm cluster tự có thêm tài nguyên: scheduler vẫn phải tìm node đủ `allocatable`.

## 3. CPU throttling hoạt động như thế nào?

CPU có đặc điểm khác memory: nếu container muốn dùng quá CPU limit, kernel thường **không kill container** chỉ vì tiêu thụ nhiều CPU. Thay vào đó, với cơ chế CPU quota thông dụng trên Linux, kernel tạm **ngừng cấp CPU** cho nhóm tiến trình đã dùng hết ngân sách trong một khoảng thời gian, rồi cho chạy lại khi bắt đầu chu kỳ mới.

### 3.1. Ví dụ 100m CPU với chu kỳ quota thường gặp

Giả sử một container được đặt `limits.cpu: "100m"` (0,1 CPU). Với chu kỳ CFS quota **100 ms** thường gặp, ngân sách tương ứng khoảng **10 ms thời gian CPU cho mỗi chu kỳ 100 ms**. Một tác vụ CPU-bound có thể nhanh chóng dùng hết ngân sách, rồi bị throttled trong phần còn lại của chu kỳ.

```text
CPU limit: 100m
Chu kỳ minh họa: 100 ms

0 ms         10 ms                              100 ms
| CPU chạy  |──────────── chờ quota mới ────────────|
          throttled

Chu kỳ tiếp theo:
| CPU chạy  |──────────── chờ quota mới ────────────|
```

Đây là **mô hình đơn giản** để hiểu quota, không phải lịch chạy chính xác của mọi node. Kích thước chu kỳ và cách runtime thực thi phụ thuộc cấu hình kernel/kubelet/cgroup; nhiều thread chạy song song có thể tiêu thụ quota nhanh hơn một tiến trình đơn luồng.

```mermaid
flowchart LR
    A["Ứng dụng CPU-bound"] --> B["Đòi thời gian CPU"]
    B --> C{"Quota CPU của chu kỳ còn?"}
    C -->|Có| D["Kernel cho thực thi"]
    D --> B
    C -->|Hết| E["Throttling: chờ chu kỳ mới"]
    E --> C
```

Điểm cần nhớ:

- Throttling **có thể xảy ra ngay cả khi node còn CPU rảnh**, do limit của container là quota riêng.
- Throttling thường làm tăng thời gian xử lý request, trễ event loop, chậm batch/GC hoặc làm probe timeout.
- CPU usage gần đúng limit là **tín hiệu nghi ngờ**, chưa phải bằng chứng chắc chắn; cần thêm counter throttling và chỉ số latency.
- Bỏ CPU limit có thể tránh quota throttling của container đó nhưng **không tạo thêm CPU vật lý**, không bảo đảm latency và có thể ảnh hưởng workload khác khi có tranh chấp.
- Với cơ chế CPU Manager/quy tắc phân bổ CPU riêng hoặc hệ điều hành khác, chi tiết thực thi có thể khác; phải xem cấu hình node thật.

### 3.2. CPU request có bảo đảm không throttling không?

Không. Ví dụ container có `requests.cpu: 500m` và `limits.cpu: 500m`. Scheduler đã tính nhu cầu 0,5 CPU, nhưng nếu tiến trình muốn chạy tương đương 1 CPU, nó vẫn có thể chạm CPU limit và bị throttled. Request ảnh hưởng lựa chọn node và mức chia sẻ khi cạnh tranh; **limit quyết định trần CPU theo cơ chế enforcement hiện hành**.

Tương tự, tăng `requests.cpu` nhưng **giữ nguyên `limits.cpu`** không giải quyết hết throttling khi ứng dụng vẫn chạm trần. Ngược lại, tăng limit trên node đã bão hòa cũng không giúp nhiều nếu CPU vật lý không có đủ.

### 3.3. Chỉ số quan trọng

Trong môi trường có Prometheus/cAdvisor hoặc metric collector tương đương, có thể gặp:

| Metric/counter | Ý nghĩa | Điều không được suy ra trực tiếp |
| --- | --- | --- |
| `container_cpu_usage_seconds_total` | Tổng CPU time đã sử dụng | Không tự chứng minh bị throttled |
| `container_cpu_cfs_periods_total` | Số chu kỳ CFS quota được ghi nhận | Không phải số request |
| `container_cpu_cfs_throttled_periods_total` | Số chu kỳ có xảy ra throttling | Không phản ánh trực tiếp phần trăm latency bị ảnh hưởng |
| `container_cpu_cfs_throttled_seconds_total` | Tổng thời gian throttling theo cách cgroup/exporter đếm | Không thể coi một-một là thời gian chờ của một HTTP request |
| `cpu.stat` trong cgroup v2 | Có thể chứa `nr_periods`, `nr_throttled` và `throttled_usec` | Đường dẫn, đơn vị và quyền đọc phụ thuộc cgroup/runtime |

Một biểu thức PromQL **tham khảo**, chỉ chạy nếu môi trường có xuất đủ metric và nhãn tương ứng:

```promql
sum by (pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="compute-lab", container!="", container!="POD"
  }[5m])
)
/
clamp_min(
  sum by (pod, container) (
    rate(container_cpu_cfs_periods_total{
      namespace="compute-lab", container!="", container!="POD"
    }[5m])
  ),
  1e-9
)
```

Tỷ số này cho biết **tỷ lệ chu kỳ có ít nhất một lần bị throttled**, không phải “container bị khóa CPU trong đúng X% thời gian” và không phải mức sử dụng CPU. Các exporter, phiên bản cgroup và labels có thể khác nhau. Phải kiểm tra counter có thật trước khi kết luận giá trị 0 nghĩa là không bị throttling.

## 4. Giới hạn bộ nhớ và cơ chế OOMKilled

Khác CPU limit, **memory limit không chỉ làm tiến trình chạy chậm**. Trên Linux, container runtime thường cấu hình memory cgroup. Nếu nhu cầu bộ nhớ của nhóm tiến trình vượt giới hạn và kernel không thể thu hồi đủ bộ nhớ trong phạm vi đó, kernel có thể kích hoạt **cgroup Out-Of-Memory (OOM)** và kết thúc một hoặc nhiều tiến trình.

Kubernetes có thể hiển thị:

```text
State:          Waiting
  Reason:       CrashLoopBackOff
Last State:     Terminated
  Reason:       OOMKilled
  Exit Code:    137
Restart Count:  4
```

Đây chỉ là **output minh họa** cho container có restart; không phải mọi OOM đều tạo đúng hình thức trên. Container có `restartPolicy: Never` có thể ở trạng thái `Terminated` với `Reason: OOMKilled` mà không có lần restart nào. Khi Container liên tục bị kết thúc và kubelet restart, `CrashLoopBackOff` mô tả việc trì hoãn khởi động lại, không phải nguyên nhân gốc.

### 4.1. Điều gì được tính vào giới hạn memory?

Đừng đánh đồng memory limit với kích thước heap của ứng dụng. Mức sử dụng cgroup có thể bao gồm nhiều loại bộ nhớ như:

- Heap cấp phát bởi tiến trình ứng dụng (ví dụ Java heap hoặc bộ nhớ Python).
- Native/off-heap memory, direct buffer, mmap và thư viện hệ thống.
- Stack của thread, metadata runtime, trình biên dịch/JIT và những bộ đệm khác.
- Page cache và các vùng bộ nhớ được kernel tính vào cgroup; khả năng reclaim tùy loại dữ liệu.
- Mức dùng của tiến trình con trong cùng container/cgroup theo cách runtime quản lý.

Kernel có thể reclaim một phần page cache trước khi cần OOM kill; vì vậy `working set` từ metrics-server/cAdvisor **không phải thước đo hoàn hảo** để khẳng định lần nào sẽ OOM. Cần xem cả memory limit, đường tăng bộ nhớ, loại memory và sự kiện kết thúc thực tế.

### 4.2. Sự khác biệt giữa memory request và limit

Ví dụ:

```yaml
resources:
  requests:
    memory: "256Mi"
  limits:
    memory: "512Mi"
```

Scheduler xét khoảng **256 MiB** nhu cầu bộ nhớ khi chọn node. Trong thực thi, ứng dụng có thể tăng lên hơn request mà không nhất thiết bị kill; **512 MiB** là giới hạn được runtime áp dụng cho container trong cơ chế thông thường. Nếu nhiều container trên node đều dùng cao hơn request, node có thể gặp memory pressure ngay cả khi các Pod được schedule hợp lệ.

Nếu container **không đặt memory limit**, nó có thể tiêu thụ nhiều bộ nhớ hơn nhưng vẫn chịu giới hạn tổng tài nguyên node, giới hạn cấp khác và các cơ chế eviction/OOM. Không đặt memory limit không đồng nghĩa miễn nhiễm với thiếu RAM.

### 4.3. OOMKilled không giống Java `OutOfMemoryError`

Với ứng dụng JVM:

- **`java.lang.OutOfMemoryError: Java heap space`** thường là exception của JVM khi heap không thể đáp ứng cấp phát; ứng dụng có thể log lỗi, tự thoát hoặc tiếp tục chạy tùy cấu hình. Kubernetes **không bắt buộc** ghi `Reason: OOMKilled`.
- **`OOMKilled`** là kết quả kết thúc bởi kernel/giới hạn hệ thống. JVM có thể **không kịp ghi stack trace** trước khi tiến trình bị kill.
- Container có thể OOM vì **native memory, direct buffer, thread stack, metaspace hoặc page cache**, ngay cả khi heap chưa đạt `-Xmx`.
- Một lỗi memory leak trong ứng dụng thường biểu hiện bộ nhớ tăng theo thời gian; giới hạn quá thấp biểu hiện kill ngay cả khi tải bình thường. Hai vấn đề cần xử lý khác nhau.

Không sửa OOMKilled bằng cách tăng `-Xmx` đến đúng `limits.memory`: như vậy không còn chỗ cho bộ nhớ ngoài heap và runtime, có thể làm tình hình tệ hơn.

## 5. Phân biệt OOMKilled, exit code 137, Evicted và probe failure

Một container dừng không tự động nghĩa là thiếu RAM. **Phải đọc `reason`, Events và diễn biến tài nguyên cùng lúc.**

| Tín hiệu | Cơ chế thường liên quan | Lưu ý điều tra |
| --- | --- | --- |
| `Terminated.reason: OOMKilled` | Kernel/runtime ghi nhận tiến trình bị kill vì OOM | Đối chiếu `limits.memory`, memory metrics và sự kiện node |
| `exitCode: 137` | Tiến trình nhận `SIGKILL` (128 + 9) | **Không đủ để kết luận OOM**: có thể bị kill sau khi hết grace period hoặc vì lý do khác |
| `Pod.status.reason: Evicted` | Kubelet quyết định eviction Pod do node pressure | Xem `describe pod`, node Conditions/Events, memory/disk/PID pressure |
| `CrashLoopBackOff` | Kubelet đang backoff vì container chết/restart nhiều lần | Cần xem `lastState.terminated.reason`, logs và Events |
| `Liveness probe failed` rồi container restart | Kubelet kết thúc container vì liveness | Có thể do ứng dụng treo, CPU throttling/timeout hoặc cấu hình probe sai; không mặc định OOM |
| `Error` / exit code khác | Tiến trình tự thoát hoặc runtime báo lỗi | Xem logs, entrypoint, dependency, quyền và cấu hình |
| `ContainerCreating`/`Pending` | Chưa chạy thành công | Xem scheduling, image pull, volume, admission; chưa thể kết luận OOM ứng dụng |

### 5.1. Container OOM so với node OOM

**Container/cgroup OOM:** nhu cầu bộ nhớ vượt giới hạn cgroup; kernel có thể kill tiến trình thuộc cgroup dù node còn free memory. Đây là tình huống phổ biến với `limits.memory` quá thấp.

**Node memory pressure:** nhiều tiến trình/Pod cùng dùng RAM, kubelet có thể bắt đầu eviction Pod để giải phóng tài nguyên. Nếu node OOM xảy ra trước khi eviction đủ hiệu quả, kernel có thể kill tiến trình theo cơ chế node OOM. Kết quả trên Pod có thể không giống một lần OOM trong cgroup.

```mermaid
flowchart TD
    A["Container/Pod gặp vấn đề"] --> B{"Tiến trình còn chạy?"}
    B -->|Có nhưng chậm| C["Kiểm tra CPU throttling, latency, node CPU contention"]
    B -->|Không| D{"Container terminated reason?"}
    D -->|OOMKilled| E["Kiểm tra memory limit, cgroup, tăng bộ nhớ"]
    D -->|Error / exit 137 khác| F["Kiểm tra SIGTERM/SIGKILL, probes, log, rollout"]
    D -->|Pod Evicted| G["Kiểm tra MemoryPressure/DiskPressure, kubelet eviction"]
    E --> H["Xử lý đúng nguyên nhân và thử lại"]
    F --> H
    G --> H
```

### 5.2. QoS và eviction

Pod được phân loại QoS `Guaranteed`, `Burstable` hoặc `BestEffort` dựa trên requests/limits CPU và memory theo quy tắc Kubernetes:

- **Guaranteed:** mọi container liên quan có CPU/memory requests và limits phù hợp, mỗi request bằng limit theo tiêu chí QoS.
- **Burstable:** có một số yêu cầu/giới hạn nhưng không đạt Guaranteed.
- **BestEffort:** không khai báo requests/limits CPU và memory tương ứng.

QoS ảnh hưởng cách kubelet/kernel xử lý thiếu tài nguyên, nhưng **không có nghĩa Guaranteed không thể bị OOM kill** khi vượt memory limit của chính nó. Pod Priority và lượng dùng so với requests cũng có thể liên quan đến thứ tự eviction. Trên node quá tải, chỉ thay QoS mà không xử lý nguyên nhân tăng bộ nhớ không phải giải pháp.

## 6. Quan sát: từ kubectl đến metrics và cgroup

### 6.1. Trước tiên kiểm tra context, Pod và container thật

Trên môi trường bạn được phép quản trị, thay `LAB_CONTEXT`/`compute-lab` hoặc tên Pod tương ứng:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT -n compute-lab get pods -o wide
kubectl --context LAB_CONTEXT -n compute-lab describe pod memory-oom
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom -o yaml
kubectl --context LAB_CONTEXT -n compute-lab get events --sort-by=.metadata.creationTimestamp
```

Lệnh `describe pod` cho biết requests/limits, lịch sử container `Last State`, restart count, scheduler/node và Events. `get pod -o yaml` có các trường trạng thái chính xác nhưng cũng có thể chứa metadata/env nhạy cảm nếu manifest production viết sai; **rà soát trước khi gửi output cho người khác**.

### 6.2. Trích trạng thái termination bằng JSONPath

Với Pod chỉ có **một** container như ví dụ lab:

```bash
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom -o jsonpath='{.status.containerStatuses[0].state.terminated.reason}{" exitCode="}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom -o jsonpath='{.status.containerStatuses[0].restartCount}{"\n"}'
```

Nếu container đang chạy trở lại, `.state.terminated` có thể không tồn tại; hãy xem `.lastState.terminated.reason`. Với nhiều container, không giả định `[0]` luôn là container ứng dụng cần kiểm tra: lấy đúng container theo tên và đối chiếu `containerStatuses[].name`.

Để xem logs:

```bash
kubectl --context LAB_CONTEXT -n compute-lab logs pod/memory-oom -c allocator --tail=80
kubectl --context LAB_CONTEXT -n compute-lab logs pod/memory-oom -c allocator --previous --tail=80
```

`--previous` chỉ có ý nghĩa khi Pod đang giữ log của **lần chạy container trước**; nếu không có restart, lệnh có thể báo lỗi. Một kernel OOM kill có thể ngắt tiến trình ngay, nên log ứng dụng không nhất thiết có lời giải rõ ràng.

### 6.3. `kubectl top` hữu ích nhưng không đủ

```bash
kubectl --context LAB_CONTEXT -n compute-lab top pod --containers
kubectl --context LAB_CONTEXT top nodes
```

`kubectl top` cần Metrics API/metrics-server và phản ánh mức dùng ở thời điểm lấy mẫu; **không trực tiếp cung cấp CFS throttling counter hay giá trị memory peak đúng lúc OOM**. Nếu cluster báo `Metrics API not available`, đây là thiếu công cụ thu thập metric, không phải bằng chứng Pod khỏe hoặc lỗi.

Nên đối chiếu:

- CPU usage (cores/millicores) và **throttled periods/time** theo chiều thời gian.
- Memory working set/usage, đường tăng trước OOM, container limit và lần restart.
- Latency p95/p99, timeout rate, throughput và garbage collection của ứng dụng.
- Node `Allocatable`, `MemoryPressure`, `DiskPressure`, số Pod cùng node và Pod mới được schedule.

Các nguồn Prometheus có thể dùng metric `container_memory_working_set_bytes`, `container_memory_usage_bytes`, `container_cpu_usage_seconds_total` và metric terminated reason từ kube-state-metrics. Tên, label và mức sẵn có khác nhau theo môi trường; không giả định mọi cluster đã triển khai Prometheus.

### 6.4. Đọc cgroup khi được phép

Trên node Linux/cgroup v2, một số container có thể xem thông tin như:

```bash
kubectl --context LAB_CONTEXT -n compute-lab exec pod/cpu-bound -c worker -- cat /sys/fs/cgroup/cpu.stat
```

Các trường có thể là `nr_periods`, `nr_throttled`, `throttled_usec`. Nếu node dùng cgroup v1, một số môi trường đặt counter ở:

```bash
kubectl --context LAB_CONTEXT -n compute-lab exec pod/cpu-bound -c worker -- cat /sys/fs/cgroup/cpu/cpu.stat
```

Đường dẫn và quyền đọc **không được bảo đảm giống nhau** giữa runtime, phiên bản kernel và chính sách container. Không yêu cầu `privileged` hay mount cgroup host chỉ để lấy dữ liệu lab; dùng metrics sẵn có nếu đường dẫn không truy cập được.

Trong cgroup v2, memory `memory.current`, `memory.max` và `memory.events` có thể giúp phân biệt mức sử dụng, limit và bộ đếm `oom_kill`; nhưng quyền đọc và cách runtime mount cgroup cũng phụ thuộc môi trường. Dùng cho điều tra có kiểm soát, không suy kết luận chỉ từ một snapshot.

## 7. Sửa nguồn gây throttling và OOMKilled như thế nào?

### 7.1. Khi CPU throttling cao

1. **Kiểm chứng throttling thật:** tỷ lệ throttled periods, CPU usage gần limit, latency và thời điểm request/GC bị chậm.
2. **Đo nhu cầu CPU:** phân biệt burst ngắn hợp lệ với vòng lặp CPU vô hạn, thuật toán không tối ưu, số thread quá cao hoặc tải mới.
3. **Đánh giá limit:** nếu node có headroom và SLO cho phép, tăng CPU limit hoặc đánh giá không đặt CPU limit theo chính sách tổ chức; vẫn đặt requests hợp lý.
4. **Đánh giá request/scheduling:** nếu node bão hòa, tăng limit không giải quyết thiếu CPU thực. Cần điều chỉnh requests, phân phối Pod, node capacity hoặc autoscaling.
5. **Giám sát sau thay đổi:** kiểm tra latency, throttling, throughput, CPU cost và tác động đến Pod cùng node.

Không mặc định rằng tỷ lệ throttle cao luôn làm SLO xấu. Một Pod xử lý batch không nhạy latency có thể chấp nhận giới hạn CPU thấp; ngược lại API tương tác cần headroom cho burst ngắn. Dùng số liệu nghiệp vụ để quyết định.

### 7.2. Khi container OOMKilled

1. **Xác minh reason:** `OOMKilled` trong containerStatuses hoặc cgroup/node evidence; không chỉ nhìn exit 137.
2. **Xem giới hạn hiện tại:** memory limit là bao nhiêu, memory request có quá thấp, có `LimitRange` hoặc admission thay đổi cấu hình không?
3. **Xem đường tăng memory:** tăng đều theo thời gian gợi ý leak/caching không kiểm soát; spike theo request/concurrency gợi ý burst/đọc file lớn.
4. **Phân tích từng lớp bộ nhớ:** heap, native, direct buffers, page cache, số thread, allocator, sidecar, bộ nhớ init/startup.
5. **Sửa code và cấu hình:** giới hạn queue/buffer, giảm concurrency, streaming thay vì load cả file, sửa leak, tối ưu GC/heap và thay limit nếu thực sự cần.
6. **Đối chiếu node:** đủ RAM cho số replica mới, không làm node vào MemoryPressure và ảnh hưởng workload khác.
7. **Rollout có kiểm soát:** cập nhật manifest/Helm/GitOps, theo dõi restart count, peak memory, p99 latency, application errors và chi phí.

Tăng `limits.memory` có thể giúp một container vốn thiếu headroom nhưng cũng có thể làm **nhiều Pod cùng node vượt khả năng node**. Nếu leak chưa được sửa, limit lớn hơn chỉ trì hoãn lần OOM.

### 7.3. Với ứng dụng Java

Ví dụ **trích đoạn container spec** của một API Java có memory limit 1 GiB:

```yaml
containers:
  - name: api
    image: your-registry/java-api:1.0.0
    env:
      - name: JAVA_TOOL_OPTIONS
        value: "-XX:MaxRAMPercentage=60.0"
    resources:
      requests:
        cpu: "250m"
        memory: "512Mi"
      limits:
        cpu: "1000m"
        memory: "1Gi"
    ports:
      - name: http
        containerPort: 8080
    startupProbe:
      httpGet:
        path: /health/startup
        port: http
      periodSeconds: 5
      failureThreshold: 24
    readinessProbe:
      httpGet:
        path: /health/ready
        port: http
      periodSeconds: 5
    livenessProbe:
      httpGet:
        path: /health/live
        port: http
      periodSeconds: 10
```

Đoạn này **không phải manifest chạy độc lập**; image và endpoint chỉ là ví dụ, phải tồn tại trong ứng dụng thật. Với JVM hiện đại có nhận biết giới hạn container, `MaxRAMPercentage=60.0` đặt trần heap theo tỷ lệ RAM mà JVM nhận diện, để lại phần ngân sách cho metaspace, thread stacks, direct buffers, JIT và native memory. Đây **không phải quy tắc tối ưu cho mọi Java service**: phải đo profile và kiểm tra phiên bản JDK, cgroup support, `-Xmx` được đặt nơi khác hay chưa, số thread và cách container runtime báo memory limit.

Nếu xuất hiện `java.lang.OutOfMemoryError`, kiểm tra log JVM và loại OOME; nếu xuất hiện `OOMKilled` không có stack trace, phân tích cgroup/container memory. Heap dump có thể chứa dữ liệu nhạy cảm và rất lớn, cần storage, quyền truy cập và chính sách lưu giữ phù hợp; không tạo heap dump vào filesystem tạm đang gần đầy chỉ để debug.

### 7.4. Liên hệ HPA và probe

HPA sử dụng utilization theo CPU thông thường tính tương đối với **CPU requests**, không phải CPU limits. Nếu request đặt quá nhỏ, percentage có thể rất cao dù container chưa tiêu thụ nhiều CPU tuyệt đối; nếu đặt request không đại diện nhu cầu, kết quả scale cũng dễ sai. HPA không tự làm CPU limit của từng container tăng, và scale nhiều replica không khắc phục leak/limit memory của mỗi replica.

CPU throttling có thể làm **liveness/readiness timeout**. Nếu liveness giết container vì timeout lặp lại, Pod có thể restart dù container **không OOM**. Khi đó không chỉ tăng `failureThreshold` hoặc tắt probe; cần kiểm tra CPU quota, CPU contention, handler probe, startup delay và khả năng ứng dụng thực sự phục vụ request.

## 8. Lab an toàn: nhìn thấy CPU throttling và OOMKilled có kiểm soát

Lab này cố ý tạo **hai biểu hiện tài nguyên**:

1. Pod `cpu-bound` chạy một vòng lặp CPU-bound với `limits.cpu: 100m`, giúp quan sát CPU quota/throttling.
2. Pod `memory-oom` cấp phát dần bộ nhớ đến khi vượt `limits.memory: 64Mi` để quan sát `OOMKilled`. Pod có `restartPolicy: Never` và `activeDeadlineSeconds`, tránh restart vô hạn.

**Chỉ dùng kind/minikube hoặc cluster thử nghiệm riêng**. Không chạy trên production, node chia sẻ với workload thật hay nơi có dữ liệu nhạy cảm. Giới hạn tài nguyên của manifest ngăn lab sử dụng CPU/RAM không kiểm soát trên node trong môi trường Kubernetes Linux thông thường. Các giá trị thấp chỉ dành cho thực hành.

### 8.1. Xác minh context và namespace

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace compute-lab
```

Thay `LAB_CONTEXT` bằng context thật sau khi kiểm tra. Nếu namespace `compute-lab` đã tồn tại với tài nguyên của người khác, chọn tên riêng và thay nhất quán trong manifest/lệnh. Không xóa namespace đang được chia sẻ chỉ vì muốn dùng tên lab.

### 8.2. Tạo Pod giới hạn CPU

Lưu nội dung sau thành `compute-cpu-demo.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: compute-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Pod
metadata:
  name: cpu-bound
  namespace: compute-lab
  labels:
    app: cpu-bound
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 300
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "CPU-bound test started (max 5 minutes)"
          while :; do :; done
      resources:
        requests:
          cpu: "25m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "32Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Pod chỉ chạy shell built-in loop, không ghi file và không cần token API hay đặc quyền host. `activeDeadlineSeconds: 300` giới hạn thời gian tồn tại hoạt động của Pod; sau khoảng 5 phút Pod có thể chuyển Failed do deadline. Nếu muốn lặp lại sau khi nó kết thúc, **tạo một Pod lab mới có chủ đích**, không đổi policy hoặc ép restart container trên cluster dùng chung.

Áp dụng và quan sát:

```bash
kubectl --context LAB_CONTEXT apply -f compute-cpu-demo.yaml
kubectl --context LAB_CONTEXT -n compute-lab get pod cpu-bound -o wide
kubectl --context LAB_CONTEXT -n compute-lab describe pod cpu-bound
kubectl --context LAB_CONTEXT -n compute-lab top pod cpu-bound --containers
```

Lệnh `top` chỉ hoạt động khi có Metrics API. Khi Pod CPU-bound đang chạy, mức dùng CPU có thể tiến gần `100m`; **chỉ nhìn giá trị này chưa thể xác nhận throttling**. Nếu cgroup được mount cho phép đọc, chạy hai lần cách nhau một khoảng ngắn:

```bash
kubectl --context LAB_CONTEXT -n compute-lab exec pod/cpu-bound -c worker -- cat /sys/fs/cgroup/cpu.stat
```

Trên cgroup v2, `nr_throttled` và `throttled_usec` có thể tăng trong lúc shell cố dùng quá quota. Nếu đường dẫn không tồn tại, xem lựa chọn cgroup v1 ở mục 6.4 hoặc dùng metric exporter của cluster; **không cấp quyền privileged** để ép xem số liệu. Với node thực tế sử dụng quota enforcement khác nhau, mức tăng counter không được đảm bảo giống nhau.

### 8.3. Chủ động tạo một OOM trong memory limit rất nhỏ

**Bước này có chủ đích làm tiến trình bị kernel kill.** Chỉ chạy khi bạn đang ở cluster lab và đã hiểu rằng Pod `memory-oom` sẽ **không phục vụ công việc hữu ích**. Tạo file `compute-oom-demo.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: memory-oom
  namespace: compute-lab
  labels:
    app: memory-oom
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 300
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: allocator
      image: python:3.12-alpine
      command: ["python", "-u", "-c"]
      args:
        - |
          import time
          blocks = []
          print("Bounded memory test started")
          while True:
              blocks.append(bytearray(b"x" * (4 * 1024 * 1024)))
              print("Allocated another block")
              time.sleep(0.2)
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "64Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Trong container, Python giữ các mảng byte 4 MiB trong danh sách, nên nhu cầu bộ nhớ tăng có chủ đích. Khi vượt giới hạn cgroup **64 MiB**, kernel thường kết thúc tiến trình và trạng thái container được ghi nhận `OOMKilled`. `restartPolicy: Never` tránh tạo vòng lặp cấp phát–OOM–restart; `activeDeadlineSeconds` là giới hạn thời gian bổ sung. Đây là bài thực nghiệm **trên Linux/cgroup có enforcement memory limit**; ở runtime hoặc cluster cấu hình khác, quan sát có thể khác.

```bash
kubectl --context LAB_CONTEXT apply -f compute-oom-demo.yaml
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom --watch
```

Nhấn `Ctrl+C` để kết thúc **lệnh watch**, không phải để kết thúc Pod. Chờ tới khi container dừng rồi xem:

```bash
kubectl --context LAB_CONTEXT -n compute-lab describe pod memory-oom
kubectl --context LAB_CONTEXT -n compute-lab get pod memory-oom -o jsonpath='{.status.containerStatuses[0].state.terminated.reason}{" exitCode="}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
kubectl --context LAB_CONTEXT -n compute-lab logs pod/memory-oom -c allocator --tail=30
kubectl --context LAB_CONTEXT -n compute-lab get events --sort-by=.metadata.creationTimestamp
```

Kỳ vọng `reason=OOMKilled` và thường `exitCode=137`. Nếu chỉ thấy `Pending`/`ImagePullBackOff`, trước tiên xử lý image/scheduling, **không kết luận đã OOM**. Nếu `activeDeadlineSeconds` hết trước khi container cấp phát đủ, Pod có thể ghi `DeadlineExceeded` thay vì `OOMKilled`; xem lại trạng thái và node. `kubectl top` có thể không bắt kịp đỉnh memory vì tiến trình bị kill nhanh.

### 8.4. So sánh dấu hiệu hai Pod

| Điều bạn quan sát | `cpu-bound` | `memory-oom` |
| --- | --- | --- |
| Cấu hình chính | CPU limit `100m` | Memory limit `64Mi` |
| Hành vi chủ đích | Tiến trình liên tục đòi CPU | Tiến trình cấp phát RAM tăng dần |
| Tác động thường gặp | Chạy chậm vì throttling, vẫn Running | Container bị kernel kill khi vượt limit |
| Trạng thái Pod | Có thể Running đến khi hết active deadline | Thường Failed với container `OOMKilled` |
| Chỉ số xác nhận | CFS throttling counters / CPU latency | Container terminated reason, memory limit/cgroup evidence |
| Cách xử lý trong ứng dụng thật | Đo CPU usage/latency, chỉnh limit/capacity/code | Phân tích memory usage, heap/native/queues/leak, chỉnh limit nếu phù hợp |

**Đừng rút kết luận “tăng hết limits là tốt nhất”.** CPU limit cao hơn có thể làm giảm throttling trên node rảnh nhưng tăng cạnh tranh trên node bận; memory limit lớn hơn có thể dời OOM từ container lên node nếu scheduler/request không phản ánh nhu cầu mới.

### 8.5. Cleanup

Chỉ xóa namespace nếu `compute-lab` **do bạn tạo và không chứa workload của người khác**:

```bash
kubectl --context LAB_CONTEXT get namespace compute-lab
kubectl --context LAB_CONTEXT -n compute-lab get pods -o wide
kubectl --context LAB_CONTEXT delete namespace compute-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/compute-lab --timeout=120s
```

Nếu namespace được dùng chung, chỉ xóa **hai Pod `cpu-bound` và `memory-oom`** của lab sau khi kiểm tra chủ sở hữu. Lab không tạo PVC, Secret hoặc resource cloud; các file YAML trên máy local không bị xóa bởi lệnh trên.

## 9. Runbook xử lý Pod chậm hoặc liên tục restart

### 9.1. Câu hỏi đầu tiên: chậm hay bị kill?

| Triệu chứng | Ưu tiên kiểm tra | Hướng phân tích |
| --- | --- | --- |
| Pod Running nhưng p99 latency tăng | CPU usage/limits/throttling, thread/GC, saturation của node | Tìm quota bottleneck hoặc ứng dụng CPU-bound |
| CPU usage gần limit trong thời gian dài | Throttled periods/time và latency, số request | Không suy CPU usage cao = luôn bị throttling |
| Memory tăng dần rồi container `OOMKilled` | Limit, working set, native/heap/cache, số thread, logs trước kill | Kiểm tra leak, buffer hoặc sizing thiếu |
| `CrashLoopBackOff` có `Last State: OOMKilled` | Memory limit và mức dùng của phiên trước | Sửa nguyên nhân tăng bộ nhớ, không chỉ restart |
| `CrashLoopBackOff` nhưng `Last State: Error` | Entry point, exception, config, liveness, probes | Không mặc định OOM |
| Exit code `137`, reason không phải OOMKilled | Grace period, force kill, node/kubelet Events | Kết luận từ reason và Events, không từ mã 137 đơn lẻ |
| Pod `Evicted` | Node MemoryPressure/DiskPressure/PIDPressure | Kiểm tra node và requests/priority, không chỉ limit của Pod |
| Deployment rollout dừng vì Pod không Ready | CPU throttling ảnh hưởng startup/probe, OOM hoặc image/config | `describe deployment`, Pod status, probe Events |
| Nhiều Pod cùng node chậm | Node CPU saturation, resource contention, daemon overhead | `top node`, `describe node`, placement và HPA/Cluster Autoscaler |

### 9.2. Lệnh thu thập bằng chứng, ít tác động

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n compute-lab get pods -o wide
kubectl --context LAB_CONTEXT -n compute-lab describe pod TEN_POD
kubectl --context LAB_CONTEXT -n compute-lab get pod TEN_POD -o yaml
kubectl --context LAB_CONTEXT -n compute-lab get events --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n compute-lab top pod --containers
kubectl --context LAB_CONTEXT top nodes
```

`TEN_POD` là placeholder cần thay bằng Pod thật. Không chạy `kubectl exec`/debug vào ứng dụng production nếu chưa có quyền và lý do; những thao tác đó có thể tăng tải hoặc làm lộ môi trường tiến trình. Nếu không có Metrics API, ghi nhận sự thiếu hụt và dùng Prometheus/log/Events hiện có.

### 9.3. Đánh giá trước khi tăng requests hoặc limits

1. Kiểm tra controller đang quản lý Pod: Deployment, StatefulSet, DaemonSet, Job hay Pod độc lập. **Đừng chỉ sửa Pod đang chạy** nếu controller sẽ thay thế và ghi đè cấu hình.
2. Kiểm tra `LimitRange`/`ResourceQuota` trong namespace và requests/limits của tất cả container, kể cả sidecar.
3. Kiểm tra node allocatable, affinity/taints và số lượng Pod đang chạy; tăng request có thể khiến Pod mới `Pending`.
4. Với CPU, tính toán peak/burst và thử trên nhóm nhỏ; với memory, kiểm chứng peak, GC và dữ liệu cấp phát thực tế.
5. Cập nhật **nguồn trạng thái mong muốn** (GitOps/Helm/manifests theo quy trình), review rồi rollout có kiểm soát.
6. Theo dõi kết quả thực: thước đo ứng dụng, throttling, OOM/restart, node pressure và tác động tới workload khác.

Trên cluster thật, việc **xóa Pod hàng loạt để reset trạng thái** không khắc phục nguyên nhân; sau khi controller tạo lại Pod, lỗi tài nguyên thường tái diễn nếu manifest/cấu hình giữ nguyên.

## 10. Các sai lầm cần tránh

### 10.1. “Container dùng 100m CPU, vậy đã bị throttling?”

Không chắc. `100m` từ `kubectl top` là giá trị usage trung bình trong khoảng đo; muốn kết luận bị throttled cần biết CPU limit và counter throttling. Có thể tiến trình chỉ cần 100m và không cố đòi thêm CPU.

### 10.2. “Memory request 256Mi nghĩa là container không bao giờ dùng hơn 256Mi?”

Không. Request dùng để scheduling và liên quan eviction. Nếu limit 1Gi, container có thể dùng trên 256Mi mà chưa vượt giới hạn, nhưng cần kiểm soát tổng nhu cầu của Pod/node.

### 10.3. “OOMKilled luôn đồng nghĩa code có memory leak?”

Không. Memory limit quá thấp, traffic spike, tải tập dữ liệu lớn, nhiều thread, native memory, cache hoặc giai đoạn startup đều có thể gây OOM. Memory leak là một **khả năng**, phải xác minh qua profile/metrics.

### 10.4. “Exit code 137 chứng minh container bị OOM?”

Không. 137 thường biểu thị `SIGKILL`; tiến trình có thể bị kết thúc do hết grace period, thao tác vận hành hoặc lý do khác. Xem `Reason`, `Last State` và Events.

### 10.5. “Đặt limits CPU thật cao sẽ tăng throughput ở mọi nơi?”

Không. Trên node đã bão hòa, tăng limit không thêm core vật lý và có thể làm Pod khác chậm hơn. Cần kết hợp request, capacity, HPA, scheduling và tối ưu ứng dụng.

### 10.6. “JVM heap nhỏ hơn memory limit nên chắc chắn không OOMKilled?”

Không. Memory còn bao gồm direct buffers, metaspace, thread stack, native allocations, JIT, memory mapping và page cache được tính theo cgroup.

### 10.7. “Pod Guaranteed không thể bị OOM?”

Không. QoS ảnh hưởng cách xử lý thiếu tài nguyên; container vẫn có thể bị kill khi vượt memory limit của mình.

### 10.8. “HPA sẽ tự giải quyết mọi OOMKilled?”

Không. Scale replica có thể giảm tải mỗi Pod trong một số ứng dụng nhưng không sửa memory leak, cấu hình JVM sai hoặc limit quá thấp khi startup. HPA dùng metric theo request và còn phụ thuộc readiness, metrics API, giới hạn số replica và capacity node.

### 10.9. “Tăng liveness timeout để che Pod chậm là đủ?”

Không. Probe có thể phản ánh triệu chứng CPU throttling hoặc GC pause. Nếu tăng timeout mà không xử lý nguyên nhân, ứng dụng vẫn có latency xấu hoặc OOM.

### 10.10. “Có thể dùng biểu đồ memory working set duy nhất để khẳng định chính xác vì sao OOM?”

Không. Metrics có chu kỳ lấy mẫu, working set là phép đo xấp xỉ; cgroup có nhiều loại memory. Cần đối chiếu limit, status reason, cgroup events, log/runtime và nguồn tăng bộ nhớ.

## 11. Câu hỏi tự kiểm tra và tổng kết

1. **Container có `requests.cpu=250m`, `limits.cpu=500m` và muốn dùng liên tục 1 CPU.** Điều gì có thể xảy ra? CPU quota có thể khiến nó bị throttled vì nhu cầu lớn hơn limit, dù scheduler đã cấp trọng số theo request.
2. **Tại sao CPU limit có thể gây latency tăng ngay cả khi node còn rảnh?** Vì quota thuộc container/cgroup, không chỉ phụ thuộc tổng CPU rảnh trên node.
3. **Container có `requests.memory=128Mi` và `limits.memory=256Mi`, dùng 200Mi.** Có bắt buộc OOMKilled không? Không; mức dùng chưa vượt limit (giả sử các điều kiện khác bình thường). Request không phải hard cap.
4. **`kubectl describe pod` ghi `OOMKilled` nhưng log JVM không có `OutOfMemoryError`.** Có mâu thuẫn không? Không; kernel có thể kill tiến trình trước khi JVM log được exception.
5. **Pod `Evicted` có đồng nghĩa container vượt `limits.memory` không?** Không. Cần kiểm tra node pressure và lý do eviction.
6. **Mã thoát 137 có đủ để xác định cgroup OOM không?** Không; cần `terminated.reason` và chứng cứ khác.
7. **Metric nào phù hợp nhất để tìm CPU throttling?** Tỷ lệ throttled periods hoặc counter throttling từ cgroup/cAdvisor, đối chiếu CPU usage và latency.
8. **Tại sao Java service có heap 600Mi vẫn có thể OOM trong limit 768Mi?** Vì có bộ nhớ off-heap, thread stack, metaspace và phần khác ngoài heap.
9. **Tăng memory limit cho mọi replica có thể tạo rủi ro gì?** Tổng RAM dùng có thể vượt headroom node, gây memory pressure/eviction hoặc dời vấn đề sang node.
10. **Pod dùng CPU limit 100m nhưng `kubectl top` báo CPU 90m. Có thể kết luận không throttling?** Không. Usage trung bình không thay cho counter và thời điểm burst.
11. **HPA CPU target utilization thường dựa trên request hay limit?** Thường dựa trên CPU request của container/Pod theo cấu hình metric, không phải CPU limit.
12. **Khi OOMKilled xảy ra liên tục, cách sửa nào bền vững?** Xác minh nguồn tăng memory, profile ứng dụng, chọn requests/limits theo số đo, kiểm tra node capacity và rollout từ nguồn trạng thái mong muốn.

### Ghi nhớ

- **CPU request ≠ CPU limit:** request phục vụ scheduling/chia sẻ; limit có thể tạo quota throttling dù node còn rảnh.
- **Memory request ≠ giới hạn RAM:** vượt memory limit có thể gây cgroup OOM và `OOMKilled`; request thấp ảnh hưởng scheduling/eviction.
- **`OOMKilled`, `Evicted` và exit `137` là ba dấu hiệu khác nhau:** dùng `Reason`, Events, logs và node conditions để phân biệt.
- **`kubectl top` không đủ để chẩn đoán một mình:** cần throttling counters, memory trends, containerStatuses và metrics ứng dụng.
- **JVM có nhiều vùng memory ngoài heap**; đặt `-Xmx`/`MaxRAMPercentage` phải chừa headroom và đo thực tế.
- **Tăng limits không tự giải quyết leak hoặc node thiếu tài nguyên**, và HPA không thay thế profiling.
- **Chạy thử nghiệm OOM chỉ trong cluster lab có giới hạn**, không xóa Pod/system agent của cluster sản xuất để thử.

Khi xử lý sự cố tài nguyên Kubernetes, hãy bắt đầu bằng ba câu hỏi: **container đang chờ CPU, bị kernel kill vì bộ nhớ hay bị kubelet loại do node pressure?** Câu trả lời xác định bạn nên điều chỉnh quota, sửa cách cấp phát bộ nhớ, hay cải thiện scheduling và khả năng cấp tài nguyên ở cấp cluster.
