# Nguy cơ cạn luồng do tác vụ phụ thuộc lẫn nhau

## 1. Vì sao task có thể làm cạn thread pool?

`ThreadPoolExecutor` giúp tái sử dụng worker thread và giới hạn mức song song. Nhưng một pool hữu hạn có thể rơi vào trạng thái không còn worker rảnh để chạy task mới, dù các task đang chờ vẫn cần chính pool đó để hoàn thành.

Một tình huống điển hình:

1. Worker đang chạy task cha.
2. Task cha gửi một task con vào cùng executor.
3. Task cha gọi `Future.get()` hoặc `join()` để chờ task con.
4. Task con nằm trong queue vì mọi worker đều đang bị task cha chiếm giữ.
5. Không worker nào rảnh để chạy task con; task cha cũng không thể hoàn thành nếu task con chưa chạy.

Đây là dạng **thread-starvation deadlock**: các task đang chạy giữ hết năng lực thực thi cần thiết để những task phụ thuộc được chạy. Nó thường xuất hiện khi code submit task lồng nhau rồi chặn chờ kết quả trên cùng một pool có số worker giới hạn.

Ngoài nested submit, thread pool còn có thể cạn worker vì tất cả worker cùng chờ I/O, chờ lock, chờ semaphore hoặc chờ một dịch vụ bên ngoài. Nếu các tài nguyên mà chúng chờ phụ thuộc vào task khác cần chính pool đó, hệ thống có thể ngừng tiến triển.

Bài học này thuộc chương **ThreadPoolExecutor** của module `JAVA_VERSION_JAVA5`. Các nguyên tắc vẫn áp dụng trong Java hiện đại, kể cả khi dùng `CompletableFuture`, virtual threads hoặc các API executor mới.

Sau bài học, bạn có thể:

- Phân biệt thread starvation, thread-starvation deadlock và deadlock do khóa.
- Nhận diện vòng phụ thuộc task cha–con trong cùng executor.
- Giải thích tại sao tăng queue capacity hoặc đổi sang unbounded queue không tự giải quyết cạn worker.
- Viết code bất đồng bộ không chặn worker để đợi task con.
- Chọn cách tách executor, giới hạn tài nguyên và xử lý timeout/cancellation.
- Đọc thread dump và metrics để tìm worker bị chặn.
- Đánh giá giới hạn của virtual threads và rejection policies.

## 2. Thread-starvation deadlock hình thành như thế nào?

Giả sử một executor có một worker:

```java
ExecutorService pool = Executors.newSingleThreadExecutor();

Future<String> parent = pool.submit(() -> {
    Future<String> child = pool.submit(() -> "child result");
    return child.get();
});
```

Worker duy nhất bắt đầu chạy task cha. Task cha submit task con; task con được đưa vào queue. Sau đó task cha gọi `get()` và chặn worker. Worker đang bị chiếm giữ nên không thể lấy task con khỏi queue.

Sơ đồ:

```mermaid
flowchart TD
    A["Worker duy nhất chạy Parent"] --> B["Parent submit Child"]
    B --> C["Child nằm trong queue"]
    C --> D["Parent gọi Future.get() và chờ"]
    D --> E["Worker vẫn bị Parent chiếm"]
    E --> F["Child không có worker để chạy"]
    F --> D
```

Không có bước nào trong vòng này tự giải phóng worker. Parent chờ Child; Child chờ worker; worker đang bị Parent giữ.

### 2.1. Ví dụ hoàn chỉnh có timeout để quan sát

Lưu trong `StarvationDemo.java`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class StarvationDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<String> parent = pool.submit(() -> {
                System.out.println("Parent started");

                Future<String> child = pool.submit(() -> {
                    System.out.println("Child started");
                    return "child result";
                });

                System.out.println("Parent waits for child");
                return child.get();
            });

            try {
                System.out.println(parent.get(500, TimeUnit.MILLISECONDS));
            } catch (TimeoutException timeout) {
                System.out.println("Parent did not finish in time");
            }
        } catch (Exception failure) {
            throw new RuntimeException(failure);
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Đầu ra điển hình:

```text
Parent started
Parent waits for child
Parent did not finish in time
```

Dòng `Child started` không xuất hiện vì worker duy nhất đang chờ trong task cha. `shutdownNow()` trong `finally` được dùng để kết thúc ví dụ; nó gửi interrupt tới worker đang chạy và trả task chưa bắt đầu. Đây là demo có chủ đích tạo starvation, không phải mẫu triển khai production.

**Lưu ý:** `parent.get(500, ...)` chỉ giới hạn thời gian main thread chờ. Timeout ở caller không tự hủy parent hoặc child. Ví dụ gọi `shutdownNow()` để dọn executor; ứng dụng thật phải có chính sách cancellation riêng.

### 2.2. Nhiều worker vẫn có thể cạn theo cùng cách

Với pool có N worker, nếu N task cha cùng chiếm hết N worker rồi mỗi task cha submit task con và chờ, tất cả task con đều nằm trong queue. Không còn worker nào rảnh để chạy chúng.

```text
Pool có 4 worker:

Worker 1: Parent A -> chờ Child A
Worker 2: Parent B -> chờ Child B
Worker 3: Parent C -> chờ Child C
Worker 4: Parent D -> chờ Child D

Queue: Child A, Child B, Child C, Child D
Worker rảnh: 0
```

Không cần đúng một worker mới xảy ra lỗi. Chỉ cần tất cả worker có thể thực thi đều bị chiếm bởi những task đang chờ công việc khác trong cùng năng lực pool.

## 3. Phân biệt starvation, deadlock và queue backlog

Ba hiện tượng có liên quan nhưng không đồng nghĩa.

| Hiện tượng | Mô tả | Dấu hiệu thường gặp |
| --- | --- | --- |
| Queue backlog | Task đến nhanh hơn khả năng xử lý, queue tăng | Worker vẫn làm việc, completed count vẫn tăng |
| Thread starvation | Không còn worker sẵn sàng cho một nhóm task cần chạy | Queue tăng hoặc task chờ lâu, worker bị chiếm bởi tác vụ block |
| Thread-starvation deadlock | Task giữ worker chờ task khác cần chính pool đó | Worker có thể đều chờ Future/lock; queue có task phụ thuộc nhưng không tiến triển |
| Lock deadlock | Các thread giữ khóa và chờ khóa theo chu trình | Thread dump cho thấy chu trình monitor/ownable synchronizer |
| Resource exhaustion | Cạn connection, permit, file descriptor hoặc tài nguyên khác | Worker chờ tài nguyên downstream dù pool còn worker |

Một pool có thể bị starvation mà không có chu trình khóa cổ điển. Ví dụ, tất cả worker đang chờ Future của task con trong queue. Đây là một deadlock về năng lực thực thi, dù không có hai monitor khóa chéo.

Ngược lại, queue backlog không nhất thiết là deadlock: nếu worker vẫn hoàn thành task và tốc độ xử lý đủ để giảm queue khi tải giảm, hệ thống vẫn tiến triển.

## 4. Các mẫu phụ thuộc dễ gây cạn worker

### 4.1. Submit task con rồi chờ Future trong cùng pool

Mẫu rủi ro:

```java
Result parentTask() throws Exception {
    Future<Result> child = executor.submit(this::childTask);
    return child.get(); // Worker hiện tại bị block.
}
```

Nếu mọi worker đều chạy `parentTask()`, không còn worker thực thi `childTask()`.

### 4.2. Dùng CompletableFuture nhưng gọi join bên trong worker

`CompletableFuture` không tự loại bỏ starvation nếu code vẫn chặn:

```java
CompletableFuture<Result> parent =
        CompletableFuture.supplyAsync(this::load, executor)
                .thenApply(data -> {
                    CompletableFuture<Result> child =
                            CompletableFuture.supplyAsync(
                                    () -> enrich(data), executor);

                    return child.join(); // Vẫn chặn worker.
                });
```

Việc đổi `Future.get()` thành `CompletableFuture.join()` không thay đổi bản chất: worker đang thực thi continuation bị giữ lại trong lúc chờ task con được chạy.

### 4.3. Chờ một task được submit từ callback

Một callback chạy trên pool có thể submit một tác vụ tiếp theo rồi chờ nó. Tình huống này dễ bị bỏ sót vì lệnh submit và lệnh chờ nằm ở hai lớp khác nhau. Khi review, hãy theo dõi **thread thực thi callback**, không chỉ nhìn chữ ký API.

### 4.4. Worker chờ tài nguyên mà task khác phải giải phóng

Ví dụ worker lấy hết permit của một semaphore, rồi mỗi worker chờ task giải phóng permit. Nếu task giải phóng cũng cần chạy trong cùng pool, pool có thể không tiến triển.

Tương tự, worker có thể giữ connection hoặc lock trong khi chờ một task khác cần đúng tài nguyên đó. Khi thiết kế, phải xét cả **năng lực worker** lẫn **tài nguyên downstream**.

### 4.5. Gọi đồng bộ ngược vào cùng executor

Một task trong pool gọi service nội bộ; service đó submit task vào cùng executor và đợi kết quả. Sự phụ thuộc không nằm trong cùng một method nhưng vẫn tạo cùng vòng chờ. Đây là lỗi kiến trúc thường xuất hiện khi nhiều tầng service tự quản lý async mà không thống nhất mô hình executor.

## 5. Vì sao đổi loại queue không tự giải quyết vấn đề?

Hành vi queue của `ThreadPoolExecutor` ảnh hưởng thời điểm mở worker, nhưng không tự phá được quan hệ phụ thuộc.

| Queue | Hành vi liên quan | Giới hạn |
| --- | --- | --- |
| Unbounded queue | Task con thường được enqueue sau khi đạt core size | Nếu mọi core worker đang block, task con vẫn chờ vô hạn; maximumPoolSize thường không được dùng |
| Bounded queue | Khi queue đầy, executor có thể mở worker vượt core đến maximum | Task con có thể đã được enqueue trước khi queue đầy; nếu maximum worker cũng bị chiếm, vẫn starvation |
| `SynchronousQueue` | Không giữ task chờ; nếu không có worker nhận, executor thử tạo worker đến maximum | Khi đạt maximum, task bị reject; tăng worker không giải quyết mọi dependency cycle |
| Queue ngoài executor | Có thể tách admission và thực thi | Cần consumer độc lập, durability và chính sách retry |

Một unbounded queue có thể khiến pool không mở rộng vượt core vì `offer()` vẫn thành công. Bounded queue và `SynchronousQueue` có thể thúc đẩy việc tạo worker mới sớm hơn, nhưng **tăng worker chỉ trì hoãn hoặc giảm xác suất starvation** nếu workload vẫn có thể chiếm hết worker và chờ task khác.

Nếu dependency cycle không được giải quyết, một pool lớn hơn vẫn có thể cạn. Ví dụ mỗi task cha lại tạo hai task con và chờ cả hai; số worker hữu hạn vẫn có thể bị chiếm hết ở một tầng đệ quy.

## 6. Giải pháp ưu tiên: nối pipeline bất đồng bộ thay vì chặn chờ

Nếu một bước xử lý phụ thuộc vào kết quả bước khác, hãy biểu diễn dependency trong pipeline. Không giữ worker chỉ để đợi một task con được schedule.

### 6.1. Dùng thenCompose thay cho join bên trong continuation

Mẫu nên tránh:

```java
CompletableFuture<Data> loaded =
        CompletableFuture.supplyAsync(this::load, executor);

CompletableFuture<Result> result = loaded.thenApply(data -> {
    return CompletableFuture
            .supplyAsync(() -> enrich(data), executor)
            .join(); // Chặn worker.
});
```

Mẫu composition:

```java
CompletableFuture<Data> loaded =
        CompletableFuture.supplyAsync(this::load, ioExecutor);

CompletableFuture<Result> result =
        loaded.thenCompose(data ->
                CompletableFuture.supplyAsync(
                        () -> enrich(data), ioExecutor));
```

`thenCompose` nối một stage trả về CompletionStage vào pipeline bên ngoài. Worker hoàn tất stage hiện tại rồi được trả về executor; pipeline chỉ đánh dấu kết quả hoàn tất khi stage tiếp theo hoàn thành. Không cần giữ một worker block chờ task con.

### 6.2. Phân biệt thenApply và thenApplyAsync

- `thenApply(fn)` chạy continuation theo quy tắc completion của stage trước; nó có thể chạy trên thread hoàn thành stage trước.
- `thenApplyAsync(fn, executor)` schedule continuation bất đồng bộ trên executor được chỉ định.
- `thenCompose(fn)` làm phẳng stage lồng nhau, tránh kết quả kiểu `CompletableFuture<CompletableFuture<T>>`.
- `thenComposeAsync(fn, executor)` schedule hàm tạo stage tiếp theo trên executor chỉ định.

Chọn executor rõ ràng cho tác vụ CPU-bound hoặc blocking. Không dùng mặc định common pool cho mọi workload mà không hiểu đặc điểm và giới hạn của nó.

### 6.3. Ví dụ pipeline tách I/O và CPU

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

final class OrderPipeline {
    private final ExecutorService ioExecutor;
    private final ExecutorService cpuExecutor;

    OrderPipeline(
            ExecutorService ioExecutor,
            ExecutorService cpuExecutor) {
        this.ioExecutor = ioExecutor;
        this.cpuExecutor = cpuExecutor;
    }

    CompletableFuture<String> process(String orderId) {
        return CompletableFuture
                .supplyAsync(() -> loadOrder(orderId), ioExecutor)
                .thenCompose(order ->
                        CompletableFuture.supplyAsync(
                                () -> loadCustomer(order.customerId()),
                                ioExecutor)
                                .thenApplyAsync(
                                        customer -> render(order, customer),
                                        cpuExecutor));
    }

    private Order loadOrder(String id) {
        return new Order(id, "customer-1");
    }

    private Customer loadCustomer(String id) {
        return new Customer(id);
    }

    private String render(Order order, Customer customer) {
        return order.id() + ":" + customer.id();
    }

    record Order(String id, String customerId) {}
    record Customer(String id) {}
}
```

Trong ví dụ, mỗi stage trả kết quả hoặc nối stage tiếp theo. Không có worker nào gọi `get()` hoặc `join()` để chờ task con. I/O và CPU có executor riêng để một nhóm tác vụ không dễ chiếm hết năng lực của nhóm còn lại.

Đây là khung minh họa; ứng dụng sở hữu hai executor phải shutdown chúng đúng lifecycle. Nếu `loadOrder` hoặc `loadCustomer` gọi API từ xa, vẫn cần timeout và giới hạn concurrency downstream.

## 7. Tách executor theo loại công việc và miền phụ thuộc

Một cách khắc phục khác là không dùng chung một pool cho mọi loại task.

Ví dụ:

- `cpuExecutor` cho tính toán CPU-bound.
- `ioExecutor` cho tác vụ blocking I/O.
- `databaseExecutor` cho công việc phụ thuộc database, với giới hạn phù hợp connection pool.
- `scheduler` cho tác vụ định thời, tránh để một task blocking lâu chiếm scheduler thread.

Tách pool tạo ranh giới năng lực thực thi. Nếu task I/O block lâu, nó không chiếm hết worker dành cho tính toán CPU. Tuy nhiên, nếu các pool gọi lẫn nhau rồi block chờ theo chu trình, starvation vẫn có thể xảy ra.

### 7.1. Cấu hình pool cần giới hạn

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService cpuExecutor =
        Executors.newFixedThreadPool(
                Runtime.getRuntime().availableProcessors());

ExecutorService ioExecutor =
        new ThreadPoolExecutor(
                8,
                32,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(200),
                new ThreadPoolExecutor.AbortPolicy());
```

Các con số chỉ là ví dụ. Số worker CPU thường gắn với năng lực CPU; pool I/O cần cân nhắc latency, giới hạn kết nối và số request downstream. Đừng chọn số lượng chỉ theo số thread mà máy có thể tạo.

### 7.2. Tránh chu trình giữa các executor

Tách executor không có ích nếu:

- Task ở pool A block chờ task ở pool B.
- Task ở pool B lại block chờ task ở pool A.
- Tất cả worker ở hai pool bị giữ bởi các task đang chờ chéo.

Vẫn cần vẽ đồ thị phụ thuộc và loại bỏ chu trình chờ. Composition bất đồng bộ thường giải quyết vấn đề tốt hơn việc chỉ tăng số pool.

## 8. Khi phải chờ đồng bộ: giới hạn và bảo vệ điểm chờ

Một số API hoặc thư viện legacy chỉ cung cấp kết quả đồng bộ. Nếu bắt buộc phải block, cần bảo đảm pool có năng lực thực thi độc lập cho phần công việc được chờ.

Các nguyên tắc:

1. Không block worker để chờ task con cần cùng pool nếu số worker có thể bị chiếm hết.
2. Đặt timeout cho thao tác chờ, nhưng nhớ timeout không tự hủy task.
3. Giới hạn số task cha đồng thời để không chiếm toàn bộ worker.
4. Tách executor cho task con nếu dependency và lifecycle cho phép.
5. Không giữ lock, semaphore permit hoặc connection khi chờ task khác có thể cần tài nguyên đó.
6. Xác định cancellation và cleanup khi timeout.
7. Theo dõi task nào đang chờ và task nào cần được chạy để giải phóng chờ.

Timeout giúp hệ thống thoát khỏi trạng thái chờ vô hạn nếu caller phản ứng đúng; nó không tự giải quyết dependency cycle. Nếu timeout xong task cha tiếp tục block ở nơi khác, hoặc task con vẫn chạy và chiếm tài nguyên, vấn đề vẫn còn.

### 8.1. CallerRunsPolicy có phải cách chữa?

`CallerRunsPolicy` có thể khiến task bị reject chạy ngay trong thread submit. Trong một số trường hợp nested submission, điều này giúp task con được thực thi bởi chính worker đang chờ thay vì nằm trong queue.

Nhưng không nên coi đây là giải pháp tổng quát:

- Caller có thể đang giữ lock mà task con cần.
- Task con có thể submit tiếp task khác và tiếp tục block.
- CallerRuns có thể làm đệ quy sâu hoặc kéo dài latency của request thread.
- Khi executor shutdown, policy chuẩn không chạy task bị reject.
- Nó thay đổi thread thực thi task và có thể phá giả định thread affinity.

Chỉ dùng CallerRuns khi đã chứng minh việc chạy task trong caller là an toàn và phù hợp với contract.

## 9. Blocking I/O và giới hạn tài nguyên downstream

Không có nested task, pool vẫn có thể cạn nếu mọi worker cùng chờ một hệ thống bên ngoài.

Ví dụ:

- 32 worker cùng chờ HTTP response nhưng upstream bị treo.
- Tất cả worker giữ connection database trong khi query chờ khóa.
- Worker giữ semaphore permit rồi chờ một tác vụ khác cần permit.
- Một dịch vụ phụ thuộc bị chậm khiến thời gian giữ worker tăng mạnh.

Các biện pháp:

- Đặt connect timeout, request timeout và deadline tổng thể.
- Dùng connection pool có giới hạn phù hợp.
- Giới hạn concurrency tới downstream bằng semaphore hoặc bulkhead.
- Tách pool theo miền tài nguyên để một dependency chậm không chiếm hết worker của hệ thống.
- Dùng circuit breaker/admission control nếu phù hợp với kiến trúc.
- Giải phóng connection, permit và lock càng sớm càng tốt.

**Tăng thread count không tạo thêm connection database hoặc năng lực xử lý cho dịch vụ bên ngoài.** Nếu downstream chỉ cho phép 20 request đồng thời, tăng lên 500 worker có thể làm tranh chấp và backlog nặng hơn.

## 10. Virtual threads: giảm chi phí thread blocking, không xóa dependency deadlock

Java 21 đưa virtual threads thành tính năng chính thức. Với workload nhiều thao tác blocking I/O, virtual thread-per-task có thể giảm nhu cầu giữ một số lượng lớn platform worker.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {

    Future<String> future = executor.submit(() -> callRemoteService());
    String response = future.get();
}
```

Virtual thread có thể block mà không chiếm một platform thread theo cách của platform-thread pool trong nhiều thao tác blocking được hỗ trợ. Tuy nhiên, chúng **không** giải quyết mọi dạng cạn tài nguyên:

- Database connection vẫn có giới hạn.
- API downstream vẫn có quota và latency.
- Lock hoặc semaphore vẫn có thể tạo dependency cycle.
- Một task có thể chờ vô hạn nếu dependency không phản hồi.
- Tạo quá nhiều task vẫn tiêu thụ heap, socket, buffer và tài nguyên khác.

### 10.1. Nested submit trên virtual-thread-per-task executor

Nếu mỗi task có virtual thread riêng, parent block chờ child không nhất thiết làm cạn một nhóm worker platform cố định. Nhưng parent vẫn giữ stack, object và có thể giữ lock/connection/permit trong lúc chờ. Nếu child cần một tài nguyên mà parent đang giữ, vẫn có deadlock tài nguyên.

Virtual threads làm chi phí chờ thấp hơn trong nhiều trường hợp; chúng không làm cho dependency cycle trở nên hợp lệ. Vẫn nên dùng composition hoặc cấu trúc task có lifecycle rõ.

### 10.2. Không dùng virtual thread như pool platform thread

Virtual thread được thiết kế theo mô hình thread-per-task. Không nên tạo một pool nhỏ virtual threads rồi dùng nó như cách tái sử dụng platform worker. Nếu cần giới hạn tài nguyên, hãy giới hạn đúng tài nguyên bằng admission control hoặc semaphore, không dùng số lượng virtual thread làm giới hạn thay thế.

## 11. Timeout, cancellation và shutdown

Khi task bị kẹt do dependency, timeout là cơ chế bảo vệ quan trọng nhưng phải dùng đúng ý nghĩa.

| Cơ chế | Điều nó làm | Điều nó không bảo đảm |
| --- | --- | --- |
| `Future.get(timeout, unit)` | Giới hạn thời gian caller chờ kết quả | Không tự hủy task |
| `Future.cancel(true)` | Yêu cầu hủy và có thể interrupt thread đang chạy | Không cưỡng bức task kết thúc |
| `CompletableFuture.orTimeout(...)` | Hoàn tất future exceptionally khi hết thời gian | Không nhất thiết dừng computation nền |
| `ExecutorService.shutdown()` | Ngừng nhận task mới, cho task đã nhận có cơ hội chạy | Không interrupt task đang chạy |
| `ExecutorService.shutdownNow()` | Nỗ lực interrupt worker và trả task chưa bắt đầu | Không bảo đảm task bỏ qua interrupt sẽ dừng |

Nếu task cha bị hủy, cần xác định có hủy các task con không. Hủy một Future cha không tự động hủy mọi Future con đã submit độc lập. Thành phần sở hữu task phải quản lý quan hệ và truyền cancellation theo chính sách.

Không giữ worker vô thời hạn chỉ để đợi một dependency có thể không bao giờ hoàn tất. Mọi điểm chờ bên ngoài nên có deadline hoặc một chính sách phục hồi.

## 12. Chẩn đoán starvation trong production

### 12.1. Dấu hiệu từ metrics

Các chỉ số hữu ích của `ThreadPoolExecutor`:

```java
int poolSize = executor.getPoolSize();
int active = executor.getActiveCount();
int queued = executor.getQueue().size();
long completed = executor.getCompletedTaskCount();
long submitted = executor.getTaskCount();
```

Một số dấu hiệu cần điều tra:

- `active` gần bằng `poolSize` trong thời gian dài.
- Queue depth và queue age tăng liên tục.
- `completedTaskCount` gần như không tăng trong khi queue còn nhiều task.
- CPU thấp nhưng worker đều đang WAITING/TIMED_WAITING.
- Rejection tăng khi pool chạm maximum và queue đầy.
- Latency tăng mạnh dù throughput giảm.

Các giá trị này là số liệu quan sát, có thể thay đổi đồng thời khi đọc. Chúng không tự chứng minh deadlock; cần kết hợp thread dump và trace.

### 12.2. Đọc thread dump

Khi nghi starvation, lấy thread dump trong lúc hệ thống bị kẹt và tìm:

- Nhiều worker của cùng pool cùng ở `Future.get()`, `CompletableFuture.join()` hoặc `LockSupport.park()`.
- Stack trace cho thấy worker đang chạy task cha hoặc callback chờ kết quả.
- Queue có task con nhưng không có worker thực thi.
- Các worker cùng chờ một semaphore, connection pool hoặc I/O endpoint.
- Có chu trình lock trong phần `Found one Java-level deadlock` (nếu deadlock monitor được phát hiện).

Một worker ở WAITING không tự chứng minh lỗi; worker nhàn rỗi cũng có thể chờ queue. Cần nhìn toàn bộ stack, trạng thái queue, active count và quan hệ task.

### 12.3. Trace quan hệ parent-child

Nên gắn correlation ID hoặc task ID vào trace/log context để xác định:

- Ai submit task cha?
- Task cha tạo những task con nào?
- Task cha đang chờ Future nào?
- Task con đang nằm ở queue hoặc chạy ở executor nào?
- Tài nguyên nào được giữ trong thời gian chờ?

Tên thread chỉ giúp nhận diện worker. Tracing hoặc structured logging giúp nhìn được đồ thị phụ thuộc giữa task.

## 13. Một số anti-pattern và cách sửa

| Anti-pattern | Nguy cơ | Hướng sửa |
| --- | --- | --- |
| Worker submit child vào cùng pool rồi `get()` | Thread-starvation deadlock | Dùng `thenCompose`, continuation hoặc executor riêng |
| Dùng `join()` trong callback chạy trên cùng pool | Vẫn block worker | Nối CompletionStage bất đồng bộ |
| Tất cả worker chờ I/O không timeout | Pool cạn dù không có nested task | Timeout, bulkhead, giới hạn downstream |
| Tăng `maximumPoolSize` nhưng giữ unbounded queue | Pool thường vẫn không vượt core | Hiểu thuật toán enqueue; đồng thời xử lý dependency |
| Tạo pool mới cho từng request | Thread và queue tăng không kiểm soát | Tái sử dụng executor có lifecycle rõ |
| Giữ lock/connection khi chờ Future | Dependency cycle qua tài nguyên | Nhả tài nguyên trước khi chờ hoặc đổi flow |
| Dùng CallerRunsPolicy như cách chữa mọi starvation | Caller có thể bị block hoặc giữ lock | Chỉ dùng khi chứng minh được an toàn |
| Timeout rồi bỏ Future | Task vẫn chạy và giữ tài nguyên | Cancel phù hợp, theo dõi termination và cleanup |
| Hủy parent nhưng quên child | Task con tiếp tục chạy nền | Quản lý cancellation propagation |
| Chỉ theo dõi queue size | Không thấy worker bị block hoặc task age | Theo dõi active, completed, queue age, stack và trace |

## 14. Bài tập tự đánh giá

### Bài 1. Pool một worker

Một `newSingleThreadExecutor()` chạy task cha. Task cha submit task con vào cùng executor rồi gọi `get()`. Vì sao task con không chạy?

**Đáp án:** Worker duy nhất đang bị task cha chiếm giữ trong lúc chờ. Task con nằm trong queue và không có worker rảnh để thực thi. Đây là thread-starvation deadlock.

### Bài 2. Pool bốn worker

Có bốn task cha đồng thời chạy trên pool bốn worker. Mỗi task submit một task con rồi chờ. Hệ thống có thể bị kẹt không?

**Đáp án:** Có. Nếu cả bốn worker đều bị task cha chiếm giữ và task con cần cùng pool, tất cả task con nằm chờ trong queue. Không còn worker rảnh.

### Bài 3. Tăng queue capacity

Thay queue capacity 10 bằng unbounded queue có giải quyết nested submit-and-wait không?

**Đáp án:** Không. Queue lớn hơn chỉ chứa được nhiều task con hơn; nó không giải phóng worker đang chờ. Với unbounded queue, ThreadPoolExecutor thường không tăng worker vượt core vì enqueue luôn thành công.

### Bài 4. Đổi get thành join

Một callback thay `future.get()` bằng `future.join()`. Có hết starvation không?

**Đáp án:** Không. Cả hai đều chặn thread hiện tại cho tới khi kết quả hoàn tất (hoặc thất bại). Cần composition bất đồng bộ thay vì đổi API chờ.

### Bài 5. Tách executor

Task cha chạy ở pool A, task con chạy ở pool B. Có thể khẳng định không còn deadlock không?

**Đáp án:** Không. Cách này tránh việc parent chiếm worker của cùng pool với child, nhưng vẫn có thể có chu trình A chờ B và B chờ A, hoặc cả hai cùng chờ một lock/connection/permit.

### Bài 6. Timeout Future

Main gọi `future.get(1, SECONDS)` và nhận `TimeoutException`. Task nền có tự dừng không?

**Đáp án:** Không. Caller chỉ hết thời gian chờ. Cần quyết định gọi cancel, truyền deadline hoặc để task tiếp tục theo hợp đồng.

### Bài 7. Virtual threads

Dùng `newVirtualThreadPerTaskExecutor()` có loại bỏ mọi nguy cơ deadlock không?

**Đáp án:** Không. Nó giảm rủi ro cạn platform worker do blocking, nhưng dependency cycle qua lock, semaphore, connection hoặc task logic vẫn có thể xảy ra. Tài nguyên downstream vẫn cần giới hạn.

## 15. Checklist thiết kế và review

Trước khi đưa pipeline bất đồng bộ vào production:

1. Vẽ đồ thị phụ thuộc giữa task cha, task con và các executor.
2. Tìm mọi chỗ gọi `Future.get()` hoặc `CompletableFuture.join()` trong worker/callback.
3. Kiểm tra task đang chờ có cần chính executor hiện tại để được chạy không.
4. Không giữ lock, permit hoặc connection trong khi chờ một task phụ thuộc có thể cần tài nguyên đó.
5. Ưu tiên `thenCompose`/continuation thay cho nested submit-and-wait.
6. Tách executor theo CPU, I/O hoặc miền tài nguyên khi cần isolation.
7. Đặt timeout/deadline cho I/O và các dependency bên ngoài.
8. Đặt giới hạn concurrency theo khả năng downstream, không theo số thread tối đa tùy ý.
9. Xác định cancellation propagation từ task cha tới task con.
10. Đo active worker, queue depth, queue age, completed count, rejection và thời gian chờ.
11. Chụp thread dump khi có triệu chứng và tìm stack của worker đang block.
12. Kiểm thử pool nhỏ, saturation, nested submission, shutdown và dependency chậm.
13. Khi dùng virtual threads, vẫn quản lý tài nguyên và dependency cycle.
14. Xác nhận mọi executor được shutdown đúng lifecycle.

## 16. Tài liệu tham khảo

- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): thuật toán nhận task, worker, queue và rejection.
- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, Future, shutdown và lifecycle.
- [Java SE 25 API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html): composition, continuation, async execution, timeout và cancellation.
- [Java SE 25 API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): chờ kết quả, timeout và cancellation.
- [Java SE 25 API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): các executor factory, bao gồm virtual thread-per-task executor.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): giới hạn truy cập tài nguyên bằng permit.
- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): platform threads, virtual threads và interrupt.

**Ghi nhớ:** Thread pool có thể cạn worker khi task đang chạy chặn chờ task khác cần chính pool đó. Tăng queue hoặc tăng số worker chỉ có thể trì hoãn vấn đề. Hãy loại bỏ nested submit-and-wait bằng composition bất đồng bộ, tách executor theo miền công việc khi cần, đặt timeout và giới hạn tài nguyên downstream, rồi dùng metrics/thread dump để xác nhận hệ thống còn tiến triển.
