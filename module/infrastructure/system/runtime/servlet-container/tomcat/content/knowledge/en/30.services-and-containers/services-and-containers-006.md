# Giới hạn CPU, bộ nhớ và file descriptor

Một ứng dụng web Java có thể xử lý request ổn định trên máy phát triển nhưng khi chạy Apache Tomcat dưới **systemd**, **Docker** hoặc **Kubernetes** lại xuất hiện các hiện tượng khó giải thích: CPU toàn host còn rảnh nhưng p99 latency tăng; heap của JVM mới dùng một nửa `-Xmx` mà container bị `OOMKilled`; Tomcat còn worker threads nhưng không nhận kết nối mới và log báo `Too many open files`.

Ba nhóm giới hạn **CPU, memory và file descriptor (FD)** đến từ các tầng khác nhau của Linux, cgroups, runtime container, process và chính Tomcat/JVM. Chúng không thể được sửa bằng một tham số duy nhất. Bài học thuộc chương **Dịch vụ và container** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, kết nối kiến thức Connector, servlet request threads, classloader, TLS, JNDI, logging, giám sát và xử lý sự cố production để xây dựng một **resource budget có thể đo và kiểm chứng**.

**Sau bài này, người học có thể:** giải thích CPU throttling khác CPU saturation; lập ngân sách heap + non-heap + native + OS trong giới hạn memory; tính toán giới hạn FD từ Tomcat connections và những tài nguyên khác; cấu hình resource constraints tại systemd/Docker/Kubernetes; kiểm tra giới hạn có hiệu lực qua `/proc`, cgroup v2, `jcmd` và metrics; thực hiện load test, cảnh báo và runbook khi một giới hạn bị chạm.

**Ngữ cảnh phiên bản:** ví dụ dùng Tomcat 11.0.x, HotSpot/OpenJDK 21+ trên Linux và cơ chế cgroup v2. Với JDK/Tomcat, cgroup v1, container runtime, Linux distribution hay Kubernetes khác, đối chiếu tài liệu đúng phiên bản và kiểm tra **giá trị hiệu lực ở runtime**. Tất cả thông số lab như `2 CPU`, `2 GiB` hay `65535 FD` chỉ để minh họa cách tính, **không** phải mẫu production áp dụng cho mọi service.

## 1. Năm tầng cùng tác động lên một JVM Tomcat

### 1.1. Nhìn tổng thể

```mermaid
flowchart TD
    U[Client request] --> L[Ingress / load balancer]
    L --> T[Tomcat Connector / Executor]
    T --> J[JVM heap, GC, threads, native memory]
    J --> P[Linux process RLIMIT: nofile, stack, nproc]
    P --> C[cgroup: CPU, memory, pids, I/O]
    C --> H[Node / VM: physical CPU, RAM, kernel, disk]
    T --> D[Database, broker, external APIs]
```

Sơ đồ khái niệm cho **những lớp giới hạn lồng nhau**, không phải đường thực thi tuần tự một HTTP request qua từng box. Tomcat request sẽ đồng thời tiêu dùng CPU time, heap/native memory, socket FD và tài nguyên downstream.

### 1.2. Cùng tên “limit” nhưng khác đối tượng

| Tầng | Ví dụ cấu hình | Điều gì bị giới hạn? |
|---|---|---|
| Tomcat Connector | `maxThreads`, `maxConnections`, `acceptCount` | Request processing threads, accepted connections, OS listen backlog hint |
| JVM | `-Xmx`, `-Xss`, `MaxDirectMemorySize` | Một số vùng memory hoặc thread stack; không phải RSS tổng |
| Process RLIMIT | `RLIMIT_NOFILE`, `RLIMIT_NPROC` | Open FDs mỗi process, số task/process theo semantics OS |
| cgroup v2 | `cpu.max`, `memory.max`, `pids.max` | Resource của cgroup và descendants |
| Scheduler/orchestrator | K8s requests/limits, placement, QoS | Admission/scheduling, kernel cgroup constraints, eviction behavior |
| Host/kernel | Physical RAM/CPU, `fs.file-max`, conntrack | Năng lực node/chia sẻ toàn hệ thống |

Ví dụ đặt `maxConnections=8192` trong Tomcat không bảo đảm JVM mở được 8192 sockets nếu process có FD soft limit 1024. Tương tự, tăng `-Xmx` lên 4 GiB không mở rộng Kubernetes memory limit 2 GiB; điều đó có thể khiến container bị kill nhanh hơn.

### 1.3. Request, limit và effective ceiling

Trong Kubernetes:

- **CPU request** chủ yếu phục vụ scheduling và tỷ trọng CPU khi cạnh tranh; không phải hard cap.
- **CPU limit** là giới hạn CPU time được kernel áp dụng qua cgroup; vượt quota có thể bị throttling.
- **Memory request** chủ yếu là điều kiện scheduling, có thể ảnh hưởng memory protection trên cgroup v2 và eviction.
- **Memory limit** là trần được kernel thực thi qua reclaim/OOM behavior, không phải target heap.
- **FD limit** thường là RLIMIT_NOFILE của process/container, **không** phải một thuộc tính Kubernetes `resources.limits.nofile` tiêu chuẩn.

Giới hạn hiệu lực có thể bị ràng buộc bởi **parent slice/cgroup**, node policy hoặc runtime dù cấu hình con trông rộng hơn.

### 1.4. Resource budget phải đi từ nhu cầu dịch vụ

Trước khi chọn các số giới hạn, xác định:

1. RPS/traffic mix và p95/p99 latency mục tiêu.
2. Số request đồng thời và tỷ lệ blocking JDBC/HTTP calls.
3. Số idle HTTP keep-alive, WebSocket/SSE clients, outbound connections.
4. Heap/live-set sau GC, Metaspace, direct/native memory, thread count.
5. Tốc độ khởi động, JIT/GC CPU và traffic burst.
6. N+1 capacity sau khi mất một Tomcat instance.
7. SLO/error budget và restart/failover strategy.

**Đặt limit là đặt điều kiện vận hành**, không phải thay thế capacity planning.

## 2. CPU: core vật lý, CPU request, quota và saturation

### 2.1. Một CPU trong container là bao nhiêu?

Trong Kubernetes, `cpu: "1"` tương đương **một CPU core worth of time** trong hệ thống đo của Kubernetes. `500m` là 0,5 CPU; `1500m` là 1,5 CPU. Đó là **quota/amount trung bình theo scheduler**, không bắt buộc pin process vào một core vật lý duy nhất.

Ví dụ một container limit 2 CPUs có thể chạy trên các cores khác nhau của node, tiêu thụ tối đa khoảng hai core-seconds CPU time mỗi giây trong cách hạch toán quota thích hợp.

### 2.2. Saturation khác throttling

**CPU saturation:** work đòi hỏi nhiều CPU hơn compute capacity có thể cấp, dẫn đến runnable queue/latency cao.

**CPU throttling:** cgroup tiêu hết CPU time quota của period và kernel tạm ngừng cấp CPU time cho những tasks trong nhóm **cho tới period tiếp theo**, ngay cả khi những CPU cores khác trên host đang rảnh.

```text
Container CPU limit: 1 core
Period (minh họa): 100 ms
Quota: 100 ms CPU time mỗi period

Nếu 4 threads thực sự chạy đồng thời:
  4 threads x 25 ms wall time ≈ 100 ms CPU time
=> Quota có thể hết sớm trong period, tasks phải chờ reset.

Host có thể vẫn còn nhiều cores rảnh.
```

Các số minh họa về quota sharing, không phải cam kết kernel scheduler cấp CPU theo từng thread chính xác. CPU throttling có thể làm request p99, GC stop-the-world wall time và TLS handshake xấu đi.

### 2.3. Không suy CPU % từ một metric đơn độc

`container_cpu_usage_seconds_total` theo Prometheus thường là counter CPU seconds tiêu thụ. Nếu rate là 1,2 CPU-seconds/second, workload đang dùng tương đương 1,2 cores.

Nếu Dashboard hiển thị `120%`, phải biết mẫu số là **một core**, toàn node, container limit hay requested CPU. `120%` trên dashboard không tự đồng nghĩa vượt CPU limit.

### 2.4. CPU weight/shares khác quota

`cpu.weight` (cgroup v2), Docker CPU shares hay Kubernetes CPU request ảnh hưởng tỷ phần khi CPU contention, không phải upper bound tuyệt đối như `cpu.max`.

Một container không có CPU limit có thể dùng thêm CPU nếu node rảnh. Nhưng không đặt limit cũng có rủi ro noisy neighbor; cần xác định chính sách cluster, request, QoS và khả năng cách ly.

### 2.5. cpuset/affinity là một giới hạn khác

`cpuset.cpus.effective` ràng buộc các logical CPUs mà cgroup có thể chạy. `cpu.max` quy định budget thời gian CPU. Cả hai có thể cùng tồn tại; parent cpuset, Linux scheduling classes, NUMA và SMT cũng ảnh hưởng capacity.

Không coi `cpu.max = max ...` nghĩa process luôn sử dụng mọi CPUs vật lý của host.

## 3. cgroup v2: đọc giới hạn và mức throttling CPU

### 3.1. Những file quan trọng

Trong một cgroup v2 có CPU controller, thường có:

```text
cpu.max
cpu.stat
cpu.weight
cpu.pressure
cpuset.cpus.effective
```

Đường dẫn hiển thị qua `/sys/fs/cgroup` có thể là mount namespace của container hoặc một thư mục con của process. Khi kiểm tra host, cần xác định process cgroup từ `/proc/<PID>/cgroup` và mount topology, tránh đọc cgroup root toàn host rồi kết luận cho container.

### 3.2. `cpu.max` gồm quota và period

Ví dụ:

```text
200000 100000
```

Nghĩa là **200.000 microseconds CPU quota mỗi 100.000 microseconds period** ⇒ tương đương 2 CPU cores worth of time theo chu kỳ đó.

```text
max 100000
```

nghĩa không có quota CPU cục bộ qua `cpu.max` của cgroup này. Tuy nhiên **ancestor cgroups**, cpuset và node contention vẫn có thể giới hạn năng lực thực.

### 3.3. `cpu.stat`

Ví dụ:

```text
usage_usec 95740219
user_usec 82001311
system_usec 13738908
nr_periods 90223
nr_throttled 15102
throttled_usec 14532093
```

Ý nghĩa:

- `usage_usec`: CPU time tiêu thụ của cgroup theo microseconds.
- `nr_periods`: số scheduling periods có được hạch toán.
- `nr_throttled`: số periods có throttling.
- `throttled_usec`: accumulated throttled time theo semantics kernel.
- `user_usec/system_usec`: CPU time theo user/kernel mode.

Đọc **delta trong cùng cửa sổ đo**, không kết luận từ một giá trị counter đã cộng dồn từ đầu container. Cũng không lấy `throttled_usec` chia wall time rồi gọi đó là “% request thất bại”: đây là chỉ số scheduling, không trực tiếp là tỷ lệ HTTP errors.

### 3.4. Lệnh đọc trong môi trường có quyền

```bash
# Ví dụ trên cgroup v2 mount của container hiện tại:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.weight

# Kiểm tra process cgroup và Linux mounts nếu path không khớp:
cat /proc/self/cgroup
cat /proc/self/mountinfo
```

Các lệnh chỉ đọc; trong container có namespace phức tạp đường dẫn thực có thể khác. Không viết trực tiếp vào `cpu.max` của production host để “thử cho nhanh”, vì có thể thay đổi cả parent slice và service khác.

### 3.5. Nếu host dùng cgroup v1

Các interfaces tương đương thường thuộc:

```text
cpu.cfs_quota_us
cpu.cfs_period_us
cpu.stat
cpu.shares
```

Nhưng cấu trúc mount paths và semantics có thể khác. Trước tiên xác định version, **không** tạo một script luôn giả định `/sys/fs/cgroup/cpu.max` tồn tại trên mọi Linux.

## 4. JVM nhận biết CPU quota ra sao?

### 4.1. Container awareness của HotSpot

Trên các bản HotSpot/OpenJDK hỗ trợ Linux container, tùy chọn `-XX:+UseContainerSupport` được bật mặc định. JVM có thể xem cgroup constraints khi xác định bộ xử lý khả dụng và giới hạn bộ nhớ để tính các giá trị ergonomic.

Kiểm tra bằng:

```bash
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
```

Output của `-XshowSettings:system` thay đổi theo JDK/container và có thể không cung cấp đầy đủ nếu không hỗ trợ cgroup environment. Dùng `java -version` trước khi tin mặc định của một blog.

### 4.2. `Runtime.availableProcessors()` không nhất thiết bằng CPU request

Số CPU JVM nhìn thấy có thể phụ thuộc vào affinity/cpuset, quota, JVM version và `-XX:ActiveProcessorCount`. Kubernetes **CPU request** không phải một lời hứa Java sẽ luôn thấy đúng số CPUs bằng request.

Điều này tác động đến:

- GC worker/concurrent GC threads.
- ForkJoinPool common pool parallelism.
- JIT/compiler threads.
- Các thư viện dùng `availableProcessors()` để mặc định thread pool size.

Một app thấy CPU quota 2 mà tự tạo 64 worker threads không có nghĩa 64 threads đều chạy hiệu quả đồng thời.

### 4.3. Có nên dùng `ActiveProcessorCount`?

Ví dụ khi có lý do rõ ràng:

```text
-XX:ActiveProcessorCount=2
```

JVM dùng giá trị để tính một số thread pools/ergonomic decisions. Tuy nhiên nó **không tăng CPU quota thực của cgroup** và có thể làm mọi thread pool/library defaults thay đổi. Trước khi set thủ công, đo JVM-detected CPUs, quota/affinity và hiệu năng; đừng đặt theo số core của máy host.

### 4.4. Container CPU limit tác động tới GC

Một GC có nhiều parallel worker threads có thể tiêu hết quota trước khi hoàn tất một phase; p99 tăng dù host vẫn rảnh. Mặt khác giảm parallelism quá mạnh có thể kéo dài GC.

Quan sát đồng thời:

```text
CPU usage cores
cgroup CPU throttling rate / time
JVM GC pause duration and frequency
JVM application runnable threads
Tomcat busy request threads
Request p95/p99 and queue/DB waits
```

Không chỉ tăng `-XX:ParallelGCThreads` hay `maxThreads` để “chạy nhanh hơn” khi CPU đang bị throttled.

## 5. Chọn CPU request/limit theo workload

### 5.1. Ví dụ hai policies

**Policy A — bounded CPU:**

```yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1"
```

Scheduler dự trù 0,5 CPU theo request, cgroup giới hạn tối đa khoảng 1 CPU. Khi service burst lên > 1 CPU worth, sẽ có throttling; RPS/latency cần chấp nhận điều đó.

**Policy B — đặt request nhưng không quota CPU:**

```yaml
resources:
  requests:
    cpu: "1"
```

Container có quyền cạnh tranh CPU dựa trên weighting và scheduling; không có hard CPU quota **tại container vì cấu hình này**. Vẫn chịu node contention, parent quotas, namespace policy và runtime limits khác. Hệ thống có thể cho phép burst tốt hơn, đổi lại cần quản trị noisy neighbors.

### 5.2. Giới hạn CPU và autoscaling

HPA có thể quyết định scale theo CPU utilization tương đối với **CPU request**. Nếu đặt request quá thấp so với thực tế, HPA có thể scale quá sớm; nếu quá cao, scale quá muộn. Quota throttling còn có thể làm latency xấu đi ngay trước khi CPU usage đạt mục tiêu theo cách bạn đang vẽ.

Cần kiểm tra HPA metrics, request, limit, scale behavior và warm-up thời gian tạo Pod, không chỉ max replicas.

### 5.3. Capacity N+1 khi mất một instance

Giả sử cụm có ba Pod Tomcat, mỗi Pod bình thường xử lý 200 RPS với CPU usage 0,8 core và CPU limit 1 core. Nếu một Pod mất, hai Pod phải chia lại 600 RPS, tức trung bình 300 RPS/Pod. Nếu CPU scale gần tuyến tính theo RPS, có nguy cơ cần ~1,2 cores/Pod, vượt quota 1 core. Nhưng phép tính **chỉ là giả định**; phải benchmark thực tế vì DB, GC, cache và load balancing không tuyến tính.

Một cấu hình “mỗi Pod đủ mạnh trong normal load” chưa đủ cho SLA khi failover.

### 5.4. Khi nào tăng CPU limit?

Nếu evidence cho thấy tăng `nr_throttled`/`throttled_usec` đồng thời với p99/GC pause tăng, host còn CPU capacity và app có thể tận dụng thêm, thử tăng quota trong staging/canary.

Nếu CPU usage luôn thấp và p99 tăng do JDBC pool wait hoặc lock contention, tăng quota không sửa nguyên nhân. Nếu node CPU đã đầy, tăng limit cho một Pod có thể làm Pod khác chậm.

## 6. Memory: không được đồng nhất `-Xmx` với container limit

### 6.1. Thành phần bộ nhớ của Tomcat JVM

```text
Tomcat JVM process / cgroup memory
├── Java heap: objects, Servlet request/session/caches
├── Metaspace: class metadata, WebappClassLoader generations
├── Compressed class space / class metadata related mappings
├── JIT code cache
├── Thread stacks and native thread structures
├── Direct / mapped ByteBuffers, NIO buffers
├── GC native data, JVM internal allocations
├── TLS/OpenSSL/JNI libraries and native allocators
├── File mappings and page cache (cgroup accounting rules)
├── Kernel socket-related memory (scope depends on kernel)
└── Other containers/processes in Pod or parent cgroup
```

Một lượng nhỏ **heap used** không có nghĩa RAM cgroup còn nhiều. Tùy container layout, memory cgroup có thể hạch toán **file cache**, kernel memory và nhiều processes, không chỉ resident bytes của Java heap.

### 6.2. Bốn số cần phân biệt

| Chỉ số | Câu hỏi trả lời | Không thể dùng để kết luận |
|---|---|---|
| `-Xmx` / max heap | Trần heap được cấu hình | Không phải trần RSS |
| Heap used | Heap objects đang chiếm bao nhiêu | Không bao gồm toàn bộ non-heap |
| Process RSS | Resident pages của process | Không bằng tổng cgroup usage một cách trực tiếp |
| `memory.current` | Memory charge tại cgroup và descendants | Không chỉ là JVM heap |
| `memory.max` | Hard memory limit cgroup | Không tự là JVM MaxRAM |

Với cgroup v2, parent cgroup có thể bị limit chặt hơn child. Giá trị `max` tại child không bảo đảm không có limit ở ancestor.

### 6.3. Memory limit không phải bảo đảm OOM tức thì

Kubernetes document mô tả memory limit được kernel thực thi thông qua OOM behavior, **reactive** khi áp lực allocation và reclaim xảy ra. Usage có thể thoáng vượt trần hoặc giảm qua reclaim trước khi kill, tùy kernel behavior.

CPU quota thường làm task chờ (throttling); memory hard limit nếu không reclaim đủ có thể khiến kernel chọn process để kill. Đây là hai failure modes khác nhau, cần alert và runbook khác.

### 6.4. Vì sao tăng `-Xmx` có thể gây OOMKilled?

Ví dụ Pod container limit = 2 GiB:

```text
JVM heap max             1.5 GiB
Metaspace/native/etc.    0.7 GiB (minh họa)
Total charged memory     2.2 GiB
Container hard limit     2.0 GiB
```

Không có chuyện container cấp thêm RAM chỉ vì JVM cho phép heap tăng đến 1,5 GiB. Ngay cả khi JVM chưa ném `java.lang.OutOfMemoryError: Java heap space`, kernel có thể kill process.

## 7. Lập memory budget trước khi chọn heap size

### 7.1. Công thức tư duy

\[
M_{\text{container}} \ge
M_{\text{heap}}
+ M_{\text{metaspace}}
+ M_{\text{code}}
+ M_{\text{threads}}
+ M_{\text{direct/native}}
+ M_{\text{other cgroup charges}}
+ M_{\text{headroom}}
\]

Đây là cách **phân nhóm ngân sách**, không phải phương trình cộng chính xác ở mọi thời điểm: một số số đo có overlap, committed khác resident, page cache có thể reclaim, GC/native buffers có động học riêng. Dùng dữ liệu từ **cùng một workload** và xác minh bằng cgroup actual.

### 7.2. Ví dụ 2 GiB memory limit

Giả sử dự kiến high-water marks:

| Nhóm | Budget giả định |
|---|---:|
| Java heap max | 1.024 MiB |
| Metaspace/class metadata | 192 MiB |
| JIT code cache | 64 MiB |
| Direct buffers/native I/O | 192 MiB |
| 200 thread stacks/native structures | 200 MiB |
| GC/internal/file/socket/other | 192 MiB |
| **Tổng budget** | **1.864 MiB** |
| Limit 2 GiB = 2.048 MiB | **Headroom 184 MiB (~9%)** |

Các số trên là ví dụ **khá sát trần**, không phải profile khuyến nghị. Một traffic burst, nhiều uploads hoặc tăng thread/direct buffers có thể phá headroom nhanh. Cần thêm biên an toàn qua load test và metrics peak, không chỉ đo trạng thái idle.

### 7.3. Đếm thread stacks đúng cách

`-Xss1m` là thread stack size setting được HotSpot sử dụng trong mô hình thích hợp, không có nghĩa mỗi thread luôn chiếm chính xác 1 MiB RSS đã resident. Reserved/committed memory, guard pages, OS stack details và virtual threads khác nhau.

Nếu Tomcat executor, background schedulers, JDBC pool, logging, GC/JIT threads cùng tạo nhiều **platform threads**, native thread budget có thể đáng kể. Không tính mỗi idle NIO connection như một platform thread riêng.

### 7.4. `-XX:MaxRAMPercentage` và `-Xmx`

Trong JDK container-aware:

```text
-XX:MaxRAMPercentage=50.0
```

giúp JVM tính maximum heap tương đối với memory mà JVM nhìn thấy theo semantics version/ergonomics, nếu không có override heap cố định chi phối. Điều đó **không** đặt memory limit container thành 50% hay hạn chế tổng native memory.

Nếu có `-Xmx1024m`, đây là cấu hình heap max tường minh. Hãy kiểm tra effective `MaxHeapSize` thay vì suy từ cả hai flags cùng tồn tại.

### 7.5. Một ví dụ flags để benchmark

```text
-Xms512m
-Xmx1024m
-XX:MaxDirectMemorySize=256m
-XX:MaxMetaspaceSize=256m
-Xss1m
-XX:+ExitOnOutOfMemoryError
```

Chỉ là **đầu vào test lab**, không phải cách chữa mọi OOM. `MaxMetaspaceSize` thấp có thể khiến classloading thất bại sớm; `MaxDirectMemorySize` quá nhỏ có thể làm I/O fail. `ExitOnOutOfMemoryError` khiến JVM exit trên Java OOME theo option semantics, nhưng không bảo đảm chạy cleanup trong trường hợp **kernel OOM kill**. Phải kiểm tra JDK flags và mục tiêu restart/orchestration trước khi dùng.

## 8. Container memory awareness và những bẫy cấu hình

### 8.1. `UseContainerSupport`

JDK 21 HotSpot mặc định có container support trên Linux phù hợp. JVM dùng container-reported CPU/memory limits để lựa chọn ergonomic settings theo platform support.

Nếu tắt:

```text
-XX:-UseContainerSupport
```

JVM có thể nhìn nhiều RAM/CPU host hơn và chọn heap/GC threads không tương ứng resource limit của container. Không tắt để “tăng throughput” nếu chưa benchmark và không hiểu cgroup v1/v2/JDK implementation.

### 8.2. JVM và container runtime cùng có version

Điều quan trọng:

- JDK 8 update rất cũ có thể chưa hiểu cgroup v2 hoặc có behavior khác JDK 21.
- JDK security/patch release có thể thay cách tính active processor count.
- Nested cgroups/parent limits làm số báo cáo khác Pod manifest.
- Kubernetes memory request không biến thành `-Xmx`.
- Container image tag như `latest` không ghi được exact JDK patch để tái lập.

Ghi Java vendor/version và container image digest trong runbook.

### 8.3. Đo effective heap và resource container

```bash
# Đọc JVM flags từ process JVM được phép:
jcmd <JAVA_PID> VM.flags
jcmd <JAVA_PID> GC.heap_info

# So với cgroup v2:
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.stat
```

`<JAVA_PID>` là placeholder. JDK attach có thể yêu cầu cùng user/service namespace; một số runtime image không có `jcmd`. Trong host có nhiều containers, phải xác định **đúng process và cgroup**, không dùng `jcmd -l` của host rồi chọn theo tên chung.

### 8.4. Không lấy `free -h` làm memory limit của container

Trong nhiều containers, `free -h` hoặc `/proc/meminfo` có thể báo RAM host. Giá trị hard limit mà cgroup thực thi phải được xác minh tại đúng cgroup; trong Kubernetes còn phải xem Pod/container spec và parent constraints.

### 8.5. Vấn đề với swap

Memory + swap behavior khác theo Docker flags, node settings, cgroup version, kubelet và Kubernetes swap feature settings. Swap có thể kéo dài latency/GC và ảnh hưởng OOM behavior.

Không tự thêm `--memory-swap=-1` hoặc bật swap trên node production mà không kiểm tra policy và I/O latency; ưu tiên giới hạn đã được tổ chức quản trị, đo memory pressure và dùng memory budget thực.


## 9. cgroup v2 memory: giới hạn, pressure và OOM events

### 9.1. Các file cần biết

```text
memory.current       Current memory charge (bytes)
memory.peak          Peak usage theo kernel semantics
memory.min           Hard memory protection
memory.low           Best-effort protection
memory.high          Reclaim/throttling boundary
memory.max           Hard limit hoặc max
memory.swap.max      Swap limit theo cgroup policy
memory.events        Counters low/high/max/oom/oom_kill
memory.stat          Breakdown anon/file/kernel/sock ...
memory.pressure      Pressure Stall Information (nếu hỗ trợ)
```

Không phải mọi file tồn tại hoặc hoạt động như nhau trên mọi kernel version/container runtime. Cgroup v1 thường dùng `memory.usage_in_bytes`, `memory.limit_in_bytes` và `memory.failcnt` với semantics khác.

### 9.2. `memory.high` khác `memory.max`

Theo cgroup v2 docs:

- `memory.high` là ngưỡng pressure/reclaim; vượt ngưỡng có thể khiến tasks bị trì hoãn hoặc phải reclaim. Vượt high **không tự kích hoạt OOM killer**.
- `memory.max` là giới hạn hard, bảo vệ cuối cùng. Khi không reclaim đủ, cgroup có thể vào trạng thái OOM và kernel chọn tiến trình để kill.
- `memory.low/min` là cơ chế memory protection, không giống Java heap min.
- `memory.current` là dung lượng đang charged, không bằng `-Xmx` hay GC used heap.

Nếu thấy `memory.max` trả `max`, điều đó chỉ nói **không có hard limit cục bộ ở file này**; parent cgroup, host hoặc orchestrator vẫn có thể giới hạn.

### 9.3. `memory.events` có ý nghĩa gì?

Ví dụ:

```text
low 0
high 381
max 74
oom 3
oom_kill 1
oom_group_kill 0
```

- `high`: số lần cgroup rơi vào reclaim/throttle do high boundary.
- `max`: số lần usage sắp vượt hard max.
- `oom`: OOM situations theo kernel semantics, **không** nhất thiết mỗi lần đều kill.
- `oom_kill`: số processes bị OOM killer kill thuộc cgroup scope.

Các counters là số sự kiện, không phải bytes hoặc số request lỗi. `memory.events` có tính **hierarchical**; dùng `memory.events.local` khi cần chỉ quan sát local cgroup event, và xem parent cgroups nếu có nested limits.

### 9.4. Read-only diagnostics

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat

# Cân nhắc đọc trên đúng process cgroup:
cat /proc/self/cgroup
```

Không thay `memory.max` trực tiếp trong live production cgroup để né OOM nếu change chưa được duyệt, vì parent allocation, QoS và orchestrator reconciliation có thể khác.

### 9.5. Memory pressure trước khi OOM

Có thể có pressure/reclaim nặng, latency tăng và JVM vẫn không ném exception. Nếu hỗ trợ PSI, `memory.pressure` cung cấp các chỉ số thời gian tasks bị stall do memory; ghép với `memory.events.high`, GC pause, request p99 và node-level memory pressure.

Không đợi đến `oom_kill>0` mới bắt đầu alert.

## 10. Java OutOfMemoryError và Linux OOM kill: phải phân biệt

### 10.1. Hai nhóm sự kiện

**Java OOME:** JVM tự phát hiện allocation không đáp ứng một vùng hoặc giới hạn và ném exception, ví dụ:

```text
java.lang.OutOfMemoryError: Java heap space
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Direct buffer memory
java.lang.OutOfMemoryError: unable to create native thread
```

**Kernel/cgroup OOM kill:** kernel chọn một process và gửi signal khiến nó chấm dứt; process **không nhất thiết** có cơ hội ghi Java OOME, heap dump hoặc shutdown hooks.

### 10.2. Exit code 137 không tự chứng minh OOM

Trên Linux, exit code 137 thường tương đương process kết thúc bởi `SIGKILL` (128 + 9). Kubernetes có thể báo container `Reason: OOMKilled` và exit code 137 nếu bị OOM. Nhưng một `kill -9` do operator cũng có thể cho exit code 137; dựa **kết hợp** Pod status, cgroup `oom_kill`, kernel logs và timeline.

Trạng thái `CrashLoopBackOff` chỉ là backoff khi container restart thất bại nhiều lần, không phải root cause.

### 10.3. Phép phân loại nhanh

| Triệu chứng | Nguồn chứng cứ | Hành động đầu |
|---|---|---|
| Log `Java heap space`, JVM sống hoặc exit theo flag | JVM error/GC logs, heap stats | Xem heap/live set, `-Xmx` |
| `Metaspace` | JVM logs, classloader statistics | Xem class unloading/redeploy |
| `Direct buffer memory` | Direct memory metrics/NMT | Xem NIO/direct buffers, cap |
| `unable to create native thread` | Thread count, pids/stack/native memory | Xem `pids.max`, `TasksMax`, RLIMIT |
| `OOMKilled`, không có Java OOME | Pod lastState, cgroup/kernel events | Xem container memory budget/limits |
| Host node OOM, nhiều Pod bị ảnh hưởng | Node events, kernel journal | Xem node memory pressure, scheduling |
| RSS tăng còn heap used ổn | NMT, direct buffer, threads, OS | Điều tra native/cgroup accounting |

### 10.4. Heap dump options không cứu được mọi OOM

`-XX:+HeapDumpOnOutOfMemoryError` có thể ghi HPROF khi JVM ném OOME phù hợp; `-XX:HeapDumpPath` chỉ chỗ lưu. **Kernel SIGKILL không đảm bảo thực thi các options này**.

Heap dumps có thể lớn, gây pressure trên disk và chứa access tokens, passwords, sessions, PII. Không bật mặc định dump ra writable layer nhỏ của container hoặc shared public volume mà chưa có quota, ACL/encryption, retention và incident handling.

### 10.5. Có cần restart khi bị OOME?

Nhiều Java OOMEs khiến service không đáng tin để tiếp tục; `-XX:+ExitOnOutOfMemoryError` hoặc crash policy có thể giúp orchestration restart, nhưng cần xác nhận data integrity, active transactions, queue retry và graceful path. Tự động restart **không sửa memory leak**; phải thu và phân tích bằng chứng nếu lỗi lặp lại.

## 11. Quan sát bộ nhớ JVM và native bằng công cụ chuẩn

### 11.1. JVM metrics cơ bản

Thu:

```text
jvm_memory_used_bytes{area="heap"}
jvm_memory_used_bytes{area="nonheap"}
jvm_memory_max_bytes
jvm_gc_pause_seconds
jvm_threads_live_threads
process_resident_memory_bytes
container_memory_working_set_bytes / container memory.current
container_memory_failures / cgroup memory.events
```

Tên cụ thể tùy Micrometer, Prometheus exporter, Kubernetes/cAdvisor và version. `working_set` là một chỉ số tính toán, không phải hard memory limit. Sử dụng đúng metadata, không lấy mọi metric có chữ "memory" thay cho nhau.

### 11.2. `jcmd` trên một JVM

```bash
jcmd <JAVA_PID> VM.flags
jcmd <JAVA_PID> GC.heap_info
jcmd <JAVA_PID> Thread.print -l
```

Các lệnh attach phụ thuộc JDK tools, quyền process namespace, security settings. Thread dump lớn có overhead; không thu vòng lặp mỗi giây trên production. Kiểm tra exact PID trước, và redact JVM flags/env có secret.

### 11.3. Native Memory Tracking (NMT)

Để quan sát một phần native memory HotSpot, bật từ lúc JVM start:

```text
-XX:NativeMemoryTracking=summary
```

Sau đó:

```bash
jcmd <JAVA_PID> VM.native_memory summary
jcmd <JAVA_PID> VM.native_memory baseline
# Sau một giai đoạn workload được kiểm soát:
jcmd <JAVA_PID> VM.native_memory summary.diff
```

NMT có overhead và không thu mọi native allocation của third-party/JNI hoặc toàn bộ kernel page cache. Không lấy NMT total rồi kết luận đó chính là cgroup memory.current; cần kiểm tra scope/coverage.

### 11.4. Khi cần heap dump

```bash
# Chỉ chạy khi được phép, có đủ disk, bảo vệ output:
jcmd <JAVA_PID> GC.heap_dump /secure/dumps/tomcat.hprof
```

Dump có thể tạo safepoint/GC và disk I/O lớn, tác động latency. Xử lý như **tài liệu chứa dữ liệu nhạy cảm**, không đính kèm ticket công khai hay gửi qua công cụ phân tích chưa được tổ chức phê duyệt.

### 11.5. Thread stacks và memory leak sau redeploy

Tomcat WAR redeploy nhiều lần có thể để lại threads, ClassLoader references, scheduler, JDBC pool, logging callbacks. Nếu RSS/Metaspace tăng theo số lần redeploy chứ không theo traffic, cần kiểm tra `WebappClassLoader` cũ và root giữ lại. Chỉ tăng memory limit sẽ trì hoãn vấn đề.

## 12. File descriptor là gì và Tomcat dùng FD ở đâu?

### 12.1. FD là handle tài nguyên của Linux process

File descriptor là số nguyên tham chiếu tới open-file description/socket/pipe/etc. của process. Thông thường:

```text
0 = stdin
1 = stdout
2 = stderr
3... = sockets, files, pipes, epoll, eventfd, jar, ...
```

Một Tomcat JVM có thể mở FDs cho:

- TCP listening sockets của Connector.
- Accepted TCP client connections.
- Outbound DB/Redis/Kafka/HTTP connections.
- Access log và JULI/app log files.
- Open JAR/resource files, temporary files/uploads.
- Pipes, epoll/eventfd và monitoring handles.
- SSL/TLS connections (socket FD; TLS buffers không phải FD riêng cho mỗi TLS object).
- Unix domain sockets.

Không phải mọi memory buffer/session/Java object đều là một FD. Đồng thời FD count có thể tăng dù heap nhỏ.

### 12.2. Open FD limit: soft và hard

`RLIMIT_NOFILE` thường có:

- **Soft limit:** ngưỡng process đang chịu khi mở FD mới.
- **Hard limit:** trần soft limit có thể nâng tới trong quyền cho phép; tăng hard thường yêu cầu quyền phù hợp.

Nếu soft limit là 1024 và Tomcat đang có ~1000 FDs, việc accept connection hoặc mở log có thể fail. Tăng Tomcat `maxConnections` lên 50000 không vượt được OS RLIMIT.

### 12.3. Một FD ≠ một HTTP request

Trong HTTP/1.1 keep-alive, một accepted socket FD có thể phục vụ nhiều HTTP requests tuần tự. Trong HTTP/2, một TCP connection có nhiều streams đồng thời. WebSocket giữ một TCP FD lâu dù đang idle.

Một user/browser có thể mở nhiều sockets và một proxy có thể pool upstream sockets cho nhiều users. Vì vậy **request count**, **active connection count** và **FD count** là ba đại lượng khác nhau.

### 12.4. Các nhóm FD trong một Tomcat instance

```mermaid
flowchart TD
    F[Tomcat process open file descriptors] --> A[Inbound Connector sockets]
    F --> B[Outbound DB/HTTP/broker sockets]
    F --> C[JARs, files and upload temp]
    F --> D[Logs and rotation handles]
    F --> E[epoll, pipes, eventfd, monitoring]
    A --> K[HTTP/1.1 keepalive, HTTP/2, WebSocket]
```

Nếu mở tối đa 10000 accepted sockets, process cần **hơn 10000 FDs** để còn chỗ cho outbound traffic, logs, internal handles và spikes.

### 12.5. `TIME_WAIT` không tự bằng FD leak trong JVM

Khi TCP connection đóng, kernel có thể giữ một socket state ở `TIME_WAIT`; process FD có thể đã được giải phóng. Rất nhiều `TIME_WAIT` là dấu hiệu connection churn/ephemeral port pressure, nhưng không nên cộng trực tiếp TIME_WAIT count với JVM open FD count.


## 13. Giới hạn FD và các giới hạn hệ điều hành liên quan

### 13.1. `RLIMIT_NOFILE`: per-process

Kiểm tra effective limit của **Tomcat process**:

```bash
cat /proc/<JAVA_PID>/limits
```

Trong output tìm:

```text
Max open files    65535    65535    files
```

Ví dụ minh họa. Đừng chỉ chạy `ulimit -n` trong terminal operator rồi kết luận Tomcat service có limit giống shell đó; systemd/Docker/container runtime có thể khởi chạy process với limits khác.

### 13.2. `fs.file-max` khác `RLIMIT_NOFILE`

- `fs.file-max`: giới hạn hệ thống về file handles được cấp theo Linux semantics.
- `fs.nr_open`: hard ceiling cho per-process `RLIMIT_NOFILE`.
- `RLIMIT_NOFILE`: giới hạn của từng process.
- `/proc/sys/fs/file-nr`: system-wide file handle accounting.
- `pids.max`: giới hạn **tasks/threads**, không phải open FDs.
- `RLIMIT_NPROC`: giới hạn số processes/threads theo user semantics, không phải FDs.

Không dùng `sysctl -w fs.file-max=...` để sửa một service đang bị giới hạn bởi `LimitNOFILE=1024`.

### 13.3. `EMFILE` và `ENFILE`

Các lỗi Unix thường gặp:

- **EMFILE:** process đạt per-process maximum number of open files.
- **ENFILE:** system-wide table of open files đạt giới hạn hoặc kernel không cấp handles.
- **EADDRNOTAVAIL/EADDRINUSE:** vấn đề address/ephemeral port hoặc bind; không đồng nghĩa hết FD.
- **EAGAIN/resource temporarily unavailable:** có thể do process/thread/pids limits hoặc kernel resource, cần đọc errno và stack/context.

Trong Java thường thấy `java.net.SocketException: Too many open files` hoặc `java.io.FileNotFoundException: ... (Too many open files)`. Cần xem stack/errno để phân biệt FD depletion với network proxy issues.

### 13.4. Khi hết FD, dịch vụ có thể hỏng nhiều chức năng

Hết FD không chỉ gây HTTP 502/connection refused: JVM có thể không mở được database connection, file log, upload temp file, keystore hoặc JAR resource. Readiness/metrics endpoint cũng có thể không respond.

Do đó xử lý bằng cách **giảm new connection pressure, khôi phục headroom, tìm FD owner**, không chỉ tăng soft limit rồi bỏ qua nguồn tăng.

## 14. Tomcat Connector limits và FD budget

### 14.1. Ba nút cấu hình quan trọng

Theo Tomcat 11.0.29 HTTP Connector reference:

| Tomcat setting | Default trong tài liệu | Semantics |
|---|---:|---|
| `maxConnections` | 8192 | Số connections HTTP endpoint chấp nhận và xử lý đồng thời |
| `maxThreads` | 200 | Request-processing threads khi dùng internal pool |
| `acceptCount` | 100 | Desired OS listen backlog khi connection limit đạt |
| `minSpareThreads` | 10 | Minimum pool threads trong internal pool |
| `keepAliveTimeout` | Theo `connectionTimeout` | Thời gian đợi HTTP request tiếp theo trên idle connection |

Một Connector có shared Executor thì `maxThreads` của Connector bị bỏ qua. Internal NIO connector có thể giữ nhiều idle sockets mà không có một worker thread bị chặn trên mỗi socket.

### 14.2. Bảng ví dụ budget FD

Giả sử instance có:

| Thành phần | FD ước lượng |
|---|---:|
| Accepted HTTP connections peak | 6.000 |
| Outbound JDBC/HTTP/broker connections | 250 |
| Logs/JARs/files/temp resources | 150 |
| Listen sockets, epoll, pipes, monitoring | 100 |
| Burst/rollback headroom | 1.500 |
| **Budget vận hành giả định** | **8.000** |

Nếu per-process soft limit `1024`, cấu hình này không vận hành được dù `maxConnections=8192`. Giới hạn FD phải lớn hơn budget thực, có khoảng dự phòng và vẫn được node/kernel hỗ trợ.

**Đây là ví dụ số học, không phải định mức FD cố định của Tomcat.** Mỗi accepted TCP connection thường chiếm một socket FD, nhưng tổng FDs không thể suy từ maxConnections một cách hoàn hảo; cần đo `/proc/PID/fd`.

### 14.3. Backlog không cứu được FD exhaustion

`acceptCount` là giới hạn yêu cầu cho OS listen backlog, không phải nơi lưu vô hạn socket để xử lý sau. Khi maxConnections/FD/OS resources bị chạm, clients có thể timeout/refused; tăng backlog có thể chỉ kéo dài thời gian chờ.

### 14.4. Cẩn thận với `maxConnections=-1`

Với NIO/NIO2, Tomcat có option `maxConnections=-1` bỏ kiểm soát số connections theo thuộc tính này. Nếu FD limit, RAM và LB không có hard cap khác, một connection flood có thể làm service mất ổn định. Không mặc định bỏ giới hạn chỉ để đạt benchmark RPS.

### 14.5. Reuse giúp giảm churn nhưng giữ FDs lâu hơn

Keep-alive có thể giảm TCP/TLS handshakes và ephemeral port churn, nhưng idle connections vẫn giữ FDs. Nếu hàng chục nghìn mobile clients nghỉ nhiều phút, thời gian giữ socket dài có thể nhanh chóng chiếm slots.

Theo dõi đồng thời new connections/s, active/idle sockets, FD usage, p95/5xx, memory và proxy pool settings. Không giảm keepAliveTimeout về 1 giây rồi cho rằng hệ thống sẽ nhanh hơn; nó có thể tạo nhiều connection churn/reset.

## 15. Quan sát FD đúng process và đúng namespace

### 15.1. Kiểm tra FD count

```bash
PID=<JAVA_PID>

# Đếm entries trong fd directory (cần quyền phù hợp):
ls /proc/$PID/fd | wc -l

# Xem soft/hard nofile limits của JVM:
cat /proc/$PID/limits

# Thống kê sockets theo trạng thái ở network namespace hiện tại:
ss -s
```

Thay `<JAVA_PID>` bằng PID thật. Trong Kubernetes, PID nhìn thấy từ host khác PID bên trong container; network namespace cũng có thể khác. Không dùng dòng đếm từ host PID sai rồi so với Tomcat stats trong container khác.

### 15.2. Nhìn loại FD nào đang tăng

Trong môi trường được phê duyệt, `lsof -p <JAVA_PID>` có thể giúp phân loại `TCP`, `REG`, `DIR` và pipe/socket handles. Tuy nhiên:

- Liệt kê hàng chục nghìn FDs có overhead lớn.
- Output có thể chứa paths, IPs, file names nhạy cảm.
- Chỉ dùng sampling và lọc trên staging/canary khi có thể.
- `ls -l /proc/PID/fd` có thể lộ secret file paths; không gửi raw output lên public ticket.

### 15.3. Outbound connections cũng dùng FD

Nếu app mở một HTTP client cho mỗi request thay vì reuse pool, số outbound sockets và TIME_WAIT có thể tăng. Nếu JDBC pool không close khi redeploy, nhiều sockets tới DB có thể còn sống.

Kiểm tra:

```text
Inbound TCP sockets on :8080
Outbound established connections to DB/broker
Outbound HTTP connection pool active/idle
WebSocket/SSE concurrent count
Open logs/upload/temp files
FD total and nofile soft limit
```

Không quy mọi FD growth cho inbound Tomcat `maxConnections`.

### 15.4. FD leak sau nhiều lần redeploy

Một external Tomcat chạy nhiều WAR có thể giữ old WebappClassLoader, background threads, logging handlers hoặc HTTP clients sau undeploy. Nếu FD count tăng mỗi lần redeploy dù traffic không đổi, kiểm tra resource lifecycle và ThreadLocal/JNDI pool ownership; restart JVM chỉ là mitigation.

## 16. Giới hạn tasks/threads: không phải FD nhưng liên quan OOM

### 16.1. `pids.max`

Trên cgroup v2, `pids.max` giới hạn số tasks trong cgroup (processes/threads theo kernel semantics). `pids.current` cho usage. Nếu JVM cố tạo thread mới khi đạt trần, có thể gặp lỗi tạo native thread hoặc failure ở OS.

```bash
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.events
```

Không coi chỉ số live Java threads bằng hoàn toàn số kernel tasks; JVM có native threads và cgroup có thể chứa processes khác.

### 16.2. `TasksMax` của systemd

`TasksMax` có thể map tới cgroup pids controller; nó khác `LimitNOFILE`. Dùng `TasksMax` phù hợp với Tomcat worker, GC/JIT threads, schedulers và startup bursts, có headroom.

Nếu chỉ tăng `maxThreads` từ 200 lên 500 mà `TasksMax=256` hoặc process native memory quá nhỏ, service vẫn có thể thất bại khi tạo thread.

### 16.3. Virtual threads và native threads

Virtual threads Java không có một OS thread cố định cho mỗi virtual task như platform threads; nhưng vẫn có carriers, JVM housekeeping, stack chunks/heap allocations và downstream concurrency pressure. Bật virtual threads không làm FD hay memory không giới hạn, và không sửa queueing ở JDBC pool.

## 17. systemd: giới hạn dịch vụ Tomcat trên VM/Linux

### 17.1. Unit file có những phần nào?

Một Tomcat process có thể được quản lý bởi systemd với CPU/memory/FD/tasks controls. Tùy Linux distribution và unit hiện tại, nên dùng drop-in override thay vì sửa trực tiếp vendor unit.

Ví dụ **fragment minh họa** (không phải toàn bộ service production):

```ini
[Service]
User=tomcat
Group=tomcat
WorkingDirectory=/opt/orders

# CPUQuota=200% nghĩa tối đa ~2 CPU core worth of time.
CPUQuota=200%
CPUWeight=100

# MemoryHigh gây reclaim/throttle trước hard limit.
MemoryHigh=1700M
MemoryMax=2G

# Open FDs trên mỗi process và số tasks cho service.
LimitNOFILE=65535
TasksMax=1024

# Không đặt secrets trong unit.
Environment="JAVA_TOOL_OPTIONS=-Xms512m -Xmx1024m"
ExecStart=/usr/bin/java -jar /opt/orders/orders.jar
Restart=on-failure
RestartSec=5s
```

Trong thực tế, `ExecStart` không thể được thêm trùng trong drop-in mà không reset directive trước; nếu override unit có sẵn, phải đọc `systemctl cat` và dùng đúng syntax `ExecStart=` reset khi cần. Không áp nguyên fragment này lên một service Tomcat external dùng `catalina.sh` hoặc nhiều WAR mà chưa xem owner/lifecycle.

### 17.2. `CPUQuota=200%` không có nghĩa 200% toàn host

systemd tài liệu hóa CPUQuota percentage **so với một CPU**: `200%` tương đương khoảng hai CPU core worth of time. Nếu host có 16 cores, đó không phải 200% của tất cả 16 cores.

`CPUWeight` là relative allocation khi cạnh tranh, không phải hard cap. `AllowedCPUs` và parent slice controls có thể ràng buộc thêm.

### 17.3. `MemoryHigh` khác `MemoryMax`

- `MemoryHigh=1700M`: pressure/reclaim boundary, không nhất thiết kill.
- `MemoryMax=2G`: hard cgroup memory boundary theo resource-control semantics.
- `LimitNOFILE=65535`: per-process RLIMIT_NOFILE.
- `TasksMax=1024`: max tasks trong unit cgroup.

Không tăng `MemoryMax` mà quên kiểm tra node/slice effective ceiling và overall capacity.

### 17.4. Cách kiểm chứng systemd config hiệu lực

```bash
systemctl cat orders-tomcat.service
systemctl show orders-tomcat.service \
    -p MainPID -p LimitNOFILE -p MemoryHigh -p MemoryMax -p TasksMax
systemctl status orders-tomcat.service

# Với đúng MainPID:
cat /proc/<JAVA_PID>/limits
```

Các lệnh read-only, không thay đổi service. Nếu sửa unit đã được phê duyệt, quy trình thông thường có `systemctl daemon-reload` và rollout restart hợp lệ; không làm trên production ngoài change window. Những property có thể phụ thuộc distro/systemd version, nên so với docs bản đang chạy.

### 17.5. Không dùng `ulimit -n` ở terminal để “sửa” systemd unit

Một shell hiện tại thường không sửa limits của JVM đang chạy. Giới hạn được kế thừa tại process start. Nếu muốn thay, phải cấu hình service/runtime đúng owner và restart trong quy trình có drain/rollback; cũng phải xem hard limit, `fs.nr_open` và các parent constraints.


## 18. Docker: CPU, memory, pids và ulimit

### 18.1. Ví dụ lệnh chạy một container Tomcat lab

```bash
# Ví dụ minh họa: chỉ dùng image, port và environment trong lab.
docker run --rm \
  --name orders-tomcat-lab \
  --cpus=2 \
  --memory=2g \
  --pids-limit=1024 \
  --ulimit nofile=65535:65535 \
  -e JAVA_TOOL_OPTIONS="-Xms512m -Xmx1024m" \
  -p 127.0.0.1:8080:8080 \
  registry.example.test/orders-tomcat:lab
```

- `--cpus=2`: giới hạn tương đương ~2 CPUs thông qua Linux CPU controller.
- `--memory=2g`: hard memory limit cho container theo Docker/runtime/kernel.
- `--pids-limit=1024`: giới hạn tasks/processes theo runtime.
- `--ulimit nofile=65535:65535`: đặt soft/hard RLIMIT_NOFILE trong container.
- `JAVA_TOOL_OPTIONS`: JVM flags được launcher JVM nhận nếu phù hợp; không lưu credentials trong đây.
- `-p 127.0.0.1:8080:8080`: chỉ publish cổng ra loopback host trong lab.

Đây không phải Dockerfile/image production. Image có thể chạy process khác thay vì JVM làm PID 1, hoặc có nhiều processes; phải xác minh process thật. Không dùng tag `latest` không pin digest nếu cần kết quả có thể tái lập.

### 18.2. `--memory` không phải `-Xmx`

Với container 2 GiB và `-Xmx1024m`, còn khoảng 1 GiB **trên giấy** cho Metaspace, code cache, thread stacks, direct buffers, kernel charges, page cache và những process khác. Mức headroom thật phải đo. Nếu chọn `-Xmx2g` cùng `--memory=2g`, rất dễ thiếu không gian cho native memory.

### 18.3. Docker ulimit và daemon defaults

Docker document cú pháp:

```text
--ulimit nofile=<soft>:<hard>
```

Nếu không cung cấp, limits có thể thừa kế từ daemon/default ulimits. `ulimit -n` trong interactive shell chạy **bên ngoài** container không nói giá trị của Java bên trong container.

Kiểm tra:

```bash
docker inspect orders-tomcat-lab
docker stats orders-tomcat-lab
docker exec orders-tomcat-lab sh -c 'cat /proc/1/limits'
```

Đây là lệnh đọc/inspect vào container lab đang chạy, nhưng `/proc/1/limits` chỉ tương ứng JVM nếu Java là PID 1. Nếu entrypoint có shell/supervisor, phải xác định Java PID và đọc đúng process. `docker inspect` có nhiều metadata/environment có thể chứa secrets; không copy raw output công khai.

### 18.4. CPU quota và Docker Compose

Docker CLI hỗ trợ `--cpu-period`/`--cpu-quota` hoặc `--cpus`. Với Compose, tên fields và phạm vi hỗ trợ khác giữa Compose application spec, swarm deploy resources và phiên bản CLI. Không mặc định `deploy.resources.limits` luôn hoạt động trên mọi Compose engine; kiểm tra version docs và **container inspect/cgroup limits** sau start.

### 18.5. Docker memory/swap semantics

`--memory-swap` kiểm soát tổng bộ nhớ + swap theo Docker constraints. Tùy flag, host swap và cgroup support, kết quả khác; không nói “memory-swap=2g luôn tắt swap” mà không xác định memory và runtime settings liên quan.

Trên host không có swap, `--memory-swap` không tự sinh swap; quan sát `memory.swap.max`, kernel config và metrics của runtime.

## 19. Kubernetes: resources, QoS và giới hạn FD

### 19.1. Manifest minh họa cho Tomcat

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-tomcat
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      containers:
        - name: tomcat
          image: registry.example.test/orders-tomcat:release-123
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "1"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
          readinessProbe:
            httpGet:
              path: /orders/_health/ready
              port: 8080
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /orders/_health/live
              port: 8080
            periodSeconds: 10
```

Đây là **Deployment fragment cho học tập**, thiếu securityContext, Service/Ingress, requests cho sidecars, topology spread, liveness thresholds, volume/log management, resource policies và shutdown strategy. `/_health/*` là endpoint **ứng dụng phải cung cấp**, không tự sinh bởi Tomcat.

### 19.2. Giải thích từng constraint

- `requests.cpu: "1"`: scheduler dùng để tính placement; liên quan weight khi CPU contention.
- `limits.cpu: "2"`: cgroup quota tương đương 2 CPUs.
- `requests.memory: "1Gi"`: ảnh hưởng scheduling và tùy cgroup v2 có thể liên quan protection hints.
- `limits.memory: "2Gi"`: memory cgroup hard limit, có thể gây OOM kill.
- `replicas: 3`: ba Pods mong muốn; không bảo đảm ba Pods ở ba nodes/failure domains khác nhau.
- `readinessProbe`: quyết định Pod có nên nhận new service traffic; không phải resource capacity benchmark.
- `livenessProbe`: phát hiện process không khỏe theo policy; không nên restart process chỉ vì CPU đang throttled thoáng qua mà probe timeout quá gắt.

### 19.3. CPU QoS và memory QoS không phải tên gọi giống nhau

Kubernetes QoS classes thường là `Guaranteed`, `Burstable`, `BestEffort`, phụ thuộc cách requests/limits CPU và memory được đặt cho **mọi container trong Pod**, theo rule cụ thể.

Ví dụ ở manifest trên, requests khác limits → Pod thường `Burstable`. Nếu muốn `Guaranteed` phải đáp ứng điều kiện requests và limits tương ứng cho từng container; có sidecar khác thiếu resources có thể làm QoS khác dự tính.

**Kubernetes QoS class không phải thước đo HTTP QoS**; và cũng không bảo đảm không OOM khi application memory usage vượt trần.

### 19.4. Không có `resources.limits.nofile` tiêu chuẩn

Kubernetes Pod resource list chuẩn không có field `nofile` như CPU/memory. Soft/hard FD limits của container process thường chịu runtime/CRI/node configuration và process launch settings.

Không tạo manifest:

```yaml
# SAI: không phải resource key được Kubernetes chuẩn hỗ trợ.
resources:
  limits:
    nofile: "65535"
```

Thay vào đó:

1. Xác định Java process limit qua `/proc/<JAVA_PID>/limits` trong Pod.
2. Đọc container runtime và node ulimit policies do platform team quản lý.
3. Đặt FD policy tại đúng layer có quyền theo tài liệu cluster, tránh yêu cầu privileged container không cần thiết.
4. Nếu chỉnh image entrypoint/ulimit, xác minh hard limit và security restrictions; process không root không thể nâng hard limit tùy ý.
5. Xác minh sau rollout qua process limits và open FDs.

### 19.5. Sidecars và Pod memory

Một Pod có nhiều containers có thể có mỗi container memory limit riêng và còn Pod-level constraints tùy phiên bản/feature. Đừng dùng tổng Pod memory từ dashboard rồi suy ra Tomcat JVM đã gần limit nếu memory đang nằm ở service-mesh sidecar hoặc log agent.

Thu metrics theo **container name**, Pod và node; đối chiếu cgroup thực tế mà Java thuộc về. Một Pod bị OOMKill ở sidecar cũng có thể ảnh hưởng traffic dù JVM heap vẫn bình thường.

### 19.6. Kiểm tra trạng thái OOMKill

```bash
kubectl get pod -n staging -l app=orders-tomcat
kubectl describe pod -n staging <POD_NAME>
kubectl get pod -n staging <POD_NAME> -o yaml
```

Đọc `status.containerStatuses[*].lastState.terminated`, reason/exitCode và events có thời gian. Không đồng nhất `OOMKilled`, `Evicted` do node pressure và `CrashLoopBackOff`; nguyên nhân/cách khôi phục khác nhau.

### 19.7. CPU throttling và Pod startup/readiness

Nếu CPU limit quá thấp, Tomcat khởi động chậm do classloading/JIT/GC; startupProbe/readinessProbe có thể fail và workload restart liên tục. Giải pháp có thể là tăng startup time budget, chọn CPU request/limit phù hợp hoặc giảm init CPU burst, **không chỉ tăng liveness timeout để che Pod không phục vụ được**.

### 19.8. Pod rollout và full memory budget

Khi rolling update, có thể đồng thời chạy Pod cũ và Pod mới. Kiểm tra node scheduling/capacity với `maxSurge`/`maxUnavailable`, image memory, startup warm-up. Một cluster đủ memory cho N Pods bình thường chưa chắc đủ chạy N+1 Pod cùng lúc trong rollout.

## 20. Bảng đối chiếu: systemd vs Docker vs Kubernetes

| Yêu cầu | systemd | Docker | Kubernetes |
|---|---|---|---|
| CPU quota | `CPUQuota=200%` | `--cpus=2` | `resources.limits.cpu: "2"` |
| CPU relative weight | `CPUWeight=...` | CPU shares/weight | `requests.cpu` và node/cgroup policy |
| Memory hard limit | `MemoryMax=2G` | `--memory=2g` | `resources.limits.memory: "2Gi"` |
| Memory reclaim boundary | `MemoryHigh=...` | Runtime/OS dependent | Kernel/runtime policy, optional MemoryQoS |
| Open FDs per process | `LimitNOFILE=...` | `--ulimit nofile=...` | Runtime/node/entrypoint process limits |
| Tasks/processes limit | `TasksMax=...` | `--pids-limit=...` | Runtime/node/pid policy |
| CPU/memory usage | `systemctl status/show` + cgroup | `docker stats` + cgroup | Metrics + `kubectl top` + cgroup |
| Effective JVM heap | `jcmd VM.flags` | `jcmd` inside/attach đúng PID | JVM/JMX/metrics trên Java process |
| Production rollout | systemd service drain/restart | image/orchestrator deployment | Deployment rollout/Pod readiness |

Đừng chỉ nhìn dòng khai báo: **same intent ≠ identical runtime behavior**. Kernel, cgroup version, parent slice, node policy, SDK/JDK version và container runtime có thể thay kết quả.

## 21. Quan sát CPU, memory và FD như một hệ thống

### 21.1. Các nguồn chỉ số bổ sung cho nhau

```mermaid
flowchart TD
    A[Public HTTP SLI: RPS, p95/p99, 5xx] --> D[Incident correlation]
    B[Tomcat JMX: threads, connections, requestCount] --> D
    C[JVM JMX: heap, GC, Metaspace, live threads] --> D
    E[cgroup: cpu.stat, memory.current/events, pids] --> D
    F[OS: /proc/PID/limits, fd, RSS, sockets] --> D
    G[LB/DB/broker: timeouts, pools, retries] --> D
```

Không dùng chỉ số `CPU usage` đơn lẻ để kết luận năng lực HTTP. Cần biết request đang bị chậm vì CPU quota, JVM GC, DB pool, FD/socket hoặc proxy timeout.

### 21.2. Dashboard tối thiểu

| Nhóm | Metrics | Cách đọc |
|---|---|---|
| HTTP | RPS, 4xx/5xx, p50/p95/p99, inflight requests | User impact |
| CPU | CPU usage cores, quota, throttled periods/time | Compute budget và contention |
| JVM | Heap used/max, Metaspace, GC pause, live threads | Java memory/GC |
| Container | Memory current/working set/limit, OOM events | Cgroup pressure |
| Native | Process RSS, NMT categories, direct buffers | Ngoài heap |
| FD | Open FDs/soft limit, sockets by state | Exhaustion headroom |
| Tomcat | MaxConnections, connectionCount, busy threads | Endpoint/Executor pressure |
| Dependencies | JDBC pool waits, outbound timeouts, broker lag | Downstream bottlenecks |
| Orchestration | Pod restarts, OOMKilled, readiness changes | Recovery/flapping |
| Host | Node CPU/memory pressure, disk/I/O, conntrack | Shared bottlenecks |

Metrics names/exports phụ thuộc tooling; Tomcat/JVM không tự expose tất cả ở Prometheus. Xác minh counter semantics và sampling interval trước khi viết alerts.

### 21.3. Những tỷ lệ headroom hữu ích

**FD pressure:**

\[
\mathrm{FD\ usage\ ratio}
=
\frac{\mathrm{open\ FDs}}{\mathrm{soft\ RLIMIT\_NOFILE}}
\]

**Container memory headroom:**

\[
\mathrm{memory\ usage\ ratio}
=
\frac{\mathrm{memory.current}}{\mathrm{memory.max}}
\]

Tỷ lệ memory không có nghĩa nếu `memory.max=max`; phải tìm effective parent/Pod limit. Tỷ lệ FD thay đổi nếu soft limit bị cập nhật. Cần dùng stable sample points, không hardcode một max cho mọi Pod.

### 21.4. Cách tính CPU throttling ratio

Một chỉ số định hướng phổ biến:

\[
\mathrm{throttled\ period\ ratio}
=
\frac{\Delta \mathrm{nr\_throttled}}{\Delta \mathrm{nr\_periods}}
\]

Nó nói tỷ lệ periods có throttling theo semantics kernel; **không** nói bao nhiêu phần trăm CPU time bị mất hay bao nhiêu request thất bại. Đặt cạnh `throttled_usec`, CPU cores, run queue/PSI, HTTP latency và GC pause để xác định impact.

### 21.5. Cẩn thận với percent CPU khi HPA autoscale

Một dashboard CPU% theo request sẽ khác CPU% theo limit hoặc theo một core. Ghi đơn vị và denominator trên chart; ví dụ `0.8 cores / 1 CPU request = 80%`, nhưng `0.8 cores / 2 CPU limit = 40%`. HPA có thể dựa trên request, còn throttling dựa trên limit.

### 21.6. Alert theo hành động

Các cảnh báo có ý nghĩa:

- FD open gần soft limit **và có xu hướng tăng**.
- `memory.current` sát `memory.max`, `memory.events.high/max` tăng.
- OOMKill event hoặc restart bất thường.
- CPU throttling kèm p99/5xx/GC pause regression.
- Tomcat connectionCount gần maxConnections và nhiều idle sockets.
- Live threads/task count sát pids limit.
- Container memory/FD tăng đều sau mỗi redeploy (nghi leak).
- Node pressure/Pod eviction và zero healthy replicas.

Chọn thresholds bằng baseline và error budget. Không page người vận hành chỉ vì 1 lần `nr_throttled` tăng trong một burst hợp lệ mà HTTP SLI vẫn ổn.

## 22. Kiểm thử tải có kiểm soát: tìm limit thật

### 22.1. Chuẩn bị staging

- Cùng Tomcat/JDK/container runtime/cgroup version với production nếu có thể.
- Cùng WAR, JVM flags, session mode, DB pool và proxy settings.
- Tài khoản/dữ liệu thử, không có real financial side effects.
- Bật metrics ở Tomcat, JVM, OS/cgroup và public test endpoint.
- Có test duration, load ceiling, abort condition và rollback.
- Có headroom của các dependencies được dùng chung.

Không tiêm CPU/memory/FD exhaustion vào production hoặc cluster shared khi chưa phê duyệt rõ.

### 22.2. Ma trận test

| Tình huống | Biến thay đổi | Quan sát chính |
|---|---|---|
| Baseline | Resource config hiện tại | RPS/p95/5xx, CPU/memory/FD |
| CPU quota thấp | 0.5 / 1 / 2 CPU trong lab | Throttling, GC, tail latency |
| Memory limit thấp | 1.0 / 1.5 / 2 GiB | Heap/native headroom, OOM events |
| Heap budget | `-Xmx` khác nhau trong limit ổn định | GC frequency, RSS, OOM |
| FD soft limit thấp | 1024 vs 8192 lab only | Accept failures, open FD ratio |
| Keep-alive mix | Many idle connections | FD and socket memory pressure |
| WebSocket burst | Many long-lived sockets | FDs, direct buffers, messages |
| DB slow | Thêm latency downstream | Threads/JDBC pool, không chỉ CPU |
| Deploy repeatedly | 10 stop/start rounds | FD/native/classloader leaks |
| Failover N-1 | Một Tomcat node ngừng phục vụ | Surviving-node resource headroom |

Các giá trị là input benchmark giả định, không phải khuyến nghị để thử phá production.

### 22.3. Một biến mỗi vòng

Không tăng cùng lúc `-Xmx`, `MemoryMax`, `LimitNOFILE` và `maxConnections` rồi tuyên bố “hết lỗi”. Thay một nhóm biến có chủ đích, giữ load profile, ghi config diff và đối chiếu metrics trước/sau.

### 22.4. Tiêu chí PASS

- Không có OOMKilled, FD exhaustion, thread creation failures.
- Throughput đủ mục tiêu và p95/p99 không vi phạm SLO.
- Có headroom khi traffic burst và khi mất một instance.
- Memory current/FD count/threads ổn định sau test hoặc trả về mức hợp lý.
- Logs/Actuator/metrics vẫn hoạt động khi tải cao.
- Không tạo duplicate business side effects do retries.
- Giới hạn có hiệu lực đúng owner và được ghi nhận trong release.


## 23. Ca sự cố 1: host còn CPU rảnh nhưng API chậm vì throttling

### 23.1. Triệu chứng giả định

```text
Container CPU request: 500m
Container CPU limit:     1 core
Host CPU usage:          30%
Container CPU usage:     1 core
HTTP p99 latency:        250 ms -> 2300 ms
Tomcat busy threads:     180 / 200
cgroup nr_throttled:     tăng nhanh trong cùng cửa sổ đo
GC pause wall time:      tăng
```

Host rảnh không phủ nhận một container đang bị hard CPU quota giới hạn. Nếu nhiều threads cùng dùng CPU, cgroup có thể hết quota sớm trong scheduling period. Khi đó request processing, JIT và GC đều phải chờ cấp CPU time.

### 23.2. Chẩn đoán theo thứ tự

1. Đọc `cpu.max` của **đúng cgroup** và manifest CPU limit.
2. Lấy delta `nr_periods`, `nr_throttled`, `throttled_usec`.
3. So với CPU cores used, request p95/p99, 5xx và GC pause.
4. Kiểm tra request threads có chạy CPU hay chờ DB/lock.
5. Trong staging/canary, thử tăng CPU quota hoặc giảm CPU-intensive work.
6. Đo tail latency, throughput, node contention và chi phí trước/sau.

Không gọi throttling là root cause chỉ vì counter khác 0; cần bằng chứng tương quan và phép thử có kiểm soát.

### 23.3. Nếu CPU không phải nguyên nhân?

Nếu CPU usage chỉ 0,2 core và JDBC acquisition wait 3 giây, tăng CPU limit từ 1 lên 4 có thể không giúp. Khi đó tập trung tối ưu downstream, concurrency, timeouts, backpressure và SQL.

### 23.4. Không tăng maxThreads vô tội vạ

Tăng Tomcat `maxThreads` khi CPU bị quota thấp có thể làm tăng runnable queue/GC pressure, không cấp thêm core-seconds. Nếu app dùng shared Executor hoặc virtual threads, các property thread pool có semantics khác; kiểm tra cấu hình hiệu lực.

## 24. Ca sự cố 2: OOMKilled khi Java heap chưa đầy

### 24.1. Triệu chứng giả định

```text
Pod container memory limit: 2 GiB
JVM max heap:              1.5 GiB
Heap used before kill:     1.1 GiB
Metaspace used:            210 MiB
Platform threads:          300
Direct buffers:            growing
Container status:          OOMKilled, exit code 137
Java OOME in logs:         none
```

Với kernel OOM kill, JVM có thể không ném Java OOME hoặc chạy shutdown hooks. Một `-Xmx` còn trống **không** phủ nhận cgroup memory đã chạm limit.

### 24.2. Hướng điều tra

1. Kiểm tra Pod `lastState.terminated` và node events; exit 137 đơn lẻ không đủ kết luận.
2. Đọc đúng `memory.max`, `memory.current`, `memory.events` và parent cgroup limits.
3. Đối chiếu RSS, heap used/committed, Metaspace, direct buffers, thread count.
4. Nếu NMT được bật từ startup, xem `VM.native_memory summary.diff`.
5. Xem sự cố sau upload burst, WebSocket surge, deploy warm-up hay nhiều lần redeploy.
6. Nếu cần, chỉnh heap budget, direct memory/threads hoặc memory limit bằng canary; đồng thời sửa nguồn leak.
7. Xác minh bằng cùng workload và kiểm tra restart/OOM events.

### 24.3. Tăng memory limit có tác dụng phụ

Nâng từ 2Gi lên 4Gi cho mỗi Pod trong cluster nhiều replicas ảnh hưởng scheduling density và headroom khi rolling update hoặc N-1 failover. Nếu node không đủ RAM, Pods có thể Pending hoặc bị evict vì node pressure.

Giảm `-Xmx` quá mức cũng có thể gây full GC hoặc Java heap OOME; chọn heap qua live-set baseline và GC/latency benchmark, không bằng quy tắc cứng.

## 25. Ca sự cố 3: `Too many open files` dù Tomcat chưa đầy connections

### 25.1. Triệu chứng giả định

```text
Tomcat maxConnections:       8192
Inbound connections:         900
Open FDs of Java process:   1014
RLIMIT_NOFILE soft:         1024
Proxy 502/refused:           intermittent
Application log:             Too many open files
Outbound JDBC connection:    sometimes fails
```

`maxConnections` chỉ là một phần FD demand. Outbound DB, log, JAR, temp files và poller handles cũng dùng FD.

### 25.2. Chẩn đoán và giảm áp lực

1. Xác minh process PID và `/proc/PID/limits`.
2. Đếm FD theo thời gian, phân loại socket/file/pipe trên sample có giới hạn.
3. Kiểm tra inbound vs outbound connections, JDBC/HTTP pools, WebSocket và log handlers.
4. Tìm sự tăng trưởng theo RPS hoặc số lần redeploy.
5. Giảm new connection pressure ở proxy hoặc thu gọn idle pool khi phù hợp.
6. Nếu workload hợp lệ thật sự cần nhiều sockets, nâng `LimitNOFILE`/container ulimit ở đúng owner và kiểm tra headroom node.
7. Khắc phục leak resource, sau đó load test lại.

### 25.3. Ví dụ close file stream đúng cách

Sai:

```java
InputStream in = Files.newInputStream(path);
byte[] data = in.readAllBytes();
// BUG: thiếu in.close(); nếu lặp liên tục có thể hết FD.
```

Đúng:

```java
try (InputStream in = Files.newInputStream(path)) {
    byte[] data = in.readAllBytes();
    // Với file lớn phải stream có giới hạn, không readAllBytes vô hạn.
}
```

Đây là ví dụ lifecycle, không phải file download handler có kiểm tra quyền. Các đường dẫn do client cung cấp vẫn phải được validate và authorization phù hợp.

### 25.4. `TIME_WAIT` không tự là file descriptor leak

FD đã close có thể để lại TCP TIME_WAIT state ở kernel. Nếu rất nhiều TIME_WAIT, điều tra churn và port pressure, không cộng chúng máy móc vào Java open FD count.

## 26. Chuỗi sự cố CPU → memory → FD

### 26.1. Các giới hạn có thể khuếch đại lẫn nhau

```mermaid
flowchart TD
    A[CPU throttling] --> B[Request latency tăng]
    B --> C[Requests/sockets in flight tăng]
    C --> D[FD usage, buffers và queues tăng]
    D --> E[Cgroup memory pressure]
    E --> F[GC/reclaim làm request chậm hơn]
    F --> B
    E --> G[OOM kill hoặc failed allocations]
```

Đây là **một đường diễn tiến có thể xảy ra**, không phải thứ tự bắt buộc. Retry storm từ proxy/client có thể khiến cả hệ thống và DB bị overload.

### 26.2. Vì sao tăng tất cả limits cùng lúc nguy hiểm?

- Tăng CPU cho một Pod có thể khiến Pod khác không còn CPU trên node.
- Tăng `maxThreads` có thể đẩy thêm queue vào JDBC pool.
- Tăng `maxConnections` có thể làm tăng FD và socket memory.
- Tăng FD limit cho phép mở nhiều sockets hơn nhưng không giới hạn bộ nhớ theo socket.
- Tăng `-Xmx` làm native headroom nhỏ đi dưới cùng container memory limit.
- Tăng Pod memory limit có thể khiến scheduling/rolling update thiếu headroom.

Cần dùng metrics để chọn **bottleneck chính**, canary một nhóm biến và đo tác động toàn tuyến.

### 26.3. Backpressure là phần của capacity plan

Tomcat/Servlet applications cần policy để từ chối hoặc trì hoãn new work khi quá tải thay vì nhận vô hạn:

- Bounded connection/rate limits tại ingress và Tomcat.
- Executor/queue settings phù hợp với implementation.
- JDBC/HTTP client pool limits và request timeouts.
- Circuit breaker/bulkhead cho downstream.
- Bounded upload/header/body sizes.
- Retry budgets với exponential backoff/jitter.
- Idempotency keys cho các POST có side effects.
- Draining policy khi node bị memory/CPU pressure hoặc cần deploy.

Không dùng timeout vô hạn để che backlog. Khi overload, fail fast có kiểm soát có thể tốt hơn kéo cả hệ thống vào timeout.


## 27. An toàn khi chẩn đoán và thay đổi resource limits

### 27.1. Đọc `/proc`, cgroup và JMX theo least privilege

- Không chạy Tomcat bằng root chỉ để nâng FD limit.
- Dùng systemd `User/Group`, container non-root UID và securityContext phù hợp.
- Không cấp `CAP_SYS_RESOURCE` cho mọi container nếu chỉ một service cần policy ulimit khác; điều chỉnh ở đúng service/runtime owner.
- Bảo vệ remote JMX, Actuator `env/configprops/heapdump`, thread dumps và diagnostic endpoints.
- Không public `/proc/PID/environ` hay process command lines chứa credentials.
- Không gửi raw `lsof`, JFR hay HPROF ra kênh ngoài: chúng có thể chứa hostname, IP, file paths, token hoặc PII.

### 27.2. Giới hạn có thể ảnh hưởng nhiều workloads

Một systemd service dưới parent slice có thể chia sẻ CPU/memory hard limits với các services khác. Một node Kubernetes có nhiều Pods nên thay đổi requests/limits của một Pod có thể thay placement, QoS và scheduler pressure của các Pod còn lại.

Trước khi thao tác: xác định blast radius, resource owner, change approval, maintenance window, rollback, test load và production SLO. Tránh viết trực tiếp cgroup file của Pod đang được Kubernetes quản lý vì orchestrator có thể reconcile và thay đổi không lưu trong deployment spec.

### 27.3. Các công cụ chẩn đoán cũng tiêu tài nguyên

- `jcmd GC.heap_dump`: có thể làm tạm dừng JVM và ghi file rất lớn.
- `GC.class_histogram`: có thể có safepoint/GC và overhead.
- `JFR`: overhead phụ thuộc events/stack collection.
- `NMT`: phải được bật từ startup với chi phí tracking.
- `lsof` trên process có hàng chục nghìn FDs: có thể tốn CPU/I/O và lộ paths.
- Remote JMX: cần xác thực, TLS, firewall và quyền phù hợp.

Đọc metrics nhẹ trước; chỉ lấy dump khi có giả thuyết và phương án giữ/huỷ dữ liệu an toàn.

## 28. Runbook vận hành khi Tomcat có triệu chứng thiếu tài nguyên

### 28.1. Bước đầu: phân loại vấn đề theo user impact

1. Ghi public 5xx, p95/p99, request throughput và tình trạng LB.
2. Xem một instance hay cả cluster bị ảnh hưởng.
3. Xác định node/Pod/process PID và cgroup chính xác.
4. Đọc effective CPU/memory/pids limits và process nofile soft/hard.
5. Đọc usage: CPU cores/throttling, memory.current/events, JVM heap/GC, process RSS, open FDs.
6. Đối chiếu timeline deploy, traffic surge, upstream failures, GC và service restart.
7. Chọn giả thuyết có bằng chứng trước khi chỉnh config.
8. Cải thiện có kiểm soát và kiểm tra lại business correctness, p99/5xx và resource headroom.

### 28.2. Ma trận quyết định nhanh

| Quan sát | Giả thuyết ưu tiên | Tránh làm ngay |
|---|---|---|
| Host CPU rảnh, Pod CPU throttled, p99 tăng | Cgroup CPU quota | Chỉ tăng `maxThreads` |
| CPU usage thấp, DB pool waiting cao | Slow downstream/JDBC | Tăng CPU limit vô căn cứ |
| OOMKilled, heap chưa đầy | Native/cgroup memory | Chỉ tăng `-Xmx` |
| `Java heap space`, container còn headroom | Heap/live-set/cache growth | Chỉ nâng container memory limit |
| `unable to create native thread` | pids/tasks/native stack | Chỉ tăng FD limit |
| `Too many open files`, FD sát soft max | Process RLIMIT hoặc leak | Chỉ tăng `maxConnections` |
| FD sát max do idle accepted sockets | Keep-alive/connection budget | Kéo keepAliveTimeout vô hạn |
| RSS/Metaspace tăng sau redeploy | Old classloader/resources | Restart mãi không sửa source |
| Memory events high liên tục, chưa OOM | Reclaim pressure | Bỏ qua vì Pod vẫn Ready |
| Tất cả Pods chậm sau đổi limits | Placement/QoS/shared node pressure | Tắt liveness mọi nơi |
| Connector 200 threads busy, DB pool 20 | App blocking/downstream wait | Tăng acceptCount để “tăng RPS” |

### 28.3. Mitigation và root fix

| Biện pháp | Khi nào có ích | Hạn chế |
|---|---|---|
| Tăng CPU quota | Throttling đã chứng minh và node còn capacity | Không tự sửa code nóng CPU |
| Tăng container memory | Footprint hợp lệ cần thêm | Memory leak vẫn tăng |
| Nâng `LimitNOFILE`/ulimit | FD workload hợp lệ cần nhiều hơn | File/socket leaks chưa được giải quyết |
| Giảm admission/rate | Bảo vệ downstream khi spike | Có thể ảnh hưởng throughput theo policy |
| Scale replicas | Bottleneck theo Pod và dependencies đủ khỏe | DB/edge vẫn có thể SPOF |
| Rolling restart | Khôi phục tạm khi resources bị leak | Nguồn leak còn trong code |
| Fix ownership/close resources | Retained threads/sockets/streams | Cần regression test redeploy |
| Điều chỉnh heap/native budgets | OOM do chia budget không phù hợp | Nếu quá nhỏ sẽ tăng GC/lỗi |

### 28.4. Khi nào có thể đóng incident?

Không đóng sự cố chỉ vì JVM vừa restart và readiness xanh. Yêu cầu:

- Public HTTP error/latency trở về baseline trong cửa sổ ổn định.
- OOMKill, JVM OOME và FD errors không còn tăng.
- CPU throttling/GC pause phù hợp với target SLO.
- Memory.current và open FDs còn headroom theo workload.
- Không có duplicate payment/order/message side effects do retries.
- Cấu hình thực được ghi version, đã có rollback.
- Root-cause action item được gán owner và có kế hoạch kiểm thử lại.

## 29. Bài thực hành: tự xây resource budget cho Tomcat

### 29.1. Dữ liệu đầu bài (giả định)

Một ứng dụng Tomcat 11 chạy Kubernetes có 3 replicas, REST + occasional upload + 2.000 WebSocket clients. Yêu cầu chịu được khi mất một instance:

```text
Peak cluster RPS:          600
Per-Pod CPU average:      0.8 cores
Per-Pod CPU burst:        1.6 cores
Heap-after-GC:            600 MiB
Java max heap:           1024 MiB
Metaspace:                180 MiB
Direct buffers peak:      160 MiB
Platform threads:         180
Open FDs peak:           3200
HTTP accepted sockets:   2900
Outbound DB/HTTP FDs:     180
```

### 29.2. Câu hỏi

1. Nếu CPU limit chỉ 1 core, rủi ro trong burst là gì?
2. Nếu memory limit 1Gi và JVM max heap 1024MiB, còn đủ room cho native memory không?
3. Nếu nofile soft limit 1024, process có giữ ổn 3200 FDs peak được không?
4. 2900 accepted sockets có phải 2900 Java worker threads?
5. Khi một Pod mất, hai Pods còn lại có chắc phục vụ đủ 600 RPS?
6. Nếu số FD tăng lên 4500 sau 10 redeploys, nghi những resource owners nào?
7. Nếu restart làm RSS giảm, có nghĩa source leak đã được sửa không?

### 29.3. Hướng suy luận

- CPU quota 1 core có thể throttling ở burst 1,6 cores; cần đo p99 và node capacity.
- Memory limit 1Gi trong khi heap max cũng ~1Gi không dự trù đủ cho Metaspace/threads/direct buffers; phải lập budget toàn cgroup.
- FD limit 1024 thấp hơn số đo peak 3200, cần tăng theo owner phù hợp và vẫn giữ headroom.
- NIO idle sockets không dùng một platform thread riêng cho mỗi connection.
- N-1 load/capacity cần benchmark, không suy tuyến tính từ average CPU.
- FD leak sau redeploy cần kiểm tra HTTP/JDBC clients, logging handles, threads, WebappClassLoader cũ và lifecycle cleanup.
- Restart là mitigation; phải sửa code/config tạo leaks và kiểm chứng qua nhiều lần redeploy.

Không có đáp số duy nhất cho mọi limits vì chưa biết CPU request policy, tail latency, kernel memory charges, native stack sizes, topology và desired safety margin.

## 30. Checklist production: CPU, memory và file descriptor

### A. Kiến trúc và version

- [ ] Xác định Tomcat 11/10, JDK/vendor/version, Connector NIO/NIO2.
- [ ] Biết process được quản lý bằng systemd, Docker, Kubernetes hay nền tảng khác.
- [ ] Biết JVM standalone embedded hay external Tomcat nhiều WAR.
- [ ] Biết cgroup v1/v2 và parent slice/container hierarchy.
- [ ] Biết effective limits chứ không chỉ deployment YAML.
- [ ] Đã có traffic mix, p95/p99 SLO, failover/N+1 benchmark.

### B. CPU

- [ ] Đã phân biệt CPU request/weight với CPU quota/limit.
- [ ] Đã kiểm tra `cpu.max` hoặc equivalent của cgroup v1.
- [ ] Đã quan sát CPU throttled periods/time bằng deltas.
- [ ] Có biểu đồ CPU cores, GC pauses, p99 và Tomcat busy threads.
- [ ] Đã kiểm tra HotSpot container awareness/active processors.
- [ ] Không tăng Tomcat thread pool để che quota bottleneck.
- [ ] HPA và node request/limit policies phù hợp autoscaling.
- [ ] Đã thử burst/N-1 capacity, không chỉ steady state.

### C. Memory

- [ ] `-Xmx` hoặc `MaxRAMPercentage` được chọn từ budget và số đo.
- [ ] Heap, Metaspace, code cache, direct buffers, thread stacks có room.
- [ ] Có process RSS, cgroup memory.current/max/events monitoring.
- [ ] Đã kiểm tra container memory limit và parent memory limits.
- [ ] Phân biệt Java OOME vs kernel OOMKilled/exit 137.
- [ ] Nếu dùng NMT, biết nó có overhead và không bao phủ toàn bộ RSS.
- [ ] Heap dumps được bảo vệ và có volume capacity/retention.
- [ ] Không tăng heap max đến sát memory limit mà bỏ qua native.
- [ ] Theo dõi Metaspace/RSS growth sau nhiều lần redeploy.
- [ ] Có giới hạn uploads/sockets/queues khi memory pressure tăng.

### D. File descriptors và threads

- [ ] Biết `RLIMIT_NOFILE` soft/hard của đúng Java PID.
- [ ] Biết số open FDs theo thời gian và so với limit.
- [ ] Có budget inbound sockets, outbound clients, files/logs và headroom.
- [ ] Phân biệt `maxConnections`, `maxThreads` và `acceptCount`.
- [ ] Idle keep-alive/WebSocket sockets không được coi là miễn phí.
- [ ] Đã kiểm tra JDBC/HTTP connection pool và resource cleanup.
- [ ] Biết `pids.max` hoặc systemd `TasksMax` và thread counts.
- [ ] Không nhầm TIME_WAIT với process open FD count.
- [ ] Không yêu cầu unsupported Kubernetes `resources.limits.nofile`.
- [ ] Không chỉnh sysctl host-wide chỉ để sửa per-process ulimit.

### E. Vận hành, bảo mật và kiểm chứng

- [ ] Baseline staging cùng JDK/Tomcat/container runtime và traffic.
- [ ] Một nhóm resource settings được thử cho mỗi vòng.
- [ ] Có dashboard CPU throttling + memory events + FD ratio.
- [ ] Alerts gắn với impact và resource headroom, không chỉ threshold tùy tiện.
- [ ] Thao tác diagnostic theo least privilege và policy dữ liệu.
- [ ] Tomcat không chạy root, JMX/Actuator không public.
- [ ] Load test đã thử burst, WebSocket, uploads, redeploy, N-1.
- [ ] Có drain/restart/rollback khi thay đổi limits.
- [ ] Đã kiểm tra không gây retry storm, duplicate business operations.
- [ ] Sau rollout đo lại effective limits và public SLOs.

## 31. Những điểm cần nhớ

1. CPU, memory và file descriptor là **ba loại giới hạn khác nhau**, được áp ở tầng JVM, process, cgroup, container runtime hoặc host.
2. **CPU throttling** có thể xảy ra khi host vẫn rảnh vì container đã hết quota; xem `cpu.max` và deltas của `cpu.stat`.
3. CPU request/weight không tương đương hard limit. Một Pod request 1 CPU không tự bị cap tại 1 CPU nếu không có quota tương ứng.
4. JDK container awareness giúp JVM chọn ergonomics theo resource view, nhưng không tăng giới hạn thực của cgroup.
5. `-Xmx` là **heap maximum**, không phải giới hạn RAM của toàn JVM/container.
6. Container memory còn gồm Metaspace, code cache, thread stacks, direct buffers, native allocations, kernel charges và cache.
7. `memory.high` tạo reclaim/throttle; `memory.max` là hard boundary có thể dẫn tới OOM kill.
8. Java `OutOfMemoryError` và Kubernetes `OOMKilled` khác nhau; exit 137 không tự chứng minh OOM.
9. Heap dump thường không có trong kernel SIGKILL path; khi thu dump phải cân nhắc pause, disk và secrets.
10. `RLIMIT_NOFILE` là per-process; `ulimit -n` của shell operator có thể khác service.
11. Tomcat `maxConnections` **không tự tăng** RLIMIT_NOFILE và không bao gồm toàn bộ FDs do JVM mở.
12. NIO idle sockets không cần một Java worker thread riêng, nhưng vẫn dùng FD và memory.
13. `pids.max`/`TasksMax` là giới hạn số tasks, không phải FD count; thread creation có thể fail trước khi heap đầy.
14. systemd dùng `CPUQuota`, `MemoryMax`, `LimitNOFILE`; Docker dùng `--cpus`, `--memory`, `--ulimit`; Kubernetes `requests/limits` không có nofile field chuẩn.
15. Khi thay resource limits phải đối chiếu **giá trị hiệu lực**, không chỉ config file.
16. Tăng mọi limit cùng lúc dễ tạo failure cascade mới; cần bằng chứng bottleneck và canary đo lại.
17. Tỷ lệ FD usage, memory pressure và CPU throttling phải đọc cùng HTTP p95/p99/5xx và DB pool.
18. High availability yêu cầu N+1 resource capacity, không chỉ đủ để chạy trong thời gian bình thường.
19. Khi phục hồi tạm bằng restart, phải điều tra classloader/file/socket leaks để ngăn tái diễn.
20. Capacity tốt là **resource budget đo được**, có headroom, alert theo hành động và rollback rõ ràng.

## 32. Tài liệu tham chiếu chính thức

Bài học tham chiếu tài liệu chính thức về **Apache Tomcat 11.0.29 (09/11/2026)**, HotSpot JDK 21, Linux cgroup v2, systemd, Docker và Kubernetes; đối chiếu ngày **28/11/2026**. Các tham số trong bài là ví dụ để học cách thiết kế và kiểm tra giới hạn, không phải cấu hình áp dụng mặc định cho production.

### Apache Tomcat và HotSpot JDK

- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Executor Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Oracle JDK 21 — The java Command (container flags)](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Oracle JDK 21 — jcmd Diagnostic Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html)

### Linux, systemd và Docker

- [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)
- [Linux man-pages — getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html)
- [Linux man-pages — proc_pid_limits(5)](https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html)
- [Linux man-pages — file-max and file-nr](https://www.kernel.org/doc/html/latest/admin-guide/sysctl/fs.html)
- [systemd — Resource Control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html)
- [systemd — Execution Environment and LimitNOFILE](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
- [Docker — Resource Constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker — docker container run / --ulimit](https://docs.docker.com/reference/cli/docker/container/run/)

### Kubernetes

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/)
- [Kubernetes — Assign Memory Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/)
- [Kubernetes — Assign CPU Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/)
- [Kubernetes — Pod Lifecycle and Container Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)



