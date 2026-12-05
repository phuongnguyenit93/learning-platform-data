# execute so với submit trong Java Executor

## 1. Hai cách giao một tác vụ cho Executor

Khi một ứng dụng cần chạy công việc nền, cách phổ biến là giao tác vụ cho một bộ thực thi thay vì tự tạo và quản lý từng thread. Java 5 đưa vào các API trong `java.util.concurrent` như `Executor`, `ExecutorService`, `Runnable`, `Callable` và `Future`. Những API này vẫn là nền tảng của xử lý đồng thời trong Java hiện đại.

Hai phương thức thường gặp là:

- `execute(Runnable)`: giao một tác vụ `Runnable` cho `Executor` thực thi. Phương thức không trả về kết quả hay đối tượng theo dõi tác vụ.
- `submit(...)`: giao tác vụ cho `ExecutorService` và nhận về một `Future` để kiểm tra hoàn thành, lấy kết quả, quan sát lỗi hoặc yêu cầu hủy.

Chọn đúng phương thức ảnh hưởng trực tiếp tới cách chương trình xử lý kết quả và ngoại lệ. `execute` phù hợp khi chỉ cần giao một hành động không có kết quả trả về; `submit` phù hợp khi caller cần theo dõi tác vụ qua `Future`.

Bài thuộc chương **Executor** của module `JAVA_VERSION_JAVA5`. Phạm vi học tập bao gồm các API chuẩn còn được dùng hiện nay như `ExecutorService`, `Future`, quản lý vòng đời executor và xử lý lỗi. Không cần tự quản lý thread theo cách thủ công chỉ để thay thế hai phương thức này.

## 2. Khác biệt về API và kiểu tác vụ

`Executor` định nghĩa hợp đồng cơ bản:

```java
public interface Executor {
    void execute(Runnable command);
}
```

`ExecutorService` mở rộng `Executor` và bổ sung các phương thức quản lý tác vụ, bao gồm các overload `submit`:

```java
<T> Future<T> submit(Callable<T> task);

Future<?> submit(Runnable task);

<T> Future<T> submit(Runnable task, T result);
```

Bảng so sánh:

| Tiêu chí | `execute(Runnable)` | `submit(...)` |
| --- | --- | --- |
| Interface cung cấp | `Executor` | `ExecutorService` |
| Đối số | `Runnable` | `Runnable` hoặc `Callable<T>` |
| Giá trị trả về | `void` | `Future<T>` hoặc `Future<?>` |
| Lấy kết quả tính toán | Không có qua API này | Có với `Callable<T>` hoặc kết quả truyền kèm `Runnable` |
| Theo dõi hoàn tất | Không có handle từ lời gọi | `Future.isDone()`, `Future.get()` |
| Yêu cầu hủy | Không có handle từ lời gọi | `Future.cancel(...)` |
| Quan sát lỗi tác vụ | Phụ thuộc executor và cách ứng dụng xử lý | Lỗi được lưu trong `Future`; đọc bằng `get()` |
| Dùng cho fire-and-forget | Có, nếu có chiến lược quan sát lỗi phù hợp | Có thể, nhưng phải xử lý Future nếu cần biết lỗi |

### 2.1. execute chỉ nhận Runnable

`Runnable` có phương thức `run()` không trả về giá trị:

```java
Runnable task = new Runnable() {
    @Override
    public void run() {
        System.out.println("Đang xử lý báo cáo");
    }
};

executor.execute(task);
```

Sau lời gọi `execute`, caller không nhận được `Future`. Nếu cần biết tác vụ đã hoàn tất chưa, cần một cơ chế khác do ứng dụng thiết kế, hoặc chọn `submit`.

`execute` không có nghĩa là tác vụ chắc chắn chạy trong một thread mới. Hợp đồng `Executor` cho phép triển khai quyết định cách thực thi: chạy trong thread riêng, thread pool hoặc thậm chí ngay trong thread gọi. Vì vậy, không nên suy luận rằng lời gọi `execute` luôn bất đồng bộ.

### 2.2. submit nhận Runnable hoặc Callable

`Runnable` phù hợp với tác vụ không cần trả kết quả:

```java
Future<?> completed = executor.submit(new Runnable() {
    @Override
    public void run() {
        System.out.println("Đã ghi audit");
    }
});
```

`Callable<V>` có thể trả về kết quả và khai báo ném ngoại lệ:

```java
Callable<Integer> calculate = new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        return 20 + 22;
    }
};

Future<Integer> result = executor.submit(calculate);
```

Nếu dùng `submit(Runnable)`, `Future.get()` trả `null` khi tác vụ hoàn tất thành công vì `Runnable.run()` không trả giá trị. Nếu dùng `submit(Runnable, result)`, `Future.get()` trả về giá trị `result` được truyền vào khi tác vụ hoàn tất thành công.

## 3. submit không đồng nghĩa với chạy trên thread khác

Một ngộ nhận phổ biến là `submit` luôn tạo một thread mới, còn `execute` thì không. Thực tế, **cả hai đều giao công việc cho executor**. Chính executor quyết định lịch thực thi và chính sách thread.

Ví dụ một executor có thể chạy ngay trong thread gọi:

```java
Executor directExecutor = new Executor() {
    @Override
    public void execute(Runnable command) {
        command.run();
    }
};

directExecutor.execute(new Runnable() {
    @Override
    public void run() {
        System.out.println(Thread.currentThread().getName());
    }
});
```

`execute` ở đây thực hiện công việc ngay trong thread gọi. Đây là một triển khai hợp lệ của giao diện `Executor`.

`ExecutorService.submit` thường tạo một `RunnableFuture` để đại diện cho tác vụ rồi giao đối tượng đó qua `execute`. Vì vậy, nếu executor có chính sách chạy tác vụ trong caller thread, tác vụ được submit cũng có thể chạy trong caller thread. `Future` vẫn hữu ích vì caller có thể lấy kết quả hoặc ngoại lệ, ngay cả khi tác vụ đã hoàn tất trước khi `submit` trả về.

Với `ThreadPoolExecutor` và chính sách `CallerRunsPolicy`, khi pool bị bão hòa nhưng chưa shutdown, tác vụ bị từ chối có thể được chạy ngay trong thread gọi. Đây là một dạng điều tiết tải, đồng thời có nghĩa mã gọi có thể phải thực hiện công việc thay vì chỉ giao việc.

**Hãy phân biệt hai câu hỏi:**

1. Ai quyết định chạy tác vụ ở thread nào? **Executor**.
2. Caller nhận được gì để theo dõi tác vụ? **`execute` không trả handle; `submit` trả `Future`**.

## 4. Future: theo dõi hoàn tất và lấy kết quả

`Future<V>` biểu diễn kết quả của một phép tính bất đồng bộ. Một số phương thức quan trọng:

| Phương thức | Ý nghĩa |
| --- | --- |
| `get()` | Chờ nếu cần, sau đó trả kết quả hoặc ném ngoại lệ tương ứng |
| `get(timeout, unit)` | Chờ tối đa thời gian chỉ định |
| `isDone()` | Cho biết tác vụ đã hoàn tất, thất bại hoặc bị hủy |
| `isCancelled()` | Cho biết tác vụ đã bị hủy |
| `cancel(mayInterruptIfRunning)` | Yêu cầu hủy; có thể yêu cầu interrupt thread đang chạy |

Các ngoại lệ thường cần xử lý khi gọi `get()`:

- `InterruptedException`: thread đang chờ bị ngắt. Thông thường cần khôi phục trạng thái interrupt nếu không thể truyền ngoại lệ lên.
- `ExecutionException`: tác vụ kết thúc do ném ngoại lệ; nguyên nhân gốc nằm trong `getCause()`.
- `CancellationException`: tác vụ đã bị hủy.
- `TimeoutException`: chỉ xuất hiện với overload `get(timeout, unit)` khi hết thời gian chờ mà tác vụ chưa hoàn tất.

`Future.get()` là thao tác có thể chặn thread gọi. Nếu gọi ngay sau `submit`, caller có thể phải chờ tác vụ xong và mất lợi ích của việc làm các công việc khác trong lúc chờ. Với nhiều tác vụ độc lập, thường nên submit tất cả trước, rồi thu thập kết quả theo nhu cầu.

### 4.1. Ví dụ lấy kết quả từ Callable

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

try {
    Future<Integer> future = executor.submit(new Callable<Integer>() {
        @Override
        public Integer call() {
            return 6 * 7;
        }
    });

    Integer answer = future.get();
    System.out.println(answer); // 42
} finally {
    executor.shutdown();
}
```

`submit` không chờ kết quả. `get` mới là điểm caller chờ và nhận kết quả. Trong ví dụ ngắn, tác vụ có thể hoàn tất trước hoặc sau khi caller gọi `get`; cả hai đều đúng.

### 4.2. submit Runnable với kết quả do caller cung cấp

```java
Future<String> future = executor.submit(
    new Runnable() {
        @Override
        public void run() {
            System.out.println("Đã gửi email");
        }
    },
    "EMAIL_SUBMITTED"
);

String status = future.get();
```

Giá trị `"EMAIL_SUBMITTED"` không phải giá trị do `Runnable.run()` trả về. Nó là kết quả cố định mà `submit(Runnable, T)` gắn với `Future` khi tác vụ hoàn tất thành công.

## 5. Khác biệt quan trọng khi tác vụ ném ngoại lệ

Đây là khác biệt thực tế dễ gây lỗi vận hành nhất.

### 5.1. execute: không có Future để lấy ngoại lệ

`Runnable.run()` không khai báo `throws` cho checked exception. Nếu công việc gọi API có thể ném checked exception, phải bắt hoặc chuyển đổi bên trong `run()`:

```java
executor.execute(new Runnable() {
    @Override
    public void run() {
        try {
            writeFile();
        } catch (IOException ex) {
            // Ghi log, chuyển thành lỗi ứng dụng hoặc xử lý phù hợp.
            throw new IllegalStateException("Không thể ghi file", ex);
        }
    }
});
```

Với `ThreadPoolExecutor`, nếu tác vụ được đưa vào bằng `execute` và ném `RuntimeException` hoặc `Error` không được bắt, worker có thể kết thúc bất thường; ngoại lệ đi tới `UncaughtExceptionHandler` của thread. Pool có thể tạo worker thay thế để duy trì hoạt động theo cấu hình.

Tuy nhiên, `Executor` là một abstraction: executor tùy chỉnh có thể chạy trong caller thread hoặc tự xử lý ngoại lệ theo cách riêng. Không có `Future` từ `execute` để caller gọi `get()` và nhận lỗi tác vụ.

### 5.2. submit: ngoại lệ được giữ trong Future

`ExecutorService` thường bọc tác vụ được submit trong một `FutureTask`. Nếu `Callable.call()` hoặc `Runnable.run()` ném `Throwable`, kết quả thất bại được ghi vào `Future`. Caller quan sát ngoại lệ khi gọi `get()`:

```java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = executor.submit(new Callable<Integer>() {
        @Override
        public Integer call() throws Exception {
            throw new IOException("Không đọc được dữ liệu");
        }
    });

    try {
        Integer value = future.get();
    } catch (ExecutionException ex) {
        Throwable cause = ex.getCause();
        System.out.println(cause.getClass().getSimpleName());
        System.out.println(cause.getMessage());
    }
} finally {
    executor.shutdown();
}
```

Kết quả phần xử lý lỗi:

```text
IOException
Không đọc được dữ liệu
```

Điểm cần nhớ:

- Bản thân lời gọi `submit` thường trả `Future` ngay sau khi tác vụ được chấp nhận, dù tác vụ sẽ thành công hay thất bại.
- Ngoại lệ do phần thân tác vụ ném không tự động xuất hiện ở câu lệnh gọi `submit`; caller cần gọi `Future.get()` để quan sát `ExecutionException`.
- Nếu không bao giờ kiểm tra `Future`, lỗi có thể bị bỏ qua trong logic ứng dụng.
- Trong `ThreadPoolExecutor`, `FutureTask` giữ ngoại lệ bên trong nên `afterExecute(Runnable, Throwable)` thường nhận tham số `Throwable` là `null` cho một tác vụ submit thất bại. Nếu cần giám sát tập trung, hook này phải kiểm tra đối tượng `Future` và lấy kết quả theo cách không chặn ngoài ý muốn.

### 5.3. So sánh hành vi lỗi

| Tình huống | `execute` | `submit` |
| --- | --- | --- |
| Tác vụ thành công | Không trả kết quả theo handle | `Future.get()` trả kết quả hoặc `null` |
| `Runnable` ném unchecked exception trong `ThreadPoolExecutor` | Worker có thể kết thúc bất thường; uncaught handler được gọi | Ngoại lệ được lưu trong `FutureTask` |
| `Callable` ném checked exception | Không nhận trực tiếp `Callable`; cần xử lý trong `Runnable` nếu dùng `execute` | `get()` ném `ExecutionException` với cause |
| Caller muốn kiểm tra lỗi | Cần handler/logging/cơ chế ứng dụng khác | Gọi `get()` và xem `getCause()` |
| Caller không quan sát lỗi | Có thể thấy ở uncaught handler tùy executor | Có thể bỏ sót nếu không kiểm tra Future |

Không nên kết luận rằng `execute` luôn đưa lỗi tới uncaught handler trong mọi loại executor. Đó là hành vi cần hiểu theo implementation cụ thể, đặc biệt với `ThreadPoolExecutor`; executor chạy task ngay trong caller thread có thể làm ngoại lệ lan ra caller.

## 6. Cancellation và interruption

`Future.cancel(true)` yêu cầu hủy tác vụ và có thể interrupt thread đang thực thi. Đây là **yêu cầu hủy**, không phải bảo đảm rằng mọi tác vụ dừng ngay lập tức.

Ví dụ tác vụ nên hợp tác với interrupt:

```java
Future<?> future = executor.submit(new Runnable() {
    @Override
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            doSmallUnitOfWork();
        }
    }
});

future.cancel(true);
```

Khi nhận interrupt, tác vụ nên dừng ở ranh giới công việc an toàn và giải phóng tài nguyên. Nếu tác vụ đang chờ một phương thức ném `InterruptedException`, cần xử lý theo hợp đồng của phương thức đó. Không nên bắt rồi bỏ qua interrupt:

```java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Nếu không thể truyền `InterruptedException` ra ngoài, việc khôi phục cờ interrupt giúp tầng gọi cao hơn còn có thể nhận biết yêu cầu ngắt.

`cancel(false)` yêu cầu hủy nhưng không yêu cầu interrupt thread đang chạy. Dù dùng `true` hay `false`, tác vụ có thể đã hoàn tất hoặc không phản ứng với interrupt. Thiết kế tác vụ có thể hủy cần chủ động kiểm tra interruption và tránh các đoạn xử lý không thể dừng.

`execute` không trả về `Future`, nên không có handle tiêu chuẩn từ chính lời gọi để hủy tác vụ đó. Nếu cần hủy hoặc theo dõi vòng đời, `submit` thường phù hợp hơn.

## 7. Từ chối tác vụ: cả execute và submit đều có thể thất bại trước khi chạy

Một executor có thể không nhận thêm công việc, ví dụ đã shutdown hoặc chính sách từ chối được kích hoạt. Với `ThreadPoolExecutor` dùng `AbortPolicy` mặc định, thao tác giao tác vụ bị từ chối sẽ ném `RejectedExecutionException`.

```java
executor.shutdown();

// Có thể ném RejectedExecutionException vì executor đã shutdown.
executor.execute(task);

// Tương tự, submit cũng có thể bị từ chối trước khi trả Future.
executor.submit(task);
```

Đây là ngoại lệ của **quá trình giao tác vụ**, khác với ngoại lệ do thân tác vụ ném sau khi được chấp nhận.

### 7.1. Rejection policy ảnh hưởng cách submit kết thúc

`ThreadPoolExecutor` hỗ trợ các chính sách từ chối như:

| Chính sách | Hành vi khái quát | Điều cần chú ý với submit |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Caller nhận biết ngay việc từ chối |
| `CallerRunsPolicy` | Chạy tác vụ trong thread gọi nếu executor chưa shutdown | `submit` có thể thực thi ngay; thời gian gọi có thể tăng |
| `DiscardPolicy` | Bỏ tác vụ bị từ chối mà không báo lỗi | Future được tạo cho tác vụ submit có thể không bao giờ hoàn tất |
| `DiscardOldestPolicy` | Loại tác vụ đầu queue rồi thử giao tác vụ mới | Future của tác vụ bị loại có thể không bao giờ hoàn tất nếu không được hủy |

Với tác vụ submit, chính sách âm thầm bỏ task đặc biệt nguy hiểm: caller đã nhận một `Future` nhưng `Future` đó có thể ở trạng thái chưa hoàn tất mãi mãi. Nếu dùng chính sách discard, cần cơ chế hủy/hoàn tất các future bị bỏ hoặc chọn chính sách từ chối có thể quan sát được.

### 7.2. Không nhầm rejection với task failure

- **Rejection:** executor không nhận công việc; lời gọi `execute`/`submit` có thể ném `RejectedExecutionException`.
- **Task failure:** executor đã nhận và chạy công việc, nhưng phần thân tác vụ ném lỗi; với `submit`, caller đọc lỗi qua `Future.get()`.

Tách hai trường hợp giúp hệ thống ghi nhận đúng số lượng yêu cầu bị từ chối so với yêu cầu được nhận nhưng xử lý thất bại.

## 8. Ví dụ hoàn chỉnh: execute, submit Runnable và submit Callable

Tệp `ExecuteSubmitDemo.java` sau dùng cú pháp tương thích Java 5 cho các API cốt lõi:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class ExecuteSubmitDemo {

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            // execute: giao Runnable, không có Future trả về.
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("execute: audit written");
                }
            });

            // submit(Runnable): Future<?> dùng để theo dõi hoàn tất.
            Future<?> done = executor.submit(new Runnable() {
                @Override
                public void run() {
                    System.out.println("submit Runnable: cache refreshed");
                }
            });
            done.get(); // Chờ Runnable hoàn tất; kết quả là null.

            // submit(Callable): Future<Integer> giữ kết quả.
            Future<Integer> answer = executor.submit(new Callable<Integer>() {
                @Override
                public Integer call() {
                    return 20 + 22;
                }
            });

            System.out.println("result=" + answer.get());

            // submit(Runnable, result): kết quả do caller cung cấp.
            Future<String> status = executor.submit(new Runnable() {
                @Override
                public void run() {
                    System.out.println("submit Runnable with result: done");
                }
            }, "COMPLETED");

            System.out.println("status=" + status.get());
        } finally {
            executor.shutdown();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Biên dịch và chạy:

```bash
javac ExecuteSubmitDemo.java
java ExecuteSubmitDemo
```

Kết quả có thể xuất hiện theo thứ tự khác nhau giữa các dòng do executor có hai worker. Các nội dung cần quan sát:

```text
execute: audit written
submit Runnable: cache refreshed
result=42
submit Runnable with result: done
status=COMPLETED
```

Lưu ý: dòng từ tác vụ `execute` có thể in trước hoặc sau các dòng của tác vụ khác. `Future.get()` chỉ chờ đúng tác vụ gắn với future đó, không quy định thứ tự giữa mọi tác vụ trong pool. Ví dụ dùng `awaitTermination` trong `finally` để chờ executor kết thúc sau khi ngừng nhận tác vụ mới.

## 9. Chọn execute hay submit trong thiết kế ứng dụng

Có thể dùng bảng quyết định sau:

| Nhu cầu | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Giao một hành động, không cần kết quả hay handle | `execute(Runnable)` | API ngắn gọn, không tạo Future cho caller |
| Cần lấy kết quả tính toán | `submit(Callable<T>)` | `Future<T>` cung cấp kết quả |
| Cần chờ một Runnable hoàn tất | `submit(Runnable)` | `Future<?>` cho phép gọi `get()` |
| Cần hủy tác vụ theo yêu cầu người dùng | `submit(...)` | Caller có `Future.cancel(...)` |
| Cần phân biệt task failure qua caller | `submit(...)` và quan sát Future | `get()` cung cấp `ExecutionException` |
| Muốn giao tác vụ không chờ, nhưng lỗi vẫn cần ghi nhận | `execute` với error handling rõ ràng, hoặc `submit` cùng cơ chế giám sát Future | Không để lỗi biến mất |
| Dùng API chỉ có kiểu `Executor` | `execute(Runnable)` | `submit` không có trên interface `Executor` |

Không nên chọn `submit` chỉ vì “mới hơn” hoặc chọn `execute` chỉ vì “nhẹ hơn”. Hãy dựa trên hợp đồng mà caller cần: kết quả, hủy, quan sát lỗi và quản lý vòng đời.

### 9.1. Fire-and-forget vẫn cần quan sát lỗi

Một tác vụ không cần kết quả vẫn có thể thất bại. Nếu chọn `execute`, hãy xác định nơi xử lý lỗi: logger, uncaught exception handler, wrapper `Runnable` có `try/catch`, hoặc cơ chế giám sát của executor.

Nếu chọn `submit` rồi bỏ qua `Future`, lỗi trong `FutureTask` có thể không xuất hiện như uncaught exception của worker. Vì vậy, `submit` không tự động tốt hơn cho logging; chỉ dùng khi hệ thống thật sự quan sát future hoặc có cơ chế giám sát riêng.

### 9.2. Đừng gọi get ngay nếu muốn xử lý song song

Ví dụ dễ làm mất lợi ích concurrency:

```java
Future<Integer> first = executor.submit(taskA);
Integer a = first.get(); // Có thể chờ taskA xong ngay tại đây.

Future<Integer> second = executor.submit(taskB);
Integer b = second.get();
```

Nếu `taskA` và `taskB` độc lập, có thể giao cả hai trước:

```java
Future<Integer> first = executor.submit(taskA);
Future<Integer> second = executor.submit(taskB);

// Thu thập kết quả sau khi đã giao cả hai.
Integer a = first.get();
Integer b = second.get();
```

Cách này cho phép executor thực thi hai công việc trong thời gian caller chưa chờ kết quả đầu tiên. Thứ tự gọi `get` vẫn có thể khiến caller chờ future thứ nhất dù future thứ hai đã hoàn tất trước; nếu cần xử lý theo thứ tự hoàn thành, cân nhắc `CompletionService`.

## 10. Vòng đời ExecutorService phải được quản lý

`execute` và `submit` không thay thế việc quản lý vòng đời của executor. Với `ExecutorService`, cần xác định khi nào ngừng nhận công việc và chờ các tác vụ đã giao hoàn tất.

| API | Ý nghĩa |
| --- | --- |
| `shutdown()` | Ngừng nhận tác vụ mới, tiếp tục xử lý các tác vụ đã nhận |
| `shutdownNow()` | Cố gắng dừng tác vụ đang chạy bằng interrupt và trả các tác vụ đang chờ chưa bắt đầu |
| `awaitTermination(timeout, unit)` | Chờ executor kết thúc trong khoảng thời gian giới hạn |
| `isShutdown()` | Executor đã bắt đầu shutdown chưa |
| `isTerminated()` | Mọi tác vụ đã kết thúc sau shutdown hay chưa |

Mẫu đóng executor:

```java
executor.shutdown();

if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
```

`shutdownNow()` chỉ **cố gắng** ngắt các thread đang thực thi; tác vụ cần hợp tác với interruption. Không nên giả định mọi công việc sẽ dừng ngay hoặc mọi side effect đang thực hiện đều được rollback.

Nếu executor là tài nguyên do framework/container quản lý, hãy tuân thủ lifecycle của container thay vì tự ý shutdown một executor dùng chung.

## 11. Quan hệ bộ nhớ khi dùng submit và Future.get

Các API concurrency không chỉ quản lý lịch chạy mà còn có hợp đồng memory consistency. Theo hợp đồng `ExecutorService`, các hành động trong thread trước khi submit một tác vụ xảy ra trước các hành động của tác vụ đó. Theo hợp đồng `Future`, các hành động được thực hiện bởi computation xảy ra trước các hành động tiếp theo sau `Future.get()` thành công trong thread khác.

Điều này hữu ích khi truyền dữ liệu đầu vào đã chuẩn bị cho task và đọc kết quả sau khi future hoàn tất:

```java
final String requestId = "REQ-42";

Future<String> future = executor.submit(new Callable<String>() {
    @Override
    public String call() {
        return "processed:" + requestId;
    }
});

String result = future.get();
System.out.println(result);
```

Quan hệ này không có nghĩa mọi dữ liệu mutable được chia sẻ sau khi submit đều tự thread-safe. Nếu một luồng tiếp tục sửa đối tượng đầu vào trong khi task đọc nó, các thao tác đó vẫn cần thiết kế đồng bộ riêng. `Future.get()` cung cấp điểm đồng bộ cho kết quả computation đã hoàn tất, không biến toàn bộ object graph thành bất biến.

## 12. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Nghĩ `execute` trả về Future | Không thể gọi `get` hoặc `cancel` trên kết quả | Dùng `submit` khi cần handle |
| Nghĩ `submit` luôn chạy trên thread khác | Có thể chạy trong caller theo executor policy | Kiểm tra implementation và rejection policy |
| Gọi `submit` rồi bỏ Future | Có thể bỏ sót exception trong task | Quan sát `get`, callback hoặc cơ chế giám sát |
| Nghĩ `submit` ném ngay exception của task | Exception được lưu trong Future | Bắt `ExecutionException` khi gọi `get` |
| Không xử lý `RejectedExecutionException` | Mất yêu cầu khi pool shutdown/quá tải | Xác định rejection policy và xử lý việc giao thất bại |
| Dùng `DiscardPolicy` với Future mà vẫn chờ `get` | Future có thể không hoàn tất | Dùng chính sách từ chối có thể quan sát hoặc hủy future bị bỏ |
| Gọi `get` ngay sau từng submit | Caller có thể tuần tự hóa việc chờ | Giao các task độc lập trước rồi thu kết quả |
| Coi `cancel(true)` là dừng tức thì | Task có thể bỏ qua interrupt | Thiết kế task hợp tác với interruption |
| Không shutdown executor do ứng dụng sở hữu | Worker thread có thể tiếp tục sống | Quản lý lifecycle bằng shutdown/awaitTermination |
| Coi Future.get là bảo vệ mọi dữ liệu mutable | Race condition khác vẫn còn | Dùng bất biến, volatile, lock hoặc cơ chế đồng bộ phù hợp |

## 13. Bài tập tự kiểm tra

Cho đoạn mã:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        if (System.currentTimeMillis() > 0) {
            throw new IOException("source unavailable");
        }
        return 10;
    }
});
```

Hãy trả lời:

1. `submit` có trả về `Future<Integer>` nếu tác vụ sau đó ném `IOException` không?
2. Ngoại lệ xuất hiện trực tiếp ở dòng `submit` hay khi gọi `future.get()`?
3. Nếu `future.get()` thất bại do tác vụ ném `IOException`, caller bắt loại ngoại lệ nào và lấy nguyên nhân gốc bằng cách nào?
4. Nếu đổi `submit(Callable<Integer>)` thành `execute(Runnable)`, caller còn nhận được `Future` không?
5. Với `submit(new Runnable(){...})`, `Future.get()` trả gì khi thành công?
6. `cancel(true)` có bảo đảm task dừng ngay lập tức không?
7. Nếu executor dùng `CallerRunsPolicy`, tác vụ submit có thể chạy trong thread gọi không?
8. Nếu dùng `DiscardPolicy` và tác vụ submit bị bỏ, điều gì có thể xảy ra với `Future`?

**Đáp án:**

1. Có, nếu executor chấp nhận tác vụ. `Future` đại diện cho kết quả thành công hoặc thất bại của computation.
2. Thông thường ngoại lệ của phần thân tác vụ được lưu trong `Future` và quan sát tại `future.get()`, không ném trực tiếp ở `submit`.
3. Bắt `ExecutionException` và dùng `getCause()` để lấy `IOException` gốc.
4. Không. `execute` nhận `Runnable` và trả `void`.
5. Trả `null` vì `Runnable.run()` không có kết quả.
6. Không. Nó yêu cầu interrupt nếu task đang chạy; task phải hợp tác với interruption.
7. Có. `CallerRunsPolicy` có thể chạy task trong thread gọi khi pool chưa shutdown và bị từ chối do bão hòa.
8. Future có thể không hoàn tất, khiến lời gọi `get()` chờ mãi nếu không có cơ chế khác xử lý trạng thái bị bỏ.

## 14. Tài liệu tham khảo

- [Java SE API — Executor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html): hợp đồng `execute(Runnable)` và chính sách thực thi.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): `submit`, shutdown, invoke và memory-consistency effects.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): lấy kết quả, timeout, cancellation và memory consistency.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker, rejection handler và hook `afterExecute`.
- [Java SE API — Callable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): tác vụ có kết quả và có thể ném ngoại lệ.

**Ghi nhớ:** `execute(Runnable)` chỉ giao tác vụ và trả `void`; `submit(...)` giao tác vụ qua `ExecutorService` và trả `Future` để theo dõi. `submit` không bảo đảm chạy ở thread khác, cũng không tự làm lỗi biến mất: lỗi của task được quan sát qua `Future.get()`. Hãy xử lý rejection, cancellation, interruption và vòng đời executor như những phần riêng của hợp đồng đồng thời.
