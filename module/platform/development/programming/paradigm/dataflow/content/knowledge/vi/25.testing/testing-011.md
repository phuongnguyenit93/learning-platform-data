# Kiểm tra hoàn thành, hủy, đóng tài nguyên và bế tắc

Một pipeline dataflow chỉ thực sự đáng tin khi nó kết thúc đúng cách trong cả trường hợp thành công, lỗi, cancellation và shutdown. Kiểm thử đường chạy bình thường là chưa đủ: một stage có thể hoàn tất nhưng downstream vẫn còn việc; một future có thể bị cancel trong khi tác vụ nền tiếp tục chạy; publisher có thể đã close nhưng callback chưa được dispatch; executor có thể bị shutdown trước khi continuation được submit; và một worker có thể chờ chính worker khác trong cùng pool khiến toàn bộ graph ngừng tiến triển.

Trong dataflow, các node được nối bằng quan hệ phụ thuộc. Vì vậy, kiểm thử lifecycle phải xác minh cả **trạng thái terminal của node**, **cách cancellation lan qua graph**, **thứ tự đóng resource** và **khả năng tiến triển của các task**. Các phép kiểm thử cần có timeout hữu hạn, đồng bộ hóa xác định và cleanup kể cả khi assertion thất bại.

Bài học thuộc chương **Kiểm thử** của module **DATAFLOW_PROGRAMMING**. Trọng tâm là kiểm tra completion, error, cancellation, resource closing và deadlock trong pipeline dùng Java concurrency, CompletableFuture, ExecutorService và Reactive Streams.

## 1. Lifecycle của một node dataflow

Một node thường có các trạng thái khái niệm:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running: start
    Running --> Completed: all work succeeded
    Running --> Failed: unrecoverable error
    Running --> Cancelling: cancel requested
    Cancelling --> Cancelled: work stopped
    Cancelling --> Failed: cancellation cleanup failed
    Completed --> [*]
    Failed --> [*]
    Created --> Cancelled: cancelled before start
    Cancelled --> [*]
```

Ba trạng thái terminal phổ biến là Completed, Failed và Cancelled. Một node không nên phát nhiều terminal signal hoặc tiếp tục phát output sau khi đã kết thúc.

### Completion là một hợp đồng

Khi node báo hoàn tất, cần xác định chính xác điều gì đã hoàn tất:

- Tất cả input đã được nhận hay chỉ input hiện tại?
- Tất cả task con đã hoàn thành chưa?
- Các request I/O đã nhận response chưa?
- Output đã được chuyển cho downstream hay đã được sink commit?
- State/checkpoint đã được ghi xong chưa?
- Các callback và cleanup cần thiết đã kết thúc chưa?

Một CompletableFuture hoàn tất chỉ chứng minh stage mà nó đại diện đã hoàn tất theo contract của stage đó. Nếu stage chỉ submit một request vào queue rồi trả về, future có thể hoàn tất trước khi request thực sự được xử lý.

### Terminal signal phải xảy ra đúng một lần

Với một node, các điều kiện cần kiểm tra:

1. Success dẫn tới một completion duy nhất.
2. Lỗi không thể phục hồi dẫn tới một failure duy nhất.
3. Cancellation được chấp nhận dẫn tới trạng thái cancelled theo contract.
4. Không phát thêm output sau terminal signal.
5. Cleanup chạy đúng một lần, kể cả khi lỗi xảy ra trong quá trình cleanup.

Nếu nhiều thread có thể cùng hoàn tất node, trạng thái terminal cần được bảo vệ bằng atomic state transition, lock hoặc cơ chế serialization của runtime.

## 2. Phân biệt completion, failure và cancellation

Ba kết quả này có ý nghĩa khác nhau:

| Kết quả | Ý nghĩa | Hành vi cần xác minh |
| --- | --- | --- |
| Completed | Công việc theo contract đã thành công | Output đầy đủ, resource được giải phóng |
| Failed | Công việc không thể hoàn tất thành công | Error được truyền đúng nhánh, cleanup vẫn chạy |
| Cancelled | Có yêu cầu dừng và hệ thống xác nhận theo cancellation contract | Không nhận thêm work, task nền dừng hoặc được theo dõi |

Cancellation không đồng nghĩa với failure nghiệp vụ. Một request người dùng rút lại có thể được cancel bình thường; một lỗi dữ liệu không hợp lệ có thể là failure hoặc reject record tùy contract.

### Test matrix tối thiểu

| Kịch bản | Trạng thái mong đợi | Assertion quan trọng |
| --- | --- | --- |
| Input hợp lệ | Completed | Output đúng và đủ |
| Không có input | Completed rỗng hoặc chờ theo contract | Không treo ngoài deadline |
| Transformation ném lỗi | Failed hoặc record rejected | Error được phân loại đúng |
| Dependency timeout | Failed/retry/exhausted theo policy | Không giữ permit vô hạn |
| Cancel trước khi chạy | Cancelled | Task không bắt đầu nếu cancellation được áp dụng trước admission |
| Cancel khi đang chạy | Cancelled hoặc cancel-requested theo API | Task hợp tác dừng và release resource |
| Cancel sau completion | Completed giữ nguyên | Không đảo terminal state |
| Close khi còn item | Drain rồi terminal hoặc abort theo contract | Không mất output đã nhận một cách âm thầm |
| Shutdown khi còn continuation | Drain hoặc reject có kiểm soát | Không có continuation bị bỏ ngoài quan sát |

Không áp đặt cùng một kết quả cho mọi runtime. Ghi rõ contract của node/publisher trước khi viết assertion.

## 3. Kiểm thử CompletableFuture completion và error

CompletableFuture thuận tiện để kiểm tra dependency giữa các stage. Test có thể chủ động hoàn tất từng future thay vì dựa vào thời gian thực.

### Kiểm tra thứ tự phụ thuộc

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<String> result =
    source.thenApply(value -> value.trim().toUpperCase(Locale.ROOT));

assertFalse(result.isDone());

source.complete("  event-a  ");

assertEquals("EVENT-A", result.get(1, TimeUnit.SECONDS));
```

Test này xác minh downstream chưa hoàn tất trước upstream và kết quả được tạo sau khi upstream hoàn tất.

### Kiểm tra failure propagation

```java
CompletableFuture<String> source = new CompletableFuture<>();
CompletableFuture<Integer> result =
    source.thenApply(String::length);

source.completeExceptionally(new IllegalStateException("source failed"));

ExecutionException error = assertThrows(
    ExecutionException.class,
    () -> result.get(1, TimeUnit.SECONDS)
);

assertInstanceOf(IllegalStateException.class, error.getCause());
```

get() bọc lỗi trong ExecutionException; join() thường bọc lỗi trong CompletionException. Test nên xác minh cause thực tế và không phụ thuộc vào cách wrapper được trình bày nếu API có nhiều đường quan sát.

### whenComplete và handle có vai trò khác nhau

- whenComplete quan sát kết quả/lỗi và thường giữ nguyên kết quả gốc nếu callback không ném thêm lỗi.
- handle chuyển cả success hoặc failure thành một kết quả mới.
- exceptionally cung cấp giá trị thay thế khi stage thất bại.

Test cleanup đặt trong whenComplete cần xác minh cleanup được gọi ở cả success và failure. Nếu callback cleanup ném exception, kết quả stage phụ thuộc có thể thất bại; hãy xác định đó là hành vi mong muốn hay cần ghi nhận riêng.

## 4. Kiểm thử graph completion, không chỉ một future

Một graph có thể có nhiều nhánh chạy song song. Node tổng hợp chỉ được hoàn tất khi tất cả dependency bắt buộc đã đạt trạng thái terminal phù hợp.

```mermaid
flowchart LR
    S["Source"] --> A["Branch A"]
    S --> B["Branch B"]
    A --> J["Join"]
    B --> J
    J --> O["Output"]
```

### Test join chờ đủ nhánh

```java
CompletableFuture<String> left = new CompletableFuture<>();
CompletableFuture<Integer> right = new CompletableFuture<>();

CompletableFuture<String> joined =
    left.thenCombine(right, (name, count) -> name + ":" + count);

left.complete("orders");
assertFalse(joined.isDone());

right.complete(3);
assertEquals("orders:3", joined.get(1, TimeUnit.SECONDS));
```

### Các trường hợp graph cần kiểm tra

- Một nhánh hoàn tất sớm, nhánh khác chậm;
- Một nhánh thất bại, các nhánh còn lại có được cancel hay vẫn drain;
- Một nhánh bị cancel, join có fail/cancel hay dùng fallback;
- Hai nhánh hoàn tất gần như đồng thời;
- Graph có nhánh optional không được phép chặn completion;
- Một nhánh phát nhiều output, downstream chỉ được complete sau terminal signal của nhánh.

Nếu graph có fan-out, ghi rõ cancellation policy: cancel một subscriber có dừng publisher toàn cục không, hay chỉ dừng nhánh đó? Không giả định mọi implementation tự lan cancellation theo cùng cách.

## 5. Kiểm thử cancellation của CompletableFuture

CompletableFuture.cancel(true) hoàn tất future theo trạng thái cancellation, nhưng không bảo đảm interrupt hoặc dừng computation nền đã tạo ra future. Vì vậy, test cần tách:

1. Future có nhận trạng thái cancelled không?
2. Tác vụ nền có thực sự dừng không?
3. Resource/permit có được giải phóng không?
4. Downstream có ngừng nhận output không?

### Cancellation không đồng nghĩa interrupt

```java
CompletableFuture<Void> future = CompletableFuture.runAsync(
    () -> blockingOperation(),
    executor
);

future.cancel(true);
```

Đoạn code trên không chứng minh blockingOperation() đã dừng. Nếu cần kiểm soát interrupt, hãy giữ Future<?> từ ExecutorService.submit, dùng API cancellation của client hoặc thiết kế cancellation token riêng.

### Test task hợp tác với interrupt

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
CountDownLatch started = new CountDownLatch(1);
CountDownLatch stopped = new CountDownLatch(1);

try {
    Future<?> task = executor.submit(() -> {
        started.countDown();
        try {
            new CountDownLatch(1).await();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            stopped.countDown();
        }
    });

    assertTrue(started.await(1, TimeUnit.SECONDS));
    assertTrue(task.cancel(true));
    assertTrue(stopped.await(1, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
    assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS));
}
```

Test dùng latch để biết task đã bắt đầu và đã chạy cleanup. Nó không dùng sleep để đoán scheduler đã chạy tới đâu.

### Cancellation trước khi task bắt đầu

Có thể giữ một worker bằng latch, enqueue task thứ hai rồi cancel task thứ hai trước khi worker lấy nó. Xác minh body của task thứ hai không chạy và cleanup/admission counter được cập nhật đúng.

### Cancellation sau khi completion

Nếu future đã hoàn tất, cancel không được làm đảo kết quả thành cancelled. Test cần kiểm tra state transition và side effect chỉ được commit một lần.

## 6. Cancellation phải lan theo dependency contract

Trong graph, cancellation có thể bắt nguồn từ caller, timeout, lỗi upstream hoặc shutdown. Node phải quyết định:

- Ngừng nhận input mới;
- Ngừng submit task con;
- Cancel subscription upstream nếu sở hữu subscription;
- Cancel request I/O nếu client hỗ trợ;
- Interrupt task blocking nếu task hợp tác;
- Chờ task đang chạy kết thúc hoặc hết shutdown deadline;
- Không phát output mới sau terminal cancellation;
- Giải phóng state, permit và resource.

### Không phải mọi cancellation đều lan tự động

CompletableFuture cancellation không tự động hủy toàn bộ upstream stages. Một CompletionStage có thể là view của computation và cancellation trên stage phụ thuộc không nhất thiết dừng stage nguồn. Reactive Streams yêu cầu subscriber gọi Subscription.cancel() để yêu cầu publisher ngừng phát dữ liệu tới subscription đó; adapter vẫn phải chuyển yêu cầu này tới nguồn nếu nguồn hỗ trợ.

### Test cancellation propagation

Thiết kế fake upstream ghi lại cancel:

```java
final class RecordingSubscription implements Flow.Subscription {
    final AtomicBoolean cancelled = new AtomicBoolean();

    @Override
    public void request(long n) {
        if (n <= 0) {
            throw new IllegalArgumentException("n must be positive");
        }
    }

    @Override
    public void cancel() {
        cancelled.set(true);
    }
}
```

Khi downstream cancel, assertion kiểm tra subscription upstream đã nhận cancel nếu operator cam kết propagate. Nếu operator chỉ cancel nhánh nội bộ, test phải xác minh upstream tiếp tục phục vụ nhánh khác.

## 7. Kiểm thử resource closing và ownership

Resource trong dataflow có thể gồm:

- ExecutorService và scheduler;
- SubmissionPublisher/subscription;
- HTTP client, database connection/pool;
- File, socket, channel và stream;
- State backend, checkpoint handle và temporary storage;
- Buffer/direct memory và native resource;
- Transaction, lock hoặc lease.

Mỗi resource cần owner rõ ràng. Thành phần mượn resource không được tự ý đóng resource do thành phần khác sở hữu.

### Kiểm tra AutoCloseable

```java
AtomicInteger closeCount = new AtomicInteger();
AutoCloseable resource = closeCount::incrementAndGet;

try (resource) {
    // Use the resource.
}

assertEquals(1, closeCount.get());
```

Với resource thực tế, dùng fake/spy để ghi lại số lần close và thứ tự close. Kiểm tra close được gọi kể cả khi xử lý ném exception.

### Đóng theo dependency order

Ví dụ một pipeline có source, publisher, subscriber callback dùng HTTP client và executor:

1. Stop source để không nhận event mới.
2. Close publisher để phát terminal signal và drain theo contract.
3. Chờ subscriber xử lý xong phần việc đã nhận.
4. Shutdown executor dùng để dispatch callback.
5. Đóng HTTP client sau khi callback không còn dùng nó.
6. Đóng state/storage cuối cùng sau khi checkpoint/commit hoàn tất.

Thứ tự thực tế phụ thuộc dependency graph. Đóng producer trước consumer thường giúp drain; đóng resource mà consumer còn dùng quá sớm sẽ tạo lỗi race.

## 8. Test thứ tự đóng tài nguyên

Có thể dùng một recorder thread-safe để xác minh thứ tự:

```java
List<String> closed = new CopyOnWriteArrayList<>();

AutoCloseable source = () -> closed.add("source");
AutoCloseable publisher = () -> closed.add("publisher");
AutoCloseable client = () -> closed.add("client");

source.close();
publisher.close();
client.close();

assertEquals(
    List.of("source", "publisher", "client"),
    closed
);
```

Đây là ví dụ tối giản. Test thực tế nên gọi lifecycle manager đang được production dùng, thay vì tự viết lại cùng thứ tự trong test; nếu test lặp lại logic implementation thì nó có thể xác nhận chính lỗi của implementation.

### Close idempotency

Một số resource được phép close nhiều lần; một số resource ném lỗi hoặc có hành vi không xác định khi close lần hai. Hợp đồng của wrapper/runtime nên nói rõ close có idempotent không.

Test:

- Gọi close một lần và xác minh resource đóng;
- Nếu contract idempotent, gọi close lần hai và xác minh không có side effect lặp;
- Gọi close đồng thời từ hai thread nếu API cho phép;
- Gọi close khi operation đang chạy;
- Gọi close sau failure và sau cancellation.

Không bắt buộc mọi resource bên dưới đều idempotent; wrapper có thể bảo vệ bằng atomic state.

## 9. Graceful shutdown và shutdownNow

ExecutorService.shutdown() ngừng nhận task mới nhưng cho các task đã nhận tiếp tục chạy. shutdownNow() yêu cầu dừng, thường interrupt worker và trả về danh sách task chưa bắt đầu; nó không cưỡng bức dừng code đang bỏ qua interrupt.

### Shutdown lifecycle

```mermaid
flowchart TD
    A["Stop source / admission"] --> B["Stop scheduling retries"]
    B --> C["Close publisher / signal terminal"]
    C --> D["Drain in-flight stages"]
    D --> E["Shutdown executors"]
    E --> F{"Terminated before deadline?"}
    F -->|Yes| G["Close dependent clients/state"]
    F -->|No| H["shutdownNow / cancel"]
    H --> I["Wait bounded cleanup"]
    I --> G
```

### Test graceful shutdown

1. Submit task có latch báo bắt đầu.
2. Gọi shutdown.
3. Xác minh task đã nhận vẫn có thể hoàn tất.
4. Xác minh submit task mới bị reject.
5. Chờ awaitTermination với timeout.

### Test shutdownNow

Giữ task đang chạy bằng latch, gọi shutdownNow, xác minh task nhận interrupt và kết thúc nếu nó được thiết kế cooperative. Xác minh task đang queue chưa bắt đầu được trả về hoặc không được thực thi.

### Không đợi vô hạn trong test

Mọi awaitTermination, Future.get và CountDownLatch.await trong test phải có timeout. Khi timeout xảy ra, test cần in trạng thái hữu ích và cleanup executor trong finally.

## 10. Kiểm tra close của SubmissionPublisher

SubmissionPublisher.close() đóng publisher bình thường; subscriber nhận onComplete theo lifecycle dispatch. closeExceptionally(error) kết thúc luồng bằng lỗi. Các callback có thể được thực thi bất đồng bộ, vì vậy return khỏi close không chứng minh callback đã hoàn tất.

### Test completion bằng latch

Đoạn code là phần thân của một test fixture; executor được tạo trước đó, consume(item) là hàm xử lý của test và AtomicReference/CountDownLatch được khai báo cùng test.

```java
SubmissionPublisher<Integer> publisher =
    new SubmissionPublisher<>(executor, 8);
CountDownLatch completed = new CountDownLatch(1);
CountDownLatch failed = new CountDownLatch(1);
AtomicReference<Throwable> callbackError = new AtomicReference<>();

publisher.subscribe(new Flow.Subscriber<>() {
    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        subscription.request(Long.MAX_VALUE);
    }

    @Override
    public void onNext(Integer item) {
        consume(item);
    }

    @Override
    public void onError(Throwable error) {
        callbackError.set(error);
        failed.countDown();
    }

    @Override
    public void onComplete() {
        completed.countDown();
    }
});

publisher.submit(1);
publisher.submit(2);
publisher.close();

assertTrue(completed.await(1, TimeUnit.SECONDS));
assertTrue(publisher.awaitTermination(1, TimeUnit.SECONDS));
assertNull(callbackError.get());
assertEquals(1L, failed.getCount());
```

Đây là snippet kiểm thử. Executor phải được shutdown trong finally sau khi publisher kết thúc. Không ném assertion từ callback bất đồng bộ vì assertion đó có thể chỉ được chuyển tới exception handler của publisher, không làm test thread thất bại.

### Test close exceptionally

Tạo subscriber ghi nhận onError bằng AtomicReference<Throwable> và CountDownLatch. Gọi closeExceptionally(cause), chờ latch, xác minh cause theo contract và publisher terminated. Không dùng Thread.sleep để chờ callback.

### Subscriber offload công việc

Nếu onNext chỉ submit item sang executor riêng rồi return, onComplete có thể tới khi queue công việc riêng vẫn còn item. Subscriber phải theo dõi in-flight count và chỉ báo hoàn tất nội bộ sau khi các task con drain. Test cần phân biệt publisher đã terminal với toàn bộ business work đã commit.

## 11. Các dạng deadlock và starvation trong dataflow

Deadlock xảy ra khi các tác vụ chờ nhau trong một chu trình mà không có tác vụ nào có thể tiến triển. Starvation xảy ra khi một tác vụ liên tục không nhận được thread hoặc resource cần thiết. Cả hai có thể xuất hiện dù graph không có vòng lặp dữ liệu rõ ràng.

| Dạng | Nguyên nhân | Dấu hiệu |
| --- | --- | --- |
| Cyclic dependency | Node A chờ B, B chờ A | Future không terminal, graph không có node ready |
| Thread-starvation deadlock | Worker trong pool block chờ task cần chính pool đó | Pool active hết, queue còn task nhưng không có worker rảnh |
| Lock-order deadlock | Hai thread lấy lock theo thứ tự ngược nhau | Thread dump cho thấy monitor/ownable synchronizer cycle |
| Resource-pool exhaustion | Task giữ connection/permit trong khi chờ task khác cần cùng pool | Connection pending tăng, worker chờ tài nguyên |
| Event-loop blocking | Callback block thread chịu trách nhiệm dispatch/IO | Toàn bộ event loop hoặc subscriber ngừng tiến triển |
| Callback-under-lock | Hoàn tất future trong lúc giữ lock, callback chạy inline và lấy lock khác | Lock contention hoặc chu trình lock khó thấy |

### Thread-starvation deadlock với ExecutorService

Một pool có một worker. Worker đó submit task con vào cùng pool rồi gọi get() không giới hạn. Task con nằm trong queue, nhưng worker duy nhất đang block chờ task con:

```mermaid
flowchart TD
    W["Only worker"] -->|runs| P["Parent task"]
    P -->|submits| Q["Child task in queue"]
    P -->|blocks on get| P
    Q -.->|needs worker| W
```

Không có thread rảnh để chạy child. Với pool N worker, cùng lỗi có thể xảy ra nếu N parent task cùng chiếm hết worker và chờ N child task trong cùng pool.

### Chu trình dependency trong graph

Nếu A cần output của B, B cần output của C và C lại cần output của A, graph không có thứ tự topological để chạy. Nếu domain thực sự cần feedback/iteration, phải định nghĩa iteration boundary, điều kiện hội tụ và giới hạn số vòng; không thể để các future chờ nhau vô hạn.

### Resource deadlock

Một ví dụ khác: mọi worker đều giữ connection từ pool rồi chờ task con cũng cần connection. Connection pool không còn slot nên task con không thể chạy; parent không release connection cho tới khi child hoàn tất. Cần tránh giữ resource trong lúc chờ dependency hoặc đặt giới hạn/concurrency và thứ tự acquire thống nhất.

## 12. Kiểm thử thread-starvation có timeout

Không tạo một deadlock vô hạn trong unit test. Hãy dùng timeout ngắn để chứng minh task con không chạy khi parent chiếm worker duy nhất, sau đó xác minh child chạy được khi parent thoát.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Future<Integer>> parent = executor.submit(() -> {
        Future<Integer> child = executor.submit(() -> 42);
        try {
            child.get(100, TimeUnit.MILLISECONDS);
            throw new AssertionError("child should still be queued");
        } catch (TimeoutException expected) {
            return child;
        }
    });

    Future<Integer> child = parent.get(1, TimeUnit.SECONDS);
    assertEquals(42, child.get(1, TimeUnit.SECONDS));
} finally {
    executor.shutdownNow();
    assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS));
}
```

Test này không cố để thread treo vô hạn. Nó xác minh parent chiếm worker làm child không thể chạy trong khoảng chờ; sau khi parent nhả worker, child tiến triển.

### Cách sửa trong production

- Dùng composition bất đồng bộ thay vì block bằng get()/join() trong worker;
- Dùng executor riêng cho task con nếu có lý do và capacity được quản lý;
- Không giữ lock/connection/permit trong lúc chờ một dependency cần cùng loại resource;
- Giới hạn fan-out và in-flight task;
- Thiết kế graph không có dependency cycle ngoài iteration protocol rõ ràng.

Tách pool có thể giảm một số trường hợp starvation, nhưng không sửa được chu trình dependency hoặc resource deadlock. Vẫn cần giới hạn queue và số request đang chờ.

## 13. Kiểm thử lock-order và callback reentrancy

Lock-order deadlock thường xuất hiện khi hai đoạn code acquire cùng các lock theo thứ tự khác nhau:

```text
Thread A: lock(account) -> lock(inventory)
Thread B: lock(inventory) -> lock(account)
```

Một cách giảm rủi ro là chuẩn hóa thứ tự lock toàn hệ thống, giữ critical section ngắn và không gọi callback/user code khi đang giữ lock.

### Hoàn tất future trong lúc giữ lock

Các continuation không có hậu tố Async có thể chạy ngay trên thread hoàn tất future. Nếu gọi complete() bên trong synchronized block, callback có thể chạy inline trong khi lock vẫn đang được giữ.

```java
synchronized (lock) {
    state = State.COMPLETED;
    result.complete(value); // May run dependent callbacks inline.
}
```

Nếu callback cố lấy lock khác hoặc gọi lại component, có thể tạo lock-order inversion/reentrancy. Cân nhắc cập nhật state trong lock rồi complete future sau khi thoát critical section.

### Kiểm thử bằng timeout thay vì tạo lock cycle vô hạn

- Dùng tryLock(timeout, unit) trong code cần acquire nhiều lock;
- Kiểm tra lock order qua helper có quy ước cố định;
- Dùng CountDownLatch để điều khiển thứ tự tranh chấp trong test;
- Nếu test phát hiện timeout, thu thập thread dump trước khi cleanup;
- Không để thread non-daemon bị mắc kẹt làm treo toàn bộ test suite.

## 14. Đồng bộ hóa test concurrent mà không dùng sleep

Thread.sleep() chỉ trì hoãn thread; nó không chứng minh một task đã bắt đầu, một callback đã chạy hay một race đã xảy ra. Dùng primitive đồng bộ hóa theo điều kiện cần kiểm tra:

| Primitive | Dùng khi |
| --- | --- |
| CountDownLatch | Chờ một hoặc nhiều sự kiện xảy ra |
| CyclicBarrier | Nhiều worker cần cùng tới một điểm trước khi tiếp tục |
| Phaser | Số participant thay đổi qua nhiều phase |
| CompletableFuture | Test chủ động mở gate và ghép kết quả bất đồng bộ |
| Semaphore | Kiểm soát số worker đồng thời hoặc tạo điểm chờ |
| BlockingQueue | Trao dữ liệu/tín hiệu giữa producer và consumer trong test |

### Test race có thể tái lập

1. Dùng latch để giữ hai worker ngay trước critical section.
2. Khi cả hai đã sẵn sàng, mở latch chung.
3. Chờ cả hai hoàn tất bằng future/latch có timeout.
4. Kiểm tra invariant sau khi chạy.
5. Lặp lại nhiều vòng nếu cần stress, nhưng mỗi vòng phải có deadline và cleanup.

Không assert một thứ tự thread cụ thể nếu contract chỉ yêu cầu partial order hoặc kết quả cuối đúng.

### Timeout cho toàn test và từng wait

JUnit 5 có annotation Timeout để giới hạn thời gian một test. Ngoài ra, mỗi Future.get, CountDownLatch.await và awaitTermination vẫn nên có timeout riêng để biết chính xác điểm nào không tiến triển.

assertTimeout chạy code trong thread hiện tại và kiểm tra thời gian sau khi code trả về. assertTimeoutPreemptively chạy trong thread khác và có thể interrupt khi hết hạn; nó có thể làm thay đổi ThreadLocal/context và không đảm bảo dừng code không hợp tác. Chọn theo semantics test, không dùng preemptive timeout như cơ chế hủy tài nguyên.

## 15. Ví dụ JUnit 5: kiểm tra lifecycle và deadlock an toàn

Lớp test sau minh họa các assertion chính. Các import JUnit và Java concurrency được đặt trong cùng file test; thay process bằng API thực tế của pipeline khi tích hợp.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class DataflowLifecycleTest {
    @Test
    @Timeout(value = 3, unit = TimeUnit.SECONDS)
    void dependentStageCompletesOnlyAfterBothInputs() throws Exception {
        CompletableFuture<String> left = new CompletableFuture<>();
        CompletableFuture<Integer> right = new CompletableFuture<>();
        CompletableFuture<String> joined =
            left.thenCombine(right, (name, count) -> name + ":" + count);

        left.complete("orders");
        assertFalse(joined.isDone());

        right.complete(3);
        assertEquals("orders:3", joined.get(1, TimeUnit.SECONDS));
    }

    @Test
    @Timeout(value = 3, unit = TimeUnit.SECONDS)
    void cancellationInterruptsCooperativeExecutorTask() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch stopped = new CountDownLatch(1);

        try {
            Future<?> task = executor.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                } finally {
                    stopped.countDown();
                }
            });

            assertTrue(started.await(1, TimeUnit.SECONDS));
            assertTrue(task.cancel(true));
            assertTrue(stopped.await(1, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS));
        }
    }

    @Test
    @Timeout(value = 3, unit = TimeUnit.SECONDS)
    void closeResourceExactlyOnce() throws Exception {
        AtomicInteger closeCount = new AtomicInteger();
        AutoCloseable resource = closeCount::incrementAndGet;

        try (resource) {
            // Exercise the resource.
        }

        assertEquals(1, closeCount.get());
    }

    @Test
    @Timeout(value = 3, unit = TimeUnit.SECONDS)
    void singleWorkerParentDoesNotWaitForeverForChild() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<Future<Integer>> parent = executor.submit(() -> {
                Future<Integer> child = executor.submit(() -> 42);
                assertThrows(
                    TimeoutException.class,
                    () -> child.get(100, TimeUnit.MILLISECONDS)
                );
                return child;
            });

            Future<Integer> child = parent.get(1, TimeUnit.SECONDS);
            assertEquals(42, child.get(1, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(1, TimeUnit.SECONDS));
        }
    }
}
```

Đây là ví dụ test độc lập ở mức primitive. Test production cần gọi lifecycle manager/operator thật và kiểm tra output, terminal signal, side effect, permit và resource counter của graph.

## 16. Phát hiện deadlock trong JVM

Unit test có thể phát hiện starvation bằng timeout, nhưng sự cố production cần công cụ chẩn đoán.

### ThreadMXBean

JVM cung cấp ThreadMXBean để tìm thread deadlock liên quan đến monitor và ownable synchronizer:

```java
ThreadMXBean threadMXBean =
    ManagementFactory.getThreadMXBean();

long[] deadlockedThreadIds =
    threadMXBean.findDeadlockedThreads();

if (deadlockedThreadIds != null) {
    ThreadInfo[] infos =
        threadMXBean.getThreadInfo(deadlockedThreadIds, true, true);
    for (ThreadInfo info : infos) {
        if (info != null) {
            logger.error("Deadlocked thread: {}", info);
        }
    }
}
```

Đây là snippet chẩn đoán; cần import java.lang.management.*. findDeadlockedThreads() không phát hiện mọi dạng starvation hoặc dependency cycle ở tầng application. Một future chờ mãi mà không có lock cycle có thể không được báo là JVM deadlock.

### Thread dump

Khi một pipeline không tiến triển:

- Lấy thread dump bằng lệnh jcmd PID Thread.print hoặc jstack PID;
- Tìm worker ở trạng thái WAITING/BLOCKED và stack frame Future.get, CompletableFuture.join, LockSupport.park, JDBC/HTTP client;
- Kiểm tra pool size, active count, queue size và task đang chạy;
- Đối chiếu thread đang chờ với executor/resource mà task được chờ cần dùng;
- Kiểm tra cùng lock có xuất hiện theo thứ tự ngược trong nhiều stack hay không.

Một thread dump là snapshot. Khi nghi ngờ starvation, lấy nhiều snapshot cách nhau một khoảng ngắn và so sánh stack/queue metrics để biết thread có tiến triển không.

### Metrics hỗ trợ chẩn đoán

- Executor active count, pool size, queue size và rejection;
- Task queue wait và execution duration;
- Số future đang pending theo operator;
- In-flight request và semaphore permit;
- Connection pool active/pending;
- Subscriber demand, lag và callback duration;
- Số task bị cancel, timeout và thời gian cleanup.

Không chỉ ghi “pipeline stuck”. Hãy ghi node, task ID/correlation ID, executor, dependency và thời điểm bắt đầu chờ.

## 17. Kiểm thử terminal signal và cleanup race

Race thường xuất hiện khi completion, cancellation và failure xảy ra gần nhau.

### Các race cần mô phỏng

| Race | Invariant cần kiểm tra |
| --- | --- |
| Cancel đồng thời với complete | Chỉ một terminal state thắng |
| Failure đồng thời với cancel | Error/cancel theo precedence contract |
| Close đồng thời với submit | Item được nhận hoặc reject rõ ràng |
| Close đồng thời với callback | Cleanup không chạy trước callback còn dùng resource |
| Timeout đồng thời với response | Side effect không commit hai lần |
| Hai nhánh cùng báo lỗi | Graph phát một terminal failure và giữ suppressed errors cần thiết |
| Hai thread cùng gọi close | Resource không bị close lặp ngoài contract |

### Test terminal state bằng atomic transition

Nếu implementation dùng AtomicReference<State>, test nên chạy nhiều contender cùng thử chuyển trạng thái và xác minh chỉ một transition terminal thành công. Không chỉ kiểm tra state cuối; hãy đếm số lần terminal callback/cleanup.

### Cleanup phải chạy khi assertion/test thất bại

Đặt executor, publisher và server giả trong try/finally, try-with-resources hoặc JUnit AfterEach. Nếu test thất bại trước khi release latch, cleanup phải mở gate hoặc interrupt worker để test suite không treo.

## 18. Checklist kiểm thử lifecycle và deadlock

### Completion và error

- [ ] Node chỉ phát một terminal signal.
- [ ] Join chờ đủ dependency bắt buộc.
- [ ] Failure được truyền tới đúng downstream/error handler.
- [ ] Output và sink commit được phân biệt rõ.
- [ ] Callback cleanup chạy trong cả success và failure.

### Cancellation

- [ ] Cancel trước start, khi running và sau completion.
- [ ] Future cancellation được phân biệt với task interruption.
- [ ] Cancellation được propagate theo graph contract.
- [ ] Task blocking có cooperative interruption/client cancellation.
- [ ] Permit, queue slot, state và connection được giải phóng.

### Resource closing

- [ ] Owner của từng resource được xác định.
- [ ] Source ngừng nhận dữ liệu trước khi drain.
- [ ] Publisher terminal callback được chờ trong deadline.
- [ ] Executor chỉ shutdown sau khi callback/continuation cần nó đã hoàn tất.
- [ ] Client/state store đóng sau khi consumer không còn sử dụng.
- [ ] Close idempotency và close failure được kiểm tra.

### Deadlock và test reliability

- [ ] Không block worker chờ task cần cùng pool.
- [ ] Không có dependency cycle ngoài iteration protocol.
- [ ] Lock order được chuẩn hóa; callback không chạy khi giữ lock dài.
- [ ] Không giữ connection/permit trong lúc chờ task cần cùng resource.
- [ ] Mọi wait trong test đều có timeout.
- [ ] Test dùng latch/future/barrier thay cho sleep.
- [ ] Executor luôn được cleanup kể cả khi test fail.
- [ ] Có thread dump/metrics khi timeout hoặc pipeline không tiến triển.

## 19. Các lỗi kiểm thử thường gặp

| Lỗi | Vì sao không đáng tin | Cách sửa |
| --- | --- | --- |
| Dùng sleep để chờ callback | Không chứng minh callback đã chạy | Dùng latch/future |
| Gọi cancel rồi assert task đã dừng ngay | Cancel có thể chỉ là request | Chờ stopped signal hoặc client confirmation |
| Chỉ assert future cancelled | Không kiểm tra resource/task nền | Assert cleanup, permit và in-flight |
| Close publisher rồi shutdown executor ngay | Terminal callback có thể chưa chạy | Await publisher termination trước |
| Test chỉ kiểm tra một nhánh | Không phát hiện join/fan-out race | Test graph với nhiều nhánh và tốc độ khác nhau |
| Dùng Future.get không timeout | Test suite có thể treo vô hạn | Luôn đặt deadline |
| Tạo deadlock thật trong test | Thread non-daemon có thể giữ JVM sống | Mô phỏng bằng bounded wait/tryLock |
| Test lặp lại logic close của production | Có thể lặp lại cùng lỗi | Gọi lifecycle manager thật |
| Assert thứ tự thread không có trong contract | Test flaky theo scheduler | Assert partial order/invariant |
| Bỏ cleanup khi assertion fail | Làm rò thread/resource giữa các test | finally/try-with-resources/AfterEach |
| Chỉ nhìn ThreadMXBean | Bỏ sót future starvation không có lock cycle | Kết hợp thread dump, executor và graph metrics |

## 20. Bài tập tự kiểm tra

**Câu 1.** Một future đã hoàn tất nhưng sink vẫn đang ghi dữ liệu. Điều gì sai trong completion contract?

*Đáp án:* Future đại diện cho stage submit/chuyển dữ liệu, không đại diện cho sink commit. Cần một completion stage khác chỉ hoàn tất sau khi sink xác nhận ghi thành công.

**Câu 2.** Vì sao CompletableFuture.cancel(true) không chứng minh tác vụ blocking đã dừng?

*Đáp án:* Cancellation của CompletableFuture không bảo đảm interrupt computation nền. Cần Future từ ExecutorService, cancellation API của client hoặc cooperative token và test stopped signal.

**Câu 3.** Một pool có hai worker; cả hai parent task đều submit child vào cùng pool rồi gọi join. Có thể xảy ra điều gì?

*Đáp án:* Hai worker đều bị chiếm bởi parent, child nằm trong queue và không có worker chạy chúng. Đây là thread-starvation deadlock.

**Câu 4.** Khi nào được shutdown executor dùng bởi SubmissionPublisher?

*Đáp án:* Sau khi producer dừng, publisher close, subscriber callback và công việc con đã drain/terminal, rồi mới shutdown executor.

**Câu 5.** Vì sao test concurrent nên dùng CountDownLatch thay vì Thread.sleep?

*Đáp án:* Latch đồng bộ theo sự kiện thực tế. Sleep chỉ trì hoãn và phụ thuộc tốc độ máy/scheduler, dễ tạo flaky test.

**Câu 6.** ThreadMXBean không báo deadlock nhưng graph vẫn đứng. Cần kiểm tra gì?

*Đáp án:* Thread starvation, future dependency cycle, executor queue/active count, connection/permit exhaustion và thread dump. ThreadMXBean chỉ tìm một số deadlock JVM ở mức monitor/synchronizer.

**Câu 7.** Hai thread cùng gọi close. Cần test điều gì?

*Đáp án:* Terminal transition và cleanup chỉ chạy đúng số lần theo contract; resource không bị close lặp ngoài ý muốn và cả hai caller nhận kết quả nhất quán.

**Câu 8.** Subscriber offload onNext sang executor riêng rồi return. onComplete có chứng minh toàn bộ event đã được xử lý xong không?

*Đáp án:* Không. Subscriber phải theo dõi in-flight work của chính nó và chỉ báo business completion sau khi các task con drain/commit.

## Ghi nhớ

Kiểm thử lifecycle dataflow phải bao phủ completion, failure, cancellation, resource closing và khả năng tiến triển. Hãy định nghĩa terminal contract cho từng node; kiểm tra cả graph join/fan-out; phân biệt future cancellation với việc tác vụ nền thực sự dừng; và đóng resource theo dependency order sau khi đã stop admission và drain công việc.

Deadlock không chỉ đến từ lock. Worker có thể block chờ task trong cùng pool, future có thể tạo dependency cycle, callback có thể chạy inline khi giữ lock và connection pool có thể bị cạn. Dùng latch, future, barrier và timeout hữu hạn để tái hiện điều kiện; thu thập thread dump cùng executor/resource metrics để chẩn đoán. Mọi test phải cleanup trong mọi nhánh để chính bộ test không trở thành nguồn gây treo.
