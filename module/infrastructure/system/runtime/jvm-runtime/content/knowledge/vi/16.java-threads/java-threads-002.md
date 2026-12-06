# Trạng thái NEW, RUNNABLE, BLOCKED, WAITING, TIMED_WAITING, TERMINATED

Java cung cấp sáu trạng thái chuẩn trong enum Thread.State để mô tả vòng đời quan sát được của một thread: NEW, RUNNABLE, BLOCKED, WAITING, TIMED_WAITING và TERMINATED. Các trạng thái này giúp đọc thread dump, hiểu vì sao một luồng chưa tiến triển và phân biệt việc chờ CPU, chờ monitor, chờ tín hiệu hay đã kết thúc.

Điểm quan trọng là Thread.State là mô hình trạng thái của Java, không phải bản sao trực tiếp của mọi trạng thái thread ở hệ điều hành. Chẳng hạn, RUNNABLE có thể bao gồm thread đang thực thi hoặc đang chờ được hệ điều hành cấp CPU; BLOCKED chỉ mô tả việc chờ lấy intrinsic monitor của synchronized. Một thread chờ ReentrantLock thường được park và có thể xuất hiện ở WAITING hoặc TIMED_WAITING, chứ không nhất thiết là BLOCKED.

Bài học thuộc phần Luồng Java của module RUNTIME_JVM_RUNTIME. Khi phân tích trạng thái thread, hãy kết hợp Thread.State với stack trace, monitor đang chờ, quan hệ lock, thời gian chờ và hoạt động CPU; một trạng thái đơn lẻ không đủ để kết luận ứng dụng bị treo hay deadlock.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của cả sáu giá trị Thread.State.
- Mô tả các sự kiện thường làm thread chuyển từ trạng thái này sang trạng thái khác.
- Phân biệt BLOCKED với WAITING và TIMED_WAITING.
- Giải thích tác động của synchronized, Object.wait, Thread.sleep, join, park và interrupt.
- Đọc trạng thái thread trong thread dump và kết hợp với stack trace để tìm nguyên nhân chờ.
- Dùng ThreadMXBean, jcmd, jstack và JFR để hỗ trợ chẩn đoán.
- Tránh suy luận sai từ một lần gọi getState() hoặc từ tên trạng thái trong thread dump.

## 1. Sáu trạng thái trong Thread.State

Enum java.lang.Thread.State định nghĩa đúng sáu trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| NEW | Thread đã được tạo nhưng chưa gọi start() |
| RUNNABLE | Thread đang thực thi trong JVM hoặc sẵn sàng/chờ tài nguyên hệ điều hành như CPU |
| BLOCKED | Thread đang chờ lấy intrinsic monitor để vào synchronized block hoặc method |
| WAITING | Thread đang chờ vô thời hạn một thread khác thực hiện một hành động cụ thể |
| TIMED_WAITING | Thread đang chờ một hành động trong một khoảng thời gian giới hạn |
| TERMINATED | Phương thức run() đã kết thúc, bình thường hoặc do exception không được xử lý |

Các trạng thái này là những giá trị mà Thread.getState() trả về. Java không định nghĩa riêng trạng thái RUNNING và READY trong enum; cả hai tình huống thường được biểu diễn bằng RUNNABLE.

### 1.1. Sơ đồ vòng đời khái quát

~~~text
             new Thread(...)
                    |
                    v
                  NEW
                    |
                  start()
                    |
                    v
                RUNNABLE
             /      |       \
            /       |        \
     monitor       wait/      sleep, wait(timeout),
     contention    join/park  join(timeout), parkNanos
          |          |             |
          v          v             v
       BLOCKED    WAITING     TIMED_WAITING
          |          |             |
    monitor free  signal/       timeout, signal,
          |       interrupt/    interrupt/unpark
          |       termination       |
          +----------+--------------+
                     |
                     v
                 RUNNABLE
                     |
              run() kết thúc
                     |
                     v
                TERMINATED
~~~

Đây là sơ đồ các chuyển đổi thường gặp, không phải một máy trạng thái đầy đủ cho mọi API. Thread có thể lặp qua nhiều lần RUNNABLE, BLOCKED, WAITING hoặc TIMED_WAITING trước khi kết thúc. Các trạng thái cũng có thể thay đổi rất nhanh giữa hai lần quan sát.

## 2. NEW — đã tạo nhưng chưa bắt đầu

Một thread ở trạng thái NEW sau khi đối tượng Thread được tạo và trước khi phương thức start() được gọi.

~~~java
Thread worker = new Thread(() -> {
    System.out.println("working");
});

System.out.println(worker.getState()); // NEW
System.out.println(worker.isAlive());  // false
~~~

Ở thời điểm này:

- Đối tượng Thread đã tồn tại trong heap.
- Thread chưa bắt đầu thực thi task trên một luồng thực thi riêng.
- getState() trả về NEW.
- isAlive() trả về false.

### 2.1. start() khác run()

Gọi start() yêu cầu JVM khởi chạy thread mới. Khi thread mới được lập lịch, JVM gọi run() của nó.

~~~java
Thread worker = new Thread(() ->
        System.out.println(Thread.currentThread().getName()));

worker.start();
~~~

Gọi trực tiếp run() chỉ là một lời gọi phương thức bình thường trên thread hiện tại:

~~~java
worker.run(); // Không tạo thread mới
~~~

Nếu gọi run() trực tiếp, mã bên trong chạy trên thread gọi run(). Trạng thái của đối tượng worker vẫn có thể là NEW vì start() chưa được gọi.

Một đối tượng Thread chỉ có thể được start() một lần. Gọi start() lần thứ hai sẽ ném IllegalThreadStateException, kể cả thread đã TERMINATED.

## 3. RUNNABLE — đang thực thi hoặc sẵn sàng thực thi

Sau khi start(), thread chuyển khỏi NEW và có thể ở RUNNABLE. Trạng thái này bao gồm:

- Thread đang thực thi bytecode hoặc mã native trong JVM.
- Thread đã sẵn sàng nhưng đang chờ hệ điều hành cấp CPU.
- Một số tình huống đang chờ tài nguyên hệ điều hành vẫn có thể được JVM biểu diễn là RUNNABLE.

Ví dụ:

~~~java
Thread worker = new Thread(() -> {
    long total = 0;
    for (long i = 0; i < 1_000_000_000L; i++) {
        total += i;
    }
    System.out.println(total);
});

worker.start();
System.out.println(worker.getState());
~~~

Nếu worker chưa kết thúc, lần đọc trạng thái có thể trả về RUNNABLE. Nhưng thời điểm đọc có thể rơi vào lúc thread đang chạy hoặc chỉ đang chờ được CPU cấp thời gian.

### 3.1. RUNNABLE không đồng nghĩa CPU luôn đang chạy

Thread.State không phân biệt thread đang chiếm CPU với thread đang nằm trong hàng đợi runnable của hệ điều hành. Vì thế:

- Một thread RUNNABLE có thể tiêu thụ CPU cao.
- Một thread RUNNABLE cũng có thể không tiêu thụ CPU đáng kể tại thời điểm quan sát.
- Một lời gọi native hoặc I/O có thể có cách biểu diễn trạng thái khác nhau tùy JVM và nền tảng.

Muốn xác định thread có đang tiêu thụ CPU hay không, hãy kết hợp thread dump với CPU usage theo thread, JFR hoặc công cụ hệ điều hành. Không thể kết luận CPU usage chỉ từ chữ RUNNABLE.

### 3.2. Thread có thể rời RUNNABLE vì nhiều lý do

Một thread RUNNABLE có thể:

- Chuyển sang BLOCKED khi cần vào synchronized nhưng monitor đang do thread khác giữ.
- Chuyển sang WAITING khi gọi wait(), join() không timeout hoặc park().
- Chuyển sang TIMED_WAITING khi sleep(), wait(timeout), join(timeout) hoặc park có thời hạn.
- Chuyển sang TERMINATED khi run() kết thúc hoặc thoát do exception không được xử lý.

## 4. BLOCKED — chờ intrinsic monitor

BLOCKED có nghĩa thread đang chờ lấy một intrinsic monitor để vào synchronized block hoặc synchronized method. Một thread khác đang giữ monitor đó.

Ví dụ:

~~~java
public class MonitorContention {
    private static final Object LOCK = new Object();

    public static void update() {
        synchronized (LOCK) {
            // Chỉ một thread tại một thời điểm giữ monitor LOCK
            doWork();
        }
    }

    private static void doWork() {
        // Công việc minh họa
    }
}
~~~

Nếu Thread-A đang ở trong synchronized(LOCK), Thread-B gọi update() và cần cùng monitor, Thread-B phải chờ. Trong thời gian chờ lấy monitor, Thread-B có trạng thái BLOCKED.

### 4.1. Khi nào BLOCKED trở lại RUNNABLE?

Khi thread đang giữ monitor thoát khỏi vùng synchronized và nhả monitor, một trong các thread đang chờ có thể giành được monitor. Thread giành được monitor tiếp tục thực thi và trạng thái thường trở thành RUNNABLE.

Không có bảo đảm FIFO chung rằng thread chờ lâu nhất luôn được cấp monitor trước. Không nên dựa vào thứ tự thread vào synchronized để thiết kế tính công bằng.

### 4.2. BLOCKED chỉ dành cho intrinsic monitor

Điểm này rất quan trọng khi đọc thread dump:

- Chờ vào synchronized block/method: BLOCKED.
- Chờ ReentrantLock.lock(): thường WAITING vì AQS/LockSupport có thể park thread.
- Chờ Semaphore.acquire(): thường WAITING.
- Chờ BlockingQueue.take(): thường WAITING.
- Chờ Future.get(): thường WAITING hoặc TIMED_WAITING tùy overload và cách triển khai.

Những API này có thể dùng cơ chế park hoặc condition bên trong, không phải intrinsic monitor của từ khóa synchronized. Vì vậy, không phải mọi tranh chấp khóa đều hiện thành BLOCKED.

## 5. WAITING — chờ vô thời hạn một hành động khác

WAITING là trạng thái thread chờ một thread khác thực hiện một hành động cụ thể và không đặt thời hạn tự hết chờ.

Các thao tác thường dẫn đến WAITING:

| Thao tác | Thread chờ điều gì? |
|---|---|
| Object.wait() | Thread khác gọi notify()/notifyAll() trên cùng monitor, hoặc thread bị interrupt |
| Thread.join() | Thread được join kết thúc |
| LockSupport.park() | Có unpark, interrupt hoặc điều kiện đánh thức khác theo cơ chế park |

Ví dụ:

~~~java
Object lock = new Object();

Thread waiter = new Thread(() -> {
    synchronized (lock) {
        try {
            lock.wait();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
});

waiter.start();
~~~

Sau khi waiter vào wait(), nó ở WAITING cho đến khi được đánh thức. Thread gọi wait() phải sở hữu monitor của đối tượng lock; nếu không, JVM ném IllegalMonitorStateException.

### 5.1. Object.wait() nhả monitor rồi lấy lại monitor

Khi gọi lock.wait():

1. Thread phải đang sở hữu monitor của lock.
2. JVM đưa thread vào tập wait set của đối tượng và nhả monitor đó.
3. Thread chờ notify, notifyAll, interrupt hoặc một lần đánh thức giả (spurious wakeup).
4. Khi được đánh thức, thread phải cạnh tranh lấy lại chính monitor đó.
5. Chỉ sau khi lấy lại monitor, lời gọi wait() mới tiếp tục hoặc ném InterruptedException.

Do bước 4, một thread đã được notify chưa chắc lập tức chuyển thẳng sang chạy tiếp. Nếu monitor vẫn do notifier hoặc thread khác giữ, waiter có thể phải chờ lấy monitor và xuất hiện ở BLOCKED trước khi tiếp tục.

wait() chỉ nhả monitor của đối tượng mà nó được gọi trên đó. Nó không tự nhả các monitor khác mà thread đang giữ.

### 5.2. notify() không nhả monitor ngay lập tức

notify() đánh thức một thread đang chờ trên wait set của cùng đối tượng; notifyAll() đánh thức tất cả thread trong wait set để chúng cạnh tranh lại monitor.

Lời gọi notify() không nhả monitor. Thread gọi notify vẫn giữ monitor cho đến khi rời synchronized block/method. Thread được đánh thức chỉ có thể tiếp tục sau khi giành lại monitor.

Ví dụ:

~~~java
class Signal {
    private boolean ready;

    public synchronized void awaitReady() throws InterruptedException {
        while (!ready) {
            wait();
        }
        System.out.println("ready");
    }

    public synchronized void markReady() {
        ready = true;
        notifyAll();
    }
}
~~~

Điều kiện được kiểm tra trong while, không phải if, vì wait() có thể thức dậy giả và vì nhiều waiter có thể được đánh thức cùng lúc nhưng chỉ một số điều kiện có thể còn đúng khi từng thread lấy lại monitor.

### 5.3. Thread.join() không timeout

Thread-A gọi worker.join() sẽ chờ worker kết thúc. Nếu không đặt timeout, thread gọi join() thường ở WAITING.

~~~java
Thread worker = new Thread(() -> performTask());
worker.start();
worker.join();
System.out.println("worker completed");
~~~

Khi worker chuyển sang TERMINATED, thread đang join được đánh thức và có thể tiếp tục.

## 6. TIMED_WAITING — chờ có thời hạn

TIMED_WAITING tương tự WAITING nhưng có giới hạn thời gian. Thread sẽ được đánh thức khi có tín hiệu phù hợp hoặc khi thời hạn kết thúc.

Các thao tác phổ biến:

| Thao tác | Ý nghĩa |
|---|---|
| Thread.sleep(milliseconds) | Tạm dừng thread trong thời gian chỉ định |
| Object.wait(timeout) | Chờ trên wait set tối đa thời gian chỉ định |
| Thread.join(timeout) | Chờ thread khác kết thúc tối đa thời gian chỉ định |
| LockSupport.parkNanos(nanos) | Park tối đa khoảng thời gian nanosecond |
| LockSupport.parkUntil(deadline) | Park đến thời điểm deadline hoặc khi được đánh thức |

Ví dụ:

~~~java
Thread sleeper = new Thread(() -> {
    try {
        Thread.sleep(2_000);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

sleeper.start();
System.out.println(sleeper.getState());
~~~

Trong lúc sleep, thread thường ở TIMED_WAITING. Khi hết thời gian hoặc bị interrupt, thread trở lại trạng thái có thể thực thi, trừ khi nó kết thúc vì luồng xử lý exception.

### 6.1. sleep() không nhả monitor

Đây là khác biệt thường gây lỗi:

~~~java
synchronized (lock) {
    Thread.sleep(2_000);
}
~~~

Thread gọi sleep vẫn giữ monitor lock trong toàn bộ thời gian ngủ. Thread khác muốn vào synchronized(lock) vẫn có thể bị BLOCKED.

Ngược lại:

~~~java
synchronized (lock) {
    lock.wait(2_000);
}
~~~

wait(timeout) nhả monitor lock trong thời gian chờ và phải lấy lại monitor trước khi tiếp tục.

### 6.2. wait(timeout) có thể kết thúc trước timeout

Thread chờ bằng wait(timeout) có thể được đánh thức bởi notify/notifyAll, interrupt, timeout hoặc spurious wakeup. Do đó, hết thời gian không phải cách duy nhất để wait(timeout) kết thúc. Lưu ý: wait(0) có nghĩa chờ vô thời hạn và thuộc WAITING; chỉ thời gian chờ dương mới tạo TIMED_WAITING. Overload wait(long timeout, int nanos) cũng cần xét cả hai tham số khi xác định timeout có bằng 0 hay không.

Tương tự, join(0) có nghĩa chờ vô thời hạn và thuộc WAITING; join(timeout) với timeout dương thuộc TIMED_WAITING. Lời gọi join(timeout) có thể trở về khi thread đích kết thúc trước thời hạn. Sau khi join(timeout) trở về, cần kiểm tra isAlive() nếu muốn biết thread đích đã kết thúc hay chưa.

## 7. TERMINATED — thread đã kết thúc

Thread chuyển sang TERMINATED khi phương thức run() hoàn tất. Điều này xảy ra khi:

- Mã trong run() chạy đến cuối.
- Mã trong run() thực hiện return.
- Một exception không được xử lý thoát khỏi run().

Ví dụ:

~~~java
Thread worker = new Thread(() -> {
    System.out.println("start");
});

worker.start();
worker.join();

System.out.println(worker.getState()); // TERMINATED
System.out.println(worker.isAlive());  // false
~~~

Nếu exception không được xử lý thoát khỏi run(), thread vẫn TERMINATED sau khi JVM xử lý uncaught exception handler. Trạng thái TERMINATED không tự nói lên công việc thành công hay thất bại; cần xem kết quả, log hoặc exception.

Một Thread đã TERMINATED không thể start lại. Nếu cần chạy công việc lần nữa, hãy tạo đối tượng Thread mới hoặc dùng ExecutorService để quản lý task.

## 8. Bảng chuyển trạng thái theo thao tác

| Tình huống | Trạng thái thường thấy | Điều kiện tiếp tục |
|---|---|---|
| Tạo Thread nhưng chưa start | NEW | Gọi start() |
| Thread đang chạy hoặc sẵn sàng chạy | RUNNABLE | Tiếp tục, chờ hoặc kết thúc |
| Chờ vào synchronized monitor đang bị giữ | BLOCKED | Lấy được monitor |
| Object.wait() không timeout | WAITING | notify/notifyAll, interrupt hoặc wakeup |
| Thread.join() không timeout | WAITING | Thread đích kết thúc |
| LockSupport.park() | WAITING | unpark, interrupt hoặc wakeup |
| Thread.sleep() | TIMED_WAITING | Hết thời gian hoặc interrupt |
| Object.wait(timeout dương) | TIMED_WAITING | Tín hiệu, timeout, interrupt hoặc wakeup |
| Thread.join(timeout dương) | TIMED_WAITING | Thread đích kết thúc hoặc timeout |
| parkNanos/parkUntil | TIMED_WAITING | unpark, interrupt hoặc hết hạn |
| run() hoàn tất | TERMINATED | Không có chuyển trạng thái tiếp theo |

Đây là ánh xạ thường gặp trên JVM phổ biến. Với API thư viện, native call, virtual thread và các chi tiết triển khai, hãy kiểm tra stack trace cùng tài liệu JDK tương ứng.

## 9. Interrupt ảnh hưởng đến trạng thái như thế nào?

interrupt là cơ chế yêu cầu thread dừng chờ hoặc kiểm tra tín hiệu hủy. Nó không giống thao tác cưỡng bức kết thúc thread.

Hành vi phụ thuộc vào thread đang làm gì:

- Nếu thread đang ở sleep(), wait() hoặc join(), lời gọi thường ném InterruptedException và xóa interrupt status.
- Nếu thread đang park(), park thường trở về sớm khi có interrupt nhưng không xóa interrupt status.
- Nếu thread đang BLOCKED chờ intrinsic monitor, interrupt không lấy monitor thay cho thread và không làm nó thoát ngay khỏi synchronized entry.
- Nếu thread đang RUNNABLE, interrupt status được đặt; mã ứng dụng cần kiểm tra hoặc truyền tiếp tín hiệu đó.

Ví dụ xử lý InterruptedException:

~~~java
try {
    Thread.sleep(1_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Nếu phương thức không thể ném InterruptedException lên caller, thường nên khôi phục interrupt status bằng Thread.currentThread().interrupt() trước khi thoát hoặc xử lý theo chính sách hủy của ứng dụng.

### 9.1. Object.wait() khi bị interrupt

Nếu thread bị interrupt trong khi đang wait():

1. Thread được đánh thức khỏi wait set.
2. Thread phải lấy lại monitor của đối tượng.
3. Sau khi lấy lại monitor, wait() ném InterruptedException.
4. Interrupt status đã bị xóa khi exception được ném.

Vì thế, thread xử lý catch block sau wait() vẫn đang ở trong vùng synchronized đã gọi wait().

### 9.2. Interrupt không phải stop()

Không dùng Thread.stop() để kết thúc công việc. API này đã deprecated vì có thể làm object ở trạng thái không nhất quán. Thiết kế hủy tác vụ bằng interrupt, cờ hủy, timeout và cơ chế quản lý task như ExecutorService.

## 10. Trạng thái trong thực tế với synchronized và Lock

So sánh hai đoạn:

~~~java
synchronized (monitor) {
    performWork();
}
~~~

và:

~~~java
lock.lock();
try {
    performWork();
} finally {
    lock.unlock();
}
~~~

Nếu thread không lấy được intrinsic monitor của synchronized, trạng thái là BLOCKED. Với ReentrantLock, thread chờ thường được park thông qua cơ chế đồng bộ hóa của thư viện và có thể hiển thị WAITING hoặc TIMED_WAITING.

Điều này giải thích vì sao một thread dump có thể cho thấy nhiều thread WAITING trong khi ứng dụng đang tranh chấp ReentrantLock. Tên WAITING không có nghĩa thread đang gọi Object.wait().

Muốn biết thread chờ vì điều gì, đọc stack trace:

- Object.wait: thường thấy java.lang.Object.wait trong stack.
- Thread.join: thấy Thread.join hoặc các frame liên quan.
- LockSupport.park: thấy LockSupport.park và các frame thư viện như AbstractQueuedSynchronizer.
- ReentrantLock: thường thấy AbstractQueuedSynchronizer hoặc ConditionObject.
- synchronized contention: thấy trạng thái BLOCKED cùng thông tin monitor đang chờ trong dump.

## 11. Quan sát Thread.State trong mã Java

Thread.getState() trả về snapshot trạng thái tại thời điểm gọi:

~~~java
Thread worker = new Thread(() -> {
    try {
        Thread.sleep(500);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
});

System.out.println(worker.getState()); // NEW
worker.start();
System.out.println(worker.getState()); // Có thể RUNNABLE hoặc TIMED_WAITING
~~~

Lần đọc thứ hai không bảo đảm luôn là một trạng thái cụ thể. Thread có thể chưa được scheduler chạy, đã vào sleep hoặc đã kết thúc trước khi getState() được gọi.

### 11.1. getState() không phải cơ chế đồng bộ hóa

Không nên viết logic nghiệp vụ dựa vào một lần kiểm tra trạng thái:

~~~java
if (worker.getState() == Thread.State.TERMINATED) {
    // Giả định worker chắc chắn đã hoàn tất kết quả
}
~~~

Nếu cần chờ thread hoàn tất, dùng join(). Nếu cần chờ kết quả task, dùng Future.get() hoặc CompletionStage. Nếu cần phối hợp nhiều thread, dùng CountDownLatch, Semaphore, Phaser, BlockingQueue hoặc các cấu trúc đồng bộ hóa phù hợp.

Trạng thái có thể thay đổi ngay sau khi getState() trả về. Đây là snapshot để quan sát và chẩn đoán, không phải hợp đồng về trạng thái tương lai.

### 11.2. Ví dụ chờ một điều kiện bằng wait/notify

~~~java
class OneShotSignal {
    private boolean open;

    public synchronized void await() throws InterruptedException {
        while (!open) {
            wait();
        }
    }

    public synchronized void release() {
        open = true;
        notifyAll();
    }
}
~~~

Thread gọi await() có thể ở WAITING. Sau release(), nó được đánh thức, cạnh tranh lại monitor và tiếp tục khi lấy được monitor. Việc dùng while bảo đảm điều kiện được kiểm tra lại trước khi đi tiếp.

## 12. Đọc thread dump

Thread dump là ảnh chụp các thread của tiến trình tại một thời điểm. Nó thường cho biết tên thread, Java state, stack trace, monitor đang chờ hoặc đang giữ và một số thông tin đồng bộ hóa.

Trên HotSpot, có thể lấy dump bằng:

~~~bash
jcmd <pid> Thread.print -l
~~~

Hoặc:

~~~bash
jstack -l <pid>
~~~

Thay PID bằng mã tiến trình Java thực tế. Cú pháp và khả năng hỗ trợ phụ thuộc JDK; kiểm tra trợ giúp của đúng runtime nếu lệnh không có.

### 12.1. Cách đọc một thread dump

Với từng thread quan trọng:

1. Đọc tên thread để biết vai trò, ví dụ http-worker, scheduler hoặc pool-worker.
2. Xem trạng thái Java như RUNNABLE, BLOCKED, WAITING hoặc TIMED_WAITING.
3. Đọc stack trace từ trên xuống để tìm thao tác hiện tại.
4. Tìm thông tin đang chờ monitor nào, đang giữ monitor nào hoặc đang park trên cơ chế nào.
5. Đối chiếu với các thread khác để tìm lock owner hoặc chuỗi phụ thuộc.
6. Lấy thêm dump sau một khoảng thời gian để biết thread có tiến triển hay không.

Một dump chỉ là ảnh chụp. Một thread WAITING trong vài mili giây có thể là bình thường; nhiều dump giống hệt nhau trong thời gian dài mới là dấu hiệu cần điều tra sâu hơn.

### 12.2. BLOCKED và lock owner

Một thread BLOCKED thường có thông tin monitor mà nó đang chờ. Nếu nhiều thread cùng chờ một monitor, tìm thread đang giữ monitor đó. Nếu thread giữ monitor lại đang chờ một monitor khác, có thể hình thành chuỗi phụ thuộc hoặc deadlock.

Không phải mọi loại lock đều được hiển thị giống intrinsic monitor. Với ReentrantLock, AQS hoặc các primitive khác, hãy đọc stack trace để hiểu cơ chế chờ.

### 12.3. WAITING không luôn có nghĩa deadlock

Các trường hợp WAITING hợp lệ:

- Worker chờ task trong BlockingQueue.
- Thread chờ Future hoàn tất.
- Thread pool worker chờ công việc mới.
- Thread chờ latch hoặc condition.
- Thread chờ một thread khác kết thúc bằng join().

Deadlock cần có chu trình phụ thuộc không thể tiến triển, chẳng hạn A giữ lock-1 chờ lock-2 trong khi B giữ lock-2 chờ lock-1. Một thread WAITING đơn lẻ không đủ để kết luận deadlock.

## 13. Dùng ThreadMXBean để kiểm tra trạng thái và deadlock

JMX cung cấp ThreadMXBean trong gói java.lang.management:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class ThreadInspector {
    public static void main(String[] args) {
        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();

        for (long id : bean.getAllThreadIds()) {
            ThreadInfo info = bean.getThreadInfo(id, 20);
            if (info != null) {
                System.out.println(
                        info.getThreadName() + " : " +
                        info.getThreadState()
                );
            }
        }

        long[] deadlocked = bean.findDeadlockedThreads();
        if (deadlocked != null) {
            System.out.println("Deadlock detected:");
            for (long id : deadlocked) {
                ThreadInfo info = bean.getThreadInfo(id);
                System.out.println(info);
            }
        }
    }
}
~~~

ThreadMXBean cho phép:

- Liệt kê thread ID đang được JVM quản lý.
- Lấy ThreadInfo và Thread.State.
- Xem stack trace và thông tin monitor/ownable synchronizer khi được yêu cầu và runtime hỗ trợ.
- Đọc CPU time hoặc contention statistics nếu JVM bật và hỗ trợ các tính năng đó.
- Phát hiện deadlock qua findDeadlockedThreads().

findDeadlockedThreads() có thể tìm chu trình deadlock liên quan đến object monitor và ownable synchronizer mà JVM hỗ trợ. findMonitorDeadlockedThreads() chỉ tập trung vào monitor. Các công cụ không phát hiện được mọi dạng chờ logic ở tầng ứng dụng, ví dụ hai Future phụ thuộc vòng nhưng không tạo lock cycle mà JVM nhận diện.

## 14. Java Flight Recorder và sự kiện thread

JFR ghi lại hoạt động thread theo thời gian, bổ sung góc nhìn cho thread dump:

- jdk.ThreadStart và jdk.ThreadEnd cho vòng đời thread.
- jdk.JavaMonitorEnter cho thời gian chờ vào intrinsic monitor.
- jdk.JavaMonitorWait cho hoạt động Object.wait().
- jdk.ThreadPark cho các tình huống thread bị park.
- jdk.ThreadSleep cho các khoảng sleep.

Tên event chính xác, trường dữ liệu và ngưỡng ghi phụ thuộc JDK, cấu hình recording và mức chi tiết. Có thể bắt đầu recording trên HotSpot bằng:

~~~bash
jcmd <pid> JFR.start name=threads settings=profile duration=60s filename=threads.jfr
~~~

Mở recording bằng JDK Mission Control để xem thread activity, thời gian monitor contention, park và các sự kiện liên quan. JFR hữu ích khi cần biết thread chờ trong khoảng thời gian nào và tần suất ra sao; thread dump hữu ích để xem stack và quan hệ lock tại một thời điểm.

## 15. Virtual thread và Thread.State

Từ Java 21, virtual thread là tính năng chuẩn. Virtual thread vẫn là đối tượng Thread và vẫn sử dụng các giá trị Thread.State trong API. Tuy nhiên, cách lập lịch khác platform thread:

- Virtual thread được scheduler của JVM ánh xạ lên một số platform thread gọi là carrier thread.
- Khi virtual thread park ở thao tác hỗ trợ, nó có thể unmount khỏi carrier để carrier chạy virtual thread khác.
- Thread dump và công cụ quan sát virtual thread có thể cung cấp cách hiển thị khác nhau tùy JDK.
- Không nên suy ra một virtual thread đang chiếm một OS thread chỉ từ việc nó tồn tại hoặc đang RUNNABLE.

Thread.State vẫn hữu ích để hiểu trạng thái logic, nhưng khi chẩn đoán virtual thread cần dùng công cụ hỗ trợ phiên bản JDK đang chạy và phân biệt virtual thread với carrier platform thread.

## 16. Quy trình điều tra thread bị kẹt hoặc không tiến triển

Khi ứng dụng có request treo, thread pool cạn hoặc latency tăng, hãy tiến hành:

1. Lấy một hoặc nhiều thread dump bằng jcmd hoặc jstack.
2. Nhóm thread theo tên, trạng thái và stack trace.
3. Tìm các thread BLOCKED và xác định monitor owner.
4. Tìm các thread WAITING/TIMED_WAITING và đọc frame cho biết chúng chờ vì wait, join, park, Future, queue hay condition.
5. Kiểm tra thread RUNNABLE có stack ở vòng lặp nóng, I/O hoặc mã native hay không; đối chiếu CPU time.
6. Dùng ThreadMXBean hoặc phần deadlock report của dump để tìm chu trình lock.
7. So sánh nhiều dump để biết thread có di chuyển stack hoặc thay đổi trạng thái không.
8. Dùng JFR để định lượng monitor contention, park, sleep và hoạt động thread trong khoảng thời gian có vấn đề.
9. Đối chiếu với log ứng dụng, request ID, pool metrics và timeout để tìm nguyên nhân ở tầng nghiệp vụ.

Không nên chỉ đếm số thread WAITING rồi kết luận thread pool bị treo. Một pool worker chờ BlockingQueue khi không có task là trạng thái bình thường. Điều cần tìm là số thread không tiến triển trong khi công việc cần xử lý vẫn tồn đọng.

## 17. Những nhầm lẫn thường gặp

1. **“RUNNABLE nghĩa là đang chạy trên CPU.”** Không đúng. RUNNABLE gồm cả thread sẵn sàng nhưng đang chờ CPU hoặc tài nguyên hệ điều hành.
2. **“BLOCKED là mọi dạng chờ lock.”** Không đúng. BLOCKED mô tả chờ intrinsic monitor; ReentrantLock và nhiều primitive khác thường park thread.
3. **“WAITING luôn do Object.wait().”** Không đúng. join() không timeout và LockSupport.park() cũng có thể tạo WAITING.
4. **“TIMED_WAITING chỉ do sleep().”** Không đúng. wait(timeout), join(timeout), parkNanos và parkUntil cũng có thể tạo trạng thái này.
5. **“sleep() nhả synchronized monitor.”** Không đúng. sleep không nhả monitor; Object.wait() nhả monitor của đối tượng được gọi.
6. **“notify() làm waiter chạy ngay.”** Không đúng. Waiter phải lấy lại monitor; notifier vẫn giữ monitor cho đến khi thoát synchronized.
7. **“interrupt kết thúc thread ngay lập tức.”** Không đúng. interrupt đặt tín hiệu; mã chạy cần phản hồi theo chính sách hủy.
8. **“TERMINATED cho biết task thành công.”** Không đúng. Thread có thể kết thúc do exception không được xử lý.
9. **“getState() có thể dùng để đồng bộ hóa.”** Không đúng. Nó chỉ trả snapshot có thể lỗi thời ngay sau khi đọc.
10. **“Một thread WAITING là deadlock.”** Không đúng. Chờ task, queue, latch hoặc thread khác là hành vi bình thường nếu có đường đánh thức.

## Kết luận

Sáu trạng thái NEW, RUNNABLE, BLOCKED, WAITING, TIMED_WAITING và TERMINATED mô tả các giai đoạn chính trong vòng đời thread Java. NEW là trước start; RUNNABLE bao gồm đang chạy hoặc sẵn sàng; BLOCKED là chờ intrinsic monitor; WAITING và TIMED_WAITING là chờ vô thời hạn hoặc có thời hạn; TERMINATED là sau khi run() kết thúc.

Khi chẩn đoán, đừng chỉ nhìn tên trạng thái. Hãy đọc stack trace, monitor hoặc synchronizer đang chờ, thao tác gây park, interrupt status và tiến triển qua nhiều lần dump. ThreadMXBean hỗ trợ quan sát và phát hiện một số dạng deadlock; JFR cung cấp dữ liệu theo thời gian về monitor wait, park và sleep. Kết hợp các công cụ này giúp phân biệt trạng thái chờ bình thường với contention, starvation hoặc deadlock trong ứng dụng JVM.
