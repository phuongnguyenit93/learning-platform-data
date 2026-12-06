# Chẩn đoán chờ khóa bằng thông tin luồng và MXBean

Khi một ứng dụng Java chậm, đứng hoặc có nhiều request không hoàn tất, nguyên nhân có thể là tranh chấp khóa (lock contention), chờ điều kiện hợp lệ, deadlock hoặc một thao tác I/O chậm đang giữ khóa. Để xác định chính xác, cần xem **thread đang làm gì, đang chờ đối tượng nào, ai đang giữ khóa và mã nào tạo ra chuỗi phụ thuộc**. Các số liệu CPU hoặc tổng số thread không đủ để kết luận có deadlock.

Bài thuộc chương **Thực hành tổng hợp** của module `JAVA_VERSION_JAVA5`: hệ thống hóa những nền tảng được đưa vào từ Java 5 và vẫn hữu ích trong Java hiện đại, đặc biệt là concurrency, `Lock`, atomic variables và Java Memory Model. Trọng tâm là `ThreadMXBean`, `ThreadInfo`, lock owner, thread dump, bộ đếm contention, phát hiện deadlock và cách kiểm chứng bản sửa. Chỉ sử dụng các API, công cụ và nguyên tắc còn áp dụng hiện nay; các khả năng xuất hiện từ Java 6/21 sẽ được chỉ rõ, không coi là tính năng có từ Java 5.

## 1. Kịch bản sự cố: request xếp hàng nhưng CPU không cao

Giả sử một service quản lý kho có endpoint cập nhật số lượng hàng. P95 latency tăng từ 20 ms lên 3 giây, nhưng CPU process chỉ ở mức trung bình. Thread dump cho thấy nhiều worker cùng chờ một lock mà một thread khác đang nắm giữ. Thread giữ lock đang thực hiện một lời gọi ra dịch vụ bên ngoài.

Chẩn đoán cần trả lời:

1. Worker đang ở trạng thái `BLOCKED`, `WAITING` hay `TIMED_WAITING`?
2. Thread nào là owner của lock? Có xác định được owner bằng MXBean không?
3. Owner đang ở dòng code nào, đang giữ monitor hay `ReentrantLock`?
4. Các thread có **deadlock cycle** hay chỉ bị chặn vì critical section quá dài?
5. Chờ khóa xảy ra thường xuyên hay chỉ tại một lần lấy snapshot?
6. Thay đổi nào giảm thời gian giữ khóa mà vẫn bảo vệ invariant nghiệp vụ?

## 2. Phân biệt contention, chờ hợp lệ và deadlock

| Hiện tượng | Dấu hiệu | Ý nghĩa |
| --- | --- | --- |
| Lock contention | Nhiều thread chờ cùng monitor hoặc synchronizer | Lock có thể được nhả sau một khoảng thời gian; throughput/latency bị ảnh hưởng |
| Chờ điều kiện | Thread chờ dữ liệu trong queue hoặc `Condition.await()` | Có thể là hành vi bình thường, không nhất thiết lỗi |
| Deadlock | Các thread tạo vòng phụ thuộc giữ/chờ khóa | Không thread nào trong vòng có thể tiếp tục nếu không có can thiệp |
| Starvation | Một thread liên tục không giành được tài nguyên dù hệ thống còn tiến triển | Có thể do fairness, scheduling hoặc mức tranh chấp |
| I/O chậm khi đang giữ lock | Owner chờ disk/network nhưng vẫn giữ lock | Các thread khác bị chặn gián tiếp, không phải deadlock |

Một thread xuất hiện trong trạng thái `WAITING` không tự chứng minh deadlock. Phải xem stack, lock owner và chuỗi phụ thuộc.

## 3. Thread.State cho biết điều gì?

`Thread.State` mô tả trạng thái Java ở thời điểm lấy mẫu:

| Trạng thái | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| `NEW` | Thread chưa start | Chưa thực thi |
| `RUNNABLE` | Có thể đang chạy, chờ CPU hoặc trong native call | Không đồng nghĩa đang chiếm CPU |
| `BLOCKED` | Chờ vào `synchronized` hoặc tái vào monitor | Lock monitor nào, thread nào đang giữ? |
| `WAITING` | `Object.wait()`, `Condition.await()`, `LockSupport.park()`, `Thread.join()` | Có chờ đúng điều kiện và có cơ chế đánh thức? |
| `TIMED_WAITING` | `sleep()`, `wait(timeout)`, `parkNanos()`, `tryLock(timeout)` | Timeout dự kiến, blocker và điều kiện thoát |
| `TERMINATED` | Thread đã kết thúc | Không còn tham gia tranh chấp hiện tại |

**Điểm dễ nhầm:** Chờ lấy `ReentrantLock` thường sử dụng cơ chế park và có thể hiển thị `WAITING` hoặc `TIMED_WAITING`, không nhất thiết `BLOCKED`. `BLOCKED` trong `Thread.State` chỉ trạng thái chờ **object monitor** khi vào/tái vào `synchronized`.

## 4. ThreadMXBean là gì?

`java.lang.management.ThreadMXBean` là MXBean tiêu chuẩn để quan sát và quản lý **platform threads** của JVM. API này được giới thiệu từ Java 5:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();

System.out.println("Live platform threads: "
    + threads.getThreadCount());
System.out.println("Peak platform threads: "
    + threads.getPeakThreadCount());
System.out.println("Total started platform threads: "
    + threads.getTotalStartedThreadCount());
```

Đây là công cụ quan sát, không phải primitive để đồng bộ hóa ứng dụng. Không dùng thread state đọc được từ MXBean làm điều kiện điều khiển chính xác trong thuật toán concurrent.

## 5. Cách lấy ThreadInfo

`ThreadInfo` chứa thông tin của một platform thread: ID, tên, trạng thái, stack trace, lock đang chờ, lock owner, monitor/synchronizer đang giữ và thống kê chờ khi được hỗ trợ.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] ids = bean.getAllThreadIds();
ThreadInfo[] infos = bean.getThreadInfo(ids, 32);

for (ThreadInfo info : infos) {
    if (info == null) {
        continue; // Thread có thể đã kết thúc giữa hai lần đọc.
    }
    System.out.println(info.getThreadName()
        + " #" + info.getThreadId()
        + " state=" + info.getThreadState());
}
```

Đối với thread đã kết thúc hoặc không còn tồn tại tại thời điểm lấy mẫu, phần tử tương ứng có thể là `null`. Không giả định mọi ID lấy từ `getAllThreadIds()` vẫn còn sống ở lời gọi tiếp theo.

## 6. ThreadInfo: các trường quan trọng nhất

| Method | Điều quan sát |
| --- | --- |
| `getThreadName()`, `getThreadId()` | Tên, ID của thread trong snapshot |
| `getThreadState()` | Trạng thái Java tại thời điểm lấy mẫu |
| `getStackTrace()` | Điểm thực thi/call stack |
| `getLockInfo()` | Lock hoặc blocker mà thread hiện chờ, nếu biết |
| `getLockOwnerId()`, `getLockOwnerName()` | Thread owner nếu JVM xác định được |
| `getLockedMonitors()` | Các object monitor đang được giữ khi yêu cầu capture |
| `getLockedSynchronizers()` | Các ownable synchronizer đang được giữ khi yêu cầu capture |
| `getBlockedCount()`, `getBlockedTime()` | Số lần và thời gian chờ vào/tái vào monitor |
| `getWaitedCount()`, `getWaitedTime()` | Số lần và thời gian ở trạng thái chờ thông báo/park |

`getLockOwnerId() == -1` nghĩa là không xác định được owner. Không dùng `getLockOwnerName()` làm khóa định danh duy nhất vì tên thread có thể trùng hoặc đổi.

## 7. Monitor và ownable synchronizer là hai loại khác nhau

- **Object monitor** gắn với `synchronized` và `Object.wait()`.
- **Ownable synchronizer** là đối tượng đồng bộ có khái niệm thread sở hữu, thường gồm `ReentrantLock` và `ReentrantReadWriteLock` thông qua `AbstractOwnableSynchronizer`.
- `Semaphore`, `CountDownLatch` hoặc nhiều cơ chế chờ khác không nhất thiết có một owner thread theo cùng mô hình.

`ThreadInfo.getLockedMonitors()` cho biết monitor đang giữ; `getLockedSynchronizers()` cho biết ownable synchronizer đang giữ. Hai tập không nên bị gộp làm một khái niệm; một thread có thể giữ cả hai loại.

## 8. Kiểm tra capability trước khi lấy lock detail

Việc thu thập owner/monitor/synchronizer detail có thể không được mọi JVM hỗ trợ. Kiểm tra khả năng trước:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

boolean monitors = bean.isObjectMonitorUsageSupported();
boolean synchronizers = bean.isSynchronizerUsageSupported();

ThreadInfo[] dump = bean.dumpAllThreads(
    monitors, synchronizers
);
```

Truyền `true` cho capability không được hỗ trợ có thể ném `UnsupportedOperationException`. `dumpAllThreads` và các overload thu thập lock detail xuất hiện từ Java 6; `ThreadMXBean` cơ bản đã có từ Java 5.

## 9. In snapshot có owner và stack

Ví dụ diagnostic có thể tái sử dụng:

```java
import java.lang.management.*;

public final class ThreadSnapshot {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        boolean monitors = bean.isObjectMonitorUsageSupported();
        boolean synchronizers = bean.isSynchronizerUsageSupported();

        for (ThreadInfo info :
                bean.dumpAllThreads(monitors, synchronizers)) {
            if (info == null) {
                continue;
            }

            System.out.println("Thread " + info.getThreadName()
                + " #" + info.getThreadId()
                + " state=" + info.getThreadState());

            System.out.println("Waiting on: " + info.getLockInfo());
            System.out.println("Owner ID: " + info.getLockOwnerId());
            System.out.println("Owner name: "
                + info.getLockOwnerName());

            for (StackTraceElement frame : info.getStackTrace()) {
                System.out.println("    at " + frame);
            }
            for (MonitorInfo monitor : info.getLockedMonitors()) {
                System.out.println("  owns monitor: " + monitor);
            }
            for (LockInfo lock : info.getLockedSynchronizers()) {
                System.out.println("  owns synchronizer: " + lock);
            }
            System.out.println();
        }
    }
}
```

Đây là chương trình độc lập sử dụng API tiêu chuẩn; có thể biên dịch/chạy bằng JDK hiện đại. Kết quả là snapshot platform threads tại một thời điểm, không phải nhật ký toàn bộ lịch sử chờ khóa.

## 10. Đọc đường dẫn chờ khóa

Giả sử snapshot có:

```text
"worker-7" state=BLOCKED
    waiting to lock <0x...>  (a java.lang.Object)
    owned by "inventory-worker" #31

"inventory-worker" state=WAITING
    at java.util.concurrent.locks.LockSupport.park(...)
    at ...
    - locked <0x...> (a java.lang.Object)
```

Các dòng trên là ví dụ minh họa định dạng thread dump, không phải output cố định của `ThreadSnapshot`. Cách phân tích:

1. Thread `worker-7` đang chờ vào monitor.
2. Owner hiện tại được báo là `inventory-worker`.
3. Đọc stack của owner để biết vì sao vẫn đang giữ monitor.
4. Nếu owner đang `park` hoặc chờ I/O trong critical section, cân nhắc tách việc chờ khỏi vùng khóa.
5. Kiểm tra liệu owner có đang chờ ngược lại một lock của `worker-7` hay không.

Chỉ khi thấy chuỗi phụ thuộc tạo vòng mới có cơ sở gọi đó là deadlock; nếu owner còn có thể tiếp tục thì đó có thể chỉ là contention.

## 11. MonitorInfo cho biết vị trí giữ monitor

`MonitorInfo` kế thừa `LockInfo` và bổ sung `getLockedStackDepth()`, `getLockedStackFrame()` để chỉ vị trí stack đã acquire monitor khi JVM thu thập được.

```java
for (MonitorInfo monitor : info.getLockedMonitors()) {
    System.out.println("monitor=" + monitor);
    System.out.println("locked at depth="
        + monitor.getLockedStackDepth());
    System.out.println("locked at frame="
        + monitor.getLockedStackFrame());
}
```

Vị trí acquire monitor có giá trị hơn việc chỉ biết thread đang chạy ở đâu: nó giúp tìm nơi lock được nắm giữ và đoạn code cần rút ngắn critical section.

## 12. LockInfo và việc định danh object

`LockInfo` mô tả class của lock và một mã identity hash code của object. Nó không phải unique ID xuyên thời gian hay địa chỉ bộ nhớ ổn định. Hai snapshot có thể không cho phép ánh xạ object chính xác chỉ bằng chuỗi tên lock.

Khi phân tích, dùng kết hợp **thread ID + lock owner + stack trace + thời điểm sample**. Hạn chế ghi object identity hoặc stack trace chứa dữ liệu nhạy cảm ra log công khai.

## 13. Thống kê chờ monitor

`ThreadInfo` cung cấp bốn counter có ý nghĩa khác nhau:

| Counter | Diễn giải |
| --- | --- |
| `getBlockedCount()` | Số lần thread phải chờ để vào/tái vào **object monitor** |
| `getBlockedTime()` | Thời gian tích lũy ở `BLOCKED`, đơn vị millisecond |
| `getWaitedCount()` | Số lần thread đi vào trạng thái chờ thông báo/park |
| `getWaitedTime()` | Thời gian tích lũy ở `WAITING`/`TIMED_WAITING`, đơn vị millisecond |

**Không dùng `getBlockedTime()` làm số đo tổng thời gian chờ tất cả loại lock.** Counter này liên quan đến monitor (`synchronized`), không tự bao quát thời gian thread bị park trong `ReentrantLock.lock()`, `Condition.await()` hay các wait khác. `getWaitedTime()` cũng không tách riêng chờ `ReentrantLock` khỏi chờ queue hoặc timer.

Các counter là thống kê tích lũy theo thread, không phải độ trễ một lần request. Để xác định độ trễ lock cụ thể, kết hợp JFR event, profiling hoặc đo tại tầng ứng dụng.

## 14. Bật thread contention monitoring có kiểm soát

Tính năng đo thời gian chờ có thể không được hỗ trợ hoặc mặc định tắt. Chỉ bật khi được phép vì có thể tạo overhead:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

if (bean.isThreadContentionMonitoringSupported()) {
    if (!bean.isThreadContentionMonitoringEnabled()) {
        bean.setThreadContentionMonitoringEnabled(true);
    }
}
```

`setThreadContentionMonitoringEnabled(true)` là thay đổi ở mức JVM, không chỉ ảnh hưởng một thread hay một lớp application. Trong hệ thống sản xuất, nên có chính sách điều khiển, giám sát overhead và khôi phục cấu hình theo quyền sở hữu của component chẩn đoán. Không bật/tắt liên tục chỉ để làm sạch số liệu.

Khi disabled, `getBlockedTime()` và `getWaitedTime()` có thể trả `-1`. Nếu bật lại, thống kê thời gian được đặt lại theo hợp đồng API; do đó không so sánh trực tiếp counter trước/sau thay đổi chế độ như một chuỗi liên tục.

## 15. Tính delta đúng cách

Nếu lấy mẫu hai thời điểm cho cùng một **platform thread còn sống**, delta cung cấp cái nhìn hữu ích:

```java
long blockedMs0 = first.getBlockedTime();
long blockedMs1 = second.getBlockedTime();

if (blockedMs0 >= 0 && blockedMs1 >= blockedMs0) {
    long deltaMs = blockedMs1 - blockedMs0;
    System.out.println("Extra monitor wait: " + deltaMs + " ms");
}
```

Các biến `first` và `second` là hai snapshot `ThreadInfo` của cùng thread tại hai thời điểm; lấy chúng thông qua `ThreadMXBean.getThreadInfo(...)`. Chỉ tính delta nếu monitoring vẫn bật, thread chưa kết thúc và không có reset chế độ đo. Thread ID có thể không đại diện một định danh vĩnh viễn qua vòng đời process; cần gắn timestamp và instance ID khi đưa metric ra ngoài.

Không chuyển delta này thành “thời gian chờ `ReentrantLock`” vì nó chỉ phản ánh chờ monitor. Với những loại chờ khác, sử dụng event và stack phù hợp.

## 16. Phát hiện deadlock với ThreadMXBean

Từ Java 6, `findDeadlockedThreads()` tìm các chu trình deadlock giữa **platform threads** đang chờ object monitor hoặc ownable synchronizer. `findMonitorDeadlockedThreads()` chỉ tìm chu trình trên object monitor (API đã có từ Java 5).

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

long[] deadlocked = bean.isSynchronizerUsageSupported()
    ? bean.findDeadlockedThreads()
    : bean.findMonitorDeadlockedThreads();

if (deadlocked == null) {
    System.out.println("No supported deadlock cycle detected");
} else {
    boolean monitors = bean.isObjectMonitorUsageSupported();
    boolean synchronizers = bean.isSynchronizerUsageSupported();

    ThreadInfo[] details = bean.getThreadInfo(
        deadlocked, monitors, synchronizers
    );
    for (ThreadInfo info : details) {
        if (info != null) {
            System.out.println(info.getThreadName()
                + " waits for " + info.getLockInfo()
                + "; owner #" + info.getLockOwnerId());
        }
    }
}
```

Kết quả `null` chỉ có nghĩa **không phát hiện chu trình trong phạm vi được API hỗ trợ tại thời điểm kiểm tra**. Nó không chứng minh toàn bộ hệ thống không thể deadlock. Không dùng phương thức này để điều phối thuật toán đồng bộ hay gọi với tần suất cao.

## 17. Deadlock do thứ tự lấy khóa đảo ngược

Ví dụ hai thread cùng cần monitor A và B:

```text
Thread 1: lock(A) -> lock(B)
Thread 2: lock(B) -> lock(A)

Thread 1 giữ A, đang chờ B.
Thread 2 giữ B, đang chờ A.

          +---------------------+
          |                     v
 Thread 1 ----waits for B----> Thread 2
 Thread 1 <---waits for A----- Thread 2
```

Đây là vòng phụ thuộc: mỗi thread giữ một tài nguyên mà thread kia cần, nên không thread nào có thể thoát khỏi vùng khóa theo tiến trình bình thường. Khi thread dump chỉ ra chu trình này, cần kiểm tra đường code thu nhận khóa và tiêu chuẩn thứ tự lock.

Giải pháp thường là quy định một thứ tự toàn cục, ví dụ luôn acquire khóa theo ID tài nguyên tăng dần, đồng thời quản lý nhánh exception/timeout để không giữ một phần khóa quá lâu.

## 18. Vì sao không nên kết luận deadlock chỉ từ nhiều thread BLOCKED?

Một lock được nắm giữ trong 2 giây có thể khiến 100 worker đồng thời `BLOCKED`. Nếu owner đang thực thi và sẽ unlock, đây là contention nặng chứ không phải deadlock.

Để phân biệt:

1. Lấy nhiều snapshot cách nhau một khoảng thời gian có kiểm soát.
2. So sánh stack và lock owner của các worker chờ.
3. Xem owner có thay đổi hoặc tiến triển không.
4. Dùng `findDeadlockedThreads()` cho các lock thuộc phạm vi hỗ trợ.
5. Đối chiếu JFR và metrics latency/throughput.

**Không thấy deadlock cycle** không đồng nghĩa **không có vấn đề**. Lock contention kéo dài vẫn có thể làm service timeout và gây suy giảm thông lượng.

## 19. Lock owner đang làm gì mới là câu hỏi quan trọng

Khi nhiều thread đang chờ một object, việc tìm từng waiter thường không quan trọng bằng tìm owner. Dùng `getLockOwnerId()` và đối chiếu `ThreadInfo` của owner, rồi đọc stack để biết đoạn code đang giữ lock:

| Owner đang làm gì | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Đọc/ghi database | Critical section chứa I/O dài | Đưa I/O ra ngoài lock hoặc thay đổi transaction boundary |
| Gọi HTTP client | Lock bị giữ khi chờ network | Tách remote call, timeout và thiết kế state machine |
| Chờ `Condition` hoặc latch | Phối hợp điều kiện khi đang giữ tài nguyên khác | Kiểm tra thứ tự khóa, điều kiện thức dậy và quan hệ phụ thuộc |
| Tính toán CPU lớn | Critical section quá rộng | Thu hẹp phạm vi, snapshot immutable, phân vùng lock |
| Chờ lock thứ hai | Có thể có lock chain hoặc cycle | Kiểm tra toàn bộ lock owner graph và thứ tự acquire |

Chỉ thay `synchronized` thành `ReentrantLock` mà không thay đổi thời gian giữ khóa thường không giải quyết nút thắt.

## 20. ReentrantLock có thể không xuất hiện dưới BLOCKED

`ReentrantLock` sử dụng cơ chế đồng bộ dựa trên `AbstractQueuedSynchronizer`. Thread chờ lock có thể được park và hiện là `WAITING`/`TIMED_WAITING`; stack thường chứa các frame liên quan `LockSupport.park`, `AbstractQueuedSynchronizer.acquire` hoặc method tương đương theo phiên bản JDK.

Khi `isSynchronizerUsageSupported()` là `true`, thông tin về synchronizer được thread nắm giữ giúp ghép quan hệ owner. Dù vậy, không phải mọi primitive concurrent đều biểu diễn owner thread. Ví dụ chờ `Semaphore.acquire()` thường chỉ ra trạng thái thiếu permit, không phải một “owner” duy nhất.

Đừng thống kê toàn bộ `WAITING` là “chờ khóa lỗi”; nhiều thread chờ queue hoặc timer hoàn toàn bình thường.

## 21. Demo kiểm soát tranh chấp monitor

Ví dụ sau cố ý giữ một monitor để có thời gian quan sát worker đang chờ. Demo sử dụng **platform threads**, hai latch để kiểm soát bắt đầu và kết thúc, rồi dọn dẹp trong `finally`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.CountDownLatch;

public final class MonitorWaitDemo {
    public static void main(String[] args) throws Exception {
        Object guard = new Object();
        CountDownLatch acquired = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        Thread owner = new Thread(() -> {
            synchronized (guard) {
                acquired.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "demo-owner");

        Thread waiter = new Thread(() -> {
            synchronized (guard) {
                System.out.println("Waiter acquired guard");
            }
        }, "demo-waiter");

        owner.start();
        acquired.await();
        waiter.start();

        try {
            ThreadMXBean bean = ManagementFactory.getThreadMXBean();
            for (int attempt = 0; attempt < 100; attempt++) {
                // Demo dùng threadId() của Java 19+.
                ThreadInfo info = bean.getThreadInfo(waiter.threadId(), 16);
                if (info != null
                        && info.getThreadState() == Thread.State.BLOCKED) {
                    System.out.println("WAITING ON: " + info.getLockInfo());
                    System.out.println("OWNER: " + info.getLockOwnerName());
                    break;
                }
                Thread.sleep(10);
            }
        } finally {
            release.countDown();
            owner.join();
            waiter.join();
        }
    }
}
```

Lệnh `Thread.sleep(10)` ở đây chỉ tạo khoảng nghỉ giữa các **lần quan sát**, không dùng để đồng bộ hóa nghiệp vụ hay để chứng minh thứ tự thực thi. Snapshot vẫn có thể khác giữa các môi trường; thread dump là phép đo thời điểm. Demo này cố ý chờ khi giữ monitor để minh họa vấn đề, **không** phải mẫu thiết kế ứng dụng production.

## 22. Từ thông tin luồng đến hành động khắc phục

Khi tìm được stack owner, nên sửa theo nguyên nhân:

- **Critical section quá rộng:** chỉ đặt thao tác sửa shared state trong lock.
- **I/O nằm trong lock:** thực hiện I/O bên ngoài nếu invariants và thứ tự nghiệp vụ cho phép.
- **Nhiều key độc lập:** phân vùng lock theo key hoặc dùng collection đồng thời phù hợp.
- **Deadlock:** thiết kế lại thứ tự acquire lock, giảm nested locking.
- **Chờ điều kiện không được signal:** kiểm tra vòng `while`, cập nhật state và `signal`/`signalAll`.
- **Executor quá tải:** đánh giá queue, thread pool và backpressure trước khi đổ lỗi cho monitor.
- **Dữ liệu chỉ đọc:** cân nhắc immutable snapshot và publication an toàn để giảm lock khi đọc.

Không bỏ lock chỉ để tăng throughput nếu nó đang bảo vệ invariant quan trọng. Bản sửa phải giữ tính đúng đắn dưới contention.

## 23. Quy trình lấy nhiều snapshot

Thread dump chụp một thời điểm; nhiều snapshot mới giúp xác định thread có tiến triển không:

```text
t0:  worker-1 BLOCKED -> monitor M, owner thread-9
     thread-9 WAITING -> external response

t1:  worker-1 BLOCKED -> monitor M, owner thread-9
     thread-9 WAITING -> external response

t2:  worker-1 RUNNABLE, monitor M no longer owned by thread-9
```

Trường hợp trên phù hợp với contention do owner giữ lock lâu, không tự chứng minh deadlock. Nếu owner vẫn không tiến triển trong nhiều snapshot, mở rộng phân tích sang I/O timeout, lock chain, thread starvation và tài nguyên ngoài JVM.

Gắn timestamp, phiên bản build, JVM uptime, request load và các metric GC/CPU cùng snapshot để so sánh đúng giai đoạn xảy ra sự cố.

## 24. Tooling: jcmd, JMX và JFR

Trong HotSpot/JDK hiện đại, có thể dùng các kênh:

| Công cụ | Dùng khi | Chú ý |
| --- | --- | --- |
| `ThreadMXBean` trong ứng dụng hoặc qua JMX | Cần lấy thread state, owner, deadlock detection bằng API chuẩn | Phạm vi **platform threads**, capability phụ thuộc JVM |
| `jcmd <pid> Thread.print -l` | Cần chụp thread dump khi troubleshooting | Lệnh/tool phụ thuộc HotSpot/JDK và quyền attach |
| `jcmd <pid> Thread.dump_to_file ...` | Cần dump bao gồm virtual threads trên JDK hỗ trợ | Có dạng text/JSON; không thay thế deadlock detector |
| Java Flight Recorder (JFR) | Cần dữ liệu theo thời gian về contention/park/monitor | Event và threshold phụ thuộc cấu hình; có overhead |
| JDK Mission Control hoặc profiler | Phân tích event duration, stack, lock hot spots | Kiểm tra phiên bản và mức thu thập |

Không tự động bật mọi loại profiler trên production liên tục. Bắt đầu từ số liệu đủ nhẹ và tăng mức chi tiết có kiểm soát.

## 25. Các lệnh chụp thread dump

Ví dụ lệnh với HotSpot/JDK hỗ trợ:

```text
jcmd <pid> Thread.print -l
jcmd <pid> Thread.dump_to_file -format=text threads.txt
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

`Thread.dump_to_file` có trong JDK hiện đại hỗ trợ virtual threads (Java 21+). Nó cung cấp thông tin về cả platform và virtual threads; định dạng và trường dữ liệu có thể khác `Thread.print` truyền thống. Không giả định output `Thread.dump_to_file` chứa đầy đủ object address, thông tin monitor hoặc deadlock detection như mọi loại thread dump khác.

Nếu process chạy trong container, cần quyền truy cập đúng PID/namespace và quyền attach. Thu thập dump có thể tốn tài nguyên hoặc ảnh hưởng hiệu năng; chỉ thực hiện theo quy trình vận hành được phép.

## 26. JFR cho lock contention

JFR bổ sung chiều thời gian cho thread dump:

- `jdk.JavaMonitorEnter`: sự kiện contention khi vào monitor (theo cấu hình recording).
- `jdk.JavaMonitorWait`: thời gian chờ khi gọi `Object.wait()`; **khác** thời gian `BLOCKED` khi acquire monitor.
- `jdk.ThreadPark`: sự kiện park, có thể liên quan AQS/`ReentrantLock` hoặc các cơ chế chờ khác.
- Sự kiện I/O, GC và CPU giúp phân biệt lock wait với nguyên nhân chậm khác.

```text
java -XX:StartFlightRecording=filename=lock-wait.jfr,settings=profile -jar app.jar
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark lock-wait.jfr
```

Các sự kiện có thể bị lọc bởi duration threshold và cài đặt recording; việc không thấy event **không** chứng minh không có contention. Dùng JFR để xác định lock hot spot, duration và stack theo thời gian; dùng MXBean để quan sát state và owner hiện tại. Đây là hai góc nhìn bổ sung cho nhau.

## 27. Giới hạn quan trọng: virtual threads

Virtual threads trở thành tính năng chính thức trong Java 21 và vẫn được dùng trên Java hiện đại. Theo hợp đồng `ThreadMXBean`, các method như `getAllThreadIds()`, `dumpAllThreads(...)` và `findDeadlockedThreads()` chỉ quan sát **platform threads**, không giám sát virtual threads. Không được suy luận rằng không có virtual thread bị kẹt chỉ vì `ThreadMXBean` trả về ít thread hoặc không phát hiện deadlock.

Với ứng dụng sử dụng virtual threads:

- Dùng `jcmd <pid> Thread.dump_to_file -format=text ...` hoặc JSON trên JDK hỗ trợ để xem cả platform và virtual threads.
- Dùng JFR và các sự kiện virtual thread/park khi runtime hỗ trợ.
- Quan sát số request đang hoạt động, deadline, queue và tài nguyên mà mỗi virtual thread đang chờ.
- Kiểm tra đặc tả công cụ: dump dành cho virtual threads không nhất thiết có cùng thông tin lock và **không tự thực hiện deadlock detection**.

Đừng áp dụng số lượng thread từ `ThreadMXBean.getThreadCount()` như tổng số virtual threads của service. Đừng dựa vào kết quả `findDeadlockedThreads() == null` để loại trừ mọi chu trình chờ có virtual threads.

## 28. Vấn đề không được ThreadMXBean phát hiện

Một số dạng đứng/chậm vượt ngoài phạm vi deadlock detector:

| Tình huống | Vì sao có thể không được phát hiện? | Cần điều tra thêm |
| --- | --- | --- |
| Thread chờ một `CountDownLatch` không bao giờ về zero | Không phải vòng sở hữu object monitor/ownable synchronizer | Stack, state, nơi gọi `countDown()` |
| Thread chờ network timeout | Chờ dịch vụ ngoài chứ không phải cycle lock | Client timeout, socket metrics và request trace |
| Thread chờ một `Semaphore` hết permit | Không có owner duy nhất theo mô hình `ThreadMXBean` | Ai acquire/release permit, leak permit |
| Producer/consumer chờ queue | Có thể là chờ điều kiện hợp lệ hoặc thiếu tiến triển | Queue depth, consumer health, backpressure |
| Virtual thread chờ/treo | Không nằm trong phạm vi ThreadMXBean | JFR, virtual-thread-capable dump |
| Starvation không tạo cycle | Có thể còn thread khác vẫn tiến triển | Fairness, scheduling, queue latency |

Do đó, deadlock detection là một **phép kiểm tra**, không phải bộ chẩn đoán đầy đủ mọi hiện tượng chờ.

## 29. Dùng ThreadMXBean qua JMX

`ThreadMXBean` thuộc platform MBeanServer, với ObjectName chuẩn:

```text
java.lang:type=Threading
```

Một ứng dụng monitoring có thể truy vấn thông tin thread qua JMX từ xa nếu được cấu hình và có quyền phù hợp. Tuy nhiên:

- Remote JMX phải được bảo vệ bằng authentication, TLS và network policy.
- Thread name, stack trace và lock owner có thể tiết lộ tên lớp, cấu trúc ứng dụng và nghiệp vụ.
- Tránh mở public JMX port không xác thực.
- Các operation thay đổi cấu hình monitoring cũng là quyền quản trị, không chỉ đọc.
- Kiểm tra tác động khi nhiều hệ thống cùng bật/tắt contention monitoring.

Không đưa full thread dump lên dashboard công khai. Lưu trữ theo thời gian phù hợp, giới hạn quyền truy cập và xóa dữ liệu khi hết hạn theo chính sách tổ chức.

## 30. Mô hình dashboard lock contention

Một dashboard thực tế kết hợp cả số liệu tổng hợp và thông tin sự cố:

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Số platform threads theo state | Phân bố `RUNNABLE`, `BLOCKED`, `WAITING` | Snapshot, không phải metric thời gian thực chính xác tuyệt đối |
| Thread blocked count/time delta | Mức chờ vào monitor | Không thay cho toàn bộ lock wait |
| Tần suất phát hiện deadlock | Có cycle trong phạm vi API không | Không bao quát virtual threads hoặc condition liveness |
| P95/P99 request latency | Tác động nghiệp vụ | Liên hệ thời điểm spike |
| Executor active/queue depth | Thread pool đang bão hòa hay thiếu consumer | Không đồng nghĩa deadlock |
| JFR monitor enter/park duration | Điểm tranh chấp theo thời gian | Tùy cấu hình threshold |
| CPU, GC, I/O time | Nhiễu hoặc nguyên nhân đi kèm | Không quy tất cả latency vào lock |

Các số liệu cần gắn cùng timestamp và JVM/process instance. Đừng tổng hợp `getBlockedTime()` của mọi thread rồi coi đó là “tổng thời gian response bị chậm”: các thread có thể chờ đồng thời và chỉ số đếm thời gian tích lũy theo thread.

## 31. Hạn chế overhead khi lấy snapshot

Việc lấy stack và toàn bộ lock owner có thể tốn CPU, bộ nhớ và thời gian dừng/đồng bộ nội bộ tùy implementation:

- Giới hạn tần suất chụp; không gọi `dumpAllThreads(true, true)` theo mỗi request.
- Khi chỉ cần trạng thái, dùng `getThreadInfo(ids, maxDepth)` hoặc thông tin nhẹ hơn.
- Chỉ yêu cầu locked monitors/synchronizers nếu capability hỗ trợ và đang cần.
- Với hàng nghìn thread, tránh lưu stack trace dài vô hạn vào logging pipeline.
- So sánh chi phí của việc bật contention monitoring trước khi dùng liên tục.
- Dùng JFR recording ngắn và ngưỡng event phù hợp khi cần phân tích sâu.

Trong ứng dụng có virtual threads rất nhiều, lưu dump toàn bộ có thể tạo dữ liệu lớn. Cần giới hạn thời gian lưu trữ, dung lượng và tần suất thu thập.

## 32. Kịch bản A: monitor quá rộng

**Triệu chứng:** 50 worker `BLOCKED` tại `InventoryService.updateStock`; owner là một thread đang gọi HTTP khi giữ `synchronized (inventory)`.

**Diễn giải:** Critical section bao gồm cả network I/O; một yêu cầu chậm có thể chặn nhiều request không liên quan.

**Hướng sửa:**

1. Xác định invariant nào cần lock.
2. Chuyển I/O ra ngoài lock nếu có thể mà không làm sai nghiệp vụ.
3. Nếu cần giữ thông tin đã đọc, tạo snapshot immutable hoặc state transition rõ.
4. Đặt timeout cho external call.
5. Đo lại latency, contention và tính đúng đắn dưới tải đồng thời.

Không sửa bằng cách bỏ `synchronized` ngay lập tức: nếu invariant nhiều trường không còn được bảo vệ, lỗi race có thể khó phát hiện hơn lỗi chậm ban đầu.

## 33. Kịch bản B: hai ReentrantLock tạo vòng

**Triệu chứng:** Thread A giữ lock tài khoản X rồi chờ Y; thread B giữ lock Y rồi chờ X. Không có request hoàn tất.

**Diễn giải:** Vòng phụ thuộc ownable synchronizer. Trên JVM hỗ trợ, `findDeadlockedThreads()` có thể phát hiện khi cả hai là platform threads.

**Hướng sửa:** Quy định lock ordering theo khóa tài khoản, acquire theo thứ tự tăng dần, release theo thứ tự ngược lại và bao mọi nhánh bằng `try/finally`. Nếu có timeout trên lock thứ hai, phải giải phóng lock thứ nhất khi không acquire được.

Không xử lý bằng cách gọi `Thread.stop()` hoặc kill tùy ý một thread đang nắm giữ trạng thái chia sẻ; có thể để lại dữ liệu ở trạng thái không nhất quán.

## 34. Kịch bản C: WAITING bình thường trong queue

**Triệu chứng:** Hàng trăm thread có stack chứa `LinkedBlockingQueue.take()` hoặc `ThreadPoolExecutor.getTask()` và trạng thái `WAITING`.

**Diễn giải:** Worker có thể đang rảnh và chờ tác vụ mới. Đó không phải deadlock nếu service vẫn nhận, enqueue, xử lý request bình thường.

**Kiểm chứng:** Xem số task hoàn tất, queue depth, active worker, thời gian chờ task và throughput. Nếu task queue đang đầy nhưng worker vẫn chờ, cần kiểm tra enqueue/consumer và phối hợp state; còn queue rỗng có thể là hành vi hoàn toàn bình thường.

## 35. Kịch bản D: monitor wait có tín hiệu sai

**Triệu chứng:** Consumer gọi `Object.wait()` hoặc `Condition.await()`, nhưng producer đã thêm dữ liệu mà consumer không thức dậy.

**Kiểm tra:**

- Producer có sửa state mà consumer đang kiểm tra không?
- `notify`/`signal` có được gọi dưới đúng monitor/lock không?
- Consumer có kiểm tra điều kiện trong `while` không?
- Có missed signal do kiểm tra điều kiện ngoài lock không?
- Có lỗi interrupt/cancellation làm một thread rời khỏi protocol phối hợp không?

Không xem mọi `WAITING` là deadlock: đây có thể là liveness bug do giao thức điều kiện, không phải chu trình lock ownership.

## 36. Checklist xử lý sự cố theo thứ tự

1. **Ghi phạm vi:** service, JVM vendor/version, JDK flags, thời điểm, request load.
2. **Xác nhận triệu chứng:** latency, throughput, timeout, CPU, GC, I/O, queue.
3. **Lấy 2–3 thread snapshot:** ghi timestamp, tránh lấy dồn dập khi process đang quá tải.
4. **Phân loại state:** tách monitor `BLOCKED` khỏi `WAITING` hợp lệ.
5. **Nhóm waiter:** theo lock info, owner ID và top stack frame.
6. **Đi theo owner:** quan sát owner đang giữ gì, đang làm gì, có chờ khóa khác không.
7. **Kiểm tra deadlock:** dùng `findDeadlockedThreads` hoặc fallback theo capability.
8. **Đối chiếu thời gian:** JFR/event, delta chờ monitor, request trace.
9. **Thiết kế bản sửa:** giảm critical section, thứ tự lock, điều kiện đánh thức, backpressure.
10. **Xác minh:** test concurrency, benchmark cùng workload và quan sát lại trên staging.

Chỉ kết luận nguyên nhân khi stack/owner, thời điểm và symptom có thể giải thích được lẫn nhau.

## 37. Kiểm thử chẩn đoán và bản sửa

Một test tốt không cần tạo deadlock vĩnh viễn làm treo bộ test. Hãy dựng tranh chấp có kiểm soát bằng `CountDownLatch` và cuối cùng release lock, rồi assert invariant nghiệp vụ.

Nên có các kiểm thử:

- Hai thread cùng cập nhật trạng thái cần lock, kết quả không lost update.
- Một thread đang giữ lock, thread kia chờ; snapshot có thể ghi lại waiter khi timing phù hợp.
- Exception trong critical section nhưng lock được nhả bởi `finally`.
- Timeout/interrupt khi chờ `ReentrantLock` được xử lý đúng.
- Hai tài nguyên được lock theo cùng thứ tự trong các đường code.
- Producer/consumer không bỏ sót tín hiệu vì dùng vòng `while` khi chờ điều kiện.
- Throughput và P99 sau sửa không thoái lui ngoài ngưỡng đã xác định.

Đừng dùng `Thread.sleep()` như bằng chứng tính đúng đắn của giao thức concurrent; dùng latch/barrier và điều kiện có thể kiểm tra. Với lỗi race khó tái hiện, kết hợp stress test dài, tracing và công cụ phân tích race phù hợp.

## 38. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi `WAITING` = deadlock | Báo động giả với queue worker đang rảnh | Xem stack, blocker, owner và tiến triển |
| Coi `BLOCKED` luôn là deadlock | Nhầm contention dài với cycle | Dò lock owner graph, dùng deadlock detector |
| Coi `getBlockedTime()` đo mọi loại lock | Đánh giá thấp thời gian chờ `ReentrantLock` | Dùng JFR `ThreadPark` và instrumentation phù hợp |
| Bỏ qua capability check | `UnsupportedOperationException` trên JVM khác | Kiểm tra monitor/synchronizer support |
| Bỏ qua `null` từ `getThreadInfo` | Lỗi khi thread đã kết thúc | Xử lý snapshot race |
| Không bật contention monitoring nhưng coi `-1` là 0 | Metric sai | Phân biệt unavailable và zero |
| Chụp một dump rồi kết luận owner bị treo | Phán đoán thiếu dữ liệu thời gian | Chụp nhiều mẫu, đối chiếu JFR |
| Chỉ xem waiter, không xem owner | Không tìm được critical section gây chậm | Theo owner ID đến stack owner |
| Bỏ khóa để hết contention | Tạo data race và mất invariant | Giữ đúng ranh giới đồng bộ |
| Dựa vào ThreadMXBean để đếm virtual threads | Không thấy virtual-thread workload | Dùng tool/JFR phù hợp |
| Gọi `Thread.stop()` để phá deadlock | Có thể làm shared state không nhất quán | Sửa thứ tự lock và cơ chế hủy |
| Bật monitoring/log dump quá thường xuyên | Tạo overhead và dữ liệu nhạy cảm | Giới hạn tần suất, quyền, retention |

## 39. Bài thực hành tự kiểm tra

### Bài 1: Trạng thái BLOCKED

**Câu hỏi:** Một thread được báo `BLOCKED`. Nó đang chờ `Semaphore.acquire()` hay có khả năng chờ vào `synchronized`?

**Đáp án:** `BLOCKED` phản ánh chờ object monitor để vào/tái vào `synchronized`. Chờ `Semaphore` thường không hiển thị theo cùng cơ chế state.

### Bài 2: Tìm owner

**Câu hỏi:** Snapshot cho biết `worker-5` đang chờ lock L, owner ID là 42. Làm gì tiếp theo?

**Đáp án:** Tìm `ThreadInfo` của ID 42 trong cùng hoặc snapshot gần thời điểm đó, đọc stack và các lock đang giữ, rồi theo chuỗi owner nếu thread 42 lại chờ tài nguyên khác.

### Bài 3: WAITING hợp lệ

**Câu hỏi:** Tất cả consumer đang `WAITING` trên `BlockingQueue.take()`, queue rỗng và không có request. Có phải deadlock?

**Đáp án:** Không. Đây thường là chờ hợp lệ để có task mới, miễn là hệ thống có cơ chế producer và vẫn tiến triển khi có dữ liệu.

### Bài 4: getBlockedTime bằng -1

**Câu hỏi:** `getBlockedTime()` trả `-1`. Nên hiển thị zero trên dashboard không?

**Đáp án:** Không. Có thể contention monitoring đang tắt; hiển thị unavailable và kiểm tra capability/chế độ monitoring.

### Bài 5: findMonitorDeadlockedThreads

**Câu hỏi:** Vì sao `findMonitorDeadlockedThreads()` không đủ khi deadlock liên quan `ReentrantLock`?

**Đáp án:** Nó chỉ phát hiện monitor deadlock. Nếu JVM hỗ trợ ownable synchronizers, dùng `findDeadlockedThreads()` để mở rộng phạm vi.

### Bài 6: Virtual threads

**Câu hỏi:** Một service Java 21+ dùng virtual threads; `getAllThreadIds()` trả rất ít ID. Có kết luận chỉ có vài request đang chạy không?

**Đáp án:** Không. `ThreadMXBean` không giám sát virtual threads. Dùng virtual-thread-capable dump, JFR và metric request/queue.

### Bài 7: I/O giữ lock

**Câu hỏi:** Owner thread đang chờ HTTP trong khi giữ monitor, các worker khác `BLOCKED`. Hướng sửa nào hợp lý?

**Đáp án:** Thu hẹp critical section, tách I/O khỏi lock khi invariant cho phép, đặt timeout cho HTTP và kiểm thử lại tính đúng đắn/latency.

### Bài 8: Counter chờ

**Câu hỏi:** `getBlockedCount()` cao nhưng `getBlockedTime()` thấp. Có phải lock không gây tác động?

**Đáp án:** Chưa chắc. Có thể nhiều lần chờ rất ngắn; cần so sánh với P99 latency, throughput và JFR. Cũng cần kiểm tra thời gian chờ đo đã bật trong suốt cửa sổ phân tích chưa.

## 40. Quy tắc áp dụng trong Java hiện đại

1. Xác định **invariant**, critical section và loại đồng bộ mà ứng dụng đang dùng.
2. Dùng `ThreadMXBean` và `ThreadInfo` để xác định thread state, stack, waiter và owner của platform threads.
3. Phân biệt `BLOCKED` trên monitor với `WAITING`/`TIMED_WAITING` khi park hoặc chờ điều kiện.
4. Đọc `getLockOwnerId()`, `getLockedMonitors()`, `getLockedSynchronizers()` khi capability hỗ trợ.
5. Bật contention monitoring có kiểm soát; không coi `-1` là zero.
6. Không dùng `getBlockedTime()` như thời gian chờ tổng quát của `ReentrantLock`.
7. Dùng `findDeadlockedThreads()` để tìm deadlock cycle thuộc phạm vi API; không coi null là bảo đảm không có mọi deadlock.
8. Lấy nhiều snapshot và đối chiếu JFR, request latency, CPU, I/O, queue metrics.
9. Dùng `jcmd Thread.dump_to_file` và JFR cho virtual threads; không trông chờ `ThreadMXBean` liệt kê chúng.
10. Sửa đúng nguyên nhân: thứ tự lock, critical section, I/O, condition signaling hoặc backpressure.
11. Kiểm thử race/invariant sau sửa và chạy performance test cùng workload.
12. Hạn chế overhead và bảo vệ stack/thread dump như dữ liệu vận hành nhạy cảm.

`ThreadMXBean` giúp xác định **ai đang chờ, chờ gì và ai đang giữ khóa** trong phạm vi platform threads; thread dump và JFR bổ sung diễn biến theo thời gian và thông tin virtual threads. Chẩn đoán có giá trị nhất khi kết hợp ba nguồn bằng chứng: **trạng thái luồng, quan hệ sở hữu khóa và tác động nghiệp vụ**. Điều đó giúp phân biệt contention, deadlock và chờ hợp lệ trước khi quyết định thay đổi code.

## Tài liệu tham khảo

- [ThreadMXBean — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [ThreadInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [MonitorInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MonitorInfo.html)
- [LockInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/LockInfo.html)
- [Java Thread.State — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.State.html)
- [Virtual Threads — Java SE 25 Core Libraries](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html)
- [Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [jcmd — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
