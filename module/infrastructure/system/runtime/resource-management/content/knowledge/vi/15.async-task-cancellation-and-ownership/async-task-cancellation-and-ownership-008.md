# Hủy các tác vụ con và chờ thu hồi khi tác vụ cha kết thúc

## 1. Vì sao tác vụ con cần có ownership rõ ràng?

Một tác vụ bất đồng bộ thường tạo thêm công việc: request handler gọi nhiều service, batch job chia thành các partition, consumer tạo tác vụ xử lý message hoặc một workflow khởi chạy nhiều bước song song. Khi tác vụ cha kết thúc, các tác vụ con cần có trạng thái và vòng đời rõ ràng.

Nếu cha đã timeout hoặc bị hủy nhưng tác vụ con vẫn chạy, hệ thống có thể tiếp tục dùng CPU, connection, socket, buffer và heap cho một request không còn người nhận kết quả. Tác vụ con cũng có thể ghi dữ liệu sau khi workflow cha đã báo thất bại, hoặc giữ tài nguyên khiến shutdown không hoàn tất.

Trong **RUNTIME_RESOURCE_MANAGEMENT**, cancellation là một phần của quản lý vòng đời tài nguyên. Cần xác định ai tạo task, ai giữ handle, ai yêu cầu hủy, ai chờ task kết thúc và ai chịu trách nhiệm đóng tài nguyên mà task đang sử dụng.

Một nguyên tắc hữu ích: **tác vụ tạo ra công việc con phải có một cơ chế quản lý vòng đời của nhóm công việc đó**. Nếu ownership được chuyển cho component khác, việc chuyển giao phải rõ ràng và có xác nhận.

## 2. Mô hình ownership cha-con

Một tác vụ cha có thể sở hữu một nhóm task con. Quan hệ này nên được biểu diễn như một cây hoặc scope:

~~~mermaid
flowchart TD
    P[Parent task] --> G[Child task group]
    G --> A[Child A]
    G --> B[Child B]
    G --> C[Child C]
    A --> A1[Grandchild A1]
    A --> A2[Grandchild A2]
    P --> R[Parent-owned resources]
    A --> RA[Resources owned by A]
    B --> RB[Resources owned by B]
~~~

Mỗi node có trách nhiệm:

- Giữ handle hoặc quyền quản lý nhóm con mà nó tạo.
- Truyền deadline và cancellation signal xuống các tác vụ con.
- Không tạo thêm công việc mới sau khi scope đã đóng hoặc bị hủy.
- Thu hồi tài nguyên do chính nó cấp phát.
- Báo trạng thái hoàn tất hoặc thất bại lên owner.
- Chờ các tác vụ con kết thúc trước khi xác nhận scope đã đóng.

Ownership không nhất thiết đồng nghĩa với việc cha tự đóng mọi tài nguyên của con. Mỗi child vẫn chịu trách nhiệm đóng resource mà nó mở. Cha quản lý vòng đời child và chờ child hoàn tất cleanup.

### 2.1. Ba thời điểm khác nhau

Cần phân biệt:

1. **Cancellation requested:** owner đã yêu cầu task dừng.
2. **Task execution ended:** phần code của task đã kết thúc.
3. **Resource cleanup completed:** tài nguyên do task sở hữu đã được giải phóng hoặc việc cleanup đã được ghi nhận.

Ba thời điểm này có thể cách nhau. Gọi cancel thành công không có nghĩa task đã dừng ngay. Task có thể cần thời gian để nhận interrupt, thoát khỏi I/O, chạy finally và đóng resource.

## 3. Khi nào cha cần hủy các tác vụ con?

Một số tình huống phổ biến:

| Tình huống | Hành động với child | Lý do |
|---|---|---|
| Request cha bị client hủy | Hủy child thuộc request đó | Kết quả không còn người nhận |
| Deadline tổng của cha hết | Hủy child còn chạy | Không tiếp tục tiêu thụ tài nguyên cho kết quả quá hạn |
| Một child thất bại làm workflow không thể tiếp tục | Hủy sibling không còn cần thiết | Tránh công việc vô ích |
| Batch job bị operator dừng | Hủy child và chờ cleanup | Tránh ghi dở hoặc giữ tài nguyên |
| Service shutdown | Dừng nhận task, hủy hoặc drain theo policy | Cho phép tiến trình kết thúc có kiểm soát |
| Cha hoàn tất sớm theo điều kiện nghiệp vụ | Hủy các child còn lại nếu không còn cần | Tránh orphan task |

Không phải mọi child đều phải bị hủy khi cha hoàn tất. Một số công việc có thể được chuyển ownership sang queue hoặc background service. Khi đó, cha phải bàn giao dữ liệu, trạng thái và trách nhiệm theo một giao thức rõ ràng; không để task tiếp tục chạy ngầm chỉ vì handle bị bỏ quên.

## 4. Cancellation trong Java là yêu cầu hợp tác

Java không cung cấp cơ chế an toàn để cưỡng bức dừng bất kỳ thread nào tại một lệnh tùy ý. Cancellation thường là một tín hiệu để task tự dừng tại điểm an toàn.

Với platform thread và virtual thread, cơ chế phổ biến là interruption:

- Owner gọi **Future.cancel(true)** hoặc **Thread.interrupt()**.
- Thread đang chạy nhận trạng thái interrupt.
- Một số thao tác blocking có thể ném **InterruptedException**.
- Task thoát khỏi vòng lặp hoặc thao tác đang làm.
- Khối **finally** và **try-with-resources** chạy để cleanup.
- Task kết thúc và executor/scope có thể ghi nhận termination.

Interrupt không phải lệnh kill. Nếu task bỏ qua interrupt, chạy vòng lặp CPU không kiểm tra trạng thái, hoặc gọi native/library code không phản hồi interrupt, nó có thể tiếp tục chạy.

### 4.1. Kiểm tra interruption trong tác vụ CPU-bound

Với vòng lặp tính toán dài, hãy kiểm tra interrupt tại các điểm có thể dừng an toàn:

~~~java
Result calculate(Input input) throws InterruptedException {
    Result result = new Result();

    for (int i = 0; i < input.size(); i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }

        result.add(process(input.get(i)));
    }

    return result;
}
~~~

Tần suất kiểm tra phụ thuộc chi phí mỗi bước. Kiểm tra quá thường xuyên có thể thêm overhead; kiểm tra quá thưa làm cancellation latency dài. Chọn checkpoint phù hợp với thời gian xử lý và yêu cầu deadline.

### 4.2. Xử lý InterruptedException đúng cách

Nếu method có thể truyền interruption lên caller, khai báo **throws InterruptedException** và để exception lan truyền sau khi resource cleanup chạy.

Nếu buộc phải bắt exception nhưng không thể truyền lên, khôi phục trạng thái interrupt:

~~~java
try {
    blockingOperation();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
} finally {
    releaseOwnedResources();
}
~~~

Không bắt InterruptedException rồi bỏ qua để tiếp tục công việc như bình thường. Cũng không dùng **Thread.interrupted()** để kiểm tra một cách tùy tiện vì method này đọc và xóa trạng thái interrupt hiện tại. Dùng **isInterrupted()** nếu chỉ cần kiểm tra mà không xóa cờ.

## 5. Future.cancel(true) không đồng nghĩa task đã cleanup xong

**Future.cancel(true)** yêu cầu hủy computation. Nếu task đang chạy, implementation có thể interrupt thread thực thi. Nếu task chưa bắt đầu, nó có thể bị ngăn không cho chạy.

Sau khi cancel thành công:

- **isCancelled()** có thể trả về true.
- **isDone()** có thể trả về true.
- **get()** ném CancellationException.
- Nhưng code của task có thể vẫn đang chạy trong quá trình thoát và cleanup.

Vì vậy, không dùng Future ở trạng thái cancelled như bằng chứng rằng socket, file, connection hoặc native resource đã được đóng.

Đặc biệt, **Future.get()** sau khi Future bị cancel không phải thao tác chờ task hoàn tất cleanup; nó báo trạng thái cancellation. Muốn biết executor đã kết thúc các task hay chưa, cần chờ termination của executor sở hữu chúng hoặc dùng một task group/scope có cơ chế join thực sự.

### 5.1. cancel(false) và cancel(true)

| Cách gọi | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| **cancel(false)** | Hủy nếu task chưa bắt đầu; không yêu cầu interrupt task đang chạy | Task đang chạy có thể tiếp tục |
| **cancel(true)** | Yêu cầu interrupt thread thực thi nếu task đang chạy | Task phải hợp tác với interrupt |
| **shutdown()** | Ngừng nhận task mới, cho task đã nhận tiếp tục | Không tự hủy task đang chạy |
| **shutdownNow()** | Best-effort interrupt task đang chạy và trả về task chưa bắt đầu | Không bảo đảm task đang chạy đã dừng |

Chọn phương thức theo ownership và semantics công việc. Không dùng shutdown trên executor dùng chung nếu component hiện tại không sở hữu toàn bộ pool.

## 6. Hủy child và chờ cleanup bằng executor riêng của parent

Một cách đơn giản để quản lý child là tạo executor riêng cho một parent scope. Khi scope đóng, owner hủy các Future, gọi shutdownNow và chờ executor thực sự terminated trong một khoảng thời gian giới hạn.

Ví dụ sau dùng virtual-thread-per-task executor, yêu cầu JDK 21 trở lên. Nó phù hợp khi parent chỉ tạo một nhóm child có fan-out được kiểm soát. Nếu số child có thể tăng không giới hạn, cần thêm admission control hoặc executor có queue/concurrency budget.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

final class OwnedChildTasks implements AutoCloseable {
    private final ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor();

    private final Object gate = new Object();
    private final List<Future<?>> children = new ArrayList<>();
    private boolean closing;

    <T> Future<T> submit(Callable<T> task) {
        synchronized (gate) {
            if (closing) {
                throw new IllegalStateException("Task group is closing");
            }

            Future<T> future = executor.submit(task);
            children.add(future);
            return future;
        }
    }

    @Override
    public void close() {
        synchronized (gate) {
            closing = true;

            for (Future<?> child : children) {
                child.cancel(true);
            }

            executor.shutdownNow();
        }

        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        boolean interrupted = false;

        try {
            while (!executor.isTerminated()) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    break;
                }

                try {
                    executor.awaitTermination(
                        remaining, TimeUnit.NANOSECONDS);
                } catch (InterruptedException interruption) {
                    interrupted = true;
                }
            }
        } finally {
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }

        if (!executor.isTerminated()) {
            throw new IllegalStateException(
                "Child tasks did not terminate within the cleanup deadline");
        }
    }
}
~~~

Các điểm quan trọng của ví dụ:

- Parent sở hữu executor và toàn bộ Future được submit vào group.
- Khóa **gate** ngăn một child mới được submit sau khi group bắt đầu đóng.
- **cancel(true)** yêu cầu các child dừng hợp tác.
- **shutdownNow()** ngừng nhận task mới, yêu cầu interrupt worker đang chạy và loại task đang chờ khỏi hàng đợi.
- **awaitTermination()** chờ executor thực sự kết thúc; đây là bước xác nhận task execution đã dừng.
- Chờ có deadline để parent không bị giữ vô hạn bởi child không hợp tác.
- Nếu hết deadline mà executor chưa terminated, owner ghi nhận cleanup chưa hoàn tất thay vì báo thành công.
- Nếu thread parent bị interrupt trong lúc cleanup, code hoàn tất best-effort wait rồi khôi phục trạng thái interrupt.

Task bị hủy trước khi bắt đầu sẽ không chạy phần thân task và do đó không chạy finally của task. Vì vậy, không cấp phát resource trước khi submit rồi trông chờ finally của child giải phóng. Resource được tạo trước khi submit thuộc ownership của parent và parent phải tự đóng nếu task chưa bao giờ chạy.

### 6.1. Parent sử dụng task group

~~~java
Dashboard loadDashboard(String userId)
        throws InterruptedException, java.util.concurrent.ExecutionException {

    try (OwnedChildTasks children = new OwnedChildTasks()) {
        Future<Profile> profile =
            children.submit(() -> loadProfile(userId));

        Future<List<Order>> orders =
            children.submit(() -> loadOrders(userId));

        return new Dashboard(profile.get(), orders.get());
    }
}
~~~

Khi cả hai child hoàn tất, đóng group sẽ kết thúc executor. Nếu một child thất bại, parent bị interrupt hoặc method kết thúc sớm, khối close yêu cầu hủy các child còn lại và chờ executor terminated.

Ví dụ này minh họa ownership theo scope. Trong ứng dụng thực tế, cần định nghĩa rõ hành vi khi close timeout: ghi metric, log child còn sống, báo lỗi shutdown và xử lý tài nguyên còn giữ theo chính sách của service.

## 7. Executor dùng chung: chỉ hủy child thuộc parent

Không phải parent nào cũng sở hữu một executor riêng. Nhiều service dùng chung pool cho request, scheduler hoặc background work.

Nếu executor là tài nguyên dùng chung:

- Parent không được gọi **shutdown()** hoặc **shutdownNow()** trên toàn pool.
- Parent chỉ hủy các child mà nó đã submit và đang sở hữu.
- Mỗi child cần handle, cancellation signal và một cơ chế xác nhận cleanup.
- Owner của executor chịu trách nhiệm shutdown pool khi component chứa pool kết thúc.

Có một race cần xử lý: child có thể đã nằm trong queue nhưng chưa bắt đầu khi parent hủy. Nếu chỉ dùng CountDownLatch trong finally của task, latch sẽ không được giảm khi task chưa từng chạy. Ngược lại, nếu owner tự giảm latch mà không phân biệt trạng thái queued/running, có thể báo cleanup xong trong khi task vừa bắt đầu.

Một task group dùng shared executor cần một state machine hoặc abstraction đã kiểm chứng để phân biệt tối thiểu:

| Trạng thái | Ai xác nhận hoàn tất? |
|---|---|
| QUEUED, chưa bắt đầu | Owner xác nhận task đã bị loại khỏi kế hoạch chạy |
| RUNNING | Task xác nhận trong finally sau cleanup |
| FINISHED | Đã có completion acknowledgement |
| CANCELLED_BEFORE_START | Owner xác nhận task sẽ không chạy |

Chuyển trạng thái từ QUEUED sang RUNNING và từ QUEUED sang CANCELLED_BEFORE_START phải nguyên tử để không có hai bên cùng nhận ownership cleanup. Không tự viết cơ chế đếm đơn giản nếu chưa xử lý race giữa submit, start, cancel và dequeue.

## 8. Structured concurrency và vòng đời theo lexical scope

Structured concurrency tổ chức các child task thành một scope có thời điểm bắt đầu và kết thúc rõ ràng. Parent tạo child trong scope, join kết quả, hủy child không còn cần và chỉ rời scope sau khi child kết thúc.

Mô hình này phù hợp với quan hệ cha-con hơn việc tạo task rời rạc rồi bỏ handle. Các API StructuredTaskScope trong Java đã trải qua nhiều phiên bản preview và có thay đổi theo JDK; kiểm tra tài liệu đúng vendor/version trước khi dùng vì tên phương thức, policy và cách mở scope có thể khác giữa các preview.

Các đặc tính nên có ở một structured task scope:

- Child được đăng ký với scope trước khi bắt đầu.
- Parent có thể chờ tất cả child hoặc áp dụng policy khi một child thành công/thất bại.
- Khi scope shutdown, child chưa hoàn tất nhận yêu cầu cancellation.
- Scope close chờ child kết thúc theo contract của API.
- Child không thể tiếp tục tạo công việc mới sau khi scope đã đóng.

Nếu API structured concurrency phù hợp với JDK và framework đang dùng, ưu tiên nó cho workflow có quan hệ cha-con rõ ràng. Nếu dùng executor thủ công, xây dựng task group với ownership, cancellation và join semantics tương đương.

## 9. CompletableFuture không tự tạo cancellation tree

**CompletableFuture** thuận tiện để ghép các bước bất đồng bộ, nhưng cancellation không tự động lan truyền theo toàn bộ đồ thị phụ thuộc.

Một số điểm cần nhớ:

- **cancel()** hoàn tất CompletableFuture theo trạng thái cancellation.
- Các stage phụ thuộc có thể hoàn tất exceptional tùy quan hệ và thời điểm.
- Việc cancel một CompletableFuture không bảo đảm computation nền đã bị interrupt.
- Nếu computation chạy bằng ExecutorService và cần interrupt, giữ Future/handle của executor tương ứng.
- Nếu một stage tạo resource, stage đó vẫn phải tự cleanup trong finally/try-with-resources.

Ví dụ:

~~~java
CompletableFuture<Result> result =
    CompletableFuture.supplyAsync(this::blockingOperation, executor);
~~~

Giữ mỗi CompletableFuture rồi gọi cancel có thể làm graph biểu diễn cancellation, nhưng không nên mặc định rằng thread thực thi **blockingOperation** đã dừng. Nếu cần dừng thực sự, thiết kế API để giữ task handle, truyền cancellation token hoặc dùng structured scope có lifecycle rõ.

### 9.1. Truyền cancellation qua stage

Mỗi stage cần biết khi nào không còn cần kết quả. Có thể dùng một cancellation token chung hoặc một task group quản lý tất cả handle. Khi parent bị hủy:

1. Đánh dấu token cancelled.
2. Hủy các task handle thuộc group.
3. Không schedule stage mới.
4. Chờ các stage đang chạy thoát và cleanup.
5. Ghi nhận stage không hợp tác trước deadline.

Không tạo một CompletableFuture mới bên trong callback rồi bỏ reference. Nếu callback tạo child task, handle của child phải được đưa vào ownership group hoặc chuyển giao cho owner khác.

## 10. Cancellation token cho thư viện không hỗ trợ interrupt đầy đủ

Một số thư viện hoặc native operation không phản hồi interrupt đúng như mong đợi. Cancellation token cho phép task kiểm tra trạng thái ở các checkpoint do ứng dụng kiểm soát.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void cancel() {
        cancelled.set(true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() throws InterruptedException {
        if (cancelled.get() || Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Cancellation requested");
        }
    }
}
~~~

Token nên thuộc task group hoặc request scope. Parent đặt token trước khi cancel child. Child kiểm tra token trước khi bắt đầu bước mới và sau khi trở về từ lời gọi có thể kéo dài.

Token không tự ngắt một lời gọi native đang block. Với I/O, vẫn cần connect timeout, read timeout, query timeout, deadline hoặc API đóng channel/socket để giải phóng thao tác nếu contract hỗ trợ.

## 11. Cleanup tài nguyên trong child

Mỗi child phải đóng tài nguyên mà nó mở, kể cả khi bị interrupt hoặc ném exception.

~~~java
Result processFile(Path path) throws IOException {
    try (var input = Files.newInputStream(path)) {
        return parse(input);
    }
}
~~~

Với nhiều tài nguyên, dùng try-with-resources để đảm bảo đóng theo thứ tự ngược lại khi thoát scope. Nếu cần cleanup không ném lỗi, ghi nhận lỗi cleanup thay vì âm thầm bỏ qua.

Các resource thường cần cleanup:

- File descriptor, InputStream, OutputStream và channel.
- Socket, HTTP response body và connection lease.
- Database connection, statement và result set.
- Direct buffer hoặc native memory có API giải phóng tường minh.
- Temporary file, lock lease và permit.
- Callback, listener hoặc registration với event loop.

Không giữ resource trước khi child bắt đầu nếu child có thể bị cancel trong queue. Mở resource bên trong task giúp ownership gắn với thời gian thực thi. Nếu resource được cấp trước khi submit, parent phải giữ ownership và có nhánh cleanup cho trường hợp task không chạy.

### 11.1. Không giải phóng resource khi child vẫn còn dùng

Parent không nên đóng connection, buffer hoặc file handle của child chỉ vì đã gửi cancellation, trừ khi API quy định rõ thao tác đó là cách hủy an toàn.

Nếu parent đóng resource trong khi child vẫn đang dùng, có thể gây lỗi dữ liệu, race hoặc trạng thái không nhất quán. Thứ tự đúng thường là:

1. Yêu cầu child dừng.
2. Child rời khỏi thao tác đang sử dụng resource.
3. Child cleanup trong finally.
4. Child xác nhận hoàn tất.
5. Parent tiếp tục đóng resource mà parent sở hữu hoặc kết thúc scope.

Một số API có cơ chế close để hủy I/O đang block; chỉ dùng khi contract quy định việc đó an toàn và owner phối hợp đúng.

## 12. Deadline và thời gian chờ cleanup

Cancellation phải có giới hạn thời gian. Nếu parent chờ child vô hạn, một task không hợp tác có thể làm request hoặc service shutdown bị treo.

Phân biệt các ngân sách:

| Ngân sách | Mục đích |
|---|---|
| Request deadline | Giới hạn toàn bộ thời gian xử lý nghiệp vụ |
| Child operation timeout | Giới hạn một lời gọi I/O hoặc tính toán |
| Cancellation grace period | Thời gian cho child nhận cancellation và cleanup |
| Service shutdown deadline | Tổng thời gian service được phép kết thúc |

Không dùng một timeout mới đầy đủ cho từng child nếu chúng cùng thuộc một deadline tổng. Tính thời gian còn lại từ deadline monotonic bằng **System.nanoTime()** rồi truyền xuống các bước.

Khi grace period hết:

- Ghi nhận child chưa kết thúc và resource owner liên quan.
- Không tuyên bố cleanup hoàn tất.
- Bảo vệ hệ thống khỏi tiếp tục nhận thêm công việc vào scope đã lỗi.
- Dùng timeout ở database, HTTP client, socket và native operation để giảm khả năng child bị kẹt.
- Theo chính sách service, báo lỗi shutdown hoặc chuyển sang trạng thái cần can thiệp.

Không dùng **Thread.stop()** để cưỡng bức dừng. Nó có thể dừng thread giữa critical section và để shared state hoặc resource ở trạng thái hỏng.

## 13. Cancellation phải idempotent và xử lý race

Cancellation có thể đến từ nhiều nguồn: client disconnect, timeout, sibling failure, operator shutdown hoặc parent cancellation. Nhiều nguồn có thể yêu cầu hủy cùng lúc.

Thiết kế cancellation nên:

- Idempotent: gọi nhiều lần không giải phóng resource hai lần.
- Có một trạng thái terminal rõ ràng.
- Không tạo child mới sau khi scope chuyển sang closing/cancelled.
- Ghi nhận nguyên nhân cancellation đầu tiên hoặc tập nguyên nhân theo policy.
- Không để cleanup của một child làm mất thông tin lỗi gốc của child khác.
- Phân biệt cancellation với task failure và timeout.

Một state machine khái niệm:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> CANCELLING: Parent cancel / deadline / sibling failure
    ACTIVE --> CLOSING: Parent finishes
    CLOSING --> CANCELLING: Child còn chạy và không còn cần
    CANCELLING --> WAITING_CLEANUP: Gửi cancellation tới children
    WAITING_CLEANUP --> TERMINATED: Tất cả child đã cleanup
    WAITING_CLEANUP --> CLEANUP_TIMEOUT: Hết grace period
    CLEANUP_TIMEOUT --> TERMINATED: Child kết thúc muộn và được ghi nhận
    TERMINATED --> [*]
~~~

State machine giúp tránh hai lỗi: nhận thêm child sau khi đóng scope và báo terminated trước khi cleanup thực sự xong.

## 14. Child thất bại và sibling cancellation

Một workflow có thể có nhiều child độc lập. Nếu một child thất bại, policy của parent cần xác định có tiếp tục các child còn lại hay không.

Các policy thường gặp:

- **Fail-fast:** một child lỗi làm parent yêu cầu hủy sibling.
- **Collect-all:** chờ tất cả child và thu thập toàn bộ kết quả/lỗi.
- **Best-effort:** một số child có thể thất bại mà workflow vẫn thành công với kết quả một phần.
- **Quorum/threshold:** chỉ cần đủ số child thành công; hủy phần còn lại khi đạt điều kiện.
- **Deadline-based:** tất cả child phải hoàn tất trước deadline; phần còn lại bị hủy.

Chọn policy theo semantics nghiệp vụ. Ví dụ, trang dashboard có thể chấp nhận thiếu một widget; chuyển tiền giữa hai tài khoản không thể tùy tiện coi một nửa thao tác thành công là kết quả hoàn chỉnh.

Khi nhiều child lỗi, giữ lỗi gốc và thêm lỗi cleanup dưới dạng suppressed/secondary diagnostic. Không để exception từ close che mất nguyên nhân khiến workflow bị hủy.

## 15. Kiểm thử cancellation và cleanup

Test cancellation cần xác minh task thực sự thoát và resource được đóng, không chỉ xác minh Future báo cancelled.

Một test có thể dùng CountDownLatch hoặc barrier để điều khiển điểm bắt đầu và điểm cleanup:

~~~java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch cleaned = new CountDownLatch(1);

Future<?> child = executor.submit(() -> {
    started.countDown();
    try {
        blockingOrWaitForCancellation();
    } finally {
        closeOwnedResource();
        cleaned.countDown();
    }
});

started.await();
child.cancel(true);

if (!cleaned.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("Child cleanup did not complete");
}
~~~

Đây là phác thảo test; hàm blocking và resource cần được thay bằng fixture có thể kiểm soát. Nếu task có thể bị cancel trước khi bắt đầu, test riêng nhánh queued cancellation vì finally của task sẽ không chạy.

Các trường hợp nên kiểm thử:

- Parent bị interrupt trong khi chờ Future.
- Child đang chạy và nhận interrupt.
- Child chưa bắt đầu khi bị cancel.
- Child bỏ qua interrupt và vượt grace period.
- Một child thất bại làm sibling bị hủy.
- Hai nguồn cancellation đến đồng thời.
- Cleanup của child ném exception.
- Child cố submit grandchild sau khi scope closing.
- I/O timeout xảy ra cùng lúc với cancellation.
- Service shutdown trong lúc parent đang chờ child.

Tránh dùng sleep cố định để đồng bộ test vì kết quả phụ thuộc timing của máy. Dùng latch, barrier, fake clock hoặc test hook có kiểm soát.

## 16. Quan sát cancellation và ownership trong production

Cần metric để biết task đã nhận cancellation, đã kết thúc và đã cleanup hay chưa.

| Metric | Ý nghĩa |
|---|---|
| child_tasks_started_total | Tổng child task bắt đầu |
| child_tasks_completed_total | Tổng child task hoàn tất bình thường |
| child_cancel_requested_total | Số yêu cầu cancellation |
| child_cancel_acknowledged_total | Số child xác nhận dừng |
| child_cleanup_duration | Thời gian cleanup sau cancellation |
| child_cleanup_timeout_total | Số child không kết thúc trong grace period |
| orphan_task_count | Task không còn owner/scope hợp lệ |
| parent_scope_duration | Thời gian sống của scope cha |
| child_task_age | Tuổi của child chưa kết thúc |
| resources_released_total | Resource được giải phóng theo loại |

Dùng label bounded như service, component, operation và cancellation reason. Không dùng task ID hoặc request ID làm metric label có cardinality không giới hạn; dùng trace/log có sampling để truy vết một task cụ thể.

Log nên ghi parent scope ID, child operation, cancellation reason, thời điểm yêu cầu, thời điểm child acknowledge và thời điểm cleanup hoàn tất. ID scope có thể xuất hiện trong log/trace nhưng cần tránh ghi dữ liệu cá nhân.

### 16.1. Phát hiện orphan task

Một task có thể trở thành orphan khi:

- Parent đã kết thúc nhưng child vẫn chạy mà không có owner mới.
- Future/handle bị bỏ mất trước khi có thể cancel.
- Callback tạo task mới sau khi scope đã đóng.
- Task retry vô hạn sau khi request gốc timeout.
- Component shutdown nhưng task vẫn giữ resource hoặc classloader.

Theo dõi task age, parent scope state và completion rate. Một số child chạy lâu có thể hợp lệ; cần so sánh với deadline và loại operation thay vì chỉ đặt ngưỡng tuổi chung.

## 17. Những sai lầm thường gặp

- **Gọi cancel rồi coi task đã dừng:** cancellation chỉ là yêu cầu; task có thể còn cleanup.
- **Dùng Future.isDone() làm bằng chứng resource đã đóng:** trạng thái Future không phải xác nhận cleanup.
- **Gọi Future.get() sau cancel để chờ finally:** get thường ném CancellationException ngay.
- **Giả định interrupt luôn dừng được I/O:** library/native operation có thể không phản hồi như mong đợi.
- **Nuốt InterruptedException:** task tiếp tục chạy dù owner đã yêu cầu dừng.
- **Hủy shared executor từ một request:** ảnh hưởng task của component khác.
- **Bỏ handle của child:** parent không thể hủy hoặc quan sát child.
- **Tạo child sau khi parent đóng scope:** tạo orphan task mới.
- **Chờ vô hạn khi shutdown:** một child không hợp tác có thể giữ tiến trình sống mãi.
- **Đặt resource trước submit rồi chỉ cleanup trong child finally:** task chưa chạy sẽ không vào finally.
- **Đóng resource của child ngay khi gửi cancellation:** child có thể vẫn đang sử dụng resource.
- **Chỉ test cancellation của task đang chạy:** bỏ sót race khi task còn nằm trong queue.
- **Cho rằng CompletableFuture.cancel() luôn interrupt computation:** cancellation của stage không bảo đảm dừng thread nền.
- **Dùng Thread.stop():** có thể phá vỡ invariant và trạng thái dùng chung.

## 18. Checklist thiết kế parent-child cancellation

- [ ] Mỗi child có owner và handle rõ ràng.
- [ ] Parent truyền deadline và cancellation signal cho child.
- [ ] Không tạo child mới sau khi scope chuyển sang closing/cancelled.
- [ ] Task kiểm tra interruption tại checkpoint an toàn.
- [ ] InterruptedException được truyền lên hoặc khôi phục interrupt status.
- [ ] Future cancellation được phân biệt với task termination và resource cleanup.
- [ ] Parent chỉ shutdown executor mà mình sở hữu.
- [ ] Shared executor chỉ bị hủy các child thuộc parent hiện tại.
- [ ] Child mở resource bên trong task và cleanup trong finally/try-with-resources.
- [ ] Task chưa bắt đầu có đường xử lý cancellation riêng.
- [ ] Parent chờ cleanup bằng join/termination acknowledgement có deadline.
- [ ] Grace timeout được ghi nhận; không báo cleanup hoàn tất khi child còn chạy.
- [ ] Cancellation idempotent và xử lý được nhiều nguồn yêu cầu đồng thời.
- [ ] Có test cho running, queued, failed, interrupted và non-cooperative child.
- [ ] Có metric cho cancel requested, acknowledged, cleanup duration và orphan task.

## 19. Nguyên tắc áp dụng

- Tác vụ tạo child phải quản lý vòng đời của nhóm child hoặc chuyển ownership rõ ràng.
- Cancellation là yêu cầu hợp tác; interrupt không phải lệnh kill.
- **Future.cancel(true)** không chứng minh task đã chạy xong finally.
- Muốn chờ cleanup, dùng executor termination, structured task scope hoặc completion acknowledgement gắn với trạng thái thực thi thực tế.
- Không shutdown executor dùng chung từ một parent request.
- Child tự đóng resource mà nó mở; parent chờ child kết thúc trước khi đóng scope.
- Task chưa bắt đầu không chạy finally, nên parent phải xử lý resource đã cấp phát trước submit.
- **CompletableFuture** không tự tạo cancellation tree và không bảo đảm interrupt computation nền.
- Dùng deadline, timeout và grace period để tránh chờ vô hạn.
- Quan sát task age, cancellation acknowledgement, cleanup duration và orphan task.

Một workflow bất đồng bộ chỉ kết thúc an toàn khi các child đã hoàn tất hoặc đã được xác nhận dừng, tài nguyên thuộc child đã được cleanup và ownership không còn bị bỏ ngỏ. Quản lý cancellation theo scope giúp tránh orphan task, giảm tiêu thụ tài nguyên sau timeout và làm cho shutdown của ứng dụng runtime có thể dự đoán hơn.
