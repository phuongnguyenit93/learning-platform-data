# Kiểm thử giới hạn tài nguyên và tác động tới workload lân cận

## 1. Vì sao giới hạn tài nguyên là một kiểm soát bảo mật?

Container được cách ly bằng namespace, cgroup, capabilities và cơ chế runtime, nhưng nhiều workload vẫn **dùng chung CPU vật lý, bộ nhớ node, filesystem, thiết bị lưu trữ và mạng**. Một ứng dụng lỗi, dependency không tin cậy hoặc request đắt đỏ có thể làm cạn tài nguyên và ảnh hưởng dịch vụ khác mà không cần đọc Secret, thoát container hay giành quyền root. Đây là nhóm rủi ro **từ chối dịch vụ (DoS), resource exhaustion và noisy neighbor**.

Ví dụ thực tế:

- Một Pod xử lý JSON không giới hạn độ sâu/độ lớn làm tăng CPU và bộ nhớ; Pod khác trên cùng node tăng độ trễ.
- Container bị giới hạn CPU quá thấp liên tục bị **throttling**, khiến readiness/liveness probe thất bại dù node chưa bão hòa.
- App ghi nhiều log hoặc file tạm vào writable layer/emptyDir, làm node thiếu ephemeral storage và kubelet eviction.
- Một tác vụ tạo quá nhiều processes/threads khiến PID cgroup hoặc node PID pressure cạn, kéo theo việc không tạo được process mới ở workload lân cận.
- Hai Pods cạnh tranh I/O trên cùng ổ/PVC backend, mặc dù CPU/memory requests và limits của chúng đều hợp lệ.
- Một service có memory request rất nhỏ nhưng limit cao khiến scheduler xếp nhiều workloads lên cùng node; khi các Pod tăng dùng RAM đồng thời, node pressure và eviction xuất hiện.
- Một HPA mở rộng replicas khi CPU utilization cao, nhưng namespace ResourceQuota hoặc tài nguyên node không đủ; bản thân autoscaling không bảo đảm bảo vệ workload khác.

Bài **“Kiểm thử giới hạn tài nguyên và tác động tới workload lân cận”** thuộc chương **Kiểm chứng bảo mật** của module **DEVSECOPS_CONTAINER_SECURITY**. Chủ đề kết nối thiết kế image tối thiểu, CVE/SBOM, chính sách Pod/Kubernetes, runtime monitoring và ứng phó sự cố với một câu hỏi quan trọng: **Một workload bị lỗi hoặc tăng tải trong phạm vi cho phép sẽ gây ảnh hưởng đến workload bên cạnh ở mức nào?**

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **request**, **limit**, **quota**, **QoS**, **throttling**, **OOMKilled**, **node-pressure eviction** và **noisy-neighbor contention**.
2. Nhận diện tài nguyên thực sự được cgroup kiểm soát và những tài nguyên cần kiểm soát riêng: CPU, memory, PIDs, ephemeral storage, I/O và network.
3. Đọc metadata và metrics liên quan trong **Docker Engine, cgroup v1/v2 và Kubernetes** mà không thay đổi cgroup của host.
4. Thiết kế thử nghiệm có **baseline, protected neighbor, bounded contender, guardrails, stop conditions, evidence** và repeatability.
5. Kiểm tra **ResourceQuota, LimitRange, securityContext, podAffinity, requests/limits** bằng cả positive và negative tests.
6. Thu nhận CPU throttling, memory events, Pod restarts/OOM/evictions, p95 latency và error rate; tránh suy luận quá mức từ một chỉ số.
7. Thực hành lab offline, Docker và Kubernetes staging với thời gian/tài nguyên tối đa thấp.
8. Quyết định GO/HOLD/ROLLBACK và lập runbook nếu bài kiểm tra phát hiện ảnh hưởng chéo hoặc mất coverage.

**Giới hạn an toàn:** Chỉ thực hiện lab trên máy Docker/cluster staging **được phép dùng** và namespace riêng. **Không** chạy stress-ng không giới hạn, fork bomb, cấp phát RAM đến OOM, ghi kín ổ, flood mạng hay tấn công tài nguyên trên production. Không tạo privileged/hostPID/hostNetwork/hostPath Pod, không mount Docker/containerd socket vào Pod, không tăng quota/node capacity chỉ để làm một negative test PASS. Thí nghiệm chủ động tạo tải chỉ dùng **CPU thấp, thời gian ngắn, tài nguyên giới hạn và dữ liệu giả**.

## 2. Mô hình đe dọa và ranh giới tác động

~~~mermaid
flowchart TD
    IN["Input hoặc job bất thường"] --> A["Container A: contender"]
    A --> CPU["CPU shares, quota, run queue"]
    A --> MEM["Node memory, page cache, swap"]
    A --> IO["Shared disk/CSI IOPS và latency"]
    A --> PID["PID/process/thread slots"]
    A --> NET["CNI/network bandwidth, conntrack"]
    CPU --> B["Container B: protected neighbor"]
    MEM --> B
    IO --> B
    PID --> B
    NET --> B
    RULE["cgroups, kubelet, quota, scheduling, policies"] --> CPU
    RULE --> MEM
    RULE --> PID
    OBS["Metrics, logs, events, probes"] --> DEC["Guardrails, containment, rollback"]
    B --> OBS
~~~

Một quy trình kiểm chứng cần xác định rõ:

- **Contender:** Workload có thể tăng sử dụng tài nguyên, có owner, identity, resource contract và cách dừng.
- **Protected neighbor:** Dịch vụ cần bảo vệ, có SLI/SLO và baseline trước thử nghiệm.
- **Shared boundary:** Cùng node CPU/memory, cùng filesystem/storage class, cùng CNI/network link, hay chỉ cùng namespace?
- **Resource budget:** Giới hạn cụ thể cho contender và quota namespace, giới hạn tổng thời gian/đồng thời.
- **Impact:** Thay đổi p95/p99, error rate, throughput, readiness, restarts, OOM events, CPU throttling, storage latency.
- **Containment:** Quy trình kết thúc Job, ngừng canary, scale down hoặc isolate theo quyền đã được phê duyệt.
- **Evidence:** Node, Pod UID, container ID, image digest, cấu hình trước/sau, event timestamps, metric source và confidence.

**Cùng namespace không nhất thiết cùng node.** Ngược lại, hai Pod cùng node vẫn có thể không chia sẻ cùng volume/disk backend. Một bài thử noisy neighbor phải **xác nhận đúng miền tài nguyên dùng chung** rồi mới giải thích kết quả.

## 3. Phân loại kiểm soát theo tài nguyên

| Tài nguyên | Docker/Linux | Kubernetes | Giới hạn của biện pháp |
| --- | --- | --- | --- |
| **CPU** | cgroup CPU quota/period, weight/shares, cpuset nếu cấu hình | requests.cpu, limits.cpu, node scheduler | CPU limit có thể throttle; request không dành riêng một CPU core |
| **Memory** | Memory cgroup limit/usage/events, OOM | requests.memory, limits.memory, kubelet eviction | Request là tín hiệu scheduling, không phải hard memory reservation |
| **PIDs/threads** | pids.max, Docker --pids-limit | Kubelet node-level podPidsLimit (nếu cấu hình), PID pressure | Không có resource requests/limits PIDs chuẩn trong PodSpec cho mọi cluster |
| **Local ephemeral storage** | Writable layer/logs/volumes, disk accounting | requests/limits.ephemeral-storage, emptyDir.sizeLimit, eviction | Thu thập/giới hạn tùy kubelet/filesystem; không phải IOPS throttle |
| **tmpfs / memory emptyDir** | tmpfs size, memory accounting | emptyDir.medium: Memory và sizeLimit | Được tính vào memory, không được bảo vệ bằng ephemeral-storage disk limit |
| **Persistent volume I/O** | Storage backend, cgroup IO controllers nếu hỗ trợ | CSI, storage class, vendor QoS/IOPS policy | Không có Pod-level IOPS limit portable chỉ bằng resources.limits |
| **Network bandwidth** | QoS/shaping theo runtime/CNI/host | CNI features, traffic shaping/provider | NetworkPolicy điều khiển allowed flows, không tự giới hạn throughput |
| **File descriptors** | ulimit/nofile, process resource limits | Node/runtime/default process limits | Không có một Pod resource limit tiêu chuẩn riêng cho mọi FD |
| **GPU/device** | Device controller và provider hooks | Extended resources/Device Plugin/DRA | Cần hỗ trợ driver/provider, không tự cô lập CPU/RAM/IO |
| **Replicas/concurrency** | App/queue policy, worker pools | HPA, KEDA, deployment replicas, quota pods | Scaling có thể tăng tổng tranh chấp tài nguyên |

**Principle:** Hard limits cho một số tài nguyên **không đồng nghĩa hiệu năng giữa tenants đã được cách ly**. CPU quota giới hạn tổng CPU time của container nhưng latency có thể vẫn tăng vì cache contention, shared I/O, NUMA, IRQ, kernel resources hoặc saturation ở tầng ứng dụng.

### 3.1. Phân biệt yêu cầu tài nguyên với quyền bảo mật

Một Pod có **runAsNonRoot: true**, **allowPrivilegeEscalation: false**, **capabilities.drop: ALL** và **seccompProfile: RuntimeDefault** vẫn có thể tiêu thụ CPU/RAM đến limit của nó hoặc tạo số request lớn trong phạm vi được phép. Ngược lại, một container không có giới hạn RAM là rủi ro availability ngay cả khi scan CVE sạch.

Kiểm chứng bảo mật cần cả **least privilege** lẫn **resource containment** và **service resilience**; scanner/attestation không kiểm chứng trực tiếp noisy-neighbor behavior.

## 4. CPU: request, limit, throttling và quyền được chạy

### 4.1. Requests là tham chiếu scheduling, limits là hạn mức

Với một container cấu hình:

~~~yaml
resources:
  requests:
    cpu: 50m
    memory: 64Mi
  limits:
    cpu: 200m
    memory: 128Mi
~~~

- **50m CPU** = 0,05 CPU unit làm căn cứ scheduler đặt Pod và thường ảnh hưởng tỷ trọng chia CPU khi tranh chấp.
- **200m CPU** = giới hạn CPU time tương đương 0,2 CPU unit trung bình trong các chu kỳ quota của Linux CFS bandwidth control khi enforcement có hiệu lực. Nó **không** có nghĩa process luôn chạy đúng 0,2 core hoặc được bảo đảm latency.
- Nếu process có burst và đạt quota của kỳ, nó có thể bị **throttle** đến chu kỳ kế tiếp, làm chậm request và probe.
- CPU request không phải **reservation vật lý riêng biệt**; cùng node, Kubernetes dùng requests để quyết định schedulability và CPU shares/weights.
- Nếu **CPU limit không khai báo**, container có thể dùng thêm CPU còn rảnh tùy cgroups/node policy, nhưng node vẫn có giới hạn vật lý và các cơ chế chia sẻ.

### 4.2. Throttling khác OOM

**CPU throttling** thường làm process chậm lại chứ không tự kill container. Một ứng dụng có CPU limit quá nhỏ có thể timeout và bị liveness probe khởi động lại, khiến người điều tra nhầm thành OOM.

**Memory vượt giới hạn** có thể kích hoạt cgroup OOM và kill process/container, hoặc failure từ allocator tùy workload/kernel; Kubernetes thường báo **OOMKilled** khi container bị giết vì memory limit. Còn node memory pressure có thể khiến kubelet **evict** Pods theo policy, đôi khi ảnh hưởng cả Pod chưa vượt container memory limit.

### 4.3. CPU throttling ratio không phải một SLO phổ quát

Các counter liên quan:

- **nr_periods:** Số CFS bandwidth periods đã quan sát.
- **nr_throttled:** Số periods có throttling.
- **throttled_usec / throttled_time:** Tổng thời gian throttling, tùy cgroup version.
- **usage_usec:** CPU time đã tiêu thụ (không phải wall clock time).

Một tỷ số tham khảo là **delta(nr_throttled) / delta(nr_periods)** trong một cửa sổ. Nó mô tả tỷ lệ chu kỳ có throttle, **không đồng nghĩa % thời gian request bị trễ**, và có thể gây hiểu nhầm nếu đọc counter không theo interval hoặc nhiều cgroups khác nhau. Đặt ngưỡng dựa trên workload latency/throughput, burst pattern và node capacity.

## 5. Memory: OOM, QoS, eviction và tác động chéo

### 5.1. Memory request không phải hard cap

Với requests.memory thấp, scheduler có thể xếp nhiều Pods lên cùng node vì tổng requests vẫn vừa capacity. Khi tất cả Pods thực tế tiêu thụ nhiều hơn requests, xảy ra memory pressure. Limit giới hạn container nhưng hệ thống vẫn có memory shared state: file cache, kernel accounting, image/runtime overhead và node/system daemons.

- **OOMKilled:** Container/process bị OOM killer kill trong tình huống memory limit hoặc node OOM.
- **Evicted:** Kubelet chủ động chấm dứt Pod do node-pressure (memory, disk, inode, PID hoặc nguồn lực hỗ trợ), với reason/message liên quan.
- **CrashLoopBackOff:** Biểu hiện restart lặp lại; cần xem **Last State reason/exit code** chứ không tự kết luận OOM.
- **Container restart:** Có thể xảy ra sau liveness failure/uncaught exception/OOM; lý do phân biệt qua containerStatuses và logs.

Không nên cố tình tạo OOM trên shared node để xác minh alert. Dùng **negative admission test** với resource vượt LimitRange/Quota, kết hợp telemetry sự cố đã có ở staging cho case OOM.

### 5.2. QoS class: hiệu lực và giới hạn

| QoS class | Điều kiện CPU/memory đặc trưng | Ý nghĩa khi node pressure |
| --- | --- | --- |
| **Guaranteed** | Mọi container liên quan có CPU và memory request = limit, khai báo cả hai | Thường được ưu tiên bảo vệ hơn khi eviction; không bất khả xâm phạm |
| **Burstable** | Có request/limit CPU hoặc memory nhưng không đủ điều kiện Guaranteed | Có thể bị chọn eviction theo usage/request và priority |
| **BestEffort** | Không có request/limit CPU/memory | Thường dễ bị eviction hơn dưới node pressure |

QoS là **cơ chế quản lý tài nguyên**, không phải mức độ tin cậy của process. **Guaranteed không bảo đảm zero downtime, chống OOM tuyệt đối hoặc không bị eviction trong mọi hoàn cảnh**. Pod priority, requests/usage, node conditions, static/system daemons và kubelet policy vẫn ảnh hưởng.

**Kubernetes feature evolution:** Các cơ chế như Memory QoS, swap behavior và Pod-level resource allocation có thể khác theo cluster version/feature gates; kiểm manifest thực tế, node cgroup driver và documentation của bản đang dùng thay vì suy từ một bài lab.

## 6. PIDs, filesystem, I/O và network: những giới hạn dễ bị bỏ qua

### 6.1. Process/thread pressure

Một worker pool không bị giới hạn có thể tạo rất nhiều threads; Linux thường tính tasks/threads vào **pids cgroup**. Docker hỗ trợ **--pids-limit** cho môi trường backend tương thích. Kubernetes có cấu hình kubelet **podPidsLimit** hoặc giới hạn ở node/runtime, nhưng **không** có field chuẩn **resources.limits.pids** cho mỗi Pod trên mọi cluster.

**Không kiểm thử bằng fork bomb.** Chỉ kiểm effective pids.max và tình huống admission/configuration; nếu phải test PID saturation, dùng môi trường chuyên biệt, phê duyệt IR và giới hạn tuyệt đối mà lab này không thực hiện.

### 6.2. Ephemeral storage và logs

Tài nguyên dễ làm node pressure:

- Container **writable image layer** (files tạo trong filesystem của instance).
- **Container logs** và log rotation ở node.
- **emptyDir** loại disk và các volume khác được kubelet tính như local ephemeral storage.
- **Image layers/cache** và các tác vụ system-level trên node.
- **Inode exhaustion** khi tạo quá nhiều file nhỏ.

Kubernetes hỗ trợ **requests.ephemeral-storage** và **limits.ephemeral-storage** với các điều kiện về node/kubelet/filesystem accounting. **emptyDir.sizeLimit** thêm một quota theo volume ở mức cơ chế; nó **không** phải bằng chứng I/O throttling hoặc bảo đảm mọi backend có enforcement tức thì. **emptyDir.medium: Memory** tiêu thụ memory và được kiểm theo memory policy, không phải local disk quota.

Không dùng lab ghi đầy disk hoặc tạo hàng nghìn files. Thay vào đó, kiểm **admission**, volume sizeLimit, quota, dashboards và tình huống test chỉ ghi một file giả nhỏ.

### 6.3. I/O và network là nguồn noisy neighbor khó cách ly

Một database Pod dùng cùng disk backend với batch job có thể tăng latency dù cả hai đều tuân thủ CPU/memory limits. Pod storage resource limit **không** tự trở thành IOPS cap. Tương tự:

- NetworkPolicy **cho phép/chặn flows**, không phải bandwidth shaping.
- Bandwidth/IO QoS cần hỗ trợ của CNI, runtime, storage CSI, kernel hoặc provider.
- Conntrack table và NAT/proxy, filesystem page cache, inode, device queues và network interface là những tài nguyên chia sẻ.
- ResourceQuota giới hạn tổng tài nguyên **được khai báo/admitted** trong namespace, không cô lập I/O hoặc đảm bảo Pod độc lập về latency.

Nếu threat model bao gồm lưu lượng/IO áp lực cao, dùng **node pool/storage pool riêng, QoS policy của provider, rate limits và queue backpressure**; không tự mô phỏng DDoS hoặc disk saturation trong môi trường học tập.

## 7. Cgroup v1/v2: xem các giới hạn đã được thực thi như thế nào

### 7.1. CPU, memory, PIDs trong cgroup v2

Trên một môi trường hỗ trợ **cgroup v2 unified hierarchy**, các file thường liên quan gồm:

| File | Ý nghĩa |
| --- | --- |
| **cpu.max** | CPU quota/period hoặc **max** khi không giới hạn quota |
| **cpu.weight** | Relative CPU distribution weight |
| **cpu.stat** | CPU usage, throttled periods/time và các counter tương ứng |
| **memory.max** | Hard memory limit hoặc **max** |
| **memory.current** | Memory usage được tính vào cgroup |
| **memory.events** | Counter high/max/oom/oom_kill khi có |
| **memory.stat** | Chi tiết accounting memory |
| **pids.max** | Giới hạn số tasks hoặc **max** |
| **pids.current** | Số tasks hiện tại |
| **io.stat** | I/O accounting nếu controller/driver hỗ trợ |

Các file trên là **trong cgroup namespace mà process đang thấy**, không chắc là cgroup của một Pod khác. Tên/counters phụ thuộc Linux/kernel/runtime; một số cgroup mounted read-only hoặc không hiển thị trong sandbox gVisor/VM như trên runc.

### 7.2. Lệnh đọc an toàn trên container test được phép

~~~bash
# Chỉ đọc từ container test hoặc runtime namespace đã được phê duyệt.
if test -f /sys/fs/cgroup/cgroup.controllers; then
  echo "cgroup v2 detected"
  for f in cpu.max cpu.stat memory.max memory.current memory.events \
           pids.max pids.current; do
    if test -r "/sys/fs/cgroup/$f"; then
      printf '\n=== %s ===\n' "$f"
      cat "/sys/fs/cgroup/$f"
    fi
  done
else
  echo "cgroup v1, sandboxed view, or unavailable mount"
fi
~~~

Đây chỉ là **read-only diagnostic**. Không chạy **echo** vào **cpu.max, memory.max hoặc pids.max** của host/Pod. Khi cgroup v1, các controller có đường như **cpu.cfs_quota_us/cpu.cfs_period_us**, **memory.limit_in_bytes** và **pids.max** dưới những mount khác; đừng copy đường v2 rồi kết luận limit không tồn tại.

### 7.3. Các giới hạn cần thiết để hiểu một counter

- Đọc **timestamp hai lần**, lấy delta giữa trước/sau workload; counter tích lũy tuyệt đối không biểu thị mức tác động trong riêng bài test.
- **memory.events: oom_kill** tăng chứng tỏ một sự kiện OOM kill được ghi trong scope counter, không tự xác nhận process nào nếu thiếu correlation.
- **cpu.max** là quota/period, không phải một “tỷ lệ CPU sử dụng” đọc trực tiếp.
- **pids.max = max** nghĩa controller không hạn PIDs ở scope đó, không phải hệ thống vô hạn processes.
- Container sandbox hoặc cgroup namespace có thể hiển thị một lớp quota khác với node-level quota.
- Cgroup metrics không thay thế **Kubernetes Events, node conditions, SLI/SLO và application logs**.

## 8. Kubernetes ResourceQuota, LimitRange và chính sách cho workload

### 8.1. ResourceQuota giới hạn ngân sách namespace

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: validation-budget-example
  namespace: validation-only
spec:
  hard:
    requests.cpu: "200m"
    limits.cpu: "300m"
    requests.memory: "128Mi"
    limits.memory: "256Mi"
    requests.ephemeral-storage: "64Mi"
    limits.ephemeral-storage: "128Mi"
    pods: "4"
~~~

**Chỉ là manifest minh họa**, không tự apply vào namespace tên **validation-only**. Với các resource được quota kiểm soát, admission có thể yêu cầu containers khai báo requests/limits, hoặc sử dụng default từ LimitRange. Quota sẽ tính theo tổng được khai báo của những đối tượng tính quota, **không phải mức sử dụng hiện tại**. Khi thay workload/Job, có thể bị admission chặn vì **quota exhausted** dù node còn tài nguyên vật lý.

### 8.2. LimitRange đặt default và kiểm min/max

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: validation-container-range-example
  namespace: validation-only
spec:
  limits:
    - type: Container
      min:
        cpu: "10m"
        memory: "16Mi"
      max:
        cpu: "150m"
        memory: "128Mi"
      defaultRequest:
        cpu: "20m"
        memory: "32Mi"
      default:
        cpu: "100m"
        memory: "96Mi"
~~~

**LimitRange không retroactively chỉnh Pods cũ**; nó ảnh hưởng requests/admission mới theo behavior của Kubernetes version. Default values giúp tránh Pod thiếu khai báo, nhưng không thay việc **sizing theo telemetry**. ResourceQuota và LimitRange bảo vệ khác nhau: một cái giới hạn tổng namespace, cái còn lại kiểm từng container/Pod/resource tùy type.

### 8.3. Không dùng LimitRange như bảo đảm SLO

Một namespace có ResourceQuota/LimitRange hợp lệ vẫn có thể:

- Tạo nhiều Pods có requests nhỏ so với workload thực, khiến CPU/memory competition tăng.
- Có CPU limit quá thấp, gây throttling và failure dù tổng quota chưa dùng hết.
- Tranh chấp disk IOPS/conntrack/network với namespace khác.
- Bị evict khi node pressure hoặc ảnh hưởng từ DaemonSet/system processes.
- Có requests đủ nhưng không schedule được vì node affinity, topology spread, taints/tolerations hoặc thiếu capacity.

Để kiểm chứng **tác động tới workload lân cận**, cần đo **neighbor SLI trước/trong/sau**, không chỉ xác minh admission PASSED.

## 9. Thiết kế thí nghiệm noisy neighbor có thể lặp lại

### 9.1. Hợp đồng bài test trước khi tạo tải

~~~text
Case ID: RESOURCE-VALIDATION-005-DEMO
Environment: staging/lab cluster only
Protected neighbor: small HTTP sample service, baseline owner known
Contender: low-CPU bounded Python Job, no network/data dependency
Co-location: same Kubernetes node confirmed by nodeName/affinity
Resource budgets: contender CPU <=100m, memory <=64Mi, 1 Pod
Time box: max 12s CPU loop, activeDeadlineSeconds 35s
Namespace budget: ResourceQuota/LimitRange applied before Pods
Safety: non-root, no hostPath, no runtime socket, no secret token, no privileged
Measurements: neighbor p95 latency/error rate, Pod restarts, CPU/throttle, memory
Control: baseline without contender, then during load, then recovery
Abort: if protected neighbor unstable, unexpected Pod/node pressure, or owner requests stop
Evidence: Pod UIDs/containerIDs/node, image digest, manifests, metrics timestamps
Cleanup: delete only isolated lab Job/Pods/namespace after reviewing ownership
Decision: PASS/FAIL/INCONCLUSIVE with stated confidence; no assumed performance gain
~~~

**Quan trọng:** Một load test không có **maximum duration**, **resource budget**, **owner** hoặc **stop condition** không được chạy trên shared cluster. Mọi lab ở đây có hạn mức thấp nhưng vẫn cần phê duyệt nếu staging dùng chung với người khác.

### 9.2. Phương pháp thực nghiệm

1. **Preflight:** Xác minh môi trường test, khả năng quan sát, node capacity, policy và time synchronization.
2. **Baseline (A):** Không có contender. Gửi request mẫu từ nguồn ổn định tới neighbor, đo response time/errors; lấy snapshot CPU/memory/node.
3. **Controlled load (B):** Chạy đúng một Job contender với CPU thấp, thời gian ngắn; xác nhận **cùng node** với neighbor. Thu neighbor SLI và resource metrics trong cùng window.
4. **Recovery (A'):** Contender hoàn thành, lặp mẫu đo; xác nhận metrics và readiness trở về baseline.
5. **Compare:** Tính p95, 5xx/error, restarts, throttle delta, OOM/eviction, CPU usage/requests. Không áp “PASS” khi thiếu telemetry hoặc sai node.
6. **Repeat:** Với môi trường thử nghiệm chuyên dụng và đã được duyệt, lặp nhiều lần cùng cấu hình, và test thêm CPU quota phù hợp mức tải thật.
7. **Decision:** Có đủ chứng cứ không gây ảnh hưởng vượt guardrail hay chỉ **INCONCLUSIVE** vì mẫu ít, load nhỏ hoặc không co-locate?

### 9.3. Đặt ngưỡng có ý nghĩa

| Metric | Baseline | Gate ví dụ trong lab | Giải thích |
| --- | --- | --- | --- |
| **Neighbor p95** | p95 baseline cùng loại request | Không quá +25% và không vượt absolute SLO | Ngưỡng học tập, không phải chuẩn universal |
| **Error rate** | 0 hoặc mức nền đã biết | Không thêm lỗi 5xx trong window test nhỏ | Mẫu nhỏ vẫn không có ý nghĩa thống kê cao |
| **Restarts/OOM** | Zero | Không có restart/OOM mới | OOM/eviction là stop signal |
| **Throttling** | Counter deltas | Ghi nhận để giải thích, không áp một tỷ lệ tùy tiện | CPU throttle không đồng nghĩa latency fail |
| **Node pressure** | Conditions bình thường | Không MemoryPressure/DiskPressure/PIDPressure mới | Cluster-wide stop signal |
| **Admission** | Namespace quota hợp lệ | Vượt LimitRange phải bị từ chối | Kiểm soát cấu hình, không đo latency |
| **Policy** | Restricted/non-root | Không có privileged/hostPath/socket/SA token sai | Giảm blast radius của test |

Tỷ lệ p95 +25% chỉ là **giả định cho demo offline**. Production phải định nghĩa absolute SLO, error budget, confidence, tải thực tế, A/B controls và stop thresholds **trước khi** phát tải, không sửa ngưỡng sau khi thấy kết quả.

## 10. Xác minh và quan sát trước khi thực hiện lab

### 10.1. Những nguồn đo phù hợp

- **Docker:** docker inspect HostConfig, docker stats --no-stream, docker events, container logs, cgroup counters.
- **Kubernetes:** kubectl get/describe Pods, Deployments, Events, ResourceQuota, LimitRange, nodeName và containerStatuses.
- **Metrics API/Prometheus nếu có:** container CPU usage/quota throttling, memory working set, OOM events, kubelet/node pressure, PVC/storage I/O.
- **Application:** histogram request latency, status/error rate, queue depth, health/readiness, throughput.
- **CNI/network:** Policy/flow metrics nếu test có traffic, không chỉ network bytes.
- **Runtime security:** Event drops, unexpected exec, hostPath/socket, secret access để chắc lab không mở quyền mới.

### 10.2. Câu lệnh quan sát theo quyền

~~~bash
# Docker: chỉ container test do người học quản lý.
docker inspect RESOURCE_LAB_CONTAINER \
  --format 'cpu_nano={{.HostConfig.NanoCpus}} memory_bytes={{.HostConfig.Memory}} pids_limit={{.HostConfig.PidsLimit}}'

docker stats --no-stream RESOURCE_LAB_CONTAINER

# Kubernetes: chỉ namespace test.
kubectl -n RESOURCE_LAB_NAMESPACE get pods -o wide
kubectl -n RESOURCE_LAB_NAMESPACE get resourcequota,limitrange
kubectl -n RESOURCE_LAB_NAMESPACE get events --sort-by=.metadata.creationTimestamp

# Có thể không có metrics-server; nếu lỗi thì ghi METRICS_UNAVAILABLE.
kubectl -n RESOURCE_LAB_NAMESPACE top pods
~~~

Các tên viết hoa là placeholders. **kubectl top** phụ thuộc metrics-server hoặc metrics.k8s.io provider. Nếu không có metrics, không tự cài privileged DaemonSet hoặc thay kubelet config trên cluster chỉ để làm lab. Đánh dấu hạn chế và sử dụng Prometheus/app metrics được ủy quyền nếu có.

### 10.3. Điều kiện dừng khẩn cấp

Dừng thí nghiệm ngay khi thấy protected neighbor không Ready, error rate tăng bất thường, node MemoryPressure/DiskPressure/PIDPressure, resource-budget vượt thiết kế, scheduler đặt Pod sai node, test có thể chạm credential, hoặc có operator yêu cầu ngừng. Ghi **UTC time, Pod UID, Job ID và hành động** để phân biệt biến động do lab với incident khác.

Không tùy tiện xóa Pod người khác để “giải phóng tài nguyên”; chỉ dừng Job/Pod mà lab sở hữu, theo quyền và quy trình.


## 11. Lab A — Offline kiểm cổng p95/error với dữ liệu giả

### 11.1. Mục tiêu và yêu cầu

Lab A **không sử dụng mạng, CPU load hoặc Docker/Kubernetes**. Người học tạo ba bộ dữ liệu response time giả và xây một cổng đánh giá (gate) có threshold rõ:

- **baseline:** neighbor khi không có contention.
- **interference:** neighbor chịu một tác động giả làm p95 tăng.
- **recovery:** tình trạng sau khi bỏ nguồn tranh chấp giả định.

**Yêu cầu:** Bash, Python 3 standard library và một thư mục tạm. Không cần quyền root, không thay đổi policy của host. Các con số chỉ minh họa phương pháp; chúng không phải SLO áp dụng sẵn cho sản phẩm.

### 11.2. Tạo bộ mẫu CSV chỉ chứa dữ liệu tổng hợp

~~~bash
set -eu
LAB_A="$(mktemp -d)"
chmod 700 "$LAB_A"
cd "$LAB_A"

cat > baseline.csv <<'CSV'
request_id,latency_ms,http_status
1,20,200
2,21,200
3,21,200
4,22,200
5,20,200
6,21,200
7,22,200
8,23,200
9,22,200
10,21,200
CSV

cat > interference.csv <<'CSV'
request_id,latency_ms,http_status
1,21,200
2,23,200
3,26,200
4,29,200
5,32,200
6,30,200
7,34,200
8,31,200
9,27,200
10,30,200
CSV

cat > recovery.csv <<'CSV'
request_id,latency_ms,http_status
1,20,200
2,21,200
3,22,200
4,21,200
5,23,200
6,22,200
7,22,200
8,24,200
9,21,200
10,22,200
CSV

wc -l baseline.csv interference.csv recovery.csv
~~~

Mỗi file có **10 requests giả**. Với nearest-rank p95, mẫu nhỏ này làm giá trị gần cực đại; nó đủ cho bài lab về logic, **không** có sức mạnh thống kê để kết luận một hệ thống production.

### 11.3. Viết script so sánh có ngưỡng xác định trước

~~~bash
cat > gate.py <<'PY'
import csv
import math
import sys

if len(sys.argv) != 3:
    raise SystemExit("usage: python3 gate.py baseline.csv observed.csv")

def read_metrics(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("empty measurement file")
    latencies = sorted(float(row["latency_ms"]) for row in rows)
    if any(value < 0 for value in latencies):
        raise ValueError("negative latency")
    n = len(latencies)
    p95 = latencies[math.ceil(0.95 * n) - 1]
    errors = sum(int(row["http_status"]) >= 500 for row in rows)
    return {"count": n, "p95": p95, "errors": errors}

base = read_metrics(sys.argv[1])
observed = read_metrics(sys.argv[2])

# Demo thresholds established before looking at measurements.
relative_limit = 1.25
absolute_limit_ms = 100.0
min_samples = 10

print("BASELINE", base)
print("OBSERVED", observed)
print("P95_INCREASE_RATIO", round(observed["p95"] / base["p95"], 3))

pass_gate = (
    base["count"] >= min_samples
    and observed["count"] >= min_samples
    and base["p95"] > 0
    and observed["p95"] <= base["p95"] * relative_limit
    and observed["p95"] <= absolute_limit_ms
    and observed["errors"] == 0
)
if not pass_gate:
    print("GATE=FAIL")
    sys.exit(2)
print("GATE=PASS")
PY

python3 gate.py baseline.csv recovery.csv
~~~

**Kỳ vọng positive test:** Baseline p95 = **23 ms**; recovery p95 = **24 ms** và không có HTTP 5xx → **GATE=PASS**.

### 11.4. Negative test: giả lập hiệu năng neighbor bị ảnh hưởng

~~~bash
if python3 gate.py baseline.csv interference.csv; then
  echo "FAIL: degraded neighbor incorrectly accepted"
  exit 1
else
  echo "PASS: increased neighbor p95 rejected"
fi
~~~

**Kỳ vọng:** Interference p95 = **34 ms**; ngưỡng tương đối tối đa **28,75 ms** theo baseline 23 ms; cổng **GATE=FAIL**, nhánh else in PASS (pass của **negative test**, không phải tình trạng neighbor tốt).

### 11.5. Negative test: lỗi HTTP phải chặn kể cả latency đẹp

~~~bash
python3 - <<'PY'
import csv
from pathlib import Path
with Path("recovery.csv").open(newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
rows[0]["http_status"] = "503"
with Path("has-error.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["request_id", "latency_ms", "http_status"])
    writer.writeheader()
    writer.writerows(rows)
PY

if python3 gate.py baseline.csv has-error.csv; then
  echo "FAIL: 503 must block even when p95 meets threshold"
  exit 1
else
  echo "PASS: HTTP 5xx rejected independently"
fi
~~~

**Kỳ vọng:** GATE=FAIL vì có một 503. Production phải dùng error-budget và thống kê đủ mẫu thay vì quy tắc “mọi 5xx là FAIL” cho mọi hệ thống; đây chỉ là ngưỡng chủ động của bộ fixture.

### 11.6. Tổng kết và cleanup

| Bộ dữ liệu | p95 nearest-rank | 5xx | Kết quả |
| --- | --- | --- | --- |
| baseline.csv | 23 ms | 0 | Mốc so sánh |
| interference.csv | 34 ms | 0 | FAIL do tăng p95 |
| recovery.csv | 24 ms | 0 | PASS |
| has-error.csv | 24 ms | 1 | FAIL do 5xx |

~~~bash
printf 'Review the temporary data directory before removing: %s\n' "$LAB_A"
~~~

Lab chứng minh **công thức và cổng quyết định** hoạt động với dữ liệu giả; **không chứng minh kernel đang thực thi limit** hay node thật không ảnh hưởng neighbor. Không xóa thư mục chung hoặc dùng lệnh recursive trên biến chưa xác minh.


## 12. Lab B — Docker: resource caps và workload CPU cực ngắn, không có egress

### 12.1. Điều kiện và phạm vi

**Mục đích:** Tạo một container test có CPU/memory/PID caps rõ, non-root, network disabled, read-only rootfs và tmpfs nhỏ; chạy phép tính CPU thời gian ngắn cùng buffer **4 MiB**, sau đó kiểm Docker inspect/stats và kết thúc sạch.

Yêu cầu:

- Docker Engine/Desktop trên **host test được phép**; Docker CLI context đã được kiểm.
- Image **python:3.12-alpine** đã được duyệt. Tag chỉ để minh họa; production pin signed digest.
- Bash và quyền chạy container trên test daemon; CLI có hỗ trợ **--cpus, --memory, --memory-swap, --pids-limit**.
- Tên **rv-docker-lab-005** chưa được dùng. Nếu trùng resource người khác, **dừng**, không xóa/ghi đè.
- Cgroup enforcement có thể khác giữa Docker Desktop VM, rootless Engine và Linux native; nếu host không hỗ trợ limit, ghi **PLATFORM_UNSUPPORTED** thay vì tắt mọi limit.

**Bài test này không nhằm thử làm cạn tài nguyên**: CPU cap chỉ 0,25 CPU, memory cap 96 MiB, PID limit 32, CPU loop đúng 5 giây wall-clock, không network và không đụng file host.

### 12.2. Preflight tránh nhầm Docker daemon/context

~~~bash
docker context show
docker version

# Dòng output phải trống; nếu không trống hãy chọn tên khác.
docker ps -a --filter 'name=^/rv-docker-lab-005$' \
  --format '{{.Names}}'
~~~

**Không dùng Docker context production để chạy lab**. Một user có quyền Docker trên Linux rootful có thể có quyền host rất lớn; chỉ dùng daemon test đã cấp quyền.

### 12.3. Tạo container giới hạn chặt và có thời hạn

~~~bash
docker run -d \
  --name rv-docker-lab-005 \
  --network none \
  --cpus 0.25 \
  --memory 96m \
  --memory-swap 96m \
  --pids-limit 32 \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=8m \
  python:3.12-alpine \
  python -B -c '
import time
from pathlib import Path

buffer = bytearray(4 * 1024 * 1024)
start = time.monotonic()
counter = 0
while time.monotonic() - start < 5:
    counter = (counter * 3 + 7) % 1000003

Path("/tmp/fixture.txt").write_text(
    "NOT_A_SECRET\n", encoding="utf-8"
)
print("PASS: bounded CPU, 4MiB buffer and fake tmpfs file", flush=True)
time.sleep(8)
'
~~~

**Kỳ vọng:** Container được tạo với CPU quota 0,25, memory hard limit khoảng 96 MiB và PID limit 32; Python chỉ cấp một buffer giả **4 MiB**. **--memory-swap 96m** đặt tổng memory+swap bằng memory limit nếu backend hỗ trợ, tránh dùng swap không kiểm soát trong lab.

**Không** thay loop thành **while True** vô hạn, không tăng RAM cho tới OOM, không tạo hàng loạt threads/processes. Nếu bị từ chối vì Docker backend thiếu swap/PIDs controller, ghi rõ limitation và dùng Lab A/K8s để tiếp tục; không chạy workload test không giới hạn.

### 12.4. Thu bằng chứng cấu hình và usage

~~~bash
docker inspect rv-docker-lab-005 \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} Net={{.HostConfig.NetworkMode}}'

docker inspect rv-docker-lab-005 \
  --format 'CpuNano={{.HostConfig.NanoCpus}} MemoryBytes={{.HostConfig.Memory}} MemorySwapBytes={{.HostConfig.MemorySwap}} PidsLimit={{.HostConfig.PidsLimit}}'

docker inspect rv-docker-lab-005 \
  --format '{{json .Mounts}}'

# Nếu container đã kết thúc, stats có thể thiếu; không retry vô hạn.
docker stats --no-stream \
  --format 'Name={{.Name}} CPU={{.CPUPerc}} Mem={{.MemUsage}} PIDs={{.PIDs}}' \
  rv-docker-lab-005
~~~

**Kỳ vọng:** Giá trị **NanoCpus** thường **250000000** trên engine hỗ trợ --cpus; memory **100663296 bytes** (96 MiB); **PidsLimit** bằng **32**; network **none**, user **10001:10001**, privileged **false**. Backend/driver có thể biểu diễn CPU limits qua quota/period hoặc báo cáo khác. Đọc HostConfig và, nếu cần, cgroup view trước khi kết luận effective enforcement.

**docker stats** chỉ là snapshot usage, không phải bằng chứng đầy đủ về throttling; nếu container đã exit trước khi stats, ghi **SAMPLE_MISSED**. Không chạy lại liên tục chỉ để tạo một con số CPU% cao; repeatability yêu cầu ghi đúng interval.

### 12.5. Đọc cgroup counters mà không sửa cgroup

Chỉ chạy khi container vẫn Running; lệnh **docker exec** trong lab tạo một process quan sát bổ sung nhưng không cần root:

~~~bash
docker exec rv-docker-lab-005 python -B -c '
from pathlib import Path

root = Path("/sys/fs/cgroup")
for name in ("cpu.max", "cpu.stat", "memory.max", "memory.events",
             "pids.max", "pids.current"):
    path = root / name
    if path.is_file():
        print("FILE", name)
        print(path.read_text().strip())

if not (root / "cgroup.controllers").exists():
    print("INFO: cgroup v1 or sandboxed cgroup view")
'
~~~

**Kỳ vọng:** Trên cgroup v2, thấy counters/limits của namespace phù hợp; nếu thiếu vì container đã thoát hoặc runtime không expose, ghi **CGROUP_METRICS_UNAVAILABLE**. Không đoán throttled time bằng request latency và không dùng lệnh ghi vào /sys/fs/cgroup.

### 12.6. Kiểm thành công và cleanup

~~~bash
EXIT_CODE="$(docker wait rv-docker-lab-005)"
docker logs rv-docker-lab-005

test "$EXIT_CODE" = "0"
echo "PASS: bounded workload finished without OOM or forced kill"

docker inspect rv-docker-lab-005 \
  --format 'ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'

# Chỉ xóa đúng container do lab sở hữu.
docker rm rv-docker-lab-005
~~~

**Kỳ vọng:** ExitCode 0 và OOMKilled false; log chứa dòng PASS; container chỉ sử dụng tmpfs riêng. Nếu ExitCode khác 0, đọc lỗi, kiểm host pressure/engine limits và **không** nới thành privileged hoặc memory unlimited.

### 12.7. Diễn giải chính xác

| Quan sát | Kết luận hợp lệ | Không được suy ra |
| --- | --- | --- |
| Docker HostConfig có limits | Runtime được yêu cầu áp caps | Mọi controller đều enforce đúng trên mọi kernel |
| cpu.stat có nr_throttled tăng | Có CPU periods bị throttle | Neighbor latency chắc chắn tăng |
| memory.events không có oom_kill | Không ghi OOM kill trong window/scope đó | Memory không bao giờ tăng đột biến |
| ExitCode 0 | Job test kết thúc bình thường | Container miễn nhiễm DoS |
| NetworkMode none | Không có external networking của test container | Host/daemon không có bề mặt tấn công nào |
| Một container được limit | Contender có resource budget | Workload lân cận không bị ảnh hưởng |

**Lab B chỉ kiểm containment của một container**. Để kiểm noisy-neighbor effect phải đo một protected workload độc lập, đồng thời xác nhận domain dùng chung và có baseline/control, như Lab C.


## 13. Lab C — Kubernetes: namespace riêng, quota và protected neighbor

### 13.1. Mục tiêu, giới hạn và quyền cần có

Lab C tạo **hai workload nhỏ trên cùng node**: một Pod HTTP server được bảo vệ và một Job dùng CPU có thời hạn (Lab D). Sử dụng **podAffinity** để Job yêu cầu cùng node với Pod protected, nhờ vậy có thể kiểm **shared-node CPU contention** mà không suy từ cùng namespace.

Điều kiện:

1. **Cluster staging/lab** do bạn được phép thao tác; không chạy trên production hoặc node pool nhạy cảm.
2. Quyền tạo một namespace mới và ResourceQuota, LimitRange, Pod, Job, NetworkPolicy trong namespace đó.
3. Namespace **resource-validation-lab-005** chưa thuộc ai; nếu đã tồn tại, **dừng và chọn tên khác**, thay mọi manifest nhất quán.
4. Cluster có kubelet/runtime hỗ trợ non-root, seccomp RuntimeDefault, rootfs read-only và metrics/event sources phù hợp.
5. **python:3.12-alpine** được phép để demo; tag chỉ dùng cho lab. Với CI/prod, phải chọn approved signed digest, scanner/SBOM và lockfiles thích hợp.
6. Không có yêu cầu phát traffic ra Internet, ghi hostPath, Secret thật hoặc dùng ServiceAccount token trong Pod.
7. Node có capacity để chạy hai Pods rất nhỏ; nếu không, ghi **BLOCKED_CAPACITY**, không nới quota hoặc ép Pod lên node đang bận.

**Giới hạn kỹ thuật:** Hai Pods được co-locate nhưng CPU cap của Job chỉ **100m**, loop dài tối đa **12 giây wall-clock**. Có thể không tạo ra sự chênh lệch p95 có thể đo; kết quả phải được ghi **INCONCLUSIVE_LOW_SIGNAL** chứ không tuyên bố “không có noisy-neighbor risk”. Đây là bài học về phép kiểm soát và phép đo, không phải capacity test.

### 13.2. Preflight cluster/context và namespace

~~~bash
kubectl config current-context
kubectl cluster-info

# Nếu namespace đã tồn tại, KHÔNG tái sử dụng hoặc xóa của người khác.
kubectl get namespace resource-validation-lab-005 --ignore-not-found

# Chỉ thực hiện trên cluster test đã được phê duyệt.
kubectl create namespace resource-validation-lab-005

kubectl label namespace resource-validation-lab-005 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace resource-validation-lab-005 --show-labels
~~~

**Kỳ vọng:** Namespace test mới có nhãn Pod Security Restricted. Nếu cluster có PSA exemptions hoặc chế độ không enforce, ghi **ADMISSION_POLICY_UNVERIFIED** và không coi giới hạn Pod Security là đã được kiểm chứng.

### 13.3. Tạo quota tổng và LimitRange trước khi tạo Pod

Lưu dưới tên **budget-005.yaml** trong thư mục lab cá nhân, **không** lưu vào repository/module tài liệu:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: rv-budget-005
  namespace: resource-validation-lab-005
spec:
  hard:
    requests.cpu: "200m"
    limits.cpu: "300m"
    requests.memory: "128Mi"
    limits.memory: "256Mi"
    requests.ephemeral-storage: "64Mi"
    limits.ephemeral-storage: "128Mi"
    pods: "4"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: rv-limits-005
  namespace: resource-validation-lab-005
spec:
  limits:
    - type: Container
      min:
        cpu: "10m"
        memory: "16Mi"
      max:
        cpu: "150m"
        memory: "128Mi"
      defaultRequest:
        cpu: "20m"
        memory: "32Mi"
      default:
        cpu: "100m"
        memory: "96Mi"
~~~

~~~bash
kubectl apply --dry-run=server -f budget-005.yaml
kubectl apply -f budget-005.yaml

kubectl -n resource-validation-lab-005 get resourcequota,limitrange
kubectl -n resource-validation-lab-005 describe resourcequota rv-budget-005
kubectl -n resource-validation-lab-005 describe limitrange rv-limits-005
~~~

**Kỳ vọng:** Hai resources tồn tại trong namespace, quota tổng CPU/memory/ephemeral-storage/pods có hiệu lực tại admission. **Dry-run không thay thế kiểm chính sách thực**; kiểm resource objects sau apply và chạy negative admission test ở mục 16.

Quota được chọn sao cho **protected Pod + contender Job** sẽ nằm dưới budget (tổng CPU requests **45m**, CPU limits **200m**, memory requests **64Mi**, memory limits **160Mi**). Số liệu tính từ manifest cụ thể; nếu cluster khác đặt defaults/sidecar injection, quota thực có thể khác và phải đọc lại effective PodSpec.

### 13.4. Pod protected neighbor không dùng Secret, runtime socket hoặc hostPath

Lưu manifest dưới tên **neighbor-005.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: protected-neighbor-005
  namespace: resource-validation-lab-005
  labels:
    app: protected-neighbor-005
    role: protected
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: http
      image: python:3.12-alpine
      command: ["python", "-B", "-m", "http.server", "18080",
                "--bind", "0.0.0.0", "--directory", "/tmp"]
      ports:
        - name: http
          containerPort: 18080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
          ephemeral-storage: "8Mi"
        limits:
          cpu: "100m"
          memory: "96Mi"
          ephemeral-storage: "32Mi"
      readinessProbe:
        httpGet:
          path: /
          port: http
        initialDelaySeconds: 2
        periodSeconds: 5
      volumeMounts:
        - name: scratch
          mountPath: /tmp
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 8Mi
~~~

Đây là **server HTTP mẫu** để thử readiness/latency, không phải server production. **Rootfs chỉ đọc**; volume disk emptyDir chỉ 8Mi. Pod không dùng ServiceAccount token, hostPath, privileged, Docker/containerd socket hoặc Service type LoadBalancer. Pod mạng vẫn có thể theo CNI default policy, nhưng lab chỉ tạo traffic cục bộ qua **kubectl port-forward trên loopback**.

### 13.5. Validate PodSpec và khởi động protected neighbor

~~~bash
kubectl apply --dry-run=server -f neighbor-005.yaml
kubectl apply -f neighbor-005.yaml

kubectl -n resource-validation-lab-005 wait \
  --for=condition=Ready pod/protected-neighbor-005 --timeout=120s

kubectl -n resource-validation-lab-005 get pod \
  protected-neighbor-005 -o wide

kubectl -n resource-validation-lab-005 get pod \
  protected-neighbor-005 \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}'
~~~

**Kỳ vọng:** Pod Ready, có Pod UID và nodeName thực. Nếu Readiness fail/ImagePullBackOff, không chuyển Pod sang root hoặc privileged để sửa; kiểm registry/image, tmpfs/emptyDir, Pod Events, resource limit và node capacity. **Pod Ready không bảo đảm P95 latency hoặc khả năng chịu tải**.

### 13.6. Preflight quyền và quota effective

~~~bash
kubectl -n resource-validation-lab-005 exec \
  protected-neighbor-005 -c http -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock

    if touch /etc/should-be-denied-005 2>/dev/null; then
      echo "FAIL: rootfs unexpectedly writable"
      exit 1
    fi
    echo "PASS: non-root, no token/runtime socket and readonly rootfs"
  '

kubectl -n resource-validation-lab-005 describe \
  resourcequota rv-budget-005
~~~

**Kỳ vọng:** Negative write test PASS theo nghĩa hành động ghi bị chặn. **kubectl exec** tạo một process quan sát, chỉ dùng trong namespace lab. Trường hợp path nhạy cảm bất ngờ tồn tại, không đọc nội dung; dừng và kiểm volumes/PodSpec.

## 14. Lab D — Bounded contender: đặt Job trên cùng node và quan sát tác động

### 14.1. Job cố ý nhỏ và có thời hạn

Lưu thành **bounded-load-005.yaml**. Job dùng **podAffinity bắt buộc** với protected neighbor trong cùng namespace theo label; không tự chọn node nhạy cảm hoặc yêu cầu host namespace. Lệnh Python chỉ tính toán trong **12 giây** rồi thoát:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: bounded-load-005
  namespace: resource-validation-lab-005
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 35
  template:
    metadata:
      labels:
        app: bounded-load-005
        role: contender
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      affinity:
        podAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: protected-neighbor-005
              topologyKey: kubernetes.io/hostname
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: cpu
          image: python:3.12-alpine
          command: ["python", "-B", "-c"]
          args:
            - |
              import time
              print("START bounded test", flush=True)
              start = time.monotonic()
              value = 0
              while time.monotonic() - start < 12:
                  value = (value * 3 + 7) % 1000003
              print("PASS bounded load ended", value, flush=True)
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
              ephemeral-storage: "8Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
              ephemeral-storage: "32Mi"
~~~

**Tại sao dùng activeDeadlineSeconds?** Nếu process/job gặp lỗi hoặc scheduler kéo dài, Job có hạn thời gian hoạt động. **backoffLimit: 0** tránh retry gây tải bất ngờ. Giới hạn CPU **100m** giảm tác động; không có memory allocation cố tình tới OOM, không ghi file lớn và không truy cập network.

### 14.2. NetworkPolicy hạn chế traffic từ contender

Nếu CNI hỗ trợ Kubernetes NetworkPolicy, có thể dùng policy riêng cho Pod contender nhằm phòng các kết nối mạng không mong muốn. Lưu thành **contender-netpol-005.yaml**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: bounded-load-isolation-005
  namespace: resource-validation-lab-005
spec:
  podSelector:
    matchLabels:
      app: bounded-load-005
  policyTypes: ["Ingress", "Egress"]
  ingress: []
  egress: []
~~~

~~~bash
kubectl apply --dry-run=server -f contender-netpol-005.yaml
kubectl apply -f contender-netpol-005.yaml
~~~

**Chú ý:** NetworkPolicy chỉ được enforcement đầy đủ nếu CNI hỗ trợ; thiếu CNI enforcement phải ghi **NETWORK_POLICY_UNVERIFIED**. Policy này không giới hạn CPU/memory, không loại bỏ quyền networking của node/kubelet, và không phải network QoS. Job cũng không cần gửi traffic cho bài test.

### 14.3. Xác nhận đồng node và không thử ép đặt workload

Vì **podAffinity required** đến Pod neighbor đang chạy, scheduler phải đặt contender trên node có Pod label tương ứng **hoặc giữ Job Pending** nếu không đáp ứng.

~~~bash
kubectl apply --dry-run=server -f bounded-load-005.yaml

# Chỉ chạy sau khi protected Pod Ready và sẵn có guardrails.
kubectl apply -f bounded-load-005.yaml

kubectl -n resource-validation-lab-005 get pod \
  -l app=bounded-load-005 -o wide

kubectl -n resource-validation-lab-005 get pod \
  -l app=bounded-load-005 \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.nodeName}{"\n"}{end}'

kubectl -n resource-validation-lab-005 get pod \
  protected-neighbor-005 \
  -o jsonpath='{.spec.nodeName}{"\n"}'
~~~

**Kỳ vọng:** Job Pod và protected Pod có cùng **nodeName** khi Job được schedule. Nếu Job Pending do affinity/quota/scheduling, dừng hoặc ghi **INCONCLUSIVE_COLOCATION**, không loại affinity để báo kết quả noisy neighbor như đã chứng minh.

### 14.4. Kiểm trạng thái Job và tài nguyên thật

~~~bash
kubectl -n resource-validation-lab-005 get jobs,pods -o wide

kubectl -n resource-validation-lab-005 describe job bounded-load-005

kubectl -n resource-validation-lab-005 get resourcequota \
  rv-budget-005 -o yaml

# Optional, nếu có metrics-server hoặc provider tương đương.
kubectl -n resource-validation-lab-005 top pods
~~~

**Kỳ vọng:** Chỉ một Pod Job, không tăng vượt quota, Pod không có privileged/hostPath/ServiceAccount token. Quota usage hiển thị requests/limits đã được admission tính. **kubectl top** không chứng minh ngưỡng p95 của neighbor; phải đo HTTP latency riêng.

### 14.5. Stop conditions và cleanup riêng Job

Nếu protected neighbor bất thường, job chạy không đúng scope, node pressure hoặc owner yêu cầu ngừng:

~~~bash
# Chỉ xóa Job của riêng lab, không xóa Pod hàng xóm.
kubectl -n resource-validation-lab-005 delete job \
  bounded-load-005 --cascade=foreground
~~~

Nếu Job kết thúc bình thường, thu log để xác nhận thời gian tải:

~~~bash
kubectl -n resource-validation-lab-005 logs \
  job/bounded-load-005 --timestamps

kubectl -n resource-validation-lab-005 get jobs,pods -o wide
~~~

**Kỳ vọng:** Log có START và PASS, Job Completed; nếu deadline/scheduling/oom fail, ghi **LOAD_NOT_COMPLETED** và không kết luận neighbor đã chịu test điều kiện dự kiến.

**Không dùng Job này để đo dung lượng CPU tối đa của node.** Nó chỉ minh họa phương pháp đồng node và sự khác biệt giữa cap của contender với SLI của neighbor.

## 15. Đo trước–trong–sau bằng port-forward chỉ trên loopback

### 15.1. Phương pháp và độ chính xác

Để giảm tác động tới các hệ thống khác, client chỉ mở **kubectl port-forward** từ laptop tới protected Pod, không expose Service ra Internet. Latency đo được gồm **client + đường port-forward + server**, do đó có thêm jitter; không thể dùng thay business SLI production. Thử nghiệm mẫu nhỏ giúp biết cách thu evidence và tính gate, không đảm bảo phát hiện mọi noisy-neighbor effect.

**Chỉ bắt đầu các lệnh này trên cluster lab, trước khi chạy contender.** Để lấy baseline chính xác, tốt nhất chạy các phép đo ở nhiều cửa sổ và node có workload ổn định. Mọi threshold phải xác định trước.

### 15.2. Terminal A: port-forward loopback

~~~bash
kubectl -n resource-validation-lab-005 port-forward \
  pod/protected-neighbor-005 18085:18080 \
  --address 127.0.0.1
~~~

**Kỳ vọng:** Port-forward chỉ bind **127.0.0.1:18085** trên máy học viên. Giữ terminal này mở lúc đo, sau đó dùng Ctrl+C để dừng. Nếu port đã được app khác sử dụng, chọn cổng local không trùng, không đổi bind thành **0.0.0.0**.

### 15.3. Terminal B: định nghĩa hàm đo giới hạn 20 requests

~~~bash
set -eu
EVID_005="$(mktemp -d)"
chmod 700 "$EVID_005"

measure_neighbor_005() {
  output="$1"
  printf 'latency_s,http_code\n' > "$output"
  i=1
  while test "$i" -le 20; do
    # Lệnh curl có --max-time và chỉ gọi loopback của port-forward lab.
    # % {time_total} là thời gian tính bằng giây, không phải milliseconds.
    if ! curl --silent --show-error --max-time 3 \
      -o /dev/null -w '%{time_total},%{http_code}\n' \
      http://127.0.0.1:18085/ >> "$output"; then
      echo "WARN: curl failed; keep HTTP code 000 as failed sample"
    fi
    i=$((i + 1))
  done
}

# Trước khi contender chạy.
measure_neighbor_005 "$EVID_005/baseline.csv"
~~~

**Kỳ vọng:** 20 dòng latency và HTTP status cộng một header. Lệnh curl có thể sinh status **000** nếu timeout/network failure; ghi đó như **failure**, không âm thầm bỏ sample thất bại khỏi thống kê.

### 15.4. Đo trong cửa sổ Job

Trong terminal B, sau khi đã lấy baseline và chuẩn bị sẵn hàm đo:

~~~bash
# Job YAML đã được dry-run và quota/policy đã kiểm ở mục trước.
kubectl apply -f bounded-load-005.yaml

# Job có thể kết thúc nhanh; trạng thái Ready chỉ chứng minh Pod started,
# không chứng minh toàn bộ 20 requests trùng với CPU loop.
kubectl -n resource-validation-lab-005 wait \
  --for=condition=Ready pod \
  -l app=bounded-load-005 --timeout=60s

measure_neighbor_005 "$EVID_005/under-load.csv"

kubectl -n resource-validation-lab-005 wait \
  --for=condition=complete job/bounded-load-005 --timeout=60s

measure_neighbor_005 "$EVID_005/recovery.csv"
~~~

**Điểm triển khai:** Không chạy **kubectl apply job** ở mục 14.3 **rồi lại apply** ở đây như một lần thử khác. Mục 14.3 minh họa thao tác tạo Job; khi thực hành đo đầy đủ, hãy tạo Job **một lần tại mục 15.4** để baseline đo trước có ý nghĩa. Các bước kiểm nodeName tại mục 14.3 áp dụng ngay sau khi tạo Job ở mục 15.4.

**Dừng ngay** nếu neighbor không Ready, có NodePressure/OOM/eviction, hoặc thời gian Job vượt budget. Nếu Job hoàn thành trước khi các samples dưới tải được đo, ghi **INCONCLUSIVE_NO_OVERLAP**, không coi kết quả là bảo vệ thành công.

### 15.5. Chuyển kết quả đo thành p95 ms và error count

~~~bash
python3 - "$EVID_005" <<'PY'
import csv
import math
import sys
from pathlib import Path

folder = Path(sys.argv[1])

def metrics(name):
    with (folder / name).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    latencies_ms = sorted(float(r["latency_s"]) * 1000 for r in rows)
    failures = sum(r["http_code"] != "200" for r in rows)
    if len(latencies_ms) != 20:
        raise SystemExit("INCONCLUSIVE: missing request samples")
    p95 = latencies_ms[math.ceil(0.95 * len(latencies_ms)) - 1]
    return {"count": len(rows), "p95_ms": round(p95, 2), "non_200": failures}

baseline = metrics("baseline.csv")
loaded = metrics("under-load.csv")
recovery = metrics("recovery.csv")

print("BASELINE", baseline)
print("UNDER_LOAD", loaded)
print("RECOVERY", recovery)

# Illustrative guardrail; production thresholds require service SLO data.
allowed_p95_ms = max(
    baseline["p95_ms"] * 1.25,
    baseline["p95_ms"] + 10.0
)
print("MAX_DEMO_P95_MS", round(allowed_p95_ms, 2))

if loaded["non_200"] or recovery["non_200"]:
    print("GUARDRAIL=FAIL_HTTP_ERROR")
elif loaded["p95_ms"] > allowed_p95_ms:
    print("GUARDRAIL=REVIEW_LATENCY_REGRESSION")
else:
    print("GUARDRAIL=WITHIN_DEMO_THRESHOLD")

print("NOTE: requires same-node evidence, overlap and resource metrics")
PY
~~~

**Kỳ vọng:** Script in ba giai đoạn và trạng thái guardrail **phụ thuộc dữ liệu đo thật**; không có một p95 dự đoán cố định. Nó không in **SECURITY_PASS**. Cần kiểm thêm node co-location, Job execution interval, Pod restarts/OOM/eviction, resource metrics và ít nhất vài lần lặp trước khi kết luận.

### 15.6. Chứng minh co-location, interval và trạng thái workload

~~~bash
kubectl -n resource-validation-lab-005 get pods -o wide

kubectl -n resource-validation-lab-005 get pod \
  protected-neighbor-005 \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}'

kubectl -n resource-validation-lab-005 get pod \
  -l app=bounded-load-005 \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.status.phase}{"\n"}{end}'

kubectl -n resource-validation-lab-005 logs \
  job/bounded-load-005 --timestamps

kubectl -n resource-validation-lab-005 describe \
  pod/protected-neighbor-005

kubectl -n resource-validation-lab-005 get events \
  --sort-by=.metadata.creationTimestamp
~~~

**Đối chiếu:** Nếu Job không cùng node, chưa chạy 12 giây, measurement không overlap, hoặc bị Pending/DeadlineExceeded/OOM, ghi **INCONCLUSIVE/FAILED_TEST_SETUP**. Nếu Job chạy đúng và protected Pod vẫn Ready, đó là điều kiện cần nhưng không đủ; phải so **latency, errors, restart counters và node conditions**.

### 15.7. Recovery và cleanup

~~~bash
# Chỉ xóa resource do lab tạo, sau khi thu logs/metrics và xác minh owner.
kubectl -n resource-validation-lab-005 delete job \
  bounded-load-005 --ignore-not-found

kubectl -n resource-validation-lab-005 get pods,resourcequota,limitrange

printf 'Review local metrics folder before deleting: %s\n' "$EVID_005"
~~~

Sau khi thực hiện các phép thử khác (mục 16), có thể dừng port-forward bằng Ctrl+C và xóa namespace **resource-validation-lab-005** nếu chắc chắn namespace hoàn toàn do lab sở hữu. **Không xóa namespace production hoặc dọn tất cả Jobs/Pods của người khác.**

### 15.8. Diễn giải phát hiện

| Quan sát | Cách đánh giá | Kết luận phù hợp |
| --- | --- | --- |
| p95 tăng nhưng nodeName khác | Không co-location | INCONCLUSIVE |
| p95 tăng khi Job đồng node, lặp lại nhất quán | Nghi contention | REVIEW/FAIL theo guardrail đã đặt |
| p95 không tăng với Job 100m, 12s | Tải thử quá nhỏ hoặc đủ capacity | Không chứng minh miễn nhiễm noisy neighbor |
| Job không tạo được do quota/admission | Policy hoạt động nhưng không có load | ADMISSION_PASS / IMPACT_UNTESTED |
| Neighbor OOM/eviction/restart | Stop signal nghiêm trọng | FAIL + ứng phó theo runbook |
| Throttling Job tăng, neighbor ổn | Job đạt CPU quota | Không suy tác động chéo |
| Container/pod logs mất hoặc metrics không có | Thiếu telemetry | INCONCLUSIVE_COVERAGE |
| Recovery p95 không về baseline | Có thể có residual contention hoặc noise | Điều tra trước khi release |

**Một bài kiểm chứng nguồn lực có chất lượng cần biết lúc nào bằng chứng không đủ**, chứ không chỉ tìm cách tạo dashboard xanh.


## 16. Lab E — Negative tests: admission chặn vượt LimitRange và ResourceQuota

### 16.1. Vì sao dùng server-side dry-run?

Không cần tạo OOM hoặc fork bomb để kiểm tra chính sách Kubernetes. Một request tạo Pod vượt LimitRange/ResourceQuota có thể bị admission chặn khi **kubectl apply --dry-run=server**; Kubernetes API không tạo Pod và không chạy workload nguy hiểm. Chỉ thử trong namespace **resource-validation-lab-005** đã tạo cho Lab C. Điều kiện là quota, LimitRange và protected Pod vẫn tồn tại; nếu thiếu precondition, ghi **INCONCLUSIVE**, không nới ngưỡng.


### 16.2. Negative test 1: Container vượt LimitRange

Lưu dưới tên **denied-by-limit-005.yaml** ngoài repository tài liệu:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-by-limit-005
  namespace: resource-validation-lab-005
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["sleep", "30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
          ephemeral-storage: "8Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
          ephemeral-storage: "32Mi"
~~~

LimitRange trong Lab C chỉ cho phép **cpu tối đa 150m** và **memory tối đa 128Mi** mỗi container. Pod giả khai báo CPU 1 và RAM 512Mi nên không được admit:

~~~bash
if OUTPUT="$(kubectl apply --dry-run=server \
  -f denied-by-limit-005.yaml 2>&1)"; then
  echo "FAIL: oversized Pod was accepted"
  exit 1
else
  printf '%s\n' "$OUTPUT"
  case "$OUTPUT" in
    *"maximum"*|*"LimitRange"*|*"exceeded quota"*)
      echo "PASS: resource admission denied oversized Pod"
      ;;
    *)
      echo "INCONCLUSIVE: failure was not an expected admission error"
      ;;
  esac
fi
~~~

**Kỳ vọng:** Error từ LimitRange hoặc ResourceQuota, không có Pod nào được tạo. Lỗi kubectl authentication, mất kết nối hoặc YAML syntax **không được coi** là chính sách PASS.

### 16.3. Negative test 2: Vượt tổng requests.memory của namespace

Lưu thành **denied-by-quota-005.yaml**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-by-quota-005
  namespace: resource-validation-lab-005
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["sleep", "30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "128Mi"
          ephemeral-storage: "8Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
          ephemeral-storage: "32Mi"
~~~

Pod này **nằm trong LimitRange mỗi container** nhưng protected Pod đang sử dụng **32Mi memory requests**. Nếu Pod giả được admit, tổng requests.memory ít nhất 160Mi, vượt quota **128Mi**.

~~~bash
kubectl -n resource-validation-lab-005 describe \
  resourcequota rv-budget-005

if OUTPUT="$(kubectl apply --dry-run=server \
  -f denied-by-quota-005.yaml 2>&1)"; then
  echo "FAIL: over-quota Pod was accepted"
  exit 1
else
  printf '%s\n' "$OUTPUT"
  case "$OUTPUT" in
    *"exceeded quota"*|*"ResourceQuota"*|*"resourcequota"*)
      echo "PASS: total namespace request budget enforced"
      ;;
    *)
      echo "INCONCLUSIVE: rejection not confirmed as quota limit"
      ;;
  esac
fi
~~~

**Kỳ vọng:** Admission từ chối vì tổng quota requests.memory. Nếu protected Pod đã bị xóa hoặc quota chưa được apply, test không còn precondition hợp lệ, không tự tuyên bố PASS.


### 16.4. Xác minh không có Pod bị từ chối và cleanup

~~~bash
kubectl -n resource-validation-lab-005 get pods \
  denied-by-limit-005 denied-by-quota-005 \
  --ignore-not-found

kubectl -n resource-validation-lab-005 get resourcequota,limitrange

# Chỉ sau khi đã hoàn thành Lab C/D và xác minh namespace sở hữu riêng.
kubectl -n resource-validation-lab-005 get pods,jobs,networkpolicies
kubectl delete namespace resource-validation-lab-005
~~~

**Kết luận:** Admission bảo vệ **cấu hình khai báo**; nó không chứng minh kubelet/runtime đã enforce CPU/memory cgroups khi workload chạy. Cần bằng chứng runtime và neighbor SLI từ các lab khác. **Không** cố tình tạo OOM hoặc saturation trên node để kiểm được eviction.

## 17. Ma trận nghiệm thu resource isolation và noisy-neighbor test

| Kiểm soát | Positive / evidence | Negative / tiêu chí lỗi |
| --- | --- | --- |
| Docker CPU cap | HostConfig và cpu.max/cpu.stat | Missing cap hoặc sai scope → FAIL/UNVERIFIED |
| Docker memory cap | HostConfig, memory.max/events | Missing cap → FAIL; không ép OOM |
| Docker PID cap | PidsLimit/pids.max | Missing pids limit → FAIL |
| Docker network none | NetworkMode none, không socket mount | Không dùng host networking để chữa lỗi |
| K8s ResourceQuota | Pod nhỏ admitted và budget còn | Over-quota Pod dry-run phải DENY |
| K8s LimitRange | Pod có giới hạn trong min/max | CPU 1/memory 512Mi dry-run phải DENY |
| K8s Pod Security | Non-root, ALL caps drop, seccomp, RO rootfs | Ghi /etc bị chặn; không có runtime socket |
| Co-location | Job/neighbor cùng nodeName | Khác node/Pending → INCONCLUSIVE |
| Controlled load | Job 100m và 12 giây, không retry | Overbudget hoặc DeadlineExceeded → STOP |
| Neighbor p95/errors | Theo guardrail định trước | Regression/5xx → REVIEW/FAIL |
| Recovery | Readiness/p95 phục hồi | Residual impact → investigate |
| Node health | Không có pressure mới | Memory/Disk/PIDPressure → STOP |
| Agent/metrics | Pod times, counters và samples đầy đủ | Missing source → INCONCLUSIVE |
| Cleanup | Chỉ tài nguyên lab được xóa | Không đụng workloads khác |

Lưu các verdict **riêng** thay vì một nhãn PASS chung:

~~~text
POLICY_ADMISSION: PASS | FAIL | UNVERIFIED
RUNTIME_CPU_CAP: PASS | FAIL | INCONCLUSIVE
RUNTIME_MEMORY_CAP: PASS | FAIL | INCONCLUSIVE
NEIGHBOR_COLOCATION: PASS | FAIL | INCONCLUSIVE
NEIGHBOR_LATENCY: PASS | FAIL | INCONCLUSIVE
NEIGHBOR_ERROR_RATE: PASS | FAIL | INCONCLUSIVE
NODE_PRESSURE: NONE_OBSERVED | DETECTED | UNVERIFIED
SECURITY_POSTURE: PASS | FAIL | UNVERIFIED
FINAL: GO | HOLD | STOP_AND_INVESTIGATE
~~~

Thiếu một nguồn bắt buộc thì **không tự cho GO** chỉ vì dashboard còn lại xanh. Exception có chủ sở hữu, phạm vi và ngày hết hạn mới có thể điều chỉnh release gate theo chính sách.

## 18. Đọc telemetry đúng: CPU throttling, OOM, node pressure

### 18.1. Prometheus/cAdvisor nếu đã được platform triển khai

Ví dụ PromQL tham khảo, **chỉ chạy nếu exporter có hai metrics và labels tương ứng**:

~~~promql
sum by (namespace, pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="resource-validation-lab-005", container!="", pod!=""
  }[5m])
)
/
clamp_min(
  sum by (namespace, pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="resource-validation-lab-005", container!="", pod!=""
    }[5m])
  ),
  0.001
)
~~~

**Giải thích:** Đây là tỷ số periods có throttling, không phải % CPU utilization hoặc trực tiếp p95 latency. Cửa sổ 5 phút cũng **quá dài** để phân biệt một Job 12 giây nếu scrape interval không đủ; khi cần, dùng cgroup counter deltas/timestamps có độ phân giải phù hợp. Không tạo giả metric bằng cách thay tên field theo suy đoán.

### 18.2. Kết hợp nhiều nguồn

- **CPU:** usage, quota/period, throttle delta, run queue, requests/limits, HPA utilization (thường so usage/request).
- **Memory:** memory.current/working set, memory.events oom_kill, LastState OOMKilled, restartCount, node MemoryPressure.
- **Ephemeral storage:** local disk/inode, Pod ephemeral-storage request/limit, emptyDir, container logs, DiskPressure.
- **I/O:** StorageClass/PVC device latency, queue depth, read/write IOPS, provider QoS, kubelet volumes.
- **Network:** CNI flows, bandwidth/conntrack, DNS latency; NetworkPolicy không phải bandwidth limit.
- **Application:** p95/p99, 5xx, throughput, queue depth, timeouts và business SLI.
- **Collector:** scraped metrics coverage, dropped events, timestamp skew, kernel/sandbox compatibility.

Một Pod có CPU throttling nhưng neighbor không giảm p95 không tự chứng minh mọi dạng tranh chấp được cách ly. Tương tự **memory.current** không chính là application heap RSS; **working set** không phải một hard memory reservation. Ghi rõ metric source và phạm vi.

### 18.3. Chất lượng dữ liệu

Nếu Pod restart, cgroup counters có thể reset; nếu image/runtime là gVisor hoặc VM, host probes có thể không nhìn đầy đủ guest behavior. Một Job chạy 12 giây trong khi scrape interval 30 giây có thể mất phần lớn dấu vết. Pod name có thể được tái dùng, nên correlation cần **Pod UID, container ID, node và event time**.

**Không thấy OOM/pressure trong một test ngắn không phải bằng chứng không thể xảy ra** dưới tải thực tế. Nếu không có đủ samples và collector health, kết luận đúng là **INCONCLUSIVE**.


## 19. Giảm noisy neighbor bằng nhiều lớp kiểm soát

### 19.1. Phòng ngừa từ ứng dụng đến node

1. **Application:** Giới hạn request body, độ phức tạp xử lý, thời gian timeout, số worker/concurrency, queue depth; dùng backpressure và per-tenant rate limits.
2. **Container:** Chạy non-root, cap drop, seccomp, rootfs readonly nếu phù hợp; memory/pids/ephemeral-storage giới hạn có căn cứ; CPU quota phù hợp loại workload.
3. **Kubernetes admission:** ResourceQuota, LimitRange, Pod Security, RBAC; default resources cho workload được review.
4. **Scheduling:** Requests đúng telemetry; node pool/class riêng cho batch jobs và latency-critical services, topology spread, taints/tolerations, podAffinity/anti-affinity phù hợp.
5. **I/O:** StorageClass, CSI backend QoS/IOPS và capacity, không dựa riêng ephemeral-storage limit để bảo vệ PVC latency.
6. **Network:** CNI shaping hoặc provider network QoS nếu có; NetworkPolicy kiểm allowed flows, không coi đó là throughput cap.
7. **Autoscaling:** HPA/VPA/KEDA được cấu hình theo application SLI, quota/node headroom và workload profile; có guardrails để không scale vô hạn.
8. **Resilience:** Readiness/startup/liveness probes hợp lý, PodDisruptionBudget, graceful termination, retries có backoff/circuit breaker.
9. **Observability:** Metrics resource và neighbor SLI, kubelet node conditions, event drops; dashboard có owner và runbook.

### 19.2. CPU limit có nên luôn đặt?

**Không có một câu trả lời duy nhất.** Với **untrusted/batch jobs**, CPU hard cap thấp và thời hạn ngắn giúp giới hạn blast radius. Nhưng với **latency-sensitive API**, quota CPU quá nhỏ có thể tạo tail latency dù node chưa bão hòa. Một số đội sử dụng CPU requests được đo tốt, không áp CPU limit cho service đáng tin, kết hợp node pools, quota, policy và monitoring; đây là **quyết định kiến trúc theo threat model**, không phải miễn trừ mặc định.

- Bỏ CPU limit cho workload không tin cậy có thể làm tăng contention.
- Tăng CPU limit bừa bãi có thể làm giảm throttling nhưng đẩy pressure sang neighbors.
- Tăng CPU requests quá mức có thể làm Pod Pending, lãng phí capacity hoặc cản scheduling.
- QoS Guaranteed giảm một số rủi ro eviction nhưng không cung cấp SLO tail latency hay giới hạn I/O.
- Giới hạn concurrency/work size ở ứng dụng thường cần thiết bên cạnh cgroup limits.

**Quyết định phải được dựa trên số liệu và thử nghiệm trên node/runtime phù hợp**, không copy một cấu hình resource cho toàn bộ services.

### 19.3. Không mở rộng đặc quyền chỉ để vượt test

Nếu workload fail do permissions hoặc resource pressure, tuyệt đối không mặc định sửa bằng:

- privileged/hostPID/hostNetwork hoặc hostPath;
- mount Docker/containerd socket;
- chmod 777 cho host mount;
- tắt seccomp/Pod Security/NetworkPolicy/TLS verification;
- đặt requests/limits quá lớn hoặc xóa ResourceQuota trên cluster dùng chung.

Chia đúng nguyên nhân:

| Nguyên nhân | Hướng xử lý |
| --- | --- |
| App processing không giới hạn | Bound input/concurrency/queues, tối ưu thuật toán |
| CPU quota thiếu | Review quota/requests theo latency và tải |
| Memory usage tăng | Sửa leak/cache, sizing và heap limits |
| Disk/inode pressure | Log rotation, temp-file lifecycle, disk accounting |
| PVC latency cao | CSI/storage QoS, tách pools hoặc volume capacity |
| Network/DNS congestion | CNI/ingress/egress shaping và connection control |
| PID exhaustion | Node podPidsLimit, threadpool caps và runtime config |
| Noisy neighbor cùng node | Dedicated pool, scheduling policy, isolation |
| Tool mất telemetry | Restore observability coverage, không nới security |

## 20. Runbook khi protected neighbor bị ảnh hưởng trong phép thử

**Tình huống:** Khi Job bounded-load chạy, p95 của protected neighbor tăng đột ngột, xuất hiện HTTP 5xx, restart hoặc node pressure. Ưu tiên **dừng nguồn tải** và bảo vệ workload, không cố kéo dài test để có thêm samples.

### 20.1. Stop, thu evidence và khoanh vùng

1. Ghi **UTC timestamp**, cluster/context, namespace, Job Pod UID, protected Pod UID, nodeName, image references, rule/policy version và owner.
2. **Ngừng Job contender do lab sở hữu**; không xóa protected Pod hoặc workload của team khác.
3. Kiểm protected Pod Ready/LastState/RestartCount, Events, app latency, CPU/memory/pids và node conditions.
4. Kiểm co-location và thời gian overlap; nếu sai node hoặc Job hoàn thành quá sớm, phân loại test setup thất bại.
5. Nếu node có MemoryPressure/DiskPressure/PIDPressure, liên hệ platform/on-call; không điều chỉnh kubelet/cgroup host không có quyền.
6. Giữ bản metric CSV, resource manifests, Job logs và snapshot theo retention; không ghi raw credentials.
7. Đo recovery khi tải đã dừng; nếu p95/error không phục hồi, điều tra I/O/network/app background tasks.
8. Quyết định **HOLD/ROLLBACK** và mở remediation ticket có owner.

### 20.2. Lệnh quan sát chỉ trên namespace lab

~~~bash
kubectl -n resource-validation-lab-005 delete job \
  bounded-load-005 --ignore-not-found

kubectl -n resource-validation-lab-005 get pods -o wide

kubectl -n resource-validation-lab-005 describe \
  pod/protected-neighbor-005

kubectl -n resource-validation-lab-005 get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n resource-validation-lab-005 describe \
  resourcequota rv-budget-005
~~~

**Trong sự cố production:** Không copy nguyên lệnh xóa namespace/job lab. Cần quyết định containment theo incident policy, controller/GitOps và quyền quản trị phù hợp; nếu nghi khai thác resource gây DoS cố ý, liên kết với runtime events, input logs, tenant identity và network flow.

### 20.3. Khi nào nâng mức sự cố?

| Dấu hiệu | Mức phản ứng |
| --- | --- |
| p95 tăng nhẹ, Job có cùng node, recovery nhanh | Sizing/isolation review |
| Neighbor không Ready hoặc HTTP 5xx liên tục | STOP và availability incident |
| Pod OOMKilled/Evicted hoặc node pressure | STOP, triage node memory/disk/PID |
| Admission cho phép resource quá budget | Policy gap/security remediation |
| Container truy cập socket runtime/hostPath trái chính sách | Security escalation; không mount thêm socket |
| Bất thường biến mất sau khi job dừng | Correlation hữu ích nhưng chưa chứng minh nguyên nhân duy nhất |
| Agent không có metric hoặc miss events | Observability coverage incident |
| Node không hồi phục sau khi stop Job | Investigate storage/network/daemon/app, có thể cần SRE |

### 20.4. Hậu kiểm và phòng ngừa

- Lập remediation PR điều chỉnh requests/limits hoặc application concurrency.
- Bổ sung alerts về quota exhaustion, node pressure, CPU throttle và neighbor SLO.
- Tách batch worker khỏi frontend nếu profile contention khác nhau.
- Kiểm lại HPA/KEDA/PDB, startup/readiness và headroom.
- Chạy lại tests trên staging có time window, guardrails và repeated controls.
- Có lịch review exceptions, owner và expiry, giữ artifact/image provenance của release.
- Không tăng mức tải trên shared cluster chỉ vì test trước không đo được sự khác biệt.


## 21. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra an toàn |
| --- | --- | --- |
| Pod bị reject ngay lúc tạo | ResourceQuota/LimitRange/PSA | Đọc admission error, describe quota/range |
| Job Pending | Affinity không thỏa, quota hoặc node thiếu capacity | Kiểm Events và nodeName; không gỡ affinity |
| Hai Pod ở khác node | Label/selector sai hoặc Pod recreate | So Pod UID/labels/nodeName; INCONCLUSIVE |
| Docker không nhận --memory-swap | Kernel/daemon/rootless/VM behavior | PLATFORM_UNSUPPORTED; không bỏ mọi limit |
| NanoCpus không như kỳ vọng | CPU controller representation khác | HostConfig và cpu.max/quota/period |
| docker stats rỗng | Container đã exit hoặc thiếu controller | Thu ở window thích hợp, không tự bịa metric |
| kubectl top không chạy | Metrics API không được triển khai | Dùng collector sẵn có, ghi coverage gap |
| p95 thay đổi ngay cả khi Job chưa chạy | Port-forward jitter, node background load | Baseline/control lặp lại và timestamps |
| Pod Ready nhưng request chậm | Probe chưa phản ánh business endpoint | Dùng app SLI/contract tests |
| CPU throttling cao, usage trung bình thấp | Bursty CPU và quota per period | Thu counter deltas và request traces |
| OOMKilled nhưng graph memory bình thường | Scrape interval bỏ peak hoặc metric scope khác | memory.events, lastState, node conditions |
| Evicted khi chưa chạm memory limit | Kubelet node pressure | Pod reason, Node Memory/Disk/PIDPressure |
| Logs làm disk đầy | Rotation/ephemeral accounting/emptyDir | Kiểm kubelet/disk/inodes, không ghi file đầy để test |
| NetworkPolicy cho contender nhưng network còn | CNI không enforce/exception node traffic | CNI policy/flow logs, không suy chặn egress |
| HPA không scale | Quota, scheduler, thiếu CPU requests/metrics | HPA conditions/Events và resource budget |
| QoS Guaranteed nhưng latency tăng | QoS không bảo đảm IO/cache/network SLO | App, storage, CNI, CPU metrics |
| gVisor không thấy cgroup counters như runc | Sandbox/guest kernel abstraction | Runtime-specific observability |
| Pressure xảy ra ngoài thời gian Job | Nguồn khác, collector time skew | So event time, node and process identity |
| p95 PASS trên 20 samples | Cỡ mẫu và tải quá nhỏ | INCONCLUSIVE_LOW_SIGNAL, repeat staging |
| Image mới đổi CPU consumption | OS/library/runtime regression | So image digest, SBOM, baseline, canary |
| Cleanup xóa logs/Job | Evidence chưa thu trước deletion | Giữ metadata/logs theo policy trước cleanup |

**Quy trình gỡ lỗi:** (1) xác nhận môi trường/quyền, (2) xác minh admission, (3) kiểm đúng node/runtime/cgroup scope, (4) xác nhận load/time budget và overlap, (5) đọc telemetry và guardrail, (6) phân loại result, (7) điều chỉnh đúng failure domain, (8) thử lại an toàn.

## 22. Checklist thực hiện kiểm chứng bảo mật giới hạn tài nguyên

### Threat model và preflight

- [ ] Phân biệt protected neighbor, contender, node/pool và shared CPU/RAM/IO/network.
- [ ] Xác nhận cluster/Docker context là staging và người thực hiện có quyền.
- [ ] Có owner/on-call, change window, node headroom, stop conditions và cleanup plan.
- [ ] Image được phê duyệt; không dùng untrusted images/privileged/hostPath/socket.
- [ ] Test có CPU/memory/PID/time quotas cứng, không dùng OOM/fork bomb/disk fill.
- [ ] Có baseline p95/error/throughput và Node Conditions trước tải.
- [ ] Đặt thresholds trước, không sửa sau khi nhìn results.

### Kiểm resource contract

- [ ] Requests/limits.cpu và memory phù hợp profile ứng dụng.
- [ ] Hiểu QoS Guaranteed/Burstable/BestEffort và giới hạn của QoS.
- [ ] ResourceQuota và LimitRange enforce trên namespace test.
- [ ] Pod non-root, seccomp RuntimeDefault, ALL caps dropped, rootfs readonly khi phù hợp.
- [ ] ServiceAccount token không tự mount nếu không cần; không có Docker/containerd socket.
- [ ] emptyDir và local ephemeral-storage giới hạn phù hợp, có log rotation.
- [ ] PIDs/FD/IO/network controls được ghi như cơ chế riêng nếu PodSpec không có hard cap portable.
- [ ] Cgroup version/runtime backend được xác nhận, metrics không bị nhầm host/container scope.

### Lab và negative tests

- [ ] Lab A: CSV baseline/recovery GATE PASS, interference GATE FAIL.
- [ ] Lab A: HTTP 503 làm gate FAIL dù latency có vẻ bình thường.
- [ ] Lab B: Docker CPU 0,25, memory 96Mi, PIDs 32, network none và job tự kết thúc.
- [ ] Lab B: Inspect/cgroup counters đã được thu, hoặc ghi rõ unsupported.
- [ ] Lab C: ResourceQuota/LimitRange/Pod Security được applied trên namespace riêng.
- [ ] Lab D: Job bounded 100m/12s, PodAffinity bắt buộc cùng node.
- [ ] Lab D: Đo baseline–under-load–recovery và giữ các CSV/Job logs/Pod UIDs.
- [ ] Lab D: Khớp nodeName và khoảng thời gian Job thực sự chạy.
- [ ] Lab E: Over-LimitRange Pod bị dry-run DENY đúng nguyên nhân.
- [ ] Lab E: Over-ResourceQuota Pod bị dry-run DENY đúng nguyên nhân.
- [ ] Không có lệnh test nào truy cập host Secret, Docker socket hoặc node storage thật.
- [ ] Chỉ cleanup resource sở hữu và không phá evidence của người khác.

### Kết luận và vận hành

- [ ] CPU throttling, memory events, pressure, p95 và error rate được đánh giá riêng.
- [ ] Không suy “zero noisy neighbor risk” từ một test low-load/20 samples.
- [ ] Metric missing, node mismatch, time-window miss hoặc sandbox gaps → INCONCLUSIVE.
- [ ] Có hồ sơ GO/HOLD/STOP, owner, exception expiry và remediation ticket khi cần.
- [ ] Có runbook dừng contender mà không xóa protected neighbor.
- [ ] Có CI/policy validation, node runtime canary và kiểm lại khi đổi kernel/CRI/CNI/CSI.
- [ ] Có giám sát ứng dụng và platform sau rollout, không chỉ policy ở admission.

## 23. Bài tập tình huống: Batch worker làm chậm API thanh toán

Một cluster nhiều tenant có ba thành phần:

- **payments-api:** 2 replicas, latency SLO nghiêm ngặt; một số requests phải truy cập database.
- **report-generator:** Batch Pod xử lý tài liệu, thường tạo file tạm và CPU bursts; CPU request 10m, không có memory limit, không giới hạn concurrency.
- **security-agent:** Agent node có metrics và audit logs, chạy trên cùng node pool.

Sau khi report-generator nhận công việc lớn, payments-api p95 tăng 40%, một replica restart, kubelet ghi **DiskPressure**, HPA muốn thêm replicas nhưng ResourceQuota namespace bị sử dụng hết. Bản SBOM mới của report-generator có một thư viện parsing đã cập nhật, khiến CPU consumption tăng. SRE đề nghị xóa LimitRange và cấp privileged cho worker để “khắc phục”.

### 23.1. Nhiệm vụ

1. Vẽ trust boundaries của container, node, namespace, disk/IO backend và workload identities.
2. Phân loại dấu hiệu: CPU throttling, memory pressure, DiskPressure, HPA quota và application regression.
3. Xác định liệu payments-api và report-generator **đang cùng node** hay chỉ cùng cluster.
4. Nêu các metadata cần lấy: Pod UID, container ID, nodeName, image digest, resources, QoS, events và timestamps.
5. Giải thích vì sao CPU request 10m không bảo đảm worker chỉ dùng 10m CPU.
6. Thiết kế requests/limits mới cho batch job dựa trên telemetry thay vì đoán.
7. Đề xuất concurrency bounds, queue/rate limits, input size limits và graceful timeouts.
8. Phân biệt ResourceQuota budget với node physical capacity và PVC IOPS QoS.
9. Lập negative tests về LimitRange/Quota **không cần tạo OOM/disk fill**.
10. Thiết kế experiment baseline/contender/recovery với guardrails, co-location và time box.
11. Kiểm cgroup v2 cpu.stat/memory.events và Kubernetes OOM/eviction signals.
12. Giải thích vì sao một Pod QoS Guaranteed vẫn có thể bị latency regression.
13. Đề xuất node pool separation/anti-affinity hoặc storage QoS theo blast radius.
14. Đánh giá có nên giữ CPU limits của payments-api theo SLO và requests hay không.
15. Điều tra dependency/image update có làm tăng workload complexity hay runtime consumption không.
16. Lập runbook STOP/rollback, ghi cảnh báo và guardrail phục hồi.
17. Phản biện đề xuất privileged/hostPath/loại ResourceQuota.
18. Viết kết luận GO/HOLD/STOP với bằng chứng, mức độ tự tin và những khoảng trống quan sát.

### 23.2. Rubric

| Tiêu chí | Bằng chứng |
| --- | --- |
| Threat model | Chỉ ra CPU/memory/PID/disk/IO/network shared boundaries |
| Admission | Có quota/range và negative dry-run tests |
| Scheduling | Requests/QoS, node co-location, headroom |
| Runtime | Cgroup quota/memory events, Pod reasons, node pressure |
| Neighbor effect | p95/errors và baseline/loaded/recovery, trùng thời điểm |
| Safe testing | Resource/time caps, không OOM/fork/disk fill, stop conditions |
| Root cause | Tách application bug, new image, I/O/backend, node capacity |
| Prevention | Backpressure, resource policies, isolation/node pools |
| Incident response | Dừng đúng workload, giữ evidence, phục hồi có owner |
| Conclusion | Không tự PASS khi nguồn metric thiếu hoặc Job khác node |

### 23.3. Câu hỏi tự kiểm tra

1. Tại sao container non-root và signed image vẫn có thể gây DoS qua CPU?
2. CPU request và CPU limit khác nhau như thế nào?
3. Vì sao CPU limit thấp có thể làm tăng tail latency?
4. CPU throttling có tự kill container không?
5. OOMKilled khác Evicted và CrashLoopBackOff ở đâu?
6. QoS Guaranteed có đảm bảo không bị eviction không?
7. Vì sao Kubernetes resource requests không phải RAM vật lý đã dành riêng?
8. PIDs của Pod có thể bị giới hạn bằng field resources.limits.pids chuẩn không?
9. ephemeral-storage limit có tự chặn PVC IOPS contention không?
10. emptyDir.medium: Memory bị tính vào tài nguyên nào?
11. NetworkPolicy có giới hạn bandwidth không?
12. ResourceQuota ngăn loại tác động nào, và không ngăn điều gì?
13. Vì sao cần xác minh cùng node trước khi kết luận noisy neighbor?
14. Vì sao 20 HTTP samples không đủ chứng minh SLO dưới tải thật?
15. Nếu không có metrics-server, có được ghi RUNTIME_VALIDATION_PASS không?
16. Rate của CPU throttled periods có bằng % thời gian request bị chậm không?
17. Vì sao cgroup v2 có memory.events và pids.max hữu ích nhưng chưa đủ?
18. Khi Job test hoàn thành trước khi đo, nên kết luận thế nào?
19. Tại sao một HTTP 503 phải tính vào error rate kể cả request thành công qua curl?
20. Vì sao xóa quota hoặc bật privileged không phải cách sửa resource pressure?
21. Có thể so kết quả runc và gVisor như cùng instrumentation không?
22. Kết quả PASS từ server-side dry-run chứng minh điều gì?
23. Khi Node DiskPressure xuất hiện, người vận hành nên ưu tiên hành động nào?
24. Tại sao cần ghi chính xác image digest, Pod UID và node trong báo cáo?

## 24. Nguồn tham khảo và ghi nhớ

**Đối chiếu cú pháp/tính năng theo phiên bản Docker/Kubernetes và backend của tổ chức:**

- Kubernetes — Resource Management for Pods and Containers: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- Kubernetes — Resource Quotas: https://kubernetes.io/docs/concepts/policy/resource-quotas/
- Kubernetes — Limit Ranges: https://kubernetes.io/docs/concepts/policy/limit-range/
- Kubernetes — Pod Quality of Service Classes: https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/
- Kubernetes — Node-pressure Eviction: https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/
- Kubernetes — Assign Pods to Nodes / Affinity: https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Jobs: https://kubernetes.io/docs/concepts/workloads/controllers/job/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — HPA: https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/
- Docker — Runtime resource constraints: https://docs.docker.com/engine/containers/resource_constraints/
- Docker CLI — docker stats: https://docs.docker.com/reference/cli/docker/container/stats/
- Linux kernel — Control Group v2: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Prometheus — Query Functions: https://prometheus.io/docs/prometheus/latest/querying/functions/

### Ghi nhớ trọng tâm

- **Giới hạn tài nguyên là an ninh về khả dụng:** Không cần container escape để làm neighbor giảm SLO.
- **Request dùng cho scheduling/weight; limit là hard cap tùy resource/controller.** CPU throttling khác memory OOM và node eviction.
- **ResourceQuota/LimitRange là admission policy, không phải SLO guarantee** và không trực tiếp giới hạn PVC IOPS hoặc network bandwidth.
- **Noisy-neighbor test cần đúng domain chia sẻ**, xác minh co-location, cùng window, baseline và recovery.
- **An toàn trước stress:** Job có CPU/memory/PID/time budget, có stop conditions, không tạo OOM/fork bomb/disk fill trong shared cluster.
- **Bằng chứng đa nguồn:** cgroup metrics, Pod status/Events, node conditions, p95/errors, image/resource revisions và collector health.
- **Một bài đo quá nhỏ có thể INCONCLUSIVE dù không thấy regression**; không gọi điều đó là zero risk.
- **Khi test gây ảnh hưởng**, dừng đúng contender, giữ chứng cứ và xử lý root cause; không mở privileged, hostPath hoặc xóa policies để hết lỗi.
