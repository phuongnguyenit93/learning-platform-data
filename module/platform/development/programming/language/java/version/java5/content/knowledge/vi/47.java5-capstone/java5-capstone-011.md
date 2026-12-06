# Kiểm thử hủy tác vụ, dừng bộ thực thi và lỗi từ chối việc

Trong ứng dụng Java thực tế, không phải tác vụ nào đã gửi đến thread pool cũng hoàn thành đúng hạn. Request có thể hết thời gian chờ, người dùng hủy thao tác, dịch vụ bắt đầu shutdown hoặc executor đã đầy hàng đợi. Khi đó, hệ thống phải có hành vi rõ ràng: **hủy tác vụ nào**, **dừng bộ thực thi khi nào**, **xử lý việc bị từ chối ra sao**, và **kiểm thử được các hành vi bất đồng bộ ấy**.

Bài thực hành tổng hợp này tập trung vào ba trục lifecycle:

1. `Future.cancel(false/true)` và khả năng hợp tác với interruption của task.
2. `ExecutorService.shutdown()`, `shutdownNow()` và `awaitTermination()`.
3. `RejectedExecutionException` và các chính sách `RejectedExecutionHandler` khi executor đã shutdown hoặc bão hòa.

Các API trên thuộc `java.util.concurrent`, có từ Java 5 và vẫn áp dụng trong Java hiện đại. Bài dùng code tương thích cú pháp Java 5, không dựa vào `Thread.stop()`, busy-wait, các kỹ thuật buộc dừng thread nguy hiểm hoặc API đã lỗi thời. Bài cũng chỉ rõ khác biệt giữa trạng thái `Future` với việc worker thực sự đã dừng.

## 1. Bối cảnh: tác vụ có vòng đời riêng với executor

Một executor quản lý worker threads và hàng đợi; một `Future` đại diện cho kết quả hoặc trạng thái của một lần submit. Hai đối tượng có vòng đời khác nhau:

```text
Application / request
         |
         | submit Runnable / Callable
         v
  ThreadPoolExecutor
       /        \
 running task   queued task
       \        /
        \      /
         Future
           |
        get / cancel

Executor lifecycle: RUNNING -> SHUTDOWN / STOP -> TERMINATED
Task outcome: completed / failed / cancelled
```

Một request có thể hủy Future của nó mà không được quyền shutdown pool dùng chung. Ngược lại, khi component sở hữu pool dừng, nó có thể từ chối mọi task mới và yêu cầu các task đang chạy kết thúc. Đây là hai quyết định khác nhau, phải được thiết kế và kiểm thử độc lập.

### Mục tiêu đầu ra

Sau bài học, người học có thể:

- Giải thích chính xác ý nghĩa của `cancel(false)`, `cancel(true)`, `isCancelled()` và `isDone()`.
- Viết task xử lý `InterruptedException`, giữ nhất quán trạng thái và giải phóng tài nguyên.
- Phân biệt shutdown có trật tự và yêu cầu dừng ngay.
- Tạo `ThreadPoolExecutor` có hàng đợi giới hạn, quan sát lỗi reject theo cách xác định.
- Kiểm thử concurrency bằng `CountDownLatch` và timeout hữu hạn thay vì `Thread.sleep()` để đoán thứ tự thực thi.
- Bảo đảm bài test không làm rò rỉ worker thread khi assertion thất bại.

## 2. Các trạng thái và method cần phân biệt

| Thành phần | API | Ý nghĩa |
| --- | --- | --- |
| Task | `Future.isDone()` | Future đã kết thúc về mặt trạng thái: thành công, lỗi hoặc hủy |
| Task | `Future.isCancelled()` | Future đã được đánh dấu hủy |
| Task | `Future.cancel(false)` | Thử hủy Future; không yêu cầu interrupt thread đang chạy |
| Task | `Future.cancel(true)` | Thử hủy Future và cho phép interrupt thread đang chạy |
| Task | `Future.get()` | Lấy kết quả; có thể ném ExecutionException, CancellationException hoặc InterruptedException |
| Pool | `ExecutorService.shutdown()` | Không nhận task mới; vẫn xử lý những task đã nhận |
| Pool | `ExecutorService.shutdownNow()` | Cố gắng interrupt task chạy và trả danh sách task chưa bắt đầu |
| Pool | `ExecutorService.awaitTermination()` | Chờ pool kết thúc tối đa một khoảng thời gian |
| Pool | `ExecutorService.isShutdown()` | Đã bắt đầu quy trình shutdown |
| Pool | `ExecutorService.isTerminated()` | Đã chấm dứt mọi task sau yêu cầu shutdown |

Không suy diễn `future.isDone() == true` thành “thread đã ngừng chạy”. Sau `cancel(true)` hoặc `cancel(false)` thành công, Future có thể báo done/cancelled trong khi code của task còn đang xử lý tín hiệu hủy hoặc thực thi phần `finally`.

Tương tự, `executor.isShutdown()` không đồng nghĩa `executor.isTerminated()`. Một pool đã shutdown vẫn có thể còn task đang chạy hoặc đang chờ trong queue.

## 3. Cancellation là yêu cầu hợp tác, không phải cưỡng bức dừng

Hai dạng hủy thường gặp:

```java
Future<String> future = executor.submit(task);

boolean cancelled = future.cancel(false);
// Không yêu cầu ngắt thread đang chạy.

// Hoặc trong một nhánh xử lý khác:
boolean requestedInterrupt = future.cancel(true);
// Cho phép ngắt thread nếu task đang chạy.
```

Giá trị boolean cho biết lời gọi cancel có chuyển Future sang trạng thái hủy được hay không. `cancel()` có thể trả `false` nếu computation đã hoàn tất hoặc đã bị hủy. Khi cancel thành công, `isCancelled()` và `isDone()` sẽ trả true; `get()` ném `CancellationException`.

Nhưng `cancel(true)` không bảo đảm task đã dừng ở thời điểm method trả về:

- Task có thể đang ở bước xử lý sau khi nhận interrupt.
- Task có thể không kiểm tra cờ interrupt.
- Một số thao tác I/O hoặc thư viện bên ngoài không phản ứng ngay với interrupt.
- Task có thể cần hoàn tất `finally` hoặc đóng tài nguyên.

`cancel(false)` có thể hủy Future của task đã được nhận nhưng chưa chạy; nếu task đã chạy, lời gọi vẫn có thể đánh dấu Future là cancelled trong khi computation tiếp tục chạy vì không có yêu cầu interrupt. Do đó, đừng dùng `isCancelled()` để chứng minh chắc chắn công việc bên trong đã ngừng.

## 4. Thiết kế tác vụ tôn trọng interruption

Một task hợp tác với hủy nên có điểm chờ interruptible hoặc kiểm tra interrupt định kỳ:

```java
public final class CooperativeTask implements Callable<String> {

    public String call() throws Exception {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doSmallChunk();
                TimeUnit.MILLISECONDS.sleep(10L);
            }
            return "stopped";
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return "interrupted";
        } finally {
            releaseResources();
        }
    }

    private void doSmallChunk() {
        // Công việc nhỏ có thể tạm dừng an toàn.
    }

    private void releaseResources() {
        // Đóng tài nguyên do task sở hữu.
    }
}
```

Đây là ví dụ giải thích lifecycle, không phải lời khuyên dùng sleep làm cơ chế điều phối production. Trong ứng dụng thực, ưu tiên API blocking có timeout, polling có giới hạn hoặc cơ chế báo hủy phù hợp thư viện đang sử dụng.

Nếu `InterruptedException` được xử lý tại nơi không thể ném tiếp, gọi `Thread.currentThread().interrupt()` để khôi phục tín hiệu và rời vòng xử lý. Nếu signature cho phép, có thể truyền exception lên caller thay vì tự xử lý. Đừng catch rồi bỏ qua interrupt.

Với code CPU-bound chạy vòng lặp dài, cần kiểm tra `Thread.currentThread().isInterrupted()` tại những điểm đủ thường xuyên. Nếu task ghi dữ liệu bên ngoài, hãy thiết kế idempotency/transaction và kiểm tra ranh giới commit: một Future bị cancel không có nghĩa side effect đã được rollback.

## 5. shutdown khác shutdownNow ở điểm nào?

### shutdown() — đóng có trật tự

`shutdown()`:

- Ngừng nhận task mới.
- Giữ những task đã submit, bao gồm task đang chạy và task chờ.
- Cho phép chúng hoàn tất theo cơ chế executor.
- Không tự gửi interrupt tới các task đang chạy.

```java
executor.shutdown();

if (!executor.awaitTermination(5L, TimeUnit.SECONDS)) {
    System.out.println("Van con task chua ket thuc");
}
```

### shutdownNow() — yêu cầu dừng nhanh

`shutdownNow()`:

- Cố gắng interrupt các worker đang chạy.
- Dừng xử lý thêm tác vụ chờ ở hàng đợi.
- Trả về `List<Runnable>` chứa các tác vụ chưa bắt đầu thực thi.
- Không bảo đảm các task chạy đang dừng được ngay.

```java
List<Runnable> neverStarted = executor.shutdownNow();
System.out.println("Chua bat dau: " + neverStarted.size());
```

Một điểm quan trọng: khi dùng `submit()`, task chờ thường được bọc trong `FutureTask`. `shutdownNow()` trả các wrapper còn trong queue nhưng **không bảo đảm tự chuyển mọi Future tương ứng sang cancelled**. Nếu caller vẫn giữ Future của task chưa bắt đầu, hãy quản lý/hủy Future đó theo policy để tránh người chờ gọi `get()` vô hạn.

Nếu pool thuộc component dùng chung, request không được tự gọi `shutdown()` hay `shutdownNow()`. Request chỉ nên hủy các Future thuộc quyền nó; component owner quản lý vòng đời executor.

## 6. RejectedExecutionException xảy ra khi nào?

`ThreadPoolExecutor` có thể từ chối tác vụ:

1. Pool đã bắt đầu shutdown, nên không chấp nhận task mới.
2. Pool đang RUNNING nhưng đã đạt giới hạn worker và hàng đợi không còn chỗ, dưới một rejection policy từ chối.

Ví dụ pool cố ý giới hạn 1 worker, 1 vị trí queue:

```java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
        1,
        1,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(1),
        new ThreadPoolExecutor.AbortPolicy());
```

Khi một task đang chạy và một task khác nằm trong queue, task thứ ba bị `AbortPolicy` từ chối bằng `RejectedExecutionException`.

Lỗi được ném ngay ở bước `execute()` hoặc `submit()`, **không phải** một `ExecutionException` chỉ xuất hiện khi gọi `Future.get()`. Caller phải bắt lỗi ở nơi submit để trả phản hồi hoặc chuyển sang fallback/backpressure phù hợp.

Thread pool với bounded queue và rejection policy rõ ràng giúp giới hạn tải; `Executors.newFixedThreadPool(n)` dùng hàng đợi không giới hạn theo mặc định, nên không phù hợp làm minh họa test saturation bằng queue đầy.

## 7. Rejection policies và hành vi cần kiểm thử

| RejectedExecutionHandler | Hành vi | Lưu ý |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Dễ quan sát, phù hợp khi caller phải xử lý overload |
| `CallerRunsPolicy` | Nếu executor còn RUNNING, thực thi task trong thread gọi submit | Tạo backpressure nhưng có thể chặn thread request/event loop; khi shutdown có thể bỏ task |
| `DiscardPolicy` | Bỏ task mà không báo lỗi | Dễ gây mất tác vụ, đặc biệt nguy hiểm nếu caller chờ Future |
| `DiscardOldestPolicy` | Loại task đầu queue rồi thử submit lại | Có thể làm mất task cũ; không hợp với công việc bắt buộc |

Các policy này có từ Java 5, nhưng **không nên dùng chính sách im lặng làm mặc định** cho công việc cần kết quả hoặc tính toàn vẹn. Với `submit()`, cơ chế discard có thể khiến Future của task bị bỏ rơi không bao giờ hoàn tất; caller bị kẹt khi `get()` nếu không có timeout và bookkeeping.

Trong bài thực hành, dùng `AbortPolicy` vì dễ chứng minh: submission thành công hoặc có exception cụ thể. Production cần quyết định rõ trả lỗi quá tải, retry có giới hạn, giới hạn đầu vào hay thực thi đồng bộ có chủ đích.

## 8. Kiểm thử concurrency: dùng latch thay vì sleep đoán thời điểm

Một kiểm thử bất đồng bộ không nên dựa vào:

```java
pool.submit(task);
Thread.sleep(100L);
// Hy vọng task đã bắt đầu đúng lúc.
```

Trên máy chậm hoặc CI chịu tải, 100 ms không bảo đảm task đã chạy. Trên máy nhanh, sleep chỉ làm test chậm vô ích.

`CountDownLatch` là công cụ Java 5 phù hợp để điều phối tình huống kiểm thử:

```java
final CountDownLatch started = new CountDownLatch(1);
final CountDownLatch release = new CountDownLatch(1);

Future<?> future = pool.submit(new Runnable() {
    public void run() {
        started.countDown();
        try {
            release.await();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
});

if (!started.await(2L, TimeUnit.SECONDS)) {
    throw new AssertionError("Task did not start");
}

// Từ đây biết chắc task đã đi tới started.countDown().
release.countDown();
```

Trong test thực tế, phải đặt `release.countDown()` trong `finally` để không làm worker treo khi assertion thất bại. Mọi `await()` trong test nên có timeout hữu hạn; test không được chờ vô thời hạn.

Latch xác nhận quan hệ thứ tự sự kiện, không dựa vào tốc độ CPU. Tuy nhiên, ngay cả test có latch vẫn phải xét race giữa thời điểm hủy và thời điểm worker kết thúc.

## 9. Bộ bài test capstone hoàn chỉnh (Java 5)

Chương trình sau kiểm tra sáu tình huống:

1. Hủy task đang chạy bằng `cancel(true)` và xác minh worker đã nhận interrupt.
2. `cancel(false)` khi task đang chạy đánh dấu Future cancelled nhưng **không** dừng worker.
3. Hủy task còn trong queue trước khi nó bắt đầu.
4. `shutdown()` tiếp tục thực hiện task đã nhận nhưng từ chối task mới.
5. `shutdownNow()` interrupt worker, trả task chưa chạy và không tự hủy Future của task được trả về.
6. Pool đã bão hòa từ chối task mới qua `RejectedExecutionException`.

Mọi test có bước cleanup trong `finally`, giới hạn thời gian chờ và không dùng sleep để đồng bộ.

Tạo tệp minh họa `ExecutorLifecycleCapstone.java` với nội dung:

```java
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ExecutorLifecycleCapstone {

    private ExecutorLifecycleCapstone() {
    }

    public static void main(String[] args) throws Exception {
        testCancelRunningWithInterrupt();
        testCancelRunningWithoutInterrupt();
        testCancelQueuedBeforeStart();
        testGracefulShutdownAndRejection();
        testShutdownNowDrainsQueue();
        testRejectionWhenSaturated();
        System.out.println("ALL LIFECYCLE TESTS PASSED");
    }

    private static ThreadPoolExecutor newPool() {
        return new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<Runnable>(1),
                new ThreadPoolExecutor.AbortPolicy());
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void await(CountDownLatch latch, String name)
            throws InterruptedException {
        check(latch.await(2L, TimeUnit.SECONDS),
                "Timeout waiting for " + name);
    }

    private static void cleanup(ThreadPoolExecutor pool)
            throws InterruptedException {
        pool.shutdownNow();
        check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                "Executor did not terminate");
    }

    private static void testCancelRunningWithInterrupt()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final CountDownLatch interrupted = new CountDownLatch(1);

        try {
            Future<String> future = pool.submit(
                    new Callable<String>() {
                public String call() {
                    entered.countDown();
                    try {
                        gate.await();
                        return "normally-completed";
                    } catch (InterruptedException e) {
                        interrupted.countDown();
                        Thread.currentThread().interrupt();
                        return "interrupted";
                    }
                }
            });

            await(entered, "running task");
            check(future.cancel(true),
                    "cancel(true) must succeed while blocked");
            check(future.isCancelled() && future.isDone(),
                    "Future should be cancelled and done");

            try {
                future.get();
                throw new AssertionError(
                        "Cancelled Future.get must fail");
            } catch (CancellationException expected) {
                // Expected: cancellation is visible to the caller.
            }

            await(interrupted, "worker interrupt");
            System.out.println("PASS cancel(true)");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testCancelRunningWithoutInterrupt()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final CountDownLatch exited = new CountDownLatch(1);

        try {
            Future<?> future = pool.submit(new Runnable() {
                public void run() {
                    entered.countDown();
                    try {
                        gate.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    } finally {
                        exited.countDown();
                    }
                }
            });

            await(entered, "non-interruptible cancellation case");
            check(future.cancel(false),
                    "cancel(false) should mark Future cancelled");
            check(future.isDone() && future.isCancelled(),
                    "Future should report cancelled");
            check(exited.getCount() == 1L,
                    "Worker should still be blocked at the gate");

            gate.countDown();
            await(exited, "task exit after releasing gate");
            System.out.println("PASS cancel(false) while running");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testCancelQueuedBeforeStart()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final AtomicInteger queuedRuns = new AtomicInteger(0);

        try {
            Future<?> first = pool.submit(new Runnable() {
                public void run() {
                    entered.countDown();
                    try {
                        gate.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

            await(entered, "first task");
            Future<?> queued = pool.submit(new Runnable() {
                public void run() {
                    queuedRuns.incrementAndGet();
                }
            });

            check(queued.cancel(false),
                    "Queued Future should be cancellable");
            gate.countDown();
            pool.shutdown();
            check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                    "Pool must finish accepted work");
            check(queued.isCancelled() && queued.isDone(),
                    "Queued Future should remain cancelled");
            check(queuedRuns.get() == 0,
                    "Cancelled queued task must not run");
            first.get(2L, TimeUnit.SECONDS);
            System.out.println("PASS cancel queued task");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testGracefulShutdownAndRejection()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);

        try {
            Future<String> first = pool.submit(
                    new Callable<String>() {
                public String call() throws Exception {
                    entered.countDown();
                    gate.await();
                    return "first";
                }
            });

            await(entered, "graceful-shutdown worker");
            Future<String> second = pool.submit(
                    new Callable<String>() {
                public String call() {
                    return "second";
                }
            });

            pool.shutdown();
            check(pool.isShutdown(),
                    "shutdown state should be visible");
            check(!pool.isTerminated(),
                    "Running task has not finished");

            try {
                pool.execute(new Runnable() {
                    public void run() {
                        throw new AssertionError("Must not execute");
                    }
                });
                throw new AssertionError(
                        "Submission after shutdown must reject");
            } catch (RejectedExecutionException expected) {
                // Expected: executor no longer accepts new tasks.
            }

            gate.countDown();
            check("first".equals(
                    first.get(2L, TimeUnit.SECONDS)),
                    "First accepted task must finish");
            check("second".equals(
                    second.get(2L, TimeUnit.SECONDS)),
                    "Queued accepted task must finish");
            check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                    "Pool should terminate after accepted tasks");
            check(pool.isTerminated(),
                    "Pool should be terminated");
            System.out.println("PASS graceful shutdown");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testShutdownNowDrainsQueue()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final CountDownLatch interrupted = new CountDownLatch(1);
        final AtomicInteger queuedRuns = new AtomicInteger(0);

        try {
            Future<String> running = pool.submit(
                    new Callable<String>() {
                public String call() {
                    entered.countDown();
                    try {
                        gate.await();
                        return "released";
                    } catch (InterruptedException e) {
                        interrupted.countDown();
                        Thread.currentThread().interrupt();
                        return "interrupted";
                    }
                }
            });

            await(entered, "worker before shutdownNow");
            Future<String> queued = pool.submit(
                    new Callable<String>() {
                public String call() {
                    queuedRuns.incrementAndGet();
                    return "queued";
                }
            });

            List<Runnable> neverStarted = pool.shutdownNow();
            check(neverStarted.size() == 1,
                    "One queued task should be drained");
            await(interrupted, "shutdownNow interrupt");
            check(queuedRuns.get() == 0,
                    "Drained task must not execute");
            check(!queued.isDone(),
                    "Drained Future is not auto-cancelled");
            check(queued.cancel(false),
                    "Caller must settle drained Future");
            check(queued.isCancelled(),
                    "Drained Future should now be cancelled");
            check("interrupted".equals(
                    running.get(2L, TimeUnit.SECONDS)),
                    "Worker should have observed interrupt");
            check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                    "Pool should finish interrupt handling");
            System.out.println("PASS shutdownNow drains queue");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }

    private static void testRejectionWhenSaturated()
            throws Exception {
        ThreadPoolExecutor pool = newPool();
        final CountDownLatch entered = new CountDownLatch(1);
        final CountDownLatch gate = new CountDownLatch(1);
        final AtomicInteger queuedRuns = new AtomicInteger(0);

        try {
            Future<?> running = pool.submit(new Runnable() {
                public void run() {
                    entered.countDown();
                    try {
                        gate.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

            await(entered, "worker occupying sole thread");
            Future<?> queued = pool.submit(new Runnable() {
                public void run() {
                    queuedRuns.incrementAndGet();
                }
            });

            try {
                pool.submit(new Runnable() {
                    public void run() {
                        throw new AssertionError("Must be rejected");
                    }
                });
                throw new AssertionError(
                        "Saturated pool must reject third task");
            } catch (RejectedExecutionException expected) {
                // AbortPolicy rejects at submit time.
            }

            check(!pool.isShutdown(),
                    "Saturation rejection is not shutdown");
            gate.countDown();
            running.get(2L, TimeUnit.SECONDS);
            queued.get(2L, TimeUnit.SECONDS);
            check(queuedRuns.get() == 1,
                    "Previously accepted queued task must run");
            pool.shutdown();
            check(pool.awaitTermination(2L, TimeUnit.SECONDS),
                    "Pool should terminate after accepted tasks");
            System.out.println("PASS saturation rejection");
        } finally {
            gate.countDown();
            cleanup(pool);
        }
    }
}
```

### Cách dùng ví dụ

Lưu class vào `ExecutorLifecycleCapstone.java`, sau đó biên dịch và chạy trên JDK tương thích:

```text
javac ExecutorLifecycleCapstone.java
java ExecutorLifecycleCapstone
```

Kết quả kỳ vọng trên môi trường chạy bình thường:

```text
PASS cancel(true)
PASS cancel(false) while running
PASS cancel queued task
PASS graceful shutdown
PASS shutdownNow drains queue
PASS saturation rejection
ALL LIFECYCLE TESTS PASSED
```

Các mốc 2 giây trong ví dụ là giới hạn an toàn cho bài test, không phải giá trị bắt buộc cho mọi hệ thống. Trên CI quá tải, test có thể báo timeout dù code đúng; hãy chọn timeout test hợp lý theo môi trường và theo dõi nguyên nhân thay vì thêm sleep cố định để “vá” race.

## 10. Phân tích các assertion quan trọng

### Test cancel(true)

`entered` bảo đảm task đã bắt đầu và đang đi tới điểm chờ. `cancel(true)` đưa Future vào cancelled state, còn `interrupted` xác nhận worker thực sự bắt được `InterruptedException`. Hai assertion tách riêng vì Future state và worker lifecycle khác nhau.

Việc `future.get()` ném `CancellationException` chứng minh caller không thể nhận giá trị bình thường từ Future bị hủy, ngay cả khi method `call()` sau đó có cố trả một chuỗi.

### Test cancel(false) khi task đang chạy

`gate` chưa được mở nên task vẫn ở trong `await()`. Sau khi `cancel(false)` thành công, `Future.isDone()` và `isCancelled()` là true nhưng `exited.getCount() == 1` vẫn đúng. Đây là kiểm thử trực tiếp để tránh suy diễn “Future đã hủy tức worker đã dừng”.

### Test task đang chờ trong queue

Một worker bị chặn có chủ đích, task thứ hai chắc chắn ở queue vì pool chỉ có một worker. `cancel(false)` khiến wrapper của task thứ hai không chạy phần `Runnable.run()`. Sau khi mở gate và shutdown graceful, `queuedRuns` phải vẫn bằng 0.

### Test shutdown graceful

Task thứ hai được submit khi pool còn RUNNING, nên phải được chạy dù gọi `shutdown()` sau đó. Task submit sau shutdown bị `AbortPolicy` từ chối. Bài test chứng minh hai hợp đồng: *đã nhận thì tiếp tục xử lý* và *đã shutdown thì không nhận thêm*.

### Test shutdownNow

Task đang chạy phải nhận interrupt, task ở queue xuất hiện trong `List<Runnable>` được trả về. Future của task queue còn unfinished cho đến khi caller chủ động `cancel(false)`. Đây là một nguồn gây treo `Future.get()` nếu ứng dụng quên xử lý.

### Test rejection do bão hòa

Pool vẫn RUNNING, nhưng một worker đang bận và queue chỉ chứa được một task. `submit()` thứ ba ném `RejectedExecutionException` ngay. Sau khi mở gate, hai task đã được chấp nhận vẫn chạy bình thường; rejection do overload không ngầm shutdown executor.

## 11. Ma trận kiểm thử và trạng thái kỳ vọng

| Tình huống | Future của task | Worker / queue | Điều cần assert |
| --- | --- | --- | --- |
| Chạy xong bình thường | Done, không cancelled | Worker kết thúc task | get trả result |
| Task ném exception | Done, không cancelled | Worker kết thúc task | get ném ExecutionException |
| Cancel queued task | Cancelled, done | Code task không chạy | Counter side effect bằng 0 |
| Cancel running, mayInterrupt=true | Cancelled, done | Có thể nhận interrupt; cleanup vẫn cần thời gian | Latch worker nhận interrupt |
| Cancel running, mayInterrupt=false | Cancelled, done | Task có thể tiếp tục chạy | Worker chưa thoát trước khi mở gate |
| Graceful shutdown | Future đã nhận tiếp tục được xử lý | Queue được drain bằng worker | isShutdown trước, isTerminated sau |
| ShutdownNow | Running có thể bị interrupt; queued Future có thể chưa done | Queue task chưa chạy được trả về | Caller settle/cancel Future chờ |
| Reject do saturated | Không có Future được trả cho submission bị reject | Pool vẫn RUNNING | RejectedExecutionException ở submit |
| Reject sau shutdown | Không có Future cho task mới | Pool không nhận task mới | RejectedExecutionException ở execute |

Ma trận cần được áp dụng cho các ranh giới timing thực tế. Không assert rằng executor phải xử lý mọi race theo đúng một thứ tự duy nhất khi specification cho phép nhiều thứ tự. Hãy dùng latch để cưỡng định những điều kiện tiền đề mà test thực sự cần.

## 12. Kiểm thử đường lỗi và timeout

Ngoài sáu test chính, nên có thêm các kiểm thử sau trong project thực tế:

- **Task thất bại:** `Callable` ném `IllegalStateException`; `Future.get()` ném `ExecutionException`, còn `getCause()` giữ lỗi gốc.
- **Consumer timeout:** `Future.get(50L, TimeUnit.MILLISECONDS)` có thể ném `TimeoutException`; Future chưa tự cancel.
- **Consumer bị interrupt:** thread đang chờ `get()` hoặc `awaitTermination()` nhận `InterruptedException`; tầng gọi cleanup và bảo toàn tín hiệu interrupt.
- **Task không hợp tác:** task bỏ qua interrupt; `shutdownNow()` không bảo đảm pool kết thúc ngay. Test phải có escape hatch để không làm treo JVM kiểm thử.
- **Task có side effect:** yêu cầu hủy đến sau khi task đã commit; trạng thái nghiệp vụ phải nhất quán và có idempotency key hoặc transaction phù hợp.
- **Nhiều caller submit đồng thời:** admission control/rejection không làm mất accounting, không trả success cho task chưa được nhận.
- **Repeated shutdown:** gọi shutdown nhiều lần không được làm hỏng tài nguyên hoặc khiến logic cleanup ném lỗi không cần thiết.

Không test việc nhận interrupt bằng cách chỉ chờ `Future.isCancelled()`. Dùng tín hiệu riêng từ worker và bounded await để xác minh điều cần chứng minh.

## 13. Khi nào Future.get được phép chờ?

`Future.get()` không có timeout có thể chờ vô hạn nếu computation chưa kết thúc. Với task chờ mạng, khóa hoặc hàng đợi, điều này rất nguy hiểm trong request thread:

```java
Future<Result> future = executor.submit(task);

try {
    Result value = future.get(200L, TimeUnit.MILLISECONDS);
    use(value);
} catch (TimeoutException e) {
    future.cancel(true);
    recordTimeout();
}
```

Ví dụ diễn giải policy, không tự bảo đảm timeout của I/O bên trong task. Khi muốn một deadline chung cho nhiều Future, dùng một mốc `nanoTime()` rồi tính thời gian còn lại thay vì gọi đầy đủ 200 ms cho từng Future.

Một Future được trả về từ `submit()` có thể không bao giờ complete nếu task bị discard im lặng bởi rejection policy hoặc đã bị lấy ra bằng `shutdownNow()` nhưng không được cancel. Do đó, dùng `AbortPolicy` khi muốn submission failure được báo ngay, và luôn theo dõi các Future đã submit.

## 14. Tối ưu độ tin cậy của test, không đoán lịch CPU

Các công cụ sau hỗ trợ kiểm thử xác định:

| Công cụ | Dùng khi | Lưu ý |
| --- | --- | --- |
| `CountDownLatch` | Cố định mốc “đã bắt đầu”, “được phép tiếp tục”, “đã nhận interrupt” | Dùng timeout cho await; mở gate trong finally |
| `AtomicInteger` | Đếm side effect hoặc số lần task chạy | Chỉ chứng minh số lần; không thay thế đồng bộ lifecycle |
| `Future.get(timeout, unit)` | Chờ kết quả có giới hạn | Timeout không tự cancel task |
| `ExecutorService.awaitTermination()` | Xác minh worker đã ngừng sau shutdown | Đảm bảo đã gọi shutdown trước |
| `ThreadPoolExecutor` với bounded queue | Tạo điều kiện reject có thể lặp lại | Dùng AbortPolicy để quan sát lỗi |
| `RejectedExecutionException` | Kiểm tra contract từ chối việc | Catch tại thời điểm submit/execute |

Không kiểm thử số lần scheduler context switch, thời điểm tuyệt đối tác vụ nhận CPU hay thứ tự completion khi không có đồng bộ bảo đảm. Các chi tiết đó không nằm trong hợp đồng của ExecutorService và có thể thay đổi theo JVM/OS.

Không đẩy toàn bộ verification vào polling `Thread.sleep()` liên tục. Nếu cần quan sát sự kiện, hãy dùng latch hoặc cơ chế callback để test có quan hệ happens-before rõ ràng.

## 15. Thiết kế shutdown trong ứng dụng thật

Một ứng dụng thường có nhiều loại executor:

- **Per-operation executor:** do một operation tự tạo và tự đóng. Chỉ hợp lý nếu chi phí tạo/dừng thấp và số lần sử dụng được kiểm soát.
- **Service-owned executor:** phục vụ một component trong suốt lifecycle. Component đóng pool khi dừng service.
- **Application-wide shared executor:** phục vụ nhiều module. Một request không được shutdown; app orchestrator/owner quyết định thứ tự dừng.

Quy trình shutdown có giới hạn:

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(5L, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        accountForNeverStarted(neverStarted);
        if (!executor.awaitTermination(5L, TimeUnit.SECONDS)) {
            logIncompleteShutdown();
        }
    }
} catch (InterruptedException e) {
    List<Runnable> neverStarted = executor.shutdownNow();
    accountForNeverStarted(neverStarted);
    Thread.currentThread().interrupt();
}
```

`accountForNeverStarted()` và `logIncompleteShutdown()` là hàm nghiệp vụ minh họa, không phải method của JDK. Trong production, chúng cần xử lý yêu cầu đã được nhận nhưng chưa thực thi, cập nhật trạng thái task và giải quyết các Future còn chờ.

Không bao giờ gọi `Thread.stop()` để cố ép dừng worker. Đây là API nguy hiểm, không phù hợp cho xử lý concurrency an toàn. Thay vào đó, dùng interruption hợp tác, timeout tầng I/O, cơ chế đóng tài nguyên và giới hạn thời gian shutdown.

## 16. Các lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `cancel(true)` chắc chắn dừng thread ngay | Future cancelled nhưng side effect có thể tiếp tục | Thiết kế task cooperative, kiểm tra worker exit riêng |
| Nghĩ `cancel(false)` không thể cancel task đang chạy | Nhầm Future state với computation | Kiểm tra isCancelled và worker lifecycle độc lập |
| Coi `isDone()` đồng nghĩa đã dọn mọi tài nguyên | Cleanup có thể còn đang diễn ra | Chờ tín hiệu worker exit hoặc pool termination phù hợp |
| Bắt `InterruptedException` rồi bỏ qua | Task không dừng theo tín hiệu | Truyền exception hoặc khôi phục interrupt status và thoát |
| Dùng `shutdown()` khi muốn hủy toàn bộ tác vụ | Các task đã nhận vẫn chạy | Chọn shutdownNow/cancel theo policy |
| Nghĩ `shutdownNow()` ép dừng worker | Task không hợp tác có thể tiếp tục | Tách yêu cầu interrupt khỏi bảo đảm dừng |
| Không xử lý danh sách `shutdownNow()` trả về | Task chưa bắt đầu bị quên, Future còn chờ | Accounting và cancel Future tương ứng |
| Gọi `shutdownNow()` trên pool dùng chung từ request | Các request khác thất bại | Pool owner quản lý shutdown |
| Test bằng `Thread.sleep()` đoán scheduler | Flaky trên CI | Dùng CountDownLatch và bounded await |
| Test chờ latch vô hạn | Test suite treo | Mọi await có timeout; finally mở gate |
| Chỉ test rejection sau shutdown | Không phát hiện overload khi queue đầy | Test riêng saturated RUNNING pool |
| Dùng queue không giới hạn trong test saturation | Không tạo được rejection do queue đầy | Dùng ArrayBlockingQueue dung lượng nhỏ |
| Nuốt `RejectedExecutionException` và báo success | Mất việc không được nhận | Xử lý ngay tại submit, trả backpressure/failure |
| Dùng `DiscardPolicy` với Future cần kết quả | Future có thể không hoàn tất | Dùng chính sách báo lỗi rõ ràng |
| Tăng số thread vô hạn để tránh reject | Quá tải bộ nhớ/CPU | Admission control và giới hạn queue/worker |

## 17. Bài tập mở rộng

### Bài 1 — Cancel khi task đã hoàn tất

Gọi `cancel(true)` sau khi `Future.get()` đã lấy kết quả thành công. Kết quả cancel dự kiến là gì?

**Gợi ý:** Future đã hoàn tất nên cancel trả false, không chuyển sang cancelled.

### Bài 2 — Exception trong Callable

Sửa một `Callable` trong ví dụ để ném exception. Xác minh `Future.get()` ném `ExecutionException` và `getCause()` giữ nguyên loại lỗi gốc.

### Bài 3 — Task không hợp tác

Thêm một task CPU-bound bỏ qua interrupt. Quan sát rằng `cancel(true)` không tự ép code đó dừng. Thiết kế test có tín hiệu thoát độc lập để không treo JVM.

### Bài 4 — Rejection từ execute và submit

Trong test saturation, thử cả `execute()` và `submit()`. Kiểm tra lỗi `RejectedExecutionException` xuất hiện ở bước nộp task, không phải lúc đọc result.

### Bài 5 — Shutdown có deadline chung

Viết method dừng nhiều executor theo một deadline tổng, dùng `System.nanoTime()` và `awaitTermination(remaining, NANOSECONDS)` thay vì cấp nguyên timeout cho từng executor.

### Bài 6 — Đếm Future còn chờ sau shutdownNow

Giữ mapping giữa task ID và Future. Sau `shutdownNow()`, cập nhật trạng thái “not started”, yêu cầu hủy các Future của task chưa được chạy, rồi trả báo cáo tổng hợp.

### Bài 7 — CallerRunsPolicy

Đổi sang `CallerRunsPolicy` trong môi trường test, xác nhận task có thể chạy trên caller thread khi pool bão hòa. Sau đó kiểm tra hành vi khi pool đã shutdown và đánh giá vì sao policy này không phù hợp cho event-loop thread.

### Bài 8 — Idempotent cleanup

Gọi cleanup hai lần khi task đã xong hoặc executor đã terminated. Đảm bảo không rò rỉ resource, không phát sinh lỗi vô nghĩa và không reset trạng thái nghiệp vụ đã commit.

## 18. Checklist nghiệm thu

- [ ] Test xác nhận `cancel(true)` và worker nhận interrupt là hai sự kiện riêng.
- [ ] Test xác nhận `cancel(false)` có thể đánh dấu Future cancelled trong khi task chưa thoát.
- [ ] Task đang chờ bị cancel sẽ không chạy phần code nghiệp vụ.
- [ ] `shutdown()` từ chối task mới nhưng cho phép task đã nhận hoàn tất.
- [ ] `shutdownNow()` trả task chưa bắt đầu; các Future tương ứng được settle theo policy.
- [ ] Test saturation dùng pool/queue bounded và bắt `RejectedExecutionException`.
- [ ] Mọi latch và Future wait trong test đều có timeout.
- [ ] Mọi gate được giải phóng trong `finally`, pool được cleanup dù test thất bại.
- [ ] Không sử dụng `Thread.stop()` hoặc thao tác cưỡng ép thread nguy hiểm.
- [ ] Request chỉ hủy task sở hữu, không shutdown pool dùng chung.
- [ ] Việc hủy không bị nhầm thành rollback side effect.
- [ ] Test không giả định thứ tự scheduler nếu chưa được ràng buộc bởi synchronization.

## Ghi nhớ

- `Future.cancel()` thay đổi trạng thái Future; `cancel(true)` chỉ yêu cầu interruption hợp tác, không bảo đảm thread dừng ngay.
- `cancel(false)` có thể khiến Future báo cancelled trong khi computation đang chạy; `isDone()` không phải bằng chứng worker đã thoát.
- `shutdown()` dừng nhận việc mới nhưng xử lý task đã nhận; `shutdownNow()` cố interrupt và trả các task chưa bắt đầu.
- `shutdownNow()` không tự giải quyết mọi Future của task nằm trong queue; caller phải quản lý handle và trạng thái nghiệp vụ.
- `RejectedExecutionException` xảy ra tại submit/execute khi `AbortPolicy` từ chối vì shutdown hoặc quá tải.
- Dùng pool bounded, `CountDownLatch`, `Future.get(timeout, unit)` và `awaitTermination()` để kiểm thử có thể lặp lại.
- Mọi test concurrency phải có timeout hữu hạn và cleanup trong `finally` để tránh treo suite.
- Không dùng rejection policy im lặng cho công việc cần xác nhận; backpressure cần được thiết kế ở biên nhận việc.
- Các API `Future`, `ExecutorService`, `ThreadPoolExecutor`, `CountDownLatch` và `AtomicInteger` đều có từ Java 5 và vẫn hữu ích trên JDK hiện đại.
