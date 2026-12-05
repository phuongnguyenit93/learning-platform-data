# Đo thread count, trạng thái thread và deadlock

## Vì sao phải quan sát thread?

Thread là đơn vị thực thi của JVM. Một ứng dụng có thể có thread phục vụ HTTP request, gọi database, xử lý message, chạy scheduler, thực hiện background job và vận hành chính JVM. Khi thread bị block quá lâu, chờ lock, chờ connection hoặc bị tạo quá nhiều, request latency tăng dù CPU có thể vẫn thấp.

Quan sát thread giúp trả lời các câu hỏi:

- Có bao nhiêu platform thread đang sống và số lượng đang tăng hay ổn định?
- Thread thuộc pool nào đang hoạt động, chờ, block hoặc đã kết thúc?
- Thread có đang chờ monitor, lock, condition, queue hay I/O không?
- Có chu trình deadlock thật sự hay chỉ là pool starvation, overload hoặc một dependency chậm?
- Số thread của JVM có phù hợp với số native thread mà OS/container đang quản lý không?

Không thể kết luận hệ thống khỏe chỉ từ một con số thread count. Cần kết hợp count, state, stack trace, CPU time, queue/pool metrics, request latency và giới hạn PID của container.

## 1. Các loại thread trong JVM

### 1.1. Platform thread

Platform thread thường ánh xạ tới một native OS thread. Các thread do web server, executor, JDBC driver, scheduler và JVM tạo ra có thể chiếm native stack, thread-local state, kernel scheduling resource và PID slot.

Tạo quá nhiều platform thread có thể gây:

- Tăng native memory do stack và cấu trúc quản lý thread.
- Tăng context switching và scheduler overhead.
- Chạm giới hạn PID/thread của OS hoặc container.
- Làm startup/shutdown chậm và tăng số thread cần quản lý khi chẩn đoán.

### 1.2. Virtual thread

Virtual thread là thread nhẹ do JVM quản lý, được scheduler ánh xạ lên một nhóm carrier platform thread. Số virtual thread có thể lớn hơn nhiều số carrier thread. Virtual thread không tạo một native OS thread riêng cho mỗi virtual thread.

Vì vậy cần phân biệt:

- Platform thread count: số Java platform thread đang sống.
- Virtual thread count: số virtual thread đang sống hoặc được tạo trong một khoảng thời gian.
- Carrier/platform worker count: số thread thực sự chạy virtual thread tại thời điểm quan sát.
- OS thread count: số native thread process đang giữ.

ThreadMXBean.getThreadCount() và các counter chuẩn của ThreadMXBean chủ yếu phản ánh platform threads; không dùng chúng làm tổng số virtual thread của ứng dụng. Với virtual thread, dùng JFR events, công cụ dump hỗ trợ virtual threads và metrics riêng ở framework/runtime phù hợp với JDK đang chạy.

### 1.3. Daemon và non-daemon

Daemon thread không giữ JVM sống khi không còn non-daemon thread. Non-daemon thread có thể khiến shutdown bị trì hoãn nếu không dừng đúng cách.

Theo dõi daemon count có ích khi kiểm tra scheduler hoặc library thread, nhưng daemon không có nghĩa là an toàn để leak. Daemon thread vẫn tiêu thụ native resource và có thể giữ object, socket hoặc classloader.

### 1.4. Thread do JVM và thư viện tạo

Thread count không chỉ gồm thread do ứng dụng tạo. JVM có GC worker, JIT compiler, service thread, signal dispatcher và các thread nội bộ khác. Native library, driver, agent hoặc framework cũng có thể tạo thread.

Khi thread count tăng, phải xác định nhóm thread bằng tên, stack trace và nguồn tạo; không quy toàn bộ mức tăng cho executor của ứng dụng.

## 2. Đo thread count bằng ThreadMXBean

java.lang.management.ThreadMXBean cung cấp số liệu quản lý platform thread của JVM hiện tại. Lấy bean qua ManagementFactory:

    import java.lang.management.ManagementFactory;
    import java.lang.management.ThreadMXBean;

    ThreadMXBean threads = ManagementFactory.getThreadMXBean();

    int live = threads.getThreadCount();
    int daemon = threads.getDaemonThreadCount();
    int peak = threads.getPeakThreadCount();
    long started = threads.getTotalStartedThreadCount();

Các giá trị quan trọng:

| API | Ý nghĩa | Cách dùng |
|---|---|---|
| getThreadCount() | Số platform thread đang sống | Gauge hiện tại |
| getPeakThreadCount() | Số platform thread sống cao nhất kể từ JVM start hoặc lần reset peak | Phát hiện burst thread |
| getTotalStartedThreadCount() | Tổng platform thread đã được tạo từ khi JVM start | Tính tốc độ tạo thread |
| getDaemonThreadCount() | Số platform daemon thread đang sống | Phân tích thread nền |
| getAllThreadIds() | ID của platform thread đang sống | Lấy snapshot ID để điều tra |

getTotalStartedThreadCount() là counter tăng dần, không phải số thread đang sống. Nếu counter tăng liên tục trong khi getThreadCount() ổn định, ứng dụng có thể đang tạo và hủy thread liên tục.

### 2.1. Tính tốc độ tạo thread

Lấy hai mẫu counter cách nhau một khoảng thời gian:

    startedPerSecond =
            (startedNow - startedBefore) / elapsedSeconds

Ví dụ tổng số thread đã tạo tăng 600 trong 60 giây thì tốc độ trung bình là 10 platform thread/giây. Nếu thread count hiện tại không tăng, có thể ứng dụng đang churn thread thay vì leak thread sống.

Không dùng counter này một mình để kết luận leak. Kết hợp số thread sống, peak, tên thread và lifecycle của executor.

### 2.2. Kiểm tra khả năng đo CPU time

ThreadMXBean có thể cung cấp CPU time theo thread nếu JVM hỗ trợ và tính năng được bật:

    if (threads.isThreadCpuTimeSupported()) {
        if (!threads.isThreadCpuTimeEnabled()) {
            threads.setThreadCpuTimeEnabled(true);
        }
        long[] ids = threads.getAllThreadIds();
        for (long id : ids) {
            long cpuNanos = threads.getThreadCpuTime(id);
            // -1 có thể nghĩa là thread không còn tồn tại hoặc không đo được.
        }
    }

CPU time giúp phân biệt thread đang thực thi nhiều CPU với thread chủ yếu chờ. Cần kiểm tra quyền và khả năng hỗ trợ của JVM; việc bật đo có thể có overhead. Lấy mẫu định kỳ và so sánh delta CPU time, không diễn giải một giá trị tích lũy như CPU utilization tức thời.

### 2.3. Đặt giới hạn và baseline

Không có một thread count chuẩn cho mọi JVM. Baseline phụ thuộc:

- Số CPU/container quota và loại workload.
- Số worker của web server và executor.
- JDBC/HTTP client pool, scheduler và message consumer.
- Thread stack size và memory limit.
- Số virtual thread, carrier thread và native library.

Đặt cảnh báo theo baseline của service và giới hạn PID/container. Ví dụ cảnh báo khi platform thread count tăng nhanh hơn baseline, đạt tỷ lệ cao của ngân sách thread hoặc tăng liên tục sau mỗi deployment. Ngưỡng cụ thể phải được đo trong load test.

## 3. Đọc trạng thái thread

Java định nghĩa sáu trạng thái trong Thread.State. Đây là trạng thái logic của JVM, không phải bản sao trực tiếp trạng thái scheduler của hệ điều hành.

| State | Ý nghĩa | Dấu hiệu cần xem |
|---|---|---|
| NEW | Thread đã được tạo nhưng chưa start | Thường không xuất hiện trong live-thread snapshot |
| RUNNABLE | Đang chạy hoặc sẵn sàng chạy trong JVM | CPU time, stack frame và OS scheduling |
| BLOCKED | Đang chờ monitor lock để vào hoặc tái vào synchronized block/method | Lock name, owner và stack trace |
| WAITING | Chờ vô thời hạn một thread/action khác | Object.wait, Thread.join, LockSupport.park hoặc lock/condition |
| TIMED_WAITING | Chờ có thời hạn | Thread.sleep, timed wait/join/park |
| TERMINATED | Đã kết thúc | Không còn là live thread |

### 3.1. RUNNABLE không đồng nghĩa đang dùng CPU

RUNNABLE gồm thread đang thực sự chạy và thread sẵn sàng chạy nhưng đang chờ CPU. Một số thao tác native hoặc I/O có thể vẫn được hiển thị RUNNABLE dù thread không tiêu thụ CPU đáng kể.

Để xác định CPU-bound thread, lấy CPU time theo thread ở hai thời điểm và tính delta. Kết hợp process CPU, container CPU throttling và stack trace. Một thread RUNNABLE trong một snapshot đơn lẻ chưa đủ để kết luận có vòng lặp nóng.

### 3.2. BLOCKED thường liên quan monitor lock

BLOCKED có nghĩa thread đang chờ vào một intrinsic monitor được bảo vệ bởi synchronized. ThreadInfo có thể cho biết lock name và thread đang sở hữu lock.

Nếu nhiều thread BLOCKED trên cùng lock, tìm owner thread và đoạn synchronized tương ứng. Owner có thể đang chạy CPU, chờ I/O trong synchronized block hoặc chờ một resource khác. Việc giữ monitor qua network/database call làm vùng critical section kéo dài và tăng contention.

### 3.3. WAITING có thể bình thường

Worker của ThreadPoolExecutor thường WAITING hoặc TIMED_WAITING khi queue rỗng và đang đợi task. Thread chờ condition, latch hoặc Future cũng có thể ở WAITING.

WAITING trở thành dấu hiệu đáng điều tra khi:

- Request đang giữ tài nguyên quan trọng trong lúc chờ.
- Wait duration vượt latency budget.
- Nhiều thread cùng chờ một lock/condition mà không có tiến triển.
- Thread không quay lại RUNNABLE dù điều kiện đánh thức đã xảy ra.
- Queue hoặc in-flight work tăng trong khi worker không xử lý được task.

### 3.4. TIMED_WAITING và sleep

TIMED_WAITING có thể là sleep/backoff có chủ đích, timed queue poll hoặc timed lock acquire. Nhiều thread ngủ trong retry backoff có thể là bình thường, nhưng nếu giữ connection/permit trong lúc ngủ thì capacity vẫn bị chiếm.

Không alert chỉ vì TIMED_WAITING count cao. Xem stack trace để biết thread đang sleep, park, wait hay đang chờ timeout của API cụ thể.

## 4. Lấy ThreadInfo và stack trace

ThreadMXBean cung cấp ThreadInfo cho thread ID. Dùng snapshot ID rồi lấy thông tin:

    long[] ids = threads.getAllThreadIds();
    ThreadInfo[] infos = threads.getThreadInfo(ids, 100);

Độ sâu stack 100 frame ở đây chỉ là ví dụ. Chọn maxDepth phù hợp để giảm dữ liệu. Thread có thể kết thúc giữa lúc lấy ID và lấy ThreadInfo; phần tử tương ứng có thể null.

Thông tin hữu ích trong ThreadInfo:

| Field/API | Ý nghĩa |
|---|---|
| getThreadName() | Tên thread |
| getThreadState() | State tại snapshot |
| getBlockedTime() | Thời gian tích lũy ở BLOCKED nếu monitor contention monitoring được hỗ trợ/bật |
| getBlockedCount() | Số lần vào trạng thái BLOCKED |
| getWaitedTime() | Thời gian tích lũy WAITING/TIMED_WAITING nếu wait monitoring được hỗ trợ/bật |
| getWaitedCount() | Số lần wait |
| getLockName() | Monitor hoặc synchronizer đang chờ |
| getLockOwnerName()/getLockOwnerId() | Thread đang sở hữu lock nếu có |
| getStackTrace() | Stack trace tại thời điểm chụp |

Blocked/waited time là số liệu tích lũy theo thread và có thể trả về -1 nếu không khả dụng. Bật contention monitoring có thể thêm overhead; chỉ bật khi cần và kiểm tra hỗ trợ của JVM.

Có thể kiểm tra và bật contention monitoring khi cần đo blocked/waited time:

    if (threads.isThreadContentionMonitoringSupported()
            && !threads.isThreadContentionMonitoringEnabled()) {
        threads.setThreadContentionMonitoringEnabled(true);
    }

Đây là thao tác cấu hình chẩn đoán, không nên bật/tắt liên tục trong mỗi request hoặc metrics scrape. Ghi nhận thời điểm bật để hiểu các counter có thể bắt đầu từ mốc nào.

### 4.1. Đặt tên thread có cấu trúc

Đặt tên worker theo service và pool, ví dụ:

    orders-http-1
    orders-db-3
    report-export-2
    cache-refresh-1

Tên ổn định giúp nhóm thread dump và phân biệt pool. Tránh đưa request ID, user ID hoặc giá trị động vào tên thread vì khó quan sát và có thể làm tăng cardinality trong dashboard.

### 4.2. Đếm state theo nhóm

Có thể nhóm ThreadInfo theo Thread.State:

    Map<Thread.State, Long> counts = Arrays.stream(infos)
            .filter(Objects::nonNull)
            .collect(Collectors.groupingBy(
                    ThreadInfo::getThreadState,
                    Collectors.counting()));

Đây là snapshot tại một thời điểm. Thread có thể đổi state ngay sau khi lấy mẫu; không cộng các state count của nhiều snapshot như thể đó là số thread duy nhất.

### 4.3. Không thu stack trace ở mỗi metrics scrape

ThreadInfo và stack trace tốn công hơn việc đọc một gauge. Metrics scrape nên đọc count/state aggregate đã lấy mẫu với tần suất hợp lý. Chỉ lấy full stack dump khi có alert hoặc điều tra; giới hạn tần suất và lưu giữ có kiểm soát vì dump có thể lớn.

### 4.4. Thread name không phải định danh vĩnh viễn

Thread ID chỉ duy nhất trong vòng đời JVM theo contract hiện tại, nhưng có thể được tái sử dụng sau khi thread kết thúc. Không dùng ID làm identity xuyên restart. Gắn timestamp, process start time và instance ID vào dữ liệu điều tra.

## 5. Phát hiện deadlock bằng ThreadMXBean

Deadlock là chu trình chờ tài nguyên mà mỗi thread trong chu trình đang giữ một lock/resource và chờ resource do thread khác giữ. Không thread nào trong chu trình có thể tiến triển nếu không có can thiệp bên ngoài.

### 5.1. Monitor deadlock và ownable synchronizer deadlock

Hai API thường dùng:

- findMonitorDeadlockedThreads(): tìm chu trình deadlock liên quan intrinsic object monitor, thường là synchronized.
- findDeadlockedThreads(): tìm deadlock trên monitor và ownable synchronizer như ReentrantLock.

Nếu JVM không hỗ trợ loại usage cần thiết, API có thể ném UnsupportedOperationException. Kiểm tra isObjectMonitorUsageSupported() và isSynchronizerUsageSupported() trước khi phụ thuộc vào chi tiết monitor/synchronizer.

### 5.2. Ví dụ phát hiện và ghi thông tin thread

    long[] deadlockedIds = threads.findDeadlockedThreads();
    if (deadlockedIds != null && deadlockedIds.length > 0) {
        ThreadInfo[] deadlocked =
                threads.getThreadInfo(deadlockedIds, true, true);
        for (ThreadInfo info : deadlocked) {
            if (info == null) {
                continue;
            }
            log.error("Deadlocked thread: name={}, id={}, state={}, lock={}, owner={}",
                    info.getThreadName(),
                    info.getThreadId(),
                    info.getThreadState(),
                    info.getLockName(),
                    info.getLockOwnerName());
            for (StackTraceElement frame : info.getStackTrace()) {
                log.error("  at {}", frame);
            }
        }
    }

findDeadlockedThreads() trả null khi không tìm thấy deadlock; khi có, trả thread ID trong chu trình. Ghi snapshot và alert một lần cho incident, tránh log lặp stack trace ở mỗi lần poll.

### 5.3. Khi nào dùng findMonitorDeadlockedThreads?

API monitor-only hữu ích khi cần tập trung vào synchronized monitor hoặc môi trường/tooling chỉ hỗ trợ monitor usage. Để phát hiện cả ReentrantLock và ownable synchronizer, ưu tiên findDeadlockedThreads() nếu JVM hỗ trợ.

### 5.4. Deadlock detector không phát hiện mọi kiểu đình trệ

ThreadMXBean tìm chu trình deadlock trên monitor và ownable synchronizer được JVM nhận diện. Nó không tự phát hiện:

- Thread-starvation deadlock do mọi worker của executor đang chờ task con trong cùng pool.
- Pool exhaustion khi mọi connection đã bị mượn nhưng không có chu trình lock.
- Semaphore permit bị giữ hoặc không được release nếu không hình thành chu trình lock mà detector hiểu.
- Distributed deadlock giữa nhiều process/service.
- Livelock, retry storm hoặc thread starvation do scheduler.

Vì vậy, kết quả "không có deadlock" không chứng minh ứng dụng không bị treo. Phải kiểm tra queue, permit, connection pool, Future dependency và tiến triển của request.

## 6. Thu thập thread dump và JFR

### 6.1. Thread dump bằng jcmd

Khi cần điều tra process đang chạy, dùng jcmd với PID của JVM:

    jcmd <pid> Thread.print -l

Tùy JDK và môi trường, jstack -l <pid> cũng có thể tạo thread dump. Chạy trên đúng process/container và lưu kèm timestamp, hostname/instance, PID, JVM version, deployment version và symptom.

Thread dump thường cho biết:

- Tên, ID, priority và state của thread.
- Stack trace tại thời điểm dump.
- Monitor/synchronizer đang chờ và lock owner khi JVM/tooling cung cấp.
- Thread nào đang BLOCKED hoặc WAITING.
- Deadlock cycle mà JVM nhận diện được.

Không gửi thread dump lên hệ thống log công khai nếu stack trace có thể chứa tên class, SQL, URL nội bộ hoặc dữ liệu nhạy cảm. Giới hạn quyền truy cập và retention.

### 6.2. So sánh nhiều thread dump

Một snapshot chỉ cho biết thread đang ở đâu tại một thời điểm. Chụp thêm snapshot sau vài giây có thể phân biệt:

- Thread đang tiến triển qua các stack frame.
- Thread liên tục đứng ở cùng một lock hoặc cùng một lời gọi.
- Worker thay đổi task bình thường.
- Một nhóm thread bị kẹt tại cùng dependency.

Nếu nhiều dump liên tiếp cho thấy cùng thread ID, cùng stack và cùng lock owner, đó là dấu hiệu mạnh của wait kéo dài. Nhưng một stack lặp lại vẫn có thể là polling hoặc wait có chủ đích; đối chiếu request deadline và pool metrics.

### 6.3. Đọc chu trình lock trong dump

Khi thấy deadlock, ghi lại từng thread trong cycle:

| Thread | Đang giữ | Đang chờ | Owner |
|---|---|---|---|
| orders-1 | lock A | lock B | orders-2 |
| orders-2 | lock B | lock A | orders-1 |

Tìm hai code path lấy lock theo thứ tự ngược nhau. Kiểm tra synchronized block, ReentrantLock, callback và đoạn code gọi dependency khi vẫn giữ lock. Sửa thứ tự acquire hoặc rút ngắn critical section; restart chỉ giải phóng trạng thái hiện tại, không sửa nguyên nhân.

### 6.4. Dùng Java Flight Recorder

JFR cung cấp sự kiện runtime có timestamp và duration để điều tra thread lifecycle, monitor contention, thread park, CPU sample và một số sự kiện virtual thread tùy JDK. Ví dụ bắt đầu recording bằng jcmd:

    jcmd <pid> JFR.start name=thread-investigation settings=profile duration=120s filename=thread-investigation.jfr

Tên command, event và khả năng ghi virtual thread phụ thuộc JDK release. Kiểm tra jcmd <pid> JFR.check và metadata/event list của JDK đang chạy. Dùng recording ngắn, có chủ đích và kiểm soát kích thước file.

### 6.5. Các event đáng quan sát

- ThreadStart và ThreadEnd để thấy thread churn.
- JavaMonitorEnter để xem monitor contention.
- JavaMonitorWait để xem wait duration.
- ThreadPark để xem thread park trên synchronizer/condition.
- Execution samples để xem stack CPU.
- VirtualThreadStart, VirtualThreadEnd và VirtualThreadPinned khi JDK cung cấp.

JFR là dữ liệu theo thời gian, giúp trả lời điều gì xảy ra trước khi thread bị kẹt. Thread dump là snapshot, hữu ích để xem thread đang ở đâu ngay lúc này. Hai nguồn bổ sung cho nhau.

## 7. Đối chiếu thread JVM với OS và container

### 7.1. Vì sao hai thread count có thể khác nhau?

ThreadMXBean phản ánh platform Java thread mà JVM quản lý. OS process thread count phản ánh native thread của process, gồm cả thread JVM nội bộ và native library. Virtual thread không ánh xạ một-một thành native thread.

Vì vậy:

- OS thread count cao hơn ThreadMXBean count có thể đến từ JVM/native thread không được biểu diễn như Java platform thread.
- Virtual thread count cao không nhất thiết làm OS thread count tăng tương ứng.
- Thread count ổn định không loại trừ việc container gần chạm PID limit do process khác hoặc thread ngoài JVM cùng dùng cgroup.

### 7.2. Kiểm tra Linux process thread count

Trên Linux, có thể kiểm tra số thread của process:

    grep '^Threads:' /proc/<pid>/status
    ps -L -p <pid>

Đếm task trong cgroup v2 bằng pids controller:

    cat /sys/fs/cgroup/pids.current
    cat /sys/fs/cgroup/pids.max

Đường dẫn cgroup thực tế phụ thuộc container runtime và cách mount cgroup. pids.current là số task hiện tại trong cgroup; pids.max là giới hạn. Khi gần chạm giới hạn, việc tạo native thread mới có thể thất bại dù heap còn đủ.

### 7.3. Triệu chứng chạm PID/thread limit

Ứng dụng có thể gặp lỗi tạo thread như OutOfMemoryError: unable to create native thread. Điều tra đồng thời:

- ThreadMXBean live/peak/total-started counts.
- OS process thread count và cgroup pids.current/pids.max.
- Số replica/process/job dùng chung PID cgroup.
- Thread stack size và native memory headroom.
- Thread leak, executor không shutdown hoặc tạo thread per request.

Không chỉ tăng PID limit. Nếu ứng dụng tạo thread không giới hạn, tăng limit chỉ trì hoãn lần cạn tài nguyên tiếp theo.

### 7.4. Windows và môi trường khác

Trên Windows hoặc môi trường không có procfs/cgroup v2, dùng Process Explorer, Performance Monitor, container runtime metrics hoặc công cụ tương đương để lấy native thread count và giới hạn process. Luôn ghi rõ metric đến từ JVM, process hay container.

## 8. Metrics cho executor và thread pool

### 8.1. Đo từng pool thay vì chỉ tổng thread

Với ThreadPoolExecutor, các số liệu hữu ích gồm:

| API | Ý nghĩa |
|---|---|
| getPoolSize() | Số worker hiện tại |
| getActiveCount() | Ước lượng worker đang thực thi task |
| getLargestPoolSize() | Số worker lớn nhất từng có |
| getTaskCount() | Ước lượng tổng task đã submit |
| getCompletedTaskCount() | Tổng task đã hoàn thành |
| getQueue().size() | Số task đang chờ |
| getQueue().remainingCapacity() | Queue còn nhận được bao nhiêu task |

Các API này thường là snapshot/ước lượng, không phải một giao dịch đọc state nguyên tử. Dùng chúng để quan sát xu hướng và kết hợp latency/rejection.

### 8.2. Phân biệt worker active với thread RUNNABLE

getActiveCount() phản ánh worker đang thực thi task theo trạng thái executor. Thread state RUNNABLE là trạng thái JVM tại snapshot. Một worker có thể đang chạy code nhưng chờ native I/O; một thread RUNNABLE cũng có thể thuộc JVM hoặc thư viện chứ không thuộc pool đó.

Dùng thread name convention để đối chiếu pool với thread dump, nhưng lấy queue depth, active worker và completed task từ chính executor để đo capacity.

### 8.3. ForkJoinPool và scheduler

Với ForkJoinPool, theo dõi parallelism, pool size, active thread count, queued task/submission count và steal count. Với ScheduledThreadPoolExecutor, theo dõi số task scheduled, task chạy quá lâu và queue delay.

Một scheduler có quá ít worker có thể làm trễ timeout, heartbeat và health check. Nếu scheduler dùng chung với tác vụ blocking, chính cơ chế phát hiện lỗi cũng có thể bị đình trệ.

### 8.4. Metric naming và cardinality

Đặt tên metric ổn định theo pool/dependency, ví dụ:

    jvm_threads_live
    jvm_threads_peak
    jvm_threads_started_total
    jvm_threads_state{state="blocked"}
    executor_active_workers{pool="orders-db"}
    executor_queue_depth{pool="orders-db"}
    executor_rejected_total{pool="orders-db"}
    executor_completed_total{pool="orders-db"}

Tên trên là ví dụ cho schema metrics, không phải tên bắt buộc của mọi exporter. Tránh label bằng thread ID, request ID hoặc tên class động.

## 9. Thiết kế cảnh báo thread và deadlock

### 9.1. Cảnh báo theo tác động và thời gian

Một số tín hiệu có thể dùng làm alert:

| Signal | Mức độ gợi ý | Hành động |
|---|---|---|
| findDeadlockedThreads() trả về ít nhất một thread | Critical | Chụp ThreadInfo/dump, xác định lock cycle và owner |
| Platform thread count gần ngân sách hoặc PID limit | Warning/Critical theo headroom | Kiểm tra thread growth, executor và cgroup |
| Total-started thread rate tăng đột biến | Warning | Tìm thread churn hoặc thread-per-task |
| Một pool active gần max, queue tăng và rejection xuất hiện | Warning/Critical theo SLO | Kiểm tra dependency latency và queue wait |
| BLOCKED count hoặc blocked time tăng kéo dài | Warning | Xác định monitor owner và critical section |
| Queue wait hoặc request latency vượt SLO | Critical theo service | Đối chiếu worker, lock, connection và downstream |
| Native thread creation failure | Critical | Kiểm tra PID limit, stack memory và thread leak |

Deadlock cycle được phát hiện nên tạo alert ngay. Thread count hoặc BLOCKED count cần cửa sổ thời gian/baseline để tránh báo động do startup burst hoặc workload tăng bình thường.

### 9.2. Không alert chỉ vì WAITING cao

Executor worker rảnh thường WAITING; scheduler và thread consumer có thể park khi không có việc. Alert trên WAITING count thuần dễ tạo false positive.

Chỉ coi WAITING đáng ngờ khi kết hợp:

- Request hoặc task đang chờ vượt deadline.
- Queue depth tăng nhưng completed task không tăng.
- Thread stack lặp lại cùng vị trí trong nhiều snapshot.
- Thread đang giữ connection, permit hoặc lock trong khi chờ.
- Dependency/pool tương ứng đang bão hòa.

### 9.3. Dùng deadlock gauge và incident event

Có thể chạy deadlock check theo chu kỳ hợp lý và xuất gauge số thread trong deadlock. Khi gauge chuyển từ zero sang lớn hơn zero, chụp thông tin một lần và phát alert. Giữ lại thread IDs, tên, state, lock name, owner và stack trace trong incident record.

Không ghi toàn bộ stack trace liên tục ở mỗi scrape. Dùng alert transition hoặc deduplication key theo instance và deadlock signature để tránh log storm.

### 9.4. Phân biệt warning với page

Thread count cao nhưng latency và queue vẫn bình thường có thể chỉ là workload tăng. Một vài thread BLOCKED ngắn cũng không nhất thiết là incident. Page khi có deadlock cycle, native thread creation failure, PID headroom sắp cạn hoặc pool saturation đang gây vi phạm SLO.

Warning nên xuất hiện sớm khi thread growth, queue wait hoặc blocked duration vượt baseline để đội vận hành điều tra trước khi request fail.

## 10. Phân biệt deadlock, starvation và pool exhaustion

Các hiện tượng này có thể cùng làm request treo nhưng nguyên nhân và cách xử lý khác nhau:

| Hiện tượng | Dấu hiệu thread | Dấu hiệu bổ sung | Detector |
|---|---|---|---|
| Monitor/lock deadlock | Một nhóm thread chờ lock theo chu trình | ThreadInfo chỉ ra owner và lock cycle | findDeadlockedThreads() thường phát hiện |
| Thread starvation | Worker đều bận hoặc chờ task con; task mới không có worker | Queue tăng, completed task dừng | ThreadMXBean deadlock detector thường không phát hiện |
| Connection pool exhaustion | Worker chờ getConnection hoặc pool acquire | Active connection chạm max, pending tăng | Đối chiếu pool metrics |
| Semaphore saturation | Thread park/chờ permit | Available permits bằng zero, wait tăng | Đối chiếu permit metrics |
| CPU saturation | Nhiều thread RUNNABLE, CPU time tăng | CPU quota/throttling cao, latency tăng | CPU metrics và JFR samples |
| Thread leak | Live thread count tăng và không giảm | Tên thread lặp theo request/job hoặc executor | Count trend, dump và lifecycle |
| Thread churn | Total-started tăng nhanh, live count có thể ổn định | Thread creation rate cao | Counter delta |
| Livelock | Thread vẫn chạy nhưng không tạo tiến triển | CPU có thể cao, kết quả/request không hoàn tất | JFR/stack và business progress |

### 10.1. Dấu hiệu pool starvation

Ví dụ executor có 8 worker. Mỗi worker submit một task con vào cùng executor rồi gọi Future.get(). Tám worker đều bị giữ bởi task cha; tám task con nằm trong queue và không có worker rảnh để chạy. Queue không nhất thiết đầy, nhưng hệ thống không tiến triển.

Thread dump cho thấy worker đang chờ Future/CompletableFuture completion; executor metrics cho thấy active count bằng max, completed task không tăng và queue có task con. Deadlock detector có thể trả về null vì không có monitor/synchronizer cycle.

### 10.2. Dấu hiệu connection pool exhaustion

Nếu thread stack dừng ở DataSource.getConnection hoặc pool acquire, xem active/idle/pending connection và usage duration. Tìm transaction giữ connection lâu, query chậm hoặc connection leak. Không kết luận deadlock chỉ vì nhiều thread WAITING ở pool.

### 10.3. Dấu hiệu monitor contention nhưng chưa deadlock

Nhiều thread BLOCKED cùng chờ một monitor là contention. Nếu owner vẫn tiến triển và nhả lock, đây chưa phải deadlock. Nếu owner bị block trên I/O trong synchronized block, contention có thể kéo dài và gây starvation gián tiếp.

### 10.4. Dấu hiệu thread leak và churn

Thread leak thường thể hiện live count hoặc số thread cùng prefix tăng qua nhiều chu kỳ tải rồi không giảm sau khi tải hạ. Thread churn thể hiện total-started rate cao dù live count gần ổn định. Kiểm tra executor được tạo mỗi request, scheduler không shutdown, thread factory và lifecycle của application context.

## 11. Phòng ngừa deadlock và thread starvation

### 11.1. Dùng thứ tự acquire lock thống nhất

Nếu một operation cần nhiều lock, quy định thứ tự toàn hệ thống, ví dụ luôn lấy account lock trước inventory lock. Mọi code path phải tuân theo cùng thứ tự. Nếu một path lấy ngược thứ tự, hai thread có thể giữ mỗi bên một lock rồi chờ nhau.

### 11.2. Không giữ lock khi gọi I/O

Tránh gọi HTTP, JDBC, file I/O hoặc chờ queue khi đang giữ synchronized monitor hay ReentrantLock. Sao chép state cần thiết trong critical section ngắn, nhả lock rồi mới thực hiện I/O. Nếu cần kiểm tra và cập nhật state, dùng version/compare-and-set hoặc revalidation sau khi gọi bên ngoài.

### 11.3. Dùng timed lock và deadline

Khi request có deadline, dùng tryLock(timeout, unit) với remaining budget thay vì lock() có thể chờ vô hạn. Timeout giúp caller thoát khỏi lần chờ, nhưng không tự sửa lock-order inversion hoặc bảo đảm operation đã dừng.

### 11.4. Không block chờ task con trong cùng pool hữu hạn

Ưu tiên composition bất đồng bộ thay vì submit task con rồi Future.get() trong worker của cùng executor. Nếu cần blocking, dùng executor riêng có capacity được tính trong global thread budget và không tạo dependency cycle giữa các pool.

### 11.5. Dùng condition đúng cách

Khi chờ condition, luôn kiểm tra predicate trong vòng lặp vì thread có thể wake up giả hoặc điều kiện đã bị thread khác thay đổi trước khi lock được lấy lại:

    lock.lock();
    try {
        while (!conditionIsMet()) {
            condition.await();
        }
        consumeAvailableResource();
    } finally {
        lock.unlock();
    }

Đảm bảo mọi đường cập nhật predicate có signal/signalAll phù hợp. Thiếu signal có thể tạo wait kéo dài giống treo dù không có deadlock cycle.

### 11.6. Lifecycle executor phải rõ ràng

Tạo executor ở application lifecycle, tái sử dụng và shutdown có kiểm soát. Không tạo fixed thread pool hoặc scheduler mới cho từng request. Khi shutdown, ngừng nhận task mới, chờ task hiện tại trong deadline rồi cancel/interrupt theo contract.

### 11.7. Giữ monitoring path độc lập

Health check, deadlock detector và telemetry exporter không nên phụ thuộc vào chính executor đang được theo dõi nếu executor đó có thể bị starvation. Dùng scheduler/management path có capacity riêng, nhưng vẫn giới hạn thread và timeout để monitoring không trở thành nguồn leak mới.

## 12. Quan sát virtual thread và bảo vệ management endpoint

### 12.1. ThreadMXBean không phải virtual-thread inventory

Các API ThreadMXBean chuẩn dùng để quản lý platform thread. Không suy ra tổng virtual thread từ getThreadCount(), getAllThreadIds() hoặc platform thread state counts. Một ứng dụng có thể có hàng chục nghìn virtual thread trong khi số carrier thread chỉ ở mức nhỏ.

Để quan sát virtual thread:

- Dùng JFR virtual-thread events nếu JDK đang chạy cung cấp.
- Dùng thread dump/tooling có hỗ trợ virtual thread của đúng JDK release.
- Theo dõi số task đang in-flight, queue/admission và concurrency limit ở application layer.
- Theo dõi carrier thread và event pinning khi ứng dụng có blocking operation.

### 12.2. Virtual thread pinning

Virtual thread bị pin khi không thể unmount khỏi carrier trong một số tình huống runtime/native cụ thể. Khi pinned thread block, carrier platform thread có thể bị giữ, làm giảm khả năng chạy virtual thread khác.

JFR event VirtualThreadPinned, nếu có ở JDK, giúp xác định stack và duration của pinning. Hành vi pinning thay đổi theo JDK release; không áp dụng giả định của một phiên bản cho mọi runtime. Kiểm tra event metadata và hướng dẫn của đúng JDK.

### 12.3. Thread dump virtual thread phụ thuộc JDK

Một số bản JDK mới có lệnh dump riêng cho virtual thread hoặc format JSON. Kiểm tra lệnh hỗ trợ bằng jcmd <pid> help và help của command Thread trên đúng runtime. Không giả định Thread.print trên mọi JDK sẽ liệt kê đầy đủ mọi virtual thread.

### 12.4. Bảo vệ JMX và diagnostic endpoint

Thread dump, JMX và JFR có thể lộ package nội bộ, SQL, URL, tên tenant, stack frame và thông tin vận hành. Chỉ cho phép operator/service account có quyền truy cập; dùng TLS/authentication khi mở JMX remote, giới hạn network exposure và audit thao tác dump/recording.

Không mở management port trực tiếp ra Internet. Áp dụng retention ngắn và quyền truy cập theo incident cho dump/JFR artifacts.

## 13. Runbook điều tra sự cố thread

Khi request latency tăng, thread count bất thường hoặc có deadlock alert, thực hiện theo trình tự:

1. Ghi thời điểm bắt đầu, instance/PID, deployment version, request rate, error rate và SLO đang bị ảnh hưởng.
2. Chụp metrics: live/peak/total-started platform threads, daemon count, state counts, process CPU, OS thread count và cgroup PID headroom.
3. Chụp metrics của từng executor: active/max workers, queue depth, completed task rate và rejected count.
4. Chụp connection pool, semaphore/permit, queue wait và downstream latency để tìm resource mà thread đang chờ.
5. Chạy deadlock check bằng ThreadMXBean; nếu có cycle, lưu ThreadInfo, lock owner và stack.
6. Nếu chưa rõ nguyên nhân, thu ít nhất hai thread dump cách nhau một khoảng ngắn và so sánh thread ID, state, stack frame, lock owner.
7. Nếu cần lịch sử contention hoặc thread churn, ghi JFR ngắn và phân tích các event phù hợp.
8. Phân loại deadlock, monitor contention, thread starvation, pool exhaustion, CPU saturation, thread leak/churn hoặc native PID exhaustion.
9. Giảm admission hoặc tạm dừng workload gây sự cố; giữ capacity cho request quan trọng. Chỉ restart khi cần khôi phục service và đã lưu bằng chứng đủ dùng.
10. Sau mitigation, xác nhận queue/pending giảm, worker hoàn thành task, thread count ổn định, request latency phục hồi và breaker/dependency hoạt động trở lại.

### 13.1. Khi phát hiện deadlock thật

- Xác định toàn bộ thread trong chu trình và resource/lock owner.
- Tìm code path lấy lock theo thứ tự khác nhau hoặc giữ lock qua I/O.
- Đánh giá request và transaction nào bị ảnh hưởng.
- Nếu cần khôi phục ngay, restart instance có kiểm soát sau khi lưu dump; tránh để mọi replica restart đồng thời.
- Sửa nguyên nhân và thêm regression test cho lock ordering/lifecycle.

### 13.2. Khi không có deadlock nhưng request vẫn treo

Kiểm tra active worker, queue, Future dependency, JDBC/HTTP pool pending, semaphore permits và downstream latency. Một hệ thống có thể không có deadlock cycle nhưng mọi worker đều chờ resource đã cạn.

### 13.3. Khi thread count tăng liên tục

So sánh live count với total-started rate và peak. Nhóm thread theo prefix/stack. Kiểm tra executor hoặc scheduler được tạo lặp, task không kết thúc, thread factory và shutdown hook. Nếu OS thread count tăng nhanh hơn JVM platform count, kiểm tra native library và PID cgroup.

## 14. Kiểm thử thread monitoring và deadlock detection

Các tình huống nên có trong test hoặc staging:

1. Tạo platform thread có lifecycle rõ; xác nhận live, peak, daemon và total-started counter thay đổi như mong đợi.
2. Tạo thread churn có kiểm soát; xác nhận total-started rate tăng dù live count ổn định.
3. Tạo synchronized contention ngắn; xác nhận BLOCKED count/stack có thể quan sát và owner được nhận diện.
4. Tạo monitor deadlock trong một process test riêng; xác nhận findMonitorDeadlockedThreads() và findDeadlockedThreads() trả cycle.
5. Tạo ReentrantLock deadlock trong process test riêng; xác nhận findDeadlockedThreads() phát hiện ownable synchronizer cycle.
6. Tạo thread-starvation deadlock trong executor test; xác nhận deadlock detector có thể không phát hiện nhưng queue/active/completed metrics cho thấy không tiến triển.
7. Làm connection pool cạn; xác nhận thread dump cho thấy acquire wait và pool metrics có pending borrower.
8. Tạo task CPU-bound; xác nhận CPU time delta và JFR execution samples chỉ ra stack tiêu thụ CPU.
9. Tạo worker WAITING khi queue rỗng; xác nhận alert không báo lỗi chỉ vì WAITING count cao.
10. Tạo thread leak/churn giả lập; xác nhận cảnh báo dựa trên live count trend và total-started rate.
11. Kiểm tra cgroup PID headroom trong container staging; xác nhận native thread pressure có alert trước khi chạm hard limit.
12. Với virtual thread, xác nhận dashboard không dùng ThreadMXBean làm tổng virtual thread và JFR/tooling đúng JDK có thể quan sát event cần thiết.

Deadlock test có thể làm thread không bao giờ kết thúc. Chạy trong forked JVM/process có timeout và hủy process sau khi assertion hoàn tất; không để test suite chính bị treo hoặc giữ deadlocked non-daemon thread.

### 14.1. Tiêu chí pass

- Thread count và state metrics phản ánh đúng phạm vi platform thread.
- Deadlock detector phát hiện được monitor và ownable synchronizer cycle mà JVM hỗ trợ.
- Thread-starvation và pool exhaustion được nhận diện qua executor/pool metrics dù deadlock detector không báo.
- Thread dump có tên, state, stack và lock owner đủ để truy nguyên.
- Alert không báo động chỉ vì worker idle ở WAITING.
- Diagnostic collection có giới hạn tần suất, kích thước và quyền truy cập.
- Workload trở lại bình thường sau khi test tải/chờ kết thúc; không để thread hoặc executor rò rỉ.

## 15. Những lỗi quan sát thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng ThreadMXBean count làm tổng virtual thread | Đánh giá thiếu số virtual thread | Dùng JFR và tooling hỗ trợ virtual thread |
| Xem RUNNABLE là đang dùng CPU | Chẩn đoán sai CPU saturation | So sánh thread CPU time delta và process CPU |
| Alert mọi WAITING thread | False positive khi worker idle | Kết hợp stack, queue, deadline và resource ownership |
| Chỉ đếm BLOCKED mà không xem owner | Không tìm ra critical section gây nghẽn | Lấy ThreadInfo, lock name, owner và stack |
| Chỉ chụp một thread dump | Không biết thread có tiến triển hay không | So sánh nhiều snapshot theo thời gian |
| Coi không có deadlock là không có đình trệ | Bỏ sót starvation và pool exhaustion | Kiểm tra executor, connection và permit metrics |
| Chỉ đo JVM thread count | Bỏ sót native thread/PID pressure | Đối chiếu OS và cgroup PID metrics |
| Thu full stack ở mỗi metrics scrape | Tăng overhead và log volume | Aggregate metrics; dump theo incident |
| Bật contention monitoring không kiểm soát | Tăng overhead runtime | Chỉ bật khi cần và đo tác động |
| Gộp thread của mọi pool thành một gauge | Không thấy workload nào bị nghẽn | Metric theo pool/dependency ổn định |
| Log dump không có instance/time/version | Khó liên hệ với incident và deployment | Gắn metadata vào artifact |
| Mở JMX/diagnostic port công khai | Lộ thông tin vận hành và stack | Auth, TLS, network restriction và audit |

## 16. Checklist review production

Trước khi đưa thread observability vào production, xác nhận:

1. Có live, peak, total-started và daemon platform-thread metrics không?
2. Có state counts và baseline theo service/workload không?
3. Có phân biệt platform thread, virtual thread, carrier thread và OS thread không?
4. Có CPU time sampling hoặc JFR khi cần phân tích CPU-bound thread không?
5. Có thread naming convention ổn định theo pool không?
6. Có ThreadInfo/stack trace, lock owner và deadlock detector không?
7. Có phân biệt monitor deadlock với ownable synchronizer deadlock không?
8. Có executor active/max, queue depth, completed và rejection metrics không?
9. Có connection pool/permit metrics để nhận diện resource wait không?
10. Có đối chiếu OS thread count và cgroup PID headroom không?
11. Alert có tránh báo động chỉ vì WAITING hoặc thread count cao bình thường không?
12. Có thread dump/JFR runbook, retention và quyền truy cập an toàn không?
13. Có test monitor deadlock, ReentrantLock deadlock, starvation, pool exhaustion và thread churn không?
14. Monitoring path có đủ capacity độc lập để hoạt động khi executor chính bị starvation không?

## Kết luận

Đo thread count là bước đầu; cần biết đó là platform thread, virtual thread hay native OS thread, và số lượng đang tăng, ổn định hay churn. ThreadMXBean cung cấp live/peak/total-started/daemon counts, ThreadInfo và deadlock detection cho monitor/ownable synchronizer. Thread state phải được đọc cùng stack trace, CPU time, lock owner và metrics của executor hoặc resource pool.

Deadlock detector không phát hiện mọi dạng đình trệ. Thread starvation, connection pool exhaustion, semaphore saturation, CPU saturation và thread leak cần được phân biệt bằng nhiều nguồn dữ liệu. Kết hợp ThreadMXBean, thread dump, JFR, executor/pool metrics và OS/container PID metrics để tìm nguyên nhân. Alert theo cycle, saturation kéo dài và SLO; không báo động chỉ vì worker đang WAITING bình thường. Bảo vệ diagnostic endpoint và kiểm thử deadlock trong process riêng để công cụ quan sát không tạo thêm sự cố.
