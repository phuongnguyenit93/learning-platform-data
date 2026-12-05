# Quản lý phạm vi tác vụ đồng thời theo API của JDK sử dụng

Một tác vụ bất đồng bộ cần có chủ sở hữu, phạm vi sống và quy tắc kết thúc rõ ràng. Khi một request tạo nhiều tác vụ con, request đó phải biết tác vụ nào đang chạy, tác vụ nào đã hoàn tất, lỗi nào cần hủy các tác vụ còn lại và tài nguyên nào chỉ được đóng sau khi mọi consumer đã dừng.

Java cung cấp nhiều API đồng thời qua các phiên bản JDK: ExecutorService và Future, CompletableFuture, executor tạo virtual thread và StructuredTaskScope. Chúng có mô hình ownership và cancellation khác nhau. Gọi cancel hoặc timeout trên một API không đồng nghĩa mọi công việc nền đã dừng; một native call hoặc thư viện bỏ qua interruption có thể tiếp tục chạy và giữ socket, connection, buffer hay native handle.

Bài học này hướng dẫn chọn API theo JDK, quản lý phạm vi của nhóm tác vụ, phân biệt hủy kết quả với dừng thực thi, truyền deadline, phối hợp cleanup và xác minh tài nguyên chỉ được giải phóng sau khi tác vụ thực sự kết thúc.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định owner của executor, task, future, cancellation signal và tài nguyên mà task sử dụng.
- Phân biệt cancel request, trạng thái Future bị hủy và việc code thực tế đã dừng.
- Quản lý ExecutorService/Future với shutdown, shutdownNow và awaitTermination.
- Hiểu khác biệt giữa cancellation của Future và CompletableFuture.
- Dùng timeout của CompletableFuture mà không nhầm nó với việc dừng computation.
- Chọn virtual-thread-per-task executor khi JDK hỗ trợ và vẫn giới hạn tài nguyên downstream.
- Hiểu StructuredTaskScope theo đúng phiên bản JDK và trạng thái preview của API.
- Thiết kế quan hệ parent-child, fail-fast, join và cleanup theo scope.
- Truyền deadline, interruption và cancellation đến từng tầng xử lý.
- Tránh đóng sớm resource mà task khác vẫn đang sử dụng.
- Xây dựng quy trình shutdown có giới hạn và đo được.

## 1. Task scope và ownership là gì?

**Task scope** là phạm vi trong đó một nhóm tác vụ được tạo, theo dõi và kết thúc theo cùng một đơn vị công việc. Ví dụ, một request có thể gọi song song hai service để lấy hồ sơ và lịch sử giao dịch. Hai tác vụ con thuộc phạm vi của request đó: request chịu trách nhiệm chờ kết quả, xử lý lỗi và yêu cầu dừng tác vụ còn lại khi không còn cần kết quả.

**Ownership** xác định thành phần nào chịu trách nhiệm về vòng đời của tài nguyên. Với tác vụ đồng thời, cần phân biệt:

- **Task owner:** thành phần tạo hoặc điều phối tác vụ và chịu trách nhiệm kết thúc nó.
- **Executor owner:** thành phần tạo và shutdown executor.
- **Task borrower:** code nhận quyền sử dụng executor hoặc resource do thành phần khác sở hữu.
- **Resource owner:** thành phần cấp phát và giải phóng socket, connection, buffer, file hoặc native handle.
- **Cancellation requester:** thành phần yêu cầu dừng tác vụ; nó không nhất thiết là thành phần có thể cưỡng bức tác vụ dừng ngay.

Một request có thể sở hữu Future của task nhưng không sở hữu executor được inject từ application container. Khi request hoàn tất, nó có thể cancel task của mình, nhưng không được shutdown executor dùng chung của toàn ứng dụng.

### Quy tắc ownership cơ bản

1. Thành phần tạo executor thường chịu trách nhiệm shutdown executor.
2. Thành phần submit task chịu trách nhiệm theo dõi task và yêu cầu cancellation khi kết quả không còn cần.
3. Task chịu trách nhiệm cleanup các resource mà nó tự mở hoặc nhận ownership rõ ràng.
4. Borrower chỉ trả resource về owner/pool theo hợp đồng; không tự giải phóng resource dùng chung.
5. Owner chỉ đóng shared dependency sau khi các task đang sử dụng nó đã kết thúc hoặc đã được dừng theo hợp đồng.
6. Cancellation không chuyển ownership của resource sang caller và cũng không chứng minh resource đã an toàn để đóng.

## 2. Chọn API theo phiên bản JDK

Các API Java có vòng đời và khả năng cancellation khác nhau. Trước khi chọn cách triển khai, xác định JDK runtime và API thực sự được dùng.

| Phiên bản JDK | API liên quan | Mô hình vòng đời |
|---|---|---|
| JDK 8–18 | ExecutorService, Future, CompletableFuture | Quản lý executor thủ công bằng shutdown/awaitTermination; Future và cancellation token |
| JDK 9+ | orTimeout, completeOnTimeout trên CompletableFuture | Timeout hoàn tất CompletableFuture; không tự dừng computation nền |
| JDK 19+ | ExecutorService là AutoCloseable | Có thể dùng try-with-resources; close thực hiện orderly shutdown và chờ executor kết thúc |
| JDK 21+ | Virtual thread và newVirtualThreadPerTaskExecutor | Một task một virtual thread; executor vẫn có owner và cần close/shutdown |
| JDK 21–26 | StructuredTaskScope qua các đợt preview | API preview và chữ ký thay đổi qua từng release; phải dùng đúng tài liệu/flags của JDK triển khai |

Không sao chép nguyên ví dụ StructuredTaskScope giữa các JDK preview khác nhau. API đã được điều chỉnh qua nhiều đợt preview; kiểm tra tài liệu của đúng JDK, compiler flags và runtime flags trước khi sử dụng.

### Nguyên tắc chọn

- Dùng ExecutorService khi cần pool có số worker/queue được giới hạn và vòng đời executor do component quản lý.
- Dùng Future khi cần handle cụ thể để chờ, lấy kết quả hoặc yêu cầu hủy task.
- Dùng CompletableFuture khi cần ghép các bước bất đồng bộ và biểu diễn kết quả bằng completion stage.
- Dùng virtual-thread-per-task executor cho nhiều tác vụ blocking có thể chạy theo mô hình một task một virtual thread; vẫn phải giới hạn connection, socket và native operation.
- Dùng StructuredTaskScope khi JDK đang triển khai cung cấp API phù hợp và công việc có quan hệ parent-child rõ ràng, cần join/cancel theo một phạm vi.

Không có API nào tự động làm cho database, native call, socket hoặc downstream trở nên vô hạn. Concurrency phải được giới hạn ở tầng tài nguyên thực sự hữu hạn.

## 3. ExecutorService và Future: quản lý task tường minh

ExecutorService nhận Runnable/Callable và thực thi chúng trên worker. Khi dùng submit(), ứng dụng nhận Future đại diện cho kết quả và trạng thái của task.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);

Future<Result> future = executor.submit(() -> performWork());

try {
    Result result = future.get(2, TimeUnit.SECONDS);
    consume(result);
} catch (TimeoutException timeout) {
    future.cancel(true);
} catch (InterruptedException interrupted) {
    future.cancel(true);
    Thread.currentThread().interrupt();
} catch (ExecutionException failure) {
    handleFailure(failure.getCause());
}
~~~

Ví dụ thể hiện caller giữ Future để điều khiển task. Các điểm cần nhớ:

- get(timeout) chỉ giới hạn thời gian caller chờ kết quả.
- TimeoutException không tự hủy computation.
- cancel(true) yêu cầu interrupt task đang chạy nếu implementation có thể làm điều đó.
- InterruptedException ở caller cần được xử lý và thường khôi phục interrupt status sau cleanup.
- ExecutionException bọc lỗi do task ném ra.
- Caller vẫn phải biết task đã thật sự dừng trước khi đóng resource mà task đang sử dụng.

### Future.cancel

Future.cancel(mayInterruptIfRunning) yêu cầu hủy task:

- Nếu task chưa bắt đầu, executor có thể không chạy nó nữa.
- Nếu task đang chạy và mayInterruptIfRunning là true, thread thực thi được yêu cầu interrupt.
- Nếu task không kiểm tra interruption hoặc đang ở native call không hỗ trợ cancellation, task có thể tiếp tục.
- Future có thể chuyển sang trạng thái cancelled trước khi code bên trong task đã hoàn tất cleanup.

Do đó, Future.isCancelled() không chứng minh native resource đã được giải phóng. Nếu cần xác nhận task đã thoát, cần chờ completion/termination theo cơ chế phù hợp và quan sát cleanup.

### Task phải hợp tác với interruption

~~~java
Callable<Result> task = () -> {
    try {
        while (hasMoreWork()) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Task cancelled");
            }
            processNextChunk();
        }
        return buildResult();
    } finally {
        releaseTaskResources();
    }
};
~~~

Ví dụ minh họa kiểm tra interrupt giữa các đơn vị công việc. Trong thực tế, nếu processNextChunk() có thể block, API đó cũng phải hỗ trợ timeout/interruption hoặc có cơ chế cancel riêng. finally là nơi cleanup resource do task sở hữu.

Nếu bắt InterruptedException mà không truyền tiếp, task nên khôi phục trạng thái interrupt hoặc kết thúc theo hợp đồng. Không nuốt interruption rồi tiếp tục vòng lặp vô hạn.

## 4. Shutdown executor là trách nhiệm của owner

ExecutorService có lifecycle riêng, tách biệt với lifecycle của từng Future.

- shutdown(): ngừng nhận task mới, cho task đã submit tiếp tục hoàn tất.
- shutdownNow(): yêu cầu interrupt các task đang chạy và trả về danh sách task còn chờ chưa bắt đầu; không bảo đảm task đang chạy dừng ngay.
- awaitTermination(timeout, unit): chờ executor kết thúc trong thời gian giới hạn.
- isShutdown(): cho biết executor đã nhận yêu cầu shutdown.
- isTerminated(): cho biết mọi task đã kết thúc sau shutdown.

Mẫu shutdown có deadline:

~~~java
void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                logWarning("Executor did not terminate");
            }
            handleNeverStarted(neverStarted);
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Mẫu này dành cho executor do component hiện tại sở hữu. Không gọi stopExecutor trên executor được inject từ application-wide owner nếu hợp đồng chỉ cho phép submit task.

shutdownNow() không phải lệnh kill. Task đang chạy phải phản ứng với interrupt hoặc cancellation signal. Nếu nó bị kẹt trong native call không thể hủy, executor có thể không terminate.

### ExecutorService.close() từ JDK 19

Từ JDK 19, ExecutorService mở rộng AutoCloseable và có thể dùng try-with-resources:

~~~java
try (ExecutorService executor =
         Executors.newFixedThreadPool(4)) {
    Future<Result> first = executor.submit(this::loadFirst);
    Future<Result> second = executor.submit(this::loadSecond);

    Result a = first.get();
    Result b = second.get();
    return combine(a, b);
}
~~~

Khi scope try-with-resources kết thúc, close() thực hiện orderly shutdown và chờ task hoàn tất. Điều này tiện cho executor có lifetime gắn với block. Tuy nhiên, nếu task không kết thúc, close() có thể làm luồng đóng chờ lâu. Khi cần shutdown deadline, dùng quy trình shutdown/awaitTermination tường minh.

Không dùng try-with-resources cho executor dùng chung nếu block không sở hữu nó; đóng executor có thể làm hỏng các component khác.

Trong ví dụ trên, nếu first.get() ném exception trong khi second vẫn chạy, close() vẫn thực hiện orderly shutdown và chờ task đã submit. Nếu nghiệp vụ yêu cầu lỗi của một task phải dừng sibling, hãy giữ các Future và cancel sibling trong catch/finally theo đúng policy trước khi rời scope.

## 5. invokeAll và invokeAny cho nhóm Callable

ExecutorService có API điều phối nhóm task:

- invokeAll(tasks): submit tất cả và chờ tất cả hoàn tất.
- invokeAll(tasks, timeout, unit): chờ tối đa thời gian quy định; các task chưa hoàn tất bị cancel khi phương thức trả về.
- invokeAny(tasks): trả kết quả của một task hoàn tất thành công; các task còn lại bị hủy theo hợp đồng API.
- invokeAny(tasks, timeout, unit): giới hạn thời gian chờ kết quả thành công.

Ví dụ:

~~~java
List<Callable<Quote>> tasks = List.of(
    () -> providerA.fetchQuote(),
    () -> providerB.fetchQuote(),
    () -> providerC.fetchQuote()
);

List<Future<Quote>> futures =
    executor.invokeAll(tasks, 800, TimeUnit.MILLISECONDS);

for (Future<Quote> future : futures) {
    if (!future.isCancelled()) {
        try {
            consume(future.get());
        } catch (ExecutionException failure) {
            recordProviderFailure(failure.getCause());
        }
    }
}
~~~

List.of có từ JDK 9. Với JDK 8, có thể dùng Arrays.asList hoặc collection tương đương.

invokeAll với timeout quản lý Future của nhóm, nhưng việc dừng code thực tế vẫn phụ thuộc task phản ứng với interruption. Nếu provider đang thực hiện native call không thể hủy, nó có thể tiếp tục giữ worker/resource sau khi Future bị cancel.

invokeAny phù hợp khi chỉ cần một kết quả thành công từ nhiều provider. Không dùng nó nếu mọi kết quả đều cần được tổng hợp.

## 6. CompletableFuture: completion không đồng nghĩa với task cancellation

CompletableFuture biểu diễn một kết quả sẽ được hoàn tất trong tương lai. Nó hữu ích để ghép các bước bằng thenApply, thenCompose, allOf, anyOf, exceptionally và handle.

~~~java
CompletableFuture<User> user =
    CompletableFuture.supplyAsync(() -> loadUser(userId), executor);

CompletableFuture<List<Order>> orders =
    CompletableFuture.supplyAsync(() -> loadOrders(userId), executor);

CompletableFuture<Response> response =
    user.thenCombine(orders, Response::new);
~~~

Các stage mô tả quan hệ dữ liệu giữa kết quả. Chúng không tự tạo một task scope có ownership đầy đủ như parent-child lifecycle. Cần xác định ai giữ reference đến task nền, ai cancel khi request timeout và ai đợi cleanup.

Nếu gọi supplyAsync/ runAsync mà không truyền Executor, CompletableFuture thường dùng ForkJoinPool.commonPool(). Đây là pool dùng chung của JVM, không thuộc riêng request; không shutdown nó. Với blocking task hoặc workload cần giới hạn riêng, truyền một executor có owner và capacity phù hợp.

### cancel(true) của CompletableFuture không interrupt computation

Đối với CompletableFuture, tham số mayInterruptIfRunning của cancel(boolean) không được dùng để điều khiển interrupt thread đang chạy. Cancellation làm CompletableFuture hoàn tất bất thường với CancellationException; nó không bảo đảm computation do supplyAsync hoặc một nguồn bên ngoài khởi chạy đã dừng.

Đây là khác biệt quan trọng so với Future gắn với task do ExecutorService quản lý.

Ví dụ:

~~~java
CompletableFuture<Result> stage =
    CompletableFuture.supplyAsync(
        () -> blockingOperation(),
        executor
    );

stage.cancel(true);
~~~

Sau cancel, stage bị đánh dấu cancelled, nhưng blockingOperation có thể vẫn đang chạy. Nếu nó giữ connection hoặc buffer, caller không được đóng resource đó chỉ dựa vào stage.isCancelled().

Nếu cần hủy computation thật sự, giữ thêm handle Future từ executor, cancellation token hoặc API cancel riêng của dependency.

### orTimeout và completeOnTimeout

Từ JDK 9, CompletableFuture có:

- orTimeout(timeout, unit): hoàn tất future bằng TimeoutException nếu chưa hoàn tất trước deadline.
- completeOnTimeout(value, timeout, unit): hoàn tất future bằng giá trị mặc định nếu timeout.

Hai API này thay đổi trạng thái completion của CompletableFuture. Chúng không tự dừng computation gốc hoặc giải phóng resource mà computation đang giữ.

~~~java
CompletableFuture<Result> stage =
    CompletableFuture.supplyAsync(this::blockingOperation, executor)
        .orTimeout(2, TimeUnit.SECONDS);
~~~

Nếu timeout xảy ra, stage có thể hoàn tất exceptional nhưng blockingOperation vẫn chạy. Cần một đường cancellation riêng và vẫn phải chờ/quan sát task thực sự kết thúc trước khi cleanup resource dùng chung.

### allOf không tự tạo fail-fast cancellation cho siblings

CompletableFuture.allOf kết hợp completion của nhiều future. Khi một stage lỗi, allOf sẽ hoàn tất exceptional theo completion của các stage, nhưng không tự động hủy mọi computation sibling đang chạy.

allOf hoàn tất khi tất cả stage đầu vào đã hoàn tất; nếu một stage lỗi sớm, các stage còn lại vẫn có thể tiếp tục chạy trong lúc allOf chờ chúng hoàn tất. Nếu nghiệp vụ yêu cầu lỗi đầu tiên làm dừng các task còn lại, cần giữ handle của từng task và triển khai cancellation policy. Cũng cần xử lý trường hợp một task đã hoàn tất, một task đang chạy và một task còn trong queue.

## 7. Kết hợp CompletableFuture với Future để hủy computation thật

Một cách là giữ Future do executor trả về và dùng CompletableFuture làm giao diện completion cho caller. Ví dụ dưới đây minh họa một wrapper tối giản:

~~~java
final class CancellableOperation<T> {
    private final Future<T> task;
    private final CompletableFuture<T> result;

    CancellableOperation(Future<T> task, CompletableFuture<T> result) {
        this.task = task;
        this.result = result;
    }

    CompletableFuture<T> result() {
        return result;
    }

    void cancel() {
        task.cancel(true);
        result.cancel(false);
    }
}
~~~

Phần tạo wrapper cần bảo đảm một worker chuyển kết quả hoặc exception của task sang result. Wrapper thực tế còn phải xử lý race giữa task hoàn tất và cancel, task bị reject, executor shutdown và cleanup.

Không giả định cancel result stage tự động gọi cancel task. Cancellation phải được nối tường minh theo hướng ownership.

Một thiết kế tốt cần quy định:

- Caller sở hữu operation handle.
- Operation handle biết Future hoặc cancellation source thực tế.
- Task sở hữu resource nó mở.
- Completion chỉ được báo thành công sau khi kết quả sẵn sàng.
- Cancellation completion không được dùng làm bằng chứng cleanup đã hoàn tất nếu worker còn chạy.

## 8. Virtual-thread-per-task executor từ JDK 21

JDK 21 cung cấp Executors.newVirtualThreadPerTaskExecutor(). Executor tạo một virtual thread cho mỗi task được submit:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<User> user = executor.submit(() -> loadUser(userId));
    Future<List<Order>> orders =
        executor.submit(() -> loadOrders(userId));

    return new Response(user.get(), orders.get());
}
~~~

Virtual thread giúp mô hình blocking code dễ đọc và giảm nhu cầu giữ một platform thread cho mỗi tác vụ chờ I/O được runtime hỗ trợ. Executor vẫn là tài nguyên có lifecycle; try-with-resources đóng executor và chờ các task kết thúc.

Điều cần nhớ:

- Virtual thread không làm database connection, socket, file descriptor hoặc native call trở nên vô hạn.
- Không tạo một semaphore hoặc connection pool không giới hạn chỉ vì có thể tạo nhiều virtual thread.
- Task bị interrupt vẫn phải hợp tác.
- Native call có thể giữ carrier; xem bài về native call và driver.
- Nếu task giữ resource trong khi chờ, số lượng virtual thread lớn vẫn có thể làm heap/native memory tăng.
- newVirtualThreadPerTaskExecutor không phải bounded worker pool; giới hạn tải downstream ở tầng riêng.

### Hủy task trên virtual-thread executor

Future do ExecutorService.submit trả về có thể dùng cancel(true) để yêu cầu interrupt virtual thread thực thi task. Tuy nhiên, code task vẫn phải phản ứng với interrupt và đóng resource đúng scope.

~~~java
Future<Result> future = executor.submit(() -> {
    try (Socket socket = openSocket()) {
        return exchange(socket);
    }
});

try {
    return future.get(1, TimeUnit.SECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw new ServiceTimeoutException(timeout);
}
~~~

Ví dụ cần bổ sung xử lý InterruptedException và ExecutionException trong method thật. Timeout của caller không tự chứng minh socket đã đóng; task phải thoát và finally/try-with-resources phải hoàn tất.

## 9. StructuredTaskScope: phạm vi parent-child

Structured concurrency biểu diễn các task con như một phần của phạm vi công việc cha. Thay vì submit các task rời rạc rồi để chúng tiếp tục chạy ngoài lifetime của request, parent tạo scope, fork các subtask, join, xử lý kết quả và đóng scope.

Mục tiêu là giữ quan hệ vòng đời:

- Parent không hoàn tất bình thường khi các child còn chạy ngoài phạm vi.
- Child failure có thể kích hoạt policy dừng các child còn lại.
- Interruption của parent được phối hợp với scope.
- Scope đóng và đợi các child kết thúc theo hợp đồng API.
- Resource dùng chung được giữ sống đến khi các child đã hoàn tất sử dụng.

StructuredTaskScope đã trải qua nhiều đợt preview và thay đổi API. Ví dụ theo JDK 21 preview không phải mã dùng chung cho JDK 25/26 hoặc release sau. Luôn khóa ví dụ theo đúng phiên bản JDK, bật preview đúng cách và đọc API documentation của release triển khai.

### Ví dụ minh họa theo API preview đời đầu của JDK 21

~~~java
// Ví dụ minh họa cho API preview của JDK 21.
// Cần biên dịch và chạy với --enable-preview --release 21.
try (var scope =
         new StructuredTaskScope.ShutdownOnFailure()) {

    var user = scope.fork(() -> loadUser(userId));
    var orders = scope.fork(() -> loadOrders(userId));

    scope.join();
    scope.throwIfFailed();

    return new Response(user.get(), orders.get());
}
~~~

Đây là hình dạng API preview đời đầu, không phải ví dụ portable cho mọi JDK preview. Các release sau thay đổi cách tạo scope, joiner, subtask state và cách lấy kết quả. Không trộn class/constructor/method từ các phiên bản khác nhau vào một source file.

### Policy của scope

Các policy thường gặp trong structured concurrency:

- **All-success:** chờ mọi child hoàn tất thành công; lỗi có thể làm scope shutdown các child còn lại.
- **First-success:** trả kết quả đầu tiên thành công và yêu cầu dừng các child khác.
- **Custom join policy:** định nghĩa điều kiện hoàn tất theo nhu cầu nghiệp vụ, nếu API release hỗ trợ.

Không phải policy nào cũng có cùng tên hoặc constructor ở mọi preview. Điều quan trọng là xác định khi nào scope coi công việc đã đủ kết quả và cách xử lý child còn lại.

### Structured scope không thể cưỡng bức native code dừng

Shutdown một scope thường yêu cầu cancellation/interruption với child. Nếu child đang trong native call không thể hủy, scope có thể phải chờ child kết thúc trước khi close hoàn tất. Vì vậy, vẫn cần timeout ở API native, bounded isolation và resource ownership rõ ràng.

## 10. Parent-child task scope và resource lifetime

Giả sử request cần hai child cùng đọc một file hoặc dùng một client. Parent có thể mở resource và truyền quyền sử dụng cho child, nhưng chỉ đóng resource sau khi mọi child đã hoàn tất.

~~~mermaid
flowchart TD
    A[Parent request] --> B[Create task scope]
    B --> C[Child A]
    B --> D[Child B]
    C --> E[Use shared resource]
    D --> E
    C --> F[Child A complete]
    D --> G[Child B complete]
    F --> H[Join all children]
    G --> H
    H --> I[Close shared resource]
    I --> J[Parent returns]
~~~

Nếu parent đóng shared resource ngay khi một child timeout trong khi child kia vẫn đang dùng, child còn lại có thể gặp IOException, invalid handle hoặc use-after-close.

Cần xác định rõ:

- Resource do parent mở và chia sẻ hay mỗi child tự mở?
- API có cho phép concurrent use không?
- Child có được phép đóng resource dùng chung không?
- Khi một child lỗi, child còn lại có được tiếp tục không?
- Parent đợi child cleanup đến deadline nào?
- Nếu child không thể dừng, resource có thể được đóng an toàn hay phải cách ly instance?

### Shared resource và borrowed handle

Một child được mượn Connection/Socket/Buffer không tự động trở thành owner. Không để child tự đóng resource dùng chung nếu parent còn cần hoặc sibling đang dùng.

Nếu API không an toàn khi nhiều child dùng chung một handle, cấp handle riêng cho mỗi child hoặc serialize access bằng lock/semaphore theo hợp đồng driver.

## 11. Cancellation là yêu cầu hợp tác, không phải lệnh kill

Java không cung cấp cách an toàn để cưỡng bức dừng tùy ý một thread đang chạy. Cancellation thường được truyền bằng:

- Thread interruption.
- Future.cancel(true).
- Cancellation token hoặc cờ atomic.
- Đóng socket/channel để đánh thức I/O nếu API hỗ trợ.
- Driver-specific cancel.
- Deadline được kiểm tra ở các ranh giới công việc.
- Shutdown scope/executor.

Không dùng Thread.stop(). API này có thể dừng thread khi shared state chưa nhất quán và đã bị deprecated từ lâu.

### Task cần có điểm kiểm tra cancellation

~~~java
Result process(Input input, CancellationToken token)
        throws InterruptedException {
    List<Chunk> chunks = split(input);
    List<Output> output = new ArrayList<>();

    for (Chunk chunk : chunks) {
        if (token.isCancellationRequested()
                || Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Operation cancelled");
        }
        output.add(processChunk(chunk));
    }

    return combine(output);
}
~~~

CancellationToken ở đây là abstraction do ứng dụng định nghĩa. Có thể triển khai bằng AtomicBoolean, deadline hoặc kết hợp nhiều nguồn. Kiểm tra token ở ranh giới công việc an toàn để không dừng giữa một cập nhật cần atomic.

Nếu processChunk() block lâu, token chỉ được kiểm tra sau khi nó trả về. Cần API timeout/cancel cho thao tác block đó.

### Thread.interrupted và isInterrupted

- Thread.currentThread().isInterrupted() đọc interrupt status mà không xóa.
- Thread.interrupted() đọc và xóa interrupt status của thread hiện tại.
- Một số phương thức blocking ném InterruptedException và xóa interrupt status khi ném.

Không gọi Thread.interrupted() chỉ để kiểm tra nếu code không có chủ đích xử lý trạng thái bị xóa. Khi bắt InterruptedException mà không truyền tiếp, thường cần gọi Thread.currentThread().interrupt() trước khi kết thúc hoặc chuyển tiếp.

## 12. Timeout: tách deadline của request và timeout từng tầng

Một request bất đồng bộ có thể chờ ở nhiều nơi:

1. Admission control hoặc queue.
2. Chờ executor worker.
3. Chờ semaphore permit.
4. Chờ connection pool.
5. Chờ socket/read/write.
6. Chờ native driver.
7. Chờ task con và cleanup.

Nếu mỗi tầng đặt timeout độc lập lớn hơn deadline tổng, tác vụ có thể tiếp tục chạy sau khi caller đã bỏ cuộc.

Dùng deadline tuyệt đối hoặc thời gian còn lại:

~~~java
long deadline = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(3);

long remainingNanos() {
    return deadline - System.nanoTime();
}
~~~

Đoạn trên là phác thảo trong một operation object; không dùng wall clock để tính elapsed time vì đồng hồ hệ thống có thể thay đổi. Mỗi tầng tính thời gian còn lại và từ chối nếu deadline đã hết.

Ví dụ:

~~~java
long remaining = deadline - System.nanoTime();

if (remaining <= 0) {
    throw new TimeoutException("Request deadline expired");
}

if (!permit.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("Permit wait expired");
}
~~~

Deadline tổng cần dành một phần thời gian cho cleanup và trả response. Không cấp toàn bộ deadline cho từng child một cách độc lập, nếu không tổng latency có thể vượt deadline của parent.

## 13. Cancellation và cleanup theo đúng thứ tự

Khi parent request timeout hoặc một child lỗi, trình tự tham khảo:

1. Đánh dấu operation đang chuyển sang CANCELLING.
2. Ngừng nhận thêm task con hoặc request phụ.
3. Gửi cancellation signal đến child chưa hoàn tất.
4. Gọi Future.cancel(true) hoặc shutdown scope/executor theo API owner.
5. Để task thoát qua interruption, token hoặc API cancel riêng.
6. Chờ child hoàn tất cleanup trong deadline.
7. Chỉ đóng shared resource sau khi không còn child sử dụng.
8. Ghi nhận task không dừng đúng hạn và resource còn bị giữ.
9. Trả kết quả timeout/cancel phù hợp cho caller.

~~~mermaid
flowchart TD
    A[Parent timeout hoặc child failure] --> B[Stop admitting new work]
    B --> C[Request cancellation cho children]
    C --> D[Wait for child completion]
    D --> E{Children đã dừng?}
    E -- Có --> F[Close shared resources]
    F --> G[Return timeout/failure]
    E -- Không --> H[Escalate theo API/dependency contract]
    H --> I[Giữ resource còn được sử dụng hoặc cô lập worker]
    I --> J[Record incomplete cancellation]
~~~

Không đóng shared buffer/connection chỉ vì caller đã timeout. Nếu task còn chạy, nó có thể truy cập resource sau khi resource đã được trả về pool hoặc giải phóng.

## 14. Bẫy khi dùng CompletableFuture và cancellation

| Cách gọi | Điều xảy ra | Điều không được giả định |
|---|---|---|
| Future.cancel(true) | Yêu cầu cancel và có thể interrupt task đang chạy | Task chắc chắn đã dừng |
| CompletableFuture.cancel(true) | Stage hoàn tất với CancellationException | Thread thực thi chắc chắn bị interrupt |
| Future.get(timeout) | Caller ngừng chờ khi hết thời gian | Task nền tự động bị cancel |
| CompletableFuture.orTimeout | Stage hoàn tất exceptional khi hết hạn | Computation gốc tự dừng |
| CompletableFuture.completeOnTimeout | Stage hoàn tất bằng giá trị mặc định | Computation gốc không còn chạy |
| CompletableFuture.allOf | Kết hợp completion của các stage | Một stage lỗi sẽ tự cancel siblings |
| ExecutorService.shutdownNow | Yêu cầu interrupt worker và trả task chưa chạy | Mọi native call đều kết thúc ngay |
| Structured scope shutdown | Yêu cầu child dừng theo policy | Child không hợp tác sẽ bị kill |

Bẫy phổ biến nhất là coi trạng thái Future là trạng thái thực thi. Future là handle của kết quả; cancellation của handle không luôn đồng nghĩa code đã ngừng.

## 15. Cancellation trong task dùng tài nguyên runtime

Task có thể sở hữu hoặc mượn nhiều loại resource:

| Resource | Ownership thường gặp | Quy tắc khi cancel |
|---|---|---|
| Socket do task mở | Task | Đóng trong finally/try-with-resources khi thao tác kết thúc; dùng close để đánh thức I/O nếu API hỗ trợ |
| Connection từ pool | Task mượn | Trả về pool sau khi query/driver không còn sử dụng |
| Shared HTTP client | Application owner | Request cancel không được đóng client dùng chung |
| Direct buffer lease | Task mượn từ pool | Chỉ trả lease khi mọi consumer/view đã ngừng truy cập |
| MemorySegment trong Arena | Owner của Arena | Không đóng Arena khi native call còn giữ pointer |
| FileChannel do parent mở | Parent | Chỉ đóng sau khi child dùng chung đã kết thúc |
| Semaphore permit | Operation | Release đúng một lần trong finally sau khi operation thực sự kết thúc |
| Native handle | Theo API vendor | Dùng cancel/close theo hợp đồng và xác nhận không còn native access |

Nếu caller timeout trong khi native call vẫn chạy, permit và buffer phải tiếp tục được giữ bởi worker cho đến khi native operation kết thúc hoặc cancellation hoàn tất theo hợp đồng.

## 16. Ví dụ: quản lý nhóm task với ExecutorService

Giả sử một request cần gọi hai dependency song song. Parent sở hữu hai Future nhưng mượn executor từ application:

~~~java
Response loadResponse(ExecutorService executor, String id)
        throws InterruptedException, ExecutionException, TimeoutException {
    Future<User> user = executor.submit(() -> loadUser(id));
    Future<List<Order>> orders =
        executor.submit(() -> loadOrders(id));

    try {
        User userValue = user.get(800, TimeUnit.MILLISECONDS);
        List<Order> orderValues =
            orders.get(800, TimeUnit.MILLISECONDS);

        return new Response(userValue, orderValues);
    } catch (TimeoutException | ExecutionException failure) {
        user.cancel(true);
        orders.cancel(true);
        throw failure;
    } catch (InterruptedException interrupted) {
        user.cancel(true);
        orders.cancel(true);
        Thread.currentThread().interrupt();
        throw interrupted;
    }
}
~~~

Đây là ví dụ đơn giản; dùng timeout riêng 800 ms cho từng get() có thể khiến tổng thời gian chờ gần 1,6 giây. Production code nên dùng một deadline chung và tính thời gian còn lại trước mỗi lần get.

Executor được truyền vào là borrowed resource; method không shutdown nó. Request owner chỉ cancel hai task mà mình tạo.

Nếu loadUser hoặc loadOrders không phản ứng với interrupt, Future có thể bị cancelled nhưng worker vẫn chạy. Dependency cần timeout/cancel riêng và resource phải được giữ đến khi worker thực sự kết thúc.

## 17. Ví dụ: deadline chung cho nhiều Future

~~~java
long deadline = System.nanoTime()
    + TimeUnit.MILLISECONDS.toNanos(900);

Future<User> user = executor.submit(() -> loadUser(id));
Future<List<Order>> orders =
    executor.submit(() -> loadOrders(id));

try {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        throw new TimeoutException();
    }
    User userValue = user.get(remaining, TimeUnit.NANOSECONDS);

    remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        throw new TimeoutException();
    }
    List<Order> orderValues =
        orders.get(remaining, TimeUnit.NANOSECONDS);

    return new Response(userValue, orderValues);
} catch (TimeoutException | ExecutionException failure) {
    user.cancel(true);
    orders.cancel(true);
    throw failure;
} catch (InterruptedException interrupted) {
    user.cancel(true);
    orders.cancel(true);
    Thread.currentThread().interrupt();
    throw interrupted;
}
~~~

Hai Future cùng dùng một deadline, tránh cộng dồn hai timeout độc lập. Ví dụ vẫn cần một chính sách cleanup cho child không phản ứng interruption và có thể cần chờ termination ở một scope/operation owner phù hợp.

## 18. Shutdown và cancellation khi ứng dụng dừng

Khi application shutdown:

- Ngừng nhận request mới.
- Đánh dấu service CLOSING.
- Không submit task mới vào executor đã đóng.
- Cancel task gắn với request đã bị hủy.
- Shutdown executor do service sở hữu.
- Chờ task đang chạy trong deadline.
- Đóng shared client/pool sau khi worker không còn sử dụng.
- Ghi nhận task không dừng và resource chưa thể giải phóng an toàn.

Nếu executor được quản lý bởi framework/container, dùng lifecycle callback hoặc bean destruction contract của framework. Không tự shutdown pool dùng chung từ từng request hoặc component borrower.

### Phân biệt shutdown application và cancel request

Cancel một request không nên shutdown application executor. Ngược lại, shutdown application cần dừng mọi task thuộc executor owner, kể cả task không còn request caller.

Cần theo dõi operation registry hoặc task handle theo owner để shutdown có thể xác định công việc đang chạy.

## 19. Những lỗi ownership và cancellation thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Caller timeout nhưng không cancel Future | Task nền tiếp tục chạy và giữ resource | Yêu cầu cancellation và theo dõi completion |
| CompletableFuture.cancel được coi là interrupt | Native/worker task vẫn chạy | Giữ Future/cancel handle thực tế |
| allOf được coi là fail-fast | Siblings vẫn chạy sau một lỗi | Tạo cancellation policy tường minh |
| Request shutdown executor dùng chung | Các request khác bị lỗi/rejected | Chỉ executor owner mới shutdown |
| Parent đóng connection khi child còn chạy | Child gặp lỗi hoặc dùng resource đã đóng | Join/wait child trước cleanup shared resource |
| cancel task nhưng release permit ngay | Operation vẫn chạy vượt giới hạn concurrency | Release permit trong finally của worker |
| Task bỏ qua interrupt | Shutdown không terminate | Deadline, API cancel riêng, isolate bounded worker |
| Timeout từng stage độc lập | Tổng thời gian vượt deadline request | Truyền deadline chung |
| Scope không được join/close đúng | Child sống ngoài phạm vi dự kiến | Theo API version và lifecycle của scope |
| Preview API dùng sai JDK | Compile/runtime lỗi hoặc semantics khác | Pin JDK release, flags và tài liệu tương ứng |

## 20. Kiểm thử cancellation và ownership

Không chỉ kiểm thử kết quả thành công. Cần xác minh task và resource ở các đường timeout/failure/cancel.

Kịch bản cần có:

1. Task hoàn tất trước deadline.
2. Task timeout khi đang chờ queue hoặc semaphore.
3. Task timeout khi đang đọc socket hoặc chờ connection.
4. Một child lỗi làm các child khác được yêu cầu dừng.
5. Parent bị interrupt trong lúc join/get.
6. Executor shutdown khi task đang chạy.
7. Task bỏ qua interruption hoặc bị kẹt trong native call.
8. Resource không bị đóng khi child khác vẫn đang dùng.
9. Permit và lease được release đúng một lần.
10. CompletableFuture timeout nhưng computation gốc vẫn chạy.
11. Virtual thread bị interrupt trong blocking API.
12. StructuredTaskScope được chạy trên đúng JDK preview/stable API đang triển khai.

Quan sát thêm:

- Số task in-flight sau cancellation.
- Thời gian từ cancel request đến task exit.
- Executor active count và queue depth.
- Số connection/buffer lease còn được giữ.
- Socket/file descriptor còn mở.
- Native call duration và pinned carrier nếu dùng virtual thread.
- Task bị từ chối hoặc không thể dừng trước application shutdown.

Một test chỉ assert Future.isCancelled() là chưa đủ. Cần xác nhận worker đã thoát và resource được cleanup theo ownership.

## 21. Checklist chọn API và quản lý task scope

- [ ] Đã xác định JDK version và API đồng thời được dùng.
- [ ] Executor có owner; borrower không tự shutdown executor dùng chung.
- [ ] Mỗi task có handle hoặc cancellation signal có thể theo dõi.
- [ ] Future.get(timeout) được hiểu là giới hạn thời gian chờ caller.
- [ ] Future.cancel(true) được hiểu là yêu cầu interruption, không phải kill.
- [ ] CompletableFuture.cancel không bị coi là dừng computation nền.
- [ ] orTimeout/completeOnTimeout không bị coi là cancellation thực thi.
- [ ] allOf không bị coi là tự cancel siblings khi có lỗi.
- [ ] Virtual-thread executor được đóng theo owner và downstream concurrency có giới hạn.
- [ ] StructuredTaskScope dùng đúng API và preview flags của JDK triển khai.
- [ ] Parent-child scope không để child tiếp tục giữ resource ngoài lifetime dự kiến.
- [ ] Deadline tổng được truyền xuống queue, pool, driver và native call.
- [ ] Task kiểm tra interruption/token tại điểm an toàn.
- [ ] Native/driver API có timeout/cancel riêng nếu cần.
- [ ] Shared resource chỉ được đóng sau khi mọi borrower đã dừng.
- [ ] Permit, buffer lease và connection được release đúng một lần.
- [ ] Shutdown có deadline và ghi nhận task không terminate.
- [ ] Kiểm thử cả timeout, exception, cancellation, interruption và shutdown.

## Kết luận

Quản lý tác vụ đồng thời đúng cách bắt đầu từ ownership và scope. ExecutorService/Future phù hợp khi cần quản lý worker và handle tường minh; CompletableFuture phù hợp để ghép completion nhưng cancellation của stage không tự dừng computation; virtual-thread-per-task executor giảm chi phí tác vụ blocking nhưng vẫn cần giới hạn tài nguyên downstream; StructuredTaskScope biểu diễn parent-child lifecycle nhưng phải dùng đúng API của JDK release tương ứng.

Cancellation trong Java là cơ chế hợp tác. Future bị cancelled hoặc CompletableFuture hoàn tất timeout không chứng minh worker đã dừng. Task cần phản ứng với interruption, cancellation token hoặc API cancel của dependency. Resource chỉ được đóng hoặc trả về pool sau khi mọi consumer đã ngừng sử dụng.

Hãy truyền deadline chung, dừng nhận việc mới khi scope đóng, yêu cầu cancellation, chờ child cleanup và chỉ sau đó giải phóng shared resource. Đo task còn chạy sau cancellation, thời gian shutdown và resource lease còn sống để phát hiện lỗi ownership. Khi mỗi task có owner, deadline và đường kết thúc rõ ràng, ứng dụng kiểm soát được concurrency mà không để tác vụ nền giữ CPU, thread, socket, connection hay native memory ngoài dự kiến.

