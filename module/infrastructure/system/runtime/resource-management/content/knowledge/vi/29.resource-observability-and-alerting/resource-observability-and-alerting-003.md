# Đo CPU, heap, non-heap, RSS và allocation rate

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, đặt timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Để hiểu service đang dùng tài nguyên ở đâu, cần quan sát nhiều lớp cùng lúc: CPU của process và container, heap của JVM, các vùng non-heap, bộ nhớ resident của process (RSS), bộ nhớ cgroup và tốc độ cấp phát object.

Không có một metric đơn lẻ đại diện cho toàn bộ memory hoặc CPU pressure. Heap còn trống không có nghĩa container còn memory; RSS tăng không nhất thiết là heap leak; CPU host thấp không có nghĩa container không bị throttling. Bài này giải thích ý nghĩa từng metric, cách thu thập, cách ghép chúng thành dashboard và cách dùng xu hướng để phát hiện saturation hoặc leak.

## 1. Vì sao phải đo nhiều lớp?

JVM chạy bên trong process của hệ điều hành và thường nằm trong container. Mỗi lớp có phạm vi đo khác nhau:

```text
Host / node
  |-- CPU, memory, kernel, file handles
  |
  +-- Container / cgroup
  |     |-- CPU quota and throttling
  |     |-- memory.current / memory.max
  |     |-- pids and other cgroup limits
  |
  +-- JVM process
        |-- CPU time and RSS
        |-- Heap pools and GC
        |-- Non-heap pools
        |-- Direct buffers / native memory
        |-- Allocation rate and threads
```

Ví dụ: `-Xmx2g` giới hạn Java heap tối đa 2 GiB, nhưng process còn cần metaspace, code cache, thread stacks, direct buffers, native libraries và memory mapping. Nếu container memory limit là 2,5 GiB, đặt heap max 2 GiB chưa chắc an toàn.

## 2. Phân biệt các khái niệm memory

| Metric/khái niệm | Ý nghĩa | Phạm vi |
|---|---|---|
| Heap used | Heap đang được JVM báo là đã dùng | JVM heap pools |
| Heap committed | Heap JVM đã commit/có thể sử dụng mà không cần mở rộng thêm | JVM heap |
| Heap max | Mức heap tối đa JVM có thể dùng theo cấu hình/runtime | JVM heap |
| Non-heap used | Các memory pool non-heap như Metaspace và Code Cache | JVM management pools |
| Direct buffer capacity | Capacity của direct buffers được quản lý qua buffer pools | Buffer pools; không phải toàn bộ native memory |
| RSS | Các trang memory của process đang resident trong RAM | OS process |
| cgroup memory.current | Memory đang được charge vào cgroup | Container/cgroup |
| Allocation rate | Số byte object được cấp phát trong một đơn vị thời gian | JVM/application |

Không cộng trực tiếp heap used, non-heap used, direct buffer capacity và RSS thành một tổng: chúng có thể chồng lấn hoặc đo các khái niệm khác nhau. RSS là resident pages của process, trong khi heap/pool metrics là góc nhìn quản lý của JVM.

## 3. Đo CPU: process time khác system CPU

CPU utilization có thể được quan sát ở nhiều phạm vi:

- Host CPU: mức bận của toàn node.
- Container CPU: CPU time mà cgroup sử dụng so với quota hoặc period.
- Process CPU: CPU time cộng dồn mà process JVM đã tiêu thụ.
- Thread CPU: CPU time của từng thread nếu JVM/OS hỗ trợ.

Process CPU time là lượng thời gian CPU thực sự được cấp cho các thread của process; nó không phải elapsed wall-clock time. Nếu process dùng trung bình 2 core trong 10 giây, nó tích lũy xấp xỉ 20 CPU-seconds.

### Tính CPU utilization từ process CPU time

Lấy hai mẫu cách nhau một khoảng wall time:

\[
CPU_{cores} = \frac{\Delta processCpuTime}{\Delta wallTime}
\]

Đây là số core trung bình mà process sử dụng trong khoảng đo. Nếu muốn phần trăm so với `N` logical processors:

\[
CPU_{machine}\% = 100 \times \frac{CPU_{cores}}{N}
\]

Ví dụ process dùng 1,5 CPU-seconds trong một giây thì trung bình tiêu thụ 1,5 core. Trên máy có 8 logical processors, tỷ lệ chuẩn hóa theo toàn máy là khoảng 18,75%.

### Java sample: process CPU

```java
import com.sun.management.OperatingSystemMXBean;
import java.lang.management.ManagementFactory;

OperatingSystemMXBean os = ManagementFactory.getPlatformMXBean(
    OperatingSystemMXBean.class);

if (os != null) {
    // Hai biến previous* là state của sampler, khởi tạo bằng -1.
    long cpuNow = os.getProcessCpuTime();
    long wallNow = System.nanoTime();

    if (previousCpu >= 0 && cpuNow >= previousCpu
            && wallNow > previousWall) {
        double cpuCores = (cpuNow - previousCpu)
            / (double) (wallNow - previousWall);
        int processors = os.getAvailableProcessors();
        double machinePercent = 100.0 * cpuCores / processors;
        System.out.printf("process_cpu_cores=%.3f machine_percent=%.1f%%%n",
            cpuCores, machinePercent);
    }
    previousCpu = cpuNow;
    previousWall = wallNow;
}
```

`com.sun.management.OperatingSystemMXBean` là extension của HotSpot/OpenJDK, không phải mọi method đều portable trên mọi JVM. `getProcessCpuTime()` có thể trả giá trị âm nếu không hỗ trợ. `getAvailableProcessors()` có thể phản ánh container quota tùy JDK/runtime version và cấu hình; xác minh trong môi trường triển khai trước khi dùng làm mẫu số.

Đây là phần thân của sampler có hai state `previousCpu` và `previousWall`, được gọi định kỳ từ scheduler/metrics library. Khởi tạo cả hai bằng `-1`; lần đầu chỉ lưu mẫu, các lần sau tính delta. Không sleep ngay trong request thread. Dùng `System.nanoTime()` để tính elapsed interval.

## 4. CPU của container và throttling

Trong container, CPU quota có thể giới hạn lượng CPU process được phép sử dụng dù host còn nhiều core. Cần xem cgroup metrics thay vì chỉ nhìn host CPU.

Trên cgroup v2, các file thường gặp:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
```

`cpu.max` có dạng `quota period`; giá trị `max` ở trường quota biểu thị không đặt quota ở cấp đó. Số core quota xấp xỉ `quota / period` nếu quota hữu hạn.

`cpu.stat` thường có `usage_usec`, `user_usec`, `system_usec`, `nr_periods`, `nr_throttled` và `throttled_usec`. Các counter tích lũy nên cần lấy delta giữa hai lần scrape.

CPU time theo cgroup:

\[
CPU_{cores} = \frac{\Delta usage_{usec}}{\Delta wall_{usec}}
\]

Tỷ lệ so với quota:

\[
CPU_{quota}\% = 100 \times \frac{CPU_{cores}}{quota/period}
\]

Trên cgroup v1, các file tương ứng thường là `cpuacct.usage`, `cpu.cfs_quota_us`, `cpu.cfs_period_us` và `cpu.stat`; path tùy hierarchy/mount.

### Nhận biết throttling

`nr_throttled` tăng nghĩa là có CPU scheduling periods bị throttled vì quota. `throttled_usec` tăng cho biết thời gian bị throttling theo cách kernel báo cáo. Theo dõi delta và tỷ lệ throttled periods cùng với CPU usage, run queue, request latency và throughput.

CPU utilization ở mức 60% quota vẫn có thể đi cùng throttling nếu tải burst theo từng period. Đừng chỉ alert khi utilization trung bình đạt 100%.

## 5. Load average và runnable threads

Load average trên Linux là chỉ số tải hệ thống, gồm task runnable và một số task ở trạng thái uninterruptible sleep; nó không đồng nghĩa CPU utilization. Một service có load average cao có thể đang chịu CPU contention hoặc I/O wait.

Kết hợp:

- CPU cores/process CPU time.
- Container CPU throttling.
- Runnable thread count và run queue.
- Thread dump để tìm CPU-bound hoặc blocked threads.
- Latency/throughput của endpoint.

Load average của host không thể thay thế metric CPU của container. Trong node nhiều workload, host average có thể cao dù JVM container vẫn còn quota hoặc ngược lại.

## 6. Heap: used, committed và max

Java heap là vùng JVM dùng để cấp phát object. Ba giá trị thường được quan sát:

- `used`: lượng heap hiện đang được dùng theo JVM pool accounting.
- `committed`: lượng heap đã được JVM commit để sử dụng.
- `max`: mức tối đa JVM cho phép; có thể không xác định (`-1`) tùy pool/runtime.

Thông thường `used <= committed <= max` khi max được xác định, nhưng giá trị có thể thay đổi theo GC, heap ergonomics và pool. `committed` không đồng nghĩa RSS: một phần memory đã commit có thể chưa resident hoặc được OS reclaim theo cơ chế runtime.

### Java MemoryMXBean

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
MemoryUsage heap = memory.getHeapMemoryUsage();
MemoryUsage nonHeap = memory.getNonHeapMemoryUsage();

System.out.printf("heap_used=%d heap_committed=%d heap_max=%d%n",
    heap.getUsed(), heap.getCommitted(), heap.getMax());
System.out.printf("nonheap_used=%d nonheap_committed=%d nonheap_max=%d%n",
    nonHeap.getUsed(), nonHeap.getCommitted(), nonHeap.getMax());
```

Giá trị trả về tính bằng byte. `getMax()` có thể là `-1` nếu không xác định; không chia hoặc tính utilization bằng max khi max âm hoặc bằng 0.

## 7. Theo dõi từng heap memory pool

`MemoryPoolMXBean` cung cấp số liệu theo pool. Tên pool tùy GC và JVM:

| Collector/runtime | Pool name thường gặp |
|---|---|
| G1 | G1 Eden Space, G1 Survivor Space, G1 Old Gen |
| Parallel GC | PS Eden Space, PS Survivor Space, PS Old Gen |
| Serial GC | Eden Space, Survivor Space, Tenured Gen |
| ZGC/Shenandoah | Pool layout và tên phụ thuộc JDK/version |

Không hardcode dashboard chỉ cho một collector nếu service có thể thay GC hoặc JDK. Export pool name như label có cardinality hữu hạn, nhưng dashboard nên group theo heap area/generation khi có thể.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();
    if (usage == null) continue;
    System.out.printf("pool=%s used=%d committed=%d max=%d%n",
        pool.getName(), usage.getUsed(),
        usage.getCommitted(), usage.getMax());
}
```

Pool `getUsage()` có thể là `null` khi usage không được hỗ trợ. `getPeakUsage()` hữu ích để xem peak kể từ lần reset peak usage; reset không nên được thực hiện tùy tiện bởi monitoring code.

## 8. Heap occupancy trước và sau GC

Heap used ngay trước GC thường tăng do allocation; sau GC giảm khi object không còn reachable. Vì vậy một snapshot đơn lẻ không cho biết leak.

Quan sát:

- Occupancy trước GC: áp lực allocation trước khi collector thu gom.
- Occupancy sau GC: lượng object còn sống sau chu kỳ thu gom tương ứng.
- Old-generation occupancy sau GC: xu hướng retained live set.
- GC frequency, pause time và concurrent cycle duration.
- Allocation rate và promotion rate.

Nếu post-GC live set tăng liên tục qua nhiều chu kỳ và workload tương đương, có thể có retention/leak hoặc cache tăng không giới hạn. Nếu used tăng nhanh rồi giảm mạnh sau GC, có thể là allocation churn chứ chưa chắc leak.

Không so sánh các pool trước/sau GC mà không xét collector semantics: concurrent collector có thể không có một thời điểm “sau GC” đơn giản như stop-the-world collector.

## 9. Heap utilization và headroom

Khi max heap xác định:

\[
HeapUtilization = \frac{heapUsed}{heapMax}
\]

\[
HeapHeadroom = heapMax - heapUsed
\]

Heap headroom không phải toàn bộ memory còn lại trong container. JVM cần memory ngoài heap; container cũng có thể chứa sidecar và file cache. Không đặt heap max bằng toàn bộ container memory limit.

Alert heap utilization nên kết hợp GC pause, post-GC occupancy, allocation rate và cgroup memory headroom. Một spike ngắn trước young GC thường ít nguy hiểm hơn old-gen live set tăng liên tục.

## 10. Non-heap là gì?

Non-heap trong `MemoryMXBean` là nhóm memory pools ngoài Java heap. Các vùng thường gặp:

- **Metaspace:** metadata của class được load, native memory.
- **Compressed Class Space:** vùng class metadata khi compressed class pointers được dùng, tùy cấu hình.
- **Code Cache:** mã máy đã JIT compile.
- Các pool non-heap khác tùy JVM.

Non-heap không phải một khối memory duy nhất. Metaspace tăng có thể liên quan classloader/class metadata; Code Cache pressure có thể ảnh hưởng JIT compilation. Cần quan sát pool-level metrics.

### Metaspace và classloader leak

Metaspace thường tăng khi load class mới. Trong ứng dụng có dynamic class loading, plugin, hot reload hoặc redeploy, classloader cũ có thể còn reachable nên class metadata không được thu hồi.

Dấu hiệu:

- Metaspace used tăng qua các lần redeploy hoặc plugin reload.
- Số loaded classes tăng nhưng không giảm sau unload opportunities.
- Classloader instances còn được giữ bởi static reference, thread context classloader, ThreadLocal hoặc cache.
- `OutOfMemoryError: Metaspace` hoặc compressed class space exhaustion.

Heap dump có thể giúp tìm object giữ classloader; `jcmd <pid> VM.classloader_stats` có thể hỗ trợ điều tra trên HotSpot. Dùng command phù hợp JDK version.

## 11. Code Cache

Code Cache giữ native code do JIT compiler tạo ra. Theo dõi:

- Used/committed/max của pool Code Cache.
- JIT compilation activity.
- Code cache full hoặc compiler disabled/sweeping events nếu runtime log cung cấp.

Code Cache đầy có thể làm JIT compilation bị hạn chế hoặc tạm dừng tùy JVM behavior. Không tăng Code Cache chỉ dựa trên một snapshot; đối chiếu workload, compilation log và JDK flags.

## 12. Direct buffers và native memory

Direct `ByteBuffer` cấp phát memory ngoài Java heap để phục vụ I/O hoặc thư viện native. Netty và các framework có allocator/pool riêng, nên direct memory usage không nhất thiết được phản ánh đầy đủ trong `MemoryMXBean.getNonHeapMemoryUsage()`.

`BufferPoolMXBean` có thể cung cấp:

- `getCount()`: số buffer trong pool.
- `getTotalCapacity()`: tổng capacity của buffer.
- `getMemoryUsed()`: memory được ước tính dùng bởi pool; có thể là `-1` nếu không xác định.

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf("buffer_pool=%s count=%d capacity=%d memory_used=%d%n",
        pool.getName(), pool.getCount(),
        pool.getTotalCapacity(), pool.getMemoryUsed());
}
```

Buffer pool metrics chỉ mô tả các pool mà JVM expose qua MXBean. Chúng không đại diện cho mọi native allocation, JNI library, allocator arena hoặc memory mapping.

## 13. RSS là gì và đo ở đâu?

RSS (Resident Set Size) là lượng trang memory của process hiện đang resident trong RAM. Nó có thể bao gồm:

- Trang heap JVM đang resident.
- Metaspace, Code Cache và direct/native allocations.
- Thread stacks.
- Shared libraries và file-backed mappings có trang đang resident.
- Các vùng memory mapping khác.

RSS không bằng Java heap used và cũng không phải tổng memory limit của container. Shared pages có thể được tính vào RSS của nhiều process; vì vậy cộng RSS các process có thể double-count shared memory.

Trên Linux:

```bash
grep -E 'VmRSS|VmSize|VmPeak|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
ps -o pid,rss,vsz,nlwp,cmd -p <pid>
```

`VmRSS` là snapshot gần đúng; `smaps_rollup` cung cấp breakdown chi tiết hơn nhưng đọc có thể tốn chi phí. `VSZ`/`VmSize` là virtual address space, không phải resident physical memory.

## 14. RSS khác cgroup memory

Trong container, `memory.current` (cgroup v2) là lượng memory được charge cho cgroup. Nó có thể bao gồm anonymous memory, file cache và một số kernel memory charges tùy kernel/cgroup configuration. Nó không nhất thiết bằng RSS của riêng JVM.

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
```

`memory.max` là giới hạn hoặc `max`; `memory.events` có thể ghi nhận các sự kiện như `high`, `max`, `oom` và `oom_kill`. Path thực tế phụ thuộc cgroup mount và container runtime. Trên cgroup v1, file tương ứng thường có tên `memory.usage_in_bytes`, `memory.limit_in_bytes`, `memory.stat` và `memory.failcnt`.

Đọc đồng thời process RSS và cgroup memory để biết memory tăng ở JVM hay ở thành phần khác trong cgroup. Nếu cgroup chứa nhiều process, memory.current là tổng charge của cgroup chứ không phải riêng JVM.

## 15. Memory composition: lập mô hình thay vì cộng metric mù quáng

Một mô hình khái niệm cho container:

```text
Container memory charge
  |
  +-- JVM process resident pages
  |     +-- Java heap pages
  |     +-- Metaspace / Code Cache
  |     +-- Direct buffers / native allocations
  |     +-- Thread stacks
  |     +-- Shared libraries / mapped files
  |
  +-- Other processes / sidecars
  +-- Charged file cache
  +-- Kernel memory charges (depending on cgroup/kernel)
```

Đây là mô hình phân loại, không phải công thức cộng chính xác. Heap committed có thể không hoàn toàn resident; RSS có shared pages; direct buffer capacity không bao phủ mọi native allocation; cgroup có thể charge file cache và kernel memory. Dùng từng metric để trả lời câu hỏi đúng phạm vi.

## 16. Allocation rate là gì?

Allocation rate là lượng memory mới được cấp phát trong một khoảng thời gian, thường đo byte/giây:

\[
AllocationRate = \frac{allocatedBytes(t_2)-allocatedBytes(t_1)}{t_2-t_1}
\]

Allocation rate cao không đồng nghĩa memory leak. Nó có thể là allocation churn: object tạm được tạo nhiều nhưng sớm trở thành garbage. Tuy vậy, allocation rate cao làm GC chạy thường xuyên hơn, tăng CPU và có thể làm tail latency xấu đi.

Phân biệt:

- **Allocation rate:** bytes được cấp phát mới theo thời gian.
- **Live set:** object còn reachable sau GC tương ứng.
- **Retained heap:** memory còn được giữ bởi object graph/root references.
- **Promotion rate:** object chuyển lên old generation/long-lived region theo collector.

Allocation rate tăng nhưng post-GC live set ổn định thường gợi ý churn. Cả allocation rate và post-GC live set tăng có thể chỉ ra workload growth, cache retention hoặc leak.

## 17. Đo allocation bằng ThreadMXBean extension

HotSpot expose `com.sun.management.ThreadMXBean` để đọc allocated bytes theo thread khi tính năng được hỗ trợ:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean platformBean = ManagementFactory.getThreadMXBean();
if (platformBean instanceof com.sun.management.ThreadMXBean) {
    com.sun.management.ThreadMXBean bean =
        (com.sun.management.ThreadMXBean) platformBean;
    if (bean.isThreadAllocatedMemorySupported()) {
        try {
            if (!bean.isThreadAllocatedMemoryEnabled()) {
                bean.setThreadAllocatedMemoryEnabled(true);
            }
            long threadId = Thread.currentThread().threadId();
            long before = bean.getThreadAllocatedBytes(threadId);
            runMeasuredWork();
            long after = bean.getThreadAllocatedBytes(threadId);
            if (before >= 0 && after >= before) {
                long allocated = after - before;
                System.out.println("allocated_bytes=" + allocated);
            }
        } catch (UnsupportedOperationException | SecurityException unavailable) {
            // Allocation accounting không được hỗ trợ hoặc không được phép bật.
        }
    }
}
```

Ví dụ dùng `Thread.threadId()` của JDK 19 trở lên; với JDK cũ hơn dùng `getId()`. Code kiểm tra extension trước khi cast và xử lý trường hợp không thể bật accounting. API là HotSpot extension, số liệu xấp xỉ và có thể có overhead. Đo một platform thread không đại diện cho allocation của toàn request nếu công việc chuyển sang executor hoặc child threads; không dùng nó làm bộ đếm đầy đủ cho virtual threads. Để đo toàn ứng dụng, dùng profiler/JFR phù hợp.

## 18. Java Flight Recorder để phân tích allocation

JFR thu thập event runtime như allocation samples, GC, thread scheduling, lock contention và I/O. Có thể bắt đầu recording trên JVM đang chạy bằng `jcmd` nếu JDK/runtime cho phép:

```bash
jcmd <pid> JFR.start name=resource-profile settings=profile duration=5m filename=/tmp/resource-profile.jfr
```

Hoặc cấu hình recording khi khởi động theo deployment policy. Mở file bằng Java Mission Control để xem allocation hot spots, class, stack trace, GC và thread behavior.

JFR event allocation thường có sampling/threshold và không nhất thiết ghi mọi object allocation. Chọn settings phù hợp và cân nhắc overhead, disk quota, retention và quyền truy cập file recording. Không ghi payload nhạy cảm hoặc thông tin cá nhân vào event/custom event.

## 19. GC logs giúp hiểu allocation và live set

Với JDK 9+, unified logging có thể bật GC log:

```bash
java -Xlog:gc*,gc+heap=debug:file=/var/log/app/gc.log:time,uptime,level,tags -jar app.jar
```

GC logs giúp quan sát:

- Tần suất và loại GC event.
- Heap occupancy trước/sau collection theo collector.
- Pause duration và concurrent phase.
- Humongous allocation/region behavior với G1 khi log cung cấp.
- Metaspace/heap expansion và một số memory pressure signals.

GC logs không thay thế allocation profiler. Có thể ước lượng allocation từ thay đổi occupancy/GC behavior nhưng cần xét promotion, concurrent collector và object lifetime. Dùng JFR hoặc allocation profiler để xác định class/stack tạo nhiều object.

## 20. Non-heap và native memory bằng NMT

HotSpot Native Memory Tracking (NMT) phân loại một phần native memory do JVM quản lý. Bật khi khởi động:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Kiểm tra:

```bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

NMT có overhead và không theo dõi mọi allocation từ third-party native libraries hoặc kernel. Dùng nó cùng RSS, cgroup memory, BufferPoolMXBean, thread count và allocator-specific metrics. NMT không phải phép đo tổng RSS.

## 21. Metric model: gauge, counter và rate

Chọn loại metric đúng để tránh diễn giải sai:

| Loại | Dùng cho | Ví dụ |
|---|---|---|
| Gauge | Giá trị tại thời điểm scrape | Heap used, RSS, active threads, direct buffer capacity |
| Counter | Giá trị tích lũy chỉ tăng | Process CPU time, allocated bytes nếu exporter cung cấp counter, GC count/time |
| Rate | Tốc độ thay đổi counter | CPU cores, allocation bytes/sec, GC events/sec |
| Histogram | Phân phối thời gian/size | GC pause, request latency, pool acquire wait |

Counter có thể reset khi JVM restart; hệ thống metrics cần xử lý counter reset. Không tính rate từ hai gauge snapshot nếu metric thực chất là counter tích lũy.

## 22. Chuẩn hóa đơn vị và semantics

Để dashboard và alert không gây hiểu nhầm:

- Export memory bằng byte, không trộn byte với MiB trong cùng metric.
- Export duration bằng giây hoặc milliseconds thống nhất và ghi rõ unit.
- CPU cores là số core trung bình; CPU percent phải ghi rõ mẫu số (host, quota hay một core).
- Heap max `-1`/unknown phải được biểu diễn là unknown, không chuyển thành 0.
- Pool names và GC names phụ thuộc JVM/collector; giữ label ổn định và hữu hạn.
- Ghi JDK version, GC name, container CPU/memory limit và replica metadata.

Không so sánh raw RSS giữa replica có memory limit hoặc heap configuration khác nhau mà không chuẩn hóa theo capacity.

## 23. Dashboard tài nguyên JVM/container

Một dashboard hữu ích thường có các hàng:

1. **Capacity:** CPU quota, memory limit, heap max, FD/pids limits.
2. **CPU:** process CPU cores, cgroup usage, throttled periods/time, runnable threads.
3. **Heap:** used/committed/max, per-pool usage, post-GC occupancy, GC pause.
4. **Non-heap:** Metaspace, Compressed Class Space, Code Cache.
5. **Native/off-heap:** direct buffer count/capacity/memory, NMT categories nếu bật.
6. **Process/container memory:** RSS, cgroup memory.current/max, memory events.
7. **Allocation:** bytes/sec, allocation hot classes/stacks từ JFR, promotion/GC rate.
8. **Workload:** request rate, throughput, p95/p99, active workers, queue bytes and age.

Đặt cùng trục thời gian cho CPU, allocation rate, GC, heap post-GC, RSS và cgroup memory để thấy thứ tự nguyên nhân/kết quả.

## 24. Alert heap và GC

Tránh alert chỉ vì heap used vượt một ngưỡng tức thời. Kết hợp:

- Post-GC old/live occupancy tăng liên tục.
- Heap headroom thấp kéo dài.
- GC pause p95/p99 hoặc total GC time tăng.
- Allocation rate tăng bất thường.
- Full GC lặp lại hoặc allocation failure.
- Request latency và error rate xấu đi.

Ví dụ policy: cảnh báo warning khi old-gen post-collection occupancy vượt ngưỡng trong nhiều chu kỳ và critical khi headroom tiếp tục giảm cùng GC overhead/latency. Ngưỡng phải dựa trên collector, heap size, SLO và thời gian phản ứng; không dùng một phần trăm áp cho mọi service.

## 25. Alert native/RSS/container memory

Container OOM có thể xảy ra khi heap chưa đầy. Theo dõi:

- RSS của JVM process.
- cgroup memory.current so với memory.max.
- memory.events `high`, `max`, `oom`, `oom_kill`.
- Direct buffer usage và NMT categories.
- Thread count/stack growth.
- File cache hoặc sidecar usage nếu cgroup có nhiều process.

Warning nên xuất hiện trước memory.max đủ lâu để giảm concurrency, dừng bulk work hoặc capture diagnostics. Critical có thể dựa trên cgroup memory pressure/oom events và headroom rất thấp. Không chờ process bị OOMKilled mới alert.

## 26. Alert CPU và throttling

CPU alert nên kết hợp:

- Process CPU cores và CPU quota utilization.
- Cgroup `nr_throttled`/`throttled_usec` deltas.
- Runnable thread count và executor queue age.
- Request throughput, service time và p95/p99.
- GC CPU và allocation rate.

CPU quota utilization cao trong thời gian ngắn có thể là burst bình thường. Throttling kéo dài cùng latency tăng là tín hiệu mạnh hơn. Nếu CPU thấp nhưng latency cao, kiểm tra blocked threads, connection pool wait, disk/network I/O và downstream.

## 27. Allocation rate cao hay memory leak?

Phân biệt qua các pattern:

| Quan sát | Khả năng | Điều tra tiếp |
|---|---|---|
| Allocation rate cao, post-GC live set ổn định | Allocation churn | JFR allocation hot spots, temporary objects, serialization |
| Allocation rate vừa phải, post-GC live set tăng | Object retention/leak hoặc cache growth | Heap dump, dominator tree, GC roots |
| Heap ổn định, RSS tăng | Native/direct/thread/mapped memory hoặc page residency | NMT, BufferPoolMXBean, thread stacks, smaps |
| RSS JVM ổn định, cgroup memory tăng | Sidecar, file cache hoặc memory charge khác | cgroup memory.stat, process list |
| CPU cao cùng allocation rate/GC | Allocation/GC pressure hoặc CPU-heavy workload | JFR, GC logs, CPU profile |
| CPU thấp, latency cao, pool pending tăng | Resource wait/dependency saturation | Pool metrics, thread dump, downstream traces |

Đừng gọi mọi RSS growth là Java heap leak. Phải xác định vùng memory và object/resource owner trước.

## 28. Heap dump và object retention

Khi post-GC live set tăng, heap dump có thể cho biết object nào đang giữ memory:

- Histogram class để tìm loại object chiếm nhiều instances/bytes.
- Dominator tree để xác định object giữ nhiều retained heap.
- GC roots để tìm static field, ThreadLocal, thread, classloader hoặc cache giữ reference.
- So sánh hai heap dump ở cùng workload state nếu cần tìm growth.

Heap dump có thể rất lớn, gây pause, dùng disk và chứa dữ liệu nhạy cảm. Chỉ capture theo runbook, có đủ disk headroom và quyền truy cập hạn chế. Dùng `jcmd <pid> GC.heap_dump <file>` theo JDK phù hợp; không chạy tùy tiện trong incident mà không cân nhắc impact.

## 29. Allocation profiling theo workload

Đo allocation theo class/stack và endpoint/workload class giúp xác định nguồn churn:

- JSON serialization/deserialization.
- String concatenation/formatting và regex.
- Collection growth/copy.
- Buffer allocation/copy giữa network stages.
- ORM/entity mapping.
- Compression/decompression.
- Logging tạo message/object dù log level bị tắt nếu interpolation không lazy.

Không gắn request ID hoặc raw tenant ID làm metric label. Dùng JFR stack trace hoặc trace exemplars có access control để liên hệ workload mà không tạo cardinality vô hạn.

## 30. Sampling interval và scrape cost

Interval quá ngắn làm tăng scrape/metrics overhead và tạo noise; quá dài có thể bỏ lỡ burst ngắn. Chọn interval theo:

- Tốc độ thay đổi của resource.
- Thời gian từ soft threshold tới hard failure.
- Cardinality của pool/thread/tenant metrics.
- Cost đọc `smaps`, heap histogram, thread dump hoặc NMT.

Metrics nhẹ như heap gauges và process CPU có thể scrape thường xuyên hơn diagnostics nặng. Heap dump, JFR detailed recording và `smaps` nên được trigger theo runbook hoặc sampling policy, không chạy liên tục vô hạn.

## 31. Cardinality và metric hygiene

Tránh đưa các giá trị không giới hạn vào label:

- Request ID, user ID hoặc raw tenant ID.
- Full URL/path có ID động.
- Class name/stack trace từ mọi allocation event làm metric label.
- File path, socket address hoặc exception message tự do.

Pool name, GC name, area (`heap`/`nonheap`) và workload class thường có cardinality kiểm soát. Top-N tenant hoặc class nên được tổng hợp ở profiling/report layer thay vì tạo time series mới cho mọi identity.

## 32. Ví dụ chẩn đoán một memory spike

Một JVM chạy trong container memory limit 3 GiB, heap max 1,5 GiB. Sau deploy, cgroup memory.current tăng lên gần giới hạn nhưng heap used chỉ khoảng 900 MiB.

Quy trình:

1. So sánh heap used/committed/max và post-GC occupancy; nếu ổn định, chưa kết luận heap leak.
2. Xem RSS của JVM và cgroup memory.stat để xác định memory tăng ở anonymous hay file cache.
3. Xem BufferPoolMXBean/Netty allocator metrics; direct buffer capacity có tăng không?
4. Xem NMT summary/diff nếu đã bật để kiểm tra thread, class, code, arena và native categories.
5. Kiểm tra platform thread count và `-Xss`; thread growth có thể tăng native stack reservation.
6. Kiểm tra sidecar/process khác trong cùng cgroup.
7. Đối chiếu CPU, allocation rate, GC và request concurrency để tìm workload gây spike.
8. Giảm admission/concurrency hoặc payload size nếu native/direct memory đang tăng.
9. Sau khi xử lý, xác minh RSS/cgroup headroom ổn định qua load test dài.

Không tăng `-Xmx` khi container memory đã gần max; điều đó có thể làm headroom cho native memory nhỏ hơn.

## 33. Ví dụ chẩn đoán CPU spike

CPU quota là 2 cores. Dashboard cho thấy process CPU trung bình 1,9 cores, cgroup throttling tăng và p99 latency tăng.

1. Xem `cpu.stat` delta để xác định throttled periods/time.
2. Xem JFR CPU profile hoặc thread dump để tìm method/threads tiêu thụ CPU.
3. Đối chiếu allocation rate và GC CPU để xem churn có góp phần không.
4. Kiểm tra batch size, fan-out và compression/decompression concurrency.
5. Giảm CPU-heavy background concurrency hoặc load shed best-effort.
6. Xác minh throughput hữu ích và latency sau thay đổi.

Nếu process CPU thấp nhưng throttling cao, kiểm tra sampling window, quota hierarchy và cgroup path; không suy ra chỉ từ một metric.

## 34. Runbook thu thập dữ liệu

Trong incident, thu thập cùng timestamp:

```bash
# Process identity and limits
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup

# Cgroup v2 CPU and memory
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events

# JVM diagnostics
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print
jcmd <pid> VM.native_memory summary
```

Đường dẫn cgroup có thể khác theo namespace/mount; xác định đúng cgroup của process trước khi đọc. Một số `jcmd` command chỉ hoạt động nếu JVM/version hỗ trợ hoặc NMT đã được bật.

## 35. Những điểm cần ghi nhớ

- CPU process time, host CPU và container CPU quota là các phạm vi đo khác nhau.
- Dùng delta process CPU time hoặc cgroup `usage_usec` để tính cores; ghi rõ phần trăm đang chuẩn hóa theo host hay quota.
- CPU throttling có thể gây latency dù host còn CPU; theo dõi `cpu.stat` cùng queue/latency.
- Heap used, committed và max có semantics khác nhau; max có thể unknown.
- Pool-level metrics và post-GC occupancy hữu ích hơn một snapshot heap used đơn lẻ.
- Non-heap gồm các pool như Metaspace và Code Cache; direct buffer/native memory không được phản ánh đầy đủ trong non-heap MXBean.
- RSS đo resident pages của process; cgroup memory.current đo memory charge của cgroup và có thể gồm file cache/sidecar/kernel charges.
- Allocation rate đo bytes cấp phát mỗi giây, không đồng nghĩa live set hoặc memory leak.
- JFR/profiler tìm allocation hot spots; GC logs giúp hiểu collection; NMT phân loại một phần native memory.
- Ghép CPU, heap, non-heap, RSS, cgroup, allocation rate, GC và workload metrics trên cùng timeline.
- Alert theo xu hướng, headroom, throttling và SLO; tránh ngưỡng đơn lẻ gây false positive.
- Diagnostics nặng như heap dump, `smaps` và detailed profiling cần runbook, disk headroom và access control.

Đo CPU, heap, non-heap, RSS và allocation rate theo đúng phạm vi giúp phân biệt CPU saturation, allocation churn, heap retention, native memory growth và container pressure. Khi kết hợp JMX, JFR, GC logs, NMT và cgroup metrics, đội vận hành có thể xác định resource nào đang tăng, workload nào tạo ra nó và thời điểm cần giảm tải trước khi JVM hoặc container chạm hard limit.
