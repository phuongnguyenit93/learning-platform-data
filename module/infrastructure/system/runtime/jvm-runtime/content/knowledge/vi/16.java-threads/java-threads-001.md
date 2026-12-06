# Luồng Java, luồng hệ điều hành và mô hình thực thi

Java cho phép một chương trình thực hiện nhiều công việc đồng thời thông qua thread. Một thread có thể nhận request, thread khác xử lý nền, đọc dữ liệu hoặc thực hiện tính toán. Nhưng một đối tượng Thread trong Java không tự nó giải thích toàn bộ cách chương trình được thực thi: JVM phải ánh xạ hoặc lập lịch thread lên các luồng thực thi của hệ điều hành, còn hệ điều hành quyết định thread nào được chạy trên từng CPU core.

Hiểu mối quan hệ giữa Java thread, OS thread và cơ chế lập lịch giúp giải thích vì sao ứng dụng có thể bị tranh chấp CPU, vì sao thread ở trạng thái BLOCKED hoặc WAITING, vì sao số lượng thread lớn gây tốn tài nguyên và khi nào nên dùng platform thread, virtual thread hay thread pool.

Bài học thuộc chương **Luồng Java** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên. Người học thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt Java Thread, platform thread, virtual thread và OS thread.
- Giải thích cách HotSpot thường ánh xạ platform thread sang native OS thread.
- Mô tả vai trò của JVM, OS scheduler, CPU core và context switch.
- Phân biệt trạng thái Thread trong Java với trạng thái thread của hệ điều hành.
- Giải thích vòng đời thread, start, run, join, sleep và interrupt.
- Hiểu các quan hệ happens-before cơ bản trong Java Memory Model.
- Phân biệt race condition, visibility và atomicity.
- Chọn thread pool hoặc virtual thread theo loại workload.
- Đọc thread dump và JFR để tìm contention, blocking, deadlock và thread tăng bất thường.

## 1. Thread là đơn vị thực thi độc lập

Một chương trình Java chạy trong một tiến trình JVM. Trong tiến trình đó có thể có nhiều thread cùng tồn tại. Mỗi thread có luồng thực thi riêng, bao gồm vị trí instruction đang chạy, stack frame, local variables và trạng thái thực thi.

Các thread trong cùng một tiến trình thường chia sẻ:

- Heap chứa object Java.
- Class metadata và các cấu trúc runtime của JVM.
- Các đối tượng static và những object được nhiều thread tham chiếu.
- Tài nguyên tiến trình như file descriptor hoặc socket theo cách ứng dụng quản lý.

Mỗi thread có những trạng thái riêng:

- Program counter hoặc vị trí thực thi tương ứng.
- Java stack và các stack frame của method đang chạy.
- Trạng thái thread, interrupt status và các thông tin runtime khác.
- Với platform thread, có stack và tài nguyên native gắn với OS thread tương ứng.

Sự chia sẻ heap giúp các thread trao đổi dữ liệu thông qua object reference. Nhưng nếu nhiều thread đọc và ghi cùng dữ liệu mà không có đồng bộ phù hợp, chương trình có thể gặp race condition hoặc visibility bug.

### Process và thread khác nhau thế nào?

| Khái niệm | Process | Thread |
|---|---|---|
| Vai trò | Đơn vị tiến trình được OS quản lý | Đơn vị thực thi bên trong process |
| Không gian địa chỉ | Thường có không gian địa chỉ riêng | Chia sẻ không gian địa chỉ của process |
| Bộ nhớ | Có heap và tài nguyên tiến trình | Có stack và trạng thái thực thi riêng |
| Chuyển dữ liệu | Thường cần IPC hoặc cơ chế chia sẻ | Có thể trao đổi qua object dùng chung |
| Chi phí tạo/chuyển đổi | Thường cao hơn thread trong cùng process | Thường nhẹ hơn process nhưng vẫn có chi phí |
| Lỗi | Lỗi process có thể ảnh hưởng toàn process | Lỗi trong một thread có thể ảnh hưởng trạng thái dùng chung |

Một process có thể chứa một hoặc nhiều thread. JVM là một process; thread main chỉ là một trong những thread của process đó.

## 2. Java Thread và OS thread

Java cung cấp API java.lang.Thread để ứng dụng tạo, điều khiển và quan sát thread. Tuy nhiên, Java API mô tả hành vi và trạng thái ở mức ngôn ngữ/runtime. Việc thread được thực thi trên hệ điều hành là chi tiết của JVM implementation.

### Platform thread trong HotSpot

Với HotSpot hiện đại, platform thread thường được ánh xạ theo mô hình 1:1 với native OS thread:

~~~text
Ứng dụng Java
     |
     v
java.lang.Thread
     |
     v
HotSpot runtime
     |
     v
Native OS thread
     |
     v
OS scheduler
     |
     v
CPU core
~~~

Khi ứng dụng tạo một platform thread và gọi start(), HotSpot yêu cầu hệ điều hành tạo native thread tương ứng. OS scheduler quyết định khi nào native thread được chạy, bị tạm dừng hoặc được tiếp tục trên CPU.

Vì vậy, platform thread không đồng nghĩa với một CPU core. Nhiều OS thread có thể cạnh tranh trên cùng một core; một OS thread cũng có thể lần lượt được chạy trên các core khác nhau theo quyết định của scheduler.

### Java thread không phải lúc nào cũng tương đương OS thread

Từ Java 21, Java có virtual thread được thiết kế để cho phép số lượng thread Java lớn hơn số lượng OS thread. Virtual thread được JVM scheduler lập lịch trên một tập carrier platform thread.

~~~text
Nhiều virtual thread
   VT-A   VT-B   VT-C   VT-D
      \    |    /      /
       \   |   /      /
        JVM virtual-thread scheduler
                    |
          Carrier platform threads
               PT-1     PT-2
                 |        |
              OS thread OS thread
                 |        |
                CPU      CPU
~~~

Một virtual thread không cần giữ một OS thread riêng trong toàn bộ vòng đời. Khi virtual thread thực hiện một thao tác blocking được hỗ trợ, JVM có thể unmount nó khỏi carrier thread để carrier chạy virtual thread khác. Khi thao tác hoàn tất, virtual thread có thể được mount lại trên một carrier phù hợp.

### Các mô hình ánh xạ thread

Có thể mô tả ba mô hình tổng quát:

| Mô hình | Mô tả | Đặc điểm |
|---|---|---|
| Many-to-one | Nhiều user thread được lập lịch trên một kernel thread | Không tận dụng nhiều core song song nếu chỉ có một kernel thread; một blocking operation có thể chặn cả nhóm |
| One-to-one | Mỗi user/platform thread tương ứng một kernel thread | Có thể chạy song song trên nhiều core; tạo nhiều thread sẽ tiêu tốn tài nguyên OS |
| Many-to-many | Nhiều user thread được multiplex trên một nhóm kernel thread | Tách số lượng logical thread khỏi số lượng kernel thread |

Platform thread của HotSpot phổ biến theo mô hình one-to-one. Virtual thread của Java là cơ chế multiplexing ở tầng JVM, cho phép nhiều virtual thread chia sẻ một nhóm carrier platform thread; không nên đồng nhất nó với mọi chi tiết của mô hình many-to-many truyền thống.

## 3. JVM, OS scheduler và CPU thực thi code như thế nào?

Một thread Java có thể được runnable nhưng chưa chắc đang chạy trên CPU. JVM quản lý trạng thái Java thread và các cơ chế runtime; hệ điều hành quản lý native thread và lập lịch CPU.

### Chuỗi thực thi

~~~text
Java application
       |
       v
Java Thread / virtual thread
       |
       v
JVM runtime
       |
       v
Runnable platform/carrier thread
       |
       v
OS scheduler
       |
       v
CPU core executes native instructions
~~~

Khi thread được OS scheduler chọn, CPU thực thi native instructions của thread. Những instructions đó có thể đến từ:

- Mã máy do JIT compiler tạo ra.
- Interpreter của JVM.
- Mã native trong JVM hoặc thư viện JNI/FFM.
- Các đoạn runtime xử lý đồng bộ, cấp phát hoặc quản lý tài nguyên.

Một thread có thể chuyển giữa các đoạn mã Java và native trong cùng một lần thực thi.

### OS scheduler

OS scheduler quyết định thread nào có cơ hội sử dụng CPU. Các yếu tố có thể ảnh hưởng gồm:

- Mức ưu tiên của native thread.
- Số lượng CPU core khả dụng.
- Runnable queue và chính sách scheduler.
- Affinity, container CPU quota hoặc cgroup.
- Thread đang chờ I/O, lock hoặc event.
- Tải của các process khác trên máy.

Java Thread.setPriority() chỉ là gợi ý/mức ưu tiên theo API và có thể được ánh xạ khác nhau tùy JVM và hệ điều hành. Không nên dùng priority như một cơ chế đảm bảo thứ tự thực thi hoặc fairness.

### Context switch

Context switch là việc CPU ngừng thực thi một thread và chuyển sang thread khác. OS cần lưu trạng thái thực thi của thread hiện tại và khôi phục trạng thái của thread tiếp theo.

Context switch có chi phí:

- Lưu và khôi phục register/context.
- Chuyển trạng thái scheduler.
- Có thể làm giảm hiệu quả CPU cache.
- Có thể gây thêm latency do cache miss hoặc TLB effects.

Nhiều thread không đồng nghĩa với nhiều công việc hữu ích hơn. Nếu ứng dụng tạo quá nhiều platform thread, hệ điều hành có thể dành đáng kể thời gian quản lý và chuyển đổi giữa chúng.

## 4. Parallelism và concurrency

Hai khái niệm thường được dùng cùng nhau nhưng không giống nhau.

- **Concurrency (đồng thời):** nhiều công việc có thể tiến triển trong cùng khoảng thời gian; chúng có thể xen kẽ nhau.
- **Parallelism (song song):** nhiều công việc thực sự chạy cùng thời điểm trên nhiều đơn vị xử lý.

Ví dụ, một CPU core có thể luân phiên chạy thread A và B. Đây là concurrency, nhưng tại một thời điểm core chỉ thực thi một luồng machine instruction. Trên máy có nhiều core, A và B có thể chạy song song.

~~~text
Một core:
Time  --->

Thread A: [A][A]       [A]
Thread B:       [B][B]     [B]

Hai core:
Core 1:   [A][A][A][A]
Core 2:   [B][B][B][B]
~~~

Concurrency hữu ích cho ứng dụng xử lý nhiều request, I/O và công việc có thời gian chờ. Parallelism hữu ích khi có nhiều phép tính độc lập có thể chạy đồng thời.

### Workload CPU-bound và I/O-bound

| Loại workload | Đặc điểm | Chiến lược thường phù hợp |
|---|---|---|
| CPU-bound | Dùng CPU liên tục để tính toán | Số worker có giới hạn gần số core khả dụng, benchmark theo tải |
| I/O-bound | Thường chờ network, disk hoặc database | Nhiều tác vụ đồng thời; virtual thread có thể đơn giản hóa mô hình |
| Mixed | Có cả tính toán và chờ I/O | Tách giới hạn concurrency của I/O và phần CPU nếu cần |

Tạo thêm thread không làm một phép tính đơn luồng chạy nhanh hơn. Với CPU-bound, số lượng thread runnable quá lớn thường làm tăng cạnh tranh CPU và context switch.

## 5. Tạo và bắt đầu một Java thread

Ví dụ cơ bản:

~~~java
Thread worker = new Thread(() -> {
    System.out.println("Working on " +
            Thread.currentThread().getName());
});

worker.setName("report-worker");
worker.start();
~~~

Gọi start() yêu cầu JVM bắt đầu một luồng thực thi mới. Khi thread mới chạy, JVM gọi phương thức run() của task.

### start() khác run()

~~~java
Thread worker = new Thread(() -> {
    System.out.println(Thread.currentThread().getName());
});

worker.run();   // Gọi method run trực tiếp trên thread hiện tại.
worker.start(); // Bắt đầu một thread thực thi mới.
~~~

Nếu gọi run() trực tiếp, không có thread mới được tạo. Code chạy trên thread gọi phương thức.

Một Thread object chỉ được start một lần. Gọi start() lần thứ hai sẽ ném IllegalThreadStateException.

### Dùng Runnable để tách task khỏi thread

~~~java
Runnable task = () -> {
    processOrder();
};

Thread worker = new Thread(task);
worker.start();
~~~

Runnable mô tả công việc cần chạy; Thread mô tả một luồng thực thi. Tách hai khái niệm giúp task có thể được đưa vào thread pool hoặc executor thay vì gắn cứng với một thread cụ thể.

### Dùng Callable khi cần kết quả

~~~java
Callable<Integer> task = () -> {
    return calculateTotal();
};
~~~

Callable có thể trả kết quả và ném checked exception. Nó thường được dùng qua ExecutorService và Future thay vì tự tạo Thread trực tiếp.

## 6. Vòng đời và trạng thái Thread trong Java

Thread.State định nghĩa sáu trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| NEW | Thread object đã được tạo nhưng chưa start |
| RUNNABLE | Thread đang thực thi hoặc sẵn sàng được OS/JVM lập lịch |
| BLOCKED | Đang chờ lấy intrinsic monitor lock |
| WAITING | Đang chờ vô thời hạn một thread khác thực hiện hành động |
| TIMED_WAITING | Đang chờ trong một khoảng thời gian giới hạn |
| TERMINATED | run() đã kết thúc hoặc kết thúc do exception không được xử lý |

~~~text
              new Thread()
                    |
                    v
                   NEW
                    |
                  start()
                    |
                    v
                RUNNABLE
               /    |    \
              /     |     \
       monitor lock wait   timed wait
            |      |          |
            v      v          v
         BLOCKED WAITING TIMED_WAITING
            \      |          /
             \     |         /
              \    |        /
               trở lại RUNNABLE
                    |
               run() kết thúc
                    |
                    v
               TERMINATED
~~~

Sơ đồ giản lược các chuyển trạng thái phổ biến. Một thread có thể chuyển qua lại giữa RUNNABLE và các trạng thái chờ nhiều lần trước khi kết thúc.

### RUNNABLE không đồng nghĩa đang chạy trên CPU

Trong Java API, RUNNABLE bao gồm thread đang chạy và thread sẵn sàng chạy nhưng đang chờ CPU. Đây là lý do khi đọc Thread.getState() không thể kết luận thread đang chiếm CPU.

OS có trạng thái riêng như running, runnable, sleeping hoặc uninterruptible sleep. Những trạng thái OS này không ánh xạ một-một với Thread.State của Java.

### BLOCKED

BLOCKED thường có nghĩa thread đang chờ lấy intrinsic monitor, ví dụ khi một thread khác đang giữ lock của synchronized block hoặc synchronized method.

~~~java
synchronized (sharedLock) {
    updateSharedState();
}
~~~

Nếu một thread giữ sharedLock và thread khác đi vào synchronized với cùng object, thread thứ hai có thể ở trạng thái BLOCKED.

### WAITING và TIMED_WAITING

WAITING có thể xuất hiện khi thread gọi:

- Object.wait() không có timeout.
- Thread.join() không có timeout.
- LockSupport.park() trong một số cơ chế đồng bộ.

TIMED_WAITING có thể xuất hiện khi thread gọi:

- Thread.sleep(duration).
- Object.wait(timeout).
- Thread.join(timeout).
- LockSupport.parkNanos() hoặc parkUntil().

WAITING không nhất thiết là đang chờ monitor lock. Thread có thể đang chờ điều kiện, tín hiệu hoặc một thread khác hoàn thành.

## 7. sleep(), wait(), join() và notify()

Các API này đều có thể làm thread ngừng tiến triển trong một thời gian, nhưng ngữ nghĩa khác nhau.

### Thread.sleep()

~~~java
Thread.sleep(500);
~~~

sleep() tạm dừng thread hiện tại trong thời gian yêu cầu (độ chính xác phụ thuộc hệ điều hành và runtime). Nó không nhả monitor lock mà thread đang giữ.

~~~java
synchronized (lock) {
    Thread.sleep(500); // Vẫn giữ lock trong lúc ngủ.
}
~~~

Thread khác cần lock đó vẫn có thể bị BLOCKED.

### Object.wait()

wait() phải được gọi khi thread đang sở hữu monitor của object đó. Khi gọi wait(), thread nhả monitor và chuyển sang chờ; khi được đánh thức, nó phải lấy lại monitor trước khi tiếp tục.

~~~java
synchronized (lock) {
    while (!condition) {
        lock.wait();
    }

    consumeData();
}
~~~

Dùng while để kiểm tra lại condition vì có thể xảy ra spurious wakeup hoặc condition thay đổi trước khi thread lấy lại lock.

### notify() và notifyAll()

~~~java
synchronized (lock) {
    condition = true;
    lock.notifyAll();
}
~~~

notify() đánh thức một thread đang chờ monitor condition của object; notifyAll() đánh thức tất cả thread đang wait trên object đó. Thread được đánh thức chưa thể tiếp tục ngay: nó phải cạnh tranh lấy lại monitor, và thread gọi notify vẫn giữ monitor cho tới khi thoát synchronized block.

Trong nhiều thiết kế producer-consumer, notifyAll() dễ dùng đúng hơn notify() khi có nhiều loại điều kiện chờ, nhưng cần cân nhắc hiệu năng và cấu trúc condition.

### Thread.join()

~~~java
Thread worker = new Thread(() -> performTask());
worker.start();

worker.join();
System.out.println("Worker completed");
~~~

join() làm thread gọi chờ cho đến khi worker kết thúc. Khi join() trở về bình thường, các hành động của worker trước khi kết thúc có quan hệ happens-before với các hành động tiếp theo của thread đã join.

### So sánh

| API | Mục đích | Nhả monitor đang giữ? |
|---|---|---|
| sleep() | Tạm dừng thread theo thời gian | Không |
| wait() | Chờ condition trên monitor object | Có, nhả monitor của object được wait |
| join() | Chờ thread khác kết thúc | Không tự nhả monitor |
| notify()/notifyAll() | Báo hiệu thread đang wait trên monitor | Không nhả monitor ngay |

Không dùng sleep() để đồng bộ hóa thứ tự giữa các thread. Delay chỉ làm thay đổi xác suất timing, không tạo ra bảo đảm về visibility hoặc thứ tự thực thi.

## 8. Interrupt là yêu cầu hợp tác dừng hoặc hủy công việc

Java không cung cấp cơ chế an toàn để cưỡng bức dừng tùy ý một thread đang chạy. Thread.interrupt() gửi tín hiệu yêu cầu thread chú ý tới việc hủy hoặc kết thúc.

~~~java
Thread worker = new Thread(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneUnitOfWork();
    }
});

worker.start();
worker.interrupt();
~~~

Đây là mô hình cooperative cancellation: code của worker chủ động kiểm tra interrupt status và dừng tại điểm phù hợp.

### InterruptedException

Một số blocking method như sleep(), wait() và join() có thể ném InterruptedException khi thread bị interrupt trong lúc chờ.

~~~java
try {
    Thread.sleep(10_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Nếu bắt InterruptedException nhưng không thể xử lý tiếp, thường nên khôi phục interrupt status bằng Thread.currentThread().interrupt() rồi kết thúc hoặc truyền tín hiệu lên caller. Nếu chỉ nuốt exception, code phía trên có thể mất tín hiệu hủy.

### Interrupt không giết thread ngay lập tức

Nếu thread đang chạy một vòng lặp tính toán không kiểm tra interrupt, gọi interrupt() không tự động dừng vòng lặp đó. Tương tự, một số native blocking operation có thể phản ứng với interrupt khác nhau tùy API.

Thiết kế task nên có:

- Điểm kiểm tra interrupt.
- Timeout cho I/O và lock khi phù hợp.
- Cơ chế đóng resource để hủy thao tác blocking.
- Quy trình dọn trạng thái trước khi kết thúc.

## 9. Java Memory Model và visibility giữa các thread

Các thread chia sẻ heap, nhưng không phải mọi lần ghi của một thread đều lập tức được thread khác quan sát theo cách mà lập trình viên mong đợi. Compiler và CPU có thể reorder thao tác khi vẫn bảo toàn ngữ nghĩa đơn luồng. Java Memory Model (JMM) định nghĩa các quan hệ để chương trình đồng thời có hành vi nhất quán.

### Ví dụ race condition

~~~java
class Counter {
    int value = 0;

    void increment() {
        value++;
    }
}
~~~

Nếu hai thread cùng gọi increment() trên một Counter, kết quả có thể nhỏ hơn số lần gọi dự kiến.

Lý do value++ không phải một thao tác nguyên tử đơn giản. Nó gồm các bước đọc, cộng và ghi:

~~~text
Thread A: read value = 0
Thread B: read value = 0
Thread A: write value = 1
Thread B: write value = 1
~~~

Sau hai lần increment, giá trị vẫn là 1. Đây là lost update, một dạng race condition.

### Dùng synchronized để bảo vệ critical section

~~~java
class Counter {
    private int value = 0;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
~~~

Cùng một monitor bảo vệ các thao tác đọc/ghi. Một thread chỉ có thể vào synchronized method khi lấy được monitor; việc unlock và lock trên cùng monitor tạo quan hệ happens-before.

### Dùng AtomicInteger

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class Counter {
    private final AtomicInteger value = new AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
~~~

AtomicInteger cung cấp các phép cập nhật nguyên tử cho một giá trị số. Với nhiều trường phải cập nhật như một đơn vị nhất quán, atomic cho một field không thay thế được lock hoặc thiết kế immutable.

### volatile cho visibility và ordering

~~~java
class Service {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void runLoop() {
        while (running) {
            doWork();
        }
    }
}
~~~

volatile bảo đảm các lần đọc/ghi field đó có ngữ nghĩa visibility và ordering theo JMM. Khi một thread ghi volatile, thread đọc sau đó field volatile tương ứng có thể quan sát giá trị mới theo quy tắc happens-before.

Tuy nhiên, volatile không làm thao tác compound như count++ trở thành atomic. Nếu nhiều thread cập nhật cùng một counter, dùng AtomicInteger hoặc lock.

## 10. Những quan hệ happens-before quan trọng

Happens-before là quan hệ thứ tự trong JMM giúp xác định khi nào hành động của thread này được bảo đảm nhìn thấy bởi thread khác.

Một số quy tắc thường dùng:

| Quan hệ | Ý nghĩa |
|---|---|
| Program order | Trong một thread, hành động trước happens-before hành động sau theo thứ tự chương trình |
| Monitor unlock → subsequent lock | Unlock một monitor happens-before lần lock tiếp theo trên cùng monitor |
| Volatile write → subsequent volatile read | Ghi volatile happens-before lần đọc tiếp theo của cùng field volatile |
| Thread.start() | Hành động trước start() happens-before hành động trong thread mới |
| Thread termination → successful join() | Hành động trong thread trước khi kết thúc happens-before thread khác trở về từ join() |
| Happens-before transitivity | Nếu A happens-before B và B happens-before C thì A happens-before C |

### Ví dụ publish dữ liệu trước start()

~~~java
class Worker extends Thread {
    private final String message;

    Worker(String message) {
        this.message = message;
    }

    public void run() {
        System.out.println(message);
    }
}

Worker worker = new Worker("ready");
worker.start();
~~~

Việc khởi tạo message trước start() được bảo đảm nhìn thấy trong thread mới nhờ quan hệ happens-before của Thread.start().

### Ví dụ lấy kết quả sau join()

~~~java
class ResultWorker extends Thread {
    int result;

    public void run() {
        result = 42;
    }
}

ResultWorker worker = new ResultWorker();
worker.start();
worker.join();

System.out.println(worker.result); // 42
~~~

Sau join() thành công, thread gọi join nhìn thấy các hành động mà worker thực hiện trước khi kết thúc.

Happens-before không yêu cầu mọi thao tác phải xảy ra theo đúng thời gian vật lý như một chuỗi tuần tự duy nhất. Nó xác định những gì chương trình được bảo đảm quan sát.

## 11. Lock, contention và deadlock

Lock bảo vệ dữ liệu dùng chung, nhưng việc dùng lock không hợp lý có thể khiến thread chờ nhau hoặc tạo deadlock.

### Lock contention

Contention xảy ra khi nhiều thread cùng muốn lấy một lock hoặc tài nguyên có giới hạn. Thread phải chờ khiến throughput giảm và latency tăng.

~~~java
synchronized (accountLock) {
    updateBalance();
    writeAuditLog();
    callRemoteService();
}
~~~

Nếu writeAuditLog hoặc callRemoteService chậm, lock bị giữ lâu. Những thread khác cần accountLock phải chờ dù phần cập nhật số dư có thể rất ngắn.

Thiết kế tốt thường giữ critical section ngắn, tránh I/O hoặc gọi dịch vụ từ xa khi đang giữ lock.

### Deadlock

Deadlock xảy ra khi các thread chờ tài nguyên theo vòng tròn và không thread nào có thể tiếp tục.

Ví dụ:

~~~java
// Thread A
synchronized (lock1) {
    synchronized (lock2) {
        doWork();
    }
}

// Thread B
synchronized (lock2) {
    synchronized (lock1) {
        doOtherWork();
    }
}
~~~

Nếu A giữ lock1 và chờ lock2, trong khi B giữ lock2 và chờ lock1, hai thread có thể deadlock.

### Cách giảm nguy cơ deadlock

- Định nghĩa thứ tự lấy lock thống nhất.
- Tránh giữ nhiều lock nếu không cần.
- Giữ critical section ngắn.
- Không gọi code bên ngoài khi đang giữ lock nếu không kiểm soát được hành vi.
- Dùng tryLock với timeout khi phù hợp.
- Phân tích thread dump khi nghi ngờ deadlock.

JVM có thể phát hiện một số deadlock liên quan monitor và hiển thị trong thread dump. Deadlock qua nhiều loại resource hoặc logic chờ tùy chỉnh có thể khó phát hiện tự động hơn.

## 12. Platform thread pool

Tạo một platform thread mới cho mỗi tác vụ có thể tốn tài nguyên khi số lượng tác vụ lớn. Thread pool tái sử dụng một nhóm thread để thực thi task.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newFixedThreadPool(4);

try {
    executor.submit(() -> processRequest());
} finally {
    executor.shutdown();
}
~~~

Thread pool giúp giới hạn số platform thread và điều phối hàng đợi task. Tuy nhiên, lựa chọn queue và chính sách từ chối cũng quan trọng.

### Bounded queue và backpressure

Một ThreadPoolExecutor có thể cấu hình giới hạn số thread và dung lượng queue:

~~~java
import java.util.concurrent.*;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

Trong ví dụ:

- Core pool có 4 thread.
- Tối đa 8 thread.
- Queue chứa tối đa 200 task.
- Khi quá tải, CallerRunsPolicy yêu cầu thread submit chạy task nếu executor chưa shutdown.

Giới hạn queue giúp hệ thống không tích lũy task vô hạn. CallerRunsPolicy là một dạng backpressure đơn giản; lựa chọn thực tế phải cân nhắc latency của caller và kiến trúc request.

### Quản lý vòng đời executor

Executor cần được shutdown khi không còn dùng:

~~~java
executor.shutdown();

if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
~~~

shutdown() ngừng nhận task mới nhưng cho task đã submit tiếp tục chạy. shutdownNow() cố gắng interrupt task đang chạy và trả về task chưa bắt đầu; nó không đảm bảo mọi task lập tức dừng.

## 13. Virtual thread trong Java hiện đại

Virtual thread được đưa vào dạng preview từ JDK 19, tiếp tục preview ở JDK 20 và trở thành tính năng chính thức từ JDK 21. Nó cho phép tạo nhiều thread Java với chi phí thấp hơn platform thread trong các workload có nhiều thao tác chờ.

### Tạo virtual thread

~~~java
Thread virtual = Thread.ofVirtual().start(() -> {
    handleRequest();
});
~~~

Hoặc dùng executor tạo một virtual thread cho mỗi task:

~~~java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(() -> fetchData());
    System.out.println(future.get());
}
~~~

Executor này được đóng bằng try-with-resources; close() chờ các task đã submit hoàn tất theo hợp đồng ExecutorService.

### Virtual thread và carrier thread

Virtual thread được JVM scheduler mount lên carrier platform thread để thực thi. Khi virtual thread gặp thao tác blocking được runtime hỗ trợ, nó có thể unmount và nhường carrier cho virtual thread khác.

Điều này cho phép một số lượng lớn virtual thread chờ I/O mà không cần cùng số lượng native OS thread.

### Virtual thread phù hợp với workload nào?

Phù hợp khi:

- Có rất nhiều request đồng thời.
- Mỗi request thực hiện blocking I/O như network hoặc database.
- Code tuần tự dễ đọc và dễ bảo trì hơn callback hoặc reactive chain.
- Ứng dụng cần concurrency lớn mà platform thread-per-request gây áp lực tài nguyên.

Virtual thread không phải giải pháp tự động tăng tốc mọi chương trình. Với CPU-bound, số lượng virtual thread chạy đồng thời vẫn bị giới hạn bởi số carrier và CPU core; tạo hàng triệu phép tính song song không làm CPU có thêm năng lực xử lý.

### Không cần pool virtual thread như platform thread

Một nguyên tắc phổ biến là tạo virtual thread cho mỗi task thay vì pool một nhóm virtual thread cố định. Nếu cần giới hạn số request tới database hoặc dịch vụ bên ngoài, hãy giới hạn tài nguyên đó bằng semaphore, connection pool hoặc admission control thay vì dùng thread pool để giới hạn số virtual thread.

### Pinning và phiên bản JDK

Virtual thread đôi khi có thể bị pin vào carrier, khiến carrier không được giải phóng trong lúc virtual thread blocking. Nguyên nhân và mức độ pinning phụ thuộc phiên bản JDK và loại thao tác.

- Trong các phiên bản JDK 21–23, blocking trong một số vùng synchronized có thể pin virtual thread vào carrier.
- Từ JDK 24, JEP 491 thay đổi việc quản lý monitor để loại bỏ phần lớn trường hợp pinning do synchronized.
- Các thao tác native hoặc foreign code và một số tình huống runtime đặc biệt vẫn cần được xem xét theo tài liệu của JDK đang dùng.

Nếu virtual thread bị pin thường xuyên trong workload có nhiều blocking, số carrier khả dụng có thể bị giảm và concurrency suy giảm. Dùng JFR và tài liệu JDK tương ứng để chẩn đoán thay vì giả định mọi synchronized block đều gây pinning trên mọi phiên bản.

## 14. Chọn platform thread hay virtual thread?

| Tiêu chí | Platform thread | Virtual thread |
|---|---|---|
| Mapping thường gặp trong HotSpot | 1:1 với OS thread | Nhiều virtual thread multiplex trên carrier platform thread |
| Chi phí tạo | Cao hơn | Thấp hơn đáng kể |
| Số lượng đồng thời | Thường cần giới hạn | Có thể rất lớn nếu workload chủ yếu chờ |
| CPU-bound | Phù hợp khi giới hạn worker theo CPU | Không tạo thêm năng lực CPU; vẫn cần giới hạn |
| Blocking I/O | Có thể giữ OS thread trong lúc chờ | Có thể unmount để nhường carrier khi thao tác được hỗ trợ |
| Thread-local | Gắn với platform thread | Virtual thread có trạng thái riêng; cần cân nhắc số lượng và footprint |
| Use case | Worker pool, CPU tasks, thread quản lý dài hạn | Request/task có nhiều blocking I/O |

Lựa chọn cần dựa trên workload, thư viện đang dùng, khả năng tương thích và cách giới hạn tài nguyên downstream.

## 15. ThreadLocal và chi phí trạng thái theo thread

ThreadLocal cung cấp giá trị riêng cho từng thread:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

REQUEST_ID.set("req-123");

try {
    process();
} finally {
    REQUEST_ID.remove();
}
~~~

ThreadLocal hữu ích khi cần truyền context theo call stack mà không thêm tham số vào mọi method. Nhưng nó có thể gây giữ object lâu hơn dự kiến nếu không remove, đặc biệt với platform thread pool vì thread được tái sử dụng.

Với virtual thread, mỗi virtual thread có ThreadLocal riêng. Nếu tạo số lượng virtual thread rất lớn và mỗi thread giữ object nặng trong ThreadLocal, tổng footprint vẫn có thể lớn. Chi phí thấp hơn của thread không có nghĩa trạng thái gắn với thread miễn phí.

Khi dùng Scoped Values trong các phiên bản Java có hỗ trợ, có thể cân nhắc cơ chế truyền dữ liệu bất biến theo phạm vi thay cho một số trường hợp ThreadLocal. Tuy nhiên, đây là API phụ thuộc phiên bản và không thay đổi nguyên tắc phải quản lý vòng đời dữ liệu.

## 16. Thread dump: nhìn trạng thái thực thi của ứng dụng

Thread dump là ảnh chụp trạng thái các thread tại một thời điểm. Nó thường chứa tên thread, trạng thái, stack trace và thông tin monitor/lock tùy JVM.

Lấy thread dump bằng jcmd:

~~~bash
jcmd <pid> Thread.print
~~~

Hoặc dùng jstack:

~~~bash
jstack <pid>
~~~

Trên HotSpot, thread dump có thể cho biết:

- Thread nào đang RUNNABLE.
- Thread nào đang BLOCKED và đang chờ monitor nào.
- Thread nào đang WAITING hoặc TIMED_WAITING.
- Stack trace cho biết thread đang thực hiện method nào.
- Monitor nào đang được giữ hoặc chờ.
- Deadlock được JVM phát hiện nếu có.

### Ví dụ cách đọc

Giả sử thread dump có một nhóm:

~~~text
"worker-17" #45 ... WAITING
   java.lang.Thread.State: WAITING (parking)
   at jdk.internal.misc.Unsafe.park(...)
   at java.util.concurrent.locks.LockSupport.park(...)
   at java.util.concurrent.LinkedBlockingQueue.take(...)
~~~

Đây có thể là worker đang rảnh và chờ task trong queue. WAITING không mặc định là lỗi.

Một thread khác:

~~~text
"worker-18" #46 ... BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
   at com.example.Account.update(Account.java:42)
   - waiting to lock <0x...>
~~~

Thread này đang chờ monitor. Cần tìm thread giữ monitor và xem stack trace của nó để biết lock được giữ ở đâu.

### Đừng kết luận từ một thread dump

Một thread WAITING có thể hoàn toàn bình thường. Để xác định bottleneck:

1. Lấy nhiều thread dump cách nhau một khoảng thời gian.
2. So sánh stack trace và trạng thái của cùng thread.
3. Kiểm tra thread nào liên tục RUNNABLE và dùng CPU.
4. Kiểm tra nhóm thread BLOCKED trên cùng monitor.
5. Đối chiếu với CPU, request latency, queue length và JFR.

## 17. Quan sát thread bằng Java Flight Recorder

JFR có thể ghi các sự kiện liên quan đến thread lifecycle, contention, park, scheduling và virtual thread tùy phiên bản.

Bắt đầu recording:

~~~bash
jcmd <pid> JFR.start name=thread-study settings=profile duration=60s filename=thread-study.jfr
~~~

Xem tổng quan:

~~~bash
jfr summary thread-study.jfr
~~~

Trong JDK Mission Control, xem các nhóm sự kiện như:

- Thread start/end.
- Java monitor enter hoặc monitor wait.
- Thread park và sleep.
- Thread CPU load.
- Thread allocation.
- Virtual thread pinning, nếu JDK và recording profile hỗ trợ.

Tên event và cấu hình mặc định có thể khác giữa các phiên bản. Kiểm tra event metadata của JDK đang chạy và chỉ bật mức ghi cần thiết để tránh overhead không cần thiết.

### Kết hợp thread dump và JFR

Thread dump là ảnh chụp tại một thời điểm; JFR ghi sự kiện theo thời gian. Dùng cả hai giúp phân biệt:

- Một lần lock chờ ngắn với contention kéo dài.
- Worker đang chờ task với worker bị kẹt.
- Thread tạo rồi kết thúc bình thường với thread tăng liên tục.
- Virtual thread chờ I/O bình thường với carrier bị pin.
- CPU-bound thread với thread chủ yếu chờ tài nguyên.

## 18. Các lỗi thường gặp khi làm việc với thread

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| CPU cao, nhiều thread RUNNABLE | Vòng lặp tính toán, contention spin hoặc quá nhiều worker | Thread dump nhiều lần, JFR, OS thread CPU |
| Nhiều thread BLOCKED | Tranh chấp intrinsic monitor | Xem lock owner, stack trace và critical section |
| Nhiều thread WAITING | Có thể là worker rảnh, queue hoặc condition chờ | Kiểm tra stack trace và queue/task metrics |
| Request bị treo | Deadlock, I/O không timeout hoặc chờ condition không được báo | Thread dump, timeout và JFR |
| Counter sai sau nhiều lần cập nhật | Race condition hoặc visibility bug | Kiểm tra JMM, dùng lock/atomic/volatile đúng mục đích |
| Thread tăng không giới hạn | Tạo thread theo request mà không giới hạn | Thread metrics, executor lifecycle, admission control |
| Thread pool queue tăng | Tốc độ submit vượt tốc độ xử lý | Backpressure, bounded queue, downstream latency |
| Virtual thread không đạt concurrency mong đợi | Carrier bị pin, tài nguyên downstream bị giới hạn hoặc thao tác blocking không unmount | JFR, phiên bản JDK, connection pool và semaphore |
| Ứng dụng không dừng | Non-daemon thread hoặc executor chưa shutdown | Thread dump và quản lý lifecycle |
| Context bị rò giữa request | ThreadLocal không được remove trên worker tái sử dụng | Kiểm tra cleanup trong finally |

## 19. Daemon thread và vòng đời tiến trình

Java thread có thể là daemon hoặc non-daemon.

- Thread non-daemon thường giữ JVM sống cho tới khi kết thúc.
- Khi tất cả non-daemon thread kết thúc, JVM có thể bắt đầu shutdown; daemon thread không giữ JVM sống.

~~~java
Thread monitor = new Thread(() -> monitorLoop());
monitor.setDaemon(true);
monitor.start();
~~~

Daemon thread phù hợp cho một số công việc nền không bắt buộc hoàn tất trước khi process thoát. Không nên dùng daemon thread cho công việc cần đảm bảo ghi dữ liệu, commit giao dịch hoặc giải phóng tài nguyên trước shutdown.

Một thread kế thừa daemon status từ thread tạo ra nó nếu không được đặt lại. Nên cấu hình rõ ràng khi tạo thread.

## 20. Quy trình chẩn đoán vấn đề thread trong JVM

Khi ứng dụng chậm, treo hoặc sử dụng quá nhiều thread, hãy đi theo các bước:

1. **Xác định triệu chứng:** CPU cao, latency tăng, request timeout, thread count tăng hay deadlock.
2. **Ghi lại cấu hình runtime:** JDK, số CPU khả dụng, container quota, thread pool size và virtual thread usage.
3. **Lấy thread dump:** dùng jcmd Thread.print hoặc jstack.
4. **Lấy nhiều snapshot:** xác định thread nào giữ nguyên stack, liên tục RUNNABLE hoặc chờ cùng lock.
5. **Đối chiếu OS:** xem số native thread, CPU theo thread và mức sử dụng core.
6. **Ghi JFR:** phân tích monitor contention, park, thread lifecycle và CPU.
7. **Kiểm tra synchronization:** tìm critical section dài, lock order và race condition.
8. **Kiểm tra blocking I/O:** xác nhận timeout, cancellation và cách API tương tác với virtual thread.
9. **Kiểm tra executor:** queue có bounded không, task có kết thúc không, executor có shutdown không.
10. **Sửa và đo lại:** dùng cùng workload để so sánh latency, throughput, CPU, thread count và queue length.

Nếu nghi ngờ deadlock, tìm phần thread dump có thông báo deadlock và chuỗi lock owner/waiter. Nếu nghi ngờ memory leak liên quan thread, dùng heap dump để tìm Thread, ThreadLocalMap, context class loader và object graph đang giữ tham chiếu.

## 21. Bài tập tự kiểm tra

### Bài 1: Java thread và OS thread

Một ứng dụng tạo 200 đối tượng Thread và tất cả được start().

**Câu hỏi:** Với platform thread trong HotSpot, số native OS thread có quan hệ thế nào với số Java thread? Vì sao không thể kết luận có 200 CPU core?

**Gợi ý:** Phân biệt mapping thread với việc scheduler cấp CPU.

### Bài 2: Concurrency và parallelism

Một máy chỉ có một CPU core khả dụng nhưng ứng dụng có 10 thread runnable.

**Câu hỏi:** Các thread có thể đồng thời tiến triển không? Có thể chạy song song thực sự không?

**Gợi ý:** Scheduler có thể xen kẽ thread trên một core, nhưng một core không thực thi đồng thời hai luồng machine instruction.

### Bài 3: Trạng thái Thread

Một thread chờ lấy synchronized lock; một thread khác gọi Object.wait(); một thread khác gọi Thread.sleep().

**Câu hỏi:** Mỗi thread có thể ở trạng thái Java nào? Trường hợp nào nhả monitor?

**Gợi ý:** BLOCKED, WAITING và TIMED_WAITING có ngữ nghĩa khác nhau; sleep không nhả monitor, wait có nhả monitor của object.

### Bài 4: Race condition và happens-before

Hai thread cùng tăng một field int mà không dùng synchronization.

**Câu hỏi:** Vì sao kết quả có thể sai? Hãy sửa bằng synchronized hoặc AtomicInteger và giải thích khác biệt.

**Gợi ý:** Phân biệt atomicity với visibility.

### Bài 5: Platform thread hay virtual thread?

Một service xử lý hàng chục nghìn request đồng thời, mỗi request thường chờ database và HTTP call.

**Câu hỏi:** Virtual thread có thể giúp gì? Những tài nguyên nào vẫn phải giới hạn dù có thể tạo rất nhiều virtual thread?

**Gợi ý:** Thread không thay thế connection pool, rate limit hoặc semaphore.

### Bài 6: Đọc thread dump

Thread dump cho thấy nhiều worker BLOCKED trên cùng monitor; thread giữ monitor đang thực hiện một remote call.

**Câu hỏi:** Vì sao throughput giảm? Hãy đề xuất thay đổi phạm vi critical section và dữ liệu cần đo lại.

**Gợi ý:** Không giữ lock trong lúc chờ I/O nếu không cần bảo vệ trạng thái qua toàn bộ thao tác đó.

## 22. Ghi nhớ khi phân tích mô hình thực thi thread

Khi điều tra concurrency, hãy phân biệt bốn lớp:

1. **Java thread:** đối tượng và API mà chương trình sử dụng.
2. **JVM scheduling:** cách runtime quản lý platform thread, virtual thread và carrier.
3. **OS scheduling:** cách native thread được phân phối lên CPU core.
4. **Synchronization và JMM:** quy tắc bảo vệ dữ liệu và đảm bảo visibility giữa các thread.

Platform thread của HotSpot thường gắn với native OS thread; virtual thread cho phép nhiều luồng Java chia sẻ một nhóm carrier. OS scheduler quyết định thời điểm native thread được chạy, còn Java Memory Model xác định các bảo đảm về thứ tự và khả năng quan sát dữ liệu. Hãy kết hợp thread dump, JFR và chỉ số OS để xác định thread đang chạy, chờ CPU, chờ lock hay chờ I/O trước khi thay đổi số lượng thread hoặc cơ chế đồng bộ.

