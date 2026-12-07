# Chặn tác vụ phụ thuộc trong nhóm luồng đã cạn tài nguyên

Một dataflow có thể ngừng tiến triển dù queue vẫn còn việc và CPU gần như không hoạt động. Một nguyên nhân khó nhận ra là **thread-pool starvation**: tất cả worker trong executor đang bị giữ bởi những task chờ kết quả của task con, trong khi task con lại nằm trong queue của chính executor đó. Không còn worker rảnh để chạy phần việc có thể giải phóng các task đang chờ.

Tình huống này thường xuất hiện khi code submit một `Future`/`CompletableFuture` vào cùng pool rồi gọi `get()` hoặc `join()` ngay bên trong worker. Với pool hữu hạn, đủ số parent task cùng chờ có thể làm pool tự khóa. Đây là một dạng starvation deadlock do dependency và capacity của scheduler; nó không cần hai `synchronized` lock đối nghịch như deadlock cổ điển.

Bài này thuộc chương **Lỗi thường gặp** của module `DATAFLOW_PROGRAMMING`. Ta sẽ tái hiện lỗi, đọc wait-for graph, phân biệt starvation với overload và lock deadlock, rồi sửa bằng composition bất đồng bộ, executor isolation, bounded admission và quy tắc vận hành an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao task cha chờ task con trong cùng executor có thể làm cạn worker.
2. Phân biệt thread-pool starvation, deadlock do lock, queue saturation và downstream bottleneck.
3. Nhận diện lỗi qua thread dump, executor metrics và trạng thái queue.
4. Tái hiện starvation deadlock bằng Java với kết quả có thể quan sát được.
5. Chuyển blocking dependency thành `thenCompose`, `thenApply` hoặc `allOf` phù hợp.
6. Tách executor theo loại workload và giới hạn concurrency theo capacity thực tế.
7. Dùng timeout, cancellation và backpressure mà không coi chúng là cách chữa gốc.
8. Kiểm thử và review code để ngăn tái diễn.

## 1. Cấu trúc của lỗi

Xét graph gồm task cha `P`, task con `C` và executor có hai worker:

```mermaid
flowchart TD
    A["Parent P1 running on worker 1"] -->|"submit C1"| Q["Executor queue"]
    B["Parent P2 running on worker 2"] -->|"submit C2"| Q
    A -->|"waits for C1"| C1["Future C1"]
    B -->|"waits for C2"| C2["Future C2"]
    Q --> D["C1 and C2 queued"]
    D -. "need a free worker" .-> W["No worker available"]
    W -. "cannot complete" .-> A
    W -. "cannot complete" .-> B
```

Hai worker đang chạy `P1` và `P2`. Mỗi parent submit một child vào cùng executor rồi block chờ child. Child nằm trong queue, nhưng cả hai worker đều không rảnh để chạy chúng. Parent chỉ hoàn tất khi child hoàn tất; child chỉ chạy khi worker rảnh. Dependency không thể tiến triển.

### Điều kiện tạo starvation deadlock

Một mẫu nguy hiểm có các yếu tố:

- Executor có số worker hữu hạn `P`.
- Ít nhất `P` task cha chiếm hết worker.
- Mỗi task cha submit task con vào cùng executor hoặc executor phụ thuộc vòng lại.
- Parent block bằng `Future.get()`, `CompletableFuture.join()`, semaphore/lock hoặc chờ callback cần worker.
- Task con chưa chạy và không có worker độc lập để thực thi.

Nếu chỉ một parent chờ child trong pool có nhiều worker còn rảnh, lỗi có thể chưa xuất hiện. Nó thường lộ ra khi concurrency tăng, một batch có nhiều parent đồng thời hoặc một request fan-out lớn.

## 2. Vì sao `get()` và `join()` nguy hiểm bên trong worker?

`Future.get()` và `CompletableFuture.join()` là thao tác chờ đồng bộ. Thread gọi chúng không thể tiếp tục xử lý task khác trong lúc chờ kết quả. Nếu thread đó là worker duy nhất có thể chạy dependency, chính thao tác chờ đã lấy mất capacity cần để hoàn tất dependency.

```java
Future<Result> child = executor.submit(this::loadResult);
Result result = child.get(); // worker hiện tại bị giữ cho đến khi child hoàn tất
return transform(result);
```

Đoạn code không sai trong mọi hoàn cảnh. Nó nguy hiểm khi `executor` là pool hữu hạn mà worker hiện tại đang chiếm, và child cũng cần một worker từ pool đó. Cùng một lời gọi `get()` có thể an toàn ở thread điều phối bên ngoài nhưng gây starvation khi chạy trong chính executor.

### `join()` không phải non-blocking

`CompletableFuture.join()` có thể ném `CompletionException` thay vì `ExecutionException`, nhưng vẫn chờ đồng bộ cho đến khi future hoàn tất. Đổi `get()` thành `join()` không loại bỏ dependency blocking.

### Không phải cứ async là an toàn

`supplyAsync(..., executor)` chỉ đưa supplier vào executor. Nếu supplier gọi `join()` trên một future khác cần cùng pool, nó vẫn có thể chiếm worker và gây starvation. Hãy xem toàn bộ dependency chain, không chỉ tên API có chữ `Async`.

## 3. Ví dụ Java tái hiện lỗi một cách xác định

Ví dụ sau tạo pool có hai worker và hai parent task. Cả hai parent cùng chiếm worker trước khi được phép submit child; sau đó chúng submit child vào cùng pool rồi chờ kết quả. Hai child nằm trong queue nhưng không thể chạy.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class PoolStarvationDemo {
    static Callable<Integer> parent(
            int value,
            ExecutorService pool,
            CountDownLatch parentsReady,
            CountDownLatch releaseParents) {
        return () -> {
            parentsReady.countDown();
            releaseParents.await();

            Future<Integer> child = pool.submit(() -> value * 2);
            return child.get();
        };
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch parentsReady = new CountDownLatch(2);
        CountDownLatch releaseParents = new CountDownLatch(1);

        try {
            Future<Integer> first = pool.submit(
                    parent(10, pool, parentsReady, releaseParents));
            Future<Integer> second = pool.submit(
                    parent(20, pool, parentsReady, releaseParents));

            if (!parentsReady.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Parents did not start");
            }
            releaseParents.countDown();

            try {
                System.out.println(first.get(1, TimeUnit.SECONDS));
            } catch (TimeoutException expected) {
                System.out.println("Starvation observed: child tasks cannot start");
            }
            System.out.println("Second parent done: " + second.isDone());
        } finally {
            releaseParents.countDown();
            pool.shutdownNow();
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

`parentsReady` bảo đảm cả hai worker đã vào parent trước khi main thả latch. Sau đó mỗi parent submit một child và gọi `get()`. `first.get(timeout)` chỉ giúp demo không chờ vô hạn; `finally` gọi `shutdownNow()` để ngắt các parent đang chờ và kết thúc process thử nghiệm.

Ví dụ giả định task con không được chạy inline và không có executor thay thế. Không chạy demo này trong pool dùng chung của ứng dụng vì nó cố ý làm cạn toàn bộ worker.

## 4. Phân biệt starvation deadlock với các lỗi gần giống

| Hiện tượng | Worker | Queue | Progress | Dấu hiệu phân biệt |
| --- | --- | --- | --- | --- |
| Thread-pool starvation | Tất cả worker có thể đang WAITING/BLOCKED | Có child task đang chờ | Dừng khi worker chờ dependency trong cùng pool | Stack trace ở `get/join/park`; queued task cần chính pool đó. |
| Lock deadlock | Thread giữ lock và chờ lock khác | Có thể rỗng hoặc có việc | Các thread trong chu trình không tiến triển | Thread dump cho thấy lock owner/waiter và circular lock dependency. |
| Queue saturation | Worker thường đang chạy hoặc bận | Đầy | Có thể vẫn có progress chậm | Rejection/queue depth tăng; không nhất thiết mọi worker đang chờ child. |
| CPU saturation | Worker RUNNABLE, CPU cao | Có thể tăng | Có progress nhưng chậm | CPU quota/throttling hoặc hot loop/profile. |
| Downstream bottleneck | Worker chờ network/database hoặc chạy chậm | Có thể tăng | Phụ thuộc downstream | Remote latency, pool pending, timeout hoặc rate limit tăng. |
| Livelock/retry storm | Worker hoạt động liên tục | Có thể thay đổi liên tục | Attempt tăng nhưng commit thấp | Retry/conflict tăng, CPU có thể cao. |

Starvation deadlock có thể đi cùng queue saturation: queue đầy làm child submit bị reject; hoặc queue tăng nhưng không có worker rảnh. Hãy xác định worker đang làm gì và dependency nào cần chạy để giải phóng chúng.

## 5. Wait-for graph: nhìn dependency thay vì chỉ nhìn thread

Để chẩn đoán, vẽ quan hệ **task nào đang giữ worker/resource, task nào đang chờ, và task được chờ cần executor/resource nào để chạy**.

Ví dụ:

```text
Parent-1 đang chiếm worker-1
  └── chờ Future-1
        └── Child-1 nằm trong queue của executor-X

Parent-2 đang chiếm worker-2
  └── chờ Future-2
        └── Child-2 nằm trong queue của executor-X

Executor-X: workerCount=2, activeCount=2, queueSize=2
```

Wait-for graph có chu trình tài nguyên: parent giữ worker → chờ child → child cần worker → mọi worker đang bị parent giữ. Không nhất thiết có Java monitor lock; executor slot chính là tài nguyên bị chiếm.

### Câu hỏi khi đọc code

- Task đang chạy trên executor nào?
- Nó submit continuation/child vào executor nào?
- Nó có gọi `get()`, `join()`, `await()`, `Semaphore.acquire()` hoặc blocking I/O không?
- Task được chờ có cần cùng pool, event loop hoặc lock mà parent đang giữ không?
- Có thể biểu diễn dependency bằng callback/composition thay vì block không?
- Khi queue đầy, submit sẽ block, reject hay chạy inline?

### Dependency có thể gián tiếp

Parent không nhất thiết trực tiếp submit child. Ví dụ parent gọi service A; service A gửi callback vào event loop; event loop đang bị block bởi parent. Hoặc operator A chờ output từ B trong khi B cần credit/slot mà A chưa giải phóng. Lần theo toàn bộ đường hoàn tất của future/message thay vì chỉ tìm một `get()`.

## 6. Dùng composition bất đồng bộ thay cho chờ đồng bộ

Cách sửa phổ biến nhất là để task cha hoàn tất stage hiện tại và biểu diễn bước tiếp theo như một continuation. Worker không cần ngồi chờ; khi dependency hoàn tất, scheduler mới chạy phần tiếp theo.

### Sai: submit rồi join ngay

```java
CompletableFuture<Result> parent = CompletableFuture.supplyAsync(() -> {
    CompletableFuture<Data> child = CompletableFuture.supplyAsync(
            this::loadData, executor);
    Data data = child.join();
    return transform(data);
}, executor);
```

Nếu mọi worker cùng chạy parent theo mẫu này, chúng có thể cùng block trong `join()` trong khi child chờ trong queue.

### Đúng: nối bằng thenCompose

```java
CompletableFuture<Result> parent = CompletableFuture
        .supplyAsync(this::prepareRequest, executor)
        .thenCompose(request ->
                CompletableFuture.supplyAsync(
                        () -> loadData(request), executor))
        .thenApply(this::transform);
```

`thenCompose` làm phẳng `CompletableFuture<CompletableFuture<Data>>` thành một future nối tiếp. Khi `prepareRequest` hoàn tất, callback tạo future cho bước tiếp theo rồi trả về; nó không block worker chờ `loadData`. Khi child hoàn tất, `thenApply` tiếp tục xử lý kết quả.

`thenApply` phù hợp với phép biến đổi đồng bộ nhẹ trên kết quả đã có; `thenCompose` phù hợp khi bước tiếp theo trả về một future khác. Dùng biến thể `Async` và executor tường minh khi cần chuyển workload sang pool khác.

### Chạy nhiều dependency rồi ghép bằng allOf

Nếu các nhánh độc lập, không chờ từng nhánh bằng `join()` bên trong worker. Tạo các future và kết hợp ở cấp orchestration:

```java
CompletableFuture<A> a = CompletableFuture.supplyAsync(this::loadA, ioExecutor);
CompletableFuture<B> b = CompletableFuture.supplyAsync(this::loadB, ioExecutor);
CompletableFuture<C> c = CompletableFuture.supplyAsync(this::loadC, ioExecutor);

CompletableFuture<Result> combined = CompletableFuture
        .allOf(a, b, c)
        .thenApply(ignored -> combine(a.join(), b.join(), c.join()));
```

Các `join()` trong `thenApply` chỉ được gọi sau khi `allOf` đã hoàn tất cả future; chúng không chờ các nhánh đang chạy. Cần lưu ý `allOf` hoàn tất exceptional nếu một future thất bại; production phải định nghĩa cách xử lý partial result và cancellation.

### Giữ continuation ngắn

Một continuation không có hậu tố `Async` có thể chạy trên thread hoàn tất stage trước đó. Nếu callback thực hiện CPU work nặng hoặc blocking I/O, nó có thể giữ worker của upstream. Dùng `thenApplyAsync(..., cpuExecutor)` hoặc `thenCompose(..., ioExecutor)` để đặt ranh giới workload rõ ràng.

## 7. Không block event loop hoặc scheduler điều phối

Một số runtime dùng ít thread chuyên trách để nhận event, dispatch callback và quản lý tiến triển của graph. Nếu callback trên event loop gọi `Future.get()` hoặc chờ semaphore, event loop có thể không xử lý được completion cần giải phóng chính callback đó.

Quy tắc:

- Không thực hiện blocking I/O trên event loop/reactive scheduler chuyên trách.
- Không chờ future hoàn tất đồng bộ bên trong callback xử lý message.
- Không giữ lock khi gọi user callback hoặc gửi request tới service khác.
- Chuyển blocking API sang bounded blocking executor được thiết kế riêng.
- Giữ callback event loop ngắn: validate metadata, cập nhật state nhỏ và schedule continuation.

```mermaid
flowchart LR
    E["Event loop"] --> P["Dispatch parent"]
    P --> W["Blocking wait"]
    W --> C["Completion callback queued on event loop"]
    C -. "cannot run while loop is blocked" .-> E
```

Vòng chờ này có thể xuất hiện ngay cả khi child không dùng cùng thread pool; chỉ cần completion callback cần event loop đang bị block.

## 8. Tách executor theo loại công việc

Một pool dùng chung cho CPU transform, blocking database call, cleanup và callback có thể bị một loại workload chiếm hết. Tách executor tạo isolation, nhưng cần giới hạn tổng concurrency và tránh dependency vòng giữa các pool.

### Mẫu CPU và blocking I/O

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int cpuCount = Runtime.getRuntime().availableProcessors();
ExecutorService cpuExecutor = Executors.newFixedThreadPool(cpuCount);
ExecutorService ioExecutor = new ThreadPoolExecutor(
        32, 32, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy());

CompletableFuture<Result> result = CompletableFuture
        .supplyAsync(() -> compute(input), cpuExecutor)
        .thenCompose(value -> CompletableFuture.supplyAsync(
                () -> blockingLookup(value), ioExecutor));
```

Ví dụ minh họa ranh giới: CPU transform chạy trên `cpuExecutor`; blocking lookup chạy trên `ioExecutor`. Con số 32 không phải giá trị mặc định khuyến nghị; cần chọn theo connection pool, remote quota, timeout và memory budget.

### Executor riêng không tự động loại bỏ deadlock

Nếu `ioExecutor` cũng chạy các parent task rồi block chờ child được submit vào chính `ioExecutor`, starvation vẫn xảy ra. Isolation giúp phân chia capacity; dependency vẫn phải được composition đúng và không tạo vòng chờ.

### Chọn pool theo workload

| Workload | Executor/cơ chế | Điều cần giới hạn |
| --- | --- | --- |
| CPU-bound | Fixed/ForkJoin pool | Gần CPU quota; tránh oversubscription. |
| Blocking I/O | Dedicated bounded pool hoặc virtual threads | Concurrent request, connection pool, rate limit và downstream capacity. |
| Event loop | Scheduler chuyên trách | Không block; callback ngắn. |
| Cleanup/retention | Pool riêng hoặc quota thấp | Batch size, I/O rate và ảnh hưởng pipeline chính. |
| Audit/log export | Dedicated bounded writer | Buffer, retry, durable write và policy khi sink lỗi. |

## 9. Bounded queue và admission control

Tách executor mà không giới hạn admission chỉ chuyển starvation thành backlog lớn hơn. Nếu producer submit nhanh hơn consumer hoàn tất, queue/future list tăng, memory và latency tăng theo thời gian.

### Dùng bounded executor

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        16,
        16,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
```

Queue hữu hạn khiến overload được thể hiện qua `RejectedExecutionException` thay vì tích lũy vô hạn. Caller phải xử lý rejection bằng cách giảm demand, retry có backoff, trả lỗi có kiểm soát hoặc route sang buffer bền vững theo contract.

`CallerRunsPolicy` có thể làm chậm producer bằng cách chạy task trên thread submit, nhưng không phù hợp nếu submit diễn ra trên event loop, request thread có latency nghiêm ngặt hoặc task có thể block. Nó cũng không chạy task mới sau khi executor đã shutdown. Chọn rejection policy theo thread đang submit và semantics của pipeline.

### Admission control trước khi tạo future

Không nên tạo hàng triệu future rồi mới chờ semaphore ở bên trong worker; các task chờ semaphore vẫn chiếm worker và queue. Hãy giới hạn số operation được nhận trước khi schedule, hoặc dùng async permit/credit protocol để producer chỉ phát khi có capacity.

```mermaid
flowchart TD
    A["Producer receives event"] --> B{"Capacity available?"}
    B -->|"Yes"| C["Admit and schedule task"]
    C --> D["Task completes"]
    D --> E["Release capacity / request more"]
    E --> A
    B -->|"No"| F["Pause demand / bounded wait / reject"]
    F --> B
```

### Không chờ semaphore trên worker cần cho dependency

Mẫu sau có thể tạo cùng loại starvation: tất cả worker block ở `semaphore.acquire()`, trong khi task giải phóng permit nằm trong queue của pool đó. Semaphore giới hạn tài nguyên, nhưng cách chờ permit cũng phải không chiếm hết worker cần chạy phần giải phóng.

## 10. Capacity planning và giới hạn downstream

Số worker không nên được chọn chỉ theo số core hoặc số request đồng thời mong muốn. Hãy xác định bottleneck và resource budget của từng dependency.

### CPU-bound

Với computation thuần CPU, bắt đầu từ parallelism gần số CPU core/quota hữu ích. Thêm worker khi CPU đã bão hòa thường tăng context switching, contention và cache miss.

### I/O-bound

I/O-bound task có thể chờ nhiều, nhưng downstream vẫn có capacity hữu hạn. Nếu database pool có 20 connection, tạo 500 worker gọi database không biến database thành hệ thống 500-way concurrency. Dùng bulkhead/concurrency limit tương ứng connection pool, quota và latency.

### Fan-out và fan-in

Một parent fan-out tới nhiều child có thể tạo burst task lớn. Giới hạn số child in-flight theo từng parent và toàn hệ thống; khi fan-in, gom kết quả bất đồng bộ và xác định partial failure/timeout.

### Backpressure phải truyền tới source

Nếu queue gần đầy, producer cần giảm tốc hoặc dừng phát. Nếu chỉ thêm queue trung gian, overload sẽ chuyển sang một buffer khác. Theo dõi queue age, in-flight count và source lag để xác định backpressure có thực sự truyền ngược hay không.

## 11. ForkJoinPool và work stealing

`ForkJoinPool` phù hợp với task CPU-bound có thể chia nhỏ thành subtasks. Work stealing cho phép worker rảnh lấy task từ deque của worker bận. Nhưng work stealing không thể chạy child nếu tất cả worker đang block trong một dependency không được pool nhận diện.

### Tránh blocking join trong fixed pool

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public final class ForkJoinSum {
    static long sum(long[] values, int threshold) {
        if (threshold <= 0) {
            throw new IllegalArgumentException("threshold must be positive");
        }
        ForkJoinPool pool = new ForkJoinPool();
        try {
            return pool.invoke(new SumTask(values, 0, values.length, threshold));
        } finally {
            pool.shutdown();
        }
    }

    static final class SumTask extends RecursiveTask<Long> {
        private final long[] values;
        private final int start;
        private final int end;
        private final int threshold;

        SumTask(long[] values, int start, int end, int threshold) {
            this.values = values;
            this.start = start;
            this.end = end;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            if (end - start <= threshold) {
                long sum = 0;
                for (int i = start; i < end; i++) sum += values[i];
                return sum;
            }
            int middle = start + (end - start) / 2;
            SumTask left = new SumTask(values, start, middle, threshold);
            SumTask right = new SumTask(values, middle, end, threshold);
            left.fork();
            long rightResult = right.compute();
            return left.join() + rightResult;
        }
    }
}
```

Ví dụ task fork/join phù hợp với computation chia nhỏ và join kết quả của subtasks. `ForkJoinTask.join()` được pool thiết kế để phối hợp work-stealing; nó khác việc gọi `Future.get()` trên task con được submit vào một fixed thread pool tùy ý. Không dùng nó như lý do để block tùy tiện trên remote I/O hoặc future ngoài pool.

### ManagedBlocker

Nếu ForkJoin worker buộc phải thực hiện blocking operation, `ForkJoinPool.ManagedBlocker` cho phép pool biết worker sắp block và có thể bù parallelism trong một số điều kiện. Đây không phải bảo đảm vô hạn worker và không sửa được dependency cycle, lock deadlock hoặc downstream saturation. Ưu tiên tách blocking I/O ra executor riêng khi kiến trúc cho phép.

## 12. CompletableFuture: các bẫy thường gặp

### Quên truyền executor

Các method `*Async` không nhận executor thường dùng default asynchronous facility, thường là `ForkJoinPool.commonPool()`. Một workload blocking có thể chiếm worker dùng chung với các tác vụ khác trong JVM.

```java
CompletableFuture.supplyAsync(this::blockingDatabaseCall);
```

Khi workload có blocking hoặc capacity riêng, truyền executor tường minh:

```java
CompletableFuture.supplyAsync(this::blockingDatabaseCall, ioExecutor);
```

### Nhầm thenApply với thenApplyAsync

`thenApply` có thể chạy continuation trên thread hoàn tất stage trước đó hoặc thread đăng ký continuation nếu stage đã hoàn tất. `thenApplyAsync` schedule continuation bất đồng bộ, dùng default pool nếu không truyền executor. Chọn theo chi phí và loại công việc, không thêm `Async` máy móc cho mọi stage.

### Nested future và join

Nếu callback trả về future, `thenCompose` thường đúng hơn `thenApply(...future...).join()`. Không tạo nested future rồi block để flatten.

### Không dùng common pool như tài nguyên vô hạn

Common pool được chia sẻ trong JVM. Một thư viện khác hoặc parallel stream có thể cạnh tranh cùng worker. Không đưa blocking task dài vào common pool nếu không kiểm soát tác động tới các workload khác.

## 13. Virtual threads không sửa được dependency cycle

Virtual threads của Java giúp scale nhiều blocking task bằng cách giảm chi phí gắn một task với platform thread. Chúng có thể phù hợp với I/O-bound code vẫn dùng API blocking, nhưng không làm cho mọi mô hình chờ trở nên an toàn.

- Nếu parent virtual thread chờ child mà scheduler/queue/admission policy không cho child chạy, dependency vẫn có thể kẹt.
- Nếu mọi request cùng chờ một downstream service đã hết capacity, virtual threads có thể làm số request chờ tăng rất lớn.
- Database connection, semaphore, rate limit và memory vẫn hữu hạn.
- Lock cycle vẫn là lock cycle; virtual thread không phá vòng chờ.
- Cần giới hạn concurrent operation và timeout theo downstream budget.

Virtual threads giảm chi phí thread, không tăng capacity của database/broker/API và không thay thế backpressure.

## 14. Timeout và cancellation: bảo vệ hệ thống, không chữa gốc

Timeout hữu ích để giải phóng request đang chờ quá lâu và bảo vệ SLA, nhưng nếu child không có cơ hội chạy thì timeout chỉ khiến parent bỏ cuộc sau một khoảng thời gian. Nếu retry ngay lập tức, hệ thống có thể tạo retry storm và làm pool quá tải hơn.

### `get(timeout)`

`Future.get(timeout)` dừng chờ khi hết thời gian và ném `TimeoutException`; nó không tự động hủy task. Nếu muốn hủy, phải gọi `cancel(...)` và task phải hỗ trợ interruption/cancellation.

### `orTimeout`

`CompletableFuture.orTimeout(...)` hoàn tất future bằng exceptional completion khi quá hạn. Nó không bảo đảm underlying operation bị interrupt hoặc dừng; cancellation cần được nối với client/connector cụ thể.

### Cancellation propagation

- Khi parent bị cancel, xác định child nào cần cancel và child nào được dùng chung.
- Không hủy future chia sẻ bởi nhiều parent nếu chỉ một consumer timeout.
- Dùng timeout riêng cho từng dependency và tổng deadline cho request.
- Dùng retry budget, exponential backoff và jitter; tránh retry đồng bộ ngay khi timeout.
- Đảm bảo finally/close giải phóng permit, connection và temporary resource.

## 15. Chẩn đoán từ metrics và thread dump

### Metrics của executor

Theo dõi theo pool:

| Metric | Dấu hiệu đáng chú ý |
| --- | --- |
| `pool_size` / `active_count` | Active count bằng max worker trong thời gian dài. |
| `queue_size` / `queue_remaining` | Queue có child task nhưng không được lấy ra. |
| `completed_task_count` | Tăng rất chậm hoặc đứng yên trong khi queue còn việc. |
| `rejected_task_count` | Child submit bị reject do bounded queue đầy hoặc pool shutdown. |
| `task_wait_seconds` | Task chờ lâu trước khi bắt đầu chạy. |
| `task_run_seconds` | Task chạy lâu; cần phân biệt compute với block. |
| `in_flight` | Số task được nhận nhưng chưa hoàn tất tăng liên tục. |

Không kết luận starvation chỉ từ `active_count == max`. Pool có thể bận xử lý CPU hợp lệ. Kết hợp queue, completion rate, thread state và stack trace.

### Thread dump

Lấy hai hoặc ba thread dump cách nhau vài giây. Tìm các stack lặp lại tại:

- `FutureTask.get()` hoặc `CompletableFuture.join()`.
- `CountDownLatch.await()`, `Semaphore.acquire()` hoặc `LockSupport.park()`.
- Blocking HTTP/JDBC/socket call trong executor dùng chung.
- Callback đang chờ event loop hoặc executor khác.
- Thread giữ lock trong khi chờ một task cần lock đó.

Nếu tất cả worker của cùng pool có stack chờ future, hãy xác định future nào chưa complete và task nào có trách nhiệm complete nó. Kiểm tra task đó đang queue ở pool nào.

### Logging hữu ích

Log có cấu trúc nên ghi `executorName`, `taskType`, `parentTaskId`, `dependencyId`, `queueWaitMs`, `runTimeMs`, `outcome` và `requestId`. Không dùng task/request ID làm metric label có cardinality cao; để ID trong log/trace.

### Dấu hiệu phân biệt nhanh

- **Starvation:** worker đều chờ dependency; queue còn child; completed count đứng.
- **Saturation nhưng còn tiến triển:** worker bận, completed count vẫn tăng; queue có thể tăng.
- **Lock deadlock:** thread dump chỉ rõ monitor owner/waiter cycle.
- **Downstream chậm:** stack ở I/O; remote latency/pool pending tăng và timeout xuất hiện.
- **Livelock:** worker chạy/retry liên tục nhưng successful completion thấp.

## 16. Ví dụ Java: pipeline bất đồng bộ không chiếm worker để chờ

Ví dụ dưới đây thể hiện một chuỗi validate → blocking lookup → CPU render. Mỗi loại công việc được schedule trên executor phù hợp; parent trả về `CompletableFuture` và không gọi `get()`/`join()` ở bên trong worker.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncDataflow {
    record Request(String id) {}
    record ValidatedRequest(String id) {}
    record Data(String id, String payload) {}
    record View(String id, String summary) {}

    static ValidatedRequest validate(Request request) {
        if (request.id() == null || request.id().isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        return new ValidatedRequest(request.id());
    }

    static Data load(ValidatedRequest request) {
        // Đại diện cho một blocking database/API call.
        return new Data(request.id(), "payload-for-" + request.id());
    }

    static View render(Data data) {
        return new View(data.id(), data.payload().toUpperCase());
    }

    static CompletableFuture<View> process(
            Request request, Executor cpuExecutor, Executor ioExecutor) {
        return CompletableFuture
                .supplyAsync(() -> validate(request), cpuExecutor)
                .thenCompose(valid -> CompletableFuture.supplyAsync(
                        () -> load(valid), ioExecutor))
                .thenApplyAsync(AsyncDataflow::render, cpuExecutor);
    }
}
```

Caller nhận future và tiếp tục orchestration. Nếu caller cũng là worker của cùng pool, caller không nên gọi `join()` ngay; hãy trả future về tầng trên hoặc nối thêm continuation. Với production, thêm timeout, cancellation, metrics và error mapping ở boundary.

Queue I/O ở ví dụ có giới hạn; khi đầy, `supplyAsync` có thể ném `RejectedExecutionException` ngay lúc schedule và future chain cần được xử lý như một lỗi admission. Đóng cả hai executor theo lifecycle của ứng dụng, không tạo pool mới cho từng event/request.

## 17. `newFixedThreadPool` và queue không giới hạn

`Executors.newFixedThreadPool(n)` dùng số worker cố định và một queue không giới hạn. Điều đó không ngăn starvation: khi mọi worker block chờ child, child vẫn nằm trong queue. Queue không giới hạn còn có thể làm backlog tăng đến khi heap cạn nếu producer tiếp tục submit.

Bounded queue làm overload hiện rõ qua rejection, nhưng không tự chữa dependency cycle. Nếu child submit bị reject, parent phải xử lý lỗi và giải phóng resource; retry ngay trong cùng worker có thể lặp lại tình trạng cạn pool.

### Không biến rejection thành retry đệ quy

Khi `RejectedExecutionException` xuất hiện, không nên catch rồi submit lại ngay vào cùng executor trong vòng lặp. Cách đó giữ worker bận và làm queue không có cơ hội phục hồi. Thay vào đó, propagate failure, giảm demand, retry có backoff từ scheduler riêng hoặc route sang durable queue có capacity.

## 18. Kiểm thử và phòng ngừa

### Test tái hiện có timeout

- Dùng pool nhỏ (1–2 worker) để phơi bày dependency blocking.
- Dùng `CountDownLatch`/barrier để điều khiển thứ tự chạy thay vì dựa vào `sleep`.
- Dùng timeout để test không treo vô hạn; luôn `shutdownNow()` và `awaitTermination()` trong `finally`.
- Xác minh parent không hoàn tất trong cấu hình lỗi và hoàn tất trong cấu hình đã sửa.
- Kiểm tra child queue, active worker và completion count trong test integration.

### Stress và load test

- Chạy concurrency bằng hoặc lớn hơn worker count để kích hoạt trường hợp mọi worker đều là parent.
- Tăng fan-out và độ trễ child; đo queue wait, task completion và tail latency.
- Làm downstream chậm có kiểm soát để kiểm tra backpressure và timeout.
- Kiểm tra bounded queue rejection, retry budget và cancellation propagation.
- Chạy test khi executor đang shutdown để xác minh task submit mới được xử lý rõ ràng.

### Static review

Tìm các lời gọi sau bên trong task/callback chạy trên executor:

- `Future.get()` / `CompletableFuture.join()`.
- `CountDownLatch.await()` / `Semaphore.acquire()`.
- `BlockingQueue.take()` / `put()`.
- `Thread.sleep()` trong đường xử lý request.
- Synchronous HTTP/JDBC/file I/O trên CPU pool hoặc event loop.
- Callback gọi ngược vào cùng executor rồi chờ callback đó.

Không phải mọi lời gọi đều sai. Reviewer cần lần theo executor và dependency được chờ, xác định có worker độc lập để chạy phần việc đó hay không.

### Những điều nên đưa vào coding guideline

1. Không submit child vào cùng bounded executor rồi block chờ child trong worker.
2. Dùng `thenCompose`/`allOf` để biểu diễn dependency bất đồng bộ.
3. Ghi rõ executor cho CPU và blocking I/O; không mặc định common pool phù hợp mọi việc.
4. Giới hạn admission, queue và downstream concurrency.
5. Không block event loop hoặc thread điều phối graph.
6. Có timeout, cancellation và retry budget ở từng dependency.
7. Gắn tên thread theo stage/pool và xuất executor metrics.
8. Có test saturation/starvation với pool nhỏ và barrier xác định.


## 19. Checklist khi gặp pipeline không tiến triển

**Khoanh vùng**

- [ ] Xác định stage/executor đầu tiên ngừng tạo progress.
- [ ] Xem worker active, queue size, queue age và completed task count.
- [ ] Lấy nhiều thread dump cách nhau vài giây.
- [ ] Tìm stack đang block tại `get`, `join`, `await`, `park` hoặc I/O.
- [ ] Xác định task/future đang được chờ và executor phải chạy nó.

**Sửa dependency**

- [ ] Thay submit-then-wait bằng composition bất đồng bộ nếu phù hợp.
- [ ] Không block event loop hoặc worker cần cho child.
- [ ] Tách CPU/I/O executor khi cần isolation.
- [ ] Kiểm tra không có dependency vòng giữa nhiều executor.
- [ ] Chọn rejection/backpressure policy phù hợp với thread submit.

**Giữ capacity an toàn**

- [ ] Bounded queue và giới hạn in-flight/admission.
- [ ] Concurrency không vượt connection pool/rate limit/downstream capacity.
- [ ] Timeout/cancellation có propagation rõ.
- [ ] Retry có backoff, jitter và budget.
- [ ] Metrics có queue wait, run time, active, rejected và completed count.

**Xác minh**

- [ ] Test với pool 1–2 worker và nhiều parent task.
- [ ] Test queue full, child rejection, timeout và shutdown.
- [ ] Xác minh progress tiếp tục và không tạo backlog vô hạn.
- [ ] Đo p95/p99 latency và successful completion rate sau khi sửa.

## 20. Các anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Hướng thay thế |
| --- | --- | --- |
| Submit child vào cùng pool rồi `get()`/`join()` | Parent chiếm worker cần cho child | `thenCompose`, callback hoặc orchestration ngoài pool. |
| Dùng `supplyAsync` rồi block trong supplier | Async chỉ đổi nơi chạy; dependency vẫn blocking | Nối future thành chain bất đồng bộ. |
| Chạy blocking I/O trên event loop | Event loop không dispatch được completion/callback | Dedicated blocking executor hoặc non-blocking client. |
| Dùng common pool cho mọi workload | Workload blocking có thể làm đói tác vụ khác | Executor riêng, capacity và ownership rõ. |
| Dùng fixed pool với queue không giới hạn | Backlog/heap tăng, latency bị che giấu | Bounded queue và admission control. |
| Retry ngay khi submit bị reject | Worker tiếp tục bận và tạo vòng overload | Propagate rejection, backoff từ scheduler riêng. |
| Tăng worker vô hạn | Downstream và memory vẫn hữu hạn | Bulkhead, semaphore/async permit và quota. |
| Chỉ thêm timeout | Lỗi gốc còn đó, retry có thể khuếch đại tải | Sửa dependency graph và giới hạn retry. |
| Giữ lock khi chờ future | Có thể tạo lock cycle kết hợp pool starvation | Không block trong critical section; tách state ownership. |
| Nghĩ virtual thread loại bỏ mọi deadlock | Dependency cycle và downstream limit vẫn tồn tại | Giữ bounded admission và async dependency rõ ràng. |

## 21. Quy trình review một đoạn code bất đồng bộ

Khi review operator hoặc service chạy trên executor, lần theo các bước:

1. **Xác định execution context:** code chạy trên event loop, CPU pool, I/O pool hay caller thread?
2. **Liệt kê blocking point:** `get`, `join`, `await`, blocking queue, lock, semaphore hoặc I/O.
3. **Lần theo completion path:** future/message đang chờ được hoàn tất bởi task/callback nào?
4. **Xác định executor của dependency:** task hoàn tất có cần chính pool đang bị chiếm không?
5. **Đếm worker tối đa có thể bị giữ:** có tình huống `P` parent cùng block trên pool `P` worker không?
6. **Kiểm tra queue policy:** unbounded, bounded, reject, caller-runs hay block submit?
7. **Kiểm tra cancellation/error:** timeout có dừng child không, rejection có được propagate không?
8. **Kiểm tra capacity downstream:** concurrency có vượt database pool/rate limit không?
9. **Đề xuất composition:** dùng `thenCompose`, `allOf`, event/callback hoặc orchestration độc lập.
10. **Thêm test saturation:** dùng pool nhỏ và barrier để chứng minh dependency vẫn tiến triển.

### Câu hỏi review nhanh

> Nếu tất cả worker của executor này cùng dừng ở dòng chờ hiện tại, task nào sẽ chạy để làm future hoàn tất?

Nếu không chỉ ra được một worker/resource độc lập có thể chạy task đó, thiết kế có nguy cơ starvation deadlock.

## 22. Bài tập tự kiểm tra

**Câu 1.** Pool có 4 worker. Bốn parent task cùng submit child vào pool đó rồi gọi `join()`. Vì sao graph có thể dừng?

**Đáp án:** Cả bốn worker bị parent chiếm và chờ child; bốn child nằm trong queue và không còn worker để chạy.

**Câu 2.** Đổi `Future.get()` thành `CompletableFuture.join()` có sửa starvation không?

**Đáp án:** Không. Cả hai đều chờ đồng bộ; cần thay dependency bằng composition bất đồng bộ hoặc bảo đảm worker độc lập.

**Câu 3.** Vì sao `supplyAsync` không tự bảo đảm task chain an toàn?

**Đáp án:** Supplier vẫn có thể block chờ future khác cần cùng executor; tên Async không loại bỏ dependency blocking.

**Câu 4.** `thenCompose` khác `thenApply` ở điểm nào?

**Đáp án:** `thenApply` biến đổi kết quả đồng bộ; `thenCompose` nối một stage trả về future khác và làm phẳng nested future.

**Câu 5.** `allOf(a, b, c).thenApply(...)` có thể dùng `join()` trên a/b/c trong callback không?

**Đáp án:** Có, vì callback chỉ chạy sau khi tất cả future đã hoàn tất; cần vẫn xử lý exceptional completion và partial result.

**Câu 6.** Vì sao tách CPU pool và I/O pool chưa đủ?

**Đáp án:** Nếu parent trong I/O pool vẫn block chờ child cùng I/O pool, pool đó vẫn cạn; dependency phải được composition đúng và concurrency phải có giới hạn.

**Câu 7.** Queue của `newFixedThreadPool` có đặc điểm gì và rủi ro gì?

**Đáp án:** Dùng queue không giới hạn; child vẫn bị kẹt sau parent nếu mọi worker block, và backlog có thể tăng đến cạn heap.

**Câu 8.** Vì sao không nên dùng `CallerRunsPolicy` trên event loop?

**Đáp án:** Khi queue đầy, event loop có thể phải chạy task ngay trên thread submit, làm block dispatch và các callback khác.

**Câu 9.** `orTimeout` có chắc chắn dừng underlying HTTP/database call không?

**Đáp án:** Không. Nó hoàn tất future exceptional; cần nối cancellation tới client/connector cụ thể.

**Câu 10.** Dấu hiệu nào giúp phân biệt starvation với CPU saturation?

**Đáp án:** Starvation thường có worker chờ ở `get/join/park`, queue còn child và completion đứng; CPU saturation có worker RUNNABLE, CPU cao và vẫn có progress.

## Ghi nhớ

- Starvation deadlock xảy ra khi parent task giữ hết worker trong lúc chờ child task cần chính executor đó.
- `Future.get()` và `CompletableFuture.join()` đều blocking; đổi API không sửa dependency cycle.
- `supplyAsync` chỉ schedule supplier; supplier vẫn có thể làm cạn pool nếu chờ đồng bộ.
- Dùng `thenCompose`, `thenApply`, `allOf` và callback để biểu diễn dependency mà không giữ worker chờ.
- Không block event loop; tách CPU/I/O workload khi cần và giới hạn admission theo downstream capacity.
- Bounded queue làm overload rõ hơn nhưng không tự chữa starvation; xử lý rejection và backpressure có chủ đích.
- ForkJoin/work stealing phù hợp với task CPU có thể chia nhỏ; blocking I/O và virtual threads vẫn cần resource budget.
- Timeout/cancellation bảo vệ SLA nhưng phải propagate tới underlying operation; retry cần budget và backoff.
- Chẩn đoán bằng thread dump, executor active/queue/completed/rejected metrics và wait-for graph.
- Test với pool nhỏ, barrier xác định, timeout và shutdown trong `finally` để ngăn test treo.

Một executor chỉ tiến triển khi còn worker có thể chạy phần việc đang được chờ. Trước khi gọi `get()` hoặc `join()` trong task, hãy xác định **ai sẽ chạy dependency đó nếu mọi worker khác cũng đang chờ**. Nếu câu trả lời vẫn là chính pool đang bị chiếm, hãy chuyển sang composition bất đồng bộ hoặc thiết kế lại resource boundary.
