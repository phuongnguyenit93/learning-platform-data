# Phân biệt BLOCKED, WAITING và TIMED_WAITING

## 1. Vì sao cần phân biệt ba trạng thái?

Khi ứng dụng Java có thread không tiến triển, chỉ nhìn thấy thread “đang chờ” chưa đủ để xác định nguyên nhân. Thread có thể đang chờ lấy monitor của một khối `synchronized`, chờ một tín hiệu từ thread khác, hoặc chờ một khoảng thời gian hữu hạn. Ba tình huống này có cách xử lý khác nhau.

Java biểu diễn trạng thái thread bằng `Thread.State`. Ba trạng thái cần phân biệt:

- **BLOCKED:** thread đang chờ lấy intrinsic monitor để vào một khối hoặc phương thức `synchronized`.
- **WAITING:** thread đang chờ một thread khác thực hiện một hành động cụ thể, không có giới hạn thời gian theo thao tác chờ.
- **TIMED_WAITING:** thread đang chờ một hành động hoặc thời điểm trong một khoảng thời gian giới hạn.

Đây là các trạng thái runtime còn áp dụng trong Java hiện đại. Chúng hữu ích khi đọc thread dump, phân tích contention, kiểm tra deadlock và tìm nguyên nhân latency cao.

## 2. Sáu trạng thái trong Thread.State

`Thread.State` định nghĩa sáu trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `NEW` | Thread đã được tạo nhưng chưa gọi `start()` |
| `RUNNABLE` | Thread đang thực thi trong JVM hoặc sẵn sàng được hệ điều hành cấp CPU |
| `BLOCKED` | Đang chờ lấy intrinsic monitor |
| `WAITING` | Đang chờ vô thời hạn một hành động từ thread khác |
| `TIMED_WAITING` | Đang chờ với giới hạn thời gian |
| `TERMINATED` | `run()` đã kết thúc |

Java không có trạng thái enum riêng tên `RUNNING`. Một thread đang chạy trên CPU và một thread sẵn sàng chạy có thể đều được quan sát là `RUNNABLE`.

Các trạng thái này mô tả trạng thái quan sát của thread, không phải mô hình lập lịch đầy đủ của hệ điều hành. Ví dụ, `RUNNABLE` không bảo đảm thread đang thực sự được CPU thực thi tại đúng thời điểm gọi `getState()`.

## 3. BLOCKED: chờ lấy intrinsic monitor

Thread ở trạng thái `BLOCKED` khi đang chờ lấy monitor để vào một khối hoặc phương thức `synchronized` mà thread khác đang giữ.

Ví dụ:

```java
final Object monitor = new Object();

synchronized (monitor) {
    updateSharedState();
}
```

Nếu thread A đang giữ monitor và thread B chạy tới khối `synchronized (monitor)`, B phải chờ A nhả monitor. Trong thời gian chờ lấy monitor, B có trạng thái `BLOCKED`.

Một thread BLOCKED thường có thể được nhận diện qua thread dump với thông tin tương tự:

```text
"request-worker-2" BLOCKED
    - waiting to lock <0x...>
    - locked by "request-worker-1"
```

Định dạng thực tế có thể khác theo JVM và phiên bản JDK. Cần xem thêm lock owner và stack trace để xác định thread đang giữ monitor ở đâu.

**BLOCKED không đồng nghĩa deadlock.** Thread có thể chỉ chờ một critical section ngắn và tiếp tục bình thường khi owner nhả monitor.

## 4. WAITING: chờ không có timeout

Thread ở trạng thái `WAITING` khi đang chờ một thread khác thực hiện một hành động cụ thể và thao tác chờ không đặt giới hạn thời gian.

Các API phổ biến có thể đưa thread vào WAITING:

| API | Thread chờ điều gì? |
|---|---|
| `Object.wait()` | Đợi thread khác gọi notify/notifyAll trên cùng monitor hoặc bị interrupt |
| `Thread.join()` | Đợi thread đích kết thúc |
| `LockSupport.park()` | Đợi được unpark, interrupt hoặc một tình huống park trở về được cho phép |
| `Condition.await()` | Đợi signal, interrupt hoặc wakeup được cho phép |

Ví dụ:

```java
CountDownLatch ready = new CountDownLatch(1);

Thread worker = new Thread(() -> {
    try {
        ready.await();
        process();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
});

worker.start();
```

Worker chờ cho đến khi một thread khác gọi `ready.countDown()`, hoặc worker bị interrupt. Khi latch chưa được mở, worker thường được quan sát ở WAITING.

WAITING có thể là trạng thái hoàn toàn bình thường trong một worker đang đợi công việc, một consumer đang đợi dữ liệu hoặc một thread điều phối đang đợi tác vụ con kết thúc.

## 5. TIMED_WAITING: chờ có giới hạn thời gian

Thread ở trạng thái `TIMED_WAITING` khi thao tác chờ có thời lượng hoặc deadline hữu hạn.

Các API thường gặp:

| API | Ví dụ | Điều kiện kết thúc chờ |
|---|---|---|
| `Thread.sleep` | `Thread.sleep(1000)` | Hết thời gian hoặc bị interrupt |
| `Object.wait(timeout)` | `monitor.wait(1000)` | Hết timeout, notify/notifyAll hoặc interrupt |
| `Thread.join(timeout)` | `worker.join(1000)` | Thread đích kết thúc hoặc hết timeout |
| `LockSupport.parkNanos` | `parkNanos(1_000_000)` | Hết thời gian, unpark, interrupt hoặc wakeup được cho phép |
| `LockSupport.parkUntil` | `parkUntil(deadline)` | Đến deadline hoặc wakeup được cho phép |
| `Condition.await(timeout)` | `condition.await(1, SECONDS)` | Signal, timeout, interrupt hoặc wakeup được cho phép |

Ví dụ:

```java
Thread worker = new Thread(() -> {
    try {
        Thread.sleep(5000);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
});

worker.start();
```

Trong lúc sleep, worker thường ở TIMED_WAITING. Khi hết năm giây, nó có thể chuyển sang RUNNABLE; điều đó không có nghĩa nó lập tức được CPU chạy.

Timeout chỉ giới hạn thao tác chờ. Nó không tự hủy công việc nghiệp vụ hoặc bảo đảm một thread khác đã hoàn tất.

## 6. BLOCKED, WAITING và TIMED_WAITING khác nhau ở điểm nào?

| Câu hỏi | BLOCKED | WAITING | TIMED_WAITING |
|---|---|---|---|
| Thread đang chờ gì? | Quyền vào intrinsic monitor | Một hành động từ thread khác | Hành động hoặc thời điểm trong giới hạn |
| Có timeout theo thao tác chờ? | Không | Không | Có |
| Ví dụ | Vào `synchronized` đang bị giữ | `wait()`, `join()`, `park()` | `sleep()`, `wait(timeout)`, `join(timeout)` |
| Có cần thread khác tác động? | Thường cần owner nhả monitor | Thường cần signal/unpark/termination/interrupt | Có thể tự thức dậy khi timeout |
| Hướng điều tra | Monitor owner và critical section | Ai phải signal/unpark hoặc kết thúc? | Timeout, deadline và thao tác chờ |

Đừng kết luận chỉ dựa trên tên trạng thái. Hãy đọc stack trace để biết thread đang đứng ở API nào, lock nào và thread nào có thể làm nó tiến triển.

## 7. Object.wait() nhả monitor, Thread.sleep() thì không

Đây là khác biệt quan trọng khi chẩn đoán BLOCKED và WAITING.

`Object.wait()`:

- Chỉ được gọi khi thread đang sở hữu monitor của object.
- Nhả monitor đó khi đi vào trạng thái chờ.
- Chờ notify/notifyAll, interrupt hoặc timeout nếu có.
- Trước khi `wait()` trở về hoặc ném `InterruptedException`, thread phải lấy lại monitor.

`Thread.sleep()`:

- Không yêu cầu sở hữu monitor.
- Không nhả bất kỳ monitor nào thread đang giữ.
- Chờ hết thời gian hoặc bị interrupt.

Ví dụ:

```java
synchronized (monitor) {
    Thread.sleep(5000); // Vẫn giữ monitor trong lúc ngủ.
}
```

Nếu thread A sleep trong synchronized block, thread B muốn vào cùng monitor sẽ ở BLOCKED trong lúc A sleep. Đây là nguyên nhân phổ biến khiến một thao tác “chỉ sleep một chút” lại làm các request khác bị nghẽn.

Ngược lại:

```java
synchronized (monitor) {
    monitor.wait(); // Nhả monitor khi chờ.
}
```

Thread A chuyển sang chờ và nhả monitor, cho phép thread khác vào vùng synchronized để cập nhật trạng thái và notify.

## 8. wait() chuyển từ WAITING sang BLOCKED khi reacquire monitor

Sau khi một thread đang gọi `wait()` được notify hoặc timeout, nó không lập tức tiếp tục chạy bên trong synchronized block. Nó phải cạnh tranh lấy lại monitor.

Một chuỗi trạng thái có thể là:

```text
Thread A                         Thread B
--------                         --------
synchronized(monitor)
monitor.wait()
  | nhả monitor
  | -> WAITING
                                 synchronized(monitor)
                                 cập nhật state
                                 monitor.notify()
                                 tiếp tục giữ monitor
  | được notify
  | chờ lấy lại monitor
  | -> BLOCKED
                                 monitor exit
  | lấy lại monitor
  | wait() trở về
  | -> RUNNABLE
```

Vì vậy, một thread đã được notify vẫn có thể xuất hiện ở BLOCKED nếu thread phát notify hoặc thread khác đang giữ monitor. Thread dump có thể cho thấy trạng thái chuyển tiếp này.

Luôn kiểm tra predicate trong vòng `while` sau khi `wait()` trở về; notify chỉ đánh thức waiter, không bảo đảm điều kiện nghiệp vụ vẫn đúng.

## 9. WAITING do LockSupport.park() và Condition.await()

Nhiều cấu trúc đồng bộ hiện đại trong `java.util.concurrent` sử dụng `LockSupport.park()` để tạm dừng thread khi phải chờ.

Ví dụ:

- `ReentrantLock.lock()` khi lock đang bị thread khác giữ thường đưa waiter vào cơ chế park.
- `Condition.await()` chờ signal trên Condition.
- `CountDownLatch.await()` chờ count về 0.
- `Semaphore.acquire()` chờ permit.
- Một số thao tác chờ của Future hoặc synchronizer cũng có thể park.

Các thread này thường xuất hiện ở WAITING nếu chờ không timeout hoặc TIMED_WAITING nếu dùng biến thể có timeout. Chúng không nhất thiết xuất hiện ở BLOCKED, vì BLOCKED trong `Thread.State` mô tả việc chờ intrinsic monitor.

Đặc biệt, **chờ ReentrantLock không đồng nghĩa BLOCKED**. Trong implementation phổ biến dựa trên AQS và LockSupport, thread chờ lock thường được park. Hãy xem stack trace và lock information thay vì suy luận từ việc “đang chờ lock” theo nghĩa chung.

## 10. Ví dụ quan sát thread đang BLOCKED

Ví dụ dưới đây giữ một intrinsic monitor trong thời gian ngắn. Thread contender cố vào cùng monitor nên có thể được quan sát ở BLOCKED.

```java
import java.util.concurrent.CountDownLatch;

public final class BlockedStateDemo {
    public static void main(String[] args) throws Exception {
        final Object monitor = new Object();
        final CountDownLatch ownerHasLock = new CountDownLatch(1);

        Thread owner = new Thread(() -> {
            synchronized (monitor) {
                ownerHasLock.countDown();
                try {
                    Thread.sleep(3000);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "monitor-owner");

        Thread contender = new Thread(() -> {
            synchronized (monitor) {
                System.out.println("contender entered");
            }
        }, "monitor-contender");

        owner.start();
        ownerHasLock.await();
        contender.start();

        long deadline = System.nanoTime()
                + java.util.concurrent.TimeUnit.SECONDS.toNanos(2);

        while (contender.getState() != Thread.State.BLOCKED
                && System.nanoTime() - deadline < 0) {
            Thread.sleep(1);
        }

        System.out.println("contender = " + contender.getState());

        owner.join();
        contender.join();
    }
}
```

Trong điều kiện contender đã được scheduler chạy tới lệnh vào synchronized trước khi owner nhả monitor, trạng thái quan sát sẽ là BLOCKED. Vòng chờ có deadline tránh việc ví dụ phụ thuộc vào một lần sleep cố định; dù vậy, quan sát thread state vẫn là snapshot và có thể thay đổi ngay sau khi in.

## 11. Ví dụ quan sát WAITING và TIMED_WAITING

Có thể dùng latch để tạo waiter và sleep để tạo timed waiter:

```java
import java.util.concurrent.CountDownLatch;

public final class WaitingStateDemo {
    public static void main(String[] args) throws Exception {
        final CountDownLatch neverOpened = new CountDownLatch(1);

        Thread waiting = new Thread(() -> {
            try {
                neverOpened.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "indefinite-waiter");

        Thread timed = new Thread(() -> {
            try {
                Thread.sleep(5000);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "timed-waiter");

        waiting.start();
        timed.start();

        Thread.sleep(100);
        System.out.println("waiting = " + waiting.getState());
        System.out.println("timed = " + timed.getState());

        waiting.interrupt();
        timed.interrupt();

        waiting.join();
        timed.join();
    }
}
```

Trong lúc các thread thực sự đang chờ, kết quả thường là WAITING cho latch và TIMED_WAITING cho sleep. Khoảng sleep 100 ms chỉ giúp ví dụ dễ quan sát; không phải cơ chế đồng bộ bảo đảm thread đã vào đúng trạng thái.

Trong kiểm thử tự động, nên chờ trạng thái với deadline hoặc dùng latch xác nhận tiến trình, thay vì giả định một thời gian sleep cố định luôn tạo ra một state cụ thể.

## 12. Thread.getState(): chỉ dùng để quan sát

Có thể đọc trạng thái hiện tại bằng:

```java
Thread.State state = worker.getState();

switch (state) {
    case BLOCKED:
        System.out.println("Waiting for a monitor");
        break;
    case WAITING:
        System.out.println("Waiting indefinitely");
        break;
    case TIMED_WAITING:
        System.out.println("Waiting with a timeout");
        break;
    default:
        System.out.println("State = " + state);
}
```

`getState()` được thiết kế cho monitoring và debugging, không phải để điều khiển đồng bộ. Giá trị trả về chỉ là snapshot tại thời điểm gọi; thread có thể đổi trạng thái ngay sau đó.

Không viết logic kiểu:

```java
if (worker.getState() == Thread.State.WAITING) {
    // Giả định worker chắc chắn đang chờ và gọi notify.
}
```

Trạng thái có thể đổi trước khi hành động tiếp theo xảy ra. Dùng giao thức đồng bộ thật như Lock, Condition, Semaphore, CountDownLatch hoặc Future để phối hợp thread.

## 13. Phân biệt trạng thái với nguyên nhân

Một trạng thái không giải thích đầy đủ vì sao thread chưa tiến triển:

| Trạng thái | Nguyên nhân có thể gặp | Cần xem gì tiếp? |
|---|---|---|
| BLOCKED | Monitor bị giữ lâu, critical section lớn, lock order gây deadlock | Lock owner, stack trace của owner, thời gian giữ monitor |
| WAITING | Đợi latch, condition, queue, thread khác hoặc park | API chờ, predicate, thread nào phải signal/unpark/countDown |
| TIMED_WAITING | Sleep, timed wait, timeout, backoff, timed lock acquisition | Timeout được cấu hình, deadline, liệu thread có thức dậy lặp lại |
| RUNNABLE | Đang tính toán, bận vòng lặp, hoặc sẵn sàng chờ CPU | CPU usage, stack trace, profiling |
| TERMINATED | Công việc đã kết thúc hoặc thread lỗi | Exception/log và kết quả Future nếu có |

Nếu hàng trăm thread cùng WAITING trên một latch, đó có thể là thiết kế bình thường nếu latch sẽ được mở. Nếu latch không bao giờ được countDown do lỗi lifecycle, chúng có thể chờ vô hạn. Cần truy ra điều kiện tiến triển, không chỉ đếm state.

## 14. Dùng thread dump để xác định lock owner và stack

Thread dump cho thấy trạng thái, stack trace và trong nhiều trường hợp cả monitor/synchronizer mà thread đang chờ hoặc đang giữ.

Trên môi trường JDK, có thể dùng:

```text
jcmd <pid> Thread.print
```

Hoặc công cụ chẩn đoán:

```text
jstack <pid>
```

Khi đọc dump:

1. Tìm thread ở BLOCKED.
2. Xem dòng lock mà nó đang chờ.
3. Tìm thread đang sở hữu lock đó.
4. Đọc stack trace của owner để xác định vùng code giữ lock.
5. Kiểm tra owner có đang sleep, I/O, gọi callback hoặc chờ một lock khác hay không.
6. So sánh nhiều thread dump cách nhau một khoảng để xem trạng thái có tiến triển.

Một dump đơn lẻ chỉ là ảnh chụp. Nhiều dump theo thời gian giúp phân biệt một chờ ngắn bình thường với một điểm nghẽn kéo dài.

## 15. Dùng ThreadMXBean để lấy thông tin và phát hiện deadlock

JMX cung cấp `ThreadMXBean` để quan sát thread trong JVM. Có thể lấy thông tin thread và phát hiện deadlock liên quan monitor hoặc ownable synchronizer:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class ThreadDiagnostics {
    public static void reportDeadlocks() {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        long[] ids = bean.findDeadlockedThreads();
        if (ids == null) {
            System.out.println("No deadlocked threads detected");
            return;
        }

        ThreadInfo[] infos =
                bean.getThreadInfo(ids, true, true);

        for (ThreadInfo info : infos) {
            if (info != null) {
                System.out.println(info);
                System.out.println(
                        "owner = " + info.getLockOwnerName());
            }
        }
    }
}
```

`findDeadlockedThreads()` tìm deadlock khi các thread chờ monitor hoặc ownable synchronizer. `findMonitorDeadlockedThreads()` chỉ tập trung vào monitor. Các thao tác này phục vụ chẩn đoán; chúng không tự sửa deadlock.

Thông tin có thể gồm lock đang chờ, owner, stack trace, monitor được giữ và synchronizer được giữ. Việc lấy thread info có chi phí; không nên gọi dày đặc trên hot path.

## 16. ReentrantLock contention không nhất thiết là BLOCKED

Một nguồn nhầm lẫn là mọi thread “đang chờ lock” đều được cho là BLOCKED. Trong Java, `Thread.State.BLOCKED` có nghĩa cụ thể: chờ intrinsic monitor.

`ReentrantLock` sử dụng cơ chế đồng bộ tường minh. Khi không lấy được lock, implementation phổ biến dựa trên AbstractQueuedSynchronizer có thể đưa thread vào trạng thái park qua LockSupport. Thread dump vì vậy thường thể hiện WAITING hoặc TIMED_WAITING với stack có `LockSupport.park`/AQS.

Ví dụ:

```java
Lock lock = new ReentrantLock();

lock.lock();
try {
    update();
} finally {
    lock.unlock();
}
```

Nếu thread khác chờ `lock.lock()`, hãy kiểm tra stack trace và synchronizer owner. Đừng kết luận không có lock contention chỉ vì không thấy BLOCKED.

Với `tryLock(timeout, unit)`, thread có thể chờ tối đa thời lượng chỉ định nên thường được quan sát ở TIMED_WAITING trong lúc park. State thực tế vẫn phụ thuộc implementation và thời điểm lấy snapshot.

## 17. Condition.await() khác Object.wait() ở loại lock

Cả `Object.wait()` và `Condition.await()` đều có thao tác chờ và nhả cơ chế đồng bộ tương ứng, nhưng chúng gắn với hai loại lock khác nhau:

- `Object.wait()` yêu cầu thread giữ intrinsic monitor của object; khi chờ, nó nhả monitor.
- `Condition.await()` yêu cầu thread giữ Lock liên kết với Condition; khi chờ, nó nhả Lock đó theo hợp đồng Condition.
- Khi được đánh thức, thread phải lấy lại monitor hoặc Lock trước khi thao tác chờ trở về.
- `Condition.await()` không dùng chung monitor wait set với `Object.wait()`.

Thread chờ vô thời hạn thường được quan sát ở WAITING; các overload timed thường ở TIMED_WAITING. Dùng predicate loop `while` cho cả hai vì có spurious wakeup và trạng thái có thể đổi trước khi thread lấy lại lock.

## 18. TIMED_WAITING không có nghĩa là thread chắc chắn sẽ tự hoàn thành công việc

Một thread sleep 5 giây sẽ hết thời gian chờ sau khoảng thời gian đó, nhưng nó chỉ trở thành runnable; scheduler có thể chưa cấp CPU ngay. Một thread gọi `wait(5000)` có thể được notify sớm, rồi phải reacquire monitor. Một thread `tryLock(5, SECONDS)` có thể lấy lock trước timeout hoặc hết thời gian chờ mà không lấy được.

Cần phân biệt:

- Timeout của thao tác chờ.
- Thời điểm thread được đánh thức.
- Thời điểm thread reacquire lock nếu có.
- Thời điểm thread thực sự được CPU chạy.
- Kết quả nghiệp vụ sau khi tiếp tục.

Không dùng TIMED_WAITING làm bằng chứng rằng request chắc chắn sẽ hoàn tất trong timeout đã đặt. Timeout ở một tầng không tự giới hạn I/O hoặc công việc ở tầng khác.

## 19. Các dấu hiệu chẩn đoán thường gặp

| Dấu hiệu trong dump | Diễn giải cần kiểm tra |
|---|---|
| Nhiều BLOCKED cùng chờ một monitor | Một critical section hoặc monitor owner đang tạo contention |
| Một chuỗi BLOCKED theo vòng owner | Có thể có monitor deadlock; kiểm tra đồ thị chờ |
| Nhiều WAITING trên cùng CountDownLatch | Kiểm tra ai sẽ countDown và mọi nhánh lỗi có bỏ lỡ tín hiệu không |
| Nhiều WAITING trên Condition | Kiểm tra predicate, signal path và shutdown |
| Nhiều WAITING ở LockSupport.park/AQS | Có thể là lock/permit/future contention; xác định synchronizer owner |
| Nhiều TIMED_WAITING ở sleep | Có thể là polling/backoff hoặc thread ngủ trong critical section |
| Nhiều TIMED_WAITING ở timed park | Kiểm tra timeout, retry loop và thời gian chờ lock |
| RUNNABLE lâu, CPU cao | Có thể là busy loop hoặc xử lý CPU-bound |
| RUNNABLE lâu, CPU thấp | Có thể đang chờ tài nguyên bên ngoài hoặc chờ kernel; cần xem stack và profiling |

Một trạng thái lặp lại qua nhiều thread dump đáng chú ý hơn một lần quan sát tức thời. Hãy ghép state, stack trace, lock owner, CPU, latency và log theo cùng khoảng thời gian.

## 20. JFR và quan sát contention theo thời gian

Java Flight Recorder (JFR) cung cấp dữ liệu sự kiện theo thời gian để phân tích monitor contention, monitor wait và thread park. Các event hữu ích gồm:

- `jdk.JavaMonitorEnter`: thời gian chờ vào intrinsic monitor.
- `jdk.JavaMonitorWait`: thao tác chờ trên monitor.
- `jdk.ThreadPark`: thread bị park bởi các synchronizer hoặc cơ chế park.

JFR giúp xác định lock nào gây thời gian chờ lớn, thread nào liên quan và sự kiện lặp lại trong workload. Nó bổ sung cho thread dump: dump cho snapshot tại một thời điểm, còn recording giúp xem diễn biến trong khoảng thời gian.

Nên dùng profile phù hợp môi trường và chi phí ghi nhận. Không bật cấu hình ghi nhận nặng tùy tiện trên production; chọn event và ngưỡng dựa trên mục tiêu chẩn đoán.

## 21. Quy trình điều tra BLOCKED, WAITING và TIMED_WAITING

Khi phát hiện một nhóm thread chậm:

1. Lấy thread dump và ghi thời điểm lấy.
2. Phân nhóm thread theo BLOCKED, WAITING, TIMED_WAITING và RUNNABLE.
3. Với BLOCKED, tìm monitor owner và stack trace của owner.
4. Với WAITING, xác định API chờ và thread/hành động có thể đánh thức waiter.
5. Với TIMED_WAITING, xác định timeout/deadline, retry/backoff và liệu thread có đang giữ monitor không.
6. Lấy thêm dump sau một khoảng thời gian để xem state có thay đổi.
7. Nếu cần, bật JFR để đo thời gian monitor enter, monitor wait và thread park.
8. Kiểm tra deadlock bằng ThreadMXBean hoặc phân tích lock graph trong dump.
9. Sửa nguyên nhân: rút ngắn critical section, bổ sung signal/countDown, sửa lifecycle hoặc giới hạn contention.
10. Xác minh lại latency, CPU và số thread chờ sau khi thay đổi.

Không giải quyết mọi WAITING bằng cách tăng thread pool. Nếu waiter đang chờ một latch không bao giờ được mở, tăng số worker chỉ tạo thêm thread chờ.

## 22. Các lỗi thường gặp khi đọc thread state

| Nhầm lẫn | Thực tế | Cách diễn giải đúng |
|---|---|---|
| BLOCKED nghĩa là deadlock | Có thể chỉ chờ monitor bình thường | Kiểm tra owner và vòng chờ |
| Mọi lock contention đều là BLOCKED | ReentrantLock/AQS thường park thread | Xem stack và synchronizer |
| WAITING nghĩa là thread bị treo | Có thể đang đợi tín hiệu hợp lệ | Xác định điều kiện đánh thức |
| TIMED_WAITING nghĩa là sắp hoàn tất | Timeout chỉ kết thúc thao tác chờ | Theo dõi bước tiếp theo và deadline |
| sleep nhả monitor | sleep không nhả monitor | Tránh sleep trong synchronized |
| wait giữ monitor | wait nhả monitor rồi reacquire trước khi trở về | Kiểm tra predicate dưới monitor |
| notify làm waiter chạy ngay | Signaler vẫn có thể giữ monitor | Waiter phải reacquire monitor |
| getState là phép đồng bộ | Chỉ là snapshot quan sát | Dùng latch/lock/future cho coordination |
| RUNNABLE nghĩa là đang dùng CPU | Có thể chỉ sẵn sàng được cấp CPU | Đối chiếu CPU usage và profiling |
| Một thread dump đủ kết luận | Dump chỉ là một ảnh chụp | So sánh nhiều dump hoặc JFR |

## 23. Bài thực hành

**Bối cảnh:** Một service có thread xử lý request, một nhóm worker chờ tín hiệu cấu hình và một số thread dùng lock để cập nhật cache. Cần đọc thread dump để tìm nguyên nhân request bị chậm.

### Bài A — Tạo BLOCKED

1. Tạo hai thread dùng chung một monitor.
2. Thread A giữ monitor trong một khoảng thời gian.
3. Thread B cố vào synchronized block.
4. Quan sát `Thread.getState()` và thread dump.
5. Xác định monitor owner và thời gian thread B phải chờ.

### Bài B — Tạo WAITING

1. Tạo CountDownLatch có count bằng 1.
2. Cho worker gọi `await()`.
3. Quan sát WAITING.
4. Gọi `countDown()` và theo dõi worker tiếp tục.
5. Thử interrupt worker trước khi latch mở.

### Bài C — Tạo TIMED_WAITING

1. Tạo thread gọi `Thread.sleep(3000)`.
2. Quan sát TIMED_WAITING.
3. Tạo thêm thread gọi `Object.wait(3000)` khi đang giữ monitor.
4. So sánh cách monitor được nhả.
5. Dùng timeout của join để quan sát thread điều phối chờ có giới hạn.

### Bài D — So sánh synchronized và ReentrantLock

1. Tạo một monitor contention và một ReentrantLock contention.
2. Lấy thread dump trong lúc thread thứ hai chờ.
3. So sánh BLOCKED với WAITING/park trong implementation phổ biến.
4. Xem lock owner và stack trace.
5. Giải thích vì sao state enum không mô tả mọi loại lock theo cùng một trạng thái.

### Bài E — Dùng ThreadMXBean

1. Tạo hai thread có lock order ngược nhau trong môi trường thử nghiệm có timeout bảo vệ.
2. Gọi `findDeadlockedThreads()`.
3. Lấy `ThreadInfo` và in lock owner/stack trace.
4. Sửa thứ tự lấy lock hoặc dùng một giao thức nhất quán.
5. Xác minh deadlock không còn xuất hiện.

**Tiêu chí hoàn thành:** phân biệt đúng ba trạng thái, giải thích được wait/sleep và monitor reacquisition, đọc được lock owner/stack trace, không coi state snapshot là cơ chế đồng bộ, và biết dùng ThreadMXBean/JFR để điều tra.

## 24. Ghi nhớ trọng tâm

- BLOCKED là chờ lấy intrinsic monitor để vào synchronized; không phải tên chung cho mọi loại lock contention.
- WAITING là chờ vô thời hạn một hành động, thường do wait, join, park, Condition hoặc synchronizer.
- TIMED_WAITING là chờ có timeout/deadline, thường do sleep, timed wait/join/park/Condition.
- RUNNABLE bao gồm thread đang chạy hoặc sẵn sàng chạy; Java không có enum state RUNNING riêng.
- Object.wait nhả monitor trong lúc chờ và phải reacquire trước khi trở về; Thread.sleep không nhả monitor.
- Sau notify, waiter có thể chuyển sang BLOCKED khi chờ lấy lại monitor.
- ReentrantLock/AQS contention thường dùng park và có thể hiện WAITING/TIMED_WAITING thay vì BLOCKED.
- Thread.getState chỉ cung cấp snapshot để monitoring/debugging; không dùng để phối hợp thread.
- Thread dump giúp tìm stack trace, monitor và lock owner; nhiều dump theo thời gian giúp thấy tiến triển.
- ThreadMXBean có thể tìm deadlock liên quan monitor và ownable synchronizer; JFR giúp đo monitor enter/wait và thread park.
- Một trạng thái chờ không tự chứng minh lỗi; phải tìm predicate, owner, signal path, timeout và điều kiện tiến triển.
- Không tăng thread pool một cách máy móc khi nguyên nhân là lock contention hoặc tín hiệu không bao giờ được phát.

### Tài liệu tham khảo chuẩn

- [Java SE API — Thread.State](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.State.html)
- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java SE API — Object.wait/notify](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
- [Java SE API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html)
- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [Java Flight Recorder — JDK Mission Control](https://docs.oracle.com/en/java/java-components/jdk-mission-control/)
