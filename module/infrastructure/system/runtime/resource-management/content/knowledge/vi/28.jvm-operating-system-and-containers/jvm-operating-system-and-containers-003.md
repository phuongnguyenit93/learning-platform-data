# Nhận diện số processor khả dụng trong JVM và ảnh hưởng đến pool

JVM dùng thông tin về số processor khả dụng để chọn hoặc khởi tạo một số cơ chế song song. Giá trị này có thể ảnh hưởng đến common ForkJoinPool, parallel streams, GC/JIT threads và các thư viện tự chọn số worker mặc định. Nếu JVM nhìn thấy số CPU của host trong khi container chỉ được cấp một phần CPU, ứng dụng có thể tạo quá nhiều worker, cạnh tranh CPU và bị throttling. Nếu JVM nhìn thấy ít processor hơn capacity thực tế, ứng dụng có thể bỏ phí khả năng xử lý song song.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần hiểu nguồn gốc của processor count, cách JVM nhận diện container limits và thời điểm các pool đọc giá trị đó. Số processor khả dụng là một đầu vào để sizing; nó không thay thế phép đo CPU utilization, CPU throttling, queue wait, downstream capacity hoặc load test.

## 1. Processor khả dụng trong JVM là gì?

Trong Java, Runtime.availableProcessors() trả về số processor mà JVM xem là khả dụng cho ứng dụng. Trên hệ thống thông thường, giá trị thường gần với số CPU logic mà process có thể sử dụng. Trong container, JVM hiện đại có thể tính đến một số giới hạn CPU của container thay vì chỉ nhìn số CPU của host.

Giá trị này có các đặc điểm:

- Là số nguyên, ít nhất bằng 1.
- Là thông tin về processor JVM có thể sử dụng theo cách runtime nhận diện.
- Có thể khác số CPU vật lý hoặc số logical processor của host.
- Có thể thay đổi trong thời gian JVM chạy trên một số môi trường.
- Không cho biết CPU hiện tại đang rảnh bao nhiêu.
- Không bảo đảm ứng dụng có thể sử dụng toàn bộ số processor đó liên tục nếu có CPU quota.

Ví dụ, host có 32 logical CPU nhưng container bị giới hạn gần 2 CPU. JVM nhận diện container đúng có thể trả về số gần với giới hạn container thay vì 32. Cần kiểm tra giá trị thực tế trong đúng image, JDK build và cấu hình runtime đang chạy.

## 2. Phân biệt CPU vật lý, logical CPU và processor JVM

Ba con số thường bị nhầm:

| Khái niệm | Ý nghĩa |
|---|---|
| Physical CPU/core | Phần cứng xử lý vật lý |
| Logical processor | Luồng thực thi phần cứng mà OS lập lịch, có thể bao gồm SMT/Hyper-Threading |
| JVM available processors | Số processor JVM cho rằng process có thể sử dụng |

Logical processor không đồng nghĩa một core vật lý đầy đủ. Hai logical processor cùng chia sẻ tài nguyên của một core có thể không đem lại gấp đôi throughput.

Processor count của JVM cũng không nhất thiết bằng logical processor của host. Container CPU affinity, quota, JVM flags và JDK implementation có thể làm thay đổi giá trị này.

Khi sizing pool, cần ghi nhận cả ba tầng nếu có thể: thông tin host, container CPU limits và giá trị JVM thực tế.

## 3. CPU affinity và cpuset

CPU affinity xác định process hoặc thread được phép chạy trên tập CPU nào. Trong Linux, cpuset có thể giới hạn container vào một tập CPU cụ thể.

Ví dụ container chỉ được chạy trên CPU 4 và 5. Dù host có 32 logical CPU, process không được lập lịch trên các CPU còn lại.

cpuset là giới hạn về vị trí CPU được phép sử dụng. Nó khác CPU quota: một process có thể được phép chạy trên 8 CPU nhưng chỉ được cấp tổng thời gian CPU tương đương 2 CPU.

Kiểm tra cpuset trong container Linux cần xem cấu hình cgroup thực tế; đường dẫn mount có thể khác nhau giữa cgroup v1, v2 và môi trường orchestration.

## 4. CPU quota và period

CPU quota giới hạn lượng thời gian CPU mà một cgroup được phép tiêu thụ trong một khoảng period. Ví dụ quota tương đương 150 ms trong period 100 ms biểu thị ngân sách trung bình khoảng 1,5 CPU trong chu kỳ đó.

Quota không gắn operation với một core cụ thể. Container có thể chạy đồng thời trên nhiều CPU trong một phần của period rồi bị throttling khi đã dùng hết quota.

Vì vậy, container có thể có nhiều worker runnable nhưng không có đủ CPU time để chạy tất cả. Khi quota cạn, thread có thể bị trì hoãn dù CPU host vẫn còn processor khác rảnh.

## 5. CPU shares hoặc weight khác CPU quota

CPU shares trong cgroup v1 hoặc CPU weight trong cgroup v2 biểu thị mức ưu tiên tương đối khi nhiều cgroup cạnh tranh CPU. Đây không phải hard cap độc lập giống quota.

| Cơ chế | Ý nghĩa |
|---|---|
| cpuset | Process được phép chạy trên CPU nào |
| CPU quota | Tổng CPU time được phép tiêu thụ trong một period |
| CPU shares/weight | Trọng số tương đối khi cạnh tranh CPU |
| JVM processor count | Số processor JVM dùng cho một số quyết định runtime |

Không suy ra CPU capacity cố định chỉ từ shares/weight. Khi host rảnh, một cgroup có thể dùng nhiều CPU hơn phần tỷ lệ tương đối của nó nếu không bị quota hoặc giới hạn khác chặn.

## 6. Cgroup v1 và cgroup v2

Trên Linux, container runtime thường dùng cgroups để áp dụng CPU và memory limits. Tên file và cấu trúc mount phụ thuộc phiên bản:

| Thông tin | cgroup v1 thường gặp | cgroup v2 thường gặp |
|---|---|---|
| CPU quota/period | cpu.cfs_quota_us, cpu.cfs_period_us | cpu.max |
| CPU throttling | cpu.stat | cpu.stat |
| CPU set | cpuset.cpus | cpuset.cpus.effective |
| Memory limit | memory.limit_in_bytes | memory.max |

Các đường dẫn cụ thể nằm dưới mount cgroup tương ứng và có thể không giống nhau giữa container. Đọc đúng cgroup của process thay vì giả định luôn là thư mục gốc.

CPU quota, cpuset và throttling là dữ liệu bổ sung để hiểu processor count. Không nên tự viết logic đọc một file cố định rồi coi đó là kết quả cuối cùng cho mọi runtime.

## 7. JVM container awareness

Các bản HotSpot hiện đại có khả năng nhận diện một số giới hạn container trên Linux. Cơ chế này thường được gọi là container awareness hoặc container support.

JVM có thể dùng thông tin cpuset và CPU quota để xác định processor count hiệu dụng. Phạm vi hỗ trợ và cách diễn giải phụ thuộc JDK version, vendor, operating system, cgroup version và flags.

Một số mốc thường gặp:

- Container awareness được tích hợp trong các JDK hiện đại, bắt đầu từ dòng JDK 10.
- Một số bản OpenJDK 8 đã backport hỗ trợ container, nhưng cần xác minh update/build cụ thể.
- Hỗ trợ cgroup v2 phụ thuộc phiên bản JDK; các JDK mới hơn có mức tương thích tốt hơn.
- Flag UseContainerSupport và cách bật mặc định cần kiểm tra theo JDK distribution đang triển khai.

Không chỉ dựa vào số phiên bản lớn. Vendor có thể backport hoặc thay đổi mặc định; hãy kiểm tra flags và output của chính JVM đang chạy.

## 8. Runtime.availableProcessors() không phải phép đo CPU utilization

availableProcessors() là số processor JVM nhận diện. Nó không phải phần trăm CPU đang dùng, số core còn rảnh hoặc số operation có thể hoàn tất ngay.

Ví dụ JVM trả về 4 processor nhưng container đang bị throttling nặng. Ứng dụng vẫn có thể tạo 4 CPU workers, nhưng throughput thực tế thấp vì CPU time bị giới hạn.

Ngược lại, CPU utilization hiện tại thấp không có nghĩa nên tăng pool ngay. Có thể worker đang chờ database, network hoặc lock; tăng worker có thể làm connection pool hoặc downstream quá tải.

Để quyết định sizing, kết hợp processor count với CPU utilization, throttling, queue age, task execution time, blocked time và downstream metrics.

## 9. Kiểm tra giá trị JVM nhìn thấy

Một chương trình Java nhỏ có thể ghi nhận processor count lúc startup:

~~~java
public final class CpuVisibility {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        System.out.println(
                "availableProcessors="
                        + runtime.availableProcessors()
        );

        System.out.println(
                "java.version="
                        + System.getProperty("java.version")
        );

        System.out.println(
                "java.vm.name="
                        + System.getProperty("java.vm.name")
        );
    }
}
~~~

Ghi giá trị này vào startup log hoặc diagnostic endpoint có quyền truy cập phù hợp. Khi điều tra, so sánh với container limit và số replica thực tế.

Không cần log lặp lại ở mỗi request. Đây là thông tin cấu hình runtime, nên ghi ở startup và khi có thay đổi cấu hình liên quan.

## 10. Xem system settings và JVM flags

Trên HotSpot, có thể dùng các công cụ sau tùy JDK:

~~~text
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.info
jcmd <pid> VM.flags
~~~

-XshowSettings:system có thể hiển thị thông tin hệ thống/container nếu JDK build hỗ trợ. PrintFlagsFinal giúp kiểm tra các flags như UseContainerSupport và ActiveProcessorCount. jcmd cần chạy với quyền phù hợp và attach được vào JVM mục tiêu.

Trong container production, thực hiện kiểm tra trên đúng image và process. Output từ máy developer hoặc host shell không chứng minh JVM bên trong container nhìn thấy cùng số processor.

## 11. ActiveProcessorCount override

Một số HotSpot JDK hỗ trợ flag -XX:ActiveProcessorCount=N để chỉ định số processor JVM dùng cho các quyết định nội bộ liên quan đến parallelism.

Ví dụ:

~~~text
-XX:ActiveProcessorCount=2
~~~

Flag này hữu ích khi cần kiểm soát processor count mà JVM sử dụng, chẳng hạn môi trường cũ nhận diện container không đúng hoặc workload cần giá trị đã được đo và kiểm chứng.

Đây là override cho JVM, không thay đổi CPU quota của container và không cấp thêm CPU time. Nếu đặt 8 trong container chỉ có quota 2 CPU, JVM có thể tạo pool dựa trên 8 trong khi container vẫn chỉ có ngân sách CPU đã cấp.

Không dùng override để che giấu cấu hình container sai. Ghi rõ lý do, đo tải và kiểm tra lại sau khi thay đổi JDK hoặc deployment limits.

## 12. UseContainerSupport và giới hạn container

Trên các HotSpot JDK có hỗ trợ, UseContainerSupport điều khiển việc JVM nhận diện một số giới hạn container. Trên các bản hiện đại, tính năng này thường được bật mặc định, nhưng phải xác minh đúng vendor/build.

Nếu container support bị tắt hoặc không đọc được cgroup, JVM có thể nhìn thấy tài nguyên host nhiều hơn phần container được cấp. Khi đó, availableProcessors() và một số mặc định runtime có thể không phù hợp với giới hạn thực.

Nếu bật container support nhưng processor count vẫn bất ngờ, kiểm tra:

- JDK vendor và update level.
- Cgroup v1 hay v2.
- Container runtime và cách mount cgroup.
- CPU quota/period và cpuset thực tế.
- JVM flags override.
- Quyền đọc cgroup của process.

## 13. Processor count có thể là số nguyên trong khi CPU quota là phân số

CPU quota có thể tương đương 0,5; 1,5 hoặc 2,5 CPU. Runtime.availableProcessors() chỉ trả số nguyên, nên không thể biểu diễn chính xác mọi phần CPU time được cấp.

Cách JVM chuyển quota thành processor count phụ thuộc implementation và version. Không giả định mọi JDK đều làm tròn theo cùng một quy tắc.

Ví dụ container có quota 1,5 CPU nhưng JVM trả về 2. Điều này không có nghĩa container có thể chạy hai CPU đầy đủ liên tục; tổng ngân sách vẫn khoảng 1,5 CPU theo quota. Khi sizing pool, cần xét throttling và benchmark, không chỉ lấy số 2 làm capacity tuyệt đối.

## 14. Thời điểm pool đọc availableProcessors()

Một số pool hoặc thư viện đọc availableProcessors() khi khởi tạo và lưu kết quả. Nếu container CPU limit thay đổi sau đó, pool có thể không tự resize.

Các tình huống cần chú ý:

- JVM khởi động trước khi giới hạn CPU được áp dụng.
- Container orchestration thay đổi CPU limit.
- Runtime có thể cập nhật processor count nhưng thư viện chỉ đọc một lần.
- Pool được tạo trước khi application configuration hoàn tất.
- Framework khởi tạo common pool hoặc event loop trước khi custom settings được áp dụng.

Ghi nhận thời điểm tạo pool và cấu hình thực tế của nó. Đừng giả định một giá trị runtime thay đổi sẽ tự động cập nhật mọi executor.

## 15. ForkJoinPool common pool

ForkJoinPool.commonPool() là pool dùng chung trong JVM cho một số tác vụ fork/join và các API async mặc định. Parallel streams thường dùng common pool theo implementation Java phổ biến; CompletableFuture async methods cũng thường dùng common pool nếu không truyền executor riêng.

Parallelism mặc định của common pool thường được tính từ processor count, với target gần bằng availableProcessors() trừ một, và có mức tối thiểu theo contract/runtime. Có thể cấu hình bằng system property java.util.concurrent.ForkJoinPool.common.parallelism trước khi pool được khởi tạo.

Giá trị mặc định và hành vi chi tiết cần xác minh theo JDK. Không dùng common pool làm nơi chứa mọi loại blocking I/O.

## 16. CompletableFuture và common pool

Các method như supplyAsync() hoặc runAsync() không nhận executor thường dùng common pool trong điều kiện thông thường:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::compute);
~~~

Nếu compute() là CPU-bound, common pool có thể là lựa chọn hợp lý cho công việc ngắn và không blocking. Nếu compute() gọi JDBC, HTTP blocking hoặc chờ lock lâu, worker common pool có thể bị chiếm và làm chậm tác vụ không liên quan.

Với blocking operation, truyền executor có bounded worker count và queue rõ ràng:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                this::callBlockingDependency,
                blockingExecutor
        );
~~~

Executor riêng phải có capacity, rejection policy, timeout và shutdown lifecycle. Không thay common pool bằng một cached thread pool không giới hạn.

## 17. Parallel streams và processor count

Parallel streams thường dùng common ForkJoinPool để chia nhỏ công việc. Processor count ảnh hưởng parallelism mặc định, nhưng tốc độ thực tế còn phụ thuộc:

- Kích thước và cách chia spliterator.
- Cost mỗi phần tử.
- Allocation và GC.
- Memory bandwidth và cache locality.
- Lock/contention.
- Blocking bên trong pipeline.
- Các tác vụ khác dùng chung common pool.

Một stream nhỏ có thể chậm hơn khi chạy parallel vì overhead chia task và merge kết quả. Chỉ dùng parallel stream khi workload có thể chia độc lập và benchmark trên đúng CPU quota.

## 18. ThreadPoolExecutor không tự lấy worker count từ availableProcessors()

ThreadPoolExecutor nhận corePoolSize, maximumPoolSize, queue và rejection policy do ứng dụng cấu hình. Nó không tự thay đổi kích thước chỉ vì availableProcessors() thay đổi.

Ứng dụng thường dùng availableProcessors() làm đầu vào cho một công thức cấu hình:

~~~java
int processors =
        Runtime.getRuntime().availableProcessors();

int cpuWorkers = Math.max(1, processors);

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        cpuWorkers,
        cpuWorkers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

Đây là điểm bắt đầu cho CPU-bound worker, không phải công thức đúng cho mọi workload. Cần điều chỉnh bằng benchmark, queue wait, CPU throttling và service latency.

## 19. Sizing pool cho CPU-bound work

CPU-bound task chủ yếu tiêu thụ CPU thay vì chờ I/O. Một điểm bắt đầu phổ biến là worker count gần số processor khả dụng của JVM.

Một số workload có thể hưởng lợi từ N+1 để che một phần thời gian chờ ngắn hoặc scheduling overhead, nhưng thêm worker cũng có thể gây context switching và tranh chấp cache. Không có một công thức duy nhất đúng cho mọi CPU-bound operation.

Hãy đo:

- CPU utilization và throttled time.
- Throughput khi thay đổi worker count.
- p95/p99 execution time.
- Context switches và run queue.
- Allocation rate và GC pause.
- Queue wait và rejection.

Nếu container quota thấp, số worker lớn hơn CPU budget có thể làm task cùng runnable nhưng bị throttling, khiến latency tăng.

## 20. Sizing pool cho blocking I/O

Blocking I/O task có thể dành phần lớn thời gian chờ database, HTTP hoặc file system. Vì vậy, worker count có thể lớn hơn processor count, nhưng phải được giới hạn bởi downstream capacity và waiter budget.

Một công thức ước lượng thường dùng:

~~~text
threads ~= CPU cores x (1 + wait time / compute time)
~~~

Đây chỉ là heuristic để bắt đầu thử nghiệm. Nó không tính đầy đủ connection pool, queue, memory per task, deadline, burst và nhiều dependency cùng lúc.

Nếu mỗi worker chờ một connection database, tăng worker lên 500 trong khi pool có 30 connection chỉ tạo thêm waiter. Hãy dùng semaphore/bulkhead và bounded queue để giới hạn tổng in-flight work.

## 21. Tách CPU-bound và blocking I/O pool

Một CPU task dài có thể chiếm worker của blocking I/O; ngược lại, task I/O bị treo có thể chiếm worker dành cho CPU work.

Tách executor theo workload class giúp giới hạn failure domain:

| Pool | Mục tiêu sizing | Ví dụ |
|---|---|---|
| CPU-bound | Gần CPU budget, benchmark điều chỉnh | Nén, hash, parse nặng |
| Blocking I/O | Theo downstream capacity và waiter budget | JDBC, legacy HTTP client |
| Scheduled | Ít thread, task ngắn và không block | Timeout, periodic maintenance |
| Event loop | Theo library/runtime contract | Network I/O callbacks |

Mỗi pool cần queue bounded, rejection policy và shutdown behavior. Pool riêng không có nghĩa capacity vô hạn; tổng worker và pending task vẫn phải nằm trong process budget.

## 22. GC threads và processor count

Garbage collector có thể dùng số worker song song dựa trên processor count và cấu hình GC. GC threads cạnh tranh CPU với application workers, JIT compiler và các tác vụ runtime khác.

Nếu JVM nhận quá nhiều processor so với container quota, một số GC phase có thể tạo nhiều worker runnable rồi bị throttling. Nếu nhận quá ít, GC parallelism có thể thấp hơn mức có thể tận dụng.

Các flags như ParallelGCThreads và ConcGCThreads có thể ảnh hưởng số GC worker trong các collector tương ứng. Không chỉnh chúng độc lập với collector, JDK version và CPU quota; đo GC logs, pause, concurrent cycle và throttling trước khi thay đổi.

## 23. JIT compiler và các thread runtime khác

JVM còn có thread cho JIT compilation, service, reference processing, cleaner, signal handling và framework. Không phải toàn bộ CPU budget đều dành cho application executor.

Nếu cấu hình tổng worker application bằng đúng CPU quota rồi cộng thêm các pool khác, GC và runtime threads, tổng runnable threads có thể vượt khả năng CPU.

Cần đo toàn process thay vì chỉ đếm một executor. Khi CPU quota nhỏ, ưu tiên giới hạn pool application và tránh tạo nhiều pool có parallelism mặc định độc lập.

## 24. Event loop và thư viện dùng processor count

Một số network library dùng processor count để chọn số event-loop worker mặc định. Một số framework khác dùng nó để chọn scheduler parallelism hoặc worker count.

Mặc định phụ thuộc phiên bản thư viện và cấu hình. Không giả định tất cả library đều dùng cùng một công thức hoặc tự resize khi container limit đổi.

Trong hệ thống dùng Netty hoặc framework reactive, kiểm tra:

- Số event-loop threads thực tế.
- Số worker groups được tạo.
- Event loop có bị block bởi application code không.
- Số connection/stream trên mỗi event loop.
- Library property nào override default worker count.

Event loop nên chạy callback ngắn và không blocking. Không tăng event-loop count để bù cho blocking handler; hãy chuyển blocking work sang bounded worker executor.

## 25. Connection pool không nên sizing trực tiếp theo CPU count

Database connection pool và HTTP connection pool phục vụ giới hạn downstream, không phải chỉ giới hạn CPU parallelism.

Database pool cần xét:

- Database maximum connections.
- Tổng replica và pool khác của service.
- Connection dành cho migration, admin và monitoring.
- Query concurrency và transaction duration.
- Database CPU, lock contention và I/O capacity.

HTTP client cần xét protocol và multiplexing. HTTP/1.1 thường cần nhiều connection hơn cho nhiều request đồng thời; HTTP/2 có thể multiplex nhiều stream trên một connection nhưng vẫn có stream limit và server capacity.

Không đặt maximumPoolSize = availableProcessors() theo thói quen. Connection count quá lớn có thể làm database hoặc downstream quá tải.

## 26. Pool sizing phải tính trên toàn deployment

Một replica có thể có CPU quota 2 và database pool 20. Nếu autoscaling lên 10 replica, tổng pool capacity có thể là 200 connection.

Tính tổng:

~~~text
deployment connection budget
    = max pool size per replica x maximum replica count
      + other clients and operational reserve
~~~

Tương tự, tổng CPU request/limit và số worker tăng theo replica. Local quota không tự tạo global quota.

Khi autoscaling, đặt giới hạn pool per replica dựa trên maximum replica count hoặc dùng quota coordinator/downstream enforcement cho resource có giới hạn toàn cục.

## 27. Virtual threads không làm tăng CPU capacity

Virtual threads giúp tạo nhiều tác vụ blocking với chi phí thread thấp hơn trong nhiều trường hợp. Chúng không làm container có thêm CPU time và không giúp CPU-bound task chạy song song vượt quota.

Với virtual threads:

- Giới hạn concurrency tới database/HTTP bằng semaphore hoặc pool.
- Giới hạn số waiter và pending tasks.
- Giữ deadline/cancellation.
- Theo dõi pinned carrier threads theo JDK và code path.
- Không dùng số virtual threads làm thước đo CPU capacity.

Có thể có hàng nghìn virtual thread nhưng chỉ một số ít operation được phép dùng dependency cùng lúc. CPU quota vẫn quyết định tổng CPU time process nhận được.

## 28. Oversubscription và CPU throttling

Oversubscription xảy ra khi có nhiều thread runnable hơn khả năng CPU thực tế xử lý trong khoảng thời gian đó. Một mức oversubscription có thể hữu ích cho workload có I/O wait, nhưng quá nhiều CPU-bound worker thường làm tăng:

- Context switching.
- Run queue length.
- CPU cache misses.
- Lock contention.
- GC pressure từ task pending.
- Tail latency và thời gian hoàn tất.

Trong container có quota, quan sát throttled periods và throttled time. Nếu queue và latency tăng cùng CPU throttling, giảm worker hoặc admission có thể hiệu quả hơn tăng pool size.

## 29. CPU quota, Kubernetes requests và limits

Trong Kubernetes, CPU request và CPU limit có ý nghĩa khác nhau:

- CPU request dùng cho scheduling và có thể ảnh hưởng trọng số CPU khi node cạnh tranh.
- CPU limit thường được thực thi bằng quota/throttling trên Linux.
- CPU affinity/cpuset có thể phụ thuộc node policy, QoS class và CPU Manager configuration.

Container có request 500m và limit 2 CPU không đồng nghĩa JVM luôn chỉ nhìn thấy 0,5 processor hoặc luôn được chạy hai CPU đầy đủ. JVM nhận diện theo các giới hạn mà runtime/cgroup cung cấp; cần kiểm tra effective configuration.

Không dùng CPU request làm processor count nếu CPU limit và cgroup behavior mới là giới hạn thực thi. Khi không đặt CPU limit, process có thể nhìn thấy hoặc sử dụng CPU theo node/container policy, tùy môi trường.

## 30. Kiểm tra CPU throttling trong container

Trên Linux, cgroup cpu.stat thường có số liệu throttling như số period bị throttle và tổng thời gian throttled. Tên field có thể khác theo cgroup version/kernel.

Các chỉ số cần đối chiếu:

- CPU usage của container.
- CPU quota và period.
- CPU throttled periods.
- Throttled time.
- CPU pressure nếu hệ thống cung cấp PSI.
- Application worker count và runnable threads.
- Request latency và queue age.

CPU utilization trung bình có thể không cho thấy throttling theo burst. Một container có thể dùng hết quota sớm trong period rồi bị ngừng chạy phần còn lại của chu kỳ.

## 31. Processor count thay đổi không đồng nghĩa pool tự resize

Runtime.availableProcessors() có thể thay đổi trên một số JVM/environment, nhưng nhiều pool đọc giá trị khi khởi tạo và giữ parallelism cố định.

Nếu CPU limit thay đổi sau startup:

- Common pool có thể đã được khởi tạo với parallelism cũ.
- Executor do ứng dụng tạo có core/max size cố định.
- Netty/event-loop worker có thể đã được tạo.
- GC thread configuration có thể được xác định khi JVM khởi động.

Nếu cần thay đổi capacity động, dùng pool có cơ chế resize rõ ràng hoặc recreate pool có kiểm soát. Không thay executor đang có task active mà không quản lý drain, shutdown và ownership.

## 32. Ví dụ ghi nhận CPU visibility và pool configuration

~~~java
int processors = Runtime.getRuntime().availableProcessors();

int cpuWorkers = Math.max(1, processors);
int queueCapacity = 200;

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        cpuWorkers,
        cpuWorkers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy()
);

logger.info(
        "cpu visibility: availableProcessors={}, cpuPoolSize={}, queueCapacity={}",
        processors,
        cpuPool.getCorePoolSize(),
        queueCapacity
);
~~~

Ví dụ chỉ minh họa cách ghi nhận giá trị và tạo pool bounded. Production cần shutdown pool theo lifecycle, theo dõi active count/queue/rejection và benchmark worker count dưới đúng CPU quota.

Không log sensitive request data. Startup diagnostics nên cho biết processor count, pool size và JDK version để dễ so sánh giữa các replica.

## 33. Kiểm thử pool sizing trong đúng container

Benchmark trên laptop hoặc host không đại diện cho container production nếu CPU quota, cpuset, memory limit và replica count khác nhau.

Một kế hoạch kiểm thử nên:

1. Dùng đúng JDK image và vendor.
2. Đặt CPU request/limit và cpuset tương tự production.
3. Xác minh availableProcessors() từ trong JVM.
4. Ghi nhận common pool và executor sizes.
5. Chạy CPU-bound và blocking I/O workload riêng.
6. Tăng/giảm worker theo từng bước.
7. Đo throughput, p95/p99, queue wait và rejection.
8. Đo CPU throttling, GC và context switching.
9. Kiểm tra database/HTTP pool và downstream saturation.
10. Lặp lại ở mức replica tối đa và burst traffic.

Benchmark phải giữ các yếu tố khác ổn định để biết thay đổi worker count gây tác động gì.

## 34. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng số CPU host để sizing container | Pool quá lớn, CPU throttling | Kiểm tra processor count trong JVM |
| Coi CPU quota 1,5 là 2 core đầy đủ | Oversubscription | Đo throttling và benchmark |
| Tắt container support mà không kiểm tra | JVM có thể nhìn host capacity | Xác minh UseContainerSupport và cgroup |
| Override ActiveProcessorCount quá cao | Runtime tạo parallelism vượt quota | Chọn theo capacity thực và đo |
| Dùng availableProcessors làm CPU utilization | Quyết định scale sai | Theo dõi usage/throttling riêng |
| Mọi pool đều lấy cùng processor count | Tổng worker vượt ngân sách | Phân bổ budget giữa các pool |
| Connection pool bằng CPU count | Database/downstream quá tải hoặc thiếu connection | Sizing theo dependency capacity |
| Blocking I/O chạy trên common pool | Worker chung bị giữ, starvation | Executor blocking riêng có giới hạn |
| Tăng worker khi throttling cao | Latency và context switching tăng | Giảm concurrency hoặc điều chỉnh quota |
| Giả định pool tự resize | Parallelism vẫn giữ giá trị cũ | Quản lý resize/recreate có kiểm soát |
| Benchmark ngoài container | Kết quả không phản ánh production | Test đúng image và limits |
| Bỏ qua số replica | Tổng connection/worker vượt global budget | Tính tổng deployment capacity |

## 35. Quy trình xác định processor count và sizing pool

1. **Đo host:** ghi nhận logical CPU và cấu hình affinity.
2. **Đo container:** kiểm tra cpuset, CPU quota/period, shares/weight và throttling.
3. **Đo JVM:** ghi availableProcessors(), JDK vendor/version và container flags.
4. **Kiểm tra override:** xác định ActiveProcessorCount và UseContainerSupport.
5. **Lập bản đồ pool:** common pool, application executors, event loops, GC/JIT và connection pools.
6. **Phân loại workload:** CPU-bound, blocking I/O, scheduled, network callback.
7. **Đặt budget:** worker count, queue capacity, downstream concurrency và replica count.
8. **Benchmark:** chạy trong đúng container limits và workload distribution.
9. **Quan sát:** CPU throttling, queue wait, p95/p99, GC và downstream saturation.
10. **Điều chỉnh:** thay đổi một nhóm cấu hình mỗi lần và xác minh pool thực tế sau rollout.

## 36. Checklist review

- [ ] Đã phân biệt physical core, logical processor và JVM available processors.
- [ ] Đã kiểm tra cpuset/CPU affinity và CPU quota/period.
- [ ] Đã phân biệt quota với shares/weight.
- [ ] Đã xác minh cgroup v1/v2 và JDK container support.
- [ ] Đã ghi availableProcessors() từ process/container thực tế.
- [ ] Đã kiểm tra UseContainerSupport và ActiveProcessorCount.
- [ ] Không coi processor count là CPU utilization hoặc CPU time guarantee.
- [ ] Đã tính CPU quota phân số và khả năng throttling.
- [ ] Đã xác định pool nào đọc processor count lúc khởi tạo.
- [ ] Common pool và parallel streams không chạy blocking workload không kiểm soát.
- [ ] CPU-bound và blocking I/O có executor/budget riêng phù hợp.
- [ ] GC, JIT và event-loop threads nằm trong tổng CPU budget.
- [ ] Connection pool được sizing theo dependency, không theo CPU count máy móc.
- [ ] Đã tính worker/connection tổng theo maximum replica count.
- [ ] Virtual threads không được coi là thêm CPU capacity.
- [ ] Pool có bounded queue, rejection policy và lifecycle rõ.
- [ ] Benchmark chạy dưới đúng container CPU limits.
- [ ] Metrics có CPU throttling, pool active, queue age, rejection và latency.

JVM processor count là một tín hiệu cấu hình quan trọng nhưng chỉ là một phần của resource budget. Hãy phân biệt CPU affinity, quota và weight; xác minh giá trị JVM nhìn thấy trong đúng container; sau đó sizing từng pool theo loại workload và capacity của dependency. Common pool, executor, GC, event loop và connection pool cùng cạnh tranh tài nguyên process, nên cần đo tổng thể dưới CPU quota thực tế thay vì chỉ nhân số worker theo availableProcessors().

