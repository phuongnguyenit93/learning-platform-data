# Nhận diện deadlock, chờ lâu và cạn luồng

## 1. Vì sao cần chẩn đoán luồng?

Một ứng dụng đa luồng có thể vẫn nhận request nhưng phản hồi chậm, throughput giảm hoặc ngừng tiến triển. Nguyên nhân có thể là deadlock, một nhóm thread chờ quá lâu, thread pool hết worker, hàng đợi task tăng liên tục, I/O bị treo hoặc các tác vụ tranh chấp cùng một lock.

Chẩn đoán tốt cần trả lời ba câu hỏi:

1. **Thread đang ở đâu?** Nó chạy CPU, chờ monitor, chờ condition, chờ Future, park hay chặn ở I/O?
2. **Thread chờ điều gì?** Lock nào, thread nào đang giữ lock, task nào cần hoàn tất, queue hoặc tài nguyên nào đang đầy?
3. **Có tiến triển không?** Trạng thái có thay đổi giữa nhiều lần quan sát hay cùng một nhóm thread mắc kẹt?

Java cung cấp các công cụ còn áp dụng hiện nay như thread dump, ThreadMXBean, ThreadInfo, jcmd, Java Flight Recorder (JFR), ThreadPoolExecutor metrics và các API đồng bộ trong java.util.concurrent. Các công cụ này giúp tìm bằng chứng trước khi thay đổi timeout, pool size hoặc cách khóa.

## 2. Phân biệt các trạng thái thread

Thread.State có sáu trạng thái. Đây là trạng thái JVM quan sát được, không phải toàn bộ trạng thái của scheduler hay hệ điều hành.

| Trạng thái | Ý nghĩa | Dấu hiệu thường gặp |
| --- | --- | --- |
| NEW | Thread chưa được start | Chưa có stack đang chạy |
| RUNNABLE | Thread đang thực thi trong JVM hoặc có thể đang chờ tài nguyên ở mức hệ điều hành | CPU cao, vòng lặp, native call hoặc I/O |
| BLOCKED | Thread chờ lấy intrinsic monitor để vào/đồng bộ lại một synchronized block/method | waiting to lock hoặc blocked on một monitor |
| WAITING | Thread chờ vô thời hạn một hành động từ thread khác | Object.wait(), Thread.join(), LockSupport.park() |
| TIMED_WAITING | Thread chờ có thời hạn | sleep, wait(timeout), join(timeout), timed park |
| TERMINATED | Thread đã kết thúc | Không còn stack đang chạy |

### 2.1. BLOCKED khác WAITING

BLOCKED thường cho biết thread đang chờ monitor của synchronized. Thread chưa lấy được monitor nên chưa thể vào critical section.

WAITING thường có nghĩa thread đã chủ động chờ một sự kiện, chẳng hạn:

- Gọi Object.wait() và chờ thread khác gọi notify/notifyAll.
- Gọi Thread.join() và chờ thread đích kết thúc.
- Gọi LockSupport.park() hoặc một API dựa trên park như một số thao tác của Lock/Condition.
- Gọi Future.get() và chờ task hoàn tất.

Với ReentrantLock, thread tranh lock thường xuất hiện ở WAITING/park trong thread dump thay vì BLOCKED, vì lock này dùng AQS và LockSupport, không dùng intrinsic monitor để xếp hàng lấy khóa.

### 2.2. RUNNABLE không đồng nghĩa đang dùng CPU

Một thread ở RUNNABLE có thể đang chạy trên CPU, sẵn sàng được scheduler cấp CPU hoặc đang thực hiện native call có thể chờ tài nguyên bên dưới. Không kết luận thread đang tiêu thụ CPU chỉ từ Thread.State.

Để xác định CPU, so sánh CPU time của thread qua nhiều thời điểm hoặc dùng JFR/profiler. Nếu stack lặp lại ở cùng một vòng lặp và CPU time tăng nhanh, có thể là busy loop. Nếu stack ở native I/O mà CPU time gần như không tăng, thread có thể đang chờ bên ngoài JVM.

### 2.3. wait, sleep và lock

- Object.wait() yêu cầu thread đang giữ monitor của object; khi chờ, nó nhả monitor đó và lấy lại monitor trước khi trở về.
- Thread.sleep() tạm dừng thread theo thời gian nhưng **không nhả monitor hoặc lock mà thread đang giữ**.
- Condition.await() nhả lock gắn với condition theo hợp đồng của lock rồi reacquire trước khi trở về.
- Future.get() chờ kết quả task; nó không tự giải phóng các lock khác mà caller đang giữ.

Giữ lock trong lúc sleep, chờ Future hoặc gọi I/O có thể ngăn thread khác tiến triển và gây starvation hoặc deadlock.

## 3. Phân biệt deadlock, livelock, starvation và pool exhaustion

Các triệu chứng có thể giống nhau ở bề mặt nhưng nguyên nhân khác nhau.

| Hiện tượng | Mô tả | Bằng chứng cần tìm |
| --- | --- | --- |
| Deadlock | Một nhóm thread chờ lẫn nhau theo chu trình, không thread nào trong chu trình có thể tiếp tục | Chu trình lock ownership hoặc dependency cycle |
| Livelock | Các thread vẫn hoạt động, liên tục nhường/thử lại nhưng không hoàn thành công việc | Stack và log cho thấy retry lặp lại, trạng thái không tiến triển |
| Starvation | Một thread hoặc nhóm task liên tục không được cấp cơ hội dùng CPU/lock/tài nguyên | Một số thread tiến triển, thread khác chờ rất lâu |
| Thread pool exhaustion | Tất cả worker khả dụng đều bận hoặc bị block; task mới nằm trong queue hoặc bị từ chối | Active count chạm giới hạn, queue tăng, latency/rejection tăng |
| Thread leak | Thread được tạo nhưng không kết thúc sau khi công việc/lifecycle đã xong | Số thread tăng theo thời gian, nhiều thread giữ tài nguyên |
| I/O stall | Thread chờ hệ thống bên ngoài như database, HTTP, file hoặc DNS | Stack ở client/native I/O, thời gian chờ tăng, CPU thấp |

### 3.1. Deadlock do hai lock

Ví dụ kinh điển: thread A giữ lockA rồi chờ lockB; thread B giữ lockB rồi chờ lockA.

```text
Thread A                         Thread B
--------                         --------
giữ lockA                        giữ lockB
chờ lockB                        chờ lockA
     |                                |
     +---------- chu trình -----------+

Không thread nào có thể nhả lock đang giữ
vì mỗi thread chỉ nhả sau khi lấy được lock còn lại.
```

Deadlock có thể xảy ra với intrinsic monitor, ReentrantLock và các ownable synchronizer khác. Nó cũng có thể xuất hiện giữa lock và một callback, Future hoặc tài nguyên ngoài JVM.

### 3.2. Deadlock do chờ task trong cùng thread pool

Deadlock không nhất thiết có chu trình monitor. Ví dụ pool chỉ có một worker; task cha chạy trên worker đó, submit task con vào cùng pool rồi chờ get(). Task con nằm trong queue nhưng không có worker rảnh để chạy.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newFixedThreadPool(1);

Future<String> parent = executor.submit(() -> {
    Future<String> child = executor.submit(() -> "done");
    return child.get();
});
```

Worker duy nhất đang chờ child; child lại cần chính worker đó. ThreadMXBean.findDeadlockedThreads() không nhất thiết phát hiện được kiểu dependency này vì không có chu trình monitor/ownable synchronizer.

Giải pháp thường là tránh blocking dependency trong cùng pool giới hạn: nối tác vụ bằng CompletableFuture, thực hiện bước con trực tiếp khi phù hợp, tách executor theo loại công việc hoặc thiết kế giới hạn concurrency sao cho task cha không chiếm hết worker trong lúc chờ task con.

## 4. Quy trình điều tra khi ứng dụng chậm hoặc treo

Một quy trình có thể lặp lại:

1. **Xác nhận phạm vi:** toàn bộ ứng dụng chậm, một endpoint chậm, một partition hay chỉ một nhóm task?
2. **Thu số liệu:** request rate, latency, CPU, heap/GC, số thread, active worker, queue depth, rejection, thời gian chờ DB/HTTP.
3. **Lấy nhiều thread dump:** chụp vài lần cách nhau một khoảng ngắn, ví dụ 5–10 giây, để xem stack và owner có thay đổi không.
4. **Tìm chu trình và điểm chờ:** xem BLOCKED, WAITING, TIMED_WAITING, lock owner, stack frame và Future dependency.
5. **Đối chiếu metrics:** thread pool có cạn worker không, queue có tăng không, downstream có timeout không?
6. **Khoanh vùng nguyên nhân:** lock order, critical section quá dài, I/O chặn, task dependency, queue không giới hạn, thiếu cancellation hoặc thread leak.
7. **Sửa nguyên nhân và xác minh:** đo lại latency, throughput, queue, số thread và thread dump dưới cùng workload.

Không nên tăng pool size hoặc timeout ngay khi thấy thread chờ. Nếu nguyên nhân là deadlock, tăng worker không giải quyết chu trình lock. Nếu downstream đã quá tải, tăng worker còn có thể làm tải dồn xuống downstream mạnh hơn.

## 5. Lấy thread dump bằng jcmd

jcmd là công cụ JDK hiện đại để gửi lệnh chẩn đoán tới một JVM đang chạy. Trên máy có nhiều JVM, trước tiên liệt kê tiến trình:

```sh
jcmd -l
```

Lấy thread dump kèm thông tin lock:

```sh
jcmd <pid> Thread.print -l
```

Thay <pid> bằng process ID của JVM cần điều tra. Lệnh có thể chạy trên Linux, macOS hoặc Windows từ JDK phù hợp; tài khoản thực thi cần có quyền attach tới tiến trình.

Để phát hiện trạng thái treo thay vì chỉ chụp một thời điểm, lấy vài dump cách nhau 5–10 giây và so sánh:

- Thread nào luôn ở cùng stack frame?
- Thread nào chờ cùng một lock?
- Lock owner có thay đổi không?
- Queue và số worker có tiếp tục tăng không?
- Thread nào vẫn có CPU time tăng?

Một stack xuất hiện một lần chưa đủ kết luận deadlock. Một thread có thể đang chờ hợp lệ, chẳng hạn consumer chờ queue có item hoặc worker chờ một latch đúng thiết kế.

### 5.1. Đọc một đoạn thread dump

Ví dụ minh họa:

```text
"worker-A" #41 WAITING (parking)
   java.util.concurrent.locks.LockSupport.park(...)
   java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire(...)
   java.util.concurrent.locks.ReentrantLock.lock(...)
   com.example.Service.update(Service.java:82)

"worker-B" #42 BLOCKED
   - waiting to lock <0x...> (a java.lang.Object)
   - locked <0x...> (a java.lang.Object)
   com.example.Service.refresh(Service.java:115)
```

Đây là định dạng minh họa, không phải output cố định của mọi JDK. Đọc stack từ trên xuống để xác định API đang chờ và lần theo frame đầu tiên thuộc code ứng dụng. Với monitor, tìm waiting to lock và locked; với ReentrantLock, xem thông tin ownable synchronizer/owner khi dump có cung cấp.

### 5.2. Thread dump không tự cho biết tác vụ nghiệp vụ

Một worker có thể tên chung như pool-3-thread-7. Stack cho biết nó đang ở method nào nhưng không nhất thiết cho biết request, job hoặc tenant nào đã đưa nó tới đó.

Nên đặt tên thread bằng ThreadFactory, gắn correlation ID vào log/tracing và ghi nhận thời gian bắt đầu/kết thúc task. Không đặt ID nhạy cảm hoặc dữ liệu cá nhân vào tên thread vì thread dump thường được chia sẻ trong quá trình điều tra.

## 6. Thread dump cho virtual threads

Virtual threads có từ Java 21. Một ứng dụng có thể tạo rất nhiều virtual thread, trong khi ThreadMXBean và các công cụ quan sát thread truyền thống tập trung vào platform threads. Đừng diễn giải số lượng platform thread như tổng số virtual thread đang tồn tại.

Trên JDK 21 trở lên, có thể tạo dump virtual thread bằng lệnh:

```sh
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
```

Lệnh này hữu ích khi cần quan sát số lượng lớn virtual thread. Kiểm tra jcmd <pid> help Thread.dump_to_file trên đúng JDK đang chạy để xác nhận tùy chọn có sẵn.

Java Flight Recorder có thể ghi nhận sự kiện liên quan đến virtual thread, bao gồm jdk.VirtualThreadPinned trên các phiên bản hỗ trợ. Từ JDK 24, việc chờ trong synchronized không còn gây monitor pinning như các bản JDK 21–23; các native/foreign call vẫn có thể tạo tình huống pinning. Khi điều tra, hãy dựa vào phiên bản JDK thực tế và JFR thay vì suy luận chỉ từ việc thread đang ở trong synchronized.

## 7. Phát hiện deadlock bằng ThreadMXBean

ThreadMXBean trong java.lang.management cung cấp API quan sát thread của JVM. Hai phương thức có phạm vi khác nhau:

| Phương thức | Phạm vi |
| --- | --- |
| findMonitorDeadlockedThreads() | Tìm chu trình deadlock dựa trên intrinsic object monitor |
| findDeadlockedThreads() | Tìm chu trình dựa trên monitor và ownable synchronizer, ví dụ ReentrantLock, nếu JVM hỗ trợ |

Ví dụ kiểm tra deadlock:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockInspector {
    public static void printDeadlocks() {
        ThreadMXBean mxBean = ManagementFactory.getThreadMXBean();
        long[] ids = null;

        if (!mxBean.isSynchronizerUsageSupported()
                && !mxBean.isObjectMonitorUsageSupported()) {
            System.out.println("Deadlock detection is not supported by this JVM");
            return;
        }

        if (mxBean.isSynchronizerUsageSupported()) {
            ids = mxBean.findDeadlockedThreads();
        } else if (mxBean.isObjectMonitorUsageSupported()) {
            ids = mxBean.findMonitorDeadlockedThreads();
        }

        if (ids == null || ids.length == 0) {
            System.out.println("No deadlock found in the supported lock types");
            return;
        }

        boolean monitors = mxBean.isObjectMonitorUsageSupported();
        boolean synchronizers = mxBean.isSynchronizerUsageSupported();
        ThreadInfo[] infos = mxBean.getThreadInfo(ids, monitors, synchronizers);

        for (ThreadInfo info : infos) {
            if (info == null) {
                continue;
            }
            System.out.printf(
                    "Thread %s (%d), state=%s, waitsFor=%s, owner=%s (%d)%n",
                    info.getThreadName(),
                    info.getThreadId(),
                    info.getThreadState(),
                    info.getLockName(),
                    info.getLockOwnerName(),
                    info.getLockOwnerId());

            for (StackTraceElement frame : info.getStackTrace()) {
                System.out.println("    at " + frame);
            }
        }
    }
}
```

Nếu JVM không hỗ trợ ownable synchronizer usage, ví dụ chỉ kiểm tra monitor. Kết quả null có nghĩa không tìm thấy chu trình thuộc phạm vi API này; nó **không chứng minh toàn bộ ứng dụng không có deadlock logic**.

findDeadlockedThreads() không phát hiện mọi dependency cycle như task cha chờ task con trong cùng pool, queue không có consumer, chờ một dịch vụ bên ngoài hoặc giao thức ứng dụng quên phát tín hiệu. Những trường hợp này cần thread dump, metrics và trace để phân tích.

### 7.1. Xem lock và stack của một thread

ThreadInfo cung cấp các thông tin hữu ích:

- getThreadState(): trạng thái JVM của thread.
- getLockName(): tên lock mà thread đang chờ nếu có.
- getLockOwnerName() và getLockOwnerId(): thread sở hữu lock nếu xác định được.
- getLockedMonitors(): monitor đang được thread giữ, nếu JVM hỗ trợ và yêu cầu lấy dữ liệu.
- getLockedSynchronizers(): ownable synchronizer đang được thread giữ.
- getStackTrace(): stack tại thời điểm lấy thông tin.

Các dữ liệu này là snapshot tại thời điểm gọi. Thread có thể đổi trạng thái ngay sau đó; hãy kết hợp nhiều dump và metrics.

## 8. Chẩn đoán thread pool cạn worker

Với ThreadPoolExecutor, các số liệu thường hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| getPoolSize() | Số worker hiện có |
| getActiveCount() | Ước lượng số worker đang thực thi task |
| getLargestPoolSize() | Số worker lớn nhất từng tồn tại |
| getQueue().size() | Số task đang chờ trong queue tại thời điểm đọc |
| getTaskCount() | Ước lượng tổng số task đã được lên lịch |
| getCompletedTaskCount() | Ước lượng số task đã hoàn tất |

Ví dụ:

```java
import java.util.concurrent.ThreadPoolExecutor;

public final class PoolDiagnostics {
    public static void print(ThreadPoolExecutor pool) {
        System.out.printf(
                "pool=%d active=%d largest=%d queued=%d tasks=%d completed=%d%n",
                pool.getPoolSize(),
                pool.getActiveCount(),
                pool.getLargestPoolSize(),
                pool.getQueue().size(),
                pool.getTaskCount(),
                pool.getCompletedTaskCount());
    }
}
```

Các giá trị trên là số liệu ước lượng/snapshot và có thể thay đổi ngay trong lúc đọc. Dùng để theo dõi xu hướng, không dùng như một transaction thống kê chính xác.

### 8.1. Dấu hiệu pool bị bão hòa

- activeCount gần bằng maximumPoolSize trong thời gian dài.
- Queue tăng liên tục hoặc không giảm sau khi tải đầu vào ổn định.
- completedTaskCount tăng chậm so với tốc độ submit.
- Thời gian chờ task trong queue tăng.
- Rejected task xuất hiện khi queue đầy hoặc executor đã shutdown.
- Thread dump cho thấy phần lớn worker đang chờ cùng một downstream hoặc cùng chờ Future.

Pool đầy không luôn là lỗi. Một pool bận với queue ổn định và throughput tốt có thể đang hoạt động đúng công suất. Vấn đề xuất hiện khi queue/latency tăng không kiểm soát, rejection tăng hoặc worker không tiến triển.

Lưu ý khi đọc cấu hình: các pool tạo bởi Executors.newFixedThreadPool dùng hàng đợi không giới hạn. Vì vậy, số worker cố định không có nghĩa lượng task chờ cũng bị giới hạn; khi tốc độ submit vượt tốc độ xử lý trong thời gian dài, queue có thể tiếp tục tăng và gây áp lực bộ nhớ.

### 8.2. Phân biệt pool saturation với worker bị treo

Nếu queue tăng nhưng worker vẫn có stack đa dạng và CPU/throughput cao, có thể tải đầu vào lớn hơn năng lực xử lý.

Nếu tất cả worker lặp lại cùng một stack chờ HTTP/database, hãy kiểm tra timeout, connection pool và downstream. Nếu worker chờ Future.get() của task khác trong cùng executor, kiểm tra dependency và số worker. Nếu worker giữ lock trong lúc chờ I/O, kiểm tra critical section.

## 9. Thread contention và CPU time

ThreadMXBean có thể cung cấp CPU time và contention time cho platform thread, tùy JVM có hỗ trợ và tính năng đã bật.

- getThreadCpuTime(id) cho biết CPU time tích lũy của thread.
- getThreadUserTime(id) cho biết user-mode CPU time.
- ThreadInfo.getBlockedTime() và getWaitedTime() có ý nghĩa khi contention monitoring được hỗ trợ và bật.

Có thể bật contention monitoring trong môi trường chẩn đoán:

```java
ThreadMXBean mxBean = ManagementFactory.getThreadMXBean();
if (mxBean.isThreadContentionMonitoringSupported()) {
    mxBean.setThreadContentionMonitoringEnabled(true);
}
```

Tính năng này có thể tạo overhead; chỉ bật có chủ đích, theo dõi trong khoảng cần thiết và tắt sau khi điều tra nếu môi trường yêu cầu.

Để đánh giá thread CPU, lấy hai mẫu cách nhau một khoảng:

```java
if (!mxBean.isThreadCpuTimeSupported()) {
    return;
}
if (!mxBean.isThreadCpuTimeEnabled()) {
    mxBean.setThreadCpuTimeEnabled(true);
}

long before = mxBean.getThreadCpuTime(threadId);
// Chờ một khoảng thời gian trong bộ giám sát, không sleep trong critical section.
long after = mxBean.getThreadCpuTime(threadId);
long cpuDeltaNanos = (before >= 0 && after >= before)
        ? after - before
        : -1;
```

getThreadCpuTime có thể trả -1 nếu JVM không hỗ trợ hoặc không thu thập được CPU time. Việc bật CPU-time monitoring có thể có overhead, nên chỉ bật khi cần. cpuDeltaNanos tăng nhanh trong khi wall-clock ít tăng có thể cho thấy thread đang tính toán nhiều. Wall-clock tăng mạnh nhưng CPU time gần như không đổi thường gợi ý thread đang chờ lock, queue hoặc I/O. Cần đối chiếu stack vì một mẫu riêng lẻ không đủ kết luận.

## 10. Ghi nhận task và thread có thể truy vết

Tên thread mặc định của executor thường không nói lên chức năng. Có thể dùng ThreadFactory để đặt tên:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();
ThreadFactory factory = task -> {
    Thread thread = new Thread(task);
    thread.setName("catalog-worker-" + sequence.incrementAndGet());
    return thread;
};

ExecutorService executor = Executors.newFixedThreadPool(8, factory);
```

Ngoài tên thread, mỗi task nên ghi:

- Task ID hoặc correlation ID.
- Thời điểm enqueue, start và finish.
- Loại task và executor sở hữu.
- Thời gian chờ queue, thời gian thực thi và kết quả.
- Exception, cancellation và timeout.

Không log liên tục mọi lần đổi trạng thái thread trong production nếu chưa đánh giá overhead. Dùng metrics tổng hợp và tracing có sampling; bật log chi tiết trong khoảng điều tra.

## 11. Dùng Java Flight Recorder để tìm điểm nghẽn

Java Flight Recorder (JFR) là công cụ ghi sự kiện runtime với overhead thấp khi cấu hình phù hợp. Nó có thể giúp phân tích:

- CPU hot methods và thread execution samples.
- Java monitor contention.
- Thread park, sleep và wait.
- Socket/file I/O và thời gian chờ.
- Garbage collection và allocation pressure.
- Virtual thread pinning trên JDK hỗ trợ sự kiện tương ứng.

Có thể bắt đầu recording bằng jcmd:

```sh
jcmd <pid> JFR.start name=thread-diagnostics settings=profile duration=60s filename=thread-diagnostics.jfr
```

Mở file recording bằng Java Mission Control (JMC) hoặc công cụ phân tích JFR tương thích. profile là cấu hình lấy mẫu nhiều thông tin hơn cấu hình mặc định; cần đánh giá overhead và chính sách dữ liệu trước khi bật lâu trên production.

JFR bổ sung góc nhìn theo thời gian, trong khi thread dump là snapshot. Kết hợp cả hai sẽ dễ nhận ra một thread đang chờ nhất thời hay bị mắc kẹt trong thời gian dài.

## 12. Các nguyên nhân thường gặp và cách xử lý

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Khóa theo thứ tự khác nhau | Nhiều thread chờ lock owner tạo thành chu trình | Quy định thứ tự lấy lock nhất quán; giữ critical section ngắn |
| I/O trong khi giữ lock | Thread khác chờ lock trong lúc owner chờ mạng/file/database | Tách I/O khỏi vùng lock; chỉ khóa lúc đọc/ghi trạng thái |
| Chờ Future trong cùng pool | Worker chờ task con đang nằm trong queue | Nối dependency bất đồng bộ hoặc tách executor |
| Queue không giới hạn | Queue/heap tăng, latency tăng | Bounded queue, backpressure và rejection policy rõ ràng |
| Downstream chậm | Nhiều worker cùng chờ client hoặc connection | Timeout, bulkhead, giới hạn concurrency và kiểm tra downstream |
| Consumer dừng nhưng producer tiếp tục | Queue đầy, producer block hoặc reject | Thiết kế lifecycle, poison pill/cancel và giám sát consumer |
| Livelock do retry đồng thời | CPU hoạt động nhưng tác vụ không hoàn tất | Backoff có jitter, giới hạn retry và cơ chế phân xử |
| Starvation do fairness | Một số thread chờ rất lâu dù lock thường được nhả | Rút ngắn critical section; cân nhắc fair lock khi phù hợp và đo hiệu năng |
| Thread leak | Thread count tăng qua các chu kỳ | Quản lý lifecycle executor, đóng tài nguyên, kiểm tra thread tạo thủ công |
| Connection pool cạn | Worker chờ lấy connection trong khi request đang giữ connection quá lâu | Đo borrow time, đóng connection đúng cách, xem lại pool size và transaction scope |

### 12.1. Thứ tự lấy nhiều lock

Nếu một thao tác cần hai lock, mọi code path nên lấy chúng theo cùng thứ tự. Ví dụ quy định luôn lấy accountLock trước ledgerLock; không có code path nào lấy ledgerLock rồi mới lấy accountLock.

Nếu thứ tự không thể thống nhất, có thể dùng tryLock với timeout và rollback/retry có giới hạn. Timed lock chỉ giúp thoát khỏi chờ vô hạn; nó không tự sửa invariant hoặc bảo đảm retry sẽ thành công.

Fair ReentrantLock có thể giảm việc thread mới chen ngang thread đã chờ lâu, nhưng không bảo đảm scheduler sẽ cấp CPU cho mọi thread đúng hạn và thường có thể giảm throughput. Chỉ bật fairness khi yêu cầu công bằng là rõ ràng và đã đo bằng workload thực tế.

### 12.2. Retry và livelock

Hai thread có thể liên tục phát hiện xung đột rồi cùng nhả, thử lại và lại xung đột. Cả hai vẫn chạy nhưng không tiến triển. Backoff có jitter, phân quyền ưu tiên hoặc một coordinator có thể giảm việc hai bên va chạm lặp lại.

Không dựa vào Thread.yield() như một bảo đảm scheduler sẽ chuyển CPU cho thread khác. Đây chỉ là gợi ý cho scheduler và hành vi phụ thuộc nền tảng.

## 13. Virtual threads và cách đọc dấu hiệu chờ

Virtual threads phù hợp với nhiều tác vụ I/O đồng thời vì chi phí tạo và chờ thấp hơn platform thread trong nhiều workload. Nhưng số lượng lớn virtual thread đang WAITING không tự động có nghĩa là thread pool bị cạn.

Khi điều tra ứng dụng dùng virtual threads:

- Phân biệt số virtual thread với số carrier/platform thread.
- Tìm virtual thread chờ downstream, semaphore hoặc lock nào.
- Xem JFR để nhận diện pinning, blocking I/O và thời gian chờ.
- Dùng thread dump hỗ trợ virtual thread trên JDK tương ứng.
- Giới hạn tài nguyên bên ngoài bằng semaphore, connection pool hoặc bulkhead; không tạo quá nhiều request tới downstream chỉ vì virtual thread rẻ.

Virtual threads không làm database connection, file descriptor, CPU hoặc API quota trở nên vô hạn. Nếu hàng nghìn virtual thread cùng chờ 20 connection, điểm nghẽn vẫn là connection pool.

## 14. Checklist chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên |
| --- | --- |
| CPU gần 100%, latency cao | CPU profile/JFR, stack RUNNABLE, vòng lặp và allocation |
| CPU thấp, request treo | Thread dump, lock owner, Future, queue, I/O timeout |
| Nhiều thread BLOCKED | Monitor owner, critical section và lock ordering |
| Nhiều thread WAITING/parking | Lock/AQS, Condition, Future, queue và predicate |
| Active worker bằng max, queue tăng | ThreadPoolExecutor metrics, task duration và downstream |
| Số thread tăng liên tục | ThreadFactory, executor lifecycle, task không kết thúc |
| Chỉ một số request chậm | Correlation ID, trace, pool/connection contention theo endpoint |
| Virtual thread nhiều nhưng platform thread ít | Virtual thread dump/JFR, pinning và giới hạn tài nguyên |

## 15. Bài tập tự kiểm tra

### Bài 1: BLOCKED hay WAITING?

Một thread chờ vào synchronized method vì thread khác đang giữ monitor. Trạng thái thường thấy là gì?

**Đáp án:** BLOCKED. Nếu chờ ReentrantLock dựa trên AQS, thread thường được park và xuất hiện WAITING hoặc TIMED_WAITING.

### Bài 2: RUNNABLE có chắc dùng CPU?

Thread ở RUNNABLE nhưng CPU time gần như không tăng. Có thể kết luận nó đang tính toán không?

**Đáp án:** Không. Nó có thể đang chờ tài nguyên ở native call hoặc hệ điều hành. Cần đối chiếu stack, CPU time delta và JFR.

### Bài 3: Deadlock do Future

Một pool có một worker. Task chạy trên worker submit task con vào cùng pool rồi gọi get(). Vì sao có thể treo?

**Đáp án:** Worker duy nhất bị chiếm bởi task cha đang chờ; task con nằm trong queue và không có worker chạy. Đây là pool starvation/dependency deadlock, có thể không được findDeadlockedThreads() phát hiện.

### Bài 4: Tại sao cần nhiều thread dump?

Một thread ở WAITING trong một dump. Có đủ bằng chứng để kết luận deadlock không?

**Đáp án:** Chưa. Nó có thể đang chờ hợp lệ. Lấy nhiều dump theo thời gian, kiểm tra lock owner, predicate, stack có tiến triển và metrics liên quan.

### Bài 5: findDeadlockedThreads

findDeadlockedThreads() trả null. Có thể khẳng định ứng dụng không có deadlock không?

**Đáp án:** Không. API tìm chu trình monitor/ownable synchronizer trong phạm vi hỗ trợ. Nó không phát hiện mọi dependency cycle qua Future, queue hoặc hệ thống bên ngoài.

### Bài 6: Queue tăng liên tục

ThreadPoolExecutor có active count bằng maximum và queue tăng trong nhiều phút. Nên chỉ tăng maximum pool size?

**Đáp án:** Chưa. Trước tiên xem task duration, CPU, downstream, connection pool và rejection. Tăng worker có thể làm downstream quá tải hơn. Cần giới hạn queue/backpressure và xử lý nguyên nhân.

### Bài 7: Sleep trong synchronized

Một thread gọi Thread.sleep() trong synchronized block. Thread khác có thể lấy monitor đó trong lúc thread đầu sleep không?

**Đáp án:** Không. Sleep không nhả monitor. Nếu cần chờ điều kiện, dùng wait() đúng monitor hoặc Condition.await() đúng lock và luôn kiểm tra predicate trong while.

### Bài 8: Virtual thread chờ

Một hệ thống có nhiều virtual thread ở WAITING. Điều đó có tự động chứng minh carrier pool bị cạn không?

**Đáp án:** Không. Virtual thread có thể park mà không chiếm carrier. Cần xem thread dump/JFR, pinning, downstream và giới hạn tài nguyên thực tế.

## 16. Tài liệu đối chiếu

- [Java SE 25 API — Thread.State](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.State.html): các trạng thái thread.
- [Java SE 25 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): CPU time, contention và deadlock detection.
- [Java SE 25 API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html): stack, lock owner, monitor và synchronizer đang giữ.
- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): pool sizing, queue, metrics và rejection.
- [Java SE 25 API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): park/unpark.
- [JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html): phân tích recording Java Flight Recorder.
- [jcmd command documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): lệnh chẩn đoán JVM đang chạy.

**Ghi nhớ:** Đọc trạng thái thread cùng stack, lock owner và số liệu theo thời gian. Deadlock là chu trình chờ; pool exhaustion là thiếu worker khả dụng; starvation là thiếu cơ hội tiến triển; livelock là hoạt động lặp lại nhưng không hoàn tất. Dùng thread dump, ThreadMXBean, jcmd, JFR và metrics của executor để tìm nguyên nhân trước khi thay đổi cấu hình.
