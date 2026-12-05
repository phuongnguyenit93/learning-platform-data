# Interrupt và hợp đồng hủy hợp tác trong Java

## Mục tiêu

Trong ứng dụng Java, yêu cầu hủy một tác vụ không đồng nghĩa với việc JVM có thể dừng thread đó ngay lập tức. Một thread đang xử lý dữ liệu, chờ I/O hoặc giữ lock phải có cơ hội nhận biết yêu cầu dừng, kết thúc ở điểm an toàn và giải phóng tài nguyên mà nó sở hữu.

Java dùng cơ chế interrupt để gửi tín hiệu yêu cầu thread dừng hoặc thay đổi hoạt động chờ. Đây là cơ chế hợp tác: thread đang chạy phải quan sát tín hiệu và tuân theo hợp đồng cancellation của ứng dụng. Nếu code bỏ qua interrupt, vòng lặp có thể tiếp tục vô hạn, executor không thể shutdown đúng hạn và socket, file, buffer hoặc connection có thể bị giữ lại.

Sau bài học, người học có thể:

- Giải thích interrupt flag và hành vi của các API blocking.
- Phân biệt truyền tiếp, khôi phục và xử lý InterruptedException.
- Thiết kế điểm kiểm tra cancellation trong vòng lặp và tác vụ dài.
- Hiểu giới hạn của Future.cancel(), shutdownNow() và CompletableFuture.cancel().
- Xác định ai sở hữu tài nguyên và ai chịu trách nhiệm cleanup.
- Kết hợp interrupt với timeout, deadline và đóng tài nguyên.
- Kiểm chứng tác vụ đã thực sự dừng và hoàn tất cleanup.

Các đoạn Java dưới đây minh họa hợp đồng và luồng điều khiển. Những hàm như processBatch(), recordCancellation() hoặc releaseApplicationResources() đại diện cho logic của ứng dụng và cần được triển khai theo hệ thống thực tế.

## 1. Hủy tác vụ là một quy trình có nhiều bước

Một tác vụ bất đồng bộ thường có vòng đời:

~~~text
Tạo và submit task
       |
       v
Task bắt đầu chạy
       |
       v
Nhận yêu cầu cancellation
       |
       v
Quan sát interrupt / cancellation token
       |
       v
Dừng tại điểm an toàn
       |
       v
Đóng tài nguyên và hoàn tất cleanup
       |
       v
Xác nhận task đã kết thúc
~~~

Nên phân biệt ba sự kiện:

- **Cancellation requested**: bên gọi đã yêu cầu dừng.
- **Cancellation observed**: task đã nhận biết yêu cầu và bắt đầu dừng.
- **Cancellation completed**: task đã thoát và hoàn tất cleanup cần thiết.

Một API có thể báo future đã cancelled ngay khi yêu cầu được chấp nhận, trong khi code của task vẫn đang chạy và chưa đóng tài nguyên. Vì vậy, trạng thái cancelled của Future không phải lúc nào cũng chứng minh công việc bên dưới đã dừng hoàn toàn.

Hợp đồng cancellation cần xác định ai có quyền yêu cầu dừng, task phải quan sát tín hiệu ở đâu, tài nguyên nào phải được giải phóng và bên gọi chờ xác nhận hoàn tất bằng cách nào.

## 2. Interrupt là tín hiệu, không phải lệnh kill

Mỗi Java Thread có trạng thái interrupt. Thread khác có thể gọi:

~~~java
worker.interrupt();
~~~

Lời gọi này đặt interrupt status của thread đích hoặc tác động lên thao tác blocking mà thread đang thực hiện. Nó không cưỡng bức kết thúc thread và không tự rollback công việc.

Thread đang chạy code CPU-bound cần tự kiểm tra trạng thái interrupt tại các điểm phù hợp. Thread đang chờ một số API interruptible có thể nhận InterruptedException hoặc một kết quả đặc thù của API.

### Ba API cần phân biệt

| API | Ý nghĩa |
| --- | --- |
| Thread.currentThread().isInterrupted() | Đọc interrupt status của thread hiện tại, không xóa trạng thái |
| Thread.interrupted() | Đọc interrupt status của thread hiện tại và xóa trạng thái |
| thread.interrupt() | Gửi tín hiệu interrupt tới thread được chỉ định |

Thread.interrupted() là phương thức static và luôn kiểm tra thread đang gọi nó. Nó không kiểm tra một thread khác.

Ví dụ:

~~~java
if (Thread.currentThread().isInterrupted()) {
    stopAtSafePoint();
}
~~~

Đây thường là cách kiểm tra trong vòng lặp vì nó không xóa tín hiệu. Chỉ dùng Thread.interrupted() khi code chủ động muốn đọc và tiêu thụ interrupt status, đồng thời đã quyết định rõ cách truyền tiếp yêu cầu dừng.

## 3. InterruptedException và interrupt status

Một số API blocking như Thread.sleep(), Object.wait(), Thread.join(), BlockingQueue.take() và các phương thức interruptible tương tự có thể ném InterruptedException khi thread bị interrupt trong lúc chờ.

Khi các phương thức này ném InterruptedException, interrupt status thường đã được xóa trước khi exception tới catch block. Đây là lý do code không nên giả định isInterrupted() vẫn trả về true trong catch.

Ví dụ:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    // Interrupt status đã được API xóa khi ném exception.
}
~~~

Code cần quyết định một trong ba cách xử lý:

1. Truyền InterruptedException cho caller nếu chữ ký phương thức cho phép.
2. Khôi phục interrupt status nếu không thể truyền exception và muốn caller hoặc tầng trên tiếp tục nhận biết yêu cầu dừng.
3. Xử lý cancellation tại chỗ theo hợp đồng đã định, sau đó kết thúc tác vụ mà không nuốt mất ý nghĩa của tín hiệu.

Không bắt InterruptedException rồi bỏ qua như một lỗi thông thường. Làm vậy có thể khiến tác vụ tiếp tục chạy dù owner đã yêu cầu dừng.

## 4. Mẫu xử lý interruption đúng

### Mẫu 1: truyền exception lên caller

Nếu phương thức có thể khai báo InterruptedException, hãy để caller quyết định chính sách:

~~~java
public Result loadData() throws InterruptedException {
    return blockingClient.fetch();
}
~~~

Khi exception được truyền tiếp, không cần khôi phục interrupt status chỉ để bù cho việc catch, vì phương thức không giữ lại exception.

### Mẫu 2: khôi phục interrupt status rồi kết thúc

Nếu chữ ký không thể khai báo InterruptedException, khôi phục trạng thái trước khi trả về hoặc chuyển thành exception khác:

~~~java
public Result loadSafely() {
    try {
        return blockingClient.fetch();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new TaskCancelledException(
            "Task interrupted while loading data", e
        );
    }
}
~~~

Việc khôi phục status giúp tầng gọi tiếp theo vẫn có thể phát hiện yêu cầu dừng. Exception riêng giúp biểu diễn kết quả nghiệp vụ nếu ứng dụng cần phân biệt cancellation với lỗi thông thường.

### Mẫu 3: xử lý cancellation và thoát khỏi worker

Trong một worker có thể xử lý cancellation trực tiếp:

~~~java
public void run() {
    try {
        processBatches();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        recordCancellation();
    } finally {
        releaseApplicationResources();
    }
}
~~~

Ở ví dụ này, worker kết thúc sau khi xử lý cancellation và cleanup. Nếu cleanup có thể ném lỗi, cần ghi nhận lỗi cleanup mà vẫn bảo đảm các tài nguyên còn lại được đóng theo thứ tự.

### Không nuốt interrupt

Mẫu nguy hiểm:

~~~java
try {
    queue.take();
} catch (InterruptedException e) {
    log.warn("Interrupted, continue");
}
processNextItem();
~~~

Sau khi bắt exception, code tiếp tục xử lý item như thể không có yêu cầu dừng. Nếu đây là tín hiệu shutdown, worker có thể nhận thêm việc và kéo dài thời gian kết thúc ứng dụng.

Nếu muốn tiếp tục hoạt động sau một interruption không mang nghĩa cancellation, phải có hợp đồng rõ ràng về nguồn interrupt và cách phục hồi. Trong phần lớn worker executor, interruption trong lúc shutdown nên được tôn trọng.

## 5. API nào phản hồi interrupt?

Không phải mọi thao tác chờ trong Java đều có cùng hành vi. Cần biết API cụ thể trước khi thiết kế cancellation.

| API hoặc thao tác | Hành vi liên quan tới interrupt |
| --- | --- |
| Thread.sleep(), Object.wait(), Thread.join() | Có thể ném InterruptedException và xóa interrupt status |
| BlockingQueue.take()/put() | Có thể ném InterruptedException |
| Lock.lockInterruptibly() | Có thể dừng chờ lock bằng InterruptedException |
| Condition.await() | Có thể ném InterruptedException |
| ReentrantLock.lock() | Không có hợp đồng hủy chờ bằng interrupt như lockInterruptibly() |
| synchronized monitor acquisition | Chờ lấy monitor không bị hủy chỉ vì interrupt |
| InterruptibleChannel I/O | Interrupt có thể đóng channel, đặt interrupt status và ném ClosedByInterruptException |
| Selector.select() | Interrupt đánh thức selector và đặt interrupt status |
| Một số blocking I/O hoặc native call | Hành vi phụ thuộc API, driver và hệ điều hành |

### BlockingQueue

Worker thường chờ queue:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    WorkItem item = queue.take();
    process(item);
}
~~~

Nếu thread bị interrupt trong take(), phương thức ném InterruptedException. Cần bắt ở ranh giới worker, khôi phục trạng thái nếu cần và thoát vòng lặp:

~~~java
try {
    while (!Thread.currentThread().isInterrupted()) {
        WorkItem item = queue.take();
        process(item);
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} finally {
    closeWorkerResources();
}
~~~

### Lock

Nếu phải có khả năng hủy khi đang chờ lock, dùng API interruptible:

~~~java
lock.lockInterruptibly();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

Nếu dùng lock.lock() hoặc chờ vào synchronized monitor, interrupt status không tự làm thread thoát khỏi thao tác chờ lấy lock. Khi cần shutdown có deadline, hãy xem xét critical section ngắn, lock timeout hoặc API lock có thể bị interrupt.

### I/O và channel

Interrupt không phải lúc nào cũng hủy được socket read, file I/O hoặc lời gọi native đang chặn. Với NIO InterruptibleChannel, interrupt có thể đóng channel và làm thao tác đang chờ kết thúc bằng ClosedByInterruptException. Với API khác, phải kiểm tra hợp đồng cụ thể.

Một số hệ thống cần owner đóng socket hoặc channel để đánh thức thread đang đọc. Việc đóng từ thread khác chỉ nên làm khi API cho phép và ownership đã xác định. Có thể cần socket timeout để định kỳ kiểm tra cancellation hoặc để giới hạn thời gian chờ.

## 6. Vòng lặp dài cần có cancellation safe point

Code CPU-bound không tự nhận biết interrupt nếu không gọi API interruptible. Hãy kiểm tra ở các ranh giới công việc có thể dừng an toàn:

~~~java
for (int i = 0; i < records.size(); i++) {
    if (Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Processing cancelled");
    }

    processRecord(records.get(i));
}
~~~

Safe point là nơi task có thể dừng mà không để lại trạng thái dở dang. Ví dụ:

- Sau khi xử lý xong một batch.
- Trước khi bắt đầu request downstream tiếp theo.
- Sau khi ghi một checkpoint bền vững.
- Trước khi lấy thêm item từ queue.
- Trước khi bắt đầu một phép tính lớn có thể chia thành nhiều phần.

Không nhất thiết kiểm tra interrupt ở mọi lệnh. Kiểm tra quá thường xuyên có thể tạo overhead nhỏ nhưng không cần thiết; kiểm tra quá thưa khiến cancellation latency dài. Chọn khoảng kiểm tra theo thời gian xử lý tối đa và deadline của hệ thống.

### Dừng ở ranh giới batch

~~~java
for (List<Record> batch : batches) {
    if (Thread.currentThread().isInterrupted()) {
        break;
    }

    processBatch(batch);
    persistCheckpoint(batch);
}
~~~

Ví dụ này chỉ an toàn nếu mỗi batch là đơn vị cập nhật nhất quán và checkpoint phản ánh đúng batch đã hoàn tất. Nếu break là kết quả cancellation, caller vẫn cần biết tác vụ chưa xử lý hết dữ liệu; không báo thành công toàn bộ chỉ vì vòng lặp đã kết thúc.

## 7. Future.cancel() và giới hạn của nó

Future đại diện cho kết quả của một tác vụ bất đồng bộ. Caller có thể gọi:

~~~java
future.cancel(true);
~~~

Tham số true cho phép Future implementation gửi interrupt tới thread đang thực thi nếu có. Nếu task chưa bắt đầu, nó có thể bị ngăn không cho chạy. Nếu task đang chạy, việc dừng phụ thuộc vào task có phản hồi interrupt hay không.

cancel(false) không yêu cầu interrupt thread đang chạy. Nó có thể hủy task chưa bắt đầu, nhưng tác vụ đã chạy có thể tiếp tục.

### Cancelled Future không chứng minh code đã dừng

Một Future có thể chuyển sang trạng thái cancelled trong khi code tác vụ vẫn tiếp tục nếu nó bỏ qua interrupt. Vì vậy:

- isCancelled() cho biết Future đã bị hủy theo hợp đồng của Future.
- isDone() cho biết Future đã hoàn tất theo hợp đồng của nó.
- Hai trạng thái này không phải lúc nào cũng xác nhận tài nguyên bên trong task đã được đóng.

Nếu bên gọi cần biết cleanup đã hoàn tất, thiết kế thêm completion signal, latch hoặc lifecycle handle riêng. Chỉ báo task đã dừng sau khi worker thực sự thoát và cleanup đã hoàn tất.

### Ví dụ FutureTask và cancellation

~~~java
Future<?> future = executor.submit(this::longRunningTask);

boolean cancellationAccepted = future.cancel(true);
~~~

Giá trị trả về cho biết yêu cầu hủy được chấp nhận theo trạng thái Future. Nó không phải bằng chứng rằng longRunningTask đã quan sát interrupt hoặc hoàn tất cleanup.

## 8. CompletableFuture không tự dừng computation nền

CompletableFuture có API cancel(boolean mayInterruptIfRunning), nhưng tham số mayInterruptIfRunning không có tác dụng điều khiển interrupt đối với computation đang chạy. Hủy CompletableFuture làm stage hoàn tất exceptional với CancellationException; nó không bảo đảm code supplier đang chạy ở executor đã dừng.

Ví dụ:

~~~java
CompletableFuture<Result> result =
    CompletableFuture.supplyAsync(
        this::performLongOperation,
        executor
    );

result.cancel(true);
~~~

Không nên dựa vào lời gọi trên để dừng performLongOperation(). Nếu computation cần cancellation, truyền một cancellation token hoặc giữ Future/handle của công việc thực tế và thiết kế cơ chế interrupt riêng. Cũng phải bảo đảm cleanup thuộc worker thực thi.

## 9. Executor shutdown và interrupt

ExecutorService.shutdown() ngừng nhận task mới và cho phép task đã submit hoàn tất. Nó không tự interrupt các task đang chạy.

shutdownNow() yêu cầu dừng các task đang chạy bằng cách interrupt worker và trả về danh sách task chưa bắt đầu được lấy khỏi queue. Đây là best-effort: task không phản hồi interrupt có thể tiếp tục chạy.

Ví dụ shutdown có deadline:

~~~java
static void stopExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            recordNotStarted(neverStarted.size());

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                reportExecutorStillRunning();
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

Các thời hạn 20 và 5 giây chỉ là ví dụ. Chọn thời gian theo grace period của container hoặc nền tảng triển khai. Nếu thread vẫn sống sau deadline, ghi nhận thread name và stack để điều tra thay vì giả định cleanup đã xong.

## 10. Cancellation token và trạng thái dùng chung

Interrupt gắn với thread. Nhưng một tác vụ có thể gồm nhiều stage, callback hoặc child task chạy trên nhiều thread khác nhau. Khi đó, một cancellation token dùng chung có thể biểu diễn yêu cầu dừng ở cấp tác vụ.

Ví dụ đơn giản:

~~~java
public final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public void cancel() {
        cancelled.set(true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (cancelled.get()) {
            throw new CancellationException("Task cancelled");
        }
    }
}
~~~

Task kiểm tra token tại safe point:

~~~java
for (WorkItem item : items) {
    token.throwIfCancelled();
    process(item);
}
~~~

Token không tự đánh thức một thread đang block trong socket read hoặc queue.take(). Cần kết hợp với interrupt, timeout hoặc thao tác close phù hợp để đánh thức thao tác chờ.

Với nhiều child task, owner có thể chia sẻ token và hủy từng Future. Mỗi child task vẫn phải tự giải phóng tài nguyên mà nó sở hữu.

### Idempotent cancellation

Cancellation có thể được yêu cầu nhiều lần do timeout, shutdown và người dùng cùng tác động. Phương thức cancel nên an toàn khi gọi lặp:

- Chỉ chuyển trạng thái từ active sang cancellation requested một lần.
- Không đóng cùng một tài nguyên theo cách gây lỗi nếu đã đóng.
- Không tạo thêm thread hoặc task cleanup cho mỗi lần cancel.
- Không ghi nhận completion trước khi cleanup thực sự hoàn tất.

## 11. Ownership quyết định ai đóng tài nguyên

Interrupt chỉ gửi tín hiệu. Nó không tự đóng file, socket, database connection, buffer hoặc lock. Tài nguyên cần có owner rõ ràng.

Nguyên tắc thường dùng:

- Component tạo hoặc acquire tài nguyên chịu trách nhiệm đóng nó.
- Nếu worker mở tài nguyên trong lúc chạy, worker đóng trong try-with-resources hoặc finally.
- Caller có thể yêu cầu hủy, nhưng không tự ý đóng tài nguyên nội bộ nếu API không cho phép concurrent close.
- Nếu cần caller đóng socket/channel để unblock worker, quyền đó phải nằm trong hợp đồng ownership rõ ràng.
- Tài nguyên chia sẻ cần có owner quản lý lifecycle, reference hoặc lease; không để mỗi child task tự đóng tài nguyên dùng chung.

### Cleanup trong try-with-resources

~~~java
public void copyFile(Path source, Path target)
        throws IOException, InterruptedException {
    try (InputStream in = Files.newInputStream(source);
         OutputStream out = Files.newOutputStream(target)) {
        byte[] buffer = new byte[8192];
        int count;

        while ((count = in.read(buffer)) >= 0) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Copy cancelled");
            }
            out.write(buffer, 0, count);
        }
    }
}
~~~

Khi InterruptedException thoát khỏi try block, try-with-resources đóng cả input và output stream. Ví dụ giả định thao tác read trả quyền điều khiển để kiểm tra interrupt; nếu read có thể block vô hạn, cần timeout hoặc cơ chế đóng stream/channel phù hợp.

### Cleanup trong finally

Nếu không dùng AutoCloseable, đặt cleanup trong finally:

~~~java
Resource resource = acquireResource();
try {
    use(resource);
} finally {
    resource.close();
}
~~~

Nếu có nhiều tài nguyên, cần đóng tất cả ngay cả khi một thao tác close thất bại. Try-with-resources thường giúp xử lý thứ tự đóng và suppressed exception rõ ràng hơn.

## 12. Kết hợp interrupt với timeout và deadline

Interrupt là tín hiệu cancellation; timeout giới hạn thời gian chờ của một thao tác; deadline giới hạn tổng thời gian của cả công việc.

Ví dụ một request có deadline 3 giây gồm hai lần gọi downstream. Nếu mỗi lần gọi đặt timeout 3 giây độc lập, tổng thời gian có thể vượt deadline. Thay vào đó, truyền thời gian còn lại:

~~~java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}

Response response = client.call(
    request,
    remaining,
    TimeUnit.NANOSECONDS
);
~~~

Ví dụ giả định client hỗ trợ timeout theo đơn vị truyền vào. Trong hệ thống thực tế, mỗi lần retry hoặc gọi downstream phải tính lại remaining time; không reset toàn bộ timeout ở từng stage.

Khi deadline hết:

1. Đánh dấu cancellation requested.
2. Hủy các Future/child task liên quan.
3. Interrupt worker nếu API và ownership cho phép.
4. Đóng hoặc abort thao tác I/O theo hợp đồng của client.
5. Chờ cleanup trong thời hạn còn lại.
6. Báo timeout/cancellation cho caller với trạng thái rõ ràng.

Timeout không đảm bảo thao tác đã dừng. Nếu thư viện hoặc driver không phản hồi timeout, cần metric và quy trình phát hiện task vượt deadline.

## 13. Tài nguyên I/O và cancellation

### Socket

Một thread có thể bị block khi đọc socket. Thread.interrupt() không phải lúc nào cũng đủ để giải phóng mọi kiểu socket I/O. Tùy API, có thể dùng:

- Socket read timeout để giới hạn thời gian chờ.
- Đóng socket từ owner để làm thao tác đang chờ kết thúc nếu API hỗ trợ hành vi đó.
- NIO channel với interruptible I/O.
- Cancellation API của HTTP client hoặc giao thức đang sử dụng.

Khi đóng socket để hủy, worker cần xử lý exception phát sinh như một kết quả cancellation nếu đúng là owner đã yêu cầu dừng; không ghi nhầm thành lỗi hệ thống không phân loại.

### Database

Interrupt một thread đang chạy JDBC không bảo đảm mọi driver sẽ dừng truy vấn ngay. Có thể cần query timeout, network timeout, Statement.cancel() hoặc hủy transaction theo API của driver/database. Kiểm tra hợp đồng và giới hạn của driver cụ thể.

Nếu transaction bị hủy, phải rollback hoặc để connection được trả về pool trong trạng thái hợp lệ. Không trả connection còn transaction dang dở vào pool.

### File và channel

Với NIO channel hỗ trợ interruption, interrupt có thể đóng channel và làm I/O thất bại bằng ClosedByInterruptException. Với stream hoặc native library khác, kiểm tra tài liệu API và dùng close/timeout phù hợp.

### Connection pool

Worker giữ connection trong lúc chờ downstream có thể làm pool cạn dù thread đã nhận cancellation. Dùng try-with-resources để trả connection về pool trong mọi đường thoát, bao gồm InterruptedException, timeout và exception thông thường.

## 14. Cancellation trong transaction và cập nhật dữ liệu

Không phải điểm nào trong công việc cũng an toàn để dừng. Nếu task đang cập nhật nhiều bản ghi, cần xác định đơn vị nhất quán:

- Kiểm tra cancellation trước khi bắt đầu transaction.
- Trong transaction, chỉ kiểm tra tại điểm mà rollback vẫn bảo đảm dữ liệu nhất quán.
- Khi nhận cancellation, rollback và đóng tài nguyên.
- Chỉ commit sau khi toàn bộ invariant nghiệp vụ đã được thỏa mãn.
- Nếu xử lý theo batch, ghi checkpoint sau khi batch đã commit thành công.

Không dùng interrupt để thoát giữa một chuỗi thao tác cập nhật mà không có rollback hoặc cơ chế bù trừ. Cancellation là một kết quả điều khiển luồng; tính nhất quán dữ liệu vẫn do transaction và nghiệp vụ bảo đảm.

## 15. Race condition giữa hoàn tất và cancellation

Cancellation có thể đến đúng lúc task chuẩn bị hoàn tất. Ví dụ:

1. Worker kiểm tra token là chưa bị hủy.
2. Caller yêu cầu cancellation.
3. Worker hoàn tất ghi dữ liệu và trả về thành công.

Ứng dụng phải định nghĩa kết quả nào được ưu tiên. Nếu commit đã xảy ra trước khi cancellation có hiệu lực, không thể giả vờ dữ liệu chưa được ghi. Dùng trạng thái và điểm đồng bộ rõ ràng để xác định ai thắng race.

Một mô hình đơn giản:

~~~text
NEW
 |
 v
RUNNING
 | \
 |  \ cancellation requested
 |   v
 | CANCEL_REQUESTED
 |   |
 |   v
 | CLEANING_UP
 |   |
 v   v
COMPLETED / CANCELLED / FAILED
~~~

Trạng thái cuối chỉ được công bố sau khi task đã hoàn tất công việc hoặc cleanup theo hợp đồng. Dùng AtomicReference, lock hoặc state machine phù hợp để bảo vệ chuyển trạng thái; tránh nhiều boolean độc lập có thể tạo tổ hợp không hợp lệ.

## 16. Kiểm thử cancellation có kiểm soát

Không nên kiểm thử cancellation chỉ bằng sleep dài và hy vọng thread dừng đúng lúc. Dùng CountDownLatch, barrier hoặc test hook để đồng bộ các mốc:

1. Khởi chạy task.
2. Chờ task báo đã vào vùng blocking hoặc safe point.
3. Gửi interrupt hoặc gọi cancel.
4. Chờ completion signal có timeout.
5. Xác nhận task không tiếp tục xử lý item mới.
6. Xác nhận resource đã đóng hoặc connection đã trả về pool.
7. Xác nhận interrupt được truyền hoặc xử lý theo hợp đồng.

Ví dụ khung kiểm thử:

~~~java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch cleaned = new CountDownLatch(1);

Future<?> future = executor.submit(() -> {
    try {
        started.countDown();
        blockingOperation();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    } finally {
        closeOwnedResource();
        cleaned.countDown();
    }
});

assertTrue(started.await(2, TimeUnit.SECONDS));
future.cancel(true);
assertTrue(cleaned.await(2, TimeUnit.SECONDS));
~~~

Đây là khung minh họa; trong test thực tế cần bảo đảm blockingOperation() thật sự phản hồi interrupt và closeOwnedResource() có thể quan sát được. Vì Future có thể báo cancelled trước khi cleanup hoàn tất, test chờ latch cleaned thay vì chỉ gọi future.isDone().

Nên có test cho cả:

- Cancel trước khi task bắt đầu.
- Cancel trong lúc chờ interruptible API.
- Cancel trong vòng lặp CPU-bound.
- Cancel khi task đang giữ file/socket/connection.
- Cancel đúng lúc task hoàn tất.
- Task bỏ qua interrupt để xác nhận cảnh báo deadline hoạt động.

## 17. Quan sát và chẩn đoán task không chịu dừng

Các metric hữu ích:

| Metric | Mục đích |
| --- | --- |
| Cancellation requested | Số lần owner yêu cầu hủy |
| Cancellation observed | Số task đã nhận biết yêu cầu |
| Cancellation completed | Số task đã dừng và cleanup xong |
| Cancellation latency | Thời gian từ request tới completion |
| Tasks past deadline | Số task vẫn chạy sau deadline |
| Interrupt ignored | Số task tiếp tục chạy sau khi nhận interrupt |
| Cleanup duration | Thời gian đóng tài nguyên |
| Active resource count | File, socket, connection hoặc buffer đang được giữ |
| Executor active count / queue depth | Công việc đang chạy và đang chờ |

Log nên có task ID, owner, loại tác vụ, thời điểm request/observe/complete và nguyên nhân cancellation. Tránh ghi token, payload hoặc dữ liệu nhạy cảm.

Nếu task không dừng:

1. Lấy thread dump và tìm stack của worker.
2. Xác định worker đang chạy CPU, chờ lock hay block I/O.
3. Kiểm tra API blocking có hỗ trợ interrupt không.
4. Xác nhận task có kiểm tra interrupt tại safe point không.
5. Kiểm tra timeout và thao tác close/abort.
6. Xem tài nguyên có được giải phóng trong finally không.
7. Kiểm tra Future đã cancelled nhưng worker vẫn sống hay chưa.
8. Đo cancellation latency và xác định đoạn code không hợp tác.

Không dùng Thread.stop() để ép dừng. Dừng thread tùy tiện có thể để shared state và tài nguyên ở trạng thái không nhất quán.

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Bắt InterruptedException rồi tiếp tục | Bỏ qua yêu cầu dừng | Truyền exception, khôi phục status hoặc kết thúc task |
| Gọi Thread.interrupted() mà không hiểu nó xóa status | Tầng trên không còn thấy tín hiệu | Dùng isInterrupted() khi chỉ cần kiểm tra |
| Nghĩ interrupt luôn hủy mọi I/O | Worker có thể vẫn block | Dùng timeout, close hoặc API cancellation phù hợp |
| Dùng synchronized và kỳ vọng interrupt hủy chờ monitor | Thread vẫn chờ lock | Critical section ngắn hoặc dùng lock interruptible |
| Tin Future.cancel(true) đã dừng code | Task bỏ qua interrupt vẫn chạy | Có completion signal và xác minh cleanup |
| Tin CompletableFuture.cancel(true) interrupt supplier | Computation nền có thể tiếp tục | Truyền token hoặc giữ handle của task thực tế |
| Gọi shutdownNow() rồi giả định executor đã dừng | Worker không hợp tác vẫn sống | awaitTermination và báo task quá deadline |
| Đóng tài nguyên từ caller mà không có ownership | Race hoặc lỗi dùng tài nguyên sau close | Quy định owner và quyền concurrent close |
| Cleanup chỉ ở đường thành công | Leak khi cancel hoặc exception | try-with-resources/finally |
| Kiểm tra cancellation quá thưa | Cancellation latency dài | Đặt safe point theo giới hạn thời gian |
| Báo completed ngay khi nhận cancel | Caller tưởng tài nguyên đã giải phóng | Tách requested, observed và completed |
| Dùng Thread.stop() | Shared state có thể hỏng | Cancellation hợp tác và cleanup có kiểm soát |

## 19. Checklist thiết kế hợp đồng cancellation

- [ ] Có owner rõ ràng cho task và từng tài nguyên.
- [ ] Xác định ai được yêu cầu cancellation và bằng handle nào.
- [ ] Xác định safe point và thời gian tối đa để task quan sát yêu cầu.
- [ ] Không nuốt InterruptedException.
- [ ] Dùng isInterrupted() khi cần kiểm tra mà không xóa status.
- [ ] Khôi phục interrupt status khi catch rồi không truyền InterruptedException.
- [ ] Chọn API blocking có thể interrupt hoặc có timeout phù hợp.
- [ ] Không giả định interrupt tự hủy mọi socket, database hoặc native I/O.
- [ ] Future cancellation được xem là request; completion cleanup được xác nhận riêng khi cần.
- [ ] CompletableFuture cancellation không được dùng thay cho cơ chế dừng supplier.
- [ ] Executor shutdown có deadline và kiểm tra termination.
- [ ] Resource cleanup chạy trên mọi đường thoát.
- [ ] Transaction có rollback hoặc checkpoint nhất quán.
- [ ] Cancellation idempotent và xử lý race với completion.
- [ ] Metric phân biệt requested, observed và completed.
- [ ] Có test cho cancellation trước start, khi blocking, khi đang xử lý và lúc cleanup.

Interrupt là tín hiệu hợp tác để thread biết cần dừng; task phải quan sát tín hiệu, dừng tại điểm an toàn và giải phóng tài nguyên do mình sở hữu. Future, executor và cancellation token giúp truyền yêu cầu, nhưng không thay thế hợp đồng cleanup hoặc xác nhận task đã thực sự kết thúc. Khi kết hợp interruptible API, timeout, ownership rõ ràng và metric cancellation latency, ứng dụng có thể dừng tác vụ bất đồng bộ có kiểm soát mà không để lại worker hoặc tài nguyên bị giữ vô thời hạn.
