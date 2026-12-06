# Số luồng, giới hạn hệ điều hành và khả năng tạo thêm luồng

## 1. Vì sao một JVM không thể tạo luồng vô hạn?

Java cho phép ứng dụng tạo nhiều thread, nhưng mỗi thread vẫn tiêu thụ tài nguyên của JVM, hệ điều hành và process. Với platform thread, JVM thường cần tạo một native thread tương ứng để scheduler của hệ điều hành quản lý. Native thread cần cấu trúc kernel, trạng thái CPU, stack và các tài nguyên runtime khác. Vì vậy, số platform thread tối đa luôn bị giới hạn.

Khi ứng dụng tạo thread quá nhanh hoặc giữ quá nhiều thread cùng lúc, việc tạo thread mới có thể thất bại. Ứng dụng có thể gặp OutOfMemoryError với thông báo unable to create native thread, lỗi tạo thread từ hệ điều hành hoặc không còn đủ bộ nhớ native để cấp stack.

Khả năng tạo thêm thread phụ thuộc đồng thời vào nhiều giới hạn:

- **Giới hạn của JVM:** cấu hình stack, native memory, số thread nội bộ và trạng thái runtime.
- **Giới hạn của process:** giới hạn tài nguyên, không gian địa chỉ và quota áp dụng cho process.
- **Giới hạn của hệ điều hành:** số task/thread, PID, kernel memory, stack và chính sách scheduler.
- **Giới hạn container/cgroup:** quota PID/task, memory limit và CPU limit.
- **Giới hạn của ứng dụng:** số thread cần thiết, thread pool, queue, blocking I/O và cách quản lý vòng đời.

Không có một con số thread tối đa áp dụng cho mọi ứng dụng Java. Hai process trên cùng máy có thể tạo được số thread rất khác nhau vì Xss, heap size, native memory, số thread hiện có, giới hạn người dùng, cgroup và tải thực tế khác nhau.

Mục tiêu vận hành không phải là tạo được nhiều thread nhất. Mục tiêu là duy trì đủ concurrency để đáp ứng throughput và latency, trong khi vẫn nằm trong ngân sách CPU, memory, OS task và các dependency phía sau.

## 2. Platform thread tiêu thụ những tài nguyên nào?

### 2.1. Native thread và trạng thái runtime

Khi gọi Thread.start() trên một platform thread, JVM yêu cầu runtime và hệ điều hành tạo luồng thực thi native. Chi tiết triển khai khác nhau theo JVM và OS, nhưng thường có các thành phần:

- Native thread handle và dữ liệu quản lý thread của hệ điều hành.
- Stack cho lời gọi method Java và native.
- Trạng thái register/context cần lưu khi scheduler chuyển thread.
- Thread-local runtime data, TLS và dữ liệu phục vụ JVM.
- Các cấu trúc đồng bộ, signal và thông tin scheduling.
- Tài nguyên phụ trợ mà thư viện native hoặc ứng dụng gắn với thread.

Thread đang WAITING hoặc BLOCKED vẫn tồn tại và tiếp tục chiếm các tài nguyên nền tảng của nó. Một thread không sử dụng CPU không có nghĩa thread đó miễn phí.

### 2.2. Stack của platform thread

Mỗi platform thread có stack riêng để lưu frame khi gọi method, biến local và trạng thái thực thi. Kích thước stack được điều khiển chủ yếu bằng Xss hoặc tùy chọn tương ứng của JVM.

Ví dụ:

```bash
java -Xss1m -jar app.jar
```

Xss1m yêu cầu stack size khoảng 1 MiB cho mỗi Java thread trên runtime hỗ trợ cách cấu hình này. Giá trị thực tế, cách reserve/commit và giới hạn tối thiểu phụ thuộc JVM, OS và kiến trúc.

Một phép ước lượng thô cho ngân sách stack là:

```text
stack budget ≈ platform thread count × configured stack size
```

Ví dụ, 800 platform thread với stack size 1 MiB tạo ra ngân sách stack danh nghĩa khoảng 800 MiB. Đây không phải dự báo RSS chính xác: một số vùng stack có thể chỉ được reserve trước và commit dần khi sử dụng; OS có guard page, alignment và overhead riêng. Tuy vậy, phép nhân này giúp nhận ra vì sao tăng thread count hoặc Xss có thể nhanh chóng làm cạn native address space hoặc memory budget.

### 2.3. Stack reservation khác heap allocation

Heap chứa object Java được quản lý bởi garbage collector. Thread stack là tài nguyên gắn với thread và không được GC thu hồi như object heap thông thường.

Vì vậy:

- Tăng Xmx không trực tiếp tăng ngân sách stack/native thread.
- Heap còn trống không bảo đảm OS tạo thêm native thread được.
- Process RSS có thể tăng do stack và native memory dù heap usage ổn định.
- Kết thúc thread giải phóng stack/tài nguyên liên quan theo cơ chế runtime và OS, nhưng không nhất thiết làm RSS giảm ngay tức thì.

Khi điều tra lỗi tạo thread, phải xem cả heap, native memory, process memory và giới hạn OS.

### 2.4. Thread nội bộ của JVM cũng dùng ngân sách

Số thread ứng dụng không phải tổng số thread của process. JVM còn có thể tạo:

- Garbage collector worker và concurrent GC thread.
- JIT compiler thread.
- Service, reference handler, finalizer hoặc cleaner-related thread tùy JDK.
- Signal dispatcher và thread quản lý runtime.
- ForkJoinPool common workers.
- Thread từ framework, driver, logging, monitoring và thư viện native.

Một process có 500 thread ứng dụng có thể có tổng số native thread cao hơn đáng kể. Hãy đo tổng số thread của process thay vì chỉ đếm số đối tượng Thread do code nghiệp vụ tạo.

## 3. Giới hạn số thread đến từ đâu?

### 3.1. Giới hạn hệ điều hành

Hệ điều hành quản lý thread như task có thể được scheduler thực thi. Số lượng tối đa phụ thuộc kiến trúc kernel, cấu hình, tài nguyên bộ nhớ và chính sách của hệ thống.

Trên Linux, các giới hạn thường cần kiểm tra gồm:

- RLIMIT_NPROC: giới hạn số process/task áp dụng cho user hoặc nhóm quyền tương ứng; trên Linux, thread cũng được tính vào quota task này.
- kernel.threads-max: giới hạn tổng số task/thread của hệ thống.
- kernel.pid_max: không gian ID PID/TID có thể được cấp.
- Kernel memory và các giới hạn nội bộ khác.
- Cgroup PID controller nếu process chạy trong container hoặc systemd slice.

Các giá trị này có thể khác nhau giữa host, container và user. Không nên giả định ulimit -u là giới hạn duy nhất.

### 3.2. Giới hạn của process và user

Process có thể chịu giới hạn về số file descriptor, memory map, address space, user task quota hoặc các tài nguyên khác. Không phải mọi giới hạn đều trực tiếp là giới hạn thread, nhưng chúng có thể làm thao tác tạo thread thất bại do thread cần stack, handle hoặc tài nguyên hệ thống.

Một service chạy dưới user riêng có thể có quota khác service chạy dưới user khác. Kiểm tra cấu hình của đúng user và đúng service manager, không chỉ shell hiện tại.

### 3.3. Container và cgroup

Trong môi trường container, giới hạn thường được đặt qua cgroup. Hai nhóm cần phân biệt:

- **PID controller:** giới hạn số task mà cgroup và các descendant có thể tạo; thread thường được tính là task.
- **Memory controller:** giới hạn bộ nhớ mà cgroup có thể sử dụng; stack/native allocation có thể góp phần làm vượt giới hạn.
- **CPU controller:** giới hạn thời gian CPU; nó không nhất thiết chặn việc tạo thread ngay lập tức nhưng có thể làm thread chờ lâu, backlog tăng và kéo dài lifetime của tài nguyên.

Một container có thể bị giới hạn pids.max dù host còn nhiều RAM và vẫn còn PID. Ngược lại, PID quota còn chỗ nhưng memory limit quá thấp khiến việc cấp stack/native memory thất bại.

### 3.4. Windows và các nền tảng khác

Trên Windows, việc tạo thread phụ thuộc virtual address space, commit limit, memory pressure, process/job-object limits và tài nguyên kernel. Không nên áp dụng các lệnh hoặc giới hạn Linux cho Windows.

Trên macOS và các Unix khác, giới hạn user process/task, stack, address space và kernel resource có tên cũng như cách cấu hình riêng.

Nguyên tắc chẩn đoán là tìm đúng lớp giới hạn của hệ điều hành đang chạy, đúng process, đúng user và đúng container. JVM không thể vượt qua một quota OS đã áp dụng.

## 4. Giới hạn của JVM và các tùy chọn stack

### 4.1. Xss và số platform thread

Giảm stack size có thể giảm ngân sách stack danh nghĩa trên mỗi platform thread, từ đó tăng số thread có thể tạo trong cùng một memory budget. Nhưng stack quá nhỏ có thể khiến method call sâu, recursion hoặc native call chain gây StackOverflowError.

Tăng stack size giúp một số workload cần stack sâu hoạt động được, nhưng làm tăng chi phí tiềm năng cho mỗi thread. Không nên giảm Xss chỉ để ép process tạo được nhiều thread hơn nếu chưa kiểm tra stack depth của ứng dụng và thư viện.

### 4.2. ThreadStackSize

HotSpot có tùy chọn XX:ThreadStackSize để cấu hình stack size theo đơn vị KB trong các môi trường hỗ trợ. Xss là cách phổ biến hơn khi cấu hình stack cho Java thread. Cách áp dụng cho thread được tạo bởi JVM hoặc native library có thể khác nhau; cần đọc flag thực tế của JDK đang chạy.

Có thể kiểm tra flags:

```bash
java -XX:+PrintFlagsFinal -version
```

Đừng mặc định giá trị stack mặc định giống nhau trên mọi JDK, OS, CPU và build. Nếu thay đổi, hãy ghi lại giá trị cũ, giá trị mới, test stack depth và kiểm tra thread creation capacity trên môi trường triển khai.

### 4.3. Heap max không phải native memory limit

Xmx giới hạn Java heap, không phải toàn bộ memory của process. Process còn cần metaspace, code cache, thread stacks, direct buffers, JNI allocations, GC structures và native libraries.

Một ngân sách process cần xét tổng thể:

```text
process memory ≈ Java heap
                + thread stacks
                + metaspace and code cache
                + direct/native buffers
                + JVM and library native memory
                + other mapped/resident regions
```

Đây là mô hình khái quát, không phải công thức cộng chính xác vì reserve/commit, shared mappings và RSS có cách tính riêng. Trong container, phải giữ headroom cho native memory và hệ điều hành thay vì cấp gần toàn bộ memory limit cho Xmx.

### 4.4. Native memory tracking

Trên HotSpot, có thể bật Native Memory Tracking (NMT) khi JVM khởi chạy:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Sau đó xem tổng quan:

```bash
jcmd <pid> VM.native_memory summary
```

NMT giúp phân loại một số nhóm native memory của JVM, ví dụ thread, class, code, GC và compiler. NMT có overhead và không theo dõi đầy đủ mọi allocation của thư viện native bên thứ ba. Kết quả cần được đối chiếu với RSS và số liệu cgroup/OS.

## 5. Vì sao tạo thread thất bại?

### 5.1. Hết quota task/PID

Nếu user hoặc cgroup đã chạm quota task, OS có thể từ chối tạo thread mới dù Java heap còn trống. Trên Linux, lỗi thường liên quan tới EAGAIN từ thao tác tạo pthread, nhưng nguyên nhân cụ thể có thể là quota hoặc tài nguyên hệ thống.

Dấu hiệu:

- Số thread process hoặc pids.current tiến sát pids.max.
- Các process khác trong cùng user/cgroup cũng gặp lỗi tạo task.
- JVM báo không tạo được native thread.
- Heap after-GC có thể vẫn ổn định.

### 5.2. Hết memory hoặc native address space

Thread mới cần stack và cấu trúc quản lý. Nếu memory/commit/address space không đủ, OS có thể từ chối cấp tài nguyên.

Dấu hiệu:

- RSS hoặc memory cgroup tiến sát giới hạn.
- Native memory tăng theo thread count.
- Heap usage không nhất thiết cao.
- VM.native_memory summary cho thấy nhóm Thread tăng nếu NMT được bật.
- Log OS/container có thể ghi nhận OOM hoặc memory pressure.

### 5.3. Thread leak hoặc tạo thread không kiểm soát

Thread leak xảy ra khi thread không kết thúc hoặc không được quản lý vòng đời, khiến số thread tồn tại tăng theo thời gian.

Nguyên nhân thường gặp:

- Mỗi request tạo một thread mới mà không có giới hạn concurrency.
- Tạo executor mới cho mỗi request hoặc mỗi tác vụ.
- Thread bị kẹt ở I/O, lock hoặc chờ vô hạn.
- Scheduled task hoặc worker không được shutdown.
- Thư viện tạo thread nền nhưng ứng dụng không đóng resource.
- Task queue không giới hạn khiến worker không xử lý kịp.
- Retry storm tạo thêm worker hoặc task đồng thời.

Số thread tăng liên tục là dấu hiệu cần điều tra, nhưng cần xác định thread nào, trạng thái nào và ai tạo chúng trước khi kết luận leak.

### 5.4. Phân biệt lỗi tạo thread với StackOverflowError

Hai lỗi có nguyên nhân khác nhau:

| Triệu chứng | Ý nghĩa |
|---|---|
| OutOfMemoryError: unable to create native thread | JVM không tạo thêm native thread do giới hạn tài nguyên hoặc quota |
| StackOverflowError | Một thread đã dùng hết stack của chính nó, thường do recursion hoặc call depth quá lớn |
| OutOfMemoryError: Java heap space | Không cấp phát được object trong Java heap |
| Container bị OOM-kill | Cgroup/host có thể chấm dứt process do vượt memory limit; JVM có thể không kịp ném Java exception |

Giảm Xss có thể làm số thread tối đa theo memory budget tăng, nhưng cũng làm tăng nguy cơ StackOverflowError. Tăng Xss có thể giảm nguy cơ stack overflow nhưng làm giảm khả năng tạo nhiều platform thread. Cần xử lý đúng nguyên nhân.

## 6. Thread count, active thread và concurrency không giống nhau

Một process có 1.000 thread không có nghĩa 1.000 thread đều đang làm việc hữu ích. Nên phân biệt:

- **Thread count:** số thread tồn tại trong process/JVM tại snapshot.
- **Active/runnable thread:** thread đang chạy hoặc sẵn sàng chạy theo cách JVM/OS biểu diễn.
- **Blocked thread:** thread đang chờ monitor hoặc tài nguyên đồng bộ.
- **Waiting/parked thread:** thread đang chờ condition, queue, timer hoặc signal.
- **Concurrent task count:** số tác vụ ứng dụng đang được xử lý đồng thời.
- **CPU parallelism:** số luồng có thể thực thi thật sự đồng thời trên các core được cấp.

Nhiều thread chờ I/O có thể làm thread count cao nhưng CPU thấp. Nhiều thread runnable trên số core nhỏ có thể gây context switch, cạnh tranh CPU và latency tăng.

Thread.State.RUNNABLE không phân biệt chắc chắn thread đang chạy trên core hay đang chờ scheduler. Cần xem CPU time, OS thread state và profiler để hiểu mức hoạt động thực tế.

## 7. Thread pool để kiểm soát số platform thread

### 7.1. Vì sao không tạo thread cho từng request?

Cách đơn giản nhưng nguy hiểm:

```java
void handle(Request request) {
    new Thread(() -> process(request)).start();
}
```

Nếu traffic tăng đột ngột, mỗi request tạo một native thread. Thread count, stack memory và context switching có thể tăng không kiểm soát. Khi OS từ chối tạo thread, request bắt đầu thất bại hàng loạt.

Thread pool tái sử dụng một nhóm worker có giới hạn. Tác vụ được đưa vào queue và worker xử lý theo năng lực đã cấu hình.

### 7.2. Fixed thread pool và giới hạn queue

Executors.newFixedThreadPool(n) giới hạn số worker nhưng dùng queue không giới hạn. Nếu producer liên tục nhanh hơn consumer, queue có thể tăng không giới hạn và giữ nhiều request/object trong heap.

Do đó, giới hạn thread mà không giới hạn queue vẫn có thể dẫn đến memory pressure và latency tăng.

### 7.3. Dùng ThreadPoolExecutor với queue có giới hạn

Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedWorkerPool {
    private final ThreadPoolExecutor executor =
        new ThreadPoolExecutor(
            8,
            16,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(200),
            new ThreadPoolExecutor.AbortPolicy()
        );

    public void submit(Runnable task) {
        executor.execute(task);
    }

    public void shutdown() {
        executor.shutdown();
    }
}
```

Ví dụ đặt core size 8, max size 16 và queue chứa tối đa 200 task. Đây chỉ là cấu hình minh họa, không phải con số khuyến nghị chung.

Khi cả worker và queue đều đầy, AbortPolicy ném RejectedExecutionException. Ứng dụng cần xử lý từ chối theo hợp đồng: trả lỗi phù hợp, retry có giới hạn, giảm tải hoặc áp dụng backpressure.

Các rejection policy khác có semantics riêng. CallerRunsPolicy có thể tạo backpressure bằng cách để thread submit chạy task, nhưng có thể làm latency của caller tăng và gây deadlock nếu dùng sai trong call chain.

### 7.4. Kích thước pool phụ thuộc loại workload

Với workload CPU-bound, số worker hữu ích thường gần số CPU được cấp, nhưng cần đo và tính đến GC, JIT, runtime thread và các tác vụ khác. Với workload I/O-bound, có thể cần nhiều tác vụ đồng thời hơn số core vì phần lớn thời gian chờ, nhưng giới hạn phải dựa trên latency, connection pool, remote service quota và memory budget.

Không dùng một công thức duy nhất cho mọi hệ thống. Đo throughput, queue wait, service time, CPU utilization, context switch, timeout và rejection rate để điều chỉnh.

### 7.5. Executor cần được quản lý vòng đời

Executor nên được tạo ở phạm vi service/application và đóng khi thành phần kết thúc, thay vì tạo một pool mới cho mỗi request.

Ví dụ đóng có chờ:

```java
executor.shutdown();
if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
```

Sau shutdownNow(), task đang chạy cần phản hồi interrupt để kết thúc. Không phải task nào cũng có thể dừng tức thì; code xử lý I/O và loop dài cần thiết kế cancellation rõ ràng.

## 8. Virtual thread thay đổi bài toán thread capacity như thế nào?

### 8.1. Virtual thread không tương đương platform thread

Từ Java 21, virtual thread là tính năng chính thức. Virtual thread là Java thread nhẹ do JVM quản lý, có thể được mount lên carrier platform thread để chạy. Nhiều virtual thread có thể dùng một nhóm carrier thread nhỏ hơn.

Khi virtual thread thực hiện thao tác blocking được JVM hỗ trợ để unmount, carrier thread có thể được giải phóng cho virtual thread khác. Điều này giúp xử lý workload có nhiều tác vụ chờ I/O mà không cần tạo một native thread cho mỗi tác vụ.

Virtual thread vẫn có stack/state logic riêng, nhưng không giữ một OS thread trong toàn bộ thời gian tồn tại. Cách lưu stack và mount/unmount là implementation detail của JDK.

### 8.2. Virtual thread không làm tài nguyên hệ thống vô hạn

Virtual thread giảm chi phí platform thread cho nhiều workload, nhưng không loại bỏ giới hạn của:

- CPU core và CPU quota.
- Heap chứa object/task state.
- Socket, file descriptor và connection pool.
- Remote service concurrency limit.
- Database connection và transaction capacity.
- Native call hoặc blocking operation không thể unmount trong một số trường hợp.
- Memory và scheduling overhead của số lượng virtual thread rất lớn.

Tạo hàng triệu virtual thread có thể khả thi trong một số workload, nhưng không có nghĩa tạo hàng triệu kết nối database hoặc chạy hàng triệu phép tính CPU cùng lúc là hợp lý.

### 8.3. Giới hạn concurrency ở dependency, không phải bằng pool platform thread

Với virtual thread, mô hình thường là tạo một virtual thread cho mỗi task có vòng đời độc lập, sau đó giới hạn tài nguyên khan hiếm bằng semaphore, connection pool hoặc bulkhead.

Ví dụ:

```java
import java.util.concurrent.Semaphore;

public final class RemoteService {
    private final Semaphore permits = new Semaphore(40);

    public String call(String request) throws InterruptedException {
        permits.acquire();
        try {
            return invokeRemote(request);
        } finally {
            permits.release();
        }
    }

    private String invokeRemote(String request) {
        // Thay bằng lời gọi HTTP/database thực tế.
        return "response";
    }
}
```

Semaphore giới hạn tối đa 40 lời gọi đồng thời đến dependency trong ví dụ. Giá trị thực tế cần dựa trên quota, latency và throughput của dependency. Nếu dùng virtual thread, các tác vụ vượt giới hạn có thể chờ permit mà không nhất thiết chiếm một platform thread trong suốt thời gian chờ.

### 8.4. CPU-bound task vẫn bị giới hạn bởi core

Virtual thread phù hợp nhất cho nhiều tác vụ blocking/I/O-bound. Với CPU-bound task, thêm virtual thread không tạo thêm năng lực tính toán. Hàng nghìn tác vụ CPU cạnh tranh trên vài core có thể làm scheduling overhead và latency tăng.

Dùng executor có parallelism phù hợp cho CPU work; dùng virtual thread để biểu diễn nhiều tác vụ chờ độc lập nếu kiến trúc phù hợp.

### 8.5. Pinning và native/blocking operations

Một số tình huống có thể giữ virtual thread gắn với carrier trong lúc blocking, tùy phiên bản JDK và loại thao tác. Synchronized/native interaction đã thay đổi theo các phiên bản JDK; không nên áp dụng một quy tắc pinning của JDK cũ cho mọi JDK mới.

Khi ứng dụng dùng virtual thread, kiểm tra tài liệu đúng phiên bản, JFR và thread dump virtual-thread-aware để tìm pinning hoặc carrier starvation. Không dùng synchronized hoặc native call một cách tùy tiện trong đoạn blocking dài mà không đo tác động.

## 9. Đo thread count bằng Java Management API

### 9.1. ThreadMXBean

Java cung cấp ThreadMXBean để quan sát số thread của JVM:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class ThreadMetrics {
    public static void print() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        System.out.printf(
            "live=%d, peak=%d, totalStarted=%d, daemon=%d%n",
            bean.getThreadCount(),
            bean.getPeakThreadCount(),
            bean.getTotalStartedThreadCount(),
            bean.getDaemonThreadCount()
        );
    }
}
```

Các chỉ số:

- getThreadCount(): số thread đang sống trong JVM tại thời điểm đọc.
- getPeakThreadCount(): số thread sống cao nhất kể từ khi JVM bắt đầu hoặc từ lần reset peak.
- getTotalStartedThreadCount(): tổng số thread đã được start trong JVM.
- getDaemonThreadCount(): số daemon thread đang sống.

Các số liệu là snapshot và có thể thay đổi ngay sau khi đọc. ThreadMXBean không nhất thiết bao gồm mọi native thread do thư viện native tạo mà JVM không quản lý như Java thread. Trên các JDK có virtual thread, API này chủ yếu phục vụ giám sát platform thread và không phải inventory đầy đủ của mọi virtual thread; hãy dùng công cụ virtual-thread-aware, JFR hoặc metric ứng dụng cho số virtual thread.

### 9.2. So sánh thread count theo thời gian

Một snapshot không đủ để xác định thread leak. Hãy thu thập định kỳ:

- Live thread count.
- Peak thread count.
- Total started thread count.
- Số thread theo tên hoặc nhóm.
- Thread state distribution.
- CPU time và stack trace khi cần.

Nếu total started tăng nhanh nhưng live count ổn định, ứng dụng có thể tạo và kết thúc thread liên tục. Nếu live count tăng đều, cần tìm nhóm thread không kết thúc hoặc executor được tạo lặp lại.

### 9.3. Thread name giúp điều tra

Dùng ThreadFactory đặt tên có cấu trúc:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();
    private final String prefix;

    public NamedThreadFactory(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(task, prefix + "-" + sequence.incrementAndGet());
    }
}
```

Tên như payment-worker-1 hoặc report-scheduler-2 giúp nhận diện nguồn tạo thread trong thread dump và monitoring. Không đặt tên chứa dữ liệu nhạy cảm hoặc request payload.

## 10. Chẩn đoán thread capacity bằng công cụ runtime và OS

### 10.1. Lấy thread dump

Trên HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Thread dump giúp xem:

- Tên và ID của thread.
- Trạng thái Java.
- Stack trace và call path.
- Monitor đang chờ hoặc đang giữ.
- Một số thông tin native thread và lock tùy runtime.

Đếm số thread theo tên và trạng thái. Nếu nhiều thread cùng chờ ở một dependency hoặc một lock, nguyên nhân có thể là bottleneck downstream chứ không chỉ là giới hạn OS.

### 10.2. Kiểm tra Linux

Các lệnh thường dùng:

```bash
# Số thread/task thuộc process
ps -o nlwp= -p <pid>

# Tổng thread trong process và trạng thái
grep -E 'Threads|VmRSS|VmSize' /proc/<pid>/status

# PID cgroup v2
cat /proc/<pid>/cgroup
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max

# Giới hạn user hiện tại trong shell
ulimit -u

# Giới hạn task toàn hệ thống
cat /proc/sys/kernel/threads-max
cat /proc/sys/kernel/pid_max
```

Trong cgroup v1, đường dẫn PID controller khác; với systemd/container runtime, cgroup có thể nằm ở một subdirectory. Xác định cgroup thực tế của process trước khi đọc file quota. ulimit -u trong shell không nhất thiết phản ánh cấu hình service đã được systemd áp dụng.

### 10.3. Kiểm tra Windows

Có thể xem số thread process bằng PowerShell:

```powershell
$process = Get-Process -Id <pid>
[pscustomobject]@{
    Id = $process.Id
    ProcessName = $process.ProcessName
    ThreadCount = $process.Threads.Count
    Handles = $process.Handles
    WorkingSet64 = $process.WorkingSet64
}
```

Thuộc tính Threads là tập thread snapshot của process; đếm số phần tử để có thread count. Kết hợp Event Viewer, Performance Monitor và thông tin Job Object/service configuration nếu process bị áp quota.

### 10.4. Đối chiếu với native memory

Nếu thread count tăng và RSS tăng, dùng NMT khi đã bật từ lúc JVM khởi chạy:

```bash
jcmd <pid> VM.native_memory summary
```

Theo dõi nhóm Thread và các nhóm khác. NMT không thay thế OS memory metrics; đối chiếu với RSS, cgroup memory và process limits.

### 10.5. JFR

JFR có thể ghi nhận các sự kiện liên quan thread lifecycle, park, monitor contention, CPU load và execution sample tùy JDK/configuration.

Bắt đầu recording:

```bash
jcmd <pid> JFR.start name=thread-capacity settings=profile duration=60s filename=thread-capacity.jfr
```

Xem tổng quan:

```bash
jfr summary thread-capacity.jfr
```

Có thể in event nếu recording chứa chúng:

```bash
jfr print --events jdk.ThreadStart,jdk.ThreadEnd,jdk.ThreadPark,jdk.JavaMonitorEnter thread-capacity.jfr
```

Tên event và cấu hình mặc định có thể khác theo JDK. JFR giúp tìm thread start/end dày, park và contention; thread dump và OS metrics vẫn cần thiết để hiểu quota hoặc tài nguyên native.

## 11. Thiết kế hệ thống để tránh cạn thread

### 11.1. Giới hạn concurrency và queue

Giới hạn số worker không đủ nếu queue vô hạn. Một hệ thống bền vững cần cân nhắc:

- Số worker tối đa.
- Queue capacity.
- Queue wait time và task deadline.
- Rejection policy.
- Backpressure tới producer.
- Timeout và cancellation.
- Giới hạn concurrency của database, HTTP client và remote service.

Queue càng lớn càng giữ nhiều task và request object lâu hơn, làm tăng heap live set và latency. Queue nên được sizing theo khả năng xử lý và SLA, không chỉ để tránh rejection.

### 11.2. Bulkhead cho dependency

Mỗi dependency có thể có giới hạn riêng. Dùng semaphore hoặc pool riêng để tránh một dịch vụ chậm chiếm hết worker của toàn ứng dụng.

Ví dụ, request tới database có thể được giới hạn bởi connection pool; request tới HTTP service khác có thể dùng semaphore riêng. Cần tránh tạo nhiều thread chờ permit mà không có timeout hoặc cancellation.

### 11.3. Timeout và cancellation

Một thread bị kẹt vô thời hạn vẫn chiếm stack và các tài nguyên khác. Mọi thao tác có thể chờ nên có timeout phù hợp:

- Socket/connect/read timeout.
- Database query timeout.
- Queue poll/take với deadline khi phù hợp.
- Lock acquisition timeout nếu semantics cho phép.
- Task deadline và cancellation propagation.

Interrupt là tín hiệu hợp tác. Code cần xử lý InterruptedException đúng cách, thường khôi phục interrupt status nếu không thể truyền exception lên caller.

### 11.4. Tránh tạo executor theo request

Executor và scheduler nên có lifecycle rõ ràng. Tạo pool theo từng request hoặc từng object tạm thời có thể làm số thread tăng nhanh hơn tốc độ task hoàn tất.

Tạo ở cấp ứng dụng/service, đặt tên worker, cấu hình queue/limit, export metrics và shutdown khi thành phần kết thúc.

### 11.5. ThreadLocal và vòng đời thread

ThreadLocal có thể giữ object trong thời gian sống của worker thread. Với pool thread sống lâu, giá trị ThreadLocal có thể tồn tại qua nhiều task nếu không được xóa đúng lúc.

Dùng remove() trong finally khi giá trị chỉ thuộc một task:

```java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
```

ThreadLocal retention thường là vấn đề heap/live set, nhưng cũng có thể làm tăng áp lực memory trong process nhiều thread. Virtual thread có vòng đời khác platform worker, song vẫn cần tránh giữ dữ liệu lớn lâu hơn cần thiết.

## 12. Quy trình điều tra lỗi không tạo được thread mới

Khi JVM báo không thể tạo native thread, thực hiện theo trình tự:

1. **Ghi nhận lỗi chính xác:** exception, timestamp, JVM version, PID và log OS/container gần thời điểm lỗi.
2. **Đo JVM thread count:** dùng ThreadMXBean, thread dump và metric hiện có.
3. **Phân nhóm thread:** theo tên, state và stack; tìm executor, scheduler hoặc thư viện tạo thread.
4. **Kiểm tra tốc độ tạo/kết thúc:** so sánh live count, peak count và total started.
5. **Kiểm tra stack budget:** ghi Xss, ThreadStackSize và ước lượng tổng platform thread.
6. **Kiểm tra OS quota:** Linux RLIMIT_NPROC, threads-max, pid_max, cgroup pids.current/pids.max; hoặc giới hạn tương ứng trên OS khác.
7. **Kiểm tra memory:** heap, RSS, cgroup memory, NMT Thread/native categories, address space và commit.
8. **Kiểm tra thread behavior:** thread có block, park, deadlock hoặc chờ I/O vô hạn không?
9. **Kiểm tra queue và dependency:** producer có nhanh hơn consumer? Remote service hoặc connection pool có bị nghẽn?
10. **Sửa nguyên nhân và xác minh:** giới hạn concurrency, queue, timeout, lifecycle hoặc cấu hình stack; chạy lại cùng workload và theo dõi.

Không chỉ tăng Xmx hoặc giảm Xss để làm lỗi biến mất. Cần xác định giới hạn nào đã chạm và vì sao ứng dụng cần số thread đó.

## 13. Cách chọn mô hình concurrency

| Loại công việc | Mô hình thường phù hợp | Giới hạn cần quản lý |
|---|---|---|
| CPU-bound, tác vụ ngắn | Pool platform thread có parallelism giới hạn | CPU core/quota, queue |
| Blocking I/O nhiều tác vụ độc lập | Virtual thread hoặc async I/O | Connection, remote quota, heap/task state |
| Tác vụ nền định kỳ | Scheduled executor có kích thước phù hợp | Số scheduler, thời gian chạy, overlap |
| Xử lý batch | Bounded worker pool và bounded queue | Queue capacity, batch size, backpressure |
| Tác vụ cần thứ tự tuần tự | Single-thread executor hoặc serial executor | Queue size, task deadline |
| Native library không thread-safe | Pool giới hạn hoặc serialization theo API | Giới hạn thư viện và lock |

Đây là điểm bắt đầu, không phải công thức cứng. Chọn mô hình theo semantics, blocking behavior, CPU budget, memory, dependency capacity và yêu cầu latency.

## 14. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| Heap còn trống thì luôn tạo thêm thread được | Thread cần stack và native/OS resource; quota có thể đã cạn |
| Thread đang WAITING không tiêu thụ tài nguyên | Nó vẫn giữ stack, native thread và các reference liên quan |
| Xmx quyết định số thread tối đa | Số thread còn phụ thuộc stack, native memory và OS limits |
| Giảm Xss luôn là cách tốt để tăng thread count | Stack nhỏ làm tăng nguy cơ StackOverflowError |
| Fixed thread pool bảo vệ toàn bộ memory | newFixedThreadPool có queue không giới hạn; queue có thể giữ nhiều object |
| Virtual thread làm concurrency vô hạn | CPU, heap, socket, database và remote quota vẫn hữu hạn |
| RUNNABLE nghĩa là thread đang dùng CPU | Thread có thể đang chờ scheduler; cần đo CPU time/OS state |
| Số Java thread bằng số OS thread | Virtual thread có thể mount/unmount trên carrier platform thread |
| Tăng thread pool luôn tăng throughput | Quá nhiều worker có thể tăng context switch, contention và downstream overload |
| Thread count ổn định chứng minh không có vấn đề | Thread churn có thể cao dù live count không tăng; cần xem total started và start/end rate |

## 15. Ghi nhớ

Số platform thread mà JVM có thể tạo phụ thuộc đồng thời vào stack size, native memory, process/user quota, giới hạn task của OS, cgroup PID/memory và các thread runtime đã tồn tại. Heap còn trống không bảo đảm có thể tạo thêm native thread. Thread đang chờ vẫn giữ tài nguyên; một process cũng có nhiều thread nội bộ ngoài worker do ứng dụng tạo.

Hãy kiểm soát concurrency bằng executor có giới hạn, queue hữu hạn, rejection/backpressure, timeout và lifecycle rõ ràng. Với workload blocking nhiều tác vụ độc lập, virtual thread có thể giảm chi phí platform thread, nhưng vẫn phải giới hạn CPU, connection, file descriptor và remote dependency.

Khi điều tra, kết hợp ThreadMXBean, thread dump, JFR, NMT và số liệu hệ điều hành/container. Phân biệt lỗi không tạo được native thread với StackOverflowError, heap exhaustion và container OOM-kill. Chỉ thay đổi Xss, pool size hoặc quota sau khi đã xác định đúng giới hạn và đo lại dưới workload đại diện.
