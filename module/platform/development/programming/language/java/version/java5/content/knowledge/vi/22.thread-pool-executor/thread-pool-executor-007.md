# RejectedExecutionHandler và tình huống từ chối tác vụ

## 1. Vì sao ThreadPoolExecutor từ chối một tác vụ?

`ThreadPoolExecutor` quản lý một nhóm worker để thực thi các tác vụ được gửi từ ứng dụng. Khi tải tăng cao, pool có thể không còn worker rảnh và hàng đợi công việc có thể đã đầy. Khi đó executor cần một chính sách xác định điều gì xảy ra với tác vụ mới.

Ngoài tình huống quá tải, executor cũng từ chối tác vụ sau khi đã shutdown. Vì vậy, **rejection không đồng nghĩa duy nhất với quá tải**; nó còn có thể phản ánh vòng đời executor đã kết thúc hoặc chính sách nhận việc đã đóng.

Java cung cấp giao diện `RejectedExecutionHandler` để định nghĩa hành vi khi `ThreadPoolExecutor` không thể nhận một tác vụ. Các chính sách dựng sẵn gồm `AbortPolicy`, `CallerRunsPolicy`, `DiscardPolicy` và `DiscardOldestPolicy`.

Các API này thuộc `java.util.concurrent`, được giới thiệu từ Java 5 và vẫn được sử dụng trong Java hiện đại. Chúng đặc biệt quan trọng khi xây dựng dịch vụ có tải biến động, giới hạn tài nguyên và yêu cầu phản hồi rõ ràng khi không thể nhận thêm công việc.

Bài thuộc chương **ThreadPoolExecutor** của module `JAVA_VERSION_JAVA5`. Trọng tâm là điều kiện phát sinh rejection, cách chọn handler, ảnh hưởng tới `execute` và `submit`, nguy cơ Future không hoàn tất khi bỏ tác vụ, cùng cách quan sát và vận hành pool an toàn.

## 2. Hợp đồng của RejectedExecutionHandler

`RejectedExecutionHandler` là một interface nhỏ:

```java
public interface RejectedExecutionHandler {
    void rejectedExecution(
        Runnable r,
        ThreadPoolExecutor executor
    );
}
```

Khi `ThreadPoolExecutor` không thể nhận một `Runnable`, nó gọi `rejectedExecution` với:

- `r`: tác vụ bị từ chối. Nếu caller dùng `submit`, đối tượng này thường là wrapper triển khai `RunnableFuture`/`FutureTask`, không nhất thiết là `Runnable` ban đầu.
- `executor`: pool đã từ chối tác vụ, cho phép handler kiểm tra trạng thái hoặc hàng đợi theo nhu cầu.

Handler có thể:

- Ném `RejectedExecutionException` để báo rõ tác vụ không được nhận.
- Chạy tác vụ trong thread gọi.
- Bỏ tác vụ.
- Bỏ một tác vụ đang chờ rồi thử nhận tác vụ mới.
- Ghi nhận rejection hoặc chuyển sang một cơ chế xử lý khác theo chính sách ứng dụng.

**Handler không tự động quyết định retry, rollback hoặc bảo đảm tác vụ được thực hiện.** Mỗi chính sách phải làm rõ caller nhận được tín hiệu gì và trạng thái tác vụ sau khi bị từ chối.

### 2.1. Rejection xảy ra ở đâu trong execute?

Ở mức khái quát, `ThreadPoolExecutor.execute(command)` phối hợp số worker, trạng thái pool và work queue theo trình tự sau:

```text
Nhận task
   |
   v
Worker count < corePoolSize?
   | Có
   v
Thử tạo worker chạy task
   |
   +---- thành công ----> Đã nhận task
   |
   +---- thất bại
   v
Pool còn RUNNING?
   | Có
   v
Thử đưa task vào work queue
   |
   +---- thành công ----> Kiểm tra lại trạng thái pool
   |                         |
   |                         +--> nếu đã shutdown: gỡ task và reject
   |                         |
   |                         +--> nếu worker count = 0: thử tạo worker
   |
   +---- queue không nhận được
   v
Thử tạo worker mới đến maxPoolSize
   |
   +---- thành công ----> Đã nhận task
   |
   +---- thất bại ----> Gọi RejectedExecutionHandler
```

Đây là sơ đồ khái niệm; việc thêm worker và kiểm tra trạng thái được phối hợp bằng các thao tác nội bộ của implementation. Những điểm cần nhớ:

1. Nếu số worker còn thấp hơn `corePoolSize`, pool thường ưu tiên tạo worker chạy tác vụ mới.
2. Khi đã đạt core, pool thường thử đưa tác vụ vào work queue.
3. Chỉ khi queue không nhận thêm được, pool mới thử tăng worker vượt core, tối đa `maximumPoolSize`.
4. Nếu executor đã shutdown hoặc không thể tạo thêm worker, tác vụ bị chuyển tới rejection handler.

Điều này giải thích vì sao **queue ảnh hưởng trực tiếp đến thời điểm pool tăng worker và thời điểm rejection xảy ra**.

### 2.2. Cấu hình queue quyết định cách pool bão hòa

| Loại work queue | Đặc điểm | Hệ quả đối với pool |
| --- | --- | --- |
| `ArrayBlockingQueue` | Có giới hạn dung lượng cố định | Khi đầy, pool có thể tăng worker tới max rồi reject |
| `LinkedBlockingQueue` không chỉ định capacity | Thực tế thường được dùng như queue rất lớn/khó đầy | Pool thường xếp hàng sau core; `maximumPoolSize` ít phát huy tác dụng |
| `LinkedBlockingQueue` có capacity | Hàng đợi có giới hạn | Có thể tăng worker sau khi queue đầy |
| `SynchronousQueue` | Không lưu phần tử; cần có worker nhận trực tiếp | Pool có thể tăng worker nhanh tới max; sau đó reject nếu không thể handoff |

Một `ThreadPoolExecutor` với queue không giới hạn thường không tăng worker vượt `corePoolSize` trong điều kiện bình thường, vì thao tác `offer` vào queue tiếp tục thành công. Nếu tốc độ gửi vượt tốc độ xử lý, hàng đợi có thể tăng rất lớn và gây áp lực bộ nhớ dù chưa xuất hiện rejection.

Vì thế, chọn `maximumPoolSize` lớn không đủ để kiểm soát tải nếu work queue không giới hạn. Cần thiết kế đồng thời core, max, queue capacity, thời gian sống worker và chính sách rejection.

## 3. Bốn chính sách rejection dựng sẵn

`ThreadPoolExecutor` cung cấp bốn handler tiêu chuẩn. Chúng khác nhau đáng kể về tín hiệu trả lại cho caller và cách ảnh hưởng tới tải.

| Handler | Hành vi khi bị từ chối | Phù hợp khi |
| --- | --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` | Cần báo lỗi rõ ràng để caller quyết định |
| `CallerRunsPolicy` | Chạy task trong thread gọi nếu executor chưa shutdown | Có thể dùng việc làm chậm producer như một hình thức điều tiết tải |
| `DiscardPolicy` | Bỏ task mới một cách im lặng | Chỉ phù hợp khi mất task là hành vi được chấp nhận và có cơ chế giám sát riêng |
| `DiscardOldestPolicy` | Lấy bỏ phần tử ở đầu work queue rồi thử thực thi task mới nếu pool chưa shutdown | Chỉ phù hợp khi có thể bỏ công việc đang chờ theo chính sách rõ ràng |

### 3.1. AbortPolicy: từ chối tường minh

`AbortPolicy` là chính sách mặc định của `ThreadPoolExecutor`. Khi tác vụ bị từ chối, nó ném `RejectedExecutionException`:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    4,
    60L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Caller có thể bắt ngoại lệ tại nơi giao tác vụ:

```java
try {
    executor.execute(task);
} catch (RejectedExecutionException ex) {
    recordRejectedRequest();
    return serviceUnavailable();
}
```

Ưu điểm:

- Caller biết rõ tác vụ chưa được nhận theo lần gọi đó.
- Có thể trả mã lỗi, thử lại có giới hạn, giảm tốc độ gửi hoặc chuyển sang fallback.
- Không âm thầm làm mất công việc.

Hạn chế là caller phải có chiến lược xử lý rejection. Nếu không bắt hoặc không xử lý ở tầng phù hợp, ngoại lệ có thể lan lên request handler hoặc thread gọi.

**Không retry vô hạn ngay trong handler.** Nếu pool đang quá tải, retry liên tục có thể làm tình hình tệ hơn và giữ tài nguyên của caller lâu hơn.

### 3.2. CallerRunsPolicy: chạy trong thread gửi

`CallerRunsPolicy` chạy `Runnable` bị từ chối trực tiếp trong thread đã gọi `execute`/`submit`, miễn là executor chưa shutdown:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    4,
    60L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(50),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Nếu pool bão hòa nhưng vẫn hoạt động, caller phải tự thực hiện công việc. Điều này có thể làm producer chậm lại, tạo **feedback/backpressure tự nhiên**: tốc độ gửi giảm vì thread gửi phải dành thời gian chạy task.

Nhưng có các hệ quả cần tính trước:

- Thread xử lý HTTP request, UI event loop hoặc thread điều phối có thể bị giữ lại để chạy công việc nền.
- Độ trễ của lời gọi `execute`/`submit` tăng lên.
- Nếu caller đang giữ lock mà task cần chính lock đó, có thể deadlock.
- Nếu task giả định chỉ chạy trong worker có context/thread-local đặc biệt, chạy trong caller có thể thay đổi hành vi.
- Khi executor đã shutdown, `CallerRunsPolicy` không chạy task; nó bỏ qua tác vụ theo hành vi dựng sẵn.

`CallerRunsPolicy` không phải một hàng đợi có giới hạn thay thế; nó là chính sách chuyển công việc bị từ chối về thread gửi. Hãy dùng khi caller có thể chịu chi phí chạy task và việc giảm tốc producer là có ích.

### 3.3. DiscardPolicy: bỏ task mới im lặng

`DiscardPolicy` không ném ngoại lệ và không chạy task:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    2,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<Runnable>(20),
    new ThreadPoolExecutor.DiscardPolicy()
);
```

Caller có thể tiếp tục như thể thao tác gửi đã hoàn tất, dù task thực tế không được thực hiện. Điều này chỉ phù hợp với công việc **có thể mất** theo yêu cầu nghiệp vụ, ví dụ một cập nhật telemetry best-effort đã có cơ chế tổng hợp khác.

Không nên dùng chính sách này cho thanh toán, gửi lệnh, cập nhật dữ liệu quan trọng hoặc công việc cần audit nếu không có cơ chế bù trừ và phát hiện mất task.

#### Nguy cơ đặc biệt khi dùng submit

`ExecutorService.submit(task)` thường tạo một `FutureTask` rồi gọi `execute` với wrapper đó. Nếu `DiscardPolicy` âm thầm bỏ wrapper, caller vẫn có thể đã nhận được `Future` nhưng task không bao giờ chạy và Future có thể không bao giờ chuyển sang trạng thái hoàn tất.

Kết quả:

```java
Future<?> future = executor.submit(task);

// Nếu chính sách âm thầm discard FutureTask,
// lời gọi này có thể chờ mãi:
future.get();
```

Đây là một lý do quan trọng để không dùng discard policy tùy tiện với tác vụ submit. Nếu hệ thống cần bỏ task, hãy đảm bảo Future bị bỏ được đánh dấu hủy hoặc caller nhận được tín hiệu từ chối rõ ràng.

### 3.4. DiscardOldestPolicy: bỏ phần tử đầu queue

`DiscardOldestPolicy` cố gắng lấy bỏ phần tử ở đầu work queue bằng `poll()`, rồi gọi lại `execute` cho task mới nếu executor chưa shutdown:

```java
new ThreadPoolExecutor.DiscardOldestPolicy()
```

Tên “Oldest” có thể gây hiểu nhầm. Chính xác hơn, handler bỏ **phần tử hiện ở đầu queue**. Với `ArrayBlockingQueue` FIFO, phần tử đầu thường là tác vụ chờ lâu nhất. Nhưng với queue có thứ tự ưu tiên, phần tử đầu có thể là tác vụ ưu tiên cao nhất, không nhất thiết là task cũ nhất theo thời gian.

Cần lưu ý:

- Task bị lấy khỏi queue có thể bị mất mà không có thông báo cho caller ban đầu.
- Nếu task bị bỏ là `FutureTask` do `submit` tạo, Future của task cũ có thể không bao giờ hoàn tất nếu không được hủy.
- Handler thử gửi lại task mới; trong môi trường cạnh tranh, lần gửi lại vẫn có thể bị từ chối.
- Nếu executor đã shutdown, chính sách không chạy task mới.

Chỉ dùng khi nghiệp vụ chấp nhận bỏ công việc đang chờ và xác định rõ **task nào được phép mất**. Không dùng tên policy như bằng chứng rằng hệ thống luôn bỏ đúng task cũ nhất theo thời gian.

## 4. So sánh execute và submit khi xảy ra rejection

Cùng một rejection handler có thể nhận task được gửi qua `execute` hoặc `submit`, nhưng đối tượng được truyền vào và cách caller quan sát kết quả khác nhau.

| Tình huống | `execute(Runnable)` | `submit(Runnable/Callable)` |
| --- | --- | --- |
| Task được nhận | Không có handle trả về | Trả `Future` |
| `AbortPolicy` từ chối | `RejectedExecutionException` lan ra lời gọi | `RejectedExecutionException` lan ra `submit`; không có Future hợp lệ trả về cho lần gửi bị từ chối |
| `CallerRunsPolicy` chạy task | Task chạy trong caller | Wrapper FutureTask chạy trong caller; Future có thể hoàn tất trước khi submit trả về |
| `DiscardPolicy` bỏ task | Caller không có tín hiệu qua return value | Có thể trả Future nhưng Future không bao giờ hoàn tất |
| `DiscardOldestPolicy` bỏ task trong queue | Task cũ bị bỏ, task mới được thử gửi | Future của task cũ có thể bị treo nếu wrapper bị bỏ mà không hủy |

### 4.1. Rejection khác với task failure

Cần phân biệt hai thời điểm:

- **Rejection:** executor không nhận task. Với `AbortPolicy`, lỗi xảy ra trong lúc gọi `execute`/`submit`.
- **Task failure:** executor đã nhận task và task bắt đầu chạy nhưng phần thân ném exception. Với `submit`, lỗi thường được lưu trong Future và caller đọc qua `get()` dưới dạng `ExecutionException`.

Không nên gộp hai loại lỗi thành một chỉ số “task failed”. Chúng cần hành động vận hành khác nhau: rejection thường liên quan tải hoặc lifecycle; task failure thường liên quan logic, dữ liệu hoặc phụ thuộc bên ngoài.

### 4.2. Không được bỏ Future khi chính sách có thể discard

Nếu ứng dụng dùng `submit`, hãy xác định rõ handler có thể âm thầm loại bỏ `RunnableFuture` hay không. Với các tác vụ cần theo dõi, `AbortPolicy` hoặc custom handler ném `RejectedExecutionException` thường dễ quản lý hơn.

Nếu cần chính sách bỏ tác vụ, hãy định nghĩa cơ chế hoàn tất/hủy Future bị bỏ và ghi nhận lý do. Không để caller chờ một Future mà hệ thống không còn đường nào làm nó hoàn tất.

## 5. Ví dụ tái hiện rejection một cách xác định

Ví dụ sau cấu hình một worker và một ô queue. Khi worker đang bận và queue đã chứa một task, task thứ ba sẽ bị từ chối theo `AbortPolicy`.

Tạo tệp `RejectionDemo.java`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class RejectionDemo {

    public static void main(String[] args) throws InterruptedException {
        final CountDownLatch started = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1,
            1,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1),
            new ThreadPoolExecutor.AbortPolicy()
        );

        Runnable blockingTask = new Runnable() {
            @Override
            public void run() {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        };

        Runnable queuedTask = new Runnable() {
            @Override
            public void run() {
                System.out.println("queued task executed");
            }
        };

        try {
            executor.execute(blockingTask);
            started.await();              // Worker chắc chắn đang bận.
            executor.execute(queuedTask);  // Queue một phần tử đã đầy.

            try {
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        System.out.println("third task");
                    }
                });
            } catch (RejectedExecutionException ex) {
                System.out.println("rejected=" + ex.getClass().getSimpleName());
            }
        } finally {
            release.countDown();           // Cho worker thoát.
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
javac RejectionDemo.java
java RejectionDemo
```

Kết quả quan sát được:

```text
rejected=RejectedExecutionException
queued task executed
```

Thứ tự in có thể khác nếu task đã xếp hàng được thực thi rất nhanh sau khi gate được mở trong `finally`; nhưng task thứ ba đã bị từ chối một cách xác định trước khi giải phóng worker.

Vì sao ví dụ xác định được trạng thái bão hòa?

1. `started.await()` bảo đảm task đầu đã bắt đầu và worker duy nhất đang bị giữ tại `release.await()`.
2. `ArrayBlockingQueue<Runnable>(1)` chỉ có một vị trí; task thứ hai chiếm vị trí đó.
3. Task thứ ba không thể tạo worker thứ hai vì `maximumPoolSize == 1`, cũng không thể vào queue vì queue đã đầy.
4. `AbortPolicy` ném `RejectedExecutionException` ngay tại lời gọi `execute`.
5. `finally` luôn mở gate và shutdown pool để tránh giữ worker nếu có lỗi.

Ví dụ không dùng `Thread.sleep` để đoán thời điểm thread chạy. `CountDownLatch` tạo điều kiện phối hợp rõ ràng.

## 6. Viết RejectedExecutionHandler tùy chỉnh

Chính sách dựng sẵn không phải lúc nào cũng đủ. Một hệ thống có thể cần ghi nhận metric, log có cấu trúc hoặc gắn mã lỗi nghiệp vụ trước khi từ chối.

Ví dụ handler ghi nhận thông tin pool rồi ném ngoại lệ rõ ràng:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;

public final class ReportingAbortPolicy
        implements RejectedExecutionHandler {

    @Override
    public void rejectedExecution(
            Runnable task,
            ThreadPoolExecutor executor) {

        // Chỉ ghi metric/trạng thái, tránh log payload nhạy cảm.
        System.err.println(
            "task rejected: shutdown=" + executor.isShutdown()
            + ", active=" + executor.getActiveCount()
            + ", poolSize=" + executor.getPoolSize()
            + ", queueSize=" + executor.getQueue().size()
        );

        throw new RejectedExecutionException(
            "Executor cannot accept the task"
        );
    }
}
```

Handler này giữ hành vi từ chối tường minh như `AbortPolicy`, đồng thời thêm điểm quan sát. Các số liệu `getActiveCount()`, `getPoolSize()` và `getQueue().size()` là thông tin giám sát gần đúng tại thời điểm đọc; trạng thái có thể thay đổi ngay sau đó, vì vậy không dùng chúng như phép kiểm tra nguyên tử để quyết định có nhận task hay không.

### 6.1. Những nguyên tắc khi viết handler

- **Nhanh và không chặn:** handler thường chạy ngay trên thread đang gọi `execute`/`submit`. Nếu handler chờ vô hạn để có chỗ trống, nó có thể làm nghẽn request hoặc worker.
- **Không retry vô hạn:** gọi lại `executor.execute(task)` trong handler mà không giới hạn có thể tạo đệ quy rejection hoặc vòng lặp khi pool vẫn bão hòa.
- **Phân biệt shutdown và saturation:** rejection do đóng lifecycle cần xử lý khác với rejection do tải.
- **Không làm mất Future âm thầm:** nếu handler bỏ `FutureTask`, hãy có chính sách đánh dấu hủy hoặc báo lỗi cho chủ sở hữu Future.
- **Không ghi dữ liệu nhạy cảm:** `Runnable.toString()` hoặc nội dung task có thể chứa thông tin không nên đưa vào log.
- **Giữ hợp đồng rõ ràng:** caller cần biết task đã chạy, được xếp hàng, bị từ chối hay bị loại bỏ.

### 6.2. Custom handler có thể chuyển task sang nơi khác không?

Có thể xây handler ghi task vào một hệ thống khác, nhưng phải cân nhắc:

- Việc chuyển giao có bền vững hay chỉ lưu trong bộ nhớ?
- Nếu hệ thống đích cũng quá tải thì hành vi là gì?
- Caller có được thông báo rằng task đã chuyển nơi không?
- Có thể xảy ra thực thi trùng lặp nếu lần chuyển giao thành công nhưng caller không nhận được xác nhận?
- Ai chịu trách nhiệm retry, idempotency và quan sát lỗi?

Không nên gọi một dịch vụ mạng đồng bộ trong handler mà không có giới hạn thời gian và chính sách lỗi. Handler không phải nơi mặc định để triển khai một message broker.

## 7. CallerRunsPolicy và backpressure

`CallerRunsPolicy` thường được nhắc tới như một cách tạo backpressure, nhưng cần hiểu giới hạn.

Giả sử request thread liên tục gửi công việc tới pool. Khi pool và queue đầy, request thread phải tự chạy task. Trong thời gian đó nó không thể nhận và gửi thêm công việc với tốc độ cũ, nhờ vậy tốc độ producer giảm.

```text
Producer nhanh
     |
     v
ThreadPoolExecutor
     |
     +---- còn chỗ ----> Worker xử lý
     |
     +---- bão hòa ----> CallerRunsPolicy
                           |
                           v
                    Producer tự chạy task
                           |
                           v
                    Tốc độ gửi giảm
```

Tuy nhiên, đây là backpressure theo **thread caller**, không phải một giao thức điều tiết tải có deadline hoặc quota. Cần tránh trong các bối cảnh:

- Thread nhận request có giới hạn latency chặt.
- Event loop phải luôn quay lại xử lý sự kiện.
- Caller đang giữ lock mà task cần.
- Task có thể gọi ngược vào cùng pipeline và tạo phụ thuộc vòng.
- Tác vụ có thời gian xử lý dài hoặc block I/O.

Nếu cần backpressure rõ ràng hơn, có thể dùng semaphore giới hạn số tác vụ outstanding, admission control ở tầng API, giới hạn tốc độ hoặc cơ chế hàng đợi có giới hạn với phản hồi từ chối tường minh.

## 8. Rejection trong quá trình shutdown

Một tác vụ có thể bị từ chối vì executor đã ngừng nhận việc:

```java
executor.shutdown();

// Sau shutdown, task mới bị từ chối.
executor.execute(task);
```

Cần phân biệt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `shutdown()` | Ngừng nhận tác vụ mới; tác vụ đã nhận được phép tiếp tục hoàn tất |
| `isShutdown()` | Executor đã bắt đầu shutdown |
| `isTerminated()` | Executor đã kết thúc sau khi shutdown và mọi tác vụ đã hoàn tất |
| `shutdownNow()` | Cố gắng interrupt worker và trả về các task đang chờ chưa bắt đầu |

Không dùng `isShutdown()` ở caller rồi mới `execute()` như cách bảo đảm không có rejection:

```java
if (!executor.isShutdown()) {
    executor.execute(task); // Vẫn có thể bị shutdown giữa hai lệnh.
}
```

Đây là race giữa kiểm tra và hành động. Nếu lifecycle có thể thay đổi đồng thời, hãy xử lý `RejectedExecutionException` tại điểm giao tác vụ và phối hợp việc đóng executor với thành phần sở hữu nó.

### 8.1. shutdownNow và các Future đang chờ

`shutdownNow()` trả về danh sách `Runnable` chưa bắt đầu chạy mà nó lấy khỏi work queue. Nếu các phần tử này là `FutureTask` do `submit` tạo, việc bị lấy khỏi queue không tự động có nghĩa Future đã được đánh dấu cancelled.

Nếu ứng dụng cần bảo đảm caller không chờ Future mãi, thành phần quản lý shutdown nên xem xét các tác vụ trả về và hủy các đối tượng triển khai `Future` khi phù hợp:

```java
List<Runnable> neverStarted = executor.shutdownNow();

for (Runnable task : neverStarted) {
    if (task instanceof Future<?>) {
        ((Future<?>) task).cancel(false);
    }
}
```

Đây là chính sách quản lý vòng đời ở phía ứng dụng. Cần bảo đảm việc hủy phù hợp với nghiệp vụ; không phải mọi `Runnable` đều là `Future`, và không nên ép kiểu nếu chưa kiểm tra.

## 9. Chọn chính sách theo loại công việc

Không có một rejection policy tốt nhất cho mọi hệ thống. Hãy dựa vào hậu quả nghiệp vụ nếu task không được chạy.

| Loại công việc | Hướng lựa chọn | Lý do |
| --- | --- | --- |
| Thanh toán, cập nhật dữ liệu, lệnh quan trọng | Thường ưu tiên `AbortPolicy` hoặc custom handler báo lỗi | Không được âm thầm mất task; caller cần biết để xử lý |
| Request có thể thử lại có giới hạn | `AbortPolicy` cùng retry/backoff ở tầng caller | Retry có kiểm soát, có thể trả lỗi khi quá tải |
| Công việc best-effort có thể bỏ | Có thể cân nhắc `DiscardPolicy` với metric rõ ràng | Mất task được nghiệp vụ chấp nhận |
| Tác vụ cập nhật mới thay thế tác vụ đang chờ cũ | Có thể cân nhắc chính sách discard-oldest sau khi xác định semantics | Chỉ giữ việc mới nếu bỏ việc cũ thực sự hợp lệ |
| Producer có thể chịu chạy task | Có thể dùng `CallerRunsPolicy` | Làm chậm producer khi pool bão hòa |
| Task submit cần Future hoàn tất rõ ràng | Ưu tiên từ chối tường minh hoặc custom handler quản lý Future | Tránh Future bị treo do discard |

Đối với task có side effect, chính sách từ chối chỉ là một phần của thiết kế. Hệ thống có thể cần idempotency key, lưu trạng thái, retry có giới hạn và dead-letter mechanism ở tầng phù hợp. `ThreadPoolExecutor` không tự cung cấp bảo đảm bền vững qua lần khởi động JVM.

## 10. Quan sát rejection và điều chỉnh pool

Một pool được vận hành tốt nên có metric và cảnh báo để phát hiện rejection trước khi sự cố lan rộng.

Các giá trị có thể quan sát từ `ThreadPoolExecutor`:

| API | Thông tin |
| --- | --- |
| `getPoolSize()` | Số worker hiện tại |
| `getActiveCount()` | Ước lượng số worker đang thực thi task |
| `getLargestPoolSize()` | Số worker lớn nhất từng đạt |
| `getTaskCount()` | Ước lượng tổng số task đã được lên lịch thực thi |
| `getCompletedTaskCount()` | Ước lượng số task đã hoàn tất |
| `getQueue().size()` | Số task đang chờ trong work queue |
| `isShutdown()` / `isTerminated()` | Trạng thái lifecycle |

Các giá trị này chủ yếu phục vụ giám sát, thường chỉ là snapshot gần đúng trong môi trường đồng thời. Không dùng chúng thay cho cơ chế đồng bộ hoặc admission control.

Nên đo thêm:

- Số lần rejection theo từng pool và nguyên nhân.
- Tốc độ submit và tốc độ hoàn thành.
- Độ sâu queue và thời gian chờ trong queue.
- Thời gian thực thi task.
- Số task bị hủy, timeout hoặc retry.
- Tỷ lệ lỗi nghiệp vụ sau khi task được nhận.

Khi rejection tăng, kiểm tra theo thứ tự:

1. Executor có đang shutdown ngoài dự kiến không?
2. Queue có quá nhỏ hoặc pool có thiếu worker không?
3. Task có block I/O hoặc giữ lock quá lâu không?
4. Tốc độ producer có vượt năng lực xử lý lâu dài không?
5. Có task bị treo khiến worker không quay lại pool không?
6. Có thể giảm tải, giới hạn đầu vào, tăng năng lực hoặc thay đổi mô hình xử lý không?

Không giải quyết quá tải chỉ bằng cách tăng queue vô hạn. Việc đó có thể biến rejection dễ quan sát thành độ trễ ngày càng dài và tiêu thụ bộ nhớ quá mức.

## 11. Ví dụ tổng hợp: dùng rejection handler có quan sát

Ví dụ sau dùng queue có giới hạn, handler ghi metric và ném rejection để caller quyết định. Đây là một lựa chọn phù hợp khi không được phép âm thầm mất công việc.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.RejectedExecutionHandler;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ReportingRejectionDemo {

    static final class CountingAbortPolicy
            implements RejectedExecutionHandler {

        private final AtomicInteger rejected = new AtomicInteger();

        @Override
        public void rejectedExecution(
                Runnable task,
                ThreadPoolExecutor executor) {

            rejected.incrementAndGet();

            System.err.println(
                "rejected: shutdown=" + executor.isShutdown()
                + ", active=" + executor.getActiveCount()
                + ", queued=" + executor.getQueue().size()
            );

            throw new RejectedExecutionException("Capacity unavailable");
        }

        int rejectedCount() {
            return rejected.get();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        final CountDownLatch started = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);
        final CountingAbortPolicy handler = new CountingAbortPolicy();

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            1,
            1,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(1),
            handler
        );

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    started.countDown();
                    try {
                        release.await();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            });

            started.await();

            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("queued task completed");
                }
            });

            try {
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        System.out.println("should be rejected");
                    }
                });
            } catch (RejectedExecutionException ex) {
                System.out.println("caller observed rejection");
            }

            System.out.println("rejectedCount=" + handler.rejectedCount());
        } finally {
            release.countDown();
            executor.shutdown();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Kết quả quan trọng cần quan sát:

```text
rejected: shutdown=false, active=1, queued=1
caller observed rejection
rejectedCount=1
queued task completed
```

Các dòng log từ worker có thể xuất hiện ở thời điểm khác nhau; điều được bảo đảm bởi cách phối hợp latch là khi task thứ ba được gửi, worker đang bận và queue đã có một phần tử. Handler đếm rejection và ném ngoại lệ để caller biết rõ lần gửi đó không được nhận.

## 12. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ rejection chỉ xảy ra khi queue đầy | Bỏ qua trường hợp executor shutdown | Phân biệt lifecycle và saturation |
| Dùng queue không giới hạn rồi chỉ tăng maxPoolSize | Pool thường không tăng vượt core trong điều kiện queue luôn nhận được task; queue có thể phình lớn | Chọn queue capacity có chủ đích và theo dõi độ trễ |
| Dùng `DiscardPolicy` cho task submit quan trọng | Future có thể không bao giờ hoàn tất | Từ chối tường minh hoặc hủy/đánh dấu Future bị bỏ |
| Dùng `DiscardOldestPolicy` và nghĩ luôn bỏ task cũ nhất theo thời gian | Chỉ bỏ phần tử ở đầu queue; queue có comparator có thể sắp xếp khác FIFO | Hiểu cấu trúc work queue và chính sách nghiệp vụ |
| Dùng `CallerRunsPolicy` trên event loop | Thread điều phối bị giữ chạy task, tăng latency | Chọn handler phù hợp với loại caller |
| Handler gọi lại execute vô hạn | Rejection lặp, đệ quy hoặc giữ thread lâu | Giới hạn retry và có điều kiện thoát rõ |
| Handler block chờ queue có chỗ | Có thể deadlock nếu caller là worker hoặc giữ tài nguyên cần thiết | Dùng admission control/backpressure có thiết kế |
| Chỉ kiểm tra isShutdown trước execute | Race giữa kiểm tra và submit | Xử lý rejection ngay tại lời gọi |
| Coi rejection là task failure | Gộp lỗi không được nhận với lỗi khi đang chạy | Theo dõi riêng rejected và failed |
| Tăng queue vô hạn để hết rejection | Độ trễ và bộ nhớ có thể tăng tới mức nguy hiểm | Giới hạn outstanding task, đo tải và điều chỉnh năng lực |
| Tin shutdownNow hủy mọi Future trong queue | FutureTask được trả về có thể chưa ở trạng thái cancelled | Kiểm tra và hủy task chưa chạy nếu chính sách yêu cầu |

## 13. Bài tập tự kiểm tra

Giả sử cấu hình pool:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(10),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Hãy trả lời:

1. Khi có hai worker chạy, queue còn chỗ, tác vụ mới thường được xử lý thế nào?
2. Khi hai core worker đã bận và queue đầy, pool còn có thể làm gì trước khi reject?
3. Nếu pool đã shutdown, `AbortPolicy` xử lý task mới ra sao?
4. `CallerRunsPolicy` chạy task trong thread nào khi pool chưa shutdown và bị bão hòa?
5. Khi dùng `CallerRunsPolicy` sau `shutdown()`, task mới có được chạy không?
6. Vì sao `DiscardPolicy` có thể làm `Future.get()` chờ mãi với task gửi bằng `submit`?
7. `DiscardOldestPolicy` lấy bỏ phần tử nào khỏi queue?
8. Với `PriorityBlockingQueue` làm work queue, “oldest” có nhất thiết là task được submit lâu nhất không?
9. Nếu cần quan sát rejection và vẫn báo caller, nên thiết kế custom handler theo hướng nào?
10. Vì sao không nên gọi `executor.isShutdown()` rồi mới `execute()` mà không bắt rejection?
11. `shutdownNow()` trả về các task chưa bắt đầu. Vì sao caller có thể cần kiểm tra chúng nếu là `Future`?
12. Rejection tăng liên tục có thể phản ánh những vấn đề vận hành nào ngoài queue quá nhỏ?

**Đáp án:**

1. Pool thường đưa task vào work queue nếu executor còn chạy và queue nhận được.
2. Pool thử tạo worker bổ sung tới `maximumPoolSize`; nếu không tạo được thì gọi rejection handler.
3. `AbortPolicy` ném `RejectedExecutionException`.
4. Thread đã gọi `execute`/`submit`.
5. Không. Handler dựng sẵn bỏ qua task nếu executor đã shutdown.
6. FutureTask đã được tạo nhưng không chạy và không được đánh dấu cancelled; trạng thái Future không bao giờ hoàn tất.
7. Phần tử ở đầu work queue qua `poll()`.
8. Không. Với queue có thứ tự ưu tiên, đầu queue theo comparator, không nhất thiết theo thời gian gửi.
9. Ghi metric/log an toàn rồi ném `RejectedExecutionException` để caller biết task không được nhận.
10. Pool có thể shutdown giữa hai lời gọi; đây là race check-then-act.
11. Các FutureTask bị lấy khỏi queue có thể chưa được chạy hoặc hủy; cần hủy chúng nếu caller phải được thông báo kết thúc.
12. Executor có thể shutdown, worker bị block, task chạy quá lâu, producer vượt năng lực xử lý hoặc cấu hình queue/pool không phù hợp.

## 14. Tài liệu tham khảo

- [Java SE API — RejectedExecutionHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionHandler.html): hợp đồng callback xử lý task bị từ chối.
- [Java SE API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): thuật toán thực thi, cấu hình pool, queue, shutdown và bốn handler dựng sẵn.
- [Java SE API — RejectedExecutionException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/RejectedExecutionException.html): ngoại lệ báo tác vụ không thể được executor chấp nhận.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): trạng thái, kết quả và cancellation của Future.
- [Java SE API — ArrayBlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ArrayBlockingQueue.html): queue có giới hạn dung lượng dùng trong ví dụ.

**Ghi nhớ:** `RejectedExecutionHandler` quyết định điều gì xảy ra khi `ThreadPoolExecutor` không thể nhận task vì pool shutdown hoặc không còn khả năng tiếp nhận theo cấu hình worker/queue. `AbortPolicy` báo lỗi rõ ràng; `CallerRunsPolicy` chuyển tải về caller; `DiscardPolicy` và `DiscardOldestPolicy` có thể làm mất công việc và khiến Future bị treo nếu không quản lý. Chọn policy theo hậu quả nghiệp vụ, giới hạn tải và cách caller quan sát rejection; đo queue, worker, latency và rejection thay vì chỉ tăng capacity.
