# ExecutorCompletionService và thu kết quả theo thứ tự hoàn tất

## 1. Vì sao cần thu kết quả theo thứ tự hoàn tất?

Khi một ứng dụng gửi nhiều tác vụ độc lập tới thread pool, thời gian thực hiện của chúng thường khác nhau. Một tác vụ truy vấn cache có thể hoàn tất rất nhanh, trong khi tác vụ đọc dữ liệu từ dịch vụ bên ngoài mất nhiều thời gian hơn.

Nếu lưu các `Future` theo thứ tự gửi rồi gọi `get()` lần lượt, caller có thể phải chờ tác vụ đầu tiên dù các tác vụ phía sau đã hoàn tất. Cách làm này tạo ra **head-of-line blocking** ở luồng thu thập kết quả.

`ExecutorCompletionService<V>` giải quyết vấn đề đó bằng cách đưa các `Future` đã hoàn tất vào một hàng đợi hoàn thành. Caller lấy Future tiếp theo bằng `take()` hoặc `poll()`, sau đó gọi `get()` để nhận kết quả hoặc xử lý lỗi.

API này thuộc `java.util.concurrent`, được đưa vào từ Java 5 và vẫn còn phù hợp trong Java hiện đại khi cần thu kết quả theo thứ tự hoàn tất. Nó phối hợp `Executor`/`ExecutorService`, `Callable` và `Future` mà không buộc caller phải tự xây dựng hàng đợi thông báo hoàn thành.

Bài thuộc chương **Callable và Future** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào hợp đồng của `CompletionService`, cách dùng `ExecutorCompletionService`, thứ tự hoàn tất, lỗi và cancellation, quản lý hàng đợi kết quả cùng các giới hạn cần biết khi vận hành.

## 2. CompletionService và ExecutorCompletionService

`CompletionService<V>` là giao diện kết hợp hai việc:

1. Nhận tác vụ để thực thi và trả về `Future<V>` tương ứng.
2. Cung cấp cách lấy các `Future` đã hoàn tất theo thứ tự chúng được đưa vào hàng đợi hoàn thành.

`ExecutorCompletionService<V>` là triển khai chuẩn dựa trên một `Executor`. Cách dùng phổ biến:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
CompletionService<String> completion =
        new ExecutorCompletionService<String>(executor);

Future<String> submitted = completion.submit(task);
Future<String> finished = completion.take();
String result = finished.get();
```

Vai trò từng đối tượng:

| Thành phần | Trách nhiệm |
| --- | --- |
| `ExecutorService` | Thực thi các tác vụ và quản lý worker/thread pool |
| `CompletionService<V>` | Cung cấp API submit và nhận Future đã hoàn tất |
| `ExecutorCompletionService<V>` | Đưa Future hoàn tất vào completion queue |
| `Future<V>` | Theo dõi trạng thái, lấy kết quả, quan sát lỗi hoặc yêu cầu hủy |
| Completion queue | Lưu các Future đã hoàn tất để caller lấy ra |

**Completion queue không phải work queue của executor.** Work queue chứa tác vụ đang chờ worker thực thi; completion queue chứa Future của các tác vụ đã hoàn tất. Hai hàng đợi có mục đích và vòng đời khác nhau.

### 2.1. Các phương thức chính

`CompletionService<V>` cung cấp các phương thức:

| Phương thức | Ý nghĩa | Hành vi chờ |
| --- | --- | --- |
| `submit(Callable<V>)` | Gửi tác vụ có kết quả | Không chờ kết quả |
| `submit(Runnable, V result)` | Gửi tác vụ Runnable kèm giá trị kết quả do caller cung cấp | Không chờ kết quả |
| `take()` | Lấy Future đã hoàn tất tiếp theo | Chờ nếu chưa có Future hoàn tất |
| `poll()` | Lấy Future đã hoàn tất nếu đang có | Trả `null` ngay nếu chưa có |
| `poll(timeout, unit)` | Chờ tối đa thời gian chỉ định để lấy Future hoàn tất | Có giới hạn thời gian |

`submit` trả về một `Future<V>` để caller có thể giữ handle cho từng tác vụ. Future đó cũng sẽ xuất hiện trong completion queue khi computation hoàn tất theo cơ chế của service.

`take()` và `poll()` **chỉ lấy Future**, không trực tiếp trả giá trị `V`. Caller vẫn gọi `get()` trên Future nhận được để đọc kết quả hoặc biết tác vụ thất bại/bị hủy.

### 2.2. Thứ tự hoàn tất khác thứ tự gửi

Giả sử gửi ba tác vụ theo thứ tự A, B, C:

```text
Thứ tự gửi:       A  ->  B  ->  C
Thời gian chạy:   lâu   nhanh   vừa
Thứ tự hoàn tất:  B  ->  C  ->  A
```

Khi gọi `completion.take()` liên tiếp, caller nhận Future theo thứ tự hoàn tất được ghi vào completion queue, ví dụ B, C, A trong tình huống trên.

Điều này **không** có nghĩa:

- Các tác vụ được khởi chạy theo thứ tự hoàn tất.
- Tác vụ được gửi sau luôn chạy trước.
- Mọi tác vụ hoàn tất cùng thời điểm có một thứ tự xác định.
- Các tác vụ được xử lý xong theo thứ tự ưu tiên nghiệp vụ.

Nếu nhiều tác vụ hoàn tất gần như đồng thời, thứ tự đưa chúng vào completion queue phụ thuộc thời điểm hoàn tất và phối hợp nội bộ; không nên dựa vào một thứ tự cố định giữa các tác vụ đồng thời.

## 3. Vì sao lấy Future theo thứ tự submit có thể gây chờ không cần thiết?

Cách thông thường là lưu danh sách Future theo thứ tự gửi:

```java
List<Future<String>> futures = new ArrayList<Future<String>>();
futures.add(executor.submit(slowTask));
futures.add(executor.submit(fastTask));

for (Future<String> future : futures) {
    System.out.println(future.get());
}
```

Nếu `slowTask` mất 10 giây còn `fastTask` mất 100 mili giây, caller có thể chờ gần 10 giây ở `futures.get(0).get()` trước khi nhận kết quả nhanh đã sẵn sàng từ lâu.

Đây không phải lỗi của `Future`; đó là hệ quả của việc caller chọn thứ tự chờ theo thứ tự gửi.

`ExecutorCompletionService` cho phép đảo góc nhìn: caller nhận tác vụ nào hoàn tất trước thì xử lý tác vụ đó trước:

```java
for (int i = 0; i < taskCount; i++) {
    Future<String> completed = completion.take();
    System.out.println(completed.get());
}
```

Cách này hữu ích khi:

- Các tác vụ độc lập và thời gian xử lý không đồng đều.
- Kết quả nào có trước cũng có thể xử lý ngay.
- Ứng dụng muốn cập nhật tiến độ theo từng kết quả hoàn thành.
- Caller cần phát hiện lỗi sớm thay vì bị giữ lại bởi một Future chậm đứng đầu danh sách.

Nếu nghiệp vụ bắt buộc giữ thứ tự đầu vào, caller vẫn có thể dùng completion service để thu kết quả sớm rồi lưu tạm theo chỉ số, sau đó phát kết quả theo thứ tự ban đầu. Completion service chỉ thay đổi cách nhận thông báo hoàn tất; nó không tự thay đổi yêu cầu thứ tự nghiệp vụ.

## 4. Lấy kết quả bằng take, poll và poll có timeout

### 4.1. take(): chờ tới khi có một Future hoàn tất

`take()` chờ nếu completion queue đang rỗng. Khi một tác vụ hoàn tất, phương thức trả về Future tương ứng.

```java
Future<String> completed = completion.take();
String value = completed.get();
```

`take()` có thể ném `InterruptedException` nếu thread caller bị ngắt trong lúc chờ. Caller cần truyền ngoại lệ lên hoặc khôi phục cờ interrupt nếu xử lý tại chỗ.

`take()` phù hợp với worker thu kết quả khi ứng dụng biết có tác vụ đang chạy và muốn chờ kết quả tiếp theo mà không polling liên tục.

### 4.2. poll(): kiểm tra ngay, không chờ

`poll()` trả về Future đã hoàn tất tiếp theo nếu có; nếu completion queue chưa có phần tử, nó trả `null`:

```java
Future<String> completed = completion.poll();

if (completed != null) {
    String value = completed.get();
    handle(value);
} else {
    updateOtherWork();
}
```

Dùng `poll()` khi caller còn công việc khác cần thực hiện và không muốn bị chặn. Không nên viết vòng lặp gọi `poll()` liên tục mà không có công việc hoặc khoảng chờ hữu ích, vì có thể tạo busy waiting.

### 4.3. poll(timeout, unit): chờ có giới hạn

`poll(timeout, unit)` chờ tối đa thời gian đã chọn:

```java
Future<String> completed =
        completion.poll(500, TimeUnit.MILLISECONDS);

if (completed == null) {
    System.out.println("Chưa có tác vụ hoàn tất trong khoảng chờ");
} else {
    System.out.println(completed.get());
}
```

Phương thức có thể ném `InterruptedException`. Giá trị `null` chỉ nói rằng **chưa có Future hoàn tất trong khoảng chờ**, không chứng minh rằng các tác vụ còn lại đã thất bại hoặc bị hủy.

### 4.4. So sánh ba cách lấy

| API | Khi nào phù hợp? | Kết quả khi chưa có completion |
| --- | --- | --- |
| `take()` | Muốn chờ kết quả tiếp theo | Tiếp tục chờ |
| `poll()` | Muốn kiểm tra tức thời rồi làm việc khác | `null` |
| `poll(timeout, unit)` | Muốn chờ có giới hạn | `null` khi hết thời gian |

Không nhầm timeout của `poll` với timeout của `Future.get(timeout, unit)`:

- `completion.poll(timeout, unit)` giới hạn thời gian chờ **một Future hoàn tất xuất hiện trong completion queue**.
- `future.get(timeout, unit)` giới hạn thời gian chờ **kết quả của chính Future đó**.

Hai thao tác chờ hai điều kiện khác nhau.

## 5. Ví dụ đầy đủ: thu kết quả theo thứ tự hoàn tất

Ví dụ sau dùng `CountDownLatch` để điều khiển thứ tự các tác vụ được phép hoàn tất. Nhờ vậy, kết quả minh họa không phụ thuộc vào việc dự đoán thời gian chạy của từng thread.

Tạo tệp `CompletionOrderDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class CompletionOrderDemo {

    private static Callable<String> waitingTask(
            final String name,
            final CountDownLatch gate) {

        return new Callable<String>() {
            @Override
            public String call() throws InterruptedException {
                gate.await();
                return name;
            }
        };
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        ExecutorService executor = Executors.newFixedThreadPool(3);
        CompletionService<String> completion =
                new ExecutorCompletionService<String>(executor);

        CountDownLatch releaseA = new CountDownLatch(1);
        CountDownLatch releaseB = new CountDownLatch(1);
        CountDownLatch releaseC = new CountDownLatch(1);

        try {
            // Gửi theo thứ tự A, B, C.
            Future<String> futureA =
                    completion.submit(waitingTask("A", releaseA));
            Future<String> futureB =
                    completion.submit(waitingTask("B", releaseB));
            Future<String> futureC =
                    completion.submit(waitingTask("C", releaseC));

            // Chỉ cho C hoàn tất trước.
            releaseC.countDown();
            System.out.println("completed=" + completion.take().get());

            // Tiếp theo cho B hoàn tất.
            releaseB.countDown();
            System.out.println("completed=" + completion.take().get());

            // Cuối cùng cho A hoàn tất.
            releaseA.countDown();
            System.out.println("completed=" + completion.take().get());

        } finally {
            // Mở mọi gate để không giữ worker chờ nếu có lỗi ở caller.
            releaseA.countDown();
            releaseB.countDown();
            releaseC.countDown();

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
javac CompletionOrderDemo.java
java CompletionOrderDemo
```

Kết quả:

```text
completed=C
completed=B
completed=A
```

Phân tích:

1. Caller gửi A, B, C theo đúng thứ tự đó.
2. Mỗi tác vụ chờ một latch riêng, vì vậy chưa thể hoàn tất cho tới khi gate tương ứng được mở.
3. Caller mở gate C trước; tác vụ C hoàn tất và Future của nó được đưa vào completion queue.
4. `take()` lấy Future đã hoàn tất, `get()` đọc kết quả C.
5. Caller lần lượt mở gate B và A, nên nhận B rồi A.
6. `finally` mở tất cả gate để tránh worker mắc kẹt nếu caller gặp lỗi hoặc bị interrupt trong lúc chờ.

Ví dụ dùng ba worker để các tác vụ A, B, C có thể cùng chờ trên ba gate. Nếu chỉ dùng một worker, tác vụ đầu tiên có thể chặn các tác vụ sau trong work queue và làm ví dụ không còn minh họa đúng ý định.

Các biến `futureA`, `futureB`, `futureC` được giữ để minh họa rằng `submit` cũng trả Future riêng cho caller. Trong chương trình lớn, các handle này hữu ích nếu cần hủy một tác vụ cụ thể; ví dụ hiện tại không cần gọi chúng vì chủ động mở tất cả gate.

## 6. Xử lý kết quả và ngoại lệ của từng Future

`CompletionService.take()` không trả kết quả kiểu `V` và cũng không ném trực tiếp ngoại lệ nghiệp vụ của task. Nó trả một `Future<V>` đã hoàn tất. Caller gọi `get()` trên Future đó để quan sát kết quả.

Một tác vụ có thể:

- Hoàn tất bình thường và `get()` trả `V`.
- Ném ngoại lệ và `get()` ném `ExecutionException`, nguyên nhân gốc lấy qua `getCause()`.
- Bị hủy và `get()` ném `CancellationException`.

Ví dụ thu thập kết quả đồng thời ghi nhận lỗi:

```java
for (int i = 0; i < taskCount; i++) {
    Future<Result> completed = completion.take();

    try {
        Result result = completed.get();
        store(result);
    } catch (ExecutionException ex) {
        logFailure(ex.getCause());
    } catch (CancellationException ex) {
        logCancellation(ex);
    }
}
```

`take()` và `get()` có các ngoại lệ khác nhau:

| Lời gọi | Ngoại lệ cần chú ý | Ý nghĩa |
| --- | --- | --- |
| `completion.take()` | `InterruptedException` | Caller bị ngắt trong lúc chờ Future hoàn tất |
| `completion.poll(timeout, unit)` | `InterruptedException` | Caller bị ngắt trong lúc chờ có giới hạn |
| `completed.get()` | `ExecutionException` | Tác vụ thất bại |
| `completed.get()` | `CancellationException` | Tác vụ bị hủy |
| `completed.get(timeout, unit)` | `TimeoutException` | Future cụ thể chưa có trạng thái cuối trong thời gian chờ |

Nếu caller bị interrupt, thông thường nên dừng vòng thu thập, hủy các tác vụ còn lại theo chính sách ứng dụng và truyền/khôi phục interrupt:

```java
try {
    Future<Result> completed = completion.take();
    return completed.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Bị ngắt khi chờ kết quả", ex);
}
```

Không nên bắt `InterruptedException` rồi bỏ qua. Việc giữ đúng tín hiệu interrupt giúp tầng quản lý tác vụ có thể dừng hoặc shutdown đúng cách.

### 6.1. Một tác vụ thất bại không làm completion service dừng toàn bộ

`ExecutorCompletionService` không tự hủy các tác vụ khác khi một task thất bại. Future lỗi vẫn được đưa vào completion queue; caller có thể lấy nó, gọi `get()` và quyết định tiếp tục thu các kết quả còn lại hay hủy phần việc còn lại.

Hai chính sách thường gặp:

- **Thu thập tất cả:** ghi nhận lỗi từng tác vụ, tiếp tục lấy các Future còn lại và tạo báo cáo tổng hợp.
- **Fail-fast:** khi gặp lỗi nghiêm trọng, hủy các Future còn lại và kết thúc sớm.

Nếu chọn fail-fast, hãy lưu các Future trả về từ `submit` trong một danh sách để có thể yêu cầu hủy. Cũng cần nhớ `cancel(true)` chỉ yêu cầu interrupt; tác vụ phải hợp tác với interruption.

## 7. Theo dõi nhiều tác vụ với một danh sách Future

Một mẫu thường dùng là lưu các Future ngay khi submit để theo dõi từng công việc:

```java
List<Future<Result>> submitted =
        new ArrayList<Future<Result>>();

for (Callable<Result> task : tasks) {
    submitted.add(completion.submit(task));
}

try {
    for (int i = 0; i < submitted.size(); i++) {
        Future<Result> completed = completion.take();

        try {
            Result result = completed.get();
            consume(result);
        } catch (ExecutionException ex) {
            report(ex.getCause());
        } catch (CancellationException ex) {
            reportCancelled();
        }
    }
} catch (InterruptedException ex) {
    for (Future<Result> future : submitted) {
        future.cancel(true);
    }
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Dừng thu thập kết quả", ex);
}
```

Danh sách `submitted` giữ handle theo thứ tự gửi, nhưng completion queue trả handle theo thứ tự hoàn tất. Hai mục đích không mâu thuẫn:

- Danh sách dùng để hủy hoặc kiểm tra từng tác vụ.
- Completion service dùng để xử lý kết quả sớm nhất có thể.

Trong ứng dụng thực tế, cần xử lý ngoại lệ theo hợp đồng phương thức bao ngoài; ví dụ trên minh họa cách phối hợp, không phải một lớp tiện ích hoàn chỉnh cho mọi chính sách shutdown.

### 7.1. Biết số lượng kết quả cần thu

`CompletionService` không có phương thức `size()` hay `isTerminated()` để cho biết tổng số tác vụ đã gửi. Caller thường tự lưu số tác vụ được submit thành công và thu đúng số Future tương ứng.

Không nên chỉ dựa vào việc completion queue đang rỗng để kết luận mọi tác vụ đã xong. Queue có thể rỗng vì tác vụ còn đang chạy, chưa được submit, đã bị loại khỏi executor hoặc caller đã lấy hết các completion hiện có.

Nếu tác vụ được submit động trong khi vòng thu thập đang chạy, cần một quy tắc rõ ràng về thời điểm ngừng nhận tác vụ và điều kiện kết thúc vòng thu thập.

## 8. Completion queue và giới hạn dung lượng

Constructor thông dụng:

```java
CompletionService<Result> completion =
        new ExecutorCompletionService<Result>(executor);
```

Khi dùng constructor này, `ExecutorCompletionService` tạo completion queue mặc định không bị giới hạn dung lượng (một `LinkedBlockingQueue`). Các Future đã hoàn tất sẽ nằm trong queue cho tới khi caller lấy ra.

Điều này thuận tiện nhưng có hệ quả: nếu producer gửi rất nhiều tác vụ còn caller không thu kết quả, completion queue có thể giữ nhiều Future và đối tượng kết quả liên quan, làm tăng mức sử dụng bộ nhớ.

### 8.1. Constructor nhận completion queue tùy chỉnh

Có overload:

```java
ExecutorCompletionService(
    Executor executor,
    BlockingQueue<Future<V>> completionQueue
)
```

Tham số này cho phép chỉ định hàng đợi lưu các Future đã hoàn tất. Tuy nhiên, theo hợp đồng API, queue được cung cấp **được xem như không giới hạn**. Nếu thao tác thêm Future hoàn tất vào queue thất bại, Future đó sẽ không thể được caller lấy lại qua completion service.

Vì vậy, không nên truyền một `ArrayBlockingQueue` có dung lượng nhỏ rồi kỳ vọng nó tạo backpressure an toàn. Khi queue đầy, việc công bố Future hoàn tất có thể thất bại và caller mất khả năng thu Future đó qua service.

**Completion queue không phải cơ chế giới hạn số tác vụ đang chờ thực thi.** Nếu cần kiểm soát tải, hãy thiết kế admission control, giới hạn số tác vụ outstanding hoặc dùng executor/work queue có chính sách phù hợp. Đừng nhầm hàng đợi kết quả đã hoàn tất với hàng đợi công việc của thread pool.

### 8.2. Giữ số lượng tác vụ outstanding ở mức hợp lý

Nếu nguồn dữ liệu có thể sinh vô hạn hoặc rất nhiều tác vụ, không nên submit tất cả cùng lúc rồi để completion queue tích lũy kết quả. Có thể áp dụng cửa sổ số tác vụ đang hoạt động:

1. Submit tối đa N tác vụ ban đầu.
2. Lấy một Future hoàn tất.
3. Xử lý kết quả và giải phóng tham chiếu không cần thiết.
4. Submit tác vụ tiếp theo để duy trì tối đa N tác vụ outstanding.
5. Dừng khi nguồn đầu vào đã hết và mọi Future đã được thu.

Cách này giới hạn số tác vụ đang hoạt động và số kết quả chưa được xử lý theo thiết kế ứng dụng. N cần được chọn theo CPU, I/O, dung lượng bộ nhớ và giới hạn dịch vụ phụ thuộc.

## 9. Rejection, shutdown và vòng đời executor

`ExecutorCompletionService` không sở hữu vòng đời của executor được truyền vào constructor. Ứng dụng vẫn cần quản lý executor:

```java
executor.shutdown();

if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
```

Các điểm cần chú ý:

- `submit` có thể ném `RejectedExecutionException` nếu executor đã shutdown hoặc chính sách từ chối được kích hoạt.
- Nếu submit bị từ chối, caller không nên tính tác vụ đó vào số lượng Future cần thu.
- `shutdown()` ngừng nhận tác vụ mới nhưng tiếp tục xử lý các tác vụ đã nhận.
- `shutdownNow()` cố gắng interrupt worker và trả về các tác vụ chưa bắt đầu; nó không bảo đảm mọi computation đang chạy dừng ngay.
- Completion service không tự shutdown executor khi caller ngừng thu kết quả.

Nếu dùng rejection handler âm thầm bỏ tác vụ như `DiscardPolicy`, Future được trả từ `submit` có thể không bao giờ hoàn tất hoặc xuất hiện trong completion queue. Khi đó vòng lặp chờ đủ số Future có thể chờ mãi. Với tác vụ quan trọng, ưu tiên chính sách từ chối có thể quan sát như `AbortPolicy` hoặc thiết kế rõ cách hủy/đánh dấu tác vụ bị loại.

`CallerRunsPolicy` có thể khiến tác vụ được thực thi trong thread gọi khi executor bị bão hòa và chưa shutdown. Vì vậy, `completion.submit(task)` có thể tốn thời gian ngay trong caller nếu chính sách đó được kích hoạt; không mặc định submit luôn trả về tức thì.

## 10. Cancellation và các Future đã hoàn tất

Caller có thể giữ Future trả về từ `submit` và yêu cầu hủy:

```java
Future<Result> future = completion.submit(task);

// Khi yêu cầu không còn cần thiết:
boolean accepted = future.cancel(true);
```

Khi lấy Future bị hủy từ completion queue, gọi `get()` sẽ ném `CancellationException`. Caller phải xử lý trường hợp này thay vì giả định mọi Future lấy được đều có kết quả thành công.

Nếu caller hủy một số Future nhưng vẫn chờ đúng số lượng completion ban đầu, cần hiểu vòng đời của executor và task wrapper. Với executor vẫn hoạt động bình thường, Future bị hủy có thể được đưa vào completion queue khi tác vụ bao quanh hoàn tất. Nếu executor bị shutdownNow và loại bỏ tác vụ chưa chạy khỏi work queue, không nên giả định mọi Future chưa bắt đầu đều sẽ được completion service thông báo theo cách caller mong đợi. Khi cần dừng toàn bộ, hãy phối hợp cancellation, shutdown và điều kiện thoát vòng thu thập rõ ràng.

Hủy một Future không rollback side effect đã xảy ra và không đảm bảo worker dừng tức thời. Tác vụ nên kiểm tra interrupt, dọn dẹp tài nguyên và có tính idempotent nếu có khả năng retry.

## 11. Memory consistency khi gửi và thu kết quả

Các API trong `java.util.concurrent` có hợp đồng memory consistency quan trọng:

- Các hành động trong thread trước khi submit tác vụ tới `ExecutorService` xảy ra trước các hành động của tác vụ đó.
- Các hành động do computation thực hiện xảy ra trước các hành động tiếp theo sau khi thread khác gọi `Future.get()` thành công để lấy kết quả.

Vì vậy, dữ liệu đầu vào đã được thiết lập trước khi submit có thể được tác vụ đọc theo hợp đồng executor; kết quả được task ghi trước khi hoàn tất có thể được caller đọc sau khi `get()` trả về.

`ExecutorCompletionService` bổ sung cách nhận Future hoàn tất; nó không biến mọi dữ liệu mutable được chia sẻ sau khi submit thành thread-safe. Nếu producer tiếp tục sửa đối tượng đầu vào trong lúc worker đọc, hoặc caller và worker tiếp tục cùng sửa kết quả sau khi `get()` trả về, các truy cập đó vẫn cần đồng bộ riêng.

Thiết kế thường tốt hơn là truyền đầu vào bất biến, để mỗi task tạo kết quả riêng và chỉ công bố kết quả sau khi computation hoàn tất.

## 12. Ví dụ ứng dụng: tổng hợp kết quả từ nhiều nguồn

Giả sử hệ thống cần lấy thông tin tồn kho từ nhiều kho. Thời gian phản hồi từng kho khác nhau, nên giao diện có thể hiển thị kết quả ngay khi một kho trả lời.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class InventoryAggregation {

    static final class Inventory {
        final String warehouse;
        final int quantity;

        Inventory(String warehouse, int quantity) {
            this.warehouse = warehouse;
            this.quantity = quantity;
        }
    }

    static Callable<Inventory> query(final String warehouse, final int quantity) {
        return new Callable<Inventory>() {
            @Override
            public Inventory call() throws Exception {
                // Đại diện cho I/O; thời gian phản hồi có thể khác nhau.
                return new Inventory(warehouse, quantity);
            }
        };
    }

    public static void main(String[] args)
            throws InterruptedException {

        ExecutorService executor = Executors.newFixedThreadPool(3);
        CompletionService<Inventory> completion =
                new ExecutorCompletionService<Inventory>(executor);

        int submitted = 0;

        try {
            completion.submit(query("north", 12));
            submitted++;

            completion.submit(query("central", 7));
            submitted++;

            completion.submit(query("south", 19));
            submitted++;

            for (int i = 0; i < submitted; i++) {
                Future<Inventory> finished = completion.take();

                try {
                    Inventory result = finished.get();
                    System.out.println(
                        result.warehouse + "=" + result.quantity
                    );
                } catch (ExecutionException ex) {
                    System.err.println("Query failed: " + ex.getCause());
                } catch (java.util.concurrent.CancellationException ex) {
                    System.err.println("Query cancelled");
                }
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Ví dụ chỉ mô phỏng các nguồn trả kết quả; trong ứng dụng thực tế, phần thân `call()` sẽ gọi client I/O có timeout, xác thực và chính sách retry phù hợp. Vì thời gian hoàn tất phụ thuộc lịch chạy, thứ tự in ba kho không được cố định theo thứ tự submit.

Một điểm quan trọng là biến `submitted` chỉ tăng sau khi `submit` thành công. Nếu một lần submit ném `RejectedExecutionException`, số tác vụ cần thu không được tăng cho lần đó. Trong hệ thống cần xử lý partial submission, hãy quyết định rõ cách thu các tác vụ đã được nhận trước khi một lần submit sau bị từ chối.

## 13. Các lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Nghĩ `take()` trả kết quả `V` | Không đọc được giá trị trực tiếp | Nhận `Future<V>` rồi gọi `get()` |
| Nghĩ thứ tự lấy là thứ tự submit | Xử lý kết quả sai giả định | Hiểu queue trả theo thứ tự hoàn tất |
| Gọi `get()` theo danh sách Future ngay sau submit | Có thể chờ tác vụ chậm trước | Dùng `CompletionService.take()` để lấy kết quả sẵn sàng |
| Không xử lý `ExecutionException` | Bỏ sót lỗi của task | Xem `getCause()` và quyết định tiếp tục hay fail-fast |
| Không xử lý `CancellationException` | Nhầm task bị hủy với task thành công | Xử lý cancellation như trạng thái riêng |
| Busy poll bằng vòng lặp `poll()` | Chiếm CPU khi chưa có kết quả | Dùng `take()` hoặc `poll(timeout, unit)` |
| Nghĩ timeout của poll hủy task | Worker có thể vẫn tiếp tục chạy | Gọi cancel nếu chính sách yêu cầu và task hợp tác interrupt |
| Dùng completion queue bounded rồi chờ đủ Future | Future hoàn tất có thể không được enqueue và không lấy lại được | Dùng queue mặc định hoặc bảo đảm completion queue đáp ứng hợp đồng unbounded |
| Nghĩ completion queue là work queue | Nhầm số tác vụ đang chạy với số kết quả chờ xử lý | Quản lý riêng executor work queue và completion queue |
| Dùng rejection policy âm thầm bỏ task | Vòng thu kết quả có thể chờ Future không bao giờ hoàn tất | Dùng rejection có thể quan sát và quản lý số submit thành công |
| Không giữ Future khi cần cancellation | Không có handle cho từng tác vụ | Lưu Future trả về từ submit |
| Không quản lý executor | Worker thread còn sống sau khi ứng dụng không cần nữa | shutdown, awaitTermination và shutdownNow theo chính sách |
| Nghĩ completion service bảo đảm thứ tự nghiệp vụ | Kết quả có thể được xử lý theo completion thay vì input | Lưu chỉ số và sắp xếp lại nếu nghiệp vụ yêu cầu |

## 14. Bài tập tự kiểm tra

Giả sử gửi ba tác vụ A, B, C theo thứ tự đó. Thời gian hoàn tất thực tế là B trước, C tiếp theo, A cuối cùng.

Hãy trả lời:

1. Nếu gọi `completion.take()` ba lần, caller nhận Future theo thứ tự nào?
2. `take()` trả trực tiếp kết quả của `Callable` hay trả một đối tượng khác?
3. Nếu Future đầu tiên lấy được chứa tác vụ ném `IOException`, ngoại lệ xuất hiện ở `take()` hay `get()`?
4. Nếu muốn kiểm tra xem có Future nào hoàn tất ngay lúc này mà không chờ, dùng phương thức nào?
5. Nếu muốn chờ tối đa 200 mili giây cho một Future hoàn tất xuất hiện, dùng phương thức nào?
6. Completion queue có phải hàng đợi chứa các task đang chờ worker chạy không?
7. Vì sao không nên truyền `ArrayBlockingQueue` dung lượng nhỏ làm completion queue rồi kỳ vọng nó giới hạn số tác vụ outstanding?
8. Nếu executor từ chối một lần submit bằng `AbortPolicy`, caller có nhận Future cho lần submit bị từ chối không?
9. Nếu dùng `DiscardPolicy` khiến một tác vụ submit bị bỏ âm thầm, điều gì có thể xảy ra với vòng lặp chờ đủ N Future?
10. Khi nhiều task hoàn tất đồng thời, có thể dựa vào thứ tự cố định giữa chúng không?
11. Nếu cần hủy task C trong khi vẫn thu kết quả của A và B, nên giữ đối tượng nào?
12. Completion service có tự động shutdown executor khi đã lấy hết kết quả không?

**Đáp án:**

1. B, C, A trong tình huống đã cho.
2. Trả `Future<V>`; gọi `get()` trên Future để lấy kết quả.
3. `take()` trả Future; `get()` ném `ExecutionException` với cause là `IOException`.
4. `poll()`.
5. `poll(200, TimeUnit.MILLISECONDS)`.
6. Không. Completion queue lưu Future của các computation đã hoàn tất.
7. Constructor coi completion queue như không giới hạn; nếu thêm Future hoàn tất thất bại, Future đó không thể lấy qua service. Nó cũng không giới hạn work queue hoặc số task đang chạy.
8. Không. Lời gọi submit bị từ chối ném `RejectedExecutionException` trước khi trả Future cho lần đó.
9. Caller có thể chờ mãi vì Future của tác vụ bị bỏ không đi vào trạng thái hoàn tất để xuất hiện trong completion queue.
10. Không. Khi nhiều completion xảy ra đồng thời, không có thứ tự tie-breaker được bảo đảm.
11. Giữ `Future<?>` trả về từ `completion.submit(taskC)` rồi gọi `cancel(true)` theo chính sách hủy.
12. Không. Executor có vòng đời riêng; ứng dụng hoặc thành phần sở hữu executor phải shutdown phù hợp.

## 15. Tài liệu tham khảo

- [Java SE API — CompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionService.html): hợp đồng submit và lấy Future hoàn tất.
- [Java SE API — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): triển khai chuẩn, completion queue và constructor.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): trạng thái, kết quả, cancellation và memory consistency.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown và memory-consistency effects.
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): hợp đồng queue chặn và hiệu ứng bộ nhớ.

**Ghi nhớ:** `ExecutorCompletionService` giúp caller nhận `Future` theo thứ tự hoàn tất thay vì thứ tự gửi. Dùng `take()` để chờ, `poll()` để kiểm tra ngay và `poll(timeout, unit)` để chờ có giới hạn; sau đó gọi `Future.get()` để lấy kết quả hoặc xử lý lỗi. Completion queue chứa kết quả đã hoàn tất, không phải work queue; cần quản lý số tác vụ outstanding, rejection, cancellation và vòng đời executor riêng.
