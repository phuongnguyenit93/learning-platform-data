# Hủy future và giới hạn của việc dừng công việc bên dưới

> **Ý chính:** Hủy một CompletableFuture không đồng nghĩa với việc dừng task đang thực thi phía dưới. Phương thức cancel của CompletableFuture chuyển trạng thái của future sang cancelled bằng cách hoàn tất nó với CancellationException; tham số mayInterruptIfRunning không điều khiển interrupt của thread thực thi. Muốn dừng công việc thực sự, ứng dụng phải giữ handle của task hoặc resource, gửi tín hiệu hủy phù hợp và để code đang chạy hợp tác dừng. Với I/O, cần thêm cơ chế hủy ở client hoặc đóng resource; ngay cả khi client ngừng chờ, remote service vẫn có thể đã thực hiện side effect.

Bài học thuộc chương **CompletableFuture** của module **DATAFLOW_PROGRAMMING**. Nội dung đặt cancellation trong đồ thị phụ thuộc bất đồng bộ: source tạo task, stage chờ hoặc biến đổi kết quả, các nhánh được ghép lại và sink thực hiện side effect. Trọng tâm là phân biệt trạng thái future với vòng đời task, hiểu giới hạn của cancel, timeout và cancellation propagation, kết hợp CompletableFuture với FutureTask/ExecutorService khi cần interrupt, và thiết kế cancellation có giới hạn trong pipeline.

## 1. Ba thứ khác nhau thường bị gọi chung là hủy

Trong một pipeline bất đồng bộ, có ít nhất ba đối tượng cần phân biệt:

1. **Future/result:** đại diện cho kết quả mà consumer đang chờ.
2. **Task:** công việc thực tế đang chạy trên executor hoặc thread.
3. **Resource/operation bên dưới:** HTTP request, database statement, socket, file hoặc remote command mà task đang sử dụng.

Ví dụ:

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(
        () -> blockingCustomerLookup(customerId),
        executor
    );
~~~

Biến customer là handle của kết quả. Lambda là công việc được submit. Bên trong lambda có thể có một HTTP request đang chờ. Ba thứ này có vòng đời liên quan nhưng không tự động đồng nhất.

~~~mermaid
flowchart TD
    U["Caller"] --> F["CompletableFuture result"]
    F -. "represents completion" .-> T["Submitted task"]
    T --> R["HTTP / database operation"]
    C["Cancellation request"] --> F
    C -. "requires explicit wiring" .-> T
    T -. "client-specific cancel / close" .-> R
~~~

Gọi cancel trên future có thể làm caller ngừng chờ kết quả. Nhưng task có thể vẫn chạy, và request từ xa có thể vẫn tiếp tục.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chính xác CompletableFuture.cancel trong Java.
2. Phân biệt cancelled result, interrupted task và cancelled I/O.
3. Hiểu cancellation của dependent stage, allOf và anyOf.
4. Phân biệt timeout của future với deadline và hủy thao tác thật.
5. Kết hợp CompletableFuture với FutureTask để giữ task handle.
6. Thiết kế code hợp tác dừng bằng interrupt hoặc cancellation token.
7. Lan truyền cancellation trong graph mà không hủy nhầm công việc dùng chung.
8. Xử lý race giữa completion, timeout, cancellation và side effect.

## 2. CompletableFuture.cancel thực sự làm gì?

CompletableFuture có phương thức:

~~~java
boolean cancel(boolean mayInterruptIfRunning)
~~~

Với CompletableFuture, lời gọi này tương đương với việc hoàn tất future một cách exceptional bằng CancellationException. Tham số mayInterruptIfRunning **không có tác dụng điều khiển việc interrupt thread**, vì CompletableFuture không dùng interrupt để kiểm soát quá trình tính toán.

~~~java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(this::slowOperation, executor);

boolean cancelled = future.cancel(true);
~~~

Sau lời gọi:
- Future có thể ở trạng thái cancelled.
- Các caller gọi get/join sẽ nhận CancellationException hoặc ngoại lệ phụ thuộc tương ứng.
- Future không nhận kết quả bình thường sau đó nếu cancellation đã thắng cuộc đua completion.
- Task thực tế có thể vẫn chạy tới khi tự kết thúc.
- Side effect đã bắt đầu không tự rollback.

Nếu future đã hoàn tất trước khi cancel, cancel thường trả về false và không thay đổi kết quả.

### 2.1. isCancelled và isCompletedExceptionally

- **isCancelled():** true khi future hoàn tất exceptional bằng CancellationException.
- **isCompletedExceptionally():** true với mọi kiểu exceptional completion, bao gồm lỗi nghiệp vụ, lỗi runtime và cancellation.
- **isDone():** true khi future đã hoàn tất theo bất kỳ cách nào.

Không nên xem mọi exceptional completion là cancellation. TimeoutException, IOException hoặc lỗi xử lý là các nguyên nhân khác nhau và có thể cần chính sách khác.

### 2.2. get và join khi bị hủy

Nếu future bị cancel trực tiếp:
- get() ném CancellationException.
- join() cũng ném CancellationException.

Nếu một stage phụ thuộc thất bại do stage trước bị cancel, stage phụ thuộc có thể hoàn tất exceptional với CompletionException có nguyên nhân là CancellationException. Vì vậy, không phải mọi dependent future đều báo isCancelled() là true dù nguyên nhân gốc là cancellation.

## 3. Ví dụ quan trọng: cancel future không dừng supplier

~~~java
CompletableFuture<Void> work =
    CompletableFuture.runAsync(() -> {
        while (true) {
            doOneUnitOfWork();
        }
    }, executor);

work.cancel(true);
~~~

Đoạn code trên không bảo đảm vòng lặp dừng. cancel(true) đánh dấu CompletableFuture là cancelled; nó không tự gọi Thread.interrupt() trên worker đang chạy supplier.

Nếu supplier tiếp tục chạy:
- CPU vẫn bị tiêu thụ.
- Resource vẫn có thể bị giữ.
- Side effect vẫn có thể xảy ra.
- Caller đã ngừng chờ nhưng hệ thống vẫn đang làm việc.

Đây là nguồn gốc của nhiều task mồ côi: kết quả không còn ai nhận, nhưng công việc bên dưới vẫn chạy.

## 4. Cancellation của dependent stages

Một pipeline có thể nối nhiều stage:

~~~java
CompletableFuture<Result> result =
    loadOrder(orderId)
        .thenApply(this::validate)
        .thenCompose(this::enrich)
        .thenApply(this::toResult);
~~~

Khi stage trước hoàn tất exceptional, các dependent stage chưa chạy sẽ không thực hiện phép biến đổi bình thường và sẽ hoàn tất exceptional theo dependency.

Tuy nhiên, cancellation không phải một giao thức hủy toàn graph:
- Cancel stage gốc không đồng nghĩa với interrupt mọi task đang chạy.
- Cancel một dependent stage không tự cancel stage nguồn.
- Cancel một nhánh không tự cancel các nhánh sibling.
- Cancel future tổng hợp không tự dừng mọi operation được kết hợp trước đó.

### 4.1. Cancel dependent stage không hủy upstream

~~~java
CompletableFuture<Data> source = loadData();
CompletableFuture<View> view =
    source.thenApply(this::toView);

view.cancel(true);
~~~

view có thể trở thành cancelled, nhưng source vẫn có thể tiếp tục tải dữ liệu. Điều này thường hợp lý: một consumer không còn cần kết quả không có nghĩa các consumer khác cũng không cần source.

Nếu muốn dừng source khi không còn consumer nào quan tâm, ứng dụng phải quản lý ownership và số lượng consumer rõ ràng.

### 4.2. Cancel source ảnh hưởng dependent stages thế nào?

Nếu source bị cancel trước khi dependent stage hoàn tất, dependent stage sẽ hoàn tất exceptional do nguyên nhân cancellation. Nhưng stage đã chạy side effect hoặc đã hoàn tất thì không bị đảo ngược.

Không nên dựa vào cancellation để thay thế transaction, rollback hoặc compensation.

## 5. allOf và anyOf không tự hủy các nhánh còn lại

### 5.1. allOf

CompletableFuture.allOf tạo một future hoàn tất khi tất cả future đầu vào hoàn tất. Nếu một future lỗi, allOf hoàn tất exceptional sau khi các future đầu vào hoàn tất; nó không tự hủy các future còn lại.

~~~java
CompletableFuture<Void> all =
    CompletableFuture.allOf(profile, orders, recommendations);
~~~

Nếu caller cancel all, các future profile, orders và recommendations không tự động bị cancel theo.

### 5.2. anyOf

CompletableFuture.anyOf hoàn tất khi một future đầu vào hoàn tất. Những future còn lại có thể tiếp tục chạy.

~~~java
CompletableFuture<Object> first =
    CompletableFuture.anyOf(primary, replica);
~~~

Nếu primary thắng, replica không tự động bị hủy. Đây có thể là hành vi mong muốn khi replica được tái sử dụng hoặc kết quả phụ vẫn có giá trị. Nếu muốn hủy request thua cuộc, phải giữ handle cancellation riêng cho từng request.

### 5.3. Chính sách khi một nhánh thất bại

Với graph có nhiều nhánh, cần chọn rõ:
- **Fail-fast:** một nhánh bắt buộc lỗi thì yêu cầu hủy các task còn lại.
- **Best-effort:** nhánh tùy chọn lỗi nhưng nhánh chính tiếp tục.
- **Quorum/race:** đủ một số kết quả là hoàn tất; chủ động hủy phần công việc thừa nếu có thể.
- **Collect-all:** chờ mọi nhánh để tạo báo cáo tổng hợp.

Mỗi chính sách phải có cách xử lý task đang chạy, side effect và resource riêng.

## 6. Timeout không đồng nghĩa với cancellation của task

Có hai API thường được dùng:

~~~java
future.orTimeout(2, TimeUnit.SECONDS);
future.completeOnTimeout(fallback, 2, TimeUnit.SECONDS);
~~~

- orTimeout hoàn tất CompletableFuture exceptional bằng TimeoutException nếu thời hạn hết trước khi có kết quả.
- completeOnTimeout hoàn tất future bình thường bằng giá trị fallback nếu thời hạn hết.
- Cả hai không tự bảo đảm supplier hoặc I/O bên dưới đã dừng.
- Hai phương thức này tác động lên chính future được gọi; không tự lan truyền lệnh hủy tới các upstream task.

Nếu supplier hoàn tất sau khi timeout đã thắng, kết quả muộn không thể thay thế kết quả future đã hoàn tất. Nhưng side effect trong supplier vẫn có thể đã xảy ra.

### 6.1. Race giữa timeout và kết quả

Giả sử request trả về sau 2,1 giây trong khi timeout là 2 giây:
- Nếu timeout thắng, future hoàn tất bằng TimeoutException.
- Nếu kết quả hoàn tất trước, timeout không đổi được kết quả.
- Nếu remote server đã xử lý lệnh ghi nhưng response về muộn, client timeout không chứng minh lệnh chưa được thực hiện.

Với thao tác thanh toán, gửi email hoặc ghi dữ liệu, cần idempotency key và khả năng tra cứu trạng thái trước khi retry.

### 6.2. Deadline khác timeout từng stage

Một pipeline gồm ba stage, mỗi stage timeout 2 giây, có thể kéo dài gần 6 giây nếu timeout được tính riêng. Nếu request có deadline tổng 3 giây, mỗi stage phải nhận thời gian còn lại thay vì đặt lại timeout đầy đủ.

Nên truyền deadline hoặc thời điểm hết hạn xuyên suốt graph.

## 7. Interrupt là tín hiệu hợp tác, không phải nút dừng cưỡng bức

Java thread hỗ trợ interrupt. Khi một thread đang chạy nhận interrupt:
- Cờ interrupt được đặt.
- Một số blocking method như sleep, wait và join ném InterruptedException.
- Một số API I/O có thể phản ứng bằng cách đóng hoặc đánh thức operation theo contract.
- Code CPU-bound phải tự kiểm tra interrupt nếu muốn dừng sớm.

Interrupt không buộc JVM dừng một đoạn code tùy ý. Nếu task bỏ qua interrupt hoặc đang ở trong thư viện không phản ứng, task có thể tiếp tục.

### 7.1. Xử lý InterruptedException đúng cách

Nếu method không thể truyền InterruptedException lên caller, thường cần khôi phục interrupt flag trước khi kết thúc:

~~~java
try {
    return blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new CancellationException("Operation interrupted");
}
~~~

Không nên bắt InterruptedException rồi bỏ qua. Việc nuốt interrupt làm tầng quản lý task khó biết yêu cầu dừng đã được gửi.

### 7.2. Kiểm tra interrupt trong CPU loop

~~~java
Result compute(Input input) {
    State state = initialState();

    for (Chunk chunk : input.chunks()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Computation cancelled");
        }

        state = processChunk(state, chunk);
    }

    return finish(state);
}
~~~

Kiểm tra theo đơn vị công việc đủ lớn để tránh overhead quá mức nhưng đủ thường xuyên để phản hồi cancellation trong thời gian chấp nhận được.

Không nên dùng Thread.interrupted() để kiểm tra thông thường nếu không chủ ý xóa interrupt flag. isInterrupted() đọc trạng thái mà không xóa cờ.

## 8. Cancellation token cho công việc không phụ thuộc thread

Không phải mọi task đều chạy trên một thread mà caller có thể interrupt. Có thể dùng cancellation token do ứng dụng quản lý.

~~~java
final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Operation cancelled");
        }
    }
}
~~~

Task kiểm tra token tại các điểm an toàn:

~~~java
Result process(Input input, CancellationToken token) {
    State state = initialState();

    for (Chunk chunk : input.chunks()) {
        token.throwIfCancelled();
        state = processChunk(state, chunk);
    }

    token.throwIfCancelled();
    return finish(state);
}
~~~

Token phù hợp khi:
- Nhiều stage cần nhận cùng tín hiệu dừng.
- Task không có thread handle trực tiếp.
- Muốn kiểm soát cancellation ở ranh giới nghiệp vụ.
- Cần kiểm tra trước khi bắt đầu side effect tiếp theo.

Token không tự interrupt blocking I/O. Nó chỉ có tác dụng khi task kiểm tra token hoặc được nối với API hủy tương ứng.

## 9. Giữ task handle khi cần interrupt thật

Nếu tạo task bằng CompletableFuture.supplyAsync, API không cung cấp handle Future của task nội bộ để gọi cancel(true). Khi cần điều khiển task, có thể submit một FutureTask riêng và nối completion của nó sang CompletableFuture.

Ví dụ sau tạo một result future để caller quan sát, đồng thời giữ FutureTask để gửi interrupt khi result bị cancel:

~~~java
static <T> CompletableFuture<T> submitCancellable(
    Executor executor,
    Callable<T> action
) {
    CompletableFuture<T> result = new CompletableFuture<>();

    FutureTask<T> task = new FutureTask<>(action) {
        @Override
        protected void done() {
            try {
                result.complete(get());
            } catch (CancellationException e) {
                result.cancel(false);
            } catch (ExecutionException e) {
                result.completeExceptionally(e.getCause());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                result.completeExceptionally(e);
            }
        }
    };

    result.whenComplete((value, error) -> {
        if (result.isCancelled()) {
            task.cancel(true);
        }
    });

    try {
        executor.execute(task);
    } catch (RejectedExecutionException e) {
        result.completeExceptionally(e);
    }

    return result;
}
~~~

Cách hoạt động:
1. FutureTask giữ handle của task thật.
2. Executor chạy FutureTask.
3. Khi task xong, done chuyển kết quả hoặc lỗi sang CompletableFuture.
4. Nếu caller cancel result, callback gọi task.cancel(true).
5. FutureTask cố gắng interrupt worker nếu task đang chạy.
6. Task chỉ dừng sớm nếu code hoặc blocking API phản ứng với interrupt.

Đây là cầu nối giữa hai abstraction. Nó không bảo đảm hủy được native call, remote operation hoặc code cố tình bỏ qua interrupt. Trong production, cần kiểm thử với executor và thư viện I/O cụ thể, đồng thời xử lý rejection, cleanup và cancellation race.

## 10. Hủy I/O cần API cụ thể

Một task có thể bị interrupt nhưng request bên dưới vẫn tiếp tục nếu client hoặc driver không hỗ trợ cancellation theo cách đang dùng.

Cần phân biệt:
- Dừng chờ ở thread hiện tại.
- Hủy request trong HTTP client.
- Cancel statement hoặc query trong database driver.
- Đóng socket/channel.
- Gửi lệnh cancel tới remote service.
- Bù trừ side effect đã được remote service chấp nhận.

Ví dụ với API bất đồng bộ của HTTP client, handle request thường là một CompletableFuture hoặc một đối tượng riêng do client trả về. Phải đọc contract của client để biết cancel có đóng connection, gửi reset, ngừng đọc response hay chỉ ngừng giao kết quả cho caller.

### 10.1. Không giả định timeout đã rollback

Nếu server nhận lệnh tạo đơn hàng rồi client timeout trước khi nhận response, đơn hàng có thể đã được tạo. Retry không có idempotency key có thể tạo đơn hàng thứ hai.

Với side effect:
1. Sinh command ID/idempotency key ổn định.
2. Gửi request cùng key khi retry.
3. Nếu timeout, tra cứu trạng thái theo key.
4. Chỉ retry hành động chưa được xác nhận theo contract.
5. Dùng compensation nếu nghiệp vụ cần hoàn tác một side effect đã xảy ra.

Cancellation là tín hiệu điều khiển; rollback là một quy trình nghiệp vụ riêng.

## 11. Cancel và các stage chạy trên executor khác nhau

Ví dụ:

~~~java
CompletableFuture<Result> pipeline =
    CompletableFuture
        .supplyAsync(() -> cpuTransform(input), cpuExecutor)
        .thenCompose(value ->
            CompletableFuture.supplyAsync(
                () -> blockingLookup(value),
                ioExecutor
            )
        )
        .thenApply(this::toResult);
~~~

Cancel pipeline không tự bảo đảm:
- CPU task đang chạy nhận interrupt.
- I/O lookup bị hủy ở client.
- Các task đã submit nhưng chưa bắt đầu bị loại khỏi executor.
- Side effect của stage trước được rollback.

Nếu cần hủy từng stage, phải lưu handle tương ứng. Một cách tổ chức là tạo operation context chứa cancellation token, FutureTask handles và request handles của client.

Không nên chỉ giữ future cuối cùng rồi giả định có thể điều khiển toàn bộ công việc phía dưới.

## 12. Thiết kế cancellation scope cho dataflow graph

Một graph có thể có nhiều nhánh:

~~~mermaid
flowchart TD
    S["Source"] --> V["Validate"]
    V --> P["Price calculation"]
    P --> I["Inventory reservation"]
    P --> A["Analytics"]
    P --> N["Notification"]
    I --> C["Confirm order"]
    A --> AS["Analytics sink"]
    N --> NS["Notification sink"]
~~~

Khi caller hủy request:
- Price calculation có thể dừng nếu chưa cần thiết nữa.
- Inventory reservation cần hủy hoặc giải phóng reservation theo contract.
- Analytics có thể tiếp tục nếu là nhánh durable và không phụ thuộc request lifetime.
- Notification có thể đã được gửi; không thể giả định cancel future thu hồi email.

Cần phân loại node:
- **Request-scoped:** hết nhu cầu khi request bị hủy.
- **Shared:** còn consumer khác sử dụng.
- **Durable/background:** được phép tiếp tục sau khi request kết thúc.
- **Side-effecting:** cần idempotency hoặc compensation.

Cancellation scope chỉ nên hủy node thuộc ownership của scope đó.

## 13. Cancellation propagation có chủ đích

Một cách triển khai là lưu các handle có thể hủy vào một context:

~~~java
final class OperationScope {
    private final AtomicBoolean cancelled = new AtomicBoolean();
    private final List<Future<?>> tasks = new CopyOnWriteArrayList<>();

    void register(Future<?> task) {
        if (cancelled.get()) {
            task.cancel(true);
            return;
        }

        tasks.add(task);

        if (cancelled.get() && tasks.remove(task)) {
            task.cancel(true);
        }
    }

    void cancel() {
        if (!cancelled.compareAndSet(false, true)) {
            return;
        }

        for (Future<?> task : tasks) {
            task.cancel(true);
        }
        tasks.clear();
    }

    boolean isCancelled() {
        return cancelled.get();
    }
}
~~~

Đoạn code minh họa xử lý race khi task được đăng ký đồng thời với lúc scope bị hủy. Trong production, cần giới hạn số handle giữ lại, loại bỏ handle sau completion và quản lý resource-specific cancellation riêng.

Không nên đăng ký mọi task đã hoàn tất vào danh sách vô thời hạn; danh sách handle cũng là state cần cleanup.

### 13.1. Hủy sibling khi fail-fast

Nếu một node bắt buộc thất bại, scope có thể hủy các sibling thuộc cùng request. Nhưng nếu sibling là durable branch hoặc shared task, phải giữ chúng chạy.

Đừng triển khai quy tắc “một lỗi hủy mọi thứ” nếu graph có nhánh độc lập hoặc side effect cần hoàn tất.

## 14. Cancellation và backpressure

Nếu producer tiếp tục tạo task trong lúc consumer đã hủy, hệ thống có thể tích lũy task không còn hữu ích.

Khi cancellation được yêu cầu:
- Ngừng nhận input mới thuộc scope.
- Không submit stage mới cho task đã bị hủy.
- Hủy task đang chờ nếu executor cho phép.
- Gửi tín hiệu tới task đang chạy.
- Dọn queue và buffer theo policy.
- Bỏ qua kết quả muộn không còn được phép commit.
- Giữ durable event nếu cần replay.

Cancellation và backpressure bổ trợ nhau: backpressure giới hạn lượng việc được nhận; cancellation loại bỏ công việc đã mất nhu cầu. Cả hai cần được thiết kế cùng admission control.

## 15. Race giữa completion và cancellation

Completion và cancellation có thể xảy ra gần như đồng thời. CompletableFuture dùng cơ chế completion cạnh tranh: chỉ một kết quả cuối cùng thắng.

Các trường hợp:
- Result hoàn tất trước: cancel trả false.
- Cancel thắng trước: result ở trạng thái cancelled; completion muộn không thay đổi trạng thái.
- Timeout thắng trước: result exceptional với TimeoutException.
- Fallback thắng trước: result hoàn tất bình thường với fallback.

Điều này chỉ xác định trạng thái của future. Task bên dưới vẫn có thể tiếp tục hoặc đã tạo side effect.

### 15.1. Kiểm tra trước side effect

Task nên kiểm tra cancellation/deadline trước khi thực hiện side effect quan trọng:

~~~java
token.throwIfCancelled();
deadline.throwIfExpired();

paymentClient.capture(command, idempotencyKey);
~~~

Nhưng có một race giữa lần kiểm tra và lúc gửi request. Nếu cần bảo đảm mạnh hơn, phải dùng transaction, idempotency hoặc cơ chế fencing/version ở hệ thống nhận.

Không thể bảo đảm atomic giữa một AtomicBoolean cục bộ và một remote side effect chỉ bằng cách kiểm tra token.

## 16. Cancellation, timeout và lỗi là ba trạng thái khác nhau

| Tình huống | Future state | Task phía dưới | Chính sách thường cần |
| --- | --- | --- | --- |
| Caller không còn cần kết quả | Cancelled | Có thể vẫn chạy | Gửi tín hiệu dừng và cleanup |
| Deadline hết | TimeoutException hoặc fallback | Có thể vẫn chạy | Hủy task/resource, ghi nhận deadline |
| Dependency thất bại | Exceptional | Thường đã kết thúc hoặc lỗi | Retry/fallback/DLQ |
| Executor từ chối task | Exceptional với rejection | Task chưa được chạy | Backpressure/reject |
| Task bị interrupt | Có thể exceptional hoặc cancelled tùy bridge | Có thể dừng nếu hợp tác | Cleanup và giữ interrupt semantics |
| Remote request bị cancel | Future/client-specific state | Server có thể đã xử lý | Idempotency/tra cứu/compensation |

Đừng biến mọi lỗi thành CancellationException. Cần giữ nguyên nguyên nhân để metric, retry và vận hành phân biệt được caller cancellation, timeout, dependency failure và overload.

## 17. Quan sát cancellation trong production

Theo dõi các metric sau:

- Cancellation request count theo graph, operator và reason.
- Số task thực sự dừng sau cancellation.
- Thời gian từ cancellation request đến task termination.
- Số task vẫn chạy sau khi result future đã cancelled.
- Số HTTP/database operation đã được client cancel.
- Timeout count và late completion count.
- In-flight task, queue depth và rejected execution.
- Resource được giải phóng sau cancellation.
- Side effect cần tra cứu hoặc compensation.
- Cancellation rate theo endpoint và caller.

Một chỉ số đặc biệt hữu ích là **orphaned work**: task vẫn chạy dù không còn consumer hợp lệ. Nếu số lượng này tăng, cancellation chỉ đang đổi trạng thái future mà chưa giải phóng tài nguyên thực tế.

## 18. Kiểm thử cancellation

Nên kiểm thử các tình huống:

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Cancel trước khi task bắt đầu | Task không thực hiện work nếu FutureTask đã bị cancel |
| Cancel khi task đang chạy | Interrupt được gửi; task hợp tác dừng |
| Task bỏ qua interrupt | Hệ thống phát hiện task còn chạy và giới hạn ảnh hưởng |
| Cancel dependent stage | Upstream/shared source không bị hủy ngoài ý muốn |
| Cancel allOf | Các input future vẫn có semantics riêng |
| anyOf có một winner | Loser được hủy nếu policy yêu cầu và có handle |
| Timeout trước completion | Future timeout; underlying task được xử lý theo policy |
| Completion trước timeout | Timeout không ghi đè kết quả |
| I/O timeout sau khi server nhận lệnh | Idempotency/lookup tránh side effect trùng |
| Cancel trong lúc đăng ký task | Không bỏ sót handle do race |
| Cancel nhiều lần | Cleanup idempotent, không giải phóng resource hai lần |
| Executor shutdown | Task chờ và task đang chạy được xử lý theo policy |

Dùng latch/barrier trong test để điều khiển thời điểm task bắt đầu, đi vào blocking và hoàn tất. Tránh dùng sleep dài để giả định chính xác race.

## 19. Quy trình thiết kế cancellation cho một pipeline

1. **Xác định owner:** ai có quyền hủy operation?
2. **Xác định scope:** request, graph, branch hay một record?
3. **Phân loại node:** request-scoped, shared, durable hay side-effecting?
4. **Giữ task handle:** FutureTask/ExecutorService hoặc API cancellation riêng.
5. **Thiết kế cooperative stop:** interrupt, token hoặc API-specific cancel.
6. **Truyền deadline:** dùng thời gian còn lại qua từng stage.
7. **Giới hạn in-flight:** ngừng nhận và submit task mới khi scope bị hủy.
8. **Cleanup:** đóng resource, release permit và xóa handle.
9. **Bảo vệ side effect:** idempotency, lookup hoặc compensation.
10. **Xử lý race:** completion, timeout và cancel phải có kết quả thắng rõ.
11. **Quan sát:** đo orphaned work và cancellation latency.
12. **Kiểm thử:** task queued/running, I/O, shared branch, shutdown và duplicate side effect.

Mỗi stage cần công bố cancellation contract: cách nhận tín hiệu, thời gian phản hồi dự kiến, resource được đóng, side effect có thể đã xảy ra và điều kiện hoàn tất cleanup.

## 20. Bài thực hành: hủy request đặt hàng

Một request đặt hàng chạy graph:

~~~mermaid
flowchart LR
    S["Request"] --> V["Validate"]
    V --> P["Price calculation"]
    P --> I["Reserve inventory"]
    P --> A["Analytics event"]
    I --> D["Persist order"]
    D --> N["Send notification"]
~~~

Giả sử caller disconnect sau khi inventory reservation bắt đầu nhưng trước khi nhận response.

Hãy trả lời:

1. Cancel future tổng có dừng reservation không?
2. Nếu reservation chạy bằng supplyAsync, cancel(true) có interrupt worker không?
3. Reservation API cần hỗ trợ gì để có thể hủy hoặc giải phóng?
4. Analytics event có nên bị hủy cùng request không?
5. Nếu database đã commit nhưng response bị timeout, retry đặt hàng cần dùng gì?
6. Khi caller disconnect, stage nào request-scoped và stage nào durable?
7. Làm sao tránh notification gửi hai lần?
8. Metric nào cho biết task vẫn chạy sau khi caller đã disconnect?

<details>
<summary>Gợi ý lời giải</summary>

Cancel future tổng chỉ đổi trạng thái kết quả; không tự dừng supplier hoặc reservation. CompletableFuture.cancel(true) không interrupt worker. Cần giữ task handle hoặc dùng API reservation có cancellation/release operation. Nếu reservation đã thành công, phải release bằng token/reservation ID theo contract và bảo đảm release idempotent.

Analytics có thể là durable branch được phát qua outbox và tiếp tục sau khi request kết thúc. Nếu database đã commit, retry cần idempotency key ổn định và truy vấn trạng thái order trước khi tạo lại. Notification nên gắn với order ID và có deduplication/outbox để tránh gửi lặp. Theo dõi orphaned task, reservation còn mở, request cancellation latency, late completion và notification duplicate.

</details>

### Câu hỏi tự kiểm tra

1. **CompletableFuture.cancel(true) có interrupt supplier không?** Không; tham số mayInterruptIfRunning không điều khiển interrupt.
2. **Cancel future có dừng I/O không?** Không bảo đảm; cần cancellation API của client hoặc đóng resource.
3. **Cancel dependent stage có hủy upstream không?** Không tự động.
4. **allOf bị cancel có hủy mọi input future không?** Không.
5. **orTimeout có dừng task bên dưới không?** Không tự bảo đảm; nó hoàn tất future bằng TimeoutException.
6. **Interrupt có phải lệnh dừng cưỡng bức không?** Không; task và API phải hợp tác.
7. **Khi nào dùng FutureTask?** Khi cần giữ handle để cancel task và gửi interrupt tới worker.
8. **Timeout có chứng minh remote side effect chưa xảy ra không?** Không; cần idempotency và tra cứu trạng thái.
9. **Cancellation scope nên dựa trên điều gì?** Ownership, dependency, shared work và semantics của side effect.
10. **Orphaned work là gì?** Task tiếp tục chạy dù kết quả không còn consumer hợp lệ.

## 21. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Cancellation** | Tín hiệu cho biết công việc không còn cần tiếp tục |
| **Cancelled future** | Future hoàn tất exceptional bằng CancellationException |
| **Underlying task** | Công việc thực tế được executor thực thi |
| **Interrupt** | Tín hiệu hợp tác gửi tới thread |
| **Cancellation token** | Cờ hoặc đối tượng truyền tín hiệu dừng qua nhiều stage |
| **FutureTask** | Future đồng thời là Runnable, cho phép điều khiển task |
| **Dependent stage** | Stage được tạo từ kết quả của stage khác |
| **Cancellation propagation** | Cơ chế chuyển yêu cầu hủy qua các node liên quan |
| **Cancellation scope** | Phạm vi operation mà một caller có quyền hủy |
| **Deadline** | Thời điểm cuối mà kết quả còn hữu ích |
| **Orphaned work** | Task vẫn chạy dù không còn consumer hợp lệ |
| **Idempotency key** | Định danh ổn định để request gửi lại không tạo side effect trùng |
| **Compensation** | Hành động nghiệp vụ bù trừ side effect đã xảy ra |
| **Backpressure** | Điều tiết lượng công việc được nhận theo capacity downstream |

## 22. Kết luận

CompletableFuture.cancel thay đổi trạng thái của future, không tự dừng computation được submit ở phía dưới. Tham số mayInterruptIfRunning không gửi interrupt tới thread chạy supplier. Cancellation của dependent stage, allOf và anyOf cũng không phải một cơ chế hủy toàn graph.

Muốn dừng task thực sự, cần giữ task handle như FutureTask, gửi interrupt hoặc cancellation token, và bảo đảm code đang chạy hợp tác dừng. Muốn dừng I/O, cần dùng cancellation API hoặc đóng resource theo contract của client. Với side effect từ xa, timeout và cancellation không chứng minh thao tác chưa xảy ra; hãy dùng idempotency, tra cứu trạng thái hoặc compensation.

Một thiết kế dataflow tốt xác định rõ cancellation owner, scope, task handle, resource cleanup, deadline, backpressure và chính sách cho shared/durable branch. Khi các hợp đồng này rõ ràng, hệ thống có thể ngừng công việc không còn cần thiết mà vẫn bảo vệ dữ liệu và tránh task mồ côi.
