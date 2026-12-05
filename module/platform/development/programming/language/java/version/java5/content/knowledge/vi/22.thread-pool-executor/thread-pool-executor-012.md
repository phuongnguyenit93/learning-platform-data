# Các điểm mở rộng `beforeExecute`, `afterExecute` và `terminated`

## 1. Bối cảnh và mục tiêu

`ThreadPoolExecutor` là bộ thực thi nền tảng trong gói `java.util.concurrent`. Ngoài việc quản lý worker, hàng đợi và vòng đời tác vụ, lớp này còn cung cấp ba phương thức protected để lớp con bổ sung hành vi ở các mốc trong vòng đời của pool:

- `beforeExecute(Thread, Runnable)` chạy trên worker ngay trước khi worker thực thi một tác vụ.
- `afterExecute(Runnable, Throwable)` chạy trên worker sau khi phương thức `run()` của tác vụ kết thúc.
- `terminated()` chạy khi executor đã chuyển sang trạng thái kết thúc.

Các hook này vẫn hữu ích trong Java hiện đại khi cần ghi log, đo thời gian xử lý, thu thập số liệu, kiểm tra lỗi tác vụ hoặc giải phóng tài nguyên gắn với executor. Chúng là điểm mở rộng ở cấp **bộ thực thi**, không phải callback nghiệp vụ cho từng tác vụ.

Sau bài học, bạn có thể:

- Xác định thời điểm và luồng gọi từng hook.
- Viết lớp con `ThreadPoolExecutor` để đo thời gian, số tác vụ và lỗi.
- Hiểu vì sao `afterExecute` có thể nhận `null` dù tác vụ gửi bằng `submit()` đã thất bại.
- Phân biệt ngoại lệ do tác vụ gây ra với ngoại lệ bị lưu trong `Future`.
- Tránh làm worker chết vì hook ném lỗi hoặc làm chậm toàn bộ pool.
- Phân biệt hook vòng đời với `ThreadFactory` và `RejectedExecutionHandler`.

## 2. Ba hook và thứ tự gọi

Với một tác vụ được worker lấy ra để thực thi, trình tự thông thường là:

~~~text
Worker lấy Runnable từ hàng đợi
             |
             v
beforeExecute(workerThread, task)
             |
             v
task.run()
             |
             v
afterExecute(task, throwable)
             |
             v
Worker lấy tác vụ tiếp theo
~~~

Khi executor hoàn tất shutdown và không còn worker hoạt động, hook `terminated()` được gọi một lần:

~~~text
shutdown() / shutdownNow()
             |
             v
Ngừng nhận tác vụ mới
             |
             v
Tác vụ đang chạy và tác vụ chờ được xử lý
             |
             v
Không còn worker, executor chuyển sang TERMINATED
             |
             v
terminated()
~~~

Hai sơ đồ mô tả vòng đời khái niệm. `beforeExecute` và `afterExecute` được gọi cho từng tác vụ mà worker thực sự chạy; `terminated` thuộc vòng đời toàn bộ executor, không phải một tác vụ.

| Hook | Chữ ký | Luồng gọi | Mục đích thường dùng |
| --- | --- | --- | --- |
| `beforeExecute` | `protected void beforeExecute(Thread t, Runnable r)` | Worker sắp chạy tác vụ. | Ghi thời điểm bắt đầu, đặt context hoặc chuẩn bị dữ liệu theo worker. |
| `afterExecute` | `protected void afterExecute(Runnable r, Throwable t)` | Worker vừa chạy xong `Runnable`. | Đo thời gian, ghi lỗi, dọn context theo tác vụ. |
| `terminated` | `protected void terminated()` | Luồng làm executor chuyển sang trạng thái kết thúc. | Ghi số liệu cuối, đóng tài nguyên do pool sở hữu. |

Các phương thức là `protected`, vì vậy muốn tùy chỉnh chúng, ta thường tạo một lớp kế thừa `ThreadPoolExecutor` và tự khởi tạo lớp đó.

## 3. `beforeExecute`: chuẩn bị ngay trước khi chạy tác vụ

Chữ ký:

~~~java
protected void beforeExecute(Thread t, Runnable r)
~~~

Phương thức được gọi bởi **worker thread sẽ thực thi tác vụ**, ngay trước lời gọi `r.run()`. Hai tham số:

- `t` là luồng worker hiện tại.
- `r` là đối tượng `Runnable` mà worker chuẩn bị chạy.

Các việc phù hợp với hook này:

- Ghi log tên worker và thông tin tác vụ.
- Đánh dấu thời điểm bắt đầu để đo thời gian.
- Thiết lập context theo worker nếu ứng dụng có cơ chế context rõ ràng.
- Tăng bộ đếm số tác vụ worker bắt đầu xử lý.

Ví dụ tối giản:

~~~java
public class LoggingPool extends ThreadPoolExecutor {
    public LoggingPool() {
        super(
                2,
                2,
                0L,
                TimeUnit.MILLISECONDS,
                new LinkedBlockingQueue<Runnable>());
    }

    @Override
    protected void beforeExecute(Thread thread, Runnable task) {
        super.beforeExecute(thread, task);
        System.out.println(
                "Bắt đầu trên " + thread.getName()
                + ", task=" + task.getClass().getName());
    }
}
~~~

`beforeExecute` không chạy ngay tại thời điểm caller gọi `execute()` hoặc `submit()`. Nó chỉ chạy khi worker đã lấy tác vụ khỏi hàng đợi và sắp thực thi.

### Lưu ý về tham số `Runnable`

Với `execute(runnable)`, tham số hook thường chính là đối tượng được gửi vào. Với `submit(callable)` hoặc `submit(runnable)`, executor thường bọc tác vụ trong một đối tượng `FutureTask`. Vì vậy, `r` có thể là wrapper do executor tạo ra, không phải đối tượng `Callable` hoặc `Runnable` ban đầu.

Không nên ép kiểu `r` thành lớp tác vụ nghiệp vụ nếu API gửi việc có thể bọc nó. Nếu cần metadata ổn định, hãy tạo wrapper tác vụ của riêng ứng dụng hoặc dùng một kiểu task có hợp đồng rõ ràng.

## 4. `afterExecute`: quan sát kết quả thực thi

Chữ ký:

~~~java
protected void afterExecute(Runnable r, Throwable t)
~~~

Hook chạy trên worker sau khi `r.run()` kết thúc. `t` có ý nghĩa:

- Nếu tác vụ kết thúc bình thường, `t` là `null`.
- Nếu tác vụ kết thúc bất thường do một exception/error thoát khỏi `run()`, `t` chứa nguyên nhân đó.

Ví dụ khi dùng `execute`:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("Task failed");
    }
});
~~~

Với `ThreadPoolExecutor`, exception thoát khỏi `Runnable.run()` được chuyển tới `afterExecute` dưới dạng `t`. Sau đó worker có thể kết thúc bất thường và pool tạo worker thay thế để tiếp tục xử lý nếu cần.

### Vì sao task gửi bằng `submit` có thể làm `t` vẫn là `null`?

`submit()` trả về `Future`. Executor thường bọc tác vụ trong `FutureTask`; wrapper này tự bắt exception của tác vụ và lưu chúng vào trạng thái `Future`. Vì exception không thoát khỏi `FutureTask.run()`, `afterExecute` nhận `t == null` ngay cả khi phần thân `Callable.call()` đã thất bại.

Muốn phát hiện lỗi của cả task gửi bằng `execute` lẫn `submit`, cần kiểm tra thêm trường hợp `r` là `Future<?>`:

~~~java
protected void afterExecute(Runnable task, Throwable failure) {
    super.afterExecute(task, failure);

    Throwable actualFailure = failure;
    if (actualFailure == null && task instanceof Future<?>) {
        Future<?> future = (Future<?>) task;
        if (future.isDone()) {
            try {
                future.get();
            } catch (CancellationException e) {
                // Tác vụ bị hủy, không phải exception nghiệp vụ thông thường.
            } catch (ExecutionException e) {
                actualFailure = e.getCause();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }

    if (actualFailure != null) {
        System.err.println("Task thất bại: " + actualFailure);
    }
}
~~~

Trong hook, `Future.get()` chỉ được gọi sau khi kiểm tra `isDone()`. Với `FutureTask` chuẩn được thực thi bởi worker, kết quả đã hoàn tất nên `get()` không phải chờ tác vụ chạy xong lần nữa. `ExecutionException` cho biết tác vụ đã thất bại; `CancellationException` cho biết nó bị hủy. Nếu `get()` bị interrupt, khôi phục cờ interrupt để không nuốt tín hiệu của worker.

Không chỉ kiểm tra `t != null` rồi kết luận mọi tác vụ `submit` đều thành công. Đó là lỗi phổ biến khi ghi nhận exception từ `afterExecute`.

## 5. Ví dụ đầy đủ: đo thời gian và thống kê kết quả

Ví dụ dưới đây tạo một pool có số worker và hàng đợi hữu hạn. Lớp con:

- Đếm số tác vụ worker bắt đầu xử lý.
- Đếm số lần `afterExecute` được gọi.
- Thu thập số tác vụ thất bại, bị hủy và tổng thời gian thực thi.
- Ghi thống kê cuối cùng trong `terminated`.

Các bộ đếm dùng `AtomicLong` và thời gian dùng `System.nanoTime()`; đây đều là API chuẩn, phù hợp với Java 5 trở lên.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

public class InstrumentedPoolDemo {

    static final class InstrumentedPool extends ThreadPoolExecutor {
        private final AtomicLong started = new AtomicLong();
        private final AtomicLong completed = new AtomicLong();
        private final AtomicLong failed = new AtomicLong();
        private final AtomicLong cancelled = new AtomicLong();
        private final AtomicLong totalNanos = new AtomicLong();
        private final ThreadLocal<Long> startTime =
                new ThreadLocal<Long>();

        InstrumentedPool(int workers, int queueCapacity) {
            super(
                    workers,
                    workers,
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<Runnable>(queueCapacity));
        }

        @Override
        protected void beforeExecute(Thread thread, Runnable task) {
            super.beforeExecute(thread, task);
            startTime.set(Long.valueOf(System.nanoTime()));
            started.incrementAndGet();
        }

        @Override
        protected void afterExecute(Runnable task, Throwable failure) {
            try {
                super.afterExecute(task, failure);

                Throwable actualFailure = failure;
                if (actualFailure == null && task instanceof Future<?>) {
                    Future<?> future = (Future<?>) task;
                    if (future.isDone()) {
                        try {
                            future.get();
                        } catch (CancellationException e) {
                            cancelled.incrementAndGet();
                        } catch (ExecutionException e) {
                            actualFailure = e.getCause();
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        }
                    }
                }

                if (actualFailure != null) {
                    failed.incrementAndGet();
                    System.err.println("Task thất bại: " + actualFailure);
                }
            } finally {
                Long start = startTime.get();
                if (start != null) {
                    totalNanos.addAndGet(
                            System.nanoTime() - start.longValue());
                }
                startTime.remove();
                completed.incrementAndGet();
            }
        }

        @Override
        protected void terminated() {
            try {
                System.out.println("Executor đã kết thúc");
                System.out.println("Worker bắt đầu task: " + started.get());
                System.out.println("Task qua afterExecute: " + completed.get());
                System.out.println("Task thất bại: " + failed.get());
                System.out.println("Task bị hủy: " + cancelled.get());
                System.out.println("Tổng thời gian (ns): " + totalNanos.get());
            } finally {
                super.terminated();
            }
        }
    }

    public static void main(String[] args) {
        InstrumentedPool pool = new InstrumentedPool(2, 10);
        try {
            Future<Integer> success = pool.submit(new java.util.concurrent.Callable<Integer>() {
                public Integer call() {
                    return Integer.valueOf(42);
                }
            });

            Future<?> failure = pool.submit(new Runnable() {
                public void run() {
                    throw new IllegalStateException("Lỗi minh họa");
                }
            });

            try {
                System.out.println("Kết quả: " + success.get());
                failure.get();
            } catch (ExecutionException e) {
                System.out.println("Caller nhận lỗi: " + e.getCause());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        } finally {
            pool.shutdown();
        }
    }
}
~~~

### Cách đọc số liệu

| Bộ đếm | Ý nghĩa trong ví dụ |
| --- | --- |
| `started` | Số lần worker đi vào `beforeExecute`. |
| `completed` | Số lần worker đi qua `afterExecute`. Bao gồm tác vụ kết thúc bình thường, thất bại hoặc bị hủy sau khi worker đã lấy nó chạy. |
| `failed` | Số tác vụ mà hook phát hiện exception thoát trực tiếp hoặc exception được lưu trong `Future`. |
| `cancelled` | Số `Future` mà hook quan sát thấy đã bị hủy. |
| `totalNanos` | Tổng thời gian từ `beforeExecute` tới `afterExecute` trên các worker. |

Các bộ đếm trên mô tả hoạt động của hook, không phải báo cáo nghiệp vụ hoàn chỉnh. Ví dụ, tác vụ nằm trong queue rồi bị trả về bởi `shutdownNow()` trước khi worker lấy ra sẽ không đi qua `beforeExecute`/`afterExecute`. `totalNanos` là thời gian tác vụ chiếm worker, bao gồm cả thời gian chờ I/O hoặc sleep bên trong task; nó không phải CPU time.

Ví dụ cũng minh họa vì sao `submit` cần đọc `Future`: tác vụ thất bại vẫn có thể được thống kê dù tham số `failure` truyền vào `afterExecute` là `null`.

## 6. `terminated`: dọn dẹp sau khi pool kết thúc

Chữ ký:

~~~java
protected void terminated()
~~~

`terminated` được gọi khi executor đã hoàn tất quá trình kết thúc: không nhận tác vụ mới, không còn tác vụ đang chạy và các worker đã dừng. Đây là hook phù hợp để:

- Ghi thống kê cuối cùng.
- Đóng tài nguyên phụ do chính lớp pool sở hữu.
- Hoàn tất một tín hiệu shutdown cho thành phần quản lý.
- Phát một sự kiện vòng đời ở cấp executor.

Hook này không được gọi sau từng tác vụ. Nó cũng không được gọi chỉ vì caller vừa gọi `shutdown()`; nếu còn tác vụ đang chạy hoặc đang chờ, executor chưa ở trạng thái terminated.

Ví dụ tối giản:

~~~java
@Override
protected void terminated() {
    try {
        metricsReporter.flush();
    } finally {
        super.terminated();
    }
}
~~~

`metricsReporter` ở đây là tài nguyên do lớp con quản lý. Trong ứng dụng thực, thao tác flush nên có giới hạn thời gian và không phụ thuộc vào việc gửi thêm tác vụ vào chính executor đã kết thúc.

### Phân biệt `shutdown` và `terminated`

| Trạng thái/thao tác | Ý nghĩa |
| --- | --- |
| `shutdown()` | Bắt đầu đóng có trật tự: từ chối tác vụ mới, tiếp tục xử lý tác vụ đã nhận. |
| `shutdownNow()` | Cố gắng interrupt worker và trả các tác vụ chưa bắt đầu; không đảm bảo tác vụ đang chạy dừng ngay. |
| `isShutdown()` | Executor đã bắt đầu shutdown. |
| `isTerminated()` | Executor đã hoàn tất kết thúc. |
| `terminated()` | Hook được gọi khi executor chuyển sang trạng thái kết thúc. |

Nếu một tác vụ bỏ qua interrupt hoặc chặn vô hạn, `shutdownNow()` không thể buộc nó dừng. Khi đó `terminated()` cũng chưa thể chạy cho đến khi worker thực sự kết thúc.

## 7. Hook chạy đồng thời: bảo vệ số liệu và context

Trong pool có nhiều worker, `beforeExecute` và `afterExecute` có thể được gọi đồng thời trên các worker khác nhau. Do đó, các trường dùng chung trong lớp con phải an toàn luồng.

Không nên viết bộ đếm bằng phép tăng trên biến `long` thông thường:

~~~java
private long completed;

protected void afterExecute(Runnable task, Throwable failure) {
    completed++; // Có thể mất cập nhật khi nhiều worker chạy đồng thời
}
~~~

Hãy dùng `AtomicLong`, `LongAdder` (Java 8+) hoặc khóa phù hợp. Ví dụ trên dùng `AtomicLong` để tương thích với nền tảng Java 5.

### Dùng ThreadLocal đúng phạm vi

Nếu cần lưu thời điểm bắt đầu của mỗi tác vụ, `ThreadLocal` phù hợp vì `beforeExecute` và `afterExecute` cho cùng tác vụ chạy trên cùng worker. Luôn dọn dữ liệu trong `finally`:

~~~java
private final ThreadLocal<Long> startedAt =
        new ThreadLocal<Long>();

protected void beforeExecute(Thread thread, Runnable task) {
    startedAt.set(Long.valueOf(System.nanoTime()));
}

protected void afterExecute(Runnable task, Throwable failure) {
    try {
        Long start = startedAt.get();
        if (start != null) {
            recordDuration(System.nanoTime() - start.longValue());
        }
    } finally {
        startedAt.remove();
    }
}
~~~

Worker được tái sử dụng cho nhiều tác vụ. Nếu không gọi `remove()`, context của tác vụ trước có thể còn sót và bị đọc nhầm trong tác vụ tiếp theo. Cùng nguyên tắc này áp dụng cho request context, tenant context hoặc tracing context do ứng dụng tự quản lý.

Không dùng `ThreadLocal` làm nơi lưu trạng thái nghiệp vụ cần truyền giữa các task. Worker có thể thay đổi, task có thể chạy trên worker khác và task có thể được chuyển qua executor khác.

## 8. Ngoại lệ trong hook có thể làm worker kết thúc bất thường

Hook chạy bên trong vòng lặp worker. Nếu mã override ném exception không được xử lý, worker có thể kết thúc bất thường:

- `beforeExecute` ném lỗi có thể khiến tác vụ chưa được chạy.
- `afterExecute` ném lỗi có thể làm worker kết thúc sau khi tác vụ đã chạy.
- Lỗi trong mã thống kê, logging, callback hoặc cleanup cũng có thể gây ra cùng vấn đề.

Vì vậy:

1. Giữ hook ngắn, có chi phí thấp và tránh thao tác I/O chậm.
2. Bắt và xử lý lỗi của phần instrumentation khi có thể; đừng để lỗi ghi log làm hỏng việc thực thi task.
3. Không chờ một tác vụ khác trong cùng pool hoàn thành từ hook; điều đó có thể làm cạn worker hoặc deadlock.
4. Không gọi `shutdown()` hoặc gửi tác vụ mới vào executor một cách tùy tiện từ hook.
5. Trong `terminated`, luôn giữ cleanup gọn và gọi `super.terminated()` khi override.

Một ví dụ về hook phòng thủ:

~~~java
@Override
protected void beforeExecute(Thread thread, Runnable task) {
    super.beforeExecute(thread, task);
    try {
        recordStart(thread, task);
    } catch (RuntimeException instrumentationError) {
        System.err.println("Không ghi được start metric: "
                + instrumentationError);
    }
}
~~~

Không nên bắt mọi `Throwable` rồi âm thầm bỏ qua. `Error` có thể biểu thị tình trạng nghiêm trọng của JVM hoặc tài nguyên; chính sách xử lý phải phù hợp. Mục tiêu là không để một lỗi phụ của instrumentation vô tình phá hỏng pool, nhưng vẫn phải ghi nhận sự cố có ý nghĩa.

## 9. Phân biệt hook với các điểm mở rộng khác

`ThreadPoolExecutor` còn có những điểm mở rộng khác. Chúng giải quyết các thời điểm khác nhau:

| API | Khi nào được gọi? | Trách nhiệm |
| --- | --- | --- |
| `ThreadFactory.newThread(Runnable)` | Khi executor cần tạo worker thread. | Tạo và cấu hình thread, ví dụ đặt tên hoặc nhóm thread. |
| `RejectedExecutionHandler.rejectedExecution(Runnable, ThreadPoolExecutor)` | Khi executor không thể nhận một tác vụ mới. | Quyết định từ chối, chạy trên caller hoặc xử lý theo chính sách khác. |
| `beforeExecute` | Worker đã lấy task, ngay trước khi chạy. | Chuẩn bị context và ghi nhận thời điểm bắt đầu. |
| `afterExecute` | Sau khi `Runnable.run()` kết thúc. | Thu thập kết quả thực thi và dọn context. |
| `terminated` | Khi executor đã kết thúc hoàn toàn. | Cleanup và báo cáo vòng đời pool. |

Không dùng `afterExecute` để phát hiện mọi tác vụ bị từ chối: tác vụ bị từ chối trước khi được nhận vào pool sẽ không đi qua worker và không có callback `afterExecute`. Hãy dùng `RejectedExecutionHandler` cho tình huống đó.

Tương tự, `ThreadFactory` không phải nơi đo thời gian từng tác vụ. Một worker thread có thể xử lý rất nhiều task trong suốt vòng đời của nó.

## 10. Khi nào nên kế thừa ThreadPoolExecutor?

Nếu chỉ cần pool thông thường, hãy ưu tiên API factory hoặc cấu hình executor có sẵn. Chỉ tạo lớp con khi thật sự cần các hook hoặc hành vi mở rộng ở cấp pool.

Một số điểm cần cân nhắc:

- `Executors.newFixedThreadPool(...)` trả về kiểu `ExecutorService`. Không dựa vào ép kiểu đối tượng trả về sang `ThreadPoolExecutor` để override hook; hãy khởi tạo lớp con của `ThreadPoolExecutor` trực tiếp.
- Constructor `ThreadPoolExecutor` cho phép cấu hình core size, maximum size, keep-alive, queue, `ThreadFactory` và rejection handler.
- Hàng đợi hữu hạn giúp kiểm soát backlog; hook không thay thế chính sách backpressure.
- Hook là mã chạy trong đường thực thi của pool. Một hook chậm có thể làm giảm thông lượng và tăng độ trễ.
- Khi executor đã được chia sẻ giữa nhiều thành phần, cần xác định rõ thành phần nào sở hữu vòng đời và được phép gọi shutdown.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `afterExecute` luôn nhận exception của task. | Task gửi qua `submit` thường lưu exception trong `FutureTask`, khiến tham số `Throwable` là `null`. |
| `beforeExecute` chạy ngay khi gọi `submit`. | Hook chỉ chạy khi worker lấy task khỏi queue và sắp thực thi. |
| `terminated` chạy ngay khi gọi `shutdown`. | Nó chỉ chạy sau khi executor thực sự kết thúc. |
| `afterExecute` được gọi cho tác vụ bị từ chối. | Task bị từ chối chưa đi qua worker; xử lý trong `RejectedExecutionHandler`. |
| Mọi hook chỉ chạy trên một luồng. | Hook trước/sau chạy đồng thời trên các worker khác nhau. |
| `Runnable` trong hook luôn là đối tượng caller gửi. | Với `submit`, nó có thể là wrapper `FutureTask`. |
| Hook ném exception không ảnh hưởng pool. | Worker có thể kết thúc bất thường; task có thể không chạy hoặc worker bị thay thế. |
| `ThreadLocal` tự được xóa sau mỗi task. | Worker được tái sử dụng; phải chủ động gọi `remove()`. |

## 12. Bài tập tự kiểm tra

**Câu 1.** `beforeExecute` được gọi khi nào và bởi luồng nào?

**Đáp án:** Bởi worker thread đã lấy tác vụ khỏi hàng đợi, ngay trước khi gọi `Runnable.run()`.

**Câu 2.** Một `Callable` gửi bằng `submit()` ném `IllegalStateException`. Vì sao `afterExecute(task, throwable)` có thể nhận `throwable == null`?

**Đáp án:** `submit` bọc tác vụ trong `FutureTask`; wrapper bắt exception và lưu vào `Future`. Hook cần kiểm tra `Future.get()` sau khi `isDone()` để phát hiện lỗi.

**Câu 3.** `terminated` có chạy ngay sau `shutdownNow()` không?

**Đáp án:** Không. `shutdownNow` chỉ cố gắng interrupt worker và trả các task chưa bắt đầu; executor chỉ terminated khi worker thực sự dừng.

**Câu 4.** Vì sao bộ đếm `long completed++` trong `afterExecute` không an toàn khi pool có nhiều worker?

**Đáp án:** Nhiều worker có thể cập nhật đồng thời và làm mất lần tăng. Dùng `AtomicLong`, `LongAdder` hoặc khóa.

**Câu 5.** Có thể dùng `afterExecute` để xử lý task bị `RejectedExecutionException` không?

**Đáp án:** Không. Task bị từ chối không được worker thực thi; dùng `RejectedExecutionHandler`.

**Câu 6.** Vì sao phải gọi `ThreadLocal.remove()` sau mỗi task?

**Đáp án:** Worker được tái sử dụng. Nếu không xóa, context cũ có thể rò sang task tiếp theo và giữ tham chiếu không cần thiết.

**Câu 7.** Nếu `beforeExecute` ném exception, có nên giả định `afterExecute` vẫn được gọi không?

**Đáp án:** Không. Tác vụ chưa đi vào `run()`; lỗi hook có thể làm worker kết thúc bất thường. Hook nên xử lý lỗi instrumentation và không ném ra ngoài.

## Ghi nhớ

`beforeExecute` và `afterExecute` tạo cặp hook quanh việc worker chạy một `Runnable`; `terminated` báo executor đã kết thúc hoàn toàn. Dùng chúng để đo thời gian, thống kê và quản lý context ở cấp pool. Khi đọc lỗi, nhớ rằng exception từ `execute` có thể được truyền qua tham số `Throwable`, còn exception từ `submit` thường nằm trong `Future` và cần đọc bằng `get()` sau khi `isDone()`. Các worker gọi hook đồng thời nên số liệu dùng chung phải thread-safe; hook phải ngắn, dọn `ThreadLocal` và không để exception phụ làm worker kết thúc ngoài ý muốn.

### Tài liệu tham khảo

- [Java SE API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): các hook `beforeExecute`, `afterExecute`, `terminated` và hành vi worker.
- [Java SE API — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): gửi tác vụ, `Future`, shutdown và hiệu ứng bộ nhớ.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): trạng thái hoàn tất, lấy kết quả, hủy và ngoại lệ.
- [Java SE API — `ThreadFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html): tạo worker thread.
- [Java SE API — `RejectedExecutionHandler`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html): xử lý tác vụ bị từ chối.
