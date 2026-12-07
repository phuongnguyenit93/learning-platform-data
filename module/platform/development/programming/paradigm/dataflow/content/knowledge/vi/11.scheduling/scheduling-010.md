# Tránh chặn luồng thực thi đang cần để hoàn thành tác vụ phụ thuộc

Trong một pipeline dataflow, một tác vụ có thể cần kết quả từ tác vụ khác trước khi tiếp tục. Nếu tác vụ đang chạy gọi `get()`, `join()`, `await()` hoặc một thao tác chặn tương tự, luồng thực thi của nó phải dừng lại cho đến khi điều kiện hoàn tất được đáp ứng.

Việc chờ không phải lúc nào cũng sai. Vấn đề xuất hiện khi tác vụ chờ đang chiếm **chính nhóm worker cần chạy tác vụ phụ thuộc**. Nếu tất cả worker đều bị giữ bởi những tác vụ đang đợi, các tác vụ có khả năng giải phóng chúng vẫn nằm trong hàng đợi và không được chạy. Hệ thống có thể ngừng tiến triển dù đồ thị phụ thuộc không có chu trình.

Hiện tượng này thường được gọi là **thread starvation** hoặc **thread-pool starvation**. Nếu các tác vụ chờ nhau theo một chu trình tài nguyên/phụ thuộc, hệ thống có thể rơi vào **deadlock**. Hai vấn đề có liên quan nhưng không hoàn toàn giống nhau.

Bài học thuộc chương **Lập lịch** của module `DATAFLOW_PROGRAMMING`. Trọng tâm là giữ worker sẵn sàng cho các tác vụ có thể làm tiến triển đồ thị, tổ chức phụ thuộc bất đồng bộ, cô lập I/O blocking và đặt giới hạn tài nguyên phù hợp.

## 1. Một ví dụ nhỏ về thread-pool starvation

Giả sử một executor chỉ có một worker. Tác vụ cha được đưa vào pool trước; khi chạy, nó tạo một tác vụ con trên cùng pool rồi chờ kết quả của con:

```mermaid
sequenceDiagram
    participant Q as Queue
    participant W as Worker duy nhất
    participant C as Child task
    Q->>W: Chạy Parent
    W->>Q: Submit Child
    Note over Q: Child đang chờ trong queue
    W->>W: Parent gọi get() và bị chặn
    Note over W,C: Không còn worker để chạy Child
```

Trình tự xảy ra:

1. Parent chiếm worker duy nhất.
2. Parent submit Child vào cùng executor.
3. Child được xếp vào queue vì worker đang bận.
4. Parent gọi `child.get()` và giữ worker trong trạng thái chờ.
5. Child không thể chạy vì không còn worker rảnh.
6. Parent không thể hoàn tất cho đến khi Child chạy.

Đây là một ví dụ điển hình về starvation do chặn worker cần thiết cho tác vụ phụ thuộc. Với pool có N worker, nếu N tác vụ cha cùng chiếm hết N worker và mỗi tác vụ chờ một child đang nằm trong queue, tình huống tương tự vẫn xảy ra.

**Điểm quan trọng:** đồ thị logic có thể chỉ là Parent → Child, hoàn toàn không có chu trình. Nhưng tài nguyên lập lịch bị chiếm hết bởi các tác vụ đang chờ. Vì vậy, chỉ kiểm tra DAG không chu trình là chưa đủ; cần kiểm tra cả quan hệ giữa task, worker pool và tài nguyên mà chúng sử dụng.

## 2. Phân biệt deadlock, starvation và tác vụ chậm

| Hiện tượng | Nguyên nhân chính | Dấu hiệu thường thấy |
|---|---|---|
| **Deadlock** | Một nhóm tác vụ giữ tài nguyên và chờ lẫn nhau theo chu trình | Wait-for graph có chu trình; các tác vụ không thể tiến triển nếu không can thiệp |
| **Thread-pool starvation** | Worker trong pool đều bị giữ bởi tác vụ chờ; tác vụ có thể giải phóng chúng nằm trong queue | Pool active hết, queue còn task, worker chủ yếu ở trạng thái chờ |
| **Slow dependency** | Dịch vụ ngoài, DB hoặc tác vụ phụ thuộc phản hồi chậm | Một số worker chờ lâu; pool có thể vẫn còn worker và queue tăng dần |
| **CPU saturation** | Công việc CPU vượt năng lực xử lý | Worker chủ yếu RUNNABLE, CPU cao, queue tăng |
| **Resource exhaustion** | Cạn connection, memory, file descriptor hoặc quota | Rejection, timeout, GC, lỗi cấp phát hoặc chờ lấy resource |

Thread-pool starvation có thể trông giống deadlock: hệ thống ngừng xử lý nhưng không nhất thiết có chu trình chờ logic. Nếu một worker được giải phóng hoặc có thêm worker phù hợp, các task đang chờ có thể tiếp tục.

Ngược lại, tăng số worker không phải cách sửa bền vững cho deadlock thực sự. Nếu dependency cycle vẫn tồn tại, tăng pool chỉ có thể trì hoãn thời điểm nghẽn.

## 3. Vì sao chờ đồng bộ trong worker nguy hiểm?

Một worker là tài nguyên có giới hạn. Trong thời gian worker chạy một task, nó không thể chạy task khác trên cùng thread. Khi task gọi một phương thức chặn, thread vẫn bị chiếm dù không làm công việc hữu ích.

Ví dụ anti-pattern:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);

Future<String> parent = pool.submit(() -> {
    Future<String> child = pool.submit(() -> loadData());
    return child.get(); // Parent giữ worker trong khi đợi Child.
});
```

Nếu bốn Parent cùng chạy trước và mỗi Parent submit một Child rồi gọi `get()`, cả bốn worker có thể bị giữ. Bốn Child vẫn nằm trong queue và không thể bắt đầu.

Các lệnh có thể chặn cần nhận diện:

- `Future.get()` và `CompletableFuture.get()`.
- `CompletableFuture.join()` khi kết quả chưa hoàn tất.
- `CountDownLatch.await()`, `Semaphore.acquire()` và `BlockingQueue.take()`.
- `Thread.sleep()` dùng để chờ một điều kiện hoặc tác vụ khác.
- I/O đồng bộ, gọi HTTP/DB blocking hoặc đọc file chậm.
- Khóa `synchronized` hoặc lock khi thread khác cần lock để hoàn thành dependency.

Không phải mọi lần gọi các API trên đều gây lỗi. Câu hỏi cần đặt là: **thread đang chờ có nằm trong pool mà dependency cần để chạy hay không?**

Ví dụ, thread main chờ `future.join()` sau khi đã khởi chạy pipeline thường chấp nhận được trong một chương trình CLI đơn giản. Cùng lệnh `join()` đặt bên trong một worker của pool nhỏ, trong khi future phụ thuộc vào task queued trên chính pool đó, có thể gây starvation.

## 4. Biểu diễn dependency bằng completion thay vì chờ kết quả

Với `CompletableFuture`, hãy mô tả bước tiếp theo bằng các phép nối chuỗi. Runtime chỉ kích hoạt callback khi dependency hoàn tất; worker không cần bị giữ lại để chờ kết quả.

```mermaid
flowchart LR
    A["Load customer"] --> C["Combine / Decide"]
    B["Check stock"] --> C
    C --> D["Return result"]
```

Thay vì:

```java
Customer customer = customerFuture.get();
Stock stock = stockFuture.get();
return decide(customer, stock);
```

Có thể viết:

```java
CompletableFuture<String> decision =
        customerFuture.thenCombine(
                stockFuture,
                (customer, stock) -> decide(customer, stock)
        );
```

Các API thường dùng:

| API | Ý nghĩa | Khi dùng |
|---|---|---|
| `thenApply(fn)` | Biến đổi giá trị của một future thành giá trị mới | Bước tiếp theo đồng bộ, ngắn |
| `thenApplyAsync(fn, executor)` | Chạy phép biến đổi trên executor chỉ định | Callback CPU-bound hoặc cần cô lập pool |
| `thenCompose(fn)` | Nối một bước trả về future khác, tránh future lồng nhau | Bước tiếp theo tự thực hiện I/O hoặc async operation |
| `thenCombine(other, fn)` | Kết hợp kết quả của hai future độc lập | Fan-in hai nhánh |
| `allOf(futures...)` | Future hoàn tất khi tất cả future đầu vào hoàn tất | Chờ một nhóm tác vụ trước bước tổng hợp |
| `whenComplete(fn)` | Quan sát kết quả hoặc lỗi mà không đổi giá trị kết quả | Logging, metrics, cleanup |
| `handle(fn)` | Biến đổi cả kết quả thành công lẫn lỗi | Chuyển trạng thái hoặc phục hồi có chủ đích |

### thenApply và thenCompose không giống nhau

Nếu hàm biến đổi trả về một giá trị bình thường, dùng `thenApply`. Nếu hàm trả về một `CompletableFuture` khác, dùng `thenCompose` để nối dependency:

```java
CompletableFuture<Profile> profile =
        userIdFuture.thenCompose(userId -> fetchProfileAsync(userId));
```

Nếu dùng `thenApply` trong trường hợp này, kiểu kết quả sẽ là:

```text
CompletableFuture<CompletableFuture<Profile>>
```

Đó là future lồng nhau; thường không phải điều ta muốn khi xây dựng một pipeline phụ thuộc.

## 5. Ví dụ Java 17: hai nhánh độc lập và một bước hội tụ

Ví dụ sau thực hiện hai thao tác độc lập trên I/O executor, sau đó kết hợp kết quả trên CPU executor. Chỉ thread gọi `main` chờ kết quả cuối cùng; các worker không chặn nhau để đợi task con.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class NonBlockingDependencyDemo {
    record Customer(String id, boolean active) {}
    record Stock(String sku, int available) {}

    static Customer loadCustomer(String id) {
        pause(120);
        return new Customer(id, true);
    }

    static Stock checkStock(String sku) {
        pause(180);
        return new Stock(sku, 4);
    }

    static String decide(Customer customer, Stock stock) {
        if (!customer.active()) {
            return "Từ chối: khách hàng không hoạt động";
        }
        return stock.available() > 0
                ? "Chấp nhận đơn hàng"
                : "Từ chối: hết hàng";
    }

    static void pause(long millis) {
        try {
            Thread.sleep(millis); // Chỉ mô phỏng I/O blocking.
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Tác vụ bị ngắt", ex);
        }
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        ExecutorService cpuPool = Executors.newFixedThreadPool(
                Math.max(1, Runtime.getRuntime().availableProcessors())
        );

        try {
            CompletableFuture<Customer> customer =
                    CompletableFuture.supplyAsync(
                            () -> loadCustomer("KH-42"), ioPool);

            CompletableFuture<Stock> stock =
                    CompletableFuture.supplyAsync(
                            () -> checkStock("SP-01"), ioPool);

            CompletableFuture<String> decision =
                    customer.thenCombineAsync(
                            stock,
                            NonBlockingDependencyDemo::decide,
                            cpuPool
                    );

            // Chờ ở ranh giới chương trình, không chiếm worker của hai pool.
            System.out.println(decision.join());
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
```

Lưu thành `NonBlockingDependencyDemo.java`, chạy `javac NonBlockingDependencyDemo.java` rồi `java NonBlockingDependencyDemo` (Java 17 trở lên). Kết quả là:

```text
Chấp nhận đơn hàng
```

Trong ví dụ:

- `loadCustomer` và `checkStock` độc lập, có thể chạy đồng thời trên `ioPool`.
- `thenCombineAsync` chỉ chạy khi cả hai future hoàn tất thành công.
- Hàm `decide` chạy trên `cpuPool`, không chiếm I/O worker trong lúc chờ.
- `decision.join()` nằm ở thread main. Nó không giữ một worker mà các future đầu vào cần để hoàn thành.

`pause()` dùng `Thread.sleep` để mô phỏng I/O chậm, không phải cách triển khai I/O thực tế. Trong ứng dụng thật, nên dùng client bất đồng bộ nếu có; nếu thư viện chỉ hỗ trợ blocking I/O, đưa lời gọi vào pool dành riêng cho blocking work và giới hạn số request.

## 6. Dùng thenCompose cho dependency bất đồng bộ nối tiếp

Có trường hợp bước B chỉ có thể bắt đầu sau khi A trả về khóa hoặc định danh. Đây là dependency tuần tự, nhưng vẫn không cần giữ worker chờ:

```java
CompletableFuture<Order> order =
        fetchOrderAsync(orderId);

CompletableFuture<Payment> payment =
        order.thenCompose(value ->
                fetchPaymentAsync(value.paymentId()));

CompletableFuture<Receipt> receipt =
        payment.thenCompose(value ->
                createReceiptAsync(value));
```

Chuỗi này thể hiện:

```mermaid
flowchart LR
    A["Fetch order"] --> B["Fetch payment"]
    B --> C["Create receipt"]
```

B chỉ bắt đầu khi A hoàn tất và cung cấp `paymentId`; C chỉ bắt đầu khi B hoàn tất. Không có thread nào phải đứng chờ trong khi dependency đang chạy.

Nếu một bước thất bại, lỗi được truyền xuống các bước phụ thuộc theo quy tắc của `CompletableFuture`. Có thể dùng `exceptionally`, `handle` hoặc `whenComplete` để phục hồi/quan sát lỗi, nhưng không nên biến mọi lỗi thành giá trị thành công giả. Hãy giữ phân biệt giữa lỗi có thể retry, lỗi dữ liệu và lỗi nghiệp vụ.

## 7. Tách pool theo loại công việc

Một pool dùng chung cho mọi tác vụ dễ bị một loại workload chiếm hết worker:

- CPU-bound task cần thời gian CPU và thường không nên có quá nhiều worker so với core khả dụng.
- Blocking I/O có thể giữ thread lâu trong khi chờ mạng hoặc database.
- Scheduler/event loop cần xử lý callback ngắn và không nên chạy blocking call.
- Công việc stateful theo partition có thể cần giữ affinity hoặc thứ tự theo key.

Một cấu trúc thường gặp:

```mermaid
flowchart TD
    S["Incoming events"] --> E["Event loop / dispatcher"]
    E --> I["Bounded I/O executor"]
    E --> C["CPU executor"]
    I --> M["Completion stage"]
    C --> M
    M --> N["Next dataflow node"]
```

Tách pool giúp một nhóm blocking I/O không chiếm worker của tác vụ CPU hoặc scheduler. Tuy nhiên, mỗi pool vẫn cần capacity và queue hữu hạn. Tạo nhiều pool với queue không giới hạn chỉ phân tán nơi xảy ra starvation.

| Nhóm công việc | Cách tổ chức | Điều cần tránh |
|---|---|---|
| CPU-bound transform | Pool có số worker gần mức core phù hợp | Tạo quá nhiều thread làm tăng contention |
| Blocking I/O | Pool riêng, giới hạn concurrency và timeout | Chạy trên event loop hoặc common pool không kiểm soát |
| Event loop | Callback ngắn, không chặn | `get()`, `join()`, I/O đồng bộ, lock lâu |
| Scheduler timer | Callback ngắn để kích hoạt tác vụ | Thực hiện công việc nặng trực tiếp trên scheduler thread |
| Stateful partition | Worker/partition ownership rõ ràng | Chạy đồng thời nhiều cập nhật không có thứ tự cho cùng key |

### Vì sao không nên mặc định dùng common pool cho blocking I/O?

Các phương thức `CompletableFuture.supplyAsync(...)` không nhận executor thường dùng `ForkJoinPool.commonPool()`. Common pool thích hợp cho một số tác vụ async/CPU-bound, nhưng nếu đưa nhiều lời gọi blocking vào đó, worker có thể bị giữ lâu và làm giảm khả năng chạy các tác vụ khác.

Hãy chỉ định executor rõ ràng khi biết loại công việc và thời gian chờ. Với `ForkJoinPool`, `ManagedBlocker` có thể thông báo cho pool về thao tác blocking để runtime cân nhắc bù worker; tuy nhiên, đây không phải giấy phép để chặn tùy ý. Cách tốt hơn vẫn là dùng API bất đồng bộ hoặc cô lập blocking work.

## 8. Nếu buộc phải chờ đồng bộ thì làm gì?

Có những thư viện hoặc API cũ chỉ cung cấp lời gọi đồng bộ. Khi đó, không phải lúc nào cũng có thể loại bỏ blocking hoàn toàn. Cần đặt nó ở ranh giới có tài nguyên riêng và có giới hạn:

1. **Không chờ child trên cùng pool nhỏ** mà child cần để chạy.
2. Dùng executor riêng cho blocking I/O hoặc tác vụ legacy.
3. Đặt timeout cho I/O, connection acquisition và queue wait.
4. Giới hạn concurrency để không làm cạn database connection hoặc dịch vụ ngoài.
5. Không chặn event loop, scheduler thread hoặc worker đang xử lý callback quan trọng.
6. Truyền cancellation và interruption khi caller không còn cần kết quả.
7. Đo thời gian chờ và số worker đang bị block.

Nếu buộc phải dùng `Future.get()`, hãy bảo đảm dependency được chạy trên một tài nguyên độc lập có capacity đủ và không tạo chu trình chờ. Tăng pool size chỉ là biện pháp giảm áp lực tạm thời; nó không thay thế phân tích dependency.

### Virtual threads trong Java 21+

Java 21 cung cấp virtual threads và `Executors.newVirtualThreadPerTaskExecutor()`, giúp tổ chức nhiều tác vụ blocking theo phong cách tuần tự với chi phí thread thấp hơn trong nhiều trường hợp. Đây là lựa chọn hữu ích khi tích hợp thư viện blocking.

Nhưng virtual threads **không tạo thêm CPU, database connection, network capacity hay quota dịch vụ ngoài**. Chúng cũng không tự sửa dependency cycle hoặc giới hạn queue. Vẫn phải đặt giới hạn cho tài nguyên bên ngoài và kiểm soát số công việc đang in-flight. Ví dụ Java 17 ở bài này không dùng API virtual thread.

## 9. ForkJoinPool và ManagedBlocker

`ForkJoinPool` sử dụng work-stealing để phân phối task nhỏ giữa worker. Nó hiệu quả với các phép tính có thể chia nhỏ và ít blocking. Nếu một worker chặn trên một thao tác mà pool không biết, khả năng song song hữu dụng có thể giảm.

Java cung cấp `ForkJoinPool.ManagedBlocker` để mô tả một thao tác có thể block. Pool có thể tạo hoặc kích hoạt worker bù trong một số điều kiện để duy trì mức parallelism mục tiêu. Tuy nhiên:

- Việc bù worker có giới hạn và phụ thuộc cấu hình/runtime.
- Nó không giải quyết deadlock do lock hoặc dependency cycle.
- Nó không làm tăng capacity của database/network.
- Nó không thay thế backpressure và giới hạn in-flight.

Nếu có thể, hãy tách blocking I/O khỏi pool chuyên chạy fork/join computation. Chỉ dùng `ManagedBlocker` khi thật sự cần tích hợp một thao tác blocking vào fork/join workload và đã hiểu giới hạn của nó.

## 10. Reactive Streams: không chặn event loop và không tạo queue ẩn

Trong Reactive Streams, publisher phát `onNext` theo demand do subscriber cấp qua `request(n)`. Một callback subscriber thường được gọi trên thread do publisher hoặc scheduler quản lý. Nếu callback gọi blocking I/O hoặc `future.join()`, thread phát có thể bị giữ và làm chậm cả luồng.

Một thiết kế an toàn cần:

- Giữ callback ngắn và không chặn.
- Offload blocking I/O sang scheduler/executor riêng có giới hạn.
- Chỉ yêu cầu thêm demand khi downstream có khả năng tiếp nhận.
- Giới hạn số task đã offload nhưng chưa hoàn tất.
- Tránh chuyển mọi event sang một queue không giới hạn rồi lập tức gọi `request(1)`.
- Giữ đúng thứ tự nếu nghiệp vụ yêu cầu ordering theo key.

**Offload không đồng nghĩa với backpressure.** Nếu mỗi `onNext` tạo một future và đẩy vào executor queue không giới hạn, event loop có thể không bị block nhưng bộ nhớ vẫn tăng. Phải kết hợp offload với bounded concurrency, bounded pending work và demand được điều chỉnh theo khả năng hoàn tất.

## 11. Timeout và cancellation không tự giải phóng mọi tài nguyên

Đặt timeout cho một future có thể giúp caller ngừng chờ sau một thời hạn, nhưng thao tác nền có thể vẫn tiếp tục nếu API hoặc client không hỗ trợ cancellation thực sự.

Ví dụ, HTTP request timeout ở client không nhất thiết chứng minh server đã dừng xử lý. Nếu caller retry ngay, hai thao tác có thể cùng chạy. Với lệnh có side effect, cần idempotency key hoặc transaction để bảo vệ khỏi thực thi lặp.

Khi hủy một pipeline, nên xem xét:

1. Ngừng nhận công việc mới.
2. Truyền cancellation đến các dependency có hỗ trợ.
3. Interrupt task blocking khi phù hợp.
4. Chờ task in-flight hoàn tất hoặc dừng theo timeout.
5. Giải phóng connection, buffer và state.
6. Ghi nhận kết quả chưa commit để phục hồi/replay an toàn.

Không dùng `Thread.stop()` để dừng worker; nó có thể làm trạng thái chia sẻ không nhất quán.

## 12. Chẩn đoán starvation từ metrics và thread dump

Một số dấu hiệu đáng chú ý:

- `activeCount` bằng hoặc gần maximum pool size trong thời gian dài.
- Queue task pending tăng nhưng throughput gần bằng 0.
- Thread dump cho thấy nhiều worker ở `WAITING` hoặc `TIMED_WAITING`.
- Stack trace lặp lại tại `Future.get`, `CompletableFuture.join`, `CountDownLatch.await` hoặc blocking I/O.
- Task phụ thuộc đã được submit nhưng không có worker để chạy.
- P95/P99 latency tăng mạnh dù CPU không cao.

Cách điều tra:

1. Chụp thread dump khi hệ thống đang nghẽn.
2. Nhóm worker theo stack trace để tìm thao tác chặn phổ biến.
3. Kiểm tra queue của executor và task đang pending.
4. Xác định mỗi worker đang chờ future/lock/resource nào.
5. Tìm task có thể hoàn tất dependency đó và executor mà nó cần.
6. Kiểm tra có chu trình chờ hay chỉ là pool bị chiếm hết.
7. Sau khi sửa, thử tải với số parent task lớn hơn số worker để xác nhận hệ thống vẫn tiến triển.

Không kết luận starvation chỉ từ CPU thấp. Queue depth, worker state, stack trace và quan hệ executor mới cho thấy nguyên nhân.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Parent submit child vào cùng pool rồi gọi `get()` | Worker bị giữ; child không có worker để chạy | Nối dependency bằng `thenCompose` hoặc `thenCombine` |
| Tất cả worker chờ một latch được đếm bởi task cùng pool | Thread-pool starvation | Không giữ worker khi chờ; tách coordinator và worker |
| Blocking I/O trên event loop | Chặn xử lý các event khác | Offload sang I/O executor có giới hạn |
| Blocking I/O trên common pool | Làm cạn worker dùng chung | Chỉ định executor riêng |
| Dùng fixed pool nhưng queue không giới hạn | Pending task tăng đến cạn memory | Bounded queue và admission control |
| Tăng pool size để chữa mọi nghẽn | Chuyển bottleneck sang DB/network hoặc che giấu cycle | Tìm đúng tài nguyên bị chặn |
| Offload mọi event vào queue không giới hạn | Queue ẩn tăng dù callback không block | Giới hạn pending và demand |
| Timeout nhưng không hủy/không idempotent | Tác vụ cũ vẫn chạy; retry tạo side effect lặp | Cancellation, idempotency và quan sát task nền |
| Giảm worker khi task còn giữ state | Mất tiến độ hoặc xử lý lặp | Drain, checkpoint và bàn giao state |

## 14. Quy trình thiết kế scheduler an toàn

Khi thiết kế một node hoặc executor, hãy trả lời:

1. Task này có thể chờ đồng bộ không? Nếu có, chờ I/O, lock, queue hay task phụ thuộc?
2. Task cần hoàn tất để giải phóng nó sẽ chạy trên executor nào?
3. Nếu tất cả worker trong executor cùng chờ, còn đường nào để dependency chạy không?
4. Có thể chuyển quan hệ chờ thành `thenApply`, `thenCompose`, `thenCombine` hoặc callback không?
5. Nếu phải block, có pool riêng, timeout và giới hạn concurrency không?
6. Queue pending và số task in-flight tối đa là bao nhiêu?
7. Khi queue đầy, hệ thống chờ, từ chối, backpressure hay lưu bền vững?
8. Có khóa hoặc dependency cycle nào không? Cancellation có truyền được tới các bước liên quan không?
9. Metrics và thread dump có đủ để xác định worker đang chờ gì không?

Một quy tắc hữu ích: **worker nên thực hiện công việc có thể làm tiến triển đồ thị, sau đó trả quyền thực thi về scheduler**. Nếu worker chỉ ngồi đợi một task khác trong cùng pool, hãy xem lại cách biểu diễn dependency.

## 15. Bài tập vận dụng

Một service có `ExecutorService` với 4 worker. Mỗi request chạy một Parent task. Parent submit một Child task vào cùng executor rồi gọi `child.get()`. Trong giờ cao điểm, có 4 Parent chạy đồng thời và queue vẫn còn Child task đang chờ.

**Câu hỏi:**

1. Vì sao queue còn task nhưng throughput có thể bằng 0?
2. Đây có nhất thiết là deadlock do chu trình phụ thuộc logic không?
3. Nếu thay `get()` bằng `thenApply` hoặc `thenCompose`, lợi ích là gì?
4. Nếu Child thực hiện blocking I/O, nên dùng executor nào?
5. Vì sao đổi pool từ 4 lên 16 worker không phải lời giải căn bản?
6. Nếu dùng Reactive Streams, callback `onNext` gọi `join()` trên future cần chạy cùng event loop có rủi ro gì?

**Đáp án gợi ý:**

1. Cả bốn worker đang bị Parent giữ trong trạng thái chờ; Child nằm trong queue và không có worker rảnh để bắt đầu.
2. Không nhất thiết. Đồ thị Parent → Child có thể không chu trình; đây là thread-pool starvation do tài nguyên worker bị chiếm hết. Deadlock có thể xuất hiện nếu còn thêm chu trình chờ resource/dependency.
3. Completion stage đăng ký bước tiếp theo và trả worker về executor; dependency được chạy khi đủ điều kiện mà không cần Parent giữ thread để chờ.
4. Dùng I/O executor riêng có giới hạn concurrency, timeout và queue; ưu tiên API I/O bất đồng bộ nếu có.
5. Tăng worker chỉ trì hoãn starvation khi số Parent đồng thời tiếp tục tăng; còn có thể làm tăng tải lên DB/network và bộ nhớ queue. Cần bỏ chờ đồng bộ hoặc tách tài nguyên đúng cách.
6. Event loop bị chặn; callback hoặc dependency cần cùng event loop có thể không chạy, làm nghẽn cả luồng sự kiện. Offload có giới hạn và giữ demand đúng cách.

### Ghi nhớ

**Không giữ worker trong lúc chờ tác vụ phụ thuộc cần chính worker pool đó để chạy.** Hãy mô tả quan hệ phụ thuộc bằng completion stage, tách CPU và blocking I/O, giới hạn queue/concurrency và giữ event loop không bị chặn. Khi phải dùng API blocking, đặt nó trong một pool riêng có timeout và capacity rõ ràng; kiểm tra thread dump, queue và wait-for graph để phân biệt starvation với deadlock thực sự.
