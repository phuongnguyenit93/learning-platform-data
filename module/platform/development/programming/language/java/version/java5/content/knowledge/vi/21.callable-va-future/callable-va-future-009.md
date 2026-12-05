# FutureTask kết hợp Runnable với Future

## 1. Một đối tượng vừa có thể chạy vừa có thể lấy kết quả

Thông thường, Java phân biệt hai vai trò:

- **Runnable** mô tả một công việc có thể chạy bằng phương thức run(), nhưng không trả kết quả qua chữ ký phương thức.
- **Future<V>** đại diện cho kết quả sẽ có trong tương lai, cho phép kiểm tra trạng thái, chờ kết quả hoặc yêu cầu hủy.
- **Callable<V>** mô tả một computation có thể trả về giá trị và ném checked exception.

**FutureTask<V>** kết hợp khả năng chạy và khả năng giữ kết quả. Nó triển khai **RunnableFuture<V>**, mà RunnableFuture mở rộng cả Runnable và Future<V>. Vì vậy, cùng một đối tượng FutureTask có thể được giao cho một thread hoặc executor để chạy, đồng thời được giữ lại để lấy kết quả, kiểm tra lỗi và hủy công việc.

Đây là API có từ Java 5 và vẫn còn thiết thực trong Java hiện đại, nhất là khi cần biểu diễn một computation có kết quả nhưng muốn chủ động điều khiển cách chạy nó. Bài học tập trung vào quan hệ giữa Callable, Runnable, Future và FutureTask, vòng đời một lần chạy, xử lý exception, cancellation, interrupt và memory consistency.

Sau bài học, bạn có thể:

- Giải thích FutureTask<V> là một RunnableFuture<V> và dùng được ở cả hai phía.
- Chọn constructor phù hợp với Callable<V> hoặc Runnable kèm kết quả định sẵn.
- Chạy FutureTask bằng Thread hoặc ExecutorService.execute().
- Dùng get(), get(timeout, unit), isDone(), isCancelled() và cancel() đúng ngữ nghĩa.
- Phân biệt lỗi của computation, timeout khi chờ và việc hủy task.
- Hiểu done(), tính một lần chạy và giới hạn của runAndReset().
- Giải thích quan hệ happens-before khi thread khác gọi FutureTask.get().
- Biết khi nào dùng FutureTask và khi nào API CompletableFuture phù hợp hơn.

## 2. Các kiểu nền tảng: Runnable, Callable, Future và RunnableFuture

| Kiểu | Vai trò | Phương thức chính | Có kết quả trả về? |
| --- | --- | --- | --- |
| Runnable | Mô tả công việc có thể chạy | void run() | Không |
| Callable<V> | Mô tả computation có kết quả | V call() throws Exception | Có |
| Future<V> | Handle đại diện cho kết quả tương lai | get(), cancel(), isDone() | Cung cấp cách lấy kết quả |
| RunnableFuture<V> | Kết hợp task có thể chạy với handle kết quả | run() cùng các phương thức Future | Có |
| FutureTask<V> | Triển khai cụ thể của RunnableFuture<V> | run(), get(), cancel() | Có |

Sơ đồ quan hệ:

~~~text
              Runnable                 Future<V>
                  \                       /
                   \                     /
                    +-- RunnableFuture<V>+
                              |
                              v
                         FutureTask<V>
                              ^
                              |
                         Executor / Thread
                         gọi run() để chạy
~~~

Callable<V> không phải interface cha của FutureTask. Thay vào đó, constructor của FutureTask nhận một Callable<V> để làm computation. Sau đó chính FutureTask đóng vai trò RunnableFuture<V>.

Ví dụ đơn giản:

~~~java
Callable<Integer> computation = () -> 20 + 22;
FutureTask<Integer> task = new FutureTask<>(computation);

// FutureTask là Runnable:
new Thread(task).start();

// FutureTask đồng thời là Future:
Integer result = task.get();
System.out.println(result); // 42
~~~

Đối tượng task vừa được truyền cho constructor Thread(Runnable), vừa được gọi get() để lấy kết quả. Không cần tạo một wrapper riêng để lưu Callable và một đối tượng khác để lưu trạng thái Future.

## 3. Hai constructor phổ biến

FutureTask<V> cung cấp hai cách tạo task:

~~~java
FutureTask(Callable<V> callable)
FutureTask(Runnable runnable, V result)
~~~

### 3.1. Dùng Callable khi computation tạo ra kết quả

~~~java
Callable<String> callable = () -> {
    // Thực hiện công việc có thể ném checked exception.
    return "report-ready";
};

FutureTask<String> task = new FutureTask<>(callable);
~~~

Khi chạy xong bình thường, giá trị trả về từ call() trở thành kết quả của FutureTask. Nếu computation ném exception, kết quả đó được lưu dưới dạng thất bại; thread lấy kết quả sẽ nhận ExecutionException từ get().

### 3.2. Dùng Runnable khi muốn gắn một kết quả cố định

~~~java
Runnable runnable = () -> saveAuditRecord();

FutureTask<String> task =
        new FutureTask<>(runnable, "AUDIT_SAVED");
~~~

Runnable không trả kết quả. Constructor thứ hai cho phép cung cấp giá trị result riêng, được trả về khi run() hoàn tất bình thường. Giá trị này không phải kết quả do Runnable.run() trả về; nó là kết quả đã được truyền khi tạo FutureTask.

### 3.3. Chọn constructor nào?

| Nhu cầu | Constructor |
| --- | --- |
| Tính toán và trả giá trị được tạo trong task | FutureTask<>(Callable<V>) |
| Chạy side effect và chỉ cần kết quả cố định sau khi hoàn tất | FutureTask<>(Runnable, V) |
| Chạy task không cần kết quả và không cần Future handle | Có thể dùng Runnable trực tiếp với Executor |

Không nên dùng constructor Runnable kèm kết quả giả chỉ để biến mọi task thành Callable. Hãy chọn kiểu thể hiện đúng hợp đồng của công việc.

## 4. FutureTask được thực thi như thế nào?

Vì FutureTask triển khai Runnable, có thể giao nó cho Thread:

~~~java
FutureTask<Integer> task = new FutureTask<>(() -> 6 * 7);
Thread worker = new Thread(task, "calculation-worker");
worker.start();

Integer result = task.get(); // 42
~~~

Hoặc giao cho executor:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;

public final class FutureTaskExecutorDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        FutureTask<Integer> task = new FutureTask<>(() -> 6 * 7);

        try {
            executor.execute(task);
            System.out.println(task.get()); // 42
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Ở đây dùng execute(task) vì FutureTask đã là một RunnableFuture. Executor nhận nó như task có thể chạy; caller giữ chính đối tượng task để lấy kết quả.

### Vì sao ví dụ dùng execute thay vì submit?

ExecutorService.submit(Runnable) cũng nhận được FutureTask, vì FutureTask là Runnable. Tuy nhiên, submit sẽ tạo/trả về một Future handle bên ngoài cho việc chạy Runnable đó. Nếu gọi:

~~~java
FutureTask<Integer> task = new FutureTask<>(() -> 42);
Future<?> outer = executor.submit(task);
~~~

thì có hai handle khác nhau:

- task.get() trả về Integer 42 của computation bên trong FutureTask.
- outer.get() chỉ chờ Runnable là task hoàn tất; giá trị của outer Future thường là null vì overload được chọn là submit(Runnable).

Cách này không sai nhưng dễ gây nhầm lẫn. Khi đã tự tạo FutureTask và muốn dùng chính kết quả của nó, executor.execute(task) rõ ràng hơn.

## 5. Vòng đời: FutureTask là computation một lần

FutureTask được thiết kế để đại diện cho một computation có trạng thái hoàn tất. Một lần chạy có thể:

- Hoàn tất bình thường và lưu kết quả.
- Hoàn tất bất thường do computation ném exception.
- Bị hủy trước hoặc trong khi đang chạy.

Mô hình khái niệm:

~~~text
                  NEW
                   |
                   | run()
          +--------+---------+
          |                  |
          v                  v
      COMPLETED           RUNNING
          |                  |
          |            +-----+------+
          |            |            |
          |            v            v
          |        SUCCESS       FAILURE
          |            |            |
          +------------+------------+
                       |
                       v
                 TERMINAL STATE

          cancel() có thể chuyển task chưa
          hoàn tất sang trạng thái CANCELLED.
~~~

Sơ đồ là mô hình học tập, không phải danh sách trạng thái nội bộ công khai của JDK. Điều cần dựa vào ở API là:

- isDone() trả true khi computation đã hoàn tất, kể cả hoàn tất bình thường, bằng exception hoặc bị hủy.
- isCancelled() chỉ ra Future đã bị hủy.
- get() lấy kết quả nếu hoàn tất bình thường; nếu thất bại hoặc bị hủy, nó báo lỗi tương ứng.
- Gọi run() nhiều lần không làm computation được thực hiện lại sau khi FutureTask đã hoàn tất hoặc đã được một thread nhận chạy.

Nếu hai thread cùng gọi run() trên một FutureTask, cơ chế nội bộ bảo đảm computation không được thực hiện hai lần như hai lần chạy độc lập. Một FutureTask không phải queue task tái sử dụng để chạy lặp vô hạn.

## 6. Lấy kết quả bằng get()

get() chờ computation hoàn tất rồi trả kết quả:

~~~java
FutureTask<String> task =
        new FutureTask<>(() -> "document-created");

new Thread(task).start();

String result = task.get();
System.out.println(result);
~~~

Nếu task chưa chạy hoặc đang chạy, caller có thể phải chờ. Nếu đã hoàn tất bình thường, get() trả cùng kết quả đã được lưu. Nhiều lần gọi get() sau khi hoàn tất đều có thể nhận cùng kết quả; FutureTask không tiêu thụ kết quả như thao tác lấy phần tử khỏi queue.

Các exception quan trọng:

| Tình huống | Kết quả của get() |
| --- | --- |
| Task hoàn tất bình thường | Trả về giá trị V |
| Task computation ném exception | Ném ExecutionException, nguyên nhân ở getCause() |
| Task bị hủy | Ném CancellationException |
| Thread đang chờ get bị interrupt | Ném InterruptedException |

InterruptedException ở đây là thread đang chờ kết quả bị interrupt. Nó không tự động có nghĩa computation được hủy. Nếu ứng dụng muốn hủy task, cần gọi cancel(...) theo chính sách riêng.

## 7. get(timeout, unit): giới hạn thời gian chờ

Một caller có thể không muốn chờ vô hạn:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    String result = task.get(2, TimeUnit.SECONDS);
    System.out.println(result);
} catch (TimeoutException e) {
    System.out.println("Computation chưa hoàn tất trong thời hạn chờ");
}
~~~

Timeout chỉ giới hạn thời gian caller chờ kết quả. Nếu hết hai giây mà task chưa xong:

- get(timeout, unit) ném TimeoutException.
- FutureTask không tự động chuyển sang cancelled.
- Computation có thể tiếp tục chạy.
- Caller có thể chờ lại, tiếp tục xử lý, hoặc gọi cancel(true) nếu nghiệp vụ quyết định hủy.

Không nên nhầm timeout của get với timeout thực thi của task. Muốn giới hạn thời gian công việc, cần thiết kế cancellation, timeout ở các thao tác I/O và deadline ở tầng nghiệp vụ.

## 8. Exception của computation được chuyển qua Future

Một ưu điểm quan trọng của FutureTask là lỗi xảy ra trong thread worker có thể được caller quan sát qua get():

~~~java
FutureTask<Integer> task = new FutureTask<>(() -> {
    throw new IllegalStateException("invalid input");
});

new Thread(task).start();

try {
    Integer value = task.get();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.out.println(cause.getClass().getSimpleName());
    System.out.println(cause.getMessage());
}
~~~

Caller nhận ExecutionException; exception gốc nằm trong getCause(). Điều này giúp luồng điều phối xử lý lỗi mà không cần task tự ghi ra console hoặc chia sẻ một biến lỗi mutable.

Cần phân biệt:

- **Lỗi của task:** được FutureTask lưu lại và quan sát qua ExecutionException.
- **Lỗi khi chờ:** InterruptedException hoặc TimeoutException xuất phát từ thao tác get.
- **Task bị hủy:** CancellationException khi lấy kết quả.
- **Lỗi cấu hình hoặc submit:** ví dụ executor đã shutdown có thể từ chối task bằng RejectedExecutionException trước khi computation được thực thi.

Không nên bắt ExecutionException rồi bỏ qua. Hãy log nguyên nhân có kiểm soát, chuyển thành lỗi nghiệp vụ phù hợp hoặc thực hiện retry nếu thao tác có tính idempotent và chính sách retry cho phép.

## 9. Cancellation và ý nghĩa của cancel(true)

FutureTask.cancel(boolean mayInterruptIfRunning) yêu cầu hủy computation:

~~~java
boolean cancelled = task.cancel(true);
~~~

- cancel(false) không yêu cầu interrupt thread đang chạy. Nếu task chưa bắt đầu, nó có thể bị ngăn không cho chạy; nếu đã chạy, code có thể tiếp tục nhưng Future đã mang trạng thái cancelled.
- cancel(true) yêu cầu interrupt thread đang chạy nếu implementation có thể xác định worker thực thi. Task phải hợp tác với interrupt.
- Nếu task đã hoàn tất hoặc đã bị hủy, lời gọi cancel mới có thể trả false.
- Sau khi hủy thành công, isCancelled() và isDone() trả true; get() ném CancellationException.

**Interrupt không phải cơ chế cưỡng chế kết thúc thread.** Nếu computation không kiểm tra interrupt và không gọi API blocking có hỗ trợ interrupt, nó có thể tiếp tục thực hiện side effect sau khi FutureTask đã được hủy về mặt trạng thái.

Ví dụ task có thể hủy hợp tác:

~~~java
Callable<Integer> work = () -> {
    int total = 0;
    while (!Thread.currentThread().isInterrupted()) {
        total += processOneBatch();
        if (batchLimitReached(total)) {
            break;
        }
    }
    return total;
};
~~~

Nếu task bắt InterruptedException, nó nên dọn tài nguyên và kết thúc theo hợp đồng; nếu không thể truyền exception ra ngoài, thường cần khôi phục interrupt status bằng Thread.currentThread().interrupt() trước khi thoát. Đừng xóa dấu interrupt rồi tiếp tục vòng lặp vô hạn.

Một lần gọi cancel(true) cũng không bảo đảm rollback các side effect đã xảy ra. Với thanh toán, ghi file hoặc gọi dịch vụ từ xa, cần thiết kế tính idempotent, transaction và bù trừ riêng; cancellation chỉ là tín hiệu điều khiển luồng thực thi.

## 10. done(): hook khi FutureTask chuyển sang trạng thái kết thúc

FutureTask cho phép subclass override phương thức done(). Hook này được gọi khi computation hoàn tất, thất bại hoặc bị hủy:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.FutureTask;

final class LoggingFutureTask<V> extends FutureTask<V> {
    LoggingFutureTask(Callable<V> callable) {
        super(callable);
    }

    @Override
    protected void done() {
        if (isCancelled()) {
            System.out.println("Task was cancelled");
        } else {
            System.out.println("Task reached a terminal state");
        }
    }
}
~~~

done() hữu ích cho bookkeeping, metrics hoặc phát tín hiệu hoàn tất. Nó được gọi trên thread đang hoàn tất computation hoặc thread thực hiện quá trình hủy; vì vậy:

- Giữ hook ngắn, không thực hiện I/O dài hoặc chờ task khác.
- Không giả định hook luôn chạy trên một worker thread cố định.
- Không dùng hook như cơ chế bảo đảm task thành công; cần kiểm tra trạng thái hoặc đọc kết quả nếu muốn phân biệt thành công và thất bại.
- Nếu cần lấy kết quả trong done(), Future đã ở trạng thái kết thúc nên get() không phải chờ computation; tuy nhiên vẫn phải xử lý ExecutionException và CancellationException.

Trong nhiều ứng dụng, không cần subclass FutureTask. Chỉ nên dùng done() khi có nhu cầu bookkeeping gắn trực tiếp với vòng đời của task và có hợp đồng rõ ràng.

## 11. runAndReset(): trường hợp mở rộng, không phải cách chạy lại thông thường

FutureTask có phương thức protected runAndReset() dành cho subclass. Nó thực thi computation nhưng không lưu kết quả thành trạng thái hoàn tất; nếu chạy thành công và không bị hủy, task có thể trở lại trạng thái sẵn sàng cho một lần thực hiện tiếp theo.

Đây là cơ chế phục vụ các thiết kế chuyên biệt như một computation được kích hoạt lặp lại bởi subclass. Nó không phải API public để caller tùy ý chạy lại một FutureTask đã hoàn tất.

Cần nhớ:

- runAndReset() là protected, không gọi trực tiếp từ code sử dụng thông thường.
- Kết quả của lần chạy không được công bố qua get() như một Future đã hoàn tất.
- Nếu computation thất bại hoặc task bị hủy, trạng thái không đơn giản quay lại như trước.
- Subclass phải thiết kế việc kích hoạt, đồng bộ và vòng đời lặp một cách cẩn thận.

Với công việc định kỳ trong ứng dụng hiện đại, thường nên cân nhắc ScheduledExecutorService thay vì tự xây cơ chế lặp dựa trên runAndReset(). Chọn API mức cao giúp hợp đồng thời gian, hủy và shutdown rõ hơn.

## 12. Memory consistency: get() tạo quan hệ happens-before

Future không chỉ là nơi cất kết quả. Hợp đồng memory consistency của Future quy định rằng:

> Các hành động được computation thực hiện happen-before các hành động tiếp theo sau lần gọi Future.get() tương ứng ở thread khác.

Ví dụ:

~~~java
final class ResultBox {
    int value;
    String label;
}

FutureTask<ResultBox> task = new FutureTask<>(() -> {
    ResultBox result = new ResultBox();
    result.value = 42;
    result.label = "ready";
    return result;
});

new Thread(task).start();

ResultBox result = task.get();
System.out.println(result.value); // 42
System.out.println(result.label); // ready
~~~

Các thao tác ghi vào object kết quả trong computation xảy ra trước các thao tác đọc sau khi get() trả về theo quan hệ happens-before của Future. Thread nhận kết quả có thể quan sát những cập nhật đã thực hiện trước khi computation hoàn tất.

Điều này không biến object kết quả thành immutable hoặc thread-safe mãi mãi. Nếu caller chia sẻ result cho thread khác và nhiều thread tiếp tục sửa các trường, vẫn cần một giao thức đồng bộ hóa phù hợp. Quan hệ Future bảo đảm việc công bố kết quả hoàn tất, không tự bảo vệ mọi thay đổi sau đó.

Nếu caller không gọi get() hoặc không dùng một cơ chế đồng bộ khác, đừng suy luận rằng chỉ vì worker đã in “done” thì mọi dữ liệu chia sẻ đã được công bố an toàn.

## 13. FutureTask thread-safe nhưng dữ liệu bên trong task vẫn phải được bảo vệ

FutureTask điều phối trạng thái của chính nó an toàn giữa nhiều thread. Điều đó không làm cho các object mà computation truy cập tự động thread-safe.

~~~java
List<String> shared = new ArrayList<>();

FutureTask<Void> first = new FutureTask<>(() -> {
    shared.add("A");
    return null;
});

FutureTask<Void> second = new FutureTask<>(() -> {
    shared.add("B");
    return null;
});
~~~

Nếu hai task được chạy đồng thời, hai lần sửa ArrayList không được bảo vệ và có thể gây race. Việc mỗi task có một FutureTask riêng không đồng bộ hóa collection chung.

Có thể chọn:

- Thu kết quả độc lập qua từng Future rồi hợp nhất ở thread điều phối.
- Dùng collection concurrent phù hợp.
- Bảo vệ thao tác bằng cùng monitor hoặc Lock.
- Tránh chia sẻ mutable state giữa các computation.

Ngoài ra, không nên submit task phụ vào cùng một pool rồi chờ Future của nó khi mọi worker đều đang bị chiếm bởi task cha. Tình huống này có thể gây thread starvation hoặc deadlock. FutureTask không tự mở rộng pool hay bảo đảm một task đang chờ sẽ được cấp worker.

## 14. So sánh FutureTask với CompletableFuture

CompletableFuture được bổ sung trong Java 8 và là API hiện đại cho composition của các computation bất đồng bộ. FutureTask vẫn hữu ích khi muốn một đối tượng task vừa chạy được vừa có Future handle, nhưng hai API có mục tiêu khác nhau.

| Tiêu chí | FutureTask<V> | CompletableFuture<V> |
| --- | --- | --- |
| Vai trò | Runnable + Future cho một computation | Future + CompletionStage, hỗ trợ chuỗi xử lý |
| Khởi chạy | Gọi run() hoặc giao cho Thread/Executor | Thường dùng supplyAsync()/runAsync() hoặc hoàn tất thủ công |
| Kết quả | Một kết quả cuối cùng, lấy bằng get() | Có thể nối nhiều stage, biến đổi và kết hợp kết quả |
| Callback | Có hook done() khi subclass | Có các stage như thenApply(), thenCompose(), whenComplete() |
| Hoàn tất thủ công | Không có API public tương đương complete(value) | Có complete()/completeExceptionally() |
| Chạy lại | Một computation một lần; runAndReset() chỉ dành cho subclass chuyên biệt | Mỗi stage có vòng đời riêng; có thể xây pipeline mới |
| Phù hợp | Tích hợp một Runnable/Callable với Future handle | Pipeline bất đồng bộ, kết hợp nhiều kết quả, callback và xử lý lỗi theo stage |

Ví dụ CompletableFuture:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> result =
        CompletableFuture.supplyAsync(() -> 20 + 22)
                .thenApply(value -> value * 2);

System.out.println(result.join()); // 84
~~~

Không nên chuyển mọi FutureTask sang CompletableFuture chỉ vì API mới hơn. Nếu cần một task cụ thể có thể giao trực tiếp cho executor và giữ handle để cancel/get, FutureTask diễn đạt tốt. Nếu cần pipeline gồm nhiều bước phụ thuộc hoặc kết hợp nhiều nguồn bất đồng bộ, CompletableFuture thường phù hợp hơn.

## 15. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Nghĩ FutureTask chỉ là Future | Không tận dụng được việc giao trực tiếp cho Thread/Executor | Nhớ FutureTask triển khai RunnableFuture |
| Gọi get() ngay sau khi tạo task nhưng chưa chạy | Caller có thể chờ vô hạn | Bảo đảm task được giao cho thread/executor hoặc chạy run() |
| Gọi submit(task) rồi đọc nhầm Future bên ngoài | outer.get() thường trả null với overload Runnable | Dùng execute(task) rồi đọc task.get() khi muốn kết quả của FutureTask |
| Nghĩ timeout của get tự hủy task | Computation có thể tiếp tục chạy | Gọi cancel theo chính sách và thiết kế task hợp tác interrupt |
| Nghĩ cancel(true) cưỡng chế dừng thread | Task có thể bỏ qua interrupt và tiếp tục side effect | Kiểm tra interrupt, dùng API có thể ngắt và cleanup |
| Bỏ qua ExecutionException | Mất lỗi thực tế của computation | Đọc getCause() và xử lý theo hợp đồng |
| Nuốt InterruptedException | Làm mất tín hiệu hủy/chờ của thread caller | Truyền tiếp hoặc khôi phục interrupt status |
| Dùng lại FutureTask như task lặp | Lần run() sau không thực hiện computation mới | Tạo FutureTask mới hoặc dùng API scheduling phù hợp |
| Override done() rồi làm I/O dài | Giữ thread hoàn tất/hủy task lâu | Giữ hook ngắn và chuyển việc nặng sang executor khác khi cần |
| Nghĩ FutureTask bảo vệ object dùng chung | Task vẫn có thể race trên collection/field chia sẻ | Dùng lock, atomic hoặc concurrent collection |
| Nghĩ FutureTask tự chạy khi được tạo | Constructor chỉ thiết lập computation và trạng thái ban đầu | Gọi run() hoặc giao cho executor/thread |

## 16. Bài tập thực hành

Một ứng dụng cần tính tổng giá trị của một tệp dữ liệu. Công việc có thể mất vài giây và cần cho phép caller chờ tối đa ba giây trước khi quyết định có tiếp tục chờ hay không.

~~~java
Callable<Long> computation = () -> calculateFileTotal(file);
FutureTask<Long> task = new FutureTask<>(computation);

executor.execute(task);
~~~

**Câu hỏi:**

1. Vì sao task có thể truyền trực tiếp vào execute(Runnable)?
2. Sau khi executor chạy task, caller dùng API nào để chờ tối đa ba giây?
3. Nếu get(3, TimeUnit.SECONDS) ném TimeoutException, task có tự bị hủy không?
4. Nếu caller gọi cancel(true), điều gì cần có trong computation để nó dừng hợp tác?
5. Nếu calculateFileTotal ném IOException, caller nhận exception nào từ get()?
6. Nếu task ghi dữ liệu vào object kết quả trước khi trả về, quan hệ bộ nhớ nào bảo đảm caller đọc được sau get()?
7. Vì sao không nên gọi executor.submit(task) rồi mặc định Future trả về là Future có kiểu Long?

### Đáp án định hướng

1. FutureTask<Long> triển khai RunnableFuture<Long>, mà interface này mở rộng Runnable và Future<Long>.
2. Dùng task.get(3, TimeUnit.SECONDS).
3. Không. Timeout chỉ kết thúc lần chờ của caller; task có thể tiếp tục chạy.
4. Task cần kiểm tra interrupt hoặc dùng các thao tác blocking/I/O có hỗ trợ interrupt, đồng thời giải phóng tài nguyên trong finally.
5. ExecutionException; nguyên nhân IOException được lấy qua getCause().
6. Các hành động của computation happen-before các hành động sau lần Future.get() tương ứng.
7. submit(Runnable) được chọn; Future ngoài biểu diễn hoàn tất của Runnable và thường có kết quả null. Dùng execute(task) rồi đọc task.get() để lấy Long của FutureTask.

## 17. Checklist sử dụng FutureTask trong ứng dụng

Trước khi đưa FutureTask vào code:

1. **Chọn đúng hợp đồng task:** Dùng Callable nếu computation tạo kết quả; dùng Runnable + result nếu kết quả đã định trước.
2. **Xác định ai chạy task:** Thread trực tiếp hay ExecutorService; không để task ở trạng thái NEW mà quên khởi chạy.
3. **Giữ đúng Future handle:** Nếu tự tạo FutureTask, dùng chính nó để gọi get/cancel; tránh nhầm với Future ngoài từ submit(Runnable).
4. **Đặt chính sách chờ:** get vô hạn hay get có timeout; timeout có dẫn đến cancellation hay chỉ chuyển sang phương án khác?
5. **Xử lý đủ exception:** InterruptedException, ExecutionException, CancellationException và TimeoutException.
6. **Thiết kế cancellation hợp tác:** Task phải có điểm kiểm tra interrupt và cleanup tài nguyên.
7. **Giữ done hook ngắn:** Không chặn thread hoàn tất task bằng callback nặng.
8. **Không tái sử dụng tùy tiện:** Một FutureTask đại diện cho một lần computation; tạo task mới cho lần chạy mới.
9. **Bảo vệ trạng thái chia sẻ:** FutureTask thread-safe không làm dữ liệu bên ngoài tự thread-safe.
10. **Dựa vào memory consistency:** Dùng get hoặc cơ chế đồng bộ khác để công bố kết quả cho thread đọc.
11. **Chọn API phù hợp:** FutureTask cho task đơn có thể chạy; CompletableFuture cho pipeline bất đồng bộ; ScheduledExecutorService cho lịch chạy.

FutureTask<V> là cầu nối hữu ích giữa một computation có thể chạy (Runnable) và một kết quả có thể chờ/lấy (Future<V>). Hiểu rõ constructor, vòng đời một lần chạy, cách xử lý lỗi và cancellation, cùng quan hệ happens-before của get() giúp thiết kế code bất đồng bộ an toàn. API này vẫn phù hợp trong Java hiện đại khi cần điều khiển một task cụ thể; với pipeline nhiều stage, hãy cân nhắc các abstraction cao hơn thay vì ép FutureTask đảm nhiệm mọi vai trò.
