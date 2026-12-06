# availableProcessors(), ActiveProcessorCount và số luồng nền

Trong container, số CPU mà ứng dụng Java được phép sử dụng có thể khác số CPU vật lý hoặc số CPU mà host nhìn thấy. JVM cần một con số phù hợp để lựa chọn nhiều cấu hình nội bộ, chẳng hạn số GC worker, compiler thread và một số pool song song. Thư viện và framework cũng thường dùng Runtime.availableProcessors() để chọn mức song song mặc định.

Nếu JVM nhìn thấy nhiều CPU hơn năng lực container thực tế, ứng dụng có thể tạo quá nhiều thread cạnh tranh cùng một quota, dẫn đến CPU throttling, context switching và tail latency tăng. Nếu JVM nhìn thấy ít CPU hơn mức container được cấp, GC, JIT hoặc worker pool có thể không tận dụng hết tài nguyên. Cần phân biệt CPU quota, cpuset/CPU affinity và số processor JVM báo cáo, sau đó quan sát các thread thực tế thay vì suy luận chỉ từ một flag.

Bài học thuộc chương JVM trong container của module RUNTIME_JVM_RUNTIME. Nội dung hướng dẫn đọc CPU limits trong cgroup, hiểu Runtime.availableProcessors(), sử dụng -XX:ActiveProcessorCount, xác định các nhóm thread nền của JVM và thiết kế phép thử để so sánh cấu hình trong container.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt CPU quota, CPU period, cpuset, affinity và CPU shares/weight.
- Đọc giới hạn CPU của cgroup v1 và cgroup v2.
- Giải thích Runtime.getRuntime().availableProcessors().
- Hiểu vai trò và giới hạn của -XX:ActiveProcessorCount.
- Xác minh JVM có nhận biết container hay không.
- Quan sát các nhóm thread nền như GC, JIT compiler, common ForkJoinPool và framework pools.
- Phân biệt số CPU khả dụng với số thread đang tồn tại.
- Nhận diện CPU throttling và quá nhiều thread trong container.
- Thiết kế benchmark so sánh processor count, throughput, latency và thread count.
- Chọn cấu hình song song phù hợp với workload CPU-bound hoặc I/O-bound.

## 1. CPU trong container có nhiều khái niệm

Không có một con số duy nhất mô tả đầy đủ năng lực CPU của container. Hai cơ chế quan trọng thường được cấu hình riêng:

- CPU quota giới hạn tổng thời gian CPU mà cgroup được sử dụng trong một chu kỳ.
- CPU set giới hạn những CPU logic nào task trong cgroup được phép chạy trên đó.

Ngoài ra, CPU affinity có thể giới hạn CPU được phép cho một process hoặc thread; CPU shares/weight xác định mức ưu tiên tương đối khi các cgroup cạnh tranh.

### 1.1. CPU quota và period

Quota thường được diễn đạt bằng thời gian CPU được phép sử dụng trong một period. Ví dụ, quota 150000 microseconds trong period 100000 microseconds tương đương năng lực trung bình 1.5 CPU:

\[
\text{CPU capacity from quota} =
\frac{\text{quota}}{\text{period}}
\]

Quota không có nghĩa process bị gắn cố định vào một CPU. Các thread có thể chạy trên nhiều CPU được phép, nhưng tổng thời gian CPU của cgroup bị giới hạn theo quota trong mỗi chu kỳ.

### 1.2. CPU set

CPU set xác định danh sách CPU logic mà task trong cgroup được phép chạy. Ví dụ:

~~~text
0-3,6
~~~

nghĩa là các CPU logic 0, 1, 2, 3 và 6 được cho phép theo cấu hình đó.

CPU set không nói rằng container có thể dùng toàn bộ thời gian của tất cả CPU được liệt kê. Nếu quota nhỏ hơn số CPU trong cpuset, cgroup vẫn có thể bị throttling theo quota.

### 1.3. CPU affinity

Affinity là tập CPU được phép cho một process hoặc thread cụ thể. Nó có thể được thiết lập bởi OS, container runtime, taskset hoặc scheduler. Affinity của một thread có thể hẹp hơn cpuset của cgroup.

Do đó, khi chẩn đoán cần phân biệt:

- CPU set của cgroup.
- Affinity của process/thread.
- Quota và period của cgroup.
- Processor count mà JVM báo cáo.

### 1.4. CPU shares và weight

CPU shares ở cgroup v1 hoặc cpu.weight ở cgroup v2 là trọng số phân phối CPU tương đối khi các cgroup cạnh tranh. Đây không phải hard quota cố định và không bảo đảm một lượng CPU tuyệt đối.

Không diễn giải cpu.weight=100 như 100% CPU hoặc cpu.shares=1024 như một CPU. Ý nghĩa là trọng số tương đối trong scheduler khi có contention.

## 2. Cgroup v1 và cgroup v2

Container runtime có thể dùng cgroup v1, v2 hoặc cấu hình hybrid. Tên file và đường dẫn khác nhau.

### 2.1. Cgroup v1

Các file CPU thường gặp:

| File | Ý nghĩa |
|---|---|
| cpu.cfs_quota_us | Quota CPU theo microseconds |
| cpu.cfs_period_us | Chu kỳ quota theo microseconds |
| cpu.stat | Thống kê usage và throttling |
| cpu.shares | Trọng số tương đối khi cạnh tranh |
| cpuset.cpus | CPU logic được cho phép |
| cpuset.effective_cpus | CPU set hiệu lực nếu kernel/controller cung cấp |

Quota âm hoặc giá trị đặc biệt có thể biểu thị không giới hạn tùy controller/kernel. Hãy đọc tài liệu của hệ thống và kiểm tra dữ liệu thực tế thay vì giả định mọi giá trị đều là số dương.

### 2.2. Cgroup v2

Các file thường gặp:

| File | Ý nghĩa |
|---|---|
| cpu.max | Quota và period |
| cpu.stat | Usage, số lần throttling và thời gian throttling |
| cpu.weight | Trọng số tương đối |
| cpuset.cpus | CPU set được cấu hình |
| cpuset.cpus.effective | CPU set thực sự có hiệu lực |

Ví dụ cpu.max:

~~~text
150000 100000
~~~

Giá trị đầu là quota, giá trị thứ hai là period, đơn vị microseconds. Ví dụ này cho phép trung bình 1.5 CPU trong mỗi period. Nếu trường đầu là max, quota không bị giới hạn tại cgroup đó.

### 2.3. Tìm cgroup của process

Trên Linux, có thể xem:

~~~bash
cat /proc/self/cgroup
cat /proc/self/mountinfo
~~~

Trong container, đường dẫn mount có thể khác host. Không giả định luôn có một file cố định tại /sys/fs/cgroup/cpu.max hoặc /sys/fs/cgroup/cpu/cpu.cfs_quota_us. Cần xác định cgroup path và mount tương ứng với process.

### 2.4. Đọc quota và throttling trên cgroup v2

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

Ví dụ cpu.stat có thể chứa:

~~~text
usage_usec 8123456
user_usec 6500000
system_usec 1623456
nr_periods 1200
nr_throttled 240
throttled_usec 900000
~~~

Tên trường và chi tiết phụ thuộc kernel. nr_throttled cho biết số period bị throttling; throttled_usec cho biết tổng thời gian bị throttle theo accounting của kernel. Đây là bằng chứng hữu ích khi CPU quota đang giới hạn tiến trình.

### 2.5. Đọc quota và throttling trên cgroup v1

~~~bash
cat cpu.cfs_quota_us
cat cpu.cfs_period_us
cat cpu.stat
cat cpuset.cpus
~~~

Ví dụ quota 200000 và period 100000 cho năng lực quota tương đương 2 CPU. Nếu quota là -1 trên controller v1, thường có nghĩa không áp hard quota ở cấp đó.

## 3. Runtime.availableProcessors()

Java cung cấp:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("availableProcessors = " + processors);
~~~

API trả về số processor mà JVM xem là có sẵn cho ứng dụng. Trên HotSpot có hỗ trợ container awareness, con số này có thể dựa trên giới hạn CPU của container thay vì số CPU toàn host.

### 3.1. Đây là số nguyên mà JVM báo cáo

CPU quota có thể là phân số như 1.5 CPU, trong khi availableProcessors() trả về số nguyên. Cách JVM diễn giải quota và làm tròn có thể phụ thuộc JDK, vendor, kernel và cgroup configuration.

Không giả định quota 1.5 luôn khiến API trả về 1 hoặc luôn trả về 2. Hãy đo trên đúng JDK/container đang triển khai.

### 3.2. Giá trị có thể thay đổi

Theo contract của Runtime.availableProcessors(), số processor khả dụng có thể thay đổi trong một lần chạy JVM. Ứng dụng cần phản ứng với thay đổi tài nguyên có thể đọc lại giá trị định kỳ thay vì lưu vĩnh viễn một snapshot lúc startup.

Trong nhiều triển khai, một số ergonomic decisions và thread pool sizing được tính tại thời điểm khởi tạo. Việc API trả về một giá trị mới không đồng nghĩa mọi pool hoặc số GC worker đang chạy tự động thay đổi theo cùng cách.

### 3.3. Không phải số thread tối đa

availableProcessors() không giới hạn số thread ứng dụng được phép tạo. Đây là một đầu vào để JVM và thư viện quyết định mức song song mặc định. Ứng dụng vẫn có thể tạo nhiều thread hơn, nhưng chúng sẽ cạnh tranh CPU và các tài nguyên khác.

### 3.4. Không phải số CPU vật lý

Giá trị có thể phản ánh CPU logic, quota/cpuset và cách JVM nhận biết container. Nó không cho biết số socket, core vật lý hoặc hyper-threading topology đầy đủ.

## 4. Container awareness của HotSpot

HotSpot có khả năng đọc một số giới hạn container trên Linux. Khả năng và mặc định phụ thuộc JDK release, vendor, kernel và cgroup mode.

### 4.1. UseContainerSupport

Trên các bản HotSpot hiện đại có hỗ trợ, container support thường được bật mặc định trên Linux. Có thể kiểm tra flag:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Tìm UseContainerSupport. Trên runtime hỗ trợ, có thể thử:

~~~bash
-XX:+UseContainerSupport
~~~

hoặc trong lab:

~~~bash
-XX:-UseContainerSupport
~~~

Không giả định flag tồn tại hoặc có cùng mặc định trên mọi vendor/JDK. Xác minh bằng đúng binary production.

### 4.2. Container support đọc gì?

Tùy phiên bản, HotSpot có thể đọc thông tin cgroup như:

- CPU quota/period.
- CPU set.
- Memory limits.
- CPU usage/throttling metrics.

Việc đọc chính xác phụ thuộc cgroup v1/v2, mount namespace, nested cgroup, kernel và runtime. Nếu JVM không nhận diện đúng hierarchy, số CPU và các ergonomic settings có thể phản ánh host hoặc một cgroup khác.

### 4.3. Xác minh bằng JVM diagnostics

Trên HotSpot Linux, có thể dùng:

~~~bash
java -XshowSettings:system -version
~~~

Đầu ra có thể hiển thị provider container và các giới hạn CPU/memory nhận diện được, tùy JDK.

Để xem log container detection:

~~~bash
java -Xlog:os+container=trace -version
~~~

Tag và mức log phải được kiểm tra bằng:

~~~bash
java -Xlog:help
~~~

Không bật trace logging lâu dài trong production nếu không cần, vì log có thể nhiều và phụ thuộc implementation.

### 4.4. Khi JVM nhận sai giới hạn

Các nguyên nhân có thể gồm:

- JDK cũ chưa hỗ trợ cgroup version đang dùng.
- Container mount hierarchy khác với giả định của JVM.
- Nested cgroup hoặc namespace làm thay đổi đường dẫn.
- Container runtime không đặt quota/cpuset như mong đợi.
- Flag tắt container support.
- Process được chạy trên host hoặc môi trường không có cgroup controller tương ứng.

Hãy đối chiếu JVM diagnostics với file cgroup thực tế và cấu hình container runtime.

## 5. -XX:ActiveProcessorCount

HotSpot cung cấp tùy chọn:

~~~bash
-XX:ActiveProcessorCount=2
~~~

Tùy chọn này yêu cầu JVM dùng số processor được chỉ định cho các phép tính ergonomic liên quan đến CPU và sizing một số pool nội bộ. Nó hữu ích khi cần kiểm soát số CPU mà JVM dùng để tính cấu hình, hoặc khi container detection không phản ánh đúng mục tiêu vận hành.

### 5.1. Nó làm gì?

- Thay đổi processor count mà JVM dùng trong nhiều quyết định ergonomic.
- Ảnh hưởng đến giá trị Runtime.availableProcessors() trên HotSpot hỗ trợ flag.
- Có thể ảnh hưởng số worker mặc định của GC và compiler.
- Có thể ảnh hưởng các thư viện/framework lấy availableProcessors() để sizing pool.

Tác động cụ thể phụ thuộc JDK, collector và thư viện. Không giả định mọi thread pool tự động có đúng N thread khi đặt N.

### 5.2. Nó không làm gì?

- Không cấp thêm CPU vật lý hoặc CPU quota.
- Không thay đổi cpu.max, quota/period hay cpuset.
- Không pin thread vào một CPU cụ thể.
- Không giới hạn tổng số thread ứng dụng có thể tạo.
- Không bảo đảm throughput tăng khi tăng giá trị.
- Không tự resize mọi pool đã được tạo trước đó.

Đây là một override cho JVM's view of processor count, không phải CPU reservation hay affinity setting.

### 5.3. Dùng trong container

Ví dụ:

~~~bash
java -XX:ActiveProcessorCount=2 -jar application.jar
~~~

Nếu container có quota 2 CPU nhưng JVM nhìn thấy 8, override về 2 có thể giúp sizing pool phù hợp hơn. Nếu container thực tế chỉ được 1 CPU nhưng override lên 4, JVM có thể tạo nhiều worker hơn năng lực quota và tăng throttling.

### 5.4. Giá trị hợp lệ và khả năng hỗ trợ

Trên HotSpot có hỗ trợ, ActiveProcessorCount thường nhận số nguyên dương hoặc -1 để dùng giá trị tự động. Tùy chọn và cú pháp có thể khác giữa JVM implementations hoặc JDK cũ. Kiểm tra flag trên đúng runtime:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Nếu flag không được nhận diện, JVM có thể từ chối khởi động. Không thêm flag vào production trước khi xác minh trên đúng JDK vendor/build.

### 5.5. So sánh với ForkJoinPool.common.parallelism

Common ForkJoinPool có system property riêng:

~~~bash
-Djava.util.concurrent.ForkJoinPool.common.parallelism=4
~~~

Đây là cấu hình song song của common pool, khác với ActiveProcessorCount. Một flag điều chỉnh processor count mà JVM dùng cho ergonomics; property kia đặt target parallelism của common pool.

Nếu chỉ muốn thay common pool, không nhất thiết phải thay processor count toàn JVM. Nếu muốn các thành phần JVM và thư viện cùng dùng một processor view khác, ActiveProcessorCount có phạm vi rộng hơn.

## 6. Các thread nền trong JVM

Một JVM process có nhiều nhóm thread khác nhau. Không phải tất cả đều là application worker.

### 6.1. Thread nền của VM

Ví dụ các nhóm thường gặp:

- VM thread và service thread phục vụ công việc nội bộ.
- Reference Handler xử lý một số reference queues.
- Cleaner hoặc các thread liên quan cleanup theo runtime.
- Signal Dispatcher trên một số nền tảng.
- Thread quản lý JFR hoặc runtime services.

Tên và số lượng cụ thể thay đổi theo JDK, collector và tính năng được bật.

### 6.2. Garbage collector threads

GC có thể dùng:

- Parallel worker threads cho công việc stop-the-world.
- Concurrent worker threads chạy đồng thời với application threads.
- Thread phục vụ refinement, marking, sweeping hoặc relocation tùy collector.

Với HotSpot, các flag thường cần kiểm tra gồm:

~~~text
ParallelGCThreads
ConcGCThreads
~~~

Tên và vai trò phụ thuộc collector/JDK. G1, Parallel, ZGC và Shenandoah không nhất thiết dùng cùng cấu trúc thread.

### 6.3. JIT compiler threads

HotSpot có compiler threads để biên dịch method nóng. Flag CICompilerCount có thể cho biết hoặc điều chỉnh một phần compiler thread configuration trên các bản hỗ trợ.

JIT cần CPU để compile code. Khi CPU quota thấp, compilation có thể cạnh tranh với application threads và GC. Không nên giả định tăng compiler threads luôn làm ứng dụng nhanh hơn.

### 6.4. ForkJoinPool common pool

ForkJoinPool.commonPool() là pool dùng chung trong nhiều API Java, ví dụ một số parallel streams và CompletableFuture async operations nếu không chỉ định executor riêng.

Parallelism mặc định thường dựa trên availableProcessors(), với một worker tối thiểu theo quy tắc common pool. Có thể kiểm tra:

~~~java
System.out.println(
        ForkJoinPool.getCommonPoolParallelism());
~~~

Common pool không phải executor riêng cho mọi tác vụ trong ứng dụng. Một số API cho phép cung cấp executor riêng.

### 6.5. Framework và thư viện

Nhiều thư viện đọc availableProcessors() khi khởi tạo để chọn pool size:

- Netty event loop groups.
- HTTP clients.
- Database drivers và connection management.
- Framework scheduler.
- Parallel processing libraries.

Không phải thư viện nào cũng dùng cùng công thức. Một số dùng system property riêng hoặc cấu hình tường minh. Cần xem cấu hình thực tế thay vì suy ra số thread chỉ từ availableProcessors().

### 6.6. Application threads

Ứng dụng tự tạo:

- ThreadPoolExecutor.
- ScheduledExecutorService.
- ForkJoinPool riêng.
- Thread trực tiếp.
- Virtual threads trên JDK hỗ trợ.

ThreadPoolExecutor với corePoolSize và maximumPoolSize được cấu hình tường minh không tự đổi số worker chỉ vì availableProcessors() thay đổi. Nếu code tạo pool bằng availableProcessors(), kích thước thường được chốt tại thời điểm pool được tạo.

## 7. Số CPU không bằng số thread

CPU count và thread count trả lời hai câu hỏi khác nhau:

- availableProcessors(): JVM đang xem có bao nhiêu processor khả dụng.
- Thread count: hiện có bao nhiêu thread trong JVM hoặc OS process.

Một container có thể có 2 CPU khả dụng nhưng hàng trăm thread. Điều đó không nhất thiết sai: nhiều thread có thể chờ network, lock hoặc disk. Tuy nhiên, quá nhiều thread runnable cùng lúc trên quota nhỏ có thể tạo contention.

### 7.1. CPU-bound workload

Tác vụ CPU-bound liên tục thực hiện tính toán. Số worker song song thường nên bắt đầu quanh năng lực CPU hiệu dụng, sau đó benchmark. Nhiều worker hơn quota không tạo thêm năng lực tính toán; chúng có thể làm tăng context switching và throttling.

### 7.2. I/O-bound workload

Tác vụ I/O-bound thường chờ network, database hoặc file. Có thể cần nhiều concurrent tasks hơn số CPU để giữ CPU bận khi các task khác đang chờ.

Tuy nhiên, tăng thread count không phải cách duy nhất để tăng concurrency. Cần xem:

- Connection pool limits.
- Remote service capacity.
- Queue depth.
- Backpressure.
- Memory stack/heap overhead.
- Timeout và cancellation.

### 7.3. Virtual threads

Virtual threads (JDK 21 trở lên trong môi trường production phổ biến) cho phép tạo nhiều task đồng thời với chi phí thấp hơn platform thread trong workload blocking phù hợp. Chúng vẫn chạy trên carrier platform threads và vẫn dùng CPU có giới hạn của container.

Virtual threads không biến 2 CPU quota thành hàng trăm CPU. Với CPU-bound work, số tác vụ chạy đồng thời vẫn bị giới hạn bởi năng lực CPU.

## 8. Đo số thread trong JVM

### 8.1. ThreadMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class ThreadCountProbe {
    public static void main(String[] args) {
        int processors = Runtime.getRuntime().availableProcessors();
        ThreadMXBean threads =
                ManagementFactory.getThreadMXBean();

        System.out.println("availableProcessors = " + processors);
        System.out.println("liveThreadCount = " + threads.getThreadCount());
        System.out.println("peakThreadCount = " + threads.getPeakThreadCount());
        System.out.println("daemonThreadCount = " + threads.getDaemonThreadCount());
    }
}
~~~

ThreadMXBean cung cấp số thread JVM đang quản lý theo API. Các giá trị là snapshot và có thể thay đổi ngay sau khi đọc.

### 8.2. Thread dump

~~~bash
jcmd <pid> Thread.print
~~~

Thread dump giúp quan sát:

- Tên và trạng thái thread.
- Stack trace.
- Lock/monitor contention.
- Thread đang chạy hay chờ.
- Một số thông tin về deadlock.

Đếm dòng thread trong dump chỉ là cách ước lượng. Hãy phân loại thread theo tên, stack và owner thay vì coi mọi thread là worker cần CPU.

### 8.3. OS thread count trên Linux

~~~bash
grep Threads /proc/<pid>/status
ps -o pid,nlwp,cmd -p <pid>
~~~

NLWP thường biểu diễn số lightweight processes/threads của process. Số liệu OS có thể khác cách Java management API biểu diễn, đặc biệt với virtual threads.

### 8.4. Virtual threads và platform threads

ThreadMXBean và OS process thread count không đếm virtual threads theo cùng cách. Nhiều virtual threads có thể được multiplex trên một nhóm carrier platform threads. Khi điều tra ứng dụng dùng virtual threads, dùng JFR, thread dump hỗ trợ virtual threads và công cụ phù hợp JDK để xem cả hai lớp.

## 9. Kiểm tra JVM đang nhìn thấy CPU nào

### 9.1. Probe Java

~~~java
import java.util.concurrent.ForkJoinPool;

public final class CpuSizingProbe {
    public static void main(String[] args) {
        System.out.println("availableProcessors="
                + Runtime.getRuntime().availableProcessors());
        System.out.println("commonPoolParallelism="
                + ForkJoinPool.getCommonPoolParallelism());
        System.out.println("java.version="
                + System.getProperty("java.version"));
        System.out.println("java.vm.name="
                + System.getProperty("java.vm.name"));
        System.out.println("os.name="
                + System.getProperty("os.name"));
    }
}
~~~

Biên dịch:

~~~bash
javac CpuSizingProbe.java
~~~

Chạy:

~~~bash
java CpuSizingProbe
~~~

### 9.2. So sánh container detection và override

Chạy trong cùng container:

~~~bash
java CpuSizingProbe
java -XX:ActiveProcessorCount=1 CpuSizingProbe
java -XX:ActiveProcessorCount=2 CpuSizingProbe
java -XX:ActiveProcessorCount=4 CpuSizingProbe
~~~

Ghi lại availableProcessors và commonPoolParallelism cho từng lần chạy. Đừng chạy các biến thể trong một JVM rồi mong ActiveProcessorCount thay đổi; đây là startup option.

### 9.3. Kiểm tra flags

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Tìm các flag:

- ActiveProcessorCount.
- UseContainerSupport.
- ParallelGCThreads.
- ConcGCThreads.
- CICompilerCount.

Không phải mọi flag đều có trên mọi JDK hoặc collector. Ghi output của đúng runtime đang kiểm tra.

## 10. Đọc số CPU trong container

Một quy trình kiểm tra thực tế:

1. Xác định process đang chạy trong cgroup v1 hay v2.
2. Đọc CPU quota và period.
3. Đọc cpuset hiệu lực.
4. Đọc cpu.stat để xem throttling.
5. Chạy Java probe lấy availableProcessors().
6. Xem HotSpot container logs hoặc system settings.
7. So sánh kết quả với cấu hình orchestrator.

### 10.1. Cgroup v2

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
~~~

### 10.2. Cgroup v1

~~~bash
cat cpu.cfs_quota_us
cat cpu.cfs_period_us
cat cpu.stat
cat cpuset.cpus
~~~

### 10.3. Xem JVM container logs

~~~bash
java -Xlog:os+container=trace -XshowSettings:system -version
~~~

Tùy JDK, có thể thấy cgroup provider, quota, period, cpuset và các giới hạn được JVM nhận diện. Nếu output không có, kiểm tra tag, flag và JDK support trước khi kết luận container detection bị lỗi.

## 11. Tác động đến GC threads

GC worker count thường được chọn bằng ergonomics dựa trên processor count, heap, collector và các giới hạn runtime.

### 11.1. Stop-the-world workers

Một số collector dùng nhiều worker song song trong pause để scan/copy/compact. Nếu worker count quá cao so với CPU quota, các worker cạnh tranh nhau và có thể bị throttling.

Nếu worker count quá thấp, pause có thể dài vì không tận dụng hết CPU được cấp.

### 11.2. Concurrent GC workers

Concurrent marking hoặc relocation cần CPU trong khi application threads vẫn chạy. Với quota nhỏ, concurrent GC có thể cạnh tranh trực tiếp với application work và kéo dài cycle.

### 11.3. Kiểm tra flags

~~~bash
jcmd <pid> VM.flags -all
~~~

Hoặc khi khởi động:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Quan sát ParallelGCThreads và ConcGCThreads nếu collector/runtime có các flag này.

### 11.4. Không ép GC threads theo CPU count một cách máy móc

Đặt ParallelGCThreads bằng availableProcessors() không phải quy tắc tối ưu phổ quát. Collector có thể dùng policy khác, concurrent workers có nhu cầu khác và CPU quota có thể bị chia sẻ với sidecars.

Chỉ điều chỉnh sau khi đã đo pause, GC CPU, throttling, throughput và latency.

## 12. Tác động đến JIT compiler threads

JIT compiler threads biên dịch method nóng thành machine code. Chúng dùng CPU và có thể cạnh tranh với application threads, đặc biệt trong giai đoạn warmup hoặc khi có nhiều method nóng.

### 12.1. Dấu hiệu compiler contention

- CPU tăng trong warmup.
- Compilation queue tăng hoặc compile hoàn tất chậm.
- Application latency tăng trong lúc workload nóng lên.
- Container CPU throttling cao.

### 12.2. Kiểm tra

Trên HotSpot:

~~~bash
jcmd <pid> VM.flags -all
~~~

Kiểm tra CICompilerCount nếu có. Có thể bật compilation logs trong lab:

~~~bash
java -Xlog:jit+compilation=debug -jar application.jar
~~~

Tag logging phụ thuộc JDK; kiểm tra bằng -Xlog:help.

### 12.3. Đánh đổi

Giảm compiler threads có thể giảm cạnh tranh CPU ngắn hạn nhưng làm compilation backlog kéo dài, khiến code tiếp tục chạy interpreter hoặc compiled tier thấp hơn. Tăng compiler threads có thể tăng tốc warmup nhưng lấy CPU của application. Cần đo toàn bộ giai đoạn từ startup đến steady state.

## 13. Tác động đến ForkJoinPool và framework pools

### 13.1. Common ForkJoinPool

Nhiều API Java dùng common pool nếu caller không chỉ định executor riêng. Parallel streams và một số CompletableFuture async operations là ví dụ phổ biến.

Kiểm tra:

~~~java
System.out.println(
        ForkJoinPool.getCommonPoolParallelism());
~~~

Có thể đặt property trước khi common pool được khởi tạo:

~~~bash
java -Djava.util.concurrent.ForkJoinPool.common.parallelism=2 -jar application.jar
~~~

Property này là cấu hình riêng của common pool. Đọc tài liệu JDK đang dùng vì common pool có thêm các property khác cho thread factory, exception handler và maximum size.

### 13.2. Thread pool do ứng dụng tạo

Ví dụ:

~~~java
int workers = Runtime.getRuntime().availableProcessors();
ExecutorService executor = Executors.newFixedThreadPool(workers);
~~~

Kích thước pool được xác định khi đoạn code chạy. Nếu availableProcessors() thay đổi sau đó, fixed pool đã tạo không tự resize.

Với ThreadPoolExecutor, có thể quản lý corePoolSize và maximumPoolSize rõ ràng nếu ứng dụng cần điều chỉnh runtime. Việc resize cần dựa trên queue depth, latency, CPU quota và workload.

### 13.3. Framework pool có thể dùng công thức riêng

Một số framework:

- Dùng availableProcessors() trực tiếp.
- Dùng tỷ lệ CPU count.
- Có system property riêng.
- Có cấu hình YAML/environment variable.
- Tạo nhiều pool cho các mục tiêu khác nhau.

Ghi nhận cấu hình thực tế của từng pool. Không suy ra toàn bộ thread count bằng cách nhân availableProcessors() với một hằng số.

## 14. CPU-bound và I/O-bound: chọn pool khác nhau

### 14.1. CPU-bound

Với tác vụ chủ yếu tính toán, số worker runnable thường bắt đầu gần số CPU hiệu dụng. Nếu pool lớn hơn nhiều so với quota, nhiều thread cùng tranh CPU nhưng không tăng năng lực xử lý.

### 14.2. I/O-bound

Với tác vụ chờ network/database, concurrency có thể lớn hơn CPU count vì phần lớn thời gian task đang block. Tuy nhiên, giới hạn connection pool, remote service, memory và queue phải được tính đến.

### 14.3. Queue và backpressure

Khi tăng worker count nhưng upstream tiếp tục gửi nhanh hơn downstream xử lý, queue có thể tăng vô hạn. Hãy đặt:

- Queue capacity.
- Request timeout.
- Rejection/backpressure policy.
- Concurrency limit theo dependency.
- Cancellation khi client disconnect.

Tăng thread count không sửa được bottleneck của database hoặc remote service.

## 15. Lab: so sánh processor count và common pool

### 15.1. Mã nguồn probe

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.ForkJoinPool;

public final class RuntimeSizingLab {
    public static void main(String[] args) {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        System.out.println("availableProcessors="
                + Runtime.getRuntime().availableProcessors());
        System.out.println("commonPoolParallelism="
                + ForkJoinPool.getCommonPoolParallelism());
        System.out.println("liveThreads=" + bean.getThreadCount());
        System.out.println("peakThreads=" + bean.getPeakThreadCount());
        System.out.println("daemonThreads=" + bean.getDaemonThreadCount());
        System.out.println("java.version="
                + System.getProperty("java.version"));
        System.out.println("vm.name="
                + System.getProperty("java.vm.name"));
    }
}
~~~

### 15.2. Biên dịch

~~~bash
javac RuntimeSizingLab.java
~~~

### 15.3. Chạy các biến thể

~~~bash
java RuntimeSizingLab
java -XX:ActiveProcessorCount=1 RuntimeSizingLab
java -XX:ActiveProcessorCount=2 RuntimeSizingLab
java -XX:ActiveProcessorCount=4 RuntimeSizingLab
java -Djava.util.concurrent.ForkJoinPool.common.parallelism=2 RuntimeSizingLab
~~~

Chạy từng biến thể trong process mới. Common pool có thể được khởi tạo lazy; để đo worker threads thực sự, cần submit task và chờ chúng chạy thay vì chỉ đọc parallelism target.

### 15.4. Quan sát thread count sau khi kích hoạt common pool

~~~java
ForkJoinPool.commonPool().submit(() -> {
    System.out.println("worker=" + Thread.currentThread().getName());
}).join();
~~~

Đo ThreadMXBean trước và sau task. Common pool có thể tạo worker theo nhu cầu; parallelism không đồng nghĩa số thread đang tồn tại tại mọi thời điểm.

### 15.5. Ghi kết quả

| Variant | CPU quota | cpuset | ActiveProcessorCount | availableProcessors | common parallelism | JVM threads |
|---|---:|---|---:|---:|---:|---:|
| A | | | auto | | | |
| B | | | 1 | | | |
| C | | | 2 | | | |
| D | | | 4 | | | |

Điền giá trị thực tế. Ghi JDK vendor/build và cgroup version để kết quả có thể tái hiện.

## 16. Lab: đo CPU throttling và throughput

Một probe chỉ cho biết JVM nhìn thấy bao nhiêu CPU. Để biết cấu hình có phù hợp hay không, cần đo workload.

### 16.1. Thiết kế thử nghiệm

Chạy cùng một tác vụ CPU-bound trong container với các cấu hình:

- CPU quota 1.
- CPU quota 2.
- CPU quota 4.
- Mỗi quota có thể thử auto detection và một hoặc nhiều ActiveProcessorCount values.

Giữ cố định:

- JDK vendor/version/build.
- Image và application build.
- Memory limit và heap flags.
- Workload, input và thời gian chạy.
- Số lần lặp.
- Host type hoặc node class.

### 16.2. Metrics cần ghi

- availableProcessors().
- Thread count của JVM và OS.
- Throughput.
- p50/p95/p99 latency.
- Process CPU usage.
- cgroup usage_usec.
- nr_throttled và throttled_usec.
- GC pause/CPU.
- JIT compilation activity trong warmup.

### 16.3. Cách diễn giải

Nếu throughput không tăng nhưng throttling và thread count tăng khi ActiveProcessorCount cao hơn quota, có thể JVM hoặc thư viện đang tạo mức song song quá lớn.

Nếu throughput thấp và CPU quota không bị sử dụng hết, kiểm tra pool sizing, blocking, queue, dependency latency và CPU affinity.

Nếu startup nhanh nhưng warmup chậm, kiểm tra compiler thread contention và compilation logs.

### 16.4. Không dùng một lần chạy

Lặp lại nhiều lần, dùng cùng warmup và measurement window. So sánh median và percentile; giữ raw results. CPU scheduling và host contention có thể tạo biến động lớn.

## 17. Các tình huống chẩn đoán

### 17.1. JVM báo 8 CPU nhưng container quota là 2

Kiểm tra:

- JDK có hỗ trợ container awareness không?
- UseContainerSupport có bật không?
- JVM có đọc đúng cgroup hierarchy không?
- ActiveProcessorCount có override không?
- Process đang ở nested cgroup nào?

Nếu detection không thể sửa ngay, có thể cân nhắc ActiveProcessorCount bằng giá trị đã xác minh. Sau đó benchmark GC/JIT/pool behavior.

### 17.2. availableProcessors là 2 nhưng có 100 thread

Không nhất thiết là lỗi. Phân loại:

- GC/compiler/VM threads.
- Common pool.
- Framework pools.
- Blocking I/O workers.
- Scheduler/timer threads.
- Platform threads của ứng dụng.

Kiểm tra trạng thái thread, queue depth, CPU usage và stack trace. Nếu nhiều thread RUNNABLE tranh CPU, giảm concurrency hoặc backpressure có thể hữu ích.

### 17.3. CPU throttling cao dù thread count thấp

Nguyên nhân có thể là một vài thread CPU-bound dùng hết quota. Kiểm tra:

- CPU usage và throttling theo cgroup.
- Hot methods qua JFR.
- GC concurrent CPU.
- Compiler activity.
- Native code hoặc JNI.

Số thread ít không bảo đảm CPU usage thấp.

### 17.4. GC pause tăng sau khi giảm ActiveProcessorCount

Collector có thể có ít worker hơn, khiến một số STW phases kéo dài. Tuy nhiên, giảm processor count cũng có thể giảm contention/throttling. So sánh cả pause, total GC CPU, application throughput và p95 latency.

### 17.5. Common pool nhỏ hơn mong đợi

Kiểm tra:

- availableProcessors().
- ForkJoinPool.getCommonPoolParallelism().
- java.util.concurrent.ForkJoinPool.common.parallelism.
- Common pool có được khởi tạo trước khi property được thiết lập không.
- Framework có dùng executor riêng không.

### 17.6. Tăng quota nhưng JVM vẫn báo cùng CPU count

Kiểm tra cgroup path, cpuset, JDK container detection và việc JVM có đang dùng ActiveProcessorCount override hay không. Nếu quota tăng nhưng cpuset chỉ có một CPU, cpuset có thể vẫn là giới hạn thực tế.

## 18. Quy trình sizing trong production

1. Ghi JDK vendor/version/build và container runtime.
2. Đọc quota, period, cpuset và CPU affinity.
3. Xác nhận JVM container support và availableProcessors().
4. Ghi ActiveProcessorCount và các JVM flags liên quan.
5. Kiểm tra GC, compiler, common pool và framework thread counts.
6. Phân loại workload CPU-bound/I/O-bound.
7. Đo CPU throttling, throughput, latency và queue depth.
8. Thử thay đổi một biến mỗi lần.
9. Lặp lại trên môi trường gần production.
10. Ghi lại giá trị cuối và lý do chọn.

Không copy một ActiveProcessorCount cố định từ cluster khác nếu quota, cpuset, JDK hoặc workload khác nhau.

## 19. Các lỗi và nhầm lẫn thường gặp

1. **“availableProcessors là số CPU vật lý của host.”** Không đúng. Nó là số processor JVM xem có sẵn.
2. **“CPU quota 2 nghĩa process chỉ chạy trên hai core cố định.”** Không đúng. Quota giới hạn CPU time; cpuset/affinity mới giới hạn CPU logic được phép.
3. **“cpuset có bốn CPU nghĩa container có bốn CPU time đầy đủ.”** Không đúng. Quota vẫn có thể thấp hơn.
4. **“cpu.weight là hard limit.”** Không đúng. Đây là trọng số tương đối khi cạnh tranh.
5. **“availableProcessors luôn bằng quota.”** Không đúng. API trả số nguyên; cách phát hiện/làm tròn phụ thuộc runtime.
6. **“ActiveProcessorCount cấp thêm CPU.”** Không đúng. Nó chỉ thay đổi processor count JVM dùng cho sizing.
7. **“ActiveProcessorCount giới hạn mọi thread.”** Không đúng. Ứng dụng vẫn có thể tạo nhiều thread hơn.
8. **“Đặt ActiveProcessorCount=N làm mọi pool có N thread.”** Không đúng. Mỗi pool có policy riêng và có thể tạo worker lazy.
9. **“Thread count bằng CPU count là tối ưu.”** Không đúng. I/O-bound workload có nhu cầu concurrency khác CPU-bound.
10. **“Nhiều thread luôn tăng throughput.”** Không đúng. Có thể tăng contention, throttling và memory overhead.
11. **“Giảm GC threads luôn giảm latency.”** Không đúng. Pause có thể dài hơn dù contention giảm.
12. **“ForkJoinPool common parallelism chính là ActiveProcessorCount.”** Không đúng. Common pool có công thức mặc định và system property riêng.
13. **“availableProcessors thay đổi thì pool đã tạo tự resize.”** Không đúng. Pool thường giữ cấu hình lúc tạo trừ khi có logic resize riêng.
14. **“ThreadMXBean đếm mọi virtual thread giống OS thread.”** Không đúng. Virtual threads và platform threads có mô hình quan sát khác nhau.
15. **“Không thấy container log nghĩa JVM không hỗ trợ container.”** Chưa đủ. Kiểm tra tag, mức log, JDK và runtime configuration.

## 20. Mẫu báo cáo CPU và thread sizing

~~~text
Environment:
  JDK vendor/version/build:
  Container runtime:
  Cgroup version:
  CPU quota / period:
  CPU set effective:
  CPU affinity:
  CPU shares/weight:

JVM:
  UseContainerSupport:
  ActiveProcessorCount:
  Runtime.availableProcessors:
  ParallelGCThreads:
  ConcGCThreads:
  CICompilerCount:
  CommonPoolParallelism:

Threads:
  JVM live/peak:
  OS process threads:
  GC threads:
  Compiler threads:
  Framework/application pools:
  Runnable / blocked / waiting:

Workload:
  CPU-bound or I/O-bound:
  Throughput:
  p50/p95/p99 latency:
  CPU usage:
  nr_throttled:
  throttled_usec:

Decision:
  Chosen processor count:
  Chosen pool sizes:
  Evidence:
  Tradeoffs:
  Follow-up:
~~~

Ghi rõ đơn vị, timestamp, JDK build và cgroup path. Nếu một flag không tồn tại hoặc một metric không được cung cấp, ghi N/A.

## 21. Checklist hoàn thành

- Đã xác định cgroup v1/v2.
- Đã đọc CPU quota/period và cpuset hiệu lực.
- Đã phân biệt quota, affinity và shares/weight.
- Đã đọc CPU throttling counters.
- Đã chạy Java probe cho availableProcessors().
- Đã xác minh UseContainerSupport và container logs.
- Đã kiểm tra ActiveProcessorCount trên đúng JDK.
- Đã phân biệt ActiveProcessorCount với common pool property.
- Đã quan sát JVM thread count và OS thread count.
- Đã phân loại GC, JIT, VM và application threads.
- Đã xem thread dump khi có contention.
- Đã phân biệt CPU-bound và I/O-bound pool sizing.
- Đã đo throughput, latency và throttling.
- Đã lặp lại benchmark với cùng workload.
- Đã ghi rõ giới hạn và tradeoff của cấu hình.

## Kết luận

availableProcessors() phản ánh số processor mà JVM xem là khả dụng; trong container, giá trị này phụ thuộc cgroup, cpuset, affinity, JDK và container awareness. CPU quota giới hạn tổng CPU time, cpuset giới hạn CPU logic được phép và shares/weight điều chỉnh ưu tiên tương đối khi có cạnh tranh. Các khái niệm này không thể thay thế cho nhau.

-XX:ActiveProcessorCount cho phép điều chỉnh processor count mà HotSpot dùng trong các quyết định ergonomic và sizing một số pool. Nó không cấp thêm CPU, không thay đổi quota và không giới hạn mọi thread. Số processor ảnh hưởng GC/JIT và các thư viện dùng availableProcessors(), nhưng mỗi pool có policy riêng. Hãy xác minh bằng JVM flags, container logs, ThreadMXBean, thread dump và cgroup counters; sau đó benchmark throughput, latency và throttling với workload thực. Cấu hình tốt là cấu hình phù hợp với CPU capacity, loại công việc và giới hạn tài nguyên của chính container đang chạy.
