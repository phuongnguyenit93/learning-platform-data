# ExecutorService và vòng đời bộ thực thi

## 1. Vì sao cần quản lý vòng đời ExecutorService?

Khi ứng dụng cần chạy nhiều tác vụ đồng thời, việc tự tạo một `Thread` cho từng công việc buộc mã phải tự quản lý tạo luồng, phân phối công việc, lấy kết quả, xử lý lỗi và dừng luồng. Java 5 đưa vào **Executor Framework** trong `java.util.concurrent` để tách việc mô tả tác vụ khỏi cơ chế thực thi.

**`ExecutorService`** mở rộng `Executor`: ngoài việc nhận tác vụ, nó còn cung cấp `submit`, `Future`, các thao tác thực thi theo nhóm và những phương thức quản lý vòng đời. API này vẫn là nền tảng trong Java hiện đại, được dùng trong server, xử lý batch, ứng dụng desktop, pipeline dữ liệu và các thành phần chạy nền.

Bài học thuộc chương **Executor** của module **JAVA_VERSION_JAVA5**. Trọng tâm là vòng đời của `ExecutorService`: tạo, gửi việc, nhận kết quả, ngừng nhận tác vụ mới, chờ tác vụ đã nhận hoàn tất và xử lý trường hợp cần dừng khẩn cấp.

Sau bài học, người đọc cần có thể:

- Phân biệt `execute`, `submit`, `invokeAll` và `invokeAny`.
- Hiểu vai trò của `Future` và các ngoại lệ khi lấy kết quả.
- Chọn thời điểm gọi `shutdown`, `shutdownNow` và `awaitTermination`.
- Xử lý interruption đúng cách để tác vụ có thể dừng hợp tác.
- Chọn cấu hình pool, hàng đợi và chính sách từ chối phù hợp.
- Tránh rò rỉ luồng, backlog tăng vô hạn và deadlock do gửi tác vụ lồng nhau.

## 2. Từ Executor đến ExecutorService

`Executor` là abstraction tối thiểu để gửi một `Runnable`:

~~~java
public interface Executor {
    void execute(Runnable command);
}
~~~

Lời gọi `execute` yêu cầu executor thực thi tác vụ. Executor có thể dùng một luồng riêng, một pool hoặc thậm chí chạy tác vụ trong luồng gọi; **interface `Executor` không cam kết cách triển khai cụ thể**.

`ExecutorService` mở rộng khả năng đó:

~~~java
public interface ExecutorService extends Executor {
    void shutdown();
    List<Runnable> shutdownNow();
    boolean isShutdown();
    boolean isTerminated();
    boolean awaitTermination(long timeout, TimeUnit unit)
        throws InterruptedException;
    // Ngoài ra còn có submit, invokeAll, invokeAny...
}
~~~

Đoạn trên minh họa các phương thức chính, không phải toàn bộ khai báo interface.

`ExecutorService` cung cấp hai nhóm trách nhiệm:

1. **Thực thi công việc:** nhận `Runnable` hoặc `Callable`, quản lý hàng đợi và các worker.
2. **Quản lý vòng đời:** ngừng nhận tác vụ mới, chờ tác vụ đã nhận, yêu cầu hủy và xác định khi nào pool đã kết thúc.

Luồng xử lý thường có dạng:

~~~text
Tạo ExecutorService
        |
        v
Gửi Runnable / Callable
        |
        v
Tác vụ được xếp hàng hoặc chạy
        |
        v
Nhận kết quả / xử lý lỗi qua Future
        |
        v
shutdown() - ngừng nhận việc mới
        |
        v
awaitTermination() - chờ tác vụ hoàn tất
        |
        +---- hết thời gian ----> shutdownNow()
        |                              |
        v                              v
isTerminated()                  yêu cầu interrupt
~~~

**Nguyên tắc sở hữu:** thành phần tạo và sở hữu `ExecutorService` thường chịu trách nhiệm đóng nó. Một phương thức chỉ mượn executor do thành phần khác quản lý không nên tự ý gọi `shutdown()` trên executor đó.

## 3. Tạo ExecutorService bằng các factory phổ biến

Java 5 cung cấp lớp tiện ích `Executors` để tạo một số cấu hình thường gặp:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService fixed = Executors.newFixedThreadPool(4);
ExecutorService single = Executors.newSingleThreadExecutor();
ExecutorService cached = Executors.newCachedThreadPool();
~~~

| Factory | Đặc điểm | Phù hợp khi |
|---|---|---|
| `newFixedThreadPool(n)` | Duy trì tối đa `n` worker hoạt động; dùng hàng đợi dùng chung để giữ việc chờ | Có giới hạn số worker và tải công việc tương đối ổn định |
| `newSingleThreadExecutor()` | Một worker xử lý lần lượt; tác vụ được thực hiện tuần tự | Cần một luồng xử lý tuần tự cho một thành phần |
| `newCachedThreadPool()` | Tái sử dụng worker rảnh, có thể tạo thêm luồng khi nhu cầu tăng | Tác vụ ngắn, đến không đều và đã kiểm soát được mức tăng luồng |

Các factory giúp bắt đầu nhanh, nhưng **không tự giải quyết mọi bài toán giới hạn tài nguyên**:

- `newFixedThreadPool` và `newSingleThreadExecutor` dùng hàng đợi không giới hạn theo cấu hình mặc định. Nếu tốc độ gửi việc lâu dài cao hơn tốc độ xử lý, số tác vụ chờ và bộ nhớ có thể tăng liên tục.
- `newCachedThreadPool` có thể tạo thêm rất nhiều worker khi nhiều tác vụ cùng đến. Nếu tải tăng đột biến hoặc tác vụ chặn lâu, số luồng có thể vượt mức tài nguyên mong muốn.
- Tham số `n` của fixed pool là số worker tối đa của cấu hình đó, không phải số lượng tác vụ tối đa đang chờ.

Với ví dụ nhỏ hoặc tải đã được kiểm soát, các factory vẫn tiện dụng. Với dịch vụ có tải biến động, cần chủ động chọn pool, hàng đợi, thread factory và chính sách từ chối.

## 4. Gửi tác vụ bằng execute và submit

### execute: gửi Runnable, không nhận Future

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.execute(new Runnable() {
    public void run() {
        System.out.println("Đang xử lý nền");
    }
});
~~~

`execute(Runnable)` trả về `void`. Caller không nhận được `Future` để chờ kết quả hoặc hủy riêng tác vụ bằng handle đó.

### submit: gửi tác vụ và nhận Future

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.Future;

Future<String> future = executor.submit(new Callable<String>() {
    public String call() {
        return "Hoàn tất";
    }
});
~~~

`submit` có các dạng phổ biến:

- `submit(Runnable)`: trả về `Future<?>`; khi gọi `get()` thành công, kết quả thường là `null`.
- `submit(Runnable, result)`: trả về `Future<T>` với giá trị kết quả được cung cấp khi tác vụ hoàn tất.
- `submit(Callable<T>)`: trả về `Future<T>` mang kết quả do `call()` trả về.

`Callable<T>` khác `Runnable` ở chỗ `call()` trả về giá trị và có thể khai báo ném checked exception:

~~~java
Callable<Integer> calculate = new Callable<Integer>() {
    public Integer call() throws Exception {
        return Integer.valueOf(20 + 22);
    }
};
~~~

### So sánh nhanh

| Tiêu chí | execute | submit |
|---|---|---|
| Đầu vào | `Runnable` | `Runnable` hoặc `Callable<T>` |
| Giá trị trả về | `void` | `Future` |
| Lấy kết quả tác vụ | Không qua lời gọi execute | `Future.get()` |
| Hủy riêng tác vụ qua handle trả về | Không | Có thể gọi `Future.cancel(...)` |
| Nhận exception qua Future | Không | Có; `get()` ném `ExecutionException` nếu tác vụ thất bại |

Khi dùng `execute`, exception không được đóng gói trong một `Future` trả về cho caller; cách quan sát lỗi phụ thuộc executor và cơ chế xử lý exception của worker. Với `submit`, lỗi trong tác vụ được giữ trong kết quả tương lai và được ném ra dưới dạng `ExecutionException` khi gọi `get()`.

Không chọn `execute` hay `submit` chỉ vì một cách viết ngắn hơn. Hãy dựa vào việc caller có cần handle kết quả, trạng thái hoặc khả năng hủy tác vụ hay không.

## 5. Future: theo dõi kết quả của tác vụ bất đồng bộ

`Future<V>` đại diện cho kết quả sẽ có trong tương lai. Nó không nhất thiết chứa kết quả ngay khi được trả về từ `submit`.

Các phương thức thường dùng:

| Phương thức | Ý nghĩa |
|---|---|
| `get()` | Chờ hoàn tất rồi lấy kết quả |
| `get(timeout, unit)` | Chờ tối đa thời gian chỉ định |
| `cancel(mayInterruptIfRunning)` | Yêu cầu hủy tác vụ |
| `isCancelled()` | Kiểm tra đã bị hủy chưa |
| `isDone()` | Kiểm tra tác vụ đã hoàn tất, thất bại hoặc bị hủy chưa |

Ví dụ:

~~~java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        return Integer.valueOf(6 * 7);
    }
});

try {
    Integer answer = future.get();
    System.out.println(answer); // 42
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.err.println("Tác vụ thất bại: " + cause);
}
~~~

`get()` là thao tác có thể chặn. Nếu tác vụ chưa hoàn thành, luồng gọi sẽ đợi. Vì vậy không gọi `get()` ngay sau mỗi lần `submit` nếu mục tiêu là để nhiều tác vụ chạy song song; làm như vậy có thể biến chuỗi xử lý thành tuần tự.

### Các ngoại lệ cần phân biệt

- `InterruptedException`: luồng đang chờ bị interrupt. Hãy xử lý hoặc truyền tiếp; nếu bắt mà không thể truyền, thường cần khôi phục trạng thái interrupt bằng `Thread.currentThread().interrupt()`.
- `ExecutionException`: tác vụ đã kết thúc do lỗi; nguyên nhân gốc thường lấy từ `getCause()`.
- `CancellationException`: tác vụ đã bị hủy trước hoặc trong khi chờ lấy kết quả.
- `TimeoutException`: lời gọi `get(timeout, unit)` đã hết thời gian chờ mà tác vụ chưa có kết quả.

Ví dụ chờ có thời hạn:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    String value = future.get(2, TimeUnit.SECONDS);
    System.out.println(value);
} catch (TimeoutException e) {
    future.cancel(true);
    System.out.println("Quá thời hạn chờ");
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    System.err.println("Tác vụ lỗi: " + e.getCause());
}
~~~

**Hết thời gian chờ không tự động hủy tác vụ.** Nếu nghiệp vụ yêu cầu dừng công việc sau timeout, caller phải chủ động gọi `cancel(true)` hoặc áp dụng chính sách hủy thích hợp.

## 6. invokeAll và invokeAny cho nhóm tác vụ

`ExecutorService` còn có phương thức gửi một nhóm `Callable`:

- `invokeAll(tasks)` chờ cho tất cả tác vụ trong collection hoàn tất và trả danh sách `Future` tương ứng.
- `invokeAll(tasks, timeout, unit)` chờ tối đa thời gian quy định; những tác vụ chưa hoàn tất khi hết thời gian sẽ bị hủy theo hợp đồng API.
- `invokeAny(tasks)` trả kết quả của một tác vụ hoàn tất thành công; các tác vụ còn lại được hủy sau khi có kết quả thành công.
- `invokeAny(tasks, timeout, unit)` bổ sung giới hạn thời gian chờ.

Ví dụ `invokeAll`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

static void runBatch(ExecutorService executor) throws InterruptedException {
    List<Callable<Integer>> jobs = new ArrayList<Callable<Integer>>();

    jobs.add(new Callable<Integer>() {
        public Integer call() {
            return Integer.valueOf(10);
        }
    });
    jobs.add(new Callable<Integer>() {
        public Integer call() {
            return Integer.valueOf(20);
        }
    });

    List<Future<Integer>> results = executor.invokeAll(jobs);

    for (Future<Integer> result : results) {
        try {
            System.out.println(result.get());
        } catch (ExecutionException e) {
            System.err.println(e.getCause());
        }
    }
}
~~~

`invokeAll` là thao tác chờ đồng bộ ở phía caller: phương thức chỉ trả về khi tất cả tác vụ hoàn tất hoặc timeout/interrupt theo overload được dùng. Caller vẫn cần đọc từng `Future` để nhận kết quả và xử lý lỗi.

Ví dụ `invokeAny`:

Lời gọi này có thể ném `InterruptedException` và `ExecutionException`, nên đặt trong phương thức khai báo hai ngoại lệ hoặc xử lý chúng tại chỗ:

~~~java
static Integer runFirstSuccessful(
        ExecutorService executor,
        List<Callable<Integer>> jobs)
        throws InterruptedException, ExecutionException {
    return executor.invokeAny(jobs);
}
~~~

`invokeAny` phù hợp khi nhiều tác vụ có thể tạo ra cùng loại kết quả và chỉ cần một kết quả thành công. Nó không có nghĩa “lấy tác vụ được submit đầu tiên”; kết quả phụ thuộc tác vụ nào hoàn tất thành công trước.

Không dùng `invokeAny` nếu cần thu thập mọi kết quả hoặc phải xử lý mọi lỗi riêng lẻ. Hãy chọn API theo hợp đồng nghiệp vụ.

## 7. shutdown: ngừng nhận việc mới một cách có trật tự

Khi thành phần sở hữu không cần gửi thêm tác vụ, gọi:

~~~java
executor.shutdown();
~~~

`shutdown()` là yêu cầu **orderly shutdown**:

1. Executor ngừng chấp nhận tác vụ mới.
2. Các tác vụ đã được gửi trước đó vẫn được thực thi.
3. Lời gọi không chờ toàn bộ tác vụ hoàn tất.
4. Executor chỉ chuyển sang terminated sau khi mọi tác vụ đã hoàn tất.

Sau `shutdown()`, việc gửi tác vụ mới thường bị từ chối bằng `RejectedExecutionException`.

Ví dụ:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.submit(new Runnable() {
    public void run() {
        System.out.println("Công việc đã nhận");
    }
});

executor.shutdown();

System.out.println(executor.isShutdown()); // true
~~~

`isShutdown()` chỉ cho biết yêu cầu shutdown đã được gọi (hoặc executor đã được yêu cầu dừng ngay). Nó **không** có nghĩa tất cả worker đã dừng.

Dùng `shutdown()` khi cần hoàn tất những công việc đã nhận, chẳng hạn khi ứng dụng đóng một thành phần xử lý batch sau khi đã ngừng tiếp nhận request mới.

## 8. awaitTermination: chờ bộ thực thi kết thúc

`awaitTermination(timeout, unit)` chờ executor kết thúc sau khi đã có yêu cầu shutdown:

~~~java
executor.shutdown();

try {
    boolean finished =
        executor.awaitTermination(30, TimeUnit.SECONDS);

    if (finished) {
        System.out.println("Tất cả tác vụ đã kết thúc");
    } else {
        System.out.println("Hết thời gian chờ");
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Ý nghĩa kết quả:

- Trả `true`: executor đã terminated trong thời gian chờ.
- Trả `false`: hết thời gian chờ mà executor chưa terminated.
- Ném `InterruptedException`: luồng đang chờ bị interrupt.

`awaitTermination` **không tự gọi shutdown**. Nếu chưa yêu cầu dừng, không nên trông chờ phương thức này tự đóng pool. Một mẫu phổ biến là gọi `shutdown()` trước rồi mới `awaitTermination()`.

### Phân biệt ba trạng thái

| Phương thức | Ý nghĩa |
|---|---|
| `isShutdown()` | Đã nhận yêu cầu shutdown hoặc shutdownNow |
| `isTerminated()` | Đã shutdown và mọi tác vụ đã kết thúc |
| `awaitTermination(...)` | Chờ cho đến khi terminated, timeout hoặc bị interrupt |

Một executor có thể `isShutdown() == true` trong khi `isTerminated() == false`, vì tác vụ đã nhận vẫn đang chạy hoặc còn chờ trong hàng đợi.

## 9. shutdownNow: yêu cầu dừng sớm

Khi cần dừng nhanh hơn, có thể gọi:

~~~java
List<Runnable> notStarted = executor.shutdownNow();
~~~

`shutdownNow()` cố gắng:

1. Ngừng nhận tác vụ mới.
2. Yêu cầu interrupt các worker đang chạy.
3. Lấy ra và trả về danh sách tác vụ chưa bắt đầu thực thi.

Tuy nhiên, đây là **nỗ lực dừng**, không phải lệnh cưỡng bức kết thúc mọi luồng. Tác vụ có thể bỏ qua interrupt, không kiểm tra trạng thái interrupt hoặc đang ở một thao tác không phản hồi interruption. Trong trường hợp đó executor có thể không kết thúc ngay.

### shutdown và shutdownNow khác nhau

| Tiêu chí | shutdown | shutdownNow |
|---|---|---|
| Nhận tác vụ mới | Ngừng | Ngừng |
| Tác vụ đã gửi và đang chạy | Cho tiếp tục hoàn tất | Yêu cầu interrupt |
| Tác vụ đang chờ | Tiếp tục được thực thi | Được lấy khỏi hàng đợi và trả về |
| Chờ hoàn tất | Không chờ | Không chờ |
| Bảo đảm mọi tác vụ lập tức dừng | Không | Không |

`shutdownNow()` trả về `List<Runnable>` của các tác vụ chưa bắt đầu. Với tác vụ gửi bằng `submit`, phần tử trong hàng đợi có thể là wrapper như `FutureTask`, không nhất thiết là chính đối tượng `Runnable` ban đầu mà ứng dụng đã truyền vào.

Không nên dùng `shutdownNow()` như cơ chế dừng bình thường cho mọi lần đóng pool. Hãy ưu tiên shutdown có trật tự, rồi chỉ dùng shutdownNow khi hết thời gian chờ hoặc chính sách ứng dụng yêu cầu dừng khẩn cấp.

## 10. Interruption: tác vụ cần hợp tác để dừng

Executor thường yêu cầu dừng worker bằng interrupt. Tác vụ phải có cách phản hồi tín hiệu đó.

Với tác vụ đang chờ một thao tác có thể ném `InterruptedException`:

~~~java
Runnable task = new Runnable() {
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
                Thread.sleep(100);
            }
        } catch (InterruptedException e) {
            // Sleep đã nhận interrupt và xóa trạng thái interrupt.
            Thread.currentThread().interrupt();
            // Dọn dẹp tài nguyên cần thiết rồi kết thúc.
        }
    }
};
~~~

Nếu không có thao tác blocking, tác vụ có thể kiểm tra định kỳ:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    doOneUnitOfWork();
}
~~~

Tác vụ nên chia công việc thành các bước có thể kết thúc, kiểm tra tín hiệu dừng ở ranh giới hợp lý và giải phóng tài nguyên trong `finally`.

### Không nuốt InterruptedException

Đoạn sau là lỗi thiết kế:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    // Bỏ qua hoàn toàn.
}
~~~

Khi bắt `InterruptedException`, trạng thái interrupt thường đã được xóa. Nếu không thể truyền ngoại lệ ra ngoài, hãy khôi phục tín hiệu:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Trong một số API cấp cao, có thể xử lý cleanup rồi trả về; điều quan trọng là không âm thầm bỏ mất tín hiệu dừng. Nếu phương thức có thể khai báo `throws InterruptedException`, truyền ngoại lệ lên tầng gọi thường là lựa chọn rõ ràng.

### Future.cancel(true) cũng chỉ là yêu cầu interrupt

`future.cancel(true)` yêu cầu hủy và cho phép interrupt nếu tác vụ đang chạy. Nó không thể bảo đảm dừng một tác vụ không hợp tác. Với `cancel(false)`, không yêu cầu interrupt luồng đang chạy; tác vụ có thể vẫn tiếp tục cho đến khi tự kết thúc.

Sau khi hủy, `Future.get()` có thể ném `CancellationException`. Không giả định `cancel(true)` đồng nghĩa mọi side effect của tác vụ đã được rollback.

## 11. Mẫu đóng ExecutorService an toàn

Một helper phổ biến là yêu cầu shutdown bình thường, chờ trong một khoảng thời gian, sau đó mới yêu cầu shutdownNow:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {

    private ExecutorShutdown() {
    }

    public static void shutdownAndAwaitTermination(
            ExecutorService pool) {

        pool.shutdown();

        try {
            if (!pool.awaitTermination(60, TimeUnit.SECONDS)) {
                pool.shutdownNow();

                if (!pool.awaitTermination(60, TimeUnit.SECONDS)) {
                    System.err.println("Executor chưa kết thúc");
                }
            }
        } catch (InterruptedException e) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Mẫu này có các bước:

1. `shutdown()` để ngừng nhận việc mới và cho tác vụ đã nhận cơ hội hoàn tất.
2. `awaitTermination` chờ trong thời hạn đầu tiên.
3. Nếu chưa xong, `shutdownNow()` yêu cầu interrupt và loại tác vụ đang chờ.
4. Chờ thêm một lần để xác định executor đã kết thúc chưa.
5. Nếu luồng quản lý bị interrupt, yêu cầu dừng ngay và khôi phục trạng thái interrupt.

Nếu sau lần chờ thứ hai vẫn chưa kết thúc, ứng dụng cần ghi nhận tình trạng đó và quyết định cách xử lý tiếp. Không nên tuyên bố pool đã dừng khi `awaitTermination` trả `false`.

### Dùng helper trong finally

~~~java
ExecutorService executor = Executors.newFixedThreadPool(3);

try {
    executor.submit(new Runnable() {
        public void run() {
            performWork();
        }
    });
} finally {
    ExecutorShutdown.shutdownAndAwaitTermination(executor);
}
~~~

`finally` giúp đường thoát bình thường và đường thoát do exception đều đi qua bước đóng executor. Nếu executor do container hoặc một thành phần khác sở hữu, thành phần mượn nó không được tự đóng; helper phải được gọi ở nơi thực sự sở hữu vòng đời.

## 12. Ví dụ hoàn chỉnh: submit, lấy kết quả và đóng pool

Ví dụ sau có thể biên dịch với cú pháp Java 5. Nó gửi một `Callable`, nhận kết quả qua `Future` và đóng executor trong `finally`:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ExecutorLifecycleDemo {

    private static String buildReport() {
        return "Báo cáo đã sẵn sàng";
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<String> report = executor.submit(
                new Callable<String>() {
                    public String call() {
                        return buildReport();
                    }
                }
            );

            try {
                System.out.println(report.get());
            } catch (InterruptedException e) {
                report.cancel(true);
                Thread.currentThread().interrupt();
            } catch (ExecutionException e) {
                System.err.println(
                    "Không tạo được báo cáo: " + e.getCause()
                );
            }
        } finally {
            ExecutorShutdown.shutdownAndAwaitTermination(executor);
        }
    }
}
~~~

Trong ví dụ:

- `submit` trả `Future<String>`.
- `get` chờ kết quả và có thể báo interruption hoặc lỗi của tác vụ.
- Khi luồng main bị interrupt trong lúc chờ, nó yêu cầu hủy tác vụ và khôi phục trạng thái interrupt.
- Khối `finally` đóng executor dù luồng xử lý thành công hay gặp exception.
- Helper dùng shutdown có trật tự trước và chỉ yêu cầu dừng ngay khi cần.

Nếu ứng dụng cần tiếp tục phục vụ request sau mỗi tác vụ, không tạo và đóng pool trong từng request. Hãy để thành phần có vòng đời dài hơn sở hữu pool và đóng nó khi thành phần đó dừng.

## 13. Cấu hình ThreadPoolExecutor khi cần kiểm soát tài nguyên

`Executors` factory phù hợp cho nhu cầu phổ biến. Khi cần giới hạn hàng đợi, số worker và chính sách từ chối, có thể cấu hình `ThreadPoolExecutor` trực tiếp.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,                          // corePoolSize
    4,                          // maximumPoolSize
    60L,                        // keepAliveTime
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100)
);
~~~

Các tham số chính:

| Thành phần | Ý nghĩa |
|---|---|
| `corePoolSize` | Số worker lõi mà pool duy trì theo chính sách của executor |
| `maximumPoolSize` | Giới hạn số worker tối đa |
| `keepAliveTime` | Thời gian worker vượt quá core có thể rảnh trước khi bị loại |
| `TimeUnit` | Đơn vị của keep-alive |
| `BlockingQueue<Runnable>` | Hàng đợi giữ các tác vụ chờ |
| `ThreadFactory` | Tạo thread mới cho pool |
| `RejectedExecutionHandler` | Quyết định xử lý khi không thể nhận tác vụ mới |

Với hàng đợi có giới hạn như `ArrayBlockingQueue<Runnable>(100)`, pool có khả năng tạo thêm worker vượt `corePoolSize` khi hàng đợi đầy, cho đến `maximumPoolSize`. Nếu hàng đợi đầy và đã đạt số worker tối đa, chính sách từ chối sẽ được áp dụng.

### Hiểu thứ tự nhận việc của ThreadPoolExecutor

Với cấu hình thông thường, quy trình khái quát là:

1. Nếu số worker đang chạy nhỏ hơn `corePoolSize`, executor có thể tạo worker mới cho tác vụ.
2. Nếu đã đạt core, executor thử đưa tác vụ vào hàng đợi.
3. Nếu hàng đợi không nhận thêm được, executor thử tạo worker đến `maximumPoolSize`.
4. Nếu không thể thêm worker, tác vụ bị từ chối theo `RejectedExecutionHandler`.

Vì vậy, `maximumPoolSize` không phải lúc nào cũng được sử dụng ngay khi có tác vụ mới. Hàng đợi và thứ tự tiếp nhận quyết định thời điểm pool tăng worker.

### Chọn hàng đợi có giới hạn

Một hàng đợi có giới hạn giúp hệ thống có một điểm kiểm soát backlog. Khi tải vượt khả năng xử lý, ứng dụng phải có chính sách rõ ràng: từ chối, chạy ở caller, ghi nhận để retry hoặc điều tiết tốc độ gửi việc.

Không chọn dung lượng queue tùy tiện. Queue quá lớn làm độ trễ tăng và giữ nhiều đối tượng trong bộ nhớ; queue quá nhỏ có thể gây từ chối thường xuyên. Hãy chọn dựa trên thời gian xử lý, tốc độ đến, giới hạn bộ nhớ và yêu cầu độ trễ.

## 14. Chính sách từ chối tác vụ

Khi pool đã shutdown hoặc không thể nhận thêm việc do giới hạn worker và hàng đợi, executor áp dụng `RejectedExecutionHandler`.

Các chính sách chuẩn thường gặp:

| Chính sách | Hành vi | Lưu ý |
|---|---|---|
| `AbortPolicy` | Ném `RejectedExecutionException` | Mặc định; caller có thể xử lý từ chối rõ ràng |
| `CallerRunsPolicy` | Chạy tác vụ trong luồng gọi nếu executor chưa shutdown | Tạo backpressure tự nhiên nhưng làm chậm caller |
| `DiscardPolicy` | Bỏ tác vụ bị từ chối | Chỉ phù hợp khi mất tác vụ là chấp nhận được |
| `DiscardOldestPolicy` | Loại tác vụ đầu hàng đợi rồi thử gửi tác vụ mới | Có thể làm mất việc cũ; phải đánh giá kỹ |

Ví dụ cấu hình caller-runs:

~~~java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(50),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

`CallerRunsPolicy` có thể làm tốc độ producer giảm vì chính luồng gửi phải thực hiện tác vụ. Tuy nhiên, khi executor đã shutdown, handler này không chạy tác vụ trong caller; tác vụ bị bỏ theo hợp đồng của chính sách.

Với công việc không được phép mất, tránh dùng `DiscardPolicy` hoặc `DiscardOldestPolicy` nếu không có cơ chế lưu nhận, báo lỗi và retry tương ứng. Chính sách từ chối là một phần của hợp đồng độ tin cậy, không chỉ là tham số tối ưu hiệu năng.

## 15. ThreadFactory: đặt tên và kiểm soát worker

Có thể cung cấp `ThreadFactory` để đặt tên luồng, thiết lập daemon hoặc gắn các thuộc tính cần thiết:

~~~java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);
    private final String prefix;

    NamedThreadFactory(String prefix) {
        this.prefix = prefix;
    }

    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
            task,
            prefix + "-" + sequence.getAndIncrement()
        );
        return thread;
    }
}
~~~

Dùng trong pool:

~~~java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(50),
    new NamedThreadFactory("report-worker"),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Tên luồng có ích khi đọc thread dump, log và chẩn đoán tác vụ bị treo. Không nên tùy tiện đặt tất cả worker thành daemon chỉ để JVM thoát nhanh: daemon thread có thể bị kết thúc khi JVM kết thúc mà không hoàn tất công việc hoặc cleanup. Với tác vụ cần hoàn tất, hãy đóng executor đúng vòng đời.

## 16. Deadlock và starvation khi gửi tác vụ lồng nhau

Một lỗi khó phát hiện là tác vụ đang chạy trong pool lại gửi một tác vụ khác vào cùng pool rồi chờ `Future.get()`.

Ví dụ với pool chỉ có một worker:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> outer = executor.submit(new Callable<Integer>() {
    public Integer call() throws Exception {
        Future<Integer> inner = executor.submit(new Callable<Integer>() {
            public Integer call() {
                return Integer.valueOf(42);
            }
        });

        return inner.get();
    }
});
~~~

Worker duy nhất đang chạy `outer`. Nó gửi `inner` vào cùng executor rồi chờ `inner.get()`. Nhưng `inner` phải chờ worker rảnh mới được chạy, trong khi worker không rảnh vì đang chờ `inner`. Đây là starvation/deadlock do phụ thuộc tài nguyên trong cùng pool.

Cách tránh:

- Không chờ đồng bộ một tác vụ khác cần cùng pool khi pool không đủ worker.
- Chia các giai đoạn phụ thuộc thành pipeline không chặn, hoặc dùng executor riêng với giới hạn tài nguyên được tính toán rõ.
- Nếu có thể, thực hiện công việc con trực tiếp trong tác vụ cha thay vì gửi lại rồi chờ.
- Thiết kế giới hạn pool và queue dựa trên đồ thị phụ thuộc tác vụ, không chỉ dựa trên số CPU.

Tăng số worker có thể che lỗi trong một số tải thử nghiệm, nhưng không phải lời giải tổng quát nếu chuỗi tác vụ lồng nhau không có giới hạn.

## 17. Nguyên tắc thiết kế vòng đời

### Một thành phần nên có một chủ sở hữu pool rõ ràng

Nếu một service tạo pool khi khởi tạo, service đó phải đóng pool khi dừng. Những phương thức xử lý request chỉ dùng pool để gửi việc, không tự shutdown sau mỗi request.

### Không tạo pool cho từng tác vụ nhỏ

Tạo và hủy worker liên tục có overhead và làm việc kiểm soát tài nguyên khó hơn. Reuse executor có vòng đời phù hợp với thành phần sử dụng.

### Luôn có giới hạn chờ khi đóng

`awaitTermination` với timeout giúp ứng dụng có thể chuyển từ graceful shutdown sang chính sách dừng khẩn cấp. Không chờ vô hạn nếu tiến trình cần có thời hạn dừng rõ ràng.

### Ghi nhận tác vụ bị từ chối hoặc chưa bắt đầu

Nếu tác vụ quan trọng, phải có cách quan sát `RejectedExecutionException`, kết quả hủy và danh sách trả về từ `shutdownNow`. Không xem việc gọi `shutdownNow` là đã xử lý xong mọi công việc còn trong hàng đợi.

### Không dùng cơ chế dừng luồng cưỡng bức

Thiết kế hiện hành dựa trên shutdown hợp tác, interruption, khóa và các abstraction trong `java.util.concurrent`. Không dùng cơ chế cưỡng bức kết thúc thread để thay cho vòng đời executor có kiểm soát.

## 18. Bài tập tự kiểm tra

### Bài 1 — Phân biệt shutdown và terminated

Sau khi gọi `executor.shutdown()`, `executor.isShutdown()` trả `true` nhưng `executor.isTerminated()` trả `false`. Điều đó có mâu thuẫn không?

**Đáp án:** Không. `shutdown()` chỉ ngừng nhận tác vụ mới; các tác vụ đã nhận có thể vẫn đang chạy hoặc chờ. Chỉ khi tất cả đã hoàn tất executor mới terminated.

### Bài 2 — Future.get có làm tác vụ chạy không?

Một chương trình gọi `Future<String> f = executor.submit(task);` rồi ngay lập tức gọi `f.get()`. Điều gì xảy ra?

**Đáp án:** `get()` chờ kết quả nếu tác vụ chưa hoàn tất. Tác vụ vẫn do executor thực thi; caller bị chặn cho đến khi có kết quả, bị interrupt, bị hủy hoặc tác vụ thất bại. Gọi `get()` ngay sau từng lần submit có thể làm caller mất lợi ích xử lý song song.

### Bài 3 — Timeout có tự hủy tác vụ?

`future.get(1, TimeUnit.SECONDS)` ném `TimeoutException`. Tác vụ có chắc đã dừng không?

**Đáp án:** Không. Timeout chỉ giới hạn thời gian chờ của lời gọi `get`. Nếu muốn yêu cầu hủy, caller phải gọi `future.cancel(true)` và tác vụ phải hợp tác với interruption.

### Bài 4 — Tác vụ chưa bắt đầu khi shutdownNow

`shutdownNow()` trả về một `List<Runnable>`. Có thể giả định mỗi phần tử chính là đối tượng `Runnable` ban đầu đã truyền vào `submit` không?

**Đáp án:** Không. `submit` thường bọc tác vụ trong một đối tượng như `FutureTask`. Danh sách trả về chứa các tác vụ chờ chưa bắt đầu theo biểu diễn executor giữ trong queue; không đảm bảo chính là đối tượng ban đầu.

### Bài 5 — Chọn factory

Một service có bốn worker xử lý tác vụ ngắn, tải ổn định, không cần thứ tự tuần tự. Factory nào là lựa chọn khởi đầu hợp lý? Nếu backlog có thể tăng không giới hạn thì cần xem xét gì?

**Đáp án:** `newFixedThreadPool(4)` là lựa chọn đơn giản để bắt đầu. Nhưng factory này dùng hàng đợi không giới hạn; nếu tốc độ gửi vượt tốc độ xử lý, cần cấu hình `ThreadPoolExecutor` với queue có giới hạn và chính sách từ chối phù hợp.

### Bài 6 — Khôi phục interruption

Một phương thức `Runnable.run()` gọi `Thread.sleep(1000)` và bắt `InterruptedException`. Nếu không truyền ngoại lệ ra ngoài, nên làm gì khi nhận interrupt?

**Đáp án:** Dọn dẹp cần thiết, khôi phục trạng thái bằng `Thread.currentThread().interrupt()` nếu không tiếp tục xử lý interrupt, rồi kết thúc hoặc trả quyền điều khiển cho tầng có trách nhiệm. Không nuốt tín hiệu.

### Bài 7 — Deadlock trong pool một worker

Một tác vụ chạy trong `newSingleThreadExecutor()` gửi tác vụ con vào cùng executor rồi gọi `get()` trên Future của tác vụ con. Vì sao có thể treo mãi?

**Đáp án:** Worker duy nhất đang bị tác vụ cha chiếm giữ và chờ kết quả; tác vụ con nằm trong queue nhưng không có worker rảnh để chạy. Tránh chờ tác vụ phụ thuộc vào cùng tài nguyên pool.

## 19. Ghi nhớ khi áp dụng trong Java hiện đại

`ExecutorService` tách việc **gửi công việc** khỏi việc **quản lý luồng**, đồng thời cung cấp `Future` để theo dõi kết quả và các API để quản lý vòng đời. `shutdown()` ngừng nhận việc mới nhưng cho tác vụ đã nhận cơ hội hoàn tất; `awaitTermination()` chờ có giới hạn; `shutdownNow()` yêu cầu interrupt và trả về tác vụ chưa bắt đầu nhưng không bảo đảm cưỡng bức kết thúc mọi worker.

Hãy xác định rõ ai sở hữu executor, luôn đóng pool ở đúng ranh giới vòng đời, xử lý `InterruptedException` có trách nhiệm và đặt giới hạn backlog khi tải có thể tăng. Dùng `ThreadPoolExecutor` cùng queue và rejection policy khi cần kiểm soát tài nguyên; dùng `Future` để nhận kết quả/lỗi và tránh chờ lồng nhau gây starvation. Đây là các nguyên tắc của Executor Framework từ Java 5 vẫn còn nguyên giá trị trong Java hiện đại.
