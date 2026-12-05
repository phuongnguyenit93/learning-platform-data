# Ngoại lệ của tác vụ qua execute và submit

`ThreadPoolExecutor` có hai cách phổ biến để nhận một tác vụ: `execute(Runnable)` và `submit(...)`. Cả hai đều đưa công việc tới executor, nhưng **ngoại lệ phát sinh trong lúc chạy tác vụ được chuyển tới caller theo hai cách khác nhau**.

- Với `execute`, tác vụ `Runnable` chạy trực tiếp trong worker. Nếu `run()` ném `RuntimeException` hoặc `Error` không được bắt, lỗi thoát khỏi worker thread và có thể được chuyển tới `Thread.UncaughtExceptionHandler`.
- Với `submit`, executor trả về `Future`. Lỗi phát sinh trong tác vụ được giữ trong kết quả bất đồng bộ; caller nhận lỗi khi gọi `Future.get()` dưới dạng `ExecutionException` (trừ trường hợp task bị hủy).
- Nếu executor không thể nhận tác vụ, `RejectedExecutionException` là lỗi **ngay tại thao tác gửi**, khác với lỗi xảy ra sau khi tác vụ đã được nhận và chạy.

Hiểu đúng các kênh này giúp ứng dụng không làm mất lỗi nền, không nhầm rejection với task failure và chọn đúng nơi để ghi log, retry hoặc phản hồi caller. Đây là hành vi của các API đồng thời từ Java 5 và vẫn áp dụng trong Java hiện đại.

## 1. Hai cách gửi task, hai cách quan sát lỗi

`execute` nhận một `Runnable` và không trả về `Future`:

```java
executor.execute(new Runnable() {
    public void run() {
        processOrder();
    }
});
```

`submit` nhận `Runnable` hoặc `Callable` và trả về `Future`:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        processOrder();
    }
});

Future<Integer> result = executor.submit(new Callable<Integer>() {
    public Integer call() {
        return calculateTotal();
    }
});
```

So sánh:

| Đặc điểm | `execute(Runnable)` | `submit(Runnable/Callable)` |
| --- | --- | --- |
| Giá trị trả về | Không có | Một `Future` |
| Task chạy bình thường | Không có kết quả task để lấy | `get()` trả kết quả; với `submit(Runnable)` thường là `null` nếu hoàn tất bình thường |
| Task ném unchecked exception hoặc `Error` | Lỗi thoát khỏi `run()` nếu không được bắt | Lỗi được lưu trong `Future`; `get()` ném `ExecutionException` |
| Checked exception từ task | `Runnable.run()` không khai báo checked exception | `Callable.call()` có thể khai báo và ném checked exception |
| Quan sát lỗi | Uncaught exception handler, hook của executor hoặc cơ chế logging riêng | Caller kiểm tra `Future.get()`; hook có thể kiểm tra Future đã hoàn tất |
| Hủy task | Không có Future trực tiếp từ lời gọi | Có thể gọi `Future.cancel(...)` |
| Rejection khi gửi | Có thể ném `RejectedExecutionException` tại lời gọi | Cũng có thể ném `RejectedExecutionException` tại lời gọi |

Không có cách nào “tốt hơn trong mọi trường hợp”. Dùng `execute` khi chỉ cần gửi một tác vụ và có chính sách quan sát lỗi ở tầng worker/executor. Dùng `submit` khi caller cần kết quả, trạng thái hoàn tất, khả năng hủy hoặc cần thu exception của từng tác vụ.

## 2. Ngoại lệ qua execute: lỗi thoát khỏi worker thread

Với `execute`, một `Runnable` được đưa vào executor mà không được bọc trong Future do `submit` tạo ra. Nếu `run()` ném lỗi không được bắt, lỗi thoát khỏi vòng chạy task của worker.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("order data is invalid");
    }
});
```

Lỗi này không được ném ngược về thread gọi `execute`. Thao tác gửi có thể đã hoàn tất thành công trước khi worker bắt đầu chạy task. Khi task chạy và ném lỗi:

1. Exception thoát khỏi `Runnable.run()`.
2. Worker thread kết thúc bất thường nếu không có tầng nào bắt lỗi.
3. `Thread.UncaughtExceptionHandler` của worker được gọi với thread và throwable.
4. Với `ThreadPoolExecutor`, worker kết thúc bất thường có thể được thay thế theo chính sách duy trì số worker của pool, nếu executor vẫn hoạt động và cần worker.

**Không dựa vào việc exception sẽ xuất hiện trong thread gọi `execute`.** Caller không có Future để lấy exception bằng `get()`.

### 2.1. Cấu hình UncaughtExceptionHandler qua ThreadFactory

Có thể gắn handler cho các worker được tạo bởi thread factory:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

ThreadFactory factory = new ThreadFactory() {
    public Thread newThread(Runnable task) {
        Thread thread = new Thread(task, "order-worker");
        thread.setUncaughtExceptionHandler(
                new Thread.UncaughtExceptionHandler() {
                    public void uncaughtException(
                            Thread thread,
                            Throwable error) {
                        System.err.println(
                                "Uncaught in " + thread.getName()
                                + ": " + error);
                    }
                });
        return thread;
    }
};

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2, 2, 0L, TimeUnit.MILLISECONDS,
        new LinkedBlockingQueue<Runnable>(),
        factory);

executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("processing failed");
    }
});
```

Handler trên nhận lỗi không được bắt thoát khỏi worker thread. Nó hữu ích cho logging, metrics hoặc cảnh báo vận hành. Handler không thay thế xử lý lỗi nghiệp vụ và không tự khôi phục trạng thái dữ liệu đã xử lý dở.

Lưu ý:

- Handler chạy trên đường kết thúc của worker; không thực hiện công việc blocking lâu hoặc ném thêm exception.
- Nếu cần gửi cảnh báo qua mạng, nên chuyển thông tin sang một kênh quan sát có kiểm soát để handler không làm chậm việc kết thúc thread.
- Thread factory phải áp dụng handler cho **mọi worker được tạo**, kể cả worker thay thế sau khi một worker kết thúc bất thường.
- Handler mặc định của JVM/ThreadGroup có thể in lỗi ra standard error, nhưng ứng dụng không nên dựa vào định dạng hoặc đích ghi mặc định như một hợp đồng logging.

### 2.2. Worker kết thúc không có nghĩa cả pool đã dừng

Một task ném exception qua `execute` có thể làm worker thread hiện tại kết thúc. `ThreadPoolExecutor` có thể tạo worker khác để tiếp tục xử lý queue hoặc duy trì pool theo cấu hình.

Do đó, cần phân biệt:

- **Task thất bại:** một lần chạy task kết thúc bằng exception.
- **Worker thất bại:** thread đang thực thi task kết thúc bất thường.
- **Executor kết thúc:** executor đã shutdown và mọi task/worker đã hoàn tất.

Một task lỗi không tự động shutdown toàn bộ pool. Nếu nghiệp vụ yêu cầu một lỗi phải dừng dịch vụ, chính sách đó cần được triển khai rõ ràng ở tầng quản lý ứng dụng.

## 3. Ngoại lệ qua submit: được lưu trong Future

`submit` trả về `Future` đại diện cho kết quả. Khi `Runnable` hoặc `Callable` ném exception trong lúc chạy, Future chuyển sang trạng thái hoàn tất bất thường; lỗi không thoát khỏi worker theo cách thông thường của task gửi bằng `execute`.

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        throw new IllegalArgumentException("invalid quantity");
    }
});

try {
    Integer value = future.get();
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Task failed: " + cause);
}
```

Caller chỉ nhận exception của task khi gọi `get()`. `ExecutionException.getCause()` trả về nguyên nhân gốc mà task ném ra.

### 3.1. Callable có thể ném checked exception

`Callable.call()` khai báo `throws Exception`, vì vậy task có thể ném checked exception:

```java
Future<String> future = executor.submit(new Callable<String>() {
    public String call() throws Exception {
        if (!configurationExists()) {
            throw new java.io.IOException("configuration not found");
        }
        return loadConfiguration();
    }
});

try {
    String config = future.get();
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    if (cause instanceof java.io.IOException) {
        // Xử lý lỗi đọc cấu hình.
    } else {
        // Xử lý lỗi task khác.
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

Checked exception do `call()` ném cũng được chuyển qua `ExecutionException` khi caller gọi `get()`. Caller không bắt trực tiếp `IOException` từ `get()`.

### 3.2. submit(Runnable) không có giá trị nghiệp vụ

`submit(Runnable)` trả về `Future<?>` để theo dõi hoàn tất, exception và cancellation. Nếu task chạy bình thường, `get()` trả `null`:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        sendNotification();
    }
});

try {
    future.get(); // null nếu hoàn tất bình thường.
} catch (java.util.concurrent.ExecutionException ex) {
    report(ex.getCause());
}
```

Nếu cần một kết quả có giá trị, dùng `Callable<V>` hoặc overload `submit(Runnable, result)` với giá trị kết quả được quy định rõ.

## 4. submit không làm lỗi biến mất

Một nhầm lẫn phổ biến là nghĩ `submit` “nuốt” exception. Thực tế, exception được giữ trong Future để caller có thể lấy sau:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        throw new IllegalStateException("failed");
    }
});

// Nếu không bao giờ gọi get() hoặc có cơ chế quan sát khác,
// lỗi có thể không được báo tới log nghiệp vụ.
```

Task vẫn thất bại. Chỉ là worker không nhất thiết chuyển exception đó tới uncaught exception handler, vì wrapper Future đã bắt và lưu lỗi. Nếu ứng dụng bỏ Future và không có hook quan sát task, lỗi có thể bị bỏ sót trong vận hành.

### 4.1. Bắt lỗi bên trong task làm thay đổi kết quả Future

Nếu task tự bắt exception và không ném lại, Future coi task hoàn tất bình thường:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        try {
            processPayment();
        } catch (RuntimeException ex) {
            logFailure(ex);
            // Không ném lại: Future sẽ hoàn tất bình thường.
        }
    }
});
```

Khi đó `future.get()` không ném `ExecutionException` chỉ vì exception đã được bắt. Nếu nghiệp vụ cần caller biết thanh toán thất bại, hãy ném lại exception hoặc trả một kết quả có trạng thái rõ ràng thay vì bắt rồi bỏ qua.

## 5. Phân biệt task failure và task rejection

Hai tình huống xảy ra ở hai thời điểm khác nhau:

| Tình huống | Thời điểm | Biểu hiện thường gặp | Ý nghĩa |
| --- | --- | --- | --- |
| **Rejection** | Lúc gọi `execute`/`submit` | `RejectedExecutionException` nếu rejection handler ném lỗi | Executor không nhận tác vụ theo chính sách hiện tại |
| **Task failure qua execute** | Sau khi tác vụ đã được nhận và chạy | Uncaught exception từ worker; hook có thể nhận `Throwable` | Mã trong `Runnable.run()` thất bại |
| **Task failure qua submit** | Sau khi tác vụ đã được nhận và chạy | `Future.get()` ném `ExecutionException` | Mã trong `Runnable`/`Callable` thất bại |
| **Cancellation** | Trong vòng đời Future | `Future.get()` ném `CancellationException` | Kết quả bị hủy; không phải task exception thông thường |

Ví dụ rejection do executor đã shutdown:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.shutdown();

try {
    executor.submit(new Runnable() {
        public void run() {
            process();
        }
    });
} catch (java.util.concurrent.RejectedExecutionException ex) {
    // Task chưa được executor nhận theo chính sách rejection.
}
```

Ở đây không có Future được trả về thành công để gọi `get()`. Caller phải xử lý rejection ngay tại nơi gửi tác vụ.

### 5.1. Rejection policy có thể thay đổi cách quan sát

Với `ThreadPoolExecutor`, rejection handler quyết định việc xử lý task không thể được nhận:

| Policy | Hành vi | Điểm cần chú ý |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Mặc định; caller nhận tín hiệu từ chối ngay |
| `CallerRunsPolicy` | Chạy task trên thread gọi nếu executor chưa shutdown | Task có thể chạy đồng bộ trong caller; nếu executor đã shutdown, handler không chạy task |
| `DiscardPolicy` | Bỏ task bị từ chối | Không có exception; caller có thể tưởng task đã được nhận |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử submit task mới | Task cũ có thể mất; cần đánh giá tác động với Future đã trả trước đó |

Đặc biệt, dùng `DiscardPolicy` hoặc một rejection handler âm thầm bỏ task với `submit` có thể khiến Future của task bị bỏ **không bao giờ hoàn tất**. Tương tự, `CallerRunsPolicy` khi executor đã shutdown không chạy task; Future có thể không có kết quả nếu chính sách chỉ lặng lẽ bỏ tác vụ. Chỉ chọn các policy bỏ task khi ứng dụng có một cơ chế theo dõi và hoàn tất/hủy Future rõ ràng.

Rejection handler tùy chỉnh cũng có thể ghi nhận, lưu bền vững hoặc chuyển task sang một executor khác. Khi đó phải định nghĩa rõ task đã được nhận ở đâu và ai sở hữu vòng đời của nó.

## 6. ThreadPoolExecutor.afterExecute: hook quan sát lỗi của cả execute và submit

`ThreadPoolExecutor` có protected hook:

```java
protected void afterExecute(Runnable task, Throwable error)
```

Hook này được gọi sau khi một task kết thúc thực thi. Tham số `error` có thể chứa lỗi thoát khỏi task được chạy bằng `execute`. Nhưng với task gửi qua `submit`, task thường được bọc trong `FutureTask`, vốn bắt lỗi và lưu vào Future; vì vậy `error` truyền vào hook thường là `null` ngay cả khi task thất bại.

Để quan sát cả hai kiểu, hook có thể kiểm tra Future đã hoàn tất:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;

class ObservedExecutor extends ThreadPoolExecutor {
    ObservedExecutor(
            int corePoolSize,
            int maximumPoolSize,
            long keepAliveTime,
            java.util.concurrent.TimeUnit unit,
            java.util.concurrent.BlockingQueue<Runnable> queue) {
        super(corePoolSize, maximumPoolSize, keepAliveTime, unit, queue);
    }

    @Override
    protected void afterExecute(Runnable task, Throwable error) {
        super.afterExecute(task, error);

        Throwable failure = error;
        if (failure == null && task instanceof Future<?>) {
            Future<?> future = (Future<?>) task;
            if (future.isDone()) {
                try {
                    future.get();
                } catch (CancellationException ex) {
                    // Ghi nhận cancellation riêng, không coi là task failure.
                    return;
                } catch (ExecutionException ex) {
                    failure = ex.getCause();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }

        if (failure != null) {
            reportTaskFailure(failure);
        }
    }

    private void reportTaskFailure(Throwable failure) {
        System.err.println("Task failed: " + failure);
    }
}
```

Điểm quan trọng:

- Với task qua `execute`, `error` có thể khác `null` khi exception thoát khỏi `run()`.
- Với task qua `submit`, `error` thường là `null`; hook cần kiểm tra Future và gọi `get()` khi Future đã hoàn tất để lấy `ExecutionException`.
- Chỉ gọi `get()` sau khi xác nhận Future đã done để hook không chờ vô hạn.
- `CancellationException` là trạng thái hủy, có thể ghi metric riêng thay vì báo như exception nghiệp vụ.
- Nếu thread đang chạy hook bị interrupt khi đọc Future, khôi phục interrupt và không nuốt tín hiệu.
- Mã trong `afterExecute` phải nhẹ và không ném exception ngoài dự kiến; hook lỗi có thể ảnh hưởng tới worker.

Hook là điểm mở rộng của `ThreadPoolExecutor`, không phải phương thức của interface `ExecutorService`. Nếu ứng dụng dùng executor implementation khác, cần cơ chế quan sát tương ứng.

## 7. Quan sát exception từ Future ở phía caller

Nếu caller cần quyết định nghiệp vụ dựa trên kết quả, xử lý trực tiếp tại nơi gọi `get()` thường rõ ràng:

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() throws Exception {
        return calculateInvoice();
    }
});

try {
    Integer total = future.get();
    persistTotal(total);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    stopWaiting();
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    if (cause instanceof java.io.IOException) {
        scheduleRetry();
    } else {
        reportFailure(cause);
    }
}
```

Không nên chỉ log exception rồi tiếp tục như thể tác vụ đã thành công. Caller cần phân biệt:

- Lỗi có thể retry, ví dụ lỗi I/O tạm thời.
- Lỗi dữ liệu hoặc nghiệp vụ không nên retry tự động.
- Thread chờ bị interrupt, thường là tín hiệu điều phối dừng.
- Future bị cancel, tức kết quả không còn được yêu cầu hoặc đã bị hủy.

Chính sách retry phải xem xét tính idempotent của task. Nếu task đã thực hiện một phần side effect trước khi ném exception, gửi lại toàn bộ task có thể gây xử lý trùng.

## 8. Nhiều task: thu exception mà không bỏ sót

Khi gửi nhiều tác vụ bằng `submit`, lưu lại Future nếu cần kiểm tra tất cả kết quả:

```java
List<Future<Integer>> futures =
        new ArrayList<Future<Integer>>();

for (final Integer input : inputs) {
    futures.add(executor.submit(new Callable<Integer>() {
        public Integer call() {
            return calculate(input);
        }
    }));
}

for (Future<Integer> future : futures) {
    try {
        Integer result = future.get();
        collect(result);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        break;
    } catch (ExecutionException ex) {
        reportFailure(ex.getCause());
    }
}
```

Nếu không lưu Future và không có hook giám sát, các exception của task submit có thể không được caller quan sát. Với số lượng lớn tác vụ, có thể dùng `ExecutorCompletionService` để nhận Future theo thứ tự hoàn tất thay vì thứ tự submit; nhưng vẫn phải gọi `get()` để lấy kết quả hoặc exception.

Nếu dừng vòng lặp ngay khi bị interrupt, cần quyết định chính sách đối với các Future còn lại: tiếp tục thu thập, cancel, hoặc để một owner khác quản lý. Không bỏ mặc task đang chạy mà không có chủ sở hữu lifecycle.

## 9. Lỗi thường gặp

| Nhầm lẫn | Điều thực sự xảy ra | Cách xử lý |
| --- | --- | --- |
| `execute()` ném exception task về caller | Task thường chạy trên worker khác; exception thoát khỏi worker | Cấu hình uncaught handler hoặc hook executor |
| `submit()` làm task không thể thất bại | Exception được lưu trong Future | Gọi `get()` hoặc giám sát Future |
| `afterExecute` luôn nhận Throwable khi submit task lỗi | FutureTask đã bắt lỗi nên hook thường nhận `null` | Kiểm tra Future và gọi `get()` khi done |
| `RejectedExecutionException` là lỗi trong task | Đây là lỗi tiếp nhận tại thời điểm submit/execute | Xử lý tại ranh giới gửi task |
| `isDone()` nghĩa là task thành công | Done gồm hoàn tất bình thường, exceptional hoặc cancelled | Gọi `get()` và xử lý các trạng thái |
| `Future.get()` ném exception gốc trực tiếp | Task failure được bọc trong `ExecutionException` | Dùng `getCause()` |
| Bắt exception trong task rồi bỏ qua nhưng vẫn mong Future báo lỗi | Task đã kết thúc bình thường theo góc nhìn Future | Ném lại hoặc trả trạng thái lỗi |
| `shutdown()` làm task đang chạy lỗi thành rejection | Shutdown chỉ từ chối task mới; task đã nhận vẫn chạy theo quy trình shutdown | Phân biệt task đã nhận với task gửi sau shutdown |
| Rejection handler luôn ném exception | Một số policy chạy task trong caller hoặc âm thầm bỏ task | Đọc và chọn policy theo hợp đồng |
| `DiscardPolicy` an toàn với submit | Future của task bị bỏ có thể không hoàn tất | Không dùng nếu không có cơ chế hoàn tất/cancel Future |
| Worker chết đồng nghĩa cả pool dừng | Pool có thể tạo worker thay thế | Theo dõi task và executor riêng biệt |

## 10. Bài tập thực hành

### Bài 1 — Exception xuất hiện ở đâu?

```java
executor.execute(new Runnable() {
    public void run() {
        throw new IllegalArgumentException("bad input");
    }
});
```

**Câu hỏi:** thread gọi `execute()` có bắt trực tiếp `IllegalArgumentException` từ `run()` không?

**Đáp án:** thông thường không. Task chạy trên worker; exception không được bắt sẽ thoát khỏi worker và đi tới uncaught exception handler. Rejection tại thời điểm gửi là một trường hợp khác.

### Bài 2 — submit giữ lỗi ở đâu?

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        throw new IllegalStateException("failed");
    }
});
```

**Câu hỏi:** khi nào caller nhận được lỗi và loại exception nào được ném?

**Đáp án:** caller nhận lỗi khi gọi `future.get()`, dưới dạng `ExecutionException`; nguyên nhân gốc nằm trong `getCause()`.

### Bài 3 — Phân biệt rejection và failure

Executor đã shutdown. Caller gọi `submit()` và nhận `RejectedExecutionException`. Task có chạy không?

**Đáp án:** theo rejection policy ném exception, tác vụ không được executor nhận và không có Future thành công để lấy kết quả. Đây không phải exception phát sinh trong `Callable.call()`.

### Bài 4 — Vì sao afterExecute nhận null?

Một task gửi bằng `submit()` ném `RuntimeException`, nhưng `afterExecute(Runnable, Throwable)` nhận `Throwable == null`.

**Đáp án:** task được bọc trong FutureTask; FutureTask lưu exception thay vì để nó thoát khỏi `run()`. Hook cần kiểm tra `Runnable` có phải Future đã done và gọi `get()` để lấy `ExecutionException`.

### Bài 5 — DiscardPolicy và Future

Một ThreadPoolExecutor dùng `DiscardPolicy`. Caller gọi `submit()` khi queue đầy và nhận về một Future. Có thể đợi Future đó bằng `get()` vô hạn không?

**Đáp án:** không nên. Rejection handler có thể âm thầm bỏ task, nên Future tương ứng có thể không bao giờ hoàn tất. Dùng rejection policy báo rõ, hoặc tự thiết kế cơ chế từ chối/cancel và thông báo trạng thái cho caller.

## Ghi nhớ

- `execute(Runnable)` không trả Future; exception không được bắt trong task có thể thoát khỏi worker và tới `UncaughtExceptionHandler`.
- `submit(Runnable/Callable)` trả Future; exception của task được giữ lại và caller nhận qua `Future.get()` dưới dạng `ExecutionException`.
- `RejectedExecutionException` xảy ra khi executor từ chối tiếp nhận task; nó khác lỗi phát sinh sau khi task đã chạy.
- `isDone()` không có nghĩa task thành công; phân biệt hoàn tất bình thường, exceptional và cancelled.
- `ThreadPoolExecutor.afterExecute` có thể nhận Throwable cho task execute, nhưng với task submit lỗi thường cần đọc Future đã done để lấy cause.
- Rejection policy có thể chạy trong caller hoặc âm thầm bỏ task; policy bỏ task có thể khiến Future không bao giờ hoàn tất.
- Lưu Future khi cần kết quả hoặc exception; xử lý `InterruptedException`, cancellation và retry theo hợp đồng nghiệp vụ.
