# Liên kết hồ sơ CPU với biên dịch, GC và công việc ứng dụng

## Mục tiêu bài học

Khi CPU của một JVM tăng cao, một flame graph hoặc một con số process CPU đơn lẻ chưa đủ để xác định nguyên nhân. CPU có thể được dùng bởi application threads đang xử lý request, JIT compiler threads đang tạo mã máy, GC workers đang thu gom bộ nhớ, hoặc các thread/runtime thành phần khác. Các hoạt động này có thể diễn ra đồng thời và cạnh tranh cùng một CPU quota.

Một hồ sơ CPU có thể cho thấy stack của method ứng dụng, compiler hoặc GC worker, nhưng cần hiểu đúng cách dữ liệu được thu thập. JFR execution samples là mẫu stack tại các thời điểm lấy mẫu; event biên dịch và GC mô tả hoạt động runtime theo semantics riêng; thread CPU time đo lượng CPU của thread trong một khoảng; OS metrics phản ánh process và container. Những đại lượng này bổ sung cho nhau, không thể thay thế hoặc cộng trực tiếp.

Bài học này hướng dẫn liên kết CPU profile với ba nhóm công việc chính: biên dịch JIT, garbage collection và xử lý ứng dụng. Bạn sẽ học cách nhận diện thread role, phân biệt CPU time với event duration, đối chiếu JFR với GC log và OS metrics, rồi xây dựng timeline có thể giải thích vì sao CPU cao hoặc latency tăng.

Sau bài học, bạn có thể:

- Phân biệt process CPU, thread CPU time, execution samples và wall-clock duration.
- Nhận diện application threads, JIT compiler threads, GC workers và JVM service threads.
- Liên kết JFR execution samples với compilation events mà không nhầm thời gian biên dịch với CPU time.
- Phân biệt GC pause duration, concurrent phase duration và tổng CPU dùng bởi GC workers.
- Nhận biết application allocation pressure có thể làm GC CPU tăng như thế nào.
- Đối chiếu CPU profile với thread dump, GC logs, JFR và OS/container metrics.
- Phân tích tác động của JIT warm-up, deoptimization, GC và CPU quota lên latency.
- Xây dựng timeline chung cho compilation, GC và request workload.
- Thiết kế phép đo có baseline, cùng workload và nhiều lần chạy.
- Viết kết luận phân bổ CPU theo nhóm hoạt động, kèm bằng chứng và giới hạn.

## 1. Vì sao cần liên kết CPU profile với runtime events?

Một process Java có thể dùng CPU cho nhiều loại công việc. Nếu chỉ nhìn process CPU, bạn biết process đang tiêu thụ bao nhiêu CPU nhưng chưa biết phần nào thuộc ứng dụng, compiler hay collector.

Ví dụ, trong một cửa sổ 10 giây:

- Application threads dùng khoảng 5 CPU-seconds.
- GC workers dùng khoảng 2 CPU-seconds.
- JIT compiler threads dùng khoảng 1 CPU-second.
- Các runtime/native threads khác dùng khoảng 0,5 CPU-second.

Tổng CPU time có thể lớn hơn 10 giây vì nhiều thread chạy song song trên nhiều core. Con số process CPU percentage cũng phụ thuộc cách công cụ chuẩn hóa theo một core hay toàn bộ CPU khả dụng.

### 1.1. Ba nhóm công việc chính

~~~text
                         JVM process
                              |
             +----------------+----------------+
             |                |                |
       Application work   JIT compilation   Garbage collection
             |                |                |
       request threads    compiler threads   GC worker threads
             |                |                |
       business stacks    compile events     GC phase events
             |                |                |
             +----------------+----------------+
                              |
                    OS / container CPU
                  usage, quota, throttling
~~~

- **Application work:** chạy business code, framework, serialization, parsing, database client, request handling và background jobs.
- **JIT compilation:** biên dịch bytecode thành native code, tối ưu method và quản lý code cache.
- **Garbage collection:** marking, evacuation, copying, relocation, sweeping hoặc các pha collector-specific.

Các nhóm này không phải lúc nào cũng tách biệt hoàn toàn. Application thread có thể thực hiện allocation; allocation pressure làm GC chạy nhiều hơn. JIT có thể biên dịch method trong lúc application tiếp tục chạy. GC concurrent work có thể dùng CPU cùng thời gian request đang xử lý.

### 1.2. Một triệu chứng có nhiều nguyên nhân

CPU tăng sau deploy có thể do:

- JIT warm-up đang biên dịch nhiều method.
- Traffic hoặc concurrency tăng.
- Allocation rate tăng làm GC hoạt động nhiều hơn.
- Một code path mới tiêu thụ CPU.
- GC workers cạnh tranh với application threads trong CPU quota thấp.
- Một native library dùng CPU nhưng Java stack không hiển thị đầy đủ.
- Monitoring/profiling tự tạo thêm CPU.

Muốn tìm đúng nguyên nhân, cần đặt CPU profile cạnh các runtime events và workload metrics trên cùng timeline.

## 2. Phân biệt các loại thời gian và số liệu CPU

### 2.1. Process CPU time

Process CPU time là tổng CPU time được tính cho các thread của process theo OS/runtime. Nếu nhiều thread chạy song song, tổng CPU time tăng nhanh hơn wall-clock time.

Ví dụ: bốn thread cùng chạy trên bốn core trong một giây có thể tiêu thụ gần bốn CPU-seconds. Vì vậy, process CPU utilization có thể hiển thị gần 400% nếu công cụ chuẩn hóa theo một logical CPU.

Trong container, CPU quota có thể thấp hơn số core của host. Cần ghi rõ metric đang được chuẩn hóa theo host CPU, cpuset hay quota.

### 2.2. Thread CPU time

Thread CPU time là lượng CPU mà một thread đã sử dụng trong khoảng đo. Có thể lấy delta giữa hai lần đọc:

~~~text
thread_cpu_delta = cpu_time_now - cpu_time_before

thread_cpu_percent =
    thread_cpu_delta / elapsed_wall_time * 100
~~~

Giá trị 100% tương đương một logical CPU được dùng liên tục trong cửa sổ đó. Tổng phần trăm của nhiều thread có thể vượt 100%.

Thread CPU time không bao gồm thời gian thread ngủ, chờ lock, park hoặc chờ I/O nếu thread không tiêu thụ CPU trong khoảng đó.

### 2.3. Execution samples

CPU sampling profiler lấy stack của thread tại những thời điểm lấy mẫu. Các stack xuất hiện thường xuyên có trọng số lớn hơn trong profile.

Execution samples hữu ích để trả lời “thread đang thực thi code ở đâu?”. Chúng không phải phép đo chính xác CPU cycles cho từng method và không phải số lần method được gọi.

Một frame xuất hiện trong profile cần được gắn với thread và loại hoạt động. Nếu frame thuộc compiler thread, đó là công việc biên dịch. Nếu thuộc GC worker, đó là collector work. Nếu thuộc request thread, đó có thể là application work hoặc runtime work được gọi từ request.

### 2.4. Event duration

Một JFR event có duration mô tả khoảng thời gian event theo semantics của event. Duration không nhất thiết bằng CPU time.

Ví dụ:

- Compilation event duration cho biết khoảng thời gian biên dịch được ghi nhận; không tự động bằng tổng CPU time của compiler.
- GC phase duration có thể là wall-clock duration của phase; nhiều GC workers có thể chạy song song.
- Monitor contention duration mô tả thời gian chờ theo event, không phải CPU tiêu thụ.
- Request duration có thể chứa CPU, I/O wait, lock wait và queue time.

### 2.5. Wall-clock latency

Wall-clock latency là thời gian thực trôi qua của một operation. Một request 500 ms có thể chỉ dùng 30 ms CPU và dành phần lớn thời gian chờ database, queue hoặc lock.

CPU profile không giải thích toàn bộ latency nếu phần lớn thời gian là wait. Cần kết hợp tracing, JFR duration events, thread states và pool metrics.

### 2.6. Bảng đối chiếu

| Dữ liệu | Trả lời câu hỏi | Không nên suy ra |
|---|---|---|
| Process CPU | Process tiêu thụ bao nhiêu CPU? | Nhóm thread nào dùng CPU |
| Thread CPU delta | Thread nào tiêu thụ CPU trong cửa sổ? | Thread đang chờ bao lâu |
| Execution samples | Stack nào thường được sample khi thực thi? | Invocation count hoặc CPU cycles chính xác |
| Compilation event | Compilation nào diễn ra và kéo dài bao lâu? | Tổng CPU time của compiler |
| GC phase duration | Phase GC kéo dài bao lâu theo event? | Tổng CPU của tất cả GC workers |
| Request latency | Người dùng chờ bao lâu? | CPU time của request |
| OS throttling | Process/container bị giới hạn CPU ra sao? | Code path cụ thể gây tải |

## 3. Nhận diện các nhóm thread trong JVM

### 3.1. Application threads

Application threads thực hiện request, background jobs, scheduled tasks, message consumers và các công việc do framework quản lý.

Dấu hiệu thường gặp:

- Stack có package của ứng dụng hoặc framework.
- Thread name gắn với HTTP worker, executor, scheduler hoặc consumer.
- Thread CPU time tăng cùng throughput hoặc workload.
- JFR execution samples cho thấy business methods, serialization, parsing hoặc xử lý dữ liệu.

Thread name là gợi ý, không phải định danh đáng tin cậy duy nhất. Framework có thể đổi naming convention và một thread có thể thực hiện nhiều loại task theo thời gian.

### 3.2. JIT compiler threads

HotSpot có các compiler threads phục vụ C1/C2 hoặc compiler pipeline theo cấu hình và JDK. Chúng biên dịch method được runtime đánh giá là đủ nóng hoặc cần tối ưu.

Dấu hiệu có thể gồm:

- Thread names chứa Compiler hoặc C1/C2.
- JFR compilation events xuất hiện dày.
- Compiler-related stacks xuất hiện trong CPU samples.
- Code Cache tăng trong giai đoạn warm-up.
- Compilation queue hoặc compilation activity tăng.

Tên thread và số compiler threads phụ thuộc JDK, tiered compilation, CPU visibility và flags. Không hard-code tên thread cho mọi runtime.

### 3.3. GC worker và concurrent GC threads

GC threads thực hiện công việc collector:

- Young/old collection.
- Marking.
- Evacuation/copying.
- Relocation.
- Sweeping.
- Reference processing.
- Concurrent cycle và cleanup.

Một số collector dùng worker pool song song trong pause; một số có concurrent workers chạy trong lúc application tiếp tục hoạt động. Thread names phụ thuộc collector và JDK.

### 3.4. JVM service threads

Ngoài ba nhóm chính còn có:

- Reference Handler.
- Finalizer thread trên runtime còn hỗ trợ finalization.
- Signal Dispatcher.
- VM thread.
- Service thread.
- Sweeper hoặc compiler support threads.
- Attach Listener.
- Native library worker threads.

Những thread này có thể tiêu thụ CPU hoặc ảnh hưởng resource lifecycle. Đừng gộp tất cả thread không thuộc application vào “GC”.

### 3.5. Virtual threads và carrier threads

Virtual threads được scheduler multiplex lên carrier platform threads. Thread CPU time qua ThreadMXBean không phải lúc nào cũng cung cấp attribution trực tiếp theo từng virtual thread như với platform thread.

Khi dùng virtual threads:

- Theo dõi carrier/platform thread CPU.
- Dùng JFR virtual thread events nếu JDK hỗ trợ.
- Kết hợp application trace hoặc task-level metrics.
- Phân biệt virtual thread đang runnable với carrier thread thực sự tiêu thụ CPU.

Số lượng virtual threads lớn không đồng nghĩa số OS threads hoặc CPU utilization tăng tương ứng.

## 4. Liên kết CPU profile với JIT compilation

### 4.1. Hai loại CPU cần phân biệt

JIT liên quan đến CPU theo hai cách:

1. **Compilation CPU:** compiler threads dùng CPU để biên dịch và tối ưu method.
2. **Execution CPU:** application threads chạy native code đã được JIT compile.

Một profile có method ứng dụng chiếm nhiều CPU không có nghĩa JIT compiler đang tiêu thụ CPU. Method đó có thể đã được biên dịch từ trước và đang thực thi native code.

Ngược lại, compiler threads dùng CPU cao trong warm-up không có nghĩa business method đang tiêu thụ nhiều CPU hơn; runtime có thể đang chuẩn bị code cho các request tiếp theo.

### 4.2. Tiered compilation và warm-up

HotSpot có thể sử dụng nhiều tier compilation. Method bắt đầu bằng interpreter hoặc mức biên dịch thấp, sau đó được biên dịch tối ưu hơn khi đủ hot/profile information.

Trong giai đoạn warm-up:

- Compiler threads có thể dùng CPU đáng kể.
- Application threads vừa thực thi vừa thu thập profiling data.
- Code Cache tăng.
- Method được recompile ở tier cao hơn.
- Latency và throughput thay đổi theo thời gian.

Không lấy profile startup làm đại diện steady state nếu workload mục tiêu là request đã warm-up.

### 4.3. Compilation event không phải compiler CPU counter

JFR có event như jdk.Compilation trên các JDK hỗ trợ. Event có thể chứa method, compiler, compile ID, duration, code size và trạng thái thành công tùy phiên bản.

Compilation duration không phải tổng CPU time của compiler threads. Compiler có thể chờ, chạy song song với compiler khác hoặc cạnh tranh CPU với application. Muốn đo CPU cần đối chiếu thread CPU time hoặc OS profiler.

### 4.4. Execution samples của compiled method

Sau khi method được compile, execution samples có thể hiển thị stack ứng dụng. JIT inlining có thể làm call tree khác source code. Một số logical frames có thể được profiler tái dựng; cách hiển thị phụ thuộc tool.

Khi thấy một method nóng:

- Kiểm tra method đã compile ở tier nào nếu có dữ liệu.
- Xem compilation events trong cùng cửa sổ.
- Xem execution samples trên application threads.
- Phân biệt compiler activity với execution activity.
- Kiểm tra code có được inline hoặc deoptimize không.

### 4.5. Deoptimization và recompilation

JIT có thể hủy assumption đã tối ưu và quay về mức thực thi khác khi assumption không còn đúng. Deoptimization hoặc recompilation có thể làm CPU tăng tạm thời và thay đổi profile.

Nếu JFR/runtime expose deoptimization events, đặt chúng cạnh compilation events và execution samples. Event availability và tên event phụ thuộc JDK.

### 4.6. Code Cache

Code Cache chứa native code được JIT tạo ra. Code Cache growth trong warm-up có thể là bình thường. Nếu Code Cache gần đầy hoặc có dấu hiệu code cache pressure, compilation behavior có thể thay đổi.

Đối chiếu:

- Code Cache MemoryPoolMXBean.
- NMT Code category.
- JFR compilation events.
- Compiler thread CPU.
- Runtime warnings hoặc compilation disable events nếu có.

Không kết luận Code Cache leak chỉ từ việc committed tăng trong startup.

## 5. Liên kết CPU profile với garbage collection

### 5.1. GC có thể tiêu thụ CPU mà pause vẫn ngắn

Concurrent collector thực hiện một phần công việc song song với application. CPU có thể tăng vì concurrent GC workers chạy, trong khi stop-the-world pause vẫn ngắn.

Do đó:

- Pause ngắn không đồng nghĩa GC không dùng CPU.
- GC duration dài không đồng nghĩa toàn bộ duration là stop-the-world.
- GC worker CPU time có thể lớn hơn wall-clock duration do nhiều worker chạy đồng thời.
- Concurrent GC có thể làm application nhận ít CPU hơn trong container quota thấp.

### 5.2. Pause phases và concurrent phases

GC logs/JFR có thể ghi các phase khác nhau:

- Stop-the-world pause phases.
- Concurrent marking hoặc concurrent relocation.
- Reference processing.
- Cleanup.
- Evacuation hoặc compaction.
- Collector-specific phases.

Tên event và cấu trúc phase phụ thuộc collector/JDK. Hãy đọc log/event metadata của đúng runtime.

### 5.3. GC phase duration không phải tổng worker CPU

Ví dụ minh họa: một GC phase kéo dài 200 ms và dùng 4 worker chạy gần song song. Tổng CPU time của worker có thể gần 800 ms, trong khi wall-clock duration chỉ 200 ms.

Vì vậy, không so sánh trực tiếp GC phase duration với process CPU-seconds mà không xét số worker và mức parallelism.

### 5.4. Allocation pressure nối application với GC

Application code tạo nhiều object có thể làm allocation rate tăng. Khi allocation vượt tốc độ thu hồi hoặc heap headroom thấp, GC chạy thường xuyên hơn.

Một chuỗi nguyên nhân có thể là:

~~~text
Application allocation rate rises
             |
             v
More frequent / larger GC work
             |
             v
GC workers consume more CPU
             |
             v
Less CPU headroom for application
             |
             v
Request throughput or latency degrades
~~~

Trong trường hợp này, GC là nơi CPU được sử dụng nhưng nguồn gốc có thể nằm ở application allocation pattern. Tối ưu GC flags mà không xem allocation profile có thể chỉ xử lý triệu chứng.

### 5.5. GC CPU cao hay application CPU cao?

Đối chiếu:

- Execution samples trên GC worker threads.
- GC event count và phase duration.
- Allocation rate và allocation profile.
- Heap occupancy sau collection.
- Process CPU và container throttling.
- Application thread CPU time.
- Request throughput và latency.

Nếu GC worker CPU tăng cùng allocation rate, kiểm tra allocation sites. Nếu GC CPU cao dù allocation không tăng, xem live set, collector configuration, heap headroom và GC internal behavior.

## 6. Liên kết CPU profile với công việc ứng dụng

### 6.1. Application stack có thể chứa runtime work

Một request thread có thể gọi:

- Allocation và object initialization.
- Class loading.
- Reflection hoặc dynamic proxy.
- Locking và synchronization.
- Native method.
- Serialization/compression.
- Database/network client.

CPU sample trên request thread có thể thuộc business method hoặc runtime/library method. Phân loại theo stack, không chỉ thread name.

### 6.2. CPU hotspot không nhất thiết là latency bottleneck

Một method có thể dùng nhiều CPU tổng thể nhưng không nằm trên critical path của request chậm. Ngược lại, một lock wait hiếm có thể gây p99 latency cao nhưng gần như không xuất hiện trong CPU profile.

Kết hợp CPU profile với:

- Request latency histogram.
- Distributed trace.
- Executor queue depth.
- Connection pool wait.
- Lock contention events.
- Socket/file I/O duration.
- Thread park events.

### 6.3. Background work

Scheduled jobs, metrics exporters, log appenders, async consumers và cache refresh có thể dùng CPU nhưng không xuất hiện trong request trace. Đặt thread role và task context cạnh profile để phân biệt foreground với background workload.

### 6.4. Correlation theo workload

Ghi số request, throughput, concurrency, queue depth và payload mix cùng thời gian JFR recording. Nếu CPU tăng nhưng throughput không đổi, có thể có background work, retry storm, spin loop hoặc GC/JIT overhead.

## 7. JFR events hữu ích cho correlation

JFR event availability phụ thuộc JDK vendor/version, VM và recording settings. Dùng metadata của recording để xác nhận event hiện diện trước khi viết automation.

| Nhóm | Event có thể gặp | Ý nghĩa |
|---|---|---|
| CPU execution | jdk.ExecutionSample | Stack sample của thread đang thực thi Java code |
| Native execution | jdk.NativeMethodSample | Native stack sample nếu runtime hỗ trợ |
| Compilation | jdk.Compilation | Thông tin về một lần biên dịch |
| Compiler phase | jdk.CompilerPhase | Một số chi tiết phase compiler nếu có |
| Deoptimization | jdk.Deoptimization | Deoptimization events nếu có |
| GC | jdk.GarbageCollection | Collection-level event |
| GC phase | jdk.GCPhasePause, jdk.GCPhaseConcurrent | Phase-specific events tùy JDK |
| Heap summary | jdk.GCHeapSummary | Heap state tại một số mốc GC |
| Safepoint | jdk.SafepointBegin, jdk.SafepointEnd hoặc event liên quan | Safepoint timing theo JDK |
| Thread | jdk.ThreadStart, jdk.ThreadEnd, jdk.ThreadPark | Thread lifecycle và park |
| Lock | jdk.JavaMonitorEnter, jdk.JavaMonitorWait | Monitor contention/wait theo threshold |
| Allocation | jdk.ObjectAllocationSample | Allocation sampling |

Không giả định toàn bộ event trong bảng đều tồn tại hoặc được bật trong mọi JDK. Dùng jfr metadata hoặc Java Mission Control để xem schema thực tế.

### 7.1. Execution samples

Execution samples giúp xác định stack nào thường được quan sát trên thread đang chạy. Phân nhóm theo thread name/type và stack frames để tìm application, compiler hoặc GC work.

### 7.2. Compilation events

Đọc method, compiler, compile ID, duration, code size và success fields nếu có. Đặt event cạnh execution samples để phân biệt giai đoạn biên dịch với giai đoạn method chạy.

### 7.3. GC events

Đọc collector name, cause, duration và phase hierarchy nếu có. Phân biệt pause phases với concurrent phases; không gộp tất cả thành một số “GC time” nếu mục tiêu là CPU attribution.

### 7.4. Safepoint events

Safepoint events giúp giải thích thời gian JVM cần đưa threads tới trạng thái an toàn và operation liên quan. Thời gian đạt safepoint khác với thời gian pause operation. Đối chiếu với GC logs và latency.

### 7.5. Thread lifecycle

ThreadStart/ThreadEnd và thread names giúp nhận diện pool growth, compiler/GC worker lifecycle hoặc thread leak. Event count không thay thế thread CPU time.

## 8. Thu JFR và dữ liệu bổ sung

### 8.1. Recording có thời hạn

Ví dụ trên JDK hỗ trợ JFR command tương ứng:

~~~bash
jcmd <pid> JFR.start name=cpu-runtime-correlation settings=profile duration=180s filename=cpu-runtime-correlation.jfr
~~~

Trước khi chạy, kiểm tra:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> JFR.check
~~~

Tên settings và option có thể khác theo JDK. Profile có thể ghi nhiều event hơn cấu hình default, vì vậy cần đánh giá overhead và dung lượng.

### 8.2. Kiểm tra recording

~~~bash
jfr summary cpu-runtime-correlation.jfr
jfr metadata cpu-runtime-correlation.jfr
~~~

Summary giúp xác nhận duration, event counts và file. Metadata cho biết event types/fields có trong recording.

### 8.3. In nhóm event

~~~bash
jfr print --events jdk.ExecutionSample,jdk.Compilation,jdk.GarbageCollection cpu-runtime-correlation.jfr
~~~

Nếu event không có trong recording hoặc tên khác ở JDK hiện tại, xem metadata và dùng event name được tool liệt kê. Output lớn nên lọc theo thời gian, thread hoặc event.

### 8.4. GC logging

Trên JDK 9+ có thể bật unified logging:

~~~bash
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

Dùng GC log để xem phase, pause và ergonomic decisions. Không giả định GC log duration bằng tổng CPU worker time.

### 8.5. Thread dump

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dump giúp xác định thread role, stack và lock state tại thời điểm capture. Nó là snapshot, không phải CPU history. Lấy vài dump cách nhau nếu cần xem thread có tiến triển hay bị kẹt.

### 8.6. OS-level thread CPU

Trên Linux có thể dùng:

~~~bash
pidstat -t -p <pid> 1
top -H -p <pid>
~~~

Các công cụ này giúp quan sát CPU theo native thread/TID. Đối chiếu TID với thread dump hoặc JFR khi có thể. Tên thread và cách hiển thị khác nhau theo OS/tool.

Trong container, kiểm tra cgroup CPU quota và throttling. Process CPU cao trên host có thể bị giới hạn khi container chỉ có quota nhỏ.

## 9. Đo thread CPU time bằng ThreadMXBean

### 9.1. Kiểm tra capability

ThreadMXBean có thể hỗ trợ hoặc không hỗ trợ CPU time. Trước khi dùng:

- Kiểm tra isThreadCpuTimeSupported().
- Kiểm tra isThreadCpuTimeEnabled().
- Nếu được hỗ trợ nhưng đang tắt, chỉ bật khi có lý do và đánh giá overhead.
- Bỏ qua giá trị âm/unsupported.
- Chấp nhận thread có thể kết thúc giữa hai lần snapshot.

### 9.2. Ví dụ đo delta cho platform threads

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.HashMap;
import java.util.Map;

public final class ThreadCpuWindow {
    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isThreadCpuTimeSupported()
                || !bean.isThreadCpuTimeEnabled()) {
            System.out.println("Thread CPU time is unavailable");
            return;
        }

        Map<Long, Long> before = new HashMap<>();
        Map<Long, String> names = new HashMap<>();

        for (long id : bean.getAllThreadIds()) {
            long cpu = bean.getThreadCpuTime(id);
            ThreadInfo info = bean.getThreadInfo(id);

            if (cpu >= 0 && info != null) {
                before.put(id, cpu);
                names.put(id, info.getThreadName());
            }
        }

        long wallStart = System.nanoTime();
        Thread.sleep(1000);
        long wallElapsed = System.nanoTime() - wallStart;

        for (Map.Entry<Long, Long> entry : before.entrySet()) {
            long id = entry.getKey();
            long cpuNow = bean.getThreadCpuTime(id);

            if (cpuNow < 0 || cpuNow < entry.getValue()) {
                continue;
            }

            long cpuDelta = cpuNow - entry.getValue();
            double oneCorePercent =
                    cpuDelta * 100.0 / wallElapsed;

            System.out.printf(
                    "thread=%d name=%s cpuPercentOfOneCore=%.1f%n",
                    id, names.get(id), oneCorePercent);
        }
    }
}
~~~

Ví dụ minh họa một cửa sổ một giây. Trong hệ thống thật, nên tránh in mọi thread mỗi giây nếu số thread lớn; tổng hợp theo nhóm và giới hạn tần suất.

### 9.3. Giới hạn với virtual threads

ThreadMXBean CPU time không phải cách attribution trực tiếp đầy đủ cho từng virtual thread. Virtual threads được thực thi trên carrier platform threads; đo carrier CPU không tự động cho biết từng virtual task đã dùng bao nhiêu CPU.

Dùng JFR virtual thread events, application instrumentation hoặc task-level metrics nếu cần attribution theo virtual thread.

### 9.4. Không nhầm thread CPU với event duration

Một thread có thể chạy 10 ms CPU trong operation kéo dài 500 ms vì phần còn lại chờ I/O. Một compilation event kéo dài 30 ms không có nghĩa compiler thread dùng CPU đủ 30 ms. Luôn ghi rõ loại thời gian.

## 10. Xây dựng timeline chung

### 10.1. Đồng bộ timestamp

Để liên kết CPU profile, JIT, GC và request workload:

- Dùng cùng recording window hoặc timestamp có thể đối chiếu.
- Ghi wall-clock start/end và JVM uptime.
- Ghi process start time để nhận diện restart.
- Ghi workload phase và deployment marker.
- Dùng monotonic clock để tính duration trong cùng process.
- Chú ý clock skew khi ghép dữ liệu từ nhiều host.

### 10.2. Timeline ví dụ

~~~text
Time       Application       JIT compiler          GC
----------------------------------------------------------------
0-10s      startup/load      compile many methods  little GC
10-20s     warm-up requests  compilation active    young collections
20-30s     steady requests   lower compile rate    concurrent cycle
30-40s     CPU hotspot       occasional compile    GC workers busy
40-50s     lower traffic     mostly idle            cleanup/pause
~~~

Đây là timeline minh họa. Trong thực tế, JIT, GC và application có thể overlap thay vì chạy thành các đoạn tuần tự.

### 10.3. Ghép theo thread

Tạo bảng tổng hợp theo nhóm thread:

| Nhóm thread | CPU time delta | Execution samples | Runtime events | Diễn giải |
|---|---:|---:|---|---|
| Application workers | 4.8 CPU-s | 62% | Request/IO/lock events | Business workload |
| Compiler threads | 0.9 CPU-s | 11% | Compilation events | JIT warm-up/recompile |
| GC workers | 1.7 CPU-s | 20% | GC phase events | Collector work |
| Other JVM/native | 0.5 CPU-s | 7% | Thread/runtime events | Runtime support |

Số liệu chỉ minh họa cách trình bày. Không cộng phần trăm sample với CPU time như thể chúng cùng đơn vị. Nên giữ mỗi cột đúng semantics.

### 10.4. Không ghép bằng tên thread đơn thuần

Thread names có thể thay đổi theo JDK/collector. Kết hợp:

- Thread ID/TID.
- Thread name.
- Stack frames.
- JFR event thread identity.
- OS thread metrics.
- Thread lifecycle events.

Thread ID có thể được tái sử dụng sau khi thread kết thúc; process identity và timestamp giúp tránh ghép nhầm.

## 11. Quy trình điều tra CPU tăng

### Bước 1: Xác nhận CPU tăng ở đâu

Đo process CPU, host CPU, container quota và throttling. Xác định process có thực sự tiêu thụ CPU cao hay chỉ bị giảm CPU entitlement.

### Bước 2: Ghi workload context

Ghi throughput, request mix, concurrency, queue depth, background jobs và deployment timestamp. CPU tăng do traffic tăng khác với CPU tăng trên mỗi request.

### Bước 3: Thu JFR profile đại diện

Chọn profile và duration đủ để có samples. Tách startup/warm-up khỏi steady state nếu cần. Ghi JDK, JFR settings và sample event availability.

### Bước 4: Phân loại thread samples

Nhóm samples thành application, compiler, GC và other runtime/native. Dùng thread identity và stack, không chỉ package name.

### Bước 5: Đối chiếu compilation

Nếu compiler activity tăng, kiểm tra compilation events, JIT warm-up, deoptimization, Code Cache và deployment/class loading changes.

### Bước 6: Đối chiếu GC

Nếu GC worker samples tăng, kiểm tra GC event count, phase duration, allocation rate, heap occupancy, live set và collector configuration.

### Bước 7: Đối chiếu application work

Nếu application samples tăng, tìm self-weight hot frames, request/task type, algorithm, allocation và I/O. Xác định CPU tăng trên mỗi request hay do nhiều request hơn.

### Bước 8: Kiểm tra OS/native

Nếu process CPU không được giải thích bởi Java samples, xem native samples, OS profiler, thread CPU theo TID và native library activity.

### Bước 9: Xây giả thuyết và thay đổi một yếu tố

Ví dụ: “Compiler threads dùng CPU trong warm-up do nhiều generated classes sau deploy.” Xác minh bằng compilation events và class loading, rồi thử một thay đổi có phạm vi rõ.

### Bước 10: Chạy lại và so sánh

Dùng cùng workload, concurrency, CPU quota và JDK. So sánh CPU time theo nhóm, throughput, p99, GC behavior và compilation rate. Giữ hoặc rollback theo acceptance criteria.

## 12. Case study: CPU tăng ngay sau deploy

Giả sử sau deploy:

- Process CPU tăng cao trong 90 giây đầu.
- Request latency dao động.
- Sau vài phút CPU giảm và throughput ổn định.
- Heap usage không tăng bất thường.

Một giả thuyết là JIT warm-up và class loading. Kiểm tra:

1. JFR execution samples có compiler thread activity không?
2. Compilation events có dày trong giai đoạn đầu không?
3. Class loading rate có tăng không?
4. Code Cache có tăng rồi plateau không?
5. Application execution samples có thay đổi khi compilation hoàn tất không?
6. GC activity có đồng thời tăng vì allocation warm-up không?

Nếu compiler activity giảm theo thời gian và latency ổn định, đó là bằng chứng phù hợp với warm-up. Nếu compiler CPU vẫn cao sau steady state, kiểm tra recompile/deoptimization, generated code hoặc code cache pressure.

Không kết luận chỉ từ process CPU giảm; traffic cũng có thể giảm trong cùng thời gian.

## 13. Case study: GC CPU cao nhưng pause ngắn

Giả sử:

- GC pause p99 thấp.
- Process CPU tăng.
- JFR có nhiều GC worker samples.
- Container CPU throttling tăng.
- Request p99 tăng.

Đây có thể là concurrent GC cạnh tranh CPU với application threads. Tiếp tục:

1. Đối chiếu concurrent GC phase duration.
2. Đo thread CPU delta của GC workers nếu có thể.
3. Xem allocation rate và live set.
4. Kiểm tra heap headroom và collector pacing.
5. Đối chiếu cgroup CPU quota/throttling.
6. Kiểm tra application worker CPU có bị giảm share không.

Giải pháp có thể liên quan giảm allocation, điều chỉnh capacity hoặc workload concurrency. Chỉ đổi GC flags sau khi có bằng chứng và benchmark.

## 14. Case study: application CPU hotspot kéo GC theo sau

Một method tạo nhiều temporary objects và tiêu thụ CPU. Sau đó GC count và GC worker CPU tăng.

Phân tích:

- CPU samples xác định method application nóng.
- Allocation profile chỉ ra bytes/object type được tạo.
- GC events cho biết collection frequency và phase.
- Heap after-GC cho biết live set có tăng không.
- Request trace cho biết method nằm trên critical path nào.

Tối ưu allocation có thể giảm cả application CPU và GC CPU. Tuy nhiên, không phải mọi allocation đều xấu; object pooling có thể tăng complexity, contention hoặc retention. Đo trước và sau.

## 15. Case study: process CPU cao nhưng Java profile không giải thích

Nếu process CPU cao nhưng JFR Java execution samples thấp:

- Native code có thể dùng CPU.
- Một phần native stack có thể không được sample/resolve.
- Agent/profiler hoặc runtime service thread có thể tiêu thụ CPU.
- Có thể đang đo nhầm process/container hoặc metric window.
- OS thread khác có thể dùng CPU.
- Tool có thể bỏ qua một số thread state hoặc native execution.

Kiểm tra native method samples nếu có, pidstat -t, top -H, OS profiler và symbols. Không kết luận ứng dụng Java không dùng CPU chỉ từ một JFR view thiếu native frames.

## 16. Các lỗi diễn giải thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Compilation duration bằng compiler CPU | Duration là event time; CPU cần thread/OS measurement |
| GC pause duration bằng GC CPU | Parallel workers có thể cộng CPU lớn hơn pause |
| Process CPU cao nghĩa application code nóng | Compiler, GC và native threads cũng dùng CPU |
| Execution samples là invocation count | Samples là quan sát thống kê |
| CPU profile giải thích request latency | Wait/queue/I/O có thể không tiêu thụ CPU |
| GC CPU cao chứng minh GC flags sai | Allocation, live set, quota và workload có thể là nguyên nhân |
| Compiler thread CPU cao luôn là bất thường | Warm-up/recompilation có thể tạo hoạt động hợp lệ |
| Heap ổn định nghĩa GC không tốn CPU | Concurrent GC vẫn có thể tiêu thụ CPU |
| Tên thread đủ để phân loại | Cần thread identity, stack và event context |
| Một profile đủ đại diện toàn bộ lifecycle | Startup, warm-up và steady state khác nhau |
| CPU time nhiều thread phải nhỏ hơn wall time | CPU time có thể cộng qua nhiều core |
| Virtual thread count bằng native thread count | Virtual threads multiplex trên carrier threads |

## 17. Báo cáo CPU attribution

Một báo cáo nên có:

### 17.1. Môi trường

- JDK vendor/version và VM.
- OS, architecture, container runtime.
- CPU quota/cpuset và memory limit.
- Collector và JVM flags.
- Application version và profiler/JFR settings.

### 17.2. Workload

- Request/transaction mix.
- Throughput và concurrency.
- Payload/data set.
- Warm-up và steady-state window.
- Background jobs.
- Deployment/incident timestamps.

### 17.3. Kết quả theo nhóm

- Process CPU và CPU throttling.
- Application thread CPU/sample share.
- Compiler thread CPU và compilation events.
- GC worker CPU/sample share và GC phase duration.
- Other JVM/native thread CPU.
- Allocation rate, heap after GC và Code Cache.
- Request latency p50/p95/p99 và throughput.

Giữ CPU time, sample weight và event duration ở các cột riêng; không cộng hoặc so sánh trực tiếp nếu khác đơn vị.

### 17.4. Kết luận và giới hạn

Nêu:

- Nhóm nào tiêu thụ CPU nhiều nhất trong cửa sổ đo.
- Bằng chứng từ JFR, thread CPU và OS.
- Hoạt động nào overlap.
- Phần CPU chưa giải thích được.
- Sample count, recording duration và event settings.
- Khả năng native frames hoặc virtual threads chưa được attribution đầy đủ.
- Thay đổi đề xuất và metric sẽ xác nhận kết quả.

## 18. Checklist trước khi kết luận

- Process CPU có được đo cùng container quota không?
- Workload, throughput và concurrency có được ghi lại không?
- Startup/warm-up/steady state đã được tách chưa?
- Application, compiler, GC và other threads đã được phân loại chưa?
- Có nhầm compilation duration với compiler CPU không?
- Có nhầm GC phase duration với tổng GC worker CPU không?
- Execution samples có đủ và đúng cửa sổ workload không?
- Thread CPU time có xử lý unsupported và thread termination không?
- JFR event availability đã được xác minh bằng metadata chưa?
- GC logs và safepoint events có cùng timeline không?
- Allocation rate có được đối chiếu với GC activity không?
- Code Cache và compilation behavior có được kiểm tra không?
- CPU throttling và OS/native CPU có được xem xét không?
- Virtual thread/carrier thread attribution có được giải thích không?
- Có baseline và nhiều lần chạy tương đương không?
- Kết luận có giữ riêng CPU time, sample weight và event duration không?

## Ghi nhớ

CPU của JVM được dùng bởi application threads, JIT compiler threads, GC workers và các thread/runtime/native components khác. Muốn phân bổ đúng, hãy kết hợp execution samples và thread CPU delta với JFR compilation/GC/safepoint events, GC logs, workload metrics và OS/container CPU. Compilation duration không phải compiler CPU; GC phase duration không phải tổng CPU của worker; process CPU cao không tự chứng minh business code là hotspot. JIT warm-up có thể làm compiler threads dùng CPU tạm thời, concurrent GC có thể tiêu thụ CPU dù pause ngắn, và application allocation pressure có thể là nguồn gốc của GC work. Phân biệt CPU time, sample weight và wall-clock duration; tách startup, warm-up và steady state; xác minh thread role bằng identity cùng stack; ghi CPU quota/throttling và workload context. Một kết luận tốt cho biết nhóm nào dùng CPU trong cửa sổ đo, bằng chứng nào hỗ trợ attribution, phần nào còn chưa quan sát được và phép đo nào sẽ xác nhận giả thuyết tiếp theo.

