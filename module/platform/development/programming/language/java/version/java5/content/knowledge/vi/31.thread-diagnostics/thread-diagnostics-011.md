# Kiểm thử dừng tác vụ bằng tín hiệu ngắt

## 1. Interruption là yêu cầu dừng hợp tác

Trong Java, interrupt là cơ chế gửi tín hiệu tới một thread để yêu cầu thread đó chú ý và cân nhắc dừng công việc. Gọi `thread.interrupt()` không cưỡng bức kết thúc thread, không rollback side effect và không tự giải phóng tài nguyên mà thread đang sử dụng.

Tác vụ phải chủ động phản hồi tín hiệu:

- Tác vụ đang chờ trong một API interruptible có thể nhận `InterruptedException`.
- Tác vụ CPU-bound cần định kỳ kiểm tra interrupt status.
- Tác vụ có nhiều bước nên kiểm tra ở ranh giới công việc để dừng có trật tự.
- Tác vụ phải cleanup tài nguyên trước khi thoát.
- Thành phần quản lý task cần xác nhận task thực sự đã kết thúc, không chỉ xác nhận lệnh cancel đã được gửi.

Đây là cơ chế cancellation nền tảng được đưa vào từ Java 5 và vẫn áp dụng trong Java hiện đại. Nó được dùng với thread trực tiếp, `ExecutorService`, `Future` và các API đồng thời chuẩn.

Bài học thuộc chương **Chẩn đoán luồng** của module `JAVA_VERSION_JAVA5`. Nội dung module hệ thống hóa các nền tảng Java 5 còn thiết thực, trong đó có concurrency API và Java Memory Model.

Sau bài học, bạn có thể:

1. Giải thích interrupt flag và ý nghĩa của một yêu cầu dừng hợp tác.
2. Phân biệt `isInterrupted()` với `Thread.interrupted()`.
3. Nhận biết các API chờ có thể ném `InterruptedException`.
4. Xử lý exception mà không vô tình nuốt tín hiệu interrupt.
5. Thiết kế vòng lặp CPU-bound có kiểm tra cancellation.
6. Kiểm thử task dừng bằng latch, timeout và tín hiệu interrupt.
7. Phân biệt `Future.cancel(true)` với việc task đã thực sự kết thúc.
8. Kiểm thử shutdown của executor và xác nhận cleanup.

## 2. Interrupt flag là trạng thái, không phải bộ đếm

Mỗi thread có trạng thái interrupt. Khi gọi `interrupt()` trên một thread đang sống, trạng thái này được đặt và một số thao tác chờ có thể bị đánh thức.

Ví dụ:

```java
Thread worker = new Thread(() -> doWork());
worker.start();

worker.interrupt();
```

Lời gọi trên gửi yêu cầu tới worker. Nếu worker không kiểm tra trạng thái và không gọi API interruptible, nó có thể tiếp tục chạy như trước.

Interrupt không phải bộ đếm số lần yêu cầu. Gọi interrupt nhiều lần không tạo ra nhiều sự kiện cancellation phải xử lý lần lượt; trạng thái chủ yếu biểu diễn việc thread đang bị đánh dấu interrupted.

### 2.1. isInterrupted() không xóa trạng thái

`thread.isInterrupted()` kiểm tra trạng thái interrupt của thread được gọi và không xóa cờ:

```java
if (Thread.currentThread().isInterrupted()) {
    return;
}
```

Đây thường là lựa chọn phù hợp trong vòng lặp vì kiểm tra xong vẫn giữ nguyên tín hiệu cho thành phần gọi hoặc tầng cao hơn.

### 2.2. Thread.interrupted() kiểm tra và xóa trạng thái hiện tại

`Thread.interrupted()` là phương thức static kiểm tra interrupt status của thread hiện tại và **xóa trạng thái đó** khi trả về true:

```java
if (Thread.interrupted()) {
    throw new InterruptedException();
}
```

Dùng nó khi chủ động tiêu thụ tín hiệu và chuyển thành luồng điều khiển khác, ví dụ ném `InterruptedException`. Không gọi lặp lại tùy tiện vì lần kiểm tra sau có thể thấy false do cờ đã bị xóa.

| API | Kiểm tra thread nào | Có xóa interrupt status? |
| --- | --- | --- |
| `thread.isInterrupted()` | Thread được tham chiếu | Không |
| `Thread.currentThread().isInterrupted()` | Thread hiện tại | Không |
| `Thread.interrupted()` | Thread hiện tại | Có, nếu trạng thái đang true |

## 3. Các API interruptible thường gặp

Nhiều API đồng thời và thao tác chờ chuẩn phản hồi interrupt bằng cách ném `InterruptedException`. Khi exception này được ném, interrupt status thường được xóa theo contract của thao tác.

| API | Khi bị interrupt |
| --- | --- |
| `Thread.sleep(...)` | Ném `InterruptedException` |
| `Object.wait(...)` | Ném `InterruptedException` |
| `Thread.join(...)` | Ném `InterruptedException` |
| `BlockingQueue.take()/put()` | Ném `InterruptedException` |
| `CountDownLatch.await()` | Ném `InterruptedException` |
| `Semaphore.acquire()` | Ném `InterruptedException` |
| `Lock.lockInterruptibly()` | Ném `InterruptedException` |
| `Condition.await()` | Ném `InterruptedException` |
| `Future.get()` | Thread đang chờ kết quả nhận `InterruptedException` |

Cần phân biệt thread bị interrupt với task bị hủy. Ví dụ, interrupt thread đang gọi `Future.get()` có thể làm chính thread chờ ngừng đợi kết quả; nó không tự động hủy computation mà Future đại diện. Muốn yêu cầu hủy task, dùng cơ chế cancellation của Future.

### 3.1. Các API không chờ interrupt theo cùng cách

`Lock.lock()` không có hợp đồng ném `InterruptedException` để hủy việc chờ lấy lock. Nếu cần acquire lock có thể bị interrupt, dùng `lockInterruptibly()` hoặc timed `tryLock(...)`.

`LockSupport.park()` trả về khi thread bị interrupt nhưng không ném `InterruptedException` và không xóa interrupt status. Vòng lặp dùng park phải kiểm tra trạng thái và predicate.

Một số API I/O có contract riêng. Ví dụ, thao tác trên `InterruptibleChannel` có thể đóng channel và ném `ClosedByInterruptException` khi thread bị interrupt. Không suy diễn rằng mọi lời gọi I/O đều tự dừng chỉ vì interrupt flag được đặt; hãy đọc contract của API cụ thể.

## 4. Xử lý InterruptedException đúng cách

Khi một method khai báo `throws InterruptedException`, thường nên truyền exception lên để caller quyết định chính sách dừng:

```java
void waitForWork() throws InterruptedException {
    Item item = queue.take();
    process(item);
}
```

Nếu method không thể truyền exception vì contract của nó, cần khôi phục interrupt status sau khi đã xử lý việc cleanup:

```java
void runWorker() {
    try {
        runLoop();
    } catch (InterruptedException interrupted) {
        // Ghi nhận yêu cầu dừng hoặc hoàn tất cleanup cần thiết.
        Thread.currentThread().interrupt();
    } finally {
        closeResources();
    }
}
```

Trong ví dụ, cờ được khôi phục để tầng quản lý thread hoặc code tiếp theo có thể nhận biết yêu cầu dừng. Cleanup trong `finally` nên có contract rõ ràng; nếu cleanup cũng cần thao tác interruptible, hãy thiết kế riêng cách hoàn tất cleanup thay vì vô tình để interrupt làm nó bị bỏ qua.

### 4.1. Không nuốt interrupt

Mẫu sai:

```java
try {
    queue.take();
} catch (InterruptedException ignored) {
    // Tiếp tục như chưa có gì xảy ra.
}
```

Nếu exception bị bỏ qua, interrupt status đã bị xóa và task tiếp tục chạy. Thành phần gọi có thể tin rằng task đã dừng trong khi thực tế nó vẫn xử lý công việc.

Hai cách phổ biến:

- Truyền `InterruptedException` lên nếu chữ ký method cho phép.
- Nếu phải xử lý tại chỗ, hoàn tất cleanup cần thiết rồi gọi `Thread.currentThread().interrupt()` trước khi trả về hoặc kết thúc.

Không khôi phục cờ rồi tiếp tục gọi một API interruptible trong vòng lặp mà không xử lý trạng thái. API đó có thể lập tức ném exception lần nữa, khiến task quay vòng.

### 4.2. Không dùng catch rộng để che tín hiệu

Nếu catch `Exception` hoặc `Throwable` ở tầng task, cần bảo đảm `InterruptedException` không bị biến thành lỗi nghiệp vụ thông thường. Tách nhánh interruption trước, giữ nguyên semantics cancellation, rồi mới xử lý các exception còn lại.

## 5. Dừng tác vụ CPU-bound bằng kiểm tra interrupt

Tác vụ CPU-bound có thể không gọi API chờ nào. Khi đó, interrupt flag không tự làm vòng lặp kết thúc. Code phải kiểm tra cờ định kỳ:

```java
void calculate() {
    while (!Thread.currentThread().isInterrupted()) {
        processOneChunk();
    }
}
```

Mỗi chunk nên có thời lượng hữu hạn để task phản hồi cancellation trong thời gian hợp lý. Nếu một chunk chạy vài phút mà không kiểm tra, interrupt không thể khiến task dừng ngay.

Nếu cần truyền interruption qua chữ ký:

```java
void calculate() throws InterruptedException {
    while (true) {
        if (Thread.interrupted()) {
            throw new InterruptedException();
        }

        processOneChunk();
    }
}
```

Ở đây `Thread.interrupted()` tiêu thụ cờ và chuyển tín hiệu thành exception. Chọn một chính sách nhất quán; đừng vừa xóa cờ vừa mong tầng ngoài đọc lại cùng cờ mà không có exception hoặc trạng thái cancellation khác.

### 5.1. Kiểm tra ở ranh giới công việc

Không cần kiểm tra interrupt ở mọi phép toán nhỏ. Có thể kiểm tra sau mỗi batch, mỗi trang dữ liệu, mỗi chunk mã hóa hoặc trước khi bắt đầu một bước tốn thời gian.

Điều quan trọng là thời gian giữa hai điểm kiểm tra phải phù hợp với yêu cầu dừng của ứng dụng. Nếu có side effect, xác định điểm nào an toàn để dừng và dữ liệu nào cần commit/rollback.

### 5.2. Interrupt không rollback side effect

Nếu task đã gửi request tới dịch vụ ngoài hoặc ghi dữ liệu xuống database, interrupt không tự hoàn tác thao tác đó. Cancellation phải phối hợp với transaction, idempotency, timeout và giao thức nghiệp vụ ở tầng tương ứng.

## 6. Ví dụ worker chờ BlockingQueue và dừng bằng interrupt

Worker thường chờ việc trong `BlockingQueue.take()`. Khi bị interrupt, take ném exception; worker có thể kết thúc vòng lặp và cleanup:

```java
import java.util.concurrent.BlockingQueue;

final class QueueWorker implements Runnable {
    private final BlockingQueue<String> queue;

    QueueWorker(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                String item = queue.take();
                process(item);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            cleanup();
        }
    }

    private void process(String item) {
        // Xử lý một phần tử.
    }

    private void cleanup() {
        // Đóng tài nguyên do worker sở hữu.
    }
}
```

Worker có thể bị interrupt khi đang chờ queue rỗng hoặc khi đang ở một API interruptible trong `process`. Nếu process nuốt interruption, worker có thể không dừng theo mong muốn; mọi tầng xử lý phải tuân thủ cùng contract.

Nếu queue còn công việc chưa xử lý, cần quyết định rõ có để worker khác tiếp tục, đưa lại phần tử chưa xử lý hay bỏ công việc theo chính sách. Interrupt chỉ dừng thread, không tự quản lý backlog.

## 7. Kiểm thử trực tiếp một thread phản hồi interrupt

Một kiểm thử tốt cần chứng minh hai điều:

1. Worker đã đi vào giao thức chờ hoặc đã đăng ký sẵn sàng.
2. Sau khi gửi interrupt, worker quan sát tín hiệu và đi tới điểm kết thúc trong thời hạn.

Dùng `CountDownLatch` để đồng bộ kiểm thử thay vì dựa vào `Thread.sleep()`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class InterruptTest {
    static void verifyBlockingWorkerStops() throws InterruptedException {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicBoolean interruptionObserved = new AtomicBoolean();

        Thread worker = new Thread(() -> {
            started.countDown();

            try {
                new CountDownLatch(1).await();
            } catch (InterruptedException interrupted) {
                interruptionObserved.set(true);
                Thread.currentThread().interrupt();
            } finally {
                finished.countDown();
            }
        }, "interrupt-test-worker");

        worker.start();

        try {
            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Worker did not start");
            }

            worker.interrupt();

            if (!finished.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Worker did not finish after interrupt");
            }

            worker.join(1000);

            if (worker.isAlive()) {
                throw new AssertionError("Worker is still alive");
            }

            if (!interruptionObserved.get()) {
                throw new AssertionError("Worker did not observe interruption");
            }
        } finally {
            worker.interrupt();
            worker.join(1000);
        }
    }
}
```

Worker đợi trên latch có count bằng một nên sẽ không tự hoàn tất. Test gửi interrupt, xác nhận worker đi vào `finally` qua latch `finished`, rồi kiểm tra thread đã kết thúc.

Có một race nhỏ giữa `started.countDown()` và lúc worker thực sự gọi `await()`. Điều đó không làm test sai: nếu interrupt đến trước await, interrupt status đã được đặt và lần await tiếp theo vẫn nhận interruption. Test xác nhận contract phản hồi interrupt mà không phụ thuộc việc quan sát `Thread.State` tại một thời điểm mong manh.

## 8. Kiểm thử cancellation bằng Future.cancel(true)

Với task chạy trong executor, `Future.cancel(true)` yêu cầu hủy task và cho phép interrupt thread đang thực thi task. Kết quả cancel không phải bằng chứng task đã dừng.

Ví dụ:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

final class FutureCancellationTest {
    static void verifyCancellationStopsTask() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);

        Future<?> future = executor.submit(() -> {
            started.countDown();
            try {
                new CountDownLatch(1).await();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } finally {
                finished.countDown();
            }
        });

        try {
            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Task did not start");
            }

            if (!future.cancel(true)) {
                throw new AssertionError("Cancellation was not accepted");
            }

            if (!finished.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Task ignored cancellation");
            }
        } finally {
            executor.shutdownNow();

            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Executor did not terminate");
            }
        }
    }
}
```

Test dùng latch `started` để chắc chắn task đã chạy trước khi cancel. Latch `finished` xác nhận code task thực sự đi tới `finally`.

`future.isCancelled()` chỉ phản ánh trạng thái Future. Một task có thể bỏ qua interrupt và tiếp tục chạy dù Future đã được đánh dấu cancelled. Vì vậy, nếu cần xác nhận tài nguyên đã được giải phóng, hãy chờ tín hiệu completion riêng hoặc xác nhận executor đã terminate.

### 8.1. cancel(false) và cancel(true)

- `cancel(false)` yêu cầu hủy nhưng không yêu cầu interrupt thread đang chạy.
- `cancel(true)` cho phép interrupt thread đang thực thi task nếu executor biết thread đó.
- Nếu task chưa bắt đầu, Future có thể được hủy trước khi task chạy.
- Nếu task đang chạy và bỏ qua interrupt, nó có thể tiếp tục thực thi.

Không thiết kế test chỉ kiểm tra boolean trả về của cancel rồi kết luận task đã kết thúc.

## 9. Kiểm thử shutdown và shutdownNow của ExecutorService

`shutdown()` ngừng nhận task mới và cho các task đã submit tiếp tục hoàn tất. Nó không interrupt các task đang chạy.

`shutdownNow()` cố gắng dừng task đang chạy bằng cách gửi interrupt và trả về danh sách task chưa bắt đầu trong hàng đợi. Đây là nỗ lực best-effort; executor không thể ép một task không hợp tác phải dừng.

Mẫu shutdown có thời hạn:

```java
void stopExecutor(ExecutorService executor)
        throws InterruptedException {

    executor.shutdown();

    if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
        executor.shutdownNow();

        if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Executor did not terminate");
        }
    }
}
```

Cách làm này cho task một khoảng thời gian hoàn tất tự nhiên. Nếu quá hạn, yêu cầu dừng mạnh hơn bằng interrupt qua `shutdownNow`, rồi chờ thêm một khoảng thời gian hữu hạn.

Không gọi `awaitTermination` vô hạn trong test hoặc shutdown path nếu hệ thống có deadline. Cần ghi nhận executor chưa dừng và xác định task nào không phản hồi.

### 9.1. Shutdown không thay thế cleanup của task

Executor quản lý worker thread và lịch chạy task. Tài nguyên do task sở hữu như stream, socket, file hoặc transaction vẫn cần được đóng/hoàn tất trong `finally` hoặc cơ chế cleanup riêng.

Nếu task bị interrupt trong lúc xử lý, code cần dừng an toàn trước khi trả thread về pool.

## 10. Phân biệt interrupt thread chờ kết quả và interrupt task

Một lỗi phổ biến là nhầm lẫn giữa hai đối tượng:

```java
Future<Result> future = executor.submit(this::compute);

// Thread hiện tại chờ kết quả:
Result result = future.get();
```

Nếu thread gọi `get()` bị interrupt, chính thread chờ nhận `InterruptedException`. Task `compute` không tự động bị interrupt chỉ vì waiter ngừng chờ kết quả.

Muốn yêu cầu hủy computation, gọi:

```java
future.cancel(true);
```

Trong một ứng dụng, thread nhận request có thể bị interrupt trong khi task nền vẫn chạy. Hãy quyết định rõ cancellation có truyền từ request sang Future hay không; không mặc định rằng hủy việc chờ kết quả cũng hủy công việc phía sau.

### 10.1. CompletionStage và cancellation

Các abstraction bất đồng bộ như `CompletableFuture` có semantics riêng. Hủy một stage không phải lúc nào cũng tương đương interrupt thread thực thi một computation tùy ý. Cần xem executor và contract của stage; nếu cần cancellation vật lý của task, giữ handle phù hợp tới task/executor và thiết kế propagation rõ ràng.

## 11. Kiểm thử CPU-bound task

Task CPU-bound phải tự kiểm tra interrupt. Có thể kiểm thử bằng một latch báo task bắt đầu và một latch báo kết thúc:

```java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch finished = new CountDownLatch(1);

Thread worker = new Thread(() -> {
    started.countDown();
    try {
        while (!Thread.currentThread().isInterrupted()) {
            performBoundedCpuChunk();
        }
    } finally {
        finished.countDown();
    }
});

worker.start();

if (!started.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("Worker did not start");
}

worker.interrupt();

if (!finished.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("CPU task did not stop");
}
```

`performBoundedCpuChunk()` cần kết thúc trong khoảng thời gian hữu hạn. Nếu nó có thể chạy lâu hoặc gọi API block không interruptible, vòng lặp bên ngoài không đủ để bảo đảm phản hồi nhanh.

Không dùng một vòng lặp bận vô hạn chỉ để test interrupt; nó có thể chiếm CPU nếu test thất bại. Dùng deadline cho assertion và cleanup thread trong `finally`.

## 12. Thread.sleep không phải cơ chế đồng bộ kiểm thử

Không nên viết test:

```java
worker.start();
Thread.sleep(100);
worker.interrupt();
Thread.sleep(100);
assertFalse(worker.isAlive());
```

Thời gian sleep không chứng minh worker đã bắt đầu, đã vào vùng chờ hoặc đã hoàn tất cleanup. Test có thể pass trên máy nhanh và fail trên CI tải cao.

Dùng:

- `CountDownLatch` để báo started/finished.
- `CyclicBarrier` hoặc `Phaser` để đồng bộ nhiều thread cùng bắt đầu.
- Timeout hữu hạn cho mọi thao tác chờ trong test.
- `join(timeout)` và `awaitTermination(timeout, unit)` để xác nhận kết thúc.
- Một cờ atomic hoặc kết quả test để ghi nhận interruption đã được xử lý.

Không kiểm thử bằng cách đợi một khoảng thời gian rồi suy ra thread đang ở `WAITING` hoặc `TIMED_WAITING`. Trạng thái thread có thể thay đổi ngay sau khi quan sát và không chứng minh giao thức cancellation đúng.

## 13. Cleanup và tài nguyên khi bị interrupt

Task có thể bị interrupt ở bất kỳ điểm chờ interruptible nào. Vì vậy, tài nguyên cần được bảo vệ bằng `try/finally` hoặc try-with-resources:

```java
void processFile(Path path) throws IOException, InterruptedException {
    try (InputStream input = Files.newInputStream(path)) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException();
            }

            int value = input.read();
            if (value < 0) {
                break;
            }

            processByte(value);
        }
    }
}
```

Khi interruption được chuyển thành exception, try-with-resources đóng stream trước khi exception thoát ra. Tuy nhiên, interrupt không đảm bảo mọi API I/O đang block đều được giải phóng theo cùng cách; cần xem contract của channel/stream cụ thể.

### 13.1. Cleanup không nên vô tình nuốt tín hiệu

Nếu catch interruption để cleanup rồi trả về bình thường, caller có thể không biết task đã bị yêu cầu dừng. Có thể truyền exception lên hoặc khôi phục interrupt status sau cleanup.

Nếu cleanup có bước chờ interruptible, hãy quyết định liệu nó cần hoàn tất bất chấp interrupt hay có thể bị hủy. Không dùng một catch rỗng để làm test xanh trong khi tài nguyên chưa được giải phóng.

## 14. Interruption và lock

Không phải mọi cách lấy lock đều phản hồi interrupt:

```java
lock.lock(); // Chờ không interruptible theo contract Lock.
```

Nếu cần có thể hủy việc chờ:

```java
lock.lockInterruptibly();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Timed `tryLock(timeout, unit)` cũng có thể ném `InterruptedException`. Nếu acquisition không thành công, thread không sở hữu lock và không được gọi unlock.

Với monitor `synchronized`, không có overload acquire monitor interruptible. Nếu một thread đang chờ monitor, gọi interrupt không làm nó tự thoát khỏi việc chờ monitor như một thao tác interruptible.

Thiết kế cần cân nhắc lock contention, thứ tự lock và thời gian giữ lock; interrupt không phải giải pháp thay thế cho lock hierarchy hoặc critical section ngắn.

## 15. Những giới hạn của interruption

Interruption là tín hiệu hợp tác, nên có các giới hạn:

- Task có thể bỏ qua interrupt nếu không kiểm tra và không gọi API interruptible.
- Code native hoặc thư viện ngoài có thể không phản hồi interrupt theo cách ứng dụng mong muốn.
- Interrupt không rollback database transaction hoặc side effect đã gửi ra ngoài.
- Interrupt không tự đóng mọi resource; cleanup phải được lập trình.
- `Future.cancel(true)` không chứng minh task đã kết thúc.
- `shutdownNow()` không bảo đảm mọi task dừng.
- Interrupt gửi tới thread đã kết thúc hoặc chưa sống không phải tín hiệu lưu trữ cho lần start sau.

Nếu một tác vụ phải dừng theo deadline, thiết kế cả timeout cho I/O, cancellation token hoặc API riêng của thư viện, và bước xác nhận hoàn tất. Không dựa vào interrupt đơn độc để cưỡng bức dừng một tác vụ không hợp tác.

## 16. Những lỗi kiểm thử thường gặp

| Lỗi | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| Gọi interrupt rồi khẳng định thread đã chết | Interrupt chỉ gửi yêu cầu | Chờ finished latch hoặc join với timeout |
| Chỉ kiểm tra `Future.isCancelled()` | Future có thể cancelled trong khi task vẫn chạy | Chờ task cleanup/completion riêng |
| Nuốt `InterruptedException` | Cờ bị xóa và task tiếp tục | Propagate hoặc restore interrupt |
| Dùng `Thread.interrupted()` để polling mà không chủ ý xóa | Làm mất tín hiệu trước tầng gọi | Dùng `isInterrupted()` nếu chỉ kiểm tra |
| Dùng sleep để đoán thời điểm task bắt đầu | Race và phụ thuộc scheduler | Handshake bằng latch/barrier |
| Cho rằng mọi I/O dừng khi interrupt | Contract I/O khác nhau | Đọc contract và dùng timeout/close phù hợp |
| Cho rằng `shutdownNow()` ép task dừng | Đây là best-effort interrupt | Task phải hợp tác và executor cần được await |
| Cleanup nằm ngoài finally | Exception/interruption bỏ qua cleanup | try/finally hoặc try-with-resources |
| Khôi phục interrupt rồi tiếp tục vòng lặp như bình thường | API interruptible có thể ném lặp lại | Dừng, truyền exception hoặc chuyển trạng thái |
| Chỉ test task đang block | Bỏ sót CPU-bound task không polling | Test cả blocking và CPU-bound |
| Dựa vào `Thread.State` tại một thời điểm | Trạng thái không ổn định và không chứng minh contract | Dùng tín hiệu đồng bộ tường minh |
| Dùng timeout vô hạn trong test | Test có thể treo CI | Đặt timeout hữu hạn và cleanup trong finally |

## 17. Checklist kiểm thử dừng tác vụ

1. Task có định nghĩa rõ điểm nhận cancellation không?
2. Blocking operation có interruptible không?
3. CPU-bound loop có kiểm tra interrupt định kỳ không?
4. `InterruptedException` được truyền lên hoặc khôi phục status đúng cách không?
5. Có phân biệt `isInterrupted()` với `Thread.interrupted()` không?
6. Mọi tài nguyên có được đóng trong finally/try-with-resources không?
7. Side effect có điểm commit/rollback rõ ràng không?
8. Test có latch báo started và finished không?
9. Test có timeout hữu hạn cho latch, join và executor termination không?
10. Test có xác nhận task thực sự kết thúc sau cancel(true) không?
11. Có phân biệt interrupt waiter với cancel task không?
12. Có test cả blocking task, CPU-bound task và task cleanup khi exception không?
13. Có kiểm thử shutdown và shutdownNow của executor không?
14. Có tránh sleep và polling Thread.State để đồng bộ test không?
15. Có ghi nhận task không phản hồi interrupt thay vì giả định nó đã dừng không?

## 18. Tài liệu tham khảo

- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt, interrupt status, isInterrupted và interrupted.
- [Java SE 25 API — InterruptedException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InterruptedException.html): contract của exception khi thao tác bị interrupt.
- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown, shutdownNow và awaitTermination.
- [Java SE 25 API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): cancel, isCancelled, isDone và get.
- [Java SE 25 API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): phối hợp started/finished trong kiểm thử.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): thao tác chờ interruptible của queue.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): khác biệt giữa lock và lockInterruptibly.

**Ghi nhớ:** Interrupt là yêu cầu dừng hợp tác. Task phải kiểm tra trạng thái hoặc dùng API interruptible, cleanup tài nguyên và kết thúc theo contract. Test nên dùng latch để xác nhận task đã bắt đầu và thực sự hoàn tất sau interrupt/cancel; boolean trả về từ `cancel(true)` hoặc lời gọi `interrupt()` không phải bằng chứng task đã dừng.
