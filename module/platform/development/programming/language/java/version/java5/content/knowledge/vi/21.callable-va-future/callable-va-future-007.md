# cancel, isCancelled và isDone

## 1. Hủy một Future có nghĩa là gì?

Java 5 giới thiệu `Callable<V>` và `Future<V>` để biểu diễn một công việc có kết quả sẽ xuất hiện trong tương lai. Trong Java hiện đại, các API như `ExecutorService.submit(...)`, `ScheduledExecutorService` và nhiều thư viện đồng thời vẫn sử dụng hợp đồng này.

Khi không còn cần kết quả của một công việc, caller có thể gọi `Future.cancel(boolean mayInterruptIfRunning)`. Sau đó, hai phương thức `isCancelled()` và `isDone()` giúp quan sát trạng thái của Future.

Điểm quan trọng nhất: **hủy Future không đồng nghĩa chắc chắn đã dừng computation đang chạy**. Future mô tả trạng thái hoàn thành/hủy của tác vụ theo hợp đồng API; việc mã tác vụ thực sự ngừng thực thi còn phụ thuộc thời điểm hủy, cờ interrupt và cách tác vụ hợp tác với interrupt.

Sau bài học, bạn có thể:

- Phân biệt trạng thái hoàn tất bình thường, hoàn tất do exception và bị hủy.
- Giải thích kết quả của `cancel(false)` và `cancel(true)`.
- Dùng `isCancelled()` và `isDone()` đúng mục đích.
- Xử lý `CancellationException` khi gọi `get()`.
- Thiết kế tác vụ có khả năng phản hồi interrupt và dọn dẹp tài nguyên.
- Tránh giả định rằng hủy Future sẽ rollback nghiệp vụ, xóa ngay tác vụ khỏi queue hoặc kết thúc luồng tức thì.

## 2. Vòng đời và trạng thái của Future

Một Future thường được nhận từ `ExecutorService.submit(...)`. Nó đại diện cho kết quả của một tác vụ có thể chưa bắt đầu, đang chạy, đã hoàn tất hoặc đã bị hủy.

| Trạng thái | `isDone()` | `isCancelled()` | Kết quả của `get()` |
| --- | --- | --- | --- |
| Chưa hoàn tất (đang chờ hoặc đang chạy) | `false` | `false` | Chờ tới khi có kết quả hoặc trạng thái kết thúc |
| Hoàn tất bình thường | `true` | `false` | Trả về kết quả |
| Hoàn tất do exception | `true` | `false` | Ném `ExecutionException` |
| Đã hủy thành công | `true` | `true` | Ném `CancellationException` |

Hai phương thức không thay thế nhau:

- `isDone()` trả về `true` nếu tác vụ đã hoàn tất theo bất kỳ cách nào: bình thường, bằng exception hoặc do hủy.
- `isCancelled()` chỉ trả về `true` nếu tác vụ đã bị hủy trước khi hoàn tất.

Do đó, `isDone() == true` **không có nghĩa** tác vụ đã chạy thành công. Nếu cần kết quả, hãy gọi `get()` và xử lý các ngoại lệ tương ứng.

## 3. cancel(boolean mayInterruptIfRunning)

Phương thức `cancel(...)` yêu cầu hủy tác vụ. Tham số quyết định implementation có được yêu cầu interrupt luồng thực thi nếu tác vụ đã bắt đầu hay không:

- `cancel(false)`: không yêu cầu interrupt luồng đang chạy. Nếu tác vụ chưa bắt đầu, Future vẫn có thể được hủy để ngăn nó chạy; nếu đã chạy, computation có thể tiếp tục.
- `cancel(true)`: nếu tác vụ đang chạy và implementation biết luồng thực thi, yêu cầu interrupt luồng đó. Tác vụ phải phản hồi interrupt thì mới dừng sớm.

Giá trị trả về:

- `true` nếu yêu cầu hủy được chấp nhận và Future chuyển sang trạng thái hủy.
- `false` nếu tác vụ không thể hủy, thường vì đã hoàn tất hoặc đã bị hủy trước đó.

Không diễn giải `true` là “mã tác vụ đã dừng hoàn toàn”. Giá trị này cho biết **Future đã được hủy theo hợp đồng**, còn worker có thể vẫn đang thực thi nếu không phản hồi interrupt hoặc nếu `cancel(false)` được gọi khi task đã chạy.

### 3.1. Hủy trước khi tác vụ bắt đầu

Nếu tác vụ vẫn đang chờ trong executor queue, hủy Future thường ngăn computation bắt đầu:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class CancelQueuedTaskDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<?> first = executor.submit(() -> {
                try {
                    Thread.sleep(2_000);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            Future<Integer> queued = executor.submit(() -> 42);
            boolean cancelled = queued.cancel(false);

            System.out.println(cancelled);
            System.out.println(queued.isCancelled());
            System.out.println(queued.isDone());
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Ví dụ dùng một executor một worker để minh họa tác vụ thứ hai có thể đang đợi phía sau tác vụ thứ nhất. Tuy nhiên, việc worker đã bắt đầu tác vụ đầu tiên hay chưa vẫn phụ thuộc lịch chạy; với tác vụ thứ hai, `cancel(false)` có thể cạnh tranh với thời điểm worker lấy nó khỏi queue. Nếu cần chứng minh trạng thái cụ thể trong kiểm thử, hãy đồng bộ bằng latch thay vì dựa vào thời gian.

Khi Future đã bị hủy thành công, lời gọi `get()` trên nó ném `CancellationException` thay vì trả về giá trị.

### 3.2. Hủy khi tác vụ đang chạy với cancel(false)

Nếu tác vụ đã chạy, `cancel(false)` không yêu cầu interrupt. Future có thể chuyển sang trạng thái cancelled và `get()` không còn trả kết quả, nhưng phần code đã bắt đầu có thể tiếp tục chạy đến khi tự kết thúc.

Ví dụ có latch để nhìn rõ hai trạng thái độc lập:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class CancelWithoutInterruptDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch allowFinish = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicBoolean workFinished = new AtomicBoolean();

        try {
            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    allowFinish.await();
                    workFinished.set(true);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                } finally {
                    finished.countDown();
                }
            });

            started.await();
            boolean accepted = future.cancel(false);

            System.out.println(accepted);
            System.out.println(future.isDone());
            System.out.println(future.isCancelled());

            allowFinish.countDown();
            finished.await();
            System.out.println(workFinished.get());
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Lời gọi `cancel(false)` không interrupt worker. Vì vậy, task có thể tiếp tục sau khi Future đã báo `isDone() == true` và `isCancelled() == true`. Latch `finished` xác nhận phần computation thực tế đã đi tới khối `finally`.

Đây là minh họa cho khác biệt giữa **trạng thái Future** và **vòng đời thực thi của code bên trong task**.

### 3.3. Hủy khi tác vụ đang chạy với cancel(true)

Với `cancel(true)`, implementation được yêu cầu interrupt luồng thực thi nếu tác vụ đang chạy. Nếu tác vụ đang chờ trong API interruptible như `Thread.sleep()` hoặc `CountDownLatch.await()`, nó thường nhận `InterruptedException`.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class CancelWithInterruptDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch interrupted = new CountDownLatch(1);

        try {
            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                } catch (InterruptedException ex) {
                    interrupted.countDown();
                    Thread.currentThread().interrupt();
                }
            });

            started.await();
            boolean accepted = future.cancel(true);

            System.out.println(accepted);
            System.out.println(future.isCancelled());
            System.out.println(future.isDone());
            System.out.println(interrupted.await(2, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Ở đây, task đang chờ ở `await()` nên interrupt làm thao tác chờ ném exception. Task ghi nhận tín hiệu, khôi phục cờ interrupt rồi kết thúc. Trong một ứng dụng thực tế, phần xử lý trong `catch` có thể dọn dẹp tài nguyên trước khi thoát.

Không phải mọi tác vụ đều dừng khi nhận interrupt. Một vòng lặp CPU-bound phải tự kiểm tra cờ interrupt; một thao tác I/O hoặc native call có thể có hợp đồng hủy riêng. `cancel(true)` chỉ gửi yêu cầu theo khả năng của implementation, không cưỡng bức kết thúc code.

## 4. isCancelled() và isDone() trả lời hai câu hỏi khác nhau

Giả sử:

```java
Future<Integer> success = executor.submit(() -> 10);
Future<Integer> failure = executor.submit(() -> {
    throw new IllegalStateException("invalid input");
});
Future<Integer> cancelled = executor.submit(() -> 20);
cancelled.cancel(false);
```

Sau khi từng tác vụ đã đạt trạng thái kết thúc:

| Future | `isDone()` | `isCancelled()` | Cách đọc kết quả |
| --- | --- | --- | --- |
| `success` | `true` | `false` | `get()` trả `10` |
| `failure` | `true` | `false` | `get()` ném `ExecutionException` |
| `cancelled` | `true` | `true` | `get()` ném `CancellationException` |

Không nên chỉ kiểm tra `isDone()` rồi giả định kết quả đã thành công. Muốn biết kết quả thật, dùng `get()`; nếu chỉ cần phân loại trạng thái, kết hợp `isCancelled()` với `isDone()`.

### 4.1. Tránh kiểm tra rồi hành động dựa trên một trạng thái có thể thay đổi

Đoạn sau không tạo ra một thao tác nguyên tử:

```java
if (!future.isDone()) {
    future.cancel(true);
}
```

Giữa lần gọi `isDone()` và `cancel(true)`, task có thể hoàn tất. Khi đó `cancel(true)` có thể trả `false`. Cách viết này không sai nếu caller chấp nhận race và kiểm tra kết quả trả về; nhưng không được giả định điều kiện vừa kiểm tra vẫn còn đúng ở bước sau.

Thông thường có thể gọi trực tiếp `cancel(true)` nếu mục tiêu là yêu cầu hủy, rồi xử lý boolean trả về.

## 5. Đọc kết quả sau khi Future bị hủy

Theo hợp đồng của `Future.get()`:

- Future hoàn tất bình thường: trả về kết quả.
- Future hoàn tất do computation ném exception: ném `ExecutionException`.
- Future đã bị hủy: ném `CancellationException`.
- Luồng gọi `get()` bị interrupt khi đang chờ: ném `InterruptedException`.

Ví dụ:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

static void printResult(Future<String> future) {
    try {
        System.out.println(future.get());
    } catch (CancellationException ex) {
        System.out.println("Tác vụ đã bị hủy");
    } catch (ExecutionException ex) {
        System.err.println("Tác vụ thất bại: " + ex.getCause());
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        System.err.println("Luồng nhận kết quả bị interrupt");
    }
}
```

Đây là phương thức minh họa có thể đặt trong một lớp. Nếu luồng bị interrupt khi chờ, việc khôi phục cờ interrupt giúp tầng gọi phía trên còn nhận biết được tín hiệu; trong một số API, có thể khai báo `throws InterruptedException` để truyền exception thay vì xử lý tại chỗ.

Không gọi `get()` vô hạn chỉ để xác nhận một Future đã hủy. Nếu đã biết `isCancelled()` là `true`, `get()` sẽ ném `CancellationException`. Nếu Future chưa kết thúc, `get()` có thể chặn; dùng `get(timeout, unit)` nếu cần giới hạn thời gian chờ.

## 6. Tác vụ phải hợp tác với interrupt

Interrupt là một tín hiệu yêu cầu dừng, không phải lệnh kill thread. Tác vụ nên có điểm kiểm tra interrupt hoặc sử dụng các API chờ có thể phản hồi interrupt.

### 6.1. Vòng lặp CPU-bound

```java
import java.util.concurrent.Callable;

public class CooperativeCallable implements Callable<Long> {
    @Override
    public Long call() {
        long total = 0;

        for (long i = 0; i < Long.MAX_VALUE; i++) {
            if (Thread.currentThread().isInterrupted()) {
                return total;
            }
            total += i;
        }

        return total;
    }
}
```

Tác vụ kiểm tra cờ interrupt định kỳ và tự thoát. Giá trị trả về ở đây chỉ là kết quả từng phần để minh họa; nghiệp vụ thực tế cần quyết định rõ hủy nghĩa là trả kết quả từng phần, ném exception hay lưu checkpoint.

### 6.2. Tác vụ chờ bằng API interruptible

```java
Callable<Void> task = () -> {
    try {
        while (true) {
            performOneStep();
            Thread.sleep(100);
        }
    } catch (InterruptedException ex) {
        closeResources();
        Thread.currentThread().interrupt();
        return null;
    }
};
```

Nếu không thể truyền exception lên, task khôi phục cờ interrupt sau khi xử lý và kết thúc. Nếu phương thức có thể khai báo `throws InterruptedException`, thường nên truyền exception để caller quyết định.

### 6.3. Không nuốt interrupt

Tránh:

```java
try {
    blockingCall();
} catch (InterruptedException ignored) {
    // Tiếp tục vòng lặp vô hạn mà không ghi nhận interrupt
}
```

Nếu bỏ qua tín hiệu, `cancel(true)` có thể làm Future chuyển sang trạng thái cancelled nhưng computation vẫn tiếp tục sử dụng CPU, giữ tài nguyên hoặc thay đổi dữ liệu. Điều này đặc biệt nguy hiểm nếu ứng dụng tin rằng hủy Future đã giải phóng hoàn toàn tài nguyên.

## 7. Hủy Future không đồng nghĩa rollback nghiệp vụ

Hủy computation không tự hoàn tác các side effect đã xảy ra:

- Một request HTTP có thể đã được gửi tới server.
- Một giao dịch có thể đã commit ở database.
- Một tệp có thể đã được ghi một phần.
- Một thông điệp có thể đã được gửi sang hệ thống khác.
- Một tác vụ có thể đã cập nhật trạng thái dùng chung trước khi nhận interrupt.

Ví dụ, nếu task thực hiện:

```java
chargeCreditCard();
writeAuditRecord();
sendConfirmation();
```

thì hủy giữa các bước không tự đảo ngược bước đã hoàn tất. Muốn có semantics nghiệp vụ an toàn, cần thiết kế transaction, idempotency key, compensation action, checkpoint hoặc giao thức hủy riêng.

`Future.cancel(...)` quản lý computation trong API Java; nó không phải transaction manager.

## 8. Future bị hủy và tác vụ còn trong executor queue

Khi Future được tạo bởi `ExecutorService.submit(...)`, executor thường dùng một wrapper triển khai `RunnableFuture` như `FutureTask`. Nếu caller hủy Future khi task còn chờ:

- Future có thể chuyển sang trạng thái cancelled.
- Task sẽ không thực thi phần computation nếu cancellation thắng trước khi bắt đầu.
- Wrapper đã được enqueue không nhất thiết lập tức biến mất khỏi hàng đợi nội bộ của mọi executor.
- Executor có thể lấy wrapper đã hủy ra sau đó và bỏ qua computation.

Với `ThreadPoolExecutor`, có các cơ chế quản lý queue như `remove(Runnable)` và `purge()` để loại bỏ một số tác vụ Future đã hủy khỏi queue. Chỉ dùng khi thật sự cần quản lý dung lượng queue và biết rõ loại executor; không giả định mọi `ExecutorService` có API remove/purge.

Nếu ứng dụng gửi lượng lớn tác vụ dài hạn, hãy thiết kế giới hạn hàng đợi, backpressure và chính sách hủy rõ ràng. Hủy Future không phải là bảo đảm rằng mọi tài nguyên liên quan đến wrapper đã được thu hồi ngay tức thì.

## 9. Khác biệt cần biết với CompletableFuture

`CompletableFuture<T>` được bổ sung từ Java 8 và triển khai `Future<T>`, nên có `cancel`, `isCancelled` và `isDone`. Tuy nhiên, không nên suy ra rằng mọi implementation của `Future` thực hiện interrupt giống `FutureTask`.

Đối với `CompletableFuture`, tham số `mayInterruptIfRunning` của `cancel(boolean)` **không có tác dụng điều khiển interrupt** trong implementation này, vì interrupt không được dùng để điều khiển quá trình xử lý của nó. Hủy `CompletableFuture` hoàn tất nó theo trạng thái exceptional với `CancellationException`; nó không tự dừng một tác vụ tùy ý đang chạy ở executor khác.

Nếu cần hủy computation thực tế được chạy bởi executor, hãy giữ và hủy `Future` đại diện cho computation đó hoặc thiết kế một cơ chế cancellation riêng (ví dụ cờ, token hoặc interrupt) mà task chủ động kiểm tra. Đừng chỉ hủy một future đại diện kết quả kết hợp rồi giả định mọi tác vụ upstream đã dừng.

## 10. Ví dụ tổng hợp: quản lý vòng đời Future

Chương trình sau minh họa task đang chạy có thể phản hồi interrupt, caller quan sát trạng thái Future và chờ executor kết thúc:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class FutureCancellationLifecycleDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);

        try {
            Future<String> future = executor.submit(() -> {
                started.countDown();
                try {
                    while (true) {
                        Thread.sleep(100);
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return "stopped cooperatively";
                }
            });

            started.await();
            boolean accepted = future.cancel(true);

            System.out.println("cancel accepted: " + accepted);
            System.out.println("isCancelled: " + future.isCancelled());
            System.out.println("isDone: " + future.isDone());

            try {
                System.out.println(future.get());
            } catch (java.util.concurrent.CancellationException ex) {
                System.out.println("get(): cancelled");
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                executor.awaitTermination(2, TimeUnit.SECONDS);
            }
        }
    }
}
```

Task đang chờ ở `Thread.sleep`, nên `cancel(true)` gửi interrupt và làm Future chuyển sang cancelled nếu yêu cầu thắng cuộc đua với completion. Future không trả chuỗi kết quả nội bộ của Callable qua `get()` sau khi đã bị hủy; `get()` ném `CancellationException`.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| `cancel(true)` chắc chắn giết thread ngay | Nó yêu cầu interrupt nếu implementation biết thread; task phải hợp tác |
| `cancel(false)` không thể hủy task đang chạy | Future có thể được đánh dấu cancelled mà không interrupt; computation vẫn có thể tiếp tục |
| `isDone()` nghĩa là task chạy thành công | Nó cũng true khi task lỗi hoặc bị hủy |
| `isCancelled()` true nghĩa là mọi side effect đã rollback | Nó chỉ phản ánh trạng thái Future bị hủy |
| `cancel()` true nghĩa là computation đã ngừng hoàn toàn | Nó cho biết yêu cầu hủy được chấp nhận, không chứng minh code đã dừng |
| Hủy Future sẽ luôn xóa wrapper khỏi executor queue | Queue cleanup phụ thuộc executor; wrapper đã hủy có thể còn nằm trong queue |
| `get()` luôn trả null sau khi hủy | `get()` ném `CancellationException` |
| `CompletableFuture.cancel(true)` luôn interrupt thread thực thi | Tham số interrupt không điều khiển computation trong implementation CompletableFuture |
| Kiểm tra `isDone()` rồi mới cancel loại bỏ được race | Trạng thái có thể thay đổi giữa hai lời gọi; kiểm tra boolean từ cancel |
| Bắt `InterruptedException` rồi tiếp tục như bình thường là an toàn | Nuốt interrupt có thể khiến task không dừng khi cancellation được yêu cầu |

## 12. Quy tắc áp dụng trong Java hiện đại

- Dùng `cancel(false)` khi chỉ cần hủy Future và không muốn yêu cầu interrupt task đang chạy; nhớ rằng computation có thể vẫn tiếp tục.
- Dùng `cancel(true)` khi muốn yêu cầu task đang chạy phản hồi interrupt và code task đã được thiết kế hợp tác.
- Dùng `isCancelled()` để phân biệt trạng thái hủy; dùng `isDone()` để biết Future đã kết thúc theo bất kỳ cách nào.
- Dùng `get()` để lấy kết quả và xử lý `CancellationException`, `ExecutionException`, `InterruptedException`.
- Không dựa vào cancellation để rollback giao dịch, đóng mọi tài nguyên hoặc xóa task khỏi mọi queue.
- Nếu dùng `CompletableFuture`, đọc đúng hợp đồng cancellation của implementation; không giả định `mayInterruptIfRunning` điều khiển thread.

## Tài liệu tham khảo

- [Java SE 25 API – Future.cancel(boolean)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html#cancel(boolean)) — hợp đồng yêu cầu hủy và tham số interrupt.
- [Java SE 25 API – Future.isCancelled() và Future.isDone()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — ý nghĩa các trạng thái của Future.
- [Java SE 25 API – Future.get()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html#get()) — kết quả và các ngoại lệ khi lấy kết quả.
- [Java SE 25 API – FutureTask](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/FutureTask.html) — implementation Future/RunnableFuture có hỗ trợ cancellation.
- [Java SE 25 API – CompletableFuture.cancel(boolean)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html#cancel(boolean)) — ngữ nghĩa cancellation riêng của CompletableFuture.
- [Java SE 25 API – Thread.interrupt()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#interrupt()) — tín hiệu interrupt và các thao tác interruptible.
