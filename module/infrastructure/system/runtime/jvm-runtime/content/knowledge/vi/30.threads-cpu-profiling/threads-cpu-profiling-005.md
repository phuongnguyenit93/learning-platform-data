# Phát hiện deadlock và xác định luồng nắm tài nguyên

## Mục tiêu bài học

Sau bài này, bạn có thể:
- Giải thích deadlock và bốn điều kiện cần để deadlock xảy ra.
- Đọc thread dump để tìm waiter, owner và lock identity.
- Dùng ThreadMXBean và jcmd để phát hiện deadlock.
- Phân biệt deadlock với contention, starvation, livelock và I/O wait.

## 1. Deadlock là gì?

Deadlock là tình trạng một nhóm thread bị mắc trong chu trình chờ tài nguyên. Mỗi thread giữ một tài nguyên và chờ tài nguyên do thread khác trong chu trình giữ. Không thread nào có thể tiếp tục để giải phóng tài nguyên mà thread còn lại cần.

~~~text
Thread A giữ Lock A, chờ Lock B
Thread B giữ Lock B, chờ Lock A
~~~

Deadlock có thể làm request path ngừng hoạt động dù CPU thấp. Một dump chỉ có nhiều thread BLOCKED chưa đủ chứng minh deadlock; phải tìm owner và chu trình chờ.

## 2. Bốn điều kiện Coffman

1. **Mutual exclusion:** tài nguyên chỉ có thể được một thread sở hữu tại một thời điểm.
2. **Hold and wait:** thread giữ một tài nguyên trong khi chờ tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị cưỡng bức thu hồi; owner phải tự nhả.
4. **Circular wait:** chuỗi thread chờ nhau tạo thành vòng khép kín.

Phòng ngừa bằng cách phá ít nhất một điều kiện, thường là áp dụng thứ tự lấy lock nhất quán, không chờ I/O khi giữ lock và dùng timeout có rollback.

## 3. Wait-for graph

Một graph có node thread và resource. Cạnh thread → resource nghĩa là thread đang chờ resource; cạnh resource → thread nghĩa là thread đang sở hữu resource.

~~~text
Thread A -> Lock B -> Thread B -> Lock A -> Thread A
~~~

Để dựng graph từ dump:

1. Ghi lock mà thread đang chờ.
2. Tìm thread đang giữ đúng lock identity.
3. Từ owner, tìm lock tiếp theo mà owner đang chờ.
4. Lặp lại cho đến khi gặp thread đã thấy.
5. Nếu đường chờ quay về thread đầu, có cycle.

Không ghép lock chỉ bằng class name. Hai object cùng class có thể là hai monitor khác nhau. Dùng lock identity trong cùng snapshot.

## 4. Deadlock với synchronized monitor

Ví dụ hai method lấy lock theo thứ tự ngược nhau:

~~~java
final class TransferService {
    private final Object accountA = new Object();
    private final Object accountB = new Object();

    void transferAtoB() {
        synchronized (accountA) {
            synchronized (accountB) {
                applyTransfer();
            }
        }
    }

    void transferBtoA() {
        synchronized (accountB) {
            synchronized (accountA) {
                applyTransfer();
            }
        }
    }

    private void applyTransfer() {
        // Cập nhật trạng thái được bảo vệ bởi hai monitor.
    }
}
~~~

Nếu hai method chạy đồng thời ở đúng interleaving, thread thứ nhất giữ A chờ B và thread thứ hai giữ B chờ A. Có thể dùng CountDownLatch hoặc CyclicBarrier trong test để buộc hai thread lấy lock đầu tiên trước khi yêu cầu lock thứ hai.

Thread dump HotSpot có thể hiển thị:

~~~text
"transfer-AtoB"
   java.lang.Thread.State: BLOCKED (on object monitor)
   - waiting to lock <0x...> (a java.lang.Object)
   - locked <0x...> (a java.lang.Object)

"transfer-BtoA"
   java.lang.Thread.State: BLOCKED (on object monitor)
   - waiting to lock <0x...> (a java.lang.Object)
   - locked <0x...> (a java.lang.Object)

Found one Java-level deadlock
~~~

Dòng waiting to lock cho biết monitor đang chờ. Dòng locked cho biết monitor thread đang giữ. Ghép cùng object identity để tìm owner. Định dạng thực tế thay đổi theo JDK/vendor.

## 5. ReentrantLock và ownable synchronizer

ReentrantLock không dùng intrinsic monitor nhưng có ownership độc quyền. Thread chờ lock thường park qua LockSupport/AQS. Khi dùng:

~~~bash
jcmd <pid> Thread.print -l
~~~

hãy xem phần Locked ownable synchronizers của từng thread. Thread sở hữu lock liệt kê synchronizer tương ứng; waiter có thể có stack trong ReentrantLock.lock hoặc AQS acquire và thông tin parking to wait.

Không nhầm thread đang park với thread đang sở hữu lock. Ghép lock identity và thread ID. Không phải mọi synchronizer đều có một owner độc quyền; semaphore shared mode và queue có semantics khác.

## 6. Thu thập bằng chứng

Xác nhận đúng JVM:

~~~bash
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
~~~

Lấy dump:

~~~bash
jcmd <pid> Thread.print -l
jstack -l <pid>
~~~

Kiểm tra help trên đúng JDK vì tùy chọn và output có thể khác. Chụp T0 khi sự cố xảy ra và thêm T1/T2 sau vài giây để phân biệt contention thoáng qua với cycle dai dẳng. Ghi timestamp, PID, process start time, JDK, host/container, latency, CPU và queue metrics.

Trên HotSpot Unix-like, SIGQUIT thường yêu cầu in dump:

~~~bash
kill -3 <pid>
~~~

Dump thường đi ra stdout/stderr. Trên Windows, Ctrl+Break trong console phù hợp có thể tạo dump. Với service chạy nền, dùng attach command được hỗ trợ.

## 7. Phát hiện bằng ThreadMXBean

Hai API cần phân biệt:

- findMonitorDeadlockedThreads(): tìm deadlock liên quan intrinsic object monitors.
- findDeadlockedThreads(): tìm deadlock liên quan object monitors và ownable synchronizers nếu JVM hỗ trợ.

Ví dụ:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockInspector {
    public static void inspect() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        if (!bean.isObjectMonitorUsageSupported()
                || !bean.isSynchronizerUsageSupported()) {
            System.out.println("Monitor/synchronizer data is not fully supported");
            return;
        }

        long[] ids = bean.findDeadlockedThreads();
        if (ids == null || ids.length == 0) {
            System.out.println("No JVM monitor/synchronizer deadlock found");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
        for (ThreadInfo info : infos) {
            if (info == null) {
                continue;
            }
            System.out.printf(
                    "thread=%s id=%d state=%s waitingFor=%s owner=%s ownerId=%d%n",
                    info.getThreadName(),
                    info.getThreadId(),
                    info.getThreadState(),
                    info.getLockInfo(),
                    info.getLockOwnerName(),
                    info.getLockOwnerId());

            for (StackTraceElement frame : info.getStackTrace()) {
                System.out.println("    at " + frame);
            }
            System.out.println("    monitors=" +
                    java.util.Arrays.toString(info.getLockedMonitors()));
            System.out.println("    synchronizers=" +
                    java.util.Arrays.toString(info.getLockedSynchronizers()));
        }
    }
}
~~~

getLockInfo() mô tả lock thread đang chờ; getLockOwnerName()/getLockOwnerId() cho biết owner mà JVM báo cáo; getLockedMonitors() và getLockedSynchronizers() liệt kê resource thread đang giữ. ThreadInfo có thể null nếu thread kết thúc giữa lúc lấy ID và đọc thông tin.

Các API này không phát hiện mọi dependency cycle. Database lock, RPC dependency, file lock, queue hoặc Future dependency có thể cần công cụ riêng của hệ thống sở hữu resource.

## 8. Đọc owner và waiter

### Intrinsic monitor

- Tìm thread có dòng waiting to lock object X.
- Tìm thread liệt kê locked object X.
- Đọc stack của owner để biết owner đang làm gì khi giữ lock.
- Tìm lock tiếp theo mà owner đang chờ.
- Lặp lại để dựng cycle.

### ReentrantLock

- Tìm waiter park trong ReentrantLock.lock/AQS.
- Tìm owner liệt kê synchronizer tương ứng trong Locked ownable synchronizers.
- Ghép identity của synchronizer.
- Đọc stack owner và waiter.

### Object.wait và Condition.await

Object.wait() nhả monitor khi thread đi vào wait set và phải reacquire trước khi tiếp tục. Condition.await() cũng nhả lock liên kết trong lúc chờ và reacquire trước khi trả về. Vì vậy, thread WAITING không nhất thiết đang giữ monitor/lock mà nó từng dùng.

### ReadWriteLock

Nhiều reader có thể đồng thời giữ read lock; writer cần quyền độc quyền. Không áp dụng mô hình một owner duy nhất cho mọi reader. Xác định lock mode và semantics trước khi dựng graph.

## 9. Phân biệt deadlock với các dạng treo khác

| Hiện tượng | Dấu hiệu | Phân biệt |
|---|---|---|
| Contention | Nhiều waiter cùng lock | Owner có thể hoàn tất và nhả lock |
| Deadlock | Chu trình owner/waiter | Không thread nào trong cycle tự tiến triển |
| Starvation | Một thread không được cấp tài nguyên | Thread khác vẫn tiến triển |
| Livelock | Thread chạy/retry liên tục | Không có cycle lock ổn định |
| I/O wait | Stack trong socket/file/database | Chờ dependency hoặc timeout |
| Pool starvation | Worker hết, task cần worker nằm trong queue | Không nhất thiết có lock cycle |

RUNNABLE không chứng minh CPU cao. WAITING có thể là worker idle. BLOCKED chỉ mô tả chờ intrinsic monitor, không tự khẳng định deadlock.

## 10. Quy trình điều tra production

1. Ghi endpoint, latency, throughput, timeout, CPU, queue depth và thời điểm bắt đầu.
2. Xác nhận PID, process start time, JDK và instance.
3. Thu thread dump đầy đủ với thông tin lock trước khi restart nếu an toàn.
4. Chụp thêm snapshot để kiểm tra cycle có tồn tại qua thời gian.
5. Tìm deadlock report hoặc gọi ThreadMXBean.
6. Ghi waiter, lock identity, owner và lock tiếp theo mà owner đang chờ.
7. Dựng wait-for graph và xác nhận chu trình.
8. Đọc stack ứng dụng để tìm thứ tự acquire lock, callback hoặc I/O trong critical section.
9. Nếu không có JVM cycle, kiểm tra database diagnostics, connection pool, RPC và queue dependencies.
10. Chọn biện pháp giảm tác động, thu bằng chứng, rồi mới restart nếu cần.
11. Sửa lock order/ownership và kiểm thử concurrency.
12. Xác minh deadlock count, lock wait duration, p99 latency và throughput sau triển khai.

Không dùng Thread.stop() để giải phóng lock. Việc cưỡng bức dừng thread có thể để object ở trạng thái không nhất quán.

## 11. Phòng ngừa deadlock

### Thứ tự lock toàn cục

Mọi code path lấy cùng tập lock theo một thứ tự cố định, ví dụ account ID tăng dần:

~~~java
void transfer(Account from, Account to) {
    Account first = from.id() < to.id() ? from : to;
    Account second = from.id() < to.id() ? to : from;

    synchronized (first) {
        synchronized (second) {
            applyTransfer(from, to);
        }
    }
}
~~~

Mọi helper, callback và code path phải tuân thủ cùng quy tắc. Cần có tie-break ổn định nếu ID có thể bằng nhau.

### Critical section ngắn

- Không gọi HTTP, database hoặc file I/O khi đang giữ lock.
- Không gọi callback tùy biến trong synchronized block nếu callback có thể gọi ngược vào component.
- Chỉ bảo vệ phần đọc/cập nhật state cần atomicity.
- Chuẩn bị dữ liệu ngoài lock rồi commit phần thay đổi ngắn nếu semantics cho phép.

### tryLock và timeout

~~~java
if (lock.tryLock(200, TimeUnit.MILLISECONDS)) {
    try {
        updateState();
    } finally {
        lock.unlock();
    }
} else {
    handleLockTimeout();
}
~~~

Timeout giới hạn thời gian chờ nhưng không tự giải quyết mọi cycle. Nếu caller đang giữ lock khác, phải rollback và nhả lock đúng cách. Retry đồng loạt có thể tạo livelock; cân nhắc backoff và jitter.

### Giảm nhu cầu lock

Cân nhắc immutable state, atomic variables, concurrent collections, message passing, event loop hoặc ownership theo actor. Chỉ thay lock khi đã kiểm tra atomicity và invariant nghiệp vụ.

## 12. Kiểm thử và quan sát

Dùng CountDownLatch, CyclicBarrier hoặc Phaser để tái hiện interleaving nguy hiểm có kiểm soát. Test phải có timeout để runner không bị treo vô hạn.

Stress test nhiều worker trên cùng tập tài nguyên và theo dõi:

- Số operation hoàn tất.
- Lock wait duration.
- Timeout/retry count.
- Thread state và stack.
- Deadlock detector result.
- Latency percentile.

JFR có thể bổ sung JavaMonitorEnter, ThreadPark, ExecutionSample và thread lifecycle events tùy JDK/settings. JFR giúp tìm thời điểm và call path; thread dump/ThreadMXBean giúp xác định owner và cycle. Không coi việc không thấy event là bằng chứng không có contention nếu event bị tắt hoặc threshold không phù hợp.

## 13. Ví dụ điều tra

Một service chuyển tiền có hai endpoint chuyển A sang B và B sang A. Khi tải đồng thời tăng, request timeout nhưng CPU thấp.

Bằng chứng:

- Active request workers gần bằng pool size.
- Nhiều thread BLOCKED.
- Thread AtoB giữ Account A và chờ Account B.
- Thread BtoA giữ Account B và chờ Account A.
- Dump xác nhận cùng monitor identity ở waiter và owner.

Wait-for graph:

~~~text
Thread AtoB -> Account B -> Thread BtoA
     ^                           |
     |                           v
  Account A <--------------------+
~~~

Nguyên nhân là hai code path lấy lock theo thứ tự ngược nhau. Sửa bằng thứ tự account ID tăng dần, giữ critical section ngắn và đưa notification ra ngoài lock. Xác minh bằng test barrier, stress test, ThreadMXBean và latency metrics.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Nhiều thread BLOCKED nghĩa là deadlock | Phải dựng cycle owner/waiter |
| Thread WAITING luôn giữ monitor | Object.wait() nhả monitor trong lúc chờ |
| Thread park là owner lock | Park thường là waiter; xác định owner riêng |
| Cùng class name nghĩa là cùng lock | Ghép lock identity |
| findMonitorDeadlockedThreads phát hiện ReentrantLock | Dùng findDeadlockedThreads nếu synchronizer được hỗ trợ |
| findDeadlockedThreads phát hiện mọi dependency cycle | Chỉ xét monitor và ownable synchronizer mà JVM hỗ trợ |
| Không có deadlock report nghĩa hệ thống không treo | Có thể là starvation, I/O wait hoặc external deadlock |
| Tăng timeout giải quyết deadlock | Cần rollback/release và sửa lock order |
| Thread.stop() giải phóng lock an toàn | Có thể làm state không nhất quán |
| Restart là root-cause fix | Restart chỉ khôi phục tạm thời và có thể làm mất bằng chứng |

## 15. Checklist

- [ ] Xác nhận đúng PID, process start time, JDK và instance.
- [ ] Thu thread dump có thông tin lock.
- [ ] Ghi timestamp, uptime, latency, CPU và queue metrics.
- [ ] Tìm deadlock report hoặc dùng ThreadMXBean.
- [ ] Ghi waiter, lock identity và owner.
- [ ] Dựng wait-for graph và xác nhận cycle.
- [ ] Phân biệt intrinsic monitor với ownable synchronizer.
- [ ] Kiểm tra Object.wait/Condition.await có nhả lock không.
- [ ] Kiểm tra database/RPC/queue nếu JVM không thấy cycle.
- [ ] Thu bằng chứng trước restart nếu an toàn.
- [ ] Không dùng Thread.stop().
- [ ] Sửa lock order/critical section và thêm concurrency test.
- [ ] Xác minh bằng stress test, JFR và latency metrics.

## 16. Tự kiểm tra

1. Deadlock khác contention như thế nào?
2. Bốn điều kiện Coffman là gì?
3. Wait-for graph biểu diễn quan hệ nào?
4. Trong dump, waiting to lock và locked cho biết điều gì?
5. Làm sao xác định owner của intrinsic monitor?
6. ReentrantLock được biểu diễn ra sao trong ownable synchronizers?
7. Khi nào dùng findMonitorDeadlockedThreads và findDeadlockedThreads?
8. Vì sao ThreadMXBean không phát hiện mọi database/distributed deadlock?
9. Object.wait() và Condition.await() xử lý ownership ra sao?
10. Phân biệt deadlock, starvation, livelock và pool starvation.
11. Vì sao không dùng Thread.stop()?
12. Thứ tự lock toàn cục ngăn circular wait thế nào?
13. tryLock(timeout) cần rollback ra sao?
14. Cần thu thập bằng chứng nào trước khi restart?

## Tài liệu tham khảo

- [ThreadMXBean API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [ThreadInfo API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [ReentrantLock API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [Lock API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [Object API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
- [jcmd documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Ghi nhớ

Deadlock là chu trình chờ tài nguyên, không đơn thuần là nhiều thread BLOCKED. Xác định waiter, lock identity, owner và lock tiếp theo mà owner đang chờ; dựng wait-for graph để chứng minh cycle. Với synchronized, đọc waiting-to-lock và locked monitor; với ReentrantLock, dùng dump có ownable synchronizer data và xác định thread liệt kê lock trong phần đang giữ. ThreadMXBean findMonitorDeadlockedThreads chỉ xét monitor; findDeadlockedThreads bao gồm monitor và ownable synchronizer khi JVM hỗ trợ. Các API này không phát hiện mọi database, RPC, queue hoặc distributed dependency cycle. Phòng ngừa bằng lock order nhất quán, critical section ngắn, không gọi I/O/callback khi giữ lock, timeout có rollback và test interleaving. Thu thread dump, metrics và JFR trước khi can thiệp nếu có thể; không dùng Thread.stop() để giải phóng lock.
