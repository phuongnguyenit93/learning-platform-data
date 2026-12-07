# Kết thúc kênh, xử lý gián đoạn và đóng tài nguyên

## 1. Vì sao vòng đời kênh quan trọng?

Trong **DATAFLOW_PROGRAMMING**, dữ liệu thường đi qua nhiều stage bất đồng bộ: source phát record, operator biến đổi, subscriber tiêu thụ và sink ghi kết quả. Một pipeline không chỉ cần biết cách bắt đầu và xử lý dữ liệu; nó còn phải biết cách kết thúc đúng lúc, phản ứng khi một stage lỗi hoặc bị gián đoạn, và giải phóng những tài nguyên đã mở.

Nếu chỉ dừng luồng phát dữ liệu mà không chờ consumer xử lý phần còn lại, record đang nằm trong buffer có thể bị mất. Nếu đóng executor trước khi publisher gửi tín hiệu kết thúc, callback cuối có thể không chạy. Nếu gọi cancel nhưng không dừng I/O đang thực hiện, request vẫn có thể tiếp tục tiêu tốn connection và CPU. Nếu nuốt mất interrupt, ứng dụng có thể không shutdown được.

Một quy trình kết thúc có kiểm soát cần phối hợp:

- ngừng nhận công việc mới;
- báo cho downstream biết luồng đã hoàn tất hoặc thất bại;
- cho phép dữ liệu đang chờ được xử lý theo chính sách;
- hủy subscription hoặc tác vụ không còn cần thiết;
- chờ các stage hoàn tất trong một khoảng thời gian hữu hạn;
- đóng client, file, socket, publisher và executor theo đúng thứ tự;
- giữ lại thông tin lỗi và trạng thái interrupted để caller xử lý.

```mermaid
flowchart TD
    A["Running"] --> B["Stop accepting new input"]
    B --> C["Signal complete / error"]
    C --> D["Drain in-flight work"]
    D --> E["Commit or flush sink"]
    E --> F["Close owned resources"]
    F --> G["Shutdown executors"]
    G --> H["Terminated"]
    C --> X["Timeout / failure"]
    D --> X
    E --> X
    X --> Y["Cancel / interrupt / force shutdown"]
    Y --> F
```

Bài học thuộc chương **Dataflow trong Java** của module **DATAFLOW_PROGRAMMING**. Module này học cách hiện thực luồng dữ liệu bằng Java, đặc biệt với CompletableFuture và Reactive Streams. Bài này tập trung vào lifecycle của publisher/subscriber, cancellation, interruption, graceful shutdown và resource cleanup.

Sau bài học, bạn có thể:

- Phân biệt complete, error, cancel và interrupt.
- Dùng đúng tín hiệu kết thúc của Java Flow API.
- Hiểu giới hạn của cancel trong publisher, Future và CompletableFuture.
- Xử lý InterruptedException mà không làm mất interrupt signal.
- Dùng try-with-resources và AutoCloseable để đóng tài nguyên.
- Shutdown ExecutorService theo hai giai đoạn graceful và forced.
- Thiết kế thứ tự dừng source, drain pipeline, commit sink và đóng dependency.
- Kiểm thử shutdown bình thường, lỗi, timeout và interruption.

## 2. Kênh dữ liệu trong Java

Java không có một kiểu Channel chung được dùng cho mọi mô hình dataflow. Tùy API, kênh dữ liệu có thể là:

- **Flow.Publisher/Subscriber:** mô hình Reactive Streams có demand và subscription.
- **BlockingQueue:** hàng đợi producer-consumer, thường kết hợp poison pill hoặc cờ kết thúc.
- **CompletableFuture:** biểu diễn kết quả bất đồng bộ của một tác vụ, không phải stream nhiều phần tử.
- **Socket, stream hoặc channel I/O:** kết nối và luồng byte có lifecycle riêng.
- **Abstraction của ứng dụng:** một interface Channel/Source/Sink do chương trình định nghĩa.

Trong bài này, Flow API là ví dụ chính cho stream nhiều phần tử. Các nguyên tắc về stop, drain, cancel và cleanup cũng áp dụng cho queue, executor và I/O.

### 2.1. Vòng đời cơ bản của Flow

Một subscriber nhận subscription qua onSubscribe. Sau đó subscriber yêu cầu số phần tử muốn nhận bằng request(n). Publisher phát dữ liệu qua onNext, rồi kết thúc bằng một trong hai tín hiệu terminal:

- onComplete: publisher kết thúc bình thường.
- onError(Throwable): publisher kết thúc vì lỗi.

Subscriber có thể gọi cancel() trên subscription để yêu cầu dừng nhận thêm dữ liệu. Cancel là tín hiệu điều khiển từ subscriber tới publisher; nó không giống một terminal callback do publisher gửi.

### 2.2. Các trạng thái nên phân biệt

| Trạng thái | Ý nghĩa | Ai thường khởi phát? |
|---|---|---|
| Active | Kênh đang nhận và phát dữ liệu | Runtime/source |
| Completed | Luồng đã kết thúc bình thường | Publisher/source |
| Failed | Luồng kết thúc do lỗi | Publisher/operator |
| Cancelled | Subscriber không muốn nhận tiếp | Subscriber/caller |
| Interrupted | Thread nhận tín hiệu gián đoạn | Thread owner/runtime |
| Closed | Tài nguyên đã được đóng | Chủ sở hữu tài nguyên |

Cancelled không nhất thiết có nghĩa publisher đã đóng. Một subscriber có thể hủy subscription của riêng nó trong khi publisher vẫn phát cho subscriber khác. Interrupted là trạng thái của thread, không phải trạng thái terminal chuẩn của Flow stream.

## 3. Quy tắc terminal signal của Flow

Với một subscription, onComplete hoặc onError là tín hiệu kết thúc. Sau terminal signal, publisher không được tiếp tục gửi onNext cho subscription đó. Một stream không kết thúc bằng cả onComplete lẫn onError; đó là hai kết quả thay thế nhau.

Trình tự khái quát:

```text
onSubscribe(subscription)
request(n)
onNext(item-1)
onNext(item-2)
...
onComplete()
```

Hoặc khi lỗi:

```text
onSubscribe(subscription)
request(n)
onNext(item-1)
onError(failure)
```

Subscriber cần xử lý terminal signal đúng một lần về mặt logic. Không đặt công việc cleanup quan trọng chỉ trong onComplete, vì onError hoặc cancel có thể xảy ra thay thế. Có thể gom cleanup vào một phương thức kết thúc idempotent được gọi từ các nhánh phù hợp.

### 3.1. onComplete không có nghĩa mọi tài nguyên tự đóng

onComplete chỉ báo publisher đã kết thúc việc phát dữ liệu cho subscriber. Nó không tự động đóng database connection, HTTP client, file hoặc executor do ứng dụng sở hữu. Chủ sở hữu từng tài nguyên phải quy định nơi đóng.

### 3.2. Terminal callback có thể chạy bất đồng bộ

Với SubmissionPublisher, việc phân phối callback thường được thực hiện qua executor. Gọi close() báo publisher kết thúc bình thường, nhưng callback onComplete có thể được thực thi sau đó. Nếu shutdown executor ngay lập tức, callback có thể không có cơ hội chạy. Hãy chờ subscriber hoàn tất hoặc dùng cơ chế await tương ứng trước khi dừng executor mà publisher phụ thuộc.

## 4. Kết thúc bình thường bằng close và onComplete

Khi source đã phát hết dữ liệu, nó cần báo hoàn tất để downstream biết không còn record mới. Với SubmissionPublisher, gọi close() để đóng publisher bình thường. Các phần tử đã submit trước đó vẫn được phân phối theo quy tắc của publisher, sau đó subscriber nhận onComplete nếu subscription chưa bị hủy.

Ví dụ:

```java
SubmissionPublisher<String> publisher =
        new SubmissionPublisher<>();

publisher.subscribe(subscriber);
publisher.submit("order-1");
publisher.submit("order-2");

// Source không còn dữ liệu mới.
publisher.close();
```

Không gọi close ngay khi vừa submit nếu source còn phải phát thêm dữ liệu. Sau khi publisher đã đóng, submit/offer mới không còn hợp lệ và có thể ném IllegalStateException.

### 4.1. close khác cancel

- close() là publisher chủ động kết thúc luồng.
- cancel() là subscriber yêu cầu không nhận thêm dữ liệu từ subscription đó.
- closeExceptionally(error) là publisher kết thúc luồng bằng lỗi.

Nếu một subscriber không còn quan tâm, nó có thể cancel mà không buộc các subscriber khác phải dừng. Nếu source thực sự kết thúc, publisher cần close để các subscriber còn lại nhận terminal signal.

### 4.2. Drain trước khi đóng executor

Trình tự thường dùng:

1. Ngừng nhận input mới.
2. Gọi close() trên publisher.
3. Chờ subscriber xử lý dữ liệu đã submit và nhận onComplete.
4. Flush/commit sink nếu callback cuối thực hiện việc đó.
5. Shutdown executor dùng để chạy callback.

Nếu bước chờ có timeout, phải có chính sách rõ ràng: cancel subscriber, ghi nhận dữ liệu chưa drain, hoặc chuyển sang forced shutdown. Không chờ vô hạn trong hook shutdown.

## 5. Kết thúc do lỗi bằng onError và closeExceptionally

Khi publisher không thể tiếp tục vì lỗi, nó cần báo lỗi tới subscriber. Với SubmissionPublisher, closeExceptionally(error) đóng publisher theo trạng thái exceptional. Subscriber nhận onError nếu subscription còn hoạt động và executor vẫn có thể chạy callback.

Ví dụ:

```java
try {
    publisher.submit(event);
} catch (RuntimeException failure) {
    publisher.closeExceptionally(failure);
}
```

Trong hệ thống thực tế, lỗi có thể xuất hiện ở source, operator hoặc sink. Cần xác định stage nào có quyền kết thúc toàn graph và stage nào chỉ hủy công việc cục bộ.

### 5.1. Giữ nguyên nguyên nhân gốc

Không thay lỗi gốc bằng một thông báo chung như "pipeline stopped". Có thể ghi lỗi gốc làm cause của exception kết thúc, kèm stage, event ID, checkpoint ID hoặc correlation ID để điều tra.

Nếu cleanup cũng thất bại, cần giữ cả lỗi xử lý chính và lỗi cleanup. Trong Java, try-with-resources hỗ trợ suppressed exception khi body và close cùng ném lỗi.

### 5.2. onError không tự rollback side effect

Nếu một operator đã ghi database hoặc gọi API bên ngoài trước khi lỗi, onError không tự hoàn tác thao tác đó. Cần transaction, idempotency, outbox/inbox hoặc reconciliation theo semantics của sink.

## 6. Cancel subscription và dừng nhận dữ liệu

Subscriber gọi subscription.cancel() khi không còn cần dữ liệu, caller hủy request hoặc downstream không thể tiếp tục. Publisher nên ngừng gửi thêm dữ liệu cho subscription đó theo protocol.

Tuy nhiên, cancel không phải lệnh đóng mọi tài nguyên của ứng dụng. Nó cũng không bảo đảm một callback đang chạy hoặc I/O bên ngoài lập tức dừng. Một số dữ liệu có thể đã được phát hoặc đang in-flight khi cancellation được xử lý.

### 6.1. Cancel là best-effort ở ranh giới bất đồng bộ

Sau khi cancel:

- không nên yêu cầu thêm demand;
- subscriber cần bỏ qua hoặc hoàn tất xử lý an toàn cho callback đã bắt đầu;
- publisher có thể cần thời gian để quan sát tín hiệu;
- request HTTP/database đang chạy cần API hủy riêng nếu được hỗ trợ;
- resource do subscriber sở hữu vẫn phải được đóng theo ownership rule.

### 6.2. Cancel nhiều stage theo thứ tự

Nếu graph có source → transform → sink, thường ngừng source trước để không tạo thêm công việc. Sau đó cho downstream drain phần đã nhận; nếu hết deadline hoặc lỗi không thể phục hồi, hủy các subscription và tác vụ còn lại.

Không hủy sink trước khi source dừng nếu sink cần ghi hết dữ liệu đã được xác nhận. Với lỗi nghiêm trọng hoặc dữ liệu không thể tiếp tục xử lý, có thể chọn fail-fast và hủy toàn graph.

## 7. Interruption trong Java

Interrupt là cơ chế hợp tác để báo cho một thread rằng nó nên dừng hoặc chuyển sang trạng thái khác. Nó không cưỡng bức thread kết thúc. Code phải kiểm tra và phản hồi interrupt tại các điểm thích hợp.

Các API blocking phổ biến có thể ném InterruptedException:

- Thread.sleep();
- Object.wait();
- BlockingQueue.take()/put();
- CountDownLatch.await();
- Future.get();
- ExecutorService.awaitTermination().

### 7.1. InterruptedException làm mất interrupt flag

Khi một phương thức ném InterruptedException, interrupt status của thread thường đã được clear. Nếu method hiện tại không thể xử lý và cần chuyển tín hiệu lên caller, hãy ném tiếp InterruptedException. Nếu không thể ném tiếp, khôi phục flag bằng:

```java
catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Không bắt InterruptedException rồi bỏ qua. Việc nuốt interrupt khiến caller hoặc executor không biết task đã được yêu cầu dừng.

### 7.2. isInterrupted và Thread.interrupted

- Thread.currentThread().isInterrupted() đọc trạng thái interrupt mà không clear.
- Thread.interrupted() đọc trạng thái của thread hiện tại rồi clear flag.

Chỉ gọi Thread.interrupted() khi chủ động xử lý/tiêu thụ tín hiệu interrupt. Dùng nhầm trong điều kiện vòng lặp có thể xóa tín hiệu trước khi cleanup hoặc caller nhận được nó.

### 7.3. Interrupt không phải exception nghiệp vụ

Interrupt thường biểu thị cancellation hoặc shutdown. Không nên ghi nó như một lỗi hệ thống thông thường rồi retry vô hạn. Khi worker bị interrupt, thường cần dừng công việc hiện tại, cleanup và trả quyền điều khiển cho executor.

## 8. Viết vòng lặp blocking có thể bị gián đoạn

Một consumer đọc từ BlockingQueue có thể dùng take(), nhưng cần xử lý InterruptedException:

```java
void consume(BlockingQueue<Event> queue) throws InterruptedException {
    while (!Thread.currentThread().isInterrupted()) {
        Event event = queue.take();
        process(event);
    }
}
```

Vì method khai báo throws InterruptedException, tín hiệu được chuyển lên caller. Caller quyết định kết thúc task, ghi log hoặc phục hồi trạng thái.

Nếu đang ở Runnable và không thể khai báo checked exception:

```java
Runnable consumer = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            Event event = queue.take();
            process(event);
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        releaseWorkerLocalResources();
    }
};
```

Đoạn finally chỉ nên đóng tài nguyên mà worker sở hữu. Không đóng shared client hoặc executor dùng chung nếu worker không phải owner.

### 8.1. Không dùng Thread.stop

Thread.stop có thể kết thúc thread tại thời điểm bất kỳ, kể cả khi invariant đang dở dang hoặc lock đang được giữ. Điều này có thể làm hỏng state và gây lỗi khó phục hồi. Hãy dùng interrupt, cancellation flag, timeout và protocol shutdown hợp tác.

## 9. try-with-resources và AutoCloseable

Java cung cấp AutoCloseable để mô tả tài nguyên có thể đóng. Các kiểu phổ biến như InputStream, OutputStream, Reader, Writer và nhiều JDBC resource hỗ trợ try-with-resources.

```java
try (var input = Files.newBufferedReader(inputPath);
     var output = Files.newBufferedWriter(outputPath)) {
    String line;
    while ((line = input.readLine()) != null) {
        output.write(transform(line));
        output.newLine();
    }
}
```

Khi thoát block, Java đóng resource theo thứ tự ngược với thứ tự khai báo: output được đóng trước, rồi input. Nếu body ném exception và close cũng ném exception, lỗi từ body được giữ làm primary exception; lỗi close được thêm vào suppressed exceptions.

### 9.1. Ownership

Chỉ đóng tài nguyên mà component sở hữu. Nếu một method nhận InputStream từ caller, hợp đồng phải nói rõ method có đóng stream đó hay không. Nếu method tạo stream bên trong, thường method chịu trách nhiệm đóng.

Với client dùng chung, một operator không được tự ý close client khi các operator khác còn sử dụng. Có thể dùng application lifecycle owner để đóng client sau khi mọi stage đã dừng.

### 9.2. close nên idempotent

Một resource wrapper tốt nên xử lý an toàn khi close nhiều lần, hoặc ghi rõ chỉ được gọi một lần. Có thể dùng AtomicBoolean để bảo vệ close logic nếu nhiều thread có thể cùng gọi:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class ManagedResource implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            releaseUnderlyingResource();
        }
    }
}
```

Nếu releaseUnderlyingResource có thể thất bại, cần quyết định có cho phép retry close hay không. Đánh dấu closed trước khi release có nghĩa lần close sau không thử lại; với resource có semantics khác, có thể cần state machine riêng.

## 10. Shutdown ExecutorService

ExecutorService có hai thao tác shutdown chính:

- shutdown(): ngừng nhận task mới, tiếp tục thực thi các task đã submit.
- shutdownNow(): cố gắng dừng task đang chạy bằng interrupt và trả về các task chưa bắt đầu.

shutdownNow() chỉ là nỗ lực best-effort. Task không phản hồi interrupt có thể tiếp tục chạy. Vì vậy, task cần có điểm kiểm tra interrupt và các API I/O cần timeout/hủy riêng.

### 10.1. Graceful shutdown hai giai đoạn

Một mẫu phổ biến:

1. Gọi shutdown() để từ chối task mới.
2. Gọi awaitTermination(timeout).
3. Nếu hết thời gian, gọi shutdownNow().
4. Chờ thêm một khoảng ngắn để task phản hồi interrupt.
5. Nếu vẫn chưa dừng, ghi nhận executor chưa terminated và xử lý theo chính sách vận hành.

```java
static void shutdownExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

### 10.2. Không shutdown executor quá sớm

Nếu executor đang chạy callback cho SubmissionPublisher hoặc async operator, shutdown trước khi publisher hoàn tất có thể làm mất callback terminal hoặc công việc drain. Hãy hoàn tất publisher/subscriber trước, sau đó shutdown executor.

### 10.3. Shared executor và executor riêng

Một operator chỉ được shutdown executor riêng do nó tạo và sở hữu. Không gọi shutdown trên ForkJoinPool.commonPool() hoặc executor được dependency injection và chia sẻ với các component khác, trừ khi component đó là lifecycle owner được giao trách nhiệm.

## 11. Cancellation của CompletableFuture

CompletableFuture hỗ trợ cancel(boolean mayInterruptIfRunning), nhưng tham số mayInterruptIfRunning không có tác dụng ngắt thread đang chạy trong implementation này. cancel làm future hoàn tất theo trạng thái cancellation; nó không bảo đảm supplier hoặc I/O bên dưới dừng ngay.

Ví dụ:

```java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::callRemoteService, executor);

result.cancel(true);
```

Future result có thể chuyển sang cancelled, nhưng callRemoteService vẫn có thể tiếp tục chạy nếu nó không nhận được cancellation signal riêng.

### 11.1. Hủy future không tự động hủy upstream

Một CompletableFuture có thể có nhiều dependent stage. Hủy một dependent stage không có nghĩa toàn bộ upstream operation hoặc các stage khác cũng bị hủy. Cancellation propagation phải được thiết kế rõ ràng.

### 11.2. Dùng cancellation token hoặc Future thực thi

Nếu cần dừng tác vụ nền, có thể:

- giữ Future<?> trả về từ ExecutorService.submit() và gọi cancel(true) để yêu cầu interrupt worker;
- truyền cancellation token như AtomicBoolean để task kiểm tra;
- dùng timeout/cancel API của HTTP/database client;
- đóng socket hoặc channel theo hợp đồng của API;
- kết hợp các cơ chế trên với deadline.

Ví dụ task hợp tác với cancellation flag:

```java
AtomicBoolean cancelled = new AtomicBoolean();

Future<?> task = executor.submit(() -> {
    while (!cancelled.get()
            && !Thread.currentThread().isInterrupted()) {
        processNextChunk();
    }
});

// Khi caller hủy:
cancelled.set(true);
task.cancel(true);
```

Cancellation token hữu ích khi task có nhiều bước hoặc gọi API không interruptible. Task cần kiểm tra token trước khi bắt đầu side effect mới và tại các điểm an toàn.

## 12. Thứ tự graceful shutdown cho một dataflow graph

Một graph có thể có nhiều resource phụ thuộc nhau. Thứ tự dừng cần giữ cho downstream còn sống trong lúc upstream ngừng phát và dữ liệu đã nhận được drain.

Một trình tự tổng quát:

1. **Stop admission:** từ chối request/job mới hoặc pause source.
2. **Stop source:** ngừng poll/subscribe và chốt vị trí input cuối cùng.
3. **Signal terminal:** close publisher hoặc phát completion signal.
4. **Drain operators:** chờ queue, in-flight future và callback xử lý hết dữ liệu đã nhận.
5. **Flush/commit sink:** ghi batch cuối, commit transaction và xác nhận output.
6. **Cancel leftovers:** hủy request hoặc subscription còn chạy sau deadline.
7. **Close stage resources:** đóng file, socket, database cursor và client riêng.
8. **Shutdown executors:** shutdown, await, rồi shutdownNow nếu cần.
9. **Report outcome:** ghi trạng thái hoàn tất, timeout, lỗi và dữ liệu chưa xử lý.

```mermaid
sequenceDiagram
    participant M as Lifecycle owner
    participant S as Source
    participant O as Operators
    participant K as Sink
    participant E as Executor
    M->>S: Stop accepting / polling
    S->>O: Complete signal
    O->>O: Drain in-flight records
    O->>K: Final records
    K->>K: Flush and commit
    K-->>M: Sink completed
    M->>O: Cancel remaining work if deadline exceeded
    M->>E: shutdown()
    E-->>M: Terminated or timeout
    M->>E: shutdownNow() if needed
```

### 12.1. Deadline toàn cục

Mỗi stage không nên tự chờ timeout tối đa riêng mà không tính deadline tổng. Nếu source chờ 10 giây, operator chờ 10 giây và sink chờ 10 giây, shutdown có thể kéo dài 30 giây.

Tạo một deadline chung và truyền thời gian còn lại cho mỗi bước. Nếu còn 4 giây, stage tiếp theo chỉ được dùng tối đa phần thời gian còn lại đó.

### 12.2. Drain hay cancel?

- Drain khi dữ liệu đã nhận cần được xử lý và sink còn hoạt động.
- Cancel khi caller không còn cần kết quả, deadline hết hoặc tiếp tục xử lý gây rủi ro lớn hơn.
- Fail-fast khi invariant dữ liệu bị phá vỡ hoặc không thể tiếp tục an toàn.

Chính sách phải gắn với semantics nghiệp vụ. Ví dụ pipeline log có thể chấp nhận drop một phần dữ liệu telemetry; pipeline ledger không được tự ý bỏ các giao dịch đã xác nhận.

## 13. Đóng tài nguyên theo dependency và ownership

Đóng resource theo thứ tự phụ thuộc ngược với thứ tự sử dụng. Nếu operator cần database client để flush cuối, hãy giữ client mở cho tới khi operator hoàn tất. Nếu publisher cần executor để phát callback, hãy đóng publisher và chờ callback trước khi shutdown executor.

| Tài nguyên | Thời điểm đóng phù hợp | Lưu ý |
|---|---|---|
| Source poller/consumer | Đầu quá trình shutdown | Ngăn input mới và chốt offset |
| Publisher/channel | Sau khi source dừng | Phát complete/error |
| Subscription | Khi subscriber không cần tiếp tục | Cancel không thay thế cleanup |
| In-flight HTTP request | Sau drain hoặc khi hết deadline | Dùng client cancellation/timeout |
| Database transaction/cursor | Sau khi commit/rollback và drain | Không đóng connection trước sink |
| File/socket riêng của stage | Sau khi stage dừng | Dùng try-with-resources khi phù hợp |
| Shared HTTP/database client | Sau khi mọi consumer dừng | Lifecycle owner mới đóng |
| Executor riêng | Sau callback và task cuối | Graceful rồi forced shutdown |

### 13.1. Đóng theo thứ tự ngược

Nếu A tạo B, B tạo C và C phụ thuộc vào D, thông thường dừng nhận việc từ A trước, chờ B/C hoàn tất, rồi đóng D sau cùng. Trong block try-with-resources, Java tự đóng theo thứ tự ngược khai báo; với graph bất đồng bộ, thứ tự này cần được điều phối rõ ràng bằng lifecycle owner.

### 13.2. Không đóng shared resource từ callback tùy tiện

Một onComplete có thể chạy trên executor dùng chung. Nếu callback tự shutdown executor đang thực thi callback đó, có thể tạo deadlock hoặc làm mất các callback khác. Nên gửi tín hiệu về lifecycle coordinator để coordinator thực hiện shutdown sau khi xác nhận mọi stage đã kết thúc.

## 14. Java 17: SubmissionPublisher và graceful shutdown

Ví dụ sau tạo một SubmissionPublisher, đăng ký subscriber yêu cầu từng phần tử một, gửi một số record, đóng publisher bình thường, chờ onComplete rồi shutdown executor. Nếu thread chính bị interrupt, subscriber được cancel và executor được yêu cầu dừng ngay.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowLifecycleDemo {
    static final class PrintingSubscriber
            implements Flow.Subscriber<Integer> {
        private volatile Flow.Subscription subscription;
        private final CountDownLatch terminal = new CountDownLatch(1);
        private volatile Throwable failure;
        private volatile boolean cancelled;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            if (cancelled) {
                subscription.cancel();
            } else {
                subscription.request(1);
            }
        }

        @Override
        public void onNext(Integer item) {
            try {
                System.out.println("received: " + item);
            } catch (RuntimeException processingFailure) {
                failure = processingFailure;
                cancel();
                terminal.countDown();
                return;
            }

            Flow.Subscription current = subscription;
            if (!cancelled && current != null) {
                current.request(1);
            }
        }

        @Override
        public void onError(Throwable throwable) {
            failure = throwable;
            terminal.countDown();
        }

        @Override
        public void onComplete() {
            terminal.countDown();
        }

        void cancel() {
            cancelled = true;
            Flow.Subscription current = subscription;
            if (current != null) {
                current.cancel();
            }
        }

        boolean awaitTerminal(long timeout, TimeUnit unit)
                throws InterruptedException {
            return terminal.await(timeout, unit);
        }

        Throwable failure() {
            return failure;
        }
    }

    static void shutdownExecutor(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        PrintingSubscriber subscriber = new PrintingSubscriber();
        boolean interrupted = false;

        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(executor, 32)) {
            publisher.subscribe(subscriber);

            for (int i = 1; i <= 10; i++) {
                publisher.submit(i);
            }

            // Ngừng phát và yêu cầu subscriber hoàn tất phần đã nhận.
            publisher.close();

            try {
                if (!subscriber.awaitTerminal(5, TimeUnit.SECONDS)) {
                    subscriber.cancel();
                    System.err.println("Subscriber drain timed out");
                }
            } catch (InterruptedException stopRequested) {
                interrupted = true;
                subscriber.cancel();
            }

            if (subscriber.failure() != null) {
                System.err.println("Subscriber failed: "
                        + subscriber.failure());
            }
        } finally {
            if (interrupted) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            } else {
                shutdownExecutor(executor);
            }
        }
    }
}
```

Lưu thành FlowLifecycleDemo.java, biên dịch và chạy bằng JDK 17:

```bash
javac FlowLifecycleDemo.java
java FlowLifecycleDemo
```

Ví dụ minh họa ownership và thứ tự đóng. Trong ứng dụng thật, subscriber cần xử lý record thay vì chỉ in ra console; nếu xử lý record có side effect, cần transaction hoặc idempotency. Nếu có nhiều subscriber, phải chờ tất cả subscriber cần thiết hoàn tất. Timeout phải được ghi nhận như một kết quả shutdown chưa drain đầy đủ.

## 15. Xử lý shutdown do lỗi

Graceful shutdown bình thường khác với shutdown sau lỗi. Khi một operator lỗi:

1. Ghi nhận lỗi gốc và stage phát sinh.
2. Ngừng source để không tạo thêm dữ liệu.
3. Báo lỗi tới downstream hoặc điều phối fail-fast theo graph policy.
4. Cancel request/subscription không còn hữu ích.
5. Rollback transaction đang mở hoặc commit phần đã xác nhận theo semantics sink.
6. Đóng resource theo ownership.
7. Shutdown executor và lưu checkpoint/offset phù hợp.

### 15.1. Không biến lỗi thành completion bình thường

Nếu một sink ghi thiếu dữ liệu rồi source gọi close bình thường, downstream có thể hiểu rằng toàn bộ pipeline đã thành công. Hãy dùng error terminal signal hoặc kết quả job riêng để phân biệt complete thành công với complete sau khi bỏ qua dữ liệu lỗi.

### 15.2. Cleanup phải tiếp tục khi một close thất bại

Nếu có nhiều resource, lỗi khi đóng resource thứ nhất không nên ngăn đóng các resource còn lại. Có thể thu thập lỗi cleanup, giữ lỗi chính làm primary và gắn lỗi phụ làm suppressed. Lifecycle coordinator nên cố gắng đóng hết các resource thuộc quyền sở hữu rồi mới báo kết quả.

### 15.3. Timeout khi đóng I/O

Một số close operation có thể block. Dùng timeout ở giao thức network, flush/commit và await executor. Không chạy cleanup blocking trên event loop hoặc thread duy nhất cần xử lý callback để cleanup hoàn tất.

## 16. Kiểm thử lifecycle và observability

Kiểm thử chỉ đường chạy bình thường là chưa đủ. Cần mô phỏng complete, error, cancel, interrupt và resource close trong nhiều thời điểm.

| Kịch bản | Điều cần xác minh |
|---|---|
| Publisher close bình thường | Subscriber nhận onComplete sau dữ liệu đã submit |
| Publisher closeExceptionally | Subscriber nhận onError và nguyên nhân được giữ |
| Subscriber cancel giữa stream | Không yêu cầu thêm demand và resource riêng được đóng |
| Interrupt khi chờ queue | Worker thoát và interrupt được chuyển tiếp |
| Interrupt khi await termination | Executor được shutdownNow và flag được khôi phục |
| Sink chậm | Drain có deadline, queue không tăng vô hạn |
| Subscriber xử lý lỗi | Subscription được cancel, lỗi được ghi nhận |
| Executor shutdown sớm | Test phát hiện callback terminal bị mất |
| close ném exception | Resource còn lại vẫn được cleanup |
| Shutdown gọi nhiều lần | Lifecycle không tạo side effect đóng lặp nguy hiểm |
| CompletableFuture cancel | Kiểm tra task nền/I/O có thực sự dừng không |
| Shared client | Không bị một operator đóng khi operator khác còn dùng |

### 16.1. Metric và log nên có

- số publisher đang active/completed/failed;
- số subscription active/cancelled;
- thời gian từ stop admission tới terminal signal;
- số record đã drain và số record còn in-flight;
- số request bị cancel hoặc timeout;
- thời gian flush/commit sink;
- executor active count, queue size và termination time;
- số lần shutdownNow;
- số cleanup failure và suppressed exception;
- interrupt/cancellation reason;
- checkpoint ID và source offset cuối cùng.

Log nên có correlation ID, stage name và shutdown reason. Tránh log toàn bộ payload nếu dữ liệu có thể nhạy cảm.

## 17. Bài tập tự thực hành

**Bài 1 — Complete và cancel.** Publisher đã submit 100 record. Source gọi close(), trong khi một subscriber gọi cancel() sau khi nhận 20 record. Giải thích sự khác nhau giữa hai hành động và subscriber đó có còn được bảo đảm nhận onComplete không.

**Bài 2 — Executor order.** Một SubmissionPublisher dùng executor riêng. Điều gì có thể xảy ra nếu gọi executor.shutdownNow() trước publisher.close()?

**Bài 3 — Interrupt flag.** Một thread bị interrupt trong BlockingQueue.take() và nhận InterruptedException. Vì sao cần khôi phục interrupt flag nếu không ném tiếp exception?

**Bài 4 — CompletableFuture.** Một CompletableFuture được tạo bằng supplyAsync gọi HTTP client. Gọi cancel(true) có bảo đảm request HTTP dừng không? Cần thêm cơ chế gì?

**Bài 5 — Resource ownership.** Operator A và B dùng chung một HTTP client do application tạo. Vì sao A không nên close client trong onComplete của nó? Ai nên đóng?

**Bài 6 — Graceful shutdown.** Sắp xếp thứ tự dừng source, publisher, subscriber, sink và executor để dữ liệu đã nhận có cơ hội được xử lý và commit.

**Bài 7 — Timeout.** Shutdown deadline còn 4 giây. Source đã dừng mất 1 giây và drain operator mất 2 giây. Sink còn tối đa bao nhiêu thời gian trước khi phải chuyển sang chính sách timeout/forced cleanup?

**Bài 8 — Lỗi cleanup.** Sink commit thất bại, sau đó database connection close cũng thất bại. Cần giữ lỗi nào làm primary? Làm sao ghi nhận lỗi còn lại?

### Gợi ý đáp án

- **Bài 1:** close là publisher kết thúc bình thường cho các subscriber còn hoạt động; cancel là subscriber tự hủy subscription. Subscriber đã cancel không được dựa vào onComplete để cleanup; nó phải tự hoàn tất cleanup của mình.
- **Bài 2:** Executor có thể interrupt task callback hoặc từ chối công việc cần để gửi onComplete. Publisher cần được đóng và drain trước khi executor phụ thuộc bị shutdown.
- **Bài 3:** InterruptedException thường clear interrupt status. Nếu catch rồi không ném tiếp, khôi phục bằng Thread.currentThread().interrupt() để caller/runtime còn nhận được tín hiệu.
- **Bài 4:** Không. CompletableFuture.cancel(true) không bảo đảm interrupt supplier hoặc hủy HTTP request. Dùng API cancel của HTTP client, cancellation token/deadline và Future thực thi nếu cần interrupt worker.
- **Bài 5:** A không sở hữu client và B vẫn đang sử dụng. Application lifecycle owner đóng client sau khi cả A và B dừng.
- **Bài 6:** Ngừng nhận input/source trước; signal close/complete; drain subscriber/operator; flush/commit sink; cancel phần còn lại nếu hết deadline; đóng resource; cuối cùng shutdown executor.
- **Bài 7:** Còn 1 giây. Mọi bước phải dùng chung deadline thay vì bắt đầu timeout mới độc lập.
- **Bài 8:** Lỗi commit là lỗi chính vì nó giải thích vì sao nghiệp vụ chưa hoàn tất. Lỗi close được ghi là suppressed hoặc cleanup failure riêng, không được làm mất lỗi commit.

## 18. Tổng kết

Kết thúc dataflow cần phân biệt publisher completion, publisher error, subscriber cancellation, thread interruption và resource closure. Với Flow API, close bình thường dẫn tới onComplete, closeExceptionally dẫn tới onError, còn Subscription.cancel() là yêu cầu ngừng nhận dữ liệu của một subscriber. Những tín hiệu này không tự động đóng mọi tài nguyên hoặc rollback side effect.

Trong **DATAFLOW_PROGRAMMING**, hãy ngừng source trước, phát terminal signal, drain dữ liệu đang xử lý, commit sink rồi đóng resource theo ownership và dependency order. Xử lý InterruptedException bằng cách propagate hoặc khôi phục interrupt flag; shutdown ExecutorService theo graceful-then-forced; không giả định CompletableFuture.cancel(true) dừng tác vụ nền. Dùng deadline chung, cleanup có thể lặp an toàn, log nguyên nhân và kiểm thử các đường complete/error/cancel/interrupt để pipeline dừng có kiểm soát.
