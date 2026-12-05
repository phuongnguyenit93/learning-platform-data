# Future và cách theo dõi kết quả bất đồng bộ

## 1. Future giải quyết vấn đề gì?

Khi giao một tác vụ cho executor, luồng gọi thường không muốn phải chờ công việc hoàn thành ngay tại thời điểm gửi. Tuy nhiên, ứng dụng vẫn cần biết tác vụ đã xong chưa, lấy kết quả, xử lý lỗi hoặc yêu cầu hủy khi không còn cần kết quả.

`java.util.concurrent.Future<V>` biểu diễn **kết quả của một phép tính bất đồng bộ**. Caller nhận được `Future` khi gửi tác vụ, có thể tiếp tục làm việc khác rồi quay lại kiểm tra hoặc lấy kết quả khi cần.

Ví dụ, một dịch vụ tổng hợp báo cáo có thể gửi hai tác vụ đọc dữ liệu độc lập, tiếp tục xử lý yêu cầu, rồi lấy kết quả từng tác vụ. `Future` cung cấp một điểm tham chiếu ổn định để theo dõi từng phép tính.

`Future` được đưa vào cùng framework đồng thời từ Java 5 và vẫn là API nền tảng trong Java hiện đại. Các thành phần như `ExecutorService`, `Callable`, `FutureTask` và `ExecutorCompletionService` tiếp tục hữu ích trong các ứng dụng cần quản lý tác vụ nền.

Bài thuộc chương **Callable và Future** của module `JAVA_VERSION_JAVA5`. Trọng tâm là hợp đồng của `Future`, cách theo dõi trạng thái, chờ kết quả có giới hạn thời gian, xử lý ngoại lệ và hủy tác vụ. Nội dung cũng chỉ ra các giới hạn quan trọng: `Future` không tự chạy tác vụ, không bảo đảm tác vụ dừng ngay khi bị hủy và không cung cấp callback hoàn tất trực tiếp.

## 2. Future là một handle tới kết quả, không phải một thread

Một `Future<V>` đại diện cho kết quả tương lai của một phép tính kiểu `V`. Nó không nhất thiết tương ứng một-một với một thread cụ thể; executor quyết định tác vụ được thực thi ở đâu và khi nào.

Cách thường dùng là gửi một `Callable<V>` tới `ExecutorService`:

```java
Callable<Integer> calculation = new Callable<Integer>() {
    @Override
    public Integer call() {
        return 40 + 2;
    }
};

Future<Integer> future = executor.submit(calculation);
```

`submit` trả về `Future<Integer>`. Lời gọi này không cần chờ kết quả tính toán. Caller có thể tiếp tục làm việc khác:

```java
doOtherWork();

Integer answer = future.get();
System.out.println(answer); // 42
```

`get()` mới là điểm chờ kết quả nếu tác vụ chưa hoàn tất. Nếu tác vụ đã xong trước khi gọi `get()`, kết quả có thể được trả về ngay.

### 2.1. Các thành phần liên quan

| Thành phần | Vai trò |
| --- | --- |
| `Callable<V>` | Mô tả tác vụ có kết quả kiểu `V`; phương thức `call()` có thể ném ngoại lệ |
| `Runnable` | Mô tả tác vụ không trả về kết quả |
| `ExecutorService` | Nhận tác vụ và cung cấp các phương thức `submit` trả về `Future` |
| `Future<V>` | Handle để theo dõi, lấy kết quả, kiểm tra trạng thái và yêu cầu hủy |
| `FutureTask<V>` | Một triển khai kết hợp `Runnable` và `Future`; có thể được executor thực thi |
| `ExecutorCompletionService<V>` | Nhận các `Future` theo thứ tự hoàn thành thay vì thứ tự gửi |

Một `Future` có thể đại diện cho tác vụ thành công, thất bại hoặc đã bị hủy. Việc có đối tượng `Future` không có nghĩa phép tính chắc chắn sẽ thành công.

### 2.2. submit với Callable và Runnable

Với `Callable<V>`, `Future.get()` trả kết quả mà `call()` tạo ra:

```java
Future<String> response = executor.submit(new Callable<String>() {
    @Override
    public String call() {
        return "OK";
    }
});
```

Với `Runnable`, không có giá trị trả về từ `run()`:

```java
Future<?> completion = executor.submit(new Runnable() {
    @Override
    public void run() {
        writeAuditRecord();
    }
});
```

Nếu `Runnable` hoàn tất bình thường, `completion.get()` trả `null`. Overload `submit(Runnable, T result)` cho phép gắn một kết quả do caller cung cấp vào `Future`; đó không phải giá trị được trả về từ `run()`.

## 3. Các phương thức quan trọng của Future

Giao diện `Future<V>` có các thao tác chính:

| Phương thức | Ý nghĩa | Có thể chặn luồng gọi? |
| --- | --- | --- |
| `get()` | Chờ tới khi có kết quả, thất bại hoặc bị hủy | Có, nếu chưa hoàn tất |
| `get(timeout, unit)` | Chờ tối đa khoảng thời gian chỉ định | Có, nhưng có giới hạn |
| `isDone()` | Kiểm tra phép tính đã kết thúc hay chưa | Không |
| `isCancelled()` | Kiểm tra phép tính đã bị hủy hay chưa | Không |
| `cancel(mayInterruptIfRunning)` | Yêu cầu hủy phép tính | Thường không chờ tác vụ kết thúc |
 
`isDone()` trả `true` nếu phép tính đã hoàn tất **bình thường, thất bại hoặc bị hủy**. Vì vậy, `isDone() == true` không đồng nghĩa với việc có kết quả thành công.

`isCancelled()` chỉ cho biết tác vụ đã bị hủy. Để phân biệt kết quả thành công và thất bại, caller cần gọi `get()` và xử lý ngoại lệ phù hợp.

### 3.1. get() chờ vô thời hạn cho tới khi có trạng thái cuối

`get()` là phương thức đơn giản nhất:

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() {
        return calculateTotal();
    }
});

Integer total = future.get();
```

Nếu tác vụ còn chạy, thread gọi `get()` phải chờ. Nếu tác vụ hoàn tất, phương thức trả kết quả. Nếu tác vụ thất bại, `get()` ném `ExecutionException`; nếu bị hủy, nó ném `CancellationException`.

Không nên gọi `get()` ngay sau từng lần submit nếu mục tiêu là để nhiều công việc độc lập chạy song song. Hãy gửi các tác vụ cần thiết trước, rồi thu thập kết quả theo nhu cầu.

### 3.2. get(timeout, unit) giới hạn thời gian chờ

Một request không nên chờ vô hạn nếu nghiệp vụ có thời hạn phản hồi:

```java
Integer total = future.get(2, TimeUnit.SECONDS);
```

Overload này có thể ném `TimeoutException` nếu hết thời gian chờ mà phép tính chưa hoàn tất. **Timeout chỉ giới hạn thời gian caller chờ; nó không tự hủy tác vụ.**

Nếu chính sách ứng dụng yêu cầu bỏ tác vụ sau deadline, caller phải quyết định có gọi `cancel(true)` hay không, đồng thời xử lý kết quả hủy và tài nguyên liên quan.

Ví dụ:

```java
try {
    Integer result = future.get(2, TimeUnit.SECONDS);
    System.out.println("result=" + result);
} catch (TimeoutException ex) {
    future.cancel(true); // Yêu cầu hủy; tác vụ phải hợp tác với interrupt.
    System.out.println("Quá thời gian chờ");
}
```

Đừng dùng timeout như một bằng chứng rằng tác vụ đã dừng. Caller có thể hết thời gian chờ trong khi worker vẫn đang xử lý.

### 3.3. Kiểm tra trạng thái không thay thế lấy kết quả

`isDone()` hữu ích cho giao diện hiển thị hoặc quyết định có cần chờ thêm, nhưng nó không cung cấp kết quả:

```java
if (future.isDone()) {
    Integer value = future.get();
}
```

Nếu `isDone()` trả `true`, `get()` sẽ không phải chờ vì phép tính đã có trạng thái cuối; tuy nhiên, `get()` vẫn có thể ném `ExecutionException` hoặc `CancellationException`. Việc kiểm tra trạng thái không bỏ qua nhu cầu xử lý lỗi.

Tránh vòng lặp bận:

```java
// Không nên: liên tục chiếm CPU chỉ để đợi trạng thái đổi.
while (!future.isDone()) {
    // Busy waiting.
}
```

Thay vào đó, dùng `get()`, `get(timeout, unit)` hoặc `ExecutorCompletionService` tùy nhu cầu. Nếu cần cập nhật giao diện định kỳ, chọn một cơ chế lập lịch có khoảng chờ phù hợp thay vì quay vòng liên tục.

## 4. Các trạng thái và kết quả có thể quan sát

Ở góc nhìn của caller, một future thường đi qua các giai đoạn:

```text
             submit
                |
                v
       Chưa có trạng thái cuối
          /       |       \
         /        |        \
        v         v         v
   Thành công   Thất bại   Bị hủy
        |         |          |
        v         v          v
     get()      get()      get()
     trả V      ném        ném
                Execution   Cancellation
                Exception  Exception
```

Đây là mô hình khái niệm để hiểu kết quả mà caller quan sát; không nên suy ra mọi triển khai `Future` phải dùng đúng các trạng thái nội bộ như hình.

| Trạng thái cuối | `isDone()` | `isCancelled()` | Kết quả `get()` |
| --- | --- | --- | --- |
| Hoàn tất bình thường | `true` | `false` | Trả giá trị `V` |
| Tác vụ ném ngoại lệ | `true` | `false` | Ném `ExecutionException` |
| Đã hủy | `true` | `true` | Ném `CancellationException` |
| Còn đang chạy/chưa bắt đầu | `false` | `false` | Chờ hoặc timeout |

Future thường là đối tượng đại diện cho **một phép tính**. Sau khi có trạng thái cuối, gọi `get()` nhiều lần sẽ quan sát cùng kết quả hoặc cùng kiểu thất bại, thay vì chạy lại tác vụ.

## 5. Xử lý ngoại lệ khi lấy kết quả

`Future.get()` có thể phát sinh bốn loại ngoại lệ cần phân biệt.

| Ngoại lệ | Khi nào xảy ra? | Hướng xử lý |
| --- | --- | --- |
| `InterruptedException` | Thread đang chờ `get` bị interrupt | Khôi phục trạng thái interrupt hoặc truyền ngoại lệ lên |
| `ExecutionException` | Tác vụ kết thúc do ném ngoại lệ | Đọc `getCause()` để xem lỗi gốc |
| `CancellationException` | Future đã bị hủy | Xử lý như một kết quả hủy theo nghiệp vụ |
| `TimeoutException` | Overload có timeout hết thời gian chờ | Quyết định tiếp tục chờ, thử lại hoặc yêu cầu hủy |

### 5.1. ExecutionException và nguyên nhân gốc

`Callable.call()` có thể khai báo ném checked exception. Future lưu thất bại của tác vụ; khi caller gọi `get()`, ngoại lệ gốc được bọc trong `ExecutionException`:

```java
Future<String> future = executor.submit(new Callable<String>() {
    @Override
    public String call() throws Exception {
        throw new IOException("Không đọc được file");
    }
});

try {
    String value = future.get();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.out.println(cause.getClass().getSimpleName());
    System.out.println(cause.getMessage());
}
```

Kết quả phần lỗi:

```text
IOException
Không đọc được file
```

Không nên chỉ log `ex.getMessage()` nếu cần chẩn đoán lỗi gốc; hãy xem `getCause()` và giữ stack trace phù hợp.

### 5.2. InterruptedException: không nuốt tín hiệu ngắt

`InterruptedException` cho biết thread đang chờ đã bị yêu cầu ngắt. Nếu phương thức hiện tại không thể truyền ngoại lệ lên vì hợp đồng của nó, thường cần khôi phục cờ interrupt:

```java
try {
    return future.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Luồng chờ bị ngắt", ex);
} catch (ExecutionException ex) {
    throw new IllegalStateException("Tác vụ thất bại", ex.getCause());
}
```

Nếu phương thức có thể khai báo `throws InterruptedException`, truyền ngoại lệ lên thường là lựa chọn tốt vì tầng gọi cao hơn có thể quyết định dừng thao tác.

Tránh bắt `InterruptedException` rồi bỏ qua. Làm như vậy sẽ xóa tín hiệu ngắt và có thể khiến shutdown hoặc cancellation của ứng dụng không hoạt động như mong muốn.

### 5.3. CancellationException là trạng thái hủy, không phải task failure thông thường

Khi future bị hủy, `get()` ném `CancellationException`. Đây là unchecked exception, không phải `ExecutionException`. Ứng dụng nên quyết định hủy có phải kết quả hợp lệ (ví dụ người dùng rời màn hình) hay là tình huống cần ghi nhận.

Không gộp mọi ngoại lệ thành “tác vụ thất bại” nếu nghiệp vụ cần phân biệt: timeout, người dùng hủy, thread bị ngắt và lỗi thực thi có thể dẫn tới hành động khác nhau.

## 6. cancel và giới hạn của việc hủy tác vụ

`cancel(boolean mayInterruptIfRunning)` yêu cầu hủy computation:

```java
boolean accepted = future.cancel(true);
```

Tham số:

- `true`: nếu tác vụ đang chạy, yêu cầu interrupt thread thực hiện tác vụ khi implementation có thể xác định thread đó.
- `false`: không yêu cầu interrupt thread đang chạy; tác vụ có thể tiếp tục chạy dù future đã chuyển sang trạng thái bị hủy.
- Nếu tác vụ chưa bắt đầu, việc hủy thành công ngăn nó được thực thi qua future đó.

Giá trị boolean trả về cho biết yêu cầu hủy có được chấp nhận hay không. Có thể trả `false` nếu tác vụ đã hoàn tất hoặc không thể hủy ở trạng thái hiện tại.

**Hủy Future không đồng nghĩa cưỡng bức chấm dứt mã đang chạy.** Interrupt là tín hiệu hợp tác. Tác vụ cần kiểm tra trạng thái interrupt hoặc gọi API có thể phản ứng với interrupt để dừng đúng cách.

### 6.1. Tác vụ nên hợp tác với interruption

Ví dụ một tác vụ chạy theo từng đơn vị nhỏ:

```java
Callable<Integer> task = new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        int total = 0;

        for (int i = 0; i < 1000; i++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Đã yêu cầu dừng");
            }

            total += calculatePart(i);
        }

        return total;
    }
};
```

Khi caller gọi `cancel(true)`, tác vụ có cơ hội phát hiện tín hiệu ngắt tại ranh giới đơn vị công việc và dừng. Nếu tác vụ bỏ qua interrupt, chạy vòng lặp không điểm kiểm tra hoặc đang gọi thư viện không phản ứng với interrupt, nó có thể tiếp tục chạy.

### 6.2. Future có thể báo hủy trong khi mã tác vụ vẫn còn chạy

Với `cancel(true)`, future có thể chuyển sang trạng thái cancelled và `get()` ném `CancellationException`, trong khi mã tác vụ chưa kịp dừng. Vì thế:

- Không giải phóng tài nguyên dùng chung chỉ dựa trên việc `isCancelled()` đã thành `true` nếu worker vẫn có thể truy cập tài nguyên đó.
- Không giả định hủy future đã rollback side effect.
- Tác vụ cần có điểm kiểm tra interrupt và quy trình dọn dẹp tài nguyên trong `finally`.
- Nếu cần xác nhận worker thực sự kết thúc, cần cơ chế theo dõi vòng đời thực thi riêng; trạng thái Future bị hủy không phải acknowledgement cho mọi side effect.

## 7. Future và Java Memory Model

`Future` không chỉ là một hộp chứa kết quả. Hợp đồng API có **memory-consistency effect**: các hành động được thực hiện bởi computation xảy ra trước các hành động tiếp theo sau lời gọi `Future.get()` tương ứng ở một thread khác.

Ví dụ:

```java
final class Report {
    String title;
    int total;
}

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Report> future = executor.submit(new Callable<Report>() {
        @Override
        public Report call() {
            Report report = new Report();
            report.title = "Doanh thu";
            report.total = 420;
            return report;
        }
    });

    Report report = future.get();
    System.out.println(report.title + ": " + report.total);
} finally {
    executor.shutdown();
}
```

Sau khi `get()` trả về, các phép ghi trường được thực hiện trong computation được công bố tới thread đọc theo hợp đồng memory consistency của `Future`.

Tuy nhiên, điều này **không biến Report thành immutable hoặc thread-safe cho mọi lần truy cập sau đó**. Nếu một thread khác tiếp tục sửa `report.total` trong khi thread hiện tại đọc, các thao tác mới vẫn cần đồng bộ riêng.

Cách thiết kế tốt thường là tạo kết quả bất biến, chỉ công bố sau khi hoàn tất computation và không sửa object graph được chia sẻ ngoài hợp đồng.

## 8. Theo dõi nhiều tác vụ và nhận kết quả theo thứ tự hoàn thành

Nếu gửi nhiều tác vụ, lưu từng `Future` rồi gọi `get()` theo thứ tự gửi có thể khiến caller chờ một tác vụ chậm, dù các tác vụ khác đã hoàn tất.

Ví dụ:

```java
Future<String> first = executor.submit(slowTask);
Future<String> second = executor.submit(fastTask);

String a = first.get();  // Có thể chờ slowTask.
String b = second.get(); // Có thể đã hoàn tất từ trước.
```

Nếu cần xử lý tác vụ **theo thứ tự hoàn thành**, Java 5 cung cấp `ExecutorCompletionService<V>`.

### 8.1. ExecutorCompletionService

`ExecutorCompletionService` bọc một `ExecutorService`. Khi tác vụ hoàn tất, Future tương ứng được đưa vào hàng đợi hoàn thành; caller dùng `take()` hoặc `poll()` để lấy Future tiếp theo đã xong.

```java
ExecutorService executor = Executors.newFixedThreadPool(3);
CompletionService<String> completion =
        new ExecutorCompletionService<String>(executor);

try {
    completion.submit(taskA);
    completion.submit(taskB);
    completion.submit(taskC);

    for (int i = 0; i < 3; i++) {
        Future<String> completed = completion.take();
        String result = completed.get();
        System.out.println(result);
    }
} finally {
    executor.shutdown();
}
```

`take()` chờ tới khi có một Future hoàn thành; `poll()` trả ngay `null` nếu chưa có kết quả hoàn tất. Future lấy được vẫn cần gọi `get()` để nhận kết quả hoặc quan sát lỗi.

Cách này hữu ích khi mỗi tác vụ độc lập và caller có thể xử lý kết quả ngay khi nó xuất hiện, không phải đợi theo thứ tự submit.

### 8.2. CompletionService không thay thế Future

`CompletionService` giúp chọn Future theo thứ tự hoàn thành. `Future` vẫn cung cấp trạng thái, kết quả, ngoại lệ và cancellation của từng computation. Nếu cần hủy một tác vụ cụ thể, lưu lại Future được trả về từ `completion.submit(...)`:

```java
Future<String> search = completion.submit(searchTask);

// Khi người dùng không còn cần kết quả:
search.cancel(true);
```

Nếu chỉ dùng `take()` để lấy kết quả đã hoàn tất, caller vẫn nên xử lý `ExecutionException` và `CancellationException` như với Future thông thường.

## 9. FutureTask: khi cần một đối tượng vừa là Runnable vừa là Future

`FutureTask<V>` là triển khai chuẩn của `RunnableFuture<V>`, kết hợp hai vai trò:

- Có thể giao cho executor thực thi vì nó là `Runnable`.
- Có thể theo dõi kết quả vì nó triển khai `Future<V>`.

Ví dụ:

```java
Callable<Integer> calculation = new Callable<Integer>() {
    @Override
    public Integer call() {
        return 21 * 2;
    }
};

FutureTask<Integer> task = new FutureTask<Integer>(calculation);
executor.execute(task);

Integer result = task.get();
```

`ExecutorService.submit(callable)` thường đã tạo và quản lý một future nội bộ cho caller, nên phần lớn ứng dụng không cần tự tạo `FutureTask`. Dùng trực tiếp khi cần kiểm soát đối tượng `RunnableFuture` hoặc tích hợp nó vào một cơ chế thực thi cụ thể.

Không gọi `run()` của cùng một `FutureTask` từ nhiều nơi với kỳ vọng phép tính chạy nhiều lần; FutureTask đại diện cho một computation và quản lý trạng thái hoàn thành của nó.

## 10. Những giới hạn cần lưu ý khi dùng Future

### 10.1. Future không có callback hoàn tất trực tiếp

`Future` cơ bản không cung cấp phương thức đăng ký callback như `whenComplete`. Caller thường phải chờ `get()`, kiểm tra trạng thái hoặc dùng `CompletionService` để nhận kết quả hoàn tất.

Từ Java 8, `CompletableFuture` bổ sung khả năng kết hợp pipeline và callback. Đây là API hiện đại, không phải API legacy. Tuy nhiên, nó có mô hình và hợp đồng phong phú hơn `Future` cơ bản; không cần thay mọi `Future` hiện có bằng `CompletableFuture` nếu chỉ cần một handle để lấy kết quả.

### 10.2. get() có thể gây deadlock khi dùng thread pool không đúng cách

Một tác vụ đang chiếm worker của pool có thể submit một tác vụ khác vào **cùng pool** rồi gọi `get()` chờ kết quả. Nếu pool không còn worker rảnh để chạy tác vụ con, tác vụ cha có thể chờ mãi.

Ví dụ khái niệm với pool một thread:

```text
Worker duy nhất chạy task cha
          |
          v
Task cha submit task con
          |
          v
Task cha gọi childFuture.get()
          |
          v
Worker bị giữ bởi task cha
          |
          v
Task con nằm trong queue, không có worker chạy
          |
          v
Deadlock / chờ không kết thúc
```

Cần tránh chặn worker chờ công việc được lên lịch vào chính tài nguyên thực thi đang bị chiếm hết. Có thể thiết kế lại thành các bước không chặn, dùng executor phù hợp hoặc cơ chế phối hợp khác.

### 10.3. Timeout không phải timeout thực thi

`future.get(1, TimeUnit.SECONDS)` chỉ quy định caller chờ tối đa một giây cho lần gọi đó. Tác vụ vẫn có thể tiếp tục chạy sau khi `TimeoutException` được ném. Nếu cần dừng tác vụ, caller phải yêu cầu hủy và task phải hợp tác với interruption.

### 10.4. Không được bỏ qua Future của tác vụ quan trọng

Nếu submit tác vụ quan trọng rồi bỏ Future, ứng dụng có thể bỏ lỡ lỗi được lưu bên trong. Với `FutureTask` được dùng bởi `submit`, ngoại lệ của task thường không xuất hiện như uncaught exception trên worker; caller cần quan sát `get()` hoặc có cơ chế giám sát riêng.

Đối với công việc cần độ tin cậy cao, cần thêm logging, retry có kiểm soát, idempotency và lưu trạng thái nghiệp vụ. `Future` chỉ theo dõi computation trong tiến trình, không phải hệ thống hàng đợi bền vững hoặc bảo đảm tác vụ sống sót khi JVM dừng.

## 11. Ví dụ hoàn chỉnh: theo dõi kết quả, timeout và lỗi

Tạo tệp `FutureTrackingDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureTrackingDemo {

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<Integer> successful = executor.submit(
                new Callable<Integer>() {
                    @Override
                    public Integer call() {
                        return 6 * 7;
                    }
                }
            );

            Future<Integer> failed = executor.submit(
                new Callable<Integer>() {
                    @Override
                    public Integer call() throws Exception {
                        throw new IllegalArgumentException("invalid input");
                    }
                }
            );

            Future<String> slow = executor.submit(
                new Callable<String>() {
                    @Override
                    public String call() throws Exception {
                        Thread.sleep(3000);
                        return "completed";
                    }
                }
            );

            System.out.println("successfulDone=" + successful.isDone());
            System.out.println("result=" + successful.get());

            try {
                failed.get();
            } catch (ExecutionException ex) {
                System.out.println(
                    "failure=" + ex.getCause().getClass().getSimpleName()
                );
            }

            try {
                System.out.println(slow.get(100, TimeUnit.MILLISECONDS));
            } catch (TimeoutException ex) {
                System.out.println("slow=timeout");
                slow.cancel(true);
            } catch (ExecutionException ex) {
                System.out.println("slowFailure=" + ex.getCause());
            } catch (java.util.concurrent.CancellationException ex) {
                System.out.println("slow=cancelled");
            }
        } catch (ExecutionException ex) {
            System.out.println("unexpected=" + ex.getCause());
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
javac FutureTrackingDemo.java
java FutureTrackingDemo
```

Các dòng kết quả cần quan sát:

```text
successfulDone=true
result=42
failure=IllegalArgumentException
slow=timeout
```

Lưu ý về dòng đầu: tùy lịch thực thi, tác vụ nhanh có thể đã hoàn tất trước khi kiểm tra `isDone()`; nếu chưa xong, kết quả có thể là `false`. Vì vậy, kết quả trạng thái đầu tiên không phải một hằng số được bảo đảm. Những dòng `result`, `failure` và `slow=timeout` minh họa ba tình huống được xử lý trong ví dụ.

Tác vụ `slow` ngủ trong một khoảng thời gian; khi timeout, chương trình yêu cầu hủy bằng `cancel(true)`. `Thread.sleep` phản ứng với interrupt bằng `InterruptedException`, nên worker có thể thoát sớm. Ví dụ không dựa vào giả định rằng mọi tác vụ đều dừng được ngay khi hủy.

## 12. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Nghĩ `submit` trả kết quả trực tiếp | Caller không có kết quả `V` tại thời điểm submit | Nhận `Future<V>` rồi lấy kết quả bằng `get()` |
| Gọi `get()` ngay sau từng submit độc lập | Caller có thể chờ tuần tự | Submit các tác vụ trước, thu kết quả sau |
| Nghĩ `isDone()` nghĩa là thành công | Future thất bại hoặc bị hủy cũng done | Gọi `get()` và xử lý ngoại lệ |
| Dùng `get()` không timeout cho tác vụ có deadline | Caller có thể chờ vô hạn | Dùng `get(timeout, unit)` và chính sách timeout |
| Nghĩ timeout tự hủy task | Worker có thể tiếp tục chạy | Gọi `cancel` nếu chính sách yêu cầu và thiết kế task hợp tác |
| Bắt `InterruptedException` rồi bỏ qua | Mất tín hiệu ngắt | Truyền lên hoặc khôi phục cờ interrupt |
| Chỉ log `ExecutionException` mà bỏ cause | Khó xác định lỗi gốc | Kiểm tra `getCause()` và stack trace |
| Không xử lý `CancellationException` | Hủy bị nhầm với thành công/thất bại thông thường | Xác định hành vi nghiệp vụ khi task bị hủy |
| Vòng lặp liên tục gọi `isDone()` | Busy waiting, tiêu thụ CPU | Dùng `get`, timeout hoặc CompletionService |
| Nghĩ cancel(true) chấm dứt cưỡng bức task | Task có thể bỏ qua interrupt | Thiết kế điểm dừng hợp tác và cleanup |
| Chặn worker chờ task con trong cùng pool | Có thể deadlock khi hết worker | Tránh dependency blocking hoặc thiết kế pool/phối hợp phù hợp |
| Bỏ Future của tác vụ quan trọng | Bỏ sót exception được lưu trong Future | Quan sát Future hoặc dùng cơ chế giám sát rõ ràng |

## 13. Bài tập tự kiểm tra

Cho đoạn chương trình:

```java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        throw new IOException("data unavailable");
    }
});
```

Hãy trả lời:

1. `submit` có trả về `Future<Integer>` nếu tác vụ sau đó thất bại không?
2. Ngoại lệ `IOException` xuất hiện trực tiếp ở dòng `submit` hay khi gọi `future.get()`?
3. Khi `get()` quan sát tác vụ thất bại, caller nhận `ExecutionException` hay `IOException`?
4. Dùng phương thức nào để lấy nguyên nhân gốc của `ExecutionException`?
5. Nếu `future.isDone()` trả `true`, có thể kết luận tác vụ thành công không?
6. Nếu `future.get(100, TimeUnit.MILLISECONDS)` ném `TimeoutException`, tác vụ có tự động dừng không?
7. Sau `future.cancel(true)` thành công, `future.isDone()` và `future.isCancelled()` trả gì?
8. Vì sao `while (!future.isDone()) {}` là cách chờ không tốt?
9. Khi có ba tác vụ và muốn nhận kết quả theo thứ tự hoàn thành, nên cân nhắc API nào?
10. Vì sao `Future.get()` có ích đối với khả năng nhìn thấy dữ liệu mà task đã ghi trước khi hoàn tất?

**Đáp án:**

1. Có, nếu executor chấp nhận tác vụ. Future biểu diễn cả kết quả thành công lẫn trạng thái thất bại.
2. Thông thường lỗi của phần thân task được lưu trong Future; caller quan sát nó khi gọi `get()`.
3. `ExecutionException`; đây là wrapper cho lỗi trong computation.
4. `getCause()`.
5. Không. Done có thể là thành công, thất bại hoặc bị hủy.
6. Không. Timeout chỉ kết thúc lần chờ của caller; task có thể vẫn chạy.
7. Nếu cancel thành công, `isDone()` là `true` và `isCancelled()` là `true`.
8. Đây là busy waiting, liên tục chiếm CPU trong khi không có công việc hữu ích.
9. `ExecutorCompletionService` với `take()` hoặc `poll()`.
10. `Future` có memory-consistency effect: hành động trong computation xảy ra trước các hành động tiếp theo sau `get()` thành công ở thread khác.

## 14. Tài liệu tham khảo

- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): hợp đồng kết quả, trạng thái, timeout, cancellation và memory consistency.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown và quản lý tác vụ.
- [Java SE API — Callable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): tác vụ có kết quả và ngoại lệ.
- [Java SE API — FutureTask](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/FutureTask.html): triển khai RunnableFuture.
- [Java SE API — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): nhận Future theo thứ tự hoàn thành.
- [Java SE API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): API hiện đại cho pipeline và callback bất đồng bộ.

**Ghi nhớ:** `Future<V>` là handle theo dõi kết quả của một computation, không phải thread và cũng không phải bảo đảm task sẽ thành công. Dùng `get()` để nhận kết quả, `get(timeout, unit)` để giới hạn thời gian chờ, `isDone()`/`isCancelled()` để kiểm tra trạng thái và `cancel(...)` để yêu cầu hủy. Luôn xử lý `ExecutionException`, `CancellationException` và `InterruptedException`; timeout không tự dừng worker, còn hủy chỉ có hiệu quả thực tế khi tác vụ hợp tác với interruption.
