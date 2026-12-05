# Bảo toàn trạng thái interrupt khi xử lý InterruptedException

## 1. Interrupt là tín hiệu yêu cầu dừng hợp tác

Trong Java, interrupt là cơ chế gửi tín hiệu tới một thread để yêu cầu nó dừng chờ hoặc kết thúc công việc sớm. Nó không cưỡng bức kết thúc thread. Thread nhận tín hiệu cần kiểm tra trạng thái, dọn dẹp tài nguyên và quyết định thoát theo hợp đồng của tác vụ.

Khi một phương thức interruptible như Thread.sleep(), Object.wait(), Thread.join(), BlockingQueue.take() hoặc Semaphore.acquire() bị interrupt trong lúc chờ, phương thức thường ném InterruptedException và xóa interrupt status của thread trước khi ném exception. Nếu code bắt exception rồi tiếp tục chạy như bình thường, tín hiệu hủy có thể bị mất.

Trong module RUNTIME_RESOURCE_MANAGEMENT, interruption ảnh hưởng trực tiếp tới vòng đời thread, executor, queue, connection, socket, buffer và native resource. Một tác vụ không phản hồi interrupt có thể giữ worker, permit hoặc resource lâu hơn deadline; một tác vụ nuốt interrupt có thể làm shutdown chậm hoặc không hoàn tất.

Bài này tập trung vào cách bảo toàn trạng thái interrupt khi xử lý InterruptedException:

- Hiểu interrupt flag và những API đọc/xóa trạng thái.
- Phân biệt exception được ném với interrupt flag còn được đặt.
- Quyết định khi nào propagate InterruptedException và khi nào restore flag.
- Dọn dẹp resource trước khi tác vụ kết thúc.
- Tránh nuốt interrupt trong thread pool, callback và tác vụ bất đồng bộ.
- Phối hợp interrupt với Future cancellation, shutdown và virtual threads.

Nguyên tắc quan trọng: nếu không thể truyền InterruptedException lên caller, hãy khôi phục interrupt status bằng Thread.currentThread().interrupt() sau khi đã thực hiện cleanup cần thiết, rồi kết thúc hoặc chuyển sang đường hủy phù hợp.

## 2. Interrupt flag là trạng thái của thread

Mỗi thread có một trạng thái interrupt. Khi một thread khác gọi:

    worker.interrupt();

JVM đặt interrupt status của worker. Nếu worker đang ở một thao tác chờ có hỗ trợ interruption, thao tác đó có thể kết thúc bằng InterruptedException hoặc hành vi được quy định riêng bởi API.

Interrupt không có nghĩa thread đã kết thúc. Một thread đang chạy CPU loop không tự dừng chỉ vì flag được đặt; code phải kiểm tra trạng thái và chủ động thoát.

Ví dụ:

    while (!Thread.currentThread().isInterrupted()) {
        processNextItem();
    }

isInterrupted() đọc trạng thái của thread hiện tại mà không xóa cờ. Nếu interrupt đến trong lúc processNextItem() đang chạy, vòng lặp chỉ phản ứng khi quay lại điểm kiểm tra hoặc khi một API bên trong phản hồi interrupt.

### 2.1. Hai API kiểm tra interrupt khác nhau

Thread cung cấp hai cách kiểm tra thường gặp:

| API | Đọc thread nào? | Có xóa interrupt status? |
|---|---|---|
| Thread.currentThread().isInterrupted() | Thread hiện tại | Không |
| Thread.interrupted() | Thread hiện tại | Có, đọc rồi xóa |
| someThread.isInterrupted() | Thread được tham chiếu | Không |

Thread.interrupted() là static method và kiểm tra thread đang gọi nó, không phải một thread tùy ý. Vì nó xóa flag, gọi nhầm trong code thư viện có thể làm mất tín hiệu mà caller đang chờ xử lý.

Nếu chỉ muốn kiểm tra để quyết định thoát, thường dùng Thread.currentThread().isInterrupted(). Chỉ dùng Thread.interrupted() khi chủ ý tiêu thụ tín hiệu và chịu trách nhiệm xử lý hậu quả.

### 2.2. Interrupt status không phải trạng thái của Future

Future.isCancelled() cho biết Future đã được đánh dấu cancelled theo hợp đồng của implementation. Thread interrupt status cho biết thread đã nhận tín hiệu interrupt. Hai trạng thái liên quan nhưng không đồng nhất.

Một Future có thể bị cancel trước khi task bắt đầu nên không có thread nào bị interrupt. Một thread cũng có thể bị interrupt bởi một nguồn khác dù Future của task vẫn chưa ở trạng thái cancelled.

Cần kiểm tra đúng trạng thái theo mục đích: Future state để quản lý kết quả/lifecycle task; interrupt status để phản ứng với yêu cầu dừng của thread.

## 3. InterruptedException làm mất interrupt status

Một điểm dễ gây lỗi là các phương thức interruptible thường xóa interrupt status khi ném InterruptedException. Ví dụ:

    try {
        Thread.sleep(10_000);
    } catch (InterruptedException interrupted) {
        // Khi vào catch, interrupt status thường đã bị xóa.
    }

Sau khi vào catch, Thread.currentThread().isInterrupted() thường trả false vì tín hiệu đã được chuyển thành exception. Nếu catch chỉ ghi log rồi tiếp tục vòng lặp, code phía trên không còn nhìn thấy interrupt status.

Đây là lý do cần chọn một trong hai cách:

1. Truyền InterruptedException lên caller để caller quyết định.
2. Nếu không thể truyền, gọi Thread.currentThread().interrupt() để khôi phục flag, rồi kết thúc hoặc chuyển sang xử lý cancellation.

Không nên chỉ kiểm tra isInterrupted() trong catch và kết luận thread chưa bị interrupt vì flag có thể đã được xóa khi exception được ném.

## 4. Cách ưu tiên: propagate InterruptedException

Nếu method có thể khai báo throws InterruptedException, hãy truyền exception lên tầng gọi:

    void refresh() throws InterruptedException {
        semaphore.acquire();
        try {
            performRefresh();
        } finally {
            releaseResources();
        }
    }

Khi acquire() bị interrupt, exception truyền ra ngoài. Nếu permit chưa được lấy thì finally tương ứng với vùng tài nguyên chưa được mở không cần release. Nếu interruption xảy ra sau khi đã acquire và trong performRefresh(), finally vẫn chạy để dọn dẹp.

Propagate giữ nguyên ý nghĩa của API: caller biết thao tác bị interrupt và có thể quyết định retry, cancel hoặc kết thúc request.

### 4.1. Không đổi InterruptedException thành lỗi nghiệp vụ thông thường

Không nên bắt InterruptedException rồi ném một RuntimeException chung mà không giữ thông tin cancellation. Nếu cần chuyển loại exception do interface không cho khai báo checked exception, giữ nguyên cause và bảo toàn interrupt flag trước khi chuyển.

Ví dụ ở boundary không thể khai báo checked exception:

    try {
        process();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new TaskInterruptedException(interrupted);
    }

Caller nhận được lỗi miền ứng dụng và thread vẫn giữ interrupt status để executor hoặc tầng quản lý task có thể quan sát.

### 4.2. Propagate qua nhiều tầng

Nếu một chuỗi method đều có thể khai báo throws InterruptedException, hãy để exception đi xuyên qua các tầng thay vì bắt và restore ở mỗi tầng. Chỉ tầng không thể propagate hoặc boundary chịu trách nhiệm kết thúc task mới chuyển thành restore-and-exit.

Ví dụ:

    void handleRequest() throws InterruptedException {
        validate();
        loadData();
        writeResponse();
    }

    void loadData() throws InterruptedException {
        databaseSlots.acquire();
        try {
            queryDatabase();
        } finally {
            databaseSlots.release();
        }
    }

Cách này giữ API rõ ràng và tránh nhiều lớp cùng diễn giải lại tín hiệu hủy.

## 5. Khi không thể propagate: restore interrupt status

Runnable.run() không khai báo throws InterruptedException. Vì vậy, khi một periodic task hoặc worker Runnable gọi method có thể ném InterruptedException, cần xử lý tại boundary.

Mẫu thường dùng:

    @Override
    public void run() {
        try {
            performTask();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return;
        }
    }

Ở đây, performTask() có thể propagate exception qua các tầng bên trong. Khi exception đến run(), code khôi phục flag và kết thúc task.

Không khôi phục flag rồi tiếp tục xử lý bình thường nếu task đã nhận yêu cầu dừng. Các lần gọi sleep(), wait() hoặc acquire() tiếp theo có thể lập tức ném InterruptedException; vòng lặp tiếp tục cũng có thể gây busy loop hoặc làm logic nửa chừng.

### 5.1. Restore ở boundary, không phải ở mọi catch

Nếu tầng dưới bắt exception chỉ để cleanup rồi tiếp tục ném, không cần restore flag ngay tại đó. Exception đã mang tín hiệu hủy lên caller. Restore quá sớm có thể khiến thao tác cleanup interruptible tiếp theo lập tức bị interrupt trước khi cleanup hoàn tất.

Một cấu trúc dễ hiểu:

    void process() throws InterruptedException {
        acquireResource();
        try {
            doWork();
        } finally {
            closeResource();
        }
    }

    void runTask() {
        try {
            process();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return;
        }
    }

Tầng process dọn tài nguyên trong finally rồi propagate. Tầng runTask khôi phục flag và kết thúc.

### 5.2. Nếu cleanup cũng có thể bị interrupt

Cleanup cần được thiết kế có deadline và semantics rõ. Nếu cleanup dùng API interruptible, cần quyết định nó có được phép bị hủy ngay hay phải cố hoàn tất trong một khoảng ngắn.

Có thể ghi nhận interruption, thực hiện cleanup có giới hạn, rồi khôi phục flag trong finally. Không được xóa flag vô thời hạn hoặc chờ cleanup vô hạn.

Ví dụ khung:

    boolean interrupted = false;
    try {
        performWork();
    } catch (InterruptedException error) {
        interrupted = true;
    } finally {
        try {
            closeOwnedResourcesWithDeadline();
        } finally {
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }

Ví dụ này minh họa việc khôi phục cờ sau cleanup. Trong code thực tế, cần quyết định cách truyền exception gốc và xử lý cleanup failure để không làm mất nguyên nhân ban đầu.

## 6. Nuốt interrupt là gì và vì sao nguy hiểm?

Nuốt interrupt xảy ra khi code nhận InterruptedException hoặc phát hiện interrupt nhưng bỏ qua tín hiệu và tiếp tục công việc như thể không có yêu cầu dừng.

Mẫu sai:

    try {
        Thread.sleep(1000);
    } catch (InterruptedException ignored) {
        // Tiếp tục như bình thường.
    }

Mẫu này có thể làm:

- shutdownNow() không dừng được worker theo kỳ vọng.
- Future.cancel(true) không có tác dụng thực tế với task.
- Scheduler hoặc executor giữ thread lâu hơn deadline.
- Request đã timeout nhưng công việc nền vẫn tiếp tục giữ connection hoặc buffer.
- Ứng dụng không thể unload ClassLoader vì thread cũ vẫn chạy.
- CPU hoặc dependency tiếp tục bị tiêu thụ sau khi caller đã từ bỏ kết quả.

Nếu muốn bỏ qua interrupt là chủ đích, phải có hợp đồng rõ ràng và một cơ chế dừng khác. Với phần lớn tác vụ service, cách an toàn là propagate hoặc restore-and-exit.

## 7. Không dùng Thread.interrupted() như một phép kiểm tra vô hại

Thread.interrupted() đọc rồi xóa flag. Mẫu sau có thể làm mất tín hiệu:

    if (Thread.interrupted()) {
        log.info("Interrupted");
    }

Sau dòng này, flag đã bị xóa. Nếu code không dừng hoặc không khôi phục flag, tầng trên không còn biết thread đã bị interrupt.

Nếu chỉ muốn ghi log và vẫn giữ tín hiệu:

    if (Thread.currentThread().isInterrupted()) {
        log.info("Interrupt requested");
    }

Nếu thật sự cần tiêu thụ flag để thực hiện một giao thức đặc biệt, phải đảm bảo code chịu trách nhiệm chuyển trạng thái đó thành cancellation hoặc khôi phục flag khi cần.

Không gọi Thread.interrupted() trong helper hoặc thư viện chỉ để kiểm tra định kỳ mà không mô tả rõ side effect xóa trạng thái.

## 8. Xử lý interruption trong vòng lặp

Một worker loop nên kiểm tra interrupt ở điểm có thể kết thúc an toàn:

    while (!Thread.currentThread().isInterrupted()) {
        Job job = queue.poll(500, TimeUnit.MILLISECONDS);
        if (job == null) {
            continue;
        }
        process(job);
    }

queue.poll(timeout) có thể ném InterruptedException. Nếu exception được propagate tới run boundary, worker có thể cleanup rồi kết thúc.

Không nên viết:

    while (true) {
        try {
            Job job = queue.take();
            process(job);
        } catch (InterruptedException ignored) {
            // Lặp lại ngay.
        }
    }

Sau khi bị interrupt, take() có thể ném ngay trong lần tiếp theo nếu flag được khôi phục hoặc có interrupt mới, dẫn đến vòng lặp nóng. Nếu catch mà không restore, worker lại mất tín hiệu và tiếp tục chờ.

### 8.1. Phân biệt hết thời gian chờ và bị interrupt

poll(timeout) có thể trả null khi hết thời gian chờ; đó không phải interruption. InterruptedException là tín hiệu riêng. Đừng chuyển cả hai thành cùng một trạng thái “không có việc” nếu cần phản ứng shutdown.

### 8.2. Kiểm tra giữa các bước dài

Nếu một job gồm nhiều bước CPU-bound, có thể kiểm tra isInterrupted() giữa các batch:

    for (Batch batch : batches) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }
        processBatch(batch);
    }

Kiểm tra ở ranh giới hợp lý để giảm độ trễ cancellation mà không thêm quá nhiều overhead. Khi tự ném InterruptedException, trạng thái flag vẫn đang được đặt; nếu tầng trên bắt và restore một lần nữa thì không gây hại, nhưng cần giữ semantics nhất quán.

## 9. Interruption và các API blocking phổ biến

Hành vi khi interrupt phụ thuộc API. Không phải mọi thao tác chờ đều phản ứng giống nhau.

| API/nhóm API | Hành vi khi bị interrupt |
|---|---|
| Thread.sleep(), Object.wait(), Thread.join() | Ném InterruptedException và xóa interrupt status |
| BlockingQueue.take()/put()/poll(timeout) | Các thao tác interruptible có thể ném InterruptedException |
| Semaphore.acquire()/tryAcquire(timeout) | Ném InterruptedException khi bị interrupt trong lúc chờ |
| Lock.lockInterruptibly() | Ném InterruptedException khi bị interrupt trong lúc chờ lock |
| Condition.await() | Ném InterruptedException theo hợp đồng await |
| LockSupport.park() | Trở về khi bị interrupt; interrupt status vẫn được đặt |
| InterruptibleChannel | Thường đóng channel và ném ClosedByInterruptException; trạng thái interrupt được đặt |
| I/O không interruptible | Có thể không phản ứng; cần close/timeout/API riêng |

Luôn đọc hợp đồng của API cụ thể. Đừng giả định một lời gọi native, socket hoặc thư viện bên thứ ba sẽ dừng chỉ vì thread bị interrupt.

### 9.1. Lock.lock() và lockInterruptibly()

ReentrantLock.lock() chờ lock nhưng không cung cấp cơ chế ném InterruptedException để hủy chờ. Nếu cần khả năng hủy khi chờ lock, dùng lockInterruptibly() hoặc tryLock(timeout, unit).

Không giữ một lock lâu trong khi chờ I/O hoặc semaphore khác. Interruption không giải quyết được deadlock do thứ tự lock sai hoặc critical section quá dài.

### 9.2. NIO và channel

Interrupt trên thread đang chờ I/O ở một InterruptibleChannel có thể đóng channel và ném ClosedByInterruptException. Channel bị đóng là một side effect cần được xử lý; không tiếp tục dùng channel như thể nó còn mở.

Với socket hoặc client library khác, semantics có thể là timeout, close, cancellation token hoặc không phản ứng. Cần dùng API đúng để hủy I/O.

## 10. Interruption trong ExecutorService và thread pool

ExecutorService quản lý vòng đời task và worker thread. shutdown() ngừng nhận task mới nhưng thường cho task đã nhận chạy tiếp. shutdownNow() cố gắng interrupt các worker đang chạy và trả về các task chưa bắt đầu.

Task phải phản hồi interrupt để shutdown hoàn tất nhanh:

    executor.shutdown();
    if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
        List<Runnable> pending = executor.shutdownNow();
        cleanupPendingTasks(pending);
    }

Nếu task nuốt InterruptedException, awaitTermination có thể hết hạn và worker vẫn sống. Điều này có thể giữ application context, ClassLoader, queue entry và tài nguyên khác.

### 10.1. Thread pool tái sử dụng worker

Worker thread thường được tái sử dụng cho nhiều task. Không dùng interrupt flag như một kênh truyền trạng thái nghiệp vụ giữa hai task khác nhau. Task hiện tại phải kết thúc khi nhận yêu cầu dừng và dọn ThreadLocal/context do nó sở hữu.

Executor có thể quản lý hoặc xóa trạng thái interrupt của worker khi chuyển giữa các task theo implementation và trạng thái pool. Task không nên giả định worker sẽ mang interrupt flag sang task kế tiếp như một thông điệp đáng tin cậy.

### 10.2. Không interrupt nhầm worker dùng chung

Nếu một ứng dụng giữ tham chiếu tới Thread của pool do container hoặc thư viện quản lý, tự gọi interrupt() có thể ảnh hưởng task không thuộc owner hiện tại. Hãy hủy Future hoặc dùng API lifecycle của executor sở hữu task.

Ownership rất quan trọng: chỉ owner của executor/task mới quyết định shutdown hoặc cancel theo hợp đồng.

## 11. Future.cancel(true), shutdownNow và cancellation token

Future.cancel(true) yêu cầu hủy task; với các implementation dựa trên thread như FutureTask, nếu task đang chạy thì thread runner có thể bị interrupt. Nhưng interrupt vẫn là tín hiệu hợp tác, không phải cưỡng bức kill.

CompletableFuture có semantics khác: cancel(true) không bảo đảm interrupt thread đang thực thi computation bất đồng bộ. Nếu cần hủy công việc thực tế, thiết kế cancellation token hoặc giữ handle tới operation và gọi API cancel/close tương ứng.

Một task có thể phối hợp nhiều cơ chế:

- Future cancellation để biểu diễn trạng thái task.
- Thread interrupt để yêu cầu worker dừng.
- Cancellation token để truyền tín hiệu qua các tầng không cùng thread.
- Timeout/deadline để giới hạn tổng thời gian.
- Close channel/connection để đánh thức I/O nếu API hỗ trợ.

Không coi một cờ cancelled là bằng chứng mọi tài nguyên đã được thu hồi. Chỉ kết thúc ownership khi operation đã dừng và resource được trả/đóng.

## 12. Tài nguyên phải được dọn trước khi worker kết thúc

Khi nhận interruption, task thường cần giải phóng những gì nó sở hữu:

- Permit đã acquire.
- Database connection hoặc transaction.
- HTTP response/body stream.
- File, socket và channel.
- Direct buffer hoặc native handle.
- Lock và trạng thái ThreadLocal.
- Callback, listener hoặc context gắn với task.

Mẫu phổ biến:

    databaseSlots.acquire();
    try {
        try (Connection connection = dataSource.getConnection()) {
            executeQuery(connection);
        }
    } finally {
        databaseSlots.release();
    }

Nếu executeQuery() bị interrupt và propagate InterruptedException, try-with-resources đóng connection; finally trả permit. Sau đó boundary có thể restore interrupt status và kết thúc task.

Nếu close() có thể block hoặc ném lỗi, cần timeout/cleanup policy riêng. Không trả permit đại diện resource slot trước khi resource thực sự được trả hoặc loại bỏ an toàn.

### 12.1. Không chờ vô hạn trong cleanup

Cleanup cũng phải có giới hạn. Một task bị interrupt nhưng sau đó chờ close hoặc flush vô hạn vẫn có thể làm shutdown treo.

Dùng close timeout, socket timeout hoặc API shutdown có deadline nếu thư viện hỗ trợ. Ghi nhận cleanup timeout và resource chưa thu hồi để điều tra.

### 12.2. Giữ exception gốc

Nếu công việc bị interrupt rồi cleanup cũng lỗi, đừng để cleanup exception âm thầm thay thế nguyên nhân cancellation. Dùng try-with-resources hoặc cấu trúc suppressed exception phù hợp; ghi nhận cả lỗi cleanup nhưng vẫn giữ tín hiệu interrupt.

## 13. Virtual threads và interruption

Virtual threads hỗ trợ interruption giống mô hình Thread của Java. Các thao tác blocking tương thích có thể park virtual thread; khi interrupt, chúng phản ứng theo hợp đồng của API.

Virtual threads không làm interruption trở nên cưỡng bức. Một virtual thread chạy vòng lặp CPU không kiểm tra interrupt vẫn tiếp tục. Một native call hoặc API không hỗ trợ interruption có thể tiếp tục giữ carrier hoặc tài nguyên tùy JDK và call path.

Các nguyên tắc:

- Dùng isInterrupted() tại điểm kiểm tra an toàn cho CPU-bound work.
- Dùng timeout/deadline cho I/O và dependency.
- Không giữ connection/buffer khi virtual thread đã bị cancel nhưng operation vẫn chạy.
- Kiểm tra pinning và native blocking bằng công cụ runtime của JDK mục tiêu.
- Không tạo hàng triệu tác vụ chờ vô hạn chỉ vì virtual thread rẻ hơn platform thread.

Interruption là một phần của cancellation protocol, không phải cơ chế giới hạn tải. Vẫn cần admission control, semaphore và bounded queue.

## 14. Tác vụ định kỳ và interruption

ScheduledExecutorService có thể interrupt task đang chạy khi future bị cancel(true) hoặc executor shutdownNow() được gọi. Nếu task định kỳ bắt InterruptedException rồi tiếp tục, scheduler có thể không dừng được công việc theo mong đợi.

Mẫu cho periodic Runnable:

    Runnable job = () -> {
        try {
            refresh();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return;
        } catch (RecoverableJobException failure) {
            recordFailure(failure);
        }
    };

Interruption phải kết thúc lần chạy hiện tại. Exception nghiệp vụ có thể phục hồi được xử lý riêng theo retry policy. Không gộp InterruptedException vào catch chung rồi ghi log như lỗi bình thường.

Khi cancel periodic future, kiểm tra cả trạng thái future và việc worker thực sự kết thúc. Future cancelled không tự đảm bảo resource trong task đã được đóng.

## 15. Các lỗi thường gặp

1. Bắt InterruptedException rồi bỏ qua.
2. Bắt exception, gọi log và tiếp tục vòng lặp vô hạn.
3. Gọi Thread.interrupted() chỉ để kiểm tra, vô tình xóa flag.
4. Kiểm tra isInterrupted() trong catch rồi nghĩ flag phải vẫn còn.
5. Không restore interrupt khi Runnable boundary không thể propagate.
6. Restore flag quá sớm rồi gọi cleanup interruptible khiến cleanup bị ngắt ngay.
7. Bắt Throwable chung và coi interruption như lỗi nghiệp vụ có thể retry.
8. Nghĩ interrupt sẽ tự dừng CPU loop hoặc native call.
9. Nghĩ Future.cancel(true) luôn dừng computation của CompletableFuture.
10. Trả permit hoặc connection trước khi operation thực sự kết thúc.
11. Shutdown executor nhưng task nuốt interrupt nên worker không dừng.
12. Dùng interrupt flag để truyền trạng thái giữa các task trên pooled thread.
13. Interrupt thread dùng chung do container sở hữu.
14. Không đặt timeout cho I/O và cleanup.
15. Chỉ kiểm tra Future.isCancelled() mà không kiểm tra resource lifecycle.
16. Không kiểm thử interruption ở mọi điểm blocking.

## 16. Quy trình review và kiểm thử interruption

Khi viết hoặc review code có thể bị interrupt, hãy kiểm tra:

1. Method có thể khai báo throws InterruptedException không? Nếu có, ưu tiên propagate.
2. Nếu không thể propagate, boundary nào sẽ restore flag và kết thúc?
3. API blocking cụ thể xóa flag, giữ flag hay đóng resource khi bị interrupt?
4. Code có gọi Thread.interrupted() không? Nếu có, có chủ ý tiêu thụ flag không?
5. Tất cả resource đã acquire có được đóng/release trong finally không?
6. Cleanup có deadline và xử lý exception riêng không?
7. Future.cancel(true), shutdownNow hoặc cancellation token có thực sự truyền tới operation?
8. Native call, socket và dependency có API timeout/cancel/close phù hợp không?
9. Task có thể bị cancel trước khi bắt đầu không? Nếu có, resource reserve trước submit được cleanup ở đâu?
10. ThreadLocal và TCCL có được dọn/restored trước khi worker tái sử dụng không?
11. Có metric về task cancellation, interrupt count, shutdown duration và cleanup timeout không?
12. Có test khi interrupt xảy ra trước acquire, trong lúc chờ, sau acquire, trong I/O, trong CPU loop và trong cleanup không?

### 16.1. Fault-injection test

Một test hữu ích tạo latch để điều khiển worker vào trạng thái chờ:

    CountDownLatch started = new CountDownLatch(1);

    Future<?> future = executor.submit(() -> {
        started.countDown();
        try {
            blockingOperation();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            cleanup();
        }
    });

    started.await();
    future.cancel(true);

Sau khi cancel, kiểm tra task đã kết thúc, resource được cleanup và worker pool vẫn hoạt động bình thường. Test phải có timeout để không treo nếu code vô tình nuốt interrupt.

Đối với thread pool, chạy thêm task kế tiếp để xác nhận không có ThreadLocal hoặc context của task trước bị giữ lại.

### 16.2. Các trường hợp nên test riêng

| Điểm nhận interrupt | Kết quả mong đợi |
|---|---|
| Trước khi bắt đầu task | Task không chạy hoặc kết thúc theo trạng thái Future |
| Trong sleep/wait/queue take | Exception được propagate hoặc restore-and-exit |
| Khi chờ semaphore | Không release permit chưa acquire |
| Sau khi acquire resource | finally đóng/trả resource |
| Trong CPU loop | isInterrupted() được kiểm tra và task thoát |
| Trong I/O | API timeout/close/cancel theo hợp đồng |
| Trong native call | Dùng cơ chế cancel/timeout riêng nếu interrupt không đủ |
| Trong cleanup | Cleanup có deadline và trạng thái interrupt được bảo toàn |
| Khi executor shutdown | Worker kết thúc trong ngân sách thời gian |
| Trước khi worker nhận task tiếp theo | Không rò rỉ ThreadLocal/TCCL của task trước |

## 17. Checklist vận hành

- Không có catch InterruptedException rỗng hoặc chỉ ghi log rồi tiếp tục.
- Các method có thể propagate interruption giữ khai báo throws phù hợp.
- Runnable/Callable boundary restore interrupt khi không thể propagate và kết thúc task.
- isInterrupted() được dùng khi chỉ cần đọc trạng thái.
- Thread.interrupted() chỉ được dùng khi chủ ý đọc và xóa flag.
- Resource được release trong finally hoặc try-with-resources.
- Permit chỉ được trả nếu đã acquire thành công.
- Future cancellation được phân biệt với operation thực sự đã dừng.
- I/O, native call và cleanup có timeout/cancellation phù hợp.
- Executor shutdown có deadline và theo dõi task không kết thúc.
- ThreadLocal/TCCL được cleanup trước khi pooled worker tái sử dụng.
- Có metric cancellation, interruption, task duration, cleanup duration và shutdown timeout.
- Có fault-injection test cho các điểm blocking và các đường thoát.

Bảo toàn interrupt status giúp tín hiệu dừng đi xuyên qua các tầng xử lý mà không bị mất. Hãy propagate InterruptedException khi API cho phép; tại boundary không thể propagate, cleanup tài nguyên rồi restore flag và kết thúc tác vụ. Kết hợp quy tắc này với timeout, cancellation protocol và ownership rõ ràng để worker dừng đúng lúc, resource được trả đúng một lần và shutdown không bị giữ lại bởi tác vụ không hợp tác.

