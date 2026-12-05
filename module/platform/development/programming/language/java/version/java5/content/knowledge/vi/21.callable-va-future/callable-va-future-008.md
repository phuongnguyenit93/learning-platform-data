# Giới hạn dừng tác vụ bằng yêu cầu ngắt

## 1. Bài toán: vì sao không thể dừng task tùy ý một cách an toàn?

Trong ứng dụng Java, một tác vụ có thể đang chạy trong thread riêng hoặc worker do `ExecutorService` quản lý. Khi người dùng hủy yêu cầu, hết thời hạn xử lý hoặc hệ thống bắt đầu shutdown, ứng dụng cần yêu cầu tác vụ dừng.

Một hiểu lầm thường gặp là nghĩ rằng gọi `Future.cancel(true)` sẽ lập tức kết thúc mã đang chạy. Thực tế, **interrupt là tín hiệu yêu cầu thread hợp tác dừng**. JVM không cưỡng bức kết thúc một tác vụ Java tùy ý chỉ vì một thread khác gọi `interrupt()`.

Cơ chế này được gọi là **cooperative cancellation**:

1. Một thành phần gửi yêu cầu ngắt tới thread đang thực thi.
2. Thread đích nhận tín hiệu qua interrupt status hoặc một thao tác blocking có thể bị ngắt.
3. Mã tác vụ kiểm tra tín hiệu, thoát khỏi vòng xử lý ở điểm an toàn và dọn dẹp tài nguyên.
4. Thành phần điều phối chờ xác nhận tác vụ thực sự kết thúc nếu nghiệp vụ cần biết thời điểm hoàn tất.

Java 5 đưa vào `Callable`, `Future` và các API executor, cung cấp cách quản lý task và yêu cầu hủy có kiểm soát. Nguyên tắc interrupt vẫn là nền tảng trong Java hiện đại.

Sau bài học, bạn có thể:

- Phân biệt trạng thái Future bị hủy với thread thực thi đã kết thúc.
- Hiểu `cancel(true)` và `cancel(false)`.
- Xử lý đúng `InterruptedException` và interrupt status.
- Viết task kiểm tra yêu cầu hủy tại những điểm an toàn.
- Nhận diện các API blocking có thể phản hồi interrupt.
- Phân biệt hủy một task, shutdown executor và timeout chờ kết quả.
- Tránh nuốt tín hiệu interrupt hoặc dùng cơ chế dừng thread không an toàn.

## 2. Interrupt là tín hiệu, không phải lệnh cưỡng bức dừng

Một thread có trạng thái interrupt. Thread khác có thể gọi:

```java
Thread worker = ...;
worker.interrupt();
```

Lời gọi này **yêu cầu ngắt** thread đích. Nó không trực tiếp kết thúc thread và cũng không tự rollback các thay đổi mà task đã thực hiện.

Nếu thread đang chạy mã tính toán thông thường, interrupt thường chỉ đặt interrupt status. Task cần chủ động kiểm tra:

```java
while (!Thread.currentThread().isInterrupted()) {
    doOneUnitOfWork();
}
```

Khi nhận thấy tín hiệu, task nên dừng ở ranh giới an toàn, giải phóng tài nguyên và trả quyền điều khiển.

Nếu thread đang chờ trong một thao tác interruptible như `Thread.sleep()` hoặc `BlockingQueue.take()`, thao tác có thể ném `InterruptedException` để báo rằng việc chờ đã bị ngắt.

### 2.1. Interrupt status và hai phương thức kiểm tra

Java cung cấp hai cách kiểm tra thường gặp:

| API | Ý nghĩa | Có xóa interrupt status? |
| --- | --- | --- |
| `Thread.currentThread().isInterrupted()` | Kiểm tra trạng thái của thread hiện tại | Không |
| `Thread.interrupted()` | Kiểm tra trạng thái của thread hiện tại | Có, đọc xong sẽ xóa trạng thái |

Ví dụ:

```java
Thread.currentThread().interrupt();

System.out.println(Thread.currentThread().isInterrupted()); // true
System.out.println(Thread.interrupted());                   // true
System.out.println(Thread.currentThread().isInterrupted()); // false
```

`Thread.interrupted()` là phương thức static kiểm tra **thread hiện tại**, đồng thời xóa trạng thái. Nếu chỉ muốn biết task có nên dừng không, `isInterrupted()` thường phù hợp hơn vì nó không tiêu thụ tín hiệu.

Không gọi `Thread.interrupted()` tùy tiện trong một thư viện hoặc vòng lặp nếu bạn không có chủ đích xử lý tín hiệu. Việc xóa cờ có thể khiến tầng gọi phía trên không còn biết task đã được yêu cầu dừng.

### 2.2. Khi nào interrupt status bị xóa?

Một số thao tác blocking có thể ném `InterruptedException` khi nhận interrupt. Khi exception được ném, interrupt status của thread thường được **xóa** theo hợp đồng của những API này.

Ví dụ:

```java
try {
    Thread.sleep(10_000);
} catch (InterruptedException interrupted) {
    System.out.println(Thread.currentThread().isInterrupted()); // false
}
```

Vì vậy, nếu bắt exception rồi không truyền tiếp, không kết thúc task hoặc không khôi phục interrupt status, tín hiệu ngắt có thể bị mất.

Đây là một trong những nguyên nhân phổ biến khiến ứng dụng không shutdown đúng hạn.

## 3. Future.cancel(true) và cancel(false)

`Future<V>` biểu diễn kết quả tương lai của một task. Phương thức:

```java
boolean cancel(boolean mayInterruptIfRunning);
```

yêu cầu hủy task và nhận tham số cho biết có được phép **thử interrupt thread đang chạy task** hay không.

| Cách gọi | Task chưa bắt đầu | Task đang chạy | Future |
| --- | --- | --- | --- |
| `cancel(false)` | Nếu hủy thành công, task không được bắt đầu | Không yêu cầu interrupt thread; mã đang chạy có thể tiếp tục | Có thể chuyển sang trạng thái cancelled |
| `cancel(true)` | Nếu hủy thành công, task không được bắt đầu | Executor/Future cố gắng interrupt thread đang chạy task | Có thể chuyển sang trạng thái cancelled |

Những điểm phải nhớ:

- `true` có nghĩa là **cho phép thử interrupt**, không phải bảo đảm task sẽ dừng.
- `false` không yêu cầu interrupt thread đang chạy.
- Khi hủy thành công, `isCancelled()` trả `true` và `get()` ném `CancellationException`.
- Future có thể báo đã hoàn tất theo trạng thái API trong khi mã task vẫn đang chạy cleanup nếu task không phản hồi interrupt ngay.
- Nếu task đã hoàn thành hoặc không thể hủy theo trạng thái hiện tại, `cancel` có thể trả `false`.

### 3.1. Trạng thái Future không đồng nhất với vòng đời thread

Ví dụ task bỏ qua interrupt:

```java
Callable<Void> task = () -> {
    long end = System.nanoTime() + 5_000_000_000L;

    while (System.nanoTime() < end) {
        // Tính toán và cố tình không kiểm tra interrupt.
    }
    return null;
};

Future<Void> future = executor.submit(task);
future.cancel(true);
```

Future có thể chuyển sang trạng thái cancelled, nhưng vòng tính toán không có điểm kiểm tra interrupt vẫn có thể tiếp tục chạy cho đến khi kết thúc tự nhiên.

Do đó:

```text
future.isCancelled() == true
không chứng minh thread đã ngừng chạy.
```

Nếu nghiệp vụ cần biết cleanup đã xong hoặc tài nguyên đã được giải phóng, hãy dùng một tín hiệu hoàn tất riêng như `CountDownLatch`, trạng thái task hoặc một giao thức shutdown được thiết kế rõ ràng.

## 4. Xử lý InterruptedException đúng cách

`InterruptedException` thường xuất hiện khi một thread đang chờ trong API interruptible. Cách xử lý phụ thuộc vào trách nhiệm của method.

### 4.1. Có thể truyền exception lên tầng gọi

Nếu method đã khai báo `throws InterruptedException`, cách đơn giản thường là để exception truyền lên:

```java
void waitForWork() throws InterruptedException {
    queue.take();
}
```

Caller chịu trách nhiệm quyết định dừng, cleanup hoặc truyền tiếp. Khi truyền nguyên exception lên, không cần gọi `interrupt()` lần nữa chỉ để khôi phục cờ; API đã dùng exception như tín hiệu điều khiển.

### 4.2. Không thể truyền checked exception: khôi phục interrupt status

`Runnable.run()` không khai báo `throws InterruptedException`. Nếu một Runnable bắt exception và không thể truyền lên theo chữ ký, thông lệ là khôi phục interrupt status rồi kết thúc hoặc chuyển tín hiệu theo hợp đồng riêng.

```java
Runnable task = () -> {
    try {
        performBlockingWork();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }
};
```

Lời gọi `Thread.currentThread().interrupt()` đặt lại tín hiệu sau khi thao tác blocking đã xóa nó. Tầng điều phối hoặc code bao ngoài có thể nhận biết thread đang bị ngắt.

Không nên bắt rồi chỉ ghi log:

```java
try {
    queue.take();
} catch (InterruptedException ignored) {
    // Sai: nuốt tín hiệu, task tiếp tục như bình thường.
}
```

### 4.3. Cleanup rồi truyền tiếp

Nếu task sở hữu tài nguyên, hãy dọn dẹp trong `finally` và truyền exception:

```java
Callable<Integer> task = () -> {
    Resource resource = openResource();

    try {
        return process(resource);
    } finally {
        resource.close();
    }
};
```

Nếu `process` gọi API ném `InterruptedException`, khối `finally` vẫn chạy khi stack unwind. Phương thức `call()` của `Callable` có thể khai báo `throws Exception`, nên exception có thể đi qua `FutureTask` và được quan sát qua `Future.get()` nếu Future chưa bị hủy trước đó.

Trong thực tế, cleanup cũng có thể thất bại hoặc bị interrupt. Hãy định nghĩa rõ lỗi chính, lỗi cleanup và chính sách giải phóng tài nguyên; không để cleanup vô tình nuốt tín hiệu dừng.

## 5. Viết task hợp tác dừng tại điểm an toàn

Một task dài nên chia thành những đơn vị công việc có thể kiểm tra cancellation. Không nhất thiết phải kiểm tra sau từng lệnh; chọn điểm mà trạng thái đã nhất quán và tài nguyên có thể được giải phóng.

Ví dụ xử lý batch:

```java
final class ImportTask implements Callable<Integer> {
    private final List<Record> records;

    ImportTask(List<Record> records) {
        this.records = records;
    }

    @Override
    public Integer call() throws InterruptedException {
        int imported = 0;

        for (Record record : records) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Import cancelled");
            }

            validate(record);
            persist(record);
            imported++;
        }

        return imported;
    }
}
```

Ở đây mỗi record là một ranh giới kiểm tra. Nếu interrupt xuất hiện sau khi đã bắt đầu ghi một record, task hoàn thành phần cập nhật đang diễn ra rồi kiểm tra trước record tiếp theo.

Tuy nhiên, nếu `persist(record)` có side effect không thể rollback, cần thêm transaction/idempotency hoặc trạng thái tiến độ. Interrupt không tự hoàn tác những record đã lưu.

### 5.1. Kiểm tra trước và sau thao tác dài

Với tác vụ có một số bước chờ:

```java
void processBatch() throws InterruptedException {
    checkInterrupted();

    loadInput();

    checkInterrupted();

    transformData();

    checkInterrupted();

    writeOutput();
}

private static void checkInterrupted() throws InterruptedException {
    if (Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Cancellation requested");
    }
}
```

Kiểm tra sau mỗi bước giúp task phản hồi nhanh hơn. Nhưng cần đặt kiểm tra tại **ranh giới nhất quán**: ví dụ không bỏ dở giữa một cập nhật nhiều bước nếu chưa có transaction hoặc cơ chế phục hồi.

### 5.2. Vòng lặp tính toán không blocking

Nếu task chỉ tính toán CPU, không gọi API blocking, nó phải tự kiểm tra:

```java
long calculate(long limit) throws InterruptedException {
    long result = 0;

    for (long i = 0; i < limit; i++) {
        if ((i & 0x3FFF) == 0
                && Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Calculation cancelled");
        }

        result += i;
    }

    return result;
}
```

Kiểm tra theo từng nhóm bước giúp giảm overhead trong vòng lặp nóng. Chu kỳ kiểm tra cần được chọn theo yêu cầu latency và chi phí tính toán.

## 6. Các API interruptible thường gặp

Nhiều API chuẩn có thể phản hồi interrupt bằng `InterruptedException` hoặc cơ chế tương ứng:

| API | Hành vi khi bị interrupt |
| --- | --- |
| `Thread.sleep(...)` | Ném `InterruptedException` |
| `Object.wait(...)` | Ném `InterruptedException` |
| `Thread.join(...)` | Ném `InterruptedException` |
| `BlockingQueue.take()/put()` | Ném `InterruptedException` khi phải chờ |
| `CountDownLatch.await()` | Ném `InterruptedException` khi chờ |
| `Semaphore.acquire()` | Ném `InterruptedException` khi chờ permit |
| `ReentrantLock.lockInterruptibly()` | Cho phép từ bỏ việc chờ lock khi bị interrupt |
| `Condition.await()` | Ném `InterruptedException` khi chờ |
| `Future.get()` | Thread đang chờ kết quả có thể bị interrupt |
| `ExecutorService.awaitTermination()` | Thread chờ executor kết thúc có thể bị interrupt |

Không phải mọi method đều có biến thể interruptible. Ví dụ `ReentrantLock.lock()` không cung cấp cùng hợp đồng chờ có thể ngắt như `lockInterruptibly()`.

Ví dụ:

```java
Lock lock = new ReentrantLock();

try {
    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
}
```

Nếu method có thể truyền exception lên, hãy cân nhắc khai báo `throws InterruptedException` thay vì khôi phục status ngay tại đây. Ví dụ trên minh họa trường hợp tầng hiện tại phải giữ chữ ký không checked exception.

### 6.1. LockSupport.park có hành vi khác

`LockSupport.park()` có thể trở về khi thread bị interrupt, nhưng nó **không xóa interrupt status** theo cách của các API ném `InterruptedException`. Nó cũng có thể trở về vì những lý do khác, nên caller cần kiểm tra điều kiện và trạng thái thread.

Không dùng `park()` như một cách thay thế trực tiếp cho `sleep()` nếu bạn chưa hiểu quy tắc permit, spurious return và interrupt status.

### 6.2. I/O không phải lúc nào cũng dừng chỉ bằng interrupt

Không thể giả định mọi thao tác I/O đều phản hồi interrupt giống `Thread.sleep()`. Hành vi phụ thuộc API và loại tài nguyên.

Với các kênh triển khai `InterruptibleChannel` trong Java NIO, interrupt trong lúc thread bị block có thể đóng channel và ném `ClosedByInterruptException`, đồng thời đặt interrupt status. Một số API I/O khác có thể cần timeout hoặc đóng resource từ thread quản lý.

Thiết kế thực tế nên:

- Dùng timeout cho network/database operation khi API hỗ trợ.
- Giữ handle tài nguyên để thành phần quản lý có thể đóng khi cần.
- Đọc hợp đồng interrupt của đúng API đang sử dụng.
- Không giả định một lời gọi `interrupt()` sẽ đánh thức mọi loại I/O blocking.
- Đảm bảo việc đóng resource an toàn khi task đang sử dụng.

## 7. Ví dụ hoàn chỉnh: hủy Callable bằng Future.cancel(true)

Ví dụ sau mô phỏng một tác vụ nhập dữ liệu. Task chờ giữa các bước bằng `sleep()`, nên phản hồi interrupt qua `InterruptedException`. Nó có `finally` để thông báo cleanup đã chạy.

Lưu trong `CallableCancellationDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class CallableCancellationDemo {

    static final class ImportTask implements Callable<Integer> {
        private final CountDownLatch cleanupDone;

        ImportTask(CountDownLatch cleanupDone) {
            this.cleanupDone = cleanupDone;
        }

        @Override
        public Integer call() throws InterruptedException {
            int imported = 0;

            try {
                while (imported < 100) {
                    if (Thread.currentThread().isInterrupted()) {
                        throw new InterruptedException("Cancellation requested");
                    }

                    // Đại diện cho một bước xử lý có thể chờ.
                    TimeUnit.MILLISECONDS.sleep(100);
                    imported++;

                    System.out.println("Imported row " + imported);
                }

                return imported;
            } finally {
                // Đóng tài nguyên/ghi nhận trạng thái dừng trong ứng dụng thật.
                System.out.println("Task cleanup completed");
                cleanupDone.countDown();
            }
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch cleanupDone = new CountDownLatch(1);
        Future<Integer> future =
                executor.submit(new ImportTask(cleanupDone));

        try {
            TimeUnit.MILLISECONDS.sleep(350);

            boolean accepted = future.cancel(true);
            System.out.println("Cancellation accepted: " + accepted);

            try {
                Integer result = future.get();
                System.out.println("Result: " + result);
            } catch (CancellationException cancelled) {
                System.out.println("Future is cancelled");
            }

            // Future có thể đã cancelled trước khi finally của task hoàn tất.
            if (!cleanupDone.await(2, TimeUnit.SECONDS)) {
                System.out.println("Cleanup did not finish in time");
            }
        } catch (InterruptedException interrupted) {
            future.cancel(true);
            Thread.currentThread().interrupt();
        } finally {
            executor.shutdown();

            try {
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Biên dịch và chạy:

```text
javac CallableCancellationDemo.java
java CallableCancellationDemo
```

Đầu ra minh họa:

```text
Imported row 1
Imported row 2
Imported row 3
Cancellation accepted: true
Future is cancelled
Task cleanup completed
```

Số dòng đã nhập trước khi hủy có thể khác nhau tùy lịch chạy. Điểm cần quan sát:

1. Main gửi task qua `submit()` và nhận một `Future<Integer>`.
2. `cancel(true)` yêu cầu hủy và cho phép interrupt worker.
3. Worker đang sleep nhận interrupt, `sleep` ném `InterruptedException`.
4. Khối `finally` chạy để cleanup.
5. `Future.get()` ném `CancellationException` vì Future đã bị hủy.
6. `CountDownLatch` cho ví dụ một tín hiệu riêng để chờ cleanup kết thúc.

`Future.get()` báo trạng thái Future, còn latch báo một mốc cleanup của task. Hai mốc này có thể xảy ra ở thời điểm khác nhau.

Ví dụ dùng latch chỉ để minh họa. Trong ứng dụng thật, cần định nghĩa trạng thái hoàn tất, timeout cleanup và hành động khi cleanup không hoàn thành.

## 8. Timeout không tự hủy task

Một lỗi thiết kế phổ biến là nghĩ rằng gọi `future.get(timeout, unit)` sẽ tự dừng task khi hết thời gian.

Không đúng. `get(timeout, unit)` chỉ giới hạn **thời gian thread gọi chờ kết quả**. Khi hết hạn, nó ném `TimeoutException`; task có thể tiếp tục chạy.

Ví dụ:

```java
Future<Result> future = executor.submit(task);

try {
    Result result = future.get(2, TimeUnit.SECONDS);
    use(result);
} catch (TimeoutException timeout) {
    // Chỉ hết thời gian chờ; task chưa tự động bị hủy.
    future.cancel(true); // Nếu chính sách yêu cầu dừng task.
}
```

Phân biệt:

| API/tình huống | Ý nghĩa |
| --- | --- |
| `get(timeout, unit)` hết hạn | Ngừng chờ và ném `TimeoutException` |
| `cancel(true)` | Yêu cầu hủy; có thể interrupt thread chạy task |
| `cancel(false)` | Yêu cầu hủy mà không interrupt task đang chạy |
| `shutdown()` | Ngừng nhận task mới; cho task đã nhận tiếp tục |
| `shutdownNow()` | Nỗ lực interrupt worker và trả về task chưa bắt đầu |

Timeout và cancellation là hai chính sách riêng. Khi hết deadline, ứng dụng phải quyết định có hủy task, tiếp tục chạy nền, retry hay ghi nhận trạng thái quá hạn.

## 9. Shutdown executor và hủy một Future

`Future.cancel(true)` nhắm vào một task cụ thể. `ExecutorService.shutdownNow()` tác động đến executor và các worker do nó quản lý.

### 9.1. shutdown()

`shutdown()`:

- Ngừng nhận task mới.
- Cho các task đã được nhận tiếp tục chạy.
- Không tự gửi interrupt để dừng task đang chạy.
- Executor chỉ chuyển sang terminated sau khi các task liên quan kết thúc.

### 9.2. shutdownNow()

`shutdownNow()`:

- Nỗ lực dừng task đang chạy bằng cách interrupt worker.
- Ngăn task đang chờ bắt đầu chạy và trả về danh sách task chưa bắt đầu.
- Là một yêu cầu **best effort**; task bỏ qua interrupt có thể tiếp tục.
- Không tự rollback các side effect đã thực hiện.

Ví dụ shutdown có thời hạn:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> notStarted = executor.shutdownNow();
        System.out.println("Not started: " + notStarted.size());
    }
} catch (InterruptedException interrupted) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

Nếu thread đang gọi `awaitTermination()` bị interrupt, nó cần xử lý tín hiệu đó như một yêu cầu dừng hoặc truyền lên tầng gọi. Khôi phục interrupt status là cần thiết nếu method hiện tại không thể truyền checked exception.

**Không dùng `shutdownNow()` như bảo đảm mọi task đã dừng.** Hãy chờ termination, quan sát task còn chạy và có chính sách phục hồi cho công việc chưa hoàn thành.

## 10. Các tình huống cần thiết kế riêng

### 10.1. Task không phản hồi interrupt

Nếu task đang:

- Vòng lặp tính toán không kiểm tra interrupt.
- Chờ trong một API không hỗ trợ interrupt.
- Bị kẹt trong native call hoặc thư viện bên ngoài không có cơ chế timeout/close.
- Bắt `InterruptedException` rồi tiếp tục làm việc.

thì yêu cầu hủy có thể không đưa task về trạng thái kết thúc trong thời hạn mong muốn.

Cách xử lý là thiết kế điểm kiểm tra, timeout, đóng tài nguyên hoặc API có khả năng hủy phù hợp. Không có một lệnh Java an toàn để cưỡng bức dừng mọi đoạn mã tùy ý.

### 10.2. Task có side effect

Interrupt có thể đến sau khi task đã:

- Ghi một phần dữ liệu.
- Gửi request đến dịch vụ khác.
- Trừ tiền hoặc tạo giao dịch.
- Cập nhật một số record nhưng chưa hoàn tất batch.

Dừng thread không tự undo những hành động này. Cần transaction, idempotency key, checkpoint, trạng thái tiến độ hoặc một quy trình bù trừ theo nghiệp vụ.

Một thiết kế tốt chọn ranh giới hủy ở nơi dữ liệu có thể giữ nhất quán. Nếu thao tác đang nằm trong transaction, hãy để transaction rollback theo hợp đồng khi exception thoát ra; đừng giả định mọi thư viện tự rollback chỉ vì thread bị interrupt.

### 10.3. Task con và cancellation propagation

Một task có thể khởi chạy nhiều task con. Hủy Future của task cha không tự động bảo đảm mọi công việc đã tách ra đều dừng.

Nếu task cha sở hữu Future của các task con, nó cần định nghĩa chính sách hủy và truyền tín hiệu tới chúng:

```java
for (Future<?> child : children) {
    child.cancel(true);
}
```

Đừng bỏ quên tài nguyên hoặc task con khi task cha thoát. Với nhiều nhánh công việc, có thể cân nhắc API điều phối cấp cao phù hợp với JDK mục tiêu, nhưng vẫn phải hiểu hợp đồng cancellation của từng task và thư viện.

## 11. Những lỗi thường gặp và cách khắc phục

| Cách làm sai | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Nghĩ `cancel(true)` cưỡng bức kết thúc thread | Task bỏ qua interrupt vẫn chạy | Thiết kế task hợp tác dừng |
| Bắt `InterruptedException` rồi bỏ qua | Mất tín hiệu dừng | Truyền exception, kết thúc hoặc khôi phục status |
| Dùng `Thread.interrupted()` để kiểm tra mà không biết nó xóa cờ | Tầng khác không nhận được tín hiệu | Dùng `isInterrupted()` khi chỉ cần kiểm tra |
| Dùng `get(timeout)` rồi nghĩ task đã dừng | Chỉ thread chờ bị timeout | Gọi `cancel` nếu chính sách yêu cầu |
| Nghĩ `Future.isDone()` chứng minh cleanup xong | Future có thể cancelled trước khi task cleanup hoàn tất | Dùng tín hiệu hoàn tất cleanup riêng nếu cần |
| Dùng `shutdown()` để interrupt task đang chạy | Task vẫn tiếp tục | `shutdownNow()` chỉ là nỗ lực interrupt; quản lý cancellation rõ |
| Gọi `shutdownNow()` rồi giả định đã dừng toàn bộ | Task không hợp tác có thể tiếp tục | Chờ termination và theo dõi worker/task |
| Kiểm tra interrupt giữa transaction chưa nhất quán | Dữ liệu có thể ở trạng thái dở dang | Chọn cancellation point và transaction boundary |
| Gửi interrupt nhưng không có timeout cho I/O không interruptible | Task có thể mắc kẹt | Dùng timeout/close hoặc API I/O có hợp đồng interrupt |
| Dùng Thread.stop để dừng nhanh | Có thể phá vỡ invariant và để dữ liệu không nhất quán | Dùng cooperative cancellation |
| Tự interrupt thread pool worker theo tên | Có thể ngắt nhầm task hoặc làm nhiễu worker tái sử dụng | Hủy Future sở hữu task hoặc shutdown executor |

## 12. Không sử dụng cơ chế dừng thread cưỡng bức đã lỗi thời

`Thread.stop()` là API không an toàn và đã bị deprecated từ lâu. Nó có thể làm thread dừng ở giữa một thao tác cập nhật, giải phóng monitor khi object đang ở trạng thái không nhất quán và khiến các thread khác quan sát dữ liệu bị hỏng.

Các API dừng/treo thread cưỡng bức cũ không phải giải pháp cho cancellation hiện đại. Không dùng chúng để thay thế interrupt, timeout, resource close hoặc transaction.

Mô hình hiện đại là:

1. Chủ sở hữu task phát yêu cầu hủy.
2. Task nhận tín hiệu tại điểm có thể dừng.
3. Task cleanup và kết thúc.
4. Chủ sở hữu quan sát kết quả hoặc trạng thái termination.
5. Nếu không dừng trong deadline, hệ thống áp dụng chính sách vận hành đã định nghĩa.

## 13. Bài tập tự đánh giá

### Bài 1. cancel(true) có chắc dừng không?

Một Callable chạy vòng lặp CPU 10 phút nhưng không kiểm tra interrupt. Main gọi `future.cancel(true)`. Có thể kết luận worker đã dừng không?

**Đáp án:** Không. Future có thể chuyển sang trạng thái cancelled, nhưng mã vòng lặp không kiểm tra interrupt vẫn có thể tiếp tục chạy. Cần thêm điểm kiểm tra hoặc cơ chế dừng phù hợp.

### Bài 2. Vì sao cần khôi phục interrupt status?

Một Runnable gọi `queue.take()`, bắt `InterruptedException` rồi tiếp tục vòng lặp. Rủi ro là gì?

**Đáp án:** Thao tác blocking đã xóa interrupt status khi ném exception. Nếu Runnable nuốt exception, nó bỏ qua yêu cầu dừng. Nên kết thúc task hoặc khôi phục status bằng `Thread.currentThread().interrupt()` rồi trả quyền điều khiển.

### Bài 3. cancel(false) và cancel(true)

Một task đang chạy. Gọi `cancel(false)` khác `cancel(true)` ở điểm nào?

**Đáp án:** Cả hai có thể hủy Future nếu hủy thành công; `cancel(false)` không yêu cầu interrupt thread đang chạy, còn `cancel(true)` cho phép thử interrupt thread đó. Không cách nào bảo đảm task dừng nếu mã không hợp tác.

### Bài 4. get(timeout) có hủy task không?

Main gọi `future.get(1, SECONDS)` và nhận `TimeoutException`. Task có tự dừng không?

**Đáp án:** Không. Chỉ thao tác chờ của caller hết thời gian. Nếu muốn hủy task, phải gọi `future.cancel(true)` hoặc áp dụng chính sách cancellation khác.

### Bài 5. Future cancelled nhưng cleanup chưa xong

`future.cancel(true)` trả về true và `future.get()` ném `CancellationException`. Vì sao tài nguyên vẫn có thể đang được giải phóng?

**Đáp án:** Future phản ánh trạng thái cancellation của computation theo API, nhưng task có thể còn chạy phần cleanup sau khi nhận interrupt. Nếu cần biết cleanup hoàn tất, cần một tín hiệu/lifecycle riêng.

### Bài 6. shutdown hay shutdownNow?

Khi ứng dụng bắt đầu dừng bình thường và muốn cho các task đang chạy hoàn thành trong 10 giây, nên bắt đầu bằng API nào?

**Đáp án:** Gọi `shutdown()` để ngừng nhận task mới và chờ `awaitTermination(10, ...)`. Nếu hết thời hạn mà chưa kết thúc, có thể gọi `shutdownNow()` để nỗ lực interrupt worker; vẫn phải xử lý task không phản hồi.

## 14. Checklist thiết kế cancellation

Trước khi phát hành task chạy lâu:

1. Task có những điểm kiểm tra interrupt nào?
2. Những API blocking đang dùng có hỗ trợ interrupt không?
3. Nếu bị interrupt, task có giải phóng resource trong `finally` không?
4. `InterruptedException` được truyền tiếp, kết thúc hay khôi phục status đúng cách?
5. Có chỗ nào gọi `Thread.interrupted()` rồi vô tình xóa tín hiệu không?
6. Future có được giữ bởi thành phần sở hữu task để gọi `cancel` không?
7. Task có thể đang thực hiện side effect dở dang không? Transaction/idempotency/checkpoint được thiết kế thế nào?
8. Timeout chờ kết quả có được phân biệt với yêu cầu hủy task không?
9. Shutdown executor có thời hạn và đường xử lý task chưa bắt đầu không?
10. Có tín hiệu riêng để xác nhận cleanup/termination nếu nghiệp vụ cần không?
11. Các task con có được nhận cancellation khi task cha bị hủy không?
12. Có kiểm thử task đang blocking, task CPU-bound, task bỏ qua interrupt và task đang cleanup không?

## 15. Tài liệu tham khảo

- [Java SE 25 API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status, `interrupt()`, `isInterrupted()` và `interrupted()`.
- [Java SE 25 API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): hợp đồng `cancel(boolean)`, `isCancelled()` và `get()`.
- [Java SE 25 API — `Callable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): task trả kết quả và có thể ném exception.
- [Java SE 25 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, `awaitTermination` và lifecycle executor.
- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): các thao tác chờ có thể bị interrupt.
- [Java SE 25 API — `InterruptibleChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/InterruptibleChannel.html): hành vi khi thread bị interrupt trong lúc chờ I/O trên interruptible channel.
- [Java Language Specification `17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): mô hình bộ nhớ và ngữ nghĩa đồng bộ của Java.

**Ghi nhớ:** Interrupt là một **yêu cầu hợp tác dừng**, không phải lệnh cưỡng bức kết thúc thread. `Future.cancel(true)` có thể gửi tín hiệu interrupt tới worker, nhưng task phải phản hồi, cleanup và kết thúc tại điểm an toàn. Hãy phân biệt Future cancelled, task termination và cleanup completion; xử lý `InterruptedException` có trách nhiệm và dùng timeout/shutdown theo đúng hợp đồng của API.
