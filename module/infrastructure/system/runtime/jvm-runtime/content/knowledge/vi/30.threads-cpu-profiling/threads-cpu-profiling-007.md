# Đánh giá mức chạy song song, chuyển ngữ cảnh và CPU throttling

Một Java service có thể tăng số thread nhưng throughput không tăng, latency lại cao hơn và CPU vẫn không được sử dụng hết như mong đợi. Nguyên nhân có thể là workload không đủ song song, nhiều thread tranh lock, scheduler phải chuyển ngữ cảnh liên tục, thread bị migrate giữa các CPU, hoặc container đã dùng hết CPU quota và bị throttling.

Để chẩn đoán đúng, cần tách ba câu hỏi:

1. **Mức chạy song song:** có bao nhiêu thread thực sự có thể chạy đồng thời và workload có đủ việc độc lập để sử dụng CPU đó không?
2. **Chuyển ngữ cảnh:** OS có phải chuyển CPU giữa quá nhiều thread/task hay không, và việc chuyển đó có làm tăng chi phí scheduling/cache không?
3. **CPU throttling:** process có bị giới hạn thời gian CPU bởi cgroup/container dù host còn CPU rảnh hay không?

Bài học này hướng dẫn cách đánh giá ba yếu tố bằng thread dump, ThreadMXBean, JFR, Linux/Windows tools và cgroup metrics. Bạn sẽ thực hiện một thí nghiệm Java CPU-bound với nhiều pool size, đo wall time và thread CPU time, rồi đối chiếu context switches và quota throttling.

Sau bài học, bạn có thể:

- Phân biệt concurrency, parallelism, runnable threads và CPU utilization.
- Ước lượng mức song song khả dụng từ CPU cores, cpuset và CPU quota.
- Giải thích voluntary/involuntary context switches và CPU migration.
- Nhận diện oversubscription, lock contention và scheduling overhead.
- Phân biệt CPU saturation với cgroup CPU throttling.
- Đo CPU time theo thread bằng ThreadMXBean khi được runtime hỗ trợ.
- Dùng JFR, thread dump và OS tools để tìm CPU hot threads.
- Đọc cgroup v2 `cpu.max`, `cpu.stat` và CPU pressure.
- Chọn thread pool/concurrency phù hợp với workload CPU-bound và I/O-bound.

## 1. Concurrency, parallelism và CPU capacity

Concurrency là khả năng nhiều task cùng tiến triển trong một khoảng thời gian. Parallelism là việc nhiều task thực sự chạy đồng thời trên nhiều CPU execution contexts.

Một process có 100 runnable threads nhưng container chỉ được cấp 2 CPU cores thì tại một thời điểm thông thường chỉ tối đa khoảng 2 thread có thể thực thi trên CPU. Các thread còn lại chờ scheduler hoặc chờ tài nguyên.

~~~mermaid
flowchart TD
    A["100 runnable Java threads"] --> B["OS scheduler"]
    B --> C["CPU capacity: 2 cores"]
    C --> D["Tối đa khoảng 2 threads chạy đồng thời"]
    B --> E["Các thread còn lại chờ được schedule"]
~~~

Số thread không bằng số thread đang chạy. Cần phân biệt:

- **Created/live:** thread đã được tạo và chưa kết thúc.
- **Runnable:** thread sẵn sàng chạy hoặc đang chạy theo mô hình Java/OS.
- **Running:** thread hiện đang được CPU thực thi.
- **Blocked/waiting:** thread đang chờ monitor, condition, I/O hoặc sự kiện.

Thread dump Java dùng state `RUNNABLE` theo định nghĩa JVM; state này không chứng minh thread đang tiêu thụ CPU tại đúng thời điểm lấy dump. Muốn xác định CPU-running/hot threads, hãy đối chiếu OS per-thread CPU hoặc profiler samples.

### 1.1. CPU cores không phải lúc nào cũng là CPU capacity được cấp

Một JVM có thể chạy:

- Trên máy vật lý 32 logical processors.
- Trong container có cpuset chỉ cho phép 4 CPUs.
- Với CPU quota tương đương 1,5 CPU.
- Trong môi trường chia sẻ CPU với các container khác.

Capacity thực tế bị chi phối bởi tập CPU được phép chạy và quota CPU. Chỉ xem số core của host sẽ dẫn tới sizing sai.

### 1.2. Runtime.availableProcessors()

`Runtime.getRuntime().availableProcessors()` trả về số processor mà JVM xem là khả dụng cho ứng dụng. Các JDK hiện đại có container awareness; giá trị có thể phản ánh cpuset hoặc CPU quota tùy runtime và cấu hình.

Đây là số nguyên dùng cho JVM ergonomics, không phải phép đo chính xác mọi giới hạn CPU. Có thể override số processor mà JVM dùng cho một số quyết định bằng:

~~~bash
java -XX:ActiveProcessorCount=2 -jar app.jar
~~~

Option này ảnh hưởng cách JVM tính CPU availability; nó không cấp thêm CPU quota cho container và không thay đổi cpuset của OS.

## 2. Workload CPU-bound và I/O-bound

Loại workload quyết định thread count phù hợp.

| Workload | Đặc điểm | Mô hình thường phù hợp |
|---|---|---|
| CPU-bound | Dành phần lớn thời gian tính toán | Pool hữu hạn gần với CPU capacity |
| I/O-bound | Phần lớn thời gian chờ network, file hoặc DB | Có thể dùng nhiều concurrent tasks hơn số CPU |
| Mixed | Có cả tính toán và chờ | Đo riêng CPU phase và wait phase; giới hạn dependency |
| Lock-bound | Nhiều thread chờ cùng critical section | Giảm contention/critical section; tăng thread thường không giúp |

### 2.1. CPU-bound

Ví dụ: compression, cryptographic hashing, image processing, parsing nặng hoặc tính toán số. Khi thread đang chạy, nó tiêu thụ CPU liên tục.

Nếu có 4 CPU cores được cấp, tăng pool từ 4 lên 100 threads không tạo thêm 96 cores. Nó có thể làm tăng runnable queue, context switches, cache disruption và latency.

### 2.2. I/O-bound

Ví dụ: request chờ database, HTTP response hoặc file read. Nhiều task có thể tồn tại đồng thời trong khi chỉ một phần nhỏ đang dùng CPU.

Pool lớn hơn CPU count có thể tăng throughput nếu thread thường xuyên block, nhưng vẫn phải giới hạn connection pool, file descriptors, remote quotas và memory.

Virtual threads hỗ trợ mô hình thread-per-task cho nhiều workload blocking. Tuy nhiên, CPU-bound virtual threads vẫn cạnh tranh cùng carrier threads và CPU quota; chúng không làm tăng parallelism phần cứng.

### 2.3. Lock-bound

Nếu 32 threads cùng tranh một monitor mà chỉ một thread có thể vào critical section, tăng pool size có thể chỉ tăng số thread chờ. Thread dump/JFR cần chỉ ra lock owner và contention duration trước khi thay đổi concurrency.

## 3. Oversubscription và mức song song

Oversubscription xảy ra khi số thread runnable cạnh tranh CPU lớn hơn đáng kể mức CPU capacity hữu dụng.

Điều đó không có nghĩa số thread luôn phải bằng số cores. Thread pool có thể cần lớn hơn CPU count khi task block. Vấn đề là số thread runnable thực sự cùng tranh CPU và loại workload của chúng.

### 3.1. Dấu hiệu oversubscription

- Runnable thread count cao trong khi CPU capacity cố định.
- Context switches/second tăng mạnh khi tăng worker count.
- CPU migration tăng.
- Throughput không tăng tương ứng với thread count.
- p95/p99 latency tăng.
- CPU cache miss hoặc memory bandwidth pressure tăng nếu profiler phần cứng cho thấy.
- Thread dump có nhiều thread RUNNABLE ở các stack tương tự.

Không kết luận oversubscription chỉ từ tổng thread count. Một process có hàng nghìn virtual threads đang chờ I/O vẫn có thể dùng CPU thấp và không oversubscribe carrier.

### 3.2. Ước lượng pool size ban đầu

Với CPU-bound tasks, một baseline thường dùng là pool size gần với số CPU thực sự được cấp. Sau đó đo throughput và latency khi thử các giá trị lân cận.

Với I/O-bound tasks, có thể cần concurrency lớn hơn, nhưng giới hạn bởi:

- Tỷ lệ thời gian CPU so với thời gian chờ.
- Database/HTTP connection capacity.
- File descriptors và socket limits.
- Memory trên mỗi task.
- Timeout và deadline.
- Queue/backpressure.

Không dùng một công thức cố định thay cho measurement. Pool size tối ưu phụ thuộc workload, runtime, container quota và dependency.

## 4. Context switch là gì?

Context switch là việc OS scheduler dừng một execution context đang chạy và chuyển CPU sang execution context khác. Kernel phải lưu/khôi phục trạng thái cần thiết như registers và scheduling state. Việc chuyển còn có thể ảnh hưởng cache locality và TLB.

Context switch là hoạt động bình thường của hệ điều hành. Chỉ số cao không tự động là lỗi; cần xem nó có tăng bất thường cùng latency, throughput hoặc CPU pressure hay không.

### 4.1. Voluntary context switch

Một thread tự nhường CPU hoặc block để chờ sự kiện, ví dụ:

- Chờ I/O.
- Chờ monitor/lock/condition.
- Chờ semaphore hoặc future.
- Sleep hoặc park.

Trên Linux, status của từng task báo:

- `voluntary_ctxt_switches`

Đọc `/proc/<pid>/status` sẽ xem task có PID đó (thường là thread leader); để xem từng worker, đọc `/proc/<pid>/task/<tid>/status`. Không coi counter của thread leader là tổng context switches của toàn process. Có thể dùng `pidstat` hoặc `perf` để đo process/task theo cách công cụ hỗ trợ. Nhiều voluntary switches có thể bình thường với workload I/O-bound. Nếu tăng mạnh cùng pool wait hoặc lock wait, hãy kiểm tra nơi thread đang block.

### 4.2. Involuntary context switch

Thread bị scheduler preempt, ví dụ hết time slice hoặc scheduler chọn runnable task khác. Trên Linux, counter thường gọi là:

- `nonvoluntary_ctxt_switches`

Involuntary switches cao có thể xuất hiện khi nhiều thread runnable cạnh tranh CPU. Tuy nhiên, phải so sánh với CPU quota, runnable queue, process load và workload.

### 4.3. Context switch không chỉ có chi phí kernel

Chi phí có thể gồm:

- Lưu/khôi phục CPU execution state.
- Scheduler bookkeeping.
- Mất cache locality khi thread chuyển CPU.
- TLB/cache effects.
- CPU migration và NUMA locality effects.

Không phải mọi context switch đều có cùng chi phí. Một thread chuyển sang chạy trên cùng core có thể có behavior khác với thread migrate sang core khác. Hãy xem số liệu như một phần bằng chứng, không phải một mục tiêu cần đưa về zero.

## 5. CPU migration và cache locality

CPU migration xảy ra khi một thread được chạy trên CPU core khác so với lần trước. Migration có thể làm giảm locality của dữ liệu trong cache riêng của core và làm tăng chi phí truy cập memory.

### 5.1. Khi nào migration đáng quan tâm?

- Workload có working set lớn và phụ thuộc cache locality.
- Thread liên tục migrate giữa các NUMA nodes.
- CPU affinity/cpuset thay đổi.
- Host đang chịu nhiều workload cạnh tranh.
- Perf counters cho thấy migration/cache misses tăng cùng latency.

### 5.2. Không pin thread tùy tiện

CPU affinity có thể hữu ích trong workload chuyên biệt, nhưng pin thread sai có thể:

- Tạo mất cân bằng giữa cores.
- Làm giảm khả năng scheduler phân phối tải.
- Xung đột với container cpuset.
- Làm latency xấu hơn khi core bị throttled hoặc bận.

Chỉ điều chỉnh affinity khi có profiling evidence và có thể đo trước/sau.

## 6. Đo CPU time và wall-clock time

Hai đại lượng quan trọng:

- **Wall time:** thời gian thực trôi qua từ lúc bắt đầu đến lúc kết thúc.
- **CPU time:** tổng thời gian CPU thực sự được thread/process sử dụng.

Một task chạy CPU-bound trong 1 giây có thể có wall time gần 1 giây và CPU time gần 1 giây. Một task chờ network 1 giây có wall time 1 giây nhưng CPU time có thể rất nhỏ.

Với nhiều thread chạy song song, tổng CPU time của các thread có thể lớn hơn wall time:

~~~text
4 threads each use 1 CPU second concurrently
wall time ≈ 1 second
sum of thread CPU time ≈ 4 CPU seconds
~~~

### 6.1. ThreadMXBean

Java Management API cung cấp `ThreadMXBean` để lấy CPU time của platform threads khi JVM/OS hỗ trợ và tính năng được bật.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean =
        ManagementFactory.getThreadMXBean();

if (bean.isThreadCpuTimeSupported()) {
    if (!bean.isThreadCpuTimeEnabled()) {
        bean.setThreadCpuTimeEnabled(true);
    }

    long threadId = Thread.currentThread().getId();
    long cpuNanos = bean.getThreadCpuTime(threadId);
    long userNanos = bean.getThreadUserTime(threadId);
    System.out.println("cpu ns=" + cpuNanos);
    System.out.println("user ns=" + userNanos);
}
~~~

Giá trị có thể là `-1` nếu không hỗ trợ, không bật hoặc thread không còn tồn tại. Việc bật CPU-time monitoring có thể có overhead; không bật/tắt liên tục trên hot path.

### 6.2. CPU time của virtual threads

`ThreadMXBean` không phải công cụ tổng quát để đo CPU time cho mọi virtual thread. Hỗ trợ và semantics phụ thuộc JDK; một số API quản lý thread truyền thống chỉ áp dụng cho platform threads. Với ứng dụng virtual-thread-heavy, dùng JFR, OS process/thread metrics và profiler tương thích với runtime.

### 6.3. Process CPU và CPU utilization

Process CPU time là tổng CPU time của các threads trong process. CPU utilization cần diễn giải theo số cores được cấp:

- 100% theo một-core convention có thể là một CPU core bận hoàn toàn.
- Process có thể vượt 100% khi dùng nhiều cores.
- Container có quota fractional hoặc cpuset riêng, nên cần biết metric exporter định nghĩa phần trăm theo host hay quota.

Luôn đọc unit và denominator của metric trước khi kết luận.

## 7. Thí nghiệm Java: pool size và CPU-bound workload

Thí nghiệm này chạy cùng một workload CPU-bound với số worker khác nhau. Nó đo wall time toàn lượt và tổng thread CPU time bên trong các task. Đây là bài thực hành quan sát scheduling, không phải benchmark microsecond chính xác; dùng JMH hoặc load test cho kết luận hiệu năng nghiêm túc.

Tạo `ParallelismLab.java`:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;

public final class ParallelismLab {
    private static final int WORK_PER_TASK = 500_000;

    private static long cpuWork(int seed) {
        long value = seed + 0x9E3779B97F4A7C15L;
        for (int i = 0; i < WORK_PER_TASK; i++) {
            value ^= value >>> 12;
            value ^= value << 25;
            value ^= value >>> 27;
            value *= 0x2545F4914F6CDD1DL;
        }
        return value;
    }

    private static void run(int poolSize, int taskCount)
            throws Exception {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();
        if (!bean.isThreadCpuTimeSupported()) {
            throw new UnsupportedOperationException(
                    "Thread CPU time is not supported");
        }
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        ExecutorService pool =
                Executors.newFixedThreadPool(poolSize);
        LongAdder cpuNanos = new LongAdder();
        List<Future<Long>> futures = new ArrayList<>();
        long wallStart = System.nanoTime();
        long checksum = 0;

        try {
            for (int task = 0; task < taskCount; task++) {
                final int seed = task + 1;
                futures.add(pool.submit(() -> {
                    long cpuStart = bean.getCurrentThreadCpuTime();
                    long result = cpuWork(seed);
                    long cpuEnd = bean.getCurrentThreadCpuTime();
                    if (cpuStart >= 0 && cpuEnd >= cpuStart) {
                        cpuNanos.add(cpuEnd - cpuStart);
                    }
                    return result;
                }));
            }

            for (Future<Long> future : futures) {
                checksum ^= future.get();
            }
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }

        long wallNanos = System.nanoTime() - wallStart;
        double wallMs = wallNanos / 1_000_000.0;
        double cpuMs = cpuNanos.sum() / 1_000_000.0;
        double cpuToWall = wallNanos == 0
                ? 0
                : (double) cpuNanos.sum() / wallNanos;

        System.out.printf(
                "pool=%d tasks=%d wall=%.1f ms "
                + "taskCpu=%.1f ms cpu/wall=%.2f checksum=%d%n",
                poolSize, taskCount, wallMs, cpuMs,
                cpuToWall, checksum);
    }

    public static void main(String[] args) throws Exception {
        int poolSize = Integer.parseInt(args[0]);
        int taskCount = Integer.parseInt(args[1]);
        run(poolSize, taskCount);
    }
}
~~~

Biên dịch:

~~~bash
javac ParallelismLab.java
~~~

Chạy lần lượt với cùng task count:

~~~bash
java ParallelismLab 1 32
java ParallelismLab 2 32
java ParallelismLab 4 32
java ParallelismLab 8 32
~~~

Chọn pool sizes dựa trên CPU capacity được cấp. Nếu container chỉ có 2 CPUs, thử 1, 2, 4 và 8 để thấy ảnh hưởng của oversubscription.

### 7.1. Đọc kết quả

- `wall`: thời gian thực hoàn tất toàn bộ tasks.
- `taskCpu`: tổng CPU time được đo bên trong các task.
- `cpu/wall`: tỷ lệ tổng task CPU time trên wall time.
- `checksum`: dùng kết quả computation để bảo đảm output được sử dụng.

Nếu `cpu/wall` gần 2, tổng các task đã dùng khoảng 2 CPU seconds cho mỗi wall second trong khoảng đo. Đây là tỷ lệ trung bình của task CPU time, không phải số core chính xác được cấp vì còn overhead, thời gian khởi tạo pool và phần thời gian ngoài task.

### 7.2. Điều cần kiểm soát

- Chạy nhiều lần và ghi JDK, CPU, quota, heap.
- Có warm-up riêng trước khi so sánh.
- Giữ task count và work per task giống nhau.
- Không chạy nhiều benchmark nền đồng thời.
- So sánh median hoặc distribution thay vì chọn lần nhanh nhất.
- Dùng JMH nếu muốn benchmark method-level có warm-up/fork đúng chuẩn.

## 8. Đo context switches trên Linux

Linux cung cấp nhiều nguồn dữ liệu để đo context switching.

### 8.1. Process status

~~~bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' /proc/<pid>/status
~~~

Hai counter này là số tích lũy từ khi process được tạo. Lấy hai snapshot cách nhau một khoảng rồi tính delta:

~~~text
delta = counter_after - counter_before
switches_per_second = delta / elapsed_seconds
~~~

### 8.2. Theo dõi theo thread

~~~bash
for f in /proc/<pid>/task/*/status; do
  echo "$f"
  grep -E 'Name|voluntary_ctxt_switches|nonvoluntary_ctxt_switches' "$f"
done
~~~

Điều này giúp tìm thread có counter tăng nhanh. Số liệu vẫn là counter OS; ghép với thread name, stack và JFR để hiểu lý do.

### 8.3. pidstat

~~~bash
pidstat -w -p <pid> 1
~~~

`pidstat -w` hiển thị context switches theo process/thread theo phiên bản sysstat. Các cột thường gồm:

- `cswch/s`: voluntary context switches mỗi giây.
- `nvcswch/s`: nonvoluntary context switches mỗi giây.

### 8.4. perf stat

Đo event context switch và CPU migration:

~~~bash
perf stat -e context-switches,cpu-migrations,task-clock -- java ParallelismLab 4 32
~~~

Hoặc attach vào process đang chạy (tùy quyền và kernel):

~~~bash
perf stat -e context-switches,cpu-migrations,task-clock -p <pid> sleep 30
~~~

Perf event có thể bị hạn chế bởi `perf_event_paranoid`, container permissions hoặc kernel configuration. Nếu không có quyền, dùng pidstat và `/proc` counters.

### 8.5. vmstat và mpstat

~~~bash
vmstat 1
mpstat -P ALL 1
~~~

`vmstat` có cột `cs` cho context switches mỗi giây trong nhiều phiên bản procps. `mpstat` giúp xem CPU utilization theo từng CPU. Các tool này là system-wide; cần lọc/đối chiếu process để không gán nhầm activity của process khác cho Java service.

### 8.6. top theo thread

~~~bash
top -H -p <pid>
~~~

Hiển thị thread của process và CPU usage. Có thể dùng để tìm native thread đang bận, sau đó lấy thread dump/JFR để hiểu stack. Thread ID OS và Java thread ID có thể khác nhau; HotSpot thread dump thường hiển thị native ID dạng hex trong trường `nid`.

## 9. Đo context switches trên Windows

Windows có scheduler counters và performance counters khác Linux. Có thể quan sát bằng Performance Monitor, PowerShell hoặc Windows Performance Recorder/Analyzer.

### 9.1. Process snapshot

~~~powershell
Get-Process -Id 12345 |
    Select-Object Id, ProcessName, CPU, Threads, WorkingSet64
~~~

`CPU` là CPU time tích lũy theo process; `Threads` là số thread hiện tại. Snapshot đơn lẻ không cho biết context switches/second.

### 9.2. Performance Counter

Trong Performance Monitor, tìm counter:

- `System\Context Switches/sec`.
- `Process(java)\% Processor Time`.
- `Process(java)\Thread Count`.
- `Processor(_Total)\% Processor Time`.

Tên instance có thể là `java`, `java#1`... nếu có nhiều process. Counter names có thể được bản địa hóa theo Windows language.

PowerShell:

~~~powershell
Get-Counter '\System\Context Switches/sec' -SampleInterval 1 -MaxSamples 10
~~~

Đây là system-wide context switch rate. Dùng WPR/WPA hoặc ETW khi cần phân tích scheduling theo process/thread.

### 9.3. Windows Performance Recorder/Analyzer

WPR có thể thu CPU usage và scheduling events; WPA giúp xem thread scheduling, wait reasons, CPU usage và context switch timeline. Việc thu ETW trace có overhead và có thể cần quyền phù hợp. Không bật trace nặng lâu trong production nếu chưa đánh giá tác động.

## 10. Phân biệt context switch với thread park và lock contention

Một thread chờ lock có thể chuyển sang WAITING/BLOCKED và nhường CPU. Context switch là hoạt động của scheduler; lock contention là nguyên nhân ở tầng ứng dụng/đồng bộ có thể dẫn tới việc chờ.

Ví dụ:

- Nhiều thread chờ cùng monitor: contention cao, có thể tạo voluntary switches.
- Nhiều thread CPU-bound runnable: có thể tăng involuntary switches.
- Thread I/O-bound chờ socket: có thể voluntary switch bình thường.
- Thread park chờ queue: có thể bình thường nếu queue không có việc.

### 10.1. Thread dump

~~~bash
jcmd <pid> Thread.print -l
~~~

Tìm:

- Nhiều thread RUNNABLE ở cùng hot stack.
- Nhiều thread BLOCKED cùng monitor.
- Nhiều thread WAITING trong `LockSupport.park`, `Future.get` hoặc queue.
- Thread owner đang giữ lock lâu.
- Pool worker bị block trong I/O.

Thread dump là snapshot. Lấy nhiều dump cách nhau vài giây để xem thread có tiến triển hay bị kẹt.

### 10.2. Không suy ra CPU usage từ state đơn lẻ

- `RUNNABLE` có thể đang chạy hoặc sẵn sàng chạy; có thể bao gồm native I/O behavior.
- `BLOCKED` thường chờ intrinsic monitor.
- `WAITING` có thể là worker idle hoặc task đang chờ condition.

Ghép thread dump với CPU profile và OS metrics để xác định CPU hot threads.

## 11. JFR để tìm CPU hot threads

Java Flight Recorder cung cấp timeline và sampling để xem JVM dùng CPU vào đâu.

Bắt recording:

~~~bash
jcmd <pid> JFR.start name=cpu-investigation settings=profile duration=2m filename=cpu-investigation.jfr
~~~

Hoặc:

~~~bash
jcmd <pid> JFR.start name=cpu-investigation settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=cpu-investigation filename=cpu-investigation-snapshot.jfr
jcmd <pid> JFR.stop name=cpu-investigation
~~~

Kiểm tra command hỗ trợ:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

### 11.1. Event và view cần xem

Trong JDK Mission Control (JMC), xem các nhóm:

- CPU load của JVM và machine nếu recording có event tương ứng.
- Execution samples và hot methods.
- Thread CPU load nếu JDK/recording cung cấp event đó.
- Thread park, monitor enter và sleep.
- Garbage collection và allocation.
- Compilation activity.

`jdk.ExecutionSample` giúp thấy stack được sample khi thread đang thực thi. Đây là sampling, không phải trace mọi instruction; method ngắn hoặc event hiếm có thể không xuất hiện.

### 11.2. Tách application CPU khỏi JVM background CPU

CPU có thể được dùng bởi:

- Application worker threads.
- GC workers.
- JIT compiler threads.
- JVM service threads.
- Class loading/verification.
- Profiling/monitoring overhead.

Nếu CPU tăng cùng GC activity, hãy xem GC events và allocation. Nếu tăng cùng compilation, có thể có warm-up hoặc code churn. Nếu hot stack nằm trong application method, tối ưu code path tương ứng.

### 11.3. JFR không trực tiếp giải thích mọi throttling

JFR giúp xác định JVM đang chạy stack nào và CPU load trong process/machine. Cgroup throttling là quyết định scheduling/quota của kernel; cần đọc `cpu.stat` hoặc container metrics để xác nhận. Kết hợp hai nguồn để phân biệt “ứng dụng muốn dùng CPU” với “kernel đã giới hạn CPU”.

## 12. CPU throttling trong container

CPU throttling xảy ra khi cgroup/container đã dùng hết quota CPU được cấp trong một period. Các thread runnable phải chờ tới period tiếp theo dù host có thể còn CPU rảnh.

~~~mermaid
flowchart TD
    A["Java threads runnable"] --> B["Cgroup CPU quota"]
    B --> C{"Quota trong period còn?"}
    C -- "Có" --> D["Được scheduler cấp CPU"]
    C -- "Hết" --> E["Cgroup bị throttle"]
    E --> F["Thread chờ period tiếp theo"]
    F --> C
~~~

### 12.1. cpu.max trong cgroup v2

Đọc (đường dẫn phổ biến trong cgroup v2; xác minh mount và cgroup path của process trước khi dùng):

~~~bash
cat /sys/fs/cgroup/cpu.max
~~~

Định dạng:

~~~text
<quota> <period>
~~~

Ví dụ:

~~~text
50000 100000
~~~

Quota 50.000 microseconds trong period 100.000 microseconds tương đương trung bình 0,5 CPU. Giá trị:

~~~text
max 100000
~~~

nghĩa là không đặt quota theo cơ chế cpu.max ở cgroup đó; vẫn có thể bị giới hạn bởi cpuset, ancestor cgroup hoặc contention trên host.

### 12.2. cpu.stat

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Các trường thường gặp ở cgroup v2:

- `usage_usec`: tổng CPU time được sử dụng.
- `user_usec` và `system_usec`: phân tách user/kernel CPU time.
- `nr_periods`: số quota periods đã chạy.
- `nr_throttled`: số period có throttling.
- `throttled_usec`: thời gian throttled tích lũy theo báo cáo cgroup.

Lấy hai snapshot rồi tính delta. Nếu `nr_throttled` và `throttled_usec` tăng đáng kể trong cùng khoảng latency spike, đó là bằng chứng cgroup CPU quota đang giới hạn workload.

### 12.3. Tính CPU quota

Với quota hữu hạn:

\[
CPU_{quota} = \frac{quota}{period}
\]

Ví dụ:

\[
\frac{150000}{100000} = 1.5\ CPU
\]

Đây là mức CPU trung bình được phép trong chu kỳ quota, không phải bảo đảm ứng dụng luôn có đúng 1,5 core liên tục.

### 12.4. cpuset và quota

Quota không phải giới hạn duy nhất:

- `cpuset.cpus.effective` cho biết CPUs mà cgroup được phép chạy trên cgroup v2 khi file có sẵn.
- `cpu.max` giới hạn CPU time theo quota.
- Ancestor cgroup có thể áp dụng quota chặt hơn.
- Host contention và CPU weight có thể ảnh hưởng scheduling.

CPU capacity hữu dụng bị giới hạn bởi giao của các ràng buộc này. Đọc cả hierarchy cgroup khi kết quả trong container không khớp với file cgroup hiện tại.

### 12.5. CPU pressure

Trên Linux có PSI, xem:

~~~bash
cat /proc/pressure/cpu
cat /sys/fs/cgroup/cpu.pressure
~~~

PSI báo thời gian task bị trì hoãn vì thiếu CPU trong một khoảng đo. Vị trí file và khả năng hỗ trợ phụ thuộc kernel/cgroup version. Dùng nó để đánh giá mức độ contention, không thay thế quota counters.

## 13. Phân biệt CPU saturation và CPU throttling

Hai hiện tượng có thể tạo triệu chứng giống nhau: throughput không tăng và latency cao.

| Dấu hiệu | CPU saturation trên host | Cgroup throttling |
|---|---|---|
| Host CPU | Gần bận hết capacity | Có thể vẫn còn CPU rảnh |
| Quota counters | Có thể không tăng nếu không có quota | `nr_throttled`/`throttled_usec` tăng |
| Runnable queue | Có thể cao | Có thể cao trong period bị throttle |
| Cgroup CPU usage | Cao theo quota | Chạm quota thường xuyên |
| Tác động tăng threads | Có thể làm cạnh tranh nặng hơn | Có thể tiêu hết quota sớm hơn trong period |
| Hướng xử lý | Giảm CPU work hoặc tăng host capacity | Điều chỉnh quota/limits hoặc giảm CPU demand |

### 13.1. Ví dụ quota nhỏ trên host lớn

Host có 32 logical CPUs nhưng container được cấp quota 1 CPU. Java service tăng 8 worker CPU-bound. Tất cả worker cùng runnable, nhưng cgroup chỉ được sử dụng khoảng một CPU trung bình. Quota có thể bị tiêu hết sớm trong period, sau đó các worker phải chờ.

Trong tình huống này:

- `Runtime.availableProcessors()` có thể phản ánh CPU availability theo container support, nhưng cần xác minh.
- Host-wide CPU utilization có thể thấp.
- Cgroup throttling counters tăng.
- Throughput không tăng theo worker count.

Tăng thread pool size không tăng quota. Cần xem lại CPU limit, workload và pool sizing.

## 14. Container CPU metrics

### 14.1. Docker

~~~bash
docker stats <container>
~~~

Kiểm tra container CPU usage, memory và PIDs. Cách hiển thị phần trăm CPU có thể được chuẩn hóa theo host CPUs; đọc định nghĩa của Docker version và không so sánh trực tiếp với metric đã chuẩn hóa theo quota nếu chưa quy đổi.

### 14.2. Kubernetes

Trong Kubernetes:

- CPU request ảnh hưởng scheduling và relative allocation.
- CPU limit thường được áp dụng thành quota bởi runtime/kernel.
- Pod có thể bị throttled khi workload vượt CPU limit.

Kiểm tra usage/throttling bằng metrics của cluster, cAdvisor/Prometheus hoặc cgroup files. Không kết luận từ CPU usage percentage đơn lẻ nếu chưa biết metric được chuẩn hóa theo request, limit hay node.

### 14.3. CPU weight/share

Trong cgroup v2, `cpu.weight` điều chỉnh tỷ lệ CPU tương đối khi có contention giữa các cgroup. Weight không giống quota cứng; khi host rảnh, cgroup có thể dùng CPU nhiều hơn tỷ lệ weight nếu không có quota chặn.

## 15. Thread scheduling với platform và virtual threads

Platform thread thường gắn với native OS thread trong vòng đời. OS scheduler lập lịch các native threads lên CPUs.

Virtual threads do JVM scheduler quản lý và multiplex trên một nhóm carrier platform threads. Carrier mới là OS threads được scheduler đưa lên CPU.

### 15.1. CPU-bound virtual threads

Một virtual thread chạy CPU-bound code vẫn chiếm carrier trong lúc chạy. Nhiều virtual threads CPU-bound không tạo thêm CPU capacity. Khi số runnable virtual threads lớn hơn carrier parallelism, chúng vẫn phải chờ scheduler.

### 15.2. Blocking virtual threads

Với nhiều blocking operations được JVM hỗ trợ, virtual thread có thể unmount khỏi carrier để carrier chạy task khác. Điều này hữu ích cho I/O-bound workloads.

Nhưng nếu blocking xảy ra trong native/foreign code hoặc trường hợp runtime không thể unmount, carrier có thể bị giữ. Chi tiết pinning phụ thuộc JDK; JDK 24 cải thiện monitor pinning theo JEP 491, nhưng native/foreign calls vẫn cần xem xét.

### 15.3. Thread count không nói lên mức song song

Một process có 20.000 virtual threads nhưng chỉ vài trăm runnable và một số carrier đang chạy. Tổng virtual thread count không bằng OS runnable thread count và không phải số CPU cần thiết.

Khi phân tích virtual threads, xem:

- Số virtual threads đang sống.
- Số carrier/platform threads.
- CPU load và execution samples.
- Park/blocking duration.
- Pinning events nếu JDK có hỗ trợ.
- CPU quota/cgroup throttling.

## 16. Quy trình điều tra: CPU cao nhưng throughput không tăng

### Bước 1: Xác định capacity thực tế

Ghi lại:

- Host logical CPUs.
- Container cpuset.
- CPU quota/period.
- Ancestor cgroup limits.
- `Runtime.availableProcessors()`.
- JVM option `-XX:ActiveProcessorCount` nếu có.

### Bước 2: Xem process và per-thread CPU

Linux:

~~~bash
top -H -p <pid>
pidstat -u -t -p <pid> 1
~~~

Windows: dùng Process Explorer, Performance Monitor hoặc WPA để xem CPU theo thread.

### Bước 3: Lấy thread dump

~~~bash
jcmd <pid> Thread.print -l
~~~

Xác định hot stacks, monitor contention, pool waits và các thread RUNNABLE lặp lại. Không coi state RUNNABLE là bằng chứng CPU-running.

### Bước 4: Thu JFR

~~~bash
jcmd <pid> JFR.start name=cpu-check settings=profile duration=2m filename=cpu-check.jfr
~~~

Trong JMC, xem execution samples, CPU load, GC và compilation.

### Bước 5: Đo context switches

Linux:

~~~bash
pidstat -w -p <pid> 1
perf stat -e context-switches,cpu-migrations,task-clock -p <pid> sleep 30
~~~

So sánh trước/sau khi tăng pool size. Chú ý delta theo cùng time window và cùng tải.

### Bước 6: Kiểm tra throttling

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

Đọc đúng cgroup của process và ancestor hierarchy nếu có.

### Bước 7: Thử thay đổi một yếu tố

- Giảm/tăng worker count.
- Thay đổi CPU limit nếu có quyền và phù hợp.
- Giảm contention hoặc critical section.
- Giảm CPU work hoặc allocation.
- Thử platform/virtual threads cho đúng workload.

Đo lại throughput, latency, CPU time, context switches và throttling counters.

## 17. Phân tích kết quả bằng bảng

Một báo cáo có thể dùng bảng:

| Cấu hình | Pool size | Wall time | Task CPU time | Context switches/s | Throttled periods | Throughput |
|---|---:|---:|---:|---:|---:|---:|
| A | 1 | | | | | |
| B | CPU quota | | | | | |
| C | 2 × quota | | | | | |
| D | 4 × quota | | | | | |

Giữ workload, input và thời gian quan sát giống nhau. Ghi cả p95/p99 nếu đo request service. Một lần chạy có thể bị ảnh hưởng bởi warm-up, GC, host noise và thermal state.

### 17.1. Cách diễn giải

- Pool size tăng, throughput tăng và latency giảm: trước đó có thể chưa khai thác đủ parallelism.
- Pool size tăng, context switches tăng nhưng throughput đứng yên: có thể oversubscription hoặc contention.
- CPU quota chạm thường xuyên và throttled time tăng: container đang bị CPU limit.
- Host CPU cao nhưng cgroup không throttled: có thể host contention hoặc CPU saturation.
- Thread CPU time thấp nhưng wall time cao: task có thể dành nhiều thời gian chờ.
- CPU time cao trong GC/JIT stacks: runtime background work là một phần CPU demand.

Không dùng một chỉ số duy nhất để kết luận nguyên nhân.

## 18. Những sai lầm khi tối ưu thread count

- Đặt pool size bằng số host cores mà bỏ qua container quota.
- Tăng thread count vì CPU utilization thấp mà không xem task đang block hay chờ lock.
- Cho rằng nhiều RUNNABLE threads đồng nghĩa nhiều CPU cores đang chạy.
- Dùng tổng thread count để đánh giá virtual-thread parallelism.
- Bỏ qua CPU throttling khi host CPU còn rảnh.
- Đọc context switch rate mà không lấy delta theo time window.
- Coi mọi voluntary switch là xấu.
- Coi mọi TIME_WAIT hoặc thread park là lỗi.
- Pin thread vào CPU mà không có profiling evidence.
- Tăng quota nhưng không xem host/node capacity và downstream.
- Dùng profiler nặng trong lúc đo baseline.
- So sánh hai lần chạy khác workload, JDK hoặc container limits.

## 19. Checklist đánh giá song song và throttling

### Capacity

- [ ] Ghi host CPUs và cpuset.
- [ ] Ghi cgroup quota/period và ancestor limits.
- [ ] Ghi `Runtime.availableProcessors()`.
- [ ] Xác nhận `-XX:ActiveProcessorCount` nếu có.
- [ ] Phân loại workload CPU-bound, I/O-bound hay mixed.

### Scheduling

- [ ] Phân biệt live, runnable và running threads.
- [ ] Đo voluntary/involuntary context switches.
- [ ] Theo dõi CPU migration nếu liên quan.
- [ ] Xem per-thread CPU usage.
- [ ] Lấy nhiều thread dumps trong time window.
- [ ] Thu JFR execution samples và CPU load.

### Throttling

- [ ] Đọc `cpu.max`.
- [ ] Tính quota/period thành số CPU tương đương.
- [ ] Đọc delta `nr_throttled` và `throttled_usec`.
- [ ] Kiểm tra `cpu.pressure` nếu có.
- [ ] So sánh cgroup metrics với host CPU.

### Xác minh tối ưu

- [ ] Thử nhiều pool sizes với cùng workload.
- [ ] Warm-up và lặp lại đủ lần.
- [ ] Đo throughput và p95/p99.
- [ ] Theo dõi GC, JIT và allocation.
- [ ] Thay đổi một yếu tố mỗi lần.
- [ ] Ghi lại JDK, flags, CPU quota và môi trường.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| 100 threads nghĩa là 100 threads chạy song song | Parallelism bị giới hạn bởi CPU capacity và scheduler |
| availableProcessors luôn bằng số core của host | Container awareness, cpuset, quota và JVM flags có thể làm giá trị khác |
| Tăng pool size luôn tăng throughput | Oversubscription và contention có thể làm throughput đứng yên hoặc giảm |
| Context switch luôn là xấu | Đây là hoạt động bình thường; cần xem tương quan với latency và CPU |
| Voluntary switch chứng minh lock contention | Nó có thể do I/O, park, condition hoặc lock |
| Involuntary switch chứng minh CPU quota | Cần xem scheduler pressure và cgroup throttling counters |
| Thread dump RUNNABLE nghĩa thread đang dùng CPU | RUNNABLE không phân biệt rõ running với runnable/blocked ở native boundary |
| CPU host thấp nghĩa container không bị giới hạn | Quota có thể đã hết trong period dù host còn CPU rảnh |
| 100% CPU luôn có nghĩa toàn máy bận | Metric có thể được chuẩn hóa theo một core hoặc quota |
| Virtual threads tạo thêm CPU cores | Virtual threads giúp concurrency, không tăng hardware parallelism |
| ThreadMXBean đo mọi virtual thread | Hỗ trợ CPU time cho virtual threads không tương đương platform threads |
| CPU quota và CPU weight giống nhau | Quota là giới hạn theo period; weight là tỷ lệ tương đối khi cạnh tranh |

## Ghi nhớ

Concurrency là nhiều task cùng tiến triển; parallelism là nhiều task thực sự chạy đồng thời. Số thread được tạo không cho biết số thread đang chạy. Với CPU-bound workload, pool lớn hơn CPU capacity có thể gây oversubscription, tăng context switches và latency mà không tăng throughput. Với I/O-bound workload, concurrency lớn hơn CPU count có thể hợp lý nhưng vẫn phải giới hạn connection, memory và dependency.

Context switch là hoạt động bình thường của OS. Voluntary switch thường xảy ra khi thread block/nhường CPU; involuntary switch thường do scheduler preempt. Đọc counter theo delta, kết hợp per-thread CPU, thread dump, JFR execution samples và CPU migration. Đừng coi RUNNABLE là bằng chứng thread đang tiêu thụ CPU.

Trong container, CPU quota có thể giới hạn service dù host còn CPU rảnh. Đọc cgroup `cpu.max`, `cpu.stat` và CPU pressure; tính quota/period và kiểm tra ancestor cgroups. `Runtime.availableProcessors()` hữu ích cho JVM ergonomics nhưng không thay thế kiểm tra quota thực. Chọn pool size bằng thí nghiệm cùng workload, đo wall time, CPU time, throughput, p95/p99, context switches và throttling. Chỉ thay đổi cấu hình sau khi đã xác định bottleneck.
