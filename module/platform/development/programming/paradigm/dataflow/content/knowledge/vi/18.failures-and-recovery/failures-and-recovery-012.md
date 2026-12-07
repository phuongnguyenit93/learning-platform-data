# Hủy tác vụ, đóng tài nguyên và kết thúc có kiểm soát

Một dataflow đang chạy thường có nhiều operator, worker, queue, timer và kết nối bên ngoài. Khi người vận hành dừng job, khi một nhánh lỗi hoặc khi ứng dụng chuẩn bị shutdown, hệ thống cần kết thúc các hoạt động này theo một trình tự có kiểm soát. Nếu chỉ dừng executor hoặc đóng socket ngay lập tức, event đang xử lý có thể bị mất, transaction có thể ở trạng thái dở dang và tài nguyên có thể bị rò rỉ.

**Hủy tác vụ (cancellation)** là yêu cầu một công việc ngừng thực hiện. **Đóng tài nguyên (resource cleanup)** giải phóng những thứ công việc đã mở hoặc sở hữu. **Kết thúc có kiểm soát (graceful shutdown)** phối hợp hai việc đó cùng drain dữ liệu đang xử lý, flush kết quả, lưu checkpoint và dừng worker trước một deadline. Ba khái niệm liên quan nhưng không đồng nghĩa: một task đã nhận yêu cầu hủy chưa chắc đã dừng, và task đã dừng chưa có nghĩa tài nguyên của nó đã được đóng.

Bài thuộc chương **Lỗi và khôi phục** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào vòng đời task, lan truyền cancellation trong graph, graceful drain, deadline, interruption, CompletableFuture, ExecutorService, Reactive Streams, thứ tự đóng tài nguyên và phục hồi khi shutdown bị gián đoạn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt completion, failure và cancellation trong vòng đời một task.
2. Thiết kế chính sách cancellation cho toàn graph, một nhánh hoặc một task riêng lẻ.
3. Giải thích vì sao cancellation thường mang tính hợp tác (cooperative).
4. Phân biệt Future.cancel và CompletableFuture.cancel với việc worker thực sự dừng.
5. Dùng interruption và cancellation token để yêu cầu task dừng an toàn.
6. Thiết kế quy trình graceful shutdown gồm stop intake, drain, flush, checkpoint và cleanup.
7. Đóng tài nguyên theo thứ tự phụ thuộc và xử lý lỗi khi đóng nhiều tài nguyên.
8. Hiểu semantics cancel của Reactive Streams và cách Reactor giải phóng tài nguyên bất đồng bộ.
9. Thiết lập deadline, force shutdown và chính sách cho task không phản hồi.
10. Kiểm thử cancellation, cleanup, shutdown lặp lại và lỗi trong lúc đóng.

## 2. Completion, failure và cancellation

Ba kết quả kết thúc cơ bản cần được phân biệt:

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Completed** | Task thực hiện xong theo hợp đồng | Đã xử lý hết batch và commit output |
| **Failed** | Task không thể hoàn tất do lỗi | Kết nối database lỗi không thể retry |
| **Cancelled** | Có yêu cầu dừng task trước khi hoàn tất | Người vận hành dừng job hoặc nhánh không còn cần output |

Cancellation là một yêu cầu điều khiển vòng đời. Nó không tự chứng minh task đã ngừng, transaction đã rollback hay output đã được flush. Một task có thể nhận yêu cầu hủy nhưng đang ở trong lời gọi I/O không hỗ trợ interruption; một task khác có thể hoàn tất đúng lúc yêu cầu hủy được gửi.

### 2.1. Cancel không phải failure

Một người dùng hủy một truy vấn không nhất thiết là lỗi hệ thống. Một nhánh không còn subscriber có thể được hủy bình thường. Ngược lại, task bị lỗi do invariant vi phạm cần được báo là failure để supervisor quyết định retry hoặc fail graph.

Nếu gộp cancellation vào failure, hệ thống có thể retry những công việc người dùng đã chủ động dừng. Nếu gộp failure vào cancellation, lỗi thật có thể bị che khuất.

### 2.2. Cancel request và cancellation completion

Nên phân biệt ít nhất hai mốc:

- **Cancellation requested:** token, Future hoặc Subscription đã nhận tín hiệu hủy.
- **Cancellation completed:** worker đã dừng, cleanup đã chạy và không còn công việc sở hữu tài nguyên đó.

API trả về ngay sau khi gửi yêu cầu hủy thường chỉ xác nhận mốc đầu. Muốn shutdown an toàn, coordinator phải chờ mốc thứ hai hoặc hết deadline.

## 3. Phạm vi cancellation trong dataflow graph

Cancellation có thể áp dụng ở nhiều phạm vi:

- Một task hoặc một request.
- Một operator hoặc partition.
- Một nhánh sau fan-out.
- Toàn bộ graph/job.
- Một generation của graph khi triển khai phiên bản mới.

~~~mermaid
flowchart TD
    C["Cancellation request"] --> P["Graph coordinator"]
    P --> S["Stop source intake"]
    P --> A["Cancel branch A"]
    P --> B["Drain branch B"]
    P --> D["Cancel branch C"]
    A --> R["Release owned resources"]
    B --> F["Flush and finish in-flight work"]
    D --> R
    F --> R
    R --> X["Graph stopped"]
~~~

### 3.1. Lan truyền theo quan hệ phụ thuộc

Khi một task cha bị hủy, các task con chỉ nên bị hủy nếu chúng thuộc cùng cancellation scope hoặc không còn consumer nào cần kết quả. Ví dụ, một source có thể cấp dữ liệu cho hai nhánh độc lập; hủy nhánh A không nên tự động dừng source nếu nhánh B vẫn cần dữ liệu.

Khi toàn graph shutdown, coordinator thường dừng nguồn trước để không tạo thêm công việc, sau đó drain hoặc hủy các operator phía sau theo policy. Khi một nhánh lỗi, graph có thể:
- **Fail-fast:** hủy các nhánh còn lại.
- **Isolate branch:** đánh dấu nhánh lỗi và tiếp tục phần độc lập.
- **Fallback:** chuyển sang nguồn hoặc kết quả dự phòng.
- **Retry scope:** khôi phục một partition/epoch thay vì dừng toàn job.

### 3.2. Cancellation phải có chủ sở hữu

Mỗi task cần biết ai có quyền yêu cầu hủy và ai chịu trách nhiệm chờ task dừng. Tránh để nhiều thành phần cùng đóng một tài nguyên hoặc cùng thay đổi trạng thái lifecycle mà không có quy tắc idempotent.

Một cancellation scope có thể sở hữu các child task, timer, subscription và resource. Khi scope bị hủy, nó phát tín hiệu tới child; mỗi child tự dừng an toàn và giải phóng tài nguyên mình sở hữu.

## 4. Quy trình graceful shutdown

Một quy trình shutdown thường có các giai đoạn:

1. **Stop intake:** từ chối event mới hoặc dừng poll từ source.
2. **Drain:** cho các event đã nhận đi hết pipeline trong thời gian cho phép.
3. **Flush:** ghi buffer, batch và output đang chờ.
4. **Checkpoint/commit:** lưu state và offset theo semantics của runtime.
5. **Stop workers:** đợi task đang chạy hoàn tất.
6. **Close resources:** đóng sink, client, connection, scheduler và executor.
7. **Report:** ghi nhận trạng thái kết thúc, số event đã xử lý và phần việc còn lại.

~~~mermaid
stateDiagram-v2
    [*] --> RUNNING
    RUNNING --> STOPPING_INTAKE: shutdown requested
    STOPPING_INTAKE --> DRAINING: source paused
    DRAINING --> FLUSHING: in-flight work completed
    FLUSHING --> CHECKPOINTING: output flushed
    CHECKPOINTING --> CLOSING: checkpoint committed
    CLOSING --> STOPPED: workers and resources closed
    DRAINING --> FORCING: deadline exceeded
    FLUSHING --> FORCING: deadline exceeded
    CHECKPOINTING --> FORCING: deadline exceeded
    FORCING --> STOPPED: forced stop completed
~~~

Không phải ứng dụng nào cũng có checkpoint. Với một batch đơn giản, flush output và commit transaction có thể là bước cuối. Với stream processor có state bền vững, checkpoint và offset commit phải tuân theo giao thức của engine.

### 4.1. Drain khác với cancel ngay lập tức

- **Drain:** không nhận thêm việc mới nhưng cho việc đã nhận hoàn thành.
- **Cancel:** yêu cầu task đang chạy dừng sớm.
- **Force stop:** can thiệp khi task không dừng trước deadline.

Graceful shutdown ưu tiên drain trong khoảng thời gian hữu hạn. Nếu hết deadline, coordinator chuyển sang cancellation/force stop theo policy đã định nghĩa.

### 4.2. Deadline phải bao gồm cả cleanup

Nếu deadline tổng là 30 giây, không nên dành cả 30 giây cho drain rồi mới bắt đầu đóng tài nguyên. Hãy chia ngân sách:
- Drain và flush.
- Checkpoint/commit.
- Stop worker.
- Close resource.
- Dự phòng cho logging và xác nhận.

Mỗi giai đoạn nên có timeout riêng nhưng phải nằm trong deadline tổng. Nếu một giai đoạn hết thời gian, coordinator cần quyết định tiếp tục với mức đảm bảo thấp hơn hay fail shutdown.

## 5. Cancellation hợp tác và interruption trong Java

Java không thể an toàn cưỡng bức dừng một thread bất kỳ tại một dòng lệnh tùy ý. Cách thông dụng là task kiểm tra tín hiệu cancellation tại các điểm an toàn và kết thúc bằng cleanup.

### 5.1. Interruption

Một thread khác có thể gọi interrupt để yêu cầu worker dừng. Các thao tác blocking như sleep hoặc một số thao tác queue sẽ ném InterruptedException. Khi bắt ngoại lệ này:
- Dừng công việc hiện tại nếu không thể tiếp tục an toàn.
- Chạy cleanup trong finally hoặc try-with-resources.
- Nếu không truyền InterruptedException lên caller, khôi phục cờ interrupt bằng Thread.currentThread().interrupt().
- Không bắt rồi bỏ qua interruption và tiếp tục vòng lặp vô hạn.

Interruption là tín hiệu hợp tác. Một task chạy CPU-bound phải chủ động kiểm tra Thread.currentThread().isInterrupted(); một thư viện I/O có thể có semantics cancellation riêng.

### 5.2. Cancellation token

Cancellation token hữu ích khi nhiều operator cần quan sát cùng một yêu cầu hủy mà không phụ thuộc trực tiếp vào thread interrupt. Token thường có trạng thái cancelled, có thể kèm deadline và callback khi hủy.

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Task cancelled");
        }
    }
}
~~~

Task có thể kiểm tra token trước mỗi batch, trước side effect và sau một lời gọi có thể kéo dài. Token không tự interrupt thread; coordinator cần kết hợp token với Future.cancel(true) hoặc cơ chế hủy của client I/O.

## 6. Future và CompletableFuture: hủy kết quả không luôn dừng computation

Với Future, cancel(true) yêu cầu hủy task và có thể interrupt thread thực thi nếu implementation hỗ trợ. Task vẫn phải phản ứng với interruption.

Với CompletableFuture, phương thức cancel(boolean mayInterruptIfRunning) thay đổi trạng thái của future thành cancelled. Tham số mayInterruptIfRunning không được dùng để điều khiển computation đang chạy; do đó không thể dựa vào CompletableFuture.cancel(true) để bảo đảm supplier nền bị interrupt.

Ví dụ:

~~~java
CompletableFuture<String> result =
    CompletableFuture.supplyAsync(() -> {
        doLongRunningWork();
        return "done";
    });

result.cancel(true);
~~~

Future có thể chuyển sang trạng thái cancelled, nhưng do đó không thể kết luận doLongRunningWork đã dừng. Nếu cần interrupt thật, cần giữ handle Future từ ExecutorService hoặc tự quản lý task bằng FutureTask.

### 6.1. Completion stage và cancellation propagation

CompletableFuture tạo chuỗi dependent stage. Khi một stage bị hủy hoặc hoàn tất exceptional, stage phụ thuộc có thể quan sát lỗi qua CompletionException hoặc CancellationException tùy quan hệ và cách compose. Điều đó không đồng nghĩa mọi task độc lập trong graph đã được dừng.

Với graph nhiều nhánh, coordinator nên lưu handle của từng task, xác định cancellation scope và chờ từng task kết thúc. Không nên giả định hủy một future tổng hợp sẽ tự dừng mọi computation nền.

## 7. Java 17: quản lý task, deadline và tài nguyên bằng coordinator

Ví dụ sau minh họa một runtime nhỏ trong một JVM. Nó:
- Từ chối task mới khi bắt đầu shutdown.
- Cho task đang chạy một khoảng thời gian để drain.
- Sau deadline, phát cancellation token, cancel FutureTask và gọi shutdownNow.
- Chỉ đóng resource sau khi worker đã dừng.
- Đóng resource theo thứ tự ngược với thứ tự đăng ký.

~~~java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Set;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.FutureTask;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class DataflowRuntime implements AutoCloseable {
    @FunctionalInterface
    public interface Work<T> {
        T run(CancellationToken token) throws Exception;
    }

    private final ExecutorService executor =
        Executors.newFixedThreadPool(4);
    private final Set<FutureTask<?>> tasks =
        ConcurrentHashMap.newKeySet();
    private final Deque<AutoCloseable> resources =
        new ArrayDeque<>();
    private final AtomicBoolean accepting = new AtomicBoolean(true);
    private final CancellationToken shutdownToken =
        new CancellationToken();
    private boolean closed;

    public synchronized void registerResource(AutoCloseable resource) {
        if (!accepting.get()) {
            throw new IllegalStateException("Runtime is stopping");
        }
        resources.push(resource);
    }

    public <T> CompletableFuture<T> submit(Work<T> work) {
        if (!accepting.get()) {
            throw new RejectedExecutionException("Runtime is stopping");
        }

        CompletableFuture<T> result = new CompletableFuture<>();

        FutureTask<T> task = new FutureTask<>(() ->
            work.run(shutdownToken)
        ) {
            @Override
            protected void done() {
                tasks.remove(this);
                try {
                    result.complete(get());
                } catch (CancellationException ex) {
                    result.cancel(false);
                } catch (ExecutionException ex) {
                    result.completeExceptionally(ex.getCause());
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    result.completeExceptionally(ex);
                }
            }
        };

        tasks.add(task);
        result.whenComplete((value, error) -> {
            if (result.isCancelled()) {
                task.cancel(true);
            }
        });

        try {
            executor.execute(task);
        } catch (RejectedExecutionException ex) {
            tasks.remove(task);
            result.completeExceptionally(ex);
        }

        return result;
    }

    @Override
    public synchronized void close() throws Exception {
        if (closed) {
            return;
        }

        accepting.set(false);
        executor.shutdown();

        boolean interrupted = false;
        boolean terminated = false;

        try {
            terminated = executor.awaitTermination(10, TimeUnit.SECONDS);
        } catch (InterruptedException ex) {
            interrupted = true;
        }

        if (!terminated) {
            shutdownToken.cancel();
            for (Future<?> task : tasks) {
                task.cancel(true);
            }
            executor.shutdownNow();

            try {
                terminated = executor.awaitTermination(5, TimeUnit.SECONDS);
            } catch (InterruptedException ex) {
                interrupted = true;
            }
        }

        if (!terminated) {
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
            throw new IllegalStateException(
                "Workers did not stop; dependent resources remain open"
            );
        }

        Exception closeFailure = closeResources();

        if (interrupted) {
            Thread.currentThread().interrupt();
            InterruptedException ex =
                new InterruptedException("Shutdown was interrupted");
            if (closeFailure != null) {
                ex.addSuppressed(closeFailure);
            }
            throw ex;
        }

        if (closeFailure != null) {
            throw closeFailure;
        }

        closed = true;
    }

    private Exception closeResources() {
        Exception failure = null;

        while (!resources.isEmpty()) {
            AutoCloseable resource = resources.pop();
            try {
                resource.close();
            } catch (Exception ex) {
                if (failure == null) {
                    failure = ex;
                } else {
                    failure.addSuppressed(ex);
                }
            }
        }
        return failure;
    }
}
~~~

Cách dùng minh họa:

~~~java
try (DataflowRuntime runtime = new DataflowRuntime()) {
    runtime.registerResource(databaseClient);
    runtime.registerResource(messageProducer);

    CompletableFuture<Integer> task = runtime.submit(token -> {
        int processed = 0;

        while (hasNextBatch()) {
            token.throwIfCancelled();
            processNextBatch();
            processed++;
        }

        return processed;
    });

    System.out.println(task.join());
}
~~~

Trong ví dụ, producer được đăng ký sau database client nên được đóng trước. Task kiểm tra token giữa các batch để dừng tại điểm an toàn.

### 7.1. Giới hạn và lưu ý cho production

- Đây là coordinator minh họa trong một process, không thay thế checkpoint coordinator hoặc job manager phân tán.
- submit và close có thể chạy đồng thời; executor có thể từ chối task nếu shutdown thắng race. Caller phải xử lý exceptional completion.
- Nếu task không phản ứng với interruption, executor có thể không terminate. Ví dụ cố ý giữ resource mở trong trường hợp đó vì worker có thể vẫn đang sử dụng chúng.
- Cancellation token chỉ được phát khi drain hết thời gian; task trong giai đoạn drain vẫn có cơ hội hoàn tất.
- Trong hệ thống thực, cần cấu hình deadline, metric và policy retry/rollback phù hợp; không dùng các con số 10 và 5 giây như mặc định cho mọi ứng dụng.

## 8. Đóng tài nguyên đúng thứ tự

Tài nguyên thường có quan hệ phụ thuộc. Một consumer có thể phụ thuộc connection pool; một operator có thể phụ thuộc scheduler; sink có thể cần được flush trước khi producer client bị đóng.

Nguyên tắc phổ biến là đóng theo thứ tự ngược với thứ tự tạo hoặc acquire:
- Dừng component cấp dữ liệu trước.
- Drain operator đang dùng dữ liệu.
- Flush và commit sink.
- Đóng consumer/producer/client.
- Đóng connection pool, scheduler và executor cuối cùng.

### 8.1. try-with-resources

Java AutoCloseable và try-with-resources giúp gọi close tự động kể cả khi thân khối ném exception:

~~~java
try (var input = openInput();
     var output = openOutput()) {
    transfer(input, output);
}
~~~

Các resource được đóng theo thứ tự ngược với khai báo: output đóng trước input. Nếu thân khối đã ném lỗi và close cũng ném lỗi, Java giữ lỗi chính và gắn lỗi đóng tài nguyên dưới dạng suppressed exception.

### 8.2. Cleanup phải idempotent

Một tài nguyên có thể nhận nhiều yêu cầu đóng do shutdown hook, cancellation callback hoặc lỗi lặp lại. close nên an toàn khi được gọi nhiều lần, hoặc coordinator phải bảo đảm chỉ một owner thực hiện.

Không nên:
- Commit cùng một batch nhiều lần mà không có idempotency.
- Flush buffer sau khi client đã đóng.
- Hủy scheduler trước khi timer cleanup cần chạy.
- Đóng connection pool khi worker vẫn có thể dùng connection.
- Nuốt lỗi cleanup mà không ghi log hoặc báo trạng thái.

### 8.3. Đóng resource khi task lỗi

Dùng try-with-resources ngay trong phạm vi sở hữu resource để đảm bảo task lỗi hoặc bị interrupt vẫn đi qua cleanup:

~~~java
try (var transaction = database.beginTransaction()) {
    token.throwIfCancelled();
    writeRows(transaction);
    token.throwIfCancelled();
    transaction.commit();
}
~~~

Nếu cancellation xảy ra trước commit, transaction implementation cần rollback khi close hoặc caller cần gọi rollback tường minh. Không giả định mọi AutoCloseable đều tự rollback; phải theo hợp đồng của resource cụ thể.

## 9. Drain, checkpoint và commit khi shutdown

Với stream processing, shutdown có thể làm gián đoạn giữa lúc đã đọc source và lúc ghi sink. Để tránh mất hoặc nhân đôi dữ liệu, cần phối hợp:
- Source offset/acknowledgement.
- Operator state.
- Pending output.
- Sink transaction hoặc idempotency.
- Checkpoint epoch và trạng thái commit.

### 9.1. Trình tự an toàn

Một trình tự thường dùng:
1. Ngừng nhận record mới hoặc pause source.
2. Để các record đã nhận đi hết graph.
3. Flush sink và đợi commit.
4. Chụp checkpoint state cùng offset theo giao thức runtime.
5. Xác nhận checkpoint/commit thành công.
6. Đóng client và worker.

Thứ tự thực tế phụ thuộc engine. Một số runtime điều phối checkpoint barrier trong lúc job vẫn chạy; một số sink dùng two-phase commit để commit sau khi checkpoint hoàn tất. Cần tuân thủ protocol của framework thay vì tự đổi thứ tự.

### 9.2. Nếu hết deadline trước checkpoint

Không nên ghi offset đã đọc cao hơn phần output đã commit. Khi restart, hệ thống cần replay từ checkpoint/offset cuối cùng nhất quán. Sink phải idempotent hoặc tham gia transaction để record replay không tạo side effect trùng.

Nếu nghiệp vụ cho phép mất một phần dữ liệu, cần đánh dấu rõ phạm vi chưa commit và phát cảnh báo; không được báo shutdown hoàn tất như thể toàn bộ batch đã được xử lý.

## 10. Reactor và Reactive Streams: cancel là tín hiệu upstream

Trong Reactive Streams, Subscriber có thể gọi Subscription.cancel() để yêu cầu Publisher ngừng phát dữ liệu cho subscription đó. Cancel không phải tín hiệu terminal onComplete hoặc onError; subscriber không nên chờ một trong hai callback này như xác nhận rằng cancellation đã xong.

Với Reactor:
- Disposable.dispose() hủy subscription.
- doOnCancel chạy khi có cancellation.
- doFinally nhận SignalType.CANCEL khi chuỗi kết thúc do cancel, ngoài COMPLETE và ON_ERROR.
- usingWhen quản lý resource và cho phép cleanup bất đồng bộ khi complete, error hoặc cancel.

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;

record Event(long id) {}

final class RemoteSession {
    static RemoteSession open() {
        return new RemoteSession();
    }

    Flux<Event> events() {
        return Flux.interval(Duration.ofMillis(100))
            .map(Event::new);
    }

    Mono<Void> close() {
        return Mono.fromRunnable(() ->
            System.out.println("Remote session closed")
        );
    }
}

public class ReactorCancellationExample {
    public static void main(String[] args) throws InterruptedException {
        Flux<Event> events = Flux.usingWhen(
            Mono.fromSupplier(RemoteSession::open),
            RemoteSession::events,
            RemoteSession::close,
            (session, error) -> session.close(),
            RemoteSession::close
        ).doFinally(signal ->
            System.out.println("Pipeline ended: " + signal)
        );

        Disposable subscription =
            events.subscribe(event -> System.out.println(event.id()));

        Thread.sleep(500);
        subscription.dispose();
    }
}
~~~

### 10.1. Cleanup bất đồng bộ và thời điểm hoàn tất

usingWhen chọn cleanup publisher tương ứng với complete, error hoặc cancel. Cleanup có thể tiếp tục bất đồng bộ sau khi lệnh dispose được gọi. Vì vậy, nếu ứng dụng cần xác nhận resource đã đóng trước khi process exit, hãy điều phối lifecycle bằng publisher/Mono cleanup có thể await trong phạm vi shutdown; đừng coi lời gọi dispose đơn thuần là xác nhận cleanup đã hoàn tất.

Không nên gọi dispose từ mọi nhánh một cách tùy tiện nếu subscription được chia sẻ. Hủy một subscriber có thể ảnh hưởng source tùy semantics của operator và cách chia sẻ subscription. Hãy xác định ownership, ref-count hoặc lifecycle của shared publisher.

## 11. Deadline và force shutdown

Một graceful shutdown cần deadline tuyệt đối hoặc ngân sách thời gian còn lại. Khi hết deadline:
- Ngừng nhận công việc mới.
- Phát cancellation token.
- Gọi cancel/interrupt cho task còn chạy.
- Dừng scheduler và executor.
- Ghi nhận task không phản hồi.
- Không đóng resource mà worker còn có thể sử dụng nếu việc đó gây hỏng dữ liệu hoặc race.

~~~mermaid
flowchart TD
    R["Shutdown requested"] --> D["Stop intake and drain"]
    D --> Q{"All work completed<br/>before deadline?"}
    Q -->|"Yes"| F["Flush / checkpoint"]
    F --> C["Close resources"]
    C --> X["Stopped"]
    Q -->|"No"| T["Cancel token and interrupt"]
    T --> W{"Workers terminated?"}
    W -->|"Yes"| C
    W -->|"No"| A["Report stuck task / keep dependent resource safe"]
~~~

### 11.1. shutdown và shutdownNow

- ExecutorService.shutdown() từ chối task mới nhưng cho task đã submit tiếp tục.
- awaitTermination() chờ executor dừng trong khoảng thời gian chỉ định.
- shutdownNow() cố gắng interrupt task đang chạy và trả về task chưa bắt đầu; nó không bảo đảm task đang chạy đã dừng.

Task cần phản ứng với interruption. Nếu gọi shutdownNow rồi đóng ngay database pool trong khi worker vẫn dùng connection, có thể tạo lỗi thứ cấp và mất dữ liệu.

### 11.2. Process termination và shutdown hook

Shutdown hook có thể hỗ trợ bắt tín hiệu kết thúc process để gọi coordinator, nhưng hook không phải cơ chế bảo đảm tuyệt đối:
- Process có thể bị kill cưỡng bức.
- Thời gian hook có thể bị giới hạn bởi môi trường triển khai.
- Nhiều hook không có thứ tự xác định.
- Hook không nên chờ vô hạn hoặc bắt đầu một graph mới.

Ứng dụng nên có endpoint/lifecycle API để bắt đầu graceful shutdown trước khi nền tảng kết thúc process; hook chỉ là lớp bảo vệ cuối.

## 12. Failure trong lúc cleanup

Cleanup cũng có thể lỗi: flush sink thất bại, close socket ném exception, transaction rollback không thành công hoặc scheduler không terminate.

Cần giữ cả lỗi gốc lẫn lỗi cleanup:
- Nếu task lỗi trước, giữ lỗi task làm nguyên nhân chính.
- Ghi các lỗi close/rollback dưới dạng suppressed hoặc danh sách lỗi cleanup.
- Tiếp tục đóng các resource độc lập ngay cả khi một resource close thất bại.
- Không báo STOPPED_CLEAN nếu còn resource chưa đóng hoặc output chưa commit.
- Có thể phân loại trạng thái như STOPPED, STOPPED_WITH_ERRORS, FORCED hoặc FAILED_TO_TERMINATE.

Một coordinator nên tổng hợp lỗi thay vì dừng ngay ở lỗi close đầu tiên. Ví dụ Java ở trên giữ lỗi đầu tiên và gắn các lỗi sau bằng addSuppressed.

## 13. Quan sát lifecycle và cancellation

Nên có metric/log cho từng giai đoạn:

| Metric | Ý nghĩa |
| --- | --- |
| Active task count | Số task còn chạy |
| Cancellation requested count | Số task đã nhận yêu cầu hủy |
| Cancellation latency | Thời gian từ request tới khi task dừng |
| Interrupt-ignored count | Số task không dừng sau interruption/deadline |
| In-flight records | Số record đã nhận nhưng chưa xử lý xong |
| Drain duration | Thời gian drain |
| Flush/checkpoint duration | Thời gian flush và checkpoint |
| Resource close failures | Số lỗi khi đóng tài nguyên |
| Shutdown duration | Tổng thời gian shutdown |
| Forced shutdown count | Số lần phải force stop |

Log nên có jobId, operatorId, taskId, cancellationScope, shutdownReason, deadline, checkpointId và trạng thái cuối. Tránh log mỗi record khi shutdown; tập trung vào tiến độ và task còn mắc kẹt.

## 14. Kiểm thử cancellation và shutdown

Không nên chỉ kiểm thử trường hợp task hoàn tất bình thường. Cần kiểm thử các điểm race và lỗi cleanup.

| Kịch bản | Kết quả cần xác minh |
| --- | --- |
| Shutdown khi graph idle | Không nhận thêm event và đóng resource |
| Shutdown khi task đang xử lý | Task được drain trước deadline |
| Hết deadline | Token và interrupt được gửi |
| Task bỏ qua interrupt | Coordinator báo stuck task, không giả vờ đã dừng |
| Cancel một nhánh | Nhánh độc lập khác tiếp tục nếu policy cho phép |
| Cancel toàn graph | Cancellation tới tất cả child thuộc scope |
| Task lỗi trong lúc close | Lỗi gốc và lỗi cleanup đều được giữ |
| Close gọi hai lần | Không đóng resource hai lần theo cách gây lỗi |
| Shutdown bị interrupt | Cleanup phù hợp và interrupt status được khôi phục |
| Reactor subscription dispose | Upstream nhận cancel và usingWhen cleanup chạy |
| Checkpoint/commit lỗi | Offset không vượt quá output nhất quán |
| Retry sau shutdown | Event replay không tạo side effect trùng |

### 14.1. Test không phụ thuộc thời gian thực

Dùng latch, fake clock hoặc scheduler ảo để kiểm tra:
- Task đã vào trạng thái running trước khi shutdown.
- Drain kết thúc khi task được mở khóa.
- Deadline force stop xảy ra đúng nhánh.
- Cleanup được gọi đúng số lần và đúng thứ tự.
- Cancellation token được quan sát tại điểm kiểm tra.

Với Reactor, dùng StepVerifier và virtual time để kiểm thử timeout/cancel mà không cần Thread.sleep dài. Với ExecutorService, dùng CountDownLatch hoặc Phaser để kiểm soát điểm đồng bộ.

## 15. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Future báo cancelled nhưng CPU vẫn chạy | CompletableFuture.cancel không interrupt supplier | Giữ FutureTask/handle thực thi và dùng cooperative cancellation |
| Shutdown mất output đang xử lý | Dừng worker trước khi drain/flush | Stop intake, drain, flush và commit |
| Resource bị đóng khi task còn chạy | Cleanup không chờ worker terminate | Chờ task dừng trước khi đóng dependency |
| Task không bao giờ dừng | Bỏ qua token/interruption hoặc block không có timeout | Thêm cancellation point và timeout cho I/O |
| Hủy một nhánh làm dừng nhánh khác | Cancellation scope quá rộng hoặc source dùng chung không có ownership | Xác định child scope/ref-count |
| Sink ghi trùng sau restart | Commit/offset không nhất quán | Checkpoint protocol, transaction hoặc idempotency |
| Cleanup lỗi làm bỏ qua resource khác | Dừng ở exception đầu tiên | Thu thập lỗi và tiếp tục close độc lập |
| Shutdown hook treo | Hook chờ vô hạn hoặc chạy logic phức tạp | Deadline hữu hạn và lifecycle coordinator |
| Reactor dispose nhưng resource chưa đóng | Coi dispose là cleanup completion | Dùng usingWhen và chờ cleanup publisher |
| Thread interrupt bị nuốt | Catch InterruptedException rồi tiếp tục | Dừng task hoặc khôi phục interrupt flag |

## 16. Bài tập thực hành

Một pipeline xử lý đơn hàng gồm:
- Source đọc message từ broker.
- Validator kiểm tra schema.
- Enricher gọi dịch vụ khách hàng.
- Aggregator giữ state theo orderId.
- Sink ghi kết quả vào database.

Khi nhận lệnh shutdown, hệ thống có tối đa 20 giây để dừng.

Yêu cầu:

1. Xác định thứ tự stop intake, drain, flush, checkpoint và close resource.
2. Phân biệt task đã nhận cancellation với task đã dừng hoàn toàn.
3. Nếu Enricher đang gọi API chậm, thiết kế timeout và cancellation phù hợp.
4. Nếu Aggregator đang giữ state chưa checkpoint, quyết định cách drain hoặc persist.
5. Nếu Sink flush lỗi, hệ thống nên báo trạng thái cuối nào?
6. Giải thích vì sao CompletableFuture.cancel(true) không đủ để dừng chắc chắn công việc nền.
7. Thiết kế cancellation scope để hủy Enricher mà không dừng nhánh audit vẫn cần chạy.
8. Đề xuất thứ tự đóng broker consumer, database client và executor.
9. Nếu shutdown bị interrupt, cách xử lý cờ interrupt và cleanup là gì?
10. Viết pseudocode hoặc Java để coordinator drain trong deadline, sau đó force cancel task còn chạy.

### Gợi ý đối chiếu

- Dừng broker consumer trước để không nhận message mới; drain các message đã nhận qua graph.
- Flush sink và checkpoint state/offset theo giao thức của runtime trước khi đóng client.
- Cancellation request chỉ là tín hiệu; cần chờ task hoàn tất hoặc force deadline.
- Enricher nên dùng timeout cho I/O, cancellation API của HTTP client và kiểm tra token giữa các bước.
- Nếu aggregator chưa checkpoint, phải persist/checkpoint hoặc replay từ offset nhất quán sau restart.
- Flush lỗi thì không báo clean shutdown; ghi trạng thái stopped-with-errors/failed theo policy.
- CompletableFuture.cancel thay đổi trạng thái future nhưng không bảo đảm interrupt supplier.
- Audit có scope riêng; chỉ hủy khi policy graph yêu cầu hoặc audit đã drain.
- Đóng theo thứ tự ngược dependency: dừng consumer, drain operator, flush sink, đóng client, rồi đóng executor/scheduler phù hợp ownership.
- Khi InterruptedException xuất hiện, dừng an toàn, cleanup trong giới hạn cho phép và khôi phục interrupt flag trước khi trả về.
- Dùng deadline, CancellationToken, FutureTask.cancel(true), awaitTermination và kiểm tra worker thực sự terminate.

## 17. Ghi nhớ

- Completion, failure và cancellation là ba kết quả lifecycle khác nhau.
- Cancellation request không chứng minh task đã dừng hoặc resource đã được đóng.
- Cancellation nên lan truyền theo scope và quan hệ phụ thuộc; hủy một nhánh không nhất thiết hủy toàn graph.
- Graceful shutdown gồm stop intake, drain, flush, checkpoint/commit, stop worker và close resource.
- CompletableFuture.cancel không bảo đảm interrupt computation; cần quản lý handle task thực thi nếu cần dừng worker.
- Java interruption là hợp tác; task phải kiểm tra interrupt hoặc cancellation token và không nuốt InterruptedException.
- Đóng resource sau khi worker không còn sử dụng; thường đóng theo thứ tự ngược với thứ tự acquire.
- try-with-resources giúp cleanup khi lỗi và giữ suppressed exception.
- Reactive Streams cancel không phát onComplete/onError; Reactor usingWhen hỗ trợ cleanup bất đồng bộ theo complete/error/cancel.
- Deadline, force stop, stuck-task metrics và idempotent cleanup giúp shutdown có thể quan sát và phục hồi.

Khi thiết kế vòng đời một dataflow, hãy xác định **ai có quyền hủy, tín hiệu hủy lan tới task nào, task dừng tại điểm an toàn nào, dữ liệu nào cần drain hoặc checkpoint và resource nào chỉ được đóng sau khi worker đã dừng**. Các quy tắc đó giúp kết thúc graph có kiểm soát mà vẫn giữ được tính nhất quán của dữ liệu.
