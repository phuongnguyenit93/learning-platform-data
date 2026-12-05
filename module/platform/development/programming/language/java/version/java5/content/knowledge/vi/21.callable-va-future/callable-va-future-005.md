# InterruptedException và xử lý tín hiệu ngắt

## 1. Interruption là cơ chế yêu cầu dừng hợp tác

Trong chương trình đa luồng, một luồng có thể phải chờ dữ liệu, chờ khóa, ngủ một khoảng thời gian hoặc chờ kết quả từ luồng khác. Khi ứng dụng cần kết thúc công việc, chỉ đặt một biến cờ là chưa đủ nếu luồng đang mắc kẹt trong thao tác chờ. Java cung cấp **interruption** như một cơ chế gửi tín hiệu để yêu cầu luồng đang chạy dừng hoặc thay đổi hành vi.

Từ Java 5, interruption được dùng rộng rãi cùng `Callable`, `Future` và Executor Framework. Các API như `BlockingQueue`, `CountDownLatch`, `Lock` và nhiều phương thức trong `java.util.concurrent` cũng tích hợp với tín hiệu ngắt.

Cần phân biệt ba khái niệm:

- **Interrupt request:** một luồng gọi `interrupt()` trên luồng khác để gửi yêu cầu ngắt.
- **Interrupt status:** cờ trạng thái ngắt của luồng đích, được bật khi nhận yêu cầu trong những trường hợp thông thường.
- **`InterruptedException`:** checked exception mà nhiều thao tác chờ có thể ném khi luồng bị ngắt.

Interruption **không phải lệnh cưỡng bức kết thúc luồng**. Nó là tín hiệu hợp tác: thao tác blocking có thể phản hồi bằng ngoại lệ; mã đang chạy có thể kiểm tra cờ và tự kết thúc tại điểm an toàn.

Bài thuộc chương **Callable và Future** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào ngữ nghĩa interrupt status, cách xử lý `InterruptedException`, cách phối hợp với `Future` và `ExecutorService`, cùng các mẫu viết tác vụ có thể hủy an toàn vẫn áp dụng trong Java hiện đại.

## 2. Interrupt status: cờ trạng thái của luồng

Mỗi luồng có trạng thái ngắt. Luồng khác có thể gửi yêu cầu bằng:

~~~java
worker.interrupt();
~~~

Nếu luồng đích đang chạy bình thường, yêu cầu thường làm interrupt status của nó được đặt thành `true`. Việc đặt cờ không tự động dừng luồng và cũng không tự động làm phương thức hiện tại ném ngoại lệ.

Có hai phương thức thường dùng để kiểm tra:

| Phương thức | Kiểm tra luồng nào? | Có xóa cờ không? |
|---|---|---|
| `Thread.currentThread().isInterrupted()` | Luồng hiện tại | Không |
| `worker.isInterrupted()` | Luồng được tham chiếu | Không |
| `Thread.interrupted()` | Luồng hiện tại | **Có**, đọc rồi xóa cờ |

Ví dụ:

~~~java
Thread current = Thread.currentThread();

System.out.println(current.isInterrupted()); // Đọc, không xóa

if (Thread.interrupted()) {
    // Luồng hiện tại đã có tín hiệu ngắt.
    // Lời gọi này đồng thời xóa interrupt status.
}
~~~

**`isInterrupted()` không làm thay đổi trạng thái.** Đây là lựa chọn phù hợp khi chỉ cần kiểm tra xem luồng hiện tại có nhận yêu cầu dừng hay chưa.

**`Thread.interrupted()` là phương thức static và xóa trạng thái khi trả về `true`.** Nếu gọi nó chỉ để kiểm tra rồi bỏ qua kết quả, chương trình có thể vô tình nuốt tín hiệu ngắt.

Ví dụ về sự khác nhau:

~~~java
Thread.currentThread().interrupt();

System.out.println(Thread.currentThread().isInterrupted()); // true
System.out.println(Thread.interrupted());                   // true
System.out.println(Thread.currentThread().isInterrupted()); // false
~~~

Lần gọi thứ hai đã đọc và xóa cờ. Không có nghĩa luồng chưa từng bị ngắt; chỉ là trạng thái hiện tại đã được tiêu thụ.

### Interrupt status có thể được đặt lại

Một số thao tác blocking phản hồi interruption bằng cách ném `InterruptedException` và **xóa interrupt status trước khi ném**. Vì vậy, trong khối `catch`, `isInterrupted()` có thể trả `false` dù chính luồng vừa bị ngắt.

Đây là lý do quan trọng để khôi phục cờ bằng `Thread.currentThread().interrupt()` nếu tầng hiện tại không thể truyền tiếp ngoại lệ và vẫn muốn giữ tín hiệu cho tầng gọi.

## 3. Khi nào thao tác ném InterruptedException?

Một số phương thức chờ phổ biến có thể ném `InterruptedException`:

| API | Tình huống chờ | Phản hồi khi bị ngắt |
|---|---|---|
| `Thread.sleep(...)` | Ngủ trong một khoảng thời gian | Ném `InterruptedException` |
| `Thread.join(...)` | Chờ luồng khác kết thúc | Ném `InterruptedException` |
| `Object.wait(...)` | Chờ monitor/điều kiện | Ném `InterruptedException` |
| `BlockingQueue.take()` | Chờ phần tử khi queue rỗng | Ném `InterruptedException` |
| `BlockingQueue.put(...)` | Chờ chỗ trống khi queue đầy | Ném `InterruptedException` |
| `CountDownLatch.await()` | Chờ latch mở | Ném `InterruptedException` |
| `Future.get()` | Chờ kết quả tương lai | Ném `InterruptedException` nếu luồng gọi bị ngắt khi chờ |
| `Lock.lockInterruptibly()` | Chờ lấy khóa có thể ngắt | Ném `InterruptedException` |
| `Condition.await()` | Chờ điều kiện | Ném `InterruptedException` |

Ví dụ với `Thread.sleep`:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    // Luồng bị ngắt trong lúc ngủ.
}
~~~

Nếu luồng nhận interrupt khi đang ngủ, nó không cần chờ hết một giây mới phản hồi. Phương thức ném `InterruptedException` để mã gọi có thể quyết định kết thúc hoặc thực hiện cleanup.

### Không phải mọi phương thức đều ném InterruptedException

Một lời gọi phương thức thông thường không tự động bị ngắt chỉ vì luồng có interrupt status. Nếu mã đang tính toán CPU-bound và không kiểm tra cờ, nó có thể tiếp tục chạy.

~~~java
while (true) {
    calculateNextValue();
}
~~~

Vòng lặp này không tự phản hồi interruption. Tác vụ cần kiểm tra cờ ở các ranh giới hợp lý:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    calculateNextValue();
}
~~~

Cách kiểm tra định kỳ phù hợp khi một đơn vị tính toán có thể hoàn thành nhanh và không có API blocking để nhận tín hiệu.

## 4. Quy tắc xử lý InterruptedException

`InterruptedException` là checked exception. Khi phương thức có thể ném ngoại lệ này, code phải chọn một trong các cách xử lý:

1. **Truyền ngoại lệ lên tầng gọi** nếu chữ ký phương thức cho phép.
2. **Khôi phục interrupt status rồi kết thúc** nếu tầng hiện tại không thể truyền ngoại lệ.
3. **Chuyển đổi sang một cơ chế hủy khác** theo hợp đồng API, nhưng vẫn phải bảo toàn ý nghĩa của yêu cầu ngắt.

Không nên bắt ngoại lệ rồi bỏ qua mà không có quyết định rõ ràng.

### Cách 1: truyền tiếp InterruptedException

Nếu phương thức có thể khai báo checked exception, hãy để tầng gọi quyết định:

~~~java
public void waitForSignal() throws InterruptedException {
    Thread.sleep(1000);
}
~~~

Đây thường là cách rõ nhất trong các helper hoặc API nội bộ có thể truyền interruption lên caller.

### Cách 2: khôi phục cờ rồi kết thúc

Trong phương thức không thể khai báo `throws InterruptedException`, ví dụ `Runnable.run()`, hãy khôi phục trạng thái rồi thoát:

~~~java
Runnable task = new Runnable() {
    public void run() {
        try {
            Thread.sleep(1000);
            performWork();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return;
        }
    }
};
~~~

Khi `sleep` ném ngoại lệ, trạng thái interrupt đã bị xóa theo hợp đồng của phương thức. Lời gọi `interrupt()` trong `catch` đặt lại cờ để tầng quản lý hoặc mã tiếp theo có thể nhận biết yêu cầu dừng. `return` kết thúc tác vụ hiện tại.

### Cách 3: cleanup rồi khôi phục và kết thúc

Nếu tác vụ đang giữ tài nguyên, hãy giải phóng chúng trước khi thoát:

~~~java
public void process() {
    Resource resource = openResource();

    try {
        doWork(resource);
    } catch (InterruptedException e) {
        cleanupPartialWork(resource);
        Thread.currentThread().interrupt();
        return;
    } finally {
        resource.close();
    }
}
~~~

Đây là sơ đồ ý tưởng; nếu `close()` có thể ném checked exception, hãy xử lý theo hợp đồng tài nguyên thực tế. Điều quan trọng là cleanup không được làm mất tín hiệu ngắt hoặc che khuất lỗi gốc.

### Không nên tiếp tục vòng lặp blocking sau khi khôi phục cờ

Một lỗi phổ biến là khôi phục interrupt status nhưng vẫn tiếp tục vòng lặp:

~~~java
while (true) {
    try {
        queue.take();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Sai nếu tiếp tục vòng lặp mà không xử lý tín hiệu.
    }
}
~~~

Sau khi khôi phục cờ, lần gọi blocking tiếp theo có thể lập tức ném `InterruptedException` một lần nữa. Nếu vòng lặp tiếp tục vô điều kiện, tác vụ có thể quay vòng nhanh và không tiến triển.

Hãy kết thúc, trả quyền điều khiển cho tầng gọi hoặc có một chính sách xử lý interruption được xác định rõ.

## 5. Vì sao catch InterruptedException thường cần gọi interrupt()?

Khi một phương thức như `sleep`, `wait` hoặc `BlockingQueue.take` phản hồi yêu cầu ngắt bằng `InterruptedException`, nó xóa interrupt status trước khi ném. Việc này cho phép mã gọi **tiêu thụ** sự kiện ngắt thông qua ngoại lệ.

Nếu tầng hiện tại bắt ngoại lệ nhưng không truyền tiếp, các tầng phía trên sẽ không nhìn thấy trạng thái ngắt trừ khi ta khôi phục:

~~~java
try {
    blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Có thể hình dung:

~~~text
Luồng khác
    |
    | worker.interrupt()
    v
Interrupt status = true
    |
    v
Worker đang ở thao tác blocking
    |
    v
Blocking method ném InterruptedException
và xóa interrupt status
    |
    v
catch InterruptedException
    |
    +---- truyền throws ----------------> caller quyết định
    |
    +---- không thể truyền
             |
             v
       Thread.currentThread().interrupt()
             |
             v
       kết thúc / trả quyền điều khiển
~~~

**Khôi phục cờ không phải thao tác bắt buộc trong mọi trường hợp.** Nếu phương thức khai báo và truyền tiếp `InterruptedException`, không cần khôi phục cờ trước khi ném lại. Nếu code đã chủ động tiêu thụ interrupt theo một giao thức riêng và hoàn tất xử lý tương ứng, có thể không khôi phục. Nhưng với đa số phương thức không sở hữu chính sách hủy cuối cùng, khôi phục cờ là lựa chọn an toàn để không làm mất tín hiệu.

## 6. Xử lý interruption trong Runnable và Callable

Hai kiểu tác vụ có khả năng xử lý ngoại lệ khác nhau.

### Runnable.run không khai báo checked exception

`Runnable.run()` không khai báo `throws InterruptedException`. Do đó, nếu tác vụ gọi phương thức blocking, nó phải bắt hoặc chuyển đổi ngoại lệ:

~~~java
Runnable worker = new Runnable() {
    public void run() {
        try {
            while (true) {
                doOneUnitOfWork();
                Thread.sleep(100);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Kết thúc tác vụ.
        }
    }
};
~~~

Có thể kiểm tra interrupt status ở đầu vòng lặp nếu công việc không blocking:

~~~java
Runnable worker = new Runnable() {
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    }
};
~~~

Nếu `doOneUnitOfWork()` có thể block, bản thân thao tác đó cũng cần có cách phản hồi interruption.

### Callable.call có thể khai báo exception

`Callable<V>` khai báo:

~~~java
public interface Callable<V> {
    V call() throws Exception;
}
~~~

Vì vậy, `call()` có thể truyền `InterruptedException` lên executor:

~~~java
Callable<String> task = new Callable<String>() {
    public String call() throws InterruptedException {
        Thread.sleep(5000);
        return "Hoàn tất";
    }
};
~~~

Khi gửi bằng `submit`, executor trả `Future<String>`. Nếu callable tự kết thúc bằng cách ném `InterruptedException` và future không bị hủy theo một trạng thái cancellation riêng, lỗi đó được giữ trong kết quả tác vụ; caller nhận `ExecutionException` khi gọi `get()` và có thể lấy ngoại lệ gốc qua `getCause()`.

Điều này khác với việc caller bị ngắt trong lúc đang chờ `future.get()`: khi đó chính lời gọi `get()` ném `InterruptedException` cho caller.

## 7. Phân biệt ba luồng sự kiện liên quan Future

Khi dùng `Future`, cần phân biệt **tác vụ bị lỗi**, **caller bị ngắt khi chờ** và **future bị hủy**:

| Sự kiện | Kết quả thường thấy ở caller |
|---|---|
| Callable ném exception trong khi thực thi | `Future.get()` ném `ExecutionException`; nguyên nhân nằm trong `getCause()` |
| Caller bị interrupt khi đang chờ `get()` | `Future.get()` ném `InterruptedException` |
| Future đã bị hủy | `Future.get()` ném `CancellationException` |

Ví dụ xử lý:

~~~java
Future<String> future = executor.submit(task);

try {
    String result = future.get();
    System.out.println(result);
} catch (InterruptedException e) {
    // Luồng caller bị ngắt trong khi chờ kết quả.
    future.cancel(true);
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    // Tác vụ đã kết thúc do lỗi.
    Throwable cause = e.getCause();
    System.err.println("Tác vụ lỗi: " + cause);
} catch (CancellationException e) {
    // Future đã ở trạng thái cancelled.
    System.out.println("Tác vụ đã bị hủy");
}
~~~

Trong nhánh caller bị ngắt, ví dụ yêu cầu hủy tác vụ và khôi phục cờ. Chính sách thực tế có thể khác nếu caller chỉ đang mượn future hoặc không sở hữu vòng đời tác vụ; khi đó cần tuân theo hợp đồng hủy của thành phần.

**Không nhầm `InterruptedException` với `ExecutionException`.** Ngoại lệ thứ nhất báo luồng gọi bị ngắt khi đang chờ; ngoại lệ thứ hai bọc lỗi xảy ra bên trong tác vụ đã chạy.

## 8. Future.cancel(true) gửi yêu cầu ngắt như thế nào?

`Future.cancel(boolean mayInterruptIfRunning)` yêu cầu hủy một tác vụ:

- Nếu tác vụ chưa bắt đầu, nó có thể bị ngăn không cho chạy.
- Nếu tác vụ đang chạy và tham số là `true`, executor có thể gửi interrupt đến luồng thực thi tác vụ.
- Nếu tham số là `false`, không yêu cầu interrupt luồng đang chạy; tác vụ có thể tiếp tục cho đến khi tự hoàn tất.
- Nếu tác vụ đã hoàn tất, yêu cầu hủy thường không thành công.

Ví dụ:

~~~java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
                Thread.sleep(100);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            releaseTaskResources();
        }
    }
});

// Khi không còn cần tác vụ:
boolean cancellationRequested = future.cancel(true);
~~~

`cancel(true)` không bảo đảm mã tác vụ đã dừng tại thời điểm phương thức trả về. Nó yêu cầu hủy và có thể interrupt worker; tác vụ phải phản hồi tín hiệu, hoàn thành cleanup và thoát.

Một `Future` có thể báo `isCancelled() == true` hoặc `isDone() == true` trong khi mã cleanup của tác vụ còn đang chạy sau khi nhận interrupt. Trạng thái của Future không phải bằng chứng rằng mọi side effect hoặc tài nguyên của tác vụ đã được xử lý xong.

### cancel(false) không có nghĩa là dừng an toàn

Nếu tác vụ đang chạy, `cancel(false)` không yêu cầu interrupt. Tác vụ có thể tiếp tục thực hiện side effect dù future đã được đánh dấu hủy theo hợp đồng. Chỉ dùng lựa chọn này khi chính sách ứng dụng chấp nhận hành vi đó hoặc tác vụ có cơ chế dừng khác.

## 9. shutdownNow và interruption của worker

`ExecutorService.shutdownNow()` cố gắng dừng các tác vụ đang chạy bằng cách interrupt worker, đồng thời trả về các tác vụ chưa bắt đầu trong hàng đợi.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(3);

// Gửi các tác vụ có khả năng phản hồi interrupt.
executor.submit(taskA);
executor.submit(taskB);

// Khi cần dừng khẩn cấp:
List<Runnable> notStarted = executor.shutdownNow();
~~~

Phương thức này không thể buộc một tác vụ CPU-bound không kiểm tra cờ kết thúc ngay. Nó cũng không thể bảo đảm một tác vụ đang giữ tài nguyên sẽ cleanup đúng nếu tác vụ bỏ qua tín hiệu.

Vòng đời thường nên là:

1. Gọi `shutdown()` để ngừng nhận việc mới và cho tác vụ đã nhận cơ hội hoàn tất.
2. Gọi `awaitTermination(timeout, unit)` để chờ có giới hạn.
3. Nếu hết thời gian mà pool chưa kết thúc, gọi `shutdownNow()` để yêu cầu interrupt.
4. Chờ thêm nếu cần và ghi nhận trường hợp tác vụ không phản hồi.

`shutdown()` không tự interrupt các tác vụ đang chạy. `shutdownNow()` là yêu cầu dừng sớm, nhưng vẫn phụ thuộc vào tính hợp tác của code tác vụ.

## 10. BlockingQueue và các thao tác chờ có thể bị ngắt

Các cấu trúc trong `java.util.concurrent` được thiết kế để phối hợp luồng mà không phải tự viết vòng lặp polling. Nhiều phương thức chờ có thể ném `InterruptedException`.

Ví dụ producer-consumer:

~~~java
import java.util.concurrent.BlockingQueue;

class Consumer implements Runnable {
    private final BlockingQueue<String> queue;

    Consumer(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    public void run() {
        try {
            while (true) {
                String item = queue.take();
                process(item);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Dừng consumer; cleanup nếu có.
        }
    }
}
~~~

`take()` chờ khi queue rỗng. Nếu consumer nhận interrupt trong lúc chờ, phương thức ném `InterruptedException` để consumer có thể kết thúc.

Nếu dùng `poll(timeout, unit)`, tác vụ có thể chờ có thời hạn và kiểm tra điều kiện khác giữa các lần chờ. Tuy nhiên, không nên dùng timeout nhỏ liên tục chỉ để thay thế cơ chế interrupt nếu không có lý do nghiệp vụ.

### Phân biệt interruption với poison pill

Một số hệ thống gửi một phần tử đặc biệt (poison pill) vào queue để báo consumer kết thúc. Đây là **giao thức dữ liệu của ứng dụng**, khác với interrupt:

- Poison pill được xử lý như một phần tử queue; cần bảo đảm mỗi consumer nhận được tín hiệu phù hợp.
- Interrupt là tín hiệu điều khiển luồng; thao tác blocking có thể ném ngoại lệ ngay.
- Hai cơ chế có thể phối hợp, nhưng không nên coi chúng là tương đương.

Chọn giao thức dừng dựa trên việc cần dừng một worker, một nhóm consumer hay hoàn tất toàn bộ dữ liệu đã xếp hàng.

## 11. Lock và Condition cũng hỗ trợ interruption

Giao diện `Lock` cung cấp `lockInterruptibly()` để một luồng đang chờ khóa có thể phản hồi interrupt:

~~~java
import java.util.concurrent.locks.Lock;

void update(Lock lock) throws InterruptedException {
    lock.lockInterruptibly();

    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
~~~

Khác với `lock()` không khai báo `InterruptedException`, `lockInterruptibly()` cho phép luồng hủy việc chờ khóa khi nhận interrupt.

`Condition.await()` cũng có thể ném `InterruptedException`:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

void awaitWork(Lock lock, Condition condition)
        throws InterruptedException {
    lock.lock();
    try {
        while (!hasWork()) {
            condition.await();
        }
        consumeWork();
    } finally {
        lock.unlock();
    }
}
~~~

Vẫn cần vòng lặp `while` để kiểm tra điều kiện vì thao tác chờ có thể thức dậy mà điều kiện chưa thỏa mãn. Khi `await()` ném `InterruptedException`, hợp đồng của `Condition` xử lý trạng thái khóa theo quy định của nó; `finally` giúp giải phóng khóa nếu luồng vẫn đang sở hữu nó khi thoát.

Không dùng interrupt để bỏ qua việc bảo vệ invariant. Nếu luồng đã vào vùng cập nhật trạng thái dùng chung, cần đảm bảo cleanup và unlock đúng cách trước khi thoát.

## 12. Mẫu viết tác vụ có thể hủy hợp tác

Một tác vụ tốt nên có các đặc điểm:

1. Chia công việc thành những đơn vị có thể kết thúc.
2. Kiểm tra interrupt status giữa các đơn vị nếu tác vụ CPU-bound.
3. Dùng API blocking có hỗ trợ interruption khi cần chờ.
4. Không nuốt `InterruptedException`.
5. Dọn dẹp tài nguyên trong `finally`.
6. Không tiếp tục tạo side effect mới sau khi đã nhận yêu cầu dừng, trừ khi hợp đồng cleanup yêu cầu.

Ví dụ khung xử lý:

~~~java
class ImportTask implements Runnable {
    public void run() {
        Resource resource = openResource();

        try {
            while (!Thread.currentThread().isInterrupted()) {
                Record record = readNextRecord(resource);

                if (record == null) {
                    break;
                }

                importRecord(record);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            resource.close();
        }
    }
}
~~~

Ví dụ giả định `readNextRecord` có thể ném `InterruptedException`. Nếu `importRecord` có side effect không thể rollback, nghiệp vụ phải xác định ranh giới hoàn tất: một record đã bắt đầu có thể được hoàn tất trước khi thoát, hoặc phải hỗ trợ giao dịch/rollback. Interrupt không tự hoàn tác dữ liệu đã ghi.

### Kiểm tra interrupt ở điểm có ý nghĩa

Không nhất thiết kiểm tra cờ sau từng phép tính nhỏ. Kiểm tra tại ranh giới đơn vị công việc giúp cân bằng giữa độ trễ hủy và chi phí kiểm tra.

Nếu một đơn vị công việc kéo dài hàng phút mà không có blocking operation, việc chỉ kiểm tra sau khi đơn vị kết thúc có thể khiến tác vụ phản hồi chậm. Hãy chia nhỏ công việc hoặc bổ sung điểm kiểm tra an toàn.

## 13. Các lỗi xử lý interruption thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Bắt `InterruptedException` rồi bỏ qua | Mất tín hiệu dừng | Truyền tiếp hoặc khôi phục cờ và kết thúc |
| Gọi `Thread.interrupted()` chỉ để kiểm tra | Vô tình xóa cờ | Dùng `isInterrupted()` nếu chỉ cần đọc |
| Khôi phục cờ nhưng tiếp tục vòng lặp blocking vô điều kiện | Lặp lại ngoại lệ hoặc quay vòng | Kết thúc hoặc xử lý tín hiệu rõ ràng |
| Nghĩ `cancel(true)` chắc chắn kết thúc tác vụ | Tác vụ không hợp tác vẫn chạy | Kiểm tra interruption và cleanup trong task |
| Nghĩ timeout của `Future.get` tự hủy công việc | Tác vụ có thể vẫn chạy | Chủ động hủy nếu chính sách yêu cầu |
| Dùng `shutdown()` để interrupt worker | Tác vụ đang chạy tiếp tục | Dùng shutdownNow khi cần yêu cầu dừng sớm |
| Dùng cờ boolean không volatile thay cho interrupt | Luồng khác có thể không thấy cập nhật đúng lúc | Dùng interrupt hoặc cơ chế đồng bộ phù hợp |
| Nuốt interrupt trong helper dùng chung | Caller không thể điều phối hủy | Khai báo throws hoặc khôi phục cờ |
| Cleanup không nằm trong finally | Tài nguyên có thể bị giữ khi thoát do ngắt | Đảm bảo giải phóng tài nguyên trong finally |

### Không dùng API dừng cưỡng bức

Không dùng các cơ chế dừng luồng cưỡng bức đã lỗi thời để xử lý cancellation. Dừng cưỡng bức có thể khiến đối tượng dùng chung ở trạng thái không nhất quán hoặc bỏ qua cleanup. Cách hiện hành là interruption, trạng thái hủy rõ ràng, khóa và abstraction đồng bộ phù hợp.

## 14. Ví dụ hoàn chỉnh: Future, interrupt và cleanup

Ví dụ sau minh họa một tác vụ chờ công việc từ `BlockingQueue`. Luồng main gửi một phần tử, sau đó yêu cầu hủy bằng `Future.cancel(true)`. Worker phản hồi interruption, khôi phục cờ và chạy cleanup:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class InterruptFutureDemo {

    static final class Consumer implements Runnable {
        private final BlockingQueue<String> queue;
        private final CountDownLatch firstItemProcessed;

        Consumer(BlockingQueue<String> queue,
                 CountDownLatch firstItemProcessed) {
            this.queue = queue;
            this.firstItemProcessed = firstItemProcessed;
        }

        public void run() {
            try {
                while (true) {
                    String item = queue.take();
                    System.out.println("Xử lý: " + item);
                    firstItemProcessed.countDown();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Consumer nhận yêu cầu dừng");
            } finally {
                System.out.println("Consumer cleanup");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<String> queue =
            new ArrayBlockingQueue<String>(10);
        CountDownLatch firstItemProcessed = new CountDownLatch(1);

        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<?> consumer = executor.submit(
                new Consumer(queue, firstItemProcessed)
            );

            queue.put("order-001");
            firstItemProcessed.await();
            consumer.cancel(true);
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                        System.err.println("Consumer chưa kết thúc");
                    }
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
~~~

Điểm cần hiểu:

- Consumer có thể đang chờ ở `queue.take()` sau khi đã xử lý phần tử đầu tiên.
- `cancel(true)` yêu cầu interrupt luồng worker đang thực thi consumer.
- `take()` phản hồi bằng `InterruptedException`.
- Consumer khôi phục interrupt status rồi rời vòng lặp thông qua nhánh exception.
- Khối `finally` chạy để cleanup.
- Future đã bị hủy không có nghĩa caller có thể dùng `get()` để chờ kết quả bình thường; lời gọi đó sẽ ném `CancellationException`.

`CountDownLatch` xác nhận consumer đã xử lý phần tử đầu tiên trước khi caller gửi yêu cầu hủy. Sau đó consumer quay lại vòng lặp và có thể đang chờ ở `queue.take()`; nếu chưa vào thao tác chờ, interrupt status vẫn được giữ để thao tác blocking tiếp theo phản hồi. Phần chờ kết thúc executor cũng xử lý interruption: yêu cầu shutdownNow và khôi phục trạng thái interrupt của luồng main.

## 15. Bài tập tự kiểm tra

### Bài 1 — isInterrupted và interrupted

Luồng hiện tại đã bị ngắt. Kết quả của ba lời gọi sau là gì?

~~~java
System.out.println(Thread.currentThread().isInterrupted());
System.out.println(Thread.interrupted());
System.out.println(Thread.currentThread().isInterrupted());
~~~

**Đáp án:** lần lượt `true`, `true`, `false`. `isInterrupted()` chỉ đọc; `Thread.interrupted()` đọc và xóa trạng thái của luồng hiện tại.

### Bài 2 — Vì sao cần khôi phục interrupt?

Một phương thức `Runnable.run()` gọi `Thread.sleep()` rồi bắt `InterruptedException`. Vì sao thường gọi `Thread.currentThread().interrupt()` trong `catch`?

**Đáp án:** thao tác blocking đã xóa interrupt status khi ném exception. Runnable không thể khai báo checked exception để truyền tiếp; khôi phục cờ giúp tầng quản lý hoặc logic tiếp theo vẫn nhận được yêu cầu dừng. Sau đó task thường kết thúc thay vì tiếp tục vòng lặp vô điều kiện.

### Bài 3 — Phân biệt lỗi task và caller bị ngắt

Một `Callable` ném `InterruptedException` trong `call()`. Caller gọi `future.get()`. Trường hợp này có giống việc caller bị ngắt trong lúc chờ không?

**Đáp án:** Không. Nếu exception phát sinh bên trong Callable và Future chưa bị hủy, `get()` thường ném `ExecutionException` với `InterruptedException` là nguyên nhân. Nếu chính luồng caller bị interrupt khi đang chờ, `get()` ném trực tiếp `InterruptedException`.

### Bài 4 — cancel(true) có bảo đảm task đã dừng?

Sau `future.cancel(true)` trả về `true`, có thể kết luận code task và cleanup đã hoàn tất không?

**Đáp án:** Không. Future đã chuyển sang trạng thái cancelled, nhưng worker có thể vẫn đang phản hồi interrupt và chạy cleanup. Cần cơ chế xác nhận kết thúc riêng nếu ứng dụng phải biết chắc tác vụ đã thoát.

### Bài 5 — Vì sao vòng lặp có thể quay vòng?

~~~java
while (true) {
    try {
        queue.take();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
}
~~~

Điều gì có thể xảy ra?

**Đáp án:** Sau khi khôi phục interrupt status, vòng lặp lại gọi `take()`. Vì luồng vẫn có tín hiệu ngắt, thao tác chờ tiếp theo có thể ném exception ngay, khiến vòng lặp quay nhanh. Hãy thoát vòng lặp hoặc truyền yêu cầu dừng lên tầng gọi.

### Bài 6 — Chọn API dừng

Một worker đang chờ phần tử bằng `BlockingQueue.take()`. Hệ thống cần yêu cầu worker dừng. Cơ chế nào phù hợp?

**Đáp án gợi ý:** Có thể interrupt worker hoặc gọi `Future.cancel(true)` nếu có Future đại diện tác vụ. `take()` phản hồi bằng `InterruptedException`. Nếu ứng dụng cần hoàn tất mọi phần tử đang chờ trước khi dừng, hãy thiết kế giao thức graceful shutdown riêng thay vì hủy ngay.

### Bài 7 — Cleanup khi interruption

Một tác vụ mở file, xử lý nhiều bản ghi và có thể bị ngắt trong lúc chờ dữ liệu. Nên đặt thao tác đóng file ở đâu?

**Đáp án:** Đặt trong `finally` hoặc dùng cơ chế quản lý tài nguyên phù hợp với phiên bản Java mục tiêu, để file được đóng khi hoàn tất bình thường, lỗi hoặc interruption. Nếu cần rollback một bản ghi đang xử lý, đó là chính sách giao dịch riêng; interrupt không tự rollback.

## 16. Ghi nhớ khi áp dụng trong Java hiện đại

**Interruption là yêu cầu dừng hợp tác, không phải lệnh kết thúc luồng.** Các thao tác blocking như `sleep`, `join`, `wait`, `BlockingQueue.take`, `Future.get` và `lockInterruptibly` có thể phản hồi bằng `InterruptedException`. Nhiều thao tác này xóa interrupt status trước khi ném; nếu tầng hiện tại không truyền tiếp ngoại lệ, hãy khôi phục bằng `Thread.currentThread().interrupt()` rồi kết thúc hoặc chuyển quyền xử lý lên tầng phù hợp.

Trong `Runnable`, không thể khai báo checked exception nên thường cần bắt, cleanup, khôi phục cờ và thoát. `Callable.call()` có thể truyền `InterruptedException`; khi lỗi xảy ra bên trong Callable, caller thường nhận `ExecutionException` qua `Future.get()`. Caller bị ngắt trong lúc chờ `get()` lại nhận trực tiếp `InterruptedException`. `Future.cancel(true)` và `ExecutorService.shutdownNow()` chỉ gửi yêu cầu interrupt; tác vụ phải kiểm tra tín hiệu và phản hồi đúng cách.

Hãy thiết kế tác vụ có điểm dừng an toàn, luôn giải phóng tài nguyên, không nuốt tín hiệu ngắt và không dựa vào `sleep` để đồng bộ. Đây là quy tắc cốt lõi để dùng `Callable`, `Future` và Executor Framework một cách tin cậy trong Java hiện đại.
