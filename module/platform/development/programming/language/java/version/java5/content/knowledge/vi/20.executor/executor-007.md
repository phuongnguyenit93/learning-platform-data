# Đặc điểm bộ thực thi tái sử dụng luồng theo nhu cầu

## 1. Vì sao cần tái sử dụng thread?

Tạo một thread mới cho mỗi công việc có thể đơn giản với chương trình nhỏ, nhưng khi số tác vụ tăng, việc tạo và kết thúc thread liên tục gây thêm chi phí quản lý tài nguyên hệ điều hành, stack, lập lịch và chuyển ngữ cảnh. Nếu ứng dụng nhận nhiều tác vụ ngắn, chi phí vòng đời thread có thể trở thành phần đáng kể so với công việc thực tế.

Executor framework tách **việc gửi tác vụ** khỏi **cách tác vụ được thực thi**. Thay vì tự tạo thread cho từng yêu cầu, ứng dụng gửi `Runnable` hoặc `Callable` tới một `Executor`/`ExecutorService`. Một bộ thực thi dạng pool giữ các worker thread, phân phối nhiều tác vụ lần lượt cho worker còn hoạt động, và tạo thêm worker khi nhu cầu tăng theo cấu hình.

Trong Java, Executor framework được đưa vào từ Java 5 và vẫn là nền tảng quan trọng trong Java hiện đại. Bài này tập trung vào đặc điểm của bộ thực thi tái sử dụng luồng theo nhu cầu, đặc biệt là `Executors.newCachedThreadPool()` và cách cấu hình `ThreadPoolExecutor` an toàn cho tải thực tế.

Sau bài học, bạn có thể:

- Giải thích cách executor tách task submission khỏi thread management.
- Mô tả `newCachedThreadPool()` tạo worker khi cần và tái sử dụng worker đang rảnh.
- Hiểu vai trò của `SynchronousQueue`, `corePoolSize`, `maximumPoolSize` và `keepAliveTime`.
- Phân biệt cached pool với fixed pool và bounded `ThreadPoolExecutor`.
- Chọn queue, rejection policy và giới hạn tài nguyên phù hợp với tải.
- Quản lý vòng đời `ExecutorService`, `Future`, interrupt và lỗi của task.
- Nhận diện rủi ro do thread reuse, `ThreadLocal`, task blocking và chia sẻ trạng thái.
- Phân biệt platform thread pool với virtual thread-per-task trong Java hiện đại.

## 2. Executor framework: gửi công việc thay vì tự quản lý thread

`Executor` là interface có thao tác cốt lõi:

~~~java
public interface Executor {
    void execute(Runnable command);
}
~~~

Ứng dụng gửi một `Runnable`; executor quyết định thực thi trực tiếp, xếp hàng hay giao cho một worker thread. `ExecutorService` mở rộng khả năng quản lý vòng đời, nhận `Callable`, trả `Future`, chờ kết thúc và hủy tác vụ.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ExecutorSubmitDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<Integer> result = executor.submit(() -> 20 + 22);
            System.out.println(result.get()); // 42
        } finally {
            executor.shutdown();
        }
    }
}
~~~

`submit()` trả `Future`, cho phép lấy kết quả, kiểm tra trạng thái hoặc hủy task. `execute()` nhận `Runnable` và không trả `Future`. Với task được submit, exception thường được lưu trong `Future`; nếu chỉ gọi `execute()`, exception không được bọc trong một `Future` để caller gọi `get()`.

Điểm quan trọng: **ExecutorService là hợp đồng điều phối task**, còn pool là một chiến lược thực thi cụ thể. Không phải mọi `Executor` đều tạo thread hay tái sử dụng thread; ví dụ executor chạy trực tiếp có thể thực thi task ngay trên thread gọi.

## 3. Thread pool tái sử dụng worker như thế nào?

Một thread pool thường có các thành phần:

- **Worker threads:** các thread được pool quản lý để chạy task.
- **Task queue hoặc cơ chế handoff:** nơi lưu task đang chờ hoặc chuyển task trực tiếp cho worker.
- **Pool sizing:** số worker cơ sở, số worker tối đa và thời gian giữ worker rảnh.
- **ThreadFactory:** tạo thread mới với tên, daemon status và các thiết lập cần thiết.
- **Rejection policy:** quyết định điều gì xảy ra khi pool không thể nhận thêm task.
- **Lifecycle:** tiếp nhận task, shutdown, chờ kết thúc và dừng pool.

~~~text
Caller
  |
  | submit(task)
  v
ExecutorService
  |
  +--> Worker đang rảnh? ------ Có ------> Giao task cho worker
  |                                  |
  |                                  v
  |                             Chạy task
  |                                  |
  |                                  v
  |                         Worker quay lại chờ
  |
  +--> Chưa có worker rảnh? --> Tạo worker theo cấu hình
  |
  +--> Queue đầy / không thể handoff?
                               |
                               v
                         Rejection policy
~~~

Một worker có thể thực hiện task A, hoàn tất, quay lại chờ rồi thực hiện task B. Pool tái sử dụng thread đã có thay vì tạo thread mới cho mọi task. Việc task nào được giao cho worker nào phụ thuộc trạng thái pool và thời điểm submit; ứng dụng **không được giả định một task luôn chạy trên một thread cụ thể**.

Tái sử dụng thread giảm chi phí tạo/hủy worker, nhưng cũng có hệ quả: trạng thái gắn với thread có thể tồn tại qua nhiều task. Phần sau sẽ nói về `ThreadLocal`, interrupt và việc dọn dẹp context.

## 4. Đặc điểm của `Executors.newCachedThreadPool()`

`newCachedThreadPool()` tạo một `ExecutorService` dùng worker thread theo nhu cầu:

~~~java
ExecutorService executor = Executors.newCachedThreadPool();
~~~

Đặc điểm chính theo cấu hình triển khai chuẩn của JDK:

| Thuộc tính | Cấu hình điển hình của cached thread pool |
| --- | --- |
| `corePoolSize` | `0` |
| `maximumPoolSize` | `Integer.MAX_VALUE` |
| `keepAliveTime` | 60 giây |
| Work queue | `SynchronousQueue<Runnable>` |
| Worker rảnh | Có thể được tái sử dụng cho task mới |
| Worker rảnh quá thời gian giữ | Bị kết thúc; pool không giữ worker nhàn rỗi vô thời hạn |

Có thể hình dung cấu hình của factory method bằng `ThreadPoolExecutor`:

~~~java
new ThreadPoolExecutor(
        0,
        Integer.MAX_VALUE,
        60L,
        TimeUnit.SECONDS,
        new SynchronousQueue<Runnable>()
);
~~~

Đây là cấu hình tương đương để giải thích hành vi, không phải lời khuyên tự tạo cached pool với giới hạn tối đa không kiểm soát.

### 4.1. Vì sao `SynchronousQueue` quan trọng?

`SynchronousQueue` không lưu một hàng đợi có dung lượng thông thường. Mỗi thao tác đưa phần tử vào phải bắt tay trực tiếp với một thread nhận phần tử. Nếu đã có worker đang chờ nhận task, task có thể được chuyển cho worker đó. Nếu không có worker nhận sẵn, thao tác handoff không thể giữ task trong queue; `ThreadPoolExecutor` sẽ thử tạo worker mới nếu còn dưới `maximumPoolSize`.

Đó là lý do cached pool thường tăng số worker nhanh khi nhiều task đến đồng thời. Khi task hoàn thành, worker rảnh có thể được dùng lại. Nếu không có task mới trong thời gian `keepAliveTime`, worker rảnh sẽ kết thúc.

### 4.2. Ưu điểm và rủi ro

| Ưu điểm | Rủi ro |
| --- | --- |
| Tái sử dụng worker đang rảnh | Số worker có thể tăng rất lớn khi nhiều task cùng bận |
| Không giữ backlog task trong queue thông thường | Không có giới hạn hữu ích về số worker mặc định |
| Worker nhàn rỗi tự kết thúc sau thời gian giữ | Burst task blocking có thể tạo nhiều platform thread và tiêu thụ tài nguyên |
| Phù hợp workload ngắn, đến không đều trong phạm vi tải được kiểm soát | Không tạo backpressure dựa trên queue capacity |

**Không nên chọn cached pool mặc định cho một dịch vụ có thể nhận lượng task không giới hạn.** Nếu task chờ I/O lâu, bị kẹt hoặc tăng đột biến, pool có thể tạo số thread rất lớn. Việc tái sử dụng worker không đồng nghĩa hệ thống có giới hạn tài nguyên.

## 5. Ví dụ quan sát thread được tái sử dụng

Ví dụ sau gửi nhiều task tới cached pool và in tên worker thực thi. Số lượng và cách phân phối thread phụ thuộc thời điểm task đến, thời gian thực hiện và trạng thái worker; output không phải một thứ tự cố định.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class CachedPoolDemo {
    private static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task -> new Thread(
                task, prefix + "-" + sequence.incrementAndGet());
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor =
                Executors.newCachedThreadPool(namedFactory("cached-worker"));

        try {
            List<Future<String>> results = new ArrayList<>();

            for (int i = 0; i < 8; i++) {
                final int taskId = i;
                results.add(executor.submit(() -> {
                    String worker = Thread.currentThread().getName();
                    System.out.printf("task-%d on %s%n", taskId, worker);
                    return worker;
                }));
            }

            for (Future<String> result : results) {
                result.get();
            }
        } finally {
            executor.shutdown();
        }
    }
}
~~~

`ThreadFactory` trong ví dụ đặt tên thread để quan sát. Khi chạy, có thể thấy một worker nhận nhiều task hoặc nhiều worker xử lý đồng thời. Không nên viết test yêu cầu một task ID cụ thể luôn chạy trên một worker cụ thể; executor không cung cấp cam kết affinity như vậy.

Ví dụ này dùng `shutdown()` để ngừng nhận task mới và cho các task đã gửi hoàn thành. Trong ứng dụng thật, cần có thời hạn chờ và phương án shutdown mạnh hơn nếu pool không kết thúc; phần 10 trình bày mẫu đầy đủ hơn.

## 6. Cách `ThreadPoolExecutor` quyết định tạo worker hay xếp task

`ThreadPoolExecutor` cho phép cấu hình pool rõ ràng. Ba tham số thường được nhắc đến là:

- `corePoolSize`: số worker cơ sở mà pool hướng tới.
- `maximumPoolSize`: số worker tối đa.
- `keepAliveTime`: thời gian worker vượt mức core có thể rảnh trước khi bị loại bỏ; mặc định chỉ áp dụng cho non-core workers, trừ khi bật `allowCoreThreadTimeOut(true)`.

Quy trình nhận task có thể mô tả như sau:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, executor thử tạo worker mới để chạy task.
2. Nếu đã đạt core size, executor thử đưa task vào work queue.
3. Nếu queue không nhận được task, executor thử tạo worker mới nếu số worker vẫn nhỏ hơn `maximumPoolSize`.
4. Nếu không thể xếp task và cũng không thể tạo worker, executor gọi rejection handler.

~~~text
Task đến
  |
  v
workerCount < corePoolSize?
  | Có
  +--------------------> Tạo worker chạy task
  |
  Không
  v
Queue nhận được task?
  | Có
  +--------------------> Task chờ trong queue
  |
  Không
  v
workerCount < maximumPoolSize?
  | Có
  +--------------------> Tạo worker vượt core để chạy task
  |
  Không
  v
Rejection handler
~~~

Một chi tiết quan trọng: **queue quyết định khi nào pool tăng từ core lên maximum**. Với queue không giới hạn như `LinkedBlockingQueue` mặc định của `newFixedThreadPool`, task thường được queue nhận sau khi core workers đã được tạo; do đó pool không cần tăng worker vượt core và `maximumPoolSize` hầu như không có tác dụng trong cấu hình đó.

Với `SynchronousQueue`, không có chỗ giữ task chờ theo kiểu queue thông thường. Khi không có worker nhận trực tiếp, pool sẽ thử tạo worker đến giới hạn maximum. Với `ArrayBlockingQueue` có dung lượng hữu hạn, pool có thể giữ backlog đến giới hạn rồi mới tăng worker vượt core.

## 7. Phân biệt cached pool, fixed pool và bounded pool

Các factory method tiện dụng có hợp đồng và trade-off khác nhau:

| Factory/configuration | Worker | Queue | Đặc điểm |
| --- | --- | --- | --- |
| `newCachedThreadPool()` | Core 0, max rất lớn | `SynchronousQueue` | Tạo worker khi cần, tái sử dụng worker rảnh, có thể tăng thread mạnh |
| `newFixedThreadPool(n)` | Core = max = `n` | `LinkedBlockingQueue` không giới hạn | Giữ số worker cố định; backlog có thể tăng không giới hạn |
| `newSingleThreadExecutor()` | Một worker tuần tự | Queue không giới hạn | Task chạy lần lượt; backlog vẫn có thể tăng |
| `ThreadPoolExecutor` tự cấu hình | Theo core/max | Có thể bounded | Kiểm soát được concurrency, backlog và rejection |

Nếu hệ thống cần giới hạn tài nguyên, một `ThreadPoolExecutor` với queue bounded thường dễ quản trị hơn. Ví dụ:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedPoolFactory {
    public static ThreadPoolExecutor create() {
        AtomicInteger sequence = new AtomicInteger();

        ThreadFactory factory = task ->
                new Thread(task, "service-worker-" + sequence.incrementAndGet());

        return new ThreadPoolExecutor(
                2,                         // corePoolSize
                4,                         // maximumPoolSize
                30,                        // keepAliveTime
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(100), // queue capacity hữu hạn
                factory,
                new ThreadPoolExecutor.AbortPolicy()
        );
    }
}
~~~

Với cấu hình này, hai worker cơ sở được tạo khi có task. Khi hai worker bận, tối đa 100 task có thể chờ trong queue. Khi queue đầy, pool mới thử tạo worker thứ ba và thứ tư. Nếu cả bốn worker bận và queue vẫn đầy, `AbortPolicy` ném `RejectedExecutionException` cho phía submit.

Giới hạn queue không chỉ là chi tiết hiệu năng. Nó tạo ra một giới hạn backlog có thể dự đoán và cho ứng dụng cơ hội áp dụng backpressure, trả lỗi quá tải hoặc điều tiết tốc độ nhận việc.

## 8. Ý nghĩa của core size, maximum size và keep-alive

Ba thông số cần được hiểu cùng với loại queue:

### `corePoolSize`

Số worker cơ sở pool duy trì theo mặc định. Worker core thường không bị kết thúc chỉ vì rảnh; chúng được giữ lại để nhận task tiếp theo. Core worker thường được tạo dần khi có task, trừ khi cấu hình prestart.

### `maximumPoolSize`

Giới hạn số worker mà pool có thể có. Tham số này chỉ có tác dụng mở rộng khi queue không nhận thêm task. Nếu dùng queue không giới hạn, executor có thể cứ xếp task vào queue mà không cần tạo worker vượt core.

### `keepAliveTime`

Thời gian worker vượt core được phép chờ task mới trước khi bị kết thúc. Nếu bật `allowCoreThreadTimeOut(true)`, core workers cũng có thể timeout; khi đó `keepAliveTime` phải lớn hơn 0.

Ví dụ, core 2, max 5, queue capacity 20:

- Hai task đầu có thể tạo hai core workers.
- Khi hai worker bận, các task tiếp theo được xếp vào queue.
- Khi queue đầy, task mới có thể làm pool tạo worker thứ ba, thứ tư rồi thứ năm.
- Khi tải giảm, worker vượt core có thể kết thúc sau `keepAliveTime`; hai worker core vẫn được giữ theo cấu hình mặc định.

Đừng đọc `maximumPoolSize = 5` như “pool luôn có 5 thread”. Đây là mức trần, không phải số worker được tạo ngay từ đầu.

## 9. Queue và rejection policy là một phần của thiết kế tải

Một thread pool không chỉ giới hạn số worker. Nó còn cần quyết định xử lý task chờ như thế nào.

| Queue | Đặc điểm | Hệ quả |
| --- | --- | --- |
| `SynchronousQueue` | Không lưu task; handoff trực tiếp | Pool phải giao cho worker đang chờ hoặc tạo worker khác |
| `ArrayBlockingQueue` | Queue bounded, dung lượng cố định | Có giới hạn backlog và thời điểm tăng worker |
| `LinkedBlockingQueue` không truyền capacity | Thực tế có giới hạn rất lớn theo cấu trúc nhưng thường được xem là unbounded | Có nguy cơ backlog và bộ nhớ tăng cao |
| `LinkedBlockingQueue(capacity)` | Queue bounded | Kiểm soát số task chờ |

Khi pool không thể nhận thêm task, các rejection policy chuẩn gồm:

- `AbortPolicy`: ném `RejectedExecutionException`; phù hợp khi caller cần biết task không được nhận.
- `CallerRunsPolicy`: chạy task trên thread gọi submit nếu executor chưa shutdown; có thể làm chậm producer và tạo backpressure đơn giản.
- `DiscardPolicy`: bỏ task mới mà không báo lỗi; chỉ dùng khi mất task được chấp nhận rõ ràng.
- `DiscardOldestPolicy`: bỏ task đầu queue rồi thử submit lại; có thể làm mất task cũ và cần đánh giá rất cẩn thận.

Không có policy nào đúng cho mọi hệ thống. Với công việc thanh toán, lưu dữ liệu hoặc tác vụ không được mất, bỏ task âm thầm thường không phù hợp. Cần xác định task có thể retry, lưu bền vững, từ chối đồng bộ hay đưa vào hàng chờ bên ngoài.

## 10. Quản lý vòng đời pool và xử lý interrupt

`ExecutorService` cần được shutdown khi không còn sử dụng. Nếu không, worker thread có thể tiếp tục sống và giữ tài nguyên, khiến ứng dụng không thoát như mong muốn.

- `shutdown()`: ngừng nhận task mới, tiếp tục xử lý task đã được nhận.
- `shutdownNow()`: yêu cầu dừng mạnh hơn bằng cách interrupt worker đang chạy và trả về danh sách task chưa bắt đầu; không bảo đảm task đang chạy dừng ngay.
- `awaitTermination(timeout, unit)`: chờ pool kết thúc trong thời gian giới hạn.
- Task cần hợp tác với interrupt; nếu bỏ qua interrupt hoặc mắc trong thao tác không thể ngắt, shutdown có thể không kết thúc như kỳ vọng.

Mẫu shutdown:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    public static void stop(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Nếu thread quản lý shutdown bị interrupt, mẫu trên yêu cầu dừng pool và khôi phục interrupt status bằng `Thread.currentThread().interrupt()`. Không nên nuốt `InterruptedException` rồi tiếp tục như thể không có yêu cầu hủy.

Với ứng dụng server, pool thường có vòng đời gắn với ứng dụng/service, được tạo một lần và shutdown trong hook lifecycle phù hợp. Không nên tạo một pool mới cho từng request rồi bỏ quên nó.

## 11. Future, exception và hủy task

Thread pool có thể tái sử dụng worker, nhưng từng task vẫn có vòng đời và kết quả riêng. `submit(Callable<T>)` trả `Future<T>`:

~~~java
Future<Integer> future = executor.submit(() -> calculate());
Integer result = future.get();
~~~

`get()` chờ kết quả; nếu task ném exception, `get()` ném `ExecutionException` và nguyên nhân nằm trong `getCause()`. Nếu caller bị interrupt khi chờ, `get()` ném `InterruptedException`. Nếu task bị hủy, `get()` có thể ném `CancellationException`.

`cancel(true)` yêu cầu interrupt task đang chạy; nó không cưỡng chế dừng code bất kỳ. Task nên kiểm tra interrupt hoặc dùng API blocking có hỗ trợ interrupt:

~~~java
Runnable task = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } finally {
        releaseTaskResources();
    }
};
~~~

Trong code thực, `doOneUnitOfWork()` cần là một thao tác hữu hạn hoặc có cách hủy phù hợp. Không nên bắt `InterruptedException` rồi bỏ qua; nếu không thể truyền exception lên, thường cần khôi phục interrupt status và thoát theo hợp đồng task.

Phân biệt `execute()` và `submit()`:

| Cách gửi | Kết quả | Xử lý exception |
| --- | --- | --- |
| `execute(Runnable)` | Không trả `Future` | Exception có thể đi tới cơ chế xử lý uncaught của worker |
| `submit(Runnable/Callable)` | Trả `Future` | Exception được lưu trong Future; caller cần quan sát `get()` nếu cần biết thất bại |

Nếu submit task mà không bao giờ đọc `Future`, lỗi trong task có thể bị bỏ qua ở tầng ứng dụng dù task đã thất bại.

## 12. Tác động của thread reuse: ThreadLocal và context phải được dọn dẹp

Vì worker sống qua nhiều task, dữ liệu lưu trong `ThreadLocal` có thể còn tồn tại khi worker nhận task tiếp theo. Đây là khác biệt quan trọng so với giả định “mỗi task có một thread mới”.

Ví dụ một request gắn mã người dùng vào thread local:

~~~java
private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

void handleRequest(String userId) {
    CURRENT_USER.set(userId);
    try {
        processRequest();
    } finally {
        CURRENT_USER.remove();
    }
}
~~~

Nếu bỏ `remove()` trong `finally`, task tiếp theo chạy trên cùng worker có thể đọc nhầm context của request trước. Ngoài sai dữ liệu, thread local giữ tham chiếu lâu có thể kéo dài vòng đời object không cần thiết.

Các context như tenant ID, security identity, correlation ID và locale cần được thiết lập ở đầu task rồi khôi phục/xóa ở cuối task. Nếu dùng framework context propagation, hãy theo đúng cơ chế của framework thay vì tự sao chép một phần trạng thái.

Tương tự, task không nên dựa vào giá trị interrupt status hoặc các biến mutable của thread còn sót từ task trước. Mỗi task cần có hợp đồng riêng, dọn tài nguyên và trạng thái mà nó sở hữu.

## 13. Chia sẻ dữ liệu giữa các task vẫn cần thread safety

Tái sử dụng worker không khiến các task tự động tuần tự hóa. Nếu pool có nhiều worker, nhiều task có thể chạy đồng thời và truy cập cùng một đối tượng.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
List<String> results = new ArrayList<>();

for (int i = 0; i < 100; i++) {
    final int id = i;
    executor.submit(() -> results.add("task-" + id)); // ArrayList không an toàn concurrent
}
~~~

Đoạn trên có data race vì nhiều worker sửa cùng `ArrayList`. Dùng executor không biến collection thông thường thành thread-safe. Hãy chọn một trong các chiến lược:

- Thu kết quả qua `Future` ở thread điều phối.
- Dùng collection concurrent phù hợp với thao tác cần thiết.
- Bảo vệ cấu trúc mutable bằng khóa chung.
- Chia dữ liệu theo worker để tránh chia sẻ mutable state.

Ngoài ra, tránh để tất cả worker của một pool chờ `Future.get()` của các task khác đang xếp trong chính pool đó nếu không đủ worker để chạy chúng. Điều này có thể gây thread starvation hoặc deadlock do task cần chạy lại không có worker.

## 14. Cached pool và virtual threads trong Java hiện đại

Java 21 giới thiệu virtual threads chính thức. Chúng vẫn tích hợp với Executor API, nhưng mô hình phổ biến là **một virtual thread cho mỗi task**, không phải pool tái sử dụng virtual thread như platform worker.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class VirtualThreadPerTaskDemo {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            executor.submit(() -> callRemoteService()).get();
        }
    }

    private static String callRemoteService() {
        return "done";
    }
}
~~~

Đoạn ví dụ dùng `try-with-resources` vì `ExecutorService` triển khai `AutoCloseable` trong các JDK hiện đại hỗ trợ virtual threads. Mỗi task được chạy trên virtual thread mới; khi task kết thúc, virtual thread kết thúc. **Không cần pool virtual threads để tái sử dụng chúng**.

Phân biệt:

| Mô hình | Worker/task | Khi phù hợp |
| --- | --- | --- |
| Platform thread pool | Một nhóm platform thread chạy nhiều task lần lượt | Giới hạn concurrency, kiểm soát CPU-bound work, tích hợp API blocking truyền thống |
| Cached platform thread pool | Platform thread tạo theo nhu cầu và tái sử dụng nếu rảnh | Workload không đều nhưng số task đồng thời phải được kiểm soát ở hệ thống |
| Virtual thread-per-task | Một virtual thread cho mỗi task | Nhiều tác vụ đồng thời, đặc biệt workload blocking I/O, với thiết kế dùng virtual-thread-friendly APIs |

Virtual thread nhẹ hơn platform thread nhưng không làm CPU nhanh hơn và không tạo tài nguyên bên ngoài vô hạn. Nếu cần giới hạn số kết nối database hoặc request tới dịch vụ, hãy giới hạn tài nguyên đó bằng semaphore, connection pool hoặc cơ chế backpressure tương ứng; không dùng pool virtual thread để giả lập giới hạn tài nguyên.

Vì thế, khi xây dựng ứng dụng Java hiện đại, hãy chọn mô hình theo loại workload. Kiến thức cached/fixed/bounded platform thread pool vẫn quan trọng, nhưng không phải mọi tác vụ blocking mới đều cần một cached thread pool.

## 15. Bài tập tình huống

Một dịch vụ xử lý ảnh nhận task theo đợt. Mỗi task có thể mất từ 100 ms đến 20 giây tùy kích thước ảnh. Đội phát triển định dùng:

~~~java
ExecutorService executor = Executors.newCachedThreadPool();
~~~

**Câu hỏi:**

1. Khi có nhiều task cùng đến và đều đang xử lý ảnh lớn, cached pool có thể tạo thêm worker không?
2. `SynchronousQueue` có giữ một backlog task chờ như `LinkedBlockingQueue` không?
3. Vì sao `maximumPoolSize` rất lớn có thể gây rủi ro cho dịch vụ?
4. Nếu đổi sang `newFixedThreadPool(8)`, có còn rủi ro tài nguyên không?
5. Cấu hình `ThreadPoolExecutor` nào giúp giới hạn worker và số task chờ?
6. Nếu một task đặt `ThreadLocal` chứa request ID, phải làm gì trước khi worker chạy task tiếp theo?
7. Nếu chuyển sang virtual thread-per-task, giới hạn tài nguyên xử lý ảnh cần đặt ở đâu?

### Đáp án định hướng

1. Có. Khi worker đang bận và `SynchronousQueue` không handoff được cho worker chờ, cached pool có thể tạo worker mới đến maximum.
2. Không. `SynchronousQueue` là cơ chế handoff trực tiếp, không lưu backlog thông thường.
3. Nhiều task blocking có thể tạo rất nhiều platform thread, làm tăng memory/native thread usage, scheduling overhead và có thể cạn tài nguyên.
4. Có. Số worker được giới hạn ở 8, nhưng fixed pool dùng queue không giới hạn theo factory method; backlog và bộ nhớ có thể tăng khi producer nhanh hơn consumer.
5. Dùng core/max hữu hạn cùng queue bounded, ví dụ core 4, max 8, `ArrayBlockingQueue<>(200)` và rejection policy rõ ràng.
6. Gọi `ThreadLocal.remove()` trong `finally`, hoặc khôi phục context trước khi kết thúc task.
7. Dùng semaphore, giới hạn số tác vụ xử lý ảnh đồng thời, bounded downstream resource hoặc backpressure; virtual thread không thay thế giới hạn CPU/memory.

## 16. Checklist lựa chọn và vận hành executor

Trước khi đưa pool vào ứng dụng:

1. **Phân loại workload:** CPU-bound, blocking I/O, task ngắn hay task dài?
2. **Ước lượng concurrency:** Có bao nhiêu task có thể chạy đồng thời ở tải bình thường và đỉnh?
3. **Chọn queue:** Handoff trực tiếp, bounded queue hay unbounded queue; lý do là gì?
4. **Đặt core/max hợp lý:** Không coi maximum là số worker luôn tồn tại.
5. **Đặt keep-alive:** Worker rảnh được giữ bao lâu; có cho core worker timeout không?
6. **Định nghĩa overload behavior:** Khi queue đầy, từ chối, chạy ở caller hay có cơ chế khác?
7. **Đặt tên worker:** Dùng ThreadFactory để log, metrics và điều tra dễ hơn.
8. **Quan sát pool:** Theo dõi active count, pool size, queue size, completed task count, rejection và thời gian chờ.
9. **Quản lý lifecycle:** Shutdown có thời hạn, hỗ trợ interrupt và không để worker sống ngoài vòng đời service.
10. **Dọn context:** Xóa ThreadLocal và khôi phục trạng thái ở mọi đường kết thúc task.
11. **Bảo vệ dữ liệu chia sẻ:** Worker khác nhau có thể chạy đồng thời; dùng lock/atomic/concurrent collection khi cần.
12. **Đánh giá virtual threads:** Dùng mô hình per-task khi phù hợp, nhưng giới hạn tài nguyên bên ngoài bằng cơ chế riêng.

Bộ thực thi tái sử dụng thread giúp giảm chi phí tạo worker và tách điều phối task khỏi logic nghiệp vụ. `newCachedThreadPool()` tạo worker theo nhu cầu, handoff trực tiếp qua `SynchronousQueue`, tái sử dụng worker rảnh và kết thúc worker nhàn rỗi sau keep-alive; chính đặc điểm max rất lớn khiến nó cần được dùng có kiểm soát. Với dịch vụ cần giới hạn tải, queue bounded, pool sizing và rejection policy rõ ràng thường tạo hành vi dễ dự đoán hơn. Những nguyên tắc này vẫn có giá trị trong Java hiện đại, kể cả khi ứng dụng bổ sung virtual threads cho workload phù hợp.
