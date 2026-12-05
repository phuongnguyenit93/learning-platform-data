# Đọc stack trace của luồng để xác định vị trí chờ

## 1. Stack trace của thread dump cho biết điều gì?

Khi một thread không tiến triển, tên trạng thái như BLOCKED, WAITING hay TIMED_WAITING mới chỉ cho biết loại chờ. Stack trace cho biết **thread đang ở lời gọi nào, đi qua những phương thức nào và đường gọi từ code ứng dụng tới API đồng bộ hoặc I/O**.

Một thread dump là ảnh chụp các thread tại một thời điểm. Mỗi thread thường có:

- Tên thread và thread ID.
- Trạng thái quan sát được.
- Stack trace từ frame gần nhất đến các caller.
- Thông tin monitor hoặc synchronizer đang chờ, nếu JVM cung cấp.
- Thông tin lock owner trong trường hợp xác định được.

Đọc stack trace đúng cách giúp trả lời các câu hỏi: thread đang chờ lấy monitor nào, đang park vì lock/condition/permit nào, đang sleep hay đợi thread khác, hay đang mắc trong I/O? Sau đó có thể lần theo caller để tìm đoạn code ứng dụng gây ra trạng thái chờ.

Stack trace của thread dump khác stack trace của exception. Exception trace mô tả đường gọi tại thời điểm exception được tạo; thread dump mô tả vị trí các thread đang hoạt động hoặc chờ tại thời điểm lấy dump.

## 2. Cấu trúc cơ bản của một thread dump

Một phần thread dump HotSpot thường có dạng:

```text
"request-worker-7" #42 prio=5 os_prio=0
   java.lang.Thread.State: BLOCKED (on object monitor)
        at com.example.cache.Cache.get(Cache.java:84)
        - waiting to lock <0x0000000712345678>
          (a java.util.HashMap)
        at com.example.service.ProfileService.load(ProfileService.java:51)
        at com.example.web.ProfileController.show(ProfileController.java:28)
        ...

   Locked ownable synchronizers:
        - <0x000000071234abcd>
          (a java.util.concurrent.locks.ReentrantLock$NonfairSync)
```

Đây là ví dụ minh họa định dạng; nội dung cụ thể thay đổi theo JVM, JDK và loại synchronizer.

Các phần cần đọc:

1. Dòng đầu cho biết tên thread và metadata JVM.
2. Dòng state cho biết trạng thái quan sát.
3. Các frame `at ...` cho biết call stack.
4. Dòng `waiting to lock` hoặc `parking to wait for` có thể chỉ ra lock đang chờ.
5. Dòng `locked` hoặc danh sách `Locked ownable synchronizers` có thể cho biết lock thread đang giữ.
6. Các frame phía dưới thường lần ngược về caller trong ứng dụng.

Đừng chỉ chụp một dòng state. Một thread BLOCKED ở `Cache.get` có ý nghĩa khác với thread WAITING ở `CountDownLatch.await` hoặc thread TIMED_WAITING ở `Thread.sleep`.

## 3. Đọc stack frame từ trên xuống dưới

Trong thread dump, frame đầu tiên thường là vị trí gần nhất mà thread đang thực thi hoặc đang bị chặn. Các frame tiếp theo là caller đã gọi frame phía trên.

Ví dụ:

```text
at java.lang.Object.wait(Native Method)
at com.example.queue.Worker.awaitNext(Worker.java:72)
at com.example.queue.Worker.run(Worker.java:41)
at java.lang.Thread.run(Thread.java:...)
```

Cách đọc:

- Thread đang chờ bên trong `Object.wait()`.
- Lời gọi trực tiếp từ code ứng dụng là `Worker.awaitNext`, dòng 72.
- Worker được khởi chạy qua `Worker.run`, dòng 41.
- `Thread.run` là điểm vào của thread.

Khi tìm nguyên nhân, bắt đầu ở frame trên cùng để nhận diện thao tác đang chờ, sau đó đi xuống tới frame đầu tiên thuộc package ứng dụng. Frame đó thường là vị trí code cần xem trước tiên.

Không mặc định frame đầu tiên luôn là lỗi. Nó có thể là điểm chờ được thiết kế đúng; nguyên nhân thực sự có thể nằm ở caller giữ lock quá lâu hoặc không phát tín hiệu.

Thông tin file và số dòng phụ thuộc debug information được giữ trong class file. Nếu dump chỉ hiển thị `Unknown Source`, không có số dòng hoặc chỉ hiện `Native Method`, hãy dùng build có debug symbols phù hợp và đối chiếu tên class/phương thức với source. Không suy đoán dòng code từ một frame không có line number.

## 4. Xác định frame thuộc ứng dụng hay thư viện

Một stack trace thường trộn nhiều tầng:

| Nhóm frame | Ví dụ | Ý nghĩa |
|---|---|---|
| JDK runtime | `java.lang.Object.wait`, `Thread.sleep` | API nền tảng đang thực hiện thao tác chờ |
| Concurrent library | `LockSupport.park`, AQS, `FutureTask.get` | Cơ chế đồng bộ hoặc chờ kết quả |
| Framework | Servlet container, HTTP client, database driver | Tầng hạ tầng thực thi request |
| Ứng dụng | `com.example.service...` | Nơi gọi API hoặc giữ lock từ nghiệp vụ |

Hãy tìm frame đầu tiên thuộc namespace của ứng dụng. Sau đó đọc các frame caller để hiểu đường đi từ request, message consumer hoặc scheduled task tới thao tác chờ.

Nếu stack trace chỉ có frame framework/JDK, vẫn cần truy caller và thread name để xác định công việc nghiệp vụ. Có thể dùng request ID, trace ID hoặc log tương quan để nối thread dump với request cụ thể.

## 5. Nhận diện chờ lấy intrinsic monitor

Nếu thread đang BLOCKED vì vào `synchronized`, stack trace thường dừng ở phương thức hoặc dòng code cần monitor.

Ví dụ:

```java
public String get(String key) {
    synchronized (cache) {
        return cache.get(key);
    }
}
```

Thread dump có thể hiển thị:

```text
"request-worker-7" BLOCKED
    at com.example.Cache.get(Cache.java:84)
    - waiting to lock <0x...> (a java.util.HashMap)
    at com.example.ProfileService.load(ProfileService.java:51)
```

Cách điều tra:

1. Xác định object monitor ở dòng `waiting to lock`.
2. Tìm thread đang giữ monitor đó trong dump.
3. Đọc stack trace của owner để biết owner giữ monitor ở đoạn nào.
4. Kiểm tra owner có gọi I/O, sleep, callback hoặc lock khác trong vùng synchronized không.
5. Xem nhiều dump để biết thời gian chờ có kéo dài hay chỉ là contention ngắn.

Một thread BLOCKED không nhất thiết là deadlock. Nếu owner đang thực hiện một critical section ngắn và sau đó nhả monitor, waiter có thể tiếp tục bình thường.

## 6. Tìm monitor owner từ thông tin lock

Trong dump HotSpot, một thread chờ vào monitor có thể hiển thị địa chỉ lock object. Thread owner có thể có dòng `locked <...>` với cùng định danh object.

Ví dụ minh họa:

```text
"worker-A" BLOCKED
    at com.example.Cache.refresh(Cache.java:90)
    - waiting to lock <0x0000000012345678>
      (a java.util.HashMap)

"worker-B" RUNNABLE
    at com.example.Cache.rebuild(Cache.java:130)
    - locked <0x0000000012345678>
      (a java.util.HashMap)
```

Trong ví dụ, worker-B là owner của monitor mà worker-A đang chờ. Đọc stack của worker-B để tìm lý do nó giữ monitor.

Định danh object trong thread dump phụ thuộc công cụ/JVM; không coi địa chỉ hiển thị là định danh ổn định giữa các lần dump. Đối chiếu trong cùng một dump và dựa vào thông tin lock owner do JVM cung cấp.

## 7. Nhận diện Object.wait() và trạng thái chờ monitor

Khi stack trace có `Object.wait`, thread đang chờ trên wait set của intrinsic monitor:

```text
"queue-consumer" WAITING (on object monitor)
    at java.lang.Object.wait(Native Method)
    at java.lang.Object.wait(Object.java:...)
    at com.example.Queue.awaitItem(Queue.java:64)
    - waiting on <0x...> (a java.lang.Object)
    at com.example.QueueConsumer.run(QueueConsumer.java:31)
```

Khác với BLOCKED khi chờ vào synchronized, `Object.wait()` nhả monitor trong lúc chờ. Khi được notify hoặc timeout, thread phải lấy lại monitor trước khi tiếp tục.

Điểm cần điều tra:

- Predicate mà thread đang chờ có được cập nhật không?
- Có đường code nào gọi `notify()` hoặc `notifyAll()` trên đúng object không?
- Thread phát notify có lấy cùng monitor không?
- Có nhánh lỗi hoặc shutdown nào quên đánh thức waiter không?
- Waiter có kiểm tra predicate trong vòng `while` không?

Một waiter WAITING có thể hoàn toàn bình thường nếu queue đang rỗng và producer sẽ thêm dữ liệu sau đó. Nó đáng nghi khi không có đường tiến triển để predicate trở thành true.

## 8. Nhận diện LockSupport.park và AQS

Các synchronizer hiện đại như `ReentrantLock`, `Semaphore`, `CountDownLatch` và một số Future sử dụng cơ chế park để chờ. Stack trace thường chứa những frame như:

```text
at jdk.internal.misc.Unsafe.park(Native Method)
at java.util.concurrent.locks.LockSupport.park(...)
at java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire(...)
at java.util.concurrent.locks.ReentrantLock$Sync.lock(...)
at java.util.concurrent.locks.ReentrantLock.lock(...)
at com.example.service.OrderService.update(OrderService.java:108)
```

Tên frame nội bộ có thể khác giữa các JDK. Ý nghĩa tổng quát là thread đang park trong cơ chế đồng bộ, không phải đang chờ intrinsic monitor.

Cần kiểm tra thêm:

- Thread đang chờ lock/synchronizer nào?
- Ai đang sở hữu synchronizer đó?
- Có thread owner tương ứng trong dump không?
- Thread đang park do lock, condition, semaphore hay Future?
- Có timeout hoặc interrupt path để thoát không?

Đừng kết luận không có lock contention chỉ vì state không phải BLOCKED. `Thread.State.BLOCKED` chỉ mô tả việc chờ intrinsic monitor; AQS/LockSupport thường được biểu diễn là WAITING hoặc TIMED_WAITING.

## 9. Nhận diện ReentrantLock contention

Khi một thread gọi `ReentrantLock.lock()` mà lock đã được thread khác giữ, waiter có thể park trong AQS. Stack trace thường cho thấy lời gọi từ code ứng dụng đi qua `ReentrantLock` và `LockSupport`.

```java
private final Lock lock = new ReentrantLock();

public void update() {
    lock.lock();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
```

Nếu nhiều thread cùng dừng ở `OrderService.update` hoặc cùng một helper, hãy tìm thread đang giữ ownable synchronizer. ThreadInfo hoặc thread dump có thể liệt kê synchronizer đang giữ và thông tin owner.

Đừng chỉ nhìn frame `LockSupport.park` rồi cho rằng lỗi nằm trong JDK. Frame đó là cơ chế chờ; frame ứng dụng caller và owner stack mới thường giúp tìm nguyên nhân.

## 10. WAITING trên Condition.await()

Với `Condition.await()`, thread thường park qua cơ chế synchronizer. Stack có thể chứa:

```text
at jdk.internal.misc.Unsafe.park(Native Method)
at java.util.concurrent.locks.LockSupport.park(...)
at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionNode.block(...)
at java.util.concurrent.locks.AbstractQueuedSynchronizer$ConditionObject.await(...)
at com.example.buffer.BoundedBuffer.take(BoundedBuffer.java:76)
```

Cách điều tra:

- Xác định Condition tương ứng, ví dụ `notEmpty` hoặc `notFull`.
- Đọc predicate trong vòng `while`.
- Tìm tất cả đường cập nhật predicate.
- Tìm đường gọi `signal()` hoặc `signalAll()`.
- Kiểm tra shutdown có cập nhật trạng thái và đánh thức waiter không.

Khi await, thread nhả lock liên kết và reacquire lock trước khi trở về hoặc ném exception. Stack trace chỉ cho thấy vị trí chờ; cần đọc code để xác nhận predicate và signal protocol có đúng không.

## 11. Nhận diện Semaphore.acquire()

Thread chờ permit của Semaphore có thể park qua AQS:

```text
at jdk.internal.misc.Unsafe.park(Native Method)
at java.util.concurrent.locks.LockSupport.park(...)
at java.util.concurrent.locks.AbstractQueuedSynchronizer.acquireSharedInterruptibly(...)
at java.util.concurrent.Semaphore.acquire(...)
at com.example.gateway.RemoteGateway.call(RemoteGateway.java:55)
```

Frame ứng dụng cho biết request đang chờ permit trước khi gọi downstream.

Kiểm tra:

- Số permit ban đầu có phù hợp năng lực tài nguyên không?
- Có đường code nào acquire nhưng quên release không?
- Permit có được release trong finally sau khi acquire thành công không?
- Request giữ permit trong thời gian I/O quá dài không?
- Có timeout hoặc từ chối nhanh khi không lấy được permit không?
- Có quá nhiều thread xếp hàng chờ permit thay vì dùng admission control không?

Một semaphore có queue waiter lớn có thể là dấu hiệu downstream đang chậm hoặc số permit quá thấp; nhưng phải đối chiếu thời gian giữ permit và latency thực tế.

## 12. Nhận diện Future.get() và chờ kết quả

Thread gọi `Future.get()` có thể chờ task hoàn thành. Stack trace có thể cho thấy:

```text
at jdk.internal.misc.Unsafe.park(Native Method)
at java.util.concurrent.locks.LockSupport.park(...)
at java.util.concurrent.FutureTask.awaitDone(...)
at java.util.concurrent.FutureTask.get(...)
at com.example.service.ReportService.generate(ReportService.java:142)
```

Điều tra theo hai phía:

- **Caller:** vì sao phải chờ kết quả? Có thể dùng timed get, compose async hoặc trả trạng thái chấp nhận xử lý không?
- **Task thực thi:** worker nào đang chạy task? Task bị block ở I/O, lock hay đang xử lý CPU?
- **Executor:** có đủ worker không? Có task nào đang chờ trong queue? Có deadlock do task trong pool chờ một task khác nhưng pool đã hết worker?

Nếu một task trong fixed-size thread pool submit task con vào cùng pool rồi gọi `get()`, tất cả worker có thể bị chiếm bởi task cha đang chờ task con; task con không còn worker để chạy. Stack trace của cả caller lẫn executor workers giúp nhận ra kiểu thread starvation này.

## 13. Nhận diện Thread.join()

Thread gọi `join()` chờ thread đích kết thúc. Stack trace có thể dừng ở:

```text
at java.lang.Object.wait(Native Method)
at java.lang.Thread.join(Thread.java:...)
at com.example.service.BatchService.awaitWorker(BatchService.java:90)
```

Trong trường hợp này, thread đang chờ không nhất thiết bị deadlock. Nó chờ thread đích kết thúc.

Hãy xác định:

- Thread nào là thread đích?
- Thread đích đang ở state nào và stack trace ở đâu?
- Thread đích có chờ ngược caller hoặc chờ lock mà caller đang giữ không?
- Caller có đang giữ monitor trong lúc join không?

Một lỗi phổ biến là gọi join trong synchronized block trong khi thread đích cần cùng monitor để hoàn tất. Caller giữ monitor và đợi thread đích; thread đích chờ monitor do caller giữ. Đây có thể tạo deadlock.

## 14. Nhận diện Thread.sleep() và polling

Stack trace có `Thread.sleep` cho biết thread đang ngủ theo thời lượng:

```text
at java.lang.Thread.sleep(Native Method)
at com.example.scheduler.Poller.run(Poller.java:48)
```

Sleep không tự nhả monitor. Nếu frame caller nằm bên trong synchronized method/block, thread vẫn giữ monitor trong suốt thời gian sleep.

Cần kiểm tra:

- Sleep có nằm trong critical section không?
- Đây có phải polling loop liên tục không?
- Có thể dùng BlockingQueue, Condition, event hoặc scheduled task thay polling không?
- Interval có tạo latency không cần thiết hoặc tải wakeup cao không?
- Interrupt có được xử lý để worker shutdown nhanh không?

Một thread TIMED_WAITING ở sleep thường không phải vấn đề. Nhiều thread sleep cùng giữ một monitor hoặc polling quá dày có thể gây nghẽn và latency.

## 15. Nhận diện I/O wait và native frames

Stack trace có thể dừng trong socket, file hoặc database driver:

```text
at sun.nio.ch.Net.poll(Native Method)
at sun.nio.ch.SocketDispatcher.read(...)
at sun.nio.ch.NioSocketImpl.implRead(...)
at java.net.Socket$SocketInputStream.read(...)
at com.example.client.RemoteClient.fetch(RemoteClient.java:73)
```

Tên frame thực tế phụ thuộc JDK và thư viện. Điểm quan trọng là I/O chờ không nhất thiết được biểu diễn bằng `Thread.State.BLOCKED`. Thread có thể ở RUNNABLE theo mô hình trạng thái JVM dù đang chờ thao tác native hoặc hệ điều hành.

Khi thấy I/O frame:

- Xác định host/endpoint hoặc resource liên quan từ log/trace.
- Kiểm tra connect/read/request timeout.
- Kiểm tra connection pool và số thread đang chờ connection.
- Kiểm tra downstream latency và network.
- Xem thread có giữ monitor hoặc permit trong suốt I/O không.
- Đối chiếu nhiều dump để xem các thread cùng mắc ở một dependency.

Không tăng thread pool ngay khi thấy nhiều thread ở I/O. Trước tiên xác định timeout, pool và năng lực downstream; thêm thread có thể làm tăng số request đồng thời và khiến dependency quá tải hơn.

## 16. Dùng Thread.getStackTrace() và Thread.getAllStackTraces()

Đối với thread hiện tại, có thể lấy stack trace bằng:

```java
StackTraceElement[] frames =
        Thread.currentThread().getStackTrace();

for (StackTraceElement frame : frames) {
    System.out.println(frame);
}
```

Để lấy stack của các thread đang sống trong JVM:

```java
import java.util.Map;

Map<Thread, StackTraceElement[]> all =
        Thread.getAllStackTraces();

for (Map.Entry<Thread, StackTraceElement[]> entry
        : all.entrySet()) {
    Thread thread = entry.getKey();

    System.out.println(
            thread.getName() + " " + thread.getState());

    for (StackTraceElement frame : entry.getValue()) {
        System.out.println("    at " + frame);
    }
}
```

Cách này hữu ích cho chẩn đoán trong ứng dụng hoặc test. Tuy nhiên, nó chỉ cung cấp stack frames, không cung cấp đầy đủ monitor owner và ownable synchronizer metadata như ThreadMXBean/ThreadInfo.

Việc lấy stack của tất cả thread có chi phí và kết quả vẫn là snapshot. Không gọi liên tục trong hot path hoặc dùng kết quả để điều khiển đồng bộ.

## 17. Dùng ThreadMXBean và ThreadInfo để lấy stack cùng lock metadata

JMX cung cấp API có cấu trúc để lấy thread info:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.lang.management.MonitorInfo;
import java.lang.management.LockInfo;

public final class ThreadDumpReader {
    public static void printThreads() {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        boolean monitors = bean.isObjectMonitorUsageSupported();
        boolean synchronizers = bean.isSynchronizerUsageSupported();

        ThreadInfo[] infos =
                bean.dumpAllThreads(monitors, synchronizers);

        for (ThreadInfo info : infos) {
            if (info == null) {
                continue;
            }

            System.out.println(info.getThreadName()
                    + " state=" + info.getThreadState());
            System.out.println("waiting lock=" + info.getLockInfo());
            System.out.println("owner="
                    + info.getLockOwnerName()
                    + " id=" + info.getLockOwnerId());

            for (StackTraceElement frame : info.getStackTrace()) {
                System.out.println("    at " + frame);
            }

            for (MonitorInfo monitor : info.getLockedMonitors()) {
                System.out.println("    locked monitor=" + monitor);
            }

            for (LockInfo lock : info.getLockedSynchronizers()) {
                System.out.println("    locked synchronizer=" + lock);
            }
        }
    }
}
```

`ThreadInfo` kết hợp stack trace với state, lock đang chờ, owner, monitor đang giữ và synchronizer đang giữ (nếu JVM hỗ trợ và đã yêu cầu lấy thông tin).

Các getter lock có thể trả null hoặc mảng rỗng khi không có dữ liệu tương ứng. Monitor/synchronizer usage có thể không được JVM hỗ trợ; kiểm tra capability trước khi yêu cầu.

Đây là API monitoring, không phải phép đồng bộ. Kết quả không phải snapshot nguyên tử của toàn bộ ứng dụng và có thể đã cũ ngay khi được in ra.

## 18. Đọc lock owner và phân biệt lock đang chờ với lock đang giữ

Trong `ThreadInfo`, các khái niệm khác nhau:

| API | Thông tin |
|---|---|
| `getLockInfo()` | Lock mà thread đang chờ hoặc liên quan đến trạng thái chờ |
| `getLockOwnerId()` | Thread ID của owner nếu xác định được; có thể là -1 |
| `getLockOwnerName()` | Tên owner nếu xác định được |
| `getLockedMonitors()` | Monitor mà thread đang giữ |
| `getLockedSynchronizers()` | Ownable synchronizer mà thread đang giữ |
| `getStackTrace()` | Stack frames tại thời điểm lấy thông tin |

Một thread đang chờ trên `Object.wait()` đã nhả monitor trong lúc chờ; do đó không nhất thiết có lock owner như trường hợp BLOCKED chờ vào monitor. Một thread park trên Condition cũng đã nhả lock liên kết trong thời gian await.

Nếu `getLockOwnerId()` trả -1, không suy ra không có contention; có thể loại chờ đó không có owner hiện tại hoặc JVM không xác định được owner theo loại synchronizer.

## 19. Nhận diện deadlock qua nhiều stack trace

Deadlock thường biểu hiện thành chuỗi thread chờ lock mà owner lại đang chờ lock do thread khác giữ. Ví dụ:

```text
Thread A:
    waiting to lock L2
    owns L1

Thread B:
    waiting to lock L1
    owns L2

Wait-for cycle:
    A -> L2 (owned by B)
    B -> L1 (owned by A)
```

Khi đọc dump:

1. Tìm thread BLOCKED hoặc thread park chờ synchronizer.
2. Xác định lock đang chờ và owner.
3. Tìm stack của owner.
4. Lặp lại để dựng chuỗi chờ.
5. Nếu chuỗi quay lại thread ban đầu, có vòng chờ cần điều tra.

Không phải mọi nhóm BLOCKED đều deadlock. Deadlock cần chu trình phụ thuộc; một thread chờ owner đang chạy bình thường không đủ để kết luận.

Có thể dùng `ThreadMXBean.findDeadlockedThreads()` để hỗ trợ phát hiện deadlock trên monitor và ownable synchronizer. Kết quả vẫn cần stack trace và lock graph để hiểu nguyên nhân.

## 20. Lấy thread dump bằng jcmd

Trên JDK hiện đại, `jcmd` là công cụ phù hợp để yêu cầu JVM đang chạy in thread dump:

```text
jcmd <pid> Thread.print
```

Để yêu cầu thêm thông tin lock:

```text
jcmd <pid> Thread.print -l
```

Quy trình:

1. Xác định đúng PID của JVM.
2. Chạy lệnh từ môi trường có quyền attach phù hợp.
3. Lưu output kèm timestamp.
4. Lặp lại vài lần với khoảng cách phù hợp nếu cần quan sát tiến triển.
5. So sánh thread name, state, stack và lock owner qua các dump.

Trên môi trường production, cần tuân thủ quyền truy cập và quy trình vận hành. Thread dump có thể chứa tên class, đường dẫn, SQL hoặc dữ liệu nhạy cảm trong stack/log; lưu trữ và chia sẻ theo chính sách bảo mật.

## 21. So sánh nhiều dump để phân biệt chờ ngắn và tắc nghẽn

Một dump chỉ là một thời điểm. Lấy nhiều dump cách nhau giúp nhận diện mẫu:

| Quan sát qua nhiều dump | Khả năng cần kiểm tra |
|---|---|
| Cùng thread, cùng frame, cùng lock owner kéo dài | Critical section bị giữ lâu hoặc owner bị kẹt |
| BLOCKED luân phiên, owner thay đổi | Contention cao nhưng có tiến triển |
| Nhiều thread chờ cùng một Future | Task nền chậm hoặc executor thiếu worker |
| Nhiều thread park trên Semaphore | Permit bị giữ lâu hoặc downstream chậm |
| Nhiều thread chờ Condition nhưng predicate không đổi | Thiếu signal hoặc lỗi state transition |
| Nhiều thread ở cùng I/O frame | Dependency/network/connection pool có thể nghẽn |
| Stack thay đổi qua từng dump | Thread có tiến triển; cần xem thời gian từng bước |

So sánh cần giữ cùng thread ID hoặc tên thread khi có thể, nhưng thread ID có thể được tái sử dụng sau khi thread kết thúc. Ghép thêm thread name, start time, application trace và timestamp.

## 22. JFR bổ sung cho stack trace snapshot

Java Flight Recorder (JFR) ghi nhận sự kiện theo thời gian, giúp bổ sung cho thread dump khi cần hiểu tần suất và thời lượng chờ.

Các event thường hữu ích:

- `jdk.JavaMonitorEnter`: thời gian chờ vào intrinsic monitor.
- `jdk.JavaMonitorWait`: thời gian chờ trên monitor.
- `jdk.ThreadPark`: thời gian thread bị park.
- `jdk.SocketRead` và `jdk.SocketWrite`: các thao tác socket I/O.
- `jdk.FileRead` và `jdk.FileWrite`: các thao tác file I/O.

Thread dump trả lời “thread đang ở đâu tại thời điểm này?”. JFR giúp trả lời “thread đã chờ bao lâu, sự kiện nào lặp lại và tần suất ra sao?”.

Không phải mọi event đều được ghi trong mọi profile. Cần kiểm tra cấu hình recording và ngưỡng event; không suy ra không có contention chỉ vì recording không chứa event tương ứng.

## 23. Quy trình đọc stack trace khi thread không tiến triển

Thực hiện theo thứ tự:

1. Lấy thread dump bằng `jcmd <pid> Thread.print -l`.
2. Nhóm thread theo state và thread name.
3. Đọc frame trên cùng để nhận diện API đang chờ hoặc đang chạy.
4. Đi xuống frame đầu tiên thuộc code ứng dụng.
5. Nếu có monitor/synchronizer, tìm owner và đọc stack của owner.
6. Với `Object.wait`/Condition/latch/semaphore, tìm predicate hoặc tín hiệu cần để waiter tiến triển.
7. Với Future.get/join, xác định task/thread đích và kiểm tra chờ ngược.
8. Với I/O, kiểm tra timeout, connection pool và downstream.
9. Lấy thêm dump để xem stack/state có tiến triển không.
10. Dùng ThreadMXBean/JFR khi cần lock metadata hoặc thời gian chờ.
11. Sửa nguyên nhân ở code ứng dụng hoặc cấu hình tài nguyên.
12. Đo lại latency, throughput, CPU và số thread chờ sau thay đổi.

Đừng kết luận từ một frame JDK duy nhất. Frame JDK thường cho biết cơ chế chờ; caller ứng dụng, owner stack và trạng thái qua thời gian mới giúp giải thích vì sao thread đi tới đó.

## 24. Các lỗi thường gặp khi đọc stack trace

| Lỗi | Hậu quả | Cách đọc đúng |
|---|---|---|
| Chỉ nhìn dòng state | Không biết thread đang chờ ở đâu | Đọc stack từ frame trên cùng xuống caller |
| Chỉ nhìn frame JDK | Quy lỗi cho runtime | Tìm frame ứng dụng đầu tiên và owner |
| Nghĩ mọi lock wait đều BLOCKED | Bỏ sót AQS/park contention | Nhận diện LockSupport/AQS và lock metadata |
| Nhầm Object.wait với monitor entry | Nghĩ waiter vẫn giữ monitor | wait nhả monitor rồi reacquire |
| Nghĩ thread WAITING luôn lỗi | Báo động giả với worker/consumer bình thường | Xác định predicate và đường đánh thức |
| Không tìm owner của monitor | Không biết thread nào giữ lock lâu | Đối chiếu lock identity trong cùng dump |
| Nghĩ lock owner luôn có với mọi wait | Hiểu sai Condition/park | Owner có thể không xác định hoặc lock đã nhả |
| Dùng getState/getStackTrace để điều khiển | Race do snapshot thay đổi | Dùng API coordination thực sự |
| Kết luận deadlock từ nhiều BLOCKED | Không chứng minh có chu trình | Dựng wait-for graph hoặc dùng ThreadMXBean |
| Chỉ lấy một dump | Không phân biệt chờ ngắn và nghẽn lâu | So sánh nhiều dump/JFR |
| Thấy I/O frame rồi tăng thread pool | Có thể làm downstream quá tải hơn | Kiểm tra timeout, pool và năng lực dependency |

## 25. Bài thực hành

**Bối cảnh:** Một API service có cache dùng synchronized, một worker dùng ReentrantLock, một consumer chờ queue và một request chờ kết quả Future. Nhiệm vụ là tìm vị trí chờ từ thread dump.

### Bài A — Monitor contention

1. Tạo hai thread cùng dùng một monitor.
2. Cho thread A giữ monitor trong một đoạn code có kiểm soát.
3. Cho thread B vào synchronized cùng object.
4. Lấy thread dump.
5. Tìm frame ứng dụng của B và owner stack của A.

### Bài B — Condition và LockSupport

1. Tạo một ReentrantLock và Condition.
2. Cho thread chờ await.
3. Lấy dump và tìm frame park/AQS/Condition.
4. Signal từ thread khác.
5. Lấy dump tiếp theo và quan sát thread chờ reacquire lock.

### Bài C — Future starvation

1. Tạo fixed-size executor có ít worker.
2. Mỗi task cha submit task con vào cùng executor rồi gọi get.
3. Lấy thread dump khi worker đều đang chờ Future.
4. Xác định task con không có worker để chạy.
5. Sửa bằng compose async, executor phù hợp hoặc không block worker trên task con cùng pool.

### Bài D — I/O wait

1. Tạo client gọi endpoint thử nghiệm có độ trễ.
2. Lấy dump khi request đang chờ đọc response.
3. Tìm frame socket/client và frame ứng dụng gọi nó.
4. Đối chiếu timeout, connection pool và log request.
5. Thử nhiều dump để xác định thread có tiến triển không.

### Bài E — ThreadMXBean và JFR

1. Lấy ThreadInfo của toàn bộ thread.
2. In stack, state, lock owner và synchronizer đang giữ nếu được hỗ trợ.
3. Ghi JFR với event monitor enter/wait và thread park.
4. So sánh snapshot với dữ liệu thời gian.
5. Viết kết luận gồm vị trí chờ, owner/predicate, thời gian chờ và nguyên nhân có bằng chứng.

**Tiêu chí hoàn thành:** đọc được frame trên cùng và caller ứng dụng, phân biệt monitor wait với park, tìm owner khi có, nhận diện I/O/Future wait, và dùng nhiều dump hoặc JFR để xác minh tiến triển.

## 26. Ghi nhớ trọng tâm

- Thread dump chứa state, stack trace và thông tin lock; stack trace mô tả vị trí thread tại thời điểm lấy dump.
- Frame trên cùng thường là vị trí gần nhất; frame phía dưới là caller. Tìm frame ứng dụng đầu tiên sau API JDK/framework.
- `waiting to lock` thường chỉ chờ vào intrinsic monitor; tìm thread đang giữ cùng monitor.
- `Object.wait()` nhả monitor trong lúc chờ; waiter phải reacquire trước khi trở về.
- `LockSupport.park`/AQS thường chỉ ra thread đang chờ synchronizer như ReentrantLock, Condition, Semaphore hoặc Future.
- Thread chờ ReentrantLock thường không ở BLOCKED; BLOCKED chỉ dành cho intrinsic monitor entry.
- `Future.get()` và `Thread.join()` cần điều tra task/thread đích, đặc biệt nguy cơ thread starvation hoặc chờ ngược.
- I/O frames không nhất thiết tương ứng với BLOCKED; kiểm tra timeout, connection pool và downstream.
- `Thread.getStackTrace()` và `Thread.getAllStackTraces()` hữu ích cho quan sát; ThreadMXBean bổ sung lock owner và synchronizer metadata.
- ThreadInfo lock owner có thể không xác định; Condition/park waiter có thể đã nhả lock trong lúc chờ.
- Một dump là snapshot; so sánh nhiều dump và dùng JFR để hiểu thời lượng/tần suất contention.
- Dùng stack trace để tìm điểm chờ, rồi xác minh predicate, owner và đường tiến triển trong code ứng dụng.

### Tài liệu tham khảo chuẩn

- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java SE API — StackTraceElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StackTraceElement.html)
- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [Java SE API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html)
- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [JDK Tools — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder — JDK Mission Control](https://docs.oracle.com/en/java/java-components/jdk-mission-control/)
