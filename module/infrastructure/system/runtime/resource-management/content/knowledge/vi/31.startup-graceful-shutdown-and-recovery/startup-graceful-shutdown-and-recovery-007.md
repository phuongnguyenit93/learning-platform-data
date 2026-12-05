# Hủy tác vụ nền và chờ cleanup hoàn thành

## 1. Vì sao hủy task phải đi cùng cleanup?

Một task nền có thể giữ thread, connection, socket, file descriptor, direct buffer, transaction, semaphore permit hoặc temporary file. Khi caller không còn cần kết quả, việc chỉ đánh dấu Future là cancelled chưa chắc đã dừng phần công việc đang chạy và càng không bảo đảm các resource đã được trả lại.

Ví dụ:
- Một job export bị người dùng hủy nhưng worker vẫn đọc database và giữ connection.
- Một HTTP request timeout nhưng task nền vẫn chờ response body, giữ socket và buffer.
- Một scheduled task bị cancel nhưng entry delayed vẫn nằm trong scheduler queue.
- Một consumer bị shutdown khi đang xử lý message; process ack message trước khi transaction hoàn tất, khiến công việc bị mất.
- Một task bị interrupt nhưng catch InterruptedException rồi tiếp tục chạy, khiến shutdown không thể kết thúc.

Hủy task an toàn cần giải quyết ba việc riêng:
1. Ngừng nhận thêm công việc hoặc ngừng tạo child task.
2. Yêu cầu task đang chạy dừng tại điểm có thể dừng an toàn.
3. Chờ task kết thúc phần xử lý và cleanup resource mà nó sở hữu.

Trong module RUNTIME_RESOURCE_MANAGEMENT, cancellation là một phần của quản lý vòng đời tài nguyên. Bài này tập trung vào cooperative cancellation, interrupt, Future semantics, ownership, cleanup completion và graceful shutdown có deadline.

## 2. Cancellation request không đồng nghĩa task đã dừng

Cần phân biệt các mốc:

- Cancel requested: một thành phần yêu cầu task dừng.
- Cancellation observed: task nhận biết yêu cầu và bắt đầu thoát.
- Work stopped: task không còn thực hiện nghiệp vụ hoặc I/O.
- Cleanup completed: resource do task sở hữu đã được đóng/trả lại.
- Cancellation acknowledged: coordinator nhận được xác nhận rằng task đã dừng và cleanup hoàn tất.

Một API có thể báo Future đã cancelled trước khi worker thực sự thoát khỏi method. Nếu coordinator đóng connection pool ngay sau khi gọi cancel, worker có thể vẫn đang dùng connection hoặc đang cleanup.

Định nghĩa contract rõ ràng: khi nào caller được phép coi task đã dừng? Với task giữ resource, mốc quan trọng thường là cleanup completed, không chỉ cancel requested.

### 2.1. Kết quả nghiệp vụ và trạng thái thực thi là hai thứ khác nhau

Một operation có thể đã commit side effect trước khi cancellation tới. Hủy việc chờ response không thể đảo ngược commit. Nếu outcome không rõ, cần tra cứu operation ID hoặc reconciliation; không đánh dấu FAILED rồi chạy lại một operation non-idempotent với identity mới.

## 3. Task lifecycle và state machine

Một state machine minh họa:

    CREATED
       |
       | accepted
       v
    QUEUED
       |
       | worker starts
       v
    RUNNING
       |
       +---- normal result ------> COMPLETED
       |
       +---- exception ----------> FAILED
       |
       +---- cancel requested ---> CANCEL_REQUESTED
                                      |
                                      v
                                  CANCELLING
                                      |
                                      v
                                   CLEANING
                                      |
                                      v
                                   CANCELLED

Các transition khác:
- QUEUED -> CANCELLED: hủy trước khi worker bắt đầu; task phải được gỡ khỏi queue hoặc được worker bỏ qua.
- RUNNING -> TIMED_OUT: deadline hết; task vẫn cần cooperative stop và cleanup.
- CANCELLING -> COMPLETED: công việc đã hoàn tất trước khi quan sát cancel; policy phải xác định kết quả nào thắng.
- CLEANING -> FAILED: cleanup có lỗi; cần ghi nhận cả lỗi chính và lỗi cleanup.

Không dùng một boolean cancelled để biểu diễn toàn bộ lifecycle. Tách cancellation requested, work completion và cleanup completion giúp tránh race và báo trạng thái sai.

## 4. Cooperative cancellation

Cách an toàn phổ biến là cooperative cancellation: task định kỳ kiểm tra stop signal hoặc deadline tại các điểm có thể dừng mà không làm hỏng invariant.

Ví dụ:

    void runJob(CancellationToken token) throws Exception {
        try (InputStream input = openInput();
             OutputStream output = openOutput()) {
            while (hasMoreWork()) {
                token.throwIfCancellationRequested();
                processNextChunk(input, output);
            }
            output.flush();
        }
    }

Task kiểm tra token giữa các chunk. try-with-resources đóng stream khi thoát bình thường, do exception hoặc do cancellation được phát hiện.

Điểm kiểm tra phải đủ thường xuyên để phản hồi trong thời gian yêu cầu, nhưng không cần kiểm tra ở mọi instruction. Với một bước I/O dài, cần timeout/cancel API riêng vì task không thể kiểm tra token khi đang bị block bên trong call đó.

### 4.1. Chọn cancellation checkpoint

Checkpoint phù hợp thường nằm:
- Giữa các batch hoặc chunk.
- Trước khi bắt đầu child task mới.
- Trước khi acquire resource mới.
- Trước khi commit một side effect có thể tránh được.
- Sau khi một dependency call trả về.
- Trước khi retry hoặc schedule lần tiếp theo.

Không dừng giữa một critical section nếu điều đó để lại state không nhất quán. Hãy hoàn thành atomic unit nhỏ nhất hoặc rollback trước khi thoát.

## 5. Java Thread interruption

Java dùng interrupt flag như một tín hiệu hợp tác. Gọi:

    workerThread.interrupt();

sẽ đặt trạng thái interrupt của thread. Các blocking method có interruptible semantics như Thread.sleep(), Object.wait() hoặc BlockingQueue.take() có thể ném InterruptedException. Khi exception được ném, interrupt status thường bị clear; code cần quyết định dừng, truyền exception hoặc khôi phục flag.

Interrupt không cưỡng bức dừng mọi đoạn code. Một vòng lặp CPU không kiểm tra interrupt có thể tiếp tục chạy. Native call hoặc thư viện không hỗ trợ cancellation có thể không phản hồi đúng hạn.

### 5.1. Kiểm tra interrupt trong CPU loop

    while (hasMoreItems()) {
        if (Thread.currentThread().isInterrupted()) {
            break;
        }
        processNextItem();
    }

Nếu cần truyền trạng thái cancel lên caller, có thể throw một exception nghiệp vụ phù hợp sau khi đã cleanup. Không chỉ return một kết quả thành công giả khi task thực tế bị hủy giữa chừng.

### 5.2. Interrupt không phải cơ chế đóng mọi resource

Interrupt có thể đánh thức một số blocking operation, nhưng không thay thế việc đóng stream, connection, channel hoặc transaction theo đúng contract. Một số API I/O có cancellation semantics riêng; cần đọc tài liệu driver/client đang dùng và kiểm thử trên phiên bản thực tế.

## 6. Xử lý InterruptedException đúng cách

Một pattern phổ biến:

    try {
        blockingOperation();
    } catch (InterruptedException interrupted) {
        cleanupOwnedResources();
        Thread.currentThread().interrupt();
        return;
    }

Nếu method có thể khai báo throws InterruptedException, có thể cleanup rồi rethrow để caller xử lý. Nếu không thể rethrow, khôi phục interrupt flag sau khi cleanup.

Không làm như sau:

    try {
        queue.take();
    } catch (InterruptedException ignored) {
        // continue forever
    }

Nuốt interruption rồi tiếp tục vòng lặp khiến shutdown/cancellation không có tác dụng.

Nếu cleanup cũng có thể interrupt, dùng policy rõ ràng: cleanup ngắn và bắt buộc có thể chạy trong đoạn xử lý riêng, nhưng vẫn phải có deadline; không xóa interrupt flag vô thời hạn chỉ để chờ mọi thứ.

## 7. Future.cancel semantics

Với Future:

    boolean cancelled = future.cancel(true);

Tham số true yêu cầu interrupt thread đang thực thi task nếu implementation có thể làm điều đó. false chỉ yêu cầu cancel mà không yêu cầu interrupt. Giá trị trả về cho biết yêu cầu cancel được chấp nhận theo trạng thái Future; nó không phải xác nhận worker đã dừng.

Các trường hợp:
- Task chưa start: executor có thể không chạy task nữa; queue removal phụ thuộc implementation.
- Task đang chạy: interrupt được gửi best-effort; task phải hợp tác.
- Task đã hoàn tất: cancel thường không thay đổi kết quả.
- Task đang cleanup: Future có thể báo cancelled trước khi cleanup thực sự kết thúc.

Không dùng future.isDone() hoặc CancellationException từ future.get() làm bằng chứng resource đã được release.

### 7.1. Chờ task termination riêng với Future state

Nếu coordinator cần xác nhận cleanup hoàn tất, task wrapper nên cung cấp một completion signal riêng được hoàn thành trong finally sau cleanup:

    Throwable outcome = null;
    try {
        doWork();
    } catch (Throwable failure) {
        outcome = failure;
    }

    try {
        closeOwnedResources();
    } catch (Throwable cleanupFailure) {
        if (outcome == null) outcome = cleanupFailure;
        else outcome.addSuppressed(cleanupFailure);
    }

    if (outcome == null) {
        cleanupCompleted.complete(null);
    } else {
        cleanupCompleted.completeExceptionally(outcome);
        if (outcome instanceof InterruptedException) {
            Thread.currentThread().interrupt();
        }
        if (outcome instanceof Error) throw (Error) outcome;
        throw new CompletionException(outcome);
    }

Đây là pseudo-code mô tả completion contract; implementation thực tế phải giữ nguyên quy tắc propagate lỗi của task, không nuốt Error hoặc exception nghiệp vụ. Coordinator có thể yêu cầu cancel qua Future rồi chờ cleanupCompleted với deadline. Signal chỉ thành công khi closeOwnedResources đã hoàn tất; cleanup failure phải được truyền qua completeExceptionally hoặc kết quả tổng hợp.

## 8. CompletableFuture không tự bảo đảm interrupt computation

CompletableFuture biểu diễn kết quả bất đồng bộ và chuỗi stage. Gọi cancel(true) làm CompletableFuture hoàn tất theo trạng thái cancellation, nhưng không có bảo đảm chung rằng computation đang chạy trên executor bị interrupt hoặc dừng.

Ví dụ:

    CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::blockingCall, executor);

    result.cancel(true);

Không nên suy ra blockingCall đã dừng. Nếu cần cancellation vật lý, giữ handle riêng cho task/worker hoặc truyền CancellationToken vào computation; Future của kết quả chỉ là một phần của control contract.

### 8.1. Cancellation phải đi qua chuỗi stage

Một pipeline có thể tạo child future, retry hoặc callback. Hủy future ngoài cùng không nhất thiết hủy mọi child task đã submit. Thiết kế phải giữ quan hệ parent-child và propagate cancellation tới operation thực sự giữ resource.

Khi một stage không còn cần kết quả, ngăn stage tiếp theo được submit. Nếu child task đã chạy, gửi stop signal và chờ cleanup riêng.

## 9. Cancellation token và deadline

Một CancellationToken là abstraction để truyền yêu cầu dừng qua nhiều lớp mà không phụ thuộc trực tiếp vào Thread object.

Token có thể cung cấp:
- isCancellationRequested().
- throwIfCancellationRequested().
- cancellation reason.
- deadline hoặc remaining time.
- đăng ký callback ngắn để đánh thức operation.
- liên kết parent token với child token.

Ví dụ khái niệm:

    interface CancellationToken {
        boolean isCancellationRequested();
        long remainingNanos();
        void throwIfCancellationRequested();
    }

Không cho callback cancellation thực hiện cleanup nặng ngay trên thread gọi cancel. Callback nên đặt cờ, đóng/wakeup primitive được hỗ trợ hoặc dispatch cleanup sang owner thread.

Deadline và cancellation có quan hệ nhưng không đồng nhất:
- Deadline là thời điểm sau đó kết quả không còn hữu ích theo contract.
- Cancellation là yêu cầu ngừng thực thi.
- Cleanup deadline là giới hạn riêng để trả resource an toàn.

## 10. Propagate cancellation theo task tree

Một request có thể tạo nhiều child task:

    Request
      |
      +-- load profile
      |
      +-- load permissions
      |
      +-- load recommendations
             |
             +-- query cache

Khi parent bị cancel, child không còn cần thiết có thể nhận cancellation. Nhưng không hủy shared task nếu task đó còn được caller khác sử dụng.

Mỗi child cần xác định:
- Ai tạo và sở hữu child?
- Child có shared với request khác không?
- Ai có quyền cancel?
- Resource nào child đang giữ?
- Parent phải chờ child cleanup hay chỉ ngừng chờ kết quả?

Cancellation tree phải phản ánh ownership thực tế, không chỉ cấu trúc Future.

## 11. Hủy task đang nằm trong queue

Task chưa chạy thường dễ hủy hơn task đang chạy, nhưng cần kiểm tra queue semantics.

Với ThreadPoolExecutor, FutureTask.cancel(false) có thể đánh dấu task cancelled nhưng task vẫn còn trong queue tùy cách submit/wrapper. Có thể dùng remove(task) hoặc purge() để loại cancelled task nếu implementation hỗ trợ và cần thu hồi retained memory sớm.

Với ScheduledThreadPoolExecutor, task delayed bị cancel có thể còn nằm trong delay queue cho tới khi hết delay nếu remove-on-cancel chưa bật. Có thể cấu hình:

    scheduler.setRemoveOnCancelPolicy(true);

Hoặc gọi purge() theo policy. Kiểm tra behavior theo JDK version và wrapper task đang dùng.

Không chỉ đếm task cancelled; theo dõi queue retained count/bytes sau cancellation để phát hiện cancelled task còn giữ payload hoặc classloader.

## 12. Resource ownership quyết định ai cleanup

Mỗi resource cần một owner rõ ràng:
- Task mở file: task đóng file.
- Task borrow connection: task trả connection sau khi transaction kết thúc.
- Task borrow buffer: task return lease khi mọi consumer hoàn tất.
- Component tạo executor: component shutdown executor.
- Application tạo shared HTTP client: application lifecycle đóng client sau khi mọi user dừng.

Caller cancel không tự động có quyền đóng resource mà task hoặc component khác đang sở hữu. Nếu connection pool là shared dependency, hủy một request không được đóng toàn bộ pool.

Khi chuyển resource sang child task, chuyển ownership hoặc tạo lease rõ ràng. Không để hai owner cùng close một resource mà không có contract idempotent.

## 13. Cleanup phải idempotent và an toàn khi chạy nhiều lần

Cancellation có thể đến đồng thời từ client disconnect, timeout, shutdown hook và operator. Cleanup có thể được gọi nhiều lần.

Dùng atomic state hoặc owner guard để chỉ một đường cleanup thực hiện việc release chính:

    if (closed.compareAndSet(false, true)) {
        closeUnderlyingResource();
    }

Ví dụ chỉ minh họa guard; nếu closeUnderlyingResource() thất bại, policy cần xác định có retry close, đánh dấu BROKEN hay tiếp tục release phần khác.

Cleanup nên:
- Đóng resource theo thứ tự dependency.
- Release permit đúng một lần.
- Hủy timer/child task.
- Flush hoặc rollback theo contract.
- Không phát sinh side effect mới không cần thiết.
- Ghi nhận cleanup failure.
- Không che mất exception gốc.

### 13.1. Lỗi cleanup và exception gốc

Nếu task thất bại vì lỗi A rồi cleanup lỗi B, giữ A là lỗi chính và ghi B như suppressed/secondary error. Không thay lỗi gốc bằng lỗi close khiến chẩn đoán sai.

try-with-resources trong Java tự quản lý suppressed exception cho AutoCloseable. Với cleanup thủ công nhiều resource, cần có quy tắc tương tự.

## 14. Shared resource, lease và reference counting

Một buffer hoặc client có thể được nhiều consumer dùng chung. Cancellation của một consumer chỉ kết thúc lease của consumer đó; resource chỉ được giải phóng khi không còn borrower.

Với reference-counted buffer:
- Mỗi retain phải có release tương ứng.
- Cancellation phải release reference mà task sở hữu.
- Không release reference của consumer khác.
- Khi ref count về 0, allocator mới có thể tái sử dụng vùng nhớ.

Một connection pool hoặc shared client thường thuộc application/container lifecycle. Request chỉ sở hữu connection lease hoặc request handle, không sở hữu pool gốc.

Theo dõi active lease, age, owner và double-release/underflow. Reference counting sai có thể gây use-after-free hoặc memory leak.

## 15. Cleanup của I/O và database operation

Đối với file/socket:
- Đóng stream/channel khi owner kết thúc.
- Hủy selector registration hoặc listener nếu cần.
- Đóng response body để connection có thể được reuse.
- Xóa temporary file theo policy.
- Đảm bảo cancellation đánh thức blocking read nếu API hỗ trợ.

Đối với JDBC:
- Hủy Statement nếu driver hỗ trợ.
- Dùng query/transaction timeout.
- Rollback transaction chưa commit.
- Đóng ResultSet/Statement.
- Trả connection về pool sau khi operation thực sự dừng.
- Không trả connection trong khi driver vẫn dùng nó.

Statement.cancel() cũng phụ thuộc driver/database; có thể chỉ gửi yêu cầu cancel và query vẫn cần thời gian để dừng. Đo thời gian từ cancel request tới query termination và connection return.

## 16. Cleanup của scheduled và recurring task

Một scheduled task bị cancel cần ngăn occurrence tiếp theo chạy. Với periodic task:
- Cancel ScheduledFuture.
- Xóa task đã cancel khỏi delay queue nếu policy yêu cầu.
- Dừng producer tạo occurrence mới.
- Chờ lần chạy hiện tại kết thúc và cleanup.
- Không schedule retry/next tick sau khi state chuyển STOPPING.

Một task đang chạy có thể cancel periodic future nhưng vẫn cần cooperative stop. Cancel future chỉ ngăn lần chạy tương lai hoặc yêu cầu interrupt theo semantics; nó không thay thế chờ lần chạy hiện tại cleanup.

## 17. Completion signal phải được phát sau cleanup

Coordinator cần một signal có semantics rõ ràng: khi signal hoàn tất, task đã ngừng sử dụng resource và cleanup đã chạy xong.

Có thể dùng:
- CompletableFuture cleanupCompletion.
- CountDownLatch cleanupDone.
- Phaser/structured task scope.
- CompletionStage được hoàn tất trong finally.
- Task registry có trạng thái CLEANED.

Không complete signal ngay khi nhận cancel request. Không complete khi chỉ đánh dấu Future cancelled.

Nếu cleanup thất bại, completion nên mang outcome thể hiện lỗi; coordinator có thể tiếp tục đóng resource khác nhưng không báo cleanup thành công giả.

## 18. Chờ cleanup mà không block thread điều phối

Một coordinator có thể cần chờ task cleanup, nhưng không nên block event loop hoặc thread nhận OS signal.

Cách làm:
- Signal handler/native signal path chỉ ghi nhận yêu cầu.
- Dedicated control thread hoặc lifecycle coordinator quản lý state.
- Dùng CompletionStage/allOf hoặc callback để phối hợp bất đồng bộ.
- Nếu cần await blocking, thực hiện trên shutdown coordinator thread có deadline.
- Giữ control path riêng khỏi executor đang bị saturation.

Ví dụ:

    CompletableFuture<Void> allCleaned =
        CompletableFuture.allOf(
            taskA.cleanupCompletion(),
            taskB.cleanupCompletion(),
            taskC.cleanupCompletion()
        );

    allCleaned.orTimeout(cleanupBudget, TimeUnit.MILLISECONDS);

orTimeout làm future hoàn tất exceptionally khi hết thời gian; nó không tự dừng các task con. Coordinator vẫn cần gửi cancellation và quyết định fallback nếu cleanup không hoàn tất.

## 19. Graceful shutdown: dừng nhận việc trước, rồi drain

Trình tự shutdown tham khảo:

1. Chuyển application state từ RUNNING sang QUIESCING bằng atomic transition.
2. Đánh readiness false và ngừng nhận request/job mới.
3. Dừng scheduler/producer tạo task mới.
4. Hủy task queued không còn cần thiết hoặc hết deadline.
5. Gửi cancellation tới task đang chạy theo policy.
6. Chờ task hoàn tất hoặc cleanup trong grace period.
7. Đóng dependency sau khi consumer của dependency đã dừng.
8. Flush telemetry/log trong budget còn lại.
9. Đánh dấu TERMINATED.

Không đóng connection pool trước khi task đang chạy trả connection. Không đóng shared HTTP client khi child task vẫn đang dùng response body. Dùng dependency graph để xác định thứ tự cleanup.

### 19.1. Shutdown state machine

    RUNNING
       |
       v
    QUIESCING
       |
       v
    CANCELLING / DRAINING
       |
       v
    CLEANING
       |
       v
    TERMINATED

Mọi transition cần idempotent. Nếu nhiều nguồn yêu cầu shutdown, một coordinator làm owner cleanup; các nguồn khác chỉ quan sát hoặc nâng mức độ khẩn cấp theo policy.

## 20. ExecutorService shutdown và awaitTermination

Với ExecutorService:

    executor.shutdown();

shutdown() ngừng nhận task mới nhưng cho task đã submit tiếp tục chạy, bao gồm task đang queued.

Có thể chờ:

    boolean terminated =
        executor.awaitTermination(10, TimeUnit.SECONDS);

awaitTermination chờ executor terminated trong thời gian tối đa được chỉ định. Nó phải chạy trên lifecycle/shutdown thread, không chạy trên event loop hoặc worker thuộc chính executor đang được chờ.

Nếu hết thời gian:

    List<Runnable> neverStarted = executor.shutdownNow();

shutdownNow() cố gắng interrupt task đang chạy và trả về danh sách task chưa bắt đầu theo implementation. Đây là best-effort; không bảo đảm task đang chạy dừng hoặc cleanup hoàn tất.

Sau shutdownNow, có thể tiếp tục awaitTermination trong phần budget còn lại. Task chưa chạy được trả về cần được xử lý: mark cancelled, release retained payload/lease hoặc chuyển durable nếu contract yêu cầu.

### 20.1. Không chờ executor từ chính worker của nó

Nếu một worker gọi shutdown rồi awaitTermination trên chính executor, nó có thể chờ termination bao gồm chính thread đang block. Đây là self-deadlock. Gọi lifecycle coordination từ thread bên ngoài pool.

### 20.2. Không dựa vào daemon thread để cleanup

Daemon thread không giữ JVM sống khi các non-daemon thread đã kết thúc. Dùng daemon worker cho background work có thể khiến process thoát giữa cleanup. Graceful shutdown phải có coordinator non-daemon hoặc lifecycle hook được chờ trong deadline.

## 21. Deadline cho cancellation và cleanup

Một shutdown grace period cần chia ngân sách:
- Stop admission và producer.
- Cancel queued/in-flight work.
- Chờ task phản hồi.
- Cleanup resource.
- Đóng shared dependency.
- Flush telemetry và kết thúc.

Ví dụ orchestrator cho 30 giây:
- 3 giây dừng admission và producer.
- 15 giây cho task cancellation/drain.
- 8 giây cleanup dependency.
- 2 giây dự phòng.

Đây chỉ là ví dụ; không cấp toàn bộ 30 giây cho mỗi bước. Mỗi bước dùng remaining time của một deadline tổng dựa trên monotonic clock.

Khi hết cleanup deadline:
- Ghi nhận task/resource chưa cleanup.
- Hủy operation còn có thể hủy an toàn.
- Đóng resource theo forced policy nếu owner xác nhận an toàn.
- Để process/container termination xử lý phần còn lại theo grace period.
- Bảo đảm operation durable có thể được phục hồi/reconcile khi restart.

Không gọi Thread.stop() để ép task dừng; thao tác đó có thể làm hỏng invariant và trạng thái shared resource.

## 22. Cancellation trong reactive và async pipeline

Trong Reactive Streams, cancel subscription yêu cầu publisher ngừng phát thêm signal cho subscriber. Nó không tự bảo đảm external I/O đã dừng hoặc resource đã được release ngay lập tức.

Với reactive pipeline:
- Dùng doFinally/doOnCancel hoặc resource operator phù hợp để cleanup.
- Giữ Disposable/Cancellable handle của subscription.
- Propagate cancellation tới HTTP/JDBC client nếu hỗ trợ.
- Không block event loop trong cleanup.
- Trả pooled buffer đúng reference count.
- Không swallow cancellation như lỗi nghiệp vụ thông thường.

Với callback API, cancellation handle phải được lưu và gọi đúng owner. Nếu callback có thể tới sau cancellation, kiểm tra state trước khi sử dụng resource và cleanup payload đến muộn.

## 23. External side effect và cancellation không chắc chắn

Một task gửi payment, email hoặc gọi cloud API có thể đã tạo side effect trước khi cancellation tới. Không thể coi cancel là rollback.

Cần:
- Idempotency key ổn định qua retry.
- Operation ID để query trạng thái.
- Reconciliation khi outcome không xác định.
- Transaction/outbox/inbox cho boundary phù hợp.
- Compensation nếu workflow hỗ trợ và nghiệp vụ cho phép.

Cancellation có thể dừng chờ response trong khi remote operation vẫn hoàn tất. Không tạo operation mới với key mới chỉ vì caller đã cancel hoặc timeout.

## 24. Observability cho cancellation và cleanup

Theo dõi:
- Cancel requests theo reason: user, timeout, shutdown, parent cancellation.
- Cancellation requested -> observed latency.
- Cancellation observed -> cleanup completed latency.
- Task đang CANCELLING/CLEANING và age.
- Cancelled-before-start count.
- Interrupt requested và interrupt observed count.
- Task không phản hồi cancellation trong budget.
- Cleanup success/failure và suppressed error.
- Resource lease còn active sau cancellation.
- Connection/file/socket/buffer được trả sau cleanup.
- Queue retained task count/bytes sau purge.
- Shutdown phase duration và số task còn lại khi deadline hết.

Log/trace nên liên kết operation ID, task ID, executor name, resource owner và cancellation reason. Không dùng task ID hoặc user ID làm metric label có cardinality không giới hạn.

### 24.1. Phân biệt cancel latency với cleanup latency

Cancel latency có thể đo từ request tới khi task quan sát tín hiệu. Cleanup latency đo từ khi task bắt đầu cleanup tới khi resource được release. Một task có thể phản hồi interrupt nhanh nhưng cleanup chậm do close socket hoặc rollback transaction.

Đặt SLO riêng nếu cleanup ảnh hưởng shutdown duration hoặc pool capacity.

## 25. Kiểm thử cancellation và cleanup

Các test nên bao gồm:
- Cancel task trước khi worker start; xác nhận task không thực thi và retained queue entry được gỡ.
- Cancel khi task đang CPU loop; xác nhận cooperative checkpoint dừng trong budget.
- Interrupt khi task đang sleep/take/await; xác nhận InterruptedException được xử lý đúng.
- Task nuốt InterruptedException; test phải phát hiện shutdown timeout.
- Future.cancel(true) nhưng task cleanup kéo dài; xác nhận Future cancelled không bị nhầm với cleanup complete.
- CompletableFuture.cancel(true) khi underlying blocking call chạy; xác nhận cancellation handle thật sự dừng hoặc ghi nhận giới hạn.
- Cancel trong lúc task acquire connection; không rò permit/connection.
- Cancel sau DB commit nhưng trước response; xác nhận operation status/idempotency đúng.
- Cancel recurring task; không có tick mới và lần chạy hiện tại cleanup xong.
- Nhiều nguồn cancel đồng thời; cleanup chỉ release resource một lần.
- Cleanup ném exception; lỗi chính và cleanup error đều được ghi nhận.
- Shutdown executor với queued và running task; xác nhận queued task được xử lý và running task có deadline.
- Shutdown khi connection pool đang được dùng; pool chỉ đóng sau consumer.
- Hết grace period; coordinator ghi rõ task/resource còn lại và process không chờ vô hạn.

Dùng latch, controllable executor, fake clock và test resource có thể quan sát close/release. Không dùng sleep dài để đoán race giữa cancel, task start và cleanup.

Fault injection nên làm I/O không phản hồi tới khi timeout, gửi cancel đồng thời từ client và shutdown coordinator, làm cleanup close ném exception, và cho worker hoàn tất đúng lúc cancellation tới. Xác nhận chỉ một đường release resource chạy, cleanup completion không báo success giả, và hết deadline được ghi nhận cùng task/resource còn giữ.

## 26. Quy trình vận hành khi task không chịu dừng

Khi cancellation hoặc shutdown bị treo:

1. Xác định task ID, owner, executor và cancellation reason.
2. Xem task đang QUEUED, RUNNING, CANCELLING hay CLEANING.
3. Kiểm tra cancellation request đã tới task chưa.
4. Lấy thread dump để tìm blocking call, lock hoặc loop không có checkpoint.
5. Xác định resource đang được giữ: connection, socket, file, buffer, permit hay transaction.
6. Kiểm tra timeout/cancel API của driver/client có tác dụng thực tế không.
7. Xác định task có đang chờ child task hoặc pool mà nó đang giữ resource không.
8. Đánh giá cleanup deadline còn lại.
9. Nếu an toàn, hủy child operation hoặc đóng resource qua đúng owner.
10. Nếu outcome side effect chưa rõ, đánh dấu reconciliation thay vì retry operation mới.
11. Ghi nhận resource không cleanup được và nguyên nhân.
12. Sau incident, bổ sung cancellation checkpoint, timeout, ownership guard hoặc test tương ứng.

Không đóng cưỡng bức shared pool chỉ để làm số active connection về 0 khi worker vẫn đang sử dụng nó. Điều đó có thể biến một task chậm thành lỗi lan rộng.

## 27. Những lỗi thường gặp

1. Coi Future.cancel(true) là xác nhận worker đã dừng.
2. Coi CompletableFuture.cancel(true) luôn interrupt underlying computation.
3. Nuốt InterruptedException rồi tiếp tục chạy.
4. Xóa interrupt flag mà không có policy.
5. Chỉ cancel parent future nhưng bỏ child task.
6. Complete cleanup signal ngay khi nhận cancel request.
7. Đóng connection pool trước khi borrower cleanup.
8. Release buffer khi view/consumer còn sử dụng.
9. Release semaphore permit hai lần hoặc quên release.
10. Dùng Thread.stop() để ép dừng.
11. Block event loop hoặc signal handler để chờ cleanup.
12. Chờ awaitTermination từ worker thuộc chính executor.
13. Dùng daemon thread cho công việc bắt buộc phải cleanup.
14. Cancel scheduled future nhưng để delayed entry giữ payload quá lâu.
15. Retry external side effect với operation ID mới sau cancellation.
16. Không đặt cleanup deadline.
17. Không ghi nhận cleanup failure.
18. Không phân biệt task cancellation với operation rollback.

## 28. Checklist thiết kế

Trước khi bật cancellation cho background task, hãy xác nhận:
- Task có lifecycle/state machine rõ ràng.
- Cancel requested, work stopped và cleanup completed là các trạng thái riêng.
- Task có cooperative checkpoint tại boundary an toàn.
- Blocking I/O có timeout/cancellation API riêng.
- InterruptedException được xử lý và không bị nuốt.
- Future/CompletableFuture semantics không bị hiểu nhầm.
- Parent cancellation được propagate tới child theo ownership.
- Shared task không bị cancel bởi caller không sở hữu nó.
- Resource owner chịu trách nhiệm close/release.
- Cleanup idempotent và release đúng một lần.
- Completion signal chỉ phát sau cleanup.
- Queued/delayed cancelled task được gỡ hoặc purge theo policy.
- Shutdown dừng admission trước khi drain/cancel.
- Executor được shutdown và await từ lifecycle thread.
- Deadline tổng có budget cho cancellation, cleanup và dependency close.
- Hết deadline có forced policy và reconciliation rõ.
- Metrics phân biệt cancel latency với cleanup latency.
- Có test cancellation race, interruption, pool exhaustion và shutdown timeout.

Hủy tác vụ nền là một giao thức giữa caller, task owner và resource owner. Cancel request chỉ khởi đầu giao thức; task cần quan sát tín hiệu, dừng ở điểm an toàn, cleanup resource và phát completion signal sau khi cleanup xong. Kết hợp ownership rõ, cooperative cancellation, timeout cho I/O, deadline tổng và chờ termination trên lifecycle thread sẽ giúp shutdown không để lại thread, connection, socket, file hoặc buffer bị giữ ngoài ý muốn.

