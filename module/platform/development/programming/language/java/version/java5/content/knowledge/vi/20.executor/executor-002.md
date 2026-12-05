# Phân biệt `Runnable` và `Callable` trong Java

Khi giao một công việc cho `Executor` hoặc `ExecutorService`, Java cần một đối tượng mô tả **đoạn công việc sẽ được thực thi**. Hai abstraction phổ biến là `Runnable` và `Callable<V>`. Cả hai đều biểu diễn công việc có thể chạy ở một luồng khác, nhưng khác nhau ở **giá trị trả về** và **cách khai báo ngoại lệ có kiểm tra**.

- `Runnable` mô tả công việc **không trả về kết quả** qua hợp đồng của task; phương thức thực thi là `run()` và không khai báo checked exception.
- `Callable<V>` mô tả công việc **trả về một giá trị kiểu `V`**; phương thức thực thi là `call()` và có thể khai báo `throws Exception`.

Khi dùng `ExecutorService`, có thể gửi `Runnable` hoặc `Callable` bằng `submit(...)` và nhận một `Future` để theo dõi kết quả. Đây là API thuộc nền tảng `Executor/Future` từ Java 5 và vẫn được dùng trong Java hiện đại, kể cả khi mã nguồn sử dụng lambda hoặc các abstraction bất đồng bộ mới hơn.

## 1. `Runnable`: công việc không trả kết quả qua task

`Runnable` là interface có một phương thức:

```java
public interface Runnable {
    void run();
}
```

Task thực hiện một hành động, chẳng hạn ghi log, gửi một thông điệp, cập nhật cache hoặc lưu dữ liệu. Phương thức `run()` không trả về giá trị và không khai báo checked exception.

Ví dụ:

```java
Runnable sendNotification = () -> {
    System.out.println("Đang gửi thông báo");
};

sendNotification.run();
```

Gọi `run()` trực tiếp chỉ chạy phương thức trên luồng hiện tại; nó **không tự tạo luồng mới**. Muốn task được thực thi bởi một executor:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.execute(sendNotification);
executor.shutdown();
```

`execute(Runnable)` giao task cho executor và không trả về handle để lấy kết quả hay chờ riêng task đó. Vòng đời của executor cần được quản lý; `shutdown()` ngừng nhận task mới và cho các task đã nhận cơ hội hoàn tất.

## 2. `Callable<V>`: công việc trả về kết quả

`Callable<V>` là interface generic có phương thức:

```java
public interface Callable<V> {
    V call() throws Exception;
}
```

`V` là kiểu kết quả của công việc. Ví dụ một task tính tổng có thể trả về `Long`, task truy vấn trả về một đối tượng kết quả, hoặc task kiểm tra trả về `Boolean`.

```java
Callable<Integer> calculate = () -> {
    int left = 20;
    int right = 22;
    return left + right;
};

Integer result = calculate.call(); // 42
```

Gọi `call()` trực tiếp chỉ thực thi đồng bộ trên luồng hiện tại. Trong ứng dụng bất đồng bộ, thường gửi `Callable` qua `ExecutorService.submit(...)` và lấy kết quả thông qua `Future<V>`.

`Callable.call()` được phép khai báo checked exception. Ví dụ:

```java
Callable<String> loadConfig = () -> {
    return Files.readString(Path.of("application.properties"));
};
```

`Files.readString(...)` có thể ném `IOException`; lambda phù hợp với `Callable<String>` vì `call()` khai báo `throws Exception`. Nếu viết cùng phần thân cho một `Runnable`, phải tự xử lý checked exception bên trong `run()` hoặc chuyển nó thành một unchecked exception theo hợp đồng của ứng dụng.

## 3. So sánh trực tiếp

| Tiêu chí | `Runnable` | `Callable<V>` |
| --- | --- | --- |
| Phương thức | `void run()` | `V call() throws Exception` |
| Giá trị trả về | Không có | Có, kiểu `V` |
| Checked exception | Không được khai báo trong chữ ký `run()` | Có thể khai báo `Exception` hoặc kiểu con |
| Có thể chạy bằng `Thread` trực tiếp? | Có, qua `new Thread(runnable)` | Không trực tiếp; cần adapter hoặc executor |
| Gửi bằng `ExecutorService.submit` | Có | Có |
| `Future` nhận được | `Future<?>` hoặc `Future<T>` nếu dùng overload có kết quả định trước | `Future<V>` |
| Phù hợp khi | Task chỉ tạo tác dụng phụ hoặc hoàn tất là đủ | Task cần trả dữ liệu cho bên gọi |

Ví dụ cùng một phép tính:

```java
Runnable printTotal = () -> {
    int total = 10 + 20;
    System.out.println(total);
};

Callable<Integer> returnTotal = () -> 10 + 20;
```

`Runnable` tự xử lý hoặc công bố kết quả theo cách khác, ở ví dụ là in ra màn hình. `Callable<Integer>` trả kết quả có kiểu để executor chuyển cho phía gọi thông qua `Future<Integer>`.

**Không nên chọn `Callable` chỉ vì nó “mới hơn”.** Nếu công việc không cần trả kết quả, `Runnable` thể hiện hợp đồng đơn giản hơn. Nếu phía gọi cần nhận kết quả hoặc cần lấy checked exception từ task, `Callable` thường phù hợp hơn.

## 4. Gửi `Runnable` và `Callable` bằng `ExecutorService.submit`

`ExecutorService` có các overload `submit` quan trọng:

```java
<T> Future<T> submit(Callable<T> task);
Future<?> submit(Runnable task);
<T> Future<T> submit(Runnable task, T result);
```

Điểm khác nhau:

1. `submit(Callable<T>)` trả về `Future<T>` chứa kết quả do `call()` trả về.
2. `submit(Runnable)` trả về `Future<?>`; khi task hoàn tất bình thường, `Future.get()` trả về `null`.
3. `submit(Runnable, result)` trả về `Future<T>`; khi task hoàn tất bình thường, `get()` trả về chính giá trị `result` được truyền vào, không phải giá trị do `run()` trả về.

Ví dụ:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

Future<?> noResult = executor.submit(
    () -> System.out.println("Gửi email")
);

Future<String> knownResult = executor.submit(
    () -> System.out.println("Lưu bản ghi"),
    "record-123"
);

Future<Integer> calculated = executor.submit(
    () -> 6 * 7
);
```

Ở ví dụ trên:

- `noResult.get()` trả `null` nếu task hoàn tất bình thường.
- `knownResult.get()` trả `"record-123"` nếu `run()` hoàn tất bình thường.
- `calculated.get()` trả `42`.

`submit(Runnable, result)` hữu ích khi muốn gắn một kết quả định trước với task `Runnable`. Nó không biến `Runnable` thành một hàm trả về kết quả tính toán.

## 5. `Future<V>` là cầu nối để nhận kết quả

`submit(...)` không trả ngay kết quả cuối cùng của task. Nó trả về một `Future`, đại diện cho kết quả sẽ có trong tương lai.

Các phương thức thường dùng:

| Phương thức | Ý nghĩa |
| --- | --- |
| `get()` | Chờ cho đến khi task hoàn tất rồi nhận kết quả |
| `get(timeout, unit)` | Chờ tối đa thời hạn chỉ định; hết hạn thì ném `TimeoutException` |
| `isDone()` | Kiểm tra computation đã hoàn tất hay chưa; hoàn tất gồm thành công, lỗi hoặc bị hủy |
| `isCancelled()` | Kiểm tra task có bị hủy hay không |
| `cancel(mayInterruptIfRunning)` | Yêu cầu hủy task; tham số quyết định có yêu cầu interrupt nếu task đang chạy |

Ví dụ lấy kết quả:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = executor.submit(() -> 40 + 2);

    Integer result = future.get();
    System.out.println(result); // 42
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.err.println("Task thất bại: " + cause);
} finally {
    executor.shutdown();
}
```

`get()` là thao tác blocking: luồng gọi có thể phải chờ. Nếu task ném exception, `get()` ném `ExecutionException`, và nguyên nhân gốc thường có thể lấy qua `getCause()`. Nếu luồng chờ bị interrupt, `get()` ném `InterruptedException`; khi không thể truyền tiếp ngoại lệ, thường cần khôi phục trạng thái interrupt bằng `Thread.currentThread().interrupt()`.

## 6. Checked exception: khác biệt quan trọng giữa `run()` và `call()`

Vì `Runnable.run()` không khai báo checked exception, đoạn sau không biên dịch:

```java
Runnable readFile = () -> {
    String text = Files.readString(Path.of("data.txt"));
    System.out.println(text);
};
```

`Files.readString` khai báo `IOException`, nhưng chữ ký `run()` không cho phép ném checked exception đó ra ngoài. Có thể xử lý ngay trong task:

```java
Runnable readFile = () -> {
    try {
        String text = Files.readString(Path.of("data.txt"));
        System.out.println(text);
    } catch (IOException e) {
        throw new UncheckedIOException(e);
    }
};
```

Hoặc dùng `Callable` để chuyển lỗi về phía nhận `Future`:

```java
Callable<String> readFile = () ->
    Files.readString(Path.of("data.txt"));

Future<String> future = executor.submit(readFile);
```

Khi gọi `future.get()`, lỗi `IOException` xảy ra trong `call()` được bọc trong `ExecutionException`. Cách này phù hợp nếu phía gọi cần quyết định cách xử lý lỗi cùng với kết quả task.

Không nên bắt mọi exception rồi chỉ ghi log và trả về một giá trị mặc định nếu điều đó khiến lỗi nghiệp vụ bị che giấu. Hãy xác định rõ task thất bại có nghĩa gì với bên gọi.

## 7. Khác biệt giữa `execute()` và `submit()`

`Executor` định nghĩa `execute(Runnable)`. `ExecutorService` mở rộng API và cung cấp `submit(...)`.

| Tiêu chí | `execute(Runnable)` | `submit(Runnable/Callable)` |
| --- | --- | --- |
| Giá trị trả về | `void` | `Future` |
| Nhận kết quả task | Không qua API này | Có thể qua `Future.get()` |
| Theo dõi trạng thái từng task | Không có handle trả về | Có `isDone`, `isCancelled` |
| Lấy exception từ task | Không có `Future` để truy vấn | Exception được lưu trong kết quả task và thường được quan sát qua `get()` |
| Dùng khi | Chỉ cần giao một hành động, không cần theo dõi riêng | Cần chờ, kết quả, hủy hoặc quan sát lỗi |

Một khác biệt thực tế: với task được gửi bằng `submit`, exception thường được giữ trong `Future`; nếu không ai gọi `get()`, lỗi có thể không được quan sát trong luồng gọi. Với `execute`, unchecked exception không được task xử lý có thể đi tới cơ chế xử lý uncaught exception của worker thread. Vì vậy, hãy chọn API theo nhu cầu theo dõi kết quả và lỗi, không chỉ theo độ ngắn của cú pháp.

## 8. Hủy task và xử lý interrupt

`Future.cancel(true)` yêu cầu hủy task và có thể interrupt luồng đang thực hiện task. Đây là **yêu cầu hủy**, không phải bảo đảm task bị dừng tức thì. Task phải hợp tác với interrupt hoặc sử dụng các thao tác blocking có hỗ trợ interrupt.

Ví dụ task có vòng lặp kiểm tra trạng thái interrupt:

```java
Callable<Void> work = () -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneUnitOfWork();
    }
    return null;
};
```

Nếu task đang gọi phương thức blocking có thể ném `InterruptedException`, cần xử lý đúng:

```java
Runnable worker = () -> {
    try {
        while (true) {
            Thread.sleep(500);
            doOneUnitOfWork();
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Dừng công việc và thực hiện cleanup cần thiết.
    }
};
```

Ví dụ hủy:

```java
Future<?> future = executor.submit(worker);

// Khi ứng dụng quyết định không cần task nữa:
future.cancel(true);
```

Không nên dùng `Thread.stop()` để hủy task. API này đã bị deprecated vì có thể dừng luồng tại thời điểm tùy ý, làm trạng thái dùng chung không nhất quán. Hãy thiết kế task có điểm dừng hợp tác, timeout và cleanup rõ ràng.

## 9. Quản lý vòng đời `ExecutorService`

Executor là tài nguyên cần quản lý. Sau khi không còn nhận task mới, gọi `shutdown()` để cho task đã gửi tiếp tục hoàn tất. Nếu cần giới hạn thời gian chờ và buộc yêu cầu dừng, có thể kết hợp `awaitTermination()` với `shutdownNow()`.

Mẫu quản lý:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

try {
    Future<Integer> future = executor.submit(() -> calculate());
    System.out.println(future.get());
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    System.err.println("Task thất bại: " + e.getCause());
} finally {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow()` cố gắng dừng các task đang chạy bằng interrupt và trả về các task chưa bắt đầu theo hợp đồng API; nó không bảo đảm mọi task đang chạy sẽ dừng ngay. Executor không tự động kết thúc chỉ vì một `Future` đã được lấy kết quả.

Trong Java hiện đại, có thể chọn loại executor theo mô hình tải: pool cố định cho số worker giới hạn, executor chuyên biệt cho tác vụ I/O hoặc cơ chế virtual-thread executor trên các JDK hỗ trợ virtual threads. Dù chọn executor nào, hợp đồng `Runnable`, `Callable`, `Future` và quy tắc xử lý lỗi/interrupt vẫn cần được hiểu rõ.

## 10. Bảo đảm visibility khi lấy kết quả qua `Future`

`Future` không chỉ là một hộp chứa kết quả. Hợp đồng memory consistency của `java.util.concurrent` quy định rằng **các hành động được thực hiện bởi computation bất đồng bộ happen-before các hành động theo sau lần `Future.get()` tương ứng ở luồng khác**.

Điều đó có nghĩa là nếu task tính toán và ghi kết quả vào trạng thái được công bố theo hợp đồng, luồng gọi sau khi `get()` hoàn tất có thể dựa vào quan hệ happens-before để quan sát các hành động trước đó.

Ví dụ:

```java
class ResultHolder {
    int value;
}

ResultHolder holder = new ResultHolder();

Future<Integer> future = executor.submit(() -> {
    holder.value = 42;
    return holder.value;
});

Integer result = future.get();
System.out.println(result);       // 42
System.out.println(holder.value); // 42
```

Ví dụ minh họa quan hệ công bố qua `Future.get()`. Trong thiết kế thực tế, vẫn nên ưu tiên trả về một kết quả bất biến thay vì dựa vào side effect trên object dùng chung. Nếu object còn bị một luồng khác sửa đồng thời sau khi task hoàn tất, cần cơ chế đồng bộ riêng cho những lần sửa tiếp theo.

## 11. Khi nào nên dùng `Runnable`, `Callable` hoặc abstraction khác?

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Gửi một hành động không cần kết quả | `Runnable` + `execute` hoặc `submit` | Hợp đồng đơn giản |
| Tính toán và trả kết quả | `Callable<T>` + `submit` | Có kiểu kết quả và `Future<T>` |
| Tác vụ cần ném checked exception cho bên gọi xử lý | `Callable<T>` | `call()` khai báo `throws Exception` |
| Chỉ cần hoàn tất và muốn theo dõi/hủy | `Runnable` + `submit` | Có `Future<?>` dù không có kết quả nghiệp vụ |
| Nhiều task, muốn nhận kết quả theo thứ tự hoàn thành | `ExecutorCompletionService<T>` | Tách thứ tự hoàn thành khỏi thứ tự gửi |
| Kết hợp nhiều bước bất đồng bộ, callback hoặc pipeline | `CompletableFuture<T>` | Có API composition, transformation và xử lý lỗi |

`CompletableFuture` là abstraction bổ sung trong Java hiện đại; nó không làm `Runnable`, `Callable` hay `Future` trở nên lỗi thời. Hãy dùng abstraction phù hợp với hình dạng luồng công việc. Nếu chỉ cần gửi một task và lấy một kết quả, `Callable` cùng `Future` thường đủ rõ.

## 12. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Gọi `run()` rồi mong task chạy ở background | Gọi trực tiếp phương thức trên luồng hiện tại | Giao task cho `Executor` hoặc tạo `Thread` khi thực sự cần quản lý luồng |
| Dùng `Runnable` nhưng cần lấy kết quả | `run()` trả `void` | Dùng `Callable<T>` hoặc thiết kế kênh truyền kết quả rõ ràng |
| Viết checked exception trực tiếp trong `Runnable` | `run()` không khai báo checked exception | Xử lý lỗi trong task hoặc dùng `Callable` |
| Quên gọi `Future.get()` | Exception của task gửi bằng `submit` có thể không được quan sát | Thu thập kết quả và lỗi theo hợp đồng |
| Gọi `get()` ngay sau mỗi lần `submit` trong vòng lặp | Vô tình tuần tự hóa việc chờ, làm giảm khả năng chạy song song | Gửi các task trước, rồi thu kết quả sau hoặc dùng completion service |
| Nghĩ `cancel(true)` luôn dừng task ngay | Interrupt là cơ chế hợp tác | Task cần kiểm tra interrupt và cleanup |
| Dùng `shutdownNow()` rồi cho rằng mọi task đã dừng | API chỉ yêu cầu dừng/interrupt, không ép dừng tức thì | Thiết kế task có thể dừng hợp tác và kiểm tra termination |
| Không khôi phục interrupt sau khi bắt `InterruptedException` | Làm mất tín hiệu hủy của luồng hiện tại | Truyền tiếp exception hoặc gọi `Thread.currentThread().interrupt()` |
| Dùng `submit(Runnable, result)` như thể `Runnable` trả về kết quả | Giá trị nhận được là đối số `result` đã truyền vào | Dùng `Callable<T>` nếu cần kết quả tính toán |
| Chia sẻ mutable state mà không có đồng bộ | `Future` không tự bảo vệ mọi truy cập sau khi task hoàn tất | Trả kết quả bất biến hoặc dùng cơ chế đồng bộ phù hợp |

## 13. Bài thực hành

### Bài 1: Chọn đúng abstraction

Một tác vụ gửi email chỉ cần báo thành công/thất bại bằng exception, không cần trả dữ liệu. Một tác vụ khác đọc file và cần trả nội dung cho bên gọi. Chọn interface nào?

**Gợi ý đáp án:** tác vụ gửi email có thể dùng `Runnable` nếu lỗi được xử lý trong task, hoặc `submit(Runnable)` nếu bên gọi cần theo dõi completion/cancellation. Tác vụ đọc file phù hợp với `Callable<String>` để trả nội dung và cho phép checked exception đi qua `Future`.

### Bài 2: Dự đoán giá trị `Future`

```java
Future<?> first = executor.submit(() -> System.out.println("A"));
Future<String> second = executor.submit(
    () -> System.out.println("B"),
    "done"
);
Future<Integer> third = executor.submit(() -> 10 + 5);
```

Nếu cả ba task hoàn tất bình thường, `get()` trả về gì?

**Đáp án:** `first.get()` trả `null`; `second.get()` trả `"done"`; `third.get()` trả `15`.

### Bài 3: Vì sao `get()` có thể ném `ExecutionException`?

```java
Future<Integer> future = executor.submit(() -> {
    throw new IllegalStateException("invalid state");
});
```

**Đáp án:** exception xảy ra trong task được lưu trong computation. Khi gọi `future.get()`, phía gọi nhận `ExecutionException`; gọi `getCause()` để xem `IllegalStateException` gốc.

### Bài 4: Sửa cách chờ để tận dụng executor

```java
for (Callable<Integer> task : tasks) {
    Future<Integer> future = executor.submit(task);
    results.add(future.get());
}
```

**Gợi ý:** cách viết này chờ từng task ngay sau khi gửi, nên các task sau chưa được gửi trong lúc chờ task trước. Hãy lưu các `Future` vào danh sách trong vòng lặp đầu, sau đó mới lấy kết quả; hoặc dùng `ExecutorCompletionService` nếu muốn xử lý theo thứ tự hoàn thành.

## 14. Quy tắc áp dụng trong Java hiện đại

1. Dùng `Runnable` khi task chỉ cần thực hiện hành động; dùng `Callable<V>` khi cần trả kết quả có kiểu hoặc đưa checked exception về phía nhận.
2. Nhớ rằng `run()` và `call()` gọi trực tiếp không tạo luồng mới; executor mới quyết định cách lập lịch và thực thi task.
3. Dùng `ExecutorService.submit(...)` khi cần `Future` để lấy kết quả, kiểm tra trạng thái hoặc yêu cầu hủy.
4. Phân biệt ba overload `submit`: `Runnable` trả `Future<?>` với kết quả `null`, `Runnable + result` trả giá trị định trước, `Callable<T>` trả giá trị do `call()` tính toán.
5. Xử lý `ExecutionException`, `InterruptedException`, `TimeoutException` và `CancellationException` theo hợp đồng nghiệp vụ; giữ lại tín hiệu interrupt khi phù hợp.
6. Thiết kế task hợp tác với interrupt; không dùng API dừng luồng cưỡng bức đã deprecated.
7. Quản lý vòng đời executor bằng `shutdown`, chờ có giới hạn khi cần và chỉ dùng `shutdownNow` như một yêu cầu dừng.
8. Ưu tiên trả kết quả bất biến; `Future.get()` có bảo đảm happens-before cho computation tương ứng nhưng không bảo vệ các thay đổi mutable tiếp diễn sau đó.

`Runnable` và `Callable` là hai hợp đồng mô tả công việc, còn `ExecutorService` quyết định nơi thực thi và `Future` cung cấp cách quan sát kết quả. Hiểu đúng ranh giới này giúp mã Java bất đồng bộ rõ ràng, kiểm soát được lỗi và vẫn phù hợp với các ứng dụng Java hiện đại.
