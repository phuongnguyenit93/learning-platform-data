# Thread.State và các trạng thái vòng đời luồng

## 1. Thread.State mô tả trạng thái quan sát được của một thread

Khi chẩn đoán ứng dụng đồng thời, câu hỏi đầu tiên thường là thread đang chạy, đang chờ khóa, đang đợi tín hiệu hay đã kết thúc. Java cung cấp enum `Thread.State` và phương thức `Thread.getState()` để quan sát trạng thái của một thread tại một thời điểm.

`Thread.State` có sáu trạng thái:

- `NEW`: thread đã được tạo nhưng chưa gọi `start()`.
- `RUNNABLE`: thread đang thực thi trong JVM hoặc sẵn sàng được CPU lập lịch.
- `BLOCKED`: thread đang chờ lấy monitor lock để vào hoặc vào lại khối/method `synchronized`.
- `WAITING`: thread đang chờ vô thời hạn một thread khác thực hiện một hành động cụ thể.
- `TIMED_WAITING`: thread đang chờ một hành động trong một khoảng thời gian giới hạn.
- `TERMINATED`: phương thức `run()` đã kết thúc.

Enum này được bổ sung trong Java 5 và vẫn là API chuẩn trong Java hiện đại. Các trạng thái là mô hình quan sát của JVM; chúng không phải bản sao một-một của trạng thái thread ở hệ điều hành. Đặc biệt, `RUNNABLE` không có nghĩa thread chắc chắn đang chiếm CPU tại đúng thời điểm quan sát.

Bài học tập trung vào cách đọc đúng sáu trạng thái, phân biệt BLOCKED với WAITING, hiểu các chuyển tiếp thường gặp và dùng trạng thái như dữ liệu chẩn đoán. Không dùng trạng thái tức thời để điều khiển tính đúng đắn của chương trình.

Sau bài học, bạn có thể:

- Giải thích sáu giá trị của `Thread.State`.
- Mô tả các thao tác thường làm thread chuyển sang từng trạng thái.
- Phân biệt chờ intrinsic monitor với chờ ReentrantLock/Condition.
- Hiểu vai trò của `start()`, `run()`, `sleep()`, `wait()` và `join()`.
- Đọc kết quả `getState()` mà không suy diễn quá mức.
- Phân biệt trạng thái thread với interrupt status và daemon status.
- Dùng thread dump và ThreadMXBean để tìm thread bị kẹt.
- Nhận diện deadlock, starvation và các mẫu chờ kéo dài.

## 2. Sáu trạng thái trong Thread.State

| Trạng thái | Ý nghĩa | Tình huống thường gặp |
| --- | --- | --- |
| `NEW` | Đã tạo Thread nhưng chưa bắt đầu | Sau `new Thread(...)`, trước `start()` |
| `RUNNABLE` | Đang thực thi hoặc có thể được lập lịch thực thi | Đang chạy code Java hoặc sẵn sàng chờ CPU |
| `BLOCKED` | Chờ monitor lock | Thread khác đang giữ monitor cần cho `synchronized` |
| `WAITING` | Chờ vô thời hạn một hành động từ thread khác | `Object.wait()` không timeout, `Thread.join()` không timeout, `LockSupport.park()` |
| `TIMED_WAITING` | Chờ có thời hạn | `Thread.sleep()`, `Object.wait(timeout)`, `Thread.join(timeout)`, `LockSupport.parkNanos()` |
| `TERMINATED` | Thread đã kết thúc | `run()` trả về hoặc thoát do exception không được xử lý |

Các trạng thái BLOCKED, WAITING và TIMED_WAITING đều không thực hiện công việc Java thông thường trong lúc chờ, nhưng nguyên nhân và cách thoát chờ khác nhau. Khi đọc thread dump, phải xem stack trace, lock owner, object monitor và trạng thái interrupt cùng nhau để hiểu nguyên nhân.

Không có trạng thái riêng tên RUNNING trong `Thread.State`. JVM gom trạng thái đang chạy và sẵn sàng chạy vào `RUNNABLE`. Vì vậy, nhìn thấy RUNNABLE không đủ để kết luận thread đang tiêu thụ CPU; cần kết hợp CPU usage, stack trace và dữ liệu hệ điều hành.

## 3. Vòng đời cơ bản: NEW đến RUNNABLE rồi TERMINATED

Một đối tượng Thread bắt đầu ở NEW. Gọi `start()` yêu cầu JVM tạo luồng thực thi độc lập và cuối cùng gọi `run()` trên thread mới. Khi `run()` kết thúc, trạng thái chuyển sang TERMINATED.

~~~java
public final class BasicThreadLifecycle {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(new Runnable() {
            public void run() {
                System.out.println("worker is running");
            }
        }, "worker");

        System.out.println(worker.getState()); // NEW

        worker.start();

        // Tại đây worker có thể RUNNABLE hoặc đã TERMINATED.
        System.out.println(worker.getState());

        worker.join();

        System.out.println(worker.getState()); // TERMINATED
    }
}
~~~

Dòng trạng thái ngay sau `start()` không cố định. Worker có thể chưa được scheduler chạy, đang chạy, hoặc đã hoàn tất trước khi main đọc trạng thái. Đây là ví dụ về snapshot phụ thuộc timing.

Một Thread chỉ được start một lần. Gọi `start()` lần thứ hai ném `IllegalThreadStateException`. Khi đã TERMINATED, thread không thể được khởi động lại; muốn chạy công việc mới phải tạo Thread mới hoặc submit task khác vào executor.

## 4. Gọi run() trực tiếp không tạo thread mới

`run()` là method chứa công việc của thread. Gọi trực tiếp `worker.run()` chỉ là một lời gọi method thông thường trên thread hiện tại. Nó không chuyển đối tượng Thread sang RUNNABLE theo cơ chế start và không tạo luồng thực thi mới.

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        System.out.println(Thread.currentThread().getName());
    }
}, "worker");

worker.run();   // Chạy trên thread đang gọi, thường là main.
worker.start(); // Mới yêu cầu JVM chạy trên thread worker.
~~~

Đây là lỗi dễ gặp khi kiểm thử code đa luồng: gọi run() trực tiếp khiến chương trình có vẻ chạy đúng theo thứ tự tuần tự, nhưng không kiểm tra được race condition hoặc phối hợp thread.

Khi cần chạy đồng thời, gọi start() trên Thread hoặc dùng ExecutorService để quản lý task.

## 5. RUNNABLE không đồng nghĩa đang dùng CPU

Theo mô hình Java, RUNNABLE bao gồm thread đang thực thi trong JVM và thread sẵn sàng chạy nhưng chưa được cấp CPU. Một thread RUNNABLE có thể chưa chạy vì:

- CPU đang bận với thread khác.
- Scheduler chưa chọn thread đó.
- JVM đang thực hiện một số hoạt động native.
- Thread đang ở một đoạn code tính toán dài hoặc vòng lặp.

Không nên kết luận thread bị treo chỉ vì nó ở RUNNABLE lâu. Hãy xem stack trace:

- Stack lặp ở cùng một vòng tính toán có thể là workload CPU-bound hoặc vòng lặp không thoát.
- Stack thay đổi theo thời gian có thể cho thấy thread vẫn tiến triển.
- CPU usage cao cùng stack lặp có thể chỉ ra busy loop.
- CPU usage thấp không tự chứng minh thread đang WAITING; cần quan sát trạng thái và stack.

Thread dump chỉ là ảnh chụp. Chụp nhiều lần cách nhau một khoảng hợp lý sẽ giúp xác định stack có tiến triển hay đứng yên.

## 6. BLOCKED: chờ intrinsic monitor của synchronized

BLOCKED có nghĩa thread đang chờ lấy monitor lock để vào hoặc vào lại một khối/method `synchronized`. Monitor hiện đang được một thread khác sở hữu.

~~~java
private final Object monitor = new Object();

public void update() {
    synchronized (monitor) {
        changeState();
    }
}
~~~

Nếu Thread A đang giữ monitor trong synchronized, Thread B khi cố vào synchronized trên cùng object có thể ở BLOCKED cho đến khi A thoát khỏi critical section.

Sơ đồ khái niệm:

~~~text
Thread A                         Thread B
--------                         --------
enter synchronized(monitor)
holds monitor
                                 tries synchronized(monitor)
                                 BLOCKED
leave synchronized(monitor)
                                 acquires monitor
                                 RUNNABLE
~~~

BLOCKED không cho biết thread đã chờ bao lâu hoặc thread giữ monitor có đang tiến triển không. Cần đọc stack trace và thông tin lock owner trong thread dump.

Một thread BLOCKED trên monitor không thể tự lấy monitor bằng cách gọi interrupt. Interrupt status có thể được đặt, nhưng thao tác vào monitor intrinsic không phải thao tác chờ interruptible; thread vẫn phải đợi monitor được nhả.

## 7. WAITING: chờ một hành động không có timeout

WAITING có nghĩa thread đang chờ một thread khác thực hiện một hành động cụ thể và không có timeout ở thao tác chờ.

Các tình huống thường gặp:

- Gọi `Object.wait()` không truyền timeout.
- Gọi `Thread.join()` không truyền timeout để chờ thread khác kết thúc.
- Gọi `LockSupport.park()`.

Ví dụ chờ một thread kết thúc:

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        performWork();
    }
});

worker.start();
worker.join(); // Thread gọi join chờ worker kết thúc.
~~~

Thread gọi join có thể ở WAITING trong lúc worker chưa kết thúc. Khi worker kết thúc, join trả về và thread gọi có thể tiếp tục.

Ví dụ chờ trên monitor:

~~~java
synchronized (monitor) {
    while (!ready) {
        monitor.wait();
    }

    consumeResult();
}
~~~

`wait()` chỉ được gọi khi thread đang sở hữu monitor của object tương ứng. Nếu không, JVM ném `IllegalMonitorStateException`. Khi wait bắt đầu chờ, thread nhả monitor đó; trước khi wait trả về hoặc ném InterruptedException, thread phải lấy lại monitor.

`LockSupport.park()` có thể trả về do `unpark()`, interrupt hoặc một lần return không báo trước (spurious return). Code dùng park phải kiểm tra lại predicate trong vòng lặp; bản thân việc park trả về không chứng minh điều kiện nghiệp vụ đã đúng.

## 8. TIMED_WAITING: chờ có thời hạn

TIMED_WAITING có nghĩa thread đang chờ một hành động trong khoảng thời gian giới hạn. Những API phổ biến:

| API | Hành vi |
| --- | --- |
| `Thread.sleep(time)` | Tạm dừng thread hiện tại trong thời gian chỉ định |
| `Object.wait(timeout)` | Chờ notification, interruption hoặc timeout |
| `Thread.join(timeout)` | Chờ thread khác kết thúc tối đa thời gian chỉ định |
| `LockSupport.parkNanos(timeout)` | Park tối đa số nanosecond chỉ định |
| `LockSupport.parkUntil(deadline)` | Park đến deadline hoặc khi có tín hiệu đánh thức |

Ví dụ:

~~~java
Thread.sleep(500);
~~~

Trong lúc sleep, thread thường ở TIMED_WAITING. Khi thời gian hết, thread trở lại trạng thái có thể chạy; điều đó không bảo đảm nó được CPU chạy ngay lập tức.

Timeout là giới hạn cho thao tác chờ, không phải deadline cho toàn bộ công việc. Ví dụ `join(500)` có thể trả về vì worker kết thúc sớm hoặc vì hết 500 ms. Caller phải kiểm tra `worker.isAlive()` hoặc trạng thái phù hợp để biết worker đã kết thúc chưa.

## 9. Phân biệt BLOCKED, WAITING và TIMED_WAITING

Ba trạng thái này thường bị nhầm lẫn:

| Trạng thái | Thread đang chờ điều gì? | Cách tiếp tục thường gặp |
| --- | --- | --- |
| BLOCKED | Lấy monitor lock để vào synchronized | Thread đang giữ monitor nhả lock |
| WAITING | Một thread khác thực hiện hành động cần thiết | notify/notifyAll, thread được join kết thúc, unpark hoặc interrupt |
| TIMED_WAITING | Hành động tương tự WAITING nhưng có thời hạn | Notification, unpark, interrupt hoặc timeout |

Điểm phân biệt quan trọng:

- BLOCKED là chờ quyền sở hữu intrinsic monitor.
- WAITING/TIMED_WAITING là chờ một sự kiện hoặc permit theo API được gọi.
- Một thread chờ ReentrantLock có thể xuất hiện WAITING/TIMED_WAITING vì cơ chế đồng bộ dựa trên park, không phải BLOCKED trên intrinsic monitor.
- Thread gọi Condition.await() thường ở WAITING; overload có timeout thường ở TIMED_WAITING.
- Không suy ra nguyên nhân chỉ từ tên trạng thái; xem stack trace để biết API nào đưa thread vào trạng thái đó.

## 10. synchronized wait và Thread.sleep khác nhau

Hai API này đều có thể làm thread không chạy trong một khoảng thời gian, nhưng hành vi với monitor khác nhau:

| Thuộc tính | `Object.wait()` | `Thread.sleep()` |
| --- | --- | --- |
| Yêu cầu giữ monitor | Có, phải sở hữu monitor của object | Không |
| Nhả monitor đang giữ | Có, nhả monitor của object được gọi wait trên đó | Không nhả monitor nào |
| Trạng thái thường thấy | WAITING hoặc TIMED_WAITING | TIMED_WAITING |
| Cách kết thúc chờ | notify/notifyAll, interrupt hoặc timeout | Hết thời gian hoặc interrupt |
| Dùng để | Chờ predicate/state transition | Tạm dừng thực thi theo thời gian |

Ví dụ nguy hiểm:

~~~java
synchronized (monitor) {
    Thread.sleep(1000);
    updateSharedState();
}
~~~

Thread giữ monitor trong suốt thời gian sleep. Các thread khác muốn vào synchronized trên cùng monitor vẫn có thể bị BLOCKED.

Nếu cần chờ một điều kiện trạng thái, dùng wait trong vòng while hoặc dùng Condition.await. Không dùng sleep để “đợi thread kia cập nhật xong” vì thời gian chờ không bảo đảm điều kiện đã đúng.

## 11. join và trạng thái của thread gọi join

`join()` được gọi trên đối tượng Thread cần chờ kết thúc. Trạng thái WAITING/TIMED_WAITING thuộc về thread đang gọi join, không phải thread đích.

Ví dụ:

~~~java
worker.start();
worker.join();
~~~

Trong lúc main đang chờ worker, main có thể ở WAITING; worker có thể RUNNABLE, BLOCKED hoặc ở trạng thái khác tùy công việc.

Với `join(timeout)`, main có thể ở TIMED_WAITING. Khi hết timeout, join trả về dù worker vẫn có thể còn chạy. Vì vậy, sau join có timeout, kiểm tra worker còn sống hay không:

~~~java
worker.join(1000);

if (worker.isAlive()) {
    System.out.println("worker is still running");
}
~~~

`join()` không tự hủy worker. Nếu cần dừng, dùng interrupt và giao thức cancellation hợp tác.

## 12. ReentrantLock và Condition có thể tạo WAITING

Không phải mọi tranh chấp khóa đều hiển thị BLOCKED. BLOCKED trong Thread.State dành cho việc chờ intrinsic monitor. Các lock tường minh như `ReentrantLock` thường dùng cơ chế park trong hàng đợi đồng bộ; thread chờ có thể quan sát ở WAITING hoặc TIMED_WAITING.

~~~java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }

    useReadyState();
} finally {
    lock.unlock();
}
~~~

Khi gọi Condition.await(), thread nhả lock liên kết và chờ. Khi được signal hoặc interrupt, nó phải lấy lại lock trước khi await trả về hoặc ném exception theo hợp đồng.

Khi đọc thread dump, nếu thấy WAITING tại `LockSupport.park` hoặc stack liên quan AbstractQueuedSynchronizer, hãy xem lock owner và các thread đang giữ lock. Đừng kết luận WAITING là thread vô hại; nó có thể đang chờ một lock tường minh bị giữ quá lâu.

## 13. Thread.getState là snapshot, không phải cơ chế đồng bộ

`getState()` trả trạng thái hiện tại theo quan sát của JVM. Trạng thái có thể thay đổi ngay sau khi method trả về.

~~~java
Thread.State state = worker.getState();

if (state == Thread.State.BLOCKED) {
    System.out.println("worker is waiting for a monitor");
}
~~~

Đoạn code phù hợp cho logging, metrics hoặc diagnostics. Không dùng nó để tạo giao thức như:

~~~java
while (worker.getState() != Thread.State.WAITING) {
    // Không nên busy-wait theo state.
}
~~~

Lý do:

- Trạng thái có thể đổi trước khi vòng lặp xử lý kết quả.
- getState không cung cấp happens-before hay visibility cho dữ liệu nghiệp vụ.
- Thread có thể chuyển qua trạng thái mong đợi rất nhanh và caller bỏ lỡ.
- Busy-wait gây tiêu thụ CPU và làm timing khó dự đoán.
- Một state không cho biết predicate nghiệp vụ có đúng hay không.

Để phối hợp thread, dùng CountDownLatch, Semaphore, Lock/Condition, Future, BlockingQueue hoặc một primitive phù hợp. Dùng getState để quan sát, không dùng nó thay primitive đồng bộ.

## 14. Thread.State độc lập với interrupt status và daemon status

Trạng thái thread, interrupt status và daemon flag là ba khía cạnh riêng:

| Khái niệm | API | Ý nghĩa |
| --- | --- | --- |
| State | `getState()` | Thread đang ở giai đoạn/trạng thái chờ nào |
| Interrupt status | `isInterrupted()` | Thread đã nhận yêu cầu interrupt chưa |
| Daemon status | `isDaemon()` | Thread có phải daemon thread không |
| Liveness | `isAlive()` | Thread đã start và chưa kết thúc hay không |

Một thread có thể RUNNABLE nhưng interrupt status đã được đặt. Một thread WAITING có thể được đánh thức do interrupt. Một daemon thread vẫn có thể ở bất kỳ trạng thái nào trong sáu trạng thái.

`isAlive()` trả false cả khi thread còn NEW lẫn khi đã TERMINATED. Vì vậy, chỉ dựa vào isAlive không phân biệt được thread chưa start với thread đã hoàn tất; dùng getState khi cần quan sát trạng thái.

## 15. Interrupt ảnh hưởng đến các trạng thái chờ như thế nào?

Interrupt là tín hiệu yêu cầu thread dừng hoặc thay đổi hướng xử lý theo giao thức hợp tác. Tác động phụ thuộc API mà thread đang gọi:

- `Thread.sleep()`, `Object.wait()` và `Thread.join()` ném InterruptedException khi bị interrupt trong lúc chờ; interrupt status bị xóa khi exception được ném.
- `LockSupport.park()` có thể trả về khi thread bị interrupt; nó không ném InterruptedException và không tự xóa interrupt status.
- Thread đang BLOCKED để vào synchronized không được giải phóng monitor chỉ nhờ interrupt; nó vẫn phải chờ lấy monitor.
- `ReentrantLock.lockInterruptibly()` có thể ném InterruptedException khi thread đang chờ lấy lock.
- `ReentrantLock.lock()` không có hợp đồng interruptible; interruption không làm lời gọi tự kết thúc.

Nếu bắt InterruptedException mà không truyền tiếp, thường cần khôi phục trạng thái:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Khi chẩn đoán, `isInterrupted()` không xóa interrupt status. Method static `Thread.interrupted()` đọc và xóa status của thread hiện tại; không gọi nó chỉ để quan sát vì sẽ làm thay đổi trạng thái đang được chẩn đoán.

## 16. Các chuyển tiếp trạng thái thường gặp

Sơ đồ dưới đây là những đường chuyển tiếp phổ biến, không phải một máy trạng thái mà mọi thread phải đi qua theo đúng thứ tự.

~~~text
NEW
 |
 | start()
 v
RUNNABLE
 |  \
 |   \ monitor đang bị thread khác giữ
 |    v
 |  BLOCKED -------- monitor được nhả --------+
 |                                             |
 | wait()/join()/park()                        |
 +---------------------> WAITING --------------+
 |                          |
 |                          | notify/unpark/target ends
 |                          | hoặc interrupt
 |                          v
 |                       RUNNABLE
 |
 | sleep()/wait(timeout)/join(timeout)/parkNanos()
 +---------------------> TIMED_WAITING
                            |
                            | timeout/signal/interrupt
                            v
                         RUNNABLE

RUNNABLE -- run() kết thúc hoặc uncaught exception --> TERMINATED
~~~

Các lưu ý:

- RUNNABLE có thể chuyển trực tiếp sang TERMINATED nếu công việc kết thúc rất nhanh.
- WAITING sau notify vẫn phải lấy lại monitor trước khi tiếp tục nếu nó đến từ Object.wait().
- BLOCKED có thể quay lại RUNNABLE khi lấy được monitor.
- TIMED_WAITING có thể kết thúc do timeout trước hoặc sau thời điểm scheduler cấp CPU.
- Thread không thể quay từ TERMINATED về RUNNABLE; muốn thực hiện công việc mới cần Thread hoặc task mới.

## 17. Đọc thread dump để tìm nguyên nhân chờ

Thread dump là ảnh chụp stack trace và trạng thái của nhiều thread tại một thời điểm. Nó giúp trả lời:

- Thread nào đang BLOCKED và monitor nào đang bị tranh chấp?
- Thread nào đang WAITING trên Future, Condition, queue hoặc park?
- Thread nào có stack trace lặp lại và có thể đang busy loop?
- Có chu trình deadlock giữa các monitor hay không?
- Worker nào đang giữ lock mà nhiều thread khác cần?

Khi đọc dump:

1. Tìm các thread BLOCKED và dòng stack chỉ ra synchronized/monitor contention.
2. Đọc thông tin monitor owner nếu dump cung cấp.
3. Tìm thread owner và xem nó đang làm gì; owner có thể đang I/O hoặc gọi callback trong khi giữ lock.
4. Nhóm các thread WAITING theo stack frame như LockSupport.park, Object.wait, Future.get hoặc BlockingQueue.take.
5. So sánh nhiều dump theo thời gian để xem stack có tiến triển không.
6. Kiểm tra CPU usage riêng để phân biệt CPU-bound với thread đang chờ.
7. Tìm deadlock report ở cuối dump nếu JVM phát hiện được chu trình.

Trong JDK hiện đại, có thể dùng `jcmd <pid> Thread.print` hoặc `jstack <pid>` để lấy thread dump. Dùng đúng process ID và lưu timestamp của từng dump để so sánh. Không nên kết luận deadlock chỉ vì nhiều thread đang WAITING; thread có thể đang chờ một công việc hợp lệ.

## 18. Dùng ThreadMXBean để phát hiện monitor deadlock

Java Management API cung cấp `ThreadMXBean` để lấy thông tin thread trong JVM. API `findMonitorDeadlockedThreads()` phát hiện chu trình deadlock liên quan đến intrinsic object monitors.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class DeadlockDiagnostics {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] ids = bean.findMonitorDeadlockedThreads();

        if (ids == null) {
            System.out.println("no monitor deadlock detected");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids);

        for (int i = 0; i < infos.length; i++) {
            ThreadInfo info = infos[i];
            if (info != null) {
                System.out.println(info.getThreadName());
                System.out.println(info.getThreadState());
                System.out.println(info.getLockName());
                System.out.println(info.getLockOwnerName());
            }
        }
    }
}
~~~

Method này tập trung vào deadlock monitor. Một số deadlock dùng ownable synchronizer như ReentrantLock cần API phát hiện rộng hơn được bổ sung trong các JDK sau; trên JDK hiện đại, `ThreadMXBean.findDeadlockedThreads()` có thể phát hiện cả monitor và ownable synchronizers. Khi dùng API mới hơn, kiểm tra baseline JDK của ứng dụng.

Không phải mọi WAITING hoặc BLOCKED đều là deadlock. Deadlock đòi hỏi chu trình phụ thuộc khóa mà các thread trong chu trình không thể tự tiến triển. Một thread chờ database hoặc queue có thể chỉ đang chờ công việc hợp lệ.

## 19. Phân biệt deadlock, starvation và thread bị treo

Ba hiện tượng này có thể tạo ra thread dump trông giống nhau nhưng nguyên nhân khác nhau:

| Hiện tượng | Mô tả | Dấu hiệu cần tìm |
| --- | --- | --- |
| Deadlock | Các thread giữ tài nguyên và chờ vòng tròn lẫn nhau | Chu trình lock owner/waiter; không thread nào trong chu trình có thể tiến |
| Starvation | Một thread liên tục không được cấp CPU, lock hoặc tài nguyên cần thiết | Thread chờ lâu, workload khác vẫn tiến triển; fairness và contention cần được xem xét |
| Stuck/hung task | Một thread không tiến triển do I/O, dependency hoặc vòng lặp | Stack lặp ở cùng điểm, request không có timeout, dependency không phản hồi |

Thread.State là một phần bằng chứng. Để chẩn đoán, kết hợp stack trace, CPU, lock ownership, queue depth, request latency, log và metrics hệ thống ngoài JVM.

Nếu nhiều thread BLOCKED trên cùng monitor, hãy tìm owner và critical section quá dài. Nếu nhiều thread WAITING trên Future, tìm task được chờ và executor có đủ worker hay không. Nếu thread RUNNABLE tiêu thụ CPU cao ở cùng stack, xem xét vòng lặp hoặc workload CPU-bound.

## 20. Những lỗi diễn giải thường gặp

| Nhận định sai | Thực tế | Cách kiểm tra đúng |
| --- | --- | --- |
| RUNNABLE nghĩa là đang chạy CPU | Có thể chỉ sẵn sàng được lập lịch | Kết hợp CPU usage và nhiều thread dump |
| BLOCKED là mọi loại chờ khóa | BLOCKED chỉ mô tả chờ intrinsic monitor | Xem stack của ReentrantLock/AQS và LockSupport |
| WAITING luôn là deadlock | Có thể là join, queue, condition hoặc park hợp lệ | Tìm đối tượng/API mà thread đang chờ |
| TIMED_WAITING chắc chắn sẽ tự chạy khi timeout | Scheduler vẫn cần cấp CPU; timeout chỉ kết thúc điều kiện chờ | Kiểm tra trạng thái và tiến triển sau timeout |
| interrupt giải phóng synchronized monitor | Không; thread vẫn chờ monitor | Dùng lock interruptible nếu cần hủy lúc chờ lock |
| getState có thể dùng làm synchronization | Đây chỉ là snapshot chẩn đoán | Dùng Lock, Condition, Future, latch hoặc queue |
| isAlive false nghĩa là thread đã kết thúc | Thread NEW cũng chưa alive | Kết hợp getState để phân biệt NEW và TERMINATED |
| sleep nhả monitor | sleep không nhả monitor | Dùng wait/Condition nếu cần chờ predicate |
| wait không cần giữ monitor | wait yêu cầu sở hữu monitor và nhả monitor đó khi chờ | Gọi trong synchronized và dùng while |
| Thread.State phản ánh chính xác OS thread state | Đây là trạng thái theo mô hình JVM | Dùng thêm công cụ hệ điều hành khi cần |

## 21. Bài tập thực hành

Một ứng dụng có ba thread:

- `worker-A` vào một method synchronized và giữ monitor trong lúc xử lý.
- `worker-B` gọi cùng method synchronized trên cùng object.
- `coordinator` gọi `worker-A.join()` để chờ A kết thúc.

**Câu hỏi:**

1. worker-B có thể ở trạng thái nào khi đang chờ monitor?
2. coordinator có thể ở trạng thái nào khi A chưa kết thúc?
3. worker-A đang xử lý code Java thông thường thường có trạng thái nào?
4. Nếu A gọi Thread.sleep trong synchronized, B có lấy được monitor không?
5. Nếu A gọi monitor.wait trong synchronized, monitor có được nhả không?
6. Nếu coordinator gọi join(500), điều gì xảy ra khi hết 500 ms mà A vẫn chạy?
7. Nếu interrupt worker-B trong lúc nó BLOCKED chờ monitor, nó có lập tức thoát chờ không?
8. Nếu worker-A kết thúc, coordinator đang join sẽ được xử lý thế nào?
9. getState có thể dùng để bảo đảm B chỉ vào method sau khi A hoàn tất không?
10. Cần lấy thêm thông tin gì ngoài Thread.State khi chẩn đoán thread bị kẹt?

### Đáp án định hướng

1. BLOCKED vì B đang chờ intrinsic monitor do A giữ.
2. WAITING nếu dùng join không timeout.
3. RUNNABLE, dù có thể chưa thực sự chiếm CPU tại thời điểm quan sát.
4. Không. sleep không nhả monitor; B tiếp tục BLOCKED.
5. Có. wait nhả monitor được gọi và reacquire trước khi trả về.
6. join trả về do timeout; A vẫn có thể chạy. Coordinator nên kiểm tra A.isAlive().
7. Không. Interrupt không làm synchronized monitor được nhả; B vẫn phải đợi.
8. join trả về; coordinator có thể tiếp tục.
9. Không. getState là snapshot, không tạo quan hệ đồng bộ.
10. Stack trace, monitor owner, CPU usage, nhiều thread dump theo thời gian, lock/queue metrics và trạng thái interrupt.

## 22. Checklist chẩn đoán thread

Khi một thread có hành vi bất thường, kiểm tra theo thứ tự:

1. **Identity:** tên thread, ID và executor/task sở hữu.
2. **State:** NEW, RUNNABLE, BLOCKED, WAITING, TIMED_WAITING hay TERMINATED?
3. **Stack:** thread đang ở method/API nào?
4. **Lock owner:** nếu BLOCKED hoặc park trên lock, thread nào đang giữ tài nguyên?
5. **Wait condition:** thread đang chờ monitor, Condition, Future, queue hay permit?
6. **Interrupt:** interrupt status có được đặt không; task có phản hồi không?
7. **Liveness:** thread đã start chưa, còn sống không, có thể kết thúc không?
8. **CPU:** RUNNABLE có tiêu thụ CPU cao hay chỉ chờ scheduler?
9. **Progress:** lấy nhiều dump có cho thấy stack thay đổi không?
10. **Deadlock:** có chu trình monitor/ownable synchronizer không?
11. **Timeout:** I/O, Future, lock acquisition và shutdown có deadline không?
12. **Executor:** pool có đủ worker; task có chờ child task trong cùng pool không?
13. **Metrics:** queue depth, active worker, task duration, rejection và latency.
14. **Remediation:** giảm critical section, thêm timeout, sửa lock ordering hoặc cải thiện cancellation protocol.

`Thread.State` là ngôn ngữ quan sát vòng đời thread: NEW trước start, RUNNABLE khi có thể thực thi, BLOCKED khi chờ intrinsic monitor, WAITING/TIMED_WAITING khi chờ sự kiện, và TERMINATED khi run kết thúc. Hãy đọc trạng thái cùng stack trace, lock owner và interrupt status; một snapshot riêng lẻ không chứng minh thread đang tiến triển hay bị deadlock. Dùng getState cho diagnostics, còn phối hợp và điều khiển vòng đời phải dựa trên các primitive đồng bộ và cancellation có hợp đồng rõ ràng. Những API này vẫn là nền tảng chẩn đoán thread trong Java hiện đại.
