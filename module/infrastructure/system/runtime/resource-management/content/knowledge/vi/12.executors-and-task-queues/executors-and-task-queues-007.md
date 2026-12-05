# Tránh deadlock khi tác vụ trong pool chờ tác vụ cùng pool

## 1. Vấn đề: worker chờ task con do chính pool của mình thực thi

Executor giúp ứng dụng giới hạn và tái sử dụng thread để chạy tác vụ bất đồng bộ. Tuy nhiên, executor có số worker hữu hạn. Nếu tất cả worker đang chạy các task cha, rồi mỗi task cha lại gửi task con vào chính executor đó và chặn để chờ kết quả, các task con có thể không bao giờ được chạy.

Tình huống này thường được gọi là **thread-starvation deadlock** hoặc **thread-pool starvation**. Nó có thể xảy ra ngay cả khi không có hai lock nào khóa chéo nhau. Các worker đều đang tồn tại nhưng bị chiếm bởi task đang chờ; công việc cần thiết để giải phóng chúng lại nằm trong queue của chính pool.

Ví dụ đơn giản nhất là một executor chỉ có một worker:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

Future<String> parent = pool.submit(() -> {
    Future<String> child = pool.submit(() -> "done");
    return child.get();
});

String result = parent.get();
~~~

Worker duy nhất bắt đầu chạy task cha. Task cha gửi task con vào queue rồi gọi get(). Worker bị block tại get(), trong khi task con cần worker của cùng pool để chạy. Không còn worker rảnh để lấy task con khỏi queue, vì vậy task cha không thể hoàn tất.

Vấn đề không nằm ở việc Future hoặc ExecutorService tự nhiên bị lỗi. Vấn đề nằm ở quan hệ phụ thuộc giữa task và capacity của executor.

## 2. Cơ chế starvation deadlock

Với pool có N worker, tình huống tổng quát xảy ra khi N worker đều chạy task cha và mỗi task cha chờ một task con được gửi vào cùng pool.

~~~mermaid
flowchart TD
    A[Pool có N worker] --> B[N task cha chiếm hết worker]
    B --> C[Mỗi task cha submit task con vào cùng pool]
    C --> D[Task con nằm trong queue]
    D --> E[N task cha block chờ Future]
    E --> F[Không còn worker rảnh để chạy task con]
    F --> G[Queue không được drain]
    G --> H[Task cha không thể tiếp tục]
~~~

Điều kiện cốt lõi là:

- Worker capacity đang bị chiếm hết bởi các task cha.
- Các task cha cần kết quả từ task con hoặc task phụ.
- Task con chỉ có thể chạy trên cùng pool đang bị chiếm.
- Task cha giữ worker trong lúc chờ thay vì nhường quyền thực thi.

Nếu chỉ một task cha đang chờ và vẫn còn worker rảnh, task con có thể chạy bình thường. Nhưng nếu số task cha chặn đồng thời bằng hoặc vượt số worker khả dụng, pool có thể bị starvation.

### 2.1. Không cần khóa monitor mới xảy ra deadlock

Deadlock cổ điển thường được mô tả bằng chu trình chờ tài nguyên khóa: thread A giữ lock X và chờ lock Y, trong khi thread B giữ Y và chờ X.

Thread-starvation deadlock khác ở chỗ tài nguyên bị cạn là **worker slot**. Các task cha giữ slot trong lúc chờ task con; task con cần slot để chạy. Không nhất thiết có monitor lock nào bị giữ.

Vì vậy, công cụ phát hiện deadlock dựa trên monitor hoặc ownable synchronizer có thể không báo cáo tình huống này. Thread dump có thể cho thấy nhiều worker đang WAITING trong Future.get(), CompletableFuture.join() hoặc CountDownLatch.await(), trong khi queue của executor vẫn chứa task chưa được chạy.

## 3. Ví dụ với fixed thread pool

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class NestedTaskExample {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<String> first = pool.submit(() -> {
                Future<String> child = pool.submit(() -> "child-1");
                return child.get();
            });

            Future<String> second = pool.submit(() -> {
                Future<String> child = pool.submit(() -> "child-2");
                return child.get();
            });

            System.out.println(first.get());
            System.out.println(second.get());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

Hai task cha chiếm cả hai worker. Mỗi task cha gửi một task con vào queue rồi block trong get(). Cả hai task con đều không có worker để chạy.

Ví dụ dùng shutdownNow() trong finally để process thử kết thúc thay vì treo mãi. Lệnh này không phải cách sửa starvation; nó chỉ giúp ví dụ có đường kết thúc khi task bị interrupt và xử lý interruption phù hợp. Trong code thật, task đang block phải có chính sách cancellation rõ ràng.

### 3.1. Điều gì xảy ra với N task cha?

Giả sử pool có 8 worker và 8 task cha được chạy đồng thời. Mỗi task cha gửi một task con vào cùng pool rồi chờ Future.get(). Tất cả 8 worker bị giữ bởi task cha. Tám task con nằm trong queue và không thể bắt đầu.

Tăng queue capacity không giải quyết vấn đề. Queue lớn hơn chỉ cho phép nhiều task con chờ hơn. Tăng maxPoolSize cũng không phải lời giải chắc chắn nếu executor không có cơ hội mở rộng hoặc mọi worker bổ sung tiếp tục bị chiếm bởi task cha.

## 4. Cách ThreadPoolExecutor xử lý worker và queue

Để chẩn đoán chính xác, cần hiểu thứ tự quyết định của ThreadPoolExecutor khi nhận task:

1. Nếu số worker hiện tại nhỏ hơn corePoolSize, executor cố tạo worker mới chạy task.
2. Khi đã có ít nhất corePoolSize worker, executor thử đưa task vào queue.
3. Nếu queue không nhận được task, executor mới thử tạo worker cho tới maximumPoolSize.
4. Nếu không thể queue hoặc tạo thêm worker, executor áp dụng RejectedExecutionHandler.

Điểm này quan trọng vì một queue không giới hạn thường làm maximumPoolSize gần như không có tác dụng trong điều kiện bình thường. Khi queue luôn nhận được task, executor có xu hướng giữ worker quanh corePoolSize thay vì mở rộng tới maximumPoolSize.

Ví dụ Executors.newFixedThreadPool(n) dùng số worker cố định và queue không giới hạn. Vì vậy, task con được submit khi tất cả worker đang bận thường được xếp hàng, không làm pool tự tăng worker để xử lý nested task.

| Cấu hình | Hành vi khi worker bận | Rủi ro liên quan |
|---|---|---|
| Fixed pool + unbounded queue | Task mới xếp vào queue | Task con có thể chờ vô hạn khi mọi worker cha block |
| ThreadPoolExecutor + bounded queue | Queue đầy thì có thể mở thêm worker tới max | Vẫn starvation nếu toàn bộ worker tối đa đều block |
| SynchronousQueue + pool có max lớn | Task không được lưu queue; executor có thể tạo worker mới hoặc reject | Có thể tạo quá nhiều thread nếu max không giới hạn hợp lý |
| Bounded queue + AbortPolicy | Khi queue đầy và không tạo thêm worker được thì reject | Caller phải xử lý rejection rõ ràng |

Không nên dựa vào việc tăng maximumPoolSize để sửa thiết kế phụ thuộc vòng. Khi số task cha tăng hoặc task con tiếp tục tạo task cháu, nhu cầu worker có thể tăng không giới hạn.

## 5. Các dạng code dễ gây starvation

Những lời gọi sau có thể giữ worker trong lúc chờ:

- Future.get() hoặc get(timeout).
- CompletableFuture.join() hoặc get().
- CountDownLatch.await().
- CyclicBarrier.await() khi các participant cần worker cùng pool.
- BlockingQueue.take() hoặc poll() không timeout nếu phần tử chỉ được tạo bởi task cùng pool.
- Semaphore.acquire() khi permit chỉ được trả bởi task cần chạy trong cùng pool.
- Gọi API đồng bộ của một service nội bộ mà service đó lại gửi task vào cùng executor và chờ.

Các API này không sai tự thân. Chúng chỉ nguy hiểm khi thread đang block giữ capacity cần thiết để hoàn tất điều kiện mà nó đang chờ.

### 5.1. Nested submit rồi get

~~~java
Future<Result> outer = executor.submit(() -> {
    Future<Part> inner = executor.submit(this::calculatePart);
    Part part = inner.get();
    return combine(part);
});
~~~

Nếu outer task chạy trên executor và mọi worker đều thực hiện cùng pattern, pool có thể bị starvation.

### 5.2. Chờ CountDownLatch được mở bởi task cùng pool

~~~java
Future<?> parent = executor.submit(() -> {
    CountDownLatch latch = new CountDownLatch(1);

    executor.submit(() -> {
        performWork();
        latch.countDown();
    });

    latch.await();
});
~~~

Nếu tất cả worker đều chạy parent theo cách này, task thực hiện countDown() nằm trong queue và latch không bao giờ được mở.

### 5.3. Chờ task qua CompletableFuture

~~~java
CompletableFuture<Result> parent = CompletableFuture.supplyAsync(() -> {
    CompletableFuture<Part> child =
        CompletableFuture.supplyAsync(this::calculatePart, executor);

    return child.join();
}, executor);
~~~

join() vẫn là thao tác chờ đồng bộ. Dùng CompletableFuture không tự động làm code bất đồng bộ nếu task đang chạy trên executor lại gọi join() để đợi một stage cần cùng executor.

## 6. Giải pháp ưu tiên: ghép nối bất đồng bộ thay vì block worker

Nếu một task cần kết quả của task khác, hãy biểu diễn quan hệ phụ thuộc bằng composition để task hiện tại hoàn tất và trả quyền sử dụng worker, thay vì giữ worker trong lúc chờ.

Với CompletableFuture, có thể dùng thenCompose() để nối một stage trả về future khác:

~~~java
CompletableFuture<Response> response =
    CompletableFuture.supplyAsync(
        this::loadInput,
        ioExecutor
    ).thenCompose(input ->
        CompletableFuture.supplyAsync(
            () -> calculate(input),
            cpuExecutor
        )
    ).thenApply(this::toResponse);
~~~

Ở đây:

- Stage đầu đọc input trên ioExecutor.
- Khi hoàn tất, thenCompose() tạo stage tính toán trên cpuExecutor.
- Không có worker nào gọi get() hoặc join() để chờ stage tiếp theo.
- Caller có thể nhận Future và quyết định chờ ở ranh giới phù hợp, ví dụ thread request hoặc API bất đồng bộ.

Nếu các stage cùng dùng một executor, composition vẫn có thể hoạt động vì stage trước hoàn tất và trả worker trước khi stage sau cần chạy. Tuy nhiên, cần tránh đưa blocking operation vào các continuation và cần đánh giá cách executor thực thi continuation.

### 6.1. thenApply và thenCompose khác nhau

- thenApply() biến kết quả A thành kết quả B.
- thenCompose() biến kết quả A thành một CompletionStage<B> rồi làm phẳng stage lồng nhau thành CompletionStage<B>.

Nếu hàm tiếp theo trả về CompletableFuture, thenCompose() thường phù hợp để biểu diễn dependency mà không block.

### 6.2. Async và non-async continuation

thenApply()/thenCompose() có thể chạy continuation trên thread hoàn tất stage trước đó hoặc caller đăng ký continuation, tùy thời điểm và trạng thái completion.

Các biến thể thenApplyAsync()/thenComposeAsync() cho phép chỉ định executor để chạy continuation bất đồng bộ. Chọn executor rõ ràng khi continuation có công việc đáng kể hoặc cần tách CPU và I/O.

Không dùng common ForkJoinPool một cách vô thức cho blocking I/O. Executor cần phù hợp với loại công việc và chính sách tài nguyên của ứng dụng.

## 7. Giải pháp: tách executor theo vai trò

Một cách khác là tách task orchestration và task con sang các executor khác nhau, có ngân sách độc lập.

Ví dụ:

~~~java
ExecutorService orchestrationPool =
    Executors.newFixedThreadPool(8);

ExecutorService childPool =
    Executors.newFixedThreadPool(16);

Future<Result> result = orchestrationPool.submit(() -> {
    Future<Part> child = childPool.submit(this::calculatePart);
    Part part = child.get();
    return combine(part);
});
~~~

Ở đây task cha giữ worker của orchestrationPool trong khi chờ childPool. Child task vẫn có worker riêng để chạy. Tuy vậy, giải pháp này chỉ an toàn nếu dependency không tạo vòng chờ ngược lại.

Nếu childPool cũng submit ngược task vào orchestrationPool rồi chờ, hai pool có thể tạo chu trình phụ thuộc ở cấp hệ thống. Hãy vẽ dependency graph giữa các executor và tránh các cạnh chờ tạo thành chu trình.

### 7.1. Tách pool theo loại tài nguyên

Các pool thường được tách theo loại công việc:

| Executor | Loại công việc | Giới hạn cần phối hợp |
|---|---|---|
| CPU pool | Tính toán CPU-bound | CPU quota và số core hiệu dụng |
| I/O pool | I/O blocking | Socket, connection, file descriptor và dependency |
| Orchestration pool | Điều phối task, ghép kết quả | Số workflow đang hoạt động và queue |
| Scheduler | Tác vụ định kỳ ngắn | Số job đồng thời và thời gian chạy |
| Blocking adapter pool | Gọi thư viện đồng bộ khó thay đổi | Concurrency và timeout của dependency |

Tách pool không có nghĩa tạo thật nhiều pool. Mỗi pool có thread, stack, queue và lifecycle riêng. Chỉ tách khi có ranh giới tài nguyên hoặc isolation rõ ràng, đồng thời lập ngân sách tổng.

### 7.2. Không tạo pool mới cho từng request

Tạo một executor mới cho mỗi request có thể tránh một số quan hệ chia sẻ worker nhưng làm tăng thread count, native memory, scheduling và chi phí shutdown. Executor thường là tài nguyên có vòng đời của application hoặc component, không phải object tạo tùy tiện theo request.

## 8. Giải pháp: thiết kế task không cần chờ task con

Nếu một task cha chỉ điều phối công việc, có thể để nó tạo future rồi trả future ra ngoài thay vì tự chờ.

~~~java
CompletableFuture<Result> handle(Request request) {
    return CompletableFuture
        .supplyAsync(() -> prepare(request), cpuExecutor)
        .thenCompose(prepared ->
            CompletableFuture.supplyAsync(
                () -> fetchDetails(prepared),
                ioExecutor))
        .thenApply(this::buildResult);
}
~~~

Caller có thể kết hợp kết quả với response pipeline bất đồng bộ. Với HTTP framework hỗ trợ async response, không cần block request thread trong lúc chờ dependency.

Nếu API ngoài cùng bắt buộc đồng bộ, có thể chờ ở boundary được thiết kế riêng và có timeout, nhưng không nên để các worker của cùng pool vừa điều phối vừa chờ task con cần pool đó.

### 8.1. Dùng invokeAll hoặc CompletionService đúng phạm vi

invokeAll() và ExecutorCompletionService hữu ích khi một thread điều phối gửi nhiều task và thu kết quả. Nhưng nếu thread điều phối cũng là worker duy nhất hoặc chiếm hết worker của cùng pool, việc chờ kết quả vẫn có thể tạo starvation.

Hãy gọi thao tác chờ từ một orchestration thread không thuộc pool đang chạy task con, hoặc dùng composition bất đồng bộ.

## 9. Bounded queue và rejection là hàng rào bảo vệ

Queue không giới hạn có thể giữ số lượng task tùy ý, làm tăng heap, thời gian chờ và nguy cơ starvation. Bounded queue giúp giới hạn backlog và tạo điểm từ chối rõ ràng.

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    16,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Với cấu hình này:

- Tối đa 8 worker được duy trì theo core size.
- Khi queue đầy, executor có thể tăng worker tới 16.
- Khi queue đầy và đã đạt maximumPoolSize, task mới bị từ chối.
- Caller nhận RejectedExecutionException và phải xử lý theo chính sách.

Bounded queue bảo vệ memory và giới hạn backlog, nhưng không tự sửa nested blocking. Nếu 16 worker đều là task cha đang chờ task con, task con vẫn có thể bị kẹt trong queue hoặc bị reject.

### 9.1. Rejection policy

| Policy | Hành vi | Lưu ý |
|---|---|---|
| AbortPolicy | Ném RejectedExecutionException | Caller phải xử lý rõ |
| CallerRunsPolicy | Thread gọi execute chạy task | Có thể tạo backpressure nhưng thay đổi latency và ngữ cảnh thực thi |
| DiscardPolicy | Bỏ task mới | Chỉ phù hợp khi mất task được cho phép và có metric |
| DiscardOldestPolicy | Bỏ task đầu queue rồi thử submit lại | Có thể làm mất task cũ; cần semantics phù hợp |

CallerRunsPolicy đôi khi khiến task con được chạy ngay trên worker đang submit, nhờ đó tránh phải chờ một worker khác. Nhưng đây không phải cách sửa phổ quát: nó có thể làm đệ quy thực thi sâu, khiến request thread chạy việc nặng, thay đổi thread-local/context và phá vỡ giả định isolation. Không dùng rejection policy để che giấu dependency vòng.

## 10. Timeout và cancellation: cần thiết nhưng không thay thế thiết kế đúng

Dùng Future.get(timeout, unit) để giới hạn thời gian chờ có thể ngăn caller chờ vô hạn:

~~~java
try {
    return childFuture.get(500, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    childFuture.cancel(true);
    throw new ServiceUnavailableException("Child task timed out", timeout);
}
~~~

Timeout giới hạn thời gian caller chờ, nhưng không bảo đảm task con dừng ngay. cancel(true) chỉ yêu cầu interrupt. Task phải kiểm tra interruption hoặc gọi API blocking có hỗ trợ interrupt để kết thúc hợp tác.

Nếu task con vẫn chạy sau timeout, nó tiếp tục tiêu thụ worker và tài nguyên. Nếu task đã nằm trong queue, cancellation có thể đánh dấu Future cancelled nhưng queue có thể vẫn giữ task wrapper cho tới khi executor xử lý hoặc loại bỏ nó, tùy cấu hình và API.

### 10.1. Deadline xuyên suốt workflow

Một workflow nên có deadline chung, không cộng nhiều timeout độc lập vượt quá SLA. Ví dụ request có deadline 1 giây; task cha không nên chờ child 1 giây rồi tiếp tục chờ thêm dependency 1 giây.

Truyền deadline hoặc remaining budget xuống task con để mỗi bước chỉ dùng phần thời gian còn lại. Khi deadline hết, hủy task chưa cần chạy, dừng retry và giải phóng tài nguyên đã acquire.

### 10.2. Timeout không giải phóng worker bị block vĩnh viễn

Nếu task cha dùng get(timeout), worker sẽ được giải phóng sau khi timeout nếu code xử lý exception rồi thoát. Nhưng nếu task cha bỏ qua timeout hoặc block ở API không có timeout, worker có thể bị giữ vô hạn.

Ngay cả khi timeout có hiệu lực, hệ thống vẫn có thể liên tục tạo thêm task cha và task con, gây queue backlog. Timeout là guardrail về thời gian; cần kết hợp admission control, queue limit và composition không block.

## 11. ForkJoinPool và work stealing

ForkJoinPool được thiết kế cho các task nhỏ có thể chia thành subtask và join kết quả. Work-stealing cho phép worker rảnh lấy task từ queue của worker khác.

Đối với ForkJoinTask, phương thức fork()/join() và cơ chế quản lý của ForkJoinPool có thể giúp pool xử lý dependency tốt hơn so với một ThreadPoolExecutor thông thường. Tuy nhiên, không nên suy ra rằng mọi blocking operation đều an toàn.

- Gọi Future.get() trên I/O hoặc task tùy ý có thể block worker mà pool không biết cách bù worker.
- ForkJoinPool.ManagedBlocker có thể thông báo cho pool rằng worker sắp block, để pool có cơ hội tạo compensation thread.
- Compensation không vô hạn và không thay thế giới hạn tài nguyên.
- Nếu task tạo chu trình phụ thuộc logic hoặc chờ một sự kiện không bao giờ xảy ra, work stealing không thể tự sửa.

Dùng ForkJoinPool cho tác vụ phân rã/ghép kết quả phù hợp với mô hình fork/join. Với blocking I/O, cân nhắc executor riêng hoặc ManagedBlocker khi thật sự phù hợp.

## 12. Virtual thread có loại bỏ starvation deadlock không?

Virtual thread giúp tạo nhiều luồng logic với chi phí thấp hơn platform thread trong nhiều tình huống blocking. Khi virtual thread block ở các operation được JVM hỗ trợ, nó thường được unmount khỏi carrier platform thread, cho phép carrier chạy virtual thread khác.

Tuy nhiên, virtual thread không tự loại bỏ mọi deadlock:

- Nếu task A chờ kết quả task B nhưng B phụ thuộc lại A, vẫn có chu trình logic.
- Nếu tất cả task chờ một semaphore/connection/queue không bao giờ được giải phóng, virtual thread cũng không thể tự tạo tài nguyên downstream.
- Nếu code block trong native/foreign call hoặc synchronized region theo cách pin carrier ở các phiên bản/runtime tương ứng, khả năng multiplex có thể bị hạn chế.
- Database connection pool, file descriptor và rate limit vẫn có capacity hữu hạn.

Không dùng virtual thread như lý do bỏ giới hạn concurrency hoặc queue. Hãy giới hạn tài nguyên downstream bằng semaphore, connection pool hoặc admission control phù hợp, và tránh dependency vòng giữa task.

## 13. Phát hiện starvation trong production

Thread-pool starvation thường biểu hiện qua một tổ hợp tín hiệu:

- Active worker bằng pool size trong thời gian dài.
- Queue depth tăng hoặc không giảm.
- Completed task count đứng yên hoặc tăng rất chậm.
- Task age và queue wait time tăng.
- Request latency tăng, timeout hoặc rejection tăng.
- Thread dump cho thấy nhiều worker chờ Future, latch, join hoặc semaphore.
- Các task mà worker đang chờ vẫn nằm trong queue của chính pool.

### 13.1. Metric nên theo dõi

| Metric | Ý nghĩa | Dấu hiệu bất thường |
|---|---|---|
| pool_size | Số worker hiện có | Luôn chạm max mà throughput thấp |
| active_count | Worker đang thực thi | Bằng pool size trong thời gian dài |
| queue_depth | Task đang chờ | Tăng liên tục, không drain |
| oldest_task_age | Tuổi task chờ lâu nhất | Tăng vượt deadline |
| queue_wait_time | Thời gian trước khi task bắt đầu | p95/p99 tăng |
| task_duration | Thời gian thực thi | Tăng do blocking hoặc dependency chậm |
| completed_task_count | Số task hoàn tất | Không tăng dù queue có việc |
| rejected_task_count | Task bị từ chối | Tăng khi pool/queue bão hòa |
| timeout_count | Task/request hết hạn | Tăng cùng queue depth |

Metric nên gắn nhãn service, component và pool. Tránh label theo request ID hoặc user ID vì cardinality không giới hạn.

### 13.2. Đọc thread dump

Khi nghi starvation:

1. Lấy nhiều thread dump cách nhau một khoảng ngắn.
2. Lọc worker theo prefix của executor.
3. Tìm các stack frame ở FutureTask.get(), CompletableFuture.join(), CountDownLatch.await() hoặc các API chờ khác.
4. Kiểm tra xem nhiều worker có cùng chờ một loại task hay không.
5. Đối chiếu queue depth và task age của executor.
6. Xác định task được chờ có đang nằm trong queue của pool đó không.

Một thread dump đơn lẻ có thể chỉ bắt được trạng thái nhất thời. Nhiều dump giúp xác định worker có bị kẹt lâu hay chỉ đang chờ bình thường.

### 13.3. ThreadMXBean deadlock detection có giới hạn

ThreadMXBean.findDeadlockedThreads() tìm một số chu trình deadlock dựa trên monitor và ownable synchronizers. Nó không đảm bảo phát hiện starvation do executor queue.

Do đó, kết quả “không phát hiện deadlock” không chứng minh pool đang khỏe. Phải kiểm tra queue, active worker, completed task và stack trace.

## 14. Kiểm thử starvation một cách xác định

Không nên dùng sleep dài để hy vọng tái hiện race condition. Dùng CountDownLatch hoặc barrier để buộc các task cha chiếm hết worker trước khi gửi task con.

Một kịch bản kiểm thử:

1. Tạo fixed pool có N worker.
2. Submit N task cha.
3. Mỗi task cha báo hiệu đã vào bằng latch.
4. Sau khi tất cả N task cha vào, mỗi task submit một child vào cùng pool.
5. Mỗi parent chờ child với timeout ngắn để test không treo suite.
6. Xác nhận child không bắt đầu trước khi parent timeout/nhường worker.
7. Thay implementation bằng async composition hoặc executor tách biệt.
8. Xác nhận mọi child hoàn tất và queue drain.

Test nên kiểm tra cả trạng thái pool và kết quả task. Đảm bảo finally luôn shutdown executor để không để worker sống sau khi test kết thúc.

### 14.1. Test saturation không nên phụ thuộc timing mong manh

Dùng latch để xác nhận đủ parent đã chiếm worker trước khi cho phép chúng submit và chờ. Dùng timeout cho mọi await trong test. Không dựa vào Thread.sleep() để giả định một worker đã bắt đầu chạy.

Với bounded queue, kiểm tra cả trường hợp child bị reject. Rejection là một kết quả có thể quan sát được, khác với deadlock; caller phải có hành vi xử lý rõ ràng.

## 15. Chọn giải pháp theo tình huống

| Tình huống | Giải pháp ưu tiên | Lưu ý |
|---|---|---|
| Task cha chỉ ghép kết quả từ task con | CompletableFuture composition hoặc API async tương đương | Không gọi get()/join() bên trong worker |
| Orchestrator cần chờ tác vụ blocking | Dùng orchestration thread/pool riêng | Tránh dependency vòng giữa các pool |
| CPU task chia nhỏ thành subtasks | ForkJoinPool và ForkJoinTask | Không đưa blocking I/O tùy ý vào pool |
| Blocking library không thể chuyển async | Dedicated bounded blocking pool | Có timeout, queue limit và downstream limit |
| Queue tăng do tải vượt capacity | Admission control/backpressure/rejection | Không chỉ tăng queue vô hạn |
| Task con có thể chạy inline an toàn | Có thể xem xét execution policy phù hợp | Kiểm tra reentrancy, latency và context |
| Workflow cần deadline | Propagate deadline và cancellation | Interrupt là best effort, task cần hợp tác |

## 16. Những anti-pattern cần tránh

- **Submit vào cùng pool rồi get/join:** worker cha giữ capacity mà task con cần.
- **Dùng fixed pool như thể queue tự tăng worker:** fixed pool không mở rộng khi queue còn nhận task.
- **Tăng queue để chữa deadlock:** queue lớn hơn chỉ giữ thêm task đang chờ.
- **Tăng maxPoolSize vô hạn:** có thể đổi starvation thành thread explosion và native memory pressure.
- **Tạo executor cho mỗi request:** tăng thread, queue và chi phí lifecycle.
- **Chỉ đặt timeout mà không hủy/quan sát task:** task cũ có thể tiếp tục tiêu thụ tài nguyên.
- **Dùng CallerRunsPolicy như bản vá chung:** có thể làm caller chạy tác vụ nặng và gây reentrancy.
- **Cho task chờ latch được mở bởi task cùng pool:** worker có thể bị chiếm hết trước khi latch được mở.
- **Dùng common pool cho blocking I/O:** có thể làm ảnh hưởng các tác vụ không liên quan.
- **Tin rằng virtual thread loại bỏ mọi giới hạn:** downstream capacity và dependency cycle vẫn tồn tại.
- **Chỉ dùng ThreadMXBean deadlock detector:** starvation do queue có thể không được báo cáo.
- **Bỏ qua rejection và queue age:** hệ thống có thể âm thầm tích tụ backlog trước khi timeout.

## 17. Checklist thiết kế executor không tự khóa

- [ ] Task chạy trong pool không block chờ task con cần cùng pool.
- [ ] Dependency giữa các stage được biểu diễn bằng async composition khi có thể.
- [ ] Nếu cần blocking wait, task con chạy trên executor có capacity độc lập.
- [ ] Dependency graph giữa các pool không tạo chu trình chờ.
- [ ] Worker count và queue capacity đều có giới hạn.
- [ ] Rejection policy được xử lý theo semantics nghiệp vụ.
- [ ] Không giả định maximumPoolSize sẽ tăng khi unbounded queue vẫn nhận task.
- [ ] Timeout/deadline được truyền xuyên workflow.
- [ ] Cancellation và interruption được xử lý hợp tác.
- [ ] Pool metrics có active, queue depth, oldest task age, completed và rejected.
- [ ] Thread dump được kiểm tra cùng queue state khi nghi starvation.
- [ ] Load test bao gồm trường hợp mọi worker cùng chạy task cha.
- [ ] Executor được shutdown bởi đúng component owner.

## 18. Nguyên tắc áp dụng

- Thread-starvation deadlock xảy ra khi task giữ hết worker trong lúc chờ công việc cần chính pool đó.
- Queue không giới hạn có thể che giấu tình trạng thiếu capacity bằng cách tích tụ task.
- Tách orchestration khỏi blocking work hoặc dùng async composition để worker không phải chờ task con.
- Bounded queue, rejection và admission control bảo vệ tài nguyên nhưng không tự sửa dependency vòng.
- Timeout và cancellation giới hạn thời gian chờ; chúng không thay thế thiết kế đúng và task cooperative.
- ForkJoinPool có cơ chế work stealing/compensation riêng nhưng không bảo đảm mọi blocking operation an toàn.
- Virtual thread giảm chi phí thread trong nhiều trường hợp nhưng không loại bỏ giới hạn downstream.
- Theo dõi active worker, queue depth, task age, completed count và thread dump cùng nhau.
- Kiểm thử saturation có kiểm soát để xác nhận pool vẫn tiến triển khi tải đạt giới hạn.

Executor chỉ có thể tạo tiến triển nếu còn worker thực thi được công việc đang chờ. Khi task cha không giữ worker để chờ task con cùng pool, dependency được tổ chức không tạo chu trình và queue có giới hạn, ứng dụng giảm nguy cơ starvation deadlock, kiểm soát backlog và giữ được khả năng phục vụ khi tải tăng.
