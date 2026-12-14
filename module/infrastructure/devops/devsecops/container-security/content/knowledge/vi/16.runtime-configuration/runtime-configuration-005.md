# Giới hạn CPU, bộ nhớ, số tiến trình và tài nguyên đĩa

Một container có image đã được quét lỗ hổng, chạy non-root và không có Linux capabilities nguy hiểm vẫn có thể gây **từ chối dịch vụ (DoS)** nếu một vòng lặp tiêu thụ hết CPU, rò bộ nhớ, liên tục tạo tiến trình hoặc ghi log cho đến khi đĩa trên node cạn chỗ. Trong môi trường nhiều workload dùng chung một host hoặc một Kubernetes node, tác động có thể vượt ra ngoài chính container gây lỗi: ứng dụng khác bị đói tài nguyên, Pod bị evict, kubelet gặp áp lực hoặc dịch vụ mất khả năng phản hồi.

Trong chương **Cấu hình runtime** của module **DEVSECOPS_CONTAINER_SECURITY**, bài học này hướng dẫn thiết lập và xác minh **giới hạn CPU, bộ nhớ, số tiến trình và tài nguyên đĩa** tại các tầng Linux cgroups, Docker/Compose và Kubernetes. Đây là một phần của phòng thủ container xuyên suốt từ build, registry, SBOM và xử lý CVE đến giới hạn đặc quyền Linux, secrets, chính sách Pod, giám sát runtime và ứng phó sự cố. Giới hạn tài nguyên giúp cô lập tác động của bug, traffic bất thường và hành vi không được mong đợi; **nó không thay thế bản vá, authorization, chính sách mạng hay kế hoạch năng lực hạ tầng**.

> **Nguyên tắc cốt lõi:** Hãy xác định **đơn vị tài nguyên**, **phạm vi áp giới hạn**, **điều kiện phát sinh áp lực**, **phản ứng của kernel/runtime** và **cách quan sát việc giới hạn có thật sự được thực thi**. Không đánh đồng Kubernetes `requests` với `limits`, không coi giới hạn CPU như bảo đảm latency, không coi `emptyDir.sizeLimit` là quota cho mọi filesystem và không cho rằng giới hạn bộ nhớ làm ứng dụng tránh được OOM.

Các tên image/namespace/cluster, số liệu và kết quả lệnh trong bài là **minh họa**, không phải trạng thái hệ thống thật. Chỉ thử nghiệm trên lab/namespace được cấp phép. Không chạy fork bomb, công cụ cố tình làm đầy đĩa, tải CPU không kiểm soát hoặc thử phá node dùng chung. Các lệnh đo hoặc tạo tải có giới hạn phải được người quản trị môi trường thực hành chấp thuận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Linux cgroups v1/v2** quản lý CPU, memory, PIDs và I/O; phân biệt kernel enforcement với Docker/Kubernetes API.
2. Hiểu khác nhau giữa **CPU quota**, CPU weight/shares, CPU affinity/cpuset và đo CPU throttling; chọn giá trị phù hợp workload.
3. Cấu hình memory hard limit, request/soft hints và swap theo runtime; phân tích `OOMKilled`, kernel OOM, QoS và memory pressure.
4. Giới hạn **số tasks/threads** bằng PIDs controller, biết vì sao `pids.max` không phải giới hạn số kết nối hay process PID 1.
5. Phân biệt **ephemeral-storage**, writable image layer, container logs, `emptyDir`, `tmpfs`, PVC và host filesystem; thiết kế giới hạn mà không gây đầy node.
6. Viết cấu hình Docker CLI/Compose và Kubernetes Pod/Deployment có `requests`/`limits` được giải thích đầy đủ.
7. Chẩn đoán CPU throttling, memory OOM, PID exhaustion, disk pressure, `Evicted` và `ImagePullBackOff` bằng bằng chứng có thời điểm.
8. Phân tích trade-off giữa **khả dụng, hiệu năng, chi phí và mức giảm thiểu DoS**; tránh gắn hạn mức tùy tiện khiến dịch vụ ngừng hoạt động.
9. Thực hiện lab quan sát an toàn, tính capacity và thiết kế alert/runbook cho production.

## 1. Vì sao giới hạn tài nguyên là kiểm soát bảo mật?

### 1.1. Bề mặt tấn công “resource exhaustion”

Một attacker không nhất thiết cần đặc quyền root để làm dịch vụ mất khả dụng. Nếu một API xử lý đầu vào có độ phức tạp thuật toán cao, một job giải nén file không giới hạn kích thước hay một logging loop chạy không dừng, ứng dụng có thể dùng tài nguyên nhiều hơn dự kiến.

| Tài nguyên | Tình huống | Hậu quả trong container | Hậu quả vượt container |
| --- | --- | --- | --- |
| **CPU** | Hàm xử lý payload tốn CPU, infinite loop | Latency cao, request timeout, throttling | Tranh CPU của workloads khác nếu scheduling/isolation không phù hợp |
| **Memory** | Unbounded cache, memory leak, dữ liệu đầu vào quá lớn | OOM kill, restart, crash loop | Node memory pressure, evictions hoặc ảnh hưởng system services |
| **PIDs/tasks** | Fork/thread không giới hạn, thread pool tăng vô hạn | Không tạo được tiến trình/thread mới | Đe dọa process availability của node khi thiếu giới hạn |
| **Ephemeral disk** | Log storm, thư mục tạm/ghi file lớn | Container/Pod bị evict hoặc ghi lỗi | Node disk/inode pressure, ảnh hưởng kubelet/container runtime |
| **I/O throughput/IOPS** | Worker đọc/ghi dữ liệu liên tục | Request/job backlog | Tắc nghẽn storage dùng chung và tăng latency |

**Resource limit giảm blast radius**, nhưng không bảo đảm workload không thể gây quá tải: ví dụ CPU quota chỉ giới hạn mức tiêu thụ, nhưng một workload vẫn có thể dùng toàn bộ quota và không trả lời request hợp lệ; Pod với disk limit vẫn có thể tạo tải I/O lớn trong phạm vi quota.

### 1.2. Ba tầng cần phân biệt

~~~mermaid
flowchart TD
  POLICY["Team policy: risk, SLO, quota, baseline"]
  API["Docker / Kubernetes resources configuration"]
  RUNTIME["Container runtime / OCI configuration"]
  KERNEL["Linux cgroups + scheduler + memory management"]
  OBS["Metrics / events / logs / runtime evidence"]
  POLICY --> API --> RUNTIME --> KERNEL
  KERNEL --> OBS
  OBS -. "Điều chỉnh capacity và policy" .-> POLICY
~~~

Một field trong Deployment chỉ là **ý định cấu hình**. Cần biết container runtime và Linux kernel đã áp điều gì, metrics thể hiện thế nào, và hành vi khi giới hạn bị chạm tới. Các môi trường rootless, container không phải Linux, kernel/cgroup version khác hoặc node được cấu hình đặc biệt có thể hỗ trợ khác nhau.

### 1.3. Giới hạn tài nguyên không phải quyền truy cập

Phân biệt hai mục tiêu:

- **Least privilege:** giới hạn container được phép thực hiện thao tác nào (UID, capabilities, seccomp, AppArmor/SELinux, RBAC, network).
- **Resource governance:** giới hạn container sử dụng được bao nhiêu CPU/memory/tasks/storage và ưu tiên khi contention.

Một Pod được giới hạn 256 MiB memory vẫn có thể đọc database có quyền truy cập; một Pod non-root không có memory limit vẫn có thể gây OOM. Vì vậy cần kết hợp bảo mật quyền, giới hạn tài nguyên, input validation/rate limiting và monitoring.

## 2. Những khái niệm nền tảng: capacity, requests, limits và accounting

### 2.1. Requests và limits không phải một loại bảo đảm

Trong Kubernetes, container `resources.requests` thường được scheduler sử dụng để quyết định Pod có thể được đặt trên node nào, và một số chính sách phân bổ/ưu tiên khác. `resources.limits` mô tả ngưỡng runtime phải áp dụng theo từng tài nguyên nếu tính năng tương ứng được hỗ trợ.

| Thuộc tính | CPU | Bộ nhớ | Ephemeral-storage |
| --- | --- | --- | --- |
| **Request** | Mức CPU được khai báo phục vụ scheduling; có thể ảnh hưởng share/weight khi tranh chấp | Dùng để scheduler xét capacity và QoS/eviction theo semantics | Dùng để scheduler xét khả năng lưu trữ ephemeral trên node |
| **Limit** | Thường là CFS bandwidth quota, dẫn tới throttling khi quá quota | Hard ceiling thường làm OOM kill khi không thể reclaim | Có thể dẫn đến Pod eviction nếu local ephemeral usage vượt giới hạn và được kubelet quản lý/đo |
| **Không có limit** | Có thể sử dụng nhiều hơn request tùy node và contention | Có nguy cơ làm node memory pressure/OOM/eviction | Có thể chiếm nhiều local disk cho tới khi gặp node pressure/quota/OS |

**Không gọi request là “CPU được đặt riêng tuyệt đối”**. Request phục vụ scheduling và policy; hiệu quả khi contention phụ thuộc kernel settings, CPUManager, node reservation và QoS. Memory request cũng **không bảo đảm** process không bị OOM, đặc biệt khi actual consumption vượt limit hoặc node bị memory pressure.

### 2.2. Đơn vị dễ nhầm

- CPU: `1` nghĩa một CPU unit/vCPU logic theo Kubernetes resource convention; `500m` = 0,5 CPU, `100m` = 0,1 CPU. Chữ `m` ở **CPU** là milliCPU, không phải megabyte.
- Memory: `256Mi` = 256 × 2²⁰ byte; `1Gi` = 1.024 MiB. `256M` là đơn vị decimal, khác `256Mi`.
- Ephemeral storage: dùng quantities như `512Mi`, `1Gi`, `10Gi` tương tự resource quantity của Kubernetes.
- `PIDs`: giới hạn số **tasks** theo cgroup, thường gồm processes và threads trong Linux; không đơn thuần là số ứng dụng.
- CPU usage metrics: `CPU cores` và percentage phải có mẫu số (CPU quota, node cores hay request?). “CPU 90%” không có nghĩa nếu không biết tính theo cái gì.
- Disk usage, I/O bandwidth và IOPS là ba đại lượng khác nhau: **bytes đang chiếm** không bằng **bytes/s** hay **operations/s**.

### 2.3. Phạm vi áp giới hạn cũng khác nhau

Trong Kubernetes, CPU/memory/ephemeral-storage requests/limits thường được khai báo ở **container level**; nhiều container cùng Pod có tổng nhu cầu và accounting riêng. Với PIDs, kubelet thường có cơ chế giới hạn **Pod-level process count** qua cấu hình node, không phải field `resources.limits.pids` phổ thông như CPU/memory.

Kubernetes và runtime đang phát triển theo phiên bản; các tính năng Pod-level resources hoặc resource-specific quotas có thể có điều kiện hoặc feature gates riêng. Bài dùng mẫu tương thích rộng, kiểm tra **effective behavior trên cluster** trước khi triển khai.

### 2.4. Một ví dụ chuẩn bị capacity

Giả sử service có container chính và sidecar:

| Container | CPU request | CPU limit | Memory request | Memory limit |
| --- | ---: | ---: | ---: | ---: |
| API | 250m | 1000m | 256Mi | 512Mi |
| Telemetry sidecar | 50m | 200m | 64Mi | 128Mi |
| **Tổng container thông thường** | **300m** | **1200m** | **320Mi** | **640Mi** |

Scheduler tính các yêu cầu theo rules thực của Pod, kể cả **init containers/Pod overhead** khi có; bảng cộng đơn giản trên chỉ minh họa hai application containers, không phải công thức scheduling universal. Ngoài ra node phải có reserved capacity cho kubelet/container runtime, hệ thống và workloads khác.

Nếu một Pod có 3 replicas, tổng application-container requests minh họa là 900m CPU và 960Mi memory, **chưa kể** Pod overhead, DaemonSets, init containers và các yêu cầu node/system reserve.

## 3. Linux cgroups: cơ chế nền dưới runtime limits

### 3.1. Cgroup v1 so với v2

**Control groups (cgroups)** là cơ chế kernel phân nhóm tasks và quản lý/đo tài nguyên. Linux cgroup v1 có các controller/hierarchy khác nhau; cgroup v2 dùng hierarchy thống nhất, với các file điều khiển thường gặp:

| Tài nguyên | Cgroup v2 thường gặp | Điều cần đọc |
| --- | --- | --- |
| CPU quota/period | `cpu.max` | Quota + period hoặc `max` |
| CPU scheduling weight | `cpu.weight` | Relative weight khi tranh chấp, không phải hard cap |
| CPU accounting/throttling | `cpu.stat` | Usage, throttled events/time theo khả năng kernel |
| Memory hard ceiling | `memory.max` | Ngưỡng memory maximum hoặc `max` |
| Memory current/high | `memory.current`, `memory.high` | Consumption, reclaim/throttling under high boundary |
| Memory OOM/pressure | `memory.events`, `memory.stat` | Counter `oom`/`oom_kill` và loại usage |
| Swap | `memory.swap.max`, `memory.swap.current` | Limit/usage phụ thuộc kernel/runtime/node policy |
| Processes/threads | `pids.max`, `pids.current`, `pids.events` | Max tasks, current count, denied forks |
| I/O accounting/weight | `io.stat`, `io.weight` | Bytes/operations và relative weight theo device/controller |
| I/O cap | `io.max` | Một số giới hạn bytes/s hoặc IOPS theo device |
| Cgroup pressure | `cpu.pressure`, `memory.pressure`, `io.pressure` | Pressure Stall Information nếu có hỗ trợ |

Trong cgroup v1 tên file khác, ví dụ `cpu.cfs_quota_us`, `cpu.cfs_period_us`, `memory.limit_in_bytes`, `pids.max` và các file blkio. Không viết script production chỉ đọc đường v2 rồi giả định mọi máy đều sử dụng v2.

### 3.2. Hiểu `cpu.max`

Giả sử cgroup v2 có:

~~~text
cpu.max:
  50000 100000
~~~

Đây là quota 50.000 microseconds CPU execution trong period 100.000 microseconds, tương đương **0,5 CPU trung bình trên từng period** theo mô hình CFS bandwidth. `max 100000` biểu diễn không đặt hard quota ở tầng này (nhưng có thể còn ancestor limits/host contention).

**Không hiểu quota là “process chỉ chạy trên một nửa lõi cố định”**: scheduler có thể chạy nhiều threads trên nhiều cores trong một thời gian ngắn rồi throttle khi cạn budget. Điều này có thể tạo spike latency dù CPU usage trung bình chưa nhìn quá cao.

### 3.3. Hiểu `memory.max`

Khi cgroup không thể giảm memory usage dưới hard limit theo cơ chế reclaim và allocation, kernel có thể kích hoạt cgroup OOM để giết một hay nhiều tasks. Việc OOM xảy ra phụ thuộc pattern allocations, reclaim/file cache, swap, cấu hình kernel/runtime và cây cgroup.

Vì vậy cần xem:

- `memory.current` cùng limit và pressure.
- `memory.stat` để phân biệt anonymous memory, file cache, slab… trong phạm vi counters hỗ trợ.
- `memory.events`/runtime events cho `oom` và `oom_kill`.
- Application heap/GC metrics và alloc patterns.
- Node memory pressure/evictions.

**Memory limit không phải hàng rào tuyệt đối cho tất cả dạng tiêu thụ tài nguyên ở host**, đặc biệt tùy kernel, swap, shared objects và node services; cần xác minh behavior trên hệ thống thật.

### 3.4. Hiểu `pids.max`

Trên Linux, mỗi thread là một task có định danh theo kernel. Vì vậy một chương trình có một “process chính” nhưng hàng trăm worker threads có thể tiêu thụ gần hết PID quota của cgroup.

Ví dụ:

~~~text
pids.max      = 128
pids.current  = 125
pids.events   = max 7
~~~

Có thể hiểu cgroup đã gần ngưỡng, và đã có những lần tạo task bị từ chối (`max` counter tăng). Việc bị từ chối fork/thread creation có thể gây lỗi ở runtime, worker pool, shell healthchecks hoặc subprocess; nó không nhất thiết làm kernel **kill** process như memory OOM.

### 3.5. Cgroup hierarchy và giới hạn cha

Giả sử container có quota 2 CPUs nhưng ancestor cgroup của Pod hoặc runtime chỉ cho tối đa 1 CPU, effective usage vẫn chịu ràng buộc của ancestor. Tương tự giới hạn memory/PIDs của hệ thống cha có thể ảnh hưởng workload.

Khi debug cần biết path trong cgroup hierarchy và controller delegation, không chỉ nhìn một file trong container. **Không sửa trực tiếp `/sys/fs/cgroup` trên host hoặc container runtime trong production** để “fix nhanh”; thay đổi cấu hình qua Docker/Kubernetes/kubelet/OS policy được quản lý.

### 3.6. Rootless và khả năng áp cgroups

Một rootless runtime giảm một số đặc quyền host, nhưng các controller cần được **delegated** đúng từ systemd/cgroup manager mới sử dụng được. Một CLI có thể cảnh báo hoặc không enforce một số limit tùy host, cgroup v1/v2 và runtime. Luôn kiểm tra:

1. CLI/daemon warnings.
2. Effective OCI/cgroup settings.
3. Metrics và behavior trong lab khi cần.
4. Quyền controller delegation của user/systemd.

Không dùng “Docker rootless đã bật” để kết luận mọi `--memory`/`--cpus`/`--pids-limit` đều chắc chắn được áp trong mọi cấu hình.

## 4. CPU: quota, shares/weight, cpuset và throttling

### 4.1. CPU quota giới hạn tổng thời gian xử lý

Docker thường cho phép:

~~~sh
# CHỈ trong môi trường lab và với image đã phê duyệt.
docker run --rm --cpus=0.5 \
  registry.example.test/lab/approved-tools@sha256:<DIGEST>
~~~

`--cpus=0.5` thường được Docker chuyển thành quota/period tương đương 0,5 CPU. Image trong ví dụ là placeholder; không chạy nguyên trạng. CPU quota là **mức tiêu thụ tương đối theo thời gian**, không là bảo đảm mỗi request có 500 ms CPU/giây đều đặn hay process chỉ chạy trên đúng một core cụ thể.

Một Pod:

~~~yaml
resources:
  requests:
    cpu: 200m
  limits:
    cpu: 500m
~~~

Request 0,2 CPU giúp scheduling và ưu tiên chia sẻ theo cơ chế của hệ thống. CPU limit 0,5 CPU giới hạn capacity tính theo quota; nếu process muốn dùng vượt trong một period, nó có thể bị **throttled**, giảm throughput và tăng tail latency.

### 4.2. Quota khác với CPU shares/weight

- **CPU quota:** hard bandwidth ceiling trong khoảng period; workload bị throttle khi hết ngân sách CPU.
- **CPU shares/weight:** quyền ưu tiên **tương đối** khi các cgroups tranh chấp CPU, không cấm một workload dùng CPU rảnh khi những workload khác không có nhu cầu.
- **cpuset/affinity:** ràng buộc tasks được phép chạy trên tập logical CPUs nào, không mặc định xác lập “CPU được dành riêng” nếu không kết hợp scheduling/exclusive assignment.

Một container có shares thấp có thể dùng gần toàn bộ CPU khi host rảnh; điều đó không có nghĩa cấu hình sai. Ngược lại, limit 500m có thể throttle ngay cả khi node còn nhiều cores rảnh vì đó là hard bandwidth budget.

### 4.3. CPU throttling có thể làm tăng latency

Ví dụ giả định: một API có 8 worker threads, quota 0,5 CPU, nhận nhiều request cùng lúc. Các threads tiêu thụ 50 ms CPU trên nhiều cores khá nhanh; sau khi cạn quota của một period, chúng phải chờ period kế tiếp. Metrics có thể cho thấy CPU trung bình chỉ quanh 0,5 core nhưng P99 latency tăng mạnh.

Trước khi tăng quota:

1. Xác định request/limit thực của container và số cores trên node.
2. Xem tốc độ tăng của CPU throttling counters.
3. Đối chiếu request rate, concurrent requests, CPU utilization, latency, GC/threads.
4. Phân biệt CPU-bound code với I/O wait, network latency, lock contention.
5. Kiểm tra node CPU pressure và tình trạng **ancestor cgroup**.
6. Tối ưu code, concurrency, queue/backpressure hoặc tăng replicas/resources khi có cơ sở.

Không lấy **throttling count tăng nhẹ** làm bằng chứng chắc chắn phải bỏ CPU limit. Đo mức ảnh hưởng đến SLO trong workload thực.

### 4.4. Kubernetes CPU request/limit và tình huống burst

Một HTTP API thường không dùng CPU đều: mỗi request có thể tạo burst ngắn. Nếu hard limit thấp, latency có thể bị ảnh hưởng dù request trung bình phù hợp scheduling. Một số tổ chức cân nhắc **không đặt CPU limit cho workload phù hợp**, vẫn khai báo request, kết hợp namespace quota, fair scheduling, monitoring và policy node. Điều đó có thể cải thiện burst nhưng **không phải lựa chọn mặc định an toàn cho mọi môi trường đa tenant**: nó có thể tăng CPU contention khi actor tiêu thụ tài nguyên không kiểm soát.

Quyết định cần đánh đổi:

| Lựa chọn | Lợi ích | Rủi ro |
| --- | --- | --- |
| CPU limit chặt | Giới hạn mức CPU tối đa của một container, giảm tác động vòng lặp quá tải | Throttling, tail latency, CPU queueing |
| Request rõ, không CPU limit | Cho phép burst khi node còn CPU | Workload gây contention nếu không có guardrails |
| CPU limit cao hơn request | Cho phép burst trong trần | Oversubscription cần giám sát |
| Pin cpuset / CPUManager policy đặc thù | Có thể giảm contention cho workload latency-sensitive | Cần node policy, vận hành và cluster topology đúng |

CPUManager `static` trên các cấu hình Kubernetes tương ứng có thể cấp **exclusive CPUs** cho một số Guaranteed Pods thỏa điều kiện, nhưng hành vi phụ thuộc cluster version/policy và không được suy chỉ từ `cpuset-cpus`.

### 4.5. Phân tích tỉ lệ CPU thật

Giả sử quan sát trong khoảng 60 giây:

- Container A dùng tổng 18 CPU-seconds.
- Trung bình `18 / 60 = 0,3 CPU`.
- CPU limit là 0,5 CPU.

Suy ra trung bình chỉ bằng 60% CPU limit. **Không suy ra không có throttling**: hoạt động theo burst trong một vài period có thể vẫn bị giới hạn. Cần nhìn dữ liệu time-series, throttled time/periods và latency.

### 4.6. Chẩn đoán CPU saturation

| Biểu hiện | Câu hỏi | Dữ liệu nên thu |
| --- | --- | --- |
| CPU usage gần limit và throttling tăng | Quota có quá thấp cho peak demand? | `cpu.stat`, Prometheus throttling metrics, P95/P99 |
| CPU usage thấp nhưng request latency cao | I/O, lock, network, GC hoặc queue bottleneck? | Tracing, thread profiles, I/O/PSI |
| Node CPU pressure cao | Nhiều pods overuse request? System reserve đủ? | Node allocatable, requests, CPU saturation |
| CPU tăng bất thường liên tục | Bug/cryptomining/abuse/input DoS? | Process identity, workload traffic, runtime events |
| App restart khi CPU cao | Liveness probes timeout? | Probe config, event timeline, throttling, restart reason |

**Security insight:** Một CPU quota có thể giảm mức ảnh hưởng tới host nhưng không thay input validation, authentication, rate limiting hay root-cause patch khi lỗi DoS còn hiện diện.

## 5. Bộ nhớ: hard limit, page cache, OOM và swap

### 5.1. Memory footprint không chỉ là application heap

Một container có thể sử dụng memory cho:

- Application heap/stack và thread stacks.
- Runtime garbage collector, interpreter/JIT, loaded modules.
- File-backed page cache và memory-mapped files được cgroup account theo kernel semantics.
- Kernel memory/slab và một số tài nguyên network/kernel theo accounting.
- `emptyDir.medium: Memory` hoặc các tmpfs mounts; dữ liệu tmpfs thường được tính vào memory accounting của cgroup theo kernel/runtime.
- Caches, buffers và các workers/sidecars liên quan nếu chúng nằm trong container/cgroup tương ứng.

Vì vậy application metric “heap 120 MiB” không có nghĩa container chắc chắn an toàn với hard limit 128Mi. Cần chừa headroom cho non-heap, stacks, page cache và peak concurrency.

### 5.2. Hard memory limit tác động thế nào?

Docker:

~~~sh
# Đường image là placeholder; chạy chỉ trên Docker lab được phép.
docker run --rm --memory=256m \
  registry.example.test/lab/approved-tools@sha256:<DIGEST>
~~~

Kubernetes:

~~~yaml
resources:
  requests:
    memory: 128Mi
  limits:
    memory: 256Mi
~~~

Khi workload vượt hard memory limit và kernel không reclaim đủ, cgroup có thể bị OOM và process bị kill. Kubernetes có thể báo container termination `reason: OOMKilled` khi runtime/kubelet nhận được thông tin tương ứng. Nếu Pod được cấu hình restart, container có thể khởi động lại và lặp lỗi.

**Không coi `limit: 256Mi` là “đã cấp chắc chắn 256Mi RAM riêng”.** Đó là trần; scheduling dùng request, còn node memory có thể overcommit và vẫn gặp pressure/eviction.

### 5.3. Memory request khác limit

- Memory **request** góp vào scheduling và phân loại QoS; không cấm tiến trình dùng nhiều hơn request.
- Memory **limit** là hard boundary áp với container theo runtime.
- Trường hợp `request < limit`, Pod có thể dùng vượt request cho tới limit, nhưng khi node memory pressure xảy ra, khả năng bị evict liên quan QoS, usage so với request, priority và các chính sách kubelet.
- Nếu không khai request hoặc limit, LimitRange/admission policy có thể default giá trị; phải kiểm **effective Pod spec** thay vì giả định.

Việc đặt request quá thấp có thể giúp scheduler đặt quá nhiều Pods, làm memory pressure/eviction. Đặt request quá cao lãng phí capacity và khiến Pods Pending dù workload thật không cần nhiều.

### 5.4. Memory OOM và node eviction không giống nhau

| Tình trạng | Nguyên nhân điển hình | Dấu hiệu | Hướng xử lý |
| --- | --- | --- | --- |
| **Container OOMKilled** | Hard memory cgroup không chịu nổi consumption | `terminated.reason=OOMKilled`, `exitCode=137` thường gặp nhưng không phải độc quyền cho OOM | Memory profile, limit, leak, concurrency, GC |
| **Node memory pressure / eviction** | Node thiếu tài nguyên, kubelet chọn Pods để giải phóng | Pod status `Evicted`, events và node condition | Requests, workload density, node reservation, eviction thresholds |
| **Ứng dụng tự thoát** | Heap allocator/policy/app báo lỗi | Logs/exits khác, không nhất thiết OOMKilled | Debug application và metrics |
| **Node/system OOM** | Host memory pressure và kernel OOM lựa chọn process | Kernel/node logs, kubelet/runtime disruptions | Node capacity, system reserve, workload protection |

**Exit code 137 đơn lẻ** chỉ thể hiện tình huống bị signal kill trong nhiều môi trường; không đủ để chẩn đoán OOM. Cần xem termination reason, container/node events và memory accounting.

### 5.5. Memory QoS và cgroup v2

Kubernetes QoS classes thường được gọi:

- **Guaranteed:** trong mô hình container-level truyền thống, mỗi container có CPU và memory requests bằng limits hợp lệ cho các tài nguyên đó (theo điều kiện phân loại của Kubernetes).
- **Burstable:** có request/limit nhưng không thỏa đầy đủ Guaranteed.
- **BestEffort:** không khai CPU/memory requests hoặc limits theo quy tắc phân loại tương ứng.

QoS ảnh hưởng OOM score adjustment và eviction, nhưng **không bảo đảm một Guaranteed Pod sẽ không bao giờ bị kill hoặc evict**. Nó vẫn có thể tự OOM vì vượt limit, node gặp vấn đề đặc biệt hoặc storage pressure.

Khi cluster hỗ trợ Kubernetes Memory QoS/cgroup v2 với feature gates và cấu hình tương ứng, runtime có thể sử dụng `memory.min`/`memory.low`/`memory.high` theo chính sách. Không mặc định những knobs này luôn bật; phải kiểm cluster version, kubelet features và kernel/controller.

### 5.6. Swap: hành vi phụ thuộc host và runtime

Swap có thể làm container tiếp tục chạy trong một số tình huống thay vì OOM ngay, nhưng tăng latency khó đoán, đặc biệt đối với workload độ trễ thấp. Docker có các tùy chọn `--memory` và `--memory-swap`, trong khi Kubernetes swap support có cơ chế và chính sách riêng tùy phiên bản.

**Không sao chép máy móc** một giá trị `--memory-swap` từ blog để tuyên bố đã “tắt swap”: semantics phụ thuộc tổng memory+swap, kernel, cgroup v1/v2, host swap policy và version runtime. Trên cluster phải kiểm cấu hình kubelet swap và effective cgroup files; nếu là workload nhạy cảm, định nghĩa policy swap rõ và test.

### 5.7. Vì sao memory limit càng chặt chưa chắc càng an toàn?

Một limit rất thấp có thể gây:

- Restart loop làm downstream systems tăng retries.
- Node churn do nhiều Pods liên tục khởi động.
- Gián đoạn hoạt động thu thập logs/metrics/debug khi OOM.
- Availability giảm mạnh, vô tình hỗ trợ attacker gây DoS bằng request bình thường.
- Memory pressure tăng do replica auto-scale không đúng cách.

Giới hạn phải dựa trên **peak working set, load test, headroom, GC/allocator behavior và SLO**, không chỉ dùng một giá trị “security hardening” cố định cho mọi app.

## 6. PID/tasks: bảo vệ node khỏi quá nhiều tiến trình và threads

### 6.1. Process khác task

Trong Linux, một process có thể có nhiều threads; PIDs controller đếm tasks trong phạm vi cgroup. Một JVM, runtime Go hoặc web server nhiều worker threads có thể nhanh chóng dùng hàng trăm tasks dù chỉ có một “ứng dụng chính”.

Do đó, đừng đặt PID limit = 10 chỉ vì Pod có một application process. Cần đo peak thread count, child processes, batch jobs, healthcheck commands và sidecars.

### 6.2. Docker PID limit

~~~sh
# Chỉ thực hiện trong lab trên image đã được cho phép.
docker run --rm --pids-limit=128 \
  registry.example.test/lab/approved-tools@sha256:<DIGEST>
~~~

`--pids-limit` thường được runtime map vào `pids.max`. Khi cạn quota, một `fork()` hoặc `clone()` cần tạo task mới có thể trả lỗi (thường được ứng dụng báo là “resource temporarily unavailable”/`EAGAIN`), thay vì tự làm container bị kill.

**Cơ chế phân quyền khác nhau:** `--ulimit nproc` dùng RLIMIT_NPROC theo user/UID và có semantics khác PIDs cgroup; không dùng nó như một thay thế hoàn hảo cho `--pids-limit`, nhất là với container root/user namespaces.

### 6.3. Kubernetes Pod PIDs limits

Kubelet có thể được quản trị với giới hạn **Pod PID** (ví dụ cấu hình `podPidsLimit` hay cờ `--pod-max-pids` theo phiên bản), áp cgroup PIDs boundary tương ứng. Đây không phải một field API resource thông dụng được khai báo đơn giản là:

~~~yaml
# CẤU HÌNH KHÔNG HỢP LỆ CHO CÁCH DÙNG PHỔ THÔNG — KHÔNG ÁP DỤNG:
resources:
  limits:
    pids: 128
~~~

Trên nhiều Kubernetes clusters, `pids` không thuộc tập resource limit container phổ biến trong `resources.limits`. Cần xem policy kubelet, node image/runtime, support của provider và có thể dùng cluster policy để ràng buộc/đo Pod PIDs.

Với Pod có sidecar, processes của tất cả container có thể cùng góp vào giới hạn Pod PIDs tùy cgroup hierarchy. Không chỉ đo PID1 của app.

### 6.4. Dấu hiệu PIDs exhaustion

| Dấu hiệu | Ý nghĩa cần điều tra |
| --- | --- |
| `pids.current` sát `pids.max` | Cgroup gần trần tasks |
| `pids.events` `max` tăng | Đã có attempts tạo task vượt limit |
| `fork: Resource temporarily unavailable` | Có thể do PIDs limit, RLIMIT_NPROC hoặc giới hạn khác |
| Runtime không tạo được thread | Thread pool/GC/runtime có thể bị thiếu slots |
| Probe/exec command thất bại | Không còn đủ tasks để khởi chạy helper process |
| Node PIDPressure condition | Node tổng thể thiếu PIDs, không chỉ một cgroup |

**Không dùng fork bomb** để thử limit trên shared CI/cluster: nó có thể làm host kẹt ngay cả khi operator nghĩ đã đặt cap. Dùng mô phỏng đếm thread và đọc counters trong lab; nếu cần test boundary, phải có node/VM cô lập và phê duyệt riêng.

### 6.5. Giới hạn task đúng với workload

1. Đo peak live threads/processes theo traffic/concurrency đại diện.
2. Phân tích cấu hình web worker, thread pool, background subprocess, language runtime.
3. Thêm headroom cho GC, probes, metrics và transient tasks.
4. Kiểm tra Pod-level vs container-level enforcement của runtime/kubelet.
5. Giám sát `pids.current / pids.max`, denied forks và node PIDPressure.
6. Có kế hoạch scale hoặc điều chỉnh thread count; không chỉ tăng PIDs limit không kiểm soát.

Một PID limit quá cao không giảm được fork-bomb impact, nhưng quá thấp có thể ngăn app nhận traffic hoặc thậm chí ngăn cơ chế telemetry chạy.

## 7. Đĩa: storage capacity, ephemeral storage, inodes và I/O

### 7.1. “Giới hạn đĩa container” là nhiều bài toán khác nhau

| Dữ liệu | Thường nằm ở đâu | Được quản lý bằng gì? |
| --- | --- | --- |
| Image layers đã pull | Node image store | Node capacity/image garbage collection, registry/image management |
| Container writable layer | Runtime writable filesystem | Local ephemeral storage accounting tùy layout/kubelet; driver quota nếu hỗ trợ |
| Container stdout/stderr logs | Node log storage | Kubelet log rotation, ephemeral usage accounting theo cấu hình |
| `emptyDir` trên disk | Node ephemeral volume | `emptyDir.sizeLimit`, Pod ephemeral usage/eviction |
| `emptyDir.medium: Memory` | tmpfs | Thường tính vào **memory**, không dùng disk quota như emptyDir disk |
| PVC | CSI-backed persistent storage | PVC capacity, filesystem/CSI expansion/quotas theo provider |
| HostPath | Host filesystem | Host quota/policy/permissions, không tự bị `ephemeral-storage` limit bao trùm |
| Temporary dirs ứng dụng | Có thể ở writable layer, emptyDir, PVC hoặc tmpfs | Phải biết **mount thực** mới chọn được giới hạn |
| Disk I/O bandwidth/IOPS | Block devices/storage controller | cgroup I/O, storage QoS/CSI/backend throttling nếu hỗ trợ |

Không thể dùng duy nhất `limits.ephemeral-storage: 1Gi` rồi tuyên bố “Pod không bao giờ sử dụng quá 1 GiB trên toàn node”.

### 7.2. Kubernetes `ephemeral-storage` limit

~~~yaml
resources:
  requests:
    ephemeral-storage: 256Mi
  limits:
    ephemeral-storage: 1Gi
~~~

Kubelet có thể đo local ephemeral usage (writable layer, container logs, disk-backed `emptyDir` theo storage layout và tracking mode) rồi **evict Pod** khi vượt ngưỡng theo semantics kubelet; đây không phải một syscall-level write quota chặn chính xác mọi write sau byte thứ 1 GiB.

Hành vi thực phụ thuộc kubelet storage layout, filesystem support, cách đo (directory scanning hay project quota nếu được cấu hình), container runtime và phiên bản. Một số trường hợp như **deleted-but-open files** có thể không được tính đúng bởi periodic directory scan; project quota monitoring cải thiện tracking khi hỗ trợ và cấu hình phù hợp, nhưng không nên mặc định đã enforce cứng storage.

### 7.3. `emptyDir.sizeLimit` khác `ephemeral-storage`

~~~yaml
volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 256Mi
~~~

Giới hạn trên hướng tới volume `tmp`, còn `ephemeral-storage` Pod/container xét usage trong scope rộng hơn. `emptyDir.sizeLimit` không thay quota logs hoặc writable layers và không áp cho mọi PVC. Cách kubelet hành xử khi volume vượt limit phụ thuộc measurement/eviction; không gọi nó là “Linux filesystem hard quota chặn ghi ngay lập tức” trong mọi môi trường.

### 7.4. `emptyDir.medium: Memory` dùng memory

~~~yaml
volumes:
  - name: tmp
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

Lưu file trong tmpfs sử dụng RAM và thường được charge cho cgroup memory của container/process thao tác. Nếu Pod đã sát memory limit, ghi dữ liệu vào `/tmp` có thể dẫn tới OOM thay vì disk pressure. Dung lượng tmpfs và memory limit cần được tính đồng thời; đừng dùng `tmpfs` như một cách “né” memory limit.

### 7.5. Persistent volumes và storage class

PVC requests như `resources.requests.storage: 10Gi` liên quan PersistentVolume provisioning/binding và capacity. Nó **không giống** `resources.limits.ephemeral-storage` của container. Filesystem quota, expansion, snapshot, IOPS/throughput và disk-full behavior phụ thuộc CSI driver/storage backend.

PVC có thể là shared/read-write volume theo storage class/access modes; một process non-root vẫn có thể ghi đầy PVC trong phạm vi filesystem permissions. Cần quotas/lifecycle/retention ở **storage layer**, không chỉ Pod ephemeral limits.

### 7.6. Inodes: hết inode dù còn byte trống

Một ứng dụng tạo hàng triệu file nhỏ có thể làm hệ thống file hết inodes trước khi hết capacity bytes. Hệ quả:

- `No space left on device` dù `df -h` còn trống.
- Pod/container runtime không tạo được file/logs.
- Node disk/inode pressure hoặc eviction.

Phải theo dõi cả **byte usage và inode usage**, đặc biệt với caches, temporary files, log files và build artifacts. Xóa file/dọn dữ liệu cần owner và evidence; không tự chạy cleanup trên node production.

### 7.7. Disk I/O limit không phải disk-capacity limit

Docker trên Linux có các tùy chọn giới hạn block-device I/O trong cấu hình phù hợp, ví dụ `--device-read-bps`, `--device-write-bps` hoặc `--blkio-weight`. Chúng phụ thuộc device/controller/storage driver và rootless/cgroup mode; với một số storage backend, ảnh hưởng thực tế có thể khác kỳ vọng.

Trong Kubernetes, **ephemeral-storage request/limit không mặc định giới hạn IOPS hoặc throughput của block device**. Một số môi trường có storage QoS, cgroup v2 `io.max` hoặc tính năng CSI/provider riêng; phải dựa vào tài liệu và telemetry của nền tảng cụ thể.

### 7.8. Node disk pressure và garbage collection

Kubelet có thể báo DiskPressure khi node filesystem/image filesystem/container filesystem thiếu space/inodes theo thresholds. Kubelet tiến hành garbage collection hoặc evict Pods theo eviction policy. Nếu registry image store, log volume hoặc runtime metadata nằm trên các partitions/filesystems khác nhau, quyết định dựa vào layout thực.

Khi gặp DiskPressure:

1. Xác định filesystem nào hết capacity/inodes: nodefs, imagefs, containerfs hay volume riêng.
2. Tìm nguồn log storm, emptyDir, writable layer, image pull/build/cache hoặc file tạm.
3. Kiểm tra kubelet events, eviction thresholds và node conditions.
4. Hạn chế nguồn ghi và giữ evidence cần thiết.
5. Dùng quy trình GC/rotation/scale capacity do SRE quản lý; **không xóa thủ công các thư mục runtime/kubelet**.

### 7.9. Docker writable-layer size limit không phổ quát

Một số Docker storage drivers/filesystem setups hỗ trợ `--storage-opt size=...` hoặc quota riêng. Khả năng và phạm vi enforce phụ thuộc storage driver, backing filesystem (ví dụ project quota support) và rootless settings. **Không coi `--storage-opt size=1G` là cờ hoạt động trên mọi Docker host**. Trong Kubernetes, kiểm soát local ephemeral storage thường đi qua kubelet resource accounting, thay vì dùng một cờ Docker cụ thể.

## 8. Docker CLI: giới hạn tài nguyên khi chạy một container

### 8.1. Ví dụ tổng hợp với ngân sách cụ thể

Một container API thử nghiệm có thể cần:

- 0,25 CPU theo request sizing nội bộ; CPU hard quota 0,5 CPU.
- Memory hard cap 256 MiB; application được thiết kế để chạy khoảng 128–160 MiB.
- Tối đa 128 Linux tasks.
- Rootfs read-only và tmpfs `/tmp` có size limit 64 MiB.
- Không dùng network/volume/credential production.

Ví dụ Docker CLI **minh họa**:

~~~sh
# CHỈ CHẠY TRÊN LAB ĐƯỢC CẤP PHÉP.
# Image phải tồn tại và được phê duyệt; không chạy nguyên trạng với placeholder.
docker run --rm \
  --name api-limits-lab \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=128 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m \
  --user 10001:10001 \
  registry.example.test/lab/approved-api@sha256:<DIGEST>
~~~

Giải thích:

| Cờ | Tác dụng chủ yếu | Điều chưa bảo đảm |
| --- | --- | --- |
| `--cpus=0.5` | Trần CPU bandwidth tương ứng | Không giới hạn đích danh một core hoặc bảo đảm latency |
| `--memory=256m` | Giới hạn memory cgroup | Không bảo đảm tránh OOM hay giới hạn mọi disk usage |
| `--pids-limit=128` | Trần số tasks trong PID cgroup | Không bảo đảm đủ số threads cho app |
| `--read-only` | Root filesystem của container được mount read-only | Writable volumes/tmpfs vẫn có thể ghi |
| `--tmpfs /tmp:...size=64m` | Cấp vùng tmpfs có giới hạn dung lượng riêng | Tiêu thụ tmpfs vẫn ảnh hưởng memory cgroup |
| `--user 10001:10001` | Giảm quyền DAC/host impact theo runtime | Không thay thế cgroups hoặc RBAC |
| `--rm` | Dọn container sau khi kết thúc | Không tự dọn dữ liệu external volumes và logs đã ship đi nơi khác |

Điều kiện: image phải hỗ trợ chạy non-root, app không cố ghi vào rootfs ngoài `/tmp` và không cần capabilities đặc biệt. Trước production, cần thêm mạng, logging, TLS, probes/healthcheck, network policy và secrets theo thiết kế.

### 8.2. `--cpu-shares` và `--cpuset-cpus`

Docker hỗ trợ những tùy chọn như:

~~~sh
# MẪU, không chạy đồng thời trên shared production host.
docker run --rm \
  --cpu-shares=512 \
  --cpuset-cpus="0-1" \
  registry.example.test/lab/approved-api@sha256:<DIGEST>
~~~

`--cpu-shares` là ưu tiên CPU tương đối khi tranh chấp, không phải hard quota. `--cpuset-cpus` hạn chế allowed CPUs (theo host logical CPU IDs), nhưng **không đặt riêng/độc quyền** những CPUs đó. Nếu kết hợp cpuset, shares và quota, effective behavior cần được đo trong node topology thực.

### 8.3. `--memory-reservation` và OOM policy

`--memory-reservation` được Docker mô tả như mức reservation mềm/soft limit và có thể ảnh hưởng memory reclaim, nhưng semantics khác giữa cgroup versions và runtime. Không nên coi nó giống `resources.requests.memory` của Kubernetes: Kubernetes request còn tham gia scheduler và QoS policy.

**Không dùng `--oom-kill-disable` để “giải quyết” memory leak**. Nếu tắt OOM-kill mà thiếu hard memory limit và năng lực quản lý host phù hợp, container có thể làm host rơi vào tình trạng memory exhaustion nghiêm trọng. Với production, ưu tiên điều chỉnh limit, sửa leak, giảm concurrency, điều phối capacity và thiết kế recovery.

### 8.4. `--ulimit` và file descriptors

Giới hạn số file descriptors (FDs) bằng `--ulimit nofile=...` là một vấn đề **khác** CPU/memory/PIDs/disk. Khi app xử lý nhiều sockets, FDs exhaustion có thể xảy ra ngay cả khi CPU và PID quota chưa chạm giới hạn.

Không nhầm:

- PIDs cgroup: số tasks.
- RLIMIT_NOFILE: số file descriptors mà process có thể mở, theo semantics `ulimit`.
- Node file table/inodes: giới hạn hệ thống khác.
- Connection limit tại ứng dụng/proxy: số requests/sockets theo chính sách mạng.

Các giới hạn bổ trợ nhau nhưng cần dựa trên concurrency thực và SLO để không tạo DoS do cấu hình quá thấp.

### 8.5. Readback cấu hình Docker

Trong lab có quyền chỉ đọc:

~~~sh
# Liệt kê containers thuộc phạm vi lab trước khi inspect.
docker ps --filter name=api-limits-lab

# Chỉ đọc HostConfig; không dump .Config.Env vì có thể chứa secrets.
docker inspect --format \
  'MemoryBytes={{.HostConfig.Memory}} PidsLimit={{.HostConfig.PidsLimit}} NanoCpus={{.HostConfig.NanoCpus}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  api-limits-lab

# Quan sát resource usage tại thời điểm gọi; không phải bằng chứng toàn thời gian.
docker stats --no-stream api-limits-lab
~~~

`NanoCpus` hoặc các field có thể thay theo runtime/API version và loại cấu hình; nếu cấu hình bằng quota/period riêng, cần xem những field tương ứng. Docker stats cho chỉ số thuận tiện nhưng không thay cgroup metrics, application telemetry hoặc node pressure evidence.

### 8.6. Cảnh báo khi cấu hình Docker rootless

Nếu daemon rootless/cgroup manager thiếu quyền delegation, một số giới hạn có thể bị bỏ qua hoặc báo lỗi. Phải theo dõi warnings và xác minh bằng effective cgroup values nếu được ủy quyền. Không mặc định “CLI trả success” là tất cả CPU/memory/PIDs/I/O controls đều enforce.

## 9. Docker Compose: tài nguyên cho nhiều services

### 9.1. Ví dụ Compose minh họa

~~~yaml
# MẪU DÀNH CHO LAB/COMPOSE IMPLEMENTATION PHÙ HỢP.
# Image references, volumes, networks và resource values phải được xác minh.
services:
  api:
    image: registry.example.test/lab/approved-api@sha256:<DIGEST_API>
    user: "10001:10001"
    read_only: true
    cpus: 0.5
    mem_limit: 256m
    pids_limit: 128
    tmpfs:
      - /tmp:size=64m,mode=1777
    environment:
      APP_MODE: lab
    networks:
      - internal

  worker:
    image: registry.example.test/lab/approved-worker@sha256:<DIGEST_WORKER>
    cpus: 1.0
    mem_limit: 512m
    pids_limit: 256
    networks:
      - internal

networks:
  internal:
    internal: true
~~~

Các keys/khả năng hỗ trợ phụ thuộc **Docker Compose CLI, Compose Specification, engine và deployment mode**. Một số tài liệu sử dụng `deploy.resources`, nhưng không nên giả định mọi lệnh Compose/Swarm/implementation đều áp nó giống nhau. Cần chạy kiểm cấu hình bằng phiên bản thực và xác minh effective engine limits; kiểm cả syntax của `tmpfs`/options theo môi trường.

### 9.2. Compose không có scheduler resource requests như Kubernetes

Docker Compose local thường dùng engine resources của containers mà nó khởi chạy, không có cơ chế scheduler đa node tương đương Kubernetes để phân phối requests theo node allocatable. Vì vậy:

- Hai services đặt `cpus: 1.0` trên host 1 CPU có thể cùng tranh chấp/throttling.
- Tổng memory limits có thể vượt physical RAM nếu không có capacity planning.
- PID limits từng service không thay node `pid_max` hay global process constraints.
- Disk ephemeral và logs vẫn cần runtime/host filesystem policies.

**Không lấy file Compose có limits làm bằng chứng host đủ capacity**. Cần kiểm host CPU/RAM/disk, containers cùng chia sẻ và log retention.

### 9.3. Compose YAML validation và runtime verification

~~~sh
# Chỉ validate cấu hình trong workspace lab; không khởi tạo containers.
docker compose config

# Nếu đã được phép chạy service lab:
docker compose ps
docker stats --no-stream
~~~

`docker compose config` giúp kiểm hợp lệ/merge cấu hình (và có thể expand environment variables); **không** chứng minh cgroups được áp. Cẩn trọng vì output của lệnh này có thể hiển thị biến môi trường cấu hình/giá trị nhạy cảm; không đăng log config ra kênh công khai.

## 10. Kubernetes Deployment: requests/limits CPU, memory và ephemeral storage

### 10.1. Manifest có ngân sách rõ

Mẫu dưới thiết kế cho một API không cần root, chỉ ghi temporary data vào `emptyDir` và dùng stdout/stderr logging theo chính sách:

~~~yaml
# TEMPLATE: phải thay image digest thật, secrets/config/network policy và test.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/lab/orders-api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 128Mi
              ephemeral-storage: 256Mi
            limits:
              cpu: 500m
              memory: 256Mi
              ephemeral-storage: 1Gi
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: scratch
              mountPath: /tmp
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 3
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 10
            periodSeconds: 20
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 256Mi
~~~

**Chỉ là mẫu học tập**: digest không có thật, ứng dụng chưa được định nghĩa; probes `/ready`/`/health` phải tồn tại trong app thật. Thời gian probes phụ thuộc startup và latency; CPU throttling có thể gây false liveness failures nếu đặt quá gắt. Read-only rootfs cần xác định app chỉ ghi đúng `/tmp` hoặc các mounts khác được phép.

### 10.2. Ý nghĩa các con số

Một replica:

- Scheduler xét CPU request 0,2 CPU và memory request 128 MiB, ephemeral request 256 MiB theo khả năng node.
- CPU hard quota ~0,5 CPU, memory hard cap 256 MiB.
- Local ephemeral usage chịu limit 1 GiB theo semantics kubelet; disk-backed `emptyDir` `scratch` có sizeLimit 256 MiB.
- **Không có field PIDs limit trong manifest**; cluster/node cần cấu hình kubelet Pod PIDs và policy liên quan nếu yêu cầu.
- Hai replicas nhân nhu cầu resource và yêu cầu node availability, nhưng không tự tạo hard cap cho **tổng toàn Deployment** ngoài các limits từng container.

Nếu dùng nhiều containers hoặc initContainers, cộng/đánh giá resources theo scheduler rules của phiên bản cluster và Pod overhead, không chỉ nhân hai con số API.

### 10.3. Vì sao request phải thực tế?

Giả sử memory p95 working set là 220 MiB và peak 300 MiB nhưng request 64Mi, limit 256Mi. Pod sẽ dễ OOM ở peak; scheduler còn có thể overpack node vì request thấp. Hợp lý hơn có thể:

1. Profile memory dưới traffic đại diện, bao gồm GC và `/tmp`.
2. Sửa memory leak hoặc giới hạn payload/concurrency.
3. Chọn request/limit theo đo đạc và SLO.
4. Kiểm soát namespace quota và node allocatable.
5. Kiểm tra liveness/readiness/rollout khi container gặp pressure.

Không cố sửa mọi vấn đề bằng tăng memory limit đến vài GiB: nếu leak vô hạn, chỉ trì hoãn OOM và tăng node impact.

### 10.4. Resource limits không tự áp lên PVC hoặc hostPath

`limits.ephemeral-storage` thường xét local ephemeral data theo phạm vi kubelet đo, **không tự giới hạn dung lượng PVC** hay file trên hostPath. Với PVC, cần storage capacity/quota và cleanup/retention ở backend. Với hostPath nên hạn chế theo Pod security policy và chỉ dùng khi có lý do/đánh giá host impact, vì resource/permission isolation yếu hơn.

### 10.5. InitContainers, sidecars và Pod scheduling

Một init container có thể cần peak CPU/memory lớn khi migration/initialization; scheduler có cách tổng hợp **effective init resource requirements** khác việc đơn giản cộng mọi init containers như chúng chạy đồng thời. Native sidecars có lifecycle và accounting tùy semantics phiên bản Kubernetes.

Khi tạo manifest thực:

- Ghi tài nguyên cho mọi application containers và init containers.
- Xem effective Pod requests/limits bằng công cụ cluster/version phù hợp.
- Tính thêm Pod overhead nếu RuntimeClass áp.
- Kiểm readiness/startup và restart policies.
- Không dự đoán khả năng schedule chỉ từ một container chính.

## 11. ResourceQuota và LimitRange: chính sách cấp namespace

### 11.1. Vì sao từng Pod limit chưa đủ?

Nếu mỗi Pod được giới hạn 1 CPU và 1 GiB RAM, nhưng một tenant có thể tạo 500 Pods, tổng request/limit vẫn có thể lấn capacity của nhiều nodes. Cần quản lý số Pods, tổng requests/limits và quyền tạo workloads ở namespace.

### 11.2. ResourceQuota minh họa

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: tenant-resource-budget
  namespace: lab
spec:
  hard:
    pods: "30"
    requests.cpu: "8"
    limits.cpu: "16"
    requests.memory: 16Gi
    limits.memory: 32Gi
    requests.ephemeral-storage: 20Gi
    limits.ephemeral-storage: 40Gi
~~~

Đây là **namespace quota policy**, không phải Pod memory hard cap. Các requests/limits vẫn phải được khai báo hoặc default hợp lý theo LimitRange/admission để quota hoạt động như kỳ vọng. Quota có thể chặn tạo Pod mới khi đạt giới hạn, nhưng không thay thế node pressure monitoring hay hạn mức filesystem riêng.

### 11.3. LimitRange minh họa

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-defaults
  namespace: lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: "1"
        memory: 512Mi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "2"
        memory: 2Gi
~~~

`LimitRange` giúp đặt mặc định và min/max CPU/memory cho container theo namespace. Các version/feature support khác nhau khi áp những resource types khác; muốn default ephemeral storage/PID cần kiểm khả năng của admission/kubelet cụ thể. Hạn mức áp cho **new objects** theo admission; không mặc định retroactively thay containers đang chạy.

### 11.4. Điểm dễ bị bỏ qua

- LimitRange default có thể khiến Pod có limits ngoài ý muốn, gây CPU throttling.
- Nếu policy đòi requests và limits nhưng CI manifests thiếu, Pod có thể bị reject.
- ResourceQuota có thể làm Pod Pending/reject khi namespace hết quota dù node còn tài nguyên.
- LimitRange không tự giới hạn người dùng có quyền tạo **nhiều namespaces**; cần tenant-level governance và RBAC.
- LimitRange/PIDs runtime policy là hai thứ khác; không dùng một namespace quota để thay kernel PIDs control.
- Thay quota cần quản trị change control để không phá rollout/scale-out.

### 11.5. Kiểm tra quota và defaulting (read-only)

~~~sh
# Chỉ trong namespace được cấp quyền đọc.
kubectl -n lab get resourcequota
kubectl -n lab describe resourcequota tenant-resource-budget
kubectl -n lab get limitrange
kubectl -n lab describe limitrange container-defaults
~~~

Trong một số môi trường, lệnh `describe` có thể tiết lộ tên workload/resource usage nhưng không nên công khai output chưa kiểm tra. Muốn biết Pod cụ thể được default giá trị nào, xem **effective Pod object** sau admission, không chỉ nhìn YAML gốc.

## 12. Scheduling, QoS, eviction và node pressure

### 12.1. Scheduler không đặt Pod theo limit đơn thuần

Trong mô hình tài nguyên container-level phổ biến, scheduler dùng **requests** (và effective Pod resource requirements, Pod overhead, điều kiện node khác) để xét Pod có phù hợp node allocatable không. Nếu tổng requests vượt capacity khả dụng, Pod có thể Pending.

Ví dụ giả định:

~~~text
Node allocatable: 4 CPU, 8 GiB memory
Other Pods requested: 3.6 CPU, 7.5 GiB
New Pod requested: 0.5 CPU, 256 MiB
CPU requests total: 4.1 CPU > 4 CPU
=> Không thể giả định Pod sẽ được schedule trên node này.
~~~

Ở đây CPU request mới là yếu tố thiếu capacity, dù memory requests còn dư. Scheduler còn xét taints/tolerations, affinities, topology, storage và những policy khác. Không phải mọi Pending Pod đều do resource: kiểm tra Events/`describe pod`.

### 12.2. Overcommit và contention

Nếu CPU limits tổng vượt số cores node, kernel chia sẻ/throttle theo nhu cầu và quota. CPU thường có thể overcommit với sự đánh đổi latency/throughput; memory overcommit nguy hiểm hơn vì RAM không thể “chờ period tiếp theo” như CPU. Node có thể evict Pods hoặc kernel OOM khi thiếu memory.

Với disk, không thể coi tổng `ephemeral-storage.limits` của Pods là capacity được đảm bảo có sẵn nếu các limits vượt nodefs, và usage/accounting phụ thuộc node filesystem layout. Cần node capacity planning, quota và alert trước khi disk/inodes cạn.

### 12.3. Kubelet eviction theo loại pressure

Kubelet theo dõi những tín hiệu như:

- `MemoryPressure`: node memory khả dụng giảm qua thresholds.
- `DiskPressure`: filesystem space/inodes thiếu trên các filesystems node liên quan.
- `PIDPressure`: số PIDs khả dụng của node thấp.
- `Ready`/runtime conditions khác có thể phản ánh sự cố node nghiêm trọng.

Khi nguồn lực vượt ngưỡng, kubelet có thể reclaim qua image/container garbage collection hoặc evict Pods theo logic và priority/QoS/usage. Một Pod `Evicted` không giống process OOMKilled ở cgroup memory limit; cần đọc **reason/event cụ thể**, vì mỗi node condition đòi hành động khác.

### 12.4. Pod Priority và preemption

`PriorityClass` có thể ảnh hưởng scheduling preemption và eviction preference theo policy. Nó không tự **tăng CPU quota hoặc memory limit** của Pod, cũng không miễn trừ một Guaranteed Pod khỏi hard memory OOM. Đặt mọi ứng dụng của một tenant ở priority cao không giải quyết capacity, mà có thể đẩy tác động sang workloads khác.

Priority cao nên dành cho components có yêu cầu thực sự, cùng với resource requests đúng, PodDisruptionBudgets khi phù hợp và node/system reserved capacity.

### 12.5. Sizing requests: đo dưới tải thật

Một phương pháp:

1. Lấy metrics 7–14 ngày hoặc chu kỳ phù hợp business; nếu chưa có, tổ chức load test có kiểm soát.
2. Ghi percentiles CPU usage, memory working set/RSS, thread count, ephemeral disk và logs.
3. Xác định peak patterns: business hours, batch, backup, migrations, canaries.
4. Chọn **requests** đủ phản ánh typical consumption và scheduling safety.
5. Chọn **limits** theo peak, headroom và tính chịu lỗi; kiểm thử CPU throttling và OOM.
6. Xem node allocatable, kube-system/DaemonSet requests, cluster autoscaler và quotas.
7. Theo dõi ảnh hưởng tới latency, error rate, OOM, eviction và cost, rồi điều chỉnh.

Đừng lấy số metrics từ một Pod vừa khởi động làm chuẩn cho mọi production load; có thể bị sai do warm-up, cache, GC hoặc delayed background work.

### 12.6. Khi nào cần node pool riêng?

Một số workloads như batch compiler, ML inference hoặc database có pattern CPU/memory/I/O và security khác web API. Cân nhắc node pools/tolerations/taints/node affinity nếu:

- Workload burst CPU gây ảnh hưởng latency SLO.
- GPU, hugepages, NUMA/topology/CPUManager đặc biệt cần pinning.
- Disk I/O nhiều gây nghẽn local storage.
- Node phải có kernel/cgroup/runtime features riêng.
- Cần trust isolation giữa untrusted CI builds và production services.

Node pool isolation giảm một số loại contention, nhưng không thay Pod/container resource quotas. Và “node riêng” không tự đồng nghĩa Pod security đã tốt.

## 13. Giám sát CPU, memory, PIDs và disk: xem đúng chỉ số

### 13.1. Docker và Kubernetes có những nguồn quan sát nào?

| Nguồn | Dùng để làm gì | Giới hạn |
| --- | --- | --- |
| `docker stats` | Xem snapshot/stream CPU, memory, net I/O, block I/O, PIDs ở Docker | Kết quả phụ thuộc Docker version/runtime và cách tính; không đủ forensic |
| `kubectl top pod --containers` | Xem usage CPU/memory từ Metrics API | Cần metrics-server; không có PIDs/disk/limits đầy đủ |
| `kubectl describe pod` | Pod status, events và resource requests/limits ở mức tóm tắt | Không chứng minh kernel enforcement từng controller |
| `kubectl describe node` | Allocatable, requests/limits, conditions và events | Usage tổng thường cần metrics/telemetry riêng |
| cgroup v2 files | Quota, current usage, pressure và OOM/fork counters | Đường mount và controllers có thể khác; permissions/namespace |
| cAdvisor/kubelet/container runtime metrics | Time series CPU/memory/storage theo exporter support | Tên metrics/coverage biến đổi theo version và deployment |
| Application metrics | Request latency, GC, heap, thread pools, queue/backlog | Không cho thấy toàn bộ cgroup/kernel resources |
| Node exporter/PSI | Host CPU/memory/I/O/disk/inode pressure | Chỉ số node không gán nguyên nhân tới Pod nếu không correlate |
| Kubernetes events/audit | Scheduling, eviction và policy changes | Events TTL/retention có thể ngắn; audit cấu hình tùy cluster |

**Không coi `kubectl top` là bằng chứng giới hạn được thực thi**: nó cho mức tiêu thụ hiện tại, không nhất thiết hiển thị throttling, PIDs cap hoặc eviction thresholds.

### 13.2. Các lệnh chỉ đọc cho một namespace lab

~~~sh
# Chỉ trong namespace được cấp quyền. Không thực hiện thao tác sửa workload.
kubectl -n lab get pods -o wide
kubectl -n lab top pod --containers
kubectl -n lab describe pod orders-api-<POD_SUFFIX>
kubectl describe node <LAB_NODE_NAME>

# Chỉ xem resource fields ở Pod object theo phạm vi label đã chọn.
kubectl -n lab get pods -l app=orders-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.name}={.resources}{" "}{end}{"\n"}{end}'
~~~

Lệnh `kubectl top` yêu cầu Metrics API hoạt động và read permissions; nếu không có, không khẳng định “CPU=0”. `kubectl describe` và `jsonpath` có thể tiết lộ metadata cấu hình nhạy cảm tùy quyền; không đăng stdout nguyên vẹn lên public issue tracker.

### 13.3. Cgroup v2: đọc trạng thái được cho phép

Trong một **container lab có cgroup v2 mounted phù hợp**, khi được cấp quyền đọc:

~~~sh
# Chỉ đọc, không sửa file cgroup.
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.events
cat /sys/fs/cgroup/io.stat
~~~

**Không có file chưa chắc là container không bị giới hạn**: có thể hệ thống dùng cgroup v1, controller không delegated, mount namespace không hiển thị hoặc quyền đọc bị hạn chế. Cần xác định mount/cgroup path thực và so sánh với runtime info. Không làm `echo ... > /sys/fs/cgroup/...` khi chỉ đang học/triage.

### 13.4. Metrics nào phục vụ cảnh báo CPU?

Ví dụ những metrics trong môi trường sử dụng cAdvisor/Prometheus:

- `container_cpu_usage_seconds_total`: counter tổng CPU time; rate giúp tính CPU cores trung bình.
- `container_cpu_cfs_periods_total` và `container_cpu_cfs_throttled_periods_total`: số periods và periods bị throttle khi exporter/kernel hỗ trợ.
- `container_cpu_cfs_throttled_seconds_total`: tổng thời gian bị throttle theo metric semantics.
- `container_spec_cpu_quota`, `container_spec_cpu_period` nếu exporter có mặt.

Không dùng công thức một cách máy móc vì exporters có thể không expose trên mọi cgroup mode/version. Tỷ lệ `rate(throttled_periods)/rate(periods)` cho thấy **phần periods có throttling**, không trực tiếp là “% CPU time đã mất”. Giải thích cùng p95/p99 latency, requests, CPU usage và node pressure.

### 13.5. Metrics memory và OOM

Quan sát:

- Memory working set, resident usage, anonymous/file cache theo metrics available.
- Cgroup memory.current, memory.stat, memory.events `oom`/`oom_kill`.
- Kubernetes container restarts và last terminated reason.
- Node `MemoryPressure`/OOM events.
- Application heap/GC allocations, active sessions, cache size.

Một memory working-set metric có thể là approximation, không phải chính xác đồng nghĩa kernel hard-limit usage. Trong incident, đối chiếu nguồn runtime/cgroup và application metrics; không chỉ dựa vào một series.

### 13.6. PID metrics

Đặc biệt hữu ích:

- `pids.current / pids.max` theo cgroup thực.
- `pids.events` tăng denied fork attempts.
- Process/thread counts theo app (ví dụ JVM thread count, Go runtime goroutines **không phải** Linux threads một-một).
- Node PIDPressure và kernel PID availability.

Một ứng dụng Go có 10.000 goroutines **không có nghĩa** 10.000 Linux tasks trong PID cgroup. Ngược lại một JVM thread pool 300 threads có thể sát PID limit dù process list chỉ có một Java process.

### 13.7. Storage metrics

Theo dõi:

- Container writable layer và logs/emptyDir usage theo kubelet/cAdvisor support.
- Node filesystem bytes, free bytes, inode usage và disk pressure.
- PersistentVolume/PVC capacity/available metrics từ kubelet/CSI nếu có.
- Disk I/O latency, bandwidth/IOPS và queue depth ở device/backend.
- Log write rate, errors, rotation state và retention.

**Không gộp PVC usage vào `ephemeral-storage` một cách tùy tiện**. Mỗi backend có accounting scope khác và việc thiếu metric không đồng nghĩa “không tốn storage”.

### 13.8. Alert dựa trên nhiều tín hiệu

| Tín hiệu | Cảnh báo gợi ý | Phản ứng nên điều tra |
| --- | --- | --- |
| CPU throttle tăng + P99 tăng | Latency bị giới hạn CPU | Quota, requests, concurrency, node CPU |
| Memory usage tăng liên tục + OOMKills | Leak/working set không phù hợp limit | Heap, GC, payload, limits, node pressure |
| PIDs gần cap + denied-forks | Thread/process leak hoặc limit quá thấp | Worker count, process tree, PID pressure |
| Ephemeral usage tăng + DiskPressure | Logs/temp/cache vượt budget | Log storm, emptyDir, nodefs/imagefs |
| Inodes giảm nhanh | Nhiều file nhỏ, khó tạo file mới | File creation patterns, retention |
| I/O latency tăng nhưng storage bytes thấp | IOPS/throughput contention | Device/backend I/O QoS, workloads |
| Container restarts sau liveness probes | CPU/GC/startup khiến probe timeout? | Probe timing, throttling, logs |
| Pod `Evicted` sau node condition | Pressure ở node | Kubelet events, QoS, request sizing |

Thresholds là **phụ thuộc SLO và workload**. Có thể alert 70–80% resource utilization để tạo headroom, nhưng không nên xem đó là chuẩn chung; kết hợp tốc độ tăng, thời gian duy trì và tác động nghiệp vụ.

## 14. CPU/memory/PIDs/disk: cùng một triệu chứng, nhiều nguyên nhân

### 14.1. Flow chẩn đoán

~~~mermaid
flowchart TD
  S["Pod/container chậm, lỗi hoặc restart"]
  A{"Pod status = Evicted?"}
  E["Đọc message: memory/disk/PID pressure, node events"]
  B{"Termination OOMKilled?"}
  M["Phân tích memory.current/events, limit, heap, node pressure"]
  C{"CPU latency + throttling?"}
  CPU["Phân tích CPU quota/period, request, concurrency, SLO"]
  D{"pids.events max tăng?"}
  P["Phân tích threads/process tree, pids.max và node PIDPressure"]
  F["Kiểm disk bytes/inodes, logs, volumes, I/O"]
  S --> A
  A -->|Có| E
  A -->|Không| B
  B -->|Có| M
  B -->|Không| C
  C -->|Có| CPU
  C -->|Không| D
  D -->|Có| P
  D -->|Không| F
~~~

Không phải mọi incident đều đi qua đúng một nhánh. Ví dụ, CPU throttling làm liveness timeout, Pod restart, tạo log nhiều và sau đó gây DiskPressure; cần phân tích **timeline và các nguyên nhân tương tác**.

### 14.2. `OOMKilled` không nhất thiết là memory leak

Các nguyên nhân khác:

- Startup spike/decompression bất thường.
- Parallel worker count quá cao.
- Read/write tmpfs chiếm memory.
- Heap GC không kịp reclaim khi load tăng.
- Library native allocations ngoài heap chính.
- Request body hoặc batch payload không giới hạn.
- Limit được hạ sau khi tăng số worker hoặc thay bản runtime.

Điều tra phải có phiên bản image, config revision, workload traffic và effective resource settings cùng thời điểm.

### 14.3. `No space left on device` không nhất thiết là volume đầy bytes

Có thể do:

- Nodefs/containerfs/imagefs thiếu bytes.
- Hết inodes.
- PVC/backend quota.
- `emptyDir.sizeLimit`/Pod eviction threshold bị chạm.
- Writable layer quota theo runtime driver.
- File descriptors hoặc application-level constraints bị diễn giải sai thành disk error.

Xác định **mount/path thực mà thao tác ghi thất bại** trước khi dọn file. Không xóa bất kỳ phần nào của `/var/lib/kubelet`, runtime image store hay PVC trong production khi chưa có owner và phương án backup.

### 14.4. `Resource temporarily unavailable` không chỉ là PID limit

`fork()`/`clone()` thất bại có thể do PIDs controller, RLIMIT_NPROC, node-wide PID availability, memory shortage hoặc policy. Nếu `pids.events max` tăng trùng thời điểm, đó là bằng chứng hữu ích cho PID cap; nếu không, cần tiếp tục điều tra.

### 14.5. Pod Pending dù memory usage trên node thấp

Scheduler dựa vào **requests đã khai** và allocatable, không chỉ free RAM đo tại một thời điểm. Nếu tổng requests quá cao hoặc namespace quota/taints/affinity/PVC scheduling chặn, Pod có thể Pending mặc dù dashboard hiển thị node “còn RAM rảnh”.

Giải pháp là kiểm effective requests, node allocatable và scheduling events, không hạ bừa memory hard limits.

### 14.6. Node pressure không đồng nghĩa attacker

CPU spike, log storm hay OOM có thể do traffic tăng hợp lệ, lỗi triển khai, memory leak hoặc bug tài nguyên. Khi có dấu hiệu bất thường, phân biệt:

- **Quan sát:** CPU usage, OOM, PIDs cap, disk condition đã ghi nhận.
- **Giả thuyết:** có thể là DoS/cryptomining/exploit.
- **Bằng chứng:** request/input provenance, process exec, cloud billing, runtime alerts, CI changes, audit logs.

Chỉ kết luận có attacker khi có bằng chứng phù hợp, tránh bỏ qua nguyên nhân vận hành thông thường.

## 15. Cấu hình limit theo đặc tính workload

### 15.1. API latency-sensitive

Ưu tiên:

- CPU requests phản ánh typical load và test hard CPU limits với P95/P99.
- Memory giới hạn đủ cho peak concurrency/GC.
- PID cap đủ cho thread pool, telemetry và subprocess tạm.
- Ephemeral storage nhỏ, log rotation, file upload đi object storage/managed volume.
- Rate limiting, bounded request bodies, timeouts và backpressure.

### 15.2. Batch processor

Ưu tiên:

- CPU limit/request theo batch concurrency và deadline; có thể schedule vào node pool riêng.
- Memory limit theo peak input size và parallel workers, tránh nhiều jobs OOM cùng lúc.
- PIDs cap theo subprocess/thread workers.
- EmptyDir/temp disk size đủ cho intermediate artifacts; tự cleanup sau thành công/thất bại.
- Job controller retry/backoff và concurrency policy, tránh retry storm.

### 15.3. Logging/metrics sidecar

Ưu tiên:

- Resource budget riêng, **không để sidecar dùng hết memory/PIDs của node**.
- Bounded buffers, backpressure và log retention.
- Khi backend telemetry unavailable, có thể drop/sampling/queue theo policy thay vì ghi không giới hạn vào disk.
- Theo dõi phần ảnh hưởng của sidecar tới Pod QoS và total requests.

### 15.4. Stateful service

Ưu tiên:

- Cân nhắc dedicated PVC/storage class, backend capacity và IOPS/latency.
- Không trông vào ephemeral-storage limit cho database data dir trên PVC.
- CPU/memory/IO requests phù hợp stateful behavior, cache và load.
- Backup/snapshot/restore và fs consistency; không dọn files theo cách phá recovery.
- Node storage pressure và inode monitoring; chia lỗi PVC vs nodefs.

### 15.5. Untrusted CI/build container

Ưu tiên:

- Cô lập builder/node pool khỏi production workloads.
- CPU, memory, PIDs và ephemeral disk limits đủ chặt cho code PR chưa review.
- Không mount Docker/CRI rootful socket, hostPath rộng hoặc signing credentials cho job không đáng tin.
- Sandbox network egress, cache namespace/IAM và temporary directory quotas.
- Xóa build workspace theo policy và giữ evidence khi incident.

**Giới hạn tài nguyên không thay sandbox/hardening**: một build script được quyền điều khiển host Docker socket vẫn nguy hiểm dù chỉ có 1 CPU và 512 MiB memory.

## 16. Autoscaling và limit: tránh vòng lặp khuếch đại sự cố

### 16.1. Horizontal Pod Autoscaler (HPA)

HPA có thể scale replicas dựa trên CPU utilization theo requests hoặc các metrics khác. Ví dụ:

~~~text
HPA target CPU utilization = 70% của CPU request
Container CPU request = 200m
CPU usage sustained ~140m = 70% request
~~~

Đây là mô hình minh họa cho CPU utilization metric; HPA tính toán theo rules và thực tế metrics/replicas version. Nếu request quá thấp, utilization cao và scale không cần thiết; nếu request quá cao, HPA có thể phản ứng muộn. **CPU limit không phải mẫu số mặc định của HPA CPU utilization**.

### 16.2. HPA có chữa CPU throttling không?

Có thể giảm load trên mỗi replica nếu traffic phân phối tốt, nhưng không chắc:

- Mỗi request đơn lẻ cần nhiều CPU hơn quota thì replica mới không chữa tail latency.
- Worker không scale ngang được hoặc bị khóa bởi queue/DB.
- Cluster hết allocatable capacity, new Pods Pending.
- Traffic tăng nhanh hơn HPA đo/scale, hoặc metrics bị thiếu.
- Nhiều replicas làm tăng connections, disk usage, sidecar overhead và cloud cost.

Cần thiết kế kết hợp **resource sizing, HPA, Cluster Autoscaler, bounded concurrency và rate limiting**.

### 16.3. Vertical Pod Autoscaler (VPA)

VPA có thể khuyến nghị/điều chỉnh CPU/memory requests theo policy và tính năng/version. Nếu tự động sửa tài nguyên, cần kiểm tác động lên Pod restarts/in-place resize support và interaction với HPA trên cùng resource metrics. Không dùng VPA như cách “tự vá memory leak”; nó có thể tăng footprint mà không chữa nguyên nhân gốc.

### 16.4. Autoscaling không thay resource quotas

Nếu HPA tăng từ 2 lên 20 Pods, tổng resource requests, ephemeral storage/logs và số tasks có thể tăng mạnh. Namespace ResourceQuota và cluster capacity vẫn cần giới hạn; nếu quota cản HPA scale, đó là một vấn đề thiết kế cần cân nhắc **SLO vs multi-tenant fairness**, không nên bỏ quota không kiểm soát.

## 17. Tám kịch bản bảo mật và vận hành liên quan giới hạn runtime

Những tình huống dưới đây là giả định phòng thủ. Một resource spike là **dấu hiệu kỹ thuật**, không tự chứng minh có attacker; tìm hiểu đường input và quyền thực trước khi phân loại sự cố.

### 17.1. Kịch bản A — Input tốn CPU và CPU throttling

**Mô tả:** một endpoint nhận JSON có nested structures làm thuật toán xử lý mất nhiều CPU. API có limit 250m, nhiều requests đi vào cùng lúc.

**Diễn biến:** CPU usage đạt quota, `cpu.stat` throttled periods tăng và request latency vượt SLO. Liveness probe quá gắt có thể restart container, làm backlog tăng.

**Kiểm soát:** giới hạn payload depth/size, timeout và authentication/rate limit; tối ưu thuật toán; đo P95/P99 và chọn CPU quota/replias hợp lý. Nếu traffic có chủ đích, kết hợp WAF/gateway và tracing để xác định actor/path.

**Không đủ:** chỉ tăng CPU limit từ 250m lên 2 CPU mà không sửa algorithmic complexity; attacker có thể tăng tải theo.

### 17.2. Kịch bản B — File giải nén chiếm RAM và /tmp

**Mô tả:** API nhận một archive nhỏ nhưng khi giải nén tạo dữ liệu lớn và nhiều file. App dùng `emptyDir.medium: Memory` cho `/tmp` và memory limit 512Mi.

**Diễn biến:** tmpfs + process heap có thể vượt memory limit, dẫn tới OOMKilled. Nếu chuyển `/tmp` sang disk-backed emptyDir mà không giới hạn, risk dịch chuyển sang nodefs disk/inodes pressure.

**Kiểm soát:** quota input và expanded-size, số file, recursion depth, timeouts, streaming, memory/disk tmp limits, worker sandbox và cancellation. Phải giới hạn **cả bốn trục** CPU/memory/PIDs/disk phù hợp trường hợp.

### 17.3. Kịch bản C — Thread pool tạo quá nhiều tasks

**Mô tả:** một server dùng thread-per-request, tăng workers liên tục khi downstream service chậm. PIDs cgroup hard cap 256 tasks, bình thường tiêu thụ 100 tasks.

**Diễn biến:** `pids.current` lên 256, `pids.events max` tăng, không tạo được thread/healthcheck subprocess. Network request timeouts và retries có thể khuếch đại lỗi.

**Kiểm soát:** bounded thread pool, circuit breaker, backpressure, retry budget, limit PIDs có headroom và cảnh báo trước ngưỡng. Không chạy fork bomb để tái hiện trên shared environment.

### 17.4. Kịch bản D — Log storm làm cạn ephemeral storage

**Mô tả:** một exception lặp lại tạo hàng nghìn log lines mỗi giây; runtime container logs được lưu trên node. Có `ephemeral-storage` limit nhưng retention và log rotation chưa được kiểm tra.

**Diễn biến:** container log usage làm Pod vượt local ephemeral limit hoặc node rơi vào DiskPressure. Cả image pulls và kubelet services có thể chịu ảnh hưởng.

**Kiểm soát:** bounded logging, sampling, deduplication, log rotation, ephemeral limits, nodefs monitoring và ingestion quotas. Cần bảo toàn evidence khi điều tra; không dọn log bừa bãi trước khi biết nguyên nhân.

### 17.5. Kịch bản E — PIDs không giới hạn trên shared node

**Mô tả:** CI chạy mã từ PR chưa review; job được cấp CPU/memory limits nhưng không có PID cap và dùng host runtime privileges quá rộng.

**Diễn biến:** build script có thể tạo nhiều processes/threads và gây PIDPressure. Nếu có Docker/CRI socket mount, hậu quả có thể vượt xa resource exhaustion.

**Kiểm soát:** node/runner isolation, kubelet Pod PIDs limit, quyền tối thiểu, không trao host socket, limit CPU/memory/ephemeral disk, audit. Resource limits là lớp bù, không sửa việc cấp đặc quyền host sai.

### 17.6. Kịch bản F — PVC đầy nhưng Pod ephemeral-storage vẫn “bình thường”

**Mô tả:** service ghi dữ liệu vào PVC 20Gi và một bug retention làm dữ liệu tăng nhanh. Pod `limits.ephemeral-storage: 1Gi` vẫn không báo vượt.

**Lý do:** PVC capacity/usage thuộc storage backend riêng, không tự nằm trong Pod ephemeral accounting. Application có thể lỗi `ENOSPC` hoặc backend quota mà kubelet Pod ephemeral limit không cảnh báo đúng.

**Kiểm soát:** PVC usage/inode alerts, storage-class quota/capacity, bounded retention, backup/cleanup policy và test disk-full behavior. Không xử lý bằng tăng `ephemeral-storage` khi nguồn là PVC.

### 17.7. Kịch bản G — Low memory limit gây restart storm

**Mô tả:** sau một patch, service mới cần 400Mi memory để khởi động. Limit vẫn 256Mi, liveness probe trong vòng 5 giây; mỗi lần start bị OOM hoặc timeout.

**Diễn biến:** CrashLoopBackOff, HPA không giúp vì bản thân process không khởi động được. Một môi trường có thể autoscale/retry khiến queue/backends chịu thêm tải.

**Kiểm soát:** regression memory profiling trên artifact mới, startupProbe, realistic requests/limits, canary và rollout health gate. Nếu muốn rollback, cần kiểm CVE/security policy của artifact cũ.

### 17.8. Kịch bản H — Tenant vượt quota bằng nhiều Pods nhỏ

**Mô tả:** mỗi Pod có CPU limit 200m, memory limit 128Mi. Tenant có thể tạo hàng trăm Pods; tổng tài nguyên, processes, logs và image pulls vẫn có thể chiếm node.

**Kiểm soát:** namespace ResourceQuota cho pods, CPU/memory/ephemeral total; RBAC ngăn tạo namespace tùy ý; rate limiting CI/operator; node isolation và capacity monitoring.

**Kết luận:** **per-container limit không tự bảo vệ toàn cluster** khỏi một actor có thể tạo nhiều containers.

### 17.9. Kịch bản I — Đầu vào có thể làm bùng nổ disk I/O

**Mô tả:** một job đọc/ghi file database/temporary index liên tục trên storage dùng chung. Dung lượng sử dụng chỉ 500 MiB nhưng random I/O tạo latency cho các services khác.

**Kiểm soát:** giới hạn concurrency và I/O scheduling/storage QoS khi backend hỗ trợ, node pools riêng, cache phù hợp, quan sát IOPS/latency và volume placement. **Ephemeral-storage size limit không phải I/O bandwidth limiter**.

### 17.10. Rủi ro tổng hợp và thứ tự hành động

| Rủi ro đã quan sát | Kiểm soát trước mắt | Hướng chữa gốc |
| --- | --- | --- |
| CPU bị throttle dưới peak hợp lệ | Điều chỉnh replicas/quota có giám sát | Tối ưu thuật toán, request sizing, performance test |
| CPU tăng bất thường từ input xấu | Rate limiting, temporary route mitigation | Input validation/patch lỗ hổng DoS |
| OOMKilled khi upload | Giới hạn input/concurrency, hồi phục service | Fix memory leak/streaming, sizing, test |
| PIDs.events tăng do worker storm | Hạn chế workers/retries, cô lập job | Bounded pools, service dependency design |
| DiskPressure do logs | Giảm log rate, rotate có quản lý | Fix log storm, lifecycle/quotas |
| PVC full | Ngừng ghi/giảm ingestion có kiểm soát | Retention/storage capacity/quota |
| Cluster many-Pod exhaustion | Namespace quota/RBAC | Tenant governance/admission/capacity |
| I/O contention | Giảm job concurrency, workload isolation | Storage QoS, architecture/data access patterns |

Không dùng “một hard limit cực thấp” để chữa tất cả. Đặt ngưỡng sai có thể làm chính availability bị tấn công ngay cả khi đầu vào hoàn toàn hợp lệ.

## 18. Bài lab A — Đọc và diễn giải resource limits trong Docker, không tạo tải nguy hiểm

### 18.1. Mục tiêu

Học viên xác nhận cấu hình CPU, memory, PIDs trong Docker/OCI, đọc usage/cgroup counters khi môi trường hỗ trợ và biết điều gì **không thể suy ra** từ một snapshot.

**Điều kiện:** Docker lab được cấp quyền; image approved đã tồn tại, chạy được như non-root và không cần secrets thật; không sử dụng host production/runner đa tenant không được phê duyệt. Nếu không có Docker, dùng bảng output giả định ở mục sau để phân tích, không thực thi.

### 18.2. Khởi chạy container read-only với giới hạn

~~~sh
# Chỉ trong Docker lab đã được chấp thuận.
# Image và digest là placeholder; thay bằng artifact thật của lớp học.
docker run -d \
  --name limits-readonly-lab \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=128 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  registry.example.test/lab/approved-idle@sha256:<DIGEST>
~~~

Lưu ý: image `approved-idle` phải là **một ứng dụng lab chạy idle ổn định**, không phải một shell image không có CMD phù hợp. Không tạo tải stress để “thấy mức giới hạn”. Đảm bảo permission tmpfs tương thích process nếu non-root; `--read-only` có thể làm một số app cần writable path không khởi động, cần kiểm.

### 18.3. Kiểm tra HostConfig và usage

~~~sh
# Chỉ đọc.
docker inspect --format \
  'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' \
  limits-readonly-lab

docker stats --no-stream limits-readonly-lab
~~~

Nếu container có shell và cgroup v2 mount đúng, kiểm cgroup bằng `cat` theo mục 13; không cần exec vào container distroless chỉ để có shell. Dùng runtime-level telemetry thay vì bật privileged/debug socket nếu image không có công cụ.

### 18.4. Output mô phỏng để giải thích

~~~text
HostConfig:
  Memory=268435456
  NanoCpus=500000000
  Pids=128

cpu.max:      50000 100000
memory.max:   268435456
memory.current: 41943040
pids.max:     128
pids.current: 8
pids.events:  max 0
~~~

Giải thích:

- 268.435.456 bytes = 256 MiB.
- 500.000.000 nanocpus = 0,5 CPU.
- Cgroup CPU quota/period = 0,5 CPU.
- Memory hiện tại ~40 MiB, thấp hơn 256 MiB; **không kết luận peak sẽ luôn thấp**.
- 8 tasks hiện dùng, giới hạn 128; `pids.events max 0` cho biết counter chưa ghi nhận lần tạo task bị từ chối trong khoảng theo dõi của cgroup.
- Không biết latency, CVE, security posture hoặc disk limits chỉ từ output trên.

### 18.5. Cleanup trong lab

~~~sh
# Chỉ container lab do chính học viên tạo; không chạm container khác.
docker rm -f limits-readonly-lab
~~~

Lệnh `rm -f` dừng và xóa container, có thể làm mất trạng thái/logs; **chỉ dùng sau khi đã chụp evidence cần thiết và đúng tên lab của mình**. Không dùng trên production hoặc container đang phục vụ người dùng.

### 18.6. Phiếu bài A

| Câu hỏi | Bằng chứng cần | Kết quả |
| --- | --- | --- |
| Cgroup CPU quota là bao nhiêu? | `cpu.max` hoặc runtime config | ... |
| Memory hard limit là bao nhiêu? | `memory.max`/HostConfig | ... |
| Cgroup hiện dùng bao nhiêu tasks? | `pids.current` | ... |
| Đã có denied fork chưa? | `pids.events` counter/time | ... |
| Có đủ dữ liệu kết luận không bị throttling/OOM không? | Time series/pressure/application load | ... |
| Rootless/runtime support có khác không? | Warnings/version/cgroup mounts | ... |

**Kết luận bài A:** nhìn thấy một giới hạn trong API và trên cgroup là bước đầu; phải kết hợp thời gian, tải, SLO và node context để đánh giá hiệu quả.

## 19. Bài lab B — Xác minh Deployment, ResourceQuota và sự khác biệt disk/tmpfs

### 19.1. Bối cảnh lab

Nhóm có một namespace `lab` (do giảng viên/platform quản lý), một ứng dụng không chứa dữ liệu thật và container image được phê duyệt. Học viên làm **review + dry-run** trước; việc apply thực tế chỉ khi có quyền và phê duyệt.

### 19.2. Nhiệm vụ

Viết Deployment có:

- 2 replicas, non-root 10001.
- CPU `requests: 200m`, `limits: 500m`.
- Memory `requests: 128Mi`, `limits: 256Mi`.
- Ephemeral `requests: 256Mi`, `limits: 1Gi`.
- `emptyDir` on-disk `sizeLimit: 256Mi` mount vào `/tmp`.
- `readOnlyRootFilesystem: true`, drop ALL capabilities và seccomp RuntimeDefault.
- Image pin digest approved (lab-only).
- Không có privileged, hostPath, Docker socket hoặc real secrets.

### 19.3. Validation syntax trước khi apply

Trong **thư mục lab được cấp**, học viên có thể lưu manifest thực hành riêng, không phải một file lesson module:

~~~sh
# Không gửi lên cluster; validate client-side nếu kubectl version hỗ trợ.
kubectl apply --dry-run=client -f deployment-lab.yaml

# Đọc intended config, khi đã có namespace được phép.
kubectl -n lab get resourcequota
kubectl -n lab get limitrange
~~~

**Dry-run=client không chứng minh admission/quota/Pod PIDs enforcement**. Server-side dry-run có thể gọi admission nếu quyền/kube API hỗ trợ và là request được ủy quyền, nhưng không thay runtime verification.

### 19.4. Phân tích disk versus memory

Giả sử học viên đề xuất sửa:

~~~yaml
volumes:
  - name: scratch
    emptyDir:
      medium: Memory
      sizeLimit: 256Mi
~~~

Hỏi: thay này làm giảm disk-backed `emptyDir` usage, nhưng tài nguyên nào tăng? **Đáp án:** tmpfs thường được tính vào cgroup memory, có thể làm application tiến gần memory hard limit 256Mi. Nếu chính ứng dụng cần 180Mi memory rồi ghi 200Mi data vào tmpfs, tổng nhu cầu vượt limit trong mô hình đơn giản; không thể tin Pod an toàn vì `sizeLimit` của tmpfs cũng bằng memory limit.

### 19.5. Quan sát nếu đã deploy trong lab

~~~sh
# CHỈ trong namespace lab được cấp quyền; read-only inspection.
kubectl -n lab get pods -l app=orders-api -o wide
kubectl -n lab top pod --containers
kubectl -n lab get pods -l app=orders-api \
  -o custom-columns='POD:.metadata.name,PHASE:.status.phase,IMAGE:.spec.containers[*].image'
~~~

Đọc `kubectl describe pod` của Pod cụ thể để xem effective resource settings/events. Lưu ý Kubernetes Pod Pending do insufficient resource có thể chưa có metrics; không coi `kubectl top` thiếu output là request bằng 0.

### 19.6. Câu hỏi review

1. Vì sao setting `resources.limits.cpu` không tương đương CPU request?
2. `emptyDir.sizeLimit` có áp cho container logs và writable layer không?
3. Nếu image dùng `/var/cache` mà rootfs read-only, xử lý thế nào?
4. Bản manifest có khai PID limit chưa? Ở cluster có thể quản lý PIDs bằng đâu?
5. Nếu namespace ResourceQuota giới hạn total requests, Pod có thể bị reject dù node còn capacity không?
6. Vì sao liveness probe có thể fail khi CPU throttling?
7. Làm cách nào xác nhận Pod chạy đúng image digest và runtime values?

### 19.7. Đáp án ngắn

- Limit CPU là runtime bandwidth cap; request phục vụ scheduling/relative allocation.
- `emptyDir.sizeLimit` áp riêng volume; logs và writable layer nằm ở các accounting paths khác.
- Dùng mount writable kiểm soát, sửa app path/permission hoặc thay design, không tắt read-only rootfs vô điều kiện.
- PIDs thường là kubelet/Pod cgroup limit, không phải `resources.limits.pids` container resource thông dụng.
- ResourceQuota có thể reject; xem quota, LimitRange và Events.
- Probe cần thời gian CPU để trả lời, throttling/GC có thể làm timeout.
- Đối chiếu Pod spec, runtime cgroup evidence, imageID/digest, events và metrics có thời điểm.

## 20. Bài lab C — Tính capacity, requests và limits cho nhiều replicas

### 20.1. Đề bài

Một Deployment gồm API và telemetry sidecar. Số replicas ban đầu `6`, HPA có thể tăng lên `15`. Một node pool có node allocatable (sau khi trừ phần resource reserve được công bố) giả định mỗi node là `3,5 CPU` và `7Gi memory`; phần `ephemeral-storage allocatable` cần lấy từ node inventory thay vì tự suy từ tổng disk vật lý.

| Container | CPU req | CPU limit | Memory req | Memory limit | Ephemeral req | Ephemeral limit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| API | 250m | 1000m | 256Mi | 512Mi | 512Mi | 1Gi |
| Telemetry sidecar | 50m | 200m | 64Mi | 128Mi | 128Mi | 256Mi |
| **Tổng mỗi Pod** | **300m** | **1200m** | **320Mi** | **640Mi** | **640Mi** | **1280Mi** |

Giả định không có init container dùng vượt effective request, không có Pod overhead bổ sung và scheduling/resource policies khác để **tập trung vào phép tính**. Trong cluster thật phải cộng các yếu tố đó.

### 20.2. Tính tổng requests với 6 replicas

CPU requests:

\[
6 \times 300m = 1800m = 1{,}8\text{ CPU}
\]

Memory requests:

\[
6 \times 320\text{ MiB} = 1920\text{ MiB} = 1{,}875\text{ GiB}
\]

Ephemeral requests:

\[
6 \times 640\text{ MiB} = 3840\text{ MiB} = 3{,}75\text{ GiB}
\]

Các con số này là tổng requests ở **application containers** của 6 replicas; không phải actual usage hoặc reserved physical memory theo nghĩa tuyệt đối.

### 20.3. So sánh với tổng limits

CPU limits của 6 Pods:

\[
6 \times 1200m = 7200m = 7{,}2\text{ CPU}
\]

Memory limits:

\[
6 \times 640\text{ MiB} = 3840\text{ MiB} = 3{,}75\text{ GiB}
\]

Ephemeral limits:

\[
6 \times 1280\text{ MiB} = 7680\text{ MiB} = 7{,}5\text{ GiB}
\]

**Tổng CPU limits lớn hơn CPU allocatable của một node** không tự có nghĩa không schedule được, vì scheduler xét requests và khả năng node thực. Tuy nhiên nếu nhiều Pods burst cùng lúc, chúng có thể tranh CPU/throttle. Memory limits cũng có thể vượt physical RAM trong cluster lớn và khiến pressure khi nhiều containers cùng dùng tới trần.

### 20.4. HPA tăng lên 15 replicas

| Tài nguyên | Requests 15 Pods | Giới hạn 15 Pods |
| --- | ---: | ---: |
| CPU | `15 × 300m = 4,5 CPU` | `15 × 1,2 = 18 CPU` |
| Memory | `15 × 320Mi = 4800Mi` | `15 × 640Mi = 9600Mi` |
| Ephemeral | `15 × 640Mi = 9600Mi` | `15 × 1280Mi = 19200Mi` |

Chỉ xét CPU requests, một node allocatable 3,5 CPU **không thể** nhận toàn bộ 15 Pods theo giả định tổng requests 4,5 CPU. Cần thêm node capacity hoặc giảm request sau khi đo/test. Nhưng chưa thể kết luận 2 nodes là đủ cho HA: nếu **một node hỏng**, phải xem số Pods/requirements còn lại, Pod anti-affinity, volume topology và node pool availability.

### 20.5. Yêu cầu học viên

1. Tính requests/limits cho `3`, `6`, `10` và `15` replicas.
2. Giải thích vì sao CPU limit không phải CPU scheduling request.
3. Đặt một phương án phân bố Pods trên 2 nodes có anti-affinity, và nêu điều gì xảy ra khi mất 1 node.
4. Nêu những thành phần chưa được tính: Pod overhead, init containers, DaemonSets, node reservation, runtime logs, image stores, PVCs.
5. Đề xuất namespace ResourceQuota tránh HPA làm quá tải tenant khác.
6. Nếu sidecar memory tăng từ 64Mi typical lên 150Mi, hãy mô tả limit/requests cần đo lại và ảnh hưởng QoS.
7. Giải thích vì sao ephemeral storage cần inventory riêng, không suy từ memory/CPU allocatable.

### 20.6. Đáp án định hướng

Không đặt các requests quá thấp chỉ để tăng Pod density; yêu cầu scheduling nên phản ánh workload usage và failover plan. Giảm CPU hard limit có thể tăng throttling; tăng memory limit có thể giảm OOM ở peak nhưng tăng rủi ro node pressure. Trong mọi trường hợp, cần đối chiếu **measurements + SLO + quotas + node allocatable**, không chỉ phép nhân.

## 21. Bài lab D — Phân biệt bốn dạng sự cố bằng event timeline

### 21.1. Bộ sự kiện mô phỏng

Học viên nhận bốn incidents độc lập trong namespace thử nghiệm:

**Incident A — API chậm:**

~~~text
12:05  RPS +60%; P99 tăng từ 120ms lên 1.4s.
12:06  CPU usage gần 500m; cfs throttled_periods tăng nhanh.
12:07  Memory ổn định, không có OOMKills.
12:08  Node CPU còn available theo metrics tổng.
~~~

**Incident B — Container restart:**

~~~text
13:10  Container memory.current tăng từ 180Mi lên 254Mi.
13:11  memory.max=268435456; memory.events oom_kill tăng.
13:11  Container status terminated.reason=OOMKilled.
13:12  kubelet restart container; logs cho thấy batch payload tăng.
~~~

**Incident C — Không tạo được worker thread:**

~~~text
14:20  Application error: unable to create native thread.
14:20  pids.current=127; pids.max=128.
14:20  pids.events max counter từ 1 tăng lên 23.
14:21  CPU/memory usage chưa chạm các hard limits tương ứng.
~~~

**Incident D — Pod bị evict:**

~~~text
15:30  Node DiskPressure=True.
15:31  Kubelet event: Pod evicted due to local ephemeral storage pressure.
15:32  API logs tăng ~10x; emptyDir usage cũng tăng.
15:33  Không có OOMKilled; một số Pods khác bị ảnh hưởng.
~~~

Tất cả số liệu chỉ là **mô phỏng**; không cần chạy tải cao hoặc làm mất khả dụng hệ thống.

### 21.2. Nhiệm vụ

Cho từng incident:

1. Xác định resource chính, node/container/Pod scope và **bằng chứng trực tiếp**.
2. Phân biệt một metric quan sát được và giả thuyết root cause.
3. Đề xuất một mitigation tạm thời không phá trust/security policy.
4. Đề xuất root-cause fix/test và chỉ số xác nhận hiệu quả.
5. Cần thu thập dữ liệu gì thêm để xác định có input abuse/attack hay chỉ workload tăng hợp lệ?
6. Cách giới hạn đang áp có giảm blast radius nhưng tạo availability trade-off gì?

### 21.3. Đáp án khung

| Incident | Xác định | Mitigation phù hợp | Fix và bằng chứng sau xử lý |
| --- | --- | --- | --- |
| A | CPU throttling/latency; quota có thể thấp so với burst | Phân phối tải, điều chỉnh CPU quota có giám sát, rate limit nếu abuse | Profiling, concurrency, P99 và throttling trends |
| B | Container cgroup OOMKilled | Giới hạn batch/concurrency, cân nhắc tăng limit có capacity | Heap/native allocations, memory leak fix, test peak |
| C | PIDs limit reached | Giảm workers/retries, giữ service ổn định | Bounded thread pool, pids.events ngừng tăng |
| D | Node DiskPressure/eviction | Giảm log rate, làm việc với SRE để xử lý storage | Log rotation, emptyDir sizing, node disk/inode alerts |

Không kết luận “kẻ tấn công” chỉ từ bốn events; cần correlation với request IDs, authentication actors, source inputs, deployments và runtime security telemetry.

### 21.4. Rubric

| Tiêu chí | Điểm |
| --- | ---: |
| Phân biệt OOMKilled/throttle/PIDs denial/DiskPressure | 4 |
| Xác định scope và pressure evidence | 2 |
| Mitigation an toàn, không nới đặc quyền vô cớ | 2 |
| Root cause validation và chống tái diễn | 2 |
| **Tổng** | **10** |

## 22. Runbook vận hành khi container hoặc node cạn tài nguyên

### 22.1. Mục tiêu của runbook

Khôi phục **tính khả dụng** mà không gây hậu quả phụ như xóa bằng chứng, dọn dữ liệu người dùng, cấp đặc quyền host hoặc tắt toàn bộ kiểm soát bảo mật. Khi có nghi ngờ DoS hoặc process bất thường, mở điều tra bảo mật song song với xử lý capacity.

### 22.2. Giai đoạn 1 — Xác nhận điều gì đang hỏng

1. Xác định application, namespace, cluster, node, container, image digest và thời điểm bắt đầu.
2. Xem Pod state, termination reason, events, node conditions và runtime cgroup metrics.
3. Phân loại resource: CPU quota/throttling, memory cgroup OOM, PIDs limit, ephemeral disk pressure, PVC full, inode exhaustion hoặc I/O contention.
4. Xác định phạm vi: một container, tất cả containers của Pod, node pool, whole cluster hay storage backend.
5. Ghi source requests/limits, LimitRange, ResourceQuota, kubelet/runtime configuration.
6. Đối chiếu gần nhất: deployment/config, traffic, feature flag, batch, autoscale, storage/retry policy.
7. Ghi rõ điều gì đã quan sát, điều gì mới là giả thuyết.

### 22.3. Giai đoạn 2 — Bảo toàn thông tin

Trước khi restart/dọn:

- Lưu references tới logs, metrics, traces, cgroup counters và Kubernetes events theo quy định phân quyền.
- Ghi timestamps, Pod/container IDs, image digest và node inventory.
- Nếu nghi exploit/cryptomining, bảo toàn process/network/file metadata theo playbook SOC, không chạy các lệnh có thể xóa dấu vết.
- Không thu hoặc chia sẻ raw secrets, customer payloads hoặc tokens tràn lan trong ticket.
- Nếu node chịu áp lực nghiêm trọng, phối hợp incident commander và SRE để cân bằng evidence preservation với khôi phục availability.

### 22.4. Giai đoạn 3 — Giảm tải/tác động

| Loại | Có thể cân nhắc | Tránh |
| --- | --- | --- |
| CPU contention/throttling | Rate limit, giảm concurrency, scale hợp lý, chỉnh quota có test | Gỡ mọi CPU limits không có capacity plan |
| Memory OOM | Giảm batch size, tạm giảm load, sửa leak, điều chỉnh limit sau đo | `--oom-kill-disable` không có hard cap |
| PID exhaustion | Giảm threads/workers, chặn retry storm, bổ sung PIDs policy | Tắt mọi PID limits hoặc chạy fork test trên prod |
| Ephemeral disk pressure | Giảm log volume, log rotation, cleanup do owner phê duyệt, thêm node capacity | Xóa bừa `/var/lib/kubelet` hoặc runtime store |
| PVC full | Dừng/giảm ingestion, tăng capacity theo CSI, retention có backup | Xóa dữ liệu khách hàng không backup |
| I/O saturation | Hạn job concurrency, tách noisy workloads, storage QoS | Chỉ tăng disk size rồi xem đã giải quyết throughput |

Mọi thay đổi cần xét **business impact và rollback**: ví dụ scale thêm replicas có thể làm database quá tải, logs nhiều hơn và disk pressure nặng hơn.

### 22.5. Giai đoạn 4 — Chữa nguyên nhân gốc

- Vá lỗi parser/DoS hoặc input amplification.
- Tối ưu heap/GC, bounded caches, thread pool và queue workers.
- Chuẩn hóa requests/limits theo measured peak và SLO.
- Sửa log rotation, disk cleanup lifecycle, emptyDir/PVC design.
- Cấu hình kubelet Pod PIDs và namespace ResourceQuota theo policy.
- Tách node pool cho workloads nhiều CPU/I/O hoặc untrusted CI.
- Thêm pressure alerts, HPA/Cluster Autoscaler capacity management và admission defaults.
- Xem lại runtime privilege nếu container được truy cập host filesystem/socket không cần thiết.

### 22.6. Giai đoạn 5 — Xác minh

Một sự cố được coi là giải quyết khi:

1. Service trả lời đúng SLO/health/availability dưới traffic đại diện.
2. CPU throttling, OOMKills, denied forks và disk/inode pressure đã giảm về vùng chấp nhận.
3. Running Pods có đúng image digest/config/resource limits được phê duyệt.
4. Không còn Pods Evicted/restart loops ngoài expected workflows.
5. Namespace quota/node allocatable vẫn có headroom cho rollout/failover.
6. Thay đổi không nới quyền `privileged`/root/hostPath/Secret hoặc làm mất policy.
7. Evidence và root-cause ticket có owner, regression tests và monitoring.

### 22.7. Khi nào mở quy trình security incident?

Không phải mọi resource issue đều là tấn công. Nhưng cần phối hợp SOC/DevSecOps khi có:

- Process lạ, binary/image digest không được duyệt.
- Traffic/source inputs bất thường hoặc API abuse có mô thức rõ.
- Crypto-mining workloads/containers chạy ngoài change process.
- Privileged container, runtime socket, cloud token hoặc mount bị sử dụng trái phép.
- Logs bị xóa hoặc registry/CI/policy bị chỉnh cùng thời điểm resource spike.
- Dấu hiệu exfiltration hoặc persistence đi cùng resource exhaustion.

Runbook availability tập trung khôi phục hệ thống; incident response thêm evidence chain, scope credentials, forensic và notification theo chính sách.

## 23. Những ngộ nhận phổ biến về giới hạn runtime

| Ngộ nhận | Thực tế cần nhớ |
| --- | --- |
| “Có image scan/SBOM là đã bảo vệ khỏi resource DoS.” | Scanner phát hiện lỗ hổng đã biết; không thay limits, input bounds hay monitoring. |
| “Container không dùng root thì không thể gây quá tải node.” | Non-root vẫn có thể tiêu CPU, RAM, PIDs và disk được cấp. |
| “Kubernetes request là CPU/RAM đã được cấp riêng tuyệt đối.” | Request phục vụ scheduling/định hướng phân bổ; không phải hard cap hoặc bảo đảm độc quyền. |
| “CPU limit 500m nghĩa process chỉ được chạy trên nửa một core cố định.” | CFS quota quản lý CPU time theo period; threads có thể chạy nhiều cores rồi throttle. |
| “CPU shares=512 nghĩa sử dụng tối đa 50% một CPU.” | Shares/weight là ưu tiên tương đối khi tranh chấp, không phải hard ceiling. |
| “Node còn CPU rảnh thì Pod không thể bị CPU throttling.” | Cgroup quota có thể hết dù node có cores idle. |
| “CPU utilization dưới 100% limit nghĩa không có throttling.” | Burst trong ngắn hạn có thể bị throttle dù average thấp. |
| “Tăng CPU limit luôn làm API nhanh hơn.” | Nếu bottleneck là I/O, lock, network hoặc DB, CPU limit không phải nguyên nhân. |
| “Có CPU hard cap sẽ giữ toàn bộ hệ thống an toàn trước traffic DoS.” | Giảm blast radius, nhưng API trong chính quota có thể vẫn không đáp ứng request hợp lệ. |
| “HPA dựa trên CPU limit.” | CPU utilization phổ biến của HPA tính theo request, không phải limit. |
| “HPA scale nhiều replicas chữa mọi CPU throttling.” | Per-request CPU-bound, node capacity, downstream bottleneck và quotas có thể cản. |
| “Memory request 256Mi nghĩa kernel giết khi process dùng 257Mi.” | Hard memory limit mới là boundary; request khác semantics. |
| “Memory limit 256Mi bảo đảm app có 256Mi RAM vật lý riêng.” | Đó là trần usage/accounting; node pressure/eviction vẫn có thể xảy ra. |
| “Heap usage thấp hơn limit nghĩa không thể OOM.” | Native allocations, stack, page cache và tmpfs cũng có thể tính vào memory. |
| “OOMKilled luôn là memory leak.” | Có thể do peak batch, tmpfs, đổi config/concurrency, native allocations. |
| “Exit code 137 luôn do OOM.” | Cần termination reason/events; signal kill có nhiều nguyên nhân. |
| “Guaranteed QoS không bao giờ bị OOM/eviction.” | Container vẫn có hard limit; node/system pressure có thể ảnh hưởng. |
| “`memory.high` tương đương `memory.max`.” | `memory.high` là boundary reclaim/throttling ở cgroup v2; `memory.max` là hard limit. |
| “Bật swap luôn giải quyết OOM mà không ảnh hưởng latency.” | Swap có thể tăng tail latency và phụ thuộc kernel/kubelet/runtime policy. |
| “`--oom-kill-disable` là biện pháp bảo mật cần bật.” | Có thể làm host thiếu memory nghiêm trọng nếu dùng sai. |
| “PIDs là số processes trong output `ps`.” | PIDs cgroup tính tasks/threads theo semantics, không chỉ ứng dụng process. |
| “10000 goroutines = 10000 Linux PIDs.” | Goroutines không ánh xạ 1-1 với Linux threads; cần đo actual tasks. |
| “PID limit 10 đủ vì container chỉ chạy một process.” | Một process có thể tạo nhiều threads, subprocess và healthcheck helpers. |
| “Đạt PIDs limit thì kernel tự OOMKilled container.” | Task creation có thể bị từ chối, không giống memory OOM. |
| “`ulimit nproc` thay `--pids-limit` hoàn toàn.” | RLIMIT_NPROC và PIDs cgroup khác scope/semantics. |
| “Có thể đặt `resources.limits.pids` như CPU trong mọi Kubernetes.” | PIDs thường được quản lý ở kubelet/Pod cgroup; không phải resource field chuẩn phổ biến. |
| “`limits.ephemeral-storage: 1Gi` cấm mọi ghi sau 1 GiB.” | Kubelet accounting/eviction không phải universal filesystem hard quota cho mọi path. |
| “Ephemeral-storage limit cũng giới hạn PVC.” | PVC do storage backend/capacity/quota riêng quản lý. |
| “`emptyDir.sizeLimit` giới hạn logs và writable layer.” | Nó gắn với volume cụ thể; logs/layers có cơ chế accounting riêng. |
| “`emptyDir.medium: Memory` không tốn memory vì là volume.” | Tmpfs sử dụng RAM/cgroup accounting và có thể gây OOM. |
| “Ổ đĩa còn byte trống thì không thể ENOSPC.” | Hết inodes hoặc volume quota vẫn có thể trả ENOSPC. |
| “Disk size cap và disk IOPS/throughput cap là cùng một thứ.” | Dung lượng, bytes/s và IOPS khác nhau, cần đúng controller/backend. |
| “`--storage-opt size` chạy trên mọi Docker storage driver.” | Hỗ trợ tùy driver/backing filesystem/quota configuration. |
| “`kubectl top` không hiển thị nghĩa container dùng 0 CPU.” | Metrics API có thể chưa hoạt động hoặc không có quyền. |
| “Pod `Evicted` nghĩa container OOMKilled.” | Eviction có thể do node memory/disk/PID pressure; xem reason/events. |
| “Pod Pending nhưng dashboard còn RAM rảnh là scheduler lỗi.” | Requests, taints, affinity, quotas, volume topology vẫn có thể chặn. |
| “ResourceQuota giới hạn một Pod bằng hard memory cgroup.” | Namespace quota kiểm tổng resource requests/limits/objects, không thay container cgroup. |
| “LimitRange sẽ cập nhật mọi Pod đang chạy khi sửa default.” | Defaulting áp qua admission cho objects mới hoặc thay đổi được quản lý, không mặc định retroactive. |
| “Một Pod có limits thì nhiều Pods không thể làm node cạn tài nguyên.” | Tenant có thể tạo nhiều Pods; cần tổng quota, IAM và capacity planning. |
| “Giới hạn càng thấp càng an toàn.” | Quá thấp gây throttling, OOM, Probe failures và restart storm, giảm availability. |
| “Chỉ cần Docker CLI in giá trị limit là kernel luôn enforce.” | Rootless/cgroup delegation/version có thể khác; cần effective cgroup verification. |
| “Dọn `/var/lib/kubelet` là cách nhanh sửa DiskPressure.” | Có thể phá kubelet/runtime state và forensic; cần quy trình GC do SRE quản lý. |
| “CPU cao hoặc disk đầy là bằng chứng đang bị hack.” | Có thể là bug, traffic hợp lệ hoặc cấu hình; cần correlation và evidence. |
| “Tăng quota là đã sửa CVE DoS.” | Quota chỉ giới hạn tác động; cần vá lỗi/input validation và đánh giá lại. |

## 24. Câu hỏi ôn tập có giải thích

**1. Resource limits hỗ trợ an ninh container theo cách nào?**  
Chúng giới hạn hoặc điều phối mức sử dụng CPU/memory/tasks/storage để giảm blast radius của lỗi hoặc abuse và giúp multi-tenant fairness. Không tự bảo vệ bí mật, sửa CVE hay ngăn attacker có quyền đọc dữ liệu.

**2. Cgroup v1 khác v2 ở đâu?**  
V1 có các controller/hierarchies riêng và các file như `cpu.cfs_quota_us`; v2 có hierarchy thống nhất và interface như `cpu.max`/`memory.max`/`pids.max`. Runtime/kernel configuration quyết định cách enforce và metrics.

**3. `cpu.max = 25000 100000` biểu diễn gì?**  
Quota 25.000 microseconds CPU execution trong period 100.000 microseconds, trung bình tương đương khoảng 0,25 CPU bandwidth. Điều này không pin threads vào một CPU cố định.

**4. CPU shares/weight có hard cap không?**  
Không. Nó điều chỉnh ưu tiên tương đối khi các cgroups tranh chấp; workload có thể dùng CPU rảnh nếu không có hard quota khác.

**5. Tại sao CPU throttling có thể xảy ra khi node idle?**  
Vì cgroup quota hết trong một period ngay cả khi các CPUs khác trên node rảnh. Xem CPU quota/period, threads, throttle metrics và latency.

**6. `requests.cpu: 200m` trong Kubernetes bảo đảm API có 0,2 CPU độc quyền không?**  
Không. Request ảnh hưởng scheduling và phân bổ tương đối, không tự khóa 0,2 CPU riêng theo nghĩa vật lý. CPUManager/exclusive assignments là cấu hình riêng có điều kiện.

**7. `limits.cpu: 500m` tương đương gì?**  
Thường áp CPU bandwidth quota tương đương 0,5 CPU. Nếu workload cần thêm trong một period, nó có thể bị throttle; đó không phải bảo đảm latency.

**8. Vì sao không nên đặt CPU hard limit quá thấp cho API latency-sensitive?**  
Burst ngắn hoặc nhiều threads có thể cạn quota sớm, làm request queueing, timeouts, probe failures. Cần test P95/P99 và đo throttling.

**9. Memory request khác memory limit như thế nào?**  
Request góp vào scheduling/QoS; hard limit quyết định một boundary runtime, có thể kích hoạt cgroup OOM khi không thể reclaim đủ.

**10. OOMKilled có nhất thiết cho thấy memory leak không?**  
Không. Startup spikes, tmpfs, high concurrency, native allocations, batch payload hoặc hard limit quá thấp đều có thể gây OOM.

**11. Vì sao application heap thấp vẫn có thể OOM?**  
Memory accounting còn gồm stack/native allocations, file cache, kernel/slab và tmpfs. Metrics heap không đo tất cả usage trong cgroup.

**12. `emptyDir.medium: Memory` được tính theo storage hay RAM?**  
Nó dùng tmpfs và thường bị account vào memory cgroup; phải tính đồng thời memory limit và volume sizeLimit.

**13. Guaranteed Pod có bao giờ bị OOMKilled không?**  
Có. Guaranteed không loại hard memory limit và không bảo đảm trong mọi node pressure/eviction scenario.

**14. Exit code 137 có đủ để khẳng định OOM không?**  
Không. Cần termination reason (ví dụ OOMKilled), cgroup memory events và node/kernel logs phù hợp.

**15. PIDs controller đếm những gì?**  
Nó đếm tasks, bao gồm nhiều threads/processes trong cgroup; không chỉ đếm PID1 hoặc process names.

**16. Khi chạm `pids.max`, điều gì xảy ra?**  
Tạo task mới có thể bị từ chối, làm fork/clone/new thread lỗi. Không nhất thiết phát sinh OOMKilled.

**17. PIDs limit có thể cấu hình bằng `resources.limits.pids` ở Pod trong mọi cluster không?**  
Không. Pod PIDs thường là kubelet/node cgroup policy; xác minh cluster/runtime. Container resources có hỗ trợ chuẩn thông dụng CPU/memory/ephemeral-storage, không nên tự thêm unsupported keys.

**18. Vì sao rootless container cần kiểm chứng resource limits?**  
Việc áp cgroup controllers có thể phụ thuộc cgroup v2/systemd delegation và quyền của runtime; một số limit có thể không hỗ trợ hoặc cảnh báo.

**19. `ephemeral-storage` gồm những phần nào?**  
Kubelet thường theo dõi writable layers, container logs, disk-backed emptyDir theo storage layout/measurement mode; không tự bao gồm mọi PVC, hostPath hoặc bytes ở registry.

**20. Vì sao `emptyDir.sizeLimit: 1Gi` không thay `limits.ephemeral-storage`?**  
SizeLimit gắn volume cụ thể; Pod/container ephemeral accounting gồm những nguồn usage khác. Cả hai còn chịu giới hạn measurement và eviction semantics.

**21. Vì sao Pod bị Evicted dù container memory chưa vượt limit?**  
Node có thể MemoryPressure/DiskPressure/PIDPressure, kubelet evict để bảo vệ node. Xem Pod event reason, QoS, request và node conditions.

**22. `No space left on device` có thể do gì ngoài đầy bytes?**  
Hết inodes, filesystem quota, PVC/backend capacity, emptyDir limit hoặc nodefs pressure. Phải xác định mount thực của path lỗi.

**23. IOPS limit có được tạo bằng `limits.ephemeral-storage` không?**  
Không theo nghĩa mặc định. Ephemeral storage giới hạn/đo capacity; IOPS/throughput cần cgroup I/O hoặc storage-backend QoS khi được hỗ trợ.

**24. Docker `--storage-opt size` có dùng được trên mọi host không?**  
Không. Tùy storage driver, backing FS, project quota và runtime config; cần xác minh và test trên nền tảng thật.

**25. ResourceQuota khác LimitRange như thế nào?**  
Quota kiểm tổng resources/objects trong namespace; LimitRange đặt min/max/default cho từng container/Pod trong phạm vi hỗ trợ. Chúng bổ trợ nhưng không thay host cgroups.

**26. Vì sao Pod có thể Pending dù node còn CPU usage thấp?**  
Scheduler dựa requests/allocatable và constraints; quota, taints, affinity hoặc storage binding cũng có thể ngăn schedule.

**27. HPA CPU utilization dựa trên request hay limit?**  
Trong cách tính CPU utilization thông dụng, mẫu số là CPU request; nếu request sai, autoscale có thể phản ứng sai.

**28. Vì sao scale thêm replicas có thể làm sự cố tệ hơn?**  
Nhiều Pods tăng tổng CPU/memory/log/disk và connections tới downstream, trong khi database/queue có thể đã quá tải. Cần xem bottleneck và capacity.

**29. Metrics nào giúp chẩn đoán CPU throttling?**  
Cgroup `cpu.stat` hoặc cAdvisor throttled periods/time khi có, kết hợp CPU usage, concurrency và P95/P99 latency.

**30. Metrics nào cho thấy PIDs cap bị chạm?**  
`pids.current`, `pids.max`, `pids.events max` counter tăng và application errors liên quan fork/thread creation.

**31. Có thể xem CPU/memory qua `kubectl top` rồi kết luận disk ổn không?**  
Không. `kubectl top` thường chỉ hiển thị CPU/memory; disk/PVC/inode/I/O cần kubelet/node/CSI/observability metrics riêng.

**32. Nếu có lỗ hổng giải nén archive, tăng RAM/CPU limit có đủ?**  
Không. Cần giới hạn input/expanded size/file count/depth, timeout, streaming, sandbox, rate limiting và patch root cause. Limits chỉ giảm hoặc định hình hậu quả.

**33. Vì sao cần theo dõi container logs trong ephemeral budget?**  
Log storm có thể chiếm node storage và gây eviction/pressure, kể cả app không ghi file vào `/tmp`.

**34. Có nên chạy fork bomb hoặc stress-ng không giới hạn để kiểm tra PIDs/CPU limits?**  
Không trong shared environments. Dùng inspect/cgroup counters, model và lab VM cô lập được phê duyệt; thử boundary có rủi ro đáng kể cho host.

**35. Làm sao phân biệt OOMKilled và Evicted?**  
Xem container termination reason/cgroup OOM counters và Pod reason/events/node pressure; OOMKilled là termination theo memory handling, eviction là kubelet giải phóng node resources theo chính sách.

**36. Tại sao không nên tắt OOM killer cho container có memory leak?**  
Vì có thể chuyển nguy cơ từ container sang host, làm node thiếu RAM và phá availability toàn hệ thống; fix leak và đặt hard cap hợp lý tốt hơn.

**37. Một workload có GPU/CPU pinning có được hưởng CPUManager static chỉ vì CPU request lớn?**  
Không. Chính sách CPUManager, QoS, integer CPU requests/limits, topology và node config phải phù hợp; cần xem version và actual assignments.

**38. Khi nào cần kiểm một ancestor cgroup?**  
Khi container settings có vẻ hợp lý nhưng usage vẫn bị giới hạn vì Pod/parent cgroup hoặc systemd slice có resource ceiling chặt hơn.

**39. `ReadOnlyRootFilesystem` có ngăn file trên PVC bị ghi đầy?**  
Không. PVC mount writable vẫn có permissions và capacity riêng; cần storage quota/retention/monitoring.

**40. Làm sao khẳng định resource controls có hiệu lực?**  
Đối chiếu desired API config, effective runtime/cgroup settings, resource usage/events/pressure dưới workload đại diện, node policies và logs; không chỉ nhìn một YAML field.

## 25. Checklist triển khai production và hồ sơ kiểm chứng

### 25.1. Bảo vệ tài nguyên ở mức container/Pod

- [ ] **Threat model:** đã xem các đường resource abuse/DoS có thể xuất phát từ API, queue, file upload, batch job và CI build.
- [ ] **Workload classification:** CPU-bound, latency-sensitive, memory-heavy, thread/process-heavy, temporary-disk-heavy hoặc I/O-bound đã được phân loại.
- [ ] **Container budget:** mọi application containers và sidecars có CPU/memory requests/limits phù hợp policy.
- [ ] **CPU measurement:** đã đo throttling, average/burst usage và P95/P99 trước khi chốt CPU limits.
- [ ] **CPU weight/quota:** không nhầm CPU shares/weight với hard ceiling.
- [ ] **Memory profile:** tính heap, native allocations, stack, page cache, tmpfs và peak input/concurrency.
- [ ] **Memory hard cap:** limit và application behavior khi OOM đã được kiểm thử có phạm vi.
- [ ] **Swap policy:** xác nhận cấu hình host/kernel/runtime và latency impact nếu swap cho phép.
- [ ] **PIDs:** có quy trình giới hạn/quan sát Pod PIDs theo kubelet/runtime; headroom đủ cho threads và helpers.
- [ ] **Root filesystem:** read-only rootfs khi phù hợp; writable mounts được xác định rõ và quản lý.
- [ ] **Temporary disk:** `emptyDir` disk/tmpfs có sizeLimit và cleanup logic theo loại tài nguyên.
- [ ] **Ephemeral storage:** requests/limits và accounting/eviction support đã xác minh trên node thực.
- [ ] **PVC/hostPath:** volume capacity/permissions/storage quota tách biệt, không suy từ ephemeral-storage.
- [ ] **I/O:** IOPS/throughput/latency được quan sát nếu workload có thể tạo noisy-neighbor.
- [ ] **Inodes:** monitor inode usage ngoài free bytes, đặc biệt với file tạm/log/cache.
- [ ] **Input bounds:** giới hạn upload/body/decompression depth/job concurrency/retry budgets.
- [ ] **Least privilege:** non-root, drop capabilities, seccomp/LSM, RBAC và network policy không bị nới khi sửa resource errors.
- [ ] **Probes:** startup/readiness/liveness có thời gian phù hợp CPU throttling/GC và không tạo restart storms.
- [ ] **Actual runtime:** cgroup/controller limits được kiểm chứng thay vì chỉ tin API spec.

### 25.2. Cluster-level và multi-tenant governance

- [ ] **Node allocatable:** đã tính kube/system reserved, DaemonSets, Pod overhead và capacity failover.
- [ ] **Namespace quota:** có ResourceQuota cho tổng Pods, CPU/memory/ephemeral requests/limits phù hợp tenant.
- [ ] **Default policies:** LimitRange/admission defaults đã được review để không tự gây CPU throttling/OOM.
- [ ] **Pod PIDs limits:** kubelet/node policy và monitoring được quản lý, không giả định có `resources.limits.pids`.
- [ ] **Placement:** taints, affinities, topology spread, dedicated pools phù hợp reliability và isolation.
- [ ] **Overcommit policy:** CPU burst và memory pressure được cân nhắc riêng, không áp một tỷ lệ tùy tiện.
- [ ] **Autoscaling:** HPA/VPA/cluster autoscaler phù hợp requests, downstream capacity và quotas.
- [ ] **Storage layouts:** biết nodefs/imagefs/containerfs và PVC/CSI usage, garbage collection/eviction behavior.
- [ ] **Registry/image GC:** tránh image storage làm đầy node và mất artifacts cần pull/rollback.
- [ ] **Node pressures:** MemoryPressure/DiskPressure/PIDPressure có cảnh báo và runbook.
- [ ] **Rootless/cgroups:** các controller cần thiết đã được delegated/enforced nếu dùng rootless.
- [ ] **Tenant IAM:** không để một tenant tạo workloads vô hạn hoặc chạy privileged jobs trên production nodes.
- [ ] **Upgrade process:** thay kubelet/runtime/kernel/cgroup mode được thử lại trước khi tin limits.

### 25.3. Observability, security và incident response

- [ ] **Metrics:** CPU usage/throttling, memory usage/OOM, PIDs current/max/denials, ephemeral disk/inodes/I/O có nguồn đo.
- [ ] **Alerts:** có threshold/duration gắn với SLO và tốc độ tăng, không chỉ một snapshot.
- [ ] **Application context:** gắn request IDs, payload classes, queue depth, concurrency và latency với resource metrics.
- [ ] **Runtime evidence:** Pod/container image digest, resource config revision, node/kernel/runtime version có thể truy vết.
- [ ] **Security detections:** có khả năng điều tra process lạ, cryptomining, DoS traffic và policy drift.
- [ ] **Retention:** metrics/logs/events đủ thời gian để phân biệt nguyên nhân và cảnh báo, không lưu secrets tràn lan.
- [ ] **Incident roles:** app owner, SRE/platform, security/IR và storage owner được phân công.
- [ ] **Containment:** có biện pháp giảm tải phù hợp từng resource mà không phá node/volumes.
- [ ] **Evidence preservation:** không dọn logs/PVC/host caches trước khi cần điều tra nếu nghi sự cố bảo mật.
- [ ] **Recovery:** có canary/rollout/rollback policy và capacity headroom.
- [ ] **Postmortem:** root cause, mitigation, regression tests và owner/due dates rõ ràng.
- [ ] **Patch management:** nếu vấn đề liên quan CVE hoặc thư viện xử lý input, patch image/node đúng lớp và re-scan/verify.

### 25.4. Phiếu resource sizing cho một service

| Trường | Nội dung cần điền |
| --- | --- |
| Service/workload | Tên Deployment/Pod/Job, namespace và owner |
| Artifact/runtime | Final image digest, platform, node kernel/container runtime |
| Workload character | CPU-bound, memory-heavy, process count, I/O hoặc mixed |
| Load profile | RPS/jobs, concurrency, payloads, peak window và data source |
| CPU measurements | Average/P95 peaks, throttling, CPU quota, response latency |
| Memory measurements | Working set, heap/non-heap, OOM history, peak allocation |
| Tasks | Current/peak threads/processes, `pids.max` và denied forks |
| Disk | Writable layer/logs/emptyDir usage, inodes, PVC, I/O metrics |
| Requests | CPU/memory/ephemeral by container + effective Pod total |
| Limits | CPU/memory/ephemeral by container, PIDs enforced by cluster |
| Temp volumes | Paths, disk vs tmpfs, size limits, filesystem ownership |
| Node capacity | Allocatable, reserved, other workloads, failover budget |
| Autoscaling | HPA/VPA range, downstream constraints, quota headroom |
| Security controls | Non-root, caps, seccomp/LSM, network, input bounds |
| Evidence | Test run IDs, cgroup snapshots, metrics/traces and versions |
| Owner/approval | App, SRE/security, change and expiry of exceptions |
| Review triggers | Release update, traffic shift, memory leak, kernel/kubelet upgrade |

### 25.5. Mẫu ghi evidence có thể copy

~~~text
RESOURCE LIMIT REVIEW
Service/namespace/cluster:
Timestamp (UTC):
Owner and review approver:
Image digest / runtime version:
Node / architecture / cgroup mode:

Desired Kubernetes/Docker configuration:
  CPU request / limit / scheduling mode:
  Memory request / hard limit / swap policy:
  Pod/container PIDs cap and provenance:
  Ephemeral storage request / limit:
  emptyDir disk or tmpfs size:
  PVC, hostPath and external storage quotas:

Effective enforcement:
  cpu.max or cgroup-v1 equivalents:
  cpu.stat / throttling during representative load:
  memory.max / memory.current / memory.events:
  pids.max / pids.current / pids.events:
  io.stat / disk, inode, PVC metrics:
  kubelet policy / namespace quota / LimitRange:

Behavior validation:
  P50/P95/P99 latency and throughput:
  OOMKilled/restarts/events:
  Evicted/MemoryPressure/DiskPressure/PIDPressure:
  Queue backlog and downstream availability:
  Security baseline and permissions unchanged:

Risk and change:
  Observed issues vs unconfirmed hypotheses:
  Proposed mitigation/fix:
  Test and rollout evidence:
  Owner / deadline / rollback:
  Monitoring thresholds and re-review triggers:
~~~

**Không ghi raw credentials, Secret values hoặc dữ liệu khách hàng** vào phiếu. Dùng liên kết đến metrics/traces/audit được phân quyền. Nếu chưa có thực nghiệm, ghi `UNKNOWN` hoặc “chưa xác minh”, không điền PASS dựa trên dự đoán.

### 25.6. Điều kiện chấp nhận một policy resource limit

Một giới hạn nên được coi là **đã triển khai và kiểm chứng** khi:

1. Resource type được nền tảng hỗ trợ và policy có hiệu lực trong đúng phạm vi.
2. Request/limit có cơ sở từ measured workload, burst và capacity/failover plan.
3. Effective runtime/cgroup values được đối chiếu trên workloads/versions liên quan.
4. Kết quả không vi phạm SLO, không gây restart storm hoặc silent data loss khi chạm limit.
5. Namespace/tenant policies quản lý tổng Pods và node pressure.
6. Có monitoring/alerts và owner xử lý khi workload tăng đột biến.
7. Security posture (UID, capabilities, secrets, networking, mount restrictions) không bị suy giảm để làm test PASS.
8. Có cơ chế review lại sau traffic spike, patch image, thay runtime/kernel hoặc migration storage.

“Đặt CPU=500m, memory=256Mi, pids=128 cho mọi container” là **baseline minh họa**, không phải một chuẩn an toàn áp dụng cho tất cả workloads.

## 26. Kết luận: giới hạn đúng loại tài nguyên, đúng phạm vi, đúng mức

**CPU, bộ nhớ, số tiến trình và đĩa có cách được kernel/runtime quản lý khác nhau.** CPU quota có thể gây throttling; memory hard cap có thể dẫn đến OOM kill; PIDs cap có thể làm `fork`/thread creation thất bại; local ephemeral-storage có thể dẫn đến kubelet eviction; PVC capacity, inode và I/O có chính sách riêng. Những khác biệt này quyết định cách phát hiện, giảm thiểu và khôi phục một sự cố.

Trong Docker, cần kiểm `--cpus`, `--memory`, `--pids-limit` và filesystem/tmpfs storage controls trên cgroup/runtime thực. Trong Kubernetes, phải phân biệt **`requests` để scheduling** với **`limits` cho runtime**, dùng namespace ResourceQuota/LimitRange và node policies để quản lý multi-tenant; PIDs thường cần kubelet policy và disk cần phân biệt writable layers, logs, `emptyDir`, tmpfs, PVC và node filesystems. Mọi giá trị cần được kiểm chứng bằng metrics, events, actual cgroup settings và load tests có kiểm soát.

Giới hạn tài nguyên giúp giảm hậu quả của bug/DoS nhưng **không chữa nguyên nhân gốc**: thư viện dễ tổn thương vẫn phải vá, input không tin cậy vẫn phải validation/rate limit, secrets và quyền runtime vẫn phải hạn chế. Một thiết kế DevSecOps tốt kết hợp **least privilege + resource isolation + capacity planning + runtime observability + incident response**, để một container gặp sự cố không dễ làm mất khả dụng cả node hoặc cluster.
