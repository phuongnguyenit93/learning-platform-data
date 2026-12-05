# ThreadMXBean, ThreadInfo và thông tin luồng

## 1. Vai trò của ThreadMXBean trong giám sát JVM

Khi ứng dụng Java có nhiều luồng, chỉ biết số lượng thread là chưa đủ để tìm nguyên nhân chậm, treo hoặc tranh chấp khóa. Cần biết thread đang ở trạng thái nào, đang chờ khóa nào, stack trace đi qua đâu, CPU time tăng ra sao và có chu trình deadlock hay không.

Java Management API cung cấp `ThreadMXBean` để quan sát hệ thống thread của JVM. Đối tượng này lấy thông tin quản lý từ JVM, còn `ThreadInfo` biểu diễn snapshot thông tin của một thread tại thời điểm truy vấn.

Hai API được đưa vào Java 5 và vẫn hữu ích trong Java hiện đại. Tuy nhiên, trên JDK hiện đại, ThreadMXBean giám sát platform threads; nó không giám sát virtual threads. Đây là giới hạn quan trọng khi phân tích ứng dụng dùng virtual thread.

## 2. Lấy ThreadMXBean từ ManagementFactory

JVM có một ThreadMXBean đại diện cho hệ thống thread. Lấy instance bằng `ManagementFactory.getThreadMXBean()`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threadBean =
        ManagementFactory.getThreadMXBean();

System.out.println("Live platform threads: "
        + threadBean.getThreadCount());
System.out.println("Peak platform threads: "
        + threadBean.getPeakThreadCount());
System.out.println("Daemon platform threads: "
        + threadBean.getDaemonThreadCount());
```

Không tự tạo implementation ThreadMXBean. Đây là management interface do JVM cung cấp. Có thể truy cập cùng MXBean qua platform MBeanServer bằng JMX nếu hệ thống cần giám sát từ tiến trình quản trị bên ngoài.

## 3. ThreadMXBean và ThreadInfo khác nhau thế nào?

| Thành phần | Vai trò |
|---|---|
| `ThreadMXBean` | API truy vấn số liệu và thông tin thread của JVM |
| `ThreadInfo` | Snapshot thông tin của một thread, gồm state, lock, stack trace và counters |
| `LockInfo` | Mô tả lock mà thread đang chờ hoặc synchronizer đang sở hữu |
| `MonitorInfo` | Mô tả object monitor đang được thread giữ |
| `ManagementFactory` | Điểm truy cập các management bean của JVM |

ThreadMXBean thực hiện truy vấn. ThreadInfo chứa dữ liệu trả về tại một thời điểm; nó không phải đối tượng Thread đang chạy và không cung cấp quyền điều khiển thread.

Không dùng ThreadInfo để quyết định đồng bộ hóa ứng dụng. Thông tin có thể thay đổi ngay sau khi snapshot được tạo.

## 4. Các số liệu tổng quan về thread

Các metric cơ bản:

| Method | Ý nghĩa |
|---|---|
| `getThreadCount()` | Số platform thread hiện còn sống |
| `getPeakThreadCount()` | Số platform thread sống đồng thời cao nhất kể từ khi JVM khởi động hoặc reset peak |
| `getTotalStartedThreadCount()` | Tổng số platform thread đã được tạo và start |
| `getDaemonThreadCount()` | Số platform thread daemon hiện còn sống |
| `getAllThreadIds()` | ID của các platform thread đang sống |

Các số liệu này hữu ích để phát hiện thread leak, thread pool tăng bất thường hoặc số thread vượt dự kiến. Tổng số thread đã start là counter tích lũy, còn thread count là gauge tại thời điểm gọi.

Trên JDK hiện đại, các số liệu trên không bao gồm virtual threads. Không dùng chúng để suy ra tổng số tác vụ đồng thời khi ứng dụng chạy virtual thread.

## 5. Liệt kê thread ID đang sống

`getAllThreadIds()` trả về các ID của platform thread đang sống tại thời điểm truy vấn:

```java
long[] ids = threadBean.getAllThreadIds();

System.out.println("Platform thread IDs:");
for (long id : ids) {
    System.out.println(id);
}
```

ID thread là số dương và duy nhất trong vòng đời của thread. Sau khi thread kết thúc, JVM có thể tái sử dụng ID đó cho thread khác. Vì vậy không lưu thread ID như một định danh vĩnh viễn trong hệ thống telemetry.

Kết quả là snapshot; một thread có thể kết thúc ngay sau khi danh sách được trả về. Khi truy vấn ThreadInfo theo ID, cần xử lý phần tử null.

## 6. Lấy ThreadInfo theo ID

`getThreadInfo(long id)` trả về thông tin cơ bản mà không lấy stack trace:

```java
long[] ids = threadBean.getAllThreadIds();

for (long id : ids) {
    ThreadInfo info = threadBean.getThreadInfo(id);

    if (info == null) {
        continue;
    }

    System.out.println(
            info.getThreadName() + " / " + info.getThreadState());
}
```

Overload này tương đương truy vấn stack depth bằng 0. Nếu thread đã kết thúc, ID không tồn tại hoặc ID thuộc virtual thread trên JDK hiện đại, method có thể trả về null.

Để tránh race giữa liệt kê ID và đọc thông tin, luôn kiểm tra null trước khi truy cập ThreadInfo.

## 7. Lấy stack trace có giới hạn độ sâu

`getThreadInfo(long id, int maxDepth)` cho phép giới hạn số stack frame:

```java
for (long id : threadBean.getAllThreadIds()) {
    ThreadInfo info = threadBean.getThreadInfo(id, 32);

    if (info == null) {
        continue;
    }

    System.out.println(info.getThreadName());

    for (StackTraceElement frame : info.getStackTrace()) {
        System.out.println("    at " + frame);
    }
}
```

`maxDepth` bằng 0 nghĩa là không lấy stack trace. Dùng `Integer.MAX_VALUE` để yêu cầu toàn bộ stack, nhưng với nhiều thread điều này có thể tạo lượng dữ liệu lớn.

Đặt độ sâu vừa đủ cho mục tiêu chẩn đoán. Một stack trace ngắn thường đã cho biết thread đang ở method nào và đường gọi chính.

## 8. Lấy nhiều ThreadInfo trong một lần gọi

Nếu cần snapshot nhiều thread, dùng overload nhận mảng ID:

```java
long[] ids = threadBean.getAllThreadIds();

ThreadInfo[] infos = threadBean.getThreadInfo(ids, 64);

for (ThreadInfo info : infos) {
    if (info == null) {
        continue;
    }

    System.out.println(
            info.getThreadId() + " "
            + info.getThreadName() + " "
            + info.getThreadState());
}
```

Mảng kết quả giữ thứ tự tương ứng với mảng ID đầu vào. Phần tử null có nghĩa thread không còn tồn tại hoặc không được hỗ trợ trong lần truy vấn đó.

Batch query giúp code gọn hơn và tránh gọi riêng từng ID. Dù vậy, đây vẫn là snapshot của nhiều thread; không đảm bảo tất cả trạng thái được quan sát tại cùng một thời điểm tuyệt đối.

## 9. Đọc trạng thái thread

`ThreadInfo.getThreadState()` trả về `Thread.State`:

| State | Ý nghĩa chẩn đoán |
|---|---|
| `NEW` | Thread chưa được start |
| `RUNNABLE` | Thread đang thực thi hoặc có thể được JVM/OS lập lịch |
| `BLOCKED` | Thread đang chờ monitor để vào synchronized block/method |
| `WAITING` | Thread đang chờ vô thời hạn một điều kiện hoặc tín hiệu |
| `TIMED_WAITING` | Thread đang chờ với timeout |
| `TERMINATED` | Thread đã kết thúc |

ThreadMXBean chỉ truy vấn thread đang sống nên thường không trả về ThreadInfo cho thread TERMINATED. State là trạng thái quan sát tại thời điểm snapshot, không phải trạng thái cố định.

`RUNNABLE` không đồng nghĩa thread chắc chắn đang tiêu thụ CPU. Thread có thể ở trong native call hoặc chờ một tài nguyên bên dưới JVM. Hãy kết hợp CPU time, stack trace và dữ liệu hệ điều hành khi chẩn đoán.

## 10. Đọc lock mà thread đang chờ

`ThreadInfo.getLockInfo()` cho biết lock mà thread đang chờ nếu có. `getLockOwnerId()` và `getLockOwnerName()` cung cấp thông tin thread sở hữu lock:

```java
ThreadInfo info = threadBean.getThreadInfo(threadId, 32);

if (info != null) {
    System.out.println("Thread: " + info.getThreadName());
    System.out.println("State: " + info.getThreadState());
    System.out.println("Waiting for: " + info.getLockInfo());
    System.out.println("Owner ID: " + info.getLockOwnerId());
    System.out.println("Owner name: " + info.getLockOwnerName());
}
```

Owner ID có thể là -1 nếu không có owner xác định. LockInfo cũng có thể null khi thread không chờ lock.

Đây là thông tin quan trọng để lần theo chuỗi thread đang chờ nhau. Tuy nhiên, không phải mọi trạng thái WAITING đều là tranh chấp lock; thread có thể đang chờ condition, queue hoặc một sự kiện khác.

## 11. Phân biệt monitor và ownable synchronizer

Java có nhiều cơ chế đồng bộ:

- Object monitor được sử dụng bởi `synchronized`.
- Ownable synchronizer được dùng bởi một số lock explicit như `ReentrantLock`.
- Một số trạng thái park có thể liên quan `LockSupport` hoặc `Condition`.

ThreadInfo có thể cung cấp hai loại thông tin:

| API | Thông tin |
|---|---|
| `getLockedMonitors()` | Các object monitor thread hiện đang giữ |
| `getLockedSynchronizers()` | Các ownable synchronizer thread hiện đang giữ |
| `getLockInfo()` | Lock mà thread đang chờ |
| `getLockOwnerId()` | ID thread sở hữu lock đang chờ |

Thông tin monitor và synchronizer được bổ sung từ Java 6. Trước khi yêu cầu chúng, kiểm tra khả năng hỗ trợ qua ThreadMXBean.

## 12. Lấy stack trace cùng lock details

Có thể yêu cầu stack trace và thông tin lock trong cùng truy vấn:

```java
long[] ids = threadBean.getAllThreadIds();

boolean monitorDetails =
        threadBean.isObjectMonitorUsageSupported();
boolean synchronizerDetails =
        threadBean.isSynchronizerUsageSupported();

ThreadInfo[] infos = threadBean.getThreadInfo(
        ids,
        monitorDetails,
        synchronizerDetails);

for (ThreadInfo info : infos) {
    if (info == null) {
        continue;
    }

    System.out.println(info);
}
```

Overload lấy monitor và synchronizer được bổ sung từ Java 6. Nếu JVM không hỗ trợ một loại monitoring được yêu cầu, method có thể ném UnsupportedOperationException.

Kiểm tra `isObjectMonitorUsageSupported()` và `isSynchronizerUsageSupported()` trước khi bật các cờ tương ứng. Không giả định mọi JVM hoặc provider có cùng năng lực.

## 13. Kiểm tra khả năng monitor và synchronizer

`ThreadMXBean` cung cấp các method capability:

```java
boolean monitorSupported =
        threadBean.isObjectMonitorUsageSupported();

boolean synchronizerSupported =
        threadBean.isSynchronizerUsageSupported();

System.out.println("Monitor monitoring: " + monitorSupported);
System.out.println("Synchronizer monitoring: " + synchronizerSupported);
```

Nếu monitor monitoring không được hỗ trợ, không gọi overload yêu cầu lockedMonitors=true. Tương tự, chỉ yêu cầu lockedSynchronizers=true khi ownable synchronizer monitoring được hỗ trợ.

Capability phụ thuộc JVM implementation. Code giám sát portable nên kiểm tra capability và giảm mức chi tiết có chủ đích thay vì giả định mọi tính năng đều có.

## 14. Dump toàn bộ platform threads

`dumpAllThreads` lấy ThreadInfo của tất cả platform thread đang sống, bao gồm stack trace và thông tin đồng bộ theo cờ được truyền:

```java
ThreadInfo[] infos = threadBean.dumpAllThreads(
        false,  // Không lấy locked monitors.
        false); // Không lấy locked synchronizers.

for (ThreadInfo info : infos) {
    System.out.println(info);
}
```

Overload cơ bản có từ Java 6. Trên JDK hiện đại có overload cho phép giới hạn stack depth. Dump toàn bộ thread có thể tốn tài nguyên và tạo lượng dữ liệu lớn, nên chỉ gọi theo chu kỳ chẩn đoán hợp lý hoặc khi có dấu hiệu bất thường.

`dumpAllThreads` trong JDK hiện đại chỉ dump platform threads; virtual threads không có trong kết quả.

## 15. Giới hạn độ sâu khi dump toàn bộ thread

Trên JDK hiện đại, overload có maxDepth cho phép giới hạn stack trace:

```java
ThreadInfo[] infos = threadBean.dumpAllThreads(
        false,
        false,
        24);

for (ThreadInfo info : infos) {
    System.out.println(
            info.getThreadName() + " " + info.getThreadState());

    for (StackTraceElement frame : info.getStackTrace()) {
        System.out.println("    at " + frame);
    }
}
```

Overload ba tham số là API được bổ sung từ Java 10. Nếu code cần chạy trên Java 5 hoặc Java 8, dùng overload tương thích của runtime mục tiêu và tự giới hạn stack depth bằng các method getThreadInfo phù hợp.

Không nhầm `maxDepth` với giới hạn số thread. Nó chỉ giới hạn số stack frame lấy cho mỗi ThreadInfo.

## 16. ThreadInfo là snapshot, không phải đối tượng sống

ThreadInfo biểu diễn trạng thái quan sát được tại thời điểm truy vấn. Ngay sau khi method trả về, thread có thể:

- Chuyển từ RUNNABLE sang WAITING.
- Nhận được lock và tiếp tục chạy.
- Kết thúc.
- Chuyển sang một stack trace khác.
- Giải phóng lock hoặc chuyển sang lock khác.

Vì vậy, không dùng snapshot để đưa ra quyết định đồng bộ hóa như "thread này chắc chắn đang giữ lock". Dùng lock/condition/concurrent primitive trong logic ứng dụng; ThreadInfo dành cho monitoring và troubleshooting.

Khi cần hiểu xu hướng, lấy nhiều snapshot theo khoảng thời gian và so sánh thay đổi, nhưng tránh polling quá dày.

## 17. Tìm deadlock chỉ với object monitor

`findMonitorDeadlockedThreads()` tìm chu trình deadlock do các platform thread chờ object monitor mà thread khác trong chu trình đang giữ:

```java
long[] deadlockedIds =
        threadBean.findMonitorDeadlockedThreads();

if (deadlockedIds != null) {
    ThreadInfo[] infos;
    if (threadBean.isObjectMonitorUsageSupported()) {
        infos = threadBean.getThreadInfo(deadlockedIds, true, false);
    } else {
        infos = threadBean.getThreadInfo(deadlockedIds, 64);
    }

    for (ThreadInfo info : infos) {
        if (info != null) {
            System.out.println(info);
        }
    }
} else {
    System.out.println("No monitor deadlock detected");
}
```

Method này hữu ích cho deadlock liên quan synchronized monitor. Nó không phát hiện mọi loại deadlock có thể xảy ra trong ứng dụng.

Để tìm deadlock có cả ownable synchronizers như ReentrantLock, dùng `findDeadlockedThreads()` khi JVM hỗ trợ.

## 18. Tìm deadlock gồm monitor và ownable synchronizer

`findDeadlockedThreads()` tìm chu trình deadlock liên quan object monitor hoặc ownable synchronizer:

```java
if (threadBean.isSynchronizerUsageSupported()) {
    long[] deadlockedIds =
            threadBean.findDeadlockedThreads();

    if (deadlockedIds != null) {
        boolean monitorDetails =
                threadBean.isObjectMonitorUsageSupported();
        boolean synchronizerDetails =
                threadBean.isSynchronizerUsageSupported();

        ThreadInfo[] infos = threadBean.getThreadInfo(
                deadlockedIds,
                monitorDetails,
                synchronizerDetails);

        for (ThreadInfo info : infos) {
            if (info != null) {
                System.out.println(info);
            }
        }
    }
}
```

Method này được bổ sung từ Java 6. Nó có thể ném UnsupportedOperationException nếu JVM không hỗ trợ ownable synchronizer monitoring.

Trong JDK hiện đại, phát hiện deadlock của ThreadMXBean chỉ xét platform threads; chu trình có virtual thread không được phát hiện bởi các method này. Đây là lý do cần dùng thêm thread dump và công cụ chẩn đoán phù hợp khi ứng dụng dùng virtual threads.

## 19. Deadlock detection không phải cơ chế đồng bộ hóa

Các method tìm deadlock được thiết kế cho troubleshooting, không dùng làm cơ chế điều khiển đồng bộ hóa. Việc kiểm tra có thể tốn chi phí và kết quả chỉ phản ánh trạng thái tại thời điểm truy vấn.

Không xây logic như:

1. Gọi findDeadlockedThreads.
2. Nếu có kết quả thì tự động unlock hoặc sửa lock.
3. Tiếp tục truy cập dữ liệu dùng chung.

ThreadMXBean không cung cấp thao tác giải phóng lock của thread khác. Cách khắc phục phải nằm trong thiết kế lock, thứ tự lấy khóa, timeout, cancellation và recovery logic của ứng dụng.

## 20. Đếm số lần blocked và waited

ThreadInfo có các counter:

| Method | Ý nghĩa |
|---|---|
| `getBlockedCount()` | Số lần thread ở trạng thái BLOCKED để vào/re-enter monitor |
| `getWaitedCount()` | Số lần thread ở WAITING hoặc TIMED_WAITING |
| `getBlockedTime()` | Thời gian tích lũy ở trạng thái BLOCKED, tính bằng millisecond |
| `getWaitedTime()` | Thời gian tích lũy ở WAITING/TIMED_WAITING, tính bằng millisecond |

Blocked/waited count hữu ích để tìm thread thường xuyên tranh chấp monitor hoặc chờ điều kiện. Time metrics cần thread contention monitoring được hỗ trợ và bật; nếu disabled, getBlockedTime/getWaitedTime có thể trả -1.

Đây là số liệu tích lũy từ khi thread contention monitoring được bật hoặc từ lần bật lại gần nhất, không phải thời gian của riêng request hiện tại.

## 21. Bật thread contention monitoring

Trước khi bật, kiểm tra capability:

```java
if (threadBean.isThreadContentionMonitoringSupported()) {
    if (!threadBean.isThreadContentionMonitoringEnabled()) {
        threadBean.setThreadContentionMonitoringEnabled(true);
    }
}
```

Contention monitoring có thể tạo overhead tùy JVM. Không bật mặc định trong mọi ứng dụng chỉ để thu thập một metric ít dùng; hãy đo overhead trên workload thực tế và có chính sách bật/tắt rõ ràng.

Khi tắt rồi bật lại, các time counter liên quan được tính lại từ thời điểm bật. Nếu lưu dữ liệu lâu dài, ghi nhận thời điểm thay đổi cấu hình để không diễn giải sai delta.

## 22. Đọc blocked/waited time đúng cách

Ví dụ đọc thời gian tích lũy:

```java
if (threadBean.isThreadContentionMonitoringSupported()
        && threadBean.isThreadContentionMonitoringEnabled()) {

    ThreadInfo info = threadBean.getThreadInfo(threadId);

    if (info != null) {
        long blockedMillis = info.getBlockedTime();
        long waitedMillis = info.getWaitedTime();

        System.out.println("blocked ms=" + blockedMillis);
        System.out.println("waited ms=" + waitedMillis);
    }
}
```

Trong ví dụ thực tế, lấy ThreadInfo có stack depth hoặc lock details nếu cần điều tra thêm. Các giá trị time là millisecond và có tính xấp xỉ; không diễn giải như timer chính xác cho từng thao tác.

Nếu metric trả -1, kiểm tra trạng thái contention monitoring và khả năng hỗ trợ thay vì coi đó là thời gian âm thực tế.

## 23. Đo CPU time của một thread

ThreadMXBean có thể đo CPU time cho platform thread nếu JVM hỗ trợ:

```java
if (threadBean.isThreadCpuTimeSupported()) {
    if (!threadBean.isThreadCpuTimeEnabled()) {
        threadBean.setThreadCpuTimeEnabled(true);
    }

    long cpuNanos = threadBean.getThreadCpuTime(threadId);
    long userNanos = threadBean.getThreadUserTime(threadId);

    System.out.println("CPU ns=" + cpuNanos);
    System.out.println("User ns=" + userNanos);
}
```

CPU time là tổng thời gian CPU thread đã sử dụng, tính bằng nanosecond; user time là phần chạy ở user mode. Độ phân giải được biểu diễn theo nanosecond nhưng không đảm bảo độ chính xác thực tế đến nanosecond.

Method có thể trả -1 nếu không hỗ trợ, đã bị tắt hoặc thread ID không còn hợp lệ. Không nhầm CPU time với elapsed/wall-clock time.

## 24. So sánh CPU time giữa hai lần lấy mẫu

Để quan sát xu hướng, lấy CPU time ở hai thời điểm và tính delta:

```java
long before = threadBean.getThreadCpuTime(threadId);

// Chờ hoặc thực hiện khoảng quan sát được quản lý bởi ứng dụng.

long after = threadBean.getThreadCpuTime(threadId);

if (before >= 0 && after >= before) {
    long consumedNanos = after - before;
    System.out.println("CPU consumed ns=" + consumedNanos);
}
```

Delta chỉ có ý nghĩa khi cả hai lần đọc cùng đại diện cho một thread còn sống và cùng ID chưa bị tái sử dụng. Với hệ thống giám sát, gắn timestamp và xử lý trường hợp thread kết thúc giữa hai mẫu.

CPU time tăng nhanh trong khi wall-clock tăng ít có thể gợi ý thread CPU-bound. CPU time thấp nhưng blocked/waited time tăng có thể gợi ý thread đang chờ lock hoặc tài nguyên.

## 25. Đo CPU time của thread hiện tại

Có thể đo CPU time của thread đang thực thi bằng `getCurrentThreadCpuTime()`:

```java
if (threadBean.isCurrentThreadCpuTimeSupported()) {
    long start = threadBean.getCurrentThreadCpuTime();

    performOperation();

    long elapsedCpuNanos =
            threadBean.getCurrentThreadCpuTime() - start;

    System.out.println("Current thread CPU ns="
            + elapsedCpuNanos);
}
```

Đây là CPU time của thread hiện tại, không phải wall-clock duration của thao tác. Nếu thao tác chờ I/O, sleep hoặc lock, wall-clock có thể tăng trong khi CPU time gần như không tăng.

Không dùng CPU time làm benchmark duy nhất; hiệu năng end-to-end cần đo cả latency, throughput, allocation, GC và hoạt động I/O.

## 26. Giám sát thread pool bằng ThreadMXBean

ThreadMXBean quan sát thread của toàn JVM, không biết trực tiếp thread nào thuộc executor nào. Có thể kết hợp thread name convention và các metric executor để phân tích:

- Số platform thread đang sống.
- Tên thread worker.
- Trạng thái BLOCKED/WAITING/RUNNABLE.
- Stack trace đang chạy task nào.
- CPU time theo thread ID.
- Blocked/waited counters.

Không suy luận queue length hoặc task backlog chỉ từ ThreadMXBean. Hãy lấy số liệu riêng từ ThreadPoolExecutor như active count, pool size, queue size và completed task count khi ứng dụng dùng executor đó.

Đặt thread name có quy ước giúp phân nhóm khi đọc ThreadInfo, nhưng tên không phải định danh duy nhất.

## 27. Phân tích stack trace theo pattern

Một stack trace có thể cho biết thread đang làm gì:

| Dấu hiệu stack | Hướng điều tra |
|---|---|
| Nhiều thread cùng ở một synchronized method | Có thể tranh chấp monitor |
| Thread ở LockSupport.park | Có thể đang chờ lock/condition hoặc queue |
| Thread ở socket read | Có thể đang chờ I/O |
| Thread lặp trong cùng đoạn xử lý | Có thể busy loop hoặc CPU-bound |
| Nhiều worker chờ queue | Kiểm tra producer, backlog và executor |
| Một thread giữ lock, nhiều thread chờ nó | Kiểm tra critical section và lock owner |

Stack trace là manh mối, không phải kết luận. Ví dụ LockSupport.park được nhiều concurrency primitive sử dụng; phải kết hợp LockInfo, owner và stack trace của thread liên quan.

## 28. Snapshot định kỳ và phân tích xu hướng

Một lần snapshot có thể bỏ lỡ vấn đề ngắn hạn. Hệ thống monitoring thường lấy mẫu theo chu kỳ vừa phải và so sánh:

- Thread count và peak thread count.
- Thread ID/name/state.
- BlockedCount và waitedCount delta.
- CPU time delta.
- Lock owner và stack trace khi có bất thường.
- Deadlock detection theo nhu cầu vận hành.

Không dump stack trace toàn bộ thread ở tần suất quá cao. Chi phí truy vấn, lượng log và overhead có thể tự làm thay đổi hệ thống đang được đo.

Với giám sát liên tục cần timeline và profiling chi tiết, cân nhắc Java Flight Recorder thay vì polling mọi thông tin qua ThreadMXBean.

## 29. ThreadMXBean và virtual threads

Virtual threads được đưa vào Java hiện đại để hỗ trợ nhiều tác vụ đồng thời với chi phí thấp hơn platform threads. Tuy nhiên, ThreadMXBean hiện không quản lý hoặc giám sát virtual threads.

Điều đó có nghĩa:

- getThreadCount/getPeakThreadCount không bao gồm virtual threads.
- getAllThreadIds chỉ trả ID platform threads.
- getThreadInfo với ID virtual thread không trả thông tin thread đó.
- dumpAllThreads không bao gồm virtual threads.
- findDeadlockedThreads không phát hiện chu trình có virtual threads.

Không dùng ThreadMXBean làm nguồn duy nhất để quan sát ứng dụng dùng virtual threads. Kết hợp JFR, thread dump bằng công cụ JDK và metric ở tầng executor/request.

## 30. Công cụ hiện đại để quan sát virtual threads

Với JDK hỗ trợ virtual threads, có thể dùng thread dump và JFR:

```text
# Thread dump dạng text
jcmd <pid> Thread.dump_to_file -format=text threads.txt

# Thread dump dạng JSON
jcmd <pid> Thread.dump_to_file -format=json threads.json

# Xem các virtual-thread events trong JFR recording
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed recording.jfr
```

Thread dump bằng jcmd trên JDK hiện đại có thể bao gồm cả platform và virtual threads. JFR cung cấp event về vòng đời virtual thread, pinning và submit failure khi các event được bật theo cấu hình tương ứng.

Virtual threads được chuẩn hóa từ JDK 21; các lệnh dump và JFR event trong ví dụ dành cho JDK có hỗ trợ virtual threads. Khi vận hành trên bản JDK khác, kiểm tra command help và danh sách event của runtime thực tế.

Không nhầm thread dump với snapshot ThreadMXBean: đây là các công cụ có phạm vi và format khác nhau. Kiểm tra JDK version và tài liệu công cụ trước khi tự động hóa lệnh vận hành.

## 31. Bảo mật khi xuất ThreadInfo và thread dump

Thread name, stack trace, class/method name, lock và trạng thái request có thể tiết lộ thông tin nội bộ. Không mặc định xuất toàn bộ thread dump ra endpoint công khai hoặc log không kiểm soát.

Một số nguyên tắc:

- Chỉ cho operator/diagnostic role được truy cập dữ liệu thread.
- Bảo vệ JMX remote endpoint bằng authentication, authorization và TLS.
- Giới hạn số lần dump và kích thước output.
- Không ghi credential, token hoặc dữ liệu nhạy cảm vào thread name.
- Lưu thread dump theo retention và access policy.
- Tránh gửi stack trace chi tiết cho người dùng cuối.

Monitoring là một bề mặt quản trị. Cần áp dụng quyền truy cập phù hợp với độ nhạy của dữ liệu runtime.

## 32. Ví dụ báo cáo thread bất thường

Ví dụ dưới đây in thread có trạng thái BLOCKED và vị trí đang chờ lock:

```java
ThreadInfo[] infos = threadBean.dumpAllThreads(false, false);

for (ThreadInfo info : infos) {
    if (info == null
            || info.getThreadState() != Thread.State.BLOCKED) {
        continue;
    }

    System.out.println("Blocked thread: "
            + info.getThreadName()
            + " id=" + info.getThreadId()
            + " lock=" + info.getLockInfo()
            + " owner=" + info.getLockOwnerName());

    for (StackTraceElement frame : info.getStackTrace()) {
        System.out.println("    at " + frame);
    }
}
```

Đây là ví dụ troubleshooting, không phải thuật toán tự sửa deadlock. Nếu cần lock details của ownable synchronizer hoặc monitor đang giữ, dùng overload có flags sau khi kiểm tra capability.

Không chạy báo cáo nặng ở mỗi request. Đưa nó vào diagnostic endpoint có xác thực hoặc cơ chế thu thập theo sự kiện.

## 33. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Coi ThreadInfo là Thread đang chạy | Dùng snapshot để điều khiển thread | Chỉ dùng cho monitoring |
| Không kiểm tra ThreadInfo null | NullPointerException khi thread kết thúc | Kiểm tra null sau mỗi truy vấn |
| Dùng thread ID như định danh vĩnh viễn | Nhầm thread sau khi ID được tái sử dụng | Gắn thời điểm và xử lý vòng đời |
| Nhầm RUNNABLE với đang dùng CPU | Chẩn đoán sai CPU saturation | Kết hợp CPU time và stack |
| Không bật contention monitoring nhưng đọc time | getBlockedTime/getWaitedTime có thể là -1 | Kiểm tra support/enabled |
| Bật contention monitoring không đo overhead | Tăng chi phí runtime | Chỉ bật theo nhu cầu và benchmark |
| Chỉ dùng findMonitorDeadlockedThreads | Bỏ sót deadlock qua ReentrantLock | Dùng findDeadlockedThreads khi hỗ trợ |
| Không kiểm tra synchronizer support | UnsupportedOperationException | Kiểm tra capability trước |
| Dump toàn bộ stack quá thường xuyên | Overhead và log quá lớn | Giới hạn depth/tần suất |
| Coi thread count là tất cả thread | Bỏ sót virtual threads | Dùng JFR/jcmd cho virtual threads |
| Dùng ThreadMXBean để sửa deadlock | Không có quyền giải phóng lock | Sửa thiết kế đồng bộ hóa |
| Expose JMX/thread dump công khai | Rò rỉ thông tin runtime | Bảo vệ endpoint và quyền truy cập |

## 34. Bài thực hành

**Bối cảnh:** Một service Java có executor xử lý request. Một số request chậm bất thường và có lúc worker bị BLOCKED.

### Bài A — Thu thập thread snapshot

1. Lấy ThreadMXBean từ ManagementFactory.
2. Đọc thread count, peak count và total started count.
3. Lấy toàn bộ thread ID.
4. Lấy ThreadInfo với stack depth giới hạn.
5. Bỏ qua phần tử null và in name/state.

### Bài B — Phân tích lock contention

1. Kiểm tra monitor/synchronizer support.
2. Lấy ThreadInfo cùng lock details.
3. Nhóm thread theo state BLOCKED.
4. Đọc lock owner và stack trace.
5. Xác định critical section gây contention.

### Bài C — CPU time và contention metrics

1. Kiểm tra CPU time support/enabled.
2. Đo CPU time hai lần và tính delta.
3. Bật contention monitoring trong môi trường thử nghiệm.
4. So sánh blocked/waited count/time.
5. Đo overhead khi bật và tắt monitoring.

### Bài D — Deadlock diagnostics

1. Tạo tình huống deadlock monitor trong môi trường test.
2. Gọi findMonitorDeadlockedThreads.
3. Tạo tình huống deadlock với ownable synchronizer nếu provider hỗ trợ.
4. Gọi findDeadlockedThreads.
5. In stack trace và lock owner để tìm chu trình.

### Bài E — Virtual thread và công cụ hiện đại

1. Tạo workload dùng virtual threads trên JDK hỗ trợ.
2. So sánh ThreadMXBean thread count với số tác vụ virtual thread.
3. Tạo thread dump bằng jcmd.
4. Thu JFR event liên quan virtual thread.
5. Xác định dữ liệu nào cần lấy từ MXBean, JFR và công cụ ngoài.

**Tiêu chí hoàn thành:** lấy được snapshot ThreadInfo, đọc state/stack/lock, hiểu CPU và contention metrics, phát hiện deadlock có giới hạn, và biết ThreadMXBean không bao gồm virtual threads trên JDK hiện đại.

## 35. Ghi nhớ trọng tâm

- `ManagementFactory.getThreadMXBean()` trả về management bean của hệ thống thread JVM.
- `ThreadMXBean` cung cấp thread counts, thread IDs, CPU time, contention monitoring và deadlock detection.
- `ThreadInfo` là snapshot gồm tên, ID, state, stack trace, lock owner và synchronization statistics.
- Thread ID duy nhất trong vòng đời thread nhưng có thể được tái sử dụng sau khi thread kết thúc.
- getThreadInfo có thể trả null nếu thread không còn sống hoặc ID không được hỗ trợ.
- maxDepth giúp giới hạn stack trace và lượng dữ liệu chẩn đoán.
- getLockedMonitors/getLockedSynchronizers cần JVM hỗ trợ; các API này có từ Java 6.
- findMonitorDeadlockedThreads chỉ xét object monitor; findDeadlockedThreads xét thêm ownable synchronizers và có từ Java 6.
- Contention time cần monitoring được hỗ trợ và bật; blocked/waited time có thể trả -1 khi disabled.
- CPU time có độ phân giải nanosecond nhưng không đảm bảo độ chính xác nanosecond.
- Deadlock detection và dump thread phục vụ troubleshooting, không dùng để điều khiển đồng bộ hóa.
- ThreadMXBean hiện chỉ quản lý platform threads; virtual threads cần JFR và jcmd/thread dump phù hợp.
- Bảo vệ JMX và thread dump vì stack trace có thể tiết lộ thông tin nội bộ.
- ThreadMXBean và ThreadInfo là API Java 5 vẫn hữu ích trong Java hiện đại khi hiểu rõ phạm vi và giới hạn.

### Tài liệu tham khảo chuẩn

- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [Java SE API — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [Java SE API — LockInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/LockInfo.html)
- [Java SE API — MonitorInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MonitorInfo.html)
- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java Platform — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html)
