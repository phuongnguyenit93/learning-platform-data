# `Future.cancel` và điều kiện tác vụ thực sự dừng

## 1. Hủy Future không đồng nghĩa code đã dừng

Trong ứng dụng Java, `Future.cancel()` cho phép yêu cầu hủy một tác vụ bất đồng bộ. Tuy nhiên, cần phân biệt ba sự kiện:

1. **Kết quả Future chuyển sang trạng thái cancelled:** caller không còn nhận kết quả bình thường từ Future đó.
2. **Tín hiệu hủy được gửi tới tác vụ:** với `cancel(true)`, implementation có thể interrupt thread đang thực thi tác vụ.
3. **Tác vụ thực sự kết thúc:** code đã ngừng chạy, đóng resource, nhả lock/permit và hoàn tất cleanup.

Ba sự kiện này không nhất thiết xảy ra cùng lúc. `cancel(true)` có thể trả về `true` ngay sau khi Future chấp nhận yêu cầu hủy và gửi interrupt; thread đang chạy vẫn có thể tiếp tục một lúc hoặc thậm chí không dừng nếu code bỏ qua interrupt. `Future.get()` sau khi Future bị cancel sẽ ném `CancellationException`, nhưng điều đó không chứng minh phần cleanup của tác vụ đã hoàn tất.

Vì vậy, cancellation là một giao thức hợp tác giữa caller, Future, executor, task và các API mà task đang sử dụng. Muốn bảo đảm tài nguyên được thu hồi, cần thiết kế rõ quyền sở hữu, điểm kiểm tra hủy, cách ngắt thao tác blocking và tín hiệu xác nhận task đã kết thúc.

## 2. Trạng thái của Future

Một Future cho biết tác vụ đã hoàn tất, thất bại hay bị hủy. Các method thường dùng:

- `isDone()`: trả `true` khi tác vụ đã hoàn tất theo Future, bao gồm hoàn tất bình thường, kết thúc do exception hoặc bị cancel.
- `isCancelled()`: trả `true` nếu Future đã bị hủy.
- `cancel(boolean mayInterruptIfRunning)`: yêu cầu hủy và tùy implementation có thể interrupt thread đang chạy.
- `get()`: chờ kết quả; có thể ném `ExecutionException`, `CancellationException` hoặc `InterruptedException`.
- `get(timeout, unit)`: chỉ giới hạn thời gian caller chờ kết quả.

Với Future thông thường, có thể hình dung các kết quả như sau:

| Trạng thái | `isDone()` | `isCancelled()` | Kết quả của `get()` |
|---|---:|---:|---|
| Đang chờ/chạy | `false` | `false` | Chờ hoàn tất |
| Hoàn tất bình thường | `true` | `false` | Trả kết quả |
| Kết thúc do exception | `true` | `false` | Ném `ExecutionException` |
| Đã cancel | `true` | `true` | Ném `CancellationException` |

`isDone()` không phải tín hiệu “task đã nhả hết tài nguyên”. Nó chỉ mô tả trạng thái của Future. Nếu cần biết cleanup vật lý đã kết thúc, task phải cung cấp tín hiệu hoàn tất riêng hoặc caller phải chờ executor/worker kết thúc theo một cơ chế phù hợp.

## 3. Khác biệt giữa `cancel(false)` và `cancel(true)`

### 3.1. `cancel(false)`

`cancel(false)` yêu cầu hủy Future nhưng không yêu cầu interrupt thread đang chạy.

- Nếu task chưa bắt đầu, Future có thể được chuyển sang cancelled và task sẽ không thực thi khi worker lấy nó ra.
- Nếu task đã chạy, code đang chạy có thể tiếp tục đến khi tự kết thúc.
- Caller có thể nhận `CancellationException` từ Future trong khi task vẫn đang thực hiện side effect hoặc giữ resource.

Do đó, `cancel(false)` phù hợp khi không muốn interrupt tác vụ đang chạy, hoặc chỉ muốn ngăn một tác vụ chưa bắt đầu thực thi. Nó không phải cách dừng một tác vụ đang chạy.

### 3.2. `cancel(true)`

`cancel(true)` yêu cầu hủy và cho phép implementation interrupt thread đang thực thi tác vụ nếu thread đó đã bắt đầu.

- Nếu task chưa chạy, nó có thể bị hủy trước khi bắt đầu.
- Nếu task đang chạy trên executor chuẩn, FutureTask thường gửi interrupt tới runner thread.
- Code của task và API blocking phải phản ứng với interrupt thì việc dừng mới diễn ra nhanh.
- Nếu task đang ở đoạn code không kiểm tra interrupt hoặc gọi API không thể hủy, task có thể tiếp tục chạy.

`true` có nghĩa là cho phép gửi interrupt, không phải cưỡng bức kill thread. Java không cung cấp cơ chế an toàn để ép dừng tùy ý một thread đang chạy; ép dừng có thể để lại lock, object hoặc dữ liệu dùng chung ở trạng thái không nhất quán.

### 3.3. Giá trị trả về của `cancel()`

Giá trị `true` thường có nghĩa yêu cầu hủy đã được chấp nhận theo trạng thái Future; `false` thường có nghĩa Future đã hoàn tất hoặc đã bị hủy trước đó nên yêu cầu mới không thay đổi trạng thái. Không diễn giải `true` là “thread chắc chắn đã dừng”.

Ví dụ:

```java
Future<Result> future = executor.submit(this::performWork);

boolean accepted = future.cancel(true);
if (accepted) {
    // Future đã chấp nhận cancellation.
    // Chưa thể kết luận performWork đã chạy xong cleanup.
}
```

## 4. Interrupt là tín hiệu hợp tác

Interrupt là một tín hiệu yêu cầu thread dừng chờ hoặc kiểm tra xem có nên kết thúc công việc hay không. Nó không tự động chấm dứt vòng lặp hoặc rollback side effect.

Thread có thể quan sát interrupt bằng:

- `Thread.currentThread().isInterrupted()`: đọc trạng thái interrupt mà không xóa cờ.
- `Thread.interrupted()`: đọc và xóa cờ interrupt của thread hiện tại.
- Các API blocking interruptible có thể ném `InterruptedException` khi thread bị interrupt.

Ví dụ một vòng lặp CPU-bound cần chủ động kiểm tra:

```java
void processChunks(List<Chunk> chunks) {
    for (Chunk chunk : chunks) {
        if (Thread.currentThread().isInterrupted()) {
            return;
        }
        process(chunk);
    }
}
```

Nếu `process(chunk)` chạy rất lâu mà không kiểm tra interrupt, tác vụ chỉ phản ứng ở đầu chunk tiếp theo. Với một phép tính đơn khối kéo dài, cần chia nhỏ công việc hoặc đặt điểm kiểm tra tại các ranh giới an toàn.

Không nên gọi `Thread.interrupted()` chỉ để kiểm tra nếu không có ý định tiêu thụ cờ interrupt. Vì method này xóa cờ, code phía trên có thể không còn biết cancellation đã được yêu cầu.

## 5. Xử lý InterruptedException đúng cách

Nhiều API blocking interruptible như `BlockingQueue.take()`, `Thread.sleep()` và `Future.get()` có thể ném `InterruptedException`. Khi exception được ném, trạng thái interrupt thường đã được clear. Task nên chọn một trong hai cách:

1. Khai báo `throws InterruptedException` để caller/lớp điều phối xử lý cancellation.
2. Nếu không thể truyền exception, khôi phục cờ bằng `Thread.currentThread().interrupt()` rồi kết thúc hoặc chuyển tiếp trạng thái hủy.

Ví dụ task chạy trong `Runnable`:

```java
Runnable task = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            WorkItem item = queue.poll(200, TimeUnit.MILLISECONDS);
            if (item == null) {
                continue;
            }
            process(item);
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        releaseTaskResources();
    }
};
```

Ở đây, `finally` chạy cả khi vòng lặp kết thúc do interrupt hoặc do exception. Hàm `releaseTaskResources()` cần có semantics cleanup rõ ràng và không được ném lỗi làm che mất nguyên nhân ban đầu; code thực tế nên xử lý/log lỗi cleanup phù hợp.

Một lỗi thường gặp là bắt `InterruptedException` rồi tiếp tục vòng lặp như không có chuyện gì xảy ra. Khi đó task có thể bỏ qua cancellation và tiếp tục giữ CPU, connection, buffer hoặc permit.

## 6. API blocking có thể và không thể phản ứng với interrupt

Khả năng dừng phụ thuộc API đang chờ. Không thể suy ra mọi lời gọi I/O đều tự kết thúc khi thread bị interrupt.

| Loại thao tác | Hành vi cancellation cần biết |
|---|---|
| `Thread.sleep`, `BlockingQueue.take/poll(timeout)` | Có thể ném `InterruptedException` |
| `Future.get`, `CountDownLatch.await`, `Semaphore.acquire` | Có overload interruptible và có thể ném `InterruptedException` |
| `InterruptibleChannel` như một số NIO channel | Interrupt khi đang block có thể đóng channel và ném `ClosedByInterruptException`; cần xử lý channel đã đóng |
| Classic socket I/O | Hành vi phụ thuộc API; đóng socket từ thread sở hữu/cancellation path thường là cách rõ ràng để giải phóng I/O đang chờ |
| JDBC driver/database call | Khả năng phản ứng với interrupt hoặc `Statement.cancel()` phụ thuộc driver và database; cần query timeout và kiểm thử |
| Native/JNI/foreign call | Có thể không phản ứng với Java interrupt; cần API cancel/close riêng hoặc cô lập trong pool có giới hạn |
| CPU loop | Chỉ dừng sớm nếu code chủ động kiểm tra interrupt/token hoặc chia nhỏ công việc |

Với `InterruptibleChannel`, hợp đồng của Java NIO quy định thread bị interrupt khi đang chờ I/O có thể khiến channel bị đóng. Điều này có thể ảnh hưởng các thread khác đang dùng chung channel; channel cần có ownership rõ ràng.

Với JDBC, không giả định `Thread.interrupt()` sẽ hủy câu SQL. Cần xem tài liệu driver, cấu hình query/network timeout và khả năng gọi `Statement.cancel()`. Một số driver có thể chỉ phản ứng sau khi timeout ở tầng socket.

## 7. Thiết kế task có điểm dừng an toàn

Một task có thể dừng đúng cách khi có các thuộc tính sau:

- **Điểm kiểm tra:** vòng lặp hoặc các giai đoạn dài có kiểm tra interrupt/cancellation token.
- **Thao tác chờ có thể hủy:** dùng API interruptible, timeout hoặc API cancel chuyên biệt.
- **Cleanup xác định:** resource được đóng trong `try-with-resources` hoặc `finally`.
- **Ranh giới side effect:** biết phần việc nào đã commit và phần nào có thể bỏ.
- **Deadline:** task không tiếp tục chờ quá thời gian còn lại của request.
- **Ownership:** xác định component nào có quyền đóng connection, socket, stream, buffer hoặc permit.

Ví dụ đọc dữ liệu theo chunk và đóng resource:

```java
void copyFile(Path source, Path target) throws IOException {
    try (InputStream in = Files.newInputStream(source);
         OutputStream out = Files.newOutputStream(target)) {
        byte[] buffer = new byte[16 * 1024];
        int count;

        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedIOException("Copy cancelled");
            }

            count = in.read(buffer);
            if (count < 0) {
                break;
            }
            out.write(buffer, 0, count);
        }
    }
}
```

Ví dụ kiểm tra interrupt giữa các chunk. Nếu `read()` bị block trên một filesystem hoặc thiết bị không phản ứng với interrupt, điểm kiểm tra chỉ chạy sau khi `read()` trả về. Khi cần dừng ngay, phải dùng API I/O có semantics cancel phù hợp hoặc đóng resource từ cancellation path nếu quyền sở hữu cho phép.

## 8. Ownership của resource khi task được submit

Cancellation an toàn đòi hỏi biết ai chịu trách nhiệm thu hồi resource ở từng thời điểm. Một quy tắc đơn giản là resource có một owner rõ ràng; quyền sở hữu chỉ chuyển khi task được executor nhận thành công.

### 8.1. Trước khi submit

Nếu caller mở file, mượn connection hoặc cấp phát buffer trước khi gọi `submit()`, caller đang sở hữu resource. Nếu submit bị từ chối hoặc ném exception, caller phải đóng/trả resource.

### 8.2. Sau khi task được nhận

Nếu task nhận ownership của resource, task phải đóng/trả resource trong `try-with-resources` hoặc `finally` trên mọi đường kết thúc: hoàn tất bình thường, exception, timeout hoặc interruption.

### 8.3. Khi cancel trước khi task bắt đầu

Nếu task bị cancel khi còn nằm trong queue, phần thân task có thể không bao giờ chạy. Vì vậy, cleanup đặt duy nhất trong `finally` của task sẽ không chạy nếu task chưa bắt đầu. Tránh mở resource trước khi submit nếu có thể; nếu không, caller hoặc một cancellation hook riêng phải chịu trách nhiệm thu hồi khi task chưa nhận ownership.

### 8.4. Khi resource được chia sẻ

Không đóng resource dùng chung chỉ vì một consumer bị cancel. Ví dụ, một HTTP client hoặc connection pool thường thuộc service, còn từng request chỉ mượn một connection/response body. Request phải đóng phần resource nó mượn; service đóng client/pool khi shutdown.

Không đóng socket/channel từ một task nếu task khác vẫn đang sử dụng nó, trừ khi semantics của operation là hủy toàn bộ kết nối. Ownership cần xác định rõ resource là riêng cho task hay dùng chung.

## 9. Race giữa cancel và task completion

Cancellation có thể xảy ra đúng lúc task sắp hoàn tất. Các tình huống cần tính đến:

- Task hoàn tất trước khi `cancel()` chạy: `cancel()` thường trả `false`.
- Caller cancel khi task đang chạy: Future chuyển sang cancelled và có thể gửi interrupt.
- Task hoàn tất side effect ngay trước khi nhận interrupt: caller thấy Future cancelled dù side effect đã xảy ra.
- Task nhận interrupt nhưng đang cleanup: Future có thể đã báo cancelled trước khi cleanup xong.
- Caller timeout và cancel trong khi task đang commit dữ liệu: cần transaction/idempotency để xác định kết quả thực tế.

Không dùng trạng thái Future làm bằng chứng duy nhất cho trạng thái nghiệp vụ. Nếu task ghi database hoặc gửi message, hãy dùng transaction, idempotency key, trạng thái operation hoặc reconciliation để xác định side effect đã commit chưa.

Một mô hình trạng thái nghiệp vụ có thể là:

```text
ACCEPTED -> RUNNING -> COMMITTING -> SUCCEEDED
    |          |             |
    |          |             +-> FAILED (nếu commit thất bại)
    |          +-> CANCELLING -> CANCELLED
    +-> CANCELLED_BEFORE_START
```

Tên trạng thái là do ứng dụng định nghĩa. Điểm quan trọng là phân biệt “đã nhận yêu cầu hủy” với “đã dừng trước commit” và “side effect đã commit”. Nếu cancellation đến sau khi commit không thể đảo ngược, API cần báo kết quả thực tế thay vì tuyên bố dữ liệu chắc chắn chưa thay đổi.

## 10. `Future.get(timeout)` không tự hủy task

`get(timeout, unit)` chỉ giới hạn thời gian caller chờ. Khi hết thời gian, method ném `TimeoutException`; task có thể vẫn chạy bình thường.

```java
Future<Result> future = executor.submit(this::performWork);

try {
    return future.get(300, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true); // Gửi yêu cầu hủy; task phải hợp tác để dừng.
    throw timeout;
}
```

Ví dụ này gửi cancellation khi caller hết thời gian chờ. Nó vẫn cần task xử lý interrupt, đóng resource và xác nhận kết thúc nếu caller cần biết cleanup đã hoàn tất.

Nếu request có deadline tổng, hãy truyền deadline xuống các bước con thay vì đặt timeout mới độc lập cho mỗi `get()`. Một task có thể chờ nhiều Future; cộng dồn các timeout riêng có thể khiến tổng thời gian vượt deadline của request.

## 11. `CompletableFuture` và cancellation của pipeline bất đồng bộ

`CompletableFuture` cũng triển khai `Future`, nhưng cần hiểu semantics riêng. Với `CompletableFuture`, tham số `mayInterruptIfRunning` của `cancel()` không được dùng để điều khiển xử lý; cancellation làm CompletableFuture hoàn tất exceptional với `CancellationException`, nhưng không bảo đảm thread đang thực thi supplier hoặc stage đã bị interrupt.

Ví dụ:

```java
CompletableFuture<Result> result = CompletableFuture.supplyAsync(
        this::blockingCall,
        executor);

result.cancel(true);
```

Lời gọi trên hủy trạng thái kết quả của `CompletableFuture`. Nếu `blockingCall()` đã bắt đầu, không nên giả định nó dừng. Muốn dừng công việc bên dưới, cần giữ handle của operation thực tế và gọi cơ chế cancel/close phù hợp với API đó.

Các stage phụ thuộc như `thenApply`, `thenCompose` có thể hoàn tất exceptional khi stage trước bị cancel, nhưng cancellation không phải cơ chế lan truyền ngược tự động để hủy mọi I/O hoặc task đã được submit ở nơi khác. Với `HttpClient.sendAsync`, JDBC async wrapper hoặc thư viện reactive, kiểm tra hợp đồng hủy cụ thể của client/driver và viết adapter truyền cancellation xuống operation gốc.

Tương tự, `orTimeout()` làm CompletableFuture hoàn tất exceptional khi timeout; nó không tự đảm bảo tác vụ bên dưới đã dừng hoặc resource đã được đóng. Timeout của kết quả và cancellation của công việc là hai việc cần phối hợp riêng.

## 12. Task bị cancel khi còn trong queue

Với `ThreadPoolExecutor`, một FutureTask đã bị cancel khi còn nằm trong queue thường sẽ không chạy phần callable khi worker lấy nó ra. Tuy nhiên, node đã cancel có thể vẫn nằm trong queue cho đến khi worker lấy ra hoặc được loại bỏ. Trong thời gian đó, nó có thể giữ tham chiếu tới payload, closure, request context và các object khác.

Các biện pháp:

- Dùng queue hữu hạn để giới hạn số task chờ.
- Với `ThreadPoolExecutor`, cân nhắc `purge()` để loại FutureTask đã cancel khỏi queue khi phù hợp.
- Nếu có tham chiếu tới RunnableFuture được submit và executor hỗ trợ, có thể dùng `remove()` để gỡ task cụ thể.
- Với `ScheduledThreadPoolExecutor`, cân nhắc `setRemoveOnCancelPolicy(true)` để task đã cancel được loại khỏi queue lịch.
- Tránh capture object graph lớn trong lambda/task nếu chỉ cần một ID nhỏ.

Không gọi `purge()` liên tục trong hot path mà không đo chi phí; đây là thao tác duyệt queue. Có thể chạy theo nhịp vận hành hoặc dùng policy phù hợp với workload.

## 13. Shutdown và cancellation hàng loạt

`ExecutorService.shutdown()` ngừng nhận task mới nhưng cho phép task đã nhận tiếp tục hoàn tất. `shutdownNow()` cố gắng dừng task đang chạy bằng interrupt và trả về danh sách task chưa bắt đầu. Cả hai đều không bảo đảm code không hợp tác sẽ dừng ngay.

Một quy trình shutdown thường gồm:

1. Ngừng nhận request/message mới và dừng producer.
2. Gọi `shutdown()` để cho task hiện tại một khoảng grace period.
3. Chờ `awaitTermination()` trong thời hạn cấu hình.
4. Nếu quá hạn, gọi `shutdownNow()` để gửi interrupt và lấy task chưa bắt đầu.
5. Xử lý task bị trả về: đánh dấu hủy, hoàn tất/cancel Future và giải phóng resource mà task chưa kịp nhận ownership.
6. Chờ thêm một khoảng ngắn để task hợp tác hoàn tất cleanup.
7. Ghi nhận task không dừng được và đóng dependency theo đúng thứ tự ownership.

Không đóng connection pool hoặc HTTP client khi task vẫn có thể đang dùng chúng, trừ khi chủ đích là đóng để hủy I/O và API hỗ trợ hành vi đó. Thứ tự shutdown cần theo dependency: dừng consumer trước, drain/cancel task, rồi mới đóng resource dùng chung.

## 14. Cancellation token cho tác vụ không chạy trên một thread duy nhất

Một pipeline có thể gồm nhiều task con, callback hoặc operation native. Interrupt một thread không đủ để thông báo hủy tới tất cả thành phần. Có thể dùng cancellation token hoặc context chung:

```java
final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (isCancelled() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Operation cancelled");
        }
    }
}
```

Token có thể được truyền qua nhiều thành phần để chúng kiểm tra trạng thái hủy. Tuy nhiên, token tự nó không interrupt thread, không đóng socket và không hủy JDBC statement. Nó chỉ là tín hiệu; mỗi adapter phải chuyển tín hiệu đó thành hành động phù hợp với API mà adapter sở hữu.

Với pipeline nhiều nhánh, cancellation coordinator nên giữ handle của các child operation, gửi yêu cầu hủy tới từng nhánh và chờ tín hiệu cleanup theo deadline. Một nhánh thất bại có thể kích hoạt hủy sibling task, nhưng side effect đã commit ở nhánh khác vẫn cần idempotency hoặc bù trừ nghiệp vụ.

## 15. Quan sát cancellation và resource cleanup

Chỉ đếm số Future bị cancel là chưa đủ. Nên đo các mốc sau:

| Metric | Ý nghĩa |
|---|---|
| `cancel_requested_total` | Số yêu cầu hủy được gửi |
| `cancel_accepted_total` | Số Future chấp nhận chuyển sang cancelled |
| `task_stopped_total` | Số task xác nhận đã kết thúc thực thi |
| `cleanup_completed_total` | Số task hoàn tất cleanup resource |
| `cancel_to_stop_duration` | Thời gian từ yêu cầu hủy đến khi task dừng |
| `cancel_timeout_total` | Số task không dừng trong grace period |
| `active_after_cancel` | Task vẫn hoạt động sau khi Future đã cancelled |
| `queue_cancelled_depth` | Số task cancelled còn nằm trong queue nếu đo được |
| `resource_in_use_after_cancel` | Connection/socket/permit còn bị giữ sau cancellation |

Phân biệt cancellation request, Future cancelled, task stopped và cleanup completed giúp phát hiện task bỏ qua interrupt hoặc resource leak. Dùng JFR, thread dump và metrics của connection pool/socket để tìm task còn chạy sau cancel.

Không dùng request ID hoặc task ID làm label metric có cardinality cao. Có thể ghi ID trong log/trace có sampling và retention phù hợp.

## 16. Kiểm thử điều kiện task thực sự dừng

Kiểm thử cancellation cần xác minh cả trạng thái Future lẫn việc task ngừng giữ tài nguyên.

Các ca kiểm thử nên có:

1. **Cancel trước khi task bắt đầu:** giữ worker bằng latch, submit task thứ hai, cancel task thứ hai và xác nhận callable không chạy.
2. **Cancel khi task đang chờ interruptible API:** block bằng `CountDownLatch.await()` hoặc `BlockingQueue.take()`, gọi `cancel(true)` và xác nhận task đi vào cleanup.
3. **Cancel khi task CPU-bound:** chạy vòng lặp có điểm kiểm tra interrupt và xác nhận thời gian dừng nằm trong budget.
4. **Cancel với `cancel(false)`:** xác nhận task đang chạy không bị interrupt và có thể tiếp tục đến khi tự kết thúc.
5. **Cancel trong lúc cleanup:** xác nhận resource chỉ được đóng/trả một lần và lỗi cleanup được ghi nhận.
6. **Cancel đồng thời với completion:** xác nhận side effect và trạng thái nghiệp vụ không bị diễn giải sai.
7. **Timeout của `get()`:** xác nhận timeout không tự dừng task; chỉ dừng khi có cancellation hoặc timeout API riêng.
8. **CompletableFuture:** xác nhận cancel trạng thái future không được xem là bằng chứng supplier đã dừng.
9. **Task nằm trong queue:** kiểm tra task đã cancel không giữ payload lớn quá lâu và queue được dọn theo policy.
10. **Shutdown:** xác nhận producer dừng trước, task được drain/cancel và dependency chỉ đóng sau khi ownership đã được giải phóng.

Dùng latch/barrier để điều khiển thứ tự thay vì phụ thuộc `Thread.sleep()` tùy thời điểm. Mọi test phải có timeout tổng để không treo khi task bỏ qua interrupt. Kiểm tra số connection/permit trước và sau test để phát hiện rò rỉ tài nguyên.

## 17. Những sai lầm thường gặp

- **Cho rằng `cancel(true)` kill thread:** nó chỉ gửi interrupt theo khả năng implementation. Task phải hợp tác.
- **Cho rằng `cancel(false)` dừng task đang chạy:** task có thể tiếp tục thực thi và side effect.
- **Dùng `isDone()` để xác nhận cleanup:** Future có thể done/cancelled trước khi task kết thúc vật lý.
- **Dùng `get(timeout)` như cancellation:** timeout chỉ ngừng chờ của caller. Cần gửi cancel hoặc hủy operation gốc.
- **Bắt rồi bỏ qua `InterruptedException`:** task tiếp tục chạy và giữ tài nguyên.
- **Đóng resource dùng chung khi một consumer bị cancel:** có thể làm hỏng các consumer khác. Phân biệt owner và borrower.
- **Chỉ đặt cleanup trong thân task:** task bị cancel trước khi bắt đầu có thể không chạy `finally`. Caller phải dọn resource chưa chuyển ownership.
- **Quên task cancelled trong queue:** payload và closure có thể còn được giữ. Dùng purge/remove hoặc policy tương ứng.
- **Coi CompletableFuture.cancel như interrupt:** tham số `mayInterruptIfRunning` không điều khiển processing trong CompletableFuture.
- **Retry side effect sau timeout mà không idempotency:** task cũ có thể đã commit trước khi nhận cancellation. Xác minh trạng thái trước khi retry.
- **Đóng dependency trước khi task kết thúc:** task còn chạy có thể dùng connection/client đã đóng. Shutdown theo thứ tự ownership.

## 18. Checklist thiết kế cancellation

- Future bị cancel có được phân biệt với task thực sự dừng không?
- Task có điểm kiểm tra interrupt hoặc cancellation token không?
- API blocking đang dùng có semantics interrupt/cancel nào?
- Native/JDBC/HTTP operation có timeout hoặc API cancel/close riêng không?
- Resource nào thuộc task, resource nào dùng chung và ai là owner?
- Nếu task bị cancel trước khi bắt đầu, ai thu hồi resource đã chuẩn bị?
- Cleanup có chạy trên mọi đường kết thúc và chỉ chạy đúng một lần không?
- Caller có chờ tín hiệu task stopped/cleanup completed khi cần không?
- Side effect có thể đã commit trước khi cancellation đến không?
- Retry có idempotency key hoặc cơ chế kiểm tra trạng thái không?
- Task cancelled trong queue có được loại bỏ để tránh giữ payload không?
- Shutdown có dừng producer, drain/cancel task và đóng dependency đúng thứ tự không?
- Metrics có phân biệt cancel requested, accepted, stopped và cleanup completed không?
- Test có bao gồm race, interruption, timeout, queue cancellation và resource release không?

## 19. Kết luận

`Future.cancel(true)` gửi yêu cầu hủy và có thể interrupt thread đang chạy, nhưng không cưỡng bức kết thúc code. Tác vụ chỉ dừng kịp thời khi nó kiểm tra interrupt, dùng API blocking có thể hủy hoặc nhận tín hiệu cancel chuyên biệt; sau đó nó phải đóng resource và nhả ownership trong cleanup. `cancel(false)` không gửi interrupt, `get(timeout)` chỉ giới hạn thời gian chờ, còn `CompletableFuture.cancel()` không dùng `mayInterruptIfRunning` để điều khiển processing.

Thiết kế cancellation cần phân biệt trạng thái Future với trạng thái thực thi và trạng thái nghiệp vụ. Xác định owner của từng resource, xử lý riêng trường hợp task bị hủy trước khi bắt đầu, truyền cancellation tới I/O/child task, dùng deadline và idempotency cho side effect, đồng thời đo thời gian từ cancel đến stop/cleanup. Khi các điều kiện này được kiểm soát, cancellation mới thực sự giải phóng thread, connection, socket, buffer và bộ nhớ mà task đang giữ.
