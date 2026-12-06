# park/unpark, interrupt và hủy công việc theo cơ chế phối hợp

Một Java thread không nên bị dừng đột ngột từ bên ngoài khi nó đang giữ lock, cập nhật dữ liệu hoặc sử dụng tài nguyên. Java dùng cơ chế **hủy có phối hợp (cooperative cancellation)**: bên yêu cầu hủy gửi tín hiệu, còn thread đang chạy tự quan sát tín hiệu tại các điểm an toàn, dừng công việc và giải phóng tài nguyên.

Hai nhóm cơ chế thường phối hợp với nhau:

- **interrupt** là tín hiệu yêu cầu thread chú ý tới việc dừng hoặc thay đổi hoạt động. Nhiều API blocking có thể phản hồi tín hiệu này bằng cách ném `InterruptedException`, đánh thức thread hoặc thay đổi trạng thái chờ.
- **park/unpark** là primitive cấp thấp của `LockSupport`. Thread có thể tạm dừng cho tới khi có permit, bị interrupt hoặc được đánh thức theo một lý do khác; thread khác có thể cấp permit bằng `unpark`.

Các primitive này không tự quyết định công việc đã bị hủy hay chưa. Ứng dụng cần định nghĩa điều kiện dừng, cách đánh thức thread, thời điểm kiểm tra tín hiệu và quy trình cleanup. Nếu code bỏ qua interrupt hoặc tiếp tục park khi interrupt flag đã được đặt, tác vụ có thể không dừng hoặc có thể quay vào vòng lặp bận.

## 1. Hủy công việc trong Java là một giao thức phối hợp

Hủy một tác vụ thường gồm bốn bước:

1. **Yêu cầu hủy:** caller hoặc hệ thống quản lý gửi tín hiệu cho task.
2. **Đánh thức nếu đang chờ:** nếu task đang block ở một thao tác interruptible hoặc park, tín hiệu cần làm nó có cơ hội tiếp tục.
3. **Quan sát và dừng tại điểm an toàn:** task kiểm tra tín hiệu, ngừng nhận việc mới và kết thúc phần công việc đang làm theo chính sách.
4. **Cleanup:** đóng resource, trả buffer, hoàn tất trạng thái và kết thúc thread/task.

~~~mermaid
flowchart TD
    A["Caller yêu cầu hủy"] --> B["Đặt trạng thái cancellation"]
    B --> C["Gửi interrupt / unpark khi phù hợp"]
    C --> D["Task đang chạy hoặc được đánh thức"]
    D --> E{"Task quan sát tín hiệu?"}
    E -- "Chưa" --> F["Tiếp tục tới điểm kiểm tra tiếp theo"]
    F --> D
    E -- "Có" --> G["Ngừng nhận việc mới và thoát"]
    G --> H["finally: cleanup tài nguyên"]
    H --> I["Task hoàn tất / thread kết thúc"]
~~~

Đây là giao thức ở cấp ứng dụng. JVM không tự kết thúc mọi task chỉ vì một thread nhận interrupt. Thread có thể tiếp tục chạy nếu code không kiểm tra tín hiệu hoặc đang ở một thao tác không phản hồi interrupt.

### 1.1. Vì sao không dùng cơ chế dừng cưỡng bức?

Các API như `Thread.stop()`, `Thread.suspend()` và `Thread.resume()` đã bị deprecated từ lâu vì có thể làm hỏng invariant và gây deadlock. Dừng thread tại một instruction bất kỳ có thể khiến object dùng chung chỉ được cập nhật một nửa hoặc monitor bị giải phóng trong trạng thái không nhất quán.

Thiết kế an toàn hơn là cho thread tự dừng ở điểm mà nó có thể hoàn tất hoặc hủy thao tác đang làm, sau đó chạy `finally` để giải phóng tài nguyên.

## 2. LockSupport.park và unpark

`java.util.concurrent.locks.LockSupport` cung cấp các primitive cấp thấp để tạm dừng và đánh thức thread:

~~~java
LockSupport.park();
LockSupport.unpark(thread);
~~~

Mỗi thread có một **permit** do LockSupport quản lý. Có thể hình dung permit là một cờ cho phép thread đi qua lần park tiếp theo:

- Nếu permit đang có sẵn, `park()` tiêu thụ permit và trở về ngay.
- Nếu chưa có permit, `park()` có thể đưa thread vào trạng thái chờ.
- `unpark(thread)` làm permit của thread đó trở nên sẵn có.
- Permit không tích lũy thành bộ đếm: nhiều lần `unpark` trước khi thread park vẫn chỉ tạo tối đa một permit.

Cơ chế này khác với semaphore đếm. Gọi `unpark` nhiều lần không tạo ra nhiều lượt đánh thức để thread tiêu thụ về sau.

### 2.1. unpark trước park không làm mất tín hiệu

Ví dụ:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.locks.LockSupport;

CountDownLatch ready = new CountDownLatch(1);
Thread worker = new Thread(() -> {
    System.out.println("before park");
    ready.countDown();
    LockSupport.park();
    System.out.println("after park");
});

worker.start();
ready.await();
LockSupport.unpark(worker);
worker.join();
~~~

Worker đã start và báo hiệu rằng nó sắp tới điểm park trước khi caller gọi unpark. Nếu permit được cấp cho một thread đang sống trước khi thread đó gọi `park()`, lần park kế tiếp sẽ tiêu thụ permit và trở về ngay. Gọi unpark cho một Thread chưa start hoặc đã kết thúc không tạo permit có thể dùng sau này.

Nếu worker quan sát một điều kiện khác và không gọi park, permit vẫn có thể còn lại để một lần park sau tiêu thụ. Đây là một lý do nữa để luôn kiểm tra predicate sau mỗi lần park trở về.

### 2.2. Permit không phải trạng thái điều kiện nghiệp vụ

Permit chỉ giúp một lần `park` có thể trở về. Nó không nói rằng queue có item, dữ liệu đã sẵn sàng hay task đã bị hủy.

Vì vậy, không viết logic kiểu:

~~~java
LockSupport.park();
processNextItem();
~~~

rồi giả định rằng cứ park trở về là có item. `park` có thể trở về vì permit, interrupt hoặc một lần thức dậy giả (spurious return). Code phải kiểm tra điều kiện thực tế sau khi trở về.

Mẫu đúng có dạng:

~~~java
while (!conditionIsSatisfied()) {
    LockSupport.park(this);
}
processWhenReady();
~~~

Trong code đồng thời thực tế, điều kiện phải được đọc/ghi bằng cơ chế đồng bộ phù hợp như `volatile`, `AtomicBoolean`, lock hoặc một cấu trúc đồng bộ cấp cao. Không dùng riêng permit để truyền trạng thái dữ liệu.

## 3. park có thể trở về vì nhiều lý do

Một lời gọi `park` không cam kết thread chỉ trở về sau khi nhận `unpark`. Theo hợp đồng API, nó có thể trở về khi:

- Thread có permit.
- Thread bị interrupt.
- Lời gọi thức dậy giả, không có nguyên nhân ứng dụng mong muốn.

Đặc biệt, nếu thread đã có interrupt status trước khi gọi `park`, lời gọi có thể trở về ngay. `park` không ném `InterruptedException` và không tự xóa interrupt status.

Đó là lý do cần lặp lại việc kiểm tra điều kiện và kiểm tra chính sách interrupt sau mỗi lần park.

### 3.1. park không tự xóa interrupt flag

Ví dụ:

~~~java
Thread.currentThread().interrupt();

LockSupport.park();

System.out.println(Thread.currentThread().isInterrupted()); // true
~~~

Sau khi park trở về do interrupt, interrupt status vẫn được giữ. Nếu code không kiểm tra flag và gọi park tiếp, lời gọi tiếp theo cũng có thể trở về ngay. Một vòng lặp không kiểm tra interrupt có thể tiêu thụ CPU liên tục.

### 3.2. Dùng blocker để chẩn đoán

Có thể truyền một đối tượng blocker:

~~~java
LockSupport.park(this);
~~~

Blocker không tham gia điều kiện đánh thức. Nó cung cấp ngữ cảnh cho công cụ chẩn đoán biết thread đang park vì mục đích nào. Có thể lấy blocker bằng:

~~~java
Object blocker = LockSupport.getBlocker(thread);
~~~

Trong thread dump của HotSpot, thread park có thể xuất hiện với trạng thái `WAITING (parking)` hoặc `TIMED_WAITING (parking)`, cùng stack đi qua `LockSupport.park`. Thông tin blocker giúp người đọc hiểu thread đang chờ queue, synchronizer hay một điều kiện cụ thể.

## 4. Các biến thể park có thời hạn

LockSupport có một số biến thể:

| API | Ý nghĩa |
|---|---|
| `park()` | Chờ không có timeout |
| `park(Object blocker)` | Chờ và gắn blocker phục vụ chẩn đoán |
| `parkNanos(long nanos)` | Chờ tối đa một khoảng thời gian tính bằng nanosecond |
| `parkNanos(Object blocker, long nanos)` | Chờ có timeout và blocker |
| `parkUntil(long deadline)` | Chờ tới một thời điểm tuyệt đối tính theo epoch milliseconds |
| `parkUntil(Object blocker, long deadline)` | Chờ tới thời điểm tuyệt đối và blocker |

`parkNanos` dùng thời lượng tương đối; `parkUntil` dùng deadline tuyệt đối theo đồng hồ wall-clock. Nếu cần đo timeout cho một khoảng chờ, thường nên dùng `System.nanoTime()` để tính thời gian đã trôi qua vì nó không phụ thuộc việc đồng hồ hệ thống được chỉnh.

### 4.1. Tính deadline để tránh kéo dài timeout ngoài ý muốn

Nếu một thread thức dậy giả nhiều lần, việc gọi lại `parkNanos(timeout)` với toàn bộ timeout ban đầu sau mỗi lần thức dậy có thể khiến tổng thời gian chờ vượt xa giới hạn mong muốn.

Thay vào đó, tính deadline một lần và mỗi vòng chỉ park phần thời gian còn lại:

~~~java
static boolean awaitReady(
        java.util.concurrent.atomic.AtomicBoolean ready,
        long timeout,
        java.util.concurrent.TimeUnit unit) throws InterruptedException {

    long timeoutNanos = unit.toNanos(timeout);
    long deadline = System.nanoTime() + timeoutNanos;

    while (!ready.get()) {
        if (Thread.interrupted()) {
            throw new InterruptedException("Interrupted while waiting");
        }

        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            return ready.get();
        }

        LockSupport.parkNanos(ready, remaining);
    }

    return true;
}
~~~

Ví dụ minh họa chính sách timeout và interrupt. Trong hệ thống thực tế, cần giới hạn timeout đầu vào hợp lý, xác định cách xử lý overflow nếu thời lượng cực lớn và quyết định rõ điều kiện nào thắng khi readiness và interrupt xuất hiện gần như đồng thời.

## 5. Dùng park/unpark với điều kiện và trạng thái dùng chung

Một synchronizer không thể dựa vào permit làm nguồn chân lý. Nó cần một biến trạng thái có visibility và một giao thức đánh thức.

Ví dụ một cổng một lần (one-shot gate) chỉ có một thread chờ:

~~~java
import java.util.concurrent.locks.LockSupport;

final class OneShotGate {
    private volatile boolean open;
    private volatile Thread waiter;

    void await() throws InterruptedException {
        waiter = Thread.currentThread();

        while (!open) {
            if (Thread.interrupted()) {
                throw new InterruptedException("Gate wait interrupted");
            }

            LockSupport.park(this);
        }
    }

    void open() {
        open = true;

        Thread thread = waiter;
        if (thread != null) {
            LockSupport.unpark(thread);
        }
    }
}
~~~

Cách hoạt động:

1. Thread chờ ghi lại tham chiếu tới chính nó trong waiter.
2. Nó kiểm tra open; nếu cổng chưa mở, nó kiểm tra interrupt rồi park.
3. Thread mở cổng ghi open = true.
4. Thread mở cổng lấy waiter và gọi unpark.
5. Thread chờ trở về từ park rồi kiểm tra lại open.
6. Khi open là true, vòng lặp kết thúc.

Hai field volatile cung cấp visibility cho trạng thái và tham chiếu waiter. Nếu open xảy ra trước khi waiter được gán, thread chờ vẫn đọc được open = true và không park. Nếu open xảy ra sau lần kiểm tra open nhưng trước park, permit được giữ lại và lần park tiếp theo trở về.

Đây chỉ là ví dụ cho một waiter và một lần mở. Một synchronizer hỗ trợ nhiều waiter, nhiều chu kỳ hoặc nhiều trạng thái cần quản lý queue, fairness, cancellation và race condition cẩn thận hơn. Trong ứng dụng thông thường, hãy ưu tiên CountDownLatch, Semaphore, Condition, BlockingQueue hoặc các cấu trúc concurrent đã được kiểm chứng.

### 5.1. Vì sao phải dùng vòng lặp?

Vòng lặp xử lý được ba trường hợp:

- Thread thức dậy nhưng điều kiện vẫn chưa đúng.
- Thread thức dậy giả.
- Nhiều thread cùng được đánh thức hoặc cùng cạnh tranh một tài nguyên, nhưng chỉ một thread có thể tiêu thụ trạng thái sẵn sàng.

Nếu dùng `if` thay cho `while`, thread có thể tiếp tục khi điều kiện chưa đúng. Đây là lỗi thường gặp khi tự xây dựng synchronizer.

## 6. park/unpark không giải phóng monitor hoặc lock

Một điểm quan trọng: `LockSupport.park()` chỉ park thread. Nó **không tự giải phóng** monitor đang giữ từ `synchronized`, cũng không tự unlock `ReentrantLock`.

Ví dụ nguy hiểm:

~~~java
synchronized (lock) {
    LockSupport.park();
}
~~~

Nếu thread khác cần cùng monitor lock để thay đổi điều kiện rồi gọi unpark, thread đang park vẫn giữ monitor. Thread phát tín hiệu không thể vào synchronized block để thực hiện công việc cần thiết; hai bên có thể deadlock.

Khi cần chờ một điều kiện gắn với lock, dùng API được thiết kế cho mục đích đó:

~~~java
final java.util.concurrent.locks.ReentrantLock lock =
        new java.util.concurrent.locks.ReentrantLock();

final java.util.concurrent.locks.Condition condition =
        lock.newCondition();

boolean ready;

void awaitReady() throws InterruptedException {
    lock.lock();
    try {
        while (!ready) {
            condition.await();
        }
    } finally {
        lock.unlock();
    }
}

void signalReady() {
    lock.lock();
    try {
        ready = true;
        condition.signalAll();
    } finally {
        lock.unlock();
    }
}
~~~

`Condition.await()` giải phóng lock liên kết trong khi chờ và reacquire lock trước khi trở về. `Object.wait()` cũng giải phóng monitor của object trong lúc chờ và reacquire trước khi tiếp tục. `LockSupport.park()` không làm điều đó.

### 6.1. So sánh wait/notify, Condition và park/unpark

| Cơ chế | Cách chờ | Quan hệ với lock | Cách đánh thức |
|---|---|---|---|
| `Object.wait/notify` | Thread gọi wait trên object | Phải sở hữu monitor; wait tạm giải phóng monitor rồi reacquire | notify/notifyAll trên cùng monitor |
| `Condition.await/signal` | Chờ condition gắn với Lock | await giải phóng lock liên kết rồi reacquire | signal/signalAll khi giữ lock |
| `LockSupport.park/unpark` | Park thread trực tiếp | Không tự giải phóng monitor hoặc lock | unpark thread cụ thể; permit tối đa một |

Dùng `park/unpark` khi xây dựng primitive đồng bộ cấp thấp hoặc khi framework đã quản lý protocol. Với logic nghiệp vụ, các abstraction cấp cao thường dễ kiểm tra và ít lỗi hơn.

## 7. Interrupt là gì?

Interrupt là một tín hiệu gắn với thread. Khi một thread khác gọi:

~~~java
worker.interrupt();
~~~

JVM đặt interrupt status của worker. Hành vi tiếp theo phụ thuộc worker đang làm gì và API đang sử dụng:

- Nếu thread đang park bằng LockSupport, park có thể trở về ngay; interrupt status vẫn được đặt.
- Nếu thread đang ở `sleep`, `wait` hoặc `join`, API có thể ném `InterruptedException` và xóa interrupt status trước khi ném.
- Nhiều API blocking như `BlockingQueue.take()` hoặc `Future.get()` cũng phản hồi bằng `InterruptedException`.
- Một số API I/O có cơ chế interrupt riêng.
- Nếu thread đang chạy CPU-bound code, interrupt không tự dừng vòng lặp; code cần kiểm tra flag.

Interrupt không phải lệnh kill. Nó là yêu cầu để thread hợp tác.

### 7.1. isInterrupted và Thread.interrupted khác nhau

Hai cách kiểm tra phổ biến có hành vi khác nhau:

~~~java
Thread.currentThread().isInterrupted();
Thread.interrupted();
~~~

| API | Kiểm tra thread nào? | Có xóa interrupt status không? |
|---|---|---|
| `thread.isInterrupted()` | Thread được gọi trên object | Không |
| `Thread.currentThread().isInterrupted()` | Thread hiện tại | Không |
| `Thread.interrupted()` | Thread hiện tại | Có; đọc rồi xóa status |

`Thread.interrupted()` là static method và có side effect xóa flag. Dùng nó khi muốn tiêu thụ tín hiệu và chuyển nó thành luồng điều khiển như ném `InterruptedException`. Dùng `isInterrupted()` khi chỉ muốn quan sát mà vẫn giữ tín hiệu.

### 7.2. InterruptedException thường xóa interrupt status

Ví dụ:

~~~java
try {
    Thread.sleep(10_000);
} catch (InterruptedException e) {
    System.out.println(Thread.currentThread().isInterrupted()); // thường là false
}
~~~

Khi `sleep`, `wait` hoặc `join` ném `InterruptedException`, interrupt status của thread được xóa theo hợp đồng API. Nếu catch rồi không xử lý hoặc khôi phục tín hiệu, caller phía trên có thể không biết thread đã bị yêu cầu dừng.

Nếu method không thể truyền `InterruptedException` lên trên, thường cần khôi phục status:

~~~java
catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Nếu method có thể khai báo `throws InterruptedException`, hãy truyền exception lên caller và để tầng sở hữu task quyết định chính sách dừng.

## 8. Các API blocking phản hồi interrupt khác nhau

Không phải mọi trạng thái chờ của thread đều phản hồi interrupt giống nhau.

| Hoạt động | Hành vi phổ biến khi interrupt |
|---|---|
| `Thread.sleep` | Ném InterruptedException và xóa status |
| `Object.wait` | Ném InterruptedException, reacquire monitor trước khi ném và xóa status |
| `Thread.join` | Ném InterruptedException và xóa status |
| `BlockingQueue.take/put` | Ném InterruptedException |
| `LockSupport.park` | Trở về; không ném InterruptedException và không xóa status |
| `ReentrantLock.lockInterruptibly` | Có thể ném InterruptedException khi bị interrupt trong lúc chờ lock |
| `ReentrantLock.lock` | Không có hợp đồng hủy chờ bằng InterruptedException như lockInterruptibly |
| `InterruptibleChannel` đang blocking I/O | Có thể đóng channel và ném ClosedByInterruptException; status được đặt |
| `Selector.select` | Interrupt có thể làm selector thức dậy và đặt interrupt status |

Hành vi cụ thể cần kiểm tra theo API đang dùng. Một thread ở trạng thái `BLOCKED` chờ vào monitor `synchronized` không được giải phóng chỉ vì gọi interrupt; nó vẫn phải chờ monitor có thể lấy được. Interrupt status được giữ để code kiểm tra sau đó.

Với native call, driver hoặc thư viện không hỗ trợ interrupt, yêu cầu interrupt có thể không làm thao tác kết thúc ngay. Khi đó cần timeout, đóng resource từ phía quản lý hoặc cơ chế hủy riêng của thư viện.

## 9. Hủy vòng lặp CPU-bound bằng interrupt

Một vòng lặp không block phải tự kiểm tra tín hiệu:

~~~java
static long calculate(long limit) throws InterruptedException {
    long result = 0;

    for (long i = 0; i < limit; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Calculation cancelled");
        }

        result += expensiveStep(i);
    }

    return result;
}
~~~

Nếu kiểm tra ở mỗi iteration quá tốn kém so với công việc, có thể kiểm tra theo batch:

~~~java
for (long i = 0; i < limit; i++) {
    if ((i & 0x3ff) == 0 && Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Calculation cancelled");
    }

    result += expensiveStep(i);
}
~~~

Kiểm tra theo batch giảm số lần đọc flag nhưng tăng độ trễ tối đa trước khi task phản hồi cancellation. Chọn chu kỳ kiểm tra theo yêu cầu latency và lượng công việc mỗi iteration.

Một vòng lặp CPU-bound không kiểm tra interrupt có thể tiếp tục vô hạn dù caller đã gọi `interrupt()`. Đây là lý do hủy task phải được thiết kế ngay trong thuật toán, không thể chỉ thêm một lời gọi interrupt từ bên ngoài.

## 10. Hủy task đang chờ bằng park

Nếu code tự quản lý một thread park, có thể kết hợp interrupt với vòng kiểm tra điều kiện:

~~~java
static void waitForSignal() throws InterruptedException {
    while (!signalAvailable()) {
        if (Thread.interrupted()) {
            throw new InterruptedException("Wait cancelled");
        }

        LockSupport.park("waiting-for-signal");
    }
}
~~~

Khi thread khác muốn đánh thức:

~~~java
LockSupport.unpark(waiterThread);
~~~

Nếu thread đang park bị interrupt, `park` trở về. Ở vòng kế tiếp, `Thread.interrupted()` tiêu thụ flag và method ném InterruptedException. Nếu không kiểm tra interrupt, vòng lặp có thể park/trở về liên tục vì flag vẫn được đặt.

Trong synchronizer thực tế, biến `signalAvailable` cần có cơ chế visibility và protocol chống race. Không dùng một biến thường không đồng bộ để truyền tín hiệu giữa hai thread.

## 11. Kết hợp cancellation flag với interrupt

Interrupt phù hợp để đánh thức nhiều thao tác blocking, nhưng một cancellation flag có thể biểu diễn trạng thái nghiệp vụ rõ ràng hơn. Ví dụ, một task cần dừng vì người dùng hủy request, deadline hết hoặc service đang shutdown.

Có thể kết hợp `AtomicBoolean` và interrupt:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellableWorker implements Runnable {
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private volatile Thread runner;

    void cancel() {
        cancelled.set(true);

        Thread thread = runner;
        if (thread != null) {
            thread.interrupt();
        }
    }

    @Override
    public void run() {
        runner = Thread.currentThread();

        try {
            while (!cancelled.get()) {
                if (Thread.currentThread().isInterrupted()) {
                    break;
                }

                doOneUnitOfWork();
            }
        } finally {
            try {
                closeResources();
            } finally {
                runner = null;
            }
        }
    }

    private void doOneUnitOfWork() {
        // Một bước công việc có giới hạn thời gian.
    }

    private void closeResources() {
        // Đóng resource và hoàn tất trạng thái.
    }
}
~~~

Trạng thái cancelled được ghi trước khi gửi interrupt. Nếu cancel xảy ra trước khi runner được gán, cờ vẫn được đặt và run sẽ thấy nó khi bắt đầu. Nếu runner đã được gán, interrupt giúp đánh thức một thao tác blocking có hỗ trợ.

Trong code thực tế, `closeResources()` cần xử lý exception phù hợp và không được che mất lỗi gốc. Nếu task sử dụng nhiều resource, quản lý chúng bằng try-with-resources khi có thể.

### 11.1. Vì sao dùng cả cờ và interrupt?

- Cờ cancellation biểu diễn yêu cầu dừng ở cấp nghiệp vụ.
- Interrupt đánh thức thread đang ở thao tác blocking có hỗ trợ.
- Điểm kiểm tra trong vòng lặp giúp dừng CPU-bound work.
- `finally` đảm bảo cleanup được thực hiện khi task thoát bình thường hoặc do exception.

Không phải task nào cũng cần cả hai. Với task đơn giản, interrupt có thể đủ. Với workflow phức tạp, cancellation token hoặc trạng thái riêng giúp phân biệt lý do dừng và truyền yêu cầu qua nhiều thành phần.

## 12. Xử lý InterruptedException đúng cách

Một lỗi phổ biến là bắt InterruptedException rồi bỏ qua:

~~~java
try {
    queue.take();
} catch (InterruptedException ignored) {
    // Không làm gì
}
~~~

Code này làm mất tín hiệu hủy vì API đã xóa interrupt status trước khi ném exception, còn catch lại không truyền tín hiệu lên trên.

Có ba cách xử lý thường dùng.

### 12.1. Truyền exception lên caller

Nếu method có thể khai báo checked exception:

~~~java
Job nextJob() throws InterruptedException {
    return queue.take();
}
~~~

Caller sở hữu vòng đời task sẽ quyết định dừng, retry hoặc chuyển trạng thái.

### 12.2. Khôi phục interrupt status và thoát

Nếu method nằm trong callback không thể khai báo checked exception:

~~~java
try {
    Job job = queue.take();
    process(job);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Khôi phục status để tầng gọi hoặc executor có thể quan sát tín hiệu. Sau đó thoát khỏi task hoặc vòng xử lý theo chính sách.

### 12.3. Chuyển thành trạng thái hủy có chủ đích

Một tầng API có thể chuyển InterruptedException thành cancellation exception hoặc kết quả nghiệp vụ, nhưng phải giữ lại nguyên nhân và không nuốt tín hiệu nếu caller cần biết:

~~~java
try {
    performBlockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new java.util.concurrent.CancellationException(
        "Operation cancelled by interruption"
    );
}
~~~

Đây là quyết định API. Nếu dùng cách này, tài liệu của method cần nêu rõ interruption được chuyển thành cancellation và interrupt status được khôi phục.

## 13. Future.cancel và ExecutorService

Với task được quản lý bởi ExecutorService, thường không cần giữ Thread reference và gọi interrupt trực tiếp. Có thể dùng Future:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<?> future = executor.submit(() -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } finally {
        releaseTaskResources();
    }
});

// Khi cần yêu cầu hủy:
boolean accepted = future.cancel(true);
~~~

`cancel(true)` yêu cầu hủy task và cho phép interrupt thread đang chạy task nếu có. Nó không bảo đảm task đã dừng ngay khi method trả về. Task phải phản hồi interrupt để hoàn tất.

Với một FutureTask, trạng thái Future có thể chuyển sang cancelled trước khi code của task thực sự thoát khỏi `run()` và hoàn tất `finally`. Vì vậy, `isDone()` hoặc `isCancelled()` xác nhận trạng thái của Future, không phải bằng chứng rằng thread worker đã kết thúc cleanup. Nếu cần xác nhận executor đã dừng, hãy chờ `awaitTermination()` hoặc dùng một tín hiệu completion riêng của task.

Các trạng thái Future:

- `isCancelled()` cho biết task đã được xem là cancelled theo Future contract.
- `isDone()` cho biết task đã hoàn tất, thất bại hoặc bị hủy.
- `get()` có thể ném CancellationException nếu task bị hủy.
- `get()` có thể ném InterruptedException nếu thread đang gọi get bị interrupt.
- `get()` có thể ném ExecutionException nếu task kết thúc do exception.

`cancel(false)` yêu cầu hủy mà không gửi interrupt tới task đang chạy. Nếu task đã bắt đầu, nó có thể tiếp tục cho tới khi tự kết thúc; cancellation không phải cơ chế cưỡng bức.

### 13.1. CompletableFuture có semantics khác

Không nên giả định `CompletableFuture.cancel(true)` luôn interrupt thread đang thực thi computation. Hành vi hủy của CompletableFuture chủ yếu hoàn tất future theo trạng thái cancellation; nó không quản lý thread thực thi theo cùng cách một FutureTask trong ExecutorService có thể interrupt runner.

Nếu cần kiểm soát việc dừng công việc nền, hãy giữ handle của task/Executor hoặc dùng cancellation token riêng, thay vì chỉ dựa vào CompletableFuture.cancel.

## 14. Shutdown executor theo hai giai đoạn

`ExecutorService.shutdown()` ngừng nhận task mới và cho các task đã submit tiếp tục hoàn tất. Nó không tự interrupt các task đang chạy.

`shutdownNow()` cố gắng dừng các task đang chạy bằng cách gửi interrupt tới worker thread và trả về danh sách task đang chờ chưa bắt đầu. Nó vẫn không cưỡng bức kết thúc code bỏ qua interrupt.

Mẫu shutdown có thời hạn:

~~~java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            System.out.println("Tasks not started: " + neverStarted.size());

            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate in time");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Quy trình:

1. Gọi shutdown để cho task hiện tại có cơ hội hoàn tất.
2. Chờ trong ngân sách thời gian đã định.
3. Nếu hết hạn, gọi shutdownNow để yêu cầu interrupt.
4. Chờ thêm một khoảng thời gian hữu hạn.
5. Nếu vẫn chưa kết thúc, ghi nhận task/thread còn sống và tiếp tục xử lý theo chính sách vận hành.

Đừng gọi `awaitTermination` vô thời hạn trong shutdown hook hoặc request thread nếu hệ thống cần một ngân sách dừng rõ ràng. Hãy quyết định thời gian drain, thời gian interrupt và cách xử lý resource còn treo.

## 15. Interrupt trong I/O và thao tác không interruptible

Interrupt có hiệu quả khác nhau tùy API. Một số thao tác blocking được thiết kế để phản hồi; một số thao tác native hoặc thư viện bên ngoài không thể dừng ngay.

Ví dụ với NIO `InterruptibleChannel`, nếu thread bị interrupt trong khi đang block ở I/O, channel có thể bị đóng và thao tác ném `ClosedByInterruptException`. Điều này có thể làm ảnh hưởng các thread khác đang dùng cùng channel.

Với `Selector.select()`, interrupt có thể đánh thức selector và đặt interrupt status. Với socket hoặc thư viện native cụ thể, cần đọc hợp đồng API để biết hành vi cancellation.

Nếu một thao tác không hỗ trợ interrupt:

- Dùng timeout của chính API nếu có.
- Đóng resource từ thread quản lý nếu API quy định việc đóng sẽ đánh thức thao tác.
- Dùng cancellation token để ngăn bắt đầu bước tiếp theo.
- Chia công việc dài thành các bước có điểm kiểm tra.
- Tránh giữ lock trong lúc chờ I/O hoặc native call không có timeout.

Không thể bảo đảm hủy tức thời một task đang mắc trong native call không có cơ chế hủy. Đây là giới hạn cần tính vào shutdown budget.

## 16. LockSupport, AQS và các synchronizer cấp cao

LockSupport là nền tảng cấp thấp được dùng trong nhiều cấu trúc đồng bộ của JDK. AbstractQueuedSynchronizer (AQS) dùng queue và cơ chế park/unpark để quản lý thread chờ trong các synchronizer như ReentrantLock, Semaphore và CountDownLatch.

Ứng dụng thường nên dùng các abstraction này:

| Nhu cầu | API phù hợp |
|---|---|
| Chờ một sự kiện xảy ra một lần | CountDownLatch |
| Giới hạn số lượt truy cập đồng thời | Semaphore |
| Khóa độc quyền có interruptible acquire | ReentrantLock.lockInterruptibly |
| Chờ điều kiện gắn với lock | Condition |
| Trao đổi dữ liệu producer/consumer | BlockingQueue |
| Hủy một task nền đã submit | Future.cancel(true) và task hợp tác |
| Dừng executor | shutdown, shutdownNow, awaitTermination |

Các lớp này đã xử lý nhiều race condition và protocol phức tạp. Chỉ xây synchronizer trực tiếp bằng park/unpark khi có yêu cầu đặc biệt, hiểu rõ memory visibility, fairness, cancellation, timeout và stress testing.

## 17. Đọc thread dump để biết thread đang park hay block

Thread dump giúp phân biệt một thread đang chạy, chờ monitor hay park trên LockSupport.

Một đoạn dump minh họa:

~~~text
"worker-7" #31 prio=5 os_prio=0 tid=0x... nid=0x... waiting on condition
   java.lang.Thread.State: WAITING (parking)
        at jdk.internal.misc.Unsafe.park(Native Method)
        at java.util.concurrent.locks.LockSupport.park(LockSupport.java:...)
        at java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire(...)
        at java.util.concurrent.locks.ReentrantLock.lock(...)
        at com.example.Worker.run(Worker.java:42)
~~~

Có thể đọc:

- `WAITING (parking)` cho biết thread đang chờ thông qua cơ chế park.
- Stack có `LockSupport.park` cho thấy thread đang nằm trong primitive chờ.
- Các frame phía dưới chỉ ra synchronizer hoặc code ứng dụng đã yêu cầu chờ.
- Nếu có blocker object, công cụ có thể cung cấp thêm ngữ cảnh về mục đích park.

Lấy dump trên HotSpot:

~~~shell
jcmd <pid> Thread.print -l
~~~

Nếu thread liên tục ở WAITING (parking), điều đó không tự động là lỗi. Worker pool nhàn rỗi thường park để chờ việc. Cần đối chiếu số task pending, queue depth, trạng thái cancellation và tiến độ xử lý.

### 17.1. Phân biệt WAITING, BLOCKED và TIMED_WAITING

| Trạng thái | Ý nghĩa |
|---|---|
| WAITING (parking) | Thường đang chờ trong LockSupport.park hoặc synchronizer |
| TIMED_WAITING (parking) | Thường đang chờ trong park có timeout |
| WAITING (on object monitor) | Đang chờ Object.wait |
| BLOCKED | Đang chờ lấy monitor để vào synchronized block/method |
| RUNNABLE | Có thể đang chạy hoặc sẵn sàng chạy; cần xem stack và CPU để kết luận |

Thread dump là snapshot. Nếu cần biết thread có bị kẹt hay chỉ đang chờ bình thường, lấy nhiều snapshot cách nhau một khoảng ngắn và kiểm tra tiến độ của task.

## 18. Quy trình thiết kế cancellation an toàn

Khi xây dựng một task chạy lâu, hãy xác định rõ:

1. **Ai sở hữu task?** Caller, executor, service lifecycle hay một coordinator?
2. **Tín hiệu nào được dùng?** Interrupt, cancellation token, deadline hoặc kết hợp?
3. **Task kiểm tra ở đâu?** Trước khi lấy việc mới, giữa các batch, sau I/O và trước side effect quan trọng.
4. **Điều gì đánh thức task?** Interruptible API, unpark, close resource hoặc timeout.
5. **Điều kiện hoàn tất là gì?** Dừng ngay, hoàn tất đơn vị hiện tại hay drain queue?
6. **Resource được giải phóng thế nào?** finally, try-with-resources, close idempotent và cleanup có timeout.
7. **Caller chờ bao lâu?** Có deadline cho cancellation và shutdown hay không?
8. **Làm sao quan sát?** Log lý do hủy, thời gian phản hồi, task còn sống và thread dump khi quá hạn.

Một task có thể cần hoàn tất một transaction hoặc ghi checkpoint trước khi dừng. Vì vậy, cancellation policy nên xác định ranh giới an toàn thay vì kiểm tra interrupt ở vị trí tùy ý giữa một chuỗi cập nhật không thể đảo ngược.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Catch InterruptedException rồi bỏ qua | Mất tín hiệu hủy | Propagate hoặc restore interrupt status |
| Gọi park trong vòng lặp mà không kiểm tra interrupt | Có thể quay vòng bận sau khi bị interrupt | Kiểm tra flag và thoát/chuyển trạng thái |
| Coi park trở về đồng nghĩa có dữ liệu | Xử lý khi điều kiện chưa đúng | Luôn kiểm tra predicate trong while |
| Coi unpark là semaphore đếm | Mong đợi nhiều permit tích lũy | Nhớ permit tối đa một cho mỗi thread |
| Dùng park khi đang giữ lock cần cho thread phát tín hiệu | Có thể deadlock | Dùng Condition hoặc nhả lock trước khi park |
| Dùng interrupt như lệnh kill | Task không dừng hoặc dừng ở thời điểm không an toàn | Thiết kế điểm kiểm tra và cleanup |
| Gọi cancel(true) rồi giả định task đã kết thúc | Resource vẫn có thể đang được giữ | Chờ completion với deadline và quan sát trạng thái |
| Dùng shutdownNow nhưng task bỏ qua interrupt | Executor không kết thúc | Sửa task, thêm timeout và cơ chế hủy resource |
| Gọi Thread.interrupted() chỉ để kiểm tra | Vô tình xóa tín hiệu | Dùng isInterrupted nếu chỉ quan sát |
| Park timeout lại toàn bộ thời lượng sau mỗi lần thức dậy | Tổng thời gian chờ vượt deadline | Tính deadline bằng nanoTime và dùng remaining |
| Tự xây synchronizer bằng park/unpark mà không có trạng thái volatile/atomic | Race và visibility bug | Dùng predicate đồng bộ và ưu tiên abstraction JDK |

## 20. Ghi nhớ

- `park/unpark` là primitive cấp thấp của LockSupport; mỗi thread có tối đa một permit, không phải semaphore đếm.
- `unpark` trước `park` vẫn để lại permit cho lần park kế tiếp.
- `park` có thể trở về do permit, interrupt hoặc spurious return; luôn kiểm tra điều kiện trong vòng lặp.
- `park` không ném InterruptedException và không tự xóa interrupt status.
- `park` không tự giải phóng monitor hoặc lock đang giữ.
- Interrupt là tín hiệu phối hợp, không phải lệnh dừng cưỡng bức.
- `isInterrupted()` không xóa flag; `Thread.interrupted()` đọc rồi xóa flag hiện tại.
- Nhiều API blocking ném InterruptedException và xóa status; nếu không truyền exception lên, cần khôi phục status khi phù hợp.
- CPU-bound task phải tự kiểm tra interrupt hoặc cancellation token tại các điểm an toàn.
- `Future.cancel(true)` và `shutdownNow()` chỉ yêu cầu hủy/interrupt; task phải hợp tác để kết thúc.
- Dùng timeout, cleanup trong finally và thread dump/JFR để xác nhận task thực sự dừng.
- Ưu tiên Lock, Condition, BlockingQueue, Semaphore, CountDownLatch và ExecutorService trước khi tự xây synchronizer bằng LockSupport.

Khi cần hủy một tác vụ Java, hãy xác định trạng thái nghiệp vụ cần dừng, cách đánh thức thread đang chờ và điểm an toàn để kết thúc. Kết hợp interrupt với kiểm tra trạng thái, park/unpark đúng protocol và cleanup có giới hạn thời gian sẽ tạo ra quy trình hủy dễ dự đoán và dễ chẩn đoán hơn.

